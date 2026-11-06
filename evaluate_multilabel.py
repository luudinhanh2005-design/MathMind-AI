import argparse
import json
from pathlib import Path

import pandas as pd

from classify_multilabel import LABELS, classify_with_evidence
from config import EVAL_DIR, GOLD_MULTILABEL_CSV


def parse_labels(value):
    if pd.isna(value):
        return set()
    return {part.strip() for part in str(value).split(",") if part.strip()}


def safe_divide(numerator, denominator):
    return numerator / denominator if denominator else 0.0


def evaluate(gold_df):
    gold_sets = gold_df["labels"].apply(parse_labels)
    pred_sets = gold_df["problem"].apply(
        lambda p: set(classify_with_evidence(p)[0])
    )

    rows = []
    for label in LABELS:
        tp = sum(1 for g, p in zip(gold_sets, pred_sets) if label in g and label in p)
        fp = sum(1 for g, p in zip(gold_sets, pred_sets) if label not in g and label in p)
        fn = sum(1 for g, p in zip(gold_sets, pred_sets) if label in g and label not in p)

        precision = safe_divide(tp, tp + fp)
        recall = safe_divide(tp, tp + fn)
        f1 = safe_divide(2 * precision * recall, precision + recall)

        rows.append(
            {
                "label": label,
                "tp": tp,
                "fp": fp,
                "fn": fn,
                "precision": precision,
                "recall": recall,
                "f1": f1,
                "gold_count": sum(1 for g in gold_sets if label in g),
                "pred_count": sum(1 for p in pred_sets if label in p),
            }
        )

    total_tp = sum(r["tp"] for r in rows)
    total_fp = sum(r["fp"] for r in rows)
    total_fn = sum(r["fn"] for r in rows)

    micro_precision = safe_divide(total_tp, total_tp + total_fp)
    micro_recall = safe_divide(total_tp, total_tp + total_fn)
    micro_f1 = safe_divide(
        2 * micro_precision * micro_recall, micro_precision + micro_recall
    )
    macro_f1 = sum(r["f1"] for r in rows) / len(rows)

    exact_match = sum(1 for g, p in zip(gold_sets, pred_sets) if g == p) / len(gold_sets)

    return rows, {
        "gold_rows": len(gold_df),
        "micro_precision": micro_precision,
        "micro_recall": micro_recall,
        "micro_f1": micro_f1,
        "macro_f1": macro_f1,
        "exact_match": exact_match,
        "total_tp": total_tp,
        "total_fp": total_fp,
        "total_fn": total_fn,
    }, gold_sets, pred_sets


def print_report(rows, summary):
    print("=== PER-LABEL METRICS ===")
    for row in rows:
        print(
            f"{row['label']:18s} "
            f"P={row['precision']:.3f} R={row['recall']:.3f} F1={row['f1']:.3f} "
            f"TP={row['tp']:3d} FP={row['fp']:3d} FN={row['fn']:3d} "
            f"gold={row['gold_count']:3d} pred={row['pred_count']:3d}"
        )

    print("\n=== SUMMARY ===")
    print("Gold rows:", summary["gold_rows"])
    print("Micro Precision:", round(summary["micro_precision"], 4))
    print("Micro Recall:", round(summary["micro_recall"], 4))
    print("Micro F1:", round(summary["micro_f1"], 4))
    print("Macro F1:", round(summary["macro_f1"], 4))
    print("Exact match:", round(summary["exact_match"], 4))
    print("Total TP/FP/FN:", summary["total_tp"], summary["total_fp"], summary["total_fn"])


def print_mismatches(gold_df, gold_sets, pred_sets, limit=30):
    print("\n=== MISMATCH EXAMPLES ===")
    count = 0
    for idx, (g, p) in enumerate(zip(gold_sets, pred_sets)):
        if g == p:
            continue
        count += 1
        if count > limit:
            break
        print(f"\n--- Example {count} (row {idx}) ---")
        print("Problem:", " ".join(str(gold_df.iloc[idx]["problem"]).split())[:300])
        print("Gold:", ", ".join(sorted(g)))
        print("Pred:", ", ".join(sorted(p)))
        print("FP:", ", ".join(sorted(p - g)))
        print("FN:", ", ".join(sorted(g - p)))


def main():
    parser = argparse.ArgumentParser(
        description="Evaluate multi-label classifier against a gold set"
    )
    parser.add_argument(
        "--gold",
        type=Path,
        default=GOLD_MULTILABEL_CSV,
    )
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=EVAL_DIR,
    )
    args = parser.parse_args()

    gold_df = pd.read_csv(args.gold)
    rows, summary, gold_sets, pred_sets = evaluate(gold_df)

    args.out_dir.mkdir(parents=True, exist_ok=True)
    metrics_df = pd.DataFrame(rows)
    metrics_df.to_csv(args.out_dir / "evaluation_metrics.csv", index=False, encoding="utf-8-sig")

    with (args.out_dir / "evaluation_summary.json").open("w", encoding="utf-8") as f:
        json.dump(summary, f, ensure_ascii=False, indent=2)

    print_report(rows, summary)
    print_mismatches(gold_df, gold_sets, pred_sets)


if __name__ == "__main__":
    main()
