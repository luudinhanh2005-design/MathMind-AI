"""Tổng hợp báo cáo clean baseline v5 từ kết quả eval thật.

Chạy:
    python scripts/clean_baseline_report.py \
        --run-dir data/evaluation/runs/v5_clean_norag_20261207 \
        --out reports/clean_baseline_v5

    # Kèm so sánh RAG (sau khi đã chạy run có RAG):
    python scripts/clean_baseline_report.py \
        --run-dir data/evaluation/runs/v5_clean_norag_20261207 \
        --rag-run-dir data/evaluation/runs/v5_clean_rag_20261207 \
        --out reports/clean_baseline_v5

Nguyên tắc: mọi con số đều đọc từ `predictions.csv` / `report.json` của run
thật, không tự sinh số liệu.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from answer_equivalence import (  # noqa: E402
    VERDICT_FAIL,
    VERDICT_PASS,
    VERDICT_UNPARSEABLE,
    compare_answers,
)

DEFAULT_EVAL_CSV = ROOT / "data" / "evaluation" / "rag_eval_geometry.csv"

# Bộ case bắt buộc của Phase 2, kèm kỳ vọng và nhãn.
REQUIRED_CASES = [
    (r"106^\circ", "106", VERDICT_PASS, "do = so"),
    ("80", r"80^\circ", VERDICT_PASS, "so = do"),
    ("0", r"0^\circ", VERDICT_PASS, "so = do"),
    (r"\sqrt{3}", "1.7320508", VERDICT_PASS, "can bac 2 ~ so thap phan"),
    (r"25\pi", "78.5398", VERDICT_PASS, "pi ~ so thap phan"),
    (r"\sqrt{34}", "5.83", VERDICT_PASS, "can bac 2 ~ so thap phan"),
    ("40", "40 cm", VERDICT_PASS, "bo don vi"),
    (r"\frac{5}{16}", "0.3125", VERDICT_PASS, "phan so = so thap phan"),
    (r"(\tfrac{27}{8}, \tfrac{15}{8})", "(3.375, 1.875)", VERDICT_PASS, "cap so"),
]

GUARD_CASES = [
    (r"\sqrt{3}", r"-\sqrt{3}", VERDICT_FAIL, "sai dau"),
    ("40", "40.01", VERDICT_FAIL, "lam tron sai"),
    (r"\sqrt{34}", "5.9", VERDICT_FAIL, "lam tron sai"),
    ("40 cm", "40 m", VERDICT_FAIL, "sai don vi"),
    (r"40 \text{ cm}", r"40 \text{ cm}^2", VERDICT_FAIL, "sai lop don vi"),
    (r"80^\circ", "80 cm", VERDICT_FAIL, "goc vs do dai"),
    (r"25\pi", "78.6", VERDICT_FAIL, "lam tron sai"),
    ("55", "40", VERDICT_FAIL, "khac gia tri"),
]


def _bool(value) -> bool:
    if isinstance(value, str):
        return value.strip().lower() in {"true", "1", "yes"}
    return bool(value)


def _blank(value) -> bool:
    """True nếu giá trị rỗng/NaN/None (pandas trả NaN cho ô trống)."""
    if value is None:
        return True
    try:
        if pd.isna(value):
            return True
    except (TypeError, ValueError):
        pass
    return str(value).strip().lower() in {"", "nan", "none"}


def _load_run(run_dir: Path) -> tuple[pd.DataFrame, dict]:
    predictions = run_dir / "predictions.csv"
    report = run_dir / "report.json"
    if not predictions.exists():
        raise SystemExit(f"Không thấy {predictions}")
    frame = pd.read_csv(predictions, encoding="utf-8-sig")
    for column in ("correct", "correct_legacy", "has_diagram", "truncated",
                   "cached", "used_rag", "verification_retried"):
        if column in frame.columns:
            frame[column] = frame[column].map(_bool)
    if "error" in frame.columns:
        frame["error"] = frame["error"].fillna("").astype(str)
    summary = {}
    if report.exists():
        summary = json.loads(report.read_text(encoding="utf-8"))
    return frame, summary


# ---------------------------------------------------------------------------
# Phân nhóm hình học (metadata `labels` rỗng nên phải suy từ nội dung đề)
# ---------------------------------------------------------------------------

_CATEGORY_RULES: list[tuple[str, tuple[str, ...]]] = [
    ("trigonometry", ("sin", "cos", "tan", "cot", "lượng giác", "radian")),
    ("solid", ("hình trụ", "hình nón", "hình cầu", "thể tích", "khối", "cylinder",
               "cone", "sphere", "volume")),
    ("circle", ("đường tròn", "bán kính", "tiếp tuyến", "cung", "dây cung", "circle",
                "radius", "tangent", "arc")),
    ("triangle", ("tam giác", "trung tuyến", "đường cao", "trọng tâm", "trực tâm",
                  "phân giác", "triangle", "median", "altitude", "centroid",
                  "orthocenter", "bisector")),
    ("quadrilateral", ("tứ giác", "hình vuông", "hình chữ nhật", "hình thoi",
                       "hình bình hành", "hình thang", "đa giác", "quadrilateral",
                       "square", "rectangle", "rhombus", "parallelogram", "trapezoid",
                       "polygon")),
    ("coordinate", ("tọa độ", "trục", "gốc tọa độ", "coordinate", "axis", "origin")),
    ("angle", ("góc", "angle", "độ", "degree")),
    ("proof", ("chứng minh", "prove", "chứng tỏ")),
]


def classify_category(question: str) -> str:
    text = str(question).lower()
    for name, keywords in _CATEGORY_RULES:
        if any(keyword in text for keyword in keywords):
            return name
    return "other"


def classify_cause(row: pd.Series) -> str:
    if not _blank(row.get("error")):
        return "runtime_error"
    verdict = str(row.get("evaluator_verdict") or "").upper()
    if verdict == VERDICT_UNPARSEABLE:
        return "evaluator_unparseable"
    if verdict == VERDICT_PASS and not _bool(row.get("correct_legacy")):
        return "evaluator_false_negative"
    if verdict != VERDICT_PASS and _bool(row.get("has_diagram")):
        return "input_representation_candidate"
    if verdict != VERDICT_PASS:
        return "model_error"
    return "correct"


def _aggregate(frame: pd.DataFrame, column: str) -> dict:
    result = {}
    for key, group in frame.groupby(column):
        result[str(key)] = {
            "n": int(len(group)),
            "correct": int(group["correct"].sum()),
            "accuracy": round(float(group["correct"].mean()), 4),
        }
    return result


def build_evaluator_cases() -> dict:
    cases = []
    for left, right, expected, note in REQUIRED_CASES + GUARD_CASES:
        result = compare_answers(left, right)
        cases.append(
            {
                "left": left,
                "right": right,
                "expected": expected,
                "actual": result["verdict"],
                "method": result["method"],
                "ok": result["verdict"] == expected,
                "note": note,
                "detail": {
                    key: value
                    for key, value in result["detail"].items()
                    if key not in {"left_meta", "right_meta"}
                },
            }
        )
    return {
        "total": len(cases),
        "passed": sum(1 for case in cases if case["ok"]),
        "failed": sum(1 for case in cases if not case["ok"]),
        "cases": cases,
    }


def write_error_analysis(out_dir: Path, frame: pd.DataFrame, summary: dict,
                         categories: dict, causes: dict) -> None:
    lines: list[str] = []
    lines.append("# Phân tích lỗi – Clean baseline v5\n")
    lines.append(f"- Run ID: `{summary.get('run_id', '')}`")
    lines.append(f"- Model: `{summary.get('model_name', '')}`")
    lines.append(f"- Provider: `{', '.join(summary.get('providers_arg') or [])}`")
    lines.append(f"- RAG: `{'bật' if summary.get('use_rag') else 'tắt'}`")
    lines.append(f"- Số câu: {summary.get('num_evaluated', 0)}/{summary.get('num_questions', 0)} chấm được, lỗi runtime: {summary.get('num_errors', 0)}")
    lines.append(f"- Accuracy: **{summary.get('accuracy', 0):.2%}**")
    lines.append(f"- Legacy accuracy: {summary.get('legacy_accuracy', 0):.2%}")
    lines.append(
        f"- Bộ chấm: PASS={summary.get('evaluator', {}).get('pass', 0)}, "
        f"FAIL={summary.get('evaluator', {}).get('fail', 0)}, "
        f"UNPARSEABLE={summary.get('evaluator', {}).get('unparseable', 0)}"
    )
    lines.append(
        f"- Evaluator sửa được false negative: {summary.get('evaluator_corrections', 0)} câu"
    )
    lines.append("")

    lines.append("## Theo Level\n")
    lines.append("| Level | n | Đúng | Accuracy |")
    lines.append("|---|---|---|---|")
    for level, stats in sorted(summary.get("by_level", {}).items()):
        lines.append(f"| {level} | {stats['n']} | {round(stats['accuracy'] * stats['n'])} | {stats['accuracy']:.2%} |")
    lines.append("")

    lines.append("## Theo nhóm hình học\n")
    lines.append("| Nhóm | n | Đúng | Accuracy |")
    lines.append("|---|---|---|---|")
    for name, stats in sorted(categories.items(), key=lambda item: -item[1]["n"]):
        lines.append(f"| {name} | {stats['n']} | {stats['correct']} | {stats['accuracy']:.2%} |")
    lines.append("")

    lines.append("## Theo nguyên nhân\n")
    lines.append("| Nguyên nhân | n |")
    lines.append("|---|---|")
    for name, count in sorted(causes.items(), key=lambda item: -item[1]):
        lines.append(f"| {name} | {count} |")
    lines.append("")

    lines.append("## Danh sách câu sai / cần soát\n")
    lines.append("| ID | Level | Hình | Nhóm | Đáp án chuẩn | Model trả | Verdict | Nguyên nhân |")
    lines.append("|---|---|---|---|---|---|---|---|")
    wrong = frame[~frame["correct"]].sort_values(["level", "id"])
    for _, row in wrong.iterrows():
        question = str(row.get("question", ""))
        reference = str(row.get("reference", "")).replace("|", "\\|")
        prediction = str(row.get("prediction", "")).replace("|", "\\|")
        if len(prediction) > 60:
            prediction = prediction[:57] + "..."
        lines.append(
            f"| {row['id']} | {row.get('level', '')} | "
            f"{'có' if _bool(row.get('has_diagram')) else 'không'} | "
            f"{row.get('category', '')} | `{reference}` | `{prediction}` | "
            f"{row.get('evaluator_verdict', '')} | {row.get('cause', '')} |"
        )
        _ = question  # giữ biến để dễ debug khi mở rộng
    lines.append("")

    lines.append("## Câu UNPARSEABLE (cần soát tay)\n")
    unparseable = frame[frame["evaluator_verdict"] == VERDICT_UNPARSEABLE]
    if unparseable.empty:
        lines.append("Không có.")
    else:
        for _, row in unparseable.iterrows():
            lines.append(
                f"- `{row['id']}`: ref=`{row.get('reference', '')}` | "
                f"pred=`{row.get('prediction', '')}` | method=`{row.get('evaluator_method', '')}`"
            )
    lines.append("")
    (out_dir / "error_analysis.md").write_text("\n".join(lines), encoding="utf-8")


def build_comparison(no_rag: pd.DataFrame, rag: pd.DataFrame) -> dict:
    merged = no_rag.merge(
        rag[["id", "correct", "latency", "used_rag", "evaluator_verdict"]],
        on="id",
        suffixes=("_norag", "_rag"),
        how="inner",
    )

    def _stats(frame: pd.DataFrame, column: str) -> dict:
        return {
            "n": int(len(frame)),
            "correct": int(frame[column].sum()),
            "accuracy": round(float(frame[column].mean()), 4),
        }

    result = {
        "n_questions": int(len(merged)),
        "no_rag": _stats(merged, "correct_norag"),
        "rag": _stats(merged, "correct_rag"),
        "delta_accuracy": round(
            float(merged["correct_rag"].mean()) - float(merged["correct_norag"].mean()),
            4,
        ),
        "mean_latency": {
            "no_rag": round(float(merged["latency_norag"].mean()), 2),
            "rag": round(float(merged["latency_rag"].mean()), 2),
        },
        "rag_wins": int((~merged["correct_norag"] & merged["correct_rag"]).sum()),
        "rag_losses": int((merged["correct_norag"] & ~merged["correct_rag"]).sum()),
        "both_wrong": int((~merged["correct_norag"] & ~merged["correct_rag"]).sum()),
        "both_correct": int((merged["correct_norag"] & merged["correct_rag"]).sum()),
        "by_level": {},
        "details": [],
    }
    for level, group in merged.groupby("level"):
        result["by_level"][str(level)] = {
            "n": int(len(group)),
            "no_rag_accuracy": round(float(group["correct_norag"].mean()), 4),
            "rag_accuracy": round(float(group["correct_rag"].mean()), 4),
        }
    for _, row in merged.iterrows():
        if bool(row["correct_norag"]) != bool(row["correct_rag"]):
            result["details"].append(
                {
                    "id": int(row["id"]),
                    "level": row.get("level"),
                    "no_rag_correct": bool(row["correct_norag"]),
                    "rag_correct": bool(row["correct_rag"]),
                    "reference": row.get("reference"),
                }
            )
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="Tổng hợp báo cáo clean baseline v5")
    parser.add_argument("--run-dir", required=True)
    parser.add_argument("--rag-run-dir", default="")
    parser.add_argument("--out", default=str(ROOT / "reports" / "clean_baseline_v5"))
    args = parser.parse_args()

    run_dir = Path(args.run_dir)
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)

    frame, summary = _load_run(run_dir)
    frame["category"] = frame["question"].map(classify_category)
    frame["cause"] = frame.apply(classify_cause, axis=1)

    # Bổ sung số liệu suy ra trực tiếp từ CSV (không lấy từ trí nhớ).
    if "error" in frame.columns:
        evaluated = frame[frame["error"].fillna("").astype(str) == ""].copy()
    else:
        evaluated = frame.copy()

    derived = {
        "accuracy": round(float(evaluated["correct"].mean()) if len(evaluated) else 0.0, 4),
        "num_evaluated": int(len(evaluated)),
        "num_errors": int(len(frame) - len(evaluated)),
        "evaluator_corrections": int(
            (~evaluated["correct_legacy"] & evaluated["correct"]).sum()
        ),
        "evaluator_regressions": int(
            (evaluated["correct_legacy"] & ~evaluated["correct"]).sum()
        ),
        "by_level": _aggregate(evaluated, "level"),
        "by_category": _aggregate(evaluated, "category"),
        "by_has_diagram": {
            "has_diagram" if _bool(key) else "no_diagram": {
                "n": int(len(group)),
                "correct": int(group["correct"].sum()),
                "accuracy": round(float(group["correct"].mean()), 4),
            }
            for key, group in evaluated.groupby("has_diagram")
        },
        "causes": dict(Counter(evaluated["cause"])),
        "latency": {
            "mean": round(float(evaluated["latency"].mean()), 2),
            "p50": round(float(evaluated["latency"].quantile(0.5)), 2),
            "p95": round(float(evaluated["latency"].quantile(0.95)), 2),
            "max": round(float(evaluated["latency"].max()), 2),
        },
        "truncated": int(evaluated["truncated"].sum()),
        "verification": dict(Counter(evaluated["verification_status"].fillna("None"))),
    }

    baseline = {
        "generated_from": str(run_dir),
        "source_report": summary,
        "derived": derived,
        "evaluator_unit_tests": build_evaluator_cases(),
        "question_categories": dict(Counter(frame["category"])),
        "notes": [
            "Mọi số liệu đọc trực tiếp từ predictions.csv/report.json của run thật.",
            "UNPARSEABLE không được tính là đúng; cần soát tay.",
            "input_representation_candidate chỉ là nghi vấn do has_diagram=True, "
            "chưa khẳng định nguyên nhân.",
        ],
    }
    (out_dir / "baseline_summary.json").write_text(
        json.dumps(baseline, ensure_ascii=False, indent=2), encoding="utf-8"
    )

    (out_dir / "category_analysis.json").write_text(
        json.dumps(
            {
                "by_category": derived["by_category"],
                "by_level": derived["by_level"],
                "by_has_diagram": derived["by_has_diagram"],
                "causes": derived["causes"],
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf-8",
    )

    (out_dir / "evaluator_unit_tests.json").write_text(
        json.dumps(baseline["evaluator_unit_tests"], ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    columns = [
        "id", "level", "has_diagram", "category", "question", "reference",
        "prediction", "correct", "correct_legacy", "evaluator_verdict",
        "evaluator_method", "cause", "latency", "truncated",
        "verification_status", "model", "provider", "error", "evaluator_detail",
    ]
    present = [column for column in columns if column in frame.columns]
    frame[present].to_csv(out_dir / "question_results.csv", index=False,
                          encoding="utf-8-sig")

    write_error_analysis(
        out_dir, evaluated, {**summary, **derived}, derived["by_category"],
        derived["causes"]
    )

    if args.rag_run_dir:
        rag_frame, rag_summary = _load_run(Path(args.rag_run_dir))
        comparison = build_comparison(frame, rag_frame)
        comparison["rag_run_id"] = rag_summary.get("run_id")
        comparison["no_rag_run_id"] = summary.get("run_id")
        (out_dir / "rag_comparison.json").write_text(
            json.dumps(comparison, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    print(f"Đã ghi báo cáo vào {out_dir}")
    print(f"  accuracy={derived['accuracy']:.2%} | "
          f"evaluated={derived['num_evaluated']} | errors={derived['num_errors']}")
    print(f"  PASS/FAIL/UNPARSEABLE: "
          f"{summary.get('evaluator', {})}")


if __name__ == "__main__":
    main()
