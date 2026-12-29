"""Chấm bài & Bắt bẫy mất điểm (Exam Grader) — Phần 2.

Hai lớp chấm:

- **Lớp máy** (bằng chứng): đối chiếu bài làm với các luật ``math_constraints``
  (DOM, EXO, ALG, CMP, STEP) và bộ giải SymPy ``solver_first``. Mọi khoản trừ
  điểm đều kèm bằng chứng và mã luật.
- **Lớp AI** (trình bày, tùy chọn): LLM tách lời giải thành bước và chỉ ra bước
  nghi vấn, nhưng **không được tự cho điểm**. Chỉ chấp nhận lỗi AI chỉ ra khi
  trích dẫn nguyên văn đúng một đoạn trong bài làm. Bật bằng biến môi trường
  ``EXAM_GRADER_AI_ENABLED=1``.

Thang điểm 10, mỗi lỗi trừ số điểm khai báo trong
``backend/app/content/exam_rubric.json`` (mặc định 0.25đ).
"""

from __future__ import annotations

import json
import os
import re
import sys
from functools import lru_cache
from pathlib import Path
from typing import Any

_ROOT = Path(__file__).resolve().parents[3]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

_RUBRIC_PATH = Path(__file__).resolve().parents[1] / "content" / "exam_rubric.json"
_SANDBOX_TIMEOUT = 3.0
_MAX_STEPS = 30
_NO_SOLUTION_RE = re.compile(
    r"vô\s*nghiệm|vo\s*nghiem|no\s+solution|empty\s+set|∅", re.IGNORECASE
)


# ---------------------------------------------------------------------------
# Rubric (dữ liệu, không hardcode trong code)
# ---------------------------------------------------------------------------


@lru_cache(maxsize=1)
def load_rubric() -> dict[str, Any]:
    with _RUBRIC_PATH.open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    rules = [rule for rule in data.get("rules") or [] if rule.get("code")]
    data["rules"] = rules
    data["manual_rules"] = [
        rule for rule in data.get("manual_rules") or [] if rule.get("code")
    ]
    data["_by_code"] = {rule["code"]: rule for rule in rules}
    data["_order"] = {rule["code"]: index for index, rule in enumerate(rules)}
    return data


def rubric_meta() -> dict[str, Any]:
    rubric = load_rubric()
    return {
        "version": rubric.get("version", 1),
        "max_score": rubric.get("max_score", 10),
        "default_points": rubric.get("default_points", 0.25),
        "grades": rubric.get("grades", {}),
        "source": rubric.get("source", {}),
        "scoring_note": rubric.get("scoring_note", ""),
        "rules": [
            {
                "code": rule["code"],
                "label": rule.get("label", ""),
                "points": rule.get("points", rubric.get("default_points", 0.25)),
                "grades": rule.get("grades", []),
                "rule_ids": rule.get("rule_ids", []),
                "group": rule.get("group", ""),
                "topic": rule.get("topic", ""),
                "source_ref": rule.get("source_ref", ""),
                "auto": bool(rule.get("auto", True)),
            }
            for rule in rubric["rules"]
        ],
        "manual_rules": [
            {
                "code": rule["code"],
                "label": rule.get("label", ""),
                "group": rule.get("group", ""),
                "topic": rule.get("topic", ""),
                "penalty": rule.get("penalty", ""),
                "source_ref": rule.get("source_ref", ""),
                "auto_mode": rule.get("auto_mode", "giao_vien"),
                "note": rule.get("note", ""),
            }
            for rule in rubric["manual_rules"]
        ],
    }


def _ai_enabled() -> bool:
    return os.getenv("EXAM_GRADER_AI_ENABLED", "0").strip().lower() in {
        "1",
        "true",
        "yes",
    }


# ---------------------------------------------------------------------------
# Chuẩn hoá lời giải
# ---------------------------------------------------------------------------


def _normalize_space(text: str) -> str:
    return re.sub(r"\s+", " ", str(text or "")).strip()


def _normalize_for_match(text: str) -> str:
    return _normalize_space(text).lower()


