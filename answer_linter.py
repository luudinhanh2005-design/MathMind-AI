"""Answer linter: kiểm tra nhanh đáp án có vô lý rõ ràng không.

Chỉ báo lỗi khi **chắc chắn** (ví dụ xác suất 120%); mọi trường hợp lờ mờ
để ``unverified`` và không kích hoạt sửa sai. Trả về danh sách cảnh báo.
"""

from __future__ import annotations

import re

_POSITIVE_PATTERNS = (
    "độ dài",
    "chu vi",
    "diện tích",
    "thể tích",
    "bán kính",
    "chiều cao",
    "chiều dài",
    "chiều rộng",
    "quãng đường",
    "thời gian",
    "tuổi",
    "giá tiền",
    "số tiền",
    "trọng lượng",
    "khối lượng",
)
_PROBABILITY_PATTERNS = (
    "xác suất",
    "probability",
    "tỉ lệ",
    "tỷ lệ",
)
_COUNT_PATTERNS = (
    "có bao nhiêu",
    "bao nhiêu",
    "số lượng",
    "đếm",
)

_NUM = r"-?\d+(?:[.,]\d+)?"


def _to_float(text: str) -> float | None:
    try:
        return float(str(text).replace(",", "."))
    except ValueError:
        return None


def lint_answer(question: str, final_answer: str) -> list[str]:
    """Trả về danh sách lỗi chắc chắn; rỗng nếu không chắc chắn hoặc đúng."""
    if not final_answer:
        return []
    q = str(question or "").lower()
    ans = str(final_answer).replace("−", "-")
    issues: list[str] = []

    # --- Xác suất / tỉ lệ không bao giờ > 100% ---
    if any(p in q for p in _PROBABILITY_PATTERNS):
        for match in re.finditer(rf"({_NUM})\s*%", ans):
            value = _to_float(match.group(1))
            if value is not None and value > 100.0:
                issues.append(f"xác suất {value:g}% vượt quá 100%")

    # --- Các đại lượng đo lường không được âm ---
    if any(p in q for p in _POSITIVE_PATTERNS):
        for match in re.finditer(rf"-\d+(?:[.,]\d+)?", ans):
            value = _to_float(match.group(0))
            if value is not None and value < 0:
                issues.append("đại lượng đo lường không được âm")
                break

    # --- "Bao nhiêu/số lượng" phải là số nguyên ---
    if any(p in q for p in _COUNT_PATTERNS):
        if re.search(rf"{_NUM}\s*/\s*{_NUM}", ans):
            issues.append("số lượng phải là số nguyên, không phải phân số")

    return issues
