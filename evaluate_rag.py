"""Đánh giá end-to-end pipeline RAG trên bộ eval.

Chạy:
    python evaluate_rag.py --limit 20
    python evaluate_rag.py --limit 20 --workers 3      # song song (cloud)
    python evaluate_rag.py --limit 20 --resume         # chạy tiếp, bỏ qua câu xong
    python evaluate_rag.py --no-rag --limit 20

Mỗi lần chạy tạo một run mới trong ``data/evaluation/runs/<run-id>/`` và
**từ chối ghi đè** kết quả cũ (trừ khi có ``--resume``). Dùng ``--run-id``
để đặt tên cố định, ví dụ:

    python evaluate_rag.py --no-rag --run-id v5_clean_norag_20261207

Cần ít nhất một API key trong .env (hoặc Ollama đang chạy).

Ghi chú:
- `--workers 1` là an toàn nhất cho Ollama (một GPU, chạy song song sẽ chậm hơn).
- Với provider cloud, `--workers 3..5` giảm mạnh thời gian chờ mạng.
- Kết quả được ghi lại sau mỗi câu, nên Ctrl+C giữa chừng vẫn giữ được phần đã chấm.
"""

from __future__ import annotations

import argparse
import atexit
import os
import json
import platform
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from threading import Lock

import pandas as pd

from config import (
    EVAL_DIR,
    LOCAL_SERVER_URL,
    RAG_EVAL_CSV,
    TOP_K,
    runtime_config,
    setup_utf8,
)
from answer_equivalence import (
    ALLOW_DEGREES,
    ALLOW_UNITLESS,
    MAX_DECIMALS,
    RTOL,
    compare_answers,
    legacy_answers_equivalent,
)
from local_llm import (
    effective_sampling,
    gguf_model_path,
    last_request_sampling,
    model_name,
)
from benchmark_manifest import (
    build_start_manifest,
    finalize_manifest,
    git_info,
    hardware_info,
    mark_interrupted,
    server_props,
    sha256_file,
    write_manifest,
)
from observability import git_commit
from prompts import PROMPT_VERSION
from rag_pipeline import RAGPipeline
from router import AllProvidersFailed


def _as_bool(value) -> bool:
    if isinstance(value, str):
        return value.strip().lower() in {"true", "1", "yes"}
    return bool(value)


def _probe_server() -> dict:
    """Hỏi llama-server xem thực tế đang nạp GGUF nào."""
    import urllib.request

    url = str(LOCAL_SERVER_URL).rstrip("/") + "/v1/models"
    try:
        with urllib.request.urlopen(url, timeout=5) as response:  # noqa: S310
            payload = json.loads(response.read().decode("utf-8"))
        item = (payload.get("data") or [{}])[0]
        meta = item.get("meta") or {}
        info = {
            "id": item.get("id"),
            "size": meta.get("size"),
            "ftype": meta.get("ftype"),
            "path": meta.get("path"),
            "url": url,
        }
        try:
            health_url = str(LOCAL_SERVER_URL).rstrip("/") + "/health"
            with urllib.request.urlopen(health_url, timeout=5) as response:  # noqa: S310
                health = json.loads(response.read().decode("utf-8"))
            info["health"] = health.get("status", "ok")
        except Exception as health_error:  # noqa: BLE001
            info["health"] = f"unknown: {type(health_error).__name__}"
        return info
    except Exception as error:  # noqa: BLE001 - chỉ là thông tin chẩn đoán
        return {"url": url, "error": f"{type(error).__name__}: {error}"}


def _empty_row(row: pd.Series, question: str, reference: str, error: str,
               elapsed: float = 0.0, run_id: str = "") -> dict:
    return {
        "id": int(row["id"]),
        "run_id": run_id,
        "level": str(row.get("level", "")),
        "subject": str(row.get("subject", "")),
        "has_diagram": _as_bool(row.get("has_diagram", False)),
        "question": question,
        "reference": reference,
        "prediction": "",
        "correct": False,
        "correct_legacy": False,
        "evaluator_verdict": "UNPARSEABLE",
        "evaluator_method": "runtime_error",
        "evaluator_detail": "",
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
        "geometry_trace": "{}",
    }


