"""LangGraph orchestration cho MathMind-AI V2."""

from __future__ import annotations

from typing import Any

from ai_engine.settings import get_settings

from .graph import Orchestrator, build_graph

_ORCHESTRATOR: Orchestrator | None = None
_ORCHESTRATOR_PIPELINE = None
_ORCHESTRATOR_MODE: str | None = None


def get_orchestrator(pipeline: Any = None) -> Orchestrator:
    """Singleton theo pipeline + AI mode.

    Rebuild graph khi pipeline đổi hoặc admin đổi AI_MODE (cloud_first/local_first).
    """
    global _ORCHESTRATOR, _ORCHESTRATOR_PIPELINE, _ORCHESTRATOR_MODE
    if pipeline is None:
        pipeline = _ORCHESTRATOR_PIPELINE
    if pipeline is None:
        from rag_pipeline import RAGPipeline

        pipeline = RAGPipeline()
    mode = get_settings().ai_mode
    if (
        _ORCHESTRATOR is None
        or pipeline is not _ORCHESTRATOR_PIPELINE
        or mode != _ORCHESTRATOR_MODE
    ):
        _ORCHESTRATOR = Orchestrator(pipeline, ai_mode=mode)
        _ORCHESTRATOR_PIPELINE = pipeline
        _ORCHESTRATOR_MODE = mode
    return _ORCHESTRATOR


__all__ = ["Orchestrator", "build_graph", "get_orchestrator"]
