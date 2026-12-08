"""Test a forced-answer prompt that starts the assistant inside \\boxed{."""
import json
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "reports/full_system_test/data/prefix_test.json"
qs = [
    "Số nguyên x thỏa mãn 2^x=8 là bao nhiêu?",
    "Trung điểm của đoạn thẳng nối (2,3) và (6,13) có tung độ bằng bao nhiêu?",
    "Mỗi ounce nước vitamin chứa 125/8 calo. Một chai 12 ounce chứa bao nhiêu calo?",
    "Giá trị của 120% của 30 trừ 130% của 20 là bao nhiêu?",
]


def ask(q):
    prompt = ("Giải bài toán sau và chỉ ghi đáp án cuối cùng.\n\n"
              f"Đề: {q}\n\nĐáp án: \\boxed{{")
    body = {"model": "local", "messages": [{"role": "user", "content": prompt}],
            "max_tokens": 24, "temperature": 0.0,
            "chat_template_kwargs": {"enable_thinking": False}}
    req = urllib.request.Request("http://127.0.0.1:8381/v1/chat/completions",
                                 data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    t = time.perf_counter()
    out = json.loads(urllib.request.urlopen(req, timeout=300).read())
    return {"q": q, "latency_s": round(time.perf_counter() - t, 2),
            "content": out["choices"][0]["message"].get("content", ""),
            "usage": out.get("usage")}


with ThreadPoolExecutor(max_workers=4) as pool:
    results = list(pool.map(ask, qs))
OUT.write_text(json.dumps(results, indent=2, ensure_ascii=False), encoding="utf-8")
print("written")
