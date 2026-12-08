# -*- coding: utf-8 -*-
"""Chuẩn bị 3 Kaggle Dataset để chạy notebook train.

Tạo D:\\MathMind-AI\\kaggle_upload\\{viet-geometry-vqa, v1-adapter, v1-sft}
(mỗi thư mục có dataset-metadata.json) rồi in lệnh upload.

Chạy: python tools/prepare_kaggle_upload.py
"""
import json
import os
import shutil
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
STAGE = REPO / "kaggle_upload"

def _kaggle_username() -> str:
    """Lay username tu env hoac ~/.kaggle/kaggle.json."""
    env = os.environ.get("KAGGLE_USERNAME")
    if env:
        return env
    cfg = Path.home() / ".kaggle" / "kaggle.json"
    if cfg.exists():
        return json.loads(cfg.read_text(encoding="utf-8"))["username"]
    return "YOUR_KAGGLE_USERNAME"


OWNER = _kaggle_username()


def link_or_copy(src: Path, dst: Path) -> None:
    """Hardlink nếu cùng ổ (không tốn thêm dung lượng), nếu không thì copy."""
    if dst.exists():
        return
    dst.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.link(src, dst)
    except OSError:
        shutil.copy2(src, dst)


def write_meta(folder: Path, slug: str, title: str, description: str) -> None:
    meta = {
        "title": title,
        "id": f"{OWNER}/{slug}",
        "licenses": [{"name": "CC0-1.0"}],
        "description": description,
    }
    (folder / "dataset-metadata.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8"
    )


def main() -> int:
    # 1) Viet-Geometry-VQA (save_to_disk: dataset_dict.json + train/*.arrow)
    ds_src = REPO / "datasets" / "Viet-Geometry-VQA"
    ds_dst = STAGE / "viet-geometry-vqa"
    if not ds_src.exists():
        print("THIEU:", ds_src)
        return 1
    for f in ds_src.rglob("*"):
        if f.is_file():
            link_or_copy(f, ds_dst / f.relative_to(ds_src))
    write_meta(ds_dst, "mathmind-viet-geometry-vqa", "MathMind Viet-Geometry-VQA",
               "Ban sao save_to_disk cua 5CD-AI/Viet-Geometry-VQA de dung lam Kaggle Input.")

    # 2) Adapter V1 (bo file gguf - khong can cho train)
    ad_src = REPO / "models" / "qwen3_4b_math_final"
    ad_dst = STAGE / "v1-adapter" / "qwen3_4b_math_final"
    if not ad_src.exists():
        print("THIEU:", ad_src)
        return 1
    keep = {"adapter_config.json", "adapter_model.safetensors",
            "chat_template.jinja", "tokenizer.json", "tokenizer_config.json", "README.md"}
    for f in ad_src.iterdir():
        if f.is_file() and f.name in keep:
            link_or_copy(f, ad_dst / f.name)
    write_meta(STAGE / "v1-adapter", "mathmind-qwen3-4b-adapter-v1",
               "MathMind Qwen3-4B LoRA adapter V1",
               "Adapter LoRA checkpoint-1730 de train tiep (continued QLoRA).")

    # 3) SFT V1 de tron replay
    sft_src = REPO / "data" / "processed" / "sft" / "train.jsonl"
    sft_dst = STAGE / "v1-sft"
    if not sft_src.exists():
        print("THIEU:", sft_src)
        return 1
    link_or_copy(sft_src, sft_dst / "train.jsonl")
    write_meta(sft_dst, "mathmind-sft-v1-train", "MathMind SFT V1 train (13k)",
               "Tap SFT V1 (messages) dung de tron replay, chong quen kien thuc.")

    print("\nDa chuan bi:")
    for d in ("viet-geometry-vqa", "v1-adapter", "v1-sft"):
        p = STAGE / d
        n = sum(1 for f in p.rglob("*") if f.is_file())
        mb = sum(f.stat().st_size for f in p.rglob("*") if f.is_file()) / 1024**2
        print(f"  {p}  ({n} file, {mb:.1f} MB)")

    print("\nLenh upload (chay trong D:\\MathMind-AI):")
    for d in ("viet-geometry-vqa", "v1-adapter", "v1-sft"):
        print(f"  kaggle datasets create -p kaggle_upload\\{d} --dir-mode zip")
    return 0


if __name__ == "__main__":
    sys.exit(main())
