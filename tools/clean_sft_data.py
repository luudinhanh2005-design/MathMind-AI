# -*- coding: utf-8 -*-
"""Clean va chuan bi SFT dataset cho Qwen3-4B LoRA (Google Colab) - P1.

Pipeline:
1. Doc MATH train/test (Vietnamese-MATH) + 3 bo eval -> key loai noi tap train.
2. Clean bai MATH: lo CJK, lo mat \\boxed, chua mang $ le, lo qua dai (token>2048).
3. Gom: MATH train (clean) + MATH test tinh (sau khi tach bo giu) + GSM8K train(4k).
4. Tach: val (500) / train / bench (1498) / bench_gsm8k (300).

Output: data/processed/sft/{train,val,bench,bench_gsm8k}.jsonl + stats.json + dropped.csv
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import unicodedata
from pathlib import Path

import pandas as pd

from config import MATH_TEST_CSV, MATH_TRAIN_CSV, PROCESSED_DIR, ensure_dirs, setup_utf8
from math_utils import extract_boxed
from prompts import SYSTEM_PROMPT
from transformers import AutoTokenizer

SFT_DIR = PROCESSED_DIR / "sft"
CJK_RE = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff]")
MATH_BEGIN_RE = re.compile(r"\\begin\{([^{}]*)\}")
MATH_END_RE = re.compile(r"\\end\{([^{}]*)\}")
BOXED_RE = re.compile(r"\\boxed\s*\{[^{}]*\}")
MATH_DISPLAY_RE = re.compile(r"\\\[|\\\]|\\\$|\\\$")
BENCH_SIZE = 1498
GSM8K_TRAIN_SIZE = 4000
GSM8K_BENCH_SIZE = 300
VAL_SIZE = 500
MAX_SFT_TOKENS = 2048
EVAL_CSVS = ("rag_eval_100.csv", "rag_eval_hard.csv", "rag_eval_geometry.csv")

_TOK = None


def tokenizer():
    global _TOK
    if _TOK is None:
        _TOK = AutoTokenizer.from_pretrained("models/qwen3-4b")
    return _TOK


def tok_len(text) -> int:
    s = str(text or "")
    try:
        return len(tokenizer()(s, add_special_tokens=False).input_ids)
    except Exception:
        return int(len(s) / 2.2)


def normalize_key(text) -> str:
    s = unicodedata.normalize("NFC", str(text or ""))
    s = s.replace("$", " ")
    s = re.sub(r"\\\(|\\\)|\\\[|\\\]", " ", s)
    s = re.sub(r"\s+", " ", s)
    return s.strip().lower()


def has_cjk(text) -> bool:
    return bool(CJK_RE.search(str(text or "")))


def math_balanced(text) -> bool:
    t = str(text or "")
    display_ok = len(re.findall(r"\\\[", t)) == len(re.findall(r"\\\]", t))
    delim_ok = len(re.findall(r"\$", t)) % 2 == 0
    begins = MATH_BEGIN_RE.findall(t)
    ends = MATH_END_RE.findall(t)
    return display_ok and delim_ok and len(begins) == len(ends)


def fix_environments(text: str) -> str:
    t = str(text or "").rstrip()
    begins = MATH_BEGIN_RE.findall(t)
    ends = MATH_END_RE.findall(t)
    missing = sorted({b for b in begins if b not in ends})
    for name in missing:
        t = t.rstrip() + f"\n\n\\end{{{name}}}"
    return t.strip()


def clean_solution(solution, answer: str = "") -> str | None:
    """Xoa \\boxed{...} (giu noiung noi dung) -> text + \\boxed{final} cuoi."""
    t = str(solution or "")
    t = BOXED_RE.sub(lambda m: m.group(0)[len("\\boxed{"):-1], t)
    t = re.sub(r"\\boxed\s+([^{])", r"\\boxed{\1", t)
    final = str(answer or "").strip()
    final = final.split("\n")[0].strip()
    if not final:
        final = str(extract_boxed(str(solution or "")) or "").strip()
    if not final:
        return None
    t = t.rstrip() + f"\n\n\\boxed{{{final}}}"
    t = fix_environments(t)
    return t.strip()


def make_row(*args, **kwargs) -> dict:
    return build_sft_row(*args, **kwargs)


def build_sft_row(source, level, dtype, subject, problem, solution, answer) -> dict:
    return {
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": str(problem or "").strip()},
            {"role": "assistant", "content": str(solution or "").strip()},
        ],
        "source": str(source or ""),
        "level": str(level or ""),
        "type": str(dtype or ""),
        "subject": str(subject or ""),
        "answer": str(answer or ""),
    }


def load_eval_keys() -> set:
    from pathlib import Path as _P

    keys: set = set()
    for name in EVAL_CSVS:
        df = pd.read_csv(_P("data/evaluation") / name, encoding="utf-8")
        keys.update(df["problem_vi"].astype(str).map(normalize_key))
    return keys


def clean_math() -> tuple:
    train_df = pd.read_csv(MATH_TRAIN_CSV, encoding="utf-8")
    test_df = pd.read_csv(MATH_TEST_CSV, encoding="utf-8")
    eval_keys = load_eval_keys()

    stats = {
        "math_train_total": int(len(train_df)),
        "math_test_total": int(len(test_df)),
        "eval_contamination_seen": 0,
        "train_kept": 0,
        "test_candidates": 0,
    }
    dropped: list = []

    def drop(key, reason, source, ident) -> None:
        dropped.append({"key": key, "reason": reason, "source": source, "ident": str(ident)})

    train_rows: list = []
    train_keys: set = set()
    for idx, row in train_df.iterrows():
        key = normalize_key(row.get("problem_clean") or row.get("problem_vi") or "")
        problem = str(row.get("problem_vi") or "").strip()
        solution_raw = str(row.get("solution_vi") or "").strip()
        answer = str(row.get("reference_answer") or "").strip()
        if key in eval_keys:
            stats["eval_contamination_seen"] += 1
            drop(key, "eval_contamination", "math_train", idx)
            continue
        if not key or not problem or not solution_raw:
            drop(key, "empty_problem_or_solution", "math_train", idx)
            continue
        if has_cjk(problem) or has_cjk(solution_raw):
            drop(key, "cjk_in_text", "math_train", idx)
            continue
        if not math_balanced(solution_raw) or not math_balanced(problem):
            drop(key, "unbalanced_math", "math_train", idx)
            continue
        solution = clean_solution(solution_raw, answer)
        if solution is None:
            drop(key, "missing_final_boxed", "math_train", idx)
            continue
        if tok_len(problem) + tok_len(solution) > MAX_SFT_TOKENS:
            drop(key, "too_long", "math_train", idx)
            continue
        if key in train_keys:
            drop(key, "duplicate", "math_train", idx)
            continue
        train_keys.add(key)
        train_rows.append(make_row("math", str(row.get("level") or ""), str(row.get("type") or ""), str(row.get("subject") or ""), problem, solution, answer))
    stats["train_kept"] = len(train_rows)

    test_rows: list = []
    for idx, row in test_df.iterrows():
        key = normalize_key(row.get("problem_clean") or row.get("problem_vi") or "")
        problem = str(row.get("problem_vi") or "").strip()
        solution_raw = str(row.get("solution_vi") or "").strip()
        answer = str(row.get("reference_answer") or "").strip()
        if key in eval_keys:
            stats["eval_contamination_seen"] += 1
            drop(key, "eval_contamination", "math_test", idx)
            continue
        if not key or not problem or not solution_raw:
            drop(key, "empty_problem_or_solution", "math_test", idx)
            continue
        if has_cjk(problem) or has_cjk(solution_raw):
            drop(key, "cjk_in_text", "math_test", idx)
            continue
        if not math_balanced(solution_raw) or not math_balanced(problem):
            drop(key, "unbalanced_math", "math_test", idx)
            continue
        solution = clean_solution(solution_raw, answer)
        if solution is None:
            drop(key, "missing_final_boxed", "math_test", idx)
            continue
        if tok_len(problem) + tok_len(solution) > MAX_SFT_TOKENS:
            drop(key, "too_long", "math_test", idx)
            continue
        if key in train_keys:
            drop(key, "duplicate_train_overlap", "math_test", idx)
            continue
        test_rows.append(make_row("math", str(row.get("level") or ""), str(row.get("type") or ""), str(row.get("subject") or ""), problem, solution, answer))
    stats["test_candidates"] = len(test_rows)

    return train_rows, test_rows, stats, dropped


def latexify_math(text) -> str:
    """Chuyen toan hoc ASCII thanh LaTeX cho GSM8K (vd: `3*60` -> `$3 \times 60$`)."""
    t = str(text or "")
    t = re.sub(r"(\d+(?:\.\d+)?)\s*×\s*(\d+(?:\.\d+)?)", r"$\g<1> \\times \\g<2>$", t)
    t = re.sub(r"(\d+(?:\.\d+)?)\s*÷\s*(\d+(?:\.\d+)?)", r"$\g<1> \\div \\g<2>$", t)
    t = re.sub(r"(\d+(?:\.\d+)?)\s*\*\s*(\d+(?:\.\d+)?)", r"$\g<1> \\times \\g<2>$", t)
    return t.strip()


def clean_gsm8k() -> tuple:
    train_raw = json.load(open("data/raw/vi_gsm8k/vi_train.json", encoding="utf-8"))
    bench_raw = json.load(open("data/raw/vi_gsm8k/vi_test.json", encoding="utf-8"))
    stats = {"gsm8k_train_total": len(train_raw), "gsm8k_bench_total": len(bench_raw)}
    dropped: list = []
    train_rows: list = []
    gsm8k_keys: set = set()
    for idx, item in enumerate(train_raw):
        question = str(item.get("question") or "").strip()
        explanation = str(item.get("explanation") or "").strip()
        answer = str(item.get("answer") or "").strip()
        key = normalize_key(question)
        if not key or not question or not explanation or not answer:
            dropped.append({"key": key, "reason": "empty_problem_or_solution", "source": "gsm8k_train", "ident": str(idx)})
            continue
        if has_cjk(question) or has_cjk(explanation):
            dropped.append({"key": key, "reason": "cjk_in_text", "source": "gsm8k_train", "ident": str(idx)})
            continue
        solution = clean_solution(latexify_math(explanation), answer.replace(",", ""))
        if solution is None:
            dropped.append({"key": key, "reason": "missing_final_boxed", "source": "gsm8k_train", "ident": str(idx)})
            continue
        if key in gsm8k_keys:
            dropped.append({"key": key, "reason": "duplicate", "source": "gsm8k_train", "ident": str(idx)})
            continue
        gsm8k_keys.add(key)
        train_rows.append(make_row("gsm8k", "", "word_problem", "gsm8k", question, solution, answer))
    train_rows = train_rows[:GSM8K_TRAIN_SIZE]

    bench_rows: list = []
    for idx, item in enumerate(bench_raw):
        question = str(item.get("question") or "").strip()
        explanation = str(item.get("explanation") or "").strip()
        answer = str(item.get("answer") or "").strip()
        key = normalize_key(question)
        if not key or not question or not explanation or not answer:
            dropped.append({"key": key, "reason": "empty_problem_or_solution", "source": "gsm8k_bench", "ident": str(idx)})
            continue
        if has_cjk(question) or has_cjk(explanation):
            dropped.append({"key": key, "reason": "cjk_in_text", "source": "gsm8k_bench", "ident": str(idx)})
            continue
        solution = clean_solution(latexify_math(explanation), answer.replace(",", ""))
        if solution is None:
            dropped.append({"key": key, "reason": "missing_final_boxed", "source": "gsm8k_bench", "ident": str(idx)})
            continue
        bench_rows.append(make_row("gsm8k", "", "word_problem", "gsm8k", question, solution, answer))
    bench_rows = bench_rows[:GSM8K_BENCH_SIZE]

    return train_rows, bench_rows, stats, dropped


def write_jsonl(path: Path, rows: list) -> None:
    with open(path, "w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def main() -> None:
    setup_utf8()
    ensure_dirs()
    math_train_rows, math_test_rows, math_stats, math_dropped = clean_math()
    gsm8k_train_rows, gsm8k_bench_rows, gsm8k_stats, gsm8k_dropped = clean_gsm8k()

    merged = math_test_rows[BENCH_SIZE:]
    train_pool = math_train_rows + merged + gsm8k_train_rows

    val_rows = train_pool[:VAL_SIZE]
    final_train = train_pool[VAL_SIZE:]
    bench = math_test_rows[:BENCH_SIZE]

    SFT_DIR.mkdir(parents=True, exist_ok=True)
    write_jsonl(SFT_DIR / "train.jsonl", final_train)
    write_jsonl(SFT_DIR / "val.jsonl", val_rows)
    write_jsonl(SFT_DIR / "bench.jsonl", bench)
    write_jsonl(SFT_DIR / "bench_gsm8k.jsonl", gsm8k_bench_rows)

    all_dropped = math_dropped + gsm8k_dropped
    reasons: dict = {}
    for item in all_dropped:
        reasons[item["reason"]] = reasons.get(item["reason"], 0) + 1

    stats = {
        "math": math_stats,
        "math_dropped": {"total": len(math_dropped), "reasons": {}},
        "gsm8k": gsm8k_stats,
        "gsm8k_dropped": {"total": len(gsm8k_dropped), "reasons": {}},
        "sft": {
            "train_rows": len(final_train),
            "val_rows": len(val_rows),
            "bench_rows": len(bench),
            "bench_gsm8k_rows": len(gsm8k_bench_rows),
            "train_pool_before_val": len(train_pool),
        },
    }
    for group in ("math_dropped", "gsm8k_dropped"):
        source = math_dropped if group.startswith("math") else gsm8k_dropped
        counter: dict = {}
        for item in source:
            counter[item["reason"]] = counter.get(item["reason"], 0) + 1
        stats[group]["reasons"] = counter

    with open(SFT_DIR / "stats.json", "w", encoding="utf-8") as handle:
        json.dump(stats, handle, ensure_ascii=False, indent=2, default=str)
        handle.write("\n")
    with open(SFT_DIR / "dropped.csv", "w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["key", "reason", "source", "ident"])
        for item in all_dropped:
            writer.writerow([item["key"], item["reason"], item["source"], item["ident"]])

    print(json.dumps(stats, ensure_ascii=False, indent=2, default=str))


if __name__ == "__main__":
    main()
