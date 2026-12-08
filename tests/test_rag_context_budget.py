"""Regression: RAG context must fit the local model's token budget.

16 hard-question documents at the per-document cap overflowed a 4K llama.cpp
slot; the local call failed with HTTP 400 and the pipeline silently returned
retrieval-only text.  The context fitter trims lowest-ranked whole documents.
"""

from rag_pipeline import _fit_documents_to_context
from retrieval import Document


def _docs(count: int, solution_len: int = 500) -> list[Document]:
    return [
        Document(
            id=index,
            problem=f"Bai toan so {index}",
            solution="x " * (solution_len // 2),
            score=1.0 - index * 0.01,
            cosine_score=0.9 - index * 0.01,
        )
        for index in range(1, count + 1)
    ]


def test_context_fitter_drops_lowest_ranked_documents():
    documents, context = _fit_documents_to_context(
        _docs(12), max_total_chars=1200, max_solution_chars=600
    )
    assert documents, "must keep at least one document"
    assert len(documents) < 12
    assert len(context) <= 1200
    assert [doc.id for doc in documents] == list(range(1, len(documents) + 1))


def test_context_fitter_empty_input():
    documents, context = _fit_documents_to_context([], 1200, 600)
    assert documents == []
    assert context == ""
