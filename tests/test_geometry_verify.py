"""Test kiểm chứng hình học 2D.

Nguyên tắc bắt buộc: đáp án đúng phải được ``verified`` (hoặc ít nhất không bị
``failed``); đáp án sai chỉ được ``unverified``, không bao giờ ``failed``.
"""

import geometry_verify
from verifier import verify_answer


def status(question: str, answer: str) -> str:
    return verify_answer(question, "", answer).status


def test_circle_area_from_radius():
    question = "Một hình tròn có bán kính 5. Tính diện tích hình tròn."
    assert status(question, r"25\pi") == "verified"
    assert status(question, "25π") == "verified"
    # Sai thì chỉ unverified, tuyệt đối không failed.
    assert status(question, r"50\pi") == "unverified"


def test_circle_perimeter_from_radius():
    question = "Tính chu vi hình tròn có bán kính 5."
    assert status(question, r"10\pi") == "verified"


def test_circle_area_from_diameter():
    question = "Hình tròn có đường kính 10. Tính diện tích hình tròn."
    assert status(question, r"25\pi") == "verified"


def test_circle_area_from_diameter_endpoints():
    question = (
        "Các điểm $A(2,5)$ và $B(10,5)$ là các điểm cuối của đường kính của một "
        "đường tròn. Diện tích của đường tròn là bao nhiêu?"
    )
    assert status(question, r"16\pi") == "verified"


def test_circle_without_radius_stays_unverified():
    assert status("Tính diện tích hình tròn.", r"25\pi") == "unverified"


def test_rectangle_area_and_perimeter():
    area = "Một hình chữ nhật có chiều dài 5 và chiều rộng 3. Tính diện tích hình chữ nhật."
    perimeter = "Tính chu vi hình chữ nhật có chiều dài 5, chiều rộng 3."
    assert status(area, "15") == "verified"
    assert status(perimeter, "16") == "verified"
    assert status(area, "16") == "unverified"


def test_square_area_and_perimeter():
    assert status("Tính diện tích hình vuông có cạnh 4.", "16") == "verified"
    assert status("Tính chu vi hình vuông có cạnh 4.", "16") == "verified"


def test_triangle_area_from_base_and_height():
    question = "Tam giác có đáy 6 và chiều cao 4. Tính diện tích tam giác."
    assert status(question, "12") == "verified"
    assert status(question, "24") == "unverified"


def test_triangle_area_from_three_sides():
    question = "Các biện pháp của các phía của một tam giác là 7, 24 và 25. Diện tích của tam giác là gì?"
    assert status(question, "84") == "verified"


def test_triangle_perimeter_from_three_sides():
    question = "Tam giác có các cạnh 3, 4, 5. Tính chu vi tam giác."
    assert status(question, "12") == "verified"


def test_coordinate_distance():
    question = "Cho $A(1,2)$ và $B(4,6)$. Tính độ dài $AB$."
    assert status(question, "5") == "verified"
    assert status(question, "7") == "unverified"


def test_right_triangle_hypotenuse():
    question = "Cho tam giác $ABC$ vuông tại $A$, $AB=3$ và $AC=4$. Tính $BC$."
    assert status(question, "5") == "verified"
    assert status(question, "4") == "unverified"


def test_triangle_third_angle():
    question = "Cho tam giác ABC có góc A = 50°, góc B = 60°. Tính góc C."
    assert status(question, "70") == "verified"
    assert status(question, r"70^\circ") == "verified"
    assert status(question, "80") == "unverified"


def test_complex_angle_question_stays_unverified():
    # Góc AHB không phải góc thứ ba của tam giác ABC: không được đoán.
    question = (
        "Độ cao AD và BE của tam giác ABC cắt nhau tại H. Nếu góc BAC = 54° "
        "và góc ABC = 52° thì góc AHB là gì?"
    )
    assert geometry_verify.expected_value(question) is None
    assert status(question, r"106^\circ") == "unverified"


def test_polygon_interior_angle_sum():
    question = "Tổng các góc trong của hình lục giác là bao nhiêu độ?"
    assert status(question, "720") == "verified"
    assert status(question, r"720^\circ") == "verified"
    assert status(question, "360") == "unverified"


def test_three_d_geometry_is_out_of_scope():
    question = "Một hình trụ có bán kính 2 và chiều cao 3. Tính thể tích."
    assert geometry_verify.expected_value(question) is None
    assert status(question, "12\\pi") == "unverified"


def test_ambiguous_geometry_is_not_verified():
    # Thiếu chiều rộng: không được đoán.
    assert geometry_verify.expected_value(
        "Tính diện tích hình chữ nhật có chiều dài 5."
    ) is None
    # Đề yêu cầu góc, không phải đại lượng module hỗ trợ.
    assert geometry_verify.expected_value(
        "Cho tam giác ABC, tính góc A."
    ) is None


def test_geometry_never_returns_failed():
    questions = [
        "Một hình tròn có bán kính 5. Tính diện tích hình tròn.",
        "Tính chu vi hình vuông có cạnh 4.",
        "Cho $A(1,2)$ và $B(4,6)$. Tính độ dài $AB$.",
    ]
    for question in questions:
        result = verify_answer(question, "", "999")
        assert result.status != "failed"
