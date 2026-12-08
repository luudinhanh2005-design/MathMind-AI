"""Start llama-server with the benchmark-proven config and wait for health.

Writes a small JSON summary to reports/full_system_test/data/llama_start.json.
Safe to re-run: kills only an existing llama-server.exe first.
"""
from __future__ import annotations

import json
import os
import subprocess
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EXE = ROOT / "tools/gguf/bin/llama/llama-server.exe"
MODEL = ROOT / "models/qwen3-4b-gguf/Qwen3-4B-math-v3-merged-Q4_K_M.gguf"
LOG = ROOT / "data/logs/llama_final.log"
OUT = ROOT / "reports/full_system_test/data/llama_start.json"

ARGS = [
    str(EXE), "-m", str(MODEL),
    "--host", "127.0.0.1", "--port", "8381", "--alias", "local",
    "-c", "4096", "--parallel", "1", "-ngl", "24", "-fa", "on",
    "-t", "10", "-b", "512", "-ub", "128", "--metrics",
]


def healthy() -> bool:
    try:
        with urllib.request.urlopen("http://127.0.0.1:8381/health", timeout=2) as r:
            return r.status == 200
    except Exception:
        return False


def main() -> int:
    subprocess.run(["taskkill", "/F", "/IM", "llama-server.exe"], capture_output=True)
    time.sleep(2)
    LOG.parent.mkdir(parents=True, exist_ok=True)
    flags = 0
    if os.name == "nt":
        flags = (subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.DETACHED_PROCESS
                 | subprocess.CREATE_NO_WINDOW)
    log = LOG.open("w", encoding="utf-8")
    proc = subprocess.Popen(ARGS, stdout=log, stderr=log, stdin=subprocess.DEVNULL,
                            creationflags=flags)
    deadline = time.time() + 150
    up = False
    waited = 0
    while time.time() < deadline:
        if proc.poll() is not None:
            break
        if healthy():
            up = True
            break
        time.sleep(2)
        waited += 2
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({
        "pid": proc.pid,
        "healthy": up,
        "waited_s": waited,
        "returncode": proc.poll(),
        "args": ARGS[1:],
        "model": str(MODEL),
    }, indent=2), encoding="utf-8")
    print(f"healthy={up} waited={waited}s pid={proc.pid} rc={proc.poll()}")
    return 0 if up else 1


if __name__ == "__main__":
    raise SystemExit(main())