def split_steps(solution: str) -> list[dict[str, Any]]:
    """Tách lời giải thành các bước (theo nhãn "Bước k" hoặc theo dòng)."""

    raw = str(solution or "").strip()
    if not raw:
        return []
    # Nhận nhãn "Bước k" cả khi dán văn bản dính chữ (mất xuống dòng),
    # ví dụ "...$60^\circ$.Bước 2: ..." hoặc "từng bướcBước 1: ...".
    marker = re.compile(
        r"(?:^|(?<=[\s.;:!?$]))\s*(?:bước|step)\s*\d+\s*(?:[:：]|[.)-](?=\s|$))"
        r"|(?:bước|step)\s*\d+\s*[:：]",
        re.IGNORECASE | re.MULTILINE,
    )
    markers = sorted({match.start() for match in marker.finditer(raw)})
    chunks: list[str]
    if len(markers) >= 2:
        chunks = []
        for index, start in enumerate(markers):
            end = markers[index + 1] if index + 1 < len(markers) else len(raw)
            chunks.append(raw[start:end])
    else:
        chunks = [line for line in raw.splitlines() if line.strip()]
    steps: list[dict[str, Any]] = []
    for chunk in chunks[:_MAX_STEPS]:
        text = chunk.strip()
        if not text:
            continue
        steps.append({"index": len(steps) + 1, "text": text[:800]})
    return steps


def _find_step_index(steps: list[dict[str, Any]], needle: str) -> int | None:
    target = _normalize_for_match(needle)
    if not target:
        return None
    for step in steps:
        haystack = _normalize_for_match(step["text"])
        if target in haystack or haystack in target:
            return step["index"]
    # Thử theo từng dòng con (lời giải gộp nhiều dòng trong một bước).
    for step in steps:
        for line in step["text"].splitlines():
            line_norm = _normalize_for_match(line)
            if line_norm and (target in line_norm or line_norm in target):
                return step["index"]
    return None


def final_answer_text(solution: str) -> str:
    """Lấy dòng kết luận cuối cùng của bài làm (để bóc nghiệm)."""

    raw = str(solution or "").strip()
    if not raw:
        return ""
    lines = [line.strip() for line in raw.splitlines() if line.strip()]
    if not lines:
        return ""
    for line in reversed(lines):
        if re.search(
            r"\b(?:vậy|vay|kết luận|ket luan|do đó|do do|suy ra|nghiệm|đáp\s*(?:số|án)|dap\s*(?:so|an))\b",
            line,
            flags=re.IGNORECASE,
        ):
            return line
    return lines[-1]


def _strip_conclusion_prefix(text: str) -> str:
    """Bỏ từ nối đầu câu kết luận (kể cả bản OCR không dấu: "Vay x = 1, x = 5")."""

    return re.sub(
        r"^(?:vậy(?:\s+nên)?|vay|do\s+đó|do\s+do|suy\s+ra|kết\s+luận|ket\s+luan|"
        r"đáp\s+số|dap\s+so|đáp\s+án|dap\s+an|nghiệm(?:\s+của\s+phương\s+trình)?(?:\s+là)?)\s*[:：]?\s*",
        "",
        str(text or "").strip(),
        flags=re.IGNORECASE,
    )


# ---------------------------------------------------------------------------
# Gọi các luật math_constraints qua sandbox
# ---------------------------------------------------------------------------


def _run_sandbox(kind: str, payload: dict[str, Any]) -> list[dict[str, Any]]:
    try:
        from math_constraints import sandbox

        data = sandbox.run_with_budget(kind, payload, timeout=_SANDBOX_TIMEOUT)
    except Exception:  # noqa: BLE001 - lỗi/vượt ngân sách thì bỏ qua, không trừ oan
        return []
    if not isinstance(data, list):
        return []
    return [item for item in data if isinstance(item, dict)]


def _true_answer(question: str) -> dict[str, Any] | None:
    """Đáp án tham chiếu do SymPy tính (solver_first), chỉ cho phương trình."""

    try:
        from solver_first import try_solve

        result = try_solve(question)
    except Exception:  # noqa: BLE001
        return None
    if not result or str(result.get("kind", "")) != "equation":
        return None
    answer = str(result.get("answer", "") or "").strip()
    if not answer:
        return None
    return result


# ---------------------------------------------------------------------------
# Các phép dò văn bản của học sinh
# ---------------------------------------------------------------------------

