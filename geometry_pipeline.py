"""Sinh spec hình học bằng LLM, kiểm tra ràng buộc và vẽ PNG.

Đây là lớp ghép giữa LLM và ``geometry.py``. LLM không vẽ ảnh; nó chỉ trả
JSON. Code chịu trách nhiệm giải ràng buộc, đánh giá độ tin cậy và render.
"""

from __future__ import annotations

import hashlib
import math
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


_PLANE_SHAPE_KEYWORDS = (
    "tam giác",
    "hình vuông",
    "hình chữ nhật",
    "hình thang",
    "hình bình hành",
    "hình thoi",
    "tứ giác",
    "đường tròn",
    "hình tròn",
    "tiếp tuyến",
    "cát tuyến",
)


def is_plane_geometry_problem(question: str) -> bool:
    """Bài hình học phẳng 2D cần vẽ hình (loại bài số, giải tích, lượng giác)."""
    text = str(question or "").strip()
    if not text:
        return False
    try:
        from geometry import is_3d_geometry_problem, is_geometry_problem

        if is_3d_geometry_problem(text) or not is_geometry_problem(text):
            return False
    except Exception:  # noqa: BLE001
        return False
    try:
        from ai_engine.geometry import parse as parse_geometry_problem

        problem = parse_geometry_problem(text)
        if getattr(problem, "objects", None):
            return True
    except Exception:  # noqa: BLE001 - parser lỗi thì dùng từ khoá hình học
        pass
    lowered = text.lower()
    return any(keyword in lowered for keyword in _PLANE_SHAPE_KEYWORDS)


def _default_output_path(question: str, solution: str) -> Path:
    digest = hashlib.sha256(
        f"{question}\n{solution}".encode("utf-8")
    ).hexdigest()[:16]
    return FIGURE_DIR / f"geo_{digest}.png"


def _spec_from_text(text: str) -> dict:
    raw = parse_spec(text)
    spec = normalize_spec(raw)
    spec = solve_constraints(spec)
    try:
        from math_constraints import validate_geometry_spec
        from math_constraints.status import Status
        report = validate_geometry_spec(spec)
        if report.overall_status is Status.FAIL:
            reason = "; ".join(report.get_failure_reasons()) or "GEO-08"
            raise GeometrySpecError(f"Spec hinh hoc khong hop le: {reason}")
    except GeometrySpecError:
        raise
    except Exception:
        pass
    return spec


_SUPPORTED_CONSTRAINT_TYPES = {
    "distance",
    "equal_length",
    "angle",
    "midpoint",
    "collinear",
    "parallel",
    "perpendicular",
    "on_circle",
    "point_on_line",
    "tangent",
    "tangent_line",
}


def _numeric_value(value: object) -> float | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, (int, float)):
        return float(value)
    if isinstance(value, str):
        try:
            return float(value.replace(",", ".").strip())
        except ValueError:
            return None
    return None


def _spec_span(points: dict) -> float:
    if len(points) < 2:
        return 1.0
    xs = [point[0] for point in points.values()]
    ys = [point[1] for point in points.values()]
    return max(max(xs) - min(xs), max(ys) - min(ys), 1.0)


def _angle_deg(vertex, first, second) -> float:
    ux, uy = first[0] - vertex[0], first[1] - vertex[1]
    vx, vy = second[0] - vertex[0], second[1] - vertex[1]
    nu = math.hypot(ux, uy)
    nv = math.hypot(vx, vy)
    if nu < 1e-12 or nv < 1e-12:
        return 0.0
    dot = max(-1.0, min(1.0, (ux * vx + uy * vy) / (nu * nv)))
    return math.degrees(math.acos(dot))


