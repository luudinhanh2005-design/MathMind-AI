"""Tests for TASK 07.2: sampling standardization, manifest reliability, taxonomy.

Các test này không gọi llama-server thật; chỉ kiểm tra payload/config/manifest
và artifact taxonomy được tạo từ trace TASK 06.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

import pandas as pd

import local_llm
from benchmark_manifest import (
    build_start_manifest,
    finalize_manifest,
    git_info,
    hardware_info,
    mark_interrupted,
    utc_iso,
    write_manifest,
)

PROJECT_ROOT = Path(__file__).resolve().parents[1]
TASK06_RUN = PROJECT_ROOT / "data" / "evaluation" / "runs" / "task06_trace_norag_nocache_20261208"
TAXONOMY_CSV = PROJECT_ROOT / "reports" / "geometry_task07" / "08_unsupported_taxonomy.csv"
ALLOWED_CATEGORIES = {
    "Triangle",
    "Circle",
    "Quadrilateral",
    "Polygon",
    "Coordinate",
    "Solid",
    "Multi-step",
    "Diagram-dependent",
    "Target-extraction",
    "Insufficient-data",
    "Other",
    "UNKNOWN",
}


# ---------------------------------------------------------------------------
# Sampling tests
# ---------------------------------------------------------------------------
def test_sampling_overrides_read_env(monkeypatch):
    monkeypatch.setenv("LOCAL_TEMPERATURE", "0")
    monkeypatch.setenv("LOCAL_TOP_P", "0.9")
    monkeypatch.setenv("LOCAL_TOP_K", "20")
    monkeypatch.setenv("LOCAL_MIN_P", "0.05")
    monkeypatch.setenv("LOCAL_REPEAT_PENALTY", "1.0")
    monkeypatch.setenv("LOCAL_SEED", "42")

    overrides = local_llm.local_sampling_overrides()

    assert overrides["temperature"] == 0.0
    assert overrides["top_p"] == 0.9
    assert overrides["top_k"] == 20
    assert overrides["min_p"] == 0.05
    assert overrides["repeat_penalty"] == 1.0
    assert overrides["seed"] == 42


def test_sampling_overrides_ignore_unset(monkeypatch):
    for name in (
        "LOCAL_TEMPERATURE",
        "LOCAL_TOP_P",
        "LOCAL_TOP_K",
        "LOCAL_MIN_P",
        "LOCAL_REPEAT_PENALTY",
        "LOCAL_REPEAT_LAST_N",
        "LOCAL_PRESENCE_PENALTY",
        "LOCAL_FREQUENCY_PENALTY",
        "LOCAL_SEED",
    ):
        monkeypatch.delenv(name, raising=False)
    assert local_llm.local_sampling_overrides() == {}


def test_payload_contains_explicit_sampling(monkeypatch):
    monkeypatch.setenv("LOCAL_TEMPERATURE", "0")
    monkeypatch.setenv("LOCAL_TOP_K", "20")
    monkeypatch.setenv("LOCAL_MIN_P", "0.05")
    monkeypatch.setenv("LOCAL_REPEAT_PENALTY", "1.0")
    monkeypatch.setenv("LOCAL_SEED", "42")

    payload = local_llm._gguf_payload(
        [{"role": "user", "content": "x"}], 128, 0.2, 0.9
    )

    assert payload["temperature"] == 0.0
    assert payload["top_k"] == 20
    assert payload["min_p"] == 0.05
    assert payload["repeat_penalty"] == 1.0
    assert payload["seed"] == 42

    last = local_llm.last_request_sampling()
    assert last["temperature"] == 0.0
    assert last["seed"] == 42
    assert last["top_k"] == 20


def test_payload_does_not_send_seed_when_unset(monkeypatch):
    monkeypatch.delenv("LOCAL_SEED", raising=False)
    payload = local_llm._gguf_payload(
        [{"role": "user", "content": "x"}], 128, 0.0, 0.9
    )
    assert "seed" not in payload


def test_payload_keeps_backward_compatible_temperature(monkeypatch):
    for name in ("LOCAL_TEMPERATURE", "LOCAL_TOP_P", "LOCAL_SEED"):
        monkeypatch.delenv(name, raising=False)
    payload = local_llm._gguf_payload(
        [{"role": "user", "content": "x"}], 128, 0.2, 0.9
    )
    assert payload["temperature"] == 0.2
    assert payload["top_p"] == 0.9


# ---------------------------------------------------------------------------
# Manifest tests
# ---------------------------------------------------------------------------
def _minimal_manifest(client_sampling=None, props=None) -> dict:
    return build_start_manifest(
        run_id="unit_test_run",
        dataset_path="data/evaluation/rag_eval_geometry.csv",
        dataset_sha256="abc",
        question_ids=[1, 2, 3],
        eval_csv_rows=3,
        model_path=None,
        model_name_value="local",
        server={},
        props=props or {},
        config_snapshot={"temperature": 0.2},
        args={"limit": 3},
        execution={"workers": 1, "geometry_solver_enabled": False},
        prompt_version="test",
        evaluator_hash="deadbeef",
        git={"available": False, "commit": "UNKNOWN"},
        hardware={"os": "test"},
        started_epoch=time.time() - 1.0,
        client_sampling=client_sampling,
    )


def test_manifest_start_and_finalize(tmp_path):
    manifest = _minimal_manifest()
    assert manifest["start_time_utc"]
    assert manifest["end_time_utc"] is None
    assert manifest["status"] == "running"

    path = tmp_path / "manifest.json"
    write_manifest(path, manifest)
    loaded = json.loads(path.read_text(encoding="utf-8"))
    assert loaded["run_id"] == "unit_test_run"

    final = finalize_manifest(
        loaded,
        summary={
            "num_questions": 3,
            "num_evaluated": 3,
            "num_errors": 0,
            "accuracy": 0.5,
            "evaluator": {"pass": 1, "fail": 2, "unparseable": 0},
        },
        ended_epoch=time.time(),
        run_status="completed",
        model_sha256="cafe",
        request_sampling={"temperature": 0.0, "seed": 42},
    )
    assert final["end_time_utc"] is not None
    assert final["duration_seconds"] is not None and final["duration_seconds"] >= 0
    assert final["status"] == "completed"
    assert final["model"]["model_sha256"] == "cafe"
    assert final["sampling"]["request_sampling_parameters"]["seed"] == 42
    assert final["result"]["accuracy"] == 0.5


def test_manifest_missing_fields_do_not_crash(tmp_path):
    manifest = build_start_manifest(
        run_id="missing_fields",
        dataset_path="does_not_exist.csv",
        dataset_sha256=None,
        question_ids=[],
        eval_csv_rows=0,
        model_path=None,
        model_name_value=None,
        server={},
        props={},
        config_snapshot={},
        args={},
        execution={},
        prompt_version=None,
        evaluator_hash=None,
        git={"available": False, "commit": "UNKNOWN"},
        hardware={},
        started_epoch=time.time(),
    )
    final = finalize_manifest(
        manifest, summary={}, ended_epoch=time.time(), run_status="failed", error="boom"
    )
    path = tmp_path / "manifest.json"
    write_manifest(path, final)
    loaded = json.loads(path.read_text(encoding="utf-8"))
    assert loaded["status"] == "failed"
    assert loaded["error"] == "boom"
    assert loaded["result"]["accuracy"] is None


def test_git_info_is_unknown_or_valid_hash():
    info = git_info(PROJECT_ROOT)
    if info["available"]:
        assert len(info["commit"]) == 40
        assert info["branch"]
    else:
        assert info["commit"] == "UNKNOWN"


def test_hardware_info_has_os():
    info = hardware_info()
    assert info["os"]
    assert "cpu" in info and "gpu" in info


def test_utc_iso_format():
    value = utc_iso(0)
    assert value.startswith("1970-01-01T00:00:00")


# ---------------------------------------------------------------------------
# Taxonomy tests
# ---------------------------------------------------------------------------
def _trace_rows() -> pd.DataFrame:
    pred = pd.read_csv(TASK06_RUN / "predictions.csv")
    records = []
    for _, row in pred.iterrows():
        raw = row.get("geometry_trace")
        trace = json.loads(raw) if isinstance(raw, str) and raw.strip() else {}
        records.append(
            {
                "id": int(row["id"]),
                "solver_status": trace.get("solver_status", ""),
                "solver_executed": bool(trace.get("solver_executed")),
            }
        )
    return pd.DataFrame(records)


def test_taxonomy_covers_all_unsupported_records():
    traces = _trace_rows()
    unsupported_ids = set(
        traces.loc[traces["solver_status"] == "UNSUPPORTED", "id"].tolist()
    )
    taxonomy = pd.read_csv(TAXONOMY_CSV)

    assert len(taxonomy) == len(unsupported_ids)
    assert set(taxonomy["question_id"].tolist()) == unsupported_ids
    assert taxonomy["question_id"].is_unique
    assert (taxonomy["solver_status"] == "UNSUPPORTED").all()


def test_taxonomy_primary_categories_are_valid():
    taxonomy = pd.read_csv(TAXONOMY_CSV)
    assert set(taxonomy["primary_category"]).issubset(ALLOWED_CATEGORIES)
    assert taxonomy["primary_category"].notna().all()


def test_taxonomy_does_not_mark_unsupported_as_solved():
    taxonomy = pd.read_csv(TAXONOMY_CSV)
    assert not (taxonomy["solver_status"] == "solved").any()


def test_taxonomy_matches_known_counts():
    traces = _trace_rows()
    unsupported = int((traces["solver_status"] == "UNSUPPORTED").sum())
    solved = int((traces["solver_status"] == "solved").sum())
    taxonomy = pd.read_csv(TAXONOMY_CSV)
    assert len(taxonomy) == unsupported
    assert unsupported == 69  # verified directly from trace TASK 06
    assert solved == 2


def test_taxonomy_failure_type_derived_from_trace_fallback():
    taxonomy = pd.read_csv(TAXONOMY_CSV)
    mapping = {
        "solver_unsupported": "unsupported_subtype",
        "target_not_ok": "target_extraction",
    }
    mismatched = taxonomy[
        taxonomy["fallback_reason"].map(mapping) != taxonomy["failure_type"]
    ]
    assert mismatched.empty


def test_taxonomy_candidate_selection_is_consistent():
    taxonomy = pd.read_csv(TAXONOMY_CSV)
    candidates = taxonomy[taxonomy["expansion_candidate"] != "NONE"]
    assert set(candidates["question_id"].astype(int)) == {
        3035,
        3188,
        3218,
        3362,
        3158,
        3375,
        3082,
    }
    assert (candidates["solver_eligible"] == True).all()  # noqa: E712
    assert (candidates["failure_type"] == "unsupported_subtype").all()
    assert (candidates["current_verdict"] != "PASS").all()
    assert (candidates["has_diagram"] == False).all()  # noqa: E712


# ---------------------------------------------------------------------------
# TASK 07.2 manifest hardening
# ---------------------------------------------------------------------------
def test_manifest_records_effective_and_provider_sampling(tmp_path):
    client = {
        "temperature": 0.0,
        "top_p": 0.9,
        "top_k": 20,
        "min_p": 0.05,
        "repeat_penalty": 1.0,
        "seed": 42,
        "max_tokens": 1536,
        "enable_thinking": False,
    }
    manifest = _minimal_manifest(client_sampling=client)
    assert manifest["sampling"]["client_effective_sampling"]["temperature"] == 0.0
    assert manifest["sampling"]["client_effective_sampling"]["seed"] == 42
    assert manifest["sampling"]["provider_config"]["temperature"] == 0.2
    assert manifest["manifest_schema_version"] == "task072/1"

    path = tmp_path / "manifest.json"
    write_manifest(path, manifest)
    assert json.loads(path.read_text(encoding="utf-8"))["run_id"] == "unit_test_run"


def test_finalize_separates_explicit_and_inherited_sampling():
    props = {
        "default_generation_settings": {
            "params": {
                "temperature": 0.6,
                "top_p": 0.95,
                "top_k": 20,
                "min_p": 0.05,
                "repeat_penalty": 1.0,
                "repeat_last_n": 64,
                "presence_penalty": 0.0,
                "frequency_penalty": 0.0,
                "seed": 4294967295,
            }
        }
    }
    manifest = _minimal_manifest(
        client_sampling={"temperature": 0.0, "seed": 42, "max_tokens": 1536},
        props=props,
    )
    final = finalize_manifest(
        manifest,
        summary={"num_questions": 3, "num_evaluated": 3, "accuracy": 0.5},
        ended_epoch=time.time(),
        model_sha256="cafe",
        request_sampling={
            "temperature": 0.0,
            "top_p": 0.9,
            "top_k": 20,
            "min_p": 0.05,
            "repeat_penalty": 1.0,
            "repeat_last_n": None,
            "presence_penalty": None,
            "frequency_penalty": None,
            "seed": 42,
            "max_tokens": 1536,
        },
    )
    sampling = final["sampling"]
    assert sampling["regime"] == "greedy"
    assert sampling["resolved_effective_sampling"]["temperature"] == 0.0
    assert sampling["resolved_effective_sampling"]["repeat_last_n"] == 64
    assert sampling["resolved_effective_sampling"]["presence_penalty"] == 0.0
    assert set(sampling["inherited_from_server_defaults"]) >= {
        "repeat_last_n",
        "presence_penalty",
        "frequency_penalty",
    }
    assert "top_k" not in sampling["inherited_from_server_defaults"]


def test_mark_interrupted_marks_running_once(tmp_path):
    manifest = _minimal_manifest()
    path = tmp_path / "manifest.json"
    write_manifest(path, manifest)

    assert mark_interrupted(path) is True
    loaded = json.loads(path.read_text(encoding="utf-8"))
    assert loaded["status"] == "interrupted"
    assert loaded["end_time_utc"] is not None
    assert loaded["duration_seconds"] is not None

    assert mark_interrupted(path) is False

    final = finalize_manifest(
        loaded,
        summary={"num_questions": 3, "num_evaluated": 3, "accuracy": 0.5},
        ended_epoch=time.time(),
        run_status="completed",
    )
    write_manifest(path, final)
    assert mark_interrupted(path) is False
    assert json.loads(path.read_text(encoding="utf-8"))["status"] == "completed"

