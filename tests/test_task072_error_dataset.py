from __future__ import annotations

import re
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
ERROR_PATH = ROOT / "data" / "evaluation" / "error_analysis" / "error_dataset.csv"
PRED_PATH = ROOT / "data" / "evaluation" / "runs" / "task06_trace_norag_nocache_20261208" / "predictions.csv"
DATASET_PATH = ROOT / "data" / "evaluation" / "rag_eval_geometry.csv"

REQUIRED_COLUMNS = {
    "question_id", "question", "reference_answer", "model_output", "extracted_answer",
    "evaluator_verdict", "difficulty_level", "subject", "subtype", "primary_error",
    "secondary_error", "first_error_step", "error_explanation", "correct_method",
    "correct_answer", "model_capability_gap", "solver_can_help", "sympy_can_verify",
    "rag_can_help", "diagram_dependent", "fine_tuning_candidate", "confidence",
    "evidence_source",
}
VALID_PRIMARY = {
    "wrong_question_interpretation", "missing_given_information", "incorrect_target_extraction",
    "confusing_given_requested", "incorrect_condition_interpretation", "missing_mathematical_knowledge",
    "wrong_theorem", "wrong_formula", "incorrect_definition", "invalid_assumption", "invalid_inference",
    "incorrect_reasoning_chain", "missing_intermediate_step", "wrong_strategy", "contradictory_reasoning",
    "multi_step_failure", "arithmetic_error", "algebraic_manipulation_error", "equation_solving_error",
    "incorrect_simplification", "numerical_approximation_error", "sign_error",
    "incorrect_geometric_relation", "wrong_theorem_application", "incorrect_angle_relation",
    "incorrect_length_relation", "area_volume_formula_error", "diagram_perception_error",
    "coordinate_geometry_error", "missing_geometric_construction", "calculus_error", "limit_error",
    "derivative_error", "integration_error", "function_analysis_error", "number_theory_error",
    "probability_combinatorics_error", "no_final_answer", "wrong_answer_format", "incomplete_answer",
    "answer_extraction_failure", "unsupported_refusal", "output_truncation", "parser_bug", "rag_issue",
    "solver_routing_issue", "verifier_issue", "evaluator_issue", "runtime_issue",
}


def _norm(value) -> str:
    s = str(value).strip()
    try:
        f = float(s)
        if f.is_integer() and "." not in s and "e" not in s.lower():
            return str(int(f))
    except ValueError:
        pass
    return s


def _load():
    return pd.read_csv(ERROR_PATH)


def test_error_dataset_schema_present():
    df = _load()
    assert REQUIRED_COLUMNS.issubset(set(df.columns))
    assert len(df) == 64


def test_error_dataset_ids_match_official_non_pass_questions():
    df = _load()
    pred = pd.read_csv(PRED_PATH)
    expected = set(pred.loc[pred["evaluator_verdict"] != "PASS", "id"].astype(int))
    actual = set(df["question_id"].astype(int))
    assert actual == expected
    assert df["question_id"].isna().sum() == 0
    assert df["question_id"].duplicated().sum() == 0


def test_error_dataset_verdict_and_confidence_valid():
    df = _load()
    assert set(df["evaluator_verdict"]).issubset({"FAIL", "UNPARSEABLE"})
    assert set(df["confidence"]).issubset({"HIGH", "MEDIUM", "LOW"})
    assert set(df["diagram_dependent"].str.upper()).issubset({"YES", "NO"})
    assert set(df["fine_tuning_candidate"].str.upper()).issubset({"YES", "NO"})


def test_error_dataset_taxonomy_labels_valid():
    df = _load()
    assert set(df["primary_error"]).issubset(VALID_PRIMARY)
    secondary = set(df["secondary_error"])
    assert secondary.issubset(VALID_PRIMARY | {"none"})


def test_error_dataset_reference_integrity():
    df = _load()
    ds = pd.read_csv(DATASET_PATH)
    ds_ref = dict(zip(ds["id"].astype(int), ds["reference_answer"]))
    ds_q = dict(zip(ds["id"].astype(int), ds["problem_vi"]))
    for _, row in df.iterrows():
        qid = int(row["question_id"])
        assert _norm(row["reference_answer"]) == _norm(ds_ref[qid])
        assert _norm(row["correct_answer"]) == _norm(row["reference_answer"])
        assert _norm(row["question"]) == _norm(ds_q[qid])


def test_error_dataset_evidence_points_to_source_row():
    df = _load()
    pred = pd.read_csv(PRED_PATH).set_index(pred["id"].astype(int)) if False else pd.read_csv(PRED_PATH)
    pred = pred.set_index(pred["id"].astype(int))
    for _, row in df.iterrows():
        qid = int(row["question_id"])
        src = str(row["evidence_source"])
        m = re.match(r"^data/evaluation/runs/([^/]+)/predictions\.csv#id=(\d+)$", src)
        assert m, src
        assert m.group(1) == "task06_trace_norag_nocache_20261208"
        assert int(m.group(2)) == qid
        assert (ROOT / "data" / "evaluation" / "runs" / m.group(1) / "predictions.csv").exists()
        p = pred.loc[qid]
        assert _norm(row["extracted_answer"]) == _norm(p["prediction"])
        assert row["evaluator_verdict"] == p["evaluator_verdict"]


def test_error_dataset_has_no_missing_required_values():
    df = _load()
    for col in REQUIRED_COLUMNS:
        assert df[col].notna().all(), col
        assert (df[col].astype(str).str.strip() != "").all(), col