def spec_accuracy_issues(
    question: str,
    spec: dict,
    assessment: dict | None = None,
    tolerance: float = GEOMETRY_TOLERANCE,
) -> list[str]:
    """Kiểm chứng hình vẽ khớp dữ kiện đề bài.

    Trả danh sách lỗi; rỗng nghĩa là hình chính xác và đủ dữ kiện.
    """
    issues: list[str] = []
    points = spec.get("points") or {}
    scale = _spec_span(points)

    if assessment is not None and not assessment.get("valid", False):
        details = assessment.get("issues") or []
        issues.extend(details or [f"Có ràng buộc lệch (ngưỡng {tolerance})"])

    for index, constraint in enumerate(spec.get("constraints") or []):
        kind = (
            str(constraint.get("type", "")).strip().lower()
            if isinstance(constraint, dict)
            else ""
        )
        if kind not in _SUPPORTED_CONSTRAINT_TYPES:
            issues.append(
                f"Ràng buộc #{index + 1} không được hỗ trợ kiểm chứng: {kind or '?'}"
            )

    try:
        from math_constraints import validate_geometry_spec
        from math_constraints.status import Status

        report = validate_geometry_spec(spec)
        if report.overall_status is Status.FAIL:
            issues.extend(
                report.get_failure_reasons() or ["Hình tham chiếu điểm không hợp lệ"]
            )
    except Exception:  # noqa: BLE001 - thiếu package thì dựa vào kiểm tra bên dưới
        pass

    try:
        from ai_engine.geometry import parse as parse_geometry_problem

        problem = parse_geometry_problem(question)
    except Exception:  # noqa: BLE001 - parser lỗi thì vẫn kiểm tra ràng buộc
        problem = None

    if problem is not None:
        for obj in getattr(problem, "objects", []) or []:
            if getattr(obj, "type", "") == "point" and obj.id not in points:
                issues.append(f"Thiếu điểm {obj.id} trong hình")

        allowed = max(tolerance * scale, 1e-6)
        for given in getattr(problem, "givens", []) or []:
            rel = str(getattr(given, "relation", "")).strip().lower()
            value = getattr(given, "value", None)
            objs = [str(item) for item in (getattr(given, "objects", []) or [])]
            gpts = [str(item) for item in (getattr(given, "points", []) or [])]

            if rel == "length":
                number = _numeric_value(value)
                if number is None or len(objs) < 2:
                    continue
                first, second = objs[0], objs[1]
                if first not in points or second not in points:
                    issues.append(f"Thiếu điểm cho độ dài {first}{second}")
                    continue
                actual = math.dist(points[first], points[second])
                if abs(actual - number) > allowed:
                    issues.append(
                        f"Độ dài {first}{second} phải bằng {number:g} "
                        f"(hình đang là {actual:.3f})"
                    )
            elif rel == "right_angle":
                pts = gpts if len(gpts) >= 3 else objs
                if len(pts) < 3:
                    continue
                if any(point not in points for point in pts[:3]):
                    issues.append(
                        f"Thiếu điểm cho góc vuông {''.join(pts[:3])}"
                    )
                    continue
                angle = _angle_deg(points[pts[1]], points[pts[0]], points[pts[2]])
                if abs(angle - 90.0) > tolerance * 90.0:
                    issues.append(
                        f"Góc {pts[0]}{pts[1]}{pts[2]} phải vuông "
                        f"(hình đang là {angle:.1f}°)"
                    )
            elif rel == "point_coordinates":
                if objs and objs[0] in points and isinstance(value, (list, tuple)) and len(value) >= 2:
                    try:
                        tx, ty = float(value[0]), float(value[1])
                    except (TypeError, ValueError):
                        continue
                    px, py = points[objs[0]]
                    if abs(px - tx) > allowed or abs(py - ty) > allowed:
                        issues.append(
                            f"Điểm {objs[0]} phải ở ({tx:g}; {ty:g})"
                        )

    return list(dict.fromkeys(issues))


def _output_path(
    question: str, solution: str, output_path: str | Path | None
) -> Path:
    path = Path(output_path) if output_path else _default_output_path(question, solution)
    # Tên file do người dùng đặt có thể không có đuôi .png.
    if not path.suffix:
        path = path.with_suffix(".png")
    return path


