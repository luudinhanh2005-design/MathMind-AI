from dataclasses import dataclass, field

import pytest

import rag_pipeline
import router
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


def test_pipeline_retries_once_when_verification_fails(monkeypatch):
    monkeypatch.setattr(rag_pipeline, "SOLVER_FIRST_ENABLED", False)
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


def test_pipeline_does_not_retry_twice(monkeypatch):
    monkeypatch.setattr(rag_pipeline, "SOLVER_FIRST_ENABLED", False)
    calls = []

    def fake_generator(messages, **kwargs):
        calls.append(messages)
        return FakeResult(text=r"Vẫn sai. \boxed{6}")

    pipeline = RAGPipeline(retriever=FakeRetriever([]), generator=fake_generator)
    result = pipeline.answer("Giải phương trình x + 1 = 2", use_rag=False)

    assert len(calls) == 2
    assert result.verification.status == "failed"
    assert result.verification.retried is True


def test_pipeline_repair_prompt_contains_reason(monkeypatch):
    monkeypatch.setattr(rag_pipeline, "SOLVER_FIRST_ENABLED", False)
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


def test_pipeline_keeps_answer_if_repair_raises(monkeypatch):
    monkeypatch.setattr(rag_pipeline, "SOLVER_FIRST_ENABLED", False)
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
    assert payload["difficulty"] in {"easy", "hard"}


def test_hard_question_gets_double_context_capped():
    retriever = FakeRetriever([])

    def fake_generator(messages, **kwargs):
        return FakeResult(text=r"\boxed{1}")

    pipeline = RAGPipeline(retriever=retriever, generator=fake_generator)
    pipeline.answer("Giải bất phương trình x^2 - 5x + 6 > 0", top_k=4)
    pipeline.answer("Giải bất phương trình x^2 - 5x + 6 > 0", top_k=100)

    assert retriever.calls[0][1] == 8
    assert retriever.calls[1][1] == rag_pipeline.TOP_K_MAX


def test_easy_question_keeps_top_k():
    retriever = FakeRetriever([])

    def fake_generator(messages, **kwargs):
        return FakeResult(text=r"\boxed{5}")

    pipeline = RAGPipeline(retriever=retriever, generator=fake_generator)
    pipeline.answer("Tính 2 + 3", top_k=3)

    assert retriever.calls[0][1] == 3


def test_hard_question_uses_hard_providers_when_configured(monkeypatch):
    monkeypatch.setattr(rag_pipeline, "HARD_PROVIDERS", ["groq", "ollama"])
    captured = []

    def fake_generator(messages, **kwargs):
        captured.append(kwargs)
        return FakeResult(text=r"\boxed{1}")

    pipeline = RAGPipeline(retriever=FakeRetriever([]), generator=fake_generator)
    pipeline.answer("Giải bất phương trình x^2 - 5x + 6 > 0")
    pipeline.answer("Tính 2 + 3")

    assert captured[0]["providers"] == ["groq", "ollama"]
    assert captured[1]["providers"] is None


def test_explicit_providers_win_over_hard_providers(monkeypatch):
    monkeypatch.setattr(rag_pipeline, "HARD_PROVIDERS", ["groq"])
    captured = []

    def fake_generator(messages, **kwargs):
        captured.append(kwargs)
        return FakeResult(text=r"\boxed{1}")

    pipeline = RAGPipeline(retriever=FakeRetriever([]), generator=fake_generator)
    pipeline.answer(
        "Giải bất phương trình x^2 - 5x + 6 > 0", providers=["ollama"]
    )

    assert captured[0]["providers"] == ["ollama"]


def test_reasoning_effort_only_sent_for_hard(monkeypatch):
    monkeypatch.setattr(rag_pipeline, "REASONING_EFFORT", "")
    monkeypatch.setattr(rag_pipeline, "REASONING_EFFORT_HARD", "high")
    captured = []

    def fake_generator(messages, **kwargs):
        captured.append(kwargs)
        return FakeResult(text=r"\boxed{1}")

    pipeline = RAGPipeline(retriever=FakeRetriever([]), generator=fake_generator)
    pipeline.answer("Giải bất phương trình x^2 - 5x + 6 > 0")
    pipeline.answer("Tính 2 + 3")

    assert captured[0]["reasoning_effort"] == "high"
    assert "reasoning_effort" not in captured[1]


def test_auto_reasoning_does_not_send_invalid_value(monkeypatch):
    monkeypatch.setattr(rag_pipeline, "REASONING_EFFORT", "")
    monkeypatch.setattr(rag_pipeline, "REASONING_EFFORT_HARD", "")
    captured = []

    def fake_generator(messages, **kwargs):
        captured.append(kwargs)
        return FakeResult(text=r"\boxed{1}")

    pipeline = RAGPipeline(retriever=FakeRetriever([]), generator=fake_generator)
    pipeline.answer("Giải bất phương trình x^2 - 5x + 6 > 0")

    assert "reasoning_effort" not in captured[0]


def test_explicit_reasoning_effort_wins(monkeypatch):
    monkeypatch.setattr(rag_pipeline, "REASONING_EFFORT", "medium")
    captured = []

    def fake_generator(messages, **kwargs):
        captured.append(kwargs)
        return FakeResult(text=r"\boxed{1}")

    pipeline = RAGPipeline(retriever=FakeRetriever([]), generator=fake_generator)
    pipeline.answer("Giải phương trình x + 1 = 2", reasoning_effort="low")

    assert captured[0]["reasoning_effort"] == "low"


