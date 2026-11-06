
import json
import faiss
import numpy as np
from pathlib import Path
from sentence_transformers import SentenceTransformer

DB_DIR = Path("data/vector_db")

# Tải model và database
with open(DB_DIR / "config.json", encoding="utf-8") as f:
    config = json.load(f)

with open(DB_DIR / "documents.json", encoding="utf-8") as f:
    documents = json.load(f)

model = SentenceTransformer(config["model_name"])
index = faiss.read_index(str(DB_DIR / "algebra.index"))

def search(query, top_k=5):
    query_vector = model.encode(
        [query],
        normalize_embeddings=True,
        convert_to_numpy=True
    ).astype("float32")

    scores, indices = index.search(query_vector, top_k)

    for rank, (score, idx) in enumerate(
        zip(scores[0], indices[0]), start=1
    ):
        if idx == -1:
            continue

        doc = documents[idx]

        print(f"\n===== TOP {rank} =====")
        print(f"Điểm tương đồng: {score:.4f}")
        print("Đề bài:", doc["problem"])
        print("Lời giải:", doc["solution"][:500])

if __name__ == "__main__":
    while True:
        query = input("\nNhập bài toán (exit để thoát): ")

        if query.lower() == "exit":
            break

        search(query)