def create_figure(
    question: str,
    solution: str = "",
    output_path: str | Path | None = None,
    providers: list[str] | None = None,
    model: str | None = None,
    use_cache: bool = True,
    tolerance: float = GEOMETRY_TOLERANCE,
) -> dict:
    """Tạo hình từ đề bài, chỉ trả về khi hình đã được kiểm chứng chính xác.

    Trả về dict gồm ``path``, ``spec``, ``assessment``, ``verified``, ``issues``
    và thông tin provider. Ném ``GeometrySpecError`` nếu không dựng được hình
    khớp dữ kiện đề bài.
    """
    if not GEOMETRY_ENABLED:
        raise GeometrySpecError("Tính năng vẽ hình đang tắt (GEOMETRY_ENABLED=0)")

    question = str(question or "").strip()
    if not question:
        raise GeometrySpecError("Câu hỏi rỗng")

    path = _output_path(question, solution, output_path)

    # Hình dựng tất định cho các cấu hình quen thuộc: không gọi LLM, luôn khớp đề.
    template = None
    try:
        from ai_engine.geometry.figure_templates import build_spec_from_question

        template = build_spec_from_question(question)
    except Exception:  # noqa: BLE001 - template lỗi thì quay về đường LLM
        template = None
    if template is not None:
        spec = solve_constraints(normalize_spec(template))
        assessment = assess_spec(spec, tolerance=tolerance)
        issues = spec_accuracy_issues(question, spec, assessment, tolerance=tolerance)
        if not issues:
            render_geometry(spec, path, title=spec.get("title") or None)
            return {
                "path": str(path.resolve()),
                "title": spec.get("title", ""),
                "spec": spec_to_dict(spec),
                "assessment": assessment,
                "verified": True,
                "issues": [],
                "provider": "deterministic",
                "model": "figure_template",
                "cached": False,
            }

    # Đường LLM: kiểm chứng và sửa tối đa 3 lượt; không trả hình chưa kiểm chứng.
    max_attempts = 3
    raw_text = ""
    issues: list[str] = []
    spec: dict | None = None
    assessment: dict | None = None
    result = None
    messages = build_geometry_spec_messages(question, solution)
    for attempt in range(max_attempts):
        try:
            if attempt == 0:
                result = router.generate(
                    messages,
                    providers=providers,
                    model=model,
                    temperature=0.1,
                    max_tokens=GEOMETRY_MAX_SPEC_TOKENS,
                    use_cache=use_cache,
                )
            else:
                repair_messages = build_geometry_spec_repair_messages(
                    question, raw_text, issues, solution
                )
                result = router.generate(
                    repair_messages,
                    providers=providers,
                    model=model,
                    temperature=0.1,
                    max_tokens=GEOMETRY_MAX_SPEC_TOKENS,
                    use_cache=use_cache,
                )
        except router.AllProvidersFailed:
            if attempt == 0:
                raise
            break

        raw_text = result.text
        try:
            spec = _spec_from_text(raw_text)
            assessment = assess_spec(spec, tolerance=tolerance)
            issues = spec_accuracy_issues(
                question, spec, assessment, tolerance=tolerance
            )
        except GeometrySpecError as error:
            spec = None
            assessment = None
            issues = [str(error)]
        if spec is not None and not issues:
            break

    if spec is None or assessment is None or issues:
        reason = "; ".join(issues[:5]) or "Không kiểm chứng được hình vẽ"
        raise GeometrySpecError(f"Không dựng được hình chính xác: {reason}")

    render_geometry(spec, path, title=spec.get("title") or None)
    return {
        "path": str(path.resolve()),
        "title": spec.get("title", ""),
        "spec": spec_to_dict(spec),
        "assessment": assessment,
        "verified": True,
        "issues": [],
        "provider": result.provider if result is not None else "",
        "model": result.model if result is not None else "",
        "cached": result.cached if result is not None else False,
    }


def safe_filename(text: str, max_length: int = 40) -> str:
    cleaned = re.sub(r"[^0-9a-zA-ZÀ-ỹ_-]+", "_", str(text)).strip("_")
    return cleaned[:max_length] or "hinh"