_DOMAIN_PATTERNS = (
    r"đkxđ|đkxd|dkxd|đk\s*[:：]|điều\s*kiện",
    r"xác\s*định",
    r"mẫu(?:\s*thức)?\s*(?:≠|!=|\\neq|\\ne|khác|không\s*bằng)",
    r"(?:≠|!=|\\neq|\\ne)\s*0\b",
    r"\b[a-z]\b\s*(?:≥|>=|\\ge|\\geq|\\ge\b|≤|<=)\s*[-0-9a-z(]",
    r"\b[a-z]\b\s*(?:≠|!=|\\neq|\\ne)\s*[-0-9a-z(]",
    r"căn(?:\s*thức)?\s*(?:không\s*âm|≥|>=|xác\s*định)",
)
_DOMAIN_RE = re.compile("|".join(f"(?:{pattern})" for pattern in _DOMAIN_PATTERNS), re.IGNORECASE)

_A_ZERO_PATTERNS = (
    r"\ba\b[^.;\n]{0,24}(?<![≠!<>])=\s*0(?![\d.])",
    r"\ba\s*(?:bằng|bang)\s*0\b",
    r"hệ\s*số\s*(?:bậc\s*hai\s*)?(?:a\s*)?(?:bằng|bang|=)\s*0(?![\d.])",
    r"bậc\s*nhất",
    r"không\s*(?:còn\s*|phải\s*)?là\s*phương\s*trình\s*bậc\s*hai",
)
_A_ZERO_RE = re.compile("|".join(f"(?:{pattern})" for pattern in _A_ZERO_PATTERNS), re.IGNORECASE)


def _mentions_domain_conditions(solution: str) -> bool:
    return bool(_DOMAIN_RE.search(str(solution or "")))


def _mentions_a_zero(solution: str, question: str = "") -> bool:
    try:
        from math_constraints.checklist import mentions_parameter_boundary

        return mentions_parameter_boundary(solution, question)
    except Exception:  # noqa: BLE001
        return bool(_A_ZERO_RE.search(str(solution or "")))


def _domain_kind(question: str) -> tuple[str, str]:
    """Trả (mã luật DOM chính, tên loại) cho phần cần điều kiện xác định."""

    text = str(question or "").lower()
    if any(token in text for token in ("\\sqrt", "sqrt(")):
        return "DOM-02", "căn thức"
    if any(token in text for token in ("\\ln", "\\log", "ln(", "log(")):
        return "DOM-03", "lôgarit"
    if any(token in text for token in ("\\tan", "\\cot", "tan(", "cot(")):
        return "DOM-04", "tan/cot"
    return "DOM-01", "phân thức"


def _extract_roots(text: str) -> list[str]:
    try:
        from math_constraints.checklist import extract_roots_from_answer

        return extract_roots_from_answer(text)
    except Exception:  # noqa: BLE001
        return []


def _parse_expr(raw: str):
    try:
        from math_constraints.parser import parse_root

        return parse_root(str(raw))
    except Exception:  # noqa: BLE001
        return None


def _same_root(left, right) -> bool:
    if left is None or right is None:
        return False
    try:
        from math_constraints.parser import to_float

        left_num = to_float(left)
        right_num = to_float(right)
        if left_num is not None and right_num is not None:
            return abs(left_num - right_num) <= 1e-9 * max(
                1.0, abs(left_num), abs(right_num)
            )
    except Exception:  # noqa: BLE001
        pass
    try:
        import sympy as sp

        return sp.simplify(left - right) == 0
    except Exception:  # noqa: BLE001
        return False


def _root_in_list(root, others: list) -> bool:
    return any(_same_root(root, other) for other in others)


# ---------------------------------------------------------------------------
# Lớp máy
# ---------------------------------------------------------------------------


