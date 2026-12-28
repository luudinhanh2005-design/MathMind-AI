"""Builder theo từ khoá chỉ nhận bài khi đề ngắn và gần như thuần công thức.

Năm ca dưới đây lấy từ bộ chuẩn `data/evaluation/benchmark/canonical_v1.csv`.
Trước khi sửa, builder cắt một mảnh của bài word problem rồi trả giá trị bộ
phận (xem `docs/BENCHMARK.md` mục 6.2).
"""

from __future__ import annotations

import csv
from pathlib import Path

import pytest

from ai_engine.steps.builder import build_solution
from verifier import is_thin_question

ROOT = Path(__file__).resolve().parents[1]
CANONICAL = ROOT / "data" / "evaluation" / "benchmark" / "canonical_v1.csv"

IDS = ("C0080", "C0169", "C0292", "C0335", "C0339")

FALLBACK_CASES = {
    "C0080": (
        "Một tam giác đều có cả ba đỉnh của nó nằm trên parabol $y=x^2-8x+5$. "
        "Một đỉnh của tam giác nằm trên đỉnh của parabol, và cạnh đối diện nằm "
        "dọc theo đường thẳng $y=k$. Giá trị của $k$ là bao nhiêu?"
    ),
    "C0169": (
        "Diện tích của hình vuông $ABCD$ là 100 centimét vuông, và $AE = 2$ cm. "
        "Diện tích của hình vuông $EFGH$ là bao nhiêu, tính bằng centimét vuông?"
    ),
    "C0292": (
        "Markov chơi một trò chơi trong ba lượt. Trong mỗi lượt, anh ta có thể "
        "tung một con xúc xắc công bằng sáu mặt hoặc tung một đồng xu công bằng. "
        "Nếu anh ta tung ra 1 hoặc 2 trên xúc xắc, anh ta sẽ chuyển sang đồng xu "
        "ở lượt tiếp theo, và nếu anh ta tung ra mặt ngửa, anh ta sẽ tiếp tục "
        "tung đồng xu. Xác suất Markov tung được đúng một con xúc xắc trong ba "
        "lượt là bao nhiêu?"
    ),
    "C0335": (
        "Cho $a = \\frac{\\pi}{2008}$. Tìm số nguyên dương nhỏ nhất $n$ sao cho "
        "\\[\\sum_{k = 1}^n 2 \\cos (k^2 a) \\sin (ka)\\] là một số nguyên."
    ),
    "C0339": (
        "Giả sử hàm $\\psi$ thỏa mãn $\\psi(1) = \\sqrt{2 + \\sqrt{2 + \\sqrt{2}}}$ "
        "và \\[\\psi(3x) + 3 \\psi(x) = \\psi^3(x)\\] cho tất cả $x$ thực. "
        "Xác định $\\prod_{n = 1}^{100} \\psi(3^n).$"
    ),
}


def _load_cases() -> dict[str, str]:
    cases = dict(FALLBACK_CASES)
    if not CANONICAL.is_file():
        return cases
    with open(CANONICAL, encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            if row.get("id") in cases and row.get("question"):
                cases[row["id"]] = row["question"]
    return cases


CASES = sorted(_load_cases().items())


@pytest.mark.parametrize("case_id,question", CASES, ids=[item[0] for item in CASES])
def test_thin_question_is_false(case_id, question):
    assert is_thin_question(question) is False, case_id


@pytest.mark.parametrize("case_id,question", CASES, ids=[item[0] for item in CASES])
def test_builder_skips_long_word_problem(case_id, question):
    assert build_solution(question, allow_model_fallback=False) is None, case_id


def test_short_questions_still_built():
    die = "Gieo một con xúc xắc. Xác suất được mặt chẵn là bao nhiêu?"
    assert is_thin_question(die) is True
    solution = build_solution(die, allow_model_fallback=False)
    assert solution is not None and solution["topic"] == "probability"

    graph = build_solution("Khảo sát hàm số y = x^2 - 4x + 3", allow_model_fallback=False)
    assert graph is not None and graph["topic"] == "precalculus_graph"

    quadratic = build_solution("Giải phương trình 2x² − 5x + 2 = 0", allow_model_fallback=False)
    assert quadratic is not None and quadratic["topic"] == "algebra"


def test_word_problem_builder_is_not_gated():
    # advanced_multistep được thiết kế cho word problem nên không bị chặn.
    question = (
        "Cùng nhau, Amy và Betty có 20 quả táo. Amy có số lượng táo gấp ba lần "
        "số lượng táo mà Betty có. Amy có bao nhiêu quả táo hơn so với Betty?"
    )
    assert is_thin_question(question) is False
    solution = build_solution(question, allow_model_fallback=False)
    assert solution is not None and solution["topic"] == "advanced_multistep"
