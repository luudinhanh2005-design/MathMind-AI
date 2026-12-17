"""Test pipeline lọc dữ liệu SFT (tools/filter_sft_data.py)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT / "tools") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "tools"))

import filter_sft_data  # noqa: E402


@pytest.fixture()
def dataset(tmp_path):
    items = [
        {
            "question": "Cho phương trình x^2 - 3x + 2 = 0. Tìm nghiệm.",
            "answer": r"\boxed{1, 2}",
        },
        {
            "question": "Giải phương trình x^2 = 4.",
            "answer": r"\boxed{2}",
            "solution": "x^2 = 4\nx = 2",
        },
        {
            "question": "Tính diện tích hình vuông cạnh 5 cm",
            "answer": r"\boxed{25}",
        },
        {
            "question": "Câu hỏi rác",
            "answer": "khong ro",
        },
    ]
    path = tmp_path / "raw.json"
    path.write_text(json.dumps(items, ensure_ascii=False), encoding="utf-8")
    return path


def test_filter_dataset_keeps_only_pass(dataset, tmp_path):
    output = tmp_path / "clean.json"
    stats = filter_sft_data.filter_dataset(dataset, output, show_failures=5)
    assert stats["total"] == 4
    assert stats["failed_normalize"] == 1
    assert stats["failed_check"] == 1
    assert stats["passed"] == 2
    assert stats["pass_rate"] == 0.5

    kept = json.loads(output.read_text(encoding="utf-8"))
    assert len(kept) == 2
    assert all(item["mc_status"] == "PASS" for item in kept)
    assert any(item["answer_normalized"] == "1, 2" for item in kept)
    assert not any(item["answer_normalized"] == "2" for item in kept)


def test_filter_dataset_jsonl(dataset, tmp_path):
    raw = json.loads(dataset.read_text(encoding="utf-8"))
    input_file = tmp_path / "raw.jsonl"
    input_file.write_text(
        "\n".join(json.dumps(item, ensure_ascii=False) for item in raw),
        encoding="utf-8",
    )
    output = tmp_path / "clean.jsonl"
    stats = filter_sft_data.filter_dataset(input_file, output)
    lines = [line for line in output.read_text(encoding="utf-8").splitlines() if line]
    assert stats["passed"] == len(lines) == 2
    assert all(json.loads(line)["mc_status"] == "PASS" for line in lines)


def test_quick_filter():
    assert filter_sft_data.quick_filter(
        "Giải phương trình 2x = 4", r"\boxed{2}"
    )
    assert not filter_sft_data.quick_filter(
        "Giải phương trình x^2 = 4",
        r"\boxed{2}",
        solution="x^2 = 4\nx = 2",
    )


def test_min_pass_rate_blocks_write(dataset, tmp_path):
    output = tmp_path / "clean.json"
    with pytest.raises(SystemExit):
        filter_sft_data.filter_dataset(
            dataset, output, min_pass_rate=0.9
        )
    assert not output.exists()
