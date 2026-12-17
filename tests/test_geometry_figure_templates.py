"""Template hình vẽ tất định: spec phải khớp dữ kiện đề bài bằng số học."""

from __future__ import annotations

import math

from ai_engine.geometry.figure_templates import build_spec_from_question
from geometry import assess_spec, normalize_spec

TANGENT_QUESTION = (
    "Cho đường tròn (O; R) và một điểm A nằm ngoài đường tròn sao cho OA = 2R. "
    "Từ A kẻ hai tiếp tuyến AB, AC đến đường tròn (O) (B, C là các tiếp điểm). "
    "Gọi H là giao điểm của OA và BC. "
    "c) Kẻ đường kính BD của đường tròn (O). Chứng minh DC song song với OA."
)

CIRCLE_QUESTION = (
    "Trong mặt phẳng Oxy, cho đường tròn (C): x^2 + y^2 - 4x + 6y - 12 = 0. "
    "b) Viết phương trình tiếp tuyến của (C) tại điểm M(5; 1)."
)

RIGHT_TRIANGLE_QUESTION = (
    "Cho tam giác ABC vuông tại A có AB = 6 cm, AC = 8 cm. "
    "Kẻ đường cao AH (H thuộc BC). "
    "a) Vẽ hình minh họa bài toán (ký hiệu đầy đủ các góc vuông) "
    "và tính độ dài cạnh huyền BC. "
    "b) Tính độ dài đường cao AH và đoạn thẳng BH."
)


def test_external_tangents_spec_matches_givens():
    spec = build_spec_from_question(TANGENT_QUESTION)
    assert spec is not None
    normalized = normalize_spec(spec)
    assert assess_spec(normalized)["valid"] is True

    points = normalized["points"]
    radius = normalized["circles"][0]["radius"]
    assert math.isclose(math.dist(points["O"], points["A"]), 2 * radius)
    # Khoảng cách từ tâm tới tiếp tuyến AB đúng bằng bán kính.
    (x1, y1), (x2, y2) = points["A"], points["B"]
    ox, oy = points["O"]
    distance = abs((x2 - x1) * (y1 - oy) - (x1 - ox) * (y2 - y1)) / math.dist(
        points["A"], points["B"]
    )
    assert math.isclose(distance, radius, abs_tol=1e-9)
    # BC = R√3 với OA = 2R.
    assert math.isclose(math.dist(points["B"], points["C"]), radius * math.sqrt(3))
    # DC song song OA: tích có hướng bằng 0.
    cross = (points["C"][0] - points["D"][0]) * (points["A"][1] - points["O"][1]) - (
        points["C"][1] - points["D"][1]
    ) * (points["A"][0] - points["O"][0])
    assert math.isclose(cross, 0.0, abs_tol=1e-9)


def test_circle_equation_spec_matches_givens():
    spec = build_spec_from_question(CIRCLE_QUESTION)
    assert spec is not None
    normalized = normalize_spec(spec)
    assert assess_spec(normalized)["valid"] is True

    points = normalized["points"]
    assert points["I"] == (2.0, -3.0)
    assert points["M"] == (5.0, 1.0)
    assert normalized["circles"][0]["radius"] == 5.0


def test_no_template_for_unrelated_question():
    assert build_spec_from_question("Tính diện tích hình chữ nhật dài 4 rộng 3") is None


def test_right_triangle_altitude_spec_matches_givens():
    spec = build_spec_from_question(RIGHT_TRIANGLE_QUESTION)
    assert spec is not None
    normalized = normalize_spec(spec)
    assert assess_spec(normalized)["valid"] is True

    points = normalized["points"]
    assert math.isclose(math.dist(points["B"], points["C"]), 10.0)
    assert math.isclose(math.dist(points["A"], points["H"]), 4.8)
    assert math.isclose(math.dist(points["B"], points["H"]), 3.6)
