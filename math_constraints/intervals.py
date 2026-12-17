"""Parse tập nghiệm dạng khoảng/đoạn/hợp/giao/tập rời rạc (SET-01).

Mục tiêu là so sánh *tập nghiệm* thay vì so chuỗi. Nguyên tắc an toàn:

- Chỉ trả ``sp.Set`` khi ngữ pháp rõ ràng.
- Không nhận diện được → ``None`` (phía gọi tự hạ xuống ``UNKNOWN``).
- ``sets_equivalent`` chỉ trả ``False`` khi chứng minh được hai tập khác nhau.
"""

from __future__ import annotations

import re

import sympy as sp

from .parser import parse_expression

_OPEN_CHARS = "([{"
_CLOSE_CHARS = ")]}"
_OP_RE = re.compile(r"<=|>=|!=|<|>")


def _normalize(text: str) -> str:
    value = str(text or "").strip()
    value = value.replace("$$", " ").replace("$", " ")
    value = value.replace("−", "-").replace("–", "-")
    value = value.replace("≤", "<=").replace("≥", ">=").replace("≠", "!=")
    value = value.replace("∞", "oo").replace("ℝ", "R")
    value = value.replace("∈", " in ")
    value = value.replace("∪", " U ").replace("∩", " I ")
    value = value.replace("∖", " DIFF ")
    value = value.replace("hoặc", " hoac ").replace("và", " va ")
    value = re.sub(r"\s+\\\s+", " DIFF ", value)
    value = re.sub(r"\s+", " ", value)
    return value.strip()


def _strip_prefix(text: str) -> str:
    value = text.strip()
    value = re.sub(
        r"^(?:tap\s+nghiem|nghiem|s)\s*(?:la|:|=)?\s*",
        "",
        value,
        flags=re.IGNORECASE,
    )
    value = re.sub(r"^[a-zA-Z]\s*=\s*", "", value)
    value = re.sub(r"^[a-zA-Z]\s*(?:in|thuoc)\s*", "", value, flags=re.IGNORECASE)
    value = value.strip().rstrip(".")
    return value


def _split_top_level(text: str, separators: tuple[str, ...]) -> list[str]:
    """Tách theo separator ở độ sâu ngoặc 0."""

    parts: list[str] = []
    depth = 0
    last = 0
    index = 0
    while index < len(text):
        char = text[index]
        if char in _OPEN_CHARS:
            depth += 1
            index += 1
            continue
        if char in _CLOSE_CHARS:
            depth = max(0, depth - 1)
            index += 1
            continue
        if depth == 0:
            matched = None
            for separator in separators:
                if text.startswith(separator, index):
                    matched = separator
                    break
            if matched:
                parts.append(text[last:index])
                index += len(matched)
                last = index
                continue
        index += 1
    parts.append(text[last:])
    return [part.strip() for part in parts if part.strip()]


def _is_number(expression: sp.Expr) -> bool:
    return not expression.free_symbols


def _single_inequality(left: sp.Expr, operator: str, right: sp.Expr) -> sp.Set | None:
    """Một bất đẳng thức đơn giản thành nửa đường thẳng / phần bù."""

    symbol: sp.Symbol | None = None
    bound: sp.Expr | None = None
    effective = operator
    if isinstance(left, sp.Symbol) and _is_number(right):
        symbol, bound = left, right
    elif isinstance(right, sp.Symbol) and _is_number(left):
        symbol, bound = right, left
        effective = {"<": ">", "<=": ">=", ">": "<", ">=": "<=", "!=": "!="}[operator]
    if symbol is None or bound is None:
        return None

    try:
        if effective == "<":
            return sp.Interval(-sp.oo, bound, right_open=True)
        if effective == "<=":
            return sp.Interval(-sp.oo, bound, right_open=False)
        if effective == ">":
            return sp.Interval(bound, sp.oo, left_open=True)
        if effective == ">=":
            return sp.Interval(bound, sp.oo, left_open=False)
        if effective == "!=":
            return sp.Complement(sp.S.Reals, sp.FiniteSet(bound))
    except Exception:  # noqa: BLE001
        return None
    return None


def _parse_inequality(value: str) -> sp.Set | None:
    pieces = re.split(r"(<=|>=|!=|<|>)", value)
    if len(pieces) == 3:
        left = parse_expression(pieces[0])
        right = parse_expression(pieces[2])
        if left is None or right is None:
            return None
        return _single_inequality(left, pieces[1], right)
    if len(pieces) == 5:
        first_left = parse_expression(pieces[0])
        middle = parse_expression(pieces[2])
        last_right = parse_expression(pieces[4])
        if first_left is None or middle is None or last_right is None:
            return None
        first = _single_inequality(first_left, pieces[1], middle)
        second = _single_inequality(middle, pieces[3], last_right)
        if first is None or second is None:
            return None
        return first.intersect(second)
    return None


