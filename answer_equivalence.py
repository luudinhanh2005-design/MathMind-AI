"""So sánh đáp án có kiểm soát đơn vị, độ và sai số làm tròn.

Module này là nguồn duy nhất cho việc chấm đáp án:

- ``compare_answers()`` trả về ``PASS`` / ``FAIL`` / ``UNPARSEABLE`` kèm
  phương pháp khớp để phục vụ audit.
- ``legacy_answers_equivalent()`` giữ nguyên hành vi cũ, chỉ dùng để đo
  xem bộ chấm cũ đã chấm sai bao nhiêu câu.
- ``math_utils.answers_equivalent()`` là wrapper mỏng trả về bool để giữ
  nguyên API cho verifier/backend.

Nguyên tắc chống "nới quá tay":

- Chỉ chấp nhận số gần đúng khi vế kia là **làm tròn đúng** của giá trị
  chính xác tại số chữ số thập phân đã cho (``round(exact, d) == decimal``).
  Nhờ vậy ``sqrt(34)`` khớp ``5.83`` nhưng ``40`` không khớp ``40.01``.
- Đơn vị được so theo *lớp* và *chuỗi chuẩn hoá*: ``40 cm`` khớp ``40``
  (khi cho phép bỏ đơn vị), nhưng ``40 cm`` không khớp ``40 cm^2`` và
  ``40 cm`` không khớp ``40 m``.
- Vế không phân tích được thì trả ``UNPARSEABLE``, không tự động PASS/FAIL.
"""

from __future__ import annotations

import os
import re
from typing import Any

from math_utils import (
    _as_set,
    _split_top_level_tokens,
    _strip_condition_tail,
    _strip_trailing_units,
    _to_sympy,
    extract_boxed,
    normalize_answer,
)

# ---------------------------------------------------------------------------
# Cấu hình (đọc một lần lúc import, có thể override bằng biến môi trường)
# ---------------------------------------------------------------------------

MAX_DECIMALS = int(os.getenv("ANSWER_MAX_DECIMALS", "8"))
RTOL = float(os.getenv("ANSWER_RTOL", "1e-9"))
ALLOW_UNITLESS = os.getenv("ANSWER_ALLOW_UNITLESS", "1").strip().lower() not in {
    "0",
    "false",
    "no",
}
ALLOW_DEGREES = os.getenv("ANSWER_ALLOW_DEGREES", "1").strip().lower() not in {
    "0",
    "false",
    "no",
}
ANSWER_SETS_ENABLED = os.getenv("ANSWER_SETS_ENABLED", "0").strip().lower() in {
    "1",
    "true",
    "yes",
}

VERDICT_PASS = "PASS"
VERDICT_FAIL = "FAIL"
VERDICT_UNPARSEABLE = "UNPARSEABLE"

# ---------------------------------------------------------------------------
# Nhận dạng đơn vị
# ---------------------------------------------------------------------------

_DEGREE_PATTERNS = (
    r"\^\s*\{\s*\\circ\s*\}",
    r"\^\s*\\circ",
    r"\\degree",
    r"\\circ",
    r"°",
    r"º",
)

_LATEX_UNIT_RE = re.compile(
    r"\\(?:text|textrm|mathrm|mbox|operatorname)\s*\{\s*([^{}]*?)\s*\}"
    r"\s*(?:\^\s*\{?\s*([0-9])\s*\}?)?\s*$",
    re.IGNORECASE,
)

_BARE_UNIT_RE = re.compile(
    r"(?<=[0-9\)\]\}])\s*"
    r"(cm|mm|dm|km|m|inch|in|ft|feet|foot|yard|mile|"
    r"cm2|cm3|m2|m3|mm2|mm3|dm2|dm3|km2|km3|"
    r"kg|mg|g|tan|"
    r"lit|ml|l|"
    r"sec|min|hour|h|s|"
    r"usd|vnd|dong|d|"
    r"rad|radian|degree|degrees|do|độ)"
    r"\s*$",
    re.IGNORECASE,
)

