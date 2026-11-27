# -*- coding: utf-8 -*-
"""Prepare SFT dataset cho GSM8K (Vietnamese) - P1.

- Doc `data/raw/vi_gsm8k/vi_train.json` + `vi_test.json` (da tai tu HuggingFace).
- Clean: lo cau rong, lo CJK, chua mang $ le, bo ra final `\\boxed{...}`.
- Xoa dau phay nhanh trong answer (`1,080` -> `1080`).
- Tach: train 4.000 bai / bench 300 bai.

Output:
    data/processed/sft/gsm8k_train.jsonl   (4.000 cau)
    data/processed/sft/gsm8k_bench.jsonl   (300 cau)
"""

from __future__ import annotations

import json

from clean_sft_data import (
    CJK_RE,
    GSM8K_BENCH_SIZE,
    GSM8K_TRAIN_SIZE,
    build_sft_row,
    clean_solution,
    latexify_math,
    normalize_key,
)
from config import PROCESSED_DIR, ensure_dirs, setup_utf8


def _gsm8k_dedupe_key(item: dict) -> str:
    return normalize_key(str(item.get("question") or ""))


def clean_gsm8k() -> tuple:
    train_raw = json.load(open("data/raw/vi_gsm8k/vi_train.json", encoding="utf-8"))
    bench_raw = json.load(open("data/raw/vi_gsm8k/vi_test.json", encoding="utf-8"))
    stats = {"gsm8k_train_total": len(train_raw), "gsm8k_bench_total": len(bench_raw)}
    dropped: list = []
    train_rows: list = []
    train_keys: set = set()

    for idx, item in enumerate(train_raw):
        question = str(item.get("question") or "").strip()
        explanation = str(item.get("explanation") or "").strip()
        answer = str(item.get("answer") or "").strip()
        key = normalize_key(question)
        if not key or not question or not explanation or not answer:
            dropped.append({"key": key, "reason": "empty_problem_or_solution", "source": "gsm8k_train", "ident": str(idx)})
            continue
        if any(ch in str(item.get("explanation") or "") for ch in ("\u4e00", "\u4e8c", "\u56db")):
            dropped.append({"key": key, "reason": "cjk_in_text", "source": "gsm8k_train", "ident": str(idx)})
        if not answer.replace(",", "").replace(".", "").replace("-", "").isdigit():
            dropped.append({"key": key, "reason": "non_numeric_answer", "source": "gsm8k_train", "ident": str(idx)})
            continue
        solution = clean_solution(explanation, answer.replace(",", ""))
        if solution is None:
            dropped.append({"key": key, "reason": "missing_final_boxed", "source": "gsm8k_train", "ident": str(idx)})
            continue
        if key in train_keys:
            dropped.append({"key": key, "reason": "duplicate", "source": "gsm8k_train", "ident": str(idx)})
            continue
        train_keys.add(key)
        train_rows.append(build_sft_row("gsm8k", "", "word_problem", "gsm8k", question, solution, answer.replace(",", "")))

    train_rows = train_rows[:GSM8K_TRAIN_SIZE]

    bench_rows: list = []
    bench_keys: set = set()
    for idx, item in enumerate(bench_raw):
        question = str(item.get("question") or "").strip()
        explanation = str(item.get("explanation") or "").strip()
        answer = str(item.get("answer") or "").strip()
        key = normalize_key(question)
        if not key or not question or not explanation or not answer:
            dropped.append({"key": key, "reason": "empty_problem_or_solution", "source": "gsm8k_bench", "ident": str(idx)})
            continue
        if any(ch in str(item.get("explanation") or "") for ch in ("\u4e00", "\u4e8c", "\u56db")):
            dropped.append({"key": key, "reason": "cjk_in_text", "source": "gsm8k_bench", "ident": str(idx)})
        if not answer.replace(",", "").replace(".", "").replace("-", "").isdigit():
            dropped.append({"key": key, "reason": "non_numeric_answer", "source": "gsm8k_bench", "ident": str(idx)})
            continue
        solution = clean_solution(explanation, answer.replace(",", ""))
        if solution is None:
            dropped.append({"key": key, "reason": "missing_final_boxed", "source": "gsm8k_bench", "ident": str(idx)})
            continue
        if key in bench_keys:
            dropped.append({"key": key, "reason": "duplicate", "source": "gsm8k_bench", "ident": str(idx)})
            continue
        bench_keys.add(key)
        bench_rows.append(build_sft_row("gsm8k", "", "word_problem", "gsm8k", question, solution, answer.replace(",", "")))

    bench_rows = bench_rows[:GSM8K_BENCH_SIZE]
    return train_rows, bench_rows, stats, dropped


def write_jsonl(path, rows) -> None:
    from pathlib import Path as _P

    p = _P(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def main() -> None:
    setup_utf8()
    ensure_dirs()
    train_rows, bench_rows, stats, dropped = clean_gsm8k()
    write_jsonl(PROCESSED_DIR / "sft" / "gsm8k_train.jsonl", train_rows)
    write_jsonl(PROCESSED_DIR / "sft" / "gsm8k_bench.jsonl", bench_rows)
    print(json.dumps({"stats": stats, "dropped_total": len(dropped), "reasons": sorted({d["reason"] for d in dropped})}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
