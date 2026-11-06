"""Tiện ích toán học dùng chung: trích và chuẩn hoá đáp án."""

from __future__ import annotations

import re


def extract_boxed(text: str) -> str:
    """Trích nội dung trong ``\\boxed{...}`` đầu tiên (hỗ trợ ngoặc lồng nhau).

    Trả về chuỗi rỗng nếu không tìm thấy.
    """
    if not text:
        return ""
    matches = list(re.finditer(r"\\boxed\s*\{", str(text)))
    if not matches:
        return ""

    start = matches[0].end()
    depth = 1
    index = start
    raw = str(text)
    while index < len(raw) and depth > 0:
        char = raw[index]
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
        index += 1
    if depth != 0:
        return ""
    return raw[start : index - 1].strip()


def normalize_answer(answer: str) -> str:
    """Chuẩn hoá đáp án để so sánh thô (không thay thế sympy)."""
    text = str(answer).strip()
    text = re.sub(r"\\boxed\s*\{", "{", text)
    text = text.replace("$", "").replace("\\left", "").replace("\\right", "")
    # \frac{a}{b} -> a/b, lặp để xử lý phân số lồng nhau.
    for _ in range(3):
        text = re.sub(
            r"\\(?:d|t)?frac\s*\{([^{}]*)\}\s*\{([^{}]*)\}",
            r"\1/\2",
            text,
        )
    text = text.replace("{", "").replace("}", "")
    text = re.sub(r"\\[,;:! ]", "", text)
    text = re.sub(r"\s+", "", text)
    text = text.strip(".")
    return text.lower()
