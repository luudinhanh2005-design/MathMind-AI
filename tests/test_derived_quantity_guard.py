"""Builder và math tool phải bỏ qua khi đề hỏi **đại lượng suy ra**.

Sáu ca dưới đây lấy từ bộ chuẩn `data/evaluation/benchmark/canonical_v1.csv`.
Trước khi sửa, các solver nhận sai dạng bài và trả nghiệm hoặc giá trị trung
gian cho một câu hỏi khác (xem `docs/BENCHMARK.md` mục 6).
"""

from __future__ import annotations

import csv
from pathlib import Path

import pytest

from ai_engine.math_tools import solve
from ai_engine.steps.builder import build_solution
from verifier import asks_derived_quantity

ROOT = Path(__file__).resolve().parents[1]
CANONICAL = ROOT / "data" / "evaluation" / "benchmark" / "canonical_v1.csv"

# id -> đề, dùng khi file canonical chưa có
FALLBACK_CASES = {
    "C0039": (
        "Đỉnh của parabol được mô tả bởi phương trình $y=-2x^2-12x-15$ là $(m,n)$. "
        "Vậy $m+n$ là gì?"
    ),
    "C0044": "Nếu $|4x+2|=10$ và $x<0$, giá trị của $x$ là gì?",
    "C0052": (
        "Phương trình $x^2-6x+2=29$ có hai nghiệm, $a$ và $b$, với $a\\geq b$. "
        "Giá trị của $2a-3b$ là bao nhiêu?"
    ),
    "C0064": (
        "Tìm khoảng cách giữa đỉnh của đồ thị của phương trình "
        "$y=x^2 + 2x - 6 $ và điểm $(4, 5)$."
    ),
    "C0128": (
        "Điểm $A(3,3)$ được phản chiếu qua trục $x$ đến $A^{'}$. Sau đó $A^{'}$ "
        "được dịch hai đơn vị sang trái đến $A^{''}$. Tọa độ của $A^{''}$ là "
        "$(x,y)$. Giá trị của $x+y$ là bao nhiêu?"
    ),
    "C0142": (
        "Tam giác ABC có đỉnh $A(0, 0)$, $B(0, 3)$ và $C(5, 0)$. Một điểm $P$ "
        "bên trong tam giác cách điểm $A$ là $\\sqrt{10}$ đơn vị và cách điểm "
        "$B$ là $\\sqrt{13}$ đơn vị. Điểm $P$ cách điểm $C$ bao nhiêu đơn vị? "
        "Hãy biểu thị câu trả lời của bạn dưới dạng đơn giản nhất của biểu thức "
        "chứa căn."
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

# C0044 hỏi giá trị của ẩn, nhưng builder cũ trả tập nghiệm của điều kiện phụ
# `x < 0` cho phương trình có dấu giá trị tuyệt đối. Ca này bỏ qua vì lý do
# khác (xem `ai_engine/steps/quadratic.py`), không phải vì đại lượng suy ra.
DERIVED_CASES = [item for item in CASES if item[0] != "C0044"]


@pytest.mark.parametrize("case_id,question", DERIVED_CASES, ids=[item[0] for item in DERIVED_CASES])
def test_verifier_flags_derived_quantity(case_id, question):
    assert asks_derived_quantity(question) is True, case_id


def test_absolute_value_question_is_not_claimed():
    question = dict(CASES)["C0044"]
    assert build_solution(question, allow_model_fallback=False) is None
    assert solve(question) is None


@pytest.mark.parametrize("case_id,question", CASES, ids=[item[0] for item in CASES])
def test_steps_builder_skips_derived_quantity(case_id, question):
    assert build_solution(question, allow_model_fallback=False) is None, case_id


@pytest.mark.parametrize("case_id,question", CASES, ids=[item[0] for item in CASES])
def test_math_tools_skip_derived_quantity(case_id, question):
    assert solve(question) is None, case_id


def test_math_tools_do_not_read_points_as_combinatorics():
    # "A(3, 3)" là tên điểm, không phải chỉnh hợp 3! = 6.
    assert solve("Điểm $A(3,3)$ và $B(5,0)$. Tính độ dài đoạn AB.") is None


def test_value_of_expression_question_is_skipped():
    # Hỏi 1/x^4 chứ không hỏi x: builder cũ trả hai nghiệm thay cho biểu thức.
    question = "Nếu $192x^2 -16 = 0$, hãy tìm giá trị của $\\frac{1}{x^4}$."
    assert asks_derived_quantity(question) is True
    assert build_solution(question, allow_model_fallback=False) is None
    assert solve(question) is None


def test_counting_question_is_skipped():
    question = (
        "Bao nhiêu số nguyên $n$ thỏa mãn cả hai bất phương trình "
        "$4n + 3 < 25$ và $-7n + 5 < 24$?"
    )
    assert asks_derived_quantity(question) is True
    assert build_solution(question, allow_model_fallback=False) is None
    assert solve(question) is None


def test_plain_variable_question_is_not_derived():
    assert asks_derived_quantity("Giá trị của $x$ là gì?") is False
    assert asks_derived_quantity("Một hình chữ nhật có chiều dài 8cm và chiều rộng 5cm. Tính diện tích.") is False


def test_normal_equation_still_solved():
    question = "Giải phương trình x^2 - 5x + 6 = 0"
    assert build_solution(question, allow_model_fallback=False) is not None
    result = solve(question)
    assert result is not None
    assert result.kind == "equation"


def test_integral_and_combinatorics_still_solved():
    integral = solve("Tính tích phân của x^2 từ 0 đến 1")
    assert integral is not None and integral.kind == "integral"

    choices = solve("Có bao nhiêu cách chọn 3 học sinh từ 10 học sinh?")
    assert choices is not None and choices.answer == "120"

    notation = solve("Tính C(10, 4).")
    assert notation is not None and notation.answer == "210"
