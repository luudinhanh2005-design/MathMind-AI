"""Test ghi log có cấu trúc."""

import json

import observability


def test_log_run_writes_jsonl(monkeypatch, tmp_path):
    path = tmp_path / "runs.jsonl"
    monkeypatch.setattr(observability, "RUN_LOG_ENABLED", True)
    monkeypatch.setattr(observability, "RUN_LOG_PATH", path)

    observability.log_run({"question": "Giải x + 1 = 2", "latency": 1.5})
    observability.log_run({"question": "Tính 2 + 3", "latency": 0.5})

    records = observability.read_runs(path)
    assert [record["question"] for record in records] == [
        "Giải x + 1 = 2",
        "Tính 2 + 3",
    ]
    assert records[0]["latency"] == 1.5


def test_log_run_disabled_writes_nothing(monkeypatch, tmp_path):
    path = tmp_path / "runs.jsonl"
    monkeypatch.setattr(observability, "RUN_LOG_ENABLED", False)
    monkeypatch.setattr(observability, "RUN_LOG_PATH", path)

    observability.log_run({"question": "x"})

    assert not path.exists()


def test_log_run_survives_unwritable_path(monkeypatch, tmp_path):
    blocker = tmp_path / "blocker"
    blocker.write_text("not a directory", encoding="utf-8")
    monkeypatch.setattr(observability, "RUN_LOG_ENABLED", True)
    monkeypatch.setattr(observability, "RUN_LOG_PATH", blocker / "runs.jsonl")

    # Không được raise: log lỗi không làm hỏng câu trả lời.
    observability.log_run({"question": "x"})


def test_build_record_includes_metadata():
    record = observability.build_record(answer="1")
    assert record["answer"] == "1"
    assert "ts" in record
    assert "git_commit" in record
    assert "config_hash" in record


def test_config_hash_is_stable():
    assert observability.config_hash() == observability.config_hash()


def test_read_runs_skips_broken_lines(tmp_path):
    path = tmp_path / "runs.jsonl"
    path.write_text(
        json.dumps({"a": 1}) + "\n" + "not json\n" + json.dumps({"a": 2}) + "\n",
        encoding="utf-8",
    )
    assert [record["a"] for record in observability.read_runs(path)] == [1, 2]