def evaluate_row(
    row: pd.Series,
    pipeline: RAGPipeline,
    providers: list[str] | None,
    top_k: int,
    min_score: float | None,
    use_rag: bool,
    use_cache: bool,
    run_id: str = "",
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
        comparison = compare_answers(result.final_answer, reference)
        correct = comparison["verdict"] == "PASS"
        legacy_correct = legacy_answers_equivalent(result.final_answer, reference)
        raw_status = result.verification.status if result.verification else None
        if correct and raw_status == "failed":
            result.verification.status = "unverified"
            result.verification.detail = (
                result.verification.detail
                + " (đáp án khớp reference; hạ xuống unverified)"
            )

        return {
            "id": int(row["id"]),
            "run_id": run_id,
            "level": str(row.get("level", "")),
            "subject": str(row.get("subject", "")),
            "has_diagram": _as_bool(row.get("has_diagram", False)),
            "question": question,
            "reference": reference,
            "prediction": result.final_answer,
            "correct": correct,
            "correct_legacy": legacy_correct,
            "evaluator_verdict": comparison["verdict"],
            "evaluator_method": comparison["method"],
            "evaluator_detail": json.dumps(
                comparison.get("detail", {}), ensure_ascii=False, default=str
            )[:2000],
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
            "geometry_trace": json.dumps(
                getattr(result, "geometry_trace", {}) or {}, ensure_ascii=False, default=str
            )[:4000],
        }
    except AllProvidersFailed as error:
        return _empty_row(
            row,
            question,
            reference,
            str(error),
            time.perf_counter() - started,
            run_id,
        )
    except Exception as error:  # noqa: BLE001 - một câu lỗi không làm chết cả eval
        return _empty_row(
            row,
            question,
            reference,
            f"{type(error).__name__}: {error}",
            time.perf_counter() - started,
            run_id,
        )


def _status_text(record: dict) -> str:
    status = "ĐÚNG" if record["correct"] else "SAI"
    if record.get("truncated"):
        status += " (CẮT)"
    if record.get("error"):
        status = f"LỖI ({record['error'][:80]})"
    return status


def _coerce_record(item: dict) -> dict:
    """Chuẩn hoá record đọc từ CSV cũ (pandas có thể trả về str/NaN)."""
    item["id"] = int(item["id"])
    item["correct"] = _as_bool(item.get("correct", False))
    item["correct_legacy"] = _as_bool(item.get("correct_legacy", False))
    item["has_diagram"] = _as_bool(item.get("has_diagram", False))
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
    started_epoch = time.time()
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
    parser.add_argument(
        "--run-id",
        type=str,
        default="",
        help="Mã run mới; mặc định v5_<rag|norag>_<thời gian>",
    )
    parser.add_argument(
        "--output",
        type=str,
        default="",
        help="Mặc định: data/evaluation/runs/<run-id>/report.json",
    )
    parser.add_argument(
        "--predictions",
        type=str,
        default="",
        help="Mặc định: data/evaluation/runs/<run-id>/predictions.csv",
    )
    args = parser.parse_args()

    run_id = args.run_id or (
        f"{'v5_norag' if args.no_rag else 'v5_rag'}_"
        f"{time.strftime('%Y%m%d_%H%M%S')}"
    )
    run_dir = EVAL_DIR / "runs" / run_id
    predictions_path = (
        Path(args.predictions) if args.predictions else run_dir / "predictions.csv"
    )
    output_path = Path(args.output) if args.output else run_dir / "report.json"

    if not args.resume:
        existing = [path for path in (predictions_path, output_path) if path.exists()]
        if existing:
            parser.error(
                "Từ chối ghi đè kết quả cũ: "
                + ", ".join(str(path) for path in existing)
                + ". Dùng --resume hoặc --run-id khác."
            )

    run_dir.mkdir(parents=True, exist_ok=True)

    df = pd.read_csv(args.eval_csv)
    if args.limit and args.limit > 0:
        df = df.head(args.limit)
    providers = [item for item in args.provider.split(",") if item.strip()] or None

    # TASK 07.2: write manifest ngay khi bắt đầu (giữ nguyên nếu benchmark crash).
    _project_root = Path(__file__).resolve().parent
    _server = _probe_server()
    _props = server_props(str(LOCAL_SERVER_URL))
    _config_snapshot = runtime_config()
    _execution = {
        "workers": int(args.workers),
        "geometry_solver_enabled": bool(
            _config_snapshot.get("geometry_solver_enabled", True)
        ),
        "rag_enabled": not bool(args.no_rag),
        "cache_enabled": not bool(args.no_cache),
        "cloud_fallback_enabled": any(
            item != "local" for item in (providers or [])
        ) if providers is not None else str(_config_snapshot.get("provider")) != "local",
        "retry_enabled": True,
        "local_backend": _config_snapshot.get("local_backend"),
        "provider": args.provider,
    }
    manifest = build_start_manifest(
        run_id=run_id,
        dataset_path=args.eval_csv,
        dataset_sha256=sha256_file(args.eval_csv),
        question_ids=[int(value) for value in df["id"].tolist()],
        eval_csv_rows=int(len(df)),
        model_path=gguf_model_path(),
        model_name_value=model_name(),
        server=_server,
        props=_props,
        config_snapshot=_config_snapshot,
        args={
            "no_rag": bool(args.no_rag),
            "no_cache": bool(args.no_cache),
            "limit": int(args.limit),
            "top_k": int(args.top_k),
            "min_score": args.min_score,
            "provider": args.provider,
            "workers": int(args.workers),
        },
        execution=_execution,
        prompt_version=PROMPT_VERSION,
        evaluator_hash=sha256_file(_project_root / "answer_equivalence.py"),
        git=git_info(_project_root),
        hardware=hardware_info(),
        started_epoch=started_epoch,
        client_sampling=effective_sampling(),
        code_hashes={
            "local_llm.py": sha256_file(_project_root / "local_llm.py"),
            "config.py": sha256_file(_project_root / "config.py"),
            "evaluate_rag.py": sha256_file(_project_root / "evaluate_rag.py"),
            "answer_equivalence.py": sha256_file(
                _project_root / "answer_equivalence.py"
            ),
            "ai_engine/geometry/parser.py": sha256_file(
                _project_root / "ai_engine" / "geometry" / "parser.py"
            ),
            "ai_engine/geometry/verifier.py": sha256_file(
                _project_root / "ai_engine" / "geometry" / "verifier.py"
            ),
            "ai_engine/geometry/target_extractor.py": sha256_file(
                _project_root / "ai_engine" / "geometry" / "target_extractor.py"
            ),
        },
    )
    manifest_path = run_dir / "manifest.json"
    write_manifest(manifest_path, manifest)
    # Nếu process chết giữa chừng, atexit đánh dấu manifest là interrupted.
    atexit.register(mark_interrupted, manifest_path)

    pipeline = RAGPipeline()

    records: dict[int, dict] = {}
    if args.resume and predictions_path.exists():
        old = pd.read_csv(predictions_path).fillna("")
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
            ).to_csv(predictions_path, index=False, encoding="utf-8-sig")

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
                    run_id,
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
                run_id,
            )
            store(record)
            report(record, position)

    predictions = pd.DataFrame([records[key] for key in sorted(records)])
    predictions.to_csv(predictions_path, index=False, encoding="utf-8-sig")

    successful = predictions[predictions["error"] == ""]
    errors = int((predictions["error"] != "").sum())

    import hashlib

    eval_bytes = Path(args.eval_csv).read_bytes()
    verdicts = successful["evaluator_verdict"].fillna("UNPARSEABLE").astype(str)
    methods = successful["evaluator_method"].fillna("").astype(str)
    legacy_ok = successful["correct_legacy"].fillna(False).astype(bool)
    new_ok = successful["correct"].fillna(False).astype(bool)
    latency = successful["latency"].fillna(0.0).astype(float)

    summary = {
        "run_id": run_id,
        "run_dir": str(run_dir),
        "eval_csv": args.eval_csv,
        "eval_csv_sha256": hashlib.sha256(eval_bytes).hexdigest(),
        "server": _probe_server(),
        "gguf_model_path": str(gguf_model_path()) if gguf_model_path() else None,
        "model_name": model_name(),
        "providers_arg": providers,
        "answer_equivalence": {
            "max_decimals": MAX_DECIMALS,
            "rtol": RTOL,
            "allow_unitless": ALLOW_UNITLESS,
            "allow_degrees": ALLOW_DEGREES,
        },
        "evaluator": {
            "pass": int((verdicts == "PASS").sum()),
            "fail": int((verdicts == "FAIL").sum()),
            "unparseable": int((verdicts == "UNPARSEABLE").sum()),
            "methods": methods[methods != ""].value_counts().to_dict(),
        },
        "legacy_accuracy": round(float(legacy_ok.mean()) if len(successful) else 0.0, 4),
        "evaluator_corrections": int((~legacy_ok & new_ok).sum()),
        "evaluator_regressions": int((legacy_ok & ~new_ok).sum()),
        "latency_p50": round(float(latency.quantile(0.5)) if len(latency) else 0.0, 2),
        "latency_p95": round(float(latency.quantile(0.95)) if len(latency) else 0.0, 2),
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
        "by_has_diagram": {},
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
        for flag, group in successful.groupby("has_diagram"):
            key = "has_diagram" if _as_bool(flag) else "no_diagram"
            summary["by_has_diagram"][key] = {
                "n": len(group),
                "accuracy": round(float(group["correct"].mean()), 4),
                "unparseable": int(
                    (group["evaluator_verdict"].fillna("") == "UNPARSEABLE").sum()
                ),
                "mean_latency": round(float(group["latency"].mean()), 2),
            }

    with open(output_path, "w", encoding="utf-8") as handle:
        json.dump(summary, handle, ensure_ascii=False, indent=2)

    # TASK 07.2: finalize manifest (đã ghi start manifest trước khi evaluate).
    ended_epoch = time.time()
    manifest = finalize_manifest(
        manifest,
        summary=summary,
        ended_epoch=ended_epoch,
        run_status="completed",
        model_sha256=sha256_file(str(summary.get("gguf_model_path") or "")),
        request_sampling=last_request_sampling(),
    )
    write_manifest(manifest_path, manifest)

    print("\n" + "=" * 64)
    print(f"Run ID: {run_id}")
    print(f"Đã chấm: {summary['num_evaluated']}/{summary['num_questions']} (lỗi: {errors})")
    print(f"Accuracy: {summary['accuracy']:.2%}")
    print(
        "Bộ chấm: "
        f"PASS={summary['evaluator']['pass']} | "
        f"FAIL={summary['evaluator']['fail']} | "
        f"UNPARSEABLE={summary['evaluator']['unparseable']} | "
        f"legacy={summary['legacy_accuracy']:.2%} | "
        f"sửa được={summary['evaluator_corrections']}"
    )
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
    print(f"\nBáo cáo: {output_path}")
    print(f"Dự đoán: {predictions_path}")


if __name__ == "__main__":
    main()
