#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Filter FormalGeo7K: keep calculation problems, remove 3D and pure proofs.
Input: data/raw/formalgeo7k/
Output: data/intermediate/formalgeo7k/filtered.jsonl
"""
import os, sys, json, re
from pathlib import Path
from datasets import load_from_disk

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
DATASET_PATH = PROJECT_ROOT / "data" / "raw" / "formalgeo7k"
OUTPUT_DIR = PROJECT_ROOT / "data" / "intermediate" / "formalgeo7k"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# 3D keywords to exclude
THREE_D_KEYWORDS = ["cone", "cylinder", "sphere", "prism", "pyramid", "cube", "volume", "lateral", "surface area"]

# Calculation keywords to include
CALC_KEYWORDS = ["find the value of", "find x", "find y", "find z", "find a", "find b", "find c",
                 "find the measure of", "find perimeter", "find area", "find the length", "find ∠",
                 "find ab", "find bc", "find ac", "find cd", "find de", "find ef"]

def is_3d(problem_text):
    text = problem_text.lower()
    return any(k in text for k in THREE_D_KEYWORDS)

def is_calculation(problem_text):
    text = problem_text.lower()
    return any(k in text for k in CALC_KEYWORDS)

def extract_problem_text(problem):
    m = re.search(r"As shown in the diagram, (.+?)\. Please", problem, re.S)
    if m:
        return m.group(1).strip()
    # Fallback: remove <image> prefix and "Please provide..." suffix
    text = problem.replace("<image>", "").strip()
    text = re.sub(r"Please provide.*", "", text, flags=re.S).strip()
    return text

def main():
    ds = load_from_disk(str(DATASET_PATH))
    train = ds["train"]
    
    filtered = []
    stats = {"total": len(train), "kept": 0, "removed_3d": 0, "removed_no_calc": 0, "removed_empty": 0}
    
    for row in train:
        problem = row["problem"]
        answer = row["answer"]
        proID = row["proID"]
        
        prob_text = extract_problem_text(problem)
        
        if not prob_text or len(prob_text) < 10:
            stats["removed_empty"] += 1
            continue
        
        if is_3d(prob_text):
            stats["removed_3d"] += 1
            continue
        
        if not is_calculation(prob_text):
            stats["removed_no_calc"] += 1
            continue
        
        filtered.append({
            "proID": proID,
            "problem_en": prob_text,
            "answer_raw": answer,
            "split": "train",
        })
        stats["kept"] += 1
    
    # Save filtered
    out_path = OUTPUT_DIR / "filtered.jsonl"
    with open(out_path, "w", encoding="utf-8") as f:
        for entry in filtered:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    
    # Save stats
    stats_path = OUTPUT_DIR / "filter_stats.json"
    with open(stats_path, "w", encoding="utf-8") as f:
        json.dump(stats, f, ensure_ascii=False, indent=2)
    
    print(f"Total: {stats['total']}")
    print(f"Kept: {stats['kept']}")
    print(f"Removed (3D): {stats['removed_3d']}")
    print(f"Removed (no calc): {stats['removed_no_calc']}")
    print(f"Removed (empty): {stats['removed_empty']}")
    print(f"Saved to: {out_path}")

if __name__ == "__main__":
    main()
