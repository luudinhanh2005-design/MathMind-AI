#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Script kiểm kê dataset FormalGeo7K.
Chỉ đọc, không sửa dataset gốc.
Chạy: python scripts/formalgeo7k/01_inspect_dataset.py
"""

import os
import sys
import json
import hashlib
import logging
import re
from pathlib import Path
from collections import Counter, defaultdict

# Setup paths
PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
DATASET_PATH = PROJECT_ROOT / "data" / "raw" / "formalgeo7k"
REPORTS_DIR = PROJECT_ROOT / "reports" / "formalgeo7k"
LOGS_DIR = PROJECT_ROOT / "logs" / "formalgeo7k"

# Create directories
REPORTS_DIR.mkdir(parents=True, exist_ok=True)
LOGS_DIR.mkdir(parents=True, exist_ok=True)

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    handlers=[
        logging.FileHandler(LOGS_DIR / "inspect.log", encoding="utf-8", mode="w"),
        logging.StreamHandler(sys.stdout),
    ],
)
logger = logging.getLogger(__name__)


def load_dataset_safe(path):
    """Tự phát hiện DatasetDict, Dataset hoặc parquet files."""
    from datasets import load_from_disk, load_dataset
    import glob

    path = Path(path)
    logger.info(f"Loading dataset from: {path}")

    # Try load_from_disk first (HuggingFace saved format)
    try:
        ds = load_from_disk(str(path))
        logger.info(f"Loaded with load_from_disk: type={type(ds).__name__}")
        return ds
    except Exception as e:
        logger.warning(f"load_from_disk failed: {e}")

    # Try parquet files
    parquet_files = list(path.rglob("*.parquet"))
    if parquet_files:
        logger.info(f"Found {len(parquet_files)} parquet files")
        try:
            ds = load_dataset("parquet", data_files=[str(f) for f in parquet_files])
            logger.info(f"Loaded parquet: type={type(ds).__name__}")
            return ds
        except Exception as e:
            logger.warning(f"parquet load failed: {e}")

    raise FileNotFoundError(f"Cannot load dataset from {path}")


def check_missing(data, field):
    """Kiểm tra missing, null, empty string, invalid cho một trường."""
    missing = 0
    empty = 0
    null_count = 0
    invalid = 0
    for row in data:
        val = row.get(field) if isinstance(row, dict) else getattr(row, field, None)
        if val is None:
            null_count += 1
            missing += 1
        elif isinstance(val, str) and val.strip() == "":
            empty += 1
            missing += 1
        elif isinstance(val, (list, dict)) and len(val) == 0:
            empty += 1
            missing += 1
    return {
        "total": len(data),
        "missing": missing,
        "null": null_count,
        "empty": empty,
        "invalid": invalid,
        "valid": len(data) - missing,
    }


def check_images(data):
    """Kiểm tra hình ảnh: số mẫu có ảnh, ảnh đọc được, kích thước, định dạng, trùng lặp."""
    from PIL import Image
    import io

    total_with_images = 0
    readable = 0
    unreadable = 0
    sizes = Counter()
    formats = Counter()
    hashes = Counter()
    duplicate_hashes = 0

    for row in data:
        images = row.get("images") if isinstance(row, dict) else getattr(row, "images", None)
        if images and len(images) > 0:
            total_with_images += 1
            for img in images:
                try:
                    if isinstance(img, Image.Image):
                        img_copy = img
                    else:
                        img_copy = Image.open(io.BytesIO(img)) if isinstance(img, bytes) else None
                    if img_copy is not None:
                        readable += 1
                        sizes[f"{img_copy.size[0]}x{img_copy.size[1]}"] += 1
                        formats[img_copy.format or "unknown"] += 1
                        # Hash for duplicate detection
                        img_bytes = img_copy.tobytes()
                        h = hashlib.md5(img_bytes).hexdigest()
                        hashes[h] += 1
                    else:
                        unreadable += 1
                except Exception as e:
                    unreadable += 1
                    logger.debug(f"Image read error: {e}")

    for h, count in hashes.items():
        if count > 1:
            duplicate_hashes += count - 1

    return {
        "total_with_images": total_with_images,
        "readable": readable,
        "unreadable": unreadable,
        "size_distribution": dict(sizes),
        "format_distribution": dict(formats),
        "unique_hashes": len(hashes),
        "duplicate_hashes": duplicate_hashes,
    }


def check_cdl(answer_text):
    """Parse an toàn CDL annotations từ answer field."""
    import re
    result = {
        "has_consCDL": False,
        "has_imgCDL": False,
        "has_textCDL": False,
        "consCDL_count": 0,
        "imgCDL_count": 0,
        "textCDL_count": 0,
        "parse_ok": False,
        "parse_error": None,
    }

    if not answer_text or not isinstance(answer_text, str):
        return result

    # Check presence
    if "consCDL" in answer_text:
        result["has_consCDL"] = True
        m = re.search(r"consCDL:\[(.*?)\]", answer_text, re.S)
        if m:
            items = [x.strip() for x in m.group(1).split("', '") if x.strip()]
            result["consCDL_count"] = len(items) if items and items[0] != "" else 0

    if "imgCDL" in answer_text:
        result["has_imgCDL"] = True
        m = re.search(r"imgCDL:\[(.*?)\]", answer_text, re.S)
        if m:
            items = [x.strip() for x in m.group(1).split("', '") if x.strip()]
            result["imgCDL_count"] = len(items) if items and items[0] != "" else 0

    if "textCDL" in answer_text:
        result["has_textCDL"] = True
        m = re.search(r"textCDL:\[(.*?)\]", answer_text, re.S)
        if m:
            items = [x.strip() for x in m.group(1).split("', '") if x.strip()]
            result["textCDL_count"] = len(items) if items and items[0] != "" else 0

    result["parse_ok"] = result["has_consCDL"] or result["has_imgCDL"] or result["has_textCDL"]
    return result


def check_problems(data):
    """Kiểm tra độ dài problem, số mẫu chứa <image>, số mẫu rỗng."""
    lengths = []
    contains_image_tag = 0
    empty_count = 0
    samples = []

    for idx, row in enumerate(data):
        problem = row.get("problem") if isinstance(row, dict) else getattr(row, "problem", "")
        if not problem:
            empty_count += 1
            continue
        problem = str(problem)
        lengths.append(len(problem))
        if "<image>" in problem:
            contains_image_tag += 1
        if len(samples) < 20:
            samples.append({"index": idx, "problem": problem[:300]})

    return {
        "min_length": min(lengths) if lengths else 0,
        "max_length": max(lengths) if lengths else 0,
        "avg_length": sum(lengths) // len(lengths) if lengths else 0,
        "total_with_problem": len(lengths),
        "contains_image_tag": contains_image_tag,
        "empty": empty_count,
        "samples": samples,
    }


def check_ids_and_duplicates(data):
    """Kiểm tra ID thiếu, trùng trong/between split, problem trùng chính xác."""
    ids = []
    problems = []
    for row in data:
        row_id = row.get("proID") if isinstance(row, dict) else getattr(row, "proID", None)
        ids.append(str(row_id) if row_id is not None else None)
        problem = row.get("problem") if isinstance(row, dict) else getattr(row, "problem", "")
        problems.append(str(problem).strip().lower() if problem else "")

    # Missing IDs
    missing_ids = sum(1 for i in ids if i is None or i == "None" or i == "")

    # Duplicate IDs within split
    id_counts = Counter(ids)
    duplicate_ids = {k: v for k, v in id_counts.items() if v > 1}

    # Exact duplicate problems
    problem_hashes = [hashlib.md5(p.encode("utf-8")).hexdigest() for p in problems]
    hash_counts = Counter(problem_hashes)
    duplicate_problems = {h: c for h, c in hash_counts.items() if c > 1}

    return {
        "total": len(ids),
        "missing_ids": missing_ids,
        "unique_ids": len(set(ids)),
        "duplicate_ids": len(duplicate_ids),
        "duplicate_id_details": {k: v for k, v in list(duplicate_ids.items())[:10]},
        "exact_duplicate_problems": len(duplicate_problems),
        "duplicate_problem_count": sum(c - 1 for c in duplicate_problems.values()),
    }


def main():
    logger.info("=== Bắt đầu kiểm kê FormalGeo7K ===")

    # 1. Load dataset
    try:
        dataset = load_dataset_safe(DATASET_PATH)
    except Exception as e:
        logger.error(f"Không thể đọc dataset: {e}")
        sys.exit(1)

    # Determine splits
    if hasattr(dataset, "keys"):
        splits = list(dataset.keys())
    else:
        splits = ["train"]
        dataset = {"train": dataset}

    logger.info(f"Splits: {splits}")

    # Overall report
    overview = {
        "dataset_path": str(DATASET_PATH),
        "total_samples": 0,
        "splits": {},
        "columns": [],
        "missing_data": {},
        "images": {},
        "cdl": {
            "has_consCDL": 0,
            "has_imgCDL": 0,
            "has_textCDL": 0,
            "has_all_three": 0,
            "parse_errors": 0,
            "total": 0,
        },
        "problem": {},
        "ids": {},
        "duplicates": {},
    }

    all_samples = []
    all_cdl_results = []

    for split_name in splits:
        data = dataset[split_name]
        logger.info(f"Processing split: {split_name} ({len(data)} samples)")

        # Columns
        if not overview["columns"]:
            overview["columns"] = list(data.column_names) if hasattr(data, "column_names") else []

        # Missing data
        for field in ["images", "problem", "answer", "proID"]:
            if field not in (data.column_names if hasattr(data, "column_names") else []):
                continue
            result = check_missing(data, field)
            if field not in overview["missing_data"]:
                overview["missing_data"][field] = result
            else:
                # Merge counts
                for k in ["missing", "null", "empty", "invalid", "valid"]:
                    overview["missing_data"][field][k] += result[k]
                overview["missing_data"][field]["total"] += result["total"]

        # Images
        img_result = check_images(data)
        if not overview["images"]:
            overview["images"] = img_result
        else:
            for k in ["total_with_images", "readable", "unreadable", "unique_hashes", "duplicate_hashes"]:
                overview["images"][k] += img_result[k]
            for k in ["size_distribution", "format_distribution"]:
                if k not in overview["images"]:
                    overview["images"][k] = {}
                for kk, vv in img_result[k].items():
                    overview["images"][k][kk] = overview["images"][k].get(kk, 0) + vv

        # CDL
        cdl_results = []
        for row in data:
            answer = row.get("answer") if isinstance(row, dict) else getattr(row, "answer", "")
            r = check_cdl(answer)
            cdl_results.append(r)
            all_cdl_results.append(r)

        overview["cdl"]["total"] += len(cdl_results)
        overview["cdl"]["has_consCDL"] += sum(1 for r in cdl_results if r["has_consCDL"])
        overview["cdl"]["has_imgCDL"] += sum(1 for r in cdl_results if r["has_imgCDL"])
        overview["cdl"]["has_textCDL"] += sum(1 for r in cdl_results if r["has_textCDL"])
        overview["cdl"]["has_all_three"] += sum(1 for r in cdl_results if r["has_consCDL"] and r["has_imgCDL"] and r["has_textCDL"])
        overview["cdl"]["parse_errors"] += sum(1 for r in cdl_results if not r["parse_ok"])

        # Problem
        prob_result = check_problems(data)
        if not overview["problem"]:
            overview["problem"] = prob_result
        else:
            # Merge
            for k in ["min_length", "max_length", "total_with_problem", "contains_image_tag", "empty"]:
                if k in ("min_length",):
                    overview["problem"][k] = min(overview["problem"][k], prob_result[k])
                elif k in ("max_length",):
                    overview["problem"][k] = max(overview["problem"][k], prob_result[k])
                else:
                    overview["problem"][k] += prob_result[k]
            # Recalculate avg
            total_len = overview["problem"].get("_total_len", 0) + sum(len(str(r.get("problem", ""))) for r in data)
            total_count = overview["problem"].get("_total_count", 0) + prob_result["total_with_problem"]
            overview["problem"]["_total_len"] = total_len
            overview["problem"]["_total_count"] = total_count
            overview["problem"]["avg_length"] = total_len // total_count if total_count > 0 else 0

        # IDs and duplicates
        id_result = check_ids_and_duplicates(data)
        overview["splits"][split_name] = {
            "count": len(data),
            "missing_ids": id_result["missing_ids"],
            "unique_ids": id_result["unique_ids"],
            "duplicate_ids": id_result["duplicate_ids"],
            "exact_duplicate_problems": id_result["exact_duplicate_problems"],
        }

        # Collect all samples for cross-split dedup
        for row in data:
            all_samples.append(row)

        overview["total_samples"] += len(data)

    # Cross-split duplicate check
    cross_split_ids = {}
    for split_name in splits:
        data = dataset[split_name]
        for row in data:
            rid = str(row.get("proID") if isinstance(row, dict) else getattr(row, "proID", ""))
            if rid not in cross_split_ids:
                cross_split_ids[rid] = []
            cross_split_ids[rid].append(split_name)

    cross_dup = {k: v for k, v in cross_split_ids.items() if len(v) > 1}
    overview["ids"] = {
        "total": overview["total_samples"],
        "missing_ids": sum(s.get("missing_ids", 0) for s in overview["splits"].values()),
        "unique_ids": len(cross_split_ids),
        "duplicate_ids_within_split": sum(s.get("duplicate_ids", 0) for s in overview["splits"].values()),
        "duplicate_ids_between_splits": len(cross_dup),
        "cross_split_duplicate_details": {k: v for k, v in list(cross_dup.items())[:10]},
    }

    # Clean up temp keys
    overview["problem"].pop("_total_len", None)
    overview["problem"].pop("_total_count", None)

    # Duplicates summary
    overview["duplicates"] = {
        "exact_duplicate_problems": sum(s.get("exact_duplicate_problems", 0) for s in overview["splits"].values()),
        "duplicate_problem_count": sum(s.get("duplicate_problem_count", 0) for s in overview["splits"].values()),
    }

    # Sample inspection (20 samples)
    sample_inspection = []
    for idx in range(min(20, len(all_samples))):
        row = all_samples[idx]
        problem = row.get("problem") if isinstance(row, dict) else getattr(row, "problem", "")
        answer = row.get("answer") if isinstance(row, dict) else getattr(row, "answer", "")
        sample_inspection.append({
            "index": idx,
            "proID": row.get("proID") if isinstance(row, dict) else getattr(row, "proID", ""),
            "problem": str(problem)[:500],
            "answer": str(answer)[:500],
            "has_image": bool(row.get("images") if isinstance(row, dict) else getattr(row, "images", None)),
        })

    # Write reports
    # 1. JSON overview
    with open(REPORTS_DIR / "01_dataset_overview.json", "w", encoding="utf-8") as f:
        json.dump(overview, f, ensure_ascii=False, indent=2)
    logger.info(f"Saved: {REPORTS_DIR / '01_dataset_overview.json'}")

    # 2. Sample inspection
    with open(REPORTS_DIR / "sample_inspection.json", "w", encoding="utf-8") as f:
        json.dump(sample_inspection, f, ensure_ascii=False, indent=2)
    logger.info(f"Saved: {REPORTS_DIR / 'sample_inspection.json'}")

    # 3. Text report
    with open(REPORTS_DIR / "01_dataset_overview.txt", "w", encoding="utf-8") as f:
        f.write("=" * 60 + "\n")
        f.write("FORMALGEO7K DATASET OVERVIEW REPORT\n")
        f.write("=" * 60 + "\n\n")
        f.write(f"Dataset path: {DATASET_PATH}\n")
        f.write(f"Total samples: {overview['total_samples']}\n")
        f.write(f"Splits: {overview['splits']}\n\n")
        f.write(f"Columns: {overview['columns']}\n\n")
        f.write("Missing data:\n")
        for field, info in overview["missing_data"].items():
            f.write(f"  {field}: {info}\n")
        f.write("\nImages:\n")
        for k, v in overview["images"].items():
            f.write(f"  {k}: {v}\n")
        f.write("\nCDL:\n")
        for k, v in overview["cdl"].items():
            f.write(f"  {k}: {v}\n")
        f.write("\nProblem:\n")
        for k, v in overview["problem"].items():
            if k != "samples":
                f.write(f"  {k}: {v}\n")
        f.write("\nIDs:\n")
        for k, v in overview["ids"].items():
            if k != "cross_split_duplicate_details":
                f.write(f"  {k}: {v}\n")
        f.write("\nDuplicates:\n")
        for k, v in overview["duplicates"].items():
            f.write(f"  {k}: {v}\n")

    logger.info(f"Saved: {REPORTS_DIR / '01_dataset_overview.txt'}")

    # Print summary
    print("\n" + "=" * 60)
    print("SUMMARY")
    print("=" * 60)
    print(f"Total samples: {overview['total_samples']}")
    print(f"Splits: {overview['splits']}")
    print(f"Missing data: {overview['missing_data']}")
    print(f"Images: readable={overview['images']['readable']}, unreadable={overview['images']['unreadable']}, dup={overview['images']['duplicate_hashes']}")
    print(f"CDL: cons={overview['cdl']['has_consCDL']}, img={overview['cdl']['has_imgCDL']}, text={overview['cdl']['has_textCDL']}, all3={overview['cdl']['has_all_three']}, parse_errors={overview['cdl']['parse_errors']}")
    print(f"Problem: min={overview['problem']['min_length']}, max={overview['problem']['max_length']}, avg={overview['problem']['avg_length']}, empty={overview['problem']['empty']}, has_image_tag={overview['problem']['contains_image_tag']}")
    print(f"IDs: missing={overview['ids']['missing_ids']}, unique={overview['ids']['unique_ids']}, dup_within={overview['ids']['duplicate_ids_within_split']}, dup_between={overview['ids']['duplicate_ids_between_splits']}")
    print(f"Duplicates: exact={overview['duplicates']['exact_duplicate_problems']}, count={overview['duplicates']['duplicate_problem_count']}")
    print(f"\nReports saved to: {REPORTS_DIR}")


if __name__ == "__main__":
    main()
