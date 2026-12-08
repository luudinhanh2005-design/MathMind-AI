import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))
os.environ.setdefault("AI_MODE", "local_only")

import pandas as pd

from app.core.engine import solve_math

df = pd.read_csv(ROOT / "reports/full_system_test/data/benchmark_500.csv")
rows = df[df["bench_id"].isin(["M123", "M189", "C01"])]
out = []
for _, row in rows.iterrows():
    started = time.perf_counter()
    try:
        result = solve_math(question=row["problem_vi"], use_rag=True, use_cache=False,
                            max_tokens=256, mode="solve")
        payload = {
            "bench_id": row["bench_id"],
            "provider": result.get("provider"),
            "final_answer": result.get("final_answer"),
            "reference": row["reference_answer"],
            "verification": (result.get("verification") or {}).get("status"),
            "evaluation": (result.get("evaluation") or {}).get("status"),
            "latency_s": round(time.perf_counter() - started, 2),
            "completion_tokens": (result.get("usage") or {}).get("completion_tokens"),
            "timings": result.get("timings"),
            "answer_chars": len(str(result.get("answer") or "")),
        }
    except Exception as exc:
        payload = {"bench_id": row["bench_id"], "error": f"{type(exc).__name__}: {exc}",
                   "latency_s": round(time.perf_counter() - started, 2)}
    out.append(payload)
    print(json.dumps(payload, ensure_ascii=True), flush=True)

(ROOT / "reports/full_system_test/data/rag_context_smoke.json").write_text(
    json.dumps(out, indent=2, ensure_ascii=False), encoding="utf-8")