_UNIT_CLASS = {
    "cm": "length",
    "mm": "length",
    "dm": "length",
    "km": "length",
    "m": "length",
    "inch": "length",
    "in": "length",
    "ft": "length",
    "feet": "length",
    "foot": "length",
    "yard": "length",
    "mile": "length",
    "cm2": "area",
    "m2": "area",
    "mm2": "area",
    "dm2": "area",
    "km2": "area",
    "cm3": "volume",
    "m3": "volume",
    "mm3": "volume",
    "dm3": "volume",
    "km3": "volume",
    "lit": "volume",
    "ml": "volume",
    "l": "volume",
    "kg": "mass",
    "mg": "mass",
    "g": "mass",
    "tan": "mass",
    "sec": "time",
    "s": "time",
    "min": "time",
    "hour": "time",
    "h": "time",
    "usd": "currency",
    "vnd": "currency",
    "dong": "currency",
    "d": "currency",
    "rad": "angle",
    "radian": "angle",
    "degree": "angle",
    "degrees": "angle",
    "do": "angle",
    "độ": "angle",
}

_DECIMAL_RE = re.compile(r"^[+-]?\d+\.\d+$")
_INTEGER_RE = re.compile(r"^[+-]?\d+$")


def _normalize_unit(unit: str, power: str | None) -> str:
    """Chuẩn hoá chuỗi đơn vị, gộp ``cm^2`` về ``cm2``."""
    value = re.sub(r"\s+", "", str(unit or "").strip().lower())
    value = value.replace("\\", "").replace("²", "2").replace("³", "3")
    if power and not value.endswith(power):
        value = f"{value}{power}"
    return value


def _split_degree(text: str) -> tuple[str, bool]:
    """Tách dấu độ khỏi đáp án. Trả về ``(phần còn lại, có_dấu_độ)``."""
    cleaned = str(text)
    found = False
    for pattern in _DEGREE_PATTERNS:
        new_text = re.sub(pattern, "", cleaned, flags=re.IGNORECASE)
        if new_text != cleaned:
            found = True
            cleaned = new_text
    return cleaned.strip(), found


def _split_percent(text: str) -> tuple[str, bool]:
    """Tách dấu phần trăm ở cuối. Trả về (phần còn lại, có_phần_trăm)."""
    cleaned = str(text).strip()
    for suffix in (r"\%", "%"):
        if cleaned.endswith(suffix):
            return cleaned[: -len(suffix)].rstrip(), True
    return cleaned, False


def _split_unit(text: str) -> tuple[str, str | None, str | None]:
    """Tách đơn vị ở cuối.

    Trả về ``(phần còn lại, đơn vị chuẩn hoá | None, lớp đơn vị | None)``.
    """
    cleaned = str(text).strip()
    unit: str | None = None
    power: str | None = None

    match = _LATEX_UNIT_RE.search(cleaned)
    if match:
        # Bỏ qua nếu phần "đơn vị" thực chất là điều kiện/ghi chú đã bị cắt.
        candidate = match.group(1).strip()
        if candidate:
            unit = candidate
            power = match.group(2)
            cleaned = cleaned[: match.start()].rstrip("\\ \t\n")
    if unit is None:
        match = _BARE_UNIT_RE.search(cleaned)
        if match:
            unit = match.group(1)
            cleaned = cleaned[: match.start()].rstrip("\\ \t\n")

    if unit is None:
        return cleaned, None, None
    normalized = _normalize_unit(unit, power)
    unit_class = _UNIT_CLASS.get(normalized)
    if unit_class is None:
        # Đuôi chữ lạ (ví dụ "vé trẻ em") coi như nhãn, không phải đơn vị đo.
        unit_class = f"other:{normalized}"
    return cleaned, normalized, unit_class


def _prepare(text: str) -> tuple[str, dict[str, Any]]:
    """Làm sạch đáp án và trả kèm metadata đơn vị/độ."""
    raw = "" if text is None else str(text)
    meta: dict[str, Any] = {"raw": raw, "angle": False, "unit": None, "unit_class": None, "percent": False}

    boxed = extract_boxed(raw)
    value = boxed if boxed else raw
    value = _strip_condition_tail(value)
    value = value.replace("\\$", "").replace("$", "").strip()

    value, is_angle = _split_degree(value)
    meta["angle"] = is_angle
    # Tách đơn vị TRƯỚC khi bỏ \text{...} để giữ được "cm^2" vs "cm".
    value, unit, unit_class = _split_unit(value)
    value = _strip_trailing_units(value)
    _, is_percent = _split_percent(value)
    meta["percent"] = is_percent
    meta["unit"] = unit
    meta["unit_class"] = unit_class
    if is_angle and unit is None:
        meta["unit"] = "deg"
        meta["unit_class"] = "angle"
    return value.strip(), meta


