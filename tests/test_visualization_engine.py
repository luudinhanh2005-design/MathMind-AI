"""Test engine VisualizationSpec v1 (SymPy, không gọi LLM hay mạng)."""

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
    VisualizationExpression,
    VisualizationMarker,
    VisualizationParameter,
    VisualizationSpec,
    Viewport,
)
from app.services.visualization_engine import (  # noqa: E402
    evaluate_spec,
    from_expression,
    spec_from_legacy_graph,
    validate_spec,
)


def _spec(**overrides) -> VisualizationSpec:
    base = {
        "template": "test",
        "title": "Test",
        "kind": "graph2d",
        "expressions": [
            VisualizationExpression(id="f1", kind="explicit", expression="x^2 - 2*x - 3")
        ],
        "viewport": Viewport(x=(-5.0, 5.0), y=(-6.0, 10.0)),
    }
    base.update(overrides)
    return VisualizationSpec(**base)


def test_from_expression_parabola_samples_and_markers():
    result = from_expression(
        FromExpressionRequest(expression="x^2 - 2*x - 3", kind="explicit")
    )
    assert result.errors == []
    segments = result.samples["f1"]
    assert len(segments) >= 1
    assert sum(len(segment) for segment in segments) > 100

    roots = sorted(
        round(m.x, 3) for m in result.markers if m.kind == "root" and abs(m.x) < 10
    )
    assert roots[:2] == [-1.0, 3.0]
    vertex = next(m for m in result.markers if m.kind == "vertex")
    assert vertex.x == pytest.approx(1.0)
    assert vertex.y == pytest.approx(-4.0)
    intercept = next(m for m in result.markers if m.kind == "intercept")
    assert intercept.y == pytest.approx(-3.0)
    assert result.analysis["verified_by"] == "sympy"
    assert result.analysis["derivative"] == "2*x - 2"


def test_validate_rejects_injection_and_unsafe_powers():
    bad_expressions = [
        '__import__("os")',
        "open('x')",
        "sin(x); os.system('x')",
        "9^9^9",
        "2^(3^4)",
        "2^999",
        "1234567890*x",
    ]
    for expression in bad_expressions:
        spec = _spec(
            expressions=[
                VisualizationExpression(id="f1", kind="explicit", expression=expression)
            ]
        )
        errors = validate_spec(spec)
        assert errors, f"expected rejection for {expression!r}"
        result = evaluate_spec(EvaluateRequest(spec=spec))
        assert result.errors
        assert result.samples == {}


def test_parameters_override_and_auto_markers_are_not_persisted():
    spec = _spec(
        expressions=[
            VisualizationExpression(id="f1", kind="explicit", expression="a*x^2 - 4")
        ],
        parameters=[
            VisualizationParameter(name="a", value=1.0, min=-5.0, max=5.0, step=0.1)
        ],
        # Marker "tự sinh" cũ phải bị loại để không lưu marker sai khi đổi tham số.
        markers=[
            VisualizationMarker(
                x=2.0, y=0.0, label="Nghiệm", kind="root", color="#dc2626"
            ),
            VisualizationMarker(
                x=1.0, y=2.5, label="Điểm tự đặt", kind="point", color="#2563eb", step_id="s2"
            ),
        ],
    )
    up = evaluate_spec(EvaluateRequest(spec=spec, parameters={"a": 1.0}))
    assert up.errors == []
    roots_up = [m for m in up.markers if m.kind == "root"]
    assert sorted(round(m.x, 3) for m in roots_up) == [-2.0, 2.0]
    assert any(m.label == "Điểm tự đặt" and m.step_id == "s2" for m in up.markers)

    down = evaluate_spec(EvaluateRequest(spec=spec, parameters={"a": -1.0}))
    assert down.errors == []
    assert [m for m in down.markers if m.kind == "root"] == []
    vertex = next(m for m in down.markers if m.kind == "vertex")
    assert vertex.x == pytest.approx(0.0)
    assert vertex.y == pytest.approx(-4.0)
    assert [p.name for p in down.spec.parameters] == ["a"]
    assert down.spec.parameters[0].value == pytest.approx(-1.0)
    # Marker auto cũ (x=2) không còn xuất hiện sau khi đổi a = -1.
    assert not any(m.kind == "root" and abs(m.x) < 1e-6 for m in down.markers)
    assert any(m.label == "Điểm tự đặt" for m in down.markers)


