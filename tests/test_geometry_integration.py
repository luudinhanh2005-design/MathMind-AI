"""Integration tests: LangGraph Orchestrator + Geometry Engine + Qwen3-4B mock."""

from __future__ import annotations

from dataclasses import dataclass, field

from ai_engine.orchestration.graph import Orchestrator


@dataclass
class _StubResult:
    question: str
    answer: str
    final_answer: str
    provider: str = "local"
    model: str = "Qwen3-4B-math-v5-merged-Q4_K_M"
    cached: bool = False
    used_rag: bool = False
    truncated: bool = False
    verification: dict | None = None
    sources: list = field(default_factory=list)
    attempts: list = field(default_factory=list)
    timings: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return {
            "question": self.question,
            "answer": self.answer,
            "final_answer": self.final_answer,
            "provider": self.provider,
            "model": self.model,
            "cached": self.cached,
            "used_rag": self.used_rag,
            "truncated": self.truncated,
            "verification": self.verification,
            "sources": self.sources,
            "attempts": self.attempts,
            "timings": self.timings,
        }


class _FakePipeline:
    def __init__(self, answer_fn):
        self.retriever = None
        self.calls = []
        self._answer_fn = answer_fn

    def answer(self, **kwargs):
        self.calls.append(kwargs)
        return self._answer_fn(**kwargs)


def test_geometry_routed_to_geometry_engine_and_passed_to_llm():
    def fake_answer(**kwargs):
        tool = kwargs.get("prefetched_tool_result")
        assert tool is not None
        assert tool["answer"] == "5"
        return _StubResult(
            question=kwargs["question"],
            answer="Bước 1: Áp dụng Pythagoras.\nBước 2: BC = 5.\n\\boxed{5}",
            final_answer="5",
        )

    pipe = _FakePipeline(fake_answer)
    orch = Orchestrator(pipe)
    resp = orch.solve(
        "Tam giác ABC vuông tại A, AB = 3 cm, AC = 4 cm. Tính BC.",
        use_rag=False,
    )
    assert resp["question_type"] == "geometry"
    assert resp["final_answer"] == "5"
    assert resp["verification"]["status"] == "verified"
    assert resp["orchestration"]["geometry"]["solution"]["status"] == "solved"
    assert resp["fallback_used"] is False


def test_algebra_not_routed_to_geometry_solver():
    def fake_answer(**kwargs):
        tool = kwargs.get("prefetched_tool_result")
        assert tool is not None
        assert "geometry" not in str(tool.get("method", ""))
        return _StubResult(
            question=kwargs["question"],
            answer="Bước 1: x^2 - 5x + 6 = 0.\nBước 2: x = 2 hoặc x = 3.\n\\boxed{2, 3}",
            final_answer="2, 3",
            verification={"status": "verified", "method": "sympy_solve", "detail": "ok", "retried": False},
        )

    pipe = _FakePipeline(fake_answer)
    orch = Orchestrator(pipe)
    resp = orch.solve("Giải phương trình x^2 - 5x + 6 = 0", use_rag=False)
    assert resp["question_type"] == "algebra"
    assert resp["orchestration"]["geometry"] is None


def test_unsupported_geometry_still_solved_by_llm():
    def fake_answer(**kwargs):
        assert kwargs.get("prefetched_tool_result") is None
        return _StubResult(
            question=kwargs["question"],
            answer="Bước 1: Xét hai tam giác.\nBước 2: Kết luận 45 độ.\n\\boxed{45}",
            final_answer="45",
        )

    pipe = _FakePipeline(fake_answer)
    orch = Orchestrator(pipe)
    resp = orch.solve(
        "Cho hình thang cân có hai đường chéo vuông góc. Tính góc tạo bởi cạnh bên và đáy.",
        use_rag=False,
    )
    assert resp["question_type"] == "geometry"
    assert resp["final_answer"] == "45"
    assert resp["orchestration"]["geometry"]["solution"]["status"] in {"UNSUPPORTED", "INSUFFICIENT_DATA"}


def test_verifier_detects_conflict_between_llm_and_solver():
    def fake_answer(**kwargs):
        return _StubResult(
            question=kwargs["question"],
            answer="Bước 1: Tính sai.\nBước 2: Kết quả 99.\n\\boxed{99}",
            final_answer="99",
        )

    pipe = _FakePipeline(fake_answer)
    orch = Orchestrator(pipe)
    resp = orch.solve(
        "Tam giác ABC vuông tại A, AB = 3 cm, AC = 4 cm. Tính BC.",
        use_rag=False,
        user_confirmed_cloud=False,
    )
    assert resp["verification"]["status"] == "failed"
    assert resp["fallback_used"] is False
