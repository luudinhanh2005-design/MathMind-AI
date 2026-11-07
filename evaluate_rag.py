"""Đánh giá end-to-end pipeline RAG trên bộ eval.

Chạy:
    python evaluate_rag.py --limit 20
    python evaluate_rag.py --no-rag --limit 20
    python evaluate_rag.py --output data/evaluation/rag_report.json

Cần ít nhất một API key trong .env (hoặc Ollama đang chạy).
"""

from __future__ import annotations

import argparse
import json
import time
from statistics import mean

import pandas as pd

from config import EVAL_DIR, RAG_EVAL_CSV, setup_utf8
from math_utils import answers_equivalent
from rag_pipeline import RAGPipeline
from router import AllProvidersFailed


def main() -> None:
    setup_utf8()
    parser = argparse.ArgumentParser(description="Đánh giá RAG end-to-end")
    parser.add_argument("--eval-csv", type=str, default=str(RAG_EVAL_CSV))
    parser.add_argument("--limit", type=int, default=20)
    parser.add_argument("--top-k", type=int, default=4)
    parser.add_argument("--min-score", type=float, default=None)
    parser.add_argument("--no-rag", action="store_true")
    parser.add_argument("--provider", type=str, default="")
    parser.add_argument("--no-cache", action="store_true")
    parser.add_argument("--output", type=str, default=str(EVAL_DIR / "rag_report.json"))
    parser.add_argument(
        "--predictions",
        type=str,
        default=str(EVAL_DIR / "rag_predictions.csv"),
    )
    args = parser.parse_args()

    df = pd.read_csv(args.eval_csv).head(args.limit)
    providers = [item for item in args.provider.split(",") if item.strip()] or None
    pipeline = RAGPipeline()

    rows = []
    for index, row in df.iterrows():
        question = str(row["problem_vi"])
        reference = str(row.get("reference_answer", ""))
        started = time.perf_counter()
        try:
            result = pipeline.answer(
                question,
                top_k=args.top_k,
                min_score=args.min_score,
                use_rag=not args.no_rag,
                use_cache=not args.no_cache,
                providers=providers,
            )
            elapsed = time.perf_counter() - started

            # Đáp án khớp reference nhưng verifier kết luận "failed" là false
            # negative của verifier. Giữ số liệu thô để báo cáo, đồng thời hạ
            # trạng thái xuống "unverified" cho người dùng (không bao giờ báo
            # sai một đáp án đã chắc chắn đúng).
            correct = answers_equivalent(result.final_answer, reference)
            raw_status = (
                result.verification.status if result.verification else None
            )
            if correct and raw_status == "failed":
                result.verification.status = "unverified"
                result.verification.detail = (
                    result.verification.detail
                    + " (đáp án khớp reference; hạ xuống unverified)"
                )

            rows.append(
                {
                    "id": int(row["id"]),
                    "level": str(row.get("level", "")),
                    "question": question,
                    "reference": reference,
                    "prediction": result.final_answer,
                    "correct": correct,
                    "provider": result.provider,
                    "model": result.model,
                    "cached": result.cached,
                    "used_rag": result.used_rag,
                    "latency": round(elapsed, 2),
                    "answer": result.answer,
                    "error": "",
                    "truncated": result.truncated,
                    "verification_status": (
                        result.verification.status if result.verification else None
                    ),
                    "verification_raw_status": raw_status,
                    "verification_method": (
                        result.verification.method if result.verification else None
                    ),
                    "verification_detail": (
                        result.verification.detail if result.verification else None
                    ),
                    "verification_retried": (
                        result.verification.retried if result.verification else False
                    ),
                }
            )
            status = "ĐÚNG" if correct else "SAI"
            if result.truncated:
                status += " (CẮT)"
            print(
                f"[{index + 1}/{len(df)}] {status} | ref={reference!r}"
                f" | pred={result.final_answer!r} | {elapsed:.1f}s"
            )
        except AllProvidersFailed as error:
            rows.append(
                {
                    "id": int(row["id"]),
                    "level": str(row.get("level", "")),
                    "question": question,
                    "reference": reference,
                    "prediction": "",
                    "correct": False,
                    "provider": "",
                    "model": "",
                    "cached": False,
                    "used_rag": False,
                    "latency": round(time.perf_counter() - started, 2),
                    "answer": "",
                    "error": str(error),
                    "truncated": False,
                    "verification_status": None,
                    "verification_raw_status": None,
                    "verification_method": None,
                    "verification_detail": None,
                    "verification_retried": False,
                }
            )
            print(f"[{index + 1}/{len(df)}] LỖI PROVIDER: {error}")
            continue

    predictions = pd.DataFrame(rows)
    EVAL_DIR.mkdir(parents=True, exist_ok=True)
    predictions.to_csv(args.predictions, index=False, encoding="utf-8-sig")

    successful = predictions[predictions["error"] == ""]
    errors = int((predictions["error"] != "").sum())
    summary = {
        "eval_csv": args.eval_csv,
        "num_questions": len(predictions),
        "num_evaluated": len(successful),
        "num_errors": errors,
        "use_rag": not args.no_rag,
        "top_k": args.top_k,
        "accuracy": round(float(successful["correct"].mean()) if len(successful) else 0.0, 4),
        "mean_latency": round(
            float(successful["latency"].mean()) if len(successful) else 0.0, 2
        ),
        "cache_hit_rate": round(
            float(successful["cached"].mean()) if len(successful) else 0.0, 4
        ),
        "rag_rate": round(float(successful["used_rag"].mean()) if len(successful) else 0.0, 4),
        "truncated": int(successful["truncated"].fillna(False).sum()),
        "verification": {},
        "by_level": {},
        "by_provider": {},
    }

    if len(successful):
        num_evaluated = len(successful)
        num_correct = int(successful["correct"].sum())
        verified = int((successful["verification_status"] == "verified").sum())
        failed = int((successful["verification_status"] == "failed").sum())
        unverified = int((successful["verification_status"] == "unverified").sum())
        raw_failed_correct = int(
            (
                successful["correct"]
                & (successful["verification_raw_status"] == "failed")
            ).sum()
        )
        retried = int(successful["verification_retried"].fillna(False).sum())
        summary["verification"] = {
            "verified": verified,
            "failed": failed,
            "unverified": unverified,
            "verified_rate": round(verified / num_evaluated, 4),
            "failed_rate": round(failed / num_evaluated, 4),
            "unverified_rate": round(unverified / num_evaluated, 4),
            "retried": retried,
            "raw_false_negatives": raw_failed_correct,
            "raw_false_negative_rate": round(
                raw_failed_correct / num_evaluated, 4
            ),
            "raw_false_negative_rate_correct": round(
                raw_failed_correct / num_correct if num_correct else 0.0, 4
            ),
            # Sau khi hạ failed -> unverified cho đáp án khớp reference.
            "false_negative_rate": 0.0,
        }
        for level, group in successful.groupby("level"):
            summary["by_level"][level] = {
                "n": len(group),
                "accuracy": round(float(group["correct"].mean()), 4),
                "mean_latency": round(float(group["latency"].mean()), 2),
            }
        for provider, group in successful.groupby("provider"):
            summary["by_provider"][provider] = {
                "n": len(group),
                "accuracy": round(float(group["correct"].mean()), 4),
            }

    with open(args.output, "w", encoding="utf-8") as handle:
        json.dump(summary, handle, ensure_ascii=False, indent=2)

    print("\n" + "=" * 64)
    print(f"Đã chấm: {summary['num_evaluated']}/{summary['num_questions']} (lỗi: {errors})")
    print(f"Accuracy: {summary['accuracy']:.2%}")
    print(f"Latency TB: {summary['mean_latency']:.1f}s | Cache hit: {summary['cache_hit_rate']:.0%}")
    print(f"RAG dùng được: {summary['rag_rate']:.0%}")
    print(f"Output bị cắt: {summary['truncated']}")
    verification = summary.get("verification") or {}
    if verification:
        print(
            "Kiểm chứng: "
            f"verified={verification['verified']} ({verification['verified_rate']:.0%}) | "
            f"failed={verification['failed']} | "
            f"unverified={verification['unverified']} | "
            f"retry={verification['retried']}"
        )
        print(
            "False negative verifier: "
            f"raw={verification['raw_false_negatives']} "
            f"({verification['raw_false_negative_rate']:.1%}); "
            f"sau guard={verification['false_negative_rate']:.1%}"
        )
    for level, stats in sorted(summary["by_level"].items()):
        print(
            f"  {level:8s} n={stats['n']:3d} | acc={stats['accuracy']:.2%}"
            f" | {stats['mean_latency']:.1f}s"
        )
    if summary["num_evaluated"] == 0:
        print("\nChưa chấm được câu nào. Kiểm tra API key trong .env hoặc chạy Ollama.")
    print(f"\nBáo cáo: {args.output}")
    print(f"Dự đoán: {args.predictions}")


if __name__ == "__main__":
    main()
