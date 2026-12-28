"""Test giai đoạn 1 mở rộng 3D: đường cong, mặt tham số, mặt ẩn, hình khối."""

from __future__ import annotations

import math
import sys
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.schemas.visualization import (  # noqa: E402
    EvaluateRequest,
    FromExpressionRequest,
    VisualizationSpec,
    Viewport,
)
from app.services.visualization_engine import (  # noqa: E402
    evaluate_spec,
    from_expression,
    validate_spec,
)

RANGE_2PI = (0.0, 2 * math.pi)
RANGE_PI = (0.0, math.pi)


def _helix_request(**overrides):
    base = dict(
        expression="",
        kind="parametric",
        space="3d",
        x_expression="2*cos(t)",
        y_expression="2*sin(t)",
        z_expression="0.5*t",
        t_range=(0.0, 4 * math.pi),
    )
    base.update(overrides)
    return FromExpressionRequest(**base)


def _pyramid_spec(geometry):
    return VisualizationSpec(
        template="solid3d",
        title="Hình chóp S.ABCD",
        kind="geometry3d",
        viewport=Viewport(x=(-5.0, 5.0), y=(-5.0, 5.0)),
        geometry=geometry,
    )


def _pyramid_geometry():
    return {
        "points": [
            {"id": "A", "x": -2, "y": -2, "z": 0, "label": "A"},
            {"id": "B", "x": 2, "y": -2, "z": 0, "label": "B"},
            {"id": "C", "x": 2, "y": 2, "z": 0, "label": "C"},
            {"id": "D", "x": -2, "y": 2, "z": 0, "label": "D"},
            {"id": "S", "x": 0, "y": 0, "z": 3.2, "label": "S"},
        ],
        "elements": [
            {
                "type": "polyhedron",
                "faces": [
                    ["A", "B", "C", "D"],
                    ["S", "A", "B"],
                    ["S", "B", "C"],
                    ["S", "C", "D"],
                    ["S", "D", "A"],
                ],
                "color": "#4f46e5",
            }
        ],
    }


# ---------------------------------------------------------------------------
# Đường cong 3D
# ---------------------------------------------------------------------------


def test_curve3d_helix_samples_and_analysis():
    result = from_expression(_helix_request())
    assert result.errors == []
    assert result.spec.kind == "graph3d"
    assert result.spec.expressions[0].kind == "parametric"
    rows = result.samples["f1"]
    assert len(rows) == 1
    points = rows[0]
    assert len(points) == 241
    assert points[0] == pytest.approx([2.0, 0.0, 0.0], abs=1e-4)
    # t = 4pi -> z = 2pi
    assert points[-1][2] == pytest.approx(2 * math.pi, abs=1e-3)
    assert result.analysis["verified_by"] == "sympy"
    assert result.analysis["is_curve3d"] is True
    assert result.analysis["is_surface"] is False
    assert result.analysis["z_min"] == pytest.approx(0.0)
    assert result.analysis["z_max"] == pytest.approx(2 * math.pi, abs=1e-2)


def test_curve3d_requires_all_three_expressions_and_rejects_polar():
    missing_z = from_expression(
        FromExpressionRequest(
            kind="parametric",
            space="3d",
            x_expression="cos(t)",
            y_expression="sin(t)",
            z_expression="",
        )
    )
    assert missing_z.errors
    assert any("z(t)" in item for item in missing_z.errors)
    polar_3d = from_expression(
        FromExpressionRequest(expression="2*cos(theta)", kind="polar", space="3d")
    )
    assert polar_3d.errors
    bad_range = from_expression(_helix_request(t_range=(5.0, 1.0)))
    assert bad_range.errors
    # 2D parametric vẫn giữ nguyên hành vi cũ.
    planar = from_expression(
        FromExpressionRequest(
            kind="parametric",
            x_expression="3*cos(t)",
            y_expression="3*sin(t)",
        )
    )
    assert planar.errors == []
    assert planar.spec.kind == "graph2d"


def test_curve3d_parameter_changes_shape():
    result = from_expression(_helix_request(z_expression="a*t", parameters={"a": 0.5}))
    assert result.errors == []
    assert result.spec.parameters[0].name == "a"
    evaluated = evaluate_spec(
        EvaluateRequest(spec=result.spec, parameters={"a": 1.0}, include_samples=True)
    )
    assert evaluated.errors == []
    assert evaluated.samples["f1"][0][-1][2] == pytest.approx(4 * math.pi, abs=1e-3)


