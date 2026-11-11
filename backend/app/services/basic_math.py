"""Sinh câu luyện tập tất định cho mầm non – lớp 5 (0 quota, không gọi LLM).

Ngân hàng MATH hiện có chỉ phủ chương trình lớp 6–12, nên khối nhỏ dùng
generator riêng: đếm, so sánh, cộng trừ, nhân chia, phân số, số thập phân,
phần trăm, chu vi – diện tích – thể tích. Câu sinh ra vẫn được ký token và
chấm qua ``/api/practice/grade`` như câu lấy từ ngân hàng.
"""

from __future__ import annotations

import math
import random
import uuid
from dataclasses import dataclass
from typing import Callable, Optional

from app.services.question_bank import stable_hash

CHOICE_LABELS = "ABCD"

GRADE_LABELS = {
    0: "Mầm non",
    1: "Lớp 1",
    2: "Lớp 2",
    3: "Lớp 3",
    4: "Lớp 4",
    5: "Lớp 5",
}

DEFAULT_STRANDS: dict[int, tuple[str, ...]] = {
    0: ("count", "compare"),
    1: ("add_sub", "compare"),
    2: ("add_sub", "mul_div"),
    3: ("mul_div", "geometry"),
    4: ("fraction", "average", "geometry"),
    5: ("decimal", "percent", "geometry"),
}

TOPIC_BY_STRAND = {
    "count": "Số học",
    "compare": "Số học",
    "add_sub": "Số học",
    "mul_div": "Số học",
    "fraction": "Số học",
    "decimal": "Số học",
    "percent": "Số học",
    "geometry": "Hình học",
}

EMOJI_POOL = ("🍎", "⭐", "🐟", "🌸", "🎈", "🐤", "🍓", "🚗")


@dataclass(frozen=True)
class BasicQuestion:
    question: str
    answer: str
    solution: str
    topic: str
    difficulty: str
    strand: str
    grade: int
    hash: str
    options: tuple[dict[str, str], ...] = ()


def _difficulty_for(grade: int) -> str:
    if grade <= 1:
        return "Dễ"
    if grade <= 3:
        return "Dễ"
    return "Trung bình"


def _fmt_number(value: float) -> str:
    if abs(value - round(value)) < 1e-9:
        return str(int(round(value)))
    return f"{value:.2f}".rstrip("0").rstrip(".")


def _vi_number(value: float) -> str:
    """Hiển thị số thập phân kiểu Việt Nam (dấu phẩy)."""
    return _fmt_number(value).replace(".", ",")


# ---------------------------------------------------------------------------
# Các dạng bài
# ---------------------------------------------------------------------------
def _gen_count(rng: random.Random, grade: int) -> tuple[str, str, str]:
    count = rng.randint(2, 5 if grade == 0 else 10)
    emoji = rng.choice(EMOJI_POOL)
    question = f"Đếm xem có bao nhiêu {emoji} dưới đây:\n\n{emoji * count}"
    solution = f"Đếm lần lượt từng hình → có tất cả {count}."
    return question, str(count), solution


def _gen_compare(rng: random.Random, grade: int) -> tuple[str, str, str]:
    limit = 10 if grade == 0 else (20 if grade == 1 else 100)
    left = rng.randint(1, limit)
    right = rng.randint(1, limit)
    answer = ">" if left > right else ("<" if left < right else "=")
    word = {">": "lớn hơn", "<": "bé hơn", "=": "bằng"}[answer]
    return (
        f"So sánh hai số: ${left}$ và ${right}$",
        answer,
        f"Vì ${left} {answer} {right}$ nên ${left}$ {word} ${right}$.",
    )


def _gen_add_sub(rng: random.Random, grade: int) -> tuple[str, str, str]:
    if grade <= 1:
        limit = 10 if grade == 0 else 20
        a = rng.randint(1, limit)
        b = rng.randint(1, max(1, limit - a))
        if rng.random() < 0.5:
            return (
                f"Tính: ${a} + {b} = ?$",
                str(a + b),
                f"Đếm thêm: ${a} + {b} = {a + b}$.",
            )
        big, small = max(a, b), min(a, b)
        return (
            f"Tính: ${big} - {small} = ?$",
            str(big - small),
            f"Bớt đi: ${big} - {small} = {big - small}$.",
        )

    # Lớp 2–3: cộng trừ có nhớ trong 100
    a = rng.randint(15, 89)
    b = rng.randint(6, 99 - a) if a < 90 else rng.randint(6, 10)
    if rng.random() < 0.5:
        return (
            f"Tính: ${a} + {b} = ?$",
            str(a + b),
            f"Đặt tính theo hàng: ${a} + {b} = {a + b}$.",
        )
    big = max(a, b)
    small = min(a, b)
    return (
        f"Tính: ${big} - {small} = ?$",
        str(big - small),
        f"Đặt tính theo hàng: ${big} - {small} = {big - small}$.",
    )


