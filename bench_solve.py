"""Benchmark giải toán: latency + accuracy trên bộ eval.

Chạy:
    python bench_solve.py --limit 20 --no-cache
    python bench_solve.py --eval data/evaluation/rag_eval_hard.csv --limit 10 --providers groq

Không cần LLM? Thêm ``--no-llm`` để đo retrieval-only (retrieval vẫn cần model embedding).
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from pathlib import Path

import pandas as pd

from config import EVAL_DIR, RAG_EVAL_CSV, ensure_dirs, setup_utf8
from math_utils import answers_equivalent
from rag_pipeline import RAGPipeline


def load_eval(path: Path, limit: int | None) -> list[dict]:
    df = pd.read_csv(path)
    if "problem_vi" not in df.columns:
        raise ValueError(f"{path} thiếu cột 'problem_vi'")
    rows = []
    for _, row in df.iterrows():
        rows.append(
            {
                "question": str(row["problem_vi"]).strip(),
                "reference": str(row.get("reference_answer", "")).strip(),
                "level": str(row.get("level", "")).strip(),
            }
        )
    if limit and limit > 0:
        rows = rows[:limit]
    return rows


def pct(values: list[float], q: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(len(ordered) - 1, int(len(ordered) * q))
    return ordered[index]


def main() -> None:
    setup_utf8()
    ensure_dirs()
    parser = argparse.ArgumentParser(description="Benchmark pipeline giải toán")
    parser.add_argument("--eval", default=str(RAG_EVAL_CSV), help="CSV eval (RAG_EVAL_CSV mặc định)")
    parser.add_argument("--limit", type=int, default=10)
    parser.add_argument("--providers", type=str, default=None, help="Ví dụ: groq,qwen")
    parser.add_argument("--top-k", type=int, default=4)
    parser.add_argument("--no-cache", action="store_true", help="Không dùng cache (đo thật)")
    parser.add_argument("--no-llm", action="store_true", help="Chỉ tra cứu retrieval")
    parser.add_argument("--out", default=None, help="Ghi report JSON")
    args = parser.parse_args()

    rows = load_eval(Path(args.eval), args.limit)
    providers = [item.strip() for item in args.providers.split(",")] if args.providers else None

    pipeline = RAGPipeline()
    latencies: list[float] = []
    llm_latencies: list[float] = []
    outcomes: list[dict] = []

    for index, row in enumerate(rows, start=1):
        started = time.perf_counter()
        result = pipeline.answer(
            row["question"],
            top_k=args.top_k,
            use_cache=not args.no_cache,
            providers=providers,
            retrieval_only=args.no_llm,
            source="bench",
            draw=False,
        )
        elapsed = (time.perf_counter() - started) * 1000.0
        prediction = result.final_answer or ""
        reference = row["reference"]
        if not args.no_llm:
            correct = bool(reference) and answers_equivalent(prediction, reference)
        else:
            correct = False  # retrieval-only không có đáp án
        latencies.append(elapsed)
        llm_latencies.append(float(getattr(result, "latency", 0.0)) * 1000.0)
        outcomes.append(
            {
                "question": row["question"][:100],
                "level": row["level"],
                "correct": bool(correct),
                "prediction": prediction,
                "reference": reference,
                "provider": result.provider,
                "verification": result.verification.status if result.verification else None,
                "cached": result.cached,
                "latency_ms": round(elapsed, 1),
                "timings": result.timings,
            }
        )
        status = "✓" if correct else "·"
        print(
            f"[{index}/{len(rows)}] {status} {result.provider} "
            f"tổng={elapsed:.0f}ms timings={result.timings}"
        )

    total = len(outcomes)
    correct = sum(1 for item in outcomes if item["correct"])
    verified = sum(1 for item in outcomes if item["verification"] == "verified")
    failed = sum(1 for item in outcomes if item["verification"] == "failed")
    unverified = sum(1 for item in outcomes if item["verification"] == "unverified")
    cache_hits = sum(1 for item in outcomes if item["cached"])
    report = {
        "eval": str(Path(args.eval).name),
        "samples": total,
        "accuracy": round(correct / total, 4) if total else 0.0,
        "cache_hit_rate": round(cache_hits / total, 4) if total else 0.0,
        "verification": {"verified": verified, "failed": failed, "unverified": unverified},
        "latency_ms": {
            "mean": round(statistics.fmean(latencies), 1) if latencies else 0.0,
            "median": round(statistics.median(latencies), 1) if latencies else 0.0,
            "p90": round(pct(latencies, 0.9), 1),
            "max": round(max(latencies), 1) if latencies else 0.0,
        },
        "llm_latency_ms": {
            "mean": round(statistics.fmean(llm_latencies), 1) if llm_latencies else 0.0,
            "median": round(statistics.median(llm_latencies), 1) if llm_latencies else 0.0,
        },
        "by_level": {},
        "details": outcomes,
    }
    by_level: dict[str, list[dict]] = {}
    for item in outcomes:
        by_level.setdefault(item["level"] or "?", []).append(item)
    for level, group in by_level.items():
        report["by_level"][level] = {
            "n": len(group),
            "accuracy": round(sum(1 for item in group if item["correct"]) / len(group), 4),
        }

    print("\n=== BENCHMARK ===")
    print(f"Samples: {total} | Accuracy: {report['accuracy']:.2%} | Cache hits: {report['cache_hit_rate']:.0%}")
    print(f"Latency p50/p90/max: {report['latency_ms']['median']:.0f} / {report['latency_ms']['p90']:.0f} / {report['latency_ms']['max']:.0f} ms")
    print(f"Verification: verified={verified} failed={failed} unverified={unverified}")
    print(json.dumps(report["by_level"], ensure_ascii=False, indent=2))

    out_path = args.out or str(EVAL_DIR / "bench_report.json")
    with open(out_path, "w", encoding="utf-8") as handle:
        json.dump(report, handle, ensure_ascii=False, indent=2)
    print(f"\nReport: {out_path}")


if __name__ == "__main__":
    main()