class _Collector:
    def __init__(self, steps: list[dict[str, Any]]) -> None:
        self.steps = steps
        self.deductions: dict[str, dict[str, Any]] = {}
        self.needs_review: list[str] = []
        self.machine_checks = 0

    def add(
        self,
        code: str,
        evidence: str,
        *,
        rule_id: str | None = None,
        step_excerpt: str | None = None,
        source: str = "sympy",
        quote: str | None = None,
    ) -> None:
        rubric = load_rubric()
        rule = rubric["_by_code"].get(code)
        evidence = _normalize_space(evidence)
        if not rule or not evidence:
            return
        step_index = None
        excerpt = step_excerpt or quote
        if excerpt:
            step_index = _find_step_index(self.steps, excerpt)
        existing = self.deductions.get(code)
        if existing:
            if evidence not in existing["evidence"]:
                existing["evidence"] = (
                    existing["evidence"] + " " + evidence
                ).strip()
            if existing.get("step_index") is None and step_index is not None:
                existing["step_index"] = step_index
            if rule_id and rule_id not in existing["rule_ids"]:
                existing["rule_ids"].append(rule_id)
            return
        self.deductions[code] = {
            "code": code,
            "label": rule.get("label", code),
            "points": float(rule.get("points", rubric.get("default_points", 0.25))),
            "evidence": evidence,
            "rule_id": rule_id,
            "rule_ids": list(rule.get("rule_ids", [])),
            "step_index": step_index,
            "step_excerpt": _normalize_space(excerpt or "")[:220] or None,
            "fix": rule.get("fix", ""),
            "source": source,
        }

    def review(self, note: str) -> None:
        text = _normalize_space(note)
        if text and text not in self.needs_review:
            self.needs_review.append(text)


def _check_domain(
    collector: _Collector, question: str, solution: str
) -> None:
    try:
        from math_constraints.checklist import has_domain_restriction

        needed = has_domain_restriction(question)
    except Exception:  # noqa: BLE001
        needed = False
    if not needed:
        return
    collector.machine_checks += 1
    if _mentions_domain_conditions(solution):
        return
    rule_id, kind = _domain_kind(question)
    collector.add(
        "thieu_dieu_kien_xac_dinh",
        f"Đề có {kind} nên phải ghi điều kiện xác định trước khi biến đổi, "
        "nhưng bài làm không ghi điều kiện.",
        rule_id=rule_id,
        step_excerpt=final_answer_text(solution) or None,
    )


def _check_parameter_boundary(
    collector: _Collector, question: str, solution: str
) -> None:
    try:
        from math_constraints.checklist import parameter_boundary_items

        items = parameter_boundary_items(question)
    except Exception:  # noqa: BLE001
        items = []
    messages = [
        str(item.get("message", "")).strip()
        for item in items
        if str(item.get("message", "")).strip()
    ]
    if not messages:
        return
    collector.machine_checks += 1
    if _mentions_a_zero(solution, question):
        return
    collector.add(
        "quen_truong_hop_a_bang_0",
        "Hệ số bậc hai chứa tham số nên phải xét riêng a = 0. " + messages[0],
        rule_id="ALG-01",
    )


def _check_roots(
    collector: _Collector,
    question: str,
    solution: str,
    roots: list[str],
) -> None:
    if not roots:
        return
    try:
        from math_constraints.checklist import has_domain_restriction

        has_domain = has_domain_restriction(question)
    except Exception:  # noqa: BLE001
        has_domain = False
    results = _run_sandbox("roots", {"question": question, "roots": roots})
    conclusion = final_answer_text(solution)
    failed_ids = {
        str(item.get("rule_id", ""))
        for item in results
        if str(item.get("status", "")).upper() == "FAIL"
    }
    checked = False
    for item in results:
        if str(item.get("status", "")).upper() != "FAIL":
            continue
        rule_id = str(item.get("rule_id", ""))
        message = str(item.get("message", "")).strip()
        if not message:
            continue
        # Mẫu thức bằng 0 kéo theo FAIL phụ (lũy thừa/log...): bỏ cho gọn,
        # cùng cách gom nhóm của checklist.
        if rule_id in {"DOM-03", "DOM-04", "DOM-08"} and "DOM-01" in failed_ids:
            continue
        checked = True
        collector.machine_checks += 1
        if rule_id in {"EXO-01", "EXO-03", "DOM-01", "DOM-02"}:
            code = "nghiem_ngoai_lai" if has_domain else "ket_qua_sai"
            if code == "ket_qua_sai":
                message = message.replace(" (nghiệm ngoại lai)", "")
        elif rule_id.startswith("DOM-"):
            code = "ket_qua_khong_hop_le"
        else:
            code = "ket_qua_sai"
        offending = item.get("offending_value")
        excerpt = None
        if isinstance(offending, str):
            for line in str(solution or "").splitlines():
                if offending and offending in line:
                    excerpt = line.strip()
                    break
        collector.add(
            code,
            message,
            rule_id=rule_id,
            step_excerpt=excerpt or conclusion or None,
        )
    if not checked and results:
        collector.machine_checks += 1


