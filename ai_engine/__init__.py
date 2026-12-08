"""MathMind-AI V2 AI engine.

Kiến trúc: Local Qwen3-4B (primary) -> Hybrid RAG + Math Tools -> Answer
Evaluator -> Conditional Cloud Fallback -> Verification.

Package này được thiết kế để *bọc* các module cũ (``rag_pipeline``,
``retriever``, ``verifier``, ``solver_first``...) thay vì viết lại chúng.
"""

from __future__ import annotations

__version__ = "2.0.0"

__all__ = ["__version__"]
