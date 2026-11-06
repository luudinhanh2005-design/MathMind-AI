"""Probe lexical + cosine ranking cho một câu hỏi (dùng để tinh chỉnh retrieval)."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from config import setup_utf8
from retrieval import Retriever, lexical_similarity


def main() -> None:
    setup_utf8()
    query = sys.argv[1] if len(sys.argv) > 1 else "Tính diện tích hình tròn bán kính 5"
    retriever = Retriever()
    retriever._load()

    vector = retriever._model.encode(
        [query], normalize_embeddings=True, convert_to_numpy=True
    ).astype("float32")
    scores, indices = retriever._index.search(vector, len(retriever._documents))

    rows = []
    for rank, (cosine, idx) in enumerate(zip(scores[0], indices[0]), start=1):
        doc = retriever._documents[int(idx)]
        lexical = lexical_similarity(query, doc["problem"])
        rows.append((float(cosine), lexical, rank, int(idx), doc["problem"]))

    print(f"QUERY: {query}\n")
    print("TOP COMBINED (cos + 0.15*lex):")
    for cosine, lexical, rank, _, problem in sorted(
        rows, key=lambda row: row[0] + 0.15 * row[1], reverse=True
    )[:10]:
        print(f"  cos={cosine:.3f} lex={lexical:.2f} rank={rank:4d} | {problem[:110]}")

    print("\nTOP LEXICAL:")
    for cosine, lexical, rank, _, problem in sorted(
        rows, key=lambda row: row[1], reverse=True
    )[:10]:
        print(f"  lex={lexical:.2f} cos={cosine:.3f} rank={rank:4d} | {problem[:110]}")


if __name__ == "__main__":
    main()
