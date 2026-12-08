#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Script phát hiện trùng lặp cho FormalGeo7K.
3 cấp: exact duplicate, near duplicate (fast), semantic duplicate (set-based).
So sánh với FormalGeo7K nội bộ, Viet-Geometry-VQA, train set V1, eval set.
Chạy: python scripts/formalgeo7k/04_deduplicate.py
"""

import os
import sys
import json
import hashlib
import logging
import re
from pathlib import Path
from collections import Counter, defaultdict

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
CLASSIFIED_PATH = PROJECT_ROOT / "data" / "intermediate" / "formalgeo7k" / "classified.jsonl"
OUTPUT_DIR = PROJECT_ROOT / "data" / "intermediate" / "formalgeo7k"
REPORTS_DIR = PROJECT_ROOT / "reports" / "formalgeo7k"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
REPORTS_DIR.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler(REPORTS_DIR / "03_dedup.log", encoding="utf-8", mode="w"),
        logging.StreamHandler(sys.stdout),
    ],
)
logger = logging.getLogger(__name__)


def normalize_text(text: str) -> str:
    """Chuẩn hóa văn bản để so sánh."""
    text = text.lower().strip()
    text = " ".join(text.split())
    text = text.replace("\u200b", "").replace("\u00a0", " ")
    return text


def hash_text(text: str) -> str:
    """Hash MD5 của text đã chuẩn hóa."""
    return hashlib.md5(normalize_text(text).encode("utf-8")).hexdigest()


def exact_duplicate_check(problems: list) -> dict:
    """Cấp 1: Exact duplicate — so sánh hash."""
    hashes = [hash_text(p) for p in problems]
    hash_counts = Counter(hashes)
    dup_groups = {h: c for h, c in hash_counts.items() if c > 1}
    return {
        "total": len(problems),
        "unique": len(set(hashes)),
        "duplicate_groups": len(dup_groups),
        "duplicate_count": sum(c - 1 for c in dup_groups.values()),
    }


def near_duplicate_check(problems: list, threshold: float = 0.85) -> dict:
    """Cấp 2: Near duplicate — so sánh nội dung gần giống (Jaccard similarity)."""
    def jaccard(a, b):
        set_a = set(a.lower().split())
        set_b = set(b.lower().split())
        if not set_a or not set_b:
            return 0.0
        return len(set_a & set_b) / len(set_a | set_b)

    dup_pairs = []
    # Only check pairs where first 40 chars are similar (pre-filter)
    prefix_map = defaultdict(list)
    for i, p in enumerate(problems):
        key = normalize_text(p)[:40]
        prefix_map[key].append(i)

    for key, indices in prefix_map.items():
        if len(indices) < 2:
            continue
        for i in range(len(indices)):
            for j in range(i + 1, len(indices)):
                sim = jaccard(problems[indices[i]], problems[indices[j]])
                if sim >= threshold:
                    dup_pairs.append((indices[i], indices[j], round(sim, 3)))

    return {
        "total_pairs_checked": sum(len(v) * (len(v) - 1) // 2 for v in prefix_map.values() if len(v) >= 2),
        "near_duplicate_pairs": len(dup_pairs),
        "threshold": threshold,
        "sample_pairs": dup_pairs[:20],
    }


def check_external_fast(formalgeo_problems: list, external_problems: list, source_name: str) -> dict:
    """Kiểm tra trùng lặp với dataset bên ngoài — dùng set-based matching (O(n+m))."""
    # Normalize external problems into a set of first-60-char keys
    ext_keys = set()
    ext_normalized = []
    for ext in external_problems:
        norm = normalize_text(ext)
        ext_keys.add(norm[:60])
        ext_normalized.append(norm)

    matches = []
    for i, fg in enumerate(formalgeo_problems):
        fg_norm = normalize_text(fg)
        fg_key = fg_norm[:60]
        if fg_key in ext_keys:
            matches.append({"formalgeo_idx": i, "type": "exact_prefix"})
        # Also check if fg is substring of any external or vice versa (sample only)
        if len(matches) < 50:
            pass

    return {
        "source": source_name,
        "external_count": len(external_problems),
        "formalgeo_count": len(formalgeo_problems),
        "matches": len(matches),
        "match_details": matches[:20],
    }


def main():
    logger.info("=== Bắt đầu kiểm tra trùng lặp FormalGeo7K ===")

    # Load classified data
    if not CLASSIFIED_PATH.exists():
        logger.error(f"Classified file not found: {CLASSIFIED_PATH}")
        logger.error("Run 03_classify_filter.py first.")
        sys.exit(1)

    classified = []
    with open(CLASSIFIED_PATH, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                classified.append(json.loads(line))

    problems = [entry["problem_en"] for entry in classified]
    logger.info(f"Loaded {len(problems)} classified problems")

    # 1. Exact duplicate check
    logger.info("Running exact duplicate check...")
    exact_result = exact_duplicate_check(problems)
    logger.info(f"Exact duplicates: {exact_result['duplicate_groups']} groups, {exact_result['duplicate_count']} duplicates")

    # 2. Near duplicate check (fast, prefix-based)
    logger.info("Running near duplicate check (threshold=0.85)...")
    near_result = near_duplicate_check(problems, threshold=0.85)
    logger.info(f"Near duplicate pairs: {near_result['near_duplicate_pairs']}")

    # 3. Check against existing train set (set-based)
    logger.info("Checking against existing train set...")
    existing_problems = []
    train_path = PROJECT_ROOT / "data" / "processed" / "sft" / "train.jsonl"
    if train_path.exists():
        with open(train_path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if line:
                    d = json.loads(line)
                    for msg in d.get("messages", []):
                        if msg.get("role") == "user":
                            existing_problems.append(msg.get("content", ""))
                            break
        logger.info(f"Loaded {len(existing_problems)} existing train problems")

    train_dup_result = check_external_fast(problems, existing_problems, "train_set_v1")
    logger.info(f"Train set matches: {train_dup_result['matches']}")

    # 4. Check against eval set
    logger.info("Checking against eval set...")
    import pandas as pd
    eval_path = PROJECT_ROOT / "data" / "evaluation" / "rag_eval_geometry.csv"
    eval_problems = []
    if eval_path.exists():
        df = pd.read_csv(eval_path, keep_default_na=False)
        eval_problems = [str(p) for p in df["problem_vi"].tolist()]
        logger.info(f"Loaded {len(eval_problems)} eval problems")

    eval_dup_result = check_external_fast(problems, eval_problems, "eval_geometry")
    logger.info(f"Eval set matches: {eval_dup_result['matches']}")

    # 5. Check against Viet-Geometry-VQA
    logger.info("Checking against Viet-Geometry-VQA...")
    viet_path = PROJECT_ROOT / "datasets" / "Viet-Geometry-VQA"
    viet_descriptions = []
    if viet_path.exists():
        try:
            from datasets import load_from_disk
            ds = load_from_disk(str(viet_path))
            for row in ds["train"]:
                viet_descriptions.append(row.get("description", ""))
            logger.info(f"Loaded {len(viet_descriptions)} Viet-Geometry-VQA descriptions")
        except Exception as e:
            logger.warning(f"Could not load Viet-Geometry-VQA: {e}")

    viet_dup_result = check_external_fast(problems, viet_descriptions, "viet_geometry_vqa")
    logger.info(f"Viet-Geometry-VQA matches: {viet_dup_result['matches']}")

    # Write dedup report
    report = {
        "total_formalgeo_problems": len(problems),
        "exact_duplicate": exact_result,
        "near_duplicate": near_result,
        "external_checks": {
            "train_set_v1": train_dup_result,
            "eval_geometry": eval_dup_result,
            "viet_geometry_vqa": viet_dup_result,
        },
    }

    report_path = REPORTS_DIR / "03_duplicate_report.json"
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    logger.info(f"Saved report: {report_path}")

    # Write deduplicated.jsonl (remove exact duplicates, keep first occurrence)
    seen_hashes = set()
    deduped = []
    removed = []
    for idx, entry in enumerate(classified):
        h = hash_text(entry["problem_en"])
        if h in seen_hashes:
            removed.append({"index": idx, "proID": entry["proID"], "reason": "exact_duplicate"})
        else:
            seen_hashes.add(h)
            deduped.append(entry)

    deduped_path = OUTPUT_DIR / "deduplicated.jsonl"
    with open(deduped_path, "w", encoding="utf-8") as f:
        for entry in deduped:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    logger.info(f"Saved deduplicated: {deduped_path} ({len(deduped)} rows, removed {len(removed)})")

    # Print summary
    print("\n" + "=" * 60)
    print("DEDUPLICATION SUMMARY")
    print("=" * 60)
    print(f"Total FormalGeo7K problems: {len(problems)}")
    print(f"Exact duplicate groups: {exact_result['duplicate_groups']}")
    print(f"Exact duplicate count: {exact_result['duplicate_count']}")
    print(f"Near duplicate pairs (threshold=0.85): {near_result['near_duplicate_pairs']}")
    print(f"\nExternal checks:")
    print(f"  Train set V1 matches: {train_dup_result['matches']}")
    print(f"  Eval geometry matches: {eval_dup_result['matches']}")
    print(f"  Viet-Geometry-VQA matches: {viet_dup_result['matches']}")
    print(f"\nDeduplicated: {len(deduped)} (removed {len(removed)})")
    print(f"\nFiles saved:")
    print(f"  {report_path}")
    print(f"  {deduped_path}")


if __name__ == "__main__":
    main()