def _check_missing_roots(
    collector: _Collector, question: str, final_text: str
) -> None:
    if not final_text:
        return
    results = _run_sandbox(
        "missing_roots", {"question": question, "answer": final_text, "cmp": True}
    )
    for item in results:
        if str(item.get("status", "")).upper() != "FAIL":
            continue
        message = str(item.get("message", "")).strip()
        if not message:
            continue
        collector.machine_checks += 1
        collector.add(
            "ket_luan_thieu_nghiem",
            message,
            rule_id=str(item.get("rule_id", "CMP-01")),
            step_excerpt=final_text,
        )


def _check_answer(
    collector: _Collector, question: str, final_text: str
) -> None:
    if not final_text:
        return
    results = _run_sandbox("answer", {"question": question, "answer": final_text})
    for item in results:
        if str(item.get("status", "")).upper() != "FAIL":
            continue
        rule_id = str(item.get("rule_id", ""))
        message = str(item.get("message", "")).strip()
        if not message:
            continue
        collector.machine_checks += 1
        code = (
            "ket_qua_khong_hop_le"
            if rule_id.startswith("DOM-") or rule_id == "EXO-02"
            else "ket_qua_sai"
        )
        collector.add(
            code, message, rule_id=rule_id, step_excerpt=final_text
        )


def _check_true_answer(
    collector: _Collector, question: str, solution: str, roots: list[str]
) -> None:
    """So kết luận của học sinh với đáp án do SymPy giải (solver_first)."""

    reference = _true_answer(question)
    if reference is None:
        return
    collector.machine_checks += 1
    true_answer = str(reference.get("answer", "")).strip()
    conclusion = final_answer_text(solution)
    says_no_solution = bool(_NO_SOLUTION_RE.search(conclusion or solution))
    true_roots = _extract_roots(true_answer)
    student_roots = [_parse_expr(root) for root in roots]
    reference_roots = [_parse_expr(root) for root in true_roots]

    missing: list[str] = []
    for raw, parsed in zip(true_roots, reference_roots):
        if not _root_in_list(parsed, student_roots):
            missing.append(raw)

    if (
        missing
        and not says_no_solution
        and "ket_luan_thieu_nghiem" not in collector.deductions
    ):
        collector.add(
            "ket_luan_thieu_nghiem",
            f"SymPy giải phương trình ra {true_answer}; bài làm thiếu nghiệm: "
            + ", ".join(missing) + ".",
            rule_id="CMP-01",
            step_excerpt=conclusion or None,
        )

    extra: list[str] = []
    for raw, parsed in zip(roots, student_roots):
        if not _root_in_list(parsed, reference_roots):
            extra.append(raw)
    if extra and not says_no_solution:
        already = collector.deductions.get("nghiem_ngoai_lai") or collector.deductions.get(
            "ket_qua_sai"
        )
        if not already:
            collector.add(
                "ket_qua_sai",
                f"Nghiệm {', '.join(extra)} không nằm trong tập nghiệm đúng "
                f"(SymPy giải ra {true_answer}).",
                rule_id="EXO-01",
                step_excerpt=conclusion or None,
            )
        elif "ket_qua_sai" in collector.deductions and (
            f"SymPy giải phương trình ra {true_answer}"
            not in collector.deductions["ket_qua_sai"]["evidence"]
        ):
            # Bổ sung đáp án đúng của SymPy vào bằng chứng (kể cả khi EXO-01
            # đã trừ lỗi kết quả này trước đó).
            collector.add(
                "ket_qua_sai",
                f"SymPy giải phương trình ra {true_answer}.",
                rule_id="EXO-01",
            )

    if not roots and not says_no_solution and not conclusion:
        collector.review(
            "Chưa đọc được kết luận nghiệm từ bài làm; hãy ghi rõ \"Vậy x = ...\" để máy đối chiếu."
        )