def _gen_mul_div(rng: random.Random, grade: int) -> tuple[str, str, str]:
    if grade <= 2:
        a = rng.randint(2, 5)
        b = rng.randint(2, 9)
    else:
        a = rng.randint(2, 9)
        b = rng.randint(2, 9)
    product = a * b
    if rng.random() < 0.5:
        return (
            f"Tính: ${a} \\times {b} = ?$",
            str(product),
            f"Theo bảng nhân ${a}$: ${a} \\times {b} = {product}$.",
        )
    return (
        f"Tính: ${product} : {a} = ?$",
        str(b),
        f"Vì ${a} \\times {b} = {product}$ nên ${product} : {a} = {b}$.",
    )


def _gen_fraction(rng: random.Random, grade: int) -> tuple[str, str, str]:
    kind = rng.choice(("simplify", "add", "compare"))
    if kind == "simplify":
        while True:
            base_den = rng.randint(2, 9)
            base_num = rng.randint(1, base_den - 1)
            if math.gcd(base_num, base_den) == 1:
                break
        factor = rng.randint(2, 5)
        num, den = base_num * factor, base_den * factor
        return (
            f"Rút gọn phân số $\\dfrac{{{num}}}{{{den}}}$",
            f"{base_num}/{base_den}",
            f"Chia cả tử và mẫu cho ${factor}$: "
            f"$\\dfrac{{{num}}}{{{den}}} = \\dfrac{{{base_num}}}{{{base_den}}}$.",
        )

    if kind == "add":
        den = rng.randint(5, 12)
        a = rng.randint(1, den - 2)
        b = rng.randint(1, den - a)
        num = a + b
        divisor = math.gcd(num, den)
        simple_num, simple_den = num // divisor, den // divisor
        answer = str(simple_num) if simple_den == 1 else f"{simple_num}/{simple_den}"
        solution = f"Cộng tử, giữ mẫu: $\\dfrac{{{a} + {b}}}{{{den}}} = \\dfrac{{{num}}}{{{den}}}"
        if divisor > 1:
            solution += f" = \\dfrac{{{simple_num}}}{{{simple_den}}}"
        solution += "$."
        return (
            f"Tính: $\\dfrac{{{a}}}{{{den}}} + \\dfrac{{{b}}}{{{den}}}$",
            answer,
            solution,
        )

    den = rng.randint(3, 9)
    a = rng.randint(1, den - 1)
    b = rng.randint(1, den - 1)
    answer = ">" if a > b else ("<" if a < b else "=")
    return (
        f"So sánh: $\\dfrac{{{a}}}{{{den}}}$ và $\\dfrac{{{b}}}{{{den}}}$",
        answer,
        f"Hai phân số cùng mẫu ${den}$, so sánh tử: ${a} {answer} {b}$.",
    )

    den = rng.randint(3, 9)
    a = rng.randint(1, den - 1)
    b = rng.randint(1, den - 1)
    answer = ">" if a > b else ("<" if a < b else "=")
    return (
        f"So sánh: $\\dfrac{{{a}}}{{{den}}}$ và $\\dfrac{{{b}}}{{{den}}}$",
        answer,
        f"Hai phân số cùng mẫu ${den}$, so sánh tử: ${a} {answer} {b}$.",
    )


def _gen_decimal(rng: random.Random, grade: int) -> tuple[str, str, str]:
    a = round(rng.uniform(1, 20), rng.choice((1, 2)))
    b = round(rng.uniform(0.5, 9), rng.choice((1, 2)))
    if rng.random() < 0.5:
        return (
            f"Tính: ${_vi_number(a)} + {_vi_number(b)} = ?$",
            _vi_number(a + b),
            f"Đặt tính thẳng hàng dấu phẩy: ${_vi_number(a)} + {_vi_number(b)} = {_vi_number(a + b)}$.",
        )
    big, small = (a, b) if a > b else (b, a)
    diff = round(big - small, 2)
    return (
        f"Tính: ${_vi_number(big)} - {_vi_number(small)} = ?$",
        _vi_number(diff),
        f"Đặt tính thẳng hàng dấu phẩy: ${_vi_number(big)} - {_vi_number(small)} = {_vi_number(diff)}$.",
    )


