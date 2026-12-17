"""Nhận diện và quy đổi đơn vị trong đề bài.

Module này **chỉ đọc** đề bài: không tự sửa số liệu, không tự kết luận.
Kết quả dùng cho:

- ``UNIT-01`` (so khớp hai đáp án cùng chiều sau khi quy đổi);
- ``UNIT-02`` (cảnh báo đề trộn đơn vị — advisory, không FAIL).
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass


@dataclass(frozen=True)
class UnitMention:
    """Một lần xuất hiện đơn vị trong đề."""

    raw: str
    canonical: str
    dimension: str
    position: int
    value: float | None = None
    unit: str = ""


# alias -> (canonical, dimension, factor về đơn vị chuẩn)
_UNIT_TABLE: dict[str, tuple[str, str, float]] = {
    # Độ dài (chuẩn: m)
    "nm": ("m", "length", 1e-9),
    "mm": ("m", "length", 1e-3),
    "cm": ("m", "length", 0.01),
    "dm": ("m", "length", 0.1),
    "dam": ("m", "length", 10.0),
    "hm": ("m", "length", 100.0),
    "m": ("m", "length", 1.0),
    "met": ("m", "length", 1.0),
    "km": ("m", "length", 1000.0),
    "kilomet": ("m", "length", 1000.0),
    "xentimet": ("m", "length", 0.01),
    "milimet": ("m", "length", 1e-3),
    "inch": ("m", "length", 0.0254),
    "ft": ("m", "length", 0.3048),
    "foot": ("m", "length", 0.3048),
    "feet": ("m", "length", 0.3048),
    "mile": ("m", "length", 1609.344),
    # Thời gian (chuẩn: s)
    "s": ("s", "time", 1.0),
    "giay": ("s", "time", 1.0),
    "sec": ("s", "time", 1.0),
    "second": ("s", "time", 1.0),
    "min": ("s", "time", 60.0),
    "phut": ("s", "time", 60.0),
    "minute": ("s", "time", 60.0),
    "h": ("s", "time", 3600.0),
    "gio": ("s", "time", 3600.0),
    "hour": ("s", "time", 3600.0),
    "ngay": ("s", "time", 86400.0),
    "day": ("s", "time", 86400.0),
    # Khối lượng (chuẩn: kg)
    "mg": ("kg", "mass", 1e-6),
    "g": ("kg", "mass", 1e-3),
    "gam": ("kg", "mass", 1e-3),
    "kg": ("kg", "mass", 1.0),
    "kilogam": ("kg", "mass", 1.0),
    "yen": ("kg", "mass", 10.0),
    "ta": ("kg", "mass", 100.0),
    "tan": ("kg", "mass", 1000.0),
    # Diện tích (chuẩn: m2)
    "mm2": ("m2", "area", 1e-6),
    "cm2": ("m2", "area", 1e-4),
    "dm2": ("m2", "area", 0.01),
    "m2": ("m2", "area", 1.0),
    "km2": ("m2", "area", 1e6),
    "ha": ("m2", "area", 1e4),
    "hecta": ("m2", "area", 1e4),
    "met vuong": ("m2", "area", 1.0),
    # Thể tích (chuẩn: m3)
    "mm3": ("m3", "volume", 1e-9),
    "cm3": ("m3", "volume", 1e-6),
    "cc": ("m3", "volume", 1e-6),
    "dm3": ("m3", "volume", 1e-3),
    "m3": ("m3", "volume", 1.0),
    "ml": ("m3", "volume", 1e-6),
    "l": ("m3", "volume", 1e-3),
    "lit": ("m3", "volume", 1e-3),
    "liter": ("m3", "volume", 1e-3),
    "met khoi": ("m3", "volume", 1.0),
    # Tiền (chuẩn: dong)
    "dong": ("dong", "currency", 1.0),
    "vnd": ("dong", "currency", 1.0),
    "nghin": ("dong", "currency", 1000.0),
    "trieu": ("dong", "currency", 1e6),
    "ty": ("dong", "currency", 1e9),
    # Tốc độ (chuẩn: m/s)
    "km/h": ("m/s", "speed", 1000.0 / 3600.0),
    "kmh": ("m/s", "speed", 1000.0 / 3600.0),
    "m/s": ("m/s", "speed", 1.0),
    "ms": ("m/s", "speed", 1.0),
}

# Đơn vị một ký tự rất dễ nhầm với biến nên chỉ nhận khi có số đi kèm.
_VALUE_REQUIRED = {"m", "s", "h", "g", "l", "nm", "ms"}

_SUPERSCRIPT_DIGITS = {"⁰": "0", "¹": "1", "²": "2", "³": "3", "⁴": "4",
                       "⁵": "5", "⁶": "6", "⁷": "7", "⁸": "8", "⁹": "9"}


def _normalize_text(text: str) -> str:
    value = (text or "").lower().replace("đ", "d")
    for source, target in _SUPERSCRIPT_DIGITS.items():
        value = value.replace(source, target)
    value = unicodedata.normalize("NFD", value)
    value = "".join(char for char in value if unicodedata.category(char) != "Mn")
    return value


_ALIASES_BY_LENGTH = sorted(_UNIT_TABLE, key=len, reverse=True)
_ALIAS_PATTERN = "|".join(re.escape(alias) for alias in _ALIASES_BY_LENGTH)
_NUMBERED_RE = re.compile(
    rf"(?P<value>-?\d+(?:[.,]\d+)?)\s*(?P<unit>{_ALIAS_PATTERN})(?![\w])",
    re.IGNORECASE,
)
_STANDALONE_RE = re.compile(
    rf"(?<![\w])(?P<unit>{_ALIAS_PATTERN})(?![\w])",
    re.IGNORECASE,
)


def normalize_unit(raw: str) -> str | None:
    """Chuẩn hoá tên đơn vị; ``None`` nếu không nhận diện được."""

    key = _normalize_text(raw).strip()
    return key if key in _UNIT_TABLE else None


def canonical_unit(raw: str) -> str | None:
    key = normalize_unit(raw)
    return _UNIT_TABLE[key][0] if key else None


def unit_dimension(raw: str) -> str | None:
    key = normalize_unit(raw)
    return _UNIT_TABLE[key][1] if key else None


def to_canonical(value: float, unit: str) -> float | None:
    """Quy đổi ``value`` theo ``unit`` về đơn vị chuẩn của cùng chiều."""

    key = normalize_unit(unit)
    if key is None or value is None:
        return None
    try:
        return float(value) * _UNIT_TABLE[key][2]
    except (TypeError, ValueError):
        return None


def _parse_number(raw: str | None) -> float | None:
    if not raw:
        return None
    try:
        return float(raw.replace(",", "."))
    except ValueError:
        return None


def extract_units(text: str) -> list[UnitMention]:
    """Trích các đơn vị xuất hiện trong đề (best-effort, không đoán)."""

    if not isinstance(text, str) or not text.strip():
        return []
    normalized = _normalize_text(text)
    mentions: list[UnitMention] = []
    covered: list[tuple[int, int]] = []

    for match in _NUMBERED_RE.finditer(normalized):
        alias = match.group("unit").lower()
        info = _UNIT_TABLE.get(alias)
        if info is None:
            continue
        canonical, dimension, _factor = info
        mentions.append(
            UnitMention(
                raw=match.group(0).strip(),
                canonical=canonical,
                dimension=dimension,
                position=match.start("unit"),
                value=_parse_number(match.group("value")),
                unit=alias,
            )
        )
        covered.append((match.start(), match.end()))

    for match in _STANDALONE_RE.finditer(normalized):
        start, end = match.start(), match.end()
        if any(start < covered_end and end > covered_start for covered_start, covered_end in covered):
            continue
        alias = match.group("unit").lower()
        info = _UNIT_TABLE.get(alias)
        if info is None:
            continue
        if alias in _VALUE_REQUIRED:
            continue
        canonical, dimension, _factor = info
        mentions.append(
            UnitMention(
                raw=match.group(0).strip(),
                canonical=canonical,
                dimension=dimension,
                position=start,
                value=None,
                unit=alias,
            )
        )

    mentions.sort(key=lambda item: item.position)
    return mentions


def mixed_units(mentions: list[UnitMention]) -> bool:
    """True khi cùng một chiều nhưng dùng nhiều đơn vị gốc khác nhau."""

    by_dimension: dict[str, set[str]] = {}
    for mention in mentions:
        symbol = mention.unit or mention.canonical
        by_dimension.setdefault(mention.dimension, set()).add(symbol)
    return any(len(symbol_set) > 1 for symbol_set in by_dimension.values())


def dimensions(mentions: list[UnitMention]) -> set[str]:
    return {mention.dimension for mention in mentions}