def test_parametric_polar_inequality_implicit_samples():
    cases = [
        (
            VisualizationExpression(
                id="p1",
                kind="parametric",
                expression="",
                x_expression="3*cos(t)",
                y_expression="3*sin(t)",
                t_range=(0.0, 2 * math.pi),
            ),
            lambda segs: sum(len(s) for s in segs) > 100,
        ),
        (
            VisualizationExpression(
                id="r1",
                kind="polar",
                expression="3*sin(2*theta)",
                theta_range=(0.0, 2 * math.pi),
            ),
            lambda segs: len(segs) >= 1,
        ),
        (
            VisualizationExpression(
                id="i1", kind="inequality", expression="x^2 - 1", inequality=">="
            ),
            lambda segs: len(segs) >= 1,
        ),
        (
            VisualizationExpression(
                id="c1", kind="implicit", expression="x^2 + y^2 = 9"
            ),
            lambda segs: len(segs) > 20,
        ),
    ]
    for expression, check in cases:
        spec = _spec(
            expressions=[expression],
            viewport=Viewport(x=(-5.0, 5.0), y=(-5.0, 5.0)),
        )
        assert validate_spec(spec) == []
        result = evaluate_spec(EvaluateRequest(spec=spec))
        assert result.errors == []
        segments = result.samples[expression.id]
        assert check(segments), expression.kind

    implicit = cases[-1][0]
    spec = _spec(
        expressions=[implicit], viewport=Viewport(x=(-5.0, 5.0), y=(-5.0, 5.0))
    )
    for segment in evaluate_spec(EvaluateRequest(spec=spec)).samples["c1"][:20]:
        for x, y in segment:
            assert 2.7 < math.hypot(x, y) < 3.3


def test_intersections_between_two_functions():
    spec = _spec(
        expressions=[
            VisualizationExpression(id="f1", kind="explicit", expression="x^2"),
            VisualizationExpression(id="f2", kind="explicit", expression="2*x + 3"),
        ],
        viewport=Viewport(x=(-5.0, 5.0), y=(-5.0, 10.0)),
    )
    result = evaluate_spec(EvaluateRequest(spec=spec))
    intersections = sorted(
        (round(m.x, 3), round(m.y, 3))
        for m in result.markers
        if m.kind == "intersection"
    )
    assert intersections == [(-1.0, 1.0), (3.0, 9.0)]


def test_non_graph_kinds_preserve_markers():
    spec = _spec(
        kind="geometry2d",
        expressions=[],
        markers=[
            VisualizationMarker(
                x=1.0, y=2.0, label="Đỉnh", kind="point", color="#2563eb"
            )
        ],
        geometry={"points": [{"id": "A", "x": 1.0, "y": 2.0, "label": "A"}]},
    )
    assert validate_spec(spec) == []
    result = evaluate_spec(EvaluateRequest(spec=spec))
    assert result.errors == []
    assert result.samples == {}
    assert [m.label for m in result.markers] == ["Đỉnh"]


def test_legacy_graph_adapter_and_invalid_graph():
    assert spec_from_legacy_graph({}) is None
    assert spec_from_legacy_graph({"expression": "   "}) is None
    spec = spec_from_legacy_graph(
        {
            "expression": "2*x^2 - 5*x + 2",
            "x_range": [-1, 3],
            "y_range": [-2, 6],
            "samples": [[0, 2]],
            "points": [
                {"x": 1.25, "y": -1.125, "label": "Đỉnh"},
                {"x": 0.5, "y": 0, "label": "Nghiệm"},
                {"x": 0.75, "y": 0.5, "label": "Điểm phụ"},
            ],
        },
        title="PT bậc 2",
        step_ids=["s1", "s2"],
    )
    assert spec is not None
    assert spec.viewport.x == (-1.0, 3.0)
    assert spec.step_ids == ["s1", "s2"]
    assert any(m.kind == "vertex" for m in spec.markers)
    assert any(m.kind == "point" and m.label == "Điểm phụ" for m in spec.markers)

    result = evaluate_spec(EvaluateRequest(spec=spec))
    assert result.errors == []
    roots = sorted(round(m.x, 3) for m in result.markers if m.kind == "root")
    assert roots == [0.5, 2.0]
    # Marker tự đặt vẫn được giữ.
    assert any(m.label == "Điểm phụ" for m in result.markers)


def test_attach_solution_attaches_visualizations_without_changing_answer():
    from app.core.engine import _attach_solution, _build_visualizations

    solution = {
        "title": "Giải phương trình bậc hai",
        "source": "sympy",
        "conclusion": "x = 1/2 hoặc x = 2",
        "steps": [{"id": "s1"}, {"id": "s2"}],
        "graph": {
            "expression": "2*x^2 - 5*x + 2",
            "x_range": [-1, 3],
            "y_range": [-2, 6],
            "samples": [[0, 2], [1, -1], [2, 0]],
            "points": [{"x": 1.25, "y": -1.125, "label": "Đỉnh"}],
        },
    }
    assert _build_visualizations({}) == []
    result = {"provider": "test", "answer": "x = 1/2 hoặc x = 2", "solution": solution}
    attached = _attach_solution(result, "2x^2 - 5x + 2 = 0")
    assert attached["answer"] == "x = 1/2 hoặc x = 2"
    assert len(attached["visualizations"]) == 1
    spec = attached["visualizations"][0]
    assert spec["version"] == "1.0"
    assert spec["step_ids"] == ["s1", "s2"]
    assert spec["expressions"][0]["expression"] == "2*x^2 - 5*x + 2"
    assert spec["source"] == "solution"

    blocked = {"provider": "scope_guard", "answer": "Ngoài phạm vi", "solution": {}}
    assert _attach_solution(blocked, "thơ")["visualizations"] == []
