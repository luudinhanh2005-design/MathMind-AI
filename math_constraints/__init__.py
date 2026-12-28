"""Hệ thống điều kiện ràng buộc deterministic cho MathMind.

API chính:
- ``check_pre_solve(question)``
- ``check_roots(question, roots)``
- ``check_answer(question, extracted_answer)``
- ``validate_geometry_spec(spec)``
- ``validate_geometry_solution(problem, solution)``
- ``check_advisory(question, answer, steps)`` (làn B, không bao giờ FAIL)

Nguyên tắc: mặc định UNKNOWN, không chấm oan.
"""

from __future__ import annotations

import os

from .context import (
    Bound,
    QuantityType,
    QuestionContext,
    TargetType,
    detect_angle_unit,
    extract_context,
    extract_target,
    extract_var_domain_hints,
)
from .units import (
    UnitMention,
    canonical_unit,
    extract_units,
    mixed_units,
    normalize_unit,
    to_canonical,
    unit_dimension,
)
from .precision import (
    decimal_places,
    is_approximate_root,
    root_tolerance,
    split_root_text,
)
from .advisory import (
    ADVISORY_ENABLED,
    check_absolute_minimum,
    check_advisory,
    check_am_gm_bound,
    check_binary_solution,
    check_box_constraint,
    check_cauchy_schwarz,
    check_continuity_at_point,
    check_extremum_condition,
    check_geometric_series_convergence,
    check_integer_solution,
    check_kkt_stationarity,
    check_monotonic_claim,
    check_square_minimum,
)
from .domain import check_answer, check_domain_value
from .analytic import (
    check_point_circle_coordinates,
    check_point_on_circle_coordinates,
    check_point_on_line,
    check_point_on_line_slope,
    check_point_on_plane,
    check_point_on_sphere,
    check_vectors_coplanar_3d,
    check_vectors_parallel_2d,
    check_vectors_perpendicular_2d,
    check_vectors_perpendicular_3d,
)
from .solid import (
    check_line_plane_relation,
    check_section_points_in_plane,
    check_solid_text,
    check_sphere_circumscribed_cylinder,
    check_sphere_inscribed_cylinder,
)
from .coordinate_rules import check_coordinate_givens
from .geometry_rules import (
    check_altitude_legs,
    check_altitude_projection,
    check_angle_side_order,
    check_ceva,
    check_chord_length,
    check_circles_position,
    check_cyclic_quadrilateral,
    check_geometry_givens,
    check_heron_area,
    check_law_of_cosines,
    check_line_angle_range,
    check_line_circle_position,
    check_menelaus,
    check_perpendicular_shortest,
    check_point_circle_position,
    check_polygon_angle_sum,
    check_power_of_point,
    check_pythagoras,
    check_quadrilateral_classification,
    check_right_triangle_sides,
    check_tangential_quadrilateral,
    check_triangle_angle_range,
    check_triangle_area_bound,
    check_triangle_inequality,
    check_vector_angle_range,
)
from .geometry_structured import validate_geometry_solution
from .pre_solve import check_pre_solve
from .roots import check_roots, check_roots_report
from .completeness import check_missing_roots, is_cmp_enabled
from .pipeline import evaluate_answer, is_pipeline_enabled
from .checklist import (
    build_checklist,
    ensure_verification_checklist,
    extract_roots_from_answer,
    parameter_boundary_items,
)
from .answer_extractor import (
    extract_boxed_contents,
    needs_extraction,
    normalize_answer,
    render_answer,
    try_check_answer,
)
from .step_verifier import (
    check_solution_steps,
    split_solution_steps,
    verify_solution_steps,
    verify_step_equivalence,
)
from .observability import (
    maybe_record,
    record_evaluation,
    summarize_unknown,
)
from .self_correction import (
    build_retry_prompt,
    build_solver_prompt,
    solve_with_self_correction,
)
from .consistency import check_solution_consistency
from .geometry_theorem import (
    GeometryTheorem,
    THEOREMS,
    check_theorem_applies,
    get_theorem,
    list_theorems,
    suggest_theorems,
)
from .geometry_planner import ProofPlanner, ProofStep
from .geometry_obligation import ObligationTracker, ProofObligation
from .sandbox import BudgetExceeded, SandboxError, run_with_budget
from .equivalence import (
    expressions_equivalent,
    numeric_spot_check,
    symbolic_difference,
)
from .intervals import parse_set, sets_equivalent
from .trig_rules import (
    angles_equivalent,
    check_angle_ambiguity,
    check_trig_range,
    explicit_angle_unit,
    parse_angle,
)
from .algebra_rules import (
    check_parameter_condition_from_text,
    check_quadratic_claim_from_text,
    check_quadratic_discriminant,
    check_quadratic_from_text,
    check_quadratic_sign_case,
    check_sin_cos_equation,
    check_sin_cos_from_text,
    check_sin_cos_value,
    check_sin_cos_value_from_text,
    check_vieta,
)
from .systems import (
    check_system_answer,
    check_system_classification,
    classify_linear_system,
    extract_linear_system,
)
from .optimize import check_linear_program_feasible, check_linear_constraints_from_text
from .status import (
    ConstraintReport,
    ConstraintResult,
    Status,
    fail_result,
    make_report,
    merge_reports,
    pass_result,
    unknown_result,
)

