"""Performance, throughput, resource and stability measurements.

Parts:
  1. llama-server generation throughput from /metrics counters (true predicted
     tokens/s, excluding prompt processing).
  2. API microbenchmarks through the real FastAPI app on an isolated DB.
  3. Stable mixed-load run with error counting and RSS/VRAM sampling.
  4. Optional end-to-end /api/math/solve timings (math-tool and LLM paths).

Usage:
  python perf_test.py
  python perf_test.py --with-solve
"""
from __future__ import annotations

import argparse
import json
import os
import statistics
import sys
import threading
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"
for path in (str(ROOT), str(BACKEND)):
    if path not in sys.path:
        sys.path.insert(0, path)

os.environ.setdefault("ENVIRONMENT", "test")
os.environ.setdefault("AI_MODE", "local_only")

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402

from app.core import security  # noqa: E402
from app.db import database as app_db  # noqa: E402
from app.db.database import Base  # noqa: E402
from app.main import app  # noqa: E402

DATA = ROOT / "reports/full_system_test/data"
OUT = DATA / "performance_results.json"
DB_PATH = DATA / "perf_api.db"
SERVER = "http://127.0.0.1:8381"


def fresh_client():
    if DB_PATH.exists():
        try:
            DB_PATH.unlink()
        except OSError:
            pass
    engine = create_engine(f"sqlite:///{DB_PATH.as_posix()}",
                           connect_args={"check_same_thread": False})
    Session = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    Base.metadata.create_all(bind=engine)

    def override():
        db = Session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[app_db.get_db] = override
    app.dependency_overrides[security.get_db] = override
    return TestClient(app)


def pct(values, q):
    if not values:
        return 0.0
    ordered = sorted(values)
    index = min(len(ordered) - 1, max(0, int(round(q * (len(ordered) - 1)))))
    return round(ordered[index], 2)


def summarize_latencies(values):
    return {
        "n": len(values),
        "mean_ms": round(statistics.mean(values), 2) if values else 0.0,
        "median_ms": round(statistics.median(values), 2) if values else 0.0,
        "p95_ms": pct(values, 0.95),
        "max_ms": round(max(values), 2) if values else 0.0,
    }


def metrics():
    try:
        with urllib.request.urlopen(f"{SERVER}/metrics", timeout=5) as response:
            text = response.read().decode("utf-8", "replace")
    except Exception:
        return {}
    values = {}
    for line in text.splitlines():
        if line.startswith("llamacpp:") and " " in line:
            name, value = line.rsplit(" ", 1)
            try:
                values[name.split(":", 1)[1]] = float(value)
            except ValueError:
                continue
    return values


def generate(prompt: str, max_tokens: int) -> dict:
    body = json.dumps({
        "model": "local",
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": max_tokens,
        "temperature": 0.0,
        "chat_template_kwargs": {"enable_thinking": False},
    }).encode("utf-8")
    req = urllib.request.Request(f"{SERVER}/v1/chat/completions", data=body,
                                 headers={"Content-Type": "application/json"})
    started = time.perf_counter()
    with urllib.request.urlopen(req, timeout=600) as response:
        payload = json.loads(response.read().decode("utf-8"))
    elapsed = time.perf_counter() - started
    usage = payload.get("usage") or {}
    return {"elapsed_s": round(elapsed, 2),
            "completion_tokens": usage.get("completion_tokens", 0),
            "prompt_tokens": usage.get("prompt_tokens", 0),
            "content": payload["choices"][0]["message"].get("content", "")}


def throughput() -> dict:
    before = metrics()
    runs = []
    for _ in range(3):
        runs.append(generate("Viết một đoạn văn ngắn giải thích định lý Pythagoras.", 96))
    after = metrics()

    def delta(key):
        return round(after.get(key, 0) - before.get(key, 0), 3)

    predicted = delta("tokens_predicted_total")
    predicted_s = delta("tokens_predicted_seconds_total")
    prompt = delta("prompt_tokens_total")
    prompt_s = delta("prompt_seconds_total")
    return {
        "runs": runs,
        "metrics_available": bool(before),
        "predicted_tokens": predicted,
        "predicted_seconds": predicted_s,
        "predicted_tokens_per_s": round(predicted / predicted_s, 2) if predicted_s else 0.0,
        "prompt_tokens": prompt,
        "prompt_seconds": prompt_s,
        "prompt_tokens_per_s": round(prompt / prompt_s, 2) if prompt_s else 0.0,
        "wall_s": round(sum(r["elapsed_s"] for r in runs), 2),
        "wall_tokens_per_s": round(
            sum(r["completion_tokens"] for r in runs)
            / max(0.001, sum(r["elapsed_s"] for r in runs)), 2),
    }


