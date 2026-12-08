"""Validate the TASK 07.2 error dataset against the source artifacts.

Usage:
    python scripts/validate_error_dataset.py
Exit code 0 = all checks pass, 1 = at least one check failed.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RUN_ID = "task06_trace_norag_nocache_20261208"
ERROR_PATH = ROOT / "data" / "evaluation" / "error_analysis" / "error_dataset.csv"
PRED_PATH = ROOT / "data" / "evaluation" / "runs" / RUN_ID / "predictions.csv"
DATASET_PATH = ROOT / "data" / "evaluation" / "rag_eval_geometry.csv"

REQUIRED_COLUMNS = [
    "question_id", "question", "reference_answer", "model_output", "extracted_answer",
    "evaluator_verdict", "difficulty_level", "subject", "subtype", "primary_error",
    "secondary_error", "first_error_step", "error_explanation", "correct_method",
    "correct_answer", "model_capability_gap", "solver_can_help", "sympy_can_verify",
    "rag_can_help", "diagram_dependent", "fine_tuning_candidate", "confidence",
    "evidence_source",
]

PRIMARY_GROUPS = {
    "wrong_question_interpretation": "A",
    "missing_given_information": "A",
    "incorrect_target_extraction": "A",
    "confusing_given_requested": "A",
    "incorrect_condition_interpretation": "A",
    "missing_mathematical_knowledge": "B",
    "wrong_theorem": "B",
    "wrong_formula": "B",
    "incorrect_definition": "B",
    "invalid_assumption": "B",
    "invalid_inference": "C",
    "incorrect_reasoning_chain": "C",
    "missing_intermediate_step": "C",
    "wrong_strategy": "C",
    "contradictory_reasoning": "C",
    "multi_step_failure": "C",
    "arithmetic_error": "D",
    "algebraic_manipulation_error": "D",
    "equation_solving_error": "D",
    "incorrect_simplification": "D",
    "numerical_approximation_error": "D",
    "sign_error": "D",
    "incorrect_geometric_relation": "E",
    "wrong_theorem_application": "E",
    "incorrect_angle_relation": "E",
    "incorrect_length_relation": "E",
    "area_volume_formula_error": "E",
    "diagram_perception_error": "E",
    "coordinate_geometry_error": "E",
    "missing_geometric_construction": "E",
    "calculus_error": "F",
    "limit_error": "F",
    "derivative_error": "F",
    "integration_error": "F",
    "function_analysis_error": "F",
    "number_theory_error": "F",
    "probability_combinatorics_error": "F",
    "no_final_answer": "G",
    "wrong_answer_format": "G",
    "incomplete_answer": "G",
    "answer_extraction_failure": "G",
    "unsupported_refusal": "G",
    "output_truncation": "G",
    "parser_bug": "H",
    "rag_issue": "H",
    "solver_routing_issue": "H",
    "verifier_issue": "H",
    "evaluator_issue": "H",
    "runtime_issue": "H",
}

ALLOWED_VERDICTS = {"FAIL", "UNPARSEABLE"}
ALLOWED_CONFIDENCE = {"HIGH", "MEDIUM", "LOW"}
ALLOWED_YES_NO = {"YES", "NO"}
ALLOWED_HELP = {"YES", "NO", "PARTIAL"}
ALLOWED_SOLVER_STATUS = {
    "SOLVED", "UNSUPPORTED", "INSUFFICIENT_DATA", "CONTRADICTORY",
    "FAILED", "NOT_RUN", "UNKNOWN",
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


def validate(path: Path = ERROR_PATH) -> list[str]:
    errors: list[str] = []
    if not path.exists():
        return [f"missing {path}"]

    df = pd.read_csv(path)
    missing_cols = [c for c in REQUIRED_COLUMNS if c not in df.columns]
    if missing_cols:
        errors.append(f"missing columns: {missing_cols}")
        return errors

    if len(df) != 64:
        errors.append(f"expected 64 rows, got {len(df)}")

    ids = df["question_id"].astype(int).tolist()
    if len(ids) != len(set(ids)):
        errors.append("duplicate question_id")
    if len(ids) != df["question_id"].nunique():
        errors.append("question_id unique check failed")

    pred = pd.read_csv(PRED_PATH)
    expected_ids = set(pred.loc[pred["evaluator_verdict"] != "PASS", "id"].astype(int))
    if set(ids) != expected_ids:
        errors.append(
            f"id set mismatch: missing={sorted(expected_ids - set(ids))} "
            f"extra={sorted(set(ids) - expected_ids)}"
        )

    ds = pd.read_csv(DATASET_PATH)
    ds_ref = dict(zip(ds["id"].astype(int), ds["reference_answer"]))
    ds_question = dict(zip(ds["id"].astype(int), ds["problem_vi"]))
    pred_by_id = pred.set_index(pred["id"].astype(int))

    for _, row in df.iterrows():
        qid = int(row["question_id"])
        where = f"id={qid}"
        if _norm(row["question"]) != _norm(ds_question.get(qid, "")):
            errors.append(f"{where}: question differs from dataset")
        if _norm(row["reference_answer"]) != _norm(ds_ref.get(qid, "")):
            errors.append(f"{where}: reference_answer differs from dataset")
        if _norm(row["correct_answer"]) != _norm(row["reference_answer"]):
            errors.append(f"{where}: correct_answer != reference_answer")

        if qid in pred_by_id.index:
            src = pred_by_id.loc[qid]
            if _norm(row["extracted_answer"]) != _norm(src["prediction"]):
                errors.append(f"{where}: extracted_answer differs from prediction")
            if _norm(row["model_output"]) != _norm(src["answer"]):
                errors.append(f"{where}: model_output differs from answer")
            if row["evaluator_verdict"] != src["evaluator_verdict"]:
                errors.append(f"{where}: verdict differs from predictions")
            if _norm(row["reference_answer"]) != _norm(src["reference"]):
                errors.append(f"{where}: reference differs from predictions")
        else:
            errors.append(f"{where}: id not found in predictions")

        if row["evaluator_verdict"] not in ALLOWED_VERDICTS:
            errors.append(f"{where}: invalid verdict {row['evaluator_verdict']}")
        if row["primary_error"] not in PRIMARY_GROUPS:
            errors.append(f"{where}: invalid primary_error {row['primary_error']}")
        if row["secondary_error"] != "none" and row["secondary_error"] not in PRIMARY_GROUPS:
            errors.append(f"{where}: invalid secondary_error {row['secondary_error']}")
        if row["secondary_error"] == "none" and row.get("secondary_error_group") != "none":
            errors.append(f"{where}: secondary_error_group should be 'none'")
        if row["primary_error"] in PRIMARY_GROUPS:
            if row.get("primary_error_group") != PRIMARY_GROUPS[row["primary_error"]]:
                errors.append(f"{where}: primary_error_group mismatch")
        if row["confidence"] not in ALLOWED_CONFIDENCE:
            errors.append(f"{where}: invalid confidence {row['confidence']}")
        for col in ["diagram_dependent", "fine_tuning_candidate"]:
            if str(row[col]).upper() not in ALLOWED_YES_NO:
                errors.append(f"{where}: invalid {col}={row[col]}")
        for col in ["solver_can_help", "sympy_can_verify", "rag_can_help"]:
            if str(row[col]).upper() not in ALLOWED_HELP:
                errors.append(f"{where}: invalid {col}={row[col]}")
        if str(row.get("solver_status")) not in ALLOWED_SOLVER_STATUS:
            errors.append(f"{where}: invalid solver_status={row.get('solver_status')}")

        for col in REQUIRED_COLUMNS:
            if pd.isna(row[col]) or str(row[col]).strip() == "":
                errors.append(f"{where}: empty {col}")

        evidence = str(row["evidence_source"])
        m = re.match(r"^data/evaluation/runs/([^/]+)/predictions\.csv#id=(\d+)$", evidence)
        if not m:
            errors.append(f"{where}: malformed evidence_source {evidence}")
        else:
            ev_run, ev_id = m.group(1), int(m.group(2))
            if ev_run != RUN_ID:
                errors.append(f"{where}: evidence run mismatch {ev_run}")
            if ev_id != qid:
                errors.append(f"{where}: evidence id mismatch {ev_id}")
            if not (ROOT / "data" / "evaluation" / "runs" / ev_run / "predictions.csv").exists():
                errors.append(f"{where}: evidence file missing")

    return errors


def main() -> int:
    errors = validate()
    if errors:
        print(f"FAIL: {len(errors)} issue(s)")
        for e in errors:
            print(" -", e)
        return 1
    print("PASS: error dataset is valid (64 rows, schema, taxonomy, evidence, references)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
