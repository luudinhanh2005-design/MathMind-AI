import json, subprocess, time, urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
EXE = ROOT / "tools/gguf/bin/llama/llama-server.exe"
MODEL = ROOT / "models/qwen3-4b-gguf/Qwen3-4B-math-v3-merged-Q4_K_M.gguf"
LOG = ROOT / "data/logs/llama_speed.log"
OUT = ROOT / "reports/full_system_test/data/llama_speed.json"
subprocess.run(["taskkill", "/F", "/IM", "llama-server.exe"], capture_output=True)
time.sleep(3)
args = [str(EXE), "-m", str(MODEL), "--host", "127.0.0.1", "--port", "8381",
        "--alias", "local", "-c", "2048", "--parallel", "1", "-ngl", "36",
        "-t", "12", "-b", "512", "-ub", "128", "--metrics"]
flags = subprocess.CREATE_NEW_PROCESS_GROUP | subprocess.DETACHED_PROCESS | subprocess.CREATE_NO_WINDOW
with LOG.open("a", encoding="utf-8") as log:
    proc = subprocess.Popen(args, stdout=log, stderr=log, stdin=subprocess.DEVNULL, creationflags=flags)
for _ in range(90):
    try:
        urllib.request.urlopen("http://127.0.0.1:8381/health", timeout=2)
        break
    except Exception:
        time.sleep(2)

def run(prompt, n):
    body_in = {"model": "local", "messages": [{"role": "user", "content": prompt}],
               "max_tokens": n, "temperature": 0.0,
               "chat_template_kwargs": {"enable_thinking": False}}
    req = urllib.request.Request("http://127.0.0.1:8381/v1/chat/completions",
                                 data=json.dumps(body_in).encode(),
                                 headers={"Content-Type": "application/json"})
    t = time.perf_counter()
    body = json.loads(urllib.request.urlopen(req, timeout=600).read())
    dt = time.perf_counter() - t
    usage = body.get("usage", {})
    return {"prompt": prompt[:40], "max_tokens": n, "latency_s": round(dt, 2),
            "completion_tokens": usage.get("completion_tokens"),
            "tok_per_s": round(usage.get("completion_tokens", 0) / dt, 2),
            "content": body["choices"][0]["message"].get("content", "")[:200]}

results = [run("Tinh dao ham cua f(x)=x^3-3x^2+2x.", 128),
           run("Giai phuong trinh x^2-5x+6=0.", 128)]
OUT.write_text(json.dumps({"pid": proc.pid, "results": results}, indent=2, ensure_ascii=False), encoding="utf-8")
print(json.dumps(results, ensure_ascii=False, indent=2))
