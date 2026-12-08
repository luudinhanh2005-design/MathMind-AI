"""Smoke-test the real V2 solve pipeline against the running llama-server."""
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

os.environ.setdefault("AI_MODE", "local_only")
os.environ.setdefault("LOCAL_MAX_NEW_TOKENS", "256")
os.environ.setdefault("V2_ORCHESTRATOR_ENABLED", "1")
os.environ.setdefault("LANGGRAPH_ENABLED", "1")

from app.core.engine import solve_math  # noqa: E402

OUT = ROOT / "reports/full_system_test/data/engine_smoke.json"
question = "Tính đạo hàm của hàm số f(x)=x^3-3x^2+2x."
started = time.perf_counter()
try:
    result = solve_math(question=question, use_rag=False, use_cache=False,
                        max_tokens=256, mode="solve")
    error = ""
except Exception as exc:  # noqa: BLE001
    result = {}
    error = f"{type(exc).__name__}: {exc}"
elapsed = round(time.perf_counter() - started, 2)

payload = {
    "question": question,
    "elapsed_s": elapsed,
    "error": error,
    "result": result,
}
OUT.write_text(json.dumps(payload, indent=2, ensure_ascii=False, default=str),
               encoding="utf-8")
print(f"elapsed={elapsed}s error={error[:200]}")
print(json.dumps(result, ensure_ascii=False, default=str)[:2000])
