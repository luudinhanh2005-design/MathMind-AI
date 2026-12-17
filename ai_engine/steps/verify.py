"""Gắn cảnh báo vào các bước giải do model sinh khi phát hiện mâu thuẫn.

Không chặn request và không sửa nội dung: chỉ thêm trường ``warning`` để
frontend hiện badge "Bước này có thể sai". Chỉ áp dụng cho lời giải fallback
từ model (``source == "model"``); các builder tất định đã có test riêng.
"""

from __future__ import annotations

import re

_IMPOSSIBLE_ANGLE_RE = re.compile(r"\\angle\s*[A-Z]{1,3}\s*=\s*0\s*\^?\s*\\circ")
_ZERO_LENGTH_RE = re.compile(r"\b[A-Z]{2}\s*=\s*0(?![\d.,])")
_NUMERIC_EQ_RE = re.compile(r"^[\s\d+\-*/().^]+=[\s\d+\-*/().^]+$")


def _numeric_equality_is_false(line: str) -> bool:
    """Đẳng thức chỉ gồm số (ví dụ ``12 + 4 + 9 = 17``) nhưng sai kết quả."""
    text = line.strip().strip("$").strip()
    if "=" not in text or not _NUMERIC_EQ_RE.match(text):
        return False
    left, right = text.split("=", 1)
    try:
        import sympy as sp

        lhs = sp.sympify(left.replace("^", "**"))
        rhs = sp.sympify(right.replace("^", "**"))
        return sp.simplify(lhs - rhs) != 0
    except Exception:  # noqa: BLE001
        return False


def _step_text(step: dict) -> str:
    parts = [str(step.get("body") or "")]
    parts.extend(str(line) for line in step.get("math") or [])
    return " ".join(parts)


def annotate_step_warnings(solution: dict | None) -> dict | None:
    """Thêm ``warning`` cho từng bước có dấu hiệu sai. Trả lại chính solution."""
    if not solution or solution.get("source") != "model":
        return solution
    steps = solution.get("steps") or []
    warnings: dict[int, str] = {}

    # 1) Giá trị bất khả thi: góc 0° giữa hai tia phân biệt, cạnh dài 0.
    for index, item in enumerate(steps):
        text = _step_text(item)
        if _IMPOSSIBLE_ANGLE_RE.search(text):
            warnings[index] = (
                "Góc 0° giữa hai tia phân biệt là không thể; bước này có thể sai."
            )
            continue
        if any(_ZERO_LENGTH_RE.search(str(line)) for line in item.get("math") or []):
            warnings[index] = (
                "Độ dài đoạn thẳng bằng 0 là không thể với hai điểm phân biệt."
            )
            continue
        false_equality = next(
            (
                str(line)
                for line in item.get("math") or []
                if _numeric_equality_is_false(str(line))
            ),
            None,
        )
        if false_equality is not None:
            warnings[index] = f"Đẳng thức số không đúng: {false_equality}."

    # 2) Chuỗi biến đổi không tương đương (chỉ khi verifier so được tập nghiệm).
    try:
        from math_constraints import verify_step_equivalence

        lines: list[tuple[int, str]] = []
        for index, item in enumerate(steps):
            math_lines = [
                str(line).strip()
                for line in item.get("math") or []
                if str(line).strip()
            ]
            if math_lines:
                lines.append((index, math_lines[-1]))
        for (_, previous), (current_index, current) in zip(lines, lines[1:]):
            if current_index in warnings:
                continue
            if "=" not in previous or "=" not in current:
                continue
            if not re.search(r"\d", previous) or not re.search(r"\d", current):
                continue
            verdict = verify_step_equivalence(previous, current)
            if verdict.get("equivalent") is not False:
                continue
            if not verdict.get("prev_solutions") or not verdict.get("next_solutions"):
                continue
            detail = str(verdict.get("detail") or "").strip()
            warnings[current_index] = (
                f"Chuỗi biến đổi không tương đương. {detail}".strip()
            )
    except Exception:  # noqa: BLE001 - cảnh báo là tuỳ chọn, không làm hỏng request
        pass

    for index, message in warnings.items():
        steps[index]["warning"] = message
    return solution


__all__ = ["annotate_step_warnings"]
