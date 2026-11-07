from dataclasses import dataclass, field

from rag_pipeline import RAGPipeline
from retrieval import Document


@dataclass
class FakeResult:
    text: str
    provider: str = "fake"
    model: str = "fake-model"
    cached: bool = False
    attempts: list = field(default_factory=list)


class FakeRetriever:
    def __init__(self, documents):
        self.documents = documents
        self.calls = []

    def retrieve(self, question, top_k=4, min_score=None):
        self.calls.append((question, top_k, min_score))
        return self.documents


def test_pipeline_with_context():
    docs = [
        Document(
            id=1,
            problem="Giải x + 1 = 2",
            solution=r"x = \boxed{1}",
            labels=["equation"],
            score=0.8,
            cosine_score=0.7,
        )
    ]
    captured = {}

    def fake_generator(messages, **kwargs):
        captured["messages"] = messages
        captured["kwargs"] = kwargs
        return FakeResult(text=r"Ta có x = 1. Đáp án \boxed{1}")

    pipeline = RAGPipeline(retriever=FakeRetriever(docs), generator=fake_generator)
    result = pipeline.answer("Giải x + 1 = 2", top_k=2)

    assert result.final_answer == "1"
    assert result.used_rag is True
    assert result.sources[0].id == 1
    assert "Giải x + 1 = 2" in captured["messages"][1]["content"]
    assert captured["kwargs"]["providers"] is None


def test_pipeline_without_context():
    retriever = FakeRetriever([])

    def fake_generator(messages, **kwargs):
        return FakeResult(text=r"Đáp án \boxed{2}")

    pipeline = RAGPipeline(retriever=retriever, generator=fake_generator)
    result = pipeline.answer("Câu hỏi mới", use_rag=False)

    assert result.used_rag is False
    assert result.sources == []
    assert retriever.calls == []


def test_pipeline_requires_question():
    pipeline = RAGPipeline(retriever=FakeRetriever([]), generator=lambda *a, **k: None)
    try:
        pipeline.answer("   ")
    except ValueError:
        return
    raise AssertionError("Phải raise ValueError với câu hỏi rỗng")


def test_pipeline_verifies_without_name_error():
    """Regression: pipeline từng NameError vì thiếu import VERIFY_MODE."""
    retriever = FakeRetriever([])

    def fake_generator(messages, **kwargs):
        return FakeResult(text=r"Ta có x = 1. Đáp án \boxed{1}")

    pipeline = RAGPipeline(retriever=retriever, generator=fake_generator)
    result = pipeline.answer("Giải phương trình x + 1 = 2", use_rag=False)

    assert result.verification is not None
    assert result.verification.status == "verified"
    assert result.verification.retried is False


def test_pipeline_retries_once_when_verification_fails():
    calls = []

    def fake_generator(messages, **kwargs):
        calls.append(messages)
        if len(calls) == 1:
            return FakeResult(text=r"Lời giải sai. \boxed{5}")
        return FakeResult(text=r"Lời giải đúng. \boxed{1}")

    pipeline = RAGPipeline(retriever=FakeRetriever([]), generator=fake_generator)
    result = pipeline.answer("Giải phương trình x + 1 = 2", use_rag=False)

    assert len(calls) == 2
    assert result.final_answer == "1"
    assert result.verification.status == "verified"
    assert result.verification.retried is True


def test_pipeline_does_not_retry_twice():
    calls = []

    def fake_generator(messages, **kwargs):
        calls.append(messages)
        return FakeResult(text=r"Vẫn sai. \boxed{6}")

    pipeline = RAGPipeline(retriever=FakeRetriever([]), generator=fake_generator)
    result = pipeline.answer("Giải phương trình x + 1 = 2", use_rag=False)

    assert len(calls) == 2
    assert result.verification.status == "failed"
    assert result.verification.retried is True


def test_pipeline_repair_prompt_contains_reason():
    calls = []

    def fake_generator(messages, **kwargs):
        calls.append(messages)
        if len(calls) == 1:
            return FakeResult(text=r"\boxed{5}")
        return FakeResult(text=r"\boxed{1}")

    pipeline = RAGPipeline(retriever=FakeRetriever([]), generator=fake_generator)
    pipeline.answer("Giải phương trình x + 1 = 2", use_rag=False)

    repair_prompt = calls[1][1]["content"]
    assert "Lời giải trước cần sửa" in repair_prompt
    assert "không thỏa mãn" in repair_prompt


def test_pipeline_keeps_answer_if_repair_raises():
    calls = []

    def fake_generator(messages, **kwargs):
        calls.append(messages)
        if len(calls) == 1:
            return FakeResult(text=r"\boxed{5}")
        raise RuntimeError("provider lỗi")

    pipeline = RAGPipeline(retriever=FakeRetriever([]), generator=fake_generator)
    result = pipeline.answer("Giải phương trình x + 1 = 2", use_rag=False)

    assert result.final_answer == "5"
    assert result.verification.status == "failed"
    assert result.verification.retried is True


def test_to_dict_includes_sources_and_verification():
    docs = [
        Document(
            id=7,
            problem="Giải x + 1 = 2",
            solution=r"x = \boxed{1}",
            labels=["equation"],
            score=0.8,
            cosine_score=0.7,
        )
    ]

    def fake_generator(messages, **kwargs):
        return FakeResult(text=r"\boxed{1}")

    pipeline = RAGPipeline(retriever=FakeRetriever(docs), generator=fake_generator)
    payload = pipeline.answer("Giải x + 1 = 2", top_k=2).to_dict()

    assert payload["sources"][0]["id"] == 7
    assert payload["sources"][0]["solution_excerpt"] == r"x = \boxed{1}"
    assert payload["verification"]["status"] == "verified"
    assert payload["verification"]["retried"] is False
