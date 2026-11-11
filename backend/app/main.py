"""FastAPI application entry point."""

from __future__ import annotations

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
from app.api import courses as courses_api
from app.api import gamification as gamification_api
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
    _seed_courses_if_empty()
    _sync_course_content()
    # Nạp FAISS/embedding ở nền để request đầu tiên không phải chờ 10-30s.
    threading.Thread(target=_warmup_pipeline, daemon=True).start()


def _warmup_pipeline() -> None:
    try:
        from app.core.engine import warmup_pipeline

        warmup_pipeline()
    except Exception:  # noqa: BLE001 - warmup lỗi không được làm hỏng app
        pass


def _seed_courses_if_empty() -> None:
    """Seed công thức và huy hiệu nếu DB trống (nội dung khóa học nằm ở JSON)."""
    from app.db.database import SessionLocal
    from app.models.course import Formula
    from app.models.gamification import Badge

    db = SessionLocal()
    try:
        if db.query(Formula).count() == 0:
            formulas = [
                Formula(name="Công thức nghiệm bậc hai", latex=r"x = \frac{-b \pm \sqrt{b^2-4ac}}{2a}", category="Đại số", description="Công thức nghiệm của phương trình bậc hai"),
                Formula(name="Định lý Pythagoras", latex=r"a^2 + b^2 = c^2", category="Hình học", description="Trong tam giác vuông, tổng bình phương hai cạnh góc vuông bằng bình phương cạnh huyền"),
                Formula(name="Diện tích hình tròn", latex=r"S = \pi r^2", category="Hình học", description="Diện tích hình tròn bán kính r"),
                Formula(name="Hệ thức lượng trong tam giác", latex=r"a^2 = b^2 + c^2 - 2bc\cos A", category="Hình học", description="Định lý côsin trong tam giác"),
                Formula(name="Đạo hàm", latex=r"(x^n)' = nx^{n-1}", category="Giải tích", description="Đạo hàm của x mũ n"),
                Formula(name="Tổ hợp", latex=r"C_n^k = \frac{n!}{k!(n-k)!}", category="Tổ hợp", description="Số tổ hợp chập k của n"),
            ]
            db.add_all(formulas)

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
app.include_router(courses_api.router, prefix="/api/courses", tags=["courses"])
app.include_router(gamification_api.router, prefix="/api/gamification", tags=["gamification"])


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
    }