__all__ = [
    "ADVISORY_ENABLED",
    "Bound",
    "ConstraintReport",
    "ConstraintResult",
    "QuantityType",
    "QuestionContext",
    "Status",
    "TargetType",
    "UnitMention",
    "check_absolute_minimum",
    "check_advisory",
    "check_am_gm_bound",
    "check_answer",
    "check_binary_solution",
    "check_box_constraint",
    "check_cauchy_schwarz",
    "check_continuity_at_point",
    "check_domain_value",
    "check_extremum_condition",
    "check_geometric_series_convergence",
    "check_integer_solution",
    "check_kkt_stationarity",
    "check_monotonic_claim",
    "check_square_minimum",
    "check_line_plane_relation",
    "check_point_circle_coordinates",
    "check_point_on_circle_coordinates",
    "check_point_on_line",
    "check_point_on_line_slope",
    "check_point_on_plane",
    "check_point_on_sphere",
    "check_section_points_in_plane",
    "check_solid_text",
    "check_sphere_circumscribed_cylinder",
    "check_sphere_inscribed_cylinder",
    "check_vectors_coplanar_3d",
    "check_vectors_parallel_2d",
    "check_vectors_perpendicular_2d",
    "check_vectors_perpendicular_3d",
    "check_altitude_legs",
    "check_altitude_projection",
    "check_angle_side_order",
    "check_ceva",
    "check_chord_length",
    "check_circles_position",
    "check_cyclic_quadrilateral",
    "check_coordinate_givens",
    "check_geometry_givens",
    "check_heron_area",
    "check_law_of_cosines",
    "check_line_angle_range",
    "check_line_circle_position",
    "check_menelaus",
    "check_perpendicular_shortest",
    "check_point_circle_position",
    "check_polygon_angle_sum",
    "check_power_of_point",
    "check_pre_solve",
    "check_pythagoras",
    "check_quadrilateral_classification",
    "check_right_triangle_sides",
    "check_roots",
    "check_roots_report",
    "check_tangential_quadrilateral",
    "check_triangle_angle_range",
    "check_triangle_area_bound",
    "check_triangle_inequality",
    "check_vector_angle_range",
    "check_system_answer",
    "check_system_classification",
    "classify_linear_system",
    "extract_linear_system",
    "extract_context",
    "extract_target",
    "extract_units",
    "extract_var_domain_hints",
    "detect_angle_unit",
    "angles_equivalent",
    "check_angle_ambiguity",
    "check_trig_range",
    "explicit_angle_unit",
    "parse_angle",
    "check_missing_roots",
    "is_cmp_enabled",
    "evaluate_answer",
    "is_pipeline_enabled",
    "build_checklist",
    "ensure_verification_checklist",
    "extract_roots_from_answer",
    "parameter_boundary_items",
    # Step-by-step verifier + LLM output extractor + self-correction.
    "check_solution_steps",
    "split_solution_steps",
    "verify_solution_steps",
    "verify_step_equivalence",
    "extract_boxed_contents",
    "needs_extraction",
    "normalize_answer",
    "render_answer",
    "try_check_answer",
    "build_retry_prompt",
    "build_solver_prompt",
    "solve_with_self_correction",
    "check_solution_consistency",
    "GeometryTheorem",
    "THEOREMS",
    "check_theorem_applies",
    "get_theorem",
    "list_theorems",
    "suggest_theorems",
    "ProofPlanner",
    "ProofStep",
    "ObligationTracker",
    "ProofObligation",
    "maybe_record",
    "record_evaluation",
    "summarize_unknown",
    "BudgetExceeded",
    "SandboxError",
    "run_with_budget",
    "expressions_equivalent",
    "numeric_spot_check",
    "symbolic_difference",
    "parse_set",
    "sets_equivalent",
    "canonical_unit",
    "mixed_units",
    "normalize_unit",
    "to_canonical",
    "unit_dimension",
    "fail_result",
    "make_report",
    "merge_reports",
    "pass_result",
    "unknown_result",
    "validate_geometry_spec",
    "validate_geometry_solution",
    # P2 (mặc định tắt, bảo vệ bởi MATH_CONSTRAINTS_P2_ENABLED).
    "check_quadratic_claim_from_text",
    "check_quadratic_discriminant",
    "check_quadratic_from_expressions",
    "check_quadratic_from_text",
    "check_quadratic_sign_case",
    "check_sin_cos_equation",
    "check_sin_cos_from_text",
    "check_sin_cos_value",
    "check_sin_cos_value_from_text",
    "check_vieta",
    "check_linear_program_feasible",
    "check_linear_constraints_from_text",
    "check_parameter_condition_from_text",
    "decimal_places",
    "is_approximate_root",
    "root_tolerance",
    "split_root_text",
    "P2_ENABLED",
    "is_p2_enabled",
    "warmup",
]


