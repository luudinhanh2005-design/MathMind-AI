"""Full V2 pipeline evaluation on a stratified benchmark subset.

Runs the real ``app.core.engine.solve_math`` path (LangGraph orchestrator,
local GGUF model, optional RAG, math tools, SymPy verification) and records
final-answer correctness plus verification/step signals.

The pipeline is much slower than the direct-answer probe, so this uses a
stratified subset (3 questions per benchmark group, 24 total) rather than all
500.  Results are merged with the 500-question direct-answer benchmark in the
reports.

Usage:
  python pipeline_subset_eval.py --per-group 3 --workers 2 --max-tokens 320
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
import traceback
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT / "scripts" / "full_system_test"))

os.environ.setdefault("AI_MODE", "local_only")
os.environ.setdefault("V2_ORCHESTRATOR_ENABLED", "1")
os.environ.setdefault("LANGGRAPH_ENABLED", "1")

import pandas as pd  # noqa: E402

from benchmark_answer import equivalent  # noqa: E402

DATA = ROOT / "reports/full_system_test/data"
BENCH = DATA / "benchmark_500.csv"
OUT_JSON = DATA / "pipeline_eval_results.json"
OUT_CSV = DATA / "pipeline_eval_results.csv"
OUT_TXT = DATA / "pipeline_eval_log.txt"

GROUPS = [
    "algebra", "geometry", "calculus", "probability", "number_theory",
    "prealgebra", "precalculus_graph", "advanced_multistep",
]
DIFF_ORDER = ["Easy", "Medium", "Hard", "Very Hard"]


def pick_questions(per_group: int) -> pd.DataFrame:
    df = pd.read_csv(BENCH)
    # Prefer text-only geometry questions: diagrams cannot be solved from text.
    try:
        raw = pd.read_csv(ROOT / "data/processed/math_all_test.csv",
                          usecols=["problem", "has_diagram"])
        raw = raw.drop_duplicates("problem")
        df = df.merge(raw, on="problem", how="left")
        df["has_diagram"] = df["has_diagram"].fillna(False).astype(bool)
    except Exception:
        df["has_diagram"] = False

    picked = []
    for group in GROUPS:
        sub = df[df["group"] == group].copy()
        # One per difficulty band where possible, hardest first for coverage.
        chosen = []
        for diff in DIFF_ORDER:
            cand = sub[sub["difficulty"] == diff]
            if group == "geometry":
                text_only = cand[~cand["has_diagram"]]
                if len(text_only):
                    cand = text_only
            if len(cand) and len(chosen) < per_group:
                chosen.append(cand.iloc[len(chosen) % len(cand)])
        if len(chosen) < per_group:
            for _, row in sub.iterrows():
                if len(chosen) >= per_group:
                    break
                if row["bench_id"] not in {c["bench_id"] for c in chosen}:
                    chosen.append(row)
        picked.extend(chosen)
    return pd.DataFrame(picked).reset_index(drop=True)


def run_one(row: dict, max_tokens: int) -> dict:
    from app.core.engine import solve_math

    started = time.perf_counter()
    error = ""
    result: dict = {}
    try:
        result = solve_math(
            question=row["problem_vi"],
            use_rag=True,
            use_cache=False,
            max_tokens=max_tokens,
            mode="solve",
        )
    except Exception as exc:  # noqa: BLE001
        error = f"{type(exc).__name__}: {exc}"
        result = {"traceback": traceback.format_exc()[-2000:]}
    elapsed = round(time.perf_counter() - started, 2)

    pred = str(result.get("final_answer") or "")
    ref = str(row["reference_answer"])
    correct, method = (False, "error") if error else equivalent(pred, ref)

    verification = result.get("verification") or {}
    evaluation = result.get("evaluation") or {}
    usage = result.get("usage") or {}
    orchestration = result.get("orchestration") or {}
    sources = result.get("sources") or []
    answer = str(result.get("answer") or "")

    return {
        "bench_id": row["bench_id"],
        "group": row["group"],
        "difficulty": row["difficulty"],
        "level": row.get("level", ""),
        "has_diagram": bool(row.get("has_diagram", False)),
        "source": row.get("source", ""),
        "question": row["problem_vi"],
        "reference_answer": ref,
        "predicted_answer": pred,
        "correct": bool(correct),
        "match_method": method,
        "provider": result.get("provider", ""),
        "model": result.get("model", ""),
        "used_rag": bool(result.get("used_rag", False)),
        "sources_count": len(sources),
        "source_ids": [str(s.get("id", "")) for s in sources[:8] if isinstance(s, dict)],
        "verification_status": verification.get("status", ""),
        "verification_method": verification.get("method", ""),
        "verification_detail": str(verification.get("detail", ""))[:500],
        "evaluation_status": evaluation.get("status", ""),
        "evaluation_score": evaluation.get("score"),
        "tool_verified": bool(evaluation.get("tool_verified", False)),
        "needs_cloud": bool(evaluation.get("needs_cloud", False)),
        "needs_retry": bool(evaluation.get("needs_retry", False)),
        "answer_chars": len(answer),
        "answer_lines": len([ln for ln in answer.splitlines() if ln.strip()]),
        "reasoning_has_steps": bool(
            len([ln for ln in answer.splitlines() if ln.strip()]) >= 2
            or answer.count("$") >= 4
        ),
        "truncated": bool(result.get("truncated", False)),
        "latency_s": elapsed,
        "prompt_tokens": int(usage.get("prompt_tokens") or 0),
        "completion_tokens": int(usage.get("completion_tokens") or 0),
        "attempts": len(result.get("attempts") or []),
        "local_attempts": orchestration.get("local_attempts"),
        "retry_count": orchestration.get("retry_count"),
        "nodes_executed": ",".join(orchestration.get("nodes_executed") or []),
        "timings": result.get("timings") or {},
        "error": error,
        "answer_preview": answer[:600],
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--per-group", type=int, default=3)
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--max-tokens", type=int, default=320)
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()

    subset = pick_questions(args.per_group)
    done = {}
    if args.resume and OUT_JSON.exists():
        try:
            for item in json.loads(OUT_JSON.read_text(encoding="utf-8")):
                done[item["bench_id"]] = item
        except Exception:
            done = {}

    todo = [row for _, row in subset.iterrows() if row["bench_id"] not in done]
    print(f"subset={len(subset)} todo={len(todo)} workers={args.workers}", flush=True)

    results = list(done.values())
    started = time.perf_counter()
    with ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
        futures = {pool.submit(run_one, row.to_dict(), args.max_tokens): row
                   for _, row in pd.DataFrame(todo).iterrows()} if todo else {}
        for i, future in enumerate(as_completed(futures), 1):
            item = future.result()
            results.append(item)
            OUT_JSON.write_text(json.dumps(results, indent=2, ensure_ascii=False),
                                encoding="utf-8")
            print(f"[{i}/{len(futures)}] {item['bench_id']} {item['group']}/"
                  f"{item['difficulty']} correct={item['correct']} "
                  f"ver={item['verification_status']} rag={item['used_rag']} "
                  f"{item['latency_s']}s err={item['error'][:80]}", flush=True)

    df = pd.DataFrame(results)
    df.to_csv(OUT_CSV, index=False, encoding="utf-8-sig")

    def agg(key):
        out = {}
        for name, sub in df.groupby(key):
            out[str(name)] = {
                "total": int(len(sub)),
                "correct": int(sub["correct"].sum()),
                "accuracy": round(float(sub["correct"].mean()) * 100, 2),
            }
        return out

    verified = df["verification_status"].astype(str).str.lower().eq("verified")
    false_positive = df[verified & ~df["correct"]]
    summary = {
        "questions": int(len(df)),
        "per_group": args.per_group,
        "max_tokens": args.max_tokens,
        "correct": int(df["correct"].sum()),
        "accuracy": round(float(df["correct"].mean()) * 100, 2) if len(df) else 0.0,
        "errors": int((df["error"].astype(str) != "").sum()),
        "by_group": agg("group"),
        "by_difficulty": agg("difficulty"),
        "rag": {
            "used": int(df["used_rag"].sum()),
            "with_sources": int((df["sources_count"] > 0).sum()),
            "source_hits": int(df["sources_count"].sum()),
        },
        "verification": {
            "verified": int(verified.sum()),
            "status_counts": df["verification_status"].value_counts().to_dict(),
            "tool_verified": int(df["tool_verified"].sum()),
            "false_positive_candidates": int(len(false_positive)),
            "false_positive_ids": false_positive["bench_id"].tolist(),
        },
        "evaluation": {
            "status_counts": df["evaluation_status"].value_counts().to_dict(),
            "needs_retry": int(df["needs_retry"].sum()),
            "needs_cloud": int(df["needs_cloud"].sum()),
        },
        "steps": {
            "with_steps": int(df["reasoning_has_steps"].sum()),
            "truncated": int(df["truncated"].sum()),
            "mean_answer_chars": round(float(df["answer_chars"].mean()), 1),
            "mean_answer_lines": round(float(df["answer_lines"].mean()), 1),
        },
        "latency_s": {
            "mean": round(float(df["latency_s"].mean()), 2),
            "median": round(float(df["latency_s"].median()), 2),
            "p95": round(float(df["latency_s"].quantile(0.95)), 2),
            "max": round(float(df["latency_s"].max()), 2),
        },
        "tokens": {
            "prompt_total": int(df["prompt_tokens"].sum()),
            "completion_total": int(df["completion_tokens"].sum()),
            "completion_mean": round(float(df["completion_tokens"].mean()), 2),
            "tokens_per_s": round(
                float(df["completion_tokens"].sum())
                / max(1.0, float(df["latency_s"].sum())), 2),
        },
        "wall_s": round(time.perf_counter() - started, 1),
        "caveats": [
            "Step/reasoning correctness is scored with deterministic signals "
            "(final-answer equivalence, SymPy verification status, step count, "
            "truncation, linter/evaluation status); no human or LLM judge graded "
            "individual reasoning lines.",
            "Verifier false positives are counted as verified-but-not-equivalent "
            "answers; some may be reference-format mismatches.",
        ],
    }
    (DATA / "pipeline_eval_summary.json").write_text(
        json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    OUT_TXT.write_text(json.dumps(summary, indent=2, ensure_ascii=False),
                       encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
