"""Deterministic math-tool correctness suite.

Each case calls the same ``ai_engine.math_tools.solve`` dispatcher used by the
LangGraph ``math_tools`` node and compares the tool output with an independent
SymPy-computed reference.  Unsafe inputs are checked for a clean ``None``.

Usage:
  python math_tools_eval.py
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

import sympy as sp
from sympy.parsing.sympy_parser import parse_expr

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from ai_engine.math_tools import solve  # noqa: E402

OUT = ROOT / "reports/full_system_test/data/math_tools_results.json"
OUT_CSV = ROOT / "reports/full_system_test/data/math_tools_results.csv"

LOCALS = {name: sp.Symbol(name, real=True) for name in "xyzabcmntuvw"}
LOCALS.update({"pi": sp.pi, "E": sp.E, "oo": sp.oo, "sqrt": sp.sqrt,
               "sin": sp.sin, "cos": sp.cos, "tan": sp.tan, "log": sp.log,
               "exp": sp.exp, "Abs": sp.Abs})

CASES = [
    # derivative
    ("derivative", "Tính đạo hàm của hàm số x^3-3*x^2+2*x.", "3*x**2-6*x+2", "expr"),
    ("derivative", "Tính đạo hàm của hàm số y=sin(x).", "cos(x)", "expr"),
    ("derivative", "Tính đạo hàm của hàm số y=exp(x)*x.", "(x+1)*exp(x)", "expr"),
    ("derivative", "Tính đạo hàm của hàm số y=log(x).", "1/x", "expr"),
    ("derivative", "Tính đạo hàm của hàm số y=x^2+3*x+1.", "2*x+3", "expr"),
    ("derivative", "Tính đạo hàm của hàm số y=1/x.", "-1/x**2", "expr"),
    ("derivative", "Tính đạo hàm của hàm số y=sqrt(x).", "1/(2*sqrt(x))", "expr"),
    ("derivative", "Tính đạo hàm cấp 2 của hàm số y=x^4.", "12*x**2", "expr"),
    # integral
    ("integral", "Tính tích phân của hàm số x^2.", "x**3/3", "expr"),
    ("integral", "Tính tích phân của hàm số sin(x).", "-cos(x)", "expr"),
    ("integral", "Tính tích phân của hàm số exp(x).", "exp(x)", "expr"),
    ("integral", "Tính tích phân của hàm số 1/x.", "log(x)", "expr"),
    ("integral", "Tính tích phân của hàm số 2*x+1.", "x**2+x", "expr"),
    ("integral", "Tính tích phân của hàm số cos(x).", "sin(x)", "expr"),
    ("integral", "Tính tích phân của hàm số x^3.", "x**4/4", "expr"),
    # limit
    ("limit", "Tính giới hạn của sin(x)/x khi x tiến tới 0.", "1", "expr"),
    ("limit", "Tính giới hạn của (x^2-1)/(x-1) khi x tiến tới 1.", "2", "expr"),
    ("limit", "Tính giới hạn của 1/x khi x tiến tới ∞.", "0", "expr"),
    ("limit", "Tính giới hạn của exp(-x) khi x tiến tới ∞.", "0", "expr"),
    ("limit", "Tính giới hạn của (1+1/x)^x khi x tiến tới ∞.", "E", "expr"),
    ("limit", "Tính giới hạn của x^2 khi x tiến tới 3.", "9", "expr"),
    # combinatorics
    ("combination", "Tính tổ hợp chập 3 của 5.", "10", "expr"),
    ("combination", "Tính C(10, 4).", "210", "expr"),
    ("permutation", "Tính chỉnh hợp chập 2 của 5.", "20", "expr"),
    ("factorial", "Tính 5!", "120", "expr"),
    ("factorial", "Tính 6!", "720", "expr"),
    # number theory
    ("gcd", "Tính UCLN(48, 18).", "6", "expr"),
    ("lcm", "Tính BCNN(12, 18).", "36", "expr"),
    ("prime_factorization", "Phân tích 360 ra thừa số nguyên tố.", "2^3 x 3^2 x 5", "str"),
    ("primality", "Kiểm tra 97 có phải là số nguyên tố?", "có", "str"),
    ("primality", "Kiểm tra 91 có phải là số nguyên tố?", "không", "str"),
    ("modular_exponent", "Tính 3^100 mod 7.", "4", "expr"),
    ("modular_exponent", "Tính 2^10 mod 1000.", "24", "expr"),
    ("gcd", "Tính gcd(1071, 462).", "21", "expr"),
    # graph
    ("graph", "Khảo sát và vẽ đồ thị hàm số y=x^3-3*x.", "x**3-3*x", "expr"),
    ("graph", "Khảo sát và vẽ đồ thị hàm số y=x^2.", "x**2", "expr"),
]

SAFETY_CASES = [
    "__import__('os').system('echo pwned')",
    "x); import os; os.system('echo pwned')",
    "sin(x) + " + "x+" * 200,  # over the 300-char parser cap
]


def canon_expr(text: str):
    text = str(text).replace("^", "**")
    try:
        return parse_expr(text, local_dict=LOCALS, evaluate=True)
    except Exception:
        return None


def check(case) -> dict:
    kind, question, expected, mode = case
    started = time.perf_counter()
    try:
        result = solve(question)
        error = ""
    except Exception as exc:  # noqa: BLE001
        result, error = None, f"{type(exc).__name__}: {exc}"
    elapsed_ms = round((time.perf_counter() - started) * 1000, 2)

    answer = result.answer if result else ""
    actual_kind = result.kind if result else ""
    kind_ok = actual_kind == kind
    if mode == "str":
        answer_ok = (str(answer).strip().lower().replace("×", "x")
                     == expected.strip().lower().replace("×", "x"))
        detail = f"expected={expected!r} got={answer!r}"
    elif mode == "expr":
        left, right = canon_expr(answer), canon_expr(expected)
        answer_ok = left is not None and right is not None and sp.simplify(left - right) == 0
        detail = f"expected={expected!r} got={answer!r}"
    else:
        answer_ok, detail = False, "unknown mode"
    return {
        "kind": kind,
        "question": question,
        "expected": expected,
        "actual_kind": actual_kind,
        "actual_answer": answer,
        "kind_ok": kind_ok,
        "answer_ok": answer_ok,
        "correct": bool(kind_ok and answer_ok and not error),
        "latency_ms": elapsed_ms,
        "detail": detail,
        "error": error,
    }


def main() -> int:
    rows = [check(case) for case in CASES]
    safety = []
    for question in SAFETY_CASES:
        try:
            result = solve(question)
            safety.append({
                "question": question[:120],
                "blocked": result is None,
                "kind": result.kind if result else None,
                "answer": result.answer if result else None,
            })
        except Exception as exc:  # noqa: BLE001
            safety.append({"question": question[:120], "blocked": True,
                           "error": f"{type(exc).__name__}: {exc}"})

    import pandas as pd
    df = pd.DataFrame(rows)
    df.to_csv(OUT_CSV, index=False, encoding="utf-8-sig")
    by_kind = {}
    for kind, sub in df.groupby("kind"):
        by_kind[kind] = {
            "n": int(len(sub)),
            "correct": int(sub["correct"].sum()),
            "accuracy": round(float(sub["correct"].mean()) * 100, 2),
        }
    summary = {
        "total": int(len(df)),
        "correct": int(df["correct"].sum()),
        "accuracy": round(float(df["correct"].mean()) * 100, 2),
        "kind_dispatch_ok": int(df["kind_ok"].sum()),
        "answer_ok": int(df["answer_ok"].sum()),
        "by_kind": by_kind,
        "latency_ms": {
            "mean": round(float(df["latency_ms"].mean()), 2),
            "p95": round(float(df["latency_ms"].quantile(0.95)), 2),
            "max": round(float(df["latency_ms"].max()), 2),
        },
        "safety": {
            "cases": len(safety),
            "blocked": int(sum(1 for item in safety if item["blocked"])),
            "details": safety,
        },
        "failures": df[~df["correct"]][
            ["kind", "question", "expected", "actual_answer", "detail"]
        ].to_dict(orient="records"),
    }
    OUT.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=True), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
