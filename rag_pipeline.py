"""Pipeline RAG: retrieve -> prompt -> LLM -> trích đáp án."""

from __future__ import annotations

from dataclasses import dataclass, field

import router
from config import MIN_SCORE, TOP_K
from math_utils import extract_boxed
from prompts import build_messages
from retrieval import Document, Retriever, get_retriever


@dataclass
class Source:
    id: int
    problem: str
    solution_excerpt: str
    score: float
    cosine_score: float
    labels: list[str] = field(default_factory=list)


@dataclass
class RAGAnswer:
    question: str
    answer: str
    final_answer: str
    sources: list[Source]
    provider: str
    model: str
    cached: bool = False
    used_rag: bool = False
    truncated: bool = False
    attempts: list[dict] = field(default_factory=list)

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
            "sources": [
                {
                    "id": source.id,
                    "problem": source.problem,
                    "solution_excerpt": source.solution_excerpt,
                    "score": round(source.score, 4),
                    "cosine_score": round(source.cosine_score, 4),
                    "labels": source.labels,
                }
                for source in self.sources
            ],
        }


class RAGPipeline:
    def __init__(self, retriever: Retriever | None = None, generator=None):
        self.retriever = retriever or get_retriever()
        self.generator = generator or router.generate

    def answer(
        self,
        question: str,
        top_k: int = TOP_K,
        min_score: float | None = None,
        use_rag: bool = True,
        use_cache: bool = True,
        providers: list[str] | None = None,
        model: str | None = None,
        temperature: float | None = None,
        max_tokens: int | None = None,
    ) -> RAGAnswer:
        question = str(question).strip()
        if not question:
            raise ValueError("Câu hỏi rỗng")

        documents: list[Document] = []
        if use_rag:
            documents = self.retriever.retrieve(
                question,
                top_k=top_k,
                min_score=min_score if min_score is not None else MIN_SCORE,
            )

        context = Retriever.format_context(documents) if documents else ""
        messages = build_messages(question, context)

        kwargs = {
            "providers": providers,
            "model": model,
            "use_cache": use_cache,
        }
        if temperature is not None:
            kwargs["temperature"] = temperature
        if max_tokens is not None:
            kwargs["max_tokens"] = max_tokens

        result = self.generator(messages, **kwargs)

        sources = [
            Source(
                id=doc.id,
                problem=doc.problem,
                solution_excerpt=doc.solution[:300].strip(),
                score=doc.score,
                cosine_score=doc.cosine_score,
                labels=list(doc.labels),
            )
            for doc in documents
        ]

        return RAGAnswer(
            question=question,
            answer=result.text,
            final_answer=extract_boxed(result.text),
            sources=sources,
            provider=result.provider,
            model=result.model,
            cached=result.cached,
            used_rag=bool(documents),
            truncated=getattr(result, "truncated", False),
            attempts=getattr(result, "attempts", []),
        )
