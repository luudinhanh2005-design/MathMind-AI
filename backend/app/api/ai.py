"""API V2: trạng thái model local, hardware, orchestration và solve."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field

from app.core.engine import SolverOverloadedError, solve_math
from app.core.security import get_current_user
from app.schemas.math import SolveRequest

router = APIRouter()


class ModelActionRequest(BaseModel):
    force: bool = False


class FeedbackRequest(BaseModel):
    question: str = Field(..., min_length=1)
    answer: str = ""
    rating: int | None = Field(default=None, ge=1, le=5)
    comment: str = ""
    provider: str = ""
    model: str = ""


class AISettingsUpdate(BaseModel):
    """Các cấu hình admin được phép đổi tại runtime (whitelist ở settings.py)."""

    ai_mode: str | None = None
    cloud_fallback_enabled: bool | None = None
    cloud_fallback_require_confirmation: bool | None = None
    cloud_fallback_on_low_confidence: bool | None = None
    cloud_fallback_on_verification_failure: bool | None = None
    cloud_fallback_on_local_server_error: bool | None = None
    rag_bm25_enabled: bool | None = None
    rag_reranker_enabled: bool | None = None
    rag_top_k: int | None = Field(default=None, ge=1, le=50)
    langgraph_enabled: bool | None = None
    orchestrator_enabled: bool | None = None
    local_context_size: int | None = Field(default=None, ge=512, le=131072)
    local_max_tokens: int | None = Field(default=None, ge=64, le=32768)
    local_max_concurrency: int | None = Field(default=None, ge=1, le=32)


@router.get("/health", tags=["ai"])
def ai_health(deep: bool = Query(default=False)):
    """Health check thật: file model, llama-server, CUDA/CPU, inference probe."""
    from ai_engine.llm import health_check

    try:
        return health_check.check(deep=deep)
    except Exception as error:  # noqa: BLE001
        return {
            "status": "error",
            "ready": False,
            "error": f"{type(error).__name__}: {error}",
        }


@router.get("/model/status", tags=["ai"])
def model_status(deep: bool = Query(default=False)):
    from ai_engine.llm import model_manager

    try:
        return model_manager.status(deep=deep)
    except Exception as error:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=str(error))


@router.post("/model/start", tags=["ai"])
def model_start(
    request: ModelActionRequest | None = None,
    current_user=Depends(get_current_user),
):
    if not _is_admin(current_user):
        raise HTTPException(status_code=403, detail="Chỉ admin được khởi động model.")
    from ai_engine.llm import model_manager

    try:
        return model_manager.start_server()
    except Exception as error:  # noqa: BLE001
        raise HTTPException(status_code=503, detail=str(error))


@router.post("/model/stop", tags=["ai"])
def model_stop(
    request: ModelActionRequest | None = None,
    current_user=Depends(get_current_user),
):
    if not _is_admin(current_user):
        raise HTTPException(status_code=403, detail="Chỉ admin được dừng model.")
    from ai_engine.llm import model_manager

    return model_manager.stop_server(force=bool(request and request.force))


@router.get("/hardware", tags=["ai"])
def hardware():
    from ai_engine.llm.hardware_manager import detect_hardware

    return detect_hardware().to_dict()


@router.get("/settings", tags=["ai"])
def ai_settings():
    from ai_engine.settings import get_settings, runtime_overrides

    settings = get_settings()
    return {
        "ai_mode": settings.ai_mode,
        "local_only": settings.local_only,
        "cloud_fallback_enabled": settings.cloud_allowed,
        "cloud_fallback_flag": settings.cloud_fallback_enabled,
        "cloud_fallback_require_confirmation": settings.cloud_fallback_require_confirmation,
        "cloud_fallback_on_low_confidence": settings.cloud_fallback_on_low_confidence,
        "cloud_fallback_on_verification_failure": settings.cloud_fallback_on_verification_failure,
        "cloud_fallback_on_local_server_error": settings.cloud_fallback_on_local_server_error,
        "rag_backend": settings.rag_backend,
        "rag_bm25_enabled": settings.rag_bm25_enabled,
        "rag_reranker_enabled": settings.rag_reranker_enabled,
        "rag_top_k": settings.rag_top_k,
        "langgraph_enabled": settings.langgraph_enabled,
        "orchestrator_enabled": settings.orchestrator_enabled,
        "local_backend": settings.local_backend,
        "local_server_url": settings.local_server_url,
        "local_context_size": settings.local_context_size,
        "local_max_tokens": settings.local_max_tokens,
        "local_max_concurrency": settings.local_max_concurrency,
        "runtime_overrides": runtime_overrides(),
    }


@router.put("/settings", tags=["ai"])
def update_ai_settings(
    payload: AISettingsUpdate,
    current_user=Depends(get_current_user),
):
    """Admin cập nhật cấu hình AI runtime (lưu vào data/settings/ai_runtime.json).

    ``ai_mode=local_only`` luôn ép cloud fallback về tắt — không thể bật cloud
    khi đang ở chế độ chỉ chạy local.
    """
    if not _is_admin(current_user):
        raise HTTPException(status_code=403, detail="Chỉ admin được đổi cấu hình AI.")
    from ai_engine.settings import update_runtime_settings

    changes = payload.model_dump(exclude_unset=True, exclude_none=True)
    try:
        updated = update_runtime_settings(changes)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))
    body = ai_settings()
    body["updated"] = updated
    return body


@router.get("/providers", tags=["ai"])
def providers():
    from ai_engine.llm import cloud_fallback
    from ai_engine.settings import get_settings

    settings = get_settings()
    mode = settings.ai_mode
    return {
        "mode": mode,
        "cloud": cloud_fallback.provider_status(),
        "local": {
            "provider": "local",
            "role": "primary" if not settings.primary_is_cloud else "fallback",
        },
    }


@router.get("/rag/status", tags=["ai"])
def rag_status():
    from ai_engine.rag import reranker
    from ai_engine.settings import get_settings

    settings = get_settings()
    status: dict[str, Any] = {
        "backend": settings.rag_backend,
        "bm25_enabled": settings.rag_bm25_enabled,
        "reranker_enabled": settings.rag_reranker_enabled,
        "top_k": settings.rag_top_k,
        "min_score": settings.rag_min_score,
        "gate_cosine": settings.rag_gate_cosine,
        "index": None,
    }
    try:
        from config import DOCUMENTS_PATH, INDEX_PATH, VECTOR_CONFIG_PATH
        import json

        if VECTOR_CONFIG_PATH.exists():
            status["index"] = json.loads(
                VECTOR_CONFIG_PATH.read_text(encoding="utf-8")
            )
        status["files"] = {
            "index": INDEX_PATH.exists(),
            "documents": DOCUMENTS_PATH.exists(),
        }
    except Exception as error:  # noqa: BLE001
        status["index_error"] = str(error)
    if settings.rag_reranker_enabled:
        status["reranker"] = reranker.status(
            settings.rag_reranker_model, settings.rag_reranker_allow_download
        )
    return status


@router.post("/solve", tags=["ai"])
def ai_solve(request: SolveRequest):
    """Endpoint V2 tương thích schema solve hiện tại, có metadata orchestration."""
    try:
        return solve_math(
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


@router.post("/feedback", tags=["ai"])
def feedback(request: FeedbackRequest):
    """Ghi nhận phản hồi vào log JSONL (không chứa API key)."""
    import json
    import time
    from pathlib import Path

    from ai_engine.settings import BASE_DIR

    path = BASE_DIR / "data" / "logs" / "v2_feedback.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    record = {
        "at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "question": request.question[:800],
        "answer": request.answer[:2000],
        "rating": request.rating,
        "comment": request.comment[:1000],
        "provider": request.provider,
        "model": request.model,
    }
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False) + "\n")
    return {"accepted": True}


def _is_admin(user) -> bool:
    return bool(
        getattr(user, "is_superuser", False)
        or str(getattr(user, "role", "")).lower() == "admin"
    )
