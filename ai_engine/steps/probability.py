"""Builder cho nhóm xác suất cơ bản (xúc xắc, đồng xu, bi, bài tây)."""

from __future__ import annotations

import re

import sympy as sp

from ai_engine.steps.normalize import (
    latex,
    make_solution,
    normalize_text,
    step,
)


def _probability_solution(
    *,
    favorable: int,
    total: int,
    experiment: str,
    event: str,
) -> dict:
    value = sp.Rational(favorable, total)
    return make_solution(
        topic="probability",
        topic_label="Xác suất",
        title="Tính xác suất",
        steps=[
            step(
                order=1,
                title="Xác định phép thử",
                body=experiment,
                concept="Phép thử ngẫu nhiên",
            ),
            step(
                order=2,
                title="Đếm kết quả thuận lợi và tổng số kết quả",
                body=f"Biến cố: {event}. Số kết quả thuận lợi là {favorable}; tổng số kết quả đồng khả năng là {total}.",
                math=[rf"n(A) = {favorable},\quad n(\Omega) = {total}"],
                kind="derive",
                concept="Xác suất cổ điển",
                hints=["P(A) = số kết quả thuận lợi / tổng số kết quả"],
            ),
            step(
                order=3,
                title="Áp dụng công thức",
                body="Xác suất bằng tỉ số giữa số kết quả thuận lợi và tổng số kết quả.",
                math=[rf"P(A) = \frac{{n(A)}}{{n(\Omega)}} = \frac{{{favorable}}}{{{total}}} = {latex(value)}"],
                kind="calculate",
            ),
            step(
                order=4,
                title="Kết luận",
                body=f"Xác suất cần tìm là {latex(value)}.",
                kind="conclusion",
            ),
        ],
        conclusion=f"P(A) = {latex(value)}.",
    )


def _die(text: str) -> dict | None:
    if "xúc xắc" not in text and "con xúc sắc" not in text:
        return None
    if "xác suất" not in text:
        return None
    faces = list(range(1, 7))
    event = ""
    if "chẵn" in text:
        favorable = [face for face in faces if face % 2 == 0]
        event = "gieo được mặt chẵn"
    elif "lẻ" in text:
        favorable = [face for face in faces if face % 2 == 1]
        event = "gieo được mặt lẻ"
    elif "nguyên tố" in text:
        favorable = [2, 3, 5]
        event = "gieo được mặt là số nguyên tố"
    else:
        match = re.search(r"(?:mặt|là)\s+(?:số\s+)?(\d)", text)
        if match:
            face = int(match.group(1))
            if not 1 <= face <= 6:
                return None
            favorable = [face]
            event = f"gieo được mặt {face}"
        else:
            match = re.search(r"(?:lớn\s+hơn|hơn)\s+(\d)", text)
            if match:
                bound = int(match.group(1))
                favorable = [face for face in faces if face > bound]
                event = f"gieo được mặt lớn hơn {bound}"
            else:
                match = re.search(r"(?:nhỏ\s+hơn|bé\s+hơn)\s+(\d)", text)
                if match:
                    bound = int(match.group(1))
                    favorable = [face for face in faces if face < bound]
                    event = f"gieo được mặt nhỏ hơn {bound}"
                else:
                    match = re.search(r"chia\s+hết\s+cho\s+(\d)", text)
                    if match:
                        divisor = int(match.group(1))
                        favorable = [face for face in faces if face % divisor == 0]
                        event = f"gieo được mặt chia hết cho {divisor}"
                    else:
                        return None
    return _probability_solution(
        favorable=len(favorable),
        total=6,
        experiment="Gieo một con xúc xắc cân đối, đồng chất; 6 mặt đồng khả năng.",
        event=event,
    )


def _coin(text: str) -> dict | None:
    if "đồng xu" not in text or "xác suất" not in text:
        return None
    two_coins = bool(re.search(r"(?:hai|2)\s+đồng\s+xu", text))
    if not two_coins:
        if "ngửa" in text or "mặt ngửa" in text:
            event = "xuất hiện mặt ngửa"
        elif "sấp" in text or "mặt sấp" in text:
            event = "xuất hiện mặt sấp"
        else:
            return None
        return _probability_solution(
            favorable=1,
            total=2,
            experiment="Tung một đồng xu cân đối; hai kết quả đồng khả năng.",
            event=event,
        )
    if "ít nhất một" in text and "ngửa" in text:
        favorable, total = 3, 4
        event = "ít nhất một đồng xu xuất hiện mặt ngửa"
    elif "cả hai" in text and "ngửa" in text:
        favorable, total = 1, 4
        event = "cả hai đồng xu đều ngửa"
    elif "cả hai" in text and "sấp" in text:
        favorable, total = 1, 4
        event = "cả hai đồng xu đều sấp"
    elif "một ngửa" in text or "đúng một" in text:
        favorable, total = 2, 4
        event = "đúng một đồng xu ngửa"
    else:
        return None
    return _probability_solution(
        favorable=favorable,
        total=total,
        experiment="Tung hai đồng xu cân đối; 4 kết quả đồng khả năng: SS, SN, NS, NN.",
        event=event,
    )


def _marbles(text: str) -> dict | None:
    if not re.search(r"(?:bi|bóng|viên)", text) or "xác suất" not in text:
        return None
    colors = {
        "đỏ": r"đỏ",
        "xanh": r"xanh",
        "vàng": r"vàng",
        "trắng": r"trắng",
        "đen": r"đen",
        "tím": r"tím",
    }
    counts: dict[str, int] = {}
    for color, pattern in colors.items():
        match = re.search(rf"(\d+)\s*(?:viên\s+)?(?:bi|bóng)?\s*{pattern}", text)
        if match:
            counts[color] = int(match.group(1))
    if len(counts) < 2:
        return None
    total = sum(counts.values())
    target_color = None
    for color in colors:
        if re.search(rf"(?:lấy|lấy\s+được|chọn)\s+.*?{color}", text) or re.search(
            rf"{color}\s*(?:là|\.|$)", text
        ):
            target_color = color
    if target_color is None or target_color not in counts:
        return None
    return _probability_solution(
        favorable=counts[target_color],
        total=total,
        experiment=(
            "Trong hộp có "
            + ", ".join(f"{count} bi {color}" for color, count in counts.items())
            + "; lấy ngẫu nhiên một viên."
        ),
        event=f"viên được lấy có màu {target_color}",
    )


def _cards(text: str) -> dict | None:
    if "bài" not in text and "bộ bài" not in text:
        return None
    if "xác suất" not in text:
        return None
    if "52" not in text and "bộ bài" not in text:
        return None
    if "át" in text or "ace" in text.lower():
        favorable, event = 4, "rút được lá Át"
    elif "cơ" in text:
        favorable, event = 13, "rút được lá chất cơ"
    elif "hình" in text or "đầu người" in text:
        favorable, event = 12, "rút được lá hình người (J, Q, K)"
    elif "đỏ" in text:
        favorable, event = 26, "rút được lá màu đỏ"
    elif "đen" in text:
        favorable, event = 26, "rút được lá màu đen"
    else:
        return None
    return _probability_solution(
        favorable=favorable,
        total=52,
        experiment="Rút ngẫu nhiên một lá từ bộ bài 52 lá.",
        event=event,
    )


def build(question: str) -> dict | None:
    text = normalize_text(question).lower()
    return _die(text) or _coin(text) or _marbles(text) or _cards(text)
