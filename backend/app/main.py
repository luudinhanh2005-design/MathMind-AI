"""FastAPI application entry point."""

from __future__ import annotations

import logging
import threading

from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.core.config import ALLOWED_ORIGINS, DATABASE_URL, ENVIRONMENT, FIGURE_DIR
from app.db.database import init_db, get_db
from app.core.security import get_current_user
from app.api import math as math_api
from app.api import auth as auth_api
from app.api import user as user_api
from app.api import chat as chat_api
from app.api import practice as practice_api
from app.api import vision as vision_api
from app.api import admin as admin_api
from app.api import analytics as analytics_api
from app.api import error_detection as error_detection_api
from app.api import exam as exam_api
from app.api import courses as courses_api
from app.api import gamification as gamification_api
from app.api import ai as ai_api
from app.api import monitoring as monitoring_api
from app.api import visualizations as visualizations_api
from app.models.course import Course, Chapter, Lesson, Formula
from app.models.gamification import Badge

app = FastAPI(
    title="MathMind AI API",
    description="Backend API cho nền tảng học toán AI MathMind AI",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"] if ENVIRONMENT == "development" else ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("startup")
def on_startup() -> None:
    init_db()
    _seed_badges_if_empty()
    _sync_course_content()
    _sync_formula_content()
    # Nạp FAISS/embedding + model local ở nền để request đầu tiên không phải chờ.
    # Hai việc này phải chạy TUẦN TỰ: cùng lúc sẽ tranh chấp cơ chế meta-device
    # của accelerate và làm hỏng việc nạp 4-bit.
    threading.Thread(target=_background_startup, daemon=True).start()
    _report_local_model()


def _project_root_config():
    """Import ``config.py`` ở thư mục gốc project (backend dùng sys.path riêng)."""
    import sys
    from pathlib import Path

    project_root = Path(__file__).resolve().parents[2]
    if str(project_root) not in sys.path:
        sys.path.insert(0, str(project_root))
    import config as root_config

    return root_config


def _warmup_vision_ocr() -> None:
    """Nạp trước model OCR trước khi RAG/accelerate chạm vào torch.

    Nếu để EasyOCR khởi tạo song song với warmup RAG, torch có thể tạo tham số
    trên "meta device" và mọi request đọc ảnh đều lỗi.
    """
    try:
        import sys
        from pathlib import Path

        project_root = Path(__file__).resolve().parents[2]
        if str(project_root) not in sys.path:
            sys.path.insert(0, str(project_root))
        import vision as vision_module

        vision_module.warmup()
    except Exception as error:  # noqa: BLE001 - warmup OCR không được làm chết app
        logging.getLogger(__name__).warning("Không nạp trước được OCR: %s", error)


def _background_startup() -> None:
    """Warmup OCR/RAG xong mới nạp model local (không chạy song song)."""
    _warmup_vision_ocr()
    _warmup_pipeline()
    try:
        root_config = _project_root_config()
        if not root_config.LOCAL_PRELOAD:
            return
        if str(root_config.LLM_PROVIDER).strip().lower() != "local":
            return
        from local_llm import is_available, preload

        if is_available():
            preload()
    except Exception as error:  # noqa: BLE001 - preload lỗi không được làm chết app
        logging.getLogger(__name__).warning("Không nạp trước model local: %s", error)


def _report_local_model() -> None:
    """Log trạng thái model local để dễ chẩn đoán khi thiếu adapter/base."""
    try:
        root_config = _project_root_config()
        from local_llm import status

        info = status()
        primary = str(root_config.LLM_PROVIDER).strip().lower() == "local"
        if info["available"]:
            logging.getLogger(__name__).info(
                "Model local sẵn sàng: %s [%s] (gguf=%s, base=%s)",
                info["selected"] or info["gguf_model"],
                info["backend"],
                info.get("gguf_model"),
                info["base"],
            )
        elif primary:
            logging.getLogger(__name__).warning(
                "LLM_PROVIDER=local nhưng model chưa sẵn sàng "
                "(adapters=%s, thiếu=%s, base_local=%s). "
                "Chạy setup_local_model.ps1 hoặc thả adapter vào %s.",
                info["adapters"],
                info["missing_dependencies"],
                info["base_is_local"],
                info["models_dir"],
            )
    except Exception:  # noqa: BLE001 - chẩn đoán không được làm hỏng startup
        pass


def _warmup_pipeline() -> None:
    try:
        from app.core.engine import warmup_pipeline

        warmup_pipeline()
    except Exception:  # noqa: BLE001 - warmup lỗi không được làm hỏng app
        pass


def _seed_badges_if_empty() -> None:
    """Seed huy hiệu nếu DB trống (nội dung khóa học/công thức nằm ở JSON)."""
    from app.db.database import SessionLocal
    from app.models.gamification import Badge

    db = SessionLocal()
    try:
        if db.query(Badge).count() == 0:
            badges = [
                Badge(name="Người mới bắt đầu", description="Bắt đầu hành trình học toán", icon="🌱", xp_required=0),
                Badge(name="Học sinh giỏi", description="Đạt 100 XP", icon="⭐", xp_required=100),
                Badge(name="Chuyên gia toán", description="Đạt 500 XP", icon="🎓", xp_required=500),
                Badge(name="Huyền thoại", description="Đạt 1000 XP", icon="🏆", xp_required=1000),
                Badge(name="Chuỗi 7 ngày", description="Học 7 ngày liên tiếp", icon="🔥", xp_required=0),
            ]
            db.add_all(badges)

        db.commit()
    finally:
        db.close()


def _sync_course_content() -> None:
    """Đồng bộ 13 khóa học (mầm non → lớp 12) từ JSON vào DB."""
    from app.db.database import SessionLocal
    from app.services.course_content import upsert_courses

    db = SessionLocal()
    try:
        upsert_courses(db)
    finally:
        db.close()


def _sync_formula_content() -> None:
    """Đồng bộ thư viện công thức từ JSON vào DB."""
    from app.db.database import SessionLocal
    from app.services.formula_content import upsert_formulas

    db = SessionLocal()
    try:
        upsert_formulas(db)
    finally:
        db.close()


# Routers
app.include_router(auth_api.router, prefix="/api/auth", tags=["auth"])
app.include_router(math_api.router, prefix="/api/math", tags=["math"])
app.include_router(user_api.router, prefix="/api/user", tags=["user"])
app.include_router(chat_api.router, prefix="/api/chat", tags=["chat"])
app.include_router(practice_api.router, prefix="/api/practice", tags=["practice"])
app.include_router(vision_api.router, prefix="/api/vision", tags=["vision"])
app.include_router(admin_api.router, prefix="/api/admin", tags=["admin"])
app.include_router(analytics_api.router, prefix="/api/analytics", tags=["analytics"])
app.include_router(error_detection_api.router, prefix="/api/error-detection", tags=["error_detection"])
app.include_router(exam_api.router, prefix="/api/exam", tags=["exam"])
app.include_router(courses_api.router, prefix="/api/courses", tags=["courses"])
app.include_router(gamification_api.router, prefix="/api/gamification", tags=["gamification"])
app.include_router(ai_api.router, prefix="/api/ai", tags=["ai"])
app.include_router(monitoring_api.router, prefix="/api/monitoring", tags=["monitoring"])
app.include_router(visualizations_api.router, prefix="/api/visualizations", tags=["visualizations"])


@app.get("/health", tags=["system"])
def health():
    try:
        from app.core import engine

        pipeline_ready = engine._pipeline is not None
    except Exception:  # noqa: BLE001
        pipeline_ready = False
    return {"status": "ok", "service": "mathmind-ai", "pipeline_ready": pipeline_ready}


# Hình vẽ 2D được lưu trong FIGURE_DIR; serve tĩnh để frontend hiển thị được.
FIGURE_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/figures", StaticFiles(directory=str(FIGURE_DIR)), name="figures")


@app.get("/api/config", tags=["system"])
def get_config():
    from app.core.engine import get_engine_config
    return get_engine_config()


@app.get("/api/me", tags=["user"])
def read_me(current_user = Depends(get_current_user)):
    return {
        "id": current_user.id,
        "email": current_user.email,
        "username": current_user.username,
        "full_name": current_user.full_name,
        "is_active": current_user.is_active,
        "is_superuser": current_user.is_superuser,
        "role": current_user.role or "student",
    }
