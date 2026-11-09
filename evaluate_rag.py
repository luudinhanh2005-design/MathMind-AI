"""Đánh giá end-to-end pipeline RAG trên bộ eval.

Chạy:
    python evaluate_rag.py --limit 20
    python evaluate_rag.py --limit 20 --workers 3      # song song (cloud)
    python evaluate_rag.py --limit 20 --resume         # chạy tiếp, bỏ qua câu xong
    python evaluate_rag.py --no-rag --limit 20

Cần ít nhất một API key trong .env (hoặc Ollama đang chạy).

Ghi chú:
- `--workers 1` là an toàn nhất cho Ollama (một GPU, chạy song song sẽ chậm hơn).
- Với provider cloud, `--workers 3..5` giảm mạnh thời gian chờ mạng.
- Kết quả được ghi lại sau mỗi câu, nên Ctrl+C giữa chừng vẫn giữ được phần đã chấm.
"""

from __future__ import annotations

import argparse
import json
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from threading import Lock

import pandas as pd

from config import EVAL_DIR, RAG_EVAL_CSV, TOP_K, runtime_config, setup_utf8
from math_utils import answers_equivalent
from observability import git_commit
from prompts import PROMPT_VERSION
from rag_pipeline import RAGPipeline
from router import AllProvidersFailed


def _empty_row(row: pd.Series, question: str, reference: str, error: str,
               elapsed: float = 0.0) -> dict:
    return {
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
        "latency": round(elapsed, 2),
        "answer": "",
        "error": error,
        "truncated": False,
        "difficulty": "",
        "total_tokens": 0,
        "verification_status": None,
        "verification_raw_status": None,
        "verification_method": None,
        "verification_detail": None,
        "verification_retried": False,
    }


