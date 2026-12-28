"""Checklist kiểm chứng 4 nhóm cho lời giải hiển thị trên giao diện.

Mỗi nhóm gom các kết quả của ``math_constraints`` theo đúng câu học sinh thấy:

- ``dieu_kien_xac_dinh``: DOM-01..04, DOM-08 (mẫu, căn, log, tan/cot, lũy thừa);
- ``nghiem_ngoai_lai``: EXO-01..03 (thử lại nghiệm vào phương trình gốc);
- ``bien_tham_so``: ALG-01 (Δ, a = 0) và phần xét riêng biên ``a = 0``;
- ``buoc_bien_doi``: STEP-01..04, CONS-01 (tương đương giữa các bước).

Trạng thái mỗi nhóm:

- ``pass``: có ít nhất một luật PASS và không có FAIL;
- ``fail``: có ít nhất một luật FAIL;
- ``unknown``: có luật nhưng chưa kết luận được, hoặc chưa chạy được;
- ``na``: không áp dụng cho bài này (đề không có phần liên quan).

Nguyên tắc: **không hiện dấu đạt giả**. Nhóm không có bằng chứng thì để
``unknown`` hoặc ``na``; mọi lỗi nội bộ đều bị nuốt để không làm hỏng việc giải.
"""

from __future__ import annotations

import re
from typing import Any, Iterable, Sequence

GROUP_SPECS: tuple[tuple[str, str, str], ...] = (
    ("dieu_kien_xac_dinh", "Điều kiện xác định", "Đã kiểm tra điều kiện xác định"),
    (
        "nghiem_ngoai_lai",
        "Nghiệm ngoại lai",
        "Đã thử lại nghiệm gốc (loại bỏ nghiệm ngoại lai)",
    ),
    ("bien_tham_so", "Biên tham số (a = 0)", "Đã kiểm tra biên tham số (a = 0)"),
    ("buoc_bien_doi", "Tương đương từng bước", "Đã kiểm tra tương đương từng bước"),
)

_DOMAIN_RULES = {"DOM-01", "DOM-02", "DOM-03", "DOM-04", "DOM-08"}
_EXTRANEOUS_RULES = {"EXO-01", "EXO-03"}
_EXTRANEOUS_EXTRA = {"ROOT-00", "VAR-00", "CTX-00", "SYS-00"}
_PARAM_RULES = {"ALG-01"}
_STEP_RULES = {"STEP-01", "STEP-02", "STEP-03", "STEP-04", "CONS-01"}

_NO_SOLUTION_RE = re.compile(
    r"vô\s*nghiệm|vo\s*nghiem|no\s+solution|empty\s+set|∅", re.IGNORECASE
)
_ROOT_SPLIT_RE = re.compile(
    r"\s*(?:;|\n|,|\bhoặc\b|\bhay\b|\bvà\b|\bor\b|\band\b)\s*", re.IGNORECASE
)
_VAR_PREFIX_RE = re.compile(
    r"^[a-zA-Z](?:_\{?[A-Za-z0-9,]+\}?)?\s*=\s*"
)
_MAX_DETAIL = 260


# ---------------------------------------------------------------------------
# Chuẩn hoá dữ liệu
# ---------------------------------------------------------------------------


def _normalize_item(item: Any) -> dict | None:
    """Đưa ``ConstraintResult`` hoặc dict về dạng thống nhất (status thường)."""

    if isinstance(item, dict):
        rule_id = str(item.get("rule_id") or "").strip()
        raw_status = item.get("status", "UNKNOWN")
        message = str(item.get("message") or "").strip()
        source = str(item.get("source") or "").strip()
    else:
        rule_id = str(getattr(item, "rule_id", "") or "").strip()
        raw_status = getattr(item, "status", "UNKNOWN")
        message = str(getattr(item, "message", "") or "").strip()
        source = str(getattr(item, "source", "") or "").strip()
    if not rule_id:
        return None
    status = str(getattr(raw_status, "value", raw_status) or "UNKNOWN").strip().lower()
    if status not in {"pass", "fail", "unknown"}:
        status = "unknown"
    payload = {"rule_id": rule_id, "status": status, "message": message}
    if source:
        payload["source"] = source
    return payload


