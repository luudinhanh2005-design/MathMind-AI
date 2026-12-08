#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Convert FormalGeo7K filtered data to SFT format.
Uses local LLM (llama-server) to translate + solve each problem.
Checkpoint/resume supported.
Chạy: python scripts/formalgeo7k/convert_formalgeo_sft.py
"""
import os
import sys
import json
import time
import urllib.request
import logging
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
INPUT_PATH = PROJECT_ROOT / "data" / "intermediate" / "formalgeo7k" / "filtered.jsonl"
OUTPUT_DIR = PROJECT_ROOT / "data" / "intermediate" / "formalgeo7k"
CHECKPOINT_PATH = OUTPUT_DIR / "convert_checkpoint.json"
SFT_OUTPUT = OUTPUT_DIR / "formalgeo7k_sft.jsonl"
REJECTED_PATH = OUTPUT_DIR / "formalgeo7k_rejected.jsonl"
REPORTS_DIR = PROJECT_ROOT / "reports" / "formalgeo7k"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
REPORTS_DIR.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler(REPORTS_DIR / "convert.log", encoding="utf-8", mode="w"),
        logging.StreamHandler(sys.stdout),
    ],
)
logger = logging.getLogger(__name__)

LLM_URL = "http://127.0.0.1:8381/v1/chat/completions"
SYSTEM_PROMPT = "Bạn là MathMind, trợ lý giải toán tiếng Việt cho học sinh phổ thông.\n\nNguyên tắc:\n1. Trình bày lời giải theo từng bước rõ ràng, dùng ký hiệu toán học chuẩn LaTeX.\n2. Đáp án cuối cùng phải đặt trong \\boxed{...}, chỉ một lần, ở cuối lời giải.\n3. Trả lời bằng tiếng Việt."

TRANSLATE_SOLVE_PROMPT = """Dịch đề bài sau từ tiếng Anh sang tiếng Việt, sau đó giải bài toán và đưa ra đáp án trong \\boxed{{}}.

Quy tắc:
- Giữ nguyên tên điểm (A, B, C, D...) và tên biến (x, y, z...)
- Giữ nguyên số liệu và đơn vị
- Giữ nguyên công thức toán học
- Dịch thuật ngữ toán học sang tiếng Việt (triangle→tam giác, perpendicular→vuông góc, parallel→song song, etc.)
- Trình bày lời giải từng bước rõ ràng
- Kết thúc bằng \\boxed{{đáp án}}

Đề bài tiếng Anh:
{problem}

Hãy trả lời bằng tiếng Việt, trình bày lời giải và kết thúc bằng \\boxed{{đáp án}}."""


def call_llm(prompt, max_tokens=500, temperature=0.1):
    body = {
        "model": "x",
        "messages": [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": prompt}
        ],
        "max_tokens": max_tokens,
        "temperature": temperature,
    }
    req = urllib.request.Request(LLM_URL, data=json.dumps(body).encode("utf-8"), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=120) as r:
        d = json.loads(r.read().decode("utf-8"))
        return d["choices"][0]["message"]["content"]


def load_checkpoint():
    if CHECKPOINT_PATH.exists():
        with open(CHECKPOINT_PATH, encoding="utf-8") as f:
            return json.load(f)
    return {"processed": 0, "success": 0, "failed": 0}


def save_checkpoint(cp):
    with open(CHECKPOINT_PATH, "w", encoding="utf-8") as f:
        json.dump(cp, f, ensure_ascii=False, indent=2)


def has_boxed(text):
    return "\\boxed{" in text


def main():
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("--limit", type=int, default=0, help="Limit number of problems to process (0 = all)")
    args = parser.parse_args()

    logger.info("=== Bắt đầu chuyển đổi FormalGeo7K → SFT ===")

    # Load filtered data
    if not INPUT_PATH.exists():
        logger.error(f"Input file not found: {INPUT_PATH}")
        logger.error("Run filter_formalgeo.py first.")
        sys.exit(1)

    entries = []
    with open(INPUT_PATH, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                entries.append(json.loads(line))

    if args.limit > 0:
        entries = entries[:args.limit]
        logger.info(f"Limiting to {args.limit} problems")

    logger.info(f"Loaded {len(entries)} filtered problems")

    # Load checkpoint
    cp = load_checkpoint()
    start_idx = cp["processed"]
    logger.info(f"Resuming from index {start_idx} (success={cp['success']}, failed={cp['failed']})")

    # Open output files in append mode
    sft_file = open(SFT_OUTPUT, "a", encoding="utf-8")
    rejected_file = open(REJECTED_PATH, "a", encoding="utf-8")

    try:
        for i in range(start_idx, len(entries)):
            entry = entries[i]
            problem_en = entry["problem_en"]
            proID = entry["proID"]

            logger.info(f"[{i+1}/{len(entries)}] proID={proID}")

            try:
                prompt = TRANSLATE_SOLVE_PROMPT.format(problem=problem_en)
                response = call_llm(prompt, max_tokens=500, temperature=0.1)

                if not has_boxed(response):
                    logger.warning(f"  No \\boxed{{}} found, skipping")
                    rejected_file.write(json.dumps({
                        "proID": proID,
                        "problem_en": problem_en,
                        "reason": "no_boxed_answer",
                        "response": response[:500],
                    }, ensure_ascii=False) + "\n")
                    cp["failed"] += 1
                    cp["processed"] = i + 1
                    save_checkpoint(cp)
                    continue

                # Build SFT entry
                sft_entry = {
                    "messages": [
                        {"role": "system", "content": "Bạn là MathMind, trợ lý giải toán tiếng Việt cho học sinh phổ thông.\n\nNguyên tắc:\n1. Trình bày lời giải theo từng bước rõ ràng, dùng ký hiệu toán học chuẩn LaTeX.\n2. Đáp án cuối cùng phải đặt trong \\boxed{...}, chỉ một lần, ở cuối lời giải.\n3. Trả lời bằng tiếng Việt."},
                        {"role": "user", "content": f"Đề bài:\n{problem_en}"},
                        {"role": "assistant", "content": response},
                    ],
                    "source": "formalgeo7k",
                    "level": "Level 3",
                    "type": "Geometry",
                    "subject": "geometry",
                    "answer": response.split("\\boxed{")[-1].split("}")[0] if "\\boxed{" in response else "",
                    "proID": proID,
                    "categories": entry.get("categories", []),
                }

                sft_file.write(json.dumps(sft_entry, ensure_ascii=False) + "\n")
                sft_file.flush()

                cp["success"] += 1
                cp["processed"] = i + 1
                save_checkpoint(cp)

                logger.info(f"  OK: {response.split(chr(10))[-1][:80]}")

            except Exception as e:
                logger.error(f"  Error: {e}")
                rejected_file.write(json.dumps({
                    "proID": proID,
                    "problem_en": problem_en,
                    "reason": str(e)[:200],
                }, ensure_ascii=False) + "\n")
                cp["failed"] += 1
                cp["processed"] = i + 1
                save_checkpoint(cp)

    finally:
        sft_file.close()
        rejected_file.close()

    # Final report
    print("\n" + "=" * 60)
    print("CONVERSION SUMMARY")
    print("=" * 60)
    print(f"Total processed: {cp['processed']}")
    print(f"Success: {cp['success']}")
    print(f"Failed: {cp['failed']}")
    print(f"SFT output: {SFT_OUTPUT}")
    print(f"Rejected: {REJECTED_PATH}")

if __name__ == "__main__":
    main()
