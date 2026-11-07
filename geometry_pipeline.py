"""Sinh spec hình học bằng LLM, kiểm tra ràng buộc và vẽ PNG.

Đây là lớp ghép giữa LLM và ``geometry.py``. LLM không vẽ ảnh; nó chỉ trả
JSON. Code chịu trách nhiệm giải ràng buộc, đánh giá độ tin cậy và render.
"""

from __future__ import annotations

import hashlib
import re
from pathlib import Path

import router
from config import (
    FIGURE_DIR,
    GEOMETRY_ENABLED,
    GEOMETRY_MAX_SPEC_TOKENS,
    GEOMETRY_TOLERANCE,
)
from geometry import (
    GeometrySpecError,
    assess_spec,
    normalize_spec,
    parse_spec,
    render_geometry,
    solve_constraints,
    spec_to_dict,
)
from prompts import (
    build_geometry_spec_messages,
    build_geometry_spec_repair_messages,
)


def _default_output_path(question: str, solution: str) -> Path:
    digest = hashlib.sha256(
        f"{question}\n{solution}".encode("utf-8")
    ).hexdigest()[:16]
    return FIGURE_DIR / f"geo_{digest}.png"


def _spec_from_text(text: str) -> dict:
    raw = parse_spec(text)
    spec = normalize_spec(raw)
    spec = solve_constraints(spec)
    return spec


def create_figure(
    question: str,
    solution: str = "",
    output_path: str | Path | None = None,
    providers: list[str] | None = None,
    model: str | None = None,
    use_cache: bool = True,
    tolerance: float = GEOMETRY_TOLERANCE,
) -> dict:
    """Tạo hình từ đề bài.

    Trả về dict gồm ``path``, ``spec``, ``assessment`` và thông tin provider.
    Ném ``GeometrySpecError`` nếu LLM không trả JSON hình học hợp lệ.
    """
    if not GEOMETRY_ENABLED:
        raise GeometrySpecError("Tính năng vẽ hình đang tắt (GEOMETRY_ENABLED=0)")

    question = str(question or "").strip()
    if not question:
        raise GeometrySpecError("Câu hỏi rỗng")

    messages = build_geometry_spec_messages(question, solution)
    result = router.generate(
        messages,
        providers=providers,
        model=model,
        temperature=0.1,
        max_tokens=GEOMETRY_MAX_SPEC_TOKENS,
        use_cache=use_cache,
    )

    spec = _spec_from_text(result.text)
    assessment = assess_spec(spec, tolerance=tolerance)

    if not assessment["valid"]:
        # Một lần sửa có kiểm soát: gửi lại JSON + lỗi ràng buộc.
        try:
            repair_messages = build_geometry_spec_repair_messages(
                question,
                result.text,
                assessment.get("issues") or ["Hình chưa thoả ràng buộc"],
                solution,
            )
            repaired = router.generate(
                repair_messages,
                providers=providers,
                model=model,
                temperature=0.1,
                max_tokens=GEOMETRY_MAX_SPEC_TOKENS,
                use_cache=use_cache,
            )
            repaired_spec = _spec_from_text(repaired.text)
            repaired_assessment = assess_spec(repaired_spec, tolerance=tolerance)
            if (
                repaired_assessment.get("max_residual") is not None
                and (
                    assessment.get("max_residual") is None
                    or repaired_assessment["max_residual"]
                    < assessment["max_residual"]
                )
            ):
                spec = repaired_spec
                assessment = repaired_assessment
                result = repaired
        except (GeometrySpecError, router.AllProvidersFailed):
            pass

    path = Path(output_path) if output_path else _default_output_path(question, solution)
    # Tên file do người dùng đặt có thể không có đuôi .png.
    if not path.suffix:
        path = path.with_suffix(".png")
    render_geometry(spec, path, title=spec.get("title") or None)

    return {
        "path": str(path.resolve()),
        "title": spec.get("title", ""),
        "spec": spec_to_dict(spec),
        "assessment": assessment,
        "provider": result.provider,
        "model": result.model,
        "cached": result.cached,
    }


def safe_filename(text: str, max_length: int = 40) -> str:
    cleaned = re.sub(r"[^0-9a-zA-ZÀ-ỹ_-]+", "_", str(text)).strip("_")
    return cleaned[:max_length] or "hinh"