def _normalize_results(items: Iterable[Any] | None) -> list[dict]:
    results: list[dict] = []
    seen: set[tuple[str, str, str]] = set()
    for item in items or []:
        normalized = _normalize_item(item)
        if normalized is None:
            continue
        key = (normalized["rule_id"], normalized["status"], normalized["message"])
        if key in seen:
            continue
        seen.add(key)
        results.append(normalized)
    return results


def _truncate(text: str) -> str:
    text = re.sub(r"\s+", " ", str(text or "")).strip()
    if len(text) <= _MAX_DETAIL:
        return text
    return text[: _MAX_DETAIL - 1].rstrip() + "…"


# ---------------------------------------------------------------------------
# Trích nghiệm từ đáp án và nhận dạng dạng đề
# ---------------------------------------------------------------------------


def _read_braced(text: str, start: int) -> tuple[str, int]:
    """Đọc nội dung trong cặp ngoặc nhọn đầu tiên từ vị trí ``start`` (ký tự ``{``)."""

    if start >= len(text) or text[start] != "{":
        return "", start
    depth = 0
    for index in range(start, len(text)):
        char = text[index]
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return text[start + 1 : index], index + 1
    return "", start


def has_domain_restriction(question: str) -> bool:
    """Đề có biểu thức cần điều kiện xác định không (căn, phân thức, log, tan/cot)."""

    text = str(question or "").lower().replace("\\left", "").replace("\\right", "")
    if any(
        token in text
        for token in ("\\sqrt", "sqrt(", "\\ln", "\\log", "\\tan", "\\cot")
    ):
        return True
    if re.search(r"(?<![a-z])(?:ln|log|tan|cot)\s*\(", text):
        return True
    # \frac{tử}{mẫu}` với mẫu chứa chữ cái (ẩn)
    for match in re.finditer(r"\\(?:d?frac)\s*\{", text):
        index = match.end() - 1
        numerator, index = _read_braced(text, index)
        if not numerator:
            continue
        while index < len(text) and text[index].isspace():
            index += 1
        denominator, _ = _read_braced(text, index)
        cleaned = re.sub(r"\\[a-z]+", "", denominator or "")
        if re.search(r"[a-z]", cleaned):
            return True
    # x/2 hoặc 1/x dạng gạch chéo: chỉ tính khi mẫu có chữ cái
    if re.search(r"[/÷]\s*\(?\s*[a-z]", re.sub(r"\\[a-z]+", "", text)):
        return True
    return False


def _strip_wrapping(text: str) -> str:
    """Bỏ ngoặc/``$`` bao ngoài nhưng giữ cặp ngoặc cân bằng bên trong (``\\frac{..}{..}``)."""

    value = str(text or "").strip().strip("$ ").strip()
    pairs = {"{": "}", "[": "]", "(": ")"}
    for opening, closing in pairs.items():
        while value.startswith(opening) and value.count(opening) > value.count(closing):
            value = value[1:].strip()
        while value.endswith(closing) and value.count(closing) > value.count(opening):
            value = value[:-1].strip()
        if (
            value.startswith(opening)
            and value.endswith(closing)
            and value.count(opening) == value.count(closing)
            and opening == "{"
        ):
            value = value[1:-1].strip()
    return value


