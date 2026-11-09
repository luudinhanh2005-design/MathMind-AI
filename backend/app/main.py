"""FastAPI application entry point."""

from __future__ import annotations

from fastapi import FastAPI, Depends
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import DATABASE_URL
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

app = FastAPI(
    title="MathMind AI API",
    description="Backend API cho nền tảng học toán AI MathMind AI",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("startup")
def on_startup() -> None:
    init_db()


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


@app.get("/health", tags=["system"])
def health():
    return {"status": "ok", "service": "mathmind-ai"}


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