def test_self_consistency_votes_for_most_common_answer(monkeypatch):
    monkeypatch.setattr(rag_pipeline, "SELF_CONSISTENCY_N", 3)
    answers = [r"\boxed{1}", r"\boxed{2}", r"\boxed{2}"]
    calls = []

    def fake_generator(messages, **kwargs):
        calls.append(messages)
        return FakeResult(text=answers[len(calls) - 1])

    pipeline = RAGPipeline(retriever=FakeRetriever([]), generator=fake_generator)
    result = pipeline.answer("Câu hỏi mới", use_rag=False, self_consistency=True)

    assert len(calls) == 3
    assert result.final_answer == "2"


def test_self_consistency_groups_equivalent_answers(monkeypatch):
    monkeypatch.setattr(rag_pipeline, "SELF_CONSISTENCY_N", 3)
    answers = [r"\boxed{\frac{1}{2}}", r"\boxed{0.5}", r"\boxed{0.7}"]
    calls = []

    def fake_generator(messages, **kwargs):
        calls.append(messages)
        return FakeResult(text=answers[len(calls) - 1])

    pipeline = RAGPipeline(retriever=FakeRetriever([]), generator=fake_generator)
    result = pipeline.answer("Câu hỏi mới", use_rag=False, self_consistency=True)

    # \frac{1}{2} và 0.5 phải được tính là cùng một đáp án.
    assert result.final_answer in {r"\frac{1}{2}", "0.5"}


def test_self_consistency_auto_hard_only(monkeypatch):
    monkeypatch.setattr(rag_pipeline, "SELF_CONSISTENCY", False)
    monkeypatch.setattr(rag_pipeline, "SELF_CONSISTENCY_AUTO_HARD", True)
    monkeypatch.setattr(rag_pipeline, "SELF_CONSISTENCY_N", 2)
    calls = []

    def fake_generator(messages, **kwargs):
        calls.append(messages)
        return FakeResult(text=r"\boxed{1}")

    pipeline = RAGPipeline(retriever=FakeRetriever([]), generator=fake_generator)
    pipeline.answer("Giải bất phương trình x^2 - 5x + 6 > 0")
    hard_calls = len(calls)
    pipeline.answer("Tính 2 + 3")

    assert hard_calls == 2
    assert len(calls) == 3


def _sample_docs():
    return [
        Document(
            id=7,
            problem="Giải x + 1 = 2",
            solution=r"x = \boxed{1}",
            labels=["equation"],
            score=0.8,
            cosine_score=0.7,
            subject="algebra",
            type="equation",
            level="Level 1",
        )
    ]


def test_retrieval_only_always_skips_generator():
    docs = _sample_docs()
    calls = []

    def fake_generator(messages, **kwargs):
        calls.append(messages)
        return FakeResult(text=r"\boxed{1}")

    pipeline = RAGPipeline(retriever=FakeRetriever(docs), generator=fake_generator)
    result = pipeline.answer("Giải x + 1 = 2", retrieval_only=True)

    assert calls == []
    assert result.provider == "retrieval"
    assert result.model == "retrieval-only"
    assert result.used_rag is True
    assert result.final_answer == ""
    assert result.verification is None
    assert "Chưa sinh được lời giải" in result.answer
    assert result.sources[0].id == 7


def test_retrieval_only_answer_without_sources():
    def fake_generator(messages, **kwargs):
        raise AssertionError("Không được gọi LLM ở chế độ always")

    pipeline = RAGPipeline(retriever=FakeRetriever([]), generator=fake_generator)
    result = pipeline.answer("Câu hỏi lạ", retrieval_only=True)

    assert result.sources == []
    assert result.used_rag is False
    assert "không tìm thấy bài tương tự" in result.answer


def test_retrieval_only_fallback_on_all_providers_failed(monkeypatch):
    monkeypatch.setattr(rag_pipeline, "RETRIEVAL_ONLY", "fallback")
    docs = _sample_docs()

    def fake_generator(messages, **kwargs):
        raise router.AllProvidersFailed(
            [{"provider": "groq", "status": "failed", "error": "429"}]
        )

    pipeline = RAGPipeline(retriever=FakeRetriever(docs), generator=fake_generator)
    result = pipeline.answer("Giải x + 1 = 2")

    assert result.provider == "retrieval"
    assert "hết quota hoặc lỗi kết nối" in result.answer
    assert result.sources[0].id == 7


def test_retrieval_only_off_re_raises(monkeypatch):
    monkeypatch.setattr(rag_pipeline, "RETRIEVAL_ONLY", "off")

    def fake_generator(messages, **kwargs):
        raise router.AllProvidersFailed(
            [{"provider": "groq", "status": "failed", "error": "429"}]
        )

    pipeline = RAGPipeline(retriever=FakeRetriever([]), generator=fake_generator)
    with pytest.raises(router.AllProvidersFailed):
        pipeline.answer("Câu hỏi mới")


def test_solver_first_rejects_untrusted_kind(monkeypatch):
    """Solver chỉ được ghi đè với dạng tất định đáng tin (phương trình, hệ...)."""
    import solver_first

    monkeypatch.setattr(
        solver_first,
        "try_solve",
        lambda question: {"kind": "geometry", "answer": "75"},
    )
    assert rag_pipeline._solver_first_reference("Tam giác có cạnh 15 và 10") is None

    monkeypatch.setattr(
        solver_first,
        "try_solve",
        lambda question: {"kind": "equation", "answer": "3"},
    )
    assert rag_pipeline._solver_first_reference("Giải phương trình 3x = 9") == {
        "kind": "equation",
        "answer": "3",
    }


def test_apply_solver_first_keeps_model_answer_for_untrusted_kind():
    text = r"Lời giải... đáp án là \boxed{40}"
    new_text, answer, corrected = rag_pipeline._apply_solver_first(
        text, {"kind": "geometry", "answer": "75"}
    )
    assert new_text == text
    assert answer == "40"
    assert corrected is False

