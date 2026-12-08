"""Restart llama-server with a benchmark-friendly config and measure speed."""
import json
import os
import subprocess
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EXE = ROOT / "tools/gguf/bin/llama/llama-server.exe"
MODEL = ROOT / "models/qwen3-4b-gguf/Qwen3-4B-math-v3-merged-Q4_K_M.gguf"
LOG = ROOT / "data/logs/llama_bench.log"
OUT = ROOT / "reports/full_system_test/data/llama_runtime.json"

subprocess.run(["taskkill", "/F", "/IM", "llama-server.exe"], capture_output=True)
time.sleep(3)

BASE = [str(EXE), "-m", str(MODEL), "--host", "127.0.0.1", "--port", "8381",
        "--alias", "local", "--metrics", "-t", "10"]
VARIANTS = [
    ["-c", "4096", "--parallel", "1", "-ngl", "99", "-ctk", "q8_0", "-ctv", "q8_0", "-fa"],
    ["-c", "4096", "--parallel", "1", "-ngl", "99"],
    ["-c", "4096", "--parallel", "1", "-ngl", "24"],
    ["-c", "4096", "--parallel", "1", "-ngl", "0"],
]

flags = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.DETACHED_PROCESS | subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0


def healthy() -> bool:
    try:
        with urllib.request.urlopen("http://127.0.0.1:8381/health", timeout=2) as r:
            return r.status == 200
    except Exception:
        return False


def probe() -> dict:
    payload = {
        "model": "local",
        "messages": [{"role": "user", "content": "Tinh 2+2, chi tra loi so."}],
        "max_tokens": 16,
        "temperature": 0.0,
        "chat_template_kwargs": {"enable_thinking": False},
    }
    req = urllib.request.Request(
        "http://127.0.0.1:8381/v1/chat/completions",
        data=json.dumps(payload).encode(),
        headers={"Content-Type": "application/json"},
    )
    t = time.perf_counter()
    body = json.loads(urllib.request.urlopen(req, timeout=180).read())
    return {
        "latency_s": round(time.perf_counter() - t, 2),
        "content": body["choices"][0]["message"].get("content", ""),
        "usage": body.get("usage", {}),
    }


results = []
chosen = None
for variant in VARIANTS:
    with LOG.open("a", encoding="utf-8") as log:
        log.write(f"\n=== variant {variant} ===\n")
        log.flush()
        proc = subprocess.Popen(BASE + variant, stdout=log, stderr=log,
                                stdin=subprocess.DEVNULL, creationflags=flags)
    deadline = time.time() + 150
    up = False
    while time.time() < deadline:
        if proc.poll() is not None:
            break
        if healthy():
            up = True
            break
        time.sleep(2)
    entry = {"variant": variant, "started": up, "returncode": proc.poll()}
    if up:
        try:
            entry["probe"] = probe()
            chosen = variant
        except Exception as exc:
            entry["probe_error"] = f"{type(exc).__name__}: {exc}"
        results.append(entry)
        if "probe" in entry:
            break
    else:
        results.append(entry)
    subprocess.run(["taskkill", "/F", "/PID", str(proc.pid)], capture_output=True)
    time.sleep(3)

OUT.write_text(json.dumps({"chosen": chosen, "results": results}, indent=2,
                          ensure_ascii=False), encoding="utf-8")
print("chosen:", chosen)
for item in results:
    print(item.get("variant"), "started=", item.get("started"),
          "probe=", item.get("probe", item.get("probe_error", "")))
