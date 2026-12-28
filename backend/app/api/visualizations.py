"""API routes for Interactive Math Visualization.

Chỉ phục vụ học sinh / khách / admin quản trị nội dung công khai — không có
bất kỳ endpoint hay vai trò Giáo viên nào.
"""

from __future__ import annotations

import json
import time
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from sqlalchemy.orm import Session

from app.core.security import get_current_user, get_current_user_optional
from app.db.database import get_db
from app.models.user import User
from app.models.visualization import Visualization, VisualizationEvent
from app.schemas.visualization import (
    EvaluateRequest,
    EvaluateResponse,
    FromExpressionRequest,
    VisualizationAiRequest,
    VisualizationCreateRequest,
    VisualizationEventOut,
    VisualizationEventRequest,
    VisualizationListResponse,
    VisualizationOut,
    VisualizationSpec,
    VisualizationUpdateRequest,
    VisualizationValidateRequest,
    VisualizationValidateResponse,
)
from app.services.visualization_ai import suggest_visualization_with_ai
from app.services.visualization_engine import (
    evaluate_spec,
    from_expression,
    validate_spec,
    validate_visualization,
)

router = APIRouter()

_RATE_BUCKETS: dict[str, list[float]] = {}
_RATE_LIMIT = 120
_RATE_WINDOW = 60.0