def _to_sympy_flexible(text: str):
    """Như ``_to_sympy`` nhưng hiểu phép nhân ngầm (``25\\pi`` → ``25*pi``).

    Chỉ dùng cho bộ chấm mới; bản legacy giữ nguyên ``_to_sympy`` để phép đo
    hồi quy không bị thay đổi.
    """
    prepared = str(text).replace("\\pi", "pi")
    prepared = re.sub(r"(?<=\d)(?=[A-Za-z(])", "*", prepared)
    try:
        return _to_sympy(prepared)
    except Exception:  # noqa: BLE001 - thử lại bản gốc
        return _to_sympy(text)


def _decimal_places(text: str) -> int | None:
    """Số chữ số thập phân của một literal số (``None`` nếu không phải literal)."""
    match = re.fullmatch(r"[+-]?\d+\.(\d+)", str(text).strip())
    if not match:
        return None
    return len(match.group(1))


def _maybe_float(text: str) -> float | None:
    """Đổi biểu thức sang float (``None`` nếu không phải số hữu hạn)."""
    try:
        value = float(_to_sympy_flexible(text))
    except Exception:  # noqa: BLE001 - không parse được là chuyện bình thường
        return None
    if value != value or value in (float("inf"), float("-inf")):
        return None
    return value


def _unit_conflict(meta_a: dict[str, Any], meta_b: dict[str, Any]) -> str | None:
    """Trả lý do xung đột đơn vị, hoặc ``None`` nếu chấp nhận được."""
    unit_a, unit_b = meta_a["unit"], meta_b["unit"]
    if unit_a and unit_b and unit_a != unit_b:
        return f"unit_mismatch:{unit_a}!={unit_b}"
    if bool(unit_a) != bool(unit_b):
        side = unit_a or unit_b
        unit_class = meta_a["unit_class"] or meta_b["unit_class"] or ""
        if not ALLOW_UNITLESS and not (
            ALLOW_DEGREES and unit_class == "angle"
        ):
            return f"unitless_not_allowed:{side}"
    return None


def _try_unit_conversion(
    left_text: str,
    left_meta: dict[str, Any],
    right_text: str,
    right_meta: dict[str, Any],
    rtol: float,
) -> dict[str, Any] | None:
    """Quy đổi hai đáp án cùng chiều về đơn vị chuẩn rồi so số."""

    left_unit_raw = left_meta.get("unit")
    right_unit_raw = right_meta.get("unit")
    if not left_unit_raw or not right_unit_raw:
        return None
    if left_meta.get("unit_class") != right_meta.get("unit_class"):
        return None
    if left_meta.get("unit_class") == "angle":
        return None
    try:
        from math_constraints.units import normalize_unit, to_canonical, unit_dimension
    except Exception:  # noqa: BLE001 - thiếu package thì giữ hành vi cũ
        return None
    left_unit = normalize_unit(str(left_unit_raw))
    right_unit = normalize_unit(str(right_unit_raw))
    if left_unit is None or right_unit is None:
        return None
    left_dimension = unit_dimension(left_unit)
    right_dimension = unit_dimension(right_unit)
    if left_dimension is None or left_dimension != right_dimension:
        return None
    left_value = _maybe_float(left_text)
    right_value = _maybe_float(right_text)
    if left_value is None or right_value is None:
        return None
    converted_left = to_canonical(left_value, left_unit)
    converted_right = to_canonical(right_value, right_unit)
    if converted_left is None or converted_right is None:
        return None
    detail: dict[str, Any] = {
        "unit_conversion": {
            "dimension": left_dimension,
            "left": converted_left,
            "right": converted_right,
        }
    }
    scale = max(1.0, abs(converted_left), abs(converted_right))
    if abs(converted_left - converted_right) <= rtol * scale:
        return {"verdict": VERDICT_PASS, "method": "unit_conversion", "detail": detail}
    detail["reason"] = "numeric_not_equal"
    return {"verdict": VERDICT_FAIL, "method": "unit_conversion", "detail": detail}


