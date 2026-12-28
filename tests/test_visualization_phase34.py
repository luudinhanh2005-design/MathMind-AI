"""Test Phase 3 (AI verify, practice viz, gallery search, events) và Phase 4 (3D)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.schemas.visualization import (  # noqa: E402
    EvaluateRequest,
    FromExpressionRequest,
    VisualizationAiRequest,
    VisualizationExpression,
    VisualizationMarker,
    VisualizationParameter,
    VisualizationSpec,
    Viewport,
)
from app.services import visualization_ai  # noqa: E402
from app.services.visualization_engine import (  # noqa: E402
    evaluate_spec,
    from_expression,
    validate_spec,
    visualizations_from_question,
)


def _spec3d(**overrides) -> VisualizationSpec:
    base = {
        "template": "surface3d",
        "title": "Mat paraboloid",
        "kind": "graph3d",
        "expressions": [
            VisualizationExpression(id="f1", kind="explicit", expression="x^2 + y^2")
        ],
        "viewport": Viewport(x=(-2.0, 2.0), y=(-2.0, 2.0)),
    }
    base.update(overrides)
    return VisualizationSpec(**base)


# ---------------------------------------------------------------------------
# Phase 4 — 3D
# ---------------------------------------------------------------------------


def test_3d_spec_grid_is_limited_to_41x41_points():
    result = evaluate_spec(EvaluateRequest(spec=_spec3d(), include_samples=True))
    assert result.errors == []
    rows = result.samples["f1"]
    assert len(rows) == 41
    assert all(len(row) == 41 for row in rows)
    assert all(len(point) == 3 for row in rows for point in row)
    # z = x^2 + y^2: góc (-2, -2) -> 8
    corner = rows[0][0]
    assert corner[0] == pytest.approx(-2.0)
    assert corner[1] == pytest.approx(-2.0)
    assert corner[2] == pytest.approx(8.0)
    assert result.analysis["verified_by"] == "sympy"
    assert result.analysis["is_surface"] is True
    assert result.analysis["z_min"] == pytest.approx(0.0)
    assert result.analysis["z_max"] == pytest.approx(8.0)


def test_3d_from_expression_and_marker_z():
    result = from_expression(
        FromExpressionRequest(expression="z = x^2 + y^2", space="3d")
    )
    assert result.errors == []
    assert result.spec.kind == "graph3d"
    assert result.spec.expressions[0].expression == "x^2 + y^2"

    marker_spec = _spec3d(markers=[VisualizationMarker(x=1.0, y=2.0, label="P")])
    evaluated = evaluate_spec(EvaluateRequest(spec=marker_spec, include_samples=False))
    assert evaluated.errors == []
    assert evaluated.markers[0].z == pytest.approx(5.0)


def test_3d_rejects_non_explicit_and_bad_expression():
    bad_kind = _spec3d(
        expressions=[
            VisualizationExpression(id="f1", kind="parametric", x_expression="t")
        ]
    )
    assert validate_spec(bad_kind)
    bad_expr = _spec3d(
        expressions=[
            VisualizationExpression(id="f1", kind="explicit", expression="sin(z)")
        ]
    )
    assert validate_spec(bad_expr)


def test_3d_parameters_override_surface():
    spec = _spec3d(
        expressions=[
            VisualizationExpression(id="f1", kind="explicit", expression="a*x^2 + y^2")
        ],
        parameters=[
            VisualizationParameter(name="a", value=1.0, min=-5.0, max=5.0, step=0.1)
        ],
    )
    up = evaluate_spec(EvaluateRequest(spec=spec, parameters={"a": 2.0}, include_samples=True))
    assert up.errors == []
    assert up.samples["f1"][0][0][2] == pytest.approx(12.0)  # 2*4 + 4


# ---------------------------------------------------------------------------
# Phase 3 — Practice + Gallery + AI + events
# ---------------------------------------------------------------------------


def test_visualizations_from_question_extracts_expression_and_skips_missing():
    specs = visualizations_from_question(
        "Cho hàm số y = x^2 - 3x + 2. Tính giá trị nhỏ nhất."
    )
    assert len(specs) == 1
    assert specs[0]["kind"] == "graph2d"
    assert "x^2 - 3x + 2" in specs[0]["expressions"][0]["expression"]
    assert visualizations_from_question("Tính 2 + 3") == []
    assert visualizations_from_question("Cho y = __import__('os')") == []


def test_ai_suggest_valid_is_verified_and_marked(monkeypatch):
    monkeypatch.setattr(
        visualization_ai,
        "_ask_ai",
        lambda prompt: {
            "text": (
                '{"caption": "Keo a de xem parabol mo rong.", '
                '"parameters": [{"name": "a", "value": 1, "min": -3, "max": 3, '
                '"step": 0.2, "label": "He so a"}]}'
            ),
            "provider": "groq",
            "model": "test-model",
        },
    )
    result = visualization_ai.suggest_visualization_with_ai(
        VisualizationAiRequest(expression="a*x^2 - 2*x - 3")
    )
    assert result.errors == []
    assert result.spec.source == "ai_verified"
    assert result.spec.analysis["verified_by"] == "sympy"
    assert "Keo a" in result.spec.caption
    param = next(p for p in result.spec.parameters if p.name == "a")
    assert (param.min, param.max, param.step) == (-3.0, 3.0, 0.2)
    # Mọi thứ vẫn được SymPy kiểm chứng lại.
    assert evaluate_spec(EvaluateRequest(spec=result.spec)).errors == []


def test_ai_suggest_invalid_json_or_bad_params_are_discarded(monkeypatch):
    monkeypatch.setattr(
        visualization_ai,
        "_ask_ai",
        lambda prompt: {"text": "khong phai json", "provider": "groq", "model": "m"},
    )
    base = visualization_ai.suggest_visualization_with_ai(
        VisualizationAiRequest(expression="x^2 - 2")
    )
    assert base.errors == []
    assert base.spec.source == "from_expression"

    monkeypatch.setattr(
        visualization_ai,
        "_ask_ai",
        lambda prompt: {
            "text": '{"caption": "OK", "parameters": [{"name": "a", "min": 5, "max": -5}]}',
            "provider": "groq",
            "model": "m",
        },
    )
    result = visualization_ai.suggest_visualization_with_ai(
        VisualizationAiRequest(expression="a*x^2 - 2")
    )
    assert result.errors == []
    assert result.spec.source == "ai_verified"
    # Khoảng min >= max không được chấp nhận -> giữ mặc định.
    param = next(p for p in result.spec.parameters if p.name == "a")
    assert param.min == -5.0 and param.max == 5.0


def test_ai_returns_base_when_sympy_rejects_candidate(monkeypatch):
    # LLM khong the lam hong bieu thuc vi expression do nguoi dung gui;
    # cap nhat caption vuot 600 ky tu cung bi cat, spec van hop le.
    monkeypatch.setattr(
        visualization_ai,
        "_ask_ai",
        lambda prompt: {
            "text": '{"caption": "' + ("x" * 900) + '"}',
            "provider": "groq",
            "model": "m",
        },
    )
    result = visualization_ai.suggest_visualization_with_ai(
        VisualizationAiRequest(expression="x^2 - 1")
    )
    assert result.errors == []
    assert len(result.spec.caption) <= 600
    assert result.spec.source == "ai_verified"
