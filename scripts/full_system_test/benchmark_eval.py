"""Run the 500-question held-out benchmark against the local Qwen3-4B.

Direct-answer mode: the prompt asks for the final answer only, which keeps
generation short enough for the 6 GB / shared GTX 1660 Ti.  A separate
full-pipeline reasoning subset is run for step/RAG/verifier checks.

Usage:
  python benchmark_eval.py --limit 8
  python benchmark_eval.py --workers 4
"""
import argparse
import csv
import json
import re
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from math_utils import extract_boxed  # noqa: E402

BENCH = ROOT / "reports/full_system_test/data/benchmark_500.csv"
OUT = ROOT / "reports/full_system_test/MATH_BENCHMARK_RESULTS.csv"
SERVER = "http://127.0.0.1:8381/v1/chat/completions"


def canonical(text: str) -> str:
    s = str(text or "").strip()
    s = s.replace("\\boxed", "")
    s = re.sub(r"\\text\s*\{[^{}]*\}", "", s)
    s = re.sub(r"\\mathrm\s*\{([^{}]*)\}", r"\1", s)
    s = re.sub(r"\\left|\\right", "", s)
    s = s.replace("\\dfrac", "\\frac").replace("\\tfrac", "\\frac")
    for _ in range(4):
        s = re.sub(r"\\frac\s*\{([^{}]*)\}\s*\{([^{}]*)\}", r"((\1)/(\2))", s)
    for _ in range(4):
        s = re.sub(r"\\sqrt\s*\{([^{}]*)\}", r"sqrt(\1)", s)
    s = re.sub(r"\\sqrt\s*([0-9a-zA-Z])", r"sqrt(\1)", s)
    s = s.replace("\\pi", "pi").replace("\\infty", "oo")
    for name in ["sin", "cos", "tan", "cot", "sec", "csc", "log", "ln", "exp",
                 "arcsin", "arccos", "arctan"]:
        target = {"ln": "log", "arcsin": "asin", "arccos": "acos",
                  "arctan": "atan"}.get(name, name)
        s = re.sub(r"\\" + name + r"\b", target, s)
    s = s.replace("\\", "")
    s = s.replace("$", "").replace("{", "").replace("}", "")
    s = s.replace("\\,", "").replace("\\;", "").replace("\\!", "")
    s = re.sub(r"\s+", "", s).lower()
    s = s.rstrip(".")
    # e^... -> exp(...)
    def exp_repl(m):
        inner = m.group(1)
        return f"exp({inner})"
    s = re.sub(r"e\^\{([^{}]+)\}", exp_repl, s)
    s = re.sub(r"e\^([a-zA-Z0-9]+)", exp_repl, s)
    # implicit multiplication: 2x -> 2*x, 3(x) -> 3*(x), )( -> )*(
    s = re.sub(r"(?<=\d)(?=[a-zA-Z(])", "*", s)
    s = re.sub(r"(?<=[a-zA-Z)])(?=\()", "*", s)
    s = re.sub(r"\)\(", ")*(", s)
    s = re.sub(r"\*+", "*", s)
    s = s.replace("+c", "")
    return s


def sympy_equal(a: str, b: str) -> bool:
    try:
        import sympy
        from math_utils import _to_sympy
        left = _to_sympy(canonical(a).replace("**", "^"))
        right = _to_sympy(canonical(b).replace("**", "^"))
        if left is None or right is None:
            return False
        return bool(sympy.simplify(left - right) == 0)
    except Exception:
        return False


def numeric_equal(a: str, b: str, tol: float = 1e-6) -> bool:
    try:
        import sympy
        from math_utils import _to_sympy
        left = float(_to_sympy(canonical(a).replace("**", "^")).evalf())
        right = float(_to_sympy(canonical(b).replace("**", "^")).evalf())
        return abs(left - right) <= tol * max(1.0, abs(left), abs(right))
    except Exception:
        return False


def equivalent(pred: str, ref: str) -> tuple[bool, str]:
    cp, cr = canonical(pred), canonical(ref)
    if not cp or not cr:
        return False, "empty"
    if cp == cr:
        return True, "exact"
    if sympy_equal(pred, ref):
        return True, "sympy"
    if numeric_equal(pred, ref):
        return True, "numeric"
    # comma-separated answer sets, order-insensitive
    def parts(s):
        return sorted(x for x in re.split(r",(?![^(]*\))", s) if x)
    if parts(cp) == parts(cr):
        return True, "set"
    return False, "mismatch"


