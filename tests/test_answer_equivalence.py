"""Kiểm thử bộ so sánh đáp án mới (Phase 2 – evaluator repair).

Bộ test này khoá các trường hợp bắt buộc trong kế hoạch:

- ``106° = 106``, ``80 = 80°``, ``0 = 0°``
- ``sqrt(3) ≈ 1.7320508``, ``25*pi ≈ 78.5398``, ``sqrt(34) ≈ 5.83``
- ``40 = 40 cm`` (cho phép bỏ đơn vị)
- ``5/16 = 0.3125``
- ``(27/8, 15/8) = (3.375, 1.875)``

Kèm các "guard" để đảm bảo không nới tolerance quá rộng, và các trường
hợp ``UNPARSEABLE`` không bị tính là PASS/FAIL.
"""

from __future__ import annotations

import pytest

from answer_equivalence import (
    VERDICT_FAIL,
    VERDICT_PASS,
    VERDICT_UNPARSEABLE,
    compare_answers,
    legacy_answers_equivalent,
)
from math_utils import answers_equivalent


@pytest.mark.parametrize(
    "left,right",
    [
        (r"106^\circ", "106"),
        ("80", r"80^\circ"),
        ("0", r"0^\circ"),
        (r"\sqrt{3}", "1.7320508"),
        (r"25\pi", "78.5398"),
        (r"\sqrt{34}", "5.83"),
        ("40", "40 cm"),
        (r"\frac{5}{16}", "0.3125"),
        (r"(\tfrac{27}{8}, \tfrac{15}{8})", "(3.375, 1.875)"),
    ],
)
def test_required_equivalences_pass(left: str, right: str) -> None:
    """9 trường hợp bắt buộc trong kế hoạch phải PASS."""
    result = compare_answers(left, right)
    assert result["verdict"] == VERDICT_PASS, result
    # Bất đối xứng: đảo hai vế cũng phải PASS.
    assert compare_answers(right, left)["verdict"] == VERDICT_PASS


@pytest.mark.parametrize(
    "left,right",
    [
        # Sai dấu: không được coi là tương đương.
        (r"\sqrt{3}", r"-\sqrt{3}"),
        # Làm tròn sai: 40.01 không phải 40.
        ("40", "40.01"),
        # Làm tròn sai: 5.9 không phải làm tròn của sqrt(34)=5.83095.
        (r"\sqrt{34}", "5.9"),
        # Làm tròn sai: 1.8 không phải làm tròn của sqrt(3)=1.73205.
        (r"\sqrt{3}", "1.8"),
        # Sai đơn vị cùng lớp (cm vs m) phải FAIL, không được bỏ đơn vị.
        ("40 cm", "40 m"),
        # Sai lớp đơn vị: diện tích vs độ dài.
        (r"40 \text{ cm}", r"40 \text{ cm}^2"),
        # Góc vs độ dài: không được coi là tương đương.
        (r"80^\circ", "80 cm"),
        # 25π ≈ 78.54, không phải 78.5? 78.5 là làm tròn 1 chữ số thập phân,
        # nên dùng 78.6 (làm tròn sai) để kiểm tra guard.
        (r"25\pi", "78.6"),
        # Hai giá trị khác nhau rõ ràng.
        ("55", "40"),
    ],
)
def test_guards_must_fail(left: str, right: str) -> None:
    """Các trường hợp gần giống nhưng sai phải FAIL, không được PASS."""
    assert compare_answers(left, right)["verdict"] == VERDICT_FAIL


@pytest.mark.parametrize(
    "left,right",
    [
        ("hình vuông", "4"),
        ("", "3"),
        ("3", ""),
    ],
)
def test_unparseable_is_reported_separately(left: str, right: str) -> None:
    """Không phân tích được thì trả UNPARSEABLE, không PASS/Fail tự động."""
    assert compare_answers(left, right)["verdict"] == VERDICT_UNPARSEABLE


def test_decimal_rounding_is_exact_not_wide() -> None:
    """Làm tròn đúng thì PASS; lệch quá mức làm tròn thì FAIL."""
    assert compare_answers(r"\sqrt{34}", "5.831")["verdict"] == VERDICT_PASS
    assert compare_answers(r"\sqrt{34}", "5.8311")["verdict"] == VERDICT_FAIL


def test_verdict_payload_shape() -> None:
    """Payload phục vụ audit phải có verdict/method/detail."""
    result = compare_answers("1", "1")
    assert set(result) >= {"verdict", "method", "detail"}
    assert result["verdict"] == VERDICT_PASS
    assert result["method"] == "exact"
    assert "left_meta" in result["detail"]


def test_wrapper_still_returns_bool() -> None:
    """API cũ ``answers_equivalent`` phải giữ nguyên kiểu trả về bool."""
    assert answers_equivalent("1", "1") is True
    assert answers_equivalent("1", "2") is False
    assert answers_equivalent("hình vuông", "4") is False


def test_legacy_reproduces_old_false_negatives() -> None:
    """Bộ chấm cũ phải tái hiện đúng các false negative đã đo."""
    assert legacy_answers_equivalent(r"106^\circ", "106") is False
    assert legacy_answers_equivalent(r"\sqrt{34}", "5.83") is False
    assert legacy_answers_equivalent("40", "40 cm") is False
    # Nhưng các case đơn giản vẫn đúng như cũ.
    assert legacy_answers_equivalent("40", "40") is True
    assert legacy_answers_equivalent(r"\frac{5}{16}", "0.3125") is True