def extract_roots_from_answer(answer: str, *, limit: int = 6) -> list[str]:
    """Trích danh sách nghiệm từ đáp án cuối (chữ, LaTeX hoặc tiếng Việt)."""

    text = str(answer or "").strip()
    if not text or _NO_SOLUTION_RE.search(text):
        return []
    boxed = re.findall(r"\\boxed\s*\{([^{}]*(?:\{[^{}]*\}[^{}]*)*)\}", text)
    if boxed:
        text = " ".join(boxed)
    text = text.replace("$$", " ").replace("$", " ").strip()
    text = re.sub(
        r"^(?:vậy|do đó|suy ra|kết luận|nghiệm(?: của phương trình)?(?: là)?)\s*[: ]*",
        "",
        text,
        flags=re.IGNORECASE,
    )
    text = text.strip().rstrip(". ")
    roots: list[str] = []
    for raw in _ROOT_SPLIT_RE.split(text):
        part = _strip_wrapping(raw)
        part = _VAR_PREFIX_RE.sub("", part)
        part = _strip_wrapping(part).rstrip(".").strip()
        if not part or len(part) > 80:
            continue
        if _NO_SOLUTION_RE.search(part):
            continue
        if any(op in part for op in ("<", ">", "≤", "≥", "≠", "=")):
            continue
        probe = re.sub(
            r"\\(?:d?frac|sqrt|sin|cos|tan|cot|log|ln|pi|left|right)\b|\b(?:sqrt|sin|cos|tan|cot|log|ln|pi)\b",
            "",
            part,
            flags=re.IGNORECASE,
        )
        if re.search(r"[A-Za-zÀ-ỹ]{2,}", probe.replace("{", "").replace("}", "")):
            continue
        if part not in roots:
            roots.append(part)
        if len(roots) >= limit:
            break
    return roots


def solution_to_text(solution: Any) -> str:
    """Gom các dòng toán của lời giải thành văn bản cho ``check_solution_steps``."""

    if not solution:
        return ""
    if isinstance(solution, str):
        return solution
    if not isinstance(solution, dict):
        return ""
    lines: list[str] = []
    steps = solution.get("steps") or []
    if isinstance(steps, list):
        for step in steps:
            if not isinstance(step, dict):
                continue
            for line in step.get("math") or []:
                text = str(line or "").strip()
                if text:
                    lines.append(text)
    return "\n".join(lines)


def solution_all_text(solution: Any) -> str:
    """Gom toàn bộ chữ và toán của lời giải để kiểm tra có xét ``a = 0`` không."""

    if not solution:
        return ""
    if isinstance(solution, str):
        return solution
    if not isinstance(solution, dict):
        return ""
    parts: list[str] = []
    for key in ("title", "topic_label", "conclusion"):
        value = solution.get(key)
        if isinstance(value, str) and value.strip():
            parts.append(value)
    steps = solution.get("steps") or []
    if isinstance(steps, list):
        for step in steps:
            if not isinstance(step, dict):
                continue
            for key in ("title", "body", "concept"):
                value = step.get(key)
                if isinstance(value, str) and value.strip():
                    parts.append(value)
            for key in ("math", "hints", "emphasis"):
                for item in step.get(key) or []:
                    if isinstance(item, str) and item.strip():
                        parts.append(item)
            if isinstance(step.get("warning"), str) and step["warning"].strip():
                parts.append(step["warning"])
    shortcuts = solution.get("shortcuts")
    if isinstance(shortcuts, list):
        parts.extend(str(item) for item in shortcuts if str(item or "").strip())
    return "\n".join(parts)


_A_ZERO_MENTION_RE = re.compile(
    r"\ba\b[^.;\n]{0,24}(?<![≠!<>])=\s*0(?![\d.])"
    r"|\ba\s*(?:bằng|bang)\s*0\b"
    r"|hệ\s*số\s*(?:bậc\s*hai\s*)?(?:a\s*)?(?:bằng|bang|=)\s*0(?![\d.])"
    r"|bậc\s*nhất"
    r"|không\s*(?:còn\s*|phải\s*)?là\s*phương\s*trình\s*bậc\s*hai",
    re.IGNORECASE,
)


