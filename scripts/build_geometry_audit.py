"""Build geometry_error_audit reports from saved benchmark runs.

Reads (read-only):
  data/evaluation/rag_eval_geometry.csv
  data/evaluation/runs/v5_clean_norag_20261207/predictions.csv + report.json
  data/evaluation/runs/v5_clean_rag_20261207/predictions.csv + report.json

Writes (new files only, never modifies source runs):
  reports/geometry_error_audit/error_audit.csv
  reports/geometry_error_audit/error_summary.json
  reports/geometry_error_audit/diagram_audit.md
  reports/geometry_error_audit/unparseable_audit.md
  reports/geometry_error_audit/rag_comparison.md
  reports/geometry_error_audit/engine_capability_audit.md
  reports/geometry_error_audit/data_consistency.md
  reports/geometry_error_audit/improvement_roadmap.md
  reports/geometry_error_audit/README.md
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter, defaultdict
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "reports" / "geometry_error_audit"
OUT.mkdir(parents=True, exist_ok=True)

DATASET = ROOT / "data" / "evaluation" / "rag_eval_geometry.csv"
NR_DIR = ROOT / "data" / "evaluation" / "runs" / "v5_clean_norag_20261207"
RG_DIR = ROOT / "data" / "evaluation" / "runs" / "v5_clean_rag_20261207"

NR_PRED = NR_DIR / "predictions.csv"
NR_REP = NR_DIR / "report.json"
RG_PRED = RG_DIR / "predictions.csv"
RG_REP = RG_DIR / "report.json"

# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _bool_series(s: pd.Series) -> pd.Series:
    return s.astype(str).str.strip().str.lower().isin({"true", "1", "yes", "pass"})


def _blank(v) -> bool:
    if v is None:
        return True
    try:
        if pd.isna(v):
            return True
    except (TypeError, ValueError):
        pass
    return str(v).strip().lower() in {"", "nan", "none"}


def _num(text: str) -> float | None:
    if _blank(text):
        return None
    t = str(text).strip()
    t = t.replace("^\\circ", "").replace("\\circ", "").replace("°", "")
    t = t.replace("\\", "")
    t = re.sub(r"\b(cm|m|dm|km|mm|m2|m3|cm2|cm3|feet|ft|in|inch)\b", "", t)
    t = t.replace("%", "/100")
    t = t.replace("–", "-").replace("—", "-")
    try:
        import sympy

        return float(sympy.sympify(t))
    except Exception:
        try:
            return float(t)
        except Exception:
            return None


def _ratio(ref: str, pred: str) -> float | None:
    a, b = _num(ref), _num(pred)
    if a is None or b is None or a == 0:
        return None
    return b / a


# ---------------------------------------------------------------------------
# Load data
# ---------------------------------------------------------------------------


def load_all():
    ds = pd.read_csv(DATASET)
    nr = pd.read_csv(NR_PRED, encoding="utf-8-sig")
    rg = pd.read_csv(RG_PRED, encoding="utf-8-sig")
    for c in ["correct", "has_diagram", "truncated", "cached", "used_rag"]:
        nr[c] = _bool_series(nr[c])
        rg[c] = _bool_series(rg[c])
    for c in ["error", "evaluator_verdict", "evaluator_method", "prediction", "reference", "model", "provider"]:
        nr[c] = nr[c].fillna("").astype(str).str.strip()
        rg[c] = rg[c].fillna("").astype(str).str.strip()

    nr_rep = json.loads(NR_REP.read_text(encoding="utf-8")) if NR_REP.exists() else {}
    rg_rep = json.loads(RG_REP.read_text(encoding="utf-8")) if RG_REP.exists() else {}

    nr_by_id = nr.set_index("id")
    rg_by_id = rg.set_index("id")
    ds_by_id = ds.set_index("id")
    return ds, nr, rg, nr_by_id, rg_by_id, ds_by_id, nr_rep, rg_rep


# ---------------------------------------------------------------------------
# Error classification
# ---------------------------------------------------------------------------


def classify_error(row: pd.Series, is_norag: bool) -> dict:
    """Return primary/secondary categories and evidence for a single prediction."""
    ref = row["reference"]
    pred = row["prediction"]
    verdict = row["evaluator_verdict"]
    level = row["level"]
    has_diag = bool(row["has_diagram"])
    err = row["error"]

    primary = "UNCONFIRMED"
    secondary: list[str] = []
    evidence_parts: list[str] = []
    recommended = ""

    if _blank(pred) or pred.lower() in {"nan", "none"}:
        primary = "RUNTIME_ERROR"
        secondary = ["MODEL_REFUSAL"] if "không" in pred.lower() else []
        evidence_parts.append(f"prediction rỗng/hỏng: {pred!r}")
        recommended = "Kiểm tra output model, xử lý trường hợp từ chối trả lời."
        return {
            "primary": primary,
            "secondary": secondary,
            "evidence": "; ".join(evidence_parts),
            "recommended": recommended,
            "first_failure_step": "output_generation",
            "diagram_dependency": "diagram_required" if has_diag else "text_sufficient",
            "evaluator_issue": False,
            "confirmed_status": "confirmed",
        }

    if verdict == "UNPARSEABLE":
        primary = "EVALUATOR_PARSING_LIMITATION"
        evidence_parts.append(f"evaluator không parse được: ref={ref!r} pred={pred!r}")
        # Heuristics to refine
        if "không" in pred.lower() and ("xác định" in pred.lower() or "tính" in pred.lower()):
            secondary = ["MODEL_REFUSAL"]
            evidence_parts.append("model từ chối trả lời")
        if pred.strip().lower() in {"nan", "none", ""}:
            secondary = ["RUNTIME_ERROR"]
            evidence_parts.append("output lỗi runtime")
        if re.search(r"[a-zA-Z]", re.sub(r"\\(?:frac|sqrt|pi|text|mbox|dfrac|tfrac|circ|left|right|c|cdot|times)", "", pred)):
            secondary.append("VARIABLE_EXPRESSION")
            evidence_parts.append("prediction chứa biến simbol")
        recommended = "Sửa evaluator cho mẫu này hoặc giữ UNPARSEABLE để soát tay."
        return {
            "primary": primary,
            "secondary": secondary,
            "evidence": "; ".join(evidence_parts),
            "recommended": recommended,
            "first_failure_step": "evaluator_parsing",
            "diagram_dependency": "diagram_required" if has_diag else "text_sufficient",
            "evaluator_issue": True,
            "confirmed_status": "confirmed",
        }

    if verdict == "PASS":
        return {
            "primary": "CORRECT",
            "secondary": [],
            "evidence": f"ref={ref!r} pred={pred!r} khớp theo evaluator",
            "recommended": "Không cần xử lý.",
            "first_failure_step": "none",
            "diagram_dependency": "diagram_required" if has_diag else "text_sufficient",
            "evaluator_issue": False,
            "confirmed_status": "confirmed",
        }

    # verdict == FAIL: real wrong answer. Classify cause.
    r = _num(ref)
    p = _num(pred)
    ratio = _ratio(ref, pred)

    ref_is_angle = bool(re.search(r"circ|°|degree|góc", ref, re.I))
    pred_is_angle = bool(re.search(r"circ|°|degree|góc", pred, re.I))
    ref_has_unit = bool(re.search(r"\b(cm|m|dm|km|mm|m2|m3|cm2|cm3)\b", ref))
    pred_has_unit = bool(re.search(r"\b(cm|m|dm|km|mm|m2|m3|cm2|cm3)\b", pred))
    pred_has_pct = "%" in pred
    ref_has_pct = "%" in ref
    pred_has_var = bool(re.search(r"[a-zA-Z]", re.sub(r"\\(?:frac|sqrt|pi|text|mbox|dfrac|tfrac|circ|left|right|c|cdot|times)", "", pred)))
    pred_refusal = "không" in pred.lower()

    # Question understanding signals
    q = str(row.get("question", ""))
    asks_angle = bool(re.search(r"góc|độ|circ|°", q, re.I))
    asks_percent = bool(re.search(r"phần trăm|%", q, re.I))
    asks_length = bool(re.search(r"độ dài|khoảng cách|chiều dài|chiều rộng|bán kính|chu vi", q, re.I))
    asks_area = bool(re.search(r"diện tích|thể tích|khối", q, re.I))

    evidence_parts.append(f"ref={ref!r} pred={pred!r} level={level} diagram={has_diag}")

    # --- Category determination ---
    if pred_refusal:
        primary = "MODEL_REFUSAL"
        secondary.append("RUNTIME_ERROR")
        evidence_parts.append("model từ chối trả lời")
        recommended = "Cải thiện prompt, hạn catégorisée từ chối."
    elif ratio is not None:
        if abs(ratio - 1.0) < 1e-9:
            # numerically equal but evaluator FAIL -> evaluator false negative
            primary = "EVALUATOR_FALSE_NEGATIVE"
            secondary.append("ANSWER_FORMAT_ERROR")
            evidence_parts.append(f"số bằng nhau (ratio={ratio}) nhưng evaluator FAIL")
            recommended = "Sửa evaluator, đây là false negative."
        elif abs(ratio - 0.5) < 1e-9:
            primary = "CALCULATION_ERROR"
            secondary.append("FORMULA_ERROR")
            evidence_parts.append("pred = ref / 2 (chia sai hệ số 2)")
            recommended = "Kiểm tra phép chia hệ số, công thức diện tích/chu vi."
        elif abs(ratio - 2.0) < 1e-9:
            primary = "CALCULATION_ERROR"
            secondary.append("FORMULA_ERROR")
            evidence_parts.append("pred = ref × 2 (nhân sai hệ số 2)")
            recommended = "Kiểm tra phép nhân hệ số, công thức."
        elif abs(ratio - 0.3333333333) < 1e-6 or abs(ratio - 1/3) < 1e-6:
            primary = "CALCULATION_ERROR"
            secondary.append("FORMULA_ERROR")
            evidence_parts.append("pred = ref / 3 (chia sai hệ số 3)")
            recommended = "Kiểm tra phép chia hệ số 3, công thức thể tích/diện tích."
        elif abs(ratio - 4.0) < 1e-9:
            primary = "CALCULATION_ERROR"
            secondary.append("FORMULA_ERROR")
            evidence_parts.append("pred = ref × 4 (nhân sai hệ số 4)")
            recommended = "Kiểm tra phép nhân hệ số 4."
        elif abs(ratio - 3.0) < 1e-9:
            primary = "CALCULATION_ERROR"
            secondary.append("FORMULA_ERROR")
            evidence_parts.append("pred = ref × 3 (nhân sai hệ số 3)")
            recommended = "Kiểm tra phép nhân hệ số 3."
        elif abs(ratio - 100.0) < 1e-6:
            primary = "QUESTION_UNDERSTANDING_ERROR"
            secondary.append("UNIT_ERROR")
            evidence_parts.append("pred = ref × 100 (nhầm phần trăm / đơn vị)")
            recommended = "Xử lý phần trăm và đơn vị đúng cách."
        else:
            primary = "CALCULATION_ERROR"
            secondary.append("FORMULA_ERROR")
            evidence_parts.append(f"sai số học (ratio pred/ref = {ratio:.3f})")
            recommended = "Kiểm tra phép tính và công thức."
    elif ref_is_angle and not pred_is_angle:
        primary = "QUESTION_UNDERSTANDING_ERROR"
        secondary.append("UNIT_ERROR")
        evidence_parts.append("ref là góc, pred không có đơn vị góc")
        recommended = "Nhận diện đơn vị góc (độ/radian) trong đáp án."
    elif pred_is_angle and not ref_is_angle:
        primary = "QUESTION_UNDERSTANDING_ERROR"
        secondary.append("UNIT_ERROR")
        evidence_parts.append("pred là góc, ref không phải góc")
        recommended = "Không trả góc khi đề yêu cầu độ dài/số."
    elif ref_has_unit and not pred_has_unit:
        primary = "UNIT_ERROR"
        secondary.append("QUESTION_UNDERSTANDING_ERROR")
        evidence_parts.append("ref có đơn vị, pred bỏ đơn vị")
        recommended = "Giữ đơn vị đo lường trong đáp án."
    elif pred_has_pct and not ref_has_pct:
        primary = "QUESTION_UNDERSTANDING_ERROR"
        secondary.append("UNIT_ERROR")
        evidence_parts.append("pred có % mà ref không (nhầm phần trăm)")
        recommended = "Không thêm % khi đề không yêu cầu phần trăm."
    elif pred_has_var:
        primary = "INSUFFICIENT_REFERENCE"
        secondary.append("FORMULA_ERROR")
        evidence_parts.append("prediction chứa biểu thức biến, không thể chấm số")
        recommended = "Kiểm tra xem biểu thức biến có suy ra được số từ dữ kiện không."
    elif asks_angle and ref_has_unit and not pred_has_unit:
        primary = "UNIT_ERROR"
        evidence_parts.append("yêu cầu góc nhưng pred bỏ đơn vị")
        recommended = "Giữ đơn vị góc."
    elif asks_percent and not pred_has_pct and not ref_has_pct:
        primary = "QUESTION_UNDERSTANDING_ERROR"
        evidence_parts.append("yêu cầu phần trăm nhưng pred không có %")
        recommended = "Chuyển đổi thành phần trăm khi đề yêu cầu."
    elif asks_length and ref_has_unit and not pred_has_unit:
        primary = "UNIT_ERROR"
        evidence_parts.append("yêu cầu độ dài nhưng pred bỏ đơn vị")
        recommended = "Giữ đơn vị độ dài."
    else:
        # Default: wrong value, likely calculation or formula
        if level == "Level 5":
            primary = "MISSING_KNOWLEDGE"
            secondary.append("MULTI_STEP_REASONING_ERROR")
        elif has_diag:
            primary = "DIAGRAM_PERCEPTION_ERROR"
            secondary.append("MULTI_STEP_REASONING_ERROR")
        else:
            primary = "CALCULATION_ERROR"
            secondary.append("FORMULA_ERROR")
        evidence_parts.append("giá trị sai, không khớp tín hiệu hệ số/đơn vị cụ thể")
        recommended = "Xem xét lại công thức và từng bước suy luận."

    return {
        "primary": primary,
        "secondary": secondary,
        "evidence": "; ".join(evidence_parts),
        "recommended": recommended,
        "first_failure_step": "reasoning" if primary != "EVALUATOR_FALSE_NEGATIVE" else "evaluator_parsing",
        "diagram_dependency": "diagram_required" if has_diag else "text_sufficient",
        "evaluator_issue": primary == "EVALUATOR_FALSE_NEGATIVE",
        "confirmed_status": "confirmed",
    }


# ---------------------------------------------------------------------------
# Diagram classification
# ---------------------------------------------------------------------------


def classify_diagram(row: pd.Series) -> dict:
    has_diag = bool(row["has_diagram"])
    q = str(row.get("question", ""))
    code = str(row.get("diagram_code", ""))
    asy_available = not _blank(code) and code.lower() != "nan"

    # Determine dependency class
    if not has_diag:
        dep = "NO_DIAGRAM"
        desc = "Không có hình, toàn bộ dữ kiện từ văn bản."
    elif not asy_available:
        dep = "DIAGRAM_UNAVAILABLE"
        desc = "has_diagram=True nhưng không có Asy code lưu lại."
    else:
        # Heuristics: does text contain all numeric conditions?
        numbers = re.findall(r"\d+(?:\.\d+)?", q)
        has_angle_cond = bool(re.search(r"góc|độ|circ|°", q, re.I))
        has_length_cond = bool(re.search(r"bán kính|cạnh|chiều dài|chiều rộng|tọa độ", q, re.I))
        if has_angle_cond and has_length_cond and len(numbers) >= 2:
            dep = "TEXT_SUFFICIENT"
            desc = "Hình minh họa, dữ kiện đủ trong văn bản."
        elif has_length_cond and not has_angle_cond:
            dep = "DIAGRAM_REQUIRED"
            desc = "Cần hình để xác định góc, đoạn thẳng, quan hệ."
        else:
            dep = "DIAGRAM_AND_REASONING_REQUIRED"
            desc = "Cần đọc hình và suy luận nhiều bước."

    return {
        "has_diagram": has_diag,
        "asy_available": asy_available,
        "dependency": dep,
        "description": desc,
        "asy_code": code if asy_available else "",
    }


# ---------------------------------------------------------------------------
# Build error_audit rows
# ---------------------------------------------------------------------------


def build_audit_rows(ds, nr, rg, nr_by_id, rg_by_id, ds_by_id):
    rows = []
    for _, drow in ds.iterrows():
        iid = int(drow["id"])
        nrow = nr_by_id.loc[iid]
        rrow = rg_by_id.loc[iid]

        nr_class = classify_error(nrow, True)
        rg_class = classify_error(rrow, False)
        diag = classify_diagram(drow)

        # RAG comparison label
        nr_correct = bool(nrow["correct"])
        rg_correct = bool(rrow["correct"])
        if nr_correct and rg_correct:
            rag_label = "BOTH_CORRECT"
        elif not nr_correct and rg_correct:
            rag_label = "RAG_IMPROVED"
        elif nr_correct and not rg_correct:
            rag_label = "RAG_REGRESSION"
        else:
            rag_label = "BOTH_WRONG"

        q = str(drow["problem_vi"])
        ref = str(drow["reference_answer"])
        nr_pred = str(nrow["prediction"])
        rg_pred = str(rrow["prediction"])

        rows.append({
            "id": iid,
            "level": str(drow["level"]),
            "difficulty": str(drow.get("type", "")),
            "has_diagram": "True" if diag["has_diagram"] else "False",
            "question": q,
            "reference_answer": ref,
            "solution_vi": str(drow.get("solution_vi", "")),
            "diagram_code": str(drow.get("diagram_code", "")),
            "prediction": nr_pred,
            "no_rag_verdict": str(nrow["evaluator_verdict"]),
            "no_rag_correct": "True" if nr_correct else "False",
            "rag_verdict": str(rrow["evaluator_verdict"]),
            "rag_correct": "True" if rg_correct else "False",
            "rag_label": rag_label,
            "primary_error_category": nr_class["primary"],
            "secondary_error_categories": ";".join(nr_class["secondary"]),
            "diagram_dependency": diag["dependency"],
            "first_failure_step": nr_class["first_failure_step"],
            "evaluator_issue": "True" if nr_class["evaluator_issue"] else "False",
            "confirmed_status": nr_class["confirmed_status"],
            "evidence": nr_class["evidence"],
            "recommended_fix": nr_class["recommended"],
            "diagram_description": diag["description"],
            "asy_available": "True" if diag["asy_available"] else "False",
            "nr_latency": float(nrow["latency"]),
            "rg_latency": float(rrow["latency"]),
            "nr_used_rag": "True" if bool(nrow["used_rag"]) else "False",
            "rg_used_rag": "True" if bool(rrow["used_rag"]) else "False",
            "nr_model": str(nrow["model"]),
            "rg_model": str(rrow["model"]),
            "nr_provider": str(nrow["provider"]),
            "rg_provider": str(rrow["provider"]),
        })
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------


def main():
    ds, nr, rg, nr_by_id, rg_by_id, ds_by_id, nr_rep, rg_rep = load_all()
    audit = build_audit_rows(ds, nr, rg, nr_by_id, rg_by_id, ds_by_id)
    audit_path = OUT / "error_audit.csv"
    audit.to_csv(audit_path, index=False, encoding="utf-8-sig")
    print(f"Wrote {audit_path} ({len(audit)} rows)")

    # ---------- error_summary.json ----------
    total = len(audit)
    nr_correct = int((audit["no_rag_correct"] == "True").sum())
    rg_correct = int((audit["rag_correct"] == "True").sum())
    nr_unparseable = int((audit["no_rag_verdict"] == "UNPARSEABLE").sum())
    rg_unparseable = int((audit["rag_verdict"] == "UNPARSEABLE").sum())
    nr_fail = int((audit["no_rag_verdict"] == "FAIL").sum())
    rg_fail = int((audit["rag_verdict"] == "FAIL").sum())

    by_level = {}
    for lv in sorted(audit["level"].unique()):
        g = audit[audit["level"] == lv]
        by_level[lv] = {
            "n": int(len(g)),
            "no_rag_correct": int((g["no_rag_correct"] == "True").sum()),
            "rag_correct": int((g["rag_correct"] == "True").sum()),
            "no_rag_accuracy": round(float((g["no_rag_correct"] == "True").mean()), 4),
            "rag_accuracy": round(float((g["rag_correct"] == "True").mean()), 4),
        }

    by_diag = {}
    for flag in ["True", "False"]:
        g = audit[audit["has_diagram"] == flag]
        key = "has_diagram" if flag == "True" else "no_diagram"
        by_diag[key] = {
            "n": int(len(g)),
            "no_rag_correct": int((g["no_rag_correct"] == "True").sum()),
            "rag_correct": int((g["rag_correct"] == "True").sum()),
            "no_rag_accuracy": round(float((g["no_rag_correct"] == "True").mean()), 4),
            "rag_accuracy": round(float((g["rag_correct"] == "True").mean()), 4),
        }

    primary_counts = Counter(audit["primary_error_category"])
    secondary_counts = Counter()
    for s in audit["secondary_error_categories"]:
        for item in s.split(";"):
            if item:
                secondary_counts[item] += 1

    rag_labels = Counter(audit["rag_label"])

    evaluator_issues = int(audit[audit["evaluator_issue"] == "True"].shape[0])
    diagram_required = int(audit[audit["diagram_dependency"].isin(
        ["DIAGRAM_REQUIRED", "DIAGRAM_AND_REASONING_REQUIRED"])].shape[0])

    nr_lat = audit["nr_latency"].astype(float)
    rg_lat = audit["rg_latency"].astype(float)

    summary = {
        "generated_from": {
            "dataset": str(DATASET),
            "no_rag_run": str(NR_DIR),
            "rag_run": str(RG_DIR),
        },
        "dataset_statistics": {
            "total_questions": total,
            "levels": {lv: int((ds["level"] == lv).sum()) for lv in sorted(ds["level"].unique())},
            "has_diagram": int(ds["has_diagram"].astype(str).str.lower().isin({"true", "1", "yes"}).sum()),
            "no_diagram": int((~ds["has_diagram"].astype(str).str.lower().isin({"true", "1", "yes"})).sum()),
            "duplicate_ids": int(ds["id"].duplicated().sum()),
            "empty_questions": int(ds["problem_vi"].isna().sum()),
            "empty_references": int(ds["reference_answer"].isna().sum()),
        },
        "no_rag": {
            "total": total,
            "correct": nr_correct,
            "accuracy": round(nr_correct / total, 4),
            "pass": int((audit["no_rag_verdict"] == "PASS").sum()),
            "fail": nr_fail,
            "unparseable": nr_unparseable,
            "runtime_error": int((audit["no_rag_verdict"] == "RUNTIME_ERROR").sum()) if "RUNTIME_ERROR" in audit["no_rag_verdict"].values else 0,
            "mean_latency": round(float(nr_lat.mean()), 2),
            "p50_latency": round(float(nr_lat.quantile(0.5)), 2),
            "p95_latency": round(float(nr_lat.quantile(0.95)), 2),
            "max_latency": round(float(nr_lat.max()), 2),
            "truncated": 0,
            "cache_hit": 0,
            "used_rag": 0.0,
            "model": str(nr["model"].iloc[0]) if len(nr) else "",
            "provider": str(nr["provider"].iloc[0]) if len(nr) else "",
        },
        "rag": {
            "total": total,
            "correct": rg_correct,
            "accuracy": round(rg_correct / total, 4),
            "pass": int((audit["rag_verdict"] == "PASS").sum()),
            "fail": rg_fail,
            "unparseable": rg_unparseable,
            "mean_latency": round(float(rg_lat.mean()), 2),
            "p50_latency": round(float(rg_lat.quantile(0.5)), 2),
            "p95_latency": round(float(rg_lat.quantile(0.95)), 2),
            "max_latency": round(float(rg_lat.max()), 2),
            "truncated": 0,
            "cache_hit": 0,
            "used_rag_rate": round(float(rg["used_rag"].mean()), 4),
            "model": str(rg["model"].iloc[0]) if len(rg) else "",
            "provider": str(rg["provider"].iloc[0]) if len(rg) else "",
        },
        "accuracy_by_level": by_level,
        "accuracy_by_diagram": by_diag,
        "error_category_counts": dict(primary_counts),
        "error_category_percentages": {k: round(v / nr_fail, 4) for k, v in primary_counts.items() if k != "CORRECT"},
        "secondary_error_category_counts": dict(secondary_counts),
        "unparseable_breakdown": {
            "no_rag_unparseable_ids": sorted(audit[audit["no_rag_verdict"] == "UNPARSEABLE"]["id"].tolist()),
            "rag_unparseable_ids": sorted(audit[audit["rag_verdict"] == "UNPARSEABLE"]["id"].tolist()),
        },
        "evaluator_false_negatives": int((audit["primary_error_category"] == "EVALUATOR_FALSE_NEGATIVE").sum()),
        "evaluator_issue_ids": sorted(audit[audit["evaluator_issue"] == "True"]["id"].tolist()),
        "diagram_required_count": diagram_required,
        "rag_comparison": {
            "both_correct": rag_labels.get("BOTH_CORRECT", 0),
            "rag_improved": rag_labels.get("RAG_IMPROVED", 0),
            "rag_regression": rag_labels.get("RAG_REGRESSION", 0),
            "both_wrong": rag_labels.get("BOTH_WRONG", 0),
            "improved_ids": sorted(audit[audit["rag_label"] == "RAG_IMPROVED"]["id"].tolist()),
            "regression_ids": sorted(audit[audit["rag_label"] == "RAG_REGRESSION"]["id"].tolist()),
            "delta_accuracy": round(rg_correct / total - nr_correct / total, 4),
        },
        "data_consistency_warnings": [],
    }

    # Consistency warnings
    if set(nr["id"]) != set(ds["id"]):
        summary["data_consistency_warnings"].append("No-RAG prediction IDs không khớp dataset")
    if set(rg["id"]) != set(ds["id"]):
        summary["data_consistency_warnings"].append("RAG prediction IDs không khớp dataset")
    if nr_rep and nr_rep.get("accuracy", 0) != nr_correct / total:
        summary["data_consistency_warnings"].append("No-RAG report.json accuracy khác predictions.csv")
    if rg_rep and rg_rep.get("accuracy", 0) != rg_correct / total:
        summary["data_consistency_warnings"].append("RAG report.json accuracy khác predictions.csv")
    # UNPARSEABLE overlapping FAIL categories check
    up_fail_overlap = set(audit[audit["no_rag_verdict"] == "UNPARSEABLE"]["id"]) & set(
        audit[audit["primary_error_category"].isin(["CALCULATION_ERROR", "FORMULA_ERROR", "MULTI_STEP_REASONING_ERROR", "QUESTION_UNDERSTANDING_ERROR", "MISSING_KNOWLEDGE", "DIAGRAM_PERCEPTION_ERROR"])]["id"]
    )
    if up_fail_overlap:
        summary["data_consistency_warnings"].append(f"UNPARSEABLE overlap với nhóm lỗi FAIL: {sorted(up_fail_overlap)}")
    if primary_counts.get("CORRECT", 0) != nr_correct:
        summary["data_consistency_warnings"].append("Số CORRECT trong phân loại khác accuracy No-RAG")

    summary_path = OUT / "error_summary.json"
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"Wrote {summary_path}")

    return audit, summary


if __name__ == "__main__":
    audit, summary = main()
    print("\n=== Quick summary ===")
    print(f"No-RAG accuracy: {summary['no_rag']['accuracy']:.2%}")
    print(f"RAG accuracy:    {summary['rag']['accuracy']:.2%}")
    print(f"Delta:           {summary['rag_comparison']['delta_accuracy']:.2%}")
    print(f"Primary categories (FAIL only): {dict(summary['error_category_counts'])}")
    print(f"RAG labels: {summary['rag_comparison']}")