def _parse_interval(value: str) -> sp.Set | None:
    if len(value) < 5 or value[0] not in "([" or value[-1] not in ")]":
        return None
    inner = value[1:-1]
    parts = _split_top_level(inner, (",", ";"))
    if len(parts) != 2:
        return None
    low = parse_expression(parts[0])
    high = parse_expression(parts[1])
    if low is None or high is None:
        return None
    if not (_is_number(low) or low in (sp.oo, -sp.oo)):
        return None
    if not (_is_number(high) or high in (sp.oo, -sp.oo)):
        return None
    try:
        return sp.Interval(
            low,
            high,
            left_open=value[0] == "(",
            right_open=value[-1] == ")",
        )
    except Exception:  # noqa: BLE001
        return None


def _parse_finite_set(value: str) -> sp.Set | None:
    inner = value[1:-1].strip()
    if not inner:
        return None
    elements = _split_top_level(inner, (",", ";"))
    parsed = []
    for element in elements:
        expression = parse_expression(element)
        if expression is None:
            return None
        parsed.append(expression)
    if not parsed:
        return None
    try:
        return sp.FiniteSet(*parsed)
    except Exception:  # noqa: BLE001
        return None


def _parse(value: str) -> sp.Set | None:
    if not value:
        return None

    union_parts = _split_top_level(value, (" U ", " hoac ", " or "))
    if len(union_parts) > 1:
        sets = [_parse(part) for part in union_parts]
        if any(item is None for item in sets):
            return None
        return sp.Union(*sets)

    difference_parts = _split_top_level(value, (" DIFF ",))
    if len(difference_parts) == 2:
        left = _parse(difference_parts[0])
        right = _parse(difference_parts[1])
        if left is None or right is None:
            return None
        return sp.Complement(left, right)
    if len(difference_parts) > 2:
        return None

    intersection_parts = _split_top_level(value, (" I ", " va ", " and "))
    if len(intersection_parts) > 1:
        sets = [_parse(part) for part in intersection_parts]
        if any(item is None for item in sets):
            return None
        result = sets[0]
        for item in sets[1:]:
            result = result.intersect(item)
        return result

    if value in {"R", "reals", "Real", "real"}:
        return sp.S.Reals
    if value in {"∅", "empty", "EmptySet"}:
        return sp.EmptySet

    if value.startswith("{") and value.endswith("}"):
        inner = value[1:-1]
        if re.search(r"<=|>=|!=|<|>", inner):
            constraints = _split_top_level(inner, (",", ";"))
            sets = [_parse_inequality(part) or _parse(part) for part in constraints]
            if any(item is None for item in sets):
                return None
            result = sets[0]
            for item in sets[1:]:
                result = result.intersect(item)
            return result
        return _parse_finite_set(value)

    if re.search(r"<=|>=|!=|<|>", value):
        return _parse_inequality(value)

    return _parse_interval(value)


def parse_set(text: str) -> sp.Set | None:
    """Parse chuỗi thành ``sp.Set``; ``None`` nếu không chắc chắn."""

    if not isinstance(text, str):
        return None
    value = _strip_prefix(_normalize(text))
    if not value:
        return None
    try:
        return _parse(value)
    except Exception:  # noqa: BLE001
        return None


def _is_empty(set_value: sp.Set) -> bool:
    if set_value == sp.EmptySet:
        return True
    if isinstance(set_value, sp.FiniteSet) and len(set_value) == 0:
        return True
    return getattr(set_value, "is_empty", None) is True


def _is_nonempty(set_value: sp.Set) -> bool:
    if isinstance(set_value, sp.FiniteSet) and len(set_value) > 0:
        return True
    return getattr(set_value, "is_empty", None) is False


def sets_equivalent(left: str, right: str) -> bool | None:
    """So sánh hai tập; ``None`` nếu không đủ chắc để kết luận."""

    left_set = parse_set(left)
    right_set = parse_set(right)
    if left_set is None or right_set is None:
        return None
    if left_set == right_set:
        return True
    try:
        left_only = left_set - right_set
        right_only = right_set - left_set
    except Exception:  # noqa: BLE001
        return None
    if _is_empty(left_only) and _is_empty(right_only):
        return True
    if _is_nonempty(left_only) or _is_nonempty(right_only):
        return False
    return None
