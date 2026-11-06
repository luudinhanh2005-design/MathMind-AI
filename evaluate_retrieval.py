"""Đo chất lượng retrieval trên bộ eval.

Chỉ số:
- coverage@k: tỉ lệ câu có ít nhất 1 tài liệu vượt ngưỡng điểm.
- label_hit@1 / @k: tài liệu top-1 / trong top-k có nhãn trùng nhãn vàng.
- label_mrr: nghịch đảo hạng của tài liệu trùng nhãn đầu tiên.
- answer_hit@k: có tài liệu nào trong top-k chứa cùng đáp án ``\\boxed{}``.
- cosine top-1 trung bình.

Chạy:
    python evaluate_retrieval.py
    python evaluate_retrieval.py --limit 20 --top-k 4
"""

from __future__ import annotations

import argparse
import json
from statistics import mean

import pandas as pd

from config import EVAL_DIR, MIN_SCORE, RAG_EVAL_CSV, setup_utf8
from math_utils import extract_boxed, normalize_answer
from retrieval import Retriever


def _labels(value) -> set[str]:
    if isinstance(value, (list, tuple, set)):
        return {str(item).strip() for item in value if str(item).strip()}
    return {
        item.strip()
        for item in str(value or "").split(";")
        if item.strip() and item.strip() != "other"
    }


def evaluate(
    eval_csv=RAG_EVAL_CSV,
    top_k: int = 4,
    limit: int | None = None,
    min_score: float | None = None,
) -> dict:
    df = pd.read_csv(eval_csv)
    if limit:
        df = df.head(limit)

    effective_min_score = MIN_SCORE if min_score is None else min_score
    retriever = Retriever(min_score=effective_min_score)

    rows: list[dict] = []
    for _, row in df.iterrows():
        gold_labels = _labels(row.get("labels"))
        reference = normalize_answer(row.get("reference_answer", ""))

        documents = retriever.retrieve(
            str(row["problem_vi"]),
            top_k=top_k,
            min_score=min_score,
            label_filter=None,
        )

        doc_labels = [set(doc.labels) for doc in documents]
        label_ranks = [
            rank
            for rank, labels in enumerate(doc_labels, start=1)
            if gold_labels and labels.intersection(gold_labels)
        ]
        label_hit = bool(label_ranks)
        label_hit_at_1 = bool(doc_labels and gold_labels and doc_labels[0] & gold_labels)

        answer_ranks = [
            rank
            for rank, doc in enumerate(documents, start=1)
            if reference and normalize_answer(extract_boxed(doc.solution)) == reference
        ]

        retrieved_label_union: set[str] = set()
        for labels in doc_labels:
            retrieved_label_union |= labels

        rows.append(
            {
                "id": int(row["id"]),
                "level": str(row.get("level", "")),
                "coverage": bool(documents),
                "num_docs": len(documents),
                "label_evaluable": bool(gold_labels),
                "top1_cosine": documents[0].cosine_score if documents else 0.0,
                "top1_score": documents[0].score if documents else 0.0,
                "label_hit": label_hit,
                "label_hit_at_1": label_hit_at_1,
                "label_mrr": (1.0 / label_ranks[0]) if label_ranks else 0.0,
                "answer_hit": bool(answer_ranks),
                "answer_mrr": (1.0 / answer_ranks[0]) if answer_ranks else 0.0,
                "gold_labels": sorted(gold_labels),
                "retrieved_labels": sorted(retrieved_label_union),
                "question": str(row["problem_vi"])[:180],
            }
        )

    frame = pd.DataFrame(rows)
    valid = frame[frame["coverage"]]
    # Câu chỉ có nhãn "other" không dùng được cho label-hit; loại khỏi mẫu số.
    labeled = frame[frame["label_evaluable"]]

    summary = {
        "eval_csv": str(eval_csv),
        "num_questions": len(frame),
        "num_label_evaluable": len(labeled),
        "top_k": top_k,
        "min_score": effective_min_score,
        "coverage_at_k": round(float(frame["coverage"].mean()), 4),
        "label_hit_at_1": round(float(labeled["label_hit_at_1"].mean()) if len(labeled) else 0.0, 4),
        "label_hit_at_k": round(float(labeled["label_hit"].mean()) if len(labeled) else 0.0, 4),
        "label_mrr": round(float(labeled["label_mrr"].mean()) if len(labeled) else 0.0, 4),
        "answer_hit_at_k": round(float(frame["answer_hit"].mean()), 4),
        "answer_mrr": round(float(frame["answer_mrr"].mean()), 4),
        "mean_top1_cosine": round(float(valid["top1_cosine"].mean()) if len(valid) else 0.0, 4),
        "mean_top1_score": round(float(valid["top1_score"].mean()) if len(valid) else 0.0, 4),
        "mean_docs_per_query": round(float(frame["num_docs"].mean()), 2),
        "by_level": {},
    }

    for level, group in frame.groupby("level"):
        group_labeled = group[group["label_evaluable"]]
        summary["by_level"][level] = {
            "n": len(group),
            "n_labeled": len(group_labeled),
            "coverage_at_k": round(float(group["coverage"].mean()), 4),
            "label_hit_at_k": round(
                float(group_labeled["label_hit"].mean()) if len(group_labeled) else 0.0, 4
            ),
            "answer_hit_at_k": round(float(group["answer_hit"].mean()), 4),
            "mean_top1_cosine": round(float(group["top1_cosine"].mean()), 4),
        }

    failures = labeled[~labeled["label_hit"]].sort_values(
        "top1_cosine", ascending=False
    )
    summary["label_miss_examples"] = failures.head(10)[
        ["level", "top1_cosine", "gold_labels", "retrieved_labels", "question"]
    ].to_dict(orient="records")

    return summary