def _client_key(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def _enforce_rate_limit(request: Request, limit: Optional[int] = None) -> None:
    effective = _RATE_LIMIT if limit is None else limit
    now = time.monotonic()
    key = _client_key(request)
    bucket = [stamp for stamp in _RATE_BUCKETS.get(key, []) if now - stamp < _RATE_WINDOW]
    if len(bucket) >= effective:
        raise HTTPException(
            status_code=429,
            detail="Bạn thao tác quá nhanh, vui lòng thử lại sau ít giây.",
        )
    bucket.append(now)
    _RATE_BUCKETS[key] = bucket
    if len(_RATE_BUCKETS) > 4096:
        for old_key in list(_RATE_BUCKETS)[:1024]:
            _RATE_BUCKETS.pop(old_key, None)


def _out(row: Visualization) -> VisualizationOut:
    try:
        spec = VisualizationSpec.model_validate(json.loads(row.spec_json))
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(
            status_code=500, detail="Bản lưu bị hỏng dữ liệu hình."
        ) from exc
    return VisualizationOut(
        id=row.id,
        owner_id=row.owner_id,
        title=row.title,
        spec=spec,
        visibility=row.visibility,
        source=row.source or "manual",
        problem_hash=row.problem_hash,
        created_at=row.created_at,
        updated_at=row.updated_at,
    )


def _validate_or_422(spec: VisualizationSpec) -> VisualizationSpec:
    errors = validate_spec(spec)
    if errors:
        raise HTTPException(
            status_code=422,
            detail="Hình không hợp lệ: " + "; ".join(errors[:5]),
        )
    result = evaluate_spec(EvaluateRequest(spec=spec, include_samples=False))
    if result.errors:
        raise HTTPException(
            status_code=422,
            detail="Hình không hợp lệ: " + "; ".join(result.errors[:5]),
        )
    return result.spec


@router.post("/validate", response_model=VisualizationValidateResponse)
def validate_endpoint(
    payload: VisualizationValidateRequest,
    request: Request,
):
    _enforce_rate_limit(request)
    return validate_visualization(payload.spec)


@router.post("/from-expression", response_model=EvaluateResponse)
def from_expression_endpoint(
    payload: FromExpressionRequest,
    request: Request,
):
    _enforce_rate_limit(request)
    result = from_expression(payload)
    if result.errors:
        raise HTTPException(
            status_code=422,
            detail="Không dựng được hình: " + "; ".join(result.errors[:4]),
        )
    return result


@router.post("/evaluate", response_model=EvaluateResponse)
def evaluate_endpoint(
    payload: EvaluateRequest,
    request: Request,
):
    # Kiểm tra lại spec ngay cả khi client gửi samples cũ; server luôn tính lại.
    _enforce_rate_limit(request, limit=240)
    result = evaluate_spec(payload)
    if result.errors:
        raise HTTPException(
            status_code=422,
            detail="Hình không hợp lệ: " + "; ".join(result.errors[:4]),
        )
    return result


@router.post("/ai-suggest", response_model=EvaluateResponse)
def ai_suggest_endpoint(
    payload: VisualizationAiRequest,
    request: Request,
):
    """LLM gợi ý caption + tham số; bắt buộc qua SymPy, không hợp lệ thì bỏ."""
    _enforce_rate_limit(request)
    result = suggest_visualization_with_ai(payload)
    if result.errors:
        raise HTTPException(
            status_code=422,
            detail="Không dựng được hình: " + "; ".join(result.errors[:4]),
        )
    return result


@router.post("/events", response_model=VisualizationEventOut, status_code=201)
def record_visualization_event(
    payload: VisualizationEventRequest,
    request: Request,
    current_user: Optional[User] = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
):
    """Ghi nhận lượt xem / lưu / kéo tham số để làm thống kê cho học sinh."""
    _enforce_rate_limit(request, limit=600)
    event = VisualizationEvent(
        user_id=current_user.id if current_user else None,
        visualization_id=payload.visualization_id,
        event_type=payload.event_type,
        detail=(payload.detail or "").strip()[:180],
    )
    db.add(event)
    db.commit()
    db.refresh(event)
    return VisualizationEventOut(
        id=event.id,
        user_id=event.user_id,
        visualization_id=event.visualization_id,
        event_type=event.event_type,
        detail=event.detail or "",
        created_at=event.created_at,
    )


@router.get("/public", response_model=VisualizationListResponse)
def list_public_visualizations(
    db: Session = Depends(get_db),
    q: Optional[str] = Query(default=None, max_length=120),
    limit: int = Query(default=24, ge=1, le=60),
    offset: int = Query(default=0, ge=0),
):
    """Gallery công khai — chỉ gồm hình người dùng chủ động đặt ``public``."""
    query = db.query(Visualization).filter(Visualization.visibility == "public")
    keyword = (q or "").strip()
    if keyword:
        query = query.filter(Visualization.title.ilike(f"%{keyword}%"))
    query = query.order_by(Visualization.created_at.desc())
    total = query.count()
    rows = query.offset(offset).limit(limit).all()
    return VisualizationListResponse(items=[_out(row) for row in rows], total=total)


@router.get("", response_model=VisualizationListResponse)
def list_my_visualizations(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    visibility: Optional[str] = Query(default=None),
    limit: int = Query(default=50, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
):
    query = db.query(Visualization).filter(Visualization.owner_id == current_user.id)
    if visibility in {"private", "unlisted", "public"}:
        query = query.filter(Visualization.visibility == visibility)
    query = query.order_by(Visualization.created_at.desc())
    total = query.count()
    rows = query.offset(offset).limit(limit).all()
    return VisualizationListResponse(items=[_out(row) for row in rows], total=total)


@router.post("", response_model=VisualizationOut, status_code=201)
def create_visualization(
    payload: VisualizationCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Lưu hình — bắt buộc đăng nhập; mặc định ``private``."""
    spec = _validate_or_422(payload.spec)
    row = Visualization(
        owner_id=current_user.id,
        title=payload.title.strip() or spec.title or "Hình minh hoạ",
        spec_json=json.dumps(spec.model_dump(mode="json"), ensure_ascii=False),
        visibility=payload.visibility,
        source=(payload.source or "manual")[:24],
        problem_hash=payload.problem_hash,
    )
    db.add(row)
    db.commit()
    db.refresh(row)
    return _out(row)


@router.get("/{visualization_id}", response_model=VisualizationOut)
def get_visualization(
    visualization_id: int,
    current_user: Optional[User] = Depends(get_current_user_optional),
    db: Session = Depends(get_db),
):
    row = db.query(Visualization).filter(Visualization.id == visualization_id).first()
    if row is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy hình.")
    is_owner = bool(current_user and row.owner_id == current_user.id)
    is_admin = bool(current_user and getattr(current_user, "is_superuser", False))
    if row.visibility == "private" and not (is_owner or is_admin):
        # Không tiết lộ sự tồn tại của hình private.
        raise HTTPException(status_code=404, detail="Không tìm thấy hình.")
    return _out(row)


@router.patch("/{visualization_id}", response_model=VisualizationOut)
def update_visualization(
    visualization_id: int,
    payload: VisualizationUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = db.query(Visualization).filter(Visualization.id == visualization_id).first()
    if row is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy hình.")
    if row.owner_id != current_user.id and not getattr(current_user, "is_superuser", False):
        raise HTTPException(status_code=403, detail="Bạn không có quyền sửa hình này.")
    if payload.title is not None:
        row.title = payload.title.strip() or row.title
    if payload.visibility is not None:
        row.visibility = payload.visibility
    if payload.spec is not None:
        spec = _validate_or_422(payload.spec)
        row.spec_json = json.dumps(spec.model_dump(mode="json"), ensure_ascii=False)
    db.commit()
    db.refresh(row)
    return _out(row)


@router.delete("/{visualization_id}", status_code=204)
def delete_visualization(
    visualization_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = db.query(Visualization).filter(Visualization.id == visualization_id).first()
    if row is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy hình.")
    if row.owner_id != current_user.id and not getattr(current_user, "is_superuser", False):
        raise HTTPException(status_code=403, detail="Bạn không có quyền xoá hình này.")
    db.delete(row)
    db.commit()
    return None
