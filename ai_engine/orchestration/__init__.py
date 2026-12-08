"""LangGraph orchestration cho MathMind-AI V2."""

from __future__ import annotations

from typing import Any

from .graph import Orchestrator, build_graph

_ORCHESTRATOR: Orchestrator | None = None
_ORCHESTRATOR_PIPELINE = None


def get_orchestrator(pipeline: Any = None) -> Orchestrator:
    """Singleton theo pipeline để không build graph/retriever nhiều lần."""
    global _ORCHESTRATOR, _ORCHESTRATOR_PIPELINE
    if pipeline is None:
        pipeline = _ORCHESTRATOR_PIPELINE
    if pipeline is None:
        from rag_pipeline import RAGPipeline

        pipeline = RAGPipeline()
    if _ORCHESTRATOR is None or pipeline is not _ORCHESTRATOR_PIPELINE:
        _ORCHESTRATOR = Orchestrator(pipeline)
        _ORCHESTRATOR_PIPELINE = pipeline
    return _ORCHESTRATOR


__all__ = ["Orchestrator", "build_graph", "get_orchestrator"]