def _normalize_boundary_text(text: str) -> str:
    value = str(text or "").lower()
    value = value.replace("\\left", " ").replace("\\right", " ").replace("$", " ")
    value = value.replace("\\neq", "≠").replace("\\ne", "≠")
    value = value.replace("\\cdot", " ").replace("\\,", " ").replace("\\;", " ")
    value = value.replace("−", "-").replace("–", "-")
    value = value.replace("{", " ").replace("}", " ")
    return re.sub(r"\s+", " ", value).strip()


def mentions_parameter_boundary(text: str, question: str = "") -> bool:
    """Bài làm/lời giải có nêu việc xét riêng ``a = 0`` (hoặc giá trị m làm a = 0) không."""

    normalized = _normalize_boundary_text(text)
    if not normalized:
        return False
    if _A_ZERO_MENTION_RE.search(normalized):
        return True
    if question:
        for item in parameter_boundary_items(question):
            for value in item.get("values") or []:
                escaped = re.escape(str(value))
                if re.search(
                    rf"(?:xét|xet|với|voi|nếu|neu|khi|thay|tại|tai)\s*(?:m\s*=\s*)?{escaped}(?![\d./])",
                    normalized,
                ):
                    return True
                if re.search(
                    rf"a\s*=\s*0[^.;\n]{{0,30}}m\s*=\s*{escaped}(?![\d.])",
                    normalized,
                ):
                    return True
    return False


# ---------------------------------------------------------------------------
# Xét riêng biên tham số a = 0
# ---------------------------------------------------------------------------


def _extract_parameter_equations(question: str) -> list[tuple[Any, Any]]:
    """Tách phương trình chính xác, tránh dán chữ ``m`` trong câu lệnh vào hệ số."""

    try:
        from ai_engine.steps.parameter import extract_math_equations

        pairs = extract_math_equations(question)
        if pairs:
            return pairs
    except Exception:  # noqa: BLE001
        pass
    try:
        from .parser import extract_equations

        return extract_equations(question or "")
    except Exception:  # noqa: BLE001
        return []


def parameter_boundary_items(question: str) -> list[dict]:
    """Xét riêng trường hợp hệ số bậc hai ``a = 0`` khi ``a`` chứa tham số ``m``."""

    try:
        import sympy as sp
    except Exception:  # noqa: BLE001
        return []
    equations = _extract_parameter_equations(question or "")
    if not equations:
        return []
    for left, right in equations:
        try:
            expression = sp.expand(left - right)
        except Exception:  # noqa: BLE001
            continue
        symbols_by_name = {symbol.name: symbol for symbol in expression.free_symbols}
        if "m" not in symbols_by_name or "x" not in symbols_by_name:
            continue
        x = symbols_by_name["x"]
        m = symbols_by_name["m"]
        try:
            poly = sp.Poly(expression, x)
        except Exception:  # noqa: BLE001
            continue
        if poly.degree() != 2:
            continue
        a_expr, b_expr, c_expr = poly.nth(2), poly.nth(1), poly.nth(0)
        if m not in a_expr.free_symbols:
            continue
        try:
            raw_values = sp.solve(sp.Eq(a_expr, 0), m)
        except Exception:  # noqa: BLE001
            raw_values = []
        if not isinstance(raw_values, list):
            raw_values = [raw_values]
        m_values: list[Any] = []
        seen_values: set[str] = set()
        for value in raw_values:
            try:
                if getattr(value, "is_real", None) is False:
                    continue
                simplified = sp.simplify(value)
                numeric = complex(sp.N(simplified))
                if abs(numeric.imag) > 1e-9:
                    continue
            except Exception:  # noqa: BLE001
                continue
            key = sp.sstr(simplified)
            if key not in seen_values:
                seen_values.add(key)
                m_values.append(simplified)
        notes: list[str] = []
        values: list[str] = []
        for value in m_values:
            try:
                b0 = sp.simplify(b_expr.subs(m, value))
                c0 = sp.simplify(c_expr.subs(m, value))
            except Exception:  # noqa: BLE001
                continue
            value_text = sp.sstr(value)
            if b0 == 0 and c0 == 0:
                note = (
                    f"m = {value_text} thì a = 0 và b = c = 0: phương trình "
                    "nghiệm đúng với mọi x, cần xét riêng."
                )
            elif b0 == 0:
                note = (
                    f"m = {value_text} thì a = 0 và b = 0: phương trình "
                    "không còn nghiệm duy nhất, cần xét riêng."
                )
            else:
                try:
                    sign = "+" if float(c0) >= 0 else "-"
                except Exception:  # noqa: BLE001
                    sign = "+"
                note = (
                    f"m = {value_text} thì a = 0: phương trình trở thành bậc nhất "
                    f"{sp.sstr(b0)}x {sign} {sp.sstr(abs(c0))} = 0, cần xét riêng."
                )
            notes.append(note)
            values.append(value_text)
        if not notes:
            continue
        return [
            {
                "rule_id": "ALG-01",
                "status": "pass",
                "message": " ".join(notes),
                "source": "checklist",
                "values": values,
            }
        ]
    return []


