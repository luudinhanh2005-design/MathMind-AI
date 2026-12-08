# -*- coding: utf-8 -*-
"""Test các cell dữ liệu của notebook Kaggle trên máy local (không cần GPU).

Giả lập /kaggle/input bằng junction + copy, rồi exec cell 'env','find','data','split'.
Chạy: python tools/test_kaggle_notebook_cells.py
"""
import json
import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
NB = REPO / "tools" / "kaggle_train_viet_geometry_vqa.ipynb"
SIM = Path(os.environ.get("TEMP", ".")) / "opencode" / "kaggle_sim"
INPUT = SIM / "input"


def mklink_junction(link: Path, target: Path):
    if link.exists():
        return
    link.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(target)],
                   check=True, capture_output=True)


def main() -> int:
    mklink_junction(INPUT / "viet-geometry-vqa", REPO / "datasets" / "Viet-Geometry-VQA")
    mklink_junction(INPUT / "v1-adapter", REPO / "models" / "qwen3_4b_math_final")
    sft_dir = INPUT / "v1-sft"
    sft_dir.mkdir(parents=True, exist_ok=True)
    dst = sft_dir / "train.jsonl"
    if not dst.exists():
        dst.write_bytes((REPO / "data" / "processed" / "sft" / "train.jsonl").read_bytes())

    os.environ["KAGGLE_INPUT"] = str(INPUT)

    nb = json.loads(NB.read_text(encoding="utf-8"))
    cells = {c["id"]: "".join(c["source"]) for c in nb["cells"] if c["cell_type"] == "code"}

    work = SIM / "work"
    work.mkdir(parents=True, exist_ok=True)
    os.chdir(work)

    ns = {"__name__": "__main__"}
    for cid in ("env", "find", "data", "split"):
        print(f"\n{'=' * 70}\n### EXEC CELL: {cid}\n{'=' * 70}")
        exec(compile(cells[cid], cid, "exec"), ns)

    out = Path(ns["OUT"])
    for name in ("geometry_sft.jsonl", "train.jsonl", "val.jsonl"):
        p = out / "data" / name
        n = sum(1 for _ in p.open(encoding="utf-8"))
        print(f"CHECK {name}: {n} dong, {p.stat().st_size/1024**2:.2f} MB")

    print("\nTAT CA CELL DU LIEU: PASS")
    return 0


if __name__ == "__main__":
    sys.exit(main())
