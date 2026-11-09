import pytest

from config import DOCUMENTS_PATH, INDEX_PATH
from retrieval import Document, Retriever, _normalize_text, lexical_similarity

# Các test dưới đây cần FAISS index + model embedding thật (không có trong CI).
requires_index = pytest.mark.skipif(
    not (INDEX_PATH.exists() and DOCUMENTS_PATH.exists()),
    reason="cần FAISS index và documents cục bộ",
)


def test_normalize_text():
    assert _normalize_text("  Giải   PT  ") == "giải pt"


def test_dedupe_keeps_first():
    docs = [
        Document(1, "Giải  phương trình x=1", "a", score=0.9),
        Document(2, "giải phương trình x=1", "b", score=0.8),
        Document(3, "Bài khác", "c", score=0.7),
    ]
    result = Retriever._dedupe(docs)
    assert [d.id for d in result] == [1, 3]


def test_format_context():
    docs = [Document(1, "Đề A", "Lời giải A" * 100, ["equation"], score=0.9)]
    text = Retriever.format_context(docs, max_solution_chars=50)
    assert "[1] Đề: Đề A" in text
    assert "..." in text


def test_format_context_shows_final_answer_and_meta():
    docs = [
        Document(
            1,
            "Giải x + 1 = 2",
            r"Ta có x = 1. Vậy \boxed{1}.",
            ["linear_equation"],
            score=0.9,
            type="Algebra",
            level="Level 1",
        )
    ]
    text = Retriever.format_context(docs)
    assert "[1] Đề (Algebra/Level 1): Giải x + 1 = 2" in text
    assert "Đáp án cuối: 1" in text


def test_lexical_similarity_prefers_matching_topic():
    query = "Tính diện tích hình tròn bán kính 5"
    circle = "Diện tích của hình tròn có bán kính 5 là bao nhiêu?"
    unrelated = "Tính tổng của cấp số nhân vô hạn."
    assert lexical_similarity(query, circle) > lexical_similarity(query, unrelated)
    assert lexical_similarity(query, unrelated) < 0.3


def test_lexical_similarity_empty():
    assert lexical_similarity("", "bất kỳ") == 0.0
    assert lexical_similarity("của và là", "bất kỳ") == 0.0


@requires_index
def test_retrieve_empty_query():
    retriever = Retriever()
    assert retriever.retrieve("   ") == []


@requires_index
def test_retrieve_basic():
    retriever = Retriever()
    docs = retriever.retrieve("Giải phương trình x^2 - 5x + 6 = 0", top_k=3)
    assert len(docs) <= 3
    assert len(docs) > 0
    scores = [d.score for d in docs]
    assert scores == sorted(scores, reverse=True)
    assert all(d.cosine_score >= 0.0 for d in docs)
