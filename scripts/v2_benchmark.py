"""Benchmark V2: đo latency/định tuyến trên model local Qwen3-4B thật.

Chạy:  .venv\\Scripts\\python.exe scripts\\v2_benchmark.py

Script này KHÔNG tự bịa kết quả: nó gọi pipeline thật, ghi lại đúng những gì
xảy ra (kể cả lỗi). Kết quả lưu vào reports/v2_benchmark.json.
"""

from __future__ import annotations

import json
import statistics
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

QUESTIONS = [
    "Tính đạo hàm của hàm số y = x^3 + 2x",
    "Tính tích phân của x^2 từ 0 đến 1",
    "Tính giới hạn của sin(x)/x khi x tiến tới 0",
    "Có bao nhiêu cách chọn 3 học sinh từ 10 học sinh?",
    "ƯCLN(12, 18) bằng bao nhiêu?",
    "Phân tích 360 ra thừa số nguyên tố",
    "Giải phương trình x^2 - 5x + 6 = 0",
    "Một hình chữ nhật có chiều dài 8cm và chiều rộng 5cm. Tính diện tích.",
    "Một lớp có 20 nam và 15 nữ. Chọn ngẫu nhiên 1 học sinh. Tính xác suất chọn được học sinh nữ.",
    "Tìm số nguyên tố lớn nhất có hai chữ số.",
]


def main() -> int:
    from ai_engine.orchestration import get_orchestrator
    from ai_engine.llm import model_manager
    from ai_engine.llm.hardware_manager import detect_hardware
    from rag_pipeline import RAGPipeline

    started = time.perf_counter()
    preload = model_manager.ensure_ready()
    preload_ms = (time.perf_counter() - started) * 1000
    hardware = detect_hardware()
    print(f"[benchmark] model ready: {preload} ({preload_ms:.0f} ms)")

    pipeline = RAGPipeline()
    pipeline.retriever.size  # trigger lazy load (embeddings + FAISS + BM25)
    orchestrator = get_orchestrator(pipeline)

    rows: list[dict] = []
    for index, question in enumerate(QUESTIONS, start=1):
        t = time.perf_counter()
        error = ""
        result: dict = {}
        try:
            result = orchestrator.solve(
                question,
                use_rag=True,
                use_cache=False,
                user_confirmed_cloud=False,
            )
        except Exception as exc:  # noqa: BLE001 - ghi nhận lỗi thật
            error = f"{type(exc).__name__}: {exc}"
        elapsed = round((time.perf_counter() - t) * 1000, 1)
        evaluation = result.get("evaluation") or {}
        row = {
            "index": index,
            "question": question,
            "latency_ms": elapsed,
            "provider": result.get("provider", ""),
            "model_source": result.get("model_source", ""),
            "final_answer": result.get("final_answer", ""),
            "evaluation_status": evaluation.get("status", ""),
            "evaluation_score": evaluation.get("score"),
            "tool_kind": (result.get("orchestration") or {}).get("tool", {}).get("kind")
            if (result.get("orchestration") or {}).get("tool")
            else "",
            "fallback_used": result.get("fallback_used", False),
            "nodes": (result.get("orchestration") or {}).get("nodes_executed", []),
            "answer_preview": (result.get("answer", "") or "")[:200],
            "error": error,
        }
        rows.append(row)
        print(
            f"[{index}/{len(QUESTIONS)}] {elapsed:8.0f} ms  "
            f"{row['provider'] or '-':8} {row['evaluation_status'] or '-':16} "
            f"{row['final_answer'] or '-':>18}  {question[:40]}"
        )

    latencies = [row["latency_ms"] for row in rows if not row["error"]]
    summary = {
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "hardware": hardware.to_dict(),
        "model_preload_ms": round(preload_ms, 1),
        "model_ready": preload,
        "total": len(rows),
        "errors": sum(1 for row in rows if row["error"]),
        "tool_solved": sum(1 for row in rows if row["tool_kind"]),
        "fallback_used": sum(1 for row in rows if row["fallback_used"]),
        "latency_ms": {
            "mean": round(statistics.mean(latencies), 1) if latencies else None,
            "median": round(statistics.median(latencies), 1) if latencies else None,
            "min": min(latencies) if latencies else None,
            "max": max(latencies) if latencies else None,
        },
        "results": rows,
    }
    out = ROOT / "reports" / "v2_benchmark.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k != "results"}, ensure_ascii=False, indent=2))
    print(f"[benchmark] saved -> {out}")
    return 0 if summary["errors"] == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
