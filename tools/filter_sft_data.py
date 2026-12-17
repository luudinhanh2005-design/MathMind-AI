#!/usr/bin/env python
"""SFT Data Filtering Pipeline.

Dùng chính hệ ``math_constraints`` để lọc dữ liệu sinh bởi AI:

- Đọc dataset JSON (list) hoặc JSONL.
- Chuẩn hoá đáp án bằng ``answer_extractor`` (bóc ``\\boxed{}``, đa nghiệm...).
- Chấm bằng ``evaluate_answer`` (điều kiện xác định, miền giá trị, tham số,
  kiểm tra từng bước nếu mẫu có trường lời giải).
- Chỉ giữ mẫu ``PASS`` để làm dữ liệu SFT sạch.

Cách dùng::

    python tools/filter_sft_data.py --input raw.jsonl --output clean.jsonl
    python tools/filter_sft_data.py --input raw.json --output clean.json \\
        --limit 1000 --show-failures 5
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

for stream in (sys.stdout, sys.stderr):
    try:
        stream.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass

from math_constraints import evaluate_answer  # noqa: E402
from math_constraints.answer_extractor import normalize_answer  # noqa: E402

_SOLUTION_KEYS = ("solution", "reasoning", "response", "completion", "steps")


def _read_dataset(input_file: str | Path) -> list[dict]:
    path = Path(input_file)
    text = path.read_text(encoding="utf-8-sig")
    if path.suffix.lower() == ".jsonl":
        items = []
        for line in text.splitlines():
            line = line.strip()
            if not line:
                continue
            items.append(json.loads(line))
        return items
    data = json.loads(text)
    if isinstance(data, dict):
        for key in ("data", "items", "records", "examples"):
            if isinstance(data.get(key), list):
                return data[key]
        return [data]
    return list(data)


def _write_dataset(output_file: str | Path, items: list[dict]) -> None:
    path = Path(output_file)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8") as handle:
        if path.suffix.lower() == ".jsonl":
            for item in items:
                handle.write(json.dumps(item, ensure_ascii=False) + "\n")
        else:
            json.dump(items, handle, ensure_ascii=False, indent=2)


def _extract_solution(item: dict) -> str:
    for key in _SOLUTION_KEYS:
        value = item.get(key)
        if isinstance(value, str) and value.strip():
            return value
    return ""


def filter_dataset(
    input_file: str | Path,
    output_file: str | Path,
    *,
    limit: int | None = None,
    min_pass_rate: float = 0.0,
    show_failures: int = 0,
) -> dict:
    """Lọc dataset, chỉ giữ mẫu ``PASS``; trả thống kê."""

    items = _read_dataset(input_file)
    if limit is not None:
        items = items[: max(int(limit), 0)]

    stats = {
        "total": 0,
        "passed": 0,
        "failed_check": 0,
        "failed_normalize": 0,
        "pass_rate": 0.0,
        "output": str(output_file),
        "failures": [],
    }
    kept: list[dict] = []

    for index, item in enumerate(items):
        if not isinstance(item, dict):
            continue
        stats["total"] += 1
        question = str(item.get("question") or item.get("prompt") or "")
        raw_answer = str(item.get("answer") or item.get("label") or "")
        if not question or not raw_answer:
            stats["failed_normalize"] += 1
            continue

        normalized = normalize_answer(raw_answer)
        if not normalized["success"]:
            stats["failed_normalize"] += 1
            continue

        solution = _extract_solution(item)
        report = evaluate_answer(
            question,
            normalized["normalized"],
            solution=solution or None,
        )
        status = report.overall_status.value

        if status == "PASS" and report.is_valid:
            record = dict(item)
            record.update(
                {
                    "answer_raw": raw_answer,
                    "answer_normalized": normalized["normalized"],
                    "mc_status": status,
                }
            )
            kept.append(record)
            stats["passed"] += 1
        else:
            stats["failed_check"] += 1
            if len(stats["failures"]) < show_failures:
                stats["failures"].append(
                    {
                        "index": index,
                        "status": status,
                        "question": question[:160],
                        "normalized": normalized["normalized"],
                        "reasons": report.get_failure_reasons()
                        or [item.message for item in report.results
                            if item.status.value == "UNKNOWN"],
                    }
                )

    if stats["total"]:
        stats["pass_rate"] = stats["passed"] / stats["total"]

    if stats["total"] and stats["pass_rate"] < min_pass_rate:
        raise SystemExit(
            f"Ty le PASS {stats['pass_rate']:.1%} thap hon nguong "
            f"{min_pass_rate:.1%}; khong ghi file."
        )

    _write_dataset(output_file, kept)
    return stats


def quick_filter(question: str, answer: str, solution: str = "") -> bool:
    """Kiểm tra nhanh một cặp question/answer có đạt PASS không."""

    normalized = normalize_answer(answer)
    if not normalized["success"]:
        return False
    report = evaluate_answer(
        question,
        normalized["normalized"],
        solution=solution or None,
    )
    return report.overall_status.value == "PASS"


def _print_report(stats: dict, show_failures: int) -> None:
    print("=== KET QUA LOC SFT ===")
    print(f"Tong so mau       : {stats['total']}")
    print(f"PASS (giu lai)    : {stats['passed']} ({stats['pass_rate']:.1%})")
    print(f"FAIL khi kiem tra : {stats['failed_check']}")
    print(f"Khong normalize   : {stats['failed_normalize']}")
    print(f"File dau ra       : {stats['output']}")
    if show_failures and stats["failures"]:
        print("\n--- Vi du bi loai ---")
        for item in stats["failures"]:
            print(f"[{item['index']}] {item['status']}: {item['question']}")
            print(f"    dap an: {item['normalized']}")
            for reason in item["reasons"][:3]:
                print(f"    - {reason}")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Loc du lieu SFT bang math_constraints")
    parser.add_argument("--input", required=True, help="File JSON/JSONL dau vao")
    parser.add_argument("--output", required=True, help="File dau ra (.json/.jsonl)")
    parser.add_argument("--limit", type=int, default=None, help="Chi xu ly N mau dau")
    parser.add_argument(
        "--min-pass-rate",
        type=float,
        default=0.0,
        help="Ngung (khong ghi file) neu ty le PASS thap hon (0..1)",
    )
    parser.add_argument(
        "--show-failures",
        type=int,
        default=0,
        help="In toi da N vi du bi loai",
    )
    args = parser.parse_args(argv)

    stats = filter_dataset(
        args.input,
        args.output,
        limit=args.limit,
        min_pass_rate=args.min_pass_rate,
        show_failures=args.show_failures,
    )
    _print_report(stats, args.show_failures)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
