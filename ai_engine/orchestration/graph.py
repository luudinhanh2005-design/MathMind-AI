"""Định nghĩa LangGraph cho quy trình giải toán V2.

Graph (rút gọn):

prepare -> rag_retrieval -> math_tools -> local_solve -> evaluate_local
   evaluate_local --PASS--> verify -> format
   evaluate_local --NEED_RETRY--> retry_local -> evaluate_retry
   evaluate_local --NEED_CLOUD--> cloud_fallback -> verify
   evaluate_retry --PASS--> verify
   evaluate_retry --NEED_CLOUD--> cloud_fallback
   cloud_fallback -> verify

LangGraph chỉ điều phối; LLM local/cloud và math tools là các thành phần riêng.
"""

from __future__ import annotations

import logging
from functools import lru_cache
from typing import Any

from ai_engine.orchestration.conditions import after_local, after_retry
from ai_engine.orchestration.nodes import Nodes
from ai_engine.orchestration.state import MathState

logger = logging.getLogger(__name__)

try:
    from langgraph.graph import END, START, StateGraph
except Exception:  # noqa: BLE001 - cho phép chạy fallback tuần tự
    StateGraph = None  # type: ignore[assignment]
    START = "__start__"
    END = "__end__"


@lru_cache(maxsize=1)
def build_graph(pipeline: Any):
    if StateGraph is None:
        return None
    nodes = Nodes(pipeline)
    builder = StateGraph(MathState)
    builder.add_node("prepare", nodes.prepare)
    builder.add_node("rag_retrieval", nodes.retrieve)
    builder.add_node("math_tools", nodes.math_tools)
    builder.add_node("local_solve", nodes.local_solve)
    builder.add_node("evaluate_local", nodes.evaluate_local)
    builder.add_node("retry_local", nodes.retry_local)
    builder.add_node("evaluate_retry", nodes.evaluate_retry)
    builder.add_node("cloud_fallback", nodes.cloud_fallback)
    builder.add_node("verify", nodes.verify)
    builder.add_node("format", nodes.format_response)

    builder.add_edge(START, "prepare")
    builder.add_edge("prepare", "rag_retrieval")
    builder.add_edge("rag_retrieval", "math_tools")
    builder.add_edge("math_tools", "local_solve")
    builder.add_edge("local_solve", "evaluate_local")
    builder.add_conditional_edges(
        "evaluate_local",
        after_local,
        {
            "PASS": "verify",
            "NEED_RETRY": "retry_local",
            "NEED_CLOUD_FALLBACK": "cloud_fallback",
            "FAILED": "verify",
        },
    )
    builder.add_edge("retry_local", "evaluate_retry")
    builder.add_conditional_edges(
        "evaluate_retry",
        after_retry,
        {
            "PASS": "verify",
            "NEED_CLOUD_FALLBACK": "cloud_fallback",
            "FAILED": "verify",
        },
    )
    builder.add_edge("cloud_fallback", "verify")
    builder.add_edge("verify", "format")
    builder.add_edge("format", END)
    return builder.compile()


class Orchestrator:
    def __init__(self, pipeline: Any) -> None:
        self.pipeline = pipeline
        self._graph = build_graph(pipeline)

    def solve(
        self,
        question: str,
        *,
        mode: str = "solve",
        use_rag: bool = True,
        use_cache: bool = True,
        user_confirmed_cloud: bool = False,
        temperature: float | None = None,
        max_tokens: int | None = None,
        **_: Any,
    ) -> dict[str, Any]:
        initial: MathState = {
            "question": str(question).strip(),
            "normalized_question": "",
            "mode": str(mode or "solve"),
            "use_rag": bool(use_rag),
            "use_cache": bool(use_cache),
            "user_confirmed_cloud": bool(user_confirmed_cloud),
            "temperature": temperature,
            "max_tokens": max_tokens,
            "local_attempts": 0,
            "retry_count": 0,
            "timings": {},
            "nodes_executed": [],
            "fallback_used": False,
        }
        if self._graph is not None:
            final_state = dict(self._graph.invoke(initial))
            return dict(final_state.get("response", final_state))
        return self._solve_sequential(initial)

    def _solve_sequential(self, state: dict[str, Any]) -> dict[str, Any]:
        """Fallback khi chưa cài LangGraph; cùng thứ tự node."""
        nodes = Nodes(self.pipeline)
        state = {**state, **nodes.prepare(state)}
        state = {**state, **nodes.retrieve(state)}
        state = {**state, **nodes.math_tools(state)}
        state = {**state, **nodes.local_solve(state)}
        state = {**state, **nodes.evaluate_local(state)}
        branch = after_local(state)
        if branch == "NEED_RETRY":
            state = {**state, **nodes.retry_local(state)}
            state = {**state, **nodes.evaluate_retry(state)}
            branch = after_retry(state)
        if branch == "NEED_CLOUD_FALLBACK":
            state = {**state, **nodes.cloud_fallback(state)}
        state = {**state, **nodes.verify(state)}
        state = {**state, **nodes.format_response(state)}
        return dict(state.get("response", state))

    def graph_info(self) -> dict[str, Any]:
        return {
            "framework": "langgraph" if self._graph is not None else "sequential_fallback",
            "nodes": [
                "prepare",
                "rag_retrieval",
                "math_tools",
                "local_solve",
                "evaluate_local",
                "retry_local",
                "evaluate_retry",
                "cloud_fallback",
                "verify",
                "format",
            ],
        }
