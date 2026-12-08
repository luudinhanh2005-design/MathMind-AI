"""RAG retrieval evaluation on the held-out benchmark subset (Recall@K / MRR).

For each benchmark question we ask the production hybrid retriever
(FAISS dense + BM25 + RRF) and score:

* subject Recall@K  - at least one retrieved document carries the benchmark
  group's mapped corpus subject label.
* subject MRR       - reciprocal rank of the first correctly-labelled document.
* answer Recall@K   - at least one retrieved solution contains the reference
  answer.  This is a lower bound: the corpus may simply not contain the same
  problem, so a miss is not necessarily a retriever failure.
* coverage@K        - at least one document survives the configured score gate.

Two conditions are reported: the production gate (MIN_SCORE) and an ungated
ranking (min_score=0.0) to separate ranking quality from the gate.

Usage:
  python rag_eval.py --limit 100 --top-k 8
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import pandas as pd  # noqa: E402

from config import MIN_SCORE, TOP_K  # noqa: E402
from math_utils import extract_boxed, normalize_answer  # noqa: E402
from retrieval import get_retriever  # noqa: E402

DATA = ROOT / "reports/full_system_test/data"
BENCH = DATA / "benchmark_500.csv"
OUT = DATA / "rag_eval_results.json"
OUT_CSV = DATA / "rag_eval_per_question.csv"

# Benchmark group -> corpus subject labels that count as relevant.
GROUP_LABELS = {
    "algebra": {"algebra", "intermediate_algebra"},
    "geometry": {"geometry"},
    "calculus": {"precalculus"},
    "probability": {"counting_and_probability"},
    "number_theory": {"number_theory"},
    "prealgebra": {"prealgebra"},
    "precalculus_graph": {"precalculus"},
    "advanced_multistep": {"algebra", "intermediate_algebra", "precalculus"},
}

GROUP_COUNTS = {
    "algebra": 20, "geometry": 20, "calculus": 12, "probability": 12,
    "number_theory": 10, "prealgebra": 10, "precalculus_graph": 10,
    "advanced_multistep": 6,
}


def pick(limit: int) -> pd.DataFrame:
    df = pd.read_csv(BENCH)
    if limit and limit >= len(df):
        return df
    frames = []
    for group, count in GROUP_COUNTS.items():
        sub = df[df["group"] == group]
        frames.append(sub.head(count))
    out = pd.concat(frames).head(limit) if limit else pd.concat(frames)
    return out.reset_index(drop=True)


def evaluate_one(retriever, row, top_k: int, min_score: float) -> dict:
    docs = retriever.retrieve(row["problem_vi"], top_k=top_k, min_score=min_score)
    gold_labels = GROUP_LABELS.get(row["group"], set())
    ref = normalize_answer(str(row["reference_answer"]))
    label_ranks = []
    answer_ranks = []
    for rank, doc in enumerate(docs, start=1):
        if gold_labels and set(doc.labels) & gold_labels:
            label_ranks.append(rank)
        doc_answer = normalize_answer(extract_boxed(doc.solution) or doc.solution)
        if ref and ref in doc_answer:
            answer_ranks.append(rank)
    return {
        "bench_id": row["bench_id"],
        "group": row["group"],
        "difficulty": row["difficulty"],
        "num_docs": len(docs),
        "coverage": bool(docs),
        "label_hit": bool(label_ranks),
        "label_rr": (1.0 / label_ranks[0]) if label_ranks else 0.0,
        "answer_hit": bool(answer_ranks),
        "answer_rr": (1.0 / answer_ranks[0]) if answer_ranks else 0.0,
        "top1_cosine": round(float(docs[0].cosine_score), 4) if docs else 0.0,
        "top1_labels": list(docs[0].labels)[:6] if docs else [],
        "question": str(row["problem_vi"])[:180],
    }


def summarize(rows: list[dict], name: str, top_k: int) -> dict:
    df = pd.DataFrame(rows)
    label_evaluable = df[df["group"].isin(GROUP_LABELS)]
    by_group = {}
    for group, sub in label_evaluable.groupby("group"):
        by_group[group] = {
            "n": int(len(sub)),
            "recall_at_k": round(float(sub["label_hit"].mean()), 4),
            "mrr": round(float(sub["label_rr"].mean()), 4),
            "answer_recall_at_k": round(float(sub["answer_hit"].mean()), 4),
            "coverage": round(float(sub["coverage"].mean()), 4),
        }
    return {
        "condition": name,
        "top_k": top_k,
        "n": int(len(df)),
        "recall_at_k": round(float(label_evaluable["label_hit"].mean()), 4),
        "mrr": round(float(label_evaluable["label_rr"].mean()), 4),
        "answer_recall_at_k": round(float(df["answer_hit"].mean()), 4),
        "answer_mrr": round(float(df["answer_rr"].mean()), 4),
        "coverage_at_k": round(float(df["coverage"].mean()), 4),
        "mean_docs": round(float(df["num_docs"].mean()), 2),
        "mean_top1_cosine": round(float(df["top1_cosine"].mean()), 4),
        "by_group": by_group,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=100)
    parser.add_argument("--top-k", type=int, default=TOP_K)
    parser.add_argument("--min-score", type=float, default=None)
    args = parser.parse_args()

    gate = MIN_SCORE if args.min_score is None else args.min_score
    subset = pick(args.limit)
    retriever = get_retriever()
    started = time.perf_counter()

    ungated_rows, gated_rows = [], []
    for i, (_, row) in enumerate(subset.iterrows(), 1):
        ungated_rows.append(evaluate_one(retriever, row, args.top_k, 0.0))
        gated_rows.append(evaluate_one(retriever, row, args.top_k, gate))
        if i % 10 == 0:
            print(f"{i}/{len(subset)} elapsed={time.perf_counter()-started:.1f}s",
                  flush=True)

    ungated = summarize(ungated_rows, "ungated_ranking", args.top_k)
    gated = summarize(gated_rows, "production_gate", args.top_k)
    payload = {
        "benchmark": str(BENCH),
        "num_corpus_documents": retriever.size,
        "min_score_gate": gate,
        "bm25_enabled": bool(retriever.bm25_enabled),
        "reranker_enabled": bool(retriever.reranker_enabled),
        "hybrid": bool(getattr(retriever, "hybrid", False)),
        "ungated": ungated,
        "production_gate": gated,
        "elapsed_s": round(time.perf_counter() - started, 1),
        "caveats": [
            "Subject recall uses benchmark-group -> corpus-subject mapping, not "
            "per-question human relevance judgements.",
            "Answer recall is a lower bound: held-out problems and their exact "
            "solutions need not exist in the retrieval corpus.",
            "Calculus has no corpus subject; it is mapped to precalculus.",
        ],
    }
    OUT.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    pd.DataFrame(gated_rows).to_csv(OUT_CSV, index=False, encoding="utf-8-sig")
    print(json.dumps({"ungated": ungated, "gated": gated}, indent=2,
                     ensure_ascii=False), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