def _strip_outer_brackets(text: str) -> str:
    """Bỏ một lớp ngoặc bao ngoài nếu cân bằng (``(a,b)`` → ``a,b``)."""
    value = str(text).strip()
    pairs = {"(": ")", "[": "]", "{": "}"}
    if len(value) >= 2 and value[0] in pairs and value[-1] == pairs[value[0]]:
        depth = 0
        for index, char in enumerate(value):
            if char in pairs:
                depth += 1
            elif char in pairs.values():
                depth -= 1
                if depth == 0 and index != len(value) - 1:
                    return value
        return value[1:-1].strip()
    return value


def _compare_tokens(left: str, right: str) -> bool | None:
    """So sánh hai danh sách/tuple cùng cấu trúc. ``None`` nếu không áp dụng."""
    left_tokens = _split_top_level_tokens(_strip_outer_brackets(left))
    right_tokens = _split_top_level_tokens(_strip_outer_brackets(right))
    if len(left_tokens) < 2 or len(left_tokens) != len(right_tokens):
        return None
    results = [
        compare_answers(first, second)["verdict"] == VERDICT_PASS
        for first, second in zip(left_tokens, right_tokens)
    ]
    if all(results):
        return True
    # Đáp án nghiệm không phân biệt thứ tự (giữ hành vi cũ).
    sorted_left = sorted(normalize_answer(token) for token in left_tokens)
    sorted_right = sorted(normalize_answer(token) for token in right_tokens)
    return sorted_left == sorted_right


