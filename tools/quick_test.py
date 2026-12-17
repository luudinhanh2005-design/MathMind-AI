#!/usr/bin/env python
"""CLI test nhanh pipeline chấm điểm toán.

Ví dụ::

    python tools/quick_test.py "Giai phuong trinh x^2 = 4" "\\boxed{x = 2}"
    python tools/quick_test.py "..." "2" --solution-file loi_giai.txt

In ra: rule đã kích hoạt, trạng thái từng rule, thời gian chạy (ms), đáp án đã
chuẩn hoá và (tuỳ chọn) tỷ lệ UNKNOWN tích luỹ trong log observability.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

# Console Windows mặc định cp1252 -> ép UTF-8 để in tiếng Việt không lỗi.
for stream in (sys.stdout, sys.stderr):
    try:
        stream.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass

from math_constraints import evaluate_answer  # noqa: E402
from math_constraints.answer_extractor import normalize_answer  # noqa: E402
from math_constraints.observability import summarize_unknown  # noqa: E402


def _read_solution(args) -> str:
    if args.solution:
        return args.solution
    if args.solution_file:
        path = Path(args.solution_file)
        if not path.is_absolute():
            path = REPO_ROOT / path
        return path.read_text(encoding="utf-8")
    return ""


def run(args) -> int:
    solution = _read_solution(args)
    normalized = normalize_answer(args.answer or "")

    started = time.perf_counter()
    report = evaluate_answer(
        args.question,
        args.answer or "",
        solution=solution or None,
        variable=args.variable,
    )
    elapsed_ms = (time.perf_counter() - started) * 1000

    payload = {
        "question": args.question,
        "answer": args.answer,
        "normalized_answer": normalized["normalized"],
        "extraction_format": normalized["format"],
        "extraction_success": normalized["success"],
        "status": report.overall_status.value,
        "latency_ms": round(elapsed_ms, 2),
        "rules": [
            {
                "rule_id": item.rule_id,
                "status": item.status.value,
                "message": item.message,
            }
            for item in report.results
        ],
        "steps": solution or None,
    }

    if args.json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return 0

    print("=" * 68)
    print(f"CAU HOI : {args.question}")
    print(f"DAP AN  : {args.answer}")
    if solution:
        print(f"LOI GIAI : {len(solution.splitlines())} dong")
    print("-" * 68)
    print(f"TRANG THAI   : {report.overall_status.value}")
    print(f"THOI GIAN    : {elapsed_ms:.2f} ms")
    print(
        "TRICH XUAT   : "
        f"{'OK' if normalized['success'] else 'THAT BAI'}"
        f" (format={normalized['format']})"
        f" -> {normalized['normalized'] or '(rong)'}"
    )
    print("RULE DA KICH HOAT:")
    if not report.results:
        print("  (khong co rule nao)")
    for item in report.results:
        print(f"  - {item.rule_id:<8} {item.status.value:<8} {item.message}")

    if args.stats:
        summary = summarize_unknown(args.log_file)
        rate = summary["unknown_rate"] * 100
        print("-" * 68)
        print(
            f"UNKNOWN RATE : {rate:.1f}% "
            f"({summary['unknown']}/{summary['total']} lan cham)"
        )
        if summary["top_unknown_rules"]:
            print("TOP RULE UNKNOWN:")
            for rule_id, count in summary["top_unknown_rules"][:5]:
                print(f"  - {rule_id}: {count}")

    print("=" * 68)
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Quick math constraints test")
    parser.add_argument("question", help="De bai toan hoc")
    parser.add_argument("answer", nargs="?", default="", help="Dap an (tho tu LLM)")
    parser.add_argument("--solution", default="", help="Loi giai tung buoc (chuoi)")
    parser.add_argument(
        "--solution-file", default="", help="File chua loi giai tung buoc"
    )
    parser.add_argument("--variable", default=None, help="Bien chinh (mac dinh x)")
    parser.add_argument("--json", action="store_true", help="In JSON")
    parser.add_argument(
        "--stats",
        action="store_true",
        help="In ty le UNKNOWN tu log observability",
    )
    parser.add_argument("--log-file", default=None, help="Duong dan log JSONL")
    args = parser.parse_args(argv)
    return run(args)


if __name__ == "__main__":
    raise SystemExit(main())
