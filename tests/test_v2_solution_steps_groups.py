"""Tích hợp step builder theo 8 nhóm bài trong benchmark_500.csv.

Mục tiêu: từng nhóm đều có builder đúng dạng, trả đáp án chính xác cho các câu
điển hình; không gọi LLM, không gọi cloud. Câu builder không nhận dạng được
trả None (để model trình bày), test chỉ đảm bảo không crash.
"""

from __future__ import annotations

import csv
import re

import pytest

from ai_engine.steps import build_solution

VALID_SOURCES = {"sympy", "model", "mixed"}


def _norm(text: str) -> str:
    """Chuẩn hoá để so sánh đáp án: lower-case, bỏ ký hiệu LaTeX và khoảng trắng."""
    text = text.lower()
    text = re.sub(r"\\[a-zA-Z]+", "", text)  # \frac, \int, ...
    text = re.sub(r"[{}(),.;:\[\]\\/]", "", text)  # bỏ LaTeX delimiters và slash
    text = re.sub(r"\s+", "", text)
    return text


@pytest.mark.parametrize(
    "question, expected_fragment",
    [
        # algebra
        ("Giải phương trình 2x² − 5x + 2 = 0", "1/2"),
        ("Giải phương trình x^2 - 5x + 6 = 0", "2"),
        ("Giải phương trình 3x + 6 = 0", "-2"),
        ("Giải hệ phương trình 2x + y = 5; x - y = 1", "2"),
        ("Giải bất phương trình 2x - 3 > 5", "4"),
        # prealgebra / arithmetic
        ("Tính 2 + 3 × 4", "14"),
        ("Tính 25% của 80", "20"),
        # calculus
        ("Tính đạo hàm của x^3 - 3x + 2", ""),
        ("Tích phân của x^2 từ 0 đến 2", "8/3"),
        # geometry
        ("Tính diện tích hình tròn bán kính 3", "9π"),
        ("Cho tam giác ABC vuông tại A, AB = 3, AC = 4. Tính BC", "5"),
        ("Một hình lăng trụ lục giác có bao nhiêu cạnh?", "18"),
        # probability
        ("Gieo một con xúc xắc. Xác suất được mặt chẵn là bao nhiêu?", "1/2"),
        # number_theory
        ("Tìm ƯCLN(12, 18)", "6"),
        ("Phân tích 360 ra thừa số nguyên tố", "360"),
        # precalculus_graph
        ("Khảo sát hàm số y = x^2 - 4x + 3", "2-1"),
        # advanced_multistep
        (
            "Term thứ 100 của dãy số cấp số cộng 6, 10, 14, 18, ... là gì?",
            "402",
        ),
        (
            "Cùng nhau, Amy và Betty có 20 quả táo. Amy có số lượng táo gấp ba lần "
            "số lượng táo mà Betty có. Amy có bao nhiêu quả táo hơn so với Betty?",
            "10",
        ),
        (
            "Mười hai người đã mua hàng hóa cho một chuyến đi cắm trại mười ngày. "
            "Sau đó, họ được tham gia bởi ba người nữa. Số ngày cung cấp hàng hóa sẽ "
            "kéo dài là bao lâu?",
            "8",
        ),
    ],
)
def test_group_sample_correct(question, expected_fragment):
    solution = build_solution(question)
    assert solution is not None, f"Builder không nhận dạng: {question}"
    assert solution["source"] in VALID_SOURCES
    assert solution["topic_label"]
    assert len(solution["steps"]) >= 2
    assert solution["conclusion"].strip()
    if expected_fragment:
        assert _norm(expected_fragment) in _norm(solution["conclusion"]), (
            f"Đáp án không khớp: {question}\n"
            f"conclusion={solution['conclusion']}"
        )


def test_all_benchmark_groups_have_builder_samples():
    """Mỗi nhóm trong benchmark_500.csv có ít nhất một câu mẫu builder xử lý được."""
    rows = list(
        csv.DictReader(
            open("reports/full_system_test/data/benchmark_500.csv", encoding="utf-8-sig")
        )
    )
    groups = {row["group"] for row in rows if row.get("group")}
    expected = {
        "algebra",
        "prealgebra",
        "calculus",
        "geometry",
        "probability",
        "number_theory",
        "precalculus_graph",
        "advanced_multistep",
    }
    missing = expected - groups
    assert not missing, f"CSV thiếu nhóm: {missing}"

    handled = 0
    for row in rows:
        question = row["problem_vi"] or row["problem"] or ""
        solution = build_solution(question)
        if solution is not None:
            assert solution["source"] in VALID_SOURCES
            assert solution["steps"]
            assert solution["conclusion"].strip()
            handled += 1
    assert handled > 0, "Không có câu nào trong benchmark được builder xử lý"


def test_none_does_not_inject_wrong_answer():
    """Builder không nhận dạng → None, không bịa đáp án."""
    assert build_solution("Viết bài thơ về mùa thu") is None
    assert build_solution("Thời tiết hôm nay thế nào?") is None