# ---------------------------------------------------------------------------
# Thu thập bằng chứng còn thiếu và dựng checklist
# ---------------------------------------------------------------------------


def _run_sandbox(kind: str, payload: dict, timeout: float = 1.5) -> list[dict]:
    try:
        from . import sandbox

        data = sandbox.run_with_budget(kind, payload, timeout=timeout)
    except Exception:  # noqa: BLE001 - sandbox lỗi/vượt ngân sách thì bỏ qua
        return []
    if not isinstance(data, list):
        return []
    return _normalize_results(data)


def _collect_missing_evidence(
    question: str,
    answer: str,
    solution_text: str,
    existing: Sequence[dict],
) -> list[dict]:
    added: list[dict] = []

    def _add(items: Iterable[dict]) -> None:
        seen = {
            (item["rule_id"], item["status"], item["message"])
            for item in list(existing) + added
        }
        for item in items:
            key = (item["rule_id"], item["status"], item["message"])
            if key not in seen:
                added.append(item)
                seen.add(key)

    has_root_rules = any(
        item["rule_id"] in _DOMAIN_RULES
        or item["rule_id"] == "EXO-01"
        or item["rule_id"].startswith("ROOT-")
        or item["rule_id"] in {"CTX-00", "SYS-00", "VAR-00"}
        for item in existing
    )
    roots = extract_roots_from_answer(answer)
    if roots and not has_root_rules:
        _add(_run_sandbox("roots", {"question": question, "roots": roots}))

    has_answer_rules = any(
        item["rule_id"] in _DOMAIN_RULES
        or item["rule_id"] in _EXTRANEOUS_RULES
        or item["rule_id"].startswith(("DOM-", "EXO-"))
        for item in existing
    )
    if answer and not has_answer_rules:
        _add(_run_sandbox("answer", {"question": question, "answer": answer}))

    has_step_rules = any(
        item["rule_id"] in _STEP_RULES or item["rule_id"].startswith("STEP")
        for item in existing
    )
    if solution_text.strip() and not has_step_rules:
        _add(
            _run_sandbox(
                "steps", {"solution": solution_text, "variable": None}
            )
        )
    return added


def _root_latex_map(answer: str) -> dict[str, str]:
    """Các nghiệm dạng phi-LaTeX (``sqrt(5)/2 + 7/2``) → ``$...$`` LaTeX."""

    mapping: dict[str, str] = {}
    for raw in extract_roots_from_answer(answer):
        if len(raw) < 2 or not re.search(r"sqrt|\\|/|\^|_", raw):
            continue
        try:
            import sympy as sp

            from .parser import parse_root

            expr = parse_root(raw)
            if expr is None:
                continue
            latex = sp.latex(expr)
        except Exception:  # noqa: BLE001
            continue
        if latex and latex != raw:
            mapping[raw] = f"${latex}$"
    return mapping


