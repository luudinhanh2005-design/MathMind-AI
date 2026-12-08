"""API giám sát hệ thống dành cho admin (hardware, model, DB).

Chỉ trả thông tin vận hành thật, không trả secret hay API key.
"""

from __future__ import annotations

import platform
import shutil
import time
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException

from app.core.security import get_current_user, get_db
from app.models.chat import ChatMessage, ChatSession
from app.models.practice import PracticeAttempt
from app.models.teacher import TeacherAssignment, TeacherClass
from app.models.user import User

router = APIRouter()

_STARTED_AT = time.time()


def _require_admin(current_user=Depends(get_current_user)):
    if not (
        getattr(current_user, "is_superuser", False)
        or str(getattr(current_user, "role", "")).lower() == "admin"
    ):
        raise HTTPException(status_code=403, detail="Chỉ admin mới truy cập")


@router.get("/hardware", tags=["monitoring"])
def monitoring_hardware(_=Depends(_require_admin)):
    """Thông tin phần cứng thật + thiết bị đang phục vụ inference."""
    from ai_engine.llm import model_manager
    from ai_engine.llm.hardware_manager import detect_hardware

    hardware = detect_hardware()
    try:
        runtime = model_manager.runtime_device_info()
    except Exception as error:  # noqa: BLE001 - không để monitoring làm chết API
        runtime = {"error": f"{type(error).__name__}: {error}"}
    try:
        server_running = bool(model_manager.server_is_up())
    except Exception:  # noqa: BLE001
        server_running = False
    return {
        "hardware": hardware.to_dict(),
        "runtime": runtime,
        "server_running": server_running,
    }


@router.get("/system", tags=["monitoring"])
def monitoring_system(_=Depends(_require_admin), db=Depends(get_db)):
    """Số liệu vận hành: uptime, CPU/RAM, dung lượng đĩa và số bản ghi DB."""
    counts = {
        "users": db.query(User).count(),
        "chat_sessions": db.query(ChatSession).count(),
        "chat_messages": db.query(ChatMessage).count(),
        "practice_attempts": db.query(PracticeAttempt).count(),
        "teacher_classes": db.query(TeacherClass).count(),
        "teacher_assignments": db.query(TeacherAssignment).count(),
    }

    process_memory_mb = None
    cpu_percent = None
    try:
        import psutil

        process = psutil.Process()
        process_memory_mb = round(process.memory_info().rss / (1024 * 1024), 1)
        cpu_percent = psutil.cpu_percent(interval=0.1)
    except Exception:  # noqa: BLE001 - psutil là tùy chọn
        pass

    disk = shutil.disk_usage(Path(__file__).resolve().parents[3])
    return {
        "uptime_seconds": round(time.time() - _STARTED_AT, 1),
        "python": platform.python_version(),
        "platform": platform.platform(),
        "cpu_count": __import__("os").cpu_count(),
        "cpu_percent": cpu_percent,
        "process_memory_mb": process_memory_mb,
        "disk": {
            "total_gb": round(disk.total / (1024**3), 2),
            "free_gb": round(disk.free / (1024**3), 2),
            "used_percent": round(disk.used / disk.total * 100, 1) if disk.total else 0,
        },
        "db_counts": counts,
    }