def compare_answers(
    answer_a: str,
    answer_b: str,
    *,
    allow_unitless: bool | None = None,
    allow_degrees: bool | None = None,
    max_decimals: int | None = None,
    rtol: float | None = None,
) -> dict[str, Any]:
    """So sánh hai đáp án, trả về verdict + phương pháp + chi tiết.

    Kết quả ``UNPARSEABLE`` nghĩa là không đủ dữ kiện để kết luận, cần soát
    tay; hàm không tự động coi là PASS hay FAIL.
    """
    max_decimals = MAX_DECIMALS if max_decimals is None else max_decimals
    rtol = RTOL if rtol is None else rtol

    left_text, left_meta = _prepare(answer_a)
    right_text, right_meta = _prepare(answer_b)
    detail: dict[str, Any] = {
        "left": left_text,
        "right": right_text,
        "left_meta": left_meta,
        "right_meta": right_meta,
    }

    if not left_text or not right_text:
        detail["reason"] = "empty_answer"
        return {"verdict": VERDICT_UNPARSEABLE, "method": "empty", "detail": detail}

    converted = _try_unit_conversion(
        left_text, left_meta, right_text, right_meta, rtol
    )
    if converted is not None:
        converted["detail"] = {**detail, **converted.get("detail", {})}
        return converted

    conflict = _unit_conflict(left_meta, right_meta)
    if conflict:
        detail["reason"] = conflict
        return {"verdict": VERDICT_FAIL, "method": "unit_conflict", "detail": detail}

    left = normalize_answer(left_text)
    right = normalize_answer(right_text)
    if left and left == right:
        return {"verdict": VERDICT_PASS, "method": "exact", "detail": detail}

    # Danh sách nghiệm: "2,3" == "3,2", "x=2, x=3" == "{3,2}".
    def _strip_assignment_list(text: str) -> str:
        cleaned = []
        for part in _split_top_level_tokens(str(text)):
            part = re.sub(
                r"^\s*\(?[A-Za-z](?:\s*,\s*[A-Za-z])*\)?\s*=\s*", "", part
            ).strip()
            if part:
                cleaned.append(part)
        return ",".join(cleaned)

    left_list = normalize_answer(_strip_assignment_list(left))
    right_list = normalize_answer(_strip_assignment_list(right))
    sorted_left = ",".join(sorted(_split_top_level_tokens(left_list)))
    sorted_right = ",".join(sorted(_split_top_level_tokens(right_list)))
    if sorted_left and sorted_left == sorted_right:
        return {"verdict": VERDICT_PASS, "method": "list", "detail": detail}

    # "9,11" == "(9,11)" — danh sách có thể có hoặc không có ngoặc đơn.
    left_pair = re.fullmatch(r"\(([^()]*)\)", left)
    right_pair = re.fullmatch(r"\(([^()]*)\)", right)
    left_core = left_pair.group(1).strip() if left_pair else left
    right_core = right_pair.group(1).strip() if right_pair else right
    if left_core and left_core == right_core:
        return {"verdict": VERDICT_PASS, "method": "exact", "detail": detail}

    left_set = _as_set(left_text)
    right_set = _as_set(right_text)
    if left_set is not None and right_set is not None:
        norm_left = sorted(normalize_answer(token) for token in left_set)
        norm_right = sorted(normalize_answer(token) for token in right_set)
        if norm_left == norm_right:
            return {"verdict": VERDICT_PASS, "method": "set", "detail": detail}

    # Chấp nhận "x=3", "(a,b)=(2,12)" khi vế còn lại chỉ là giá trị.
    assignment = re.sub(r"^\(?[a-zA-Z](?:\s*,\s*[a-zA-Z])*\)?\s*=\s*", "", left)
    if assignment != left and assignment == right:
        return {"verdict": VERDICT_PASS, "method": "assignment", "detail": detail}

    # So từng phần tử của tuple/list có cùng số phần tử.
    token_result = _compare_tokens(left_text, right_text)
    if token_result is True:
        return {"verdict": VERDICT_PASS, "method": "elements", "detail": detail}

    # Tương đương đại số chính xác.
    try:
        import sympy

        difference = sympy.simplify(
            _to_sympy_flexible(left) - _to_sympy_flexible(right)
        )
        if bool(difference == 0):
            return {"verdict": VERDICT_PASS, "method": "symbolic", "detail": detail}
    except Exception:  # noqa: BLE001 - đáp án chữ/LaTeX lạ
        pass

    # Số gần đúng: chỉ nhận khi là làm tròn đúng của giá trị chính xác.
    left_value = _maybe_float(left)
    right_value = _maybe_float(right)
    if left_value is not None and right_value is not None:
        left_decimals = _decimal_places(left)
        right_decimals = _decimal_places(right)
        detail["left_value"] = left_value
        detail["right_value"] = right_value
        detail["decimals"] = [left_decimals, right_decimals]

        if left_decimals is None and right_decimals is None:
            # Hai số nguyên / biểu thức chính xác: đã xét symbolic ở trên.
            left_pct = bool(left_meta.get("percent"))
            right_pct = bool(right_meta.get("percent"))
            if left_pct != right_pct:
                tol = rtol * max(1.0, abs(left_value), abs(right_value), abs(left_value * 100), abs(right_value * 100))
                if abs(left_value * 100 - right_value) <= tol or abs(left_value - right_value * 100) <= tol:
                    detail["percent_normalized"] = "scaled_percent_to_points"
                    return {
                        "verdict": VERDICT_PASS,
                        "method": "percent_equivalent",
                        "detail": detail,
                    }
            detail["reason"] = "numeric_not_equal"
            return {
                "verdict": VERDICT_FAIL,
                "method": "numeric",
                "detail": detail,
            }

        decimals = max(
            value for value in (left_decimals, right_decimals) if value is not None
        )
        if decimals <= max_decimals:
            if round(left_value, decimals) == round(right_value, decimals):
                detail["rounded_to"] = decimals
                return {
                    "verdict": VERDICT_PASS,
                    "method": "rounded_decimal",
                    "detail": detail,
                }
        else:
            tolerance = rtol * max(1.0, abs(left_value), abs(right_value))
            if abs(left_value - right_value) <= tolerance:
                detail["rtol"] = rtol
                return {
                    "verdict": VERDICT_PASS,
                    "method": "float_tolerance",
                    "detail": detail,
                }

        # Percent ambiguity: "75%" may mean 75 (percentage points) or 0.75.
        # Sympy/float often parses 75\% as 0.75; benchmarks may expect 75.
        left_pct = bool(left_meta.get("percent"))
        right_pct = bool(right_meta.get("percent"))
        if left_pct != right_pct:
            # same displayed number (75% == 75)
            if round(left_value * 100, decimals) == round(right_value, decimals):
                detail["rounded_to"] = decimals
                detail["percent_normalized"] = "scaled_percent_to_points"
                return {
                    "verdict": VERDICT_PASS,
                    "method": "percent_equivalent",
                    "detail": detail,
                }
            if round(left_value, decimals) == round(right_value * 100, decimals):
                detail["rounded_to"] = decimals
                detail["percent_normalized"] = "scaled_percent_to_points"
                return {
                    "verdict": VERDICT_PASS,
                    "method": "percent_equivalent",
                    "detail": detail,
                }

        detail["reason"] = "numeric_not_equal"
        return {"verdict": VERDICT_FAIL, "method": "numeric", "detail": detail}

    # Tập nghiệm/khoảng: chỉ bật khi ANSWER_SETS_ENABLED=1.
    if ANSWER_SETS_ENABLED:
        try:
            from math_constraints.intervals import sets_equivalent

            sets_result = sets_equivalent(str(answer_a), str(answer_b))
        except Exception:  # noqa: BLE001 - parser tập lỗi thì bỏ qua
            sets_result = None
        if sets_result is not None:
            detail["set_interval"] = True
            return {
                "verdict": VERDICT_PASS if sets_result else VERDICT_FAIL,
                "method": "set_interval",
                "detail": detail,
            }

    # Không khớp quy tắc nào và có vế không phân tích được: cần soát tay.
    detail["reason"] = "unparseable"
    return {
        "verdict": VERDICT_UNPARSEABLE,
        "method": "unparseable",
        "detail": detail,
    }


