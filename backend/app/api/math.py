"""API routes for math solving."""

from __future__ import annotations

import json
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.core.engine import (
    SolverOverloadedError,
    acquire_solve_slot,
    release_solve_slot,
    solve_math,
    solve_math_stream,
    verify_math_answer,
)
from app.db.database import get_db
from app.models.chat import ChatSession, ChatMessage
from app.schemas.math import (
    SolveRequest,
    SolveResponse,
    VerifyRequest,
    VerifyResponse,
    ExplainRequest,
    ExplainResponse,
    FigureRequest,
)

router = APIRouter()


@router.post("/solve", response_model=SolveResponse, tags=["math"])
def solve_endpoint(
    request: SolveRequest,
    db: Session = Depends(get_db),
):
    """Giải một bài toán toán học."""
    try:
        result = solve_math(
            question=request.question,
            use_rag=request.use_rag,
            use_cache=request.use_cache,
            provider=request.provider,
            model=request.model,
            temperature=request.temperature,
            max_tokens=request.max_tokens,
            reasoning_effort=request.reasoning_effort,
            self_consistency=request.self_consistency,
            no_llm=request.no_llm,
            draw=request.draw,
            explain=request.explain,
            mode=request.mode,
        )
    except SolverOverloadedError as exc:
        raise HTTPException(status_code=429, detail=str(exc))
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"Lỗi khi giải bài toán: {exc}")

    return result


@router.post("/solve/stream", tags=["math"])
def solve_stream_endpoint(request: SolveRequest):
    """Stream lời giải theo SSE (event-stream).

    Mỗi dòng là một JSON event: stage / sources / delta / verification /
    fallback / error / done. Frontend có thể hiển thị token ngay khi tới.
    """
    ok, queue_ms = acquire_solve_slot()
    if not ok:
        raise HTTPException(
            status_code=429,
            detail="Hệ thống đang xử lý quá nhiều yêu cầu. Vui lòng thử lại sau.",
        )

    def event_stream():
        def send(obj: dict) -> str:
            payload = json.dumps(obj, ensure_ascii=False, default=str)
            return f"data: {payload}\n\n"

        try:
            yield send({"type": "stage", "stage": "queue", "queue_ms": queue_ms})
            for event in solve_math_stream(
                question=request.question,
                use_rag=request.use_rag,
                provider=request.provider,
                model=request.model,
                temperature=request.temperature,
                max_tokens=request.max_tokens,
                reasoning_effort=request.reasoning_effort,
                mode=request.mode,
            ):
                yield send(event)
        except Exception as exc:  # noqa: BLE001 - báo lỗi có cấu trúc cho client
            yield send({"type": "error", "error": str(exc), "kind": "server_error"})
        finally:
            release_solve_slot()

    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
            "Connection": "keep-alive",
        },
    )


@router.post("/verify", response_model=VerifyResponse, tags=["math"])
def verify_endpoint(request: VerifyRequest):
    """Kiểm chứng đáp án bằng SymPy."""
    return verify_math_answer(question=request.question, final_answer=request.final_answer)


@router.post("/explain", response_model=ExplainResponse, tags=["math"])
def explain_endpoint(request: ExplainRequest):
    """Viết lại giải thích chi tiết cho lời giải."""
    try:
        from explain import explain_solution  # noqa: E402
        result = explain_solution(
            request.question,
            request.answer,
            use_cache=True,
            max_tokens=3000,
        )
        return {"text": result.get("text", "")}
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"Lỗi khi tạo giải thích: {exc}")


@router.get("/config", tags=["math"])
def math_config():
    from app.core.engine import get_engine_config
    return get_engine_config()


@router.post("/figure", tags=["math"])
def create_figure(request: FigureRequest):
    """Tạo hình vẽ 2D từ đề bài (on-demand, không chặn câu trả lời)."""
    try:
        from geometry_pipeline import create_figure  # noqa: E402
        result = create_figure(request.question, "", output_path=None)
        path = result.get("path") or ""
        filename = path.rsplit("/", 1)[-1].rsplit("\\", 1)[-1] if path else ""
        return {
            "figure_path": path,
            "image_url": f"/figures/{filename}" if filename else None,
            "title": result.get("title"),
            "spec": result.get("spec"),
            "assessment": result.get("assessment"),
        }
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"Lỗi tạo hình vẽ: {exc}")