P2_ENABLED = os.environ.get("MATH_CONSTRAINTS_P2_ENABLED", "0") == "1"


def is_p2_enabled() -> bool:
    """Bật/tắt rule P2 qua biến môi trường ``MATH_CONSTRAINTS_P2_ENABLED=1``."""

    return P2_ENABLED


def warmup() -> None:
    """Nạp trước SymPy/parser để request đầu không phải trả giá cold-start.

    Gọi hàm này từ thread khởi động nền của backend; lỗi ở đây không được làm
    hỏng ứng dụng.
    """

    try:
        from .algebra_rules import check_quadratic_from_text, check_sin_cos_from_text

        check_quadratic_from_text("x^2 - 3x + 2 = 0", [1.0, 2.0])
        check_sin_cos_from_text("3 sin x + 4 cos x = 5")
        check_sin_cos_from_text("2 sin x + 3 cos x = 4")
    except Exception:  # noqa: BLE001 - warmup lỗi thì bỏ qua
        pass

    if is_pipeline_enabled():
        try:
            from .sandbox import warmup as _sandbox_warmup

            _sandbox_warmup()
        except Exception:  # noqa: BLE001 - worker là tùy chọn
            pass


def _iter_reference_names(entry) -> list[str]:
    """Lấy tên điểm tham chiếu từ một entry segment/line/circle (best-effort)."""

    if isinstance(entry, str):
        # Dạng "AB" hoặc "A,B".
        cleaned = entry.replace(",", "").replace(" ", "")
        if 2 <= len(cleaned) <= 4 and cleaned.isalpha():
            return [char for char in cleaned]
        return []
    if isinstance(entry, (list, tuple)):
        return [item for item in entry if isinstance(item, str)]
    if isinstance(entry, dict):
        for key in ("points", "through", "endpoints", "center", "centers"):
            value = entry.get(key)
            if isinstance(value, str):
                return [value]
            if isinstance(value, (list, tuple)):
                return [item for item in value if isinstance(item, str)]
    return []


def validate_geometry_spec(spec: dict) -> ConstraintReport:
    """Kiểm tra toàn vẹn tham chiếu điểm trong spec vẽ hình (GEO-08).

    Chỉ kiểm tra khi spec có ``points`` dạng dict. Cấu trúc lạ → UNKNOWN.
    """

    if not isinstance(spec, dict):
        return make_report(
            [unknown_result("GEO-08", "Spec hình vẽ không phải dict.")]
        )
    points = spec.get("points")
    if not isinstance(points, dict):
        return make_report(
            [unknown_result("GEO-08", "Spec không có danh sách điểm dạng dict.")]
        )

    defined = set(points.keys())
    missing: list[str] = []
    for key in ("segments", "lines", "circles", "arcs", "polygons"):
        entries = spec.get(key)
        if not entries:
            continue
        if isinstance(entries, dict):
            entries = list(entries.values())
        if not isinstance(entries, (list, tuple)):
            continue
        for entry in entries:
            for name in _iter_reference_names(entry):
                if name and name not in defined and name not in missing:
                    missing.append(name)

    if missing:
        return make_report(
            [
                fail_result(
                    "GEO-08",
                    "Thiếu định nghĩa điểm tham chiếu trong đặc tả hình vẽ: "
                    + ", ".join(missing),
                    offending_value=missing,
                )
            ]
        )
    return make_report(
        [pass_result("GEO-08", "Không phát hiện tham chiếu điểm thiếu.")]
    )