def main() -> None:
    setup_utf8()
    parser = argparse.ArgumentParser(description="Đánh giá retrieval")
    parser.add_argument("--eval-csv", type=str, default=str(RAG_EVAL_CSV))
    parser.add_argument("--top-k", type=int, default=4)
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--min-score", type=float, default=None)
    parser.add_argument("--output", type=str, default=str(EVAL_DIR / "retrieval_report.json"))
    args = parser.parse_args()

    summary = evaluate(
        eval_csv=args.eval_csv,
        top_k=args.top_k,
        limit=args.limit,
        min_score=args.min_score,
    )

    EVAL_DIR.mkdir(parents=True, exist_ok=True)
    with open(args.output, "w", encoding="utf-8") as handle:
        json.dump(summary, handle, ensure_ascii=False, indent=2)

    print("=" * 64)
    print(
        f"Số câu: {summary['num_questions']} | top_k={summary['top_k']}"
        f" | min_score={summary['min_score']}"
    )
    print(f"Câu có nhãn để chấm  : {summary['num_label_evaluable']}")
    print("=" * 64)
    print(f"Coverage@{summary['top_k']}      : {summary['coverage_at_k']:.2%}")
    print(f"Label hit@1          : {summary['label_hit_at_1']:.2%}")
    print(f"Label hit@{summary['top_k']}          : {summary['label_hit_at_k']:.2%}")
    print(f"Label MRR            : {summary['label_mrr']:.4f}")
    print(f"Answer hit@{summary['top_k']}         : {summary['answer_hit_at_k']:.2%}")
    print(f"Cosine top-1 TB      : {summary['mean_top1_cosine']:.4f}")
    print(f"Số tài liệu / câu TB : {summary['mean_docs_per_query']}")

    print("\nTheo level:")
    for level, stats in sorted(summary["by_level"].items()):
        print(
            f"  {level:8s} n={stats['n']:3d} (nhãn={stats['n_labeled']:2d})"
            f" | coverage={stats['coverage_at_k']:.2%}"
            f" | label_hit={stats['label_hit_at_k']:.2%}"
            f" | answer_hit={stats['answer_hit_at_k']:.2%}"
            f" | cosine={stats['mean_top1_cosine']:.3f}"
        )

    print(f"\nBáo cáo: {args.output}")


if __name__ == "__main__":
    main()
