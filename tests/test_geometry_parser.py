"""Unit tests cho GeometryParser và AsyParser."""

from __future__ import annotations

from ai_engine.geometry import (
    CONTRADICTORY,
    INSUFFICIENT_DATA,
    PARSED,
    UNSUPPORTED,
    parse,
    parse_asy,
)


def test_parse_triangle_and_right_triangle():
    prob = parse("Cho tam giác ABC vuông tại A, AB = 3 cm, AC = 4 cm. Tính BC.")
    assert prob.status == PARSED
    assert prob.problem_type == "right_triangle"
    assert prob.unit == "cm"
    assert any(o.id == "ABC" and o.type == "triangle" for o in prob.objects)
    assert any(g.relation == "right_angle" and g.points == ["B", "A", "C"] for g in prob.givens)
    assert any(g.relation == "length" and g.objects == ["A", "B"] and g.value == 3.0 for g in prob.givens)
    assert any(t.relation == "length" and t.objects == ["B", "C"] for t in prob.targets)


def test_parse_vietnamese_variants_angle_90_and_perpendicular():
    p1 = parse("Cho tam giác ABC có góc BAC = 90 độ, AB = 6, AC = 8. Tính BC.")
    assert any(r.relation == "right_angle" and r.points == ["B", "A", "C"] for r in p1.givens)

    p2 = parse("Cho AB vuông góc với AC, M là trung điểm của AB, d song song với BC.")
    assert any(r.relation == "perpendicular" and r.objects == ["AB", "AC"] for r in p2.relations)
    assert any(r.relation == "midpoint" and r.points == ["M"] and r.objects == ["A", "B"] for r in p2.relations)
    assert any(r.relation == "parallel" and r.objects == ["d", "BC"] for r in p2.relations)


def test_parse_circle_square_rectangle():
    c = parse("Tính diện tích hình tròn bán kính 5 m.")
    assert c.problem_type == "circle"
    assert c.unit == "m"
    assert any(g.relation == "radius" and g.value == 5.0 for g in c.givens)

    sq = parse("Tính chu vi hình vuông cạnh 7 cm.")
    assert sq.problem_type == "square"
    assert any(g.relation == "side" and g.value == 7.0 for g in sq.givens)

    rect = parse("Hình chữ nhật có chiều dài 8 dm, chiều rộng 5 dm. Tính diện tích.")
    assert rect.problem_type == "rectangle"
    assert rect.unit == "dm"
    assert any(g.relation == "length_side" and g.value == 8.0 for g in rect.givens)
    assert any(g.relation == "width_side" and g.value == 5.0 for g in rect.givens)


def test_parse_insufficient_and_contradictory():
    empty = parse("")
    assert empty.status == INSUFFICIENT_DATA

    no_givens = parse("Tính diện tích.")
    assert no_givens.status == INSUFFICIENT_DATA

    bad_len = parse("Hình vuông cạnh -4 cm. Tính diện tích.")
    assert bad_len.status == CONTRADICTORY

    bad_circle = parse("Hình tròn bán kính 5 cm, đường kính 12 cm. Tính chu vi.")
    assert bad_circle.status == CONTRADICTORY


def test_parse_multiple_givens_and_similarity():
    p = parse("Hai tam giác ABC và DEF đồng dạng. Biết AB = 4, DE = 8, AC = 5. Tính DF.")
    assert any(r.relation == "similar" and r.objects == ["ABC", "DEF"] for r in p.relations)
    assert len([g for g in p.givens if g.relation == "length"]) == 3
    assert any(t.relation == "length" and t.objects == ["D", "F"] for t in p.targets)


def test_parse_asy_diagram_and_unsupported():
    asy = """
    [asy]
    size(150);
    pair B = (0,0), C = (3,0), A = (1.8,2), P = foot(A,B,C), H = intersectionpoint(B--C,A--P);
    draw(A--B--C--cycle);
    draw(rightanglemark(C,P,A,3.5));
    label("$A$",A,N);
    [/asy]
    """
    diag = parse_asy(asy)
    assert diag.status == PARSED
    assert any(o.get("id") == "B" and o.get("coordinates") == [0.0, 0.0] for o in diag.objects)
    assert any(o.get("type") == "segment" and o.get("from") == "A" and o.get("to") == "B" for o in diag.objects)
    assert any(r.get("relation") == "right_angle" for r in diag.relations)
    assert any(r.get("relation") == "altitude_foot" for r in diag.relations)

    bad_asy = parse_asy("[asy] unknown_macro_xyz(1,2,3); [/asy]")
    assert bad_asy.status == UNSUPPORTED
    assert len(bad_asy.unsupported_statements) == 1