def _check_solid_steps(
    collector: _Collector, question: str, solution: str
) -> None:
    """Kiểm tra bước tính SA/V trong bài hình chóp (STEP-10)."""

    results = _run_sandbox(
        "solid_steps", {"question": question, "solution": solution}
    )
    for item in results:
        status = str(item.get("status", "")).upper()
        if status == "UNKNOWN":
            continue
        collector.machine_checks += 1
        if status != "FAIL":
            continue
        message = str(item.get("message", "")).strip()
        if not message:
            continue
        rule_id = str(item.get("rule_id", "STEP-10"))
        if rule_id == "STEP-11":
            code = "thieu_buoc_trung_gian"
        elif rule_id in {"STEP-13", "STEP-14", "STEP-15"}:
            code = "ket_qua_sai"
        elif message.startswith("Bước tính thể tích sai") or (
            rule_id == "STEP-12" and "đường sinh" not in message
        ):
            code = "ket_qua_sai"
        else:
            code = "buoc_bien_doi_sai"
        offending = item.get("offending_value")
        excerpt = None
        if isinstance(offending, str) and offending:
            text = str(solution or "")
            position = text.find(offending)
            if position >= 0:
                start = max(
                    text.rfind("\n", 0, position),
                    text.rfind(". ", 0, position),
                ) + 1
                end = position + len(offending)
                stop = text.find(".", end)
                if stop >= 0:
                    end = stop + 1
                excerpt = text[start:end].strip()
        collector.add(
            code,
            message,
            rule_id=rule_id,
            step_excerpt=excerpt or None,
        )


def _check_steps(
    collector: _Collector, solution: str
) -> None:
    steps = collector.steps
    if not steps:
        return
    # Chỉ đưa các dòng toán (có dấu =, bất đẳng thức, căn, phân số) vào step_verifier.
    math_lines = [
        line.strip()
        for line in str(solution or "").splitlines()
        if line.strip()
        and re.search(r"[=<>≤≥≠]|\\frac|\\sqrt|\^", line)
    ]
    if len(math_lines) < 2:
        return
    collector.machine_checks += 1
    results = _run_sandbox(
        "steps", {"solution": "\n".join(math_lines), "variable": None}
    )
    for item in results:
        if str(item.get("status", "")).upper() != "FAIL":
            continue
        rule_id = str(item.get("rule_id", ""))
        message = str(item.get("message", "")).strip()
        if not message:
            continue
        offending = item.get("offending_value")
        excerpt = None
        if isinstance(offending, dict):
            excerpt = str(offending.get("next") or offending.get("prev") or "")
        collector.add(
            "buoc_bien_doi_sai",
            message,
            rule_id=rule_id,
            step_excerpt=excerpt or None,
        )


# ---------------------------------------------------------------------------
# Lớp AI (trình bày) — không được tự cho điểm
# ---------------------------------------------------------------------------


def _extract_json(text: str) -> dict[str, Any] | None:
    raw = str(text or "").strip()
    if not raw:
        return None
    raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.IGNORECASE | re.DOTALL)
    start = raw.find("{")
    end = raw.rfind("}")
    if start == -1 or end <= start:
        return None
    try:
        data = json.loads(raw[start : end + 1])
    except Exception:  # noqa: BLE001
        return None
    return data if isinstance(data, dict) else None


