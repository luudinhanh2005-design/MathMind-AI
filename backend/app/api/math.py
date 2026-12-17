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
    step_tutor,
    verify_math_answer,
)
from app.db.database import get_db
from app.models.chat import ChatSession, ChatMessage
from app.schemas.math import (
    CalculatorRequest,
    CalculatorResponse,
    SolveRequest,
    SolveResponse,
    VerifyRequest,
    VerifyResponse,
    ExplainRequest,
    ExplainResponse,
    FigureRequest,
    StepTutorRequest,
    StepTutorResponse,
)
from math_constraints.domain import check_answer
from math_constraints.status import Status
from pydantic import BaseModel


class MathCheckRequest(BaseModel):
    question: str = ""
    answer: str = ""

router = APIRouter()


@router.post("/calculate", response_model=CalculatorResponse, tags=["math"])
def calculate_endpoint(request: CalculatorRequest):
    """Máy tính tất định: SymPy/math tools, không gọi AI/RAG."""
    from ai_engine.math_tools.calculator import calculate

    return calculate(request.question)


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
            user_confirmed_cloud=request.user_confirmed_cloud,
        )
    except SolverOverloadedError as exc:
        raise HTTPException(status_code=429, detail=str(exc))
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"Lỗi khi giải bài toán: {exc}")

    return result


@router.post("/solve/stream", tags=["math"])
def solve_stream_endpoint(request: SolveRequest):
    """Stream lời giải theo SSE (event-stream)."""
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
                user_confirmed_cloud=request.user_confirmed_cloud,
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


@router.post("/step-tutor", response_model=StepTutorResponse, tags=["math"])
def step_tutor_endpoint(request: StepTutorRequest):
    """Gia sư trả lời câu hỏi về một bước cụ thể (local-only, không RAG)."""
    ok, _queue_ms = acquire_solve_slot()
    if not ok:
        raise HTTPException(
            status_code=429,
            detail="Hệ thống đang xử lý quá nhiều yêu cầu. Vui lòng thử lại sau.",
        )
    try:
        return step_tutor(
            question=request.question,
            step=request.step.model_dump(),
            message=request.message,
            history=request.history,
        )
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"Lỗi gia sư theo bước: {exc}")
    finally:
        release_solve_slot()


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
    except Exception:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"Lỗi khi tạo giải thích: {exc}")


@router.get("/config", tags=["math"])
def math_config():
    from app.core.engine import get_engine_config
    return get_engine_config()


@router.post("/figure", tags=["math"])
def create_figure(request: FigureRequest):
    """Dựng và kiểm chứng hình vẽ 2D trước khi giải bài hình học phẳng.

    - Câu không phải bài hình phẳng 2D: trả ``is_geometry: false`` ngay.
    - Bài hình phẳng 2D: chỉ trả ảnh khi hình đã kiểm chứng chính xác; nếu
      không dựng/kiểm chứng được thì trả 422 để frontend chặn giải.
    """
    try:
        from geometry import is_3d_geometry_problem  # noqa: E402
        from geometry_pipeline import (  # noqa: E402
            create_figure as build_figure,
            is_plane_geometry_problem,
        )

        if is_3d_geometry_problem(request.question):
            return {
                "is_geometry": False,
                "is_3d": True,
                "reason": "3d_unsupported",
                "image_url": None,
            }
        if not is_plane_geometry_problem(request.question):
            return {
                "is_geometry": False,
                "is_3d": False,
                "reason": "not_geometry",
                "image_url": None,
            }

        result = build_figure(request.question, "", output_path=None)
        if not result.get("verified"):
            issues = result.get("issues") or ["Hình chưa được kiểm chứng"]
            raise HTTPException(
                status_code=422,
                detail="Hình vẽ chưa được kiểm chứng chính xác: " + "; ".join(issues[:3]),
            )
        path = result.get("image_path") or result.get("path") or ""
        filename = path.rsplit("/", 1)[-1].rsplit("\\", 1)[-1] if path else ""
        if not filename:
            raise HTTPException(status_code=422, detail="Không tạo được hình minh họa cho đề bài này.")
        return {
            "is_geometry": True,
            "is_3d": False,
            "verified": True,
            "figure_path": path,
            "image_url": f"/figures/{filename}" if filename else None,
            "title": result.get("title"),
            "spec": result.get("spec"),
            "assessment": result.get("assessment"),
            "issues": result.get("issues") or [],
        }
    except ModuleNotFoundError as exc:
        missing = getattr(exc, "name", "") or str(exc)
        raise HTTPException(status_code=500, detail=f"Thiếu thư viện để vẽ hình: {missing}")
    except HTTPException:
        raise
    except Exception as exc:  # noqa: BLE001
        detail = str(exc).strip() or exc.__class__.__name__
        raise HTTPException(status_code=422, detail=f"Chưa vẽ được hình cho đề này ({detail}).")


@router.post("/check", tags=["math"])
def check_endpoint(request: MathCheckRequest):
    """Kiểm tra đáp án bằng hệ ràng buộc math_constraints.

    Trả về overall_status và chi tiết các rule.
    """
    try:
        report = check_answer(request.question or "", request.answer or "")
        return {
            "overall_status": report.overall_status.value,
            "results": [
                {
                    "rule_id": item.rule_id,
                    "status": item.status.value,
                    "message": item.message,
                }
                for item in report.results
            ],
        }
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=f"Lỗi khi kiểm tra: {exc}")