def ask(question: str, timeout: int = 600) -> dict:
    prompt = (
        "Giải bài toán sau. Chỉ trả lời đáp án cuối cùng trong \\boxed{...}, "
        "không giải thích.\n\nĐề: " + question
    )
    body = {
        "model": "local",
        "messages": [{"role": "user", "content": prompt}],
        "max_tokens": 40,
        "temperature": 0.0,
        "chat_template_kwargs": {"enable_thinking": False},
    }
    req = urllib.request.Request(
        SERVER, data=json.dumps(body).encode("utf-8"),
        headers={"Content-Type": "application/json; charset=utf-8"})
    started = time.perf_counter()
    with urllib.request.urlopen(req, timeout=timeout) as response:
        payload = json.loads(response.read().decode("utf-8"))
    elapsed = time.perf_counter() - started
    content = payload["choices"][0]["message"].get("content", "")
    usage = payload.get("usage") or {}
    pred = extract_boxed(content)
    if not pred:
        lines = [x.strip() for x in content.splitlines() if x.strip()]
        pred = lines[-1] if lines else ""
        pred = re.sub(r"^(đáp án|dap an|kết quả|ket qua)\s*[:：]\s*", "", pred, flags=re.I)
    return {
        "raw": content,
        "predicted": pred,
        "latency_s": round(elapsed, 2),
        "prompt_tokens": usage.get("prompt_tokens", 0),
        "completion_tokens": usage.get("completion_tokens", 0),
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--workers", type=int, default=4)
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()

    import pandas as pd
    df = pd.read_csv(BENCH)
    try:
        raw = pd.read_csv(ROOT / "data/processed/math_all_test.csv",
                          usecols=["problem", "has_diagram"])
        raw = raw.drop_duplicates("problem")
        df = df.merge(raw, on="problem", how="left", suffixes=("", "_src"))
        df["has_diagram"] = df["has_diagram"].fillna(False)
    except Exception:
        df["has_diagram"] = False

    done = set()
    if args.resume and OUT.exists():
        try:
            old = pd.read_csv(OUT)
            done = set(old["bench_id"].astype(str))
        except Exception:
            done = set()
    todo = df[~df["bench_id"].astype(str).isin(done)].copy()
    if args.limit:
        todo = todo.head(args.limit)

    fields = ["bench_id", "group", "subject", "difficulty", "has_diagram",
              "question", "reference_answer", "predicted_answer", "correct",
              "match_method", "raw_output", "latency_s", "prompt_tokens",
              "completion_tokens", "source", "notes"]
    write_header = not OUT.exists() or not args.resume or not done
    fh = OUT.open("a", encoding="utf-8", newline="")
    writer = csv.DictWriter(fh, fieldnames=fields)
    if write_header:
        writer.writeheader()

    def work(row):
        try:
            got = ask(row["problem_vi"])
            ok, method = equivalent(got["predicted"], row["reference_answer"])
            return row, got, ok, method, ""
        except Exception as exc:  # noqa: BLE001
            return row, {}, False, "error", f"{type(exc).__name__}: {exc}"

    with ThreadPoolExecutor(max_workers=max(1, args.workers)) as pool:
        futures = [pool.submit(work, row) for _, row in todo.iterrows()]
        for n, fut in enumerate(as_completed(futures), 1):
            row, got, ok, method, error = fut.result()
            writer.writerow({
                "bench_id": row["bench_id"],
                "group": row["group"],
                "subject": row["subject"],
                "difficulty": row["difficulty"],
                "has_diagram": bool(row.get("has_diagram", False)),
                "question": row["problem_vi"],
                "reference_answer": row["reference_answer"],
                "predicted_answer": got.get("predicted", ""),
                "correct": bool(ok),
                "match_method": method,
                "raw_output": got.get("raw", "")[:500],
                "latency_s": got.get("latency_s", 0),
                "prompt_tokens": got.get("prompt_tokens", 0),
                "completion_tokens": got.get("completion_tokens", 0),
                "source": row.get("source", ""),
                "notes": error,
            })
            fh.flush()
            print(f"{n}/{len(todo)} {row['bench_id']} {'OK' if ok else 'NO'} {method}", flush=True)
    fh.close()


if __name__ == "__main__":
    main()
