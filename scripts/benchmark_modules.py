"""Đo hiệu quả từng module tất định trên bộ benchmark chuẩn.

Chạy:
    python scripts/benchmark_modules.py                # toàn bộ canonical_v1
    python scripts/benchmark_modules.py --limit 50     # chạy thử nhanh

Ghi ra:
    reports/benchmark/modules_latest.json
    reports/benchmark/modules_latest.md

Không gọi LLM. Mỗi module chỉ được tính "xử lý" khi nó tự trả lời; trả None /
UNSUPPORTED bị tính là "bỏ qua" (abstain), không tính là sai.
"""

from __future__ import annotations

import argparse
import csv
import json
import statistics
import sys
import time
import traceback
from pathlib import Path
from typing import Any, Callable

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

DEFAULT_CSV = ROOT / "data" / "evaluation" / "benchmark" / "canonical_v1.csv"
OUT_DIR = ROOT / "reports" / "benchmark"

MODULES = ("solver_first", "math_tools", "steps", "geometry")


def _read_cases(path: Path) -> list[dict[str, str]]:
    if not path.is_file():
        raise SystemExit(
            f"Thiếu {path}. Chạy trước: python scripts/build_canonical_benchmark.py"
        )
    with open(path, encoding="utf-8", newline="") as handle:
        return [dict(row) for row in csv.DictReader(handle)]


def _percentile(values: list[float], ratio: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, int(round(ratio * (len(ordered) - 1)))))
    return round(ordered[index], 2)


def _equivalent(answer: str, reference: str) -> bool:
    from math_utils import answers_equivalent

    try:
        return bool(answers_equivalent(answer, reference))
    except Exception:  # noqa: BLE001 - so sánh lỗi thì coi như sai
        return False


def _run_solver_first(case: dict[str, str]) -> str | None:
    import solver_first

    result = solver_first.try_solve(case["question"])
    return (result or {}).get("answer") or None


def _run_math_tools(case: dict[str, str]) -> str | None:
    from ai_engine.math_tools import engine

    result = engine.solve(case["question"])
    return getattr(result, "answer", None) or None


def _run_steps(case: dict[str, str]) -> str | None:
    """Lời giải từng bước: lấy đáp án đã trích từ câu kết luận.

    Kết luận là câu tiếng Việt ("Đỉnh I(1; 2)...") nên phải trích giá trị trước
    khi so với đáp án tham chiếu. Không trích được thì tính là bỏ qua.
    """
    from ai_engine.steps.builder import build_solution
    from math_constraints.answer_extractor import normalize_answer

    solution = build_solution(case["question"], allow_model_fallback=False)
    conclusion = (solution or {}).get("conclusion")
    if not conclusion:
        return None
    extracted = normalize_answer(str(conclusion))
    if not extracted.get("success"):
        return None
    values = [str(value) for value in extracted.get("answer") or []]
    return ", ".join(values) or None


def _run_geometry(case: dict[str, str]) -> str | None:
    from ai_engine.geometry import SOLVED, parse, solve

    problem = parse(case["question"], asy_code=case.get("diagram_code") or None)
    solution = solve(problem, timeout_s=2.0)
    if getattr(solution, "status", "") != SOLVED:
        return None
    return getattr(solution, "final_answer", "") or None


RUNNERS: dict[str, Callable[[dict[str, str]], str | None]] = {
    "solver_first": _run_solver_first,
    "math_tools": _run_math_tools,
    "steps": _run_steps,
    "geometry": _run_geometry,
}


def measure(
    cases: list[dict[str, str]],
    module: str,
    *,
    only_source: str | None = None,
) -> dict[str, Any]:
    runner = RUNNERS[module]
    latencies: list[float] = []
    handled = 0
    correct = 0
    abstained = 0
    errors = 0
    wrong_examples: list[dict[str, str]] = []
    per_source: dict[str, dict[str, int]] = {}

    for case in cases:
        if only_source and case.get("source") != only_source:
            continue
        bucket = per_source.setdefault(case.get("source", ""), {"total": 0, "handled": 0, "correct": 0})
        bucket["total"] += 1
        started = time.perf_counter()
        try:
            answer = runner(case)
        except Exception:  # noqa: BLE001 - ghi lỗi thật, không che
            errors += 1
            answer = None
            if errors <= 3:
                traceback.print_exc()
        elapsed = (time.perf_counter() - started) * 1000
        latencies.append(elapsed)
        if not answer:
            abstained += 1
            continue
        handled += 1
        bucket["handled"] += 1
        if _equivalent(answer, case["reference_answer"]):
            correct += 1
            bucket["correct"] += 1
        elif len(wrong_examples) < 8:
            wrong_examples.append(
                {
                    "id": case.get("id", ""),
                    "question": case["question"][:160],
                    "reference": case["reference_answer"][:80],
                    "module_answer": str(answer)[:80],
                }
            )

    total = sum(bucket["total"] for bucket in per_source.values())
    return {
        "module": module,
        "total": total,
        "handled": handled,
        "abstained": abstained,
        "errors": errors,
        "correct": correct,
        "accuracy_all": round(correct / total, 4) if total else None,
        "accuracy_handled": round(correct / handled, 4) if handled else None,
        "coverage": round(handled / total, 4) if total else None,
        "latency_p50_ms": _percentile(latencies, 0.5),
        "latency_p95_ms": _percentile(latencies, 0.95),
        "latency_mean_ms": round(statistics.mean(latencies), 2) if latencies else None,
        "per_source": per_source,
        "wrong_examples": wrong_examples,
    }