# ---------------------------------------------------------------------------
# Mặt tham số 3D
# ---------------------------------------------------------------------------


def _sphere_surface_request(**overrides):
    base = dict(
        kind="parametric_surface",
        space="3d",
        x_expression="3*cos(u)*sin(v)",
        y_expression="3*sin(u)*sin(v)",
        z_expression="3*cos(v)",
        u_range=RANGE_2PI,
        v_range=RANGE_PI,
    )
    base.update(overrides)
    return FromExpressionRequest(**base)


def test_parametric_surface_sphere_grid():
    result = from_expression(_sphere_surface_request())
    assert result.errors == []
    assert result.spec.kind == "graph3d"
    assert result.spec.expressions[0].kind == "parametric_surface"
    grid = result.samples["f1"]
    assert len(grid) == 25
    assert all(len(row) == 25 for row in grid)
    # v = 0 -> cực bắc (0, 0, 3)
    north = grid[0][0]
    assert north == pytest.approx([0.0, 0.0, 3.0], abs=1e-4)
    # v = pi -> cực nam (0, 0, -3)
    south = grid[-1][0]
    assert south == pytest.approx([0.0, 0.0, -3.0], abs=1e-4)
    for row in grid:
        for x, y, z in row:
            assert math.sqrt(x * x + y * y + z * z) == pytest.approx(3.0, abs=1e-3)
    assert result.analysis["is_surface"] is True
    assert result.analysis["z_min"] == pytest.approx(-3.0, abs=1e-4)
    assert result.analysis["z_max"] == pytest.approx(3.0, abs=1e-4)


def test_parametric_surface_rejects_missing_or_bad_expressions():
    missing = from_expression(
        FromExpressionRequest(
            kind="parametric_surface",
            space="3d",
            x_expression="u",
            y_expression="v",
            z_expression="",
        )
    )
    assert missing.errors
    assert any("x(u, v)" in item for item in missing.errors)
    bad = from_expression(_sphere_surface_request(x_expression="__import__('os')"))
    assert bad.errors
    not_3d = from_expression(_sphere_surface_request(space="2d"))
    assert not_3d.errors
    bad_range = from_expression(_sphere_surface_request(v_range=(2.0, 1.0)))
    assert bad_range.errors


def test_parametric_surface_radius_parameter():
    result = from_expression(
        _sphere_surface_request(
            x_expression="R*cos(u)*sin(v)",
            y_expression="R*sin(u)*sin(v)",
            z_expression="R*cos(v)",
            parameters={"R": 2},
        )
    )
    assert result.errors == []
    grid = result.samples["f1"]
    assert grid[0][0][2] == pytest.approx(2.0, abs=1e-4)
    up = evaluate_spec(
        EvaluateRequest(spec=result.spec, parameters={"R": 4.0}, include_samples=True)
    )
    assert up.samples["f1"][0][0][2] == pytest.approx(4.0, abs=1e-4)


# ---------------------------------------------------------------------------
# Mặt ẩn 3D
# ---------------------------------------------------------------------------


def test_implicit_surface_sphere_triangles():
    result = from_expression(
        FromExpressionRequest(
            expression="x^2 + y^2 + z^2 = 9",
            kind="implicit",
            space="3d",
            z_range=(-4.0, 4.0),
        )
    )
    assert result.errors == []
    assert result.spec.kind == "graph3d"
    assert result.spec.expressions[0].kind == "implicit"
    triangles = result.samples["f1"]
    assert 100 <= len(triangles) <= 12000
    for triangle in triangles[:200]:
        assert len(triangle) == 3
        for x, y, z in triangle:
            radius = math.sqrt(x * x + y * y + z * z)
            assert radius == pytest.approx(3.0, abs=0.25)
    assert result.analysis["is_surface"] is True
    assert result.analysis["z_min"] == pytest.approx(-3.0, abs=0.3)
    assert result.analysis["z_max"] == pytest.approx(3.0, abs=0.3)


def test_implicit_surface_accepts_expression_without_equals_and_parameters():
    result = from_expression(
        FromExpressionRequest(
            expression="x^2 + y^2 + z^2 - a",
            kind="implicit",
            space="3d",
            parameters={"a": 4},
            z_range=(-3.0, 3.0),
        )
    )
    assert result.errors == []
    z_values = [point[2] for tri in result.samples["f1"] for point in tri]
    assert max(z_values) == pytest.approx(2.0, abs=0.3)
    up = evaluate_spec(
        EvaluateRequest(spec=result.spec, parameters={"a": 9.0}, include_samples=True)
    )
    up_z = [point[2] for tri in up.samples["f1"] for point in tri]
    assert max(up_z) == pytest.approx(3.0, abs=0.3)