def _gen_percent(rng: random.Random, grade: int) -> tuple[str, str, str]:
    percent = rng.choice((10, 20, 25, 50))
    base = rng.choice((40, 60, 80, 100, 120, 150, 200, 240))
    value = base * percent / 100
    return (
        f"Tính ${percent}\\%$ của ${base}$",
        _vi_number(value),
        f"${percent}\\%$ của ${base}$ là ${base} \\times {percent} : 100 = {_vi_number(value)}$.",
    )


def _gen_average(rng: random.Random, grade: int) -> tuple[str, str, str]:
    count = rng.choice((3, 4))
    base = rng.randint(4, 20)
    numbers = [base + rng.randint(-3, 3) for _ in range(count - 1)]
    target_sum = base * count
    numbers.append(target_sum - sum(numbers))
    if numbers[-1] <= 0:
        numbers[-1] = base
        numbers[0] = base
    total = sum(numbers)
    return (
        f"Tìm số trung bình cộng của các số: {', '.join(str(item) for item in numbers)}",
        _vi_number(total / count),
        f"Tổng là ${' + '.join(str(item) for item in numbers)} = {total}$. "
        f"Trung bình cộng $= {total} : {count} = {_vi_number(total / count)}$.",
    )


def _gen_geometry(rng: random.Random, grade: int) -> tuple[str, str, str]:
    if grade <= 3:
        length = rng.randint(3, 12)
        width = rng.randint(2, length)
        if rng.random() < 0.5:
            return (
                f"Hình chữ nhật có chiều dài ${length}$ cm, chiều rộng ${width}$ cm. "
                f"Tính chu vi (cm).",
                str(2 * (length + width)),
                f"Chu vi $= ({length} + {width}) \\times 2 = {2 * (length + width)}$ cm.",
            )
        return (
            f"Hình chữ nhật có chiều dài ${length}$ cm, chiều rộng ${width}$ cm. "
            f"Tính diện tích (cm²).",
            str(length * width),
            f"Diện tích $= {length} \\times {width} = {length * width}$ cm².",
        )

    if grade == 4:
        base = rng.randint(4, 12)
        height = rng.randint(2, base)
        if rng.random() < 0.5:
            return (
                f"Hình bình hành có đáy ${base}$ cm, chiều cao ${height}$ cm. "
                f"Tính diện tích (cm²).",
                str(base * height),
                f"Diện tích $= {base} \\times {height} = {base * height}$ cm².",
            )
        diagonal_a = rng.choice((4, 6, 8, 10))
        diagonal_b = rng.choice((3, 5, 7, 9))
        area = diagonal_a * diagonal_b / 2
        return (
            f"Hình thoi có hai đường chéo ${diagonal_a}$ cm và ${diagonal_b}$ cm. "
            f"Tính diện tích (cm²).",
            _vi_number(area),
            f"Diện tích $= \\dfrac{{{diagonal_a} \\times {diagonal_b}}}{{2}} = {_vi_number(area)}$ cm².",
        )

    radius = rng.choice((2, 3, 4, 5, 6))
    pi = 3.14
    choice = rng.random()
    if choice < 0.4:
        value = round(2 * pi * radius, 2)
        return (
            f"Hình tròn bán kính ${radius}$ cm. Tính chu vi (cm), lấy $\\pi \\approx 3{{,}}14$.",
            _vi_number(value),
            f"Chu vi $= 2 \\times 3{{,}}14 \\times {radius} = {_vi_number(value)}$ cm.",
        )
    if choice < 0.75:
        value = round(pi * radius * radius, 2)
        return (
            f"Hình tròn bán kính ${radius}$ cm. Tính diện tích (cm²), lấy $\\pi \\approx 3{{,}}14$.",
            _vi_number(value),
            f"Diện tích $= 3{{,}}14 \\times {radius}^2 = {_vi_number(value)}$ cm².",
        )
    length = rng.randint(3, 9)
    width = rng.randint(2, 9)
    height = rng.randint(2, 9)
    volume = length * width * height
    return (
        f"Hình hộp chữ nhật có chiều dài ${length}$ cm, chiều rộng ${width}$ cm, "
        f"chiều cao ${height}$ cm. Tính thể tích (cm³).",
        str(volume),
        f"Thể tích $= {length} \\times {width} \\times {height} = {volume}$ cm³.",
    )


_GENERATORS: dict[str, Callable[[random.Random, int], tuple[str, str, str]]] = {
    "count": _gen_count,
    "compare": _gen_compare,
    "add_sub": _gen_add_sub,
    "mul_div": _gen_mul_div,
    "fraction": _gen_fraction,
    "decimal": _gen_decimal,
    "percent": _gen_percent,
    "average": _gen_average,
    "geometry": _gen_geometry,
}