def resources() -> dict:
    import psutil

    result = {"processes": [], "system": {}}
    for proc in psutil.process_iter(["pid", "name", "memory_info"]):
        try:
            if proc.info["name"] and "llama-server" in proc.info["name"].lower():
                result["processes"].append({
                    "pid": proc.info["pid"],
                    "rss_mb": round(proc.info["memory_info"].rss / 1024 ** 2, 1),
                })
        except Exception:
            continue
    memory = psutil.virtual_memory()
    result["system"] = {
        "ram_total_mb": round(memory.total / 1024 ** 2, 1),
        "ram_used_mb": round(memory.used / 1024 ** 2, 1),
        "ram_percent": memory.percent,
    }
    try:
        import subprocess
        out = subprocess.run(
            ["nvidia-smi", "--query-gpu=name,memory.total,memory.used,memory.free,utilization.gpu",
             "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=10).stdout.strip()
        result["gpu"] = out.splitlines()[0] if out else ""
    except Exception as exc:  # noqa: BLE001
        result["gpu"] = f"unavailable: {type(exc).__name__}"
    return result


def api_bench(client: TestClient, name, method, path, json_body=None, n=100,
              workers=8) -> dict:
    latencies = []
    statuses = {}

    def one():
        started = time.perf_counter()
        if method == "GET":
            response = client.get(path)
        else:
            response = client.post(path, json=json_body or {})
        elapsed = (time.perf_counter() - started) * 1000
        return response.status_code, elapsed

    started = time.perf_counter()
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(one) for _ in range(n)]
        for future in futures:
            status, elapsed = future.result()
            latencies.append(elapsed)
            statuses[status] = statuses.get(status, 0) + 1
    total = time.perf_counter() - started
    return {
        "name": name,
        "method": method,
        "path": path,
        "requests": n,
        "workers": workers,
        **summarize_latencies(latencies),
        "throughput_rps": round(n / total, 2),
        "statuses": {str(k): v for k, v in statuses.items()},
        "errors": sum(v for k, v in statuses.items() if k >= 500),
    }


def stability(client: TestClient, requests: int = 300, workers: int = 8) -> dict:
    paths = ["/health", "/api/math/config"]
    latencies = []
    statuses = {}

    def one(index):
        path = paths[index % len(paths)]
        started = time.perf_counter()
        response = client.get(path)
        return response.status_code, (time.perf_counter() - started) * 1000

    started = time.perf_counter()
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = [pool.submit(one, i) for i in range(requests)]
        for future in futures:
            status, elapsed = future.result()
            latencies.append(elapsed)
            statuses[status] = statuses.get(status, 0) + 1
    total = time.perf_counter() - started
    return {
        "requests": requests,
        "workers": workers,
        "duration_s": round(total, 2),
        "statuses": {str(k): v for k, v in statuses.items()},
        "failures": sum(v for k, v in statuses.items() if k != 200),
        **summarize_latencies(latencies),
    }


def solve_endpoints() -> dict:
    cases = [
        {"name": "math_tool_factorial", "question": "Tính 5!", "max_tokens": 64},
        {"name": "math_tool_gcd", "question": "Tính UCLN(48, 18).", "max_tokens": 64},
        {"name": "math_tool_combination", "question": "Tính C(10, 4).", "max_tokens": 64},
        {"name": "llm_simple", "question": "Tính 7*8.", "max_tokens": 64},
    ]
    rows = []

    def one(case):
        started = time.perf_counter()
        try:
            response = client.post("/api/math/solve", json={
                "question": case["question"],
                "use_rag": False,
                "use_cache": False,
                "max_tokens": case["max_tokens"],
            })
            status = response.status_code
            body = response.json() if status == 200 else {}
        except Exception as exc:  # noqa: BLE001
            status, body = 0, {"error": f"{type(exc).__name__}: {exc}"}
        return {
            "name": case["name"],
            "question": case["question"],
            "status": status,
            "latency_s": round(time.perf_counter() - started, 2),
            "provider": body.get("provider"),
            "final_answer": body.get("final_answer"),
            "completion_tokens": (body.get("usage") or {}).get("completion_tokens"),
        }

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(one, case) for case in cases]
        for future in futures:
            rows.append(future.result())
    return {"cases": rows}


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--with-solve", action="store_true")
    args = parser.parse_args()

    global client
    client = fresh_client()
    before = resources()

    results = {
        "environment": {
            "platform": sys.platform,
            "python": sys.version.split()[0],
        },
        "resources_before": before,
        "api": [
            api_bench(client, "health", "GET", "/health", n=200),
            api_bench(client, "math_config", "GET", "/api/math/config", n=100),
            api_bench(client, "math_verify", "POST", "/api/math/verify",
                      {"question": "Tính 2+2.", "final_answer": "4"}, n=50),
        ],
    }
    print("throughput: sampling llama-server metrics ...", flush=True)
    results["llm_throughput"] = throughput()
    results["stability"] = stability(client)
    results["resources_after"] = resources()
    if args.with_solve:
        results["solve_endpoints"] = solve_endpoints()

    OUT.write_text(json.dumps(results, indent=2, ensure_ascii=False, default=str),
                   encoding="utf-8")
    print(json.dumps({k: v for k, v in results.items()
                      if k not in {"llm_throughput"}}, indent=2,
                     ensure_ascii=False, default=str)[:6000], flush=True)
    print(json.dumps(results["llm_throughput"], indent=2)[:2000], flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
