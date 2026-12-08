"""Test Hybrid RAG: BM25 + RRF."""

from __future__ import annotations

from ai_engine.rag.bm25 import BM25Index, tokenize
from ai_engine.rag.fusion import fuse, normalize


def test_tokenize_keeps_math_terms():
    tokens = tokenize("Tính đạo hàm của x^2 + 3x")
    assert "x" in tokens
    assert "^" in tokens
    assert "2" in tokens


def test_bm25_ranks_matching_document_first():
    index = BM25Index(
        [
            "diện tích hình tròn bán kính r",
            "phương trình bậc hai và nghiệm",
            "tính đạo hàm của hàm số mũ",
        ]
    )
    hits = index.search("diện tích hình tròn", top_k=3)
    assert hits
    assert hits[0][0] == 0


def test_bm25_empty_corpus():
    index = BM25Index([])
    assert index.search("bất kỳ", top_k=5) == []


def test_fuse_combines_rankings():
    fused = fuse([[1, 2, 3], [2, 1, 4]], k=60)
    order = [doc_id for doc_id, _ in fused]
    assert order[0] in (1, 2)
    assert set(order) == {1, 2, 3, 4}


def test_fuse_respects_weights():
    fused = fuse([[1, 2], [3, 4]], k=10, weights={0: 1.0, 1: 0.0})
    order = [doc_id for doc_id, _ in fused]
    assert order[:2] == [1, 2]


def test_normalize_scales_to_one():
    result = normalize({1: 4.0, 2: 2.0})
    assert result[1] == 1.0
    assert result[2] == 0.5
    assert normalize({}) == {}
