"""Lớp dịch vụ cho UI: giữ RAGPipeline trong bộ nhớ và tuần tự hoá request.

Máy yếu không nên chạy 2 lời giải song song, nên ``Service.pipeline`` được bảo
vệ bằng một ``threading.Lock``; mỗi stream giữ lock đến khi xong (Starlette
tiêu thụ generator đồng bộ trong threadpool nên không chặn event loop).
"""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass
from typing import Any, Iterator

import router  # noqa: F401 - import để đảm bảo provider được đăng ký
from config import TOP_K, ensure_dirs
from rag_pipeline import RAGPipeline
from web import history


@dataclass
class UIRequest:
    question: str
    top_k: int | None = None
    use_rag: bool = True
    providers: list[str] | None = None
    model: str | None = None
    temperature: float | None = None
    max_tokens: int | None = None
    reasoning_effort: str | None = None
    source: str = "web"
    mode: str = "solve"


class Service:
    def __init__(self) -> None:
        self.pipeline: RAGPipeline | None = None
        self.status = "loading"
        self.error: str | None = None
        self._lock = threading.Lock()
        self.started_at = time.time()

    # ------------------------------------------------------------------
    # Lifecycle
    # ------------------------------------------------------------------
    def start(self) -> None:
        try:
            ensure_dirs()
            history.init_db()
            self.pipeline = RAGPipeline()
            self.status = "ready"
        except Exception as exc:  # noqa: BLE001 - báo trạng thái, không crash server
            self.status = "error"
            self.error = f"{type(exc).__name__}: {exc}"

    def health(self) -> dict:
        return {
            "status": self.status,
            "error": self.error,
            "uptime": round(time.time() - self.started_at, 1),
            "pipeline_ready": self.pipeline is not None,
        }

    # ------------------------------------------------------------------
    # Hỏi-đáp
    # ------------------------------------------------------------------
    def ask(self, request: UIRequest) -> dict:
        pipeline = self._require_pipeline()
        with self._lock:
            result = pipeline.answer(
                request.question,
                top_k=request.top_k or TOP_K,
                min_score=None,
                use_rag=request.use_rag,
                providers=request.providers,
                model=request.model,
                temperature=request.temperature,
                max_tokens=request.max_tokens,
                reasoning_effort=request.reasoning_effort,
                source=request.source,
                mode=request.mode,
            )
        return result.to_dict()

    def stream(self, request: UIRequest) -> Iterator[dict]:
        pipeline = self._require_pipeline()
        with self._lock:
            yield from self._stream_locked(pipeline, request)

    def _stream_locked(self, pipeline: RAGPipeline, request: UIRequest) -> Iterator[dict]:
        record: dict[str, Any] = {
            "question": request.question,
            "source": request.source,
        }
        sources: list[dict] = []
        top_k_effective = 0

        for event in pipeline.answer_stream(
            request.question,
            top_k=request.top_k or TOP_K,
            min_score=None,
            use_rag=request.use_rag,
            providers=request.providers,
            model=request.model,
            temperature=request.temperature,
            max_tokens=request.max_tokens,
            reasoning_effort=request.reasoning_effort,
            source=request.source,
            mode=request.mode,
        ):
            kind = event.get("type")
            if kind == "stage" and event.get("stage") == "classify":
                record["difficulty"] = event.get("difficulty", "")
                top_k_effective = int(event.get("top_k") or 0)
                record["top_k"] = top_k_effective
            elif kind == "sources":
                sources = event.get("sources", [])
                record["used_rag"] = bool(event.get("used_rag"))
                record["sources"] = sources
            elif kind == "verification":
                verification = event.get("verification") or {}
                record["verification_status"] = verification.get("status")
                record["verification_method"] = verification.get("method")
            elif kind == "done":
                record["answer"] = event.get("answer", "")
                record["final_answer"] = event.get("final_answer", "")
                record["provider"] = event.get("provider", "")
                record["model"] = event.get("model", "")
                record["latency"] = event.get("latency", 0)
                record["used_rag"] = event.get("used_rag", True)
                try:
                    run_id = history.insert_run(record)
                    event = {**event, "history_id": run_id}
                except Exception:  # noqa: BLE001 - lịch sử lỗi không được làm hỏng câu trả lời
                    pass
            yield event

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------
    def _require_pipeline(self) -> RAGPipeline:
        if self.pipeline is None:
            raise RuntimeError(self.error or "Pipeline đang được nạp, thử lại sau ít chút.")
        return self.pipeline