def test_implicit_surface_rejects_bad_equation():
    result = from_expression(
        FromExpressionRequest(expression="x^2 + y^2 =", kind="implicit", space="3d")
    )
    assert result.errors


# ---------------------------------------------------------------------------
# Hình khối 3D
# ---------------------------------------------------------------------------


def test_geometry3d_pyramid_valid_and_analysis():
    spec = _pyramid_spec(_pyramid_geometry())
    assert validate_spec(spec) == []
    result = evaluate_spec(EvaluateRequest(spec=spec, include_samples=True))
    assert result.errors == []
    assert result.samples == {}
    assert result.analysis["verified_by"] == "geometry3d"
    assert result.analysis["dimension"] == 3
    assert result.analysis["point_count"] == 5
    assert result.analysis["element_count"] == 1
    assert result.analysis["bounds"]["z"] == [0.0, 3.2]


def test_geometry3d_accepts_dragged_point_at_limit_and_rejects_out_of_range():
    geometry = _pyramid_geometry()
    geometry["points"][4].update({"x": 1000, "y": -1000, "z": 10})
    spec = _pyramid_spec(geometry)
    assert validate_spec(spec) == []
    result = evaluate_spec(EvaluateRequest(spec=spec, include_samples=False))
    assert result.errors == []
    assert result.analysis["verified_by"] == "geometry3d"
    assert result.analysis["bounds"] == {
        "x": [-2.0, 1000.0],
        "y": [-1000.0, 2.0],
        "z": [0.0, 10.0],
    }

    geometry["points"][4]["x"] = 1000.25
    errors = validate_spec(_pyramid_spec(geometry))
    assert any("vượt quá giới hạn" in item for item in errors)


def test_geometry3d_shapes_valid():
    geometry = {
        "points": [{"id": "O", "x": 0, "y": 0, "z": 0}],
        "elements": [
            {"type": "sphere", "center": "O", "radius": 2, "color": "#2563eb"},
            {"type": "cylinder", "center": [0, 0, 0], "radius": 1, "height": 3},
            {"type": "cone", "center": [0, 0, 0], "radius": 1, "height": 2},
            {"type": "box", "center": [0, 0, 0], "size": [2, 3, 4]},
            {
                "type": "vector",
                "pointIds": ["O", "P"],
                "color": "#dc2626",
            },
            {"type": "label", "text": "O", "pointId": "O"},
        ],
    }
    geometry["points"].append({"id": "P", "x": 1, "y": 2, "z": 3})
    spec = _pyramid_spec(geometry)
    assert validate_spec(spec) == []


def test_geometry3d_rejects_bad_geometry():
    assert any("ít nhất" in item for item in validate_spec(_pyramid_spec({})))
    bad_type = _pyramid_spec(
        {"points": [], "elements": [{"type": "cuboid3d"}]}
    )
    assert any("không hỗ trợ" in item for item in validate_spec(bad_type))

    missing_point = _pyramid_spec(
        {
            "points": [{"id": "A", "x": 0, "y": 0, "z": 0}],
            "elements": [{"type": "segment", "pointIds": ["A", "Z"]}],
        }
    )
    assert any("Z" in item for item in validate_spec(missing_point))

    bad_radius = _pyramid_spec(
        {
            "points": [],
            "elements": [
                {"type": "sphere", "center": [0, 0, 0], "radius": 0},
                {"type": "cylinder", "center": [0, 0, 0], "radius": 1, "height": -1},
            ],
        }
    )
    errors = validate_spec(bad_radius)
    assert len(errors) >= 2

    missing_z = _pyramid_spec(
        {"points": [{"id": "A", "x": 0, "y": 0}], "elements": []}
    )
    assert any("z" in item for item in validate_spec(missing_z))

    bad_face = _pyramid_spec(
        {
            "points": [
                {"id": "A", "x": 0, "y": 0, "z": 0},
                {"id": "B", "x": 1, "y": 0, "z": 0},
            ],
            "elements": [{"type": "polyhedron", "faces": [["A", "B"]]}],
        }
    )
    assert any("mặt" in item for item in validate_spec(bad_face))

    too_many = _pyramid_spec(
        {
            "points": [
                {"x": index, "y": 0, "z": 0}
                for index in range(201)
            ],
            "elements": [],
        }
    )
    assert any("tối đa" in item for item in validate_spec(too_many))
