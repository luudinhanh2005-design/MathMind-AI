
import json
from pathlib import Path

import faiss
import numpy as np
import pandas as pd
from sentence_transformers import SentenceTransformer

# Đường dẫn dữ liệu và nơi lưu vector database
DATA_PATH = Path("data/processed/algebra_train_multilabel_v3.csv")
DB_DIR = Path("data/vector_db")
DB_DIR.mkdir(parents=True, exist_ok=True)

# Đọc dữ liệu train
df = pd.read_csv(DATA_PATH)
df = df.dropna(subset=["problem_vi", "solution_vi"])

# Tạo nội dung tài liệu để truy xuất
documents = []

for _, row in df.iterrows():
    documents.append({
        "problem": str(row["problem_vi"]).strip(),
        "solution": str(row["solution_vi"]).strip(),
        "labels": [
            label.strip()
            for label in str(row.get("labels", "")).split(",")
            if label.strip()
        ],
        "text": (
            f"Bài toán: {str(row['problem_vi']).strip()}\n"
            f"Lời giải: {str(row['solution_vi']).strip()}"
        ),
    })

# Dùng embedding model đa ngôn ngữ
model_name = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
print(f"Đang tải embedding model: {model_name}")

model = SentenceTransformer(model_name)

texts = [doc["text"] for doc in documents]

print(f"Đang mã hóa {len(texts)} tài liệu...")
embeddings = model.encode(
    texts,
    batch_size=16,
    show_progress_bar=True,
    convert_to_numpy=True,
    normalize_embeddings=True,
).astype("float32")

# Tạo FAISS index dùng cosine similarity
index = faiss.IndexFlatIP(embeddings.shape[1])
index.add(embeddings)

# Lưu database và metadata
faiss.write_index(index, str(DB_DIR / "algebra.index"))

with open(DB_DIR / "documents.json", "w", encoding="utf-8") as f:
    json.dump(documents, f, ensure_ascii=False, indent=2)

with open(DB_DIR / "config.json", "w", encoding="utf-8") as f:
    json.dump({
        "model_name": model_name,
        "num_documents": len(documents),
        "embedding_dimension": int(embeddings.shape[1]),
    }, f, ensure_ascii=False, indent=2)

print("\nHoàn tất xây dựng vector database!")
print("Số tài liệu:", index.ntotal)
print("Kích thước vector:", embeddings.shape[1])
print("Đã lưu tại:", DB_DIR)