def legacy_answers_equivalent(answer_a: str, answer_b: str) -> bool:
    """Bản sao hành vi chấm cũ (trước khi sửa), chỉ dùng để đo hồi quy."""
    raw_left = _strip_trailing_units(_strip_condition_tail(answer_a))
    raw_right = _strip_trailing_units(_strip_condition_tail(answer_b))
    left = normalize_answer(raw_left)
    right = normalize_answer(raw_right)
    if not left or not right:
        return False
    if left == right:
        return True

    def _strip_assignment_list(text: str) -> str:
        cleaned = []
        for part in _split_top_level_tokens(str(text)):
            part = re.sub(
                r"^\s*\(?[A-Za-z](?:\s*,\s*[A-Za-z])*\)?\s*=\s*", "", part
            ).strip()
            if part:
                cleaned.append(part)
        return ",".join(cleaned)

    left_list = normalize_answer(_strip_assignment_list(left))
    right_list = normalize_answer(_strip_assignment_list(right))
    sorted_left = ",".join(sorted(_split_top_level_tokens(left_list)))
    sorted_right = ",".join(sorted(_split_top_level_tokens(right_list)))
    if sorted_left and sorted_left == sorted_right:
        return True

    left_pair = re.fullmatch(r"\(([^()]*)\)", left)
    right_pair = re.fullmatch(r"\(([^()]*)\)", right)
    left_core = left_pair.group(1).strip() if left_pair else left
    right_core = right_pair.group(1).strip() if right_pair else right
    if left_core and left_core == right_core:
        return True

    left_set = _as_set(raw_left)
    right_set = _as_set(raw_right)
    if left_set is not None and right_set is not None:
        norm_left = sorted(normalize_answer(token) for token in left_set)
        norm_right = sorted(normalize_answer(token) for token in right_set)
        if norm_left == norm_right:
            return True

    assignment = re.sub(
        r"^\(?[a-zA-Z](?:\s*,\s*[a-zA-Z])*\)?\s*=\s*", "", left
    )
    if assignment != left and assignment == right:
        return True

    try:
        import sympy

        difference = sympy.simplify(_to_sympy(left) - _to_sympy(right))
        return bool(difference == 0)
    except Exception:  # noqa: BLE001 - đáp án chữ/LaTeX lạ: bỏ qua
        return False
