"""Tải và chuẩn bị dataset 5CD-AI/Viet-Geometry-VQA.

LƯU Ý: Đây là dataset gated. Bạn phải đăng ký và được duyệt trên Hugging Face
trước khi tải được. Hướng dẫn:
1. Truy cập https://huggingface.co/datasets/5CD-AI/Viet-Geometry-VQA
2. Nhấn nút "Access repository" hoặc "Request access"
3. Đăng nhập Hugging Face và chờ owner duyệt (thường vài giờ đến vài ngày)
4. Sau khi được duyệt, tạo token tại https://huggingface.co/settings/tokens
5. Đặt token vào biến môi trường HF_TOKEN hoặc chạy `huggingface-cli login`

Chạy:
    python download_viet_geo_vqa.py
    python download_viet_geo_vqa.py --hf-token your_hf_token
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

import pandas as pd
from huggingface_hub import hf_hub_download, login

from config import (
    PROCESSED_DIR,
    ensure_dirs,
    setup_utf8,
)

REPO_ID = "5CD-AI/Viet-Geometry-VQA"
PARQUET_FILES = [
    "data/train-00000-of-00002.parquet",
    "data/train-00001-of-00002.parquet",
]


def download_parquet_files(token: str | None = None) -> list[Path]:
    """Tải các file parquet từ Hugging Face Hub."""
    if token:
        login(token=token, add_to_git_credential=False)

    ensure_dirs()
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)

    downloaded: list[Path] = []
    for filename in PARQUET_FILES:
        dest = PROCESSED_DIR / filename.replace("/", "_")
        if dest.exists():
            print(f"Đã có file: {dest.name}")
            downloaded.append(dest)
            continue

        print(f"Đang tải {filename} ...")
        try:
            cached_path = hf_hub_download(
                repo_id=REPO_ID,
                filename=filename,
                repo_type="dataset",
                token=token,
            )
            # Copy sang thư mục processed với tên gộp (tránh trùng tên thư mục con)
            import shutil

            shutil.copy2(cached_path, dest)
            downloaded.append(dest)
            print(f"  -> {dest}")
        except Exception as error:  # noqa: BLE001
            print(f"  LỖI tải {filename}: {error}")
            print("  Hãy kiểm tra HF_TOKEN và quyền truy cập dataset gated.")

    return downloaded


def load_conversations(paths: list[Path]) -> pd.DataFrame:
    """Đọc các file parquet và chuẩn hóa thành DataFrame."""
    frames: list[pd.DataFrame] = []
    for path in paths:
        df = pd.read_parquet(path)
        print(f"{path.name}: {len(df)} mẫu, cột: {df.columns.tolist()}")
        frames.append(df)
    return pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()


def extract_qa_pairs(df: pd.DataFrame) -> pd.DataFrame:
    """Trích xuất cặp câu hỏi / đáp án từ cột conversations.

    Mỗi mẫu trong Viet-Geometry-VQA có:
        - id: int
        - image: bytes hoặc PIL Image
        - description: str (mô tả hình ảnh)
        - conversations: list[dict(role, content)] - hội thoại question/answer
    """
    records: list[dict] = []

    for _, row in df.iterrows():
        convs = row.get("conversations", [])
        if isinstance(convs, str):
            try:
                convs = json.loads(convs)
            except json.JSONDecodeError:
                convs = []

        questions = [
            c.get("content", "")
            for c in convs
            if isinstance(c, dict) and c.get("role") in ("user", "human")
        ]
        answers = [
            c.get("content", "")
            for c in convs
            if isinstance(c, dict) and c.get("role") in ("assistant", "model", "gpt")
        ]

        if not questions or not answers:
            continue

        # Nối nhiều turn lại với nhau (nếu có)
        question = "\n".join(questions).strip()
        answer = "\n".join(answers).strip()

        # Lấy hình ảnh nếu có (lưu ra file để dùng sau này)
        image = row.get("image")
        image_path = ""
        if image is not None:
            try:
                from PIL import Image as PILImage

                img = PILImage.open(image) if hasattr(image, "read") else image
                if not isinstance(img, PILImage.Image):
                    img = PILImage.Image.open(img)  # type: ignore[attr-defined]
                safe_id = re.sub(r"[^0-9a-zA-Z_-]+", "_", str(row.get("id", "unk")))
                image_path = PROCESSED_DIR / f"viet_geo_{safe_id}.png"
                if not image_path.exists():
                    img.convert("RGB").save(image_path)
                image_path = str(image_path)
            except Exception:  # noqa: BLE001
                image_path = ""

        records.append(
            {
                "id": str(row.get("id", "")),
                "question_vi": question,
                "solution_vi": answer,
                "description": str(row.get("description", "")),
                "image_path": image_path,
                "source": "Viet-Geometry-VQA",
            }
        )

    return pd.DataFrame(records)


def save_to_csv(df: pd.DataFrame, output_name: str = "viet_geo_vqa.csv") -> Path:
    """Lưu DataFrame ra CSV đã làm sạch."""
    output = PROCESSED_DIR / output_name
    df.to_csv(output, index=False, encoding="utf-8-sig")
    print(f"\nĐã lưu {len(df)} mẫu -> {output}")
    print("Các cột:", df.columns.tolist())
    return output


def main() -> None:
    setup_utf8()
    parser = argparse.ArgumentParser(description="Tải Viet-Geometry-VQA từ Hugging Face")
    parser.add_argument(
        "--hf-token", type=str, default=None, help="Hugging Face access token"
    )
    parser.add_argument(
        "--output", type=str, default="viet_geo_vqa.csv", help="Tên file CSV đầu ra"
    )
    args = parser.parse_args()

    paths = download_parquet_files(token=args.hf_token)
    if not paths:
        print("Không tải được file nào. Dừng lại.")
        return

    df = load_conversations(paths)
    if df.empty:
        print("DataFrame rỗng sau khi đọc parquet.")
        return

    qa_df = extract_qa_pairs(df)
    if qa_df.empty:
        print("Không trích xuất được cặp Q&A. Kiểm tra cấu trúc conversations.")
        return

    save_to_csv(qa_df, args.output)


if __name__ == "__main__":
    main()
