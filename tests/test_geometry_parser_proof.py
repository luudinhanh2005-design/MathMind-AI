"""Parser hình học: nhận đúng đề chứng minh nhiều ý và dữ kiện ký hiệu."""

from __future__ import annotations

from ai_engine.geometry import GeometryParser

QUESTION = (
    "Cho đường tròn (O; R) và một điểm A nằm ngoài đường tròn sao cho OA = 2R. "
    "Từ A kẻ hai tiếp tuyến AB, AC đến đường tròn (O) (B, C là các tiếp điểm). "
    "Gọi H là giao điểm của OA và BC. "
    "a) Vẽ hình minh họa bài toán và chứng minh tứ giác ABOC nội tiếp được đường tròn. "
    "b) Tính độ dài đoạn thẳng AB và BC theo R. "
    "c) Kẻ đường kính BD của đường tròn (O). Chứng minh DC song song với OA."
)


def _parse():
    return GeometryParser().parse(QUESTION)


def test_proof_is_detected_in_any_clause():
    problem = _parse()
    assert problem.target_extraction is not None
    assert problem.target_extraction.is_proof is True
    assert problem.target_extraction.solver_eligible is False


def test_goal_relation_is_not_a_given():
    problem = _parse()
    # "DC song song với OA" là điều phải chứng minh, không phải giả thiết.
    assert not any(rel.relation == "parallel" for rel in problem.givens)


def test_symbolic_radius_length_is_parsed():
    problem = _parse()
    lengths = [g for g in problem.givens if g.relation == "length"]
    assert any(g.objects == ["O", "A"] and g.value == "2*R" for g in lengths)


ALTITUDE_QUESTION = (
    "Cho tam giác ABC vuông tại A có AB = 6 cm, AC = 8 cm. "
    "Kẻ đường cao AH (H thuộc BC). "
    "a) Vẽ hình minh họa bài toán (ký hiệu đầy đủ các góc vuông) "
    "và tính độ dài cạnh huyền BC. "
    "b) Tính độ dài đường cao AH và đoạn thẳng BH."
)


def test_all_requested_segments_are_targets():
    problem = GeometryParser().parse(ALTITUDE_QUESTION)
    segments = {
        tuple(target.objects)
        for target in problem.targets
        if target.relation == "length"
    }
    assert {("B", "C"), ("A", "H"), ("B", "H")} <= segments
    assert problem.target_extraction is not None
    assert problem.target_extraction.is_multi_target is True
