r"""Benchmark lặp lại được cho Máy tính tất định.

Chạy từ thư mục gốc project:
    .\.venv\Scripts\python.exe scripts\benchmark_calculator.py
"""

from __future__ import annotations

import argparse
import json
import math
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ai_engine.math_tools.calculator import calculate  # noqa: E402

# (nhóm, câu hỏi, đáp án đúng, có bắt buộc Máy tính hỗ trợ không)
CASES: list[tuple[str, str, str, bool]] = [
    ("arithmetic", "2 + 3 * 4", "14", True),
    ("arithmetic", "1/3 + 1/6", "1/2", True),
    ("arithmetic", "\\frac{1}{2} + \\frac{1}{3}", "5/6", True),
    ("arithmetic", "\\sqrt{50}", "5*sqrt(2)", True),
    ("arithmetic", "\\sin\\left(\\frac{\\pi}{6}\\right)", "1/2", True),
    ("arithmetic", "2^10", "1024", True),
    ("arithmetic", "0.1 + 0.2", "3/10", True),
    ("arithmetic", "50%", "1/2", True),
    ("arithmetic", "Tính 7*8.", "56", True),
    ("arithmetic", "Rút gọn (x+1)^2 - x^2", "2*x + 1", True),
    ("algebra", "x^2 - 5x + 6 = 0", "2, 3", True),
    ("algebra", "Giải phương trình x^2 - 5x + 6 = 0", "2, 3", True),
    ("algebra", "x^2 + 1 = 0", "Vô nghiệm", True),
    ("algebra", "sqrt(x+2)=x", "2", True),
    ("algebra", "|x-1| = 2", "-1, 3", True),
    ("algebra", "Giải hệ phương trình x + y = 5, x - y = 1", "(3, 2)", True),
    ("algebra", "Giải bất phương trình x^2 - 4 <= 0", "[-2, 2]", True),
    ("analysis", "Tính đạo hàm của x^3 + 2x", "3*x**2 + 2", True),
    ("analysis", "Tính đạo hàm của \\sin(x)", "cos(x)", True),
    ("analysis", "Tính tích phân của x^2 từ 0 đến 1", "1/3", True),
    ("analysis", "Tính nguyên hàm của x^2", "x**3/3 + C", True),
    ("analysis", "Tính giới hạn của sin(x)/x khi x tiến tới 0", "1", True),
    ("discrete", "Tính 10!", "3628800", True),
    ("discrete", "Tính C(5,2)", "10", True),
    ("matrix", "\\begin{pmatrix}1&2\\\\3&4\\end{pmatrix}", "-2", True),
    ("unsupported", "Một rạp chiếu phim có 100 chỗ ngồi và cần chia đều số ghế.", "", False),
]


def _percentile(values: list[float], fraction: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = max(0, min(len(ordered) - 1, math.ceil(fraction * len(ordered)) - 1))
    return ordered[index]


def main() -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser()
    parser.add_argument("--json", action="store_true", help="In kết quả đầy đủ dạng JSON")
    args = parser.parse_args()

    # Nạp sẵn worker/SymPy và các tool (import lười), không tính vào từng phép đo.
    for warmup_question in (
        "1 + 1",
        r"\sqrt{50}",
        "Tính đạo hàm của x^3 + 2x",
        "Tính tích phân của x^2 từ 0 đến 1",
        "Giải phương trình x^2 - 5x + 6 = 0",
    ):
        calculate(warmup_question, use_cache=False)
    rows = []
    for group, question, expected, must_support in CASES:
        started = time.perf_counter()
        result = calculate(question, use_cache=False)
        client_ms = round((time.perf_counter() - started) * 1000, 2)
        supported = result["status"] == "ok"
        correct = (result["answer"] == expected) if must_support else not supported
        rows.append(
            {
                "group": group,
                "question": question,
                "expected": expected,
                "status": result["status"],
                "answer": result["answer"],
                "correct": correct,
                "must_support": must_support,
                "client_ms": client_ms,
                "server_total_ms": result.get("timings", {}).get("total_ms", 0),
                "method": result.get("method", ""),
            }
        )

    required = [row for row in rows if row["must_support"]]
    timings = [row["client_ms"] for row in required]
    passed = sum(1 for row in required if row["correct"])
    summary = {
        "cases_total": len(rows),
        "must_support": len(required),
        "supported_correct": passed,
        "supported_accuracy": round(passed / len(required), 4) if required else 0.0,
        "unsupported_cases_correctly_rejected": sum(
            1 for row in rows if not row["must_support"] and row["correct"]
        ),
        "latency_ms": {
            "p50": _percentile(timings, 0.50),
            "p95": _percentile(timings, 0.95),
            "max": max(timings) if timings else 0.0,
        },
        "rows": rows,
    }
    if args.json:
        print(json.dumps(summary, ensure_ascii=False, indent=2))
    else:
        for row in rows:
            mark = "OK" if row["correct"] else "FAIL"
            print(
                f"{mark:4} {row['client_ms']:8.2f} ms  {row['group']:11} "
                f"{row['status']:11} {row['answer'] or '-'}"
            )
        print(
            f"\nĐúng {passed}/{len(required)} trường hợp hỗ trợ; "
            f"p50={summary['latency_ms']['p50']} ms, "
            f"p95={summary['latency_ms']['p95']} ms, "
            f"max={summary['latency_ms']['max']} ms."
        )
    return 0 if passed == len(required) else 1


if __name__ == "__main__":
    raise SystemExit(main())
