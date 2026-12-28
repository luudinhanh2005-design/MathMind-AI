"""Test Phần 3: biện luận tham số m, mốc phát sáng và spec đồ thị."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

BACKEND_DIR = Path(__file__).resolve().parents[1] / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from ai_engine.steps import build_solution, parameter  # noqa: E402
from app.core.engine import _build_visualizations  # noqa: E402
from app.schemas.visualization import (  # noqa: E402
    EvaluateRequest,
    ParameterMilestone,
    VisualizationExpression,
    VisualizationParameter,
    VisualizationSpec,
    Viewport,
)
from app.services.visualization_engine import evaluate_spec, validate_spec  # noqa: E402

QUESTION_A = "Tìm m để phương trình x² - 2x + m = 0 có 2 nghiệm phân biệt"
QUESTION_B = "Tìm m để đường thẳng y = x + m cắt parabol y = x² tại 2 điểm phân biệt"


def test_quadratic_parameter_distinct_roots():
    solution = parameter.build(QUESTION_A)
    assert solution is not None
    assert solution["title"] == "Biện luận tham số m"
    assert solution["source"] == "sympy"
    assert "m < 1" in solution["conclusion"]
    assert len(solution["steps"]) >= 4

    spec = solution["visualizations"][0]
    assert spec["parameters"][0]["name"] == "m"
    assert spec["parameters"][0]["min"] <= 1.0 <= spec["parameters"][0]["max"]
    milestones = spec["parameter_milestones"]
    assert len(milestones) == 1
    milestone = milestones[0]
    assert milestone["name"] == "m"
    assert milestone["value"] == pytest.approx(1.0)
    assert milestone["label"] == "m = 1"
    assert "Δ = 0" in milestone["note"]
    assert milestone["x"] == pytest.approx(1.0)
    assert milestone["y"] == pytest.approx(0.0)
    assert spec["expressions"][0]["expression"] == "m+x^2-2*x"


def test_parameter_variants_double_none_and_at_least_one():
    double = parameter.build("Tìm m để phương trình x² - 2x + m = 0 có nghiệm kép")
    assert double is not None
    assert "m = 1" in double["conclusion"]
    assert double["visualizations"][0]["parameter_milestones"][0]["kind"] == "solution"

    none = parameter.build("Tìm m để phương trình x² - 2x + m = 0 vô nghiệm")
    assert none is not None
    assert "m > 1" in none["conclusion"]

    any_root = parameter.build("Tìm m để phương trình x² - 2x + m = 0 có nghiệm")
    assert any_root is not None
    assert "m ≤ 1" in any_root["conclusion"]


def test_intersection_parameter_line_and_parabola():
    solution = parameter.build(QUESTION_B)
    assert solution is not None
    assert "m > -1/4" in solution["conclusion"]
    spec = solution["visualizations"][0]
    expressions = {item["id"]: item["expression"] for item in spec["expressions"]}
    assert set(expressions.values()) == {"x^2", "m+x"}
    milestone = spec["parameter_milestones"][0]
    assert milestone["value"] == pytest.approx(-0.25)
    assert milestone["label"] == "m = -1/4"
    assert milestone["x"] == pytest.approx(0.5)
    assert milestone["y"] == pytest.approx(0.25)
    assert "tiếp xúc" in milestone["note"]

    tangent = parameter.build(
        "Tìm m để đường thẳng y = x + m tiếp xúc parabol y = x²"
    )
    assert tangent is not None
    assert "m = -1/4" in tangent["conclusion"]


def test_a_zero_case_is_separated_as_special_milestone():
    solution = parameter.build(
        "Tìm m để phương trình (m-1)x² - 2x + m = 0 có 2 nghiệm phân biệt"
    )
    assert solution is not None
    # a = 0 tại m = 1 nên m = 1 bị loại khỏi miền 2 nghiệm phân biệt.
    assert "1 < m" in solution["conclusion"]
    milestones = solution["visualizations"][0]["parameter_milestones"]
    special = [item for item in milestones if item["kind"] == "special"]
    assert len(special) == 1
    assert special[0]["value"] == pytest.approx(1.0)
    assert "a = 0" in special[0]["note"]
    assert "x" not in special[0]


def test_builder_rejects_unclear_or_unsupported_questions():
    rejected = [
        "Tìm m để phương trình x² - 2x + m = 0 có 2 nghiệm dương phân biệt",
        "Tìm m để phương trình x² - 2x + m > 0 có 2 nghiệm phân biệt",
        "Giải phương trình x² - 2x + 1 = 0",
        "Tìm m để phương trình x² - 2x + m = 0 có 2 nghiệm phân biệt và tổng hai nghiệm bằng 3",
    ]
    for question in rejected:
        assert parameter.build(question) is None, question


def test_build_solution_routes_to_parameter_builder_before_quadratic():
    solution = build_solution(QUESTION_A)
    assert solution is not None
    assert solution["title"] == "Biện luận tham số m"
    # Bài bậc hai không có m vẫn đi builder cũ.
    plain = build_solution("Giải phương trình x^2 - 2x - 3 = 0")
    assert plain is not None
    assert plain["title"] != "Biện luận tham số m"


def test_engine_builds_and_validates_parameter_visualization():
    solution = build_solution(QUESTION_A)
    visualizations = _build_visualizations(solution, QUESTION_A)
    assert len(visualizations) == 1
    spec = VisualizationSpec.model_validate(visualizations[0])
    assert validate_spec(spec) == []

    milestone = spec.parameter_milestones[0]
    active = evaluate_spec(
        EvaluateRequest(spec=spec, parameters={"m": milestone.value}, include_samples=False)
    )
    assert active.errors == []
    assert [item["label"] for item in active.analysis["active_milestones"]] == ["m = 1"]
    glowing = [marker for marker in active.markers if marker.highlight]
    assert len(glowing) == 1
    assert glowing[0].kind == "milestone"
    assert glowing[0].x == pytest.approx(1.0)
    assert "Δ = 0" in glowing[0].note

    inactive = evaluate_spec(
        EvaluateRequest(spec=spec, parameters={"m": 0.0}, include_samples=False)
    )
    assert inactive.analysis["active_milestones"] == []
    assert [marker for marker in inactive.markers if marker.highlight] == []


def test_validate_spec_checks_milestone_references_and_range():
    base_spec = VisualizationSpec(
        title="Test",
        kind="graph2d",
        expressions=[
            VisualizationExpression(id="f1", kind="explicit", expression="x^2 + m")
        ],
        parameters=[
            VisualizationParameter(name="m", value=0.0, min=-2.0, max=2.0, step=0.1)
        ],
        viewport=Viewport(x=(-3.0, 3.0), y=(-3.0, 6.0)),
    )
    ok = base_spec.model_copy(
        update={
            "parameter_milestones": [
                ParameterMilestone(name="m", value=1.0, label="m = 1", note="Δ = 0")
            ]
        }
    )
    assert validate_spec(ok) == []

    unknown = base_spec.model_copy(
        update={
            "parameter_milestones": [
                ParameterMilestone(name="k", value=1.0, label="k = 1")
            ]
        }
    )
    assert any("không tồn tại" in error for error in validate_spec(unknown))

    out_of_range = base_spec.model_copy(
        update={
            "parameter_milestones": [
                ParameterMilestone(name="m", value=5.0, label="m = 5")
            ]
        }
    )
    assert any("ngoài khoảng" in error for error in validate_spec(out_of_range))


def test_checklist_links_parameter_boundary_to_solution():
    from math_constraints.checklist import (
        build_checklist,
        mentions_parameter_boundary,
        parameter_boundary_items,
    )

    q_shift = "Tìm m để phương trình (m-1)x² - 2x + m = 0 có 2 nghiệm phân biệt"
    items = parameter_boundary_items(q_shift)
    assert len(items) == 1
    assert items[0]["values"] == ["1"]
    assert "m = 1" in items[0]["message"]
    assert "m = 0" not in items[0]["message"]

    built = build_solution(q_shift)
    assert built is not None
    groups = {g["key"]: g for g in build_checklist(q_shift, built["conclusion"], built)}
    assert groups["bien_tham_so"]["status"] == "pass"
    assert "m = 1" in groups["bien_tham_so"]["detail"]
    assert "a = 0" in groups["bien_tham_so"]["detail"]

    omitted = {
        "steps": [
            {
                "title": "Tính Δ",
                "body": "Δ = 4 - 4(m-1)m = -4m² + 4m + 4",
                "math": ["-4m^2 + 4m + 4 > 0"],
            }
        ],
        "conclusion": "-0.618 < m < 1.618",
    }
    groups_omitted = {g["key"]: g for g in build_checklist(q_shift, omitted["conclusion"], omitted)}
    assert groups_omitted["bien_tham_so"]["status"] == "fail"
    assert "Chưa xét trường hợp a = 0" in groups_omitted["bien_tham_so"]["detail"]
    assert "m = 1" in groups_omitted["bien_tham_so"]["detail"]
    assert not mentions_parameter_boundary(
        "Bước 1: Δ = -4(m-1)m = -4m² + 4m. Tại m = -4 ta có Δ < 0.", q_shift
    )

    q_constant = QUESTION_A
    assert parameter_boundary_items(q_constant) == []
    constant_solution = build_solution(q_constant)
    assert constant_solution is not None
    groups_constant = {
        g["key"]: g
        for g in build_checklist(q_constant, constant_solution["conclusion"], constant_solution)
    }
    assert groups_constant["bien_tham_so"]["status"] == "na"
