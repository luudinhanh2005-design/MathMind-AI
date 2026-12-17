"""Phân biệt nghiệm chính xác và nghiệm làm tròn.

Mục tiêu: tránh chấm oan khi đáp án ghi nghiệm dạng thập phân đã làm tròn
(ví dụ ``1.4142`` thay cho ``√2``). Quy ước:

- ``1/3``, ``\\sqrt{2}``, ``2`` → nghiệm **chính xác**;
- ``1.4142``, ``0.3333``, ``2.0`` → nghiệm **làm tròn** (có dấu thập phân).

Với nghiệm làm tròn, sai số cho phép lấy theo số chữ số thập phân:
``0.5 × 10^(-d)``. Các rule dùng thông tin này để **không bao giờ** kết luận
sai chỉ vì đáp án bị làm tròn.
"""

from __future__ import annotations

import re
from typing import Any

_EXACT_TOL = 1e-9
_DECIMAL_COMMA_RE = re.compile(r"(?<=\d),(?=\d)")
_DECIMAL_PLACES_RE = re.compile(r"^[+-]?\d+\.(\d+)$")
_LEADING_DECIMAL_RE = re.compile(r"^[+-]?\.(\d+)$")
_SCIENCE_RE = re.compile(r"[eE][+-]?\d+$")


def _clean_text(value: Any) -> str | None:
    if not isinstance(value, str):
        return None
    return value.strip().strip("$").strip().replace(" ", "").replace(",", ".")


def decimal_places(value: Any) -> int | None:
    """Số chữ số thập phân nếu ``value`` là chuỗi số thập phân."""

    text = _clean_text(value)
    if not text:
        return None
    if "." not in text:
        return 0
    for pattern in (_DECIMAL_PLACES_RE, _LEADING_DECIMAL_RE):
        match = pattern.fullmatch(text)
        if match:
            return len(match.group(1))
    return None

def is_approximate_root(value: Any) -> bool:
    """``True`` nếu nghiệm có khả năng đã được làm tròn."""

    if isinstance(value, bool):
        return False
    if isinstance(value, int):
        return False
    if isinstance(value, float):
        return True

    text = _clean_text(value)
    if text is None:
        # SymPy Float hoặc kiểu số khác.
        return bool(getattr(value, "is_Float", False))
    if not text:
        return False
    if any(token in text for token in ("\\", "√", "sqrt", "^")):
        return False
    if "/" in text:
        return False
    if "." in text:
        return True
    if _SCIENCE_RE.search(text):
        return True
    return False


def root_tolerance(value: Any) -> float:
    """Sai số tuyệt đối cho phép của một nghiệm (0.5×10⁻ᵈ với d chữ số)."""

    if not is_approximate_root(value):
        return _EXACT_TOL
    places = decimal_places(value)
    if places is None or places <= 0:
        return _EXACT_TOL
    return max(0.5 * (10.0 ** (-places)), 1e-12)


def split_root_text(text: str) -> list[str]:
    """Tách danh sách nghiệm, tôn trọng dấu phẩy thập phân kiểu Việt Nam.

    - ``"1,4142"`` → ``["1.4142"]`` (một nghiệm thập phân);
    - ``"1, 2"`` / ``"1; 2"`` → hai nghiệm;
    - ``"x = 1, x = 2"`` → hai nghiệm.
    """

    if not text:
        return []
    # Dấu phẩy nằm giữa hai chữ số được hiểu là dấu thập phân.
    normalized = _DECIMAL_COMMA_RE.sub(".", str(text))
    return [part.strip() for part in re.split(r"[,;]", normalized) if part.strip()]
