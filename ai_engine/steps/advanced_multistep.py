"""Builder cho bài toán nhiều bước có mô hình tất định rõ ràng.

Hiện hỗ trợ:
- cấp số cộng (tìm số hạng thứ n);
- bài toán chia theo tỉ lệ "gấp k lần" với tổng cho trước;
- bài toán năng suất/nhân công (số người × số ngày).

Không nhận dạng được thì trả ``None`` — không đoán mò.
"""

from __future__ import annotations

import re

import sympy as sp

from ai_engine.steps.normalize import (
    latex,
    make_solution,
    nice_number,
    normalize_text,
    step,
)

_UNITS = {
    "không": 0,
    "một": 1,
    "hai": 2,
    "ba": 3,
    "bốn": 4,
    "tư": 4,
    "năm": 5,
    "lăm": 5,
    "sáu": 6,
    "bảy": 7,
    "tám": 8,
    "chín": 9,
}
_MULTIPLIERS = {
    "đôi": 2,
    "hai": 2,
    "ba": 3,
    "bốn": 4,
    "tư": 4,
    "năm": 5,
    "sáu": 6,
    "bảy": 7,
    "tám": 8,
    "chín": 9,
    "mười": 10,
}


def _vi_to_int(text: str) -> int | None:
    """Đọc số tiếng Việt đơn giản (0–999) trong một cụm."""
    tokens = re.findall(r"[a-zà-ỹ]+", text.lower())
    if not tokens:
        return None
    total = 0
    seen = False
    index = 0
    while index < len(tokens):
        token = tokens[index]
        following = tokens[index + 1] if index + 1 < len(tokens) else ""
        if token == "mười":
            total += 10
            seen = True
        elif token in _UNITS:
            value = _UNITS[token]
            if following == "trăm":
                total += value * 100
                index += 2
                seen = True
                continue
            if following == "mươi" or following == "chục":
                total += value * 10
                index += 2
                seen = True
                continue
            total += value
            seen = True
        elif token == "trăm":
            total *= 100
            seen = True
        index += 1
    return total if seen else None


def _first_int(text: str) -> int | None:
    match = re.search(r"\d+", text)
    if match:
        return int(match.group(0))
    return _vi_to_int(text[:80])


_NUM_WORD = (
    r"(?:một|hai|ba|bốn|tư|năm|lăm|sáu|bảy|tám|chín|mười|mươi|trăm|linh|chục|\d+)"
)


def _number_before_unit(text: str, unit: str) -> int | None:
    """Lấy cụm số gần nhất ngay trước một đơn vị (người/ngày/...)."""
    lowered = text.lower()
    match = re.search(rf"((?:{_NUM_WORD}\s*){{1,4}})\s*{unit}", lowered)
    if match:
        value = _vi_to_int(match.group(1))
        if value is not None:
            return value
    digits = re.findall(r"\d+", lowered)
    return int(digits[0]) if digits else None


def _arithmetic_sequence(text: str) -> dict | None:
    lowered = text.lower()
    if "cấp số cộng" not in lowered:
        return None
    numbers = [int(item) for item in re.findall(r"-?\d+", text)]
    # Bỏ số thứ tự nếu nó đứng ngay sau "thứ".
    term_match = re.search(r"(?:thứ|term\s+thứ|số\s+hạng\s+thứ)\s*(\d+)", lowered)
    term_index = int(term_match.group(1)) if term_match else None
    if term_index is not None and numbers and numbers[0] == term_index:
        numbers = numbers[1:]
    if len(numbers) < 3:
        return None
    first = numbers[0]
    difference = numbers[1] - numbers[0]
    if any(numbers[i + 1] - numbers[i] != difference for i in range(len(numbers) - 1)):
        return None
    if term_index is None:
        term_match = re.search(r"term\s+(\d+)", lowered)
        if term_match:
            term_index = int(term_match.group(1))
    if term_index is None or term_index < 1:
        return None
    result = first + (term_index - 1) * difference
    return make_solution(
        topic="advanced_multistep",
        topic_label="Bài toán nhiều bước",
        title="Tìm số hạng của cấp số cộng",
        steps=[
            step(
                order=1,
                title="Xác định số hạng đầu và công sai",
                body=f"Số hạng đầu u₁ = {first}; công sai d = {difference}.",
                math=[rf"u_1 = {first},\quad d = {difference}"],
                concept="Cấp số cộng",
                hints=["uₙ = u₁ + (n − 1)d"],
            ),
            step(
                order=2,
                title="Áp dụng công thức số hạng tổng quát",
                body=f"Cần tìm số hạng thứ {term_index}.",
                math=[rf"u_n = u_1 + (n-1)d"],
                kind="derive",
            ),
            step(
                order=3,
                title="Thay số",
                body="Thay u₁, d và n vào công thức.",
                math=[
                    rf"u_{{{term_index}}} = {first} + ({term_index}-1)\cdot({difference}) = {result}"
                ],
                kind="calculate",
            ),
            step(
                order=4,
                title="Kết luận",
                body=f"Số hạng thứ {term_index} là {result}.",
                kind="conclusion",
            ),
        ],
        conclusion=f"u_{{{term_index}}} = {result}.",
    )


