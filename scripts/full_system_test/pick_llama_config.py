"""Pick a faster llama-server config for long prompts on this 6GB GPU."""
import json
import os
import subprocess
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EXE = ROOT / "tools/gguf/bin/llama/llama-server.exe"
MODEL = ROOT / "models/qwen3-4b-gguf/Qwen3-4B-math-v3-merged-Q4_K_M.gguf"
LOG = ROOT / "data/logs/llama_pick.log"
OUT = ROOT / "reports/full_system_test/data/llama_pick.json"
flags = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.DETACHED_PROCESS | subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0

LONG = (
    "Bạn là MathMind, trợ lý giải toán tiếng Việt cho học sinh phổ thông. "
    "Hãy trình bày lời giải từng bước, nêu lý do cho mỗi bước, dùng LaTeX, "
    "và đặt đáp án cuối trong \\boxed{...}. "
) * 24 + "\n\nTính đạo hàm của hàm số f(x)=x^3-3x^2+2x."


def healthy():
    try:
        with urllib.request.urlopen("http://127.0.0.1:8381/health", timeout=2) as r:
            return r.status == 200
    except Exception:
        return False


def run_probe():
    body = {
        "model": "local",
        "messages": [{"role": "user", "content": LONG}],
        "max_tokens": 64,
        "temperature": 0.0,
        "chat_template_kwargs": {"enable_thinking": False},
    }
    req = urllib.request.Request(
        "http://127.0.0.1:8381/v1/chat/completions",
        data=json.dumps(body).encode(),
        headers={"Content-Type": "application/json"},
    )
    t = time.perf_counter()
    out = json.loads(urllib.request.urlopen(req, timeout=600).read())
    dt = time.perf_counter() - t
    usage = out.get("usage", {})
    return {
        "latency_s": round(dt, 2),
        "prompt_tokens": usage.get("prompt_tokens"),
        "completion_tokens": usage.get("completion_tokens"),
        "tok_per_s": round((usage.get("completion_tokens") or 0) / dt, 2),
        "content": out["choices"][0]["message"].get("content", "")[:120],
    }


variants = [
    ["-ngl", "99", "-fa", "on"],
    ["-ngl", "36", "-fa", "on"],
    ["-ngl", "24", "-fa", "on"],
    ["-ngl", "99", "-fa", "off"],
    ["-ngl", "24", "-fa", "off"],
]
results = []
for v in variants:
    subprocess.run(["taskkill", "/F", "/IM", "llama-server.exe"], capture_output=True)
    time.sleep(3)
    args = [str(EXE), "-m", str(MODEL), "--host", "127.0.0.1", "--port", "8381",
            "--alias", "local", "-c", "2048", "--parallel", "1", "-t", "10",
            "-b", "512", "-ub", "128", "--metrics", *v]
    with LOG.open("a", encoding="utf-8") as log:
        log.write(f"\n=== {' '.join(v)} ===\n")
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
    entry = {"variant": v, "started": up}
    if up:
        try:
            entry["probe"] = run_probe()
        except Exception as exc:
            entry["probe_error"] = f"{type(exc).__name__}: {exc}"
    results.append(entry)
    OUT.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
    print(entry.get("variant"), "started=", up, "probe=", entry.get("probe", entry.get("probe_error", "")), flush=True)

# Leave the best (or last successful) variant running.
success = [r for r in results if r.get("probe")]
if success:
    best = max(success, key=lambda r: r["probe"]["tok_per_s"])
    subprocess.run(["taskkill", "/F", "/IM", "llama-server.exe"], capture_output=True)
    time.sleep(3)
    args = [str(EXE), "-m", str(MODEL), "--host", "127.0.0.1", "--port", "8381",
            "--alias", "local", "-c", "2048", "--parallel", "1", "-t", "10",
            "-b", "512", "-ub", "128", "--metrics", *best["variant"]]
    with LOG.open("a", encoding="utf-8") as log:
        subprocess.Popen(args, stdout=log, stderr=log,
                         stdin=subprocess.DEVNULL, creationflags=flags)
    for _ in range(90):
        if healthy():
            break
        time.sleep(2)
    print("LEFT RUNNING:", best["variant"], flush=True)
