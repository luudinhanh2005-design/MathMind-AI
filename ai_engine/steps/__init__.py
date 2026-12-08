"""Bộ dựng lời giải từng bước tất định cho AI Tutor.

Mỗi builder chỉ trả lời khi nhận dạng được dạng bài *chắc chắn*. Nếu không
chắc chắn, builder trả ``None`` để pipeline dùng lời giải của model (được tách
bước riêng) — tuyệt đối không bịa bước hoặc bịa số.
"""

from ai_engine.steps.builder import build_solution  # noqa: F401

__all__ = ["build_solution"]
