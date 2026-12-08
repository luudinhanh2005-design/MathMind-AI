from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ai_engine.geometry import SOLVED, UNSUPPORTED, parse, solve


CSV = ROOT / "data" / "evaluation" / "rag_eval_geometry.csv"


def _row(qid: int) -> dict:
    df = pd.read_csv(CSV)
    row = df[df["id"] == qid].iloc[0].to_dict()
    return row


def _solve_id(qid: int):
    row = _row(qid)
    problem = parse(str(row["problem_vi"]))
    solution = solve(problem)
    return problem, solution


def test_target_extraction_given_volume_asks_height():
    # 3071-like: volume mentioned as given, question asks for height.
    problem = parse(
        "Một hình trụ tròn thẳng với bán kính 2 inch và chiều cao 1 inch có cùng thể tích với "
        "một hình trụ tròn thẳng thứ hai. Bán kính của hình trụ thứ hai là 1 inch. "
        "Số inch trong chiều cao của hình trụ thứ hai là bao nhiêu?"
    )
    ex = problem.target_extraction
    assert ex is not None
    rels = [t.relation for t in ex.requested_targets]
    assert "volume" not in rels
    assert "height" in rels or "length" in rels
    sol = solve(problem)
    assert sol.status != SOLVED or "volume" not in sol.method


def test_target_extraction_shaded_region_abstains():
    problem = parse(
        "Cho hình vuông cạnh 4 cm có hai hình tròn bên trong. Tính diện tích vùng tô đậm."
    )
    ex = problem.target_extraction
    assert ex is not None
    assert ex.target_object_hint == "shaded_region"
    sol = solve(problem)
    assert sol.status == UNSUPPORTED


def test_target_extraction_coordinate_not_area():
    # 3140-like: area mentioned as condition, question asks for coordinates.
    _, sol = _solve_id(3140)
    assert sol.status == UNSUPPORTED  # no safe coordinate-split solver


def test_target_extraction_regular_polygon_side_not_angle():
    # 3082-like: mentions "mỗi góc" in givens, asks for side length.
    _, sol = _solve_id(3082)
    assert sol.status == UNSUPPORTED


def test_target_extraction_inscribed_triangle_area_abstains():
    _, sol = _solve_id(3242)
    assert sol.status == UNSUPPORTED


def test_regression_protected_cases_still_solved():
    # 3162 quadrilateral shoelace area
    p3162, s3162 = _solve_id(3162)
    assert p3162.target_extraction.requested_targets[0].relation == "area"
    assert s3162.status == SOLVED
    assert s3162.final_answer.strip() == "9"

    # 3234 triangle shoelace area
    p3234, s3234 = _solve_id(3234)
    assert p3234.target_extraction.requested_targets[0].relation == "area"
    assert s3234.status == SOLVED
    assert s3234.final_answer.strip() == "12"

    # 3276 polygon angle sum
    p3276, s3276 = _solve_id(3276)
    assert p3276.target_extraction.requested_targets[0].relation == "angle_sum"
    assert s3276.status == SOLVED
    assert "720" in s3276.final_answer


def test_false_positive_cases_do_not_solve_wrong_target():
    false_positive_ids = [3071, 3072, 3082, 3114, 3140, 3171, 3242, 3381]
    for qid in false_positive_ids:
        problem, solution = _solve_id(qid)
        assert solution.status != SOLVED, (
            f"id={qid} unexpectedly SOLVED method={solution.method} answer={solution.final_answer} "
            f"targets={[t.to_dict() for t in problem.target_extraction.requested_targets] if problem.target_extraction else None}"
        )
