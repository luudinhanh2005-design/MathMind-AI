#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Script phân loại và lọc dữ liệu FormalGeo7K.
Chỉ đọc dataset gốc, xuất kết quả vào data/intermediate/formalgeo7k/.
Chạy: python scripts/formalgeo7k/03_classify_filter.py
"""

import os
import sys
import json
import re
import logging
from pathlib import Path
from collections import Counter, defaultdict

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
DATASET_PATH = PROJECT_ROOT / "data" / "raw" / "formalgeo7k"
OUTPUT_DIR = PROJECT_ROOT / "data" / "intermediate" / "formalgeo7k"
REPORTS_DIR = PROJECT_ROOT / "reports" / "formalgeo7k"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
REPORTS_DIR.mkdir(parents=True, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler(REPORTS_DIR / "02_filtering.log", encoding="utf-8", mode="w"),
        logging.StreamHandler(sys.stdout),
    ],
)
logger = logging.getLogger(__name__)

# Classification keywords
CATEGORY_KEYWORDS = {
    "geometry_calculation": ["find the value of", "find x", "find y", "find z", "find a", "find b", "find c"],
    "geometry_reasoning": ["find the measure of", "find ∠", "find angle", "find the length"],
    "geometry_proof": ["prove", "show that", "demonstrate", "verify"],
    "geometry_angle": ["angle", "∠", "measure of angle"],
    "geometry_length": ["length", "AB=", "BC=", "AC=", "distance"],
    "geometry_area": ["area", "diện tích"],
    "geometry_perimeter": ["perimeter", "chu vi"],
    "geometry_relation": ["parallel", "perpendicular", "congruent", "similar", "tangent"],
    "geometry_advanced": ["imo", "olympiad", "prove"],
}

OUT_OF_SCOPE_KEYWORDS = [
    "volume", "surface area", "solid", "3d", "three-dimensional",
    "cone", "cylinder", "sphere", "prism", "pyramid", "cube",
    "truncated", "lateral area",
]


def classify_problem(problem_text: str) -> list:
    """Phân loại bài toán vào một hoặc nhiều nhóm."""
    text_lower = problem_text.lower()
    categories = []

    for cat, keywords in CATEGORY_KEYWORDS.items():
        if any(kw in text_lower for kw in keywords):
            categories.append(cat)

    # Check out of scope (3D shapes)
    if any(kw in text_lower for kw in OUT_OF_SCOPE_KEYWORDS):
        categories.append("out_of_scope")

    # Default to geometry_calculation if no category matched
    if not categories:
        categories.append("geometry_calculation")

    return categories


def is_invalid(problem_text: str, answer_text: str) -> bool:
    """Kiểm tra dữ liệu không hợp lệ."""
    if not problem_text or not problem_text.strip():
        return True
    if not answer_text or not answer_text.strip():
        return True
    if len(problem_text.strip()) < 20:
        return True
    # Check if answer has at least one CDL
    if "consCDL" not in answer_text and "imgCDL" not in answer_text and "textCDL" not in answer_text:
        return True
    return False


def main():
    logger.info("=== Bắt đầu phân loại và lọc FormalGeo7K ===")

    from datasets import load_from_disk

    dataset = load_from_disk(str(PROJECT_ROOT / "data" / "raw" / "formalgeo7k"))

    # Combine all splits
    all_rows = []
    for split_name in dataset.keys():
        for row in dataset[split_name]:
            row["_split"] = split_name
            all_rows.append(row)

    logger.info(f"Total rows: {len(all_rows)}")

    # Classification stats
    category_counts = Counter()
    invalid_count = 0
    out_of_scope_count = 0
    valid_count = 0

    classified = []
    rejected = []

    for idx, row in enumerate(all_rows):
        problem = row.get("problem", "")
        answer = row.get("answer", "")
        proID = row.get("proID", "")

        # Check invalid
        if is_invalid(problem, answer):
            rejected.append({
                "proID": proID,
                "problem": str(problem)[:200],
                "reason": "invalid",
                "split": row.get("_split", "unknown"),
            })
            invalid_count += 1
            continue

        # Classify
        categories = classify_problem(problem)

        if "out_of_scope" in categories:
            out_of_scope_count += 1
            # Still include but mark as out_of_scope
            # We'll filter later

        # Extract problem text (after "As shown in the diagram,")
        import re
        m = re.search(r"As shown in the diagram, (.+?)\. Please", problem, re.S)
        problem_text = m.group(1).strip() if m else problem.strip()

        entry = {
            "proID": proID,
            "split": row.get("_split", "unknown"),
            "problem_en": problem_text,
            "answer_raw": answer,
            "categories": categories,
            "is_out_of_scope": "out_of_scope" in categories,
        }
        classified.append(entry)
        valid_count += 1

        for cat in categories:
            category_counts[cat] += 1

    # Write classified.jsonl
    classified_path = OUTPUT_DIR / "classified.jsonl"
    with open(classified_path, "w", encoding="utf-8") as f:
        for entry in classified:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    logger.info(f"Saved classified: {classified_path} ({len(classified)} rows)")

    # Write rejected.jsonl
    rejected_path = OUTPUT_DIR / "rejected.jsonl"
    with open(rejected_path, "w", encoding="utf-8") as f:
        for entry in rejected:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    logger.info(f"Saved rejected: {rejected_path} ({len(rejected)} rows)")

    # Write filtering report
    report = {
        "total_samples": len(all_rows),
        "valid_samples": valid_count,
        "invalid_samples": invalid_count,
        "out_of_scope_samples": out_of_scope_count,
        "category_distribution": dict(category_counts),
        "splits": {},
    }
    for split_name in set(r["_split"] for r in all_rows):
        split_rows = [r for r in all_rows if r["_split"] == split_name]
        report["splits"][split_name] = len(split_rows)

    report_path = REPORTS_DIR / "02_filtering_report.json"
    with open(report_path, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)
    logger.info(f"Saved report: {report_path}")

    # Print summary
    print("\n" + "=" * 60)
    print("CLASSIFICATION & FILTERING SUMMARY")
    print("=" * 60)
    print(f"Total samples: {len(all_rows)}")
    print(f"Valid: {valid_count}")
    print(f"Invalid: {invalid_count}")
    print(f"Out of scope: {out_of_scope_count}")
    print(f"\nCategory distribution:")
    for cat, count in sorted(category_counts.items(), key=lambda x: -x[1]):
        print(f"  {cat}: {count}")
    print(f"\nFiles saved:")
    print(f"  {classified_path}")
    print(f"  {rejected_path}")
    print(f"  {report_path}")


if __name__ == "__main__":
    main()