def evaluate_row(
    row: pd.Series,
    pipeline: RAGPipeline,
    providers: list[str] | None,
    top_k: int,
    min_score: float | None,
    use_rag: bool,
    use_cache: bool,
) -> dict:
    """Chấm một câu. Không raise: mọi lỗi được ghi vào cột `error`."""
    question = str(row["problem_vi"])
    reference = str(row.get("reference_answer", ""))
    started = time.perf_counter()
    try:
        result = pipeline.answer(
            question,
            top_k=top_k,
            min_score=min_score,
            use_rag=use_rag,
            use_cache=use_cache,
            providers=providers,
            source="eval",
        )
        elapsed = time.perf_counter() - started

        # Đáp án khớp reference nhưng verifier kết luận "failed" là false
        # negative của verifier. Giữ số liệu thô để báo cáo, đồng thời hạ
        # trạng thái xuống "unverified" cho người dùng (không bao giờ báo
        # sai một đáp án đã chắc chắn đúng).
        correct = answers_equivalent(result.final_answer, reference)
        raw_status = result.verification.status if result.verification else None
        if correct and raw_status == "failed":
            result.verification.status = "unverified"
            result.verification.detail = (
                result.verification.detail
                + " (đáp án khớp reference; hạ xuống unverified)"
            )

        return {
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
            "difficulty": result.difficulty,
            "total_tokens": int((result.usage or {}).get("total_tokens", 0) or 0),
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
    except AllProvidersFailed as error:
        return _empty_row(
            row, question, reference, str(error), time.perf_counter() - started
        )
    except Exception as error:  # noqa: BLE001 - một câu lỗi không làm chết cả eval
        return _empty_row(
            row,
            question,
            reference,
            f"{type(error).__name__}: {error}",
            time.perf_counter() - started,
        )


def _status_text(record: dict) -> str:
    status = "ĐÚNG" if record["correct"] else "SAI"
    if record.get("truncated"):
        status += " (CẮT)"
    if record.get("error"):
        status = f"LỖI ({record['error'][:80]})"
    return status


def _as_bool(value) -> bool:
    if isinstance(value, str):
        return value.strip().lower() in {"true", "1", "yes"}
    return bool(value)


def _coerce_record(item: dict) -> dict:
    """Chuẩn hoá record đọc từ CSV cũ (pandas có thể trả về str/NaN)."""
    item["id"] = int(item["id"])
    item["correct"] = _as_bool(item.get("correct", False))
    item["cached"] = _as_bool(item.get("cached", False))
    item["used_rag"] = _as_bool(item.get("used_rag", False))
    item["truncated"] = _as_bool(item.get("truncated", False))
    item["verification_retried"] = _as_bool(item.get("verification_retried", False))
    try:
        item["latency"] = float(item.get("latency") or 0.0)
    except (TypeError, ValueError):
        item["latency"] = 0.0
    try:
        item["total_tokens"] = int(item.get("total_tokens") or 0)
    except (TypeError, ValueError):
        item["total_tokens"] = 0
    item["error"] = str(item.get("error") or "")
    item.setdefault("difficulty", "")
    return item


def main() -> None:
    setup_utf8()
    parser = argparse.ArgumentParser(description="Đánh giá RAG end-to-end")
    parser.add_argument("--eval-csv", type=str, default=str(RAG_EVAL_CSV))
    parser.add_argument(
        "--limit", type=int, default=20, help="0 = chạy toàn bộ bộ eval"
    )
    parser.add_argument("--top-k", type=int, default=TOP_K)
    parser.add_argument("--min-score", type=float, default=None)
    parser.add_argument("--no-rag", action="store_true")
    parser.add_argument("--provider", type=str, default="")
    parser.add_argument("--no-cache", action="store_true")
    parser.add_argument(
        "--workers",
        type=int,
        default=1,
        help="Số câu chạy song song (1 = tuần tự; Ollama nên để 1)",
    )
    parser.add_argument(
        "--resume",
        action="store_true",
        help="Đọc file dự đoán cũ và bỏ qua các câu đã chấm thành công",
    )
    parser.add_argument("--output", type=str, default=str(EVAL_DIR / "rag_report.json"))
    parser.add_argument(
        "--predictions",
        type=str,
        default=str(EVAL_DIR / "rag_predictions.csv"),
    )
    args = parser.parse_args()

    df = pd.read_csv(args.eval_csv)
    if args.limit and args.limit > 0:
        df = df.head(args.limit)
    providers = [item for item in args.provider.split(",") if item.strip()] or None
    pipeline = RAGPipeline()

    records: dict[int, dict] = {}
    if args.resume and Path(args.predictions).exists():
        old = pd.read_csv(args.predictions).fillna("")
        for item in old.to_dict("records"):
            record = _coerce_record(item)
            records[record["id"]] = record
        done = {
            item_id
            for item_id, item in records.items()
            if item["error"] == ""
        }
        print(f"[resume] đã có {len(done)} câu chấm xong, sẽ bỏ qua.")
    else:
        done = set()

    pending = [
        (index, row)
        for index, row in df.iterrows()
        if int(row["id"]) not in done
    ]

    EVAL_DIR.mkdir(parents=True, exist_ok=True)
    lock = Lock()
    finished = 0
    total_pending = len(pending)

    def store(record: dict) -> None:
        nonlocal finished
        with lock:
            records[int(record["id"])] = record
            finished += 1
            pd.DataFrame(
                [records[key] for key in sorted(records)]
            ).to_csv(args.predictions, index=False, encoding="utf-8-sig")

    def report(record: dict, position: int) -> None:
        print(
            f"[{position}/{total_pending}] {_status_text(record)}"
            f" | ref={record['reference']!r}"
            f" | pred={record['prediction']!r}"
            f" | {record['latency']:.1f}s"
            f" | {record.get('difficulty', '')}"
        )

    if args.workers > 1 and total_pending > 1:
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            futures = {}
            for position, (_, row) in enumerate(pending, start=1):
                future = pool.submit(
                    evaluate_row,
                    row,
                    pipeline,
                    providers,
                    args.top_k,
                    args.min_score,
                    not args.no_rag,
                    not args.no_cache,
                )
                futures[future] = position
            for future in as_completed(futures):
                record = future.result()
                store(record)
                report(record, futures[future])
    else:
        for position, (_, row) in enumerate(pending, start=1):
            record = evaluate_row(
                row,
                pipeline,
                providers,
                args.top_k,
                args.min_score,
                not args.no_rag,
                not args.no_cache,
            )
            store(record)
            report(record, position)

    predictions = pd.DataFrame([records[key] for key in sorted(records)])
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
        "workers": args.workers,
        "git_commit": git_commit(),
        "prompt_version": PROMPT_VERSION,
        "config": runtime_config(),
        "accuracy": round(
            float(successful["correct"].mean()) if len(successful) else 0.0, 4
        ),
        "mean_latency": round(
            float(successful["latency"].mean()) if len(successful) else 0.0, 2
        ),
        "cache_hit_rate": round(
            float(successful["cached"].mean()) if len(successful) else 0.0, 4
        ),
        "rag_rate": round(
            float(successful["used_rag"].mean()) if len(successful) else 0.0, 4
        ),
        "truncated": int(successful["truncated"].fillna(False).sum()),
        "total_tokens": int(successful["total_tokens"].fillna(0).sum()),
        "verification": {},
        "by_level": {},
        "by_provider": {},
        "by_difficulty": {},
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
        if "difficulty" in successful:
            for difficulty, group in successful.groupby("difficulty"):
                if not str(difficulty):
                    continue
                summary["by_difficulty"][str(difficulty)] = {
                    "n": len(group),
                    "accuracy": round(float(group["correct"].mean()), 4),
                    "mean_latency": round(float(group["latency"].mean()), 2),
                }

    with open(args.output, "w", encoding="utf-8") as handle:
        json.dump(summary, handle, ensure_ascii=False, indent=2)

    print("\n" + "=" * 64)
    print(f"Đã chấm: {summary['num_evaluated']}/{summary['num_questions']} (lỗi: {errors})")
    print(f"Accuracy: {summary['accuracy']:.2%}")
    print(
        f"Latency TB: {summary['mean_latency']:.1f}s | "
        f"Cache hit: {summary['cache_hit_rate']:.0%}"
    )
    print(f"RAG dùng được: {summary['rag_rate']:.0%}")
    print(f"Output bị cắt: {summary['truncated']}")
    print(
        f"Commit: {summary['git_commit']} | prompt {summary['prompt_version']}"
        f" | tổng token: {summary['total_tokens']:,}"
    )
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
    for difficulty, stats in sorted(summary["by_difficulty"].items()):
        print(
            f"  [{difficulty:4s}] n={stats['n']:3d} | acc={stats['accuracy']:.2%}"
            f" | {stats['mean_latency']:.1f}s"
        )
    if summary["num_evaluated"] == 0:
        print("\nChưa chấm được câu nào. Kiểm tra API key trong .env hoặc chạy Ollama.")
    print(f"\nBáo cáo: {args.output}")
    print(f"Dự đoán: {args.predictions}")


if __name__ == "__main__":
    main()
