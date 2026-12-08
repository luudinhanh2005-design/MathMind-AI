"""Measure aggregate throughput with parallel slots (short answer prompts)."""
import json
import os
import subprocess
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EXE = ROOT / "tools/gguf/bin/llama/llama-server.exe"
MODEL = ROOT / "models/qwen3-4b-gguf/Qwen3-4B-math-v3-merged-Q4_K_M.gguf"
LOG = ROOT / "data/logs/llama_parallel.log"
OUT = ROOT / "reports/full_system_test/data/llama_parallel.json"
flags = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.DETACHED_PROCESS | subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0

subprocess.run(["taskkill", "/F", "/IM", "llama-server.exe"], capture_output=True)
time.sleep(3)
args = [str(EXE), "-m", str(MODEL), "--host", "127.0.0.1", "--port", "8381",
        "--alias", "local", "-c", "4096", "--parallel", "4", "-ngl", "24",
        "-fa", "on", "-t", "10", "-b", "512", "-ub", "128", "--metrics"]
with LOG.open("a", encoding="utf-8") as log:
    log.write("\n=== parallel4 ngl24 fa on c4096 ===\n")
    log.flush()
    proc = subprocess.Popen(args, stdout=log, stderr=log,
                            stdin=subprocess.DEVNULL, creationflags=flags)


def healthy():
    try:
        with urllib.request.urlopen("http://127.0.0.1:8381/health", timeout=2) as r:
            return r.status == 200
    except Exception:
        return False


for _ in range(90):
    if healthy():
        break
    time.sleep(2)


def ask(q):
    body = {"model": "local", "messages": [
        {"role": "user", "content": q + "\nChi tra loi dap an cuoi trong \\boxed{}."}],
        "max_tokens": 32, "temperature": 0.0,
        "chat_template_kwargs": {"enable_thinking": False}}
    req = urllib.request.Request("http://127.0.0.1:8381/v1/chat/completions",
                                 data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    t = time.perf_counter()
    out = json.loads(urllib.request.urlopen(req, timeout=600).read())
    dt = time.perf_counter() - t
    return {"latency_s": round(dt, 2),
            "completion_tokens": out.get("usage", {}).get("completion_tokens"),
            "prompt_tokens": out.get("usage", {}).get("prompt_tokens")}


questions = [
    "Tinh 2+2.",
    "Giai phuong trinh x^2-5x+6=0.",
    "Tinh dao ham cua f(x)=x^3-3x^2+2x.",
    "Tinh gioi han lim x->2 (x^2-4)/(x-2).",
]
started = time.perf_counter()
with ThreadPoolExecutor(max_workers=4) as pool:
    results = list(pool.map(ask, questions))
elapsed = time.perf_counter() - started
total_tokens = sum(r["completion_tokens"] or 0 for r in results)
payload = {
    "elapsed_s": round(elapsed, 2),
    "results": results,
    "total_completion_tokens": total_tokens,
    "aggregate_tok_per_s": round(total_tokens / elapsed, 2),
}
OUT.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
print(json.dumps(payload, indent=2))