def _pretty_math_text(text: str, mapping: dict[str, str]) -> str:
    if not text or not mapping:
        return text
    result = text
    for raw, latex in sorted(mapping.items(), key=lambda item: -len(item[0])):
        result = result.replace(raw, latex)
    return result


def _aggregate(items: Sequence[dict]) -> str:
    if any(item["status"] == "fail" for item in items):
        return "fail"
    if any(item["status"] == "pass" for item in items):
        return "pass"
    return "unknown"


def _detail_for(items: Sequence[dict], status: str) -> str:
    if status == "fail":
        messages = [item["message"] for item in items if item["status"] == "fail"]
    elif status == "pass":
        messages = [item["message"] for item in items if item["status"] == "pass"]
    else:
        messages = [item["message"] for item in items if item["message"]]
    unique: list[str] = []
    for message in messages:
        text = str(message or "").strip()
        if text and text not in unique:
            unique.append(text)
    return _truncate(" ".join(unique[:2]))


def _build_group(
    key: str,
    name: str,
    label: str,
    items: Sequence[dict],
    *,
    fallback_status: str,
    fallback_detail: str,
) -> dict:
    items = list(items)
    if not items:
        status, detail = fallback_status, fallback_detail
    else:
        status = _aggregate(items)
        detail = _detail_for(items, status)
        if not detail:
            detail = fallback_detail
    return {
        "key": key,
        "name": name,
        "label": label,
        "status": status,
        "detail": detail,
        "items": items,
    }