def _ai_review(
    collector: _Collector, question: str, solution: str
) -> dict[str, Any]:
    """Gọi LLM tách bước + chỉ lỗi nghi vấn. Trả thông tin để gộp vào kết quả."""

    info: dict[str, Any] = {"used": False, "note": "", "provider": None, "model": None, "step_notes": []}
    if not _ai_enabled():
        info["note"] = (
            "Phần nhận xét cách trình bày bằng AI đang tắt, không ảnh hưởng điểm."
        )
        return info
    rubric_codes = ", ".join(rule["code"] for rule in load_rubric()["rules"])
    prompt = (
        "Bạn là giáo viên chấm bài toán. Chỉ tách lời giải học sinh thành các bước và "
        "chỉ ra bước nghi vấn — KHÔNG tự cho điểm, KHÔNG bịa lỗi.\n\n"
        f"Đề bài: {question}\n\nLời giải học sinh:\n{solution}\n\n"
        "Trả về JSON đúng định dạng:\n"
        '{"issues":[{"code":"<mã luật>","quote":"<trích nguyên văn một đoạn trong bài làm>",'
        '"explanation":"<giải thích ngắn>"}],"steps":[{"index":1,"verdict":"ok|warning","note":"..."}]}\n'
        f"Mã luật hợp lệ: {rubric_codes}.\n"
        "Nếu không chắc chắn thì để issues rỗng. quote phải chép đúng từng chữ từ bài làm."
    )
    try:
        from app.core.engine import quick_text

        result = quick_text(
            prompt,
            system="Bạn chấm lỗi trình bày toán học trung thực, chỉ trích dẫn nguyên văn.",
            temperature=0.0,
            max_tokens=700,
            use_cache=True,
        )
    except Exception as error:  # noqa: BLE001
        info["note"] = f"Không gọi được lớp AI: {error}"
        return info
    if result.get("error") or not result.get("text"):
        info["note"] = "Lớp AI không phản hồi; chỉ dùng bằng chứng SymPy/math_constraints."
        return info
    data = _extract_json(result.get("text", ""))
    if data is None:
        info["note"] = "Lớp AI trả về không đúng định dạng JSON; bỏ qua lớp AI."
        return info

    info["used"] = True
    info["provider"] = result.get("provider")
    info["model"] = result.get("model")
    rubric = load_rubric()
    haystack = _normalize_for_match(solution)
    rejected = 0
    for issue in data.get("issues") or []:
        if not isinstance(issue, dict):
            continue
        code = str(issue.get("code") or "").strip()
        quote = _normalize_for_match(str(issue.get("quote") or ""))
        explanation = _normalize_space(str(issue.get("explanation") or ""))
        if code not in rubric["_by_code"] or len(quote) < 3:
            rejected += 1
            continue
        if quote not in haystack:
            # Không trích đúng nguyên văn bài làm -> không được trừ điểm.
            rejected += 1
            continue
        collector.add(
            code,
            f"AI chỉ ra: \"{issue.get('quote', '').strip()}\" — {explanation}".strip(),
            rule_id="AI",
            source="ai",
            quote=str(issue.get("quote") or "").strip(),
        )
    for step in data.get("steps") or []:
        if not isinstance(step, dict):
            continue
        try:
            index = int(step.get("index"))
        except (TypeError, ValueError):
            continue
        note = _normalize_space(str(step.get("note") or ""))
        verdict = str(step.get("verdict") or "").strip().lower()
        if verdict in {"warning", "unknown", "ok"} and note:
            info["step_notes"].append(
                {"index": index, "verdict": verdict, "note": note[:200]}
            )
    if rejected:
        info["note"] = (
            f"Đã bỏ {rejected} góp ý AI vì mã lỗi sai hoặc trích dẫn không có nguyên văn trong bài làm."
        )
    return info


# ---------------------------------------------------------------------------
# Hàm chấm chính
# ---------------------------------------------------------------------------


def _safe_step_excerpt(text: str, limit: int = 400) -> str:
    """Cắt gọn nội dung bước nhưng không làm đứt đôi công thức ``$...$``.

    Cắt giữa công thức làm giao diện không render được và hiện chữ LaTeX thô.
    """

    norm = _normalize_space(text)
    norm = re.sub(r"^(?:bước|step)\s*\d+\s*[:.)-]?\s*", "", norm, flags=re.IGNORECASE)
    if len(norm) <= limit:
        return norm
    cut = norm[:limit]
    if cut.count("$$") % 2 == 1:
        cut = cut[: cut.rfind("$$")]
    elif cut.count("$") % 2 == 1:
        cut = cut[: cut.rfind("$")]
    return cut.rstrip() + "…"


