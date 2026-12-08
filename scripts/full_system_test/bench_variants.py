"""Find the best llama-server offload config on this 6GB GPU."""
import json
import os
import re
import subprocess
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EXE = ROOT / "tools/gguf/bin/llama/llama-server.exe"
MODEL = ROOT / "models/qwen3-4b-gguf/Qwen3-4B-math-v3-merged-Q4_K_M.gguf"
LOG = ROOT / "data/logs/llama_variants.log"
OUT = ROOT / "reports/full_system_test/data/llama_variants.json"
flags = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.DETACHED_PROCESS | subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0


def healthy() -> bool:
    try:
        with urllib.request.urlopen("http://127.0.0.1:8381/health", timeout=2) as r:
            return r.status == 200
    except Exception:
        return False


def probe() -> dict:
    body_in = {
        "model": "local",
        "messages": [{"role": "user", "content": "Tinh 2+2, chi tra loi so."}],
        "max_tokens": 16,
        "temperature": 0.0,
        "chat_template_kwargs": {"enable_thinking": False},
    }
    req = urllib.request.Request(
        "http://127.0.0.1:8381/v1/chat/completions",
        data=json.dumps(body_in).encode(),
        headers={"Content-Type": "application/json"},
    )
    t = time.perf_counter()
    body = json.loads(urllib.request.urlopen(req, timeout=300).read())
    return {"latency_s": round(time.perf_counter() - t, 2),
            "content": body["choices"][0]["message"].get("content", ""),
            "usage": body.get("usage", {})}


def offload_line() -> str:
    if not LOG.exists():
        return ""
    text = LOG.read_text(encoding="utf-8", errors="replace")
    matches = re.findall(r"offloaded ([^\n]+)", text)
    return matches[-1] if matches else ""


subprocess.run(["taskkill", "/F", "/IM", "llama-server.exe"], capture_output=True)
time.sleep(3)
results = []
for ngl in [0, 16, 24, 28, 32]:
    args = [str(EXE), "-m", str(MODEL), "--host", "127.0.0.1", "--port", "8381",
            "--alias", "local", "-c", "2048", "--parallel", "1", "-ngl", str(ngl),
            "-t", "12", "-b", "512", "-ub", "128", "--metrics"]
    with LOG.open("a", encoding="utf-8") as log:
        log.write(f"\n=== ngl={ngl} ===\n")
        log.flush()
        proc = subprocess.Popen(args, stdout=log, stderr=log,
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
    entry = {"ngl": ngl, "started": up}
    if up:
        try:
            entry["probe"] = probe()
            entry["offload"] = offload_line()
        except Exception as exc:
            entry["probe_error"] = f"{type(exc).__name__}: {exc}"
    results.append(entry)
    subprocess.run(["taskkill", "/F", "/PID", str(proc.pid)], capture_output=True)
    time.sleep(3)
    OUT.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"ngl={ngl} up={up} probe={entry.get('probe', entry.get('probe_error', ''))}", flush=True)
print("done")