def _markdown(report: dict[str, Any]) -> str:
    lines = [
        "# Đo hiệu quả từng module (tất định)",
        "",
        f"- Bộ đề: `{report['dataset']['path']}`",
        f"- SHA256: `{report['dataset']['sha256']}`",
        f"- Số ca: {report['dataset']['rows']}",
        f"- Commit: `{report['git_commit']}`",
        f"- Thời điểm: {report['generated_at']}",
        "",
        "| Module | Xử lý | Bỏ qua | Đúng / tổng | Đúng / đã xử lý | p50 | p95 |",
        "|---|---|---|---|---|---|---|",
    ]
    for row in report["modules"]:
        if not row["total"]:
            continue
        lines.append(
            f"| {row['module']} | {row['handled']}/{row['total']} "
            f"({_pct(row['coverage'])}) | {row['abstained']} | "
            f"{row['correct']}/{row['total']} ({_pct(row['accuracy_all'])}) | "
            f"{_pct(row['accuracy_handled'])} | {row['latency_p50_ms']} ms | "
            f"{row['latency_p95_ms']} ms |"
        )
    lines += ["", "## Theo nguồn đề", ""]
    for row in report["modules"]:
        if not row["total"]:
            continue
        lines.append(f"### {row['module']}")
        lines.append("")
        lines.append("| Nguồn | Tổng | Xử lý | Đúng |")
        lines.append("|---|---|---|---|")
        for source, bucket in sorted(row["per_source"].items()):
            lines.append(
                f"| {source} | {bucket['total']} | {bucket['handled']} | {bucket['correct']} |"
            )
        lines.append("")
    return "\n".join(lines) + "\n"


def _pct(value: float | None) -> str:
    return "—" if value is None else f"{value * 100:.1f}%"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--csv", default=str(DEFAULT_CSV))
    parser.add_argument("--limit", type=int, default=0, help="Chỉ chạy N ca đầu")
    parser.add_argument("--modules", default=",".join(MODULES))
    parser.add_argument("--out-dir", default=str(OUT_DIR))
    args = parser.parse_args()

    csv_path = Path(args.csv)
    cases = _read_cases(csv_path)
    if args.limit:
        cases = cases[: args.limit]

    from benchmark_manifest import git_info, sha256_file

    started = time.time()
    results: list[dict[str, Any]] = []
    for module in [name.strip() for name in args.modules.split(",") if name.strip()]:
        if module not in RUNNERS:
            raise SystemExit(f"Module không hỗ trợ: {module}")
        print(f"[benchmark] {module} ...", flush=True)
        only_source = "rag_eval_geometry" if module == "geometry" else None
        results.append(measure(cases, module, only_source=only_source))

    git = git_info(ROOT)
    report = {
        "schema_version": 1,
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "duration_seconds": round(time.time() - started, 2),
        "git_commit": git.get("commit"),
        "git_dirty": git.get("dirty"),
        "dataset": {
            "path": str(csv_path.relative_to(ROOT)).replace("\\", "/"),
            "sha256": sha256_file(csv_path),
            "rows": len(cases),
        },
        "modules": results,
        "notes": [
            "Chỉ đo đường tất định, không gọi LLM, không dùng RAG.",
            "geometry chỉ chạy trên nguồn rag_eval_geometry.",
            "Bỏ qua (abstain) không phải là sai: module không đủ chắc chắn thì nhường LLM.",
        ],
    }

    out_dir = Path(args.out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "modules_latest.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    markdown = _markdown(report)
    (out_dir / "modules_latest.md").write_text(markdown, encoding="utf-8")
    print()
    print(markdown)
    print(f"[benchmark] -> {out_dir / 'modules_latest.json'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