def build_checklist(
    question: str,
    answer: str = "",
    solution: Any = "",
    constraint_results: Iterable[Any] | None = None,
) -> list[dict]:
    """Dựng checklist 4 nhóm từ các kết quả ràng buộc đã có (thuần gom nhóm)."""

    results = _normalize_results(constraint_results)
    solution_text = solution_to_text(solution)
    spec_by_key = {key: (name, label) for key, name, label in GROUP_SPECS}
    groups: list[dict] = []

    # 1) Điều kiện xác định
    dom_items = [item for item in results if item["rule_id"] in _DOMAIN_RULES]
    if any(
        item["rule_id"] == "DOM-01" and item["status"] == "fail"
        for item in dom_items
    ):
        # Mẫu thức bằng 0 kéo theo các FAIL phụ (lũy thừa, log...): bỏ cho gọn.
        dom_items = [
            item
            for item in dom_items
            if not (
                item["rule_id"] in {"DOM-03", "DOM-04", "DOM-08"}
                and item["status"] == "fail"
            )
        ]
    name, label = spec_by_key["dieu_kien_xac_dinh"]
    if not dom_items and has_domain_restriction(question):
        groups.append(
            _build_group(
                "dieu_kien_xac_dinh",
                name,
                label,
                dom_items,
                fallback_status="unknown",
                fallback_detail="Chưa kiểm tra được điều kiện xác định cho bài này.",
            )
        )
    elif not dom_items:
        groups.append(
            _build_group(
                "dieu_kien_xac_dinh",
                name,
                label,
                dom_items,
                fallback_status="na",
                fallback_detail=(
                    "Không áp dụng: đề không có căn, phân thức, lôgarit hay tan/cot."
                ),
            )
        )
    else:
        groups.append(
            _build_group(
                "dieu_kien_xac_dinh",
                name,
                label,
                dom_items,
                fallback_status="unknown",
                fallback_detail="Chưa kiểm tra được điều kiện xác định cho bài này.",
            )
        )

    # 2) Nghiệm ngoại lai (thử lại nghiệm gốc)
    exo_items = [
        item
        for item in results
        if item["rule_id"] in _EXTRANEOUS_RULES
        or item["rule_id"] in _EXTRANEOUS_EXTRA
    ]
    name, label = spec_by_key["nghiem_ngoai_lai"]
    dom_failed = groups[0]["status"] == "fail"
    groups.append(
        _build_group(
            "nghiem_ngoai_lai",
            name,
            label,
            exo_items,
            fallback_status="na",
            fallback_detail=(
                "Không áp dụng: nghiệm đã bị loại vì không thỏa điều kiện xác định."
                if dom_failed
                else "Không áp dụng: không có nghiệm nào cần thử lại vào phương trình gốc."
            ),
        )
    )

    # 3) Biên tham số (a = 0)
    param_items = [item for item in results if item["rule_id"] in _PARAM_RULES]
    boundary_items = parameter_boundary_items(question)
    if boundary_items:
        solution_full = solution_all_text(solution)
        already_failed = any(item["status"] == "fail" for item in param_items)
        if (
            not already_failed
            and solution_full.strip()
            and not mentions_parameter_boundary(solution_full, question)
        ):
            # Lời giải có nội dung nhưng không xét trường hợp a = 0: cảnh báo rõ
            # thay vì hiện dấu đạt giả cho nhóm biên tham số.
            message = " ".join(
                str(item.get("message") or "").strip()
                for item in boundary_items
                if str(item.get("message") or "").strip()
            )
            param_items = [
                {
                    "rule_id": "ALG-01",
                    "status": "fail",
                    "message": ("Chưa xét trường hợp a = 0. " + message).strip(),
                    "source": "checklist",
                }
            ]
        elif not param_items:
            param_items = boundary_items
    name, label = spec_by_key["bien_tham_so"]
    groups.append(
        _build_group(
            "bien_tham_so",
            name,
            label,
            param_items,
            fallback_status="na",
            fallback_detail="Không áp dụng: hệ số bậc hai không chứa tham số (hoặc đề không phải phương trình bậc hai).",
        )
    )

    # 4) Tương đương từng bước
    step_items = [
        item
        for item in results
        if item["rule_id"] in _STEP_RULES or item["rule_id"].startswith("STEP")
    ]
    name, label = spec_by_key["buoc_bien_doi"]
    if not step_items and solution_text.strip():
        groups.append(
            _build_group(
                "buoc_bien_doi",
                name,
                label,
                step_items,
                fallback_status="unknown",
                fallback_detail="Chưa kiểm tra được tính tương đương từng bước.",
            )
        )
    else:
        groups.append(
            _build_group(
                "buoc_bien_doi",
                name,
                label,
                step_items,
                fallback_status="na",
                fallback_detail="Không áp dụng: chưa có chuỗi bước biến đổi để kiểm tra.",
            )
        )

    # Đổi nghiệm kiểu SymPy trong lời nhắn sang LaTeX để giao diện render bằng
    # KaTeX (tránh hiện chữ \"sqrt(5)/2 + 7/2\" thô).
    latex_map = _root_latex_map(answer)
    if latex_map:
        for group in groups:
            group["detail"] = _pretty_math_text(group.get("detail", ""), latex_map)
    return groups


def ensure_verification_checklist(
    verification: dict,
    *,
    question: str,
    answer: str = "",
    solution: Any = "",
    run_missing: bool = True,
) -> dict:
    """Gắn ``checklist`` vào dict ``verification`` (và bổ sung bằng chứng còn thiếu).

    Dùng được cho mọi đường trả kết quả (verifier, engine, math tools). Không
    bao giờ ném lỗi ra ngoài.
    """

    if not isinstance(verification, dict):
        return verification
    try:
        results = _normalize_results(verification.get("constraint_results"))
        solution_text = solution_to_text(solution)
        if run_missing and question and (answer or solution_text):
            added = _collect_missing_evidence(
                question, answer, solution_text, results
            )
            if added:
                results = _normalize_results(list(results) + added)
        verification["constraint_results"] = results
        verification["checklist"] = build_checklist(
            question, answer, solution_text, results
        )
    except Exception:  # noqa: BLE001 - checklist lỗi không được làm hỏng việc giải
        verification.setdefault("checklist", [])
    return verification
