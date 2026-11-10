"""CI gate cục bộ: pytest (bắt buộc) + bench nhanh (có thể bật/tắt).

Chạy:
    python check_regression.py                # pytest + bench 10 câu (cần LLM)
    python check_regression.py --skip-bench   # chỉ pytest (không cần LLM)
    python check_regression.py --limit 20 --provider groq
    python check_regression.py --save-baseline

Baseline lưu tại ``data/evaluation/regression_baseline.json`` (cục bộ, không commit).
Nếu chưa có baseline: tạo mới và thoát 0.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

from config import EVAL_DIR, ensure_dirs, setup_utf8

REPORT = EVAL_DIR / "regression_report.json"
BASELINE = EVAL_DIR / "regression_baseline.json"


def run_pytest() -> bool:
    print("=== pytest ===")
    result = subprocess.run(
        [sys.executable, "-m", "pytest", "-q", "--tb=short"],
        cwd=str(Path(__file__).parent),
    )
    return result.returncode == 0


def run_bench(limit: int, provider: str | None) -> dict | None:
    print(f"\n=== bench_solve (limit={limit}, no-cache) ===")
    command = [
        sys.executable,
        "bench_solve.py",
        "--limit",
        str(limit),
        "--no-cache",
        "--out",
        str(REPORT),
    ]
    if provider:
        command += ["--providers", provider]
    result = subprocess.run(command)
    if result.returncode != 0:
        return None
    with REPORT.open(encoding="utf-8") as handle:
        return json.load(handle)


def compare_reports(new: dict, baseline: dict) -> list[str]:
    issues: list[str] = []
    drop = baseline.get("accuracy", 0.0) - new.get("accuracy", 0.0)
    if drop > 0.05:
        issues.append(
            f"Accuracy giảm {drop:.0%} (baseline {baseline.get('accuracy', 0.0):.0%} -> "
            f"{new.get('accuracy', 0.0):.0%})"
        )
    baseline_p90 = (baseline.get("latency_ms") or {}).get("p90", 0.0)
    new_p90 = (new.get("latency_ms") or {}).get("p90", 0.0)
    if baseline_p90 and new_p90 and new_p90 > baseline_p90 * 1.3:
        issues.append(
            f"p90 latency tăng {(new_p90 / baseline_p90 - 1):.0%} "
            f"({baseline_p90:.0f}ms -> {new_p90:.0f}ms)"
        )
    return issues


def main() -> None:
    setup_utf8()
    ensure_dirs()
    parser = argparse.ArgumentParser(description="Gate hồi quy local")
    parser.add_argument("--skip-bench", action="store_true")
    parser.add_argument("--limit", type=int, default=10)
    parser.add_argument("--provider", type=str, default=None)
    parser.add_argument("--save-baseline", action="store_true")
    args = parser.parse_args()

    ok = run_pytest()

    if args.skip_bench:
        sys.exit(0 if ok else 1)

    report = run_bench(args.limit, args.provider)
    if report is None:
        print("Bench không chạy được (cần provider/quota).", file=sys.stderr)
        sys.exit(2 if ok else 1)

    if args.save_baseline or not BASELINE.exists():
        with BASELINE.open("w", encoding="utf-8") as handle:
            json.dump(report, handle, ensure_ascii=False, indent=2)
        print(f"\nBaseline {'đã cập nhật' if BASELINE.exists() else 'đã tạo'}: {BASELINE}")
        sys.exit(0 if ok else 1)

    with BASELINE.open(encoding="utf-8") as handle:
        baseline = json.load(handle)
    issues = compare_reports(report, baseline)
    if issues:
        print("\n=== REGRESSION GATE: FAIL ===")
        for issue in issues:
            print(" -", issue)
        sys.exit(1)
    print("\n=== REGRESSION GATE: OK ===")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