def _ratio_total(text: str) -> dict | None:
    if "gấp" not in text.lower():
        return None
    lowered = text.lower()
    names_match = re.search(
        r"([A-ZÀ-Ỹ][a-zà-ỹ]+)\s+và\s+([A-ZÀ-Ỹ][a-zà-ỹ]+)", text
    )
    if not names_match:
        return None
    first_name, second_name = names_match.group(1), names_match.group(2)
    total = _first_int(text)
    if total is None or total <= 0:
        return None
    multiple_match = re.search(
        r"gấp\s+(đôi|hai|ba|bốn|tư|năm|sáu|bảy|tám|chín|mười|\d+)\s+lần",
        lowered,
    )
    if not multiple_match:
        return None
    raw_multiple = multiple_match.group(1)
    multiple = int(raw_multiple) if raw_multiple.isdigit() else _MULTIPLIERS.get(raw_multiple)
    if not multiple or multiple < 2:
        return None
    before = lowered[: multiple_match.start()]
    after = lowered[multiple_match.end() :]
    first_is_multiple = first_name.lower() in before and second_name.lower() in after
    second_is_multiple = second_name.lower() in before and first_name.lower() in after
    if not first_is_multiple and not second_is_multiple:
        return None
    smaller = first_name if first_is_multiple else second_name
    larger = first_name if first_is_multiple else second_name
    base = sp.Rational(total, multiple + 1)
    larger_value = sp.simplify(base * multiple)
    smaller_value = sp.simplify(base)
    question_match = re.search(
        r"(?:hỏi|tính|bao\s+nhiêu)\s+(.+)$", text, flags=re.IGNORECASE
    )
    question = question_match.group(1) if question_match else text
    wants_difference = "hơn" in question.lower() or "chênh" in question.lower()
    if wants_difference:
        target_name = larger
        target_value = sp.simplify(larger_value - smaller_value)
        target_label = "số lượng hơn"
    elif larger.lower() in question.lower():
        target_name = larger
        target_value = larger_value
        target_label = "số lượng"
    else:
        target_name = smaller
        target_value = smaller_value
        target_label = "số lượng"
    variable = sp.Symbol("x")
    return make_solution(
        topic="advanced_multistep",
        topic_label="Bài toán nhiều bước",
        title="Giải bài toán chia theo tỉ lệ",
        steps=[
            step(
                order=1,
                title="Đặt ẩn",
                body=(
                    f"Gọi số lượng của {smaller} là x. Vì {larger} gấp {multiple} lần "
                    f"{smaller}, số lượng của {larger} là {multiple}x."
                ),
                math=[rf"{smaller} = x,\quad {larger} = {multiple}x"],
                concept="Đặt ẩn và lập phương trình",
            ),
            step(
                order=2,
                title="Lập phương trình",
                body=f"Tổng số lượng của hai người là {total}.",
                math=[rf"x + {multiple}x = {total}"],
                kind="derive",
            ),
            step(
                order=3,
                title="Giải phương trình",
                body="Gộp hệ số của x rồi chia hai vế.",
                math=[
                    rf"({multiple + 1})x = {total}",
                    rf"x = \frac{{{total}}}{{{multiple + 1}}} = {latex(base)}",
                ],
                kind="calculate",
            ),
            step(
                order=4,
                title="Tính giá trị cần tìm",
                body=(
                    f"{smaller} = {nice_number(smaller_value)}; "
                    f"{larger} = {nice_number(larger_value)}."
                ),
                math=[
                    rf"{smaller} = {latex(smaller_value)},\quad {larger} = {latex(larger_value)}"
                ],
                kind="calculate",
            ),
            step(
                order=5,
                title="Kết luận",
                body=f"{target_name} có {target_label} là {nice_number(target_value)}.",
                kind="conclusion",
            ),
        ],
        conclusion=f"{target_name}: {target_label} = {nice_number(target_value)}.",
    ) if variable else None