def _step_status(
    steps: list[dict[str, Any]],
    deductions: list[dict[str, Any]],
    ai_step_notes: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    ai_by_index: dict[int, dict[str, Any]] = {}
    for note in ai_step_notes:
        ai_by_index[note["index"]] = note
    status: list[dict[str, Any]] = []
    for step in steps:
        index = step["index"]
        related = [
            item
            for item in deductions
            if item.get("step_index") == index and item.get("source") != "ai"
        ]
        verdict = "ok"
        note_text = ""
        if related:
            verdict = "warning"
            note_text = "; ".join(item["label"] for item in related)
        elif index in ai_by_index:
            ai_note = ai_by_index[index]
            verdict = ai_note.get("verdict", "ok")
            note_text = ai_note.get("note", "")
        status.append(
            {
                "index": index,
                "excerpt": _safe_step_excerpt(step["text"]),
                "verdict": verdict,
                "note": note_text,
            }
        )
    return status


def grade_exam(
    question: str,
    student_solution: str,
    *,
    grade: str = "lop10",
    subject: str | None = None,
    allow_ai: bool | None = None,
) -> dict[str, Any]:
    """Chấm bài làm tự luận. Trả điểm thang 10 + danh sách lỗi trừ điểm có bằng chứng."""

    rubric = load_rubric()
    max_score = float(rubric.get("max_score", 10))
    question = str(question or "").strip()
    solution = str(student_solution or "").strip()
    grade_key = (str(grade or "lop10").strip().lower() or "lop10")
    if grade_key not in rubric.get("grades", {}):
        grade_key = "lop10"

    if not question or not solution:
        raise ValueError("Thiếu đề bài hoặc bài làm.")

    steps = split_steps(solution)
    collector = _Collector(steps)
    conclusion = final_answer_text(solution)
    conclusion_clean = _strip_conclusion_prefix(conclusion)
    roots = _extract_roots(conclusion_clean) or _extract_roots(solution)

    _check_domain(collector, question, solution)
    _check_parameter_boundary(collector, question, solution)
    _check_roots(collector, question, solution, roots)
    _check_missing_roots(collector, question, conclusion)
    _check_answer(collector, question, conclusion)
    _check_true_answer(collector, question, solution, roots)
    _check_steps(collector, solution)
    _check_solid_steps(collector, question, solution)

    ai_info = (
        _ai_review(collector, question, solution)
        if (allow_ai is None or allow_ai)
        else {"used": False, "note": "", "provider": None, "model": None, "step_notes": []}
    )

    # Quy tắc "Sai trên, dưới bỏ": đã có lỗi biến đổi ở bước trên thì không
    # trừ thêm lỗi kết luận/kết quả phía dưới (tránh trừ 2-3 lần cùng nguyên nhân).
    if "buoc_bien_doi_sai" in collector.deductions:
        for downstream in (
            "ket_qua_sai",
            "ket_luan_thieu_nghiem",
            "nghiem_ngoai_lai",
            "ket_qua_khong_hop_le",
        ):
            collector.deductions.pop(downstream, None)

    # Lọc luật trừ điểm theo lớp (lop10 / thpt) rồi sắp theo thứ tự rubric.
    deductions = [
        item
        for item in collector.deductions.values()
        if grade_key in (rubric["_by_code"].get(item["code"], {}).get("grades") or [grade_key])
    ]
    deductions.sort(key=lambda item: rubric["_order"].get(item["code"], 999))
    total_deduction = round(sum(float(item["points"]) for item in deductions), 2)
    score = round(max(0.0, max_score - total_deduction), 2)

    step_status = _step_status(steps, deductions, ai_info.get("step_notes") or [])

    evidence_types = sum(
        1
        for item in deductions
        if item.get("source") == "sympy"
    )
    graded = bool(collector.machine_checks or deductions)
    if not graded:
        score = 0.0
        total_deduction = 0.0
        confidence = "low"
        collector.review(
            "Chưa chấm được: hệ thống chưa có luật kiểm tra cho dạng đề này. Hãy kiểm tra thủ công."
        )
    elif collector.needs_review:
        confidence = "low"
    elif not roots and not collector.machine_checks:
        confidence = "low"
        collector.review(
            "Chưa có đủ dữ kiện để máy đối chiếu (không bóc được nghiệm hoặc bài không phải phương trình chuẩn)."
        )
    elif not steps:
        confidence = "medium"
    else:
        confidence = "high"

    if not graded:
        summary = "Chưa chấm được: hệ thống chưa có luật kiểm tra cho dạng đề này."
    elif not deductions:
        summary = "Không phát hiện lỗi mất điểm."
    else:
        summary = f"Có {len(deductions)} lỗi bị trừ {total_deduction:g} điểm."

    return {
        "score": score,
        "max_score": max_score,
        "graded": graded,
        "total_deduction": total_deduction,
        "deductions": deductions,
        "step_status": step_status,
        "summary": summary,
        "confidence": confidence,
        "needs_review": collector.needs_review,
        "machine_checks": collector.machine_checks,
        "evidence_count": evidence_types,
        "grade": grade_key,
        "subject": subject,
        "ai_used": bool(ai_info.get("used")),
        "ai_note": ai_info.get("note", ""),
        "ai_provider": ai_info.get("provider"),
        "ai_model": ai_info.get("model"),
        "rubric_version": rubric.get("version", 1),
    }
