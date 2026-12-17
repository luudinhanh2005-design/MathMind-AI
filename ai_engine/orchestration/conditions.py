"""Phân loại dạng bài và điều kiện chuyển node."""

from __future__ import annotations

import re
from typing import Any

from ai_engine.verification.answer_evaluator import (
    NEED_CLOUD_FALLBACK,
    NEED_RETRY,
    PASS,
)


def analyze_question(question: str) -> dict[str, Any]:
    text = str(question or "").lower()
    qtype = "general"
    patterns = [
        ("geometry", r"hình\s+học|tam\s+giác|tứ\s+giác|đường\s+tròn|hình\s+thang|hình\s+chữ\s+nhật|hình\s+vuông|thể\s+tích|diện\s+tích|chu\s+vi|đường\s+cao|phân\s+giác|tiếp\s+tuyến"),
        ("graph", r"đồ\s+thị|khảo\s+sát\s+hàm|hàm\s+số|parabol|tiệm\s+cận|cực\s+trị"),
        ("calculus", r"đạo\s+hàm|tích\s+phân|nguyên\s+hàm|giới\s+hạn|vi\s+phân|chuỗi"),
        ("probability", r"xác\s+suất|tổ\s+hợp|chỉnh\s+hợp|hoán\s+vị|giai\s+thừa|bao\s+nhiêu\s+cách"),
        ("number_theory", r"nguyên\s+tố|ước\s+chung|bội\s+chung|đồng\s+dư|chia\s+hết|thừa\s+số"),
        ("algebra", r"phương\s+trình|hệ\s+phương\s+trình|bất\s+phương\s+trình|đa\s+thức|rút\s+gọn|phân\s+tích\s+đa\s+thức"),
    ]
    for name, pattern in patterns:
        if re.search(pattern, text):
            qtype = name
            break
    return {
        "question_type": qtype,
        "geometry_3d": bool(
            re.search(r"hình\s+chóp|hình\s+lăng\s+trụ|hình\s+hộp|không\s+gian|3d", text)
        ),
    }


def after_local(state: dict[str, Any]) -> str:
    if state.get("local_error"):
        return NEED_CLOUD_FALLBACK
    evaluation = state.get("local_evaluation") or {}
    status = str(evaluation.get("status", ""))
    if status == NEED_RETRY:
        return NEED_RETRY
    if status == NEED_CLOUD_FALLBACK:
        return NEED_CLOUD_FALLBACK
    if status == PASS:
        return PASS
    return "FAILED"


def after_retry(state: dict[str, Any]) -> str:
    if state.get("local_error"):
        return NEED_CLOUD_FALLBACK
    evaluation = state.get("local_evaluation") or {}
    status = str(evaluation.get("status", ""))
    if status == PASS:
        return PASS
    return NEED_CLOUD_FALLBACK


def after_cloud(state: dict[str, Any]) -> str:
    if state.get("cloud_error"):
        return "FAILED"
    evaluation = state.get("cloud_evaluation") or {}
    return str(evaluation.get("status", "FAILED"))


def after_cloud_primary(state: dict[str, Any]) -> str:
    """Điều kiện sau cloud_solve trong chế độ cloud_first.

    PASS -> verify. Mọi trường hợp còn lại -> local fallback.
    (Fallback chỉ do lỗi API/không có đáp án/verify fail; router đã tự thử Groq->Gemini.)
    """
    if state.get("cloud_skipped") == "tool_reference":
        return PASS
    if state.get("cloud_error"):
        return "FALLBACK_TO_LOCAL"
    evaluation = state.get("cloud_evaluation") or {}
    status = str(evaluation.get("status", ""))
    if status == PASS:
        return PASS
    return "FALLBACK_TO_LOCAL"


def route_after_evaluation(state: dict[str, Any]) -> str:
    return after_local(state)