# ---------------------------------------------------------------------------
# Phương án nhiễu + đúng/sai
# ---------------------------------------------------------------------------
def _numeric_distractors(value: str, rng: random.Random) -> list[str]:
    try:
        number = float(value.replace(",", "."))
    except ValueError:
        return []
    candidates: list[float] = []
    for delta in (1, -1, 2, -2, 3):
        candidate = number + delta
        if candidate >= 0:
            candidates.append(candidate)
    candidates.extend([number * 2, round(number / 2, 2)])
    rng.shuffle(candidates)
    seen = {_fmt_number(number)}
    result: list[str] = []
    for candidate in candidates:
        text = _fmt_number(candidate).replace(".", ",") if "," in value else _fmt_number(candidate)
        if text in seen:
            continue
        seen.add(text)
        result.append(text)
    return result


def _fraction_distractors(value: str, rng: random.Random) -> list[str]:
    if "/" not in value:
        return []
    num_text, den_text = value.split("/", 1)
    try:
        num, den = int(num_text), int(den_text)
    except ValueError:
        return []
    candidates = [
        f"{num + 1}/{den}",
        f"{num}/{den + 1}",
        f"{num + 1}/{den + 1}",
        f"{max(1, num - 1)}/{den}",
        f"{den}/{num}" if num else f"{num + 2}/{den}",
    ]
    rng.shuffle(candidates)
    seen = {value}
    result = []
    for candidate in candidates:
        if candidate in seen:
            continue
        seen.add(candidate)
        result.append(candidate)
    return result


def _make_options(answer: str, rng: random.Random) -> tuple[list[dict[str, str]], str]:
    if answer in {">", "<", "="}:
        pool = [">", "<", "="]
    else:
        pool = _numeric_distractors(answer, rng) or _fraction_distractors(answer, rng)
        if len(pool) < 3:
            pool = _fraction_distractors(answer, rng) + pool
    unique: list[str] = []
    for item in pool:
        if item != answer and item not in unique:
            unique.append(item)
    unique = unique[:3]
    while len(unique) < 3:
        filler = f"{len(unique) + 1}/{rng.randint(2, 9)}"
        if filler != answer and filler not in unique:
            unique.append(filler)
        else:
            break

    entries = [(text, False) for text in unique] + [(answer, True)]
    rng.shuffle(entries)
    options: list[dict[str, str]] = []
    correct_id = ""
    for index, (text, is_correct) in enumerate(entries):
        label = CHOICE_LABELS[index]
        options.append({"id": label, "text": text})
        if is_correct:
            correct_id = label
    return options, correct_id


def _opposite(value: str, rng: random.Random) -> str:
    if value in {">", "<", "="}:
        choices = [item for item in (">", "<", "=") if item != value]
        return rng.choice(choices)
    distractors = _numeric_distractors(value, rng) or _fraction_distractors(value, rng)
    if distractors:
        return distractors[0]
    return value + "0"


def generate_basic_question(
    grade: int,
    strand: Optional[str] = None,
    question_type: str = "tu_luan",
    rng: Optional[random.Random] = None,
) -> BasicQuestion:
    """Sinh một câu cho khối mầm non – lớp 5."""
    rng = rng or random.Random()
    grade = max(0, min(5, int(grade)))
    strands = DEFAULT_STRANDS[grade]
    strand = strand if strand in _GENERATORS else rng.choice(strands)
    question, answer, solution = _GENERATORS[strand](rng, grade)

    qtype = (question_type or "tu_luan").strip().lower()
    if qtype in {"trac_nghiem", "mcq", "multiple_choice"}:
        options, answer = _make_options(answer, rng)
        kind = "trac_nghiem"
    elif qtype in {"dung_sai", "true_false", "truefalse"}:
        truth = rng.random() < 0.5
        shown = answer if truth else _opposite(answer, rng)
        question = (
            f"{question}\n\n**Khẳng định:** kết quả của bài toán là ${shown}$."
        )
        answer = "true" if truth else "false"
        options = []
        kind = "dung_sai"
    else:
        options = []
        kind = "tu_luan"

    return BasicQuestion(
        question=question,
        answer=answer,
        solution=solution,
        topic=TOPIC_BY_STRAND[strand],
        difficulty=_difficulty_for(grade),
        strand=strand,
        grade=grade,
        hash=stable_hash(
            "gen", str(grade), strand, question, answer, uuid.uuid4().hex
        ),
        options=tuple(options),
    )


def strand_names(grade: int) -> list[str]:
    return list(DEFAULT_STRANDS.get(max(0, min(5, int(grade))), DEFAULT_STRANDS[5]))