def _work_rate(text: str) -> dict | None:
    lowered = text.lower()
    if not re.search(r"(?:người|làm|hoàn\s+thành|xong|công\s+việc)", lowered):
        return None
    workers = _number_before_unit(lowered, "người")
    days = _number_before_unit(lowered, "ngày")
    if workers is None or workers <= 0 or days is None or days <= 0:
        return None
    extra = None
    extra_match = re.search(
        rf"(?:thêm|tăng\s+thêm)\s+({_NUM_WORD}(?:\s+{_NUM_WORD}){{0,2}})\s+người",
        lowered,
    )
    if not extra_match:
        extra_match = re.search(
            rf"({_NUM_WORD}(?:\s+{_NUM_WORD}){{0,2}})\s+người\s+(?:nữa|mới|tham\s+gia)",
            lowered,
        )
    if extra_match:
        extra = _vi_to_int(extra_match.group(1))
    new_workers = None
    new_match = re.search(r"(?:với|nếu\s+có)\s+(\d+)\s+người", lowered)
    if new_match:
        new_workers = int(new_match.group(1))
    if extra is not None:
        new_workers = workers + extra
    if new_workers is None:
        new_match = re.search(
            rf"(?:với|nếu\s+có|thành)\s+({_NUM_WORD}(?:\s+{_NUM_WORD}){{0,2}})\s+người",
            lowered,
        )
        if new_match:
            new_workers = _vi_to_int(new_match.group(1))
    if new_workers is None:
        return None
    if new_workers <= 0:
        return None
    total_work = workers * days
    result = sp.Rational(total_work, new_workers)
    return make_solution(
        topic="advanced_multistep",
        topic_label="Bài toán nhiều bước",
        title="Bài toán năng suất / nhân công",
        steps=[
            step(
                order=1,
                title="Tính tổng khối lượng công việc",
                body=(
                    f"{workers} người làm trong {days} ngày. Coi mỗi người làm "
                    "mỗi ngày một phần công việc như nhau."
                ),
                math=[rf"{workers}\times {days} = {total_work}\ \text{{(ngày công)}}"],
                concept="Năng suất lao động",
            ),
            step(
                order=2,
                title="Xác định số người sau khi thay đổi",
                body=f"Số người mới là {new_workers}.",
                math=[rf"{new_workers}\ \text{{người}}"],
                kind="derive",
            ),
            step(
                order=3,
                title="Tính số ngày",
                body="Khối lượng công việc không đổi: số ngày = tổng ngày công : số người.",
                math=[
                    rf"\text{{Số ngày}} = \frac{{{total_work}}}{{{new_workers}}} = {latex(result)}"
                ],
                kind="calculate",
            ),
            step(
                order=4,
                title="Kết luận",
                body=f"Công việc hoàn thành trong {nice_number(result)} ngày.",
                kind="conclusion",
            ),
        ],
        conclusion=f"Thời gian hoàn thành là {nice_number(result)} ngày.",
    )


def build(question: str) -> dict | None:
    text = normalize_text(question)
    return (
        _arithmetic_sequence(text)
        or _ratio_total(text)
        or _work_rate(text)
    )
