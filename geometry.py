"""Dựng và vẽ hình học phẳng 2D từ mô tả có cấu trúc.

Module này cố tình **không** dùng model sinh ảnh. LLM chỉ đề xuất toạ độ và
ràng buộc; phần còn lại do code kiểm tra bằng số học rồi vẽ bằng matplotlib.
Nhờ vậy hình có thể kiểm chứng, tái lập và chạy hoàn toàn local.

Pipeline:
    JSON spec -> normalize -> solve constraints (scipy) -> assess -> render PNG
"""

from __future__ import annotations

import json
import math
import re
from pathlib import Path
from typing import Any, Iterable, Sequence

from config import GEOMETRY_DPI, GEOMETRY_TOLERANCE

Point = tuple[float, float]


class GeometrySpecError(ValueError):
    """Spec hình học không hợp lệ hoặc thiếu dữ liệu bắt buộc."""


# ---------------------------------------------------------------------------
# Parse / normalize
# ---------------------------------------------------------------------------
def extract_json_object(text: str) -> dict:
    """Lấy object JSON đầu tiên trong câu trả lời LLM.

    Chấp nhận cả markdown fence ```json ... ``` và văn bản thừa xung quanh.
    """
    raw = str(text or "").strip()
    raw = re.sub(r"^```(?:json)?\s*", "", raw, flags=re.IGNORECASE)
    raw = re.sub(r"\s*```$", "", raw)
    start = raw.find("{")
    if start < 0:
        raise GeometrySpecError("Không tìm thấy JSON trong câu trả lời")
    depth = 0
    in_string = False
    escaped = False
    for index in range(start, len(raw)):
        char = raw[index]
        if in_string:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                in_string = False
            continue
        if char == '"':
            in_string = True
        elif char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                try:
                    value = json.loads(raw[start : index + 1])
                except json.JSONDecodeError as error:
                    raise GeometrySpecError(f"JSON lỗi: {error}") from error
                if not isinstance(value, dict):
                    raise GeometrySpecError("JSON gốc phải là object")
                return value
    raise GeometrySpecError("JSON không đóng ngoặc")


def parse_spec(text: str) -> dict:
    spec = extract_json_object(text)
    if spec.get("error") == "not_geometry":
        raise GeometrySpecError("Đề bài không phải hình học phẳng")
    return spec


def _as_float(value: Any) -> float:
    try:
        number = float(value)
    except (TypeError, ValueError) as error:
        raise GeometrySpecError(f"Toạ độ không hợp lệ: {value!r}") from error
    if not math.isfinite(number):
        raise GeometrySpecError(f"Toạ độ không hữu hạn: {value!r}")
    return number


def _parse_point(value: Any) -> Point:
    if isinstance(value, dict):
        if "x" in value and "y" in value:
            return (_as_float(value["x"]), _as_float(value["y"]))
        raise GeometrySpecError(f"Điểm thiếu x/y: {value!r}")
    if isinstance(value, (list, tuple)) and len(value) >= 2:
        return (_as_float(value[0]), _as_float(value[1]))
    raise GeometrySpecError(f"Điểm không hợp lệ: {value!r}")


def normalize_spec(raw: dict) -> dict:
    """Chuẩn hoá nhiều kiểu viết khác nhau của LLM về một schema."""
    points: dict[str, Point] = {}
    raw_points = raw.get("points") or {}
    if isinstance(raw_points, dict):
        for name, value in raw_points.items():
            points[str(name)] = _parse_point(value)
    elif isinstance(raw_points, list):
        for item in raw_points:
            if isinstance(item, dict) and "name" in item:
                points[str(item["name"])] = _parse_point(item)
            elif isinstance(item, (list, tuple)) and len(item) >= 3:
                points[str(item[0])] = _parse_point([item[1], item[2]])
            else:
                raise GeometrySpecError(f"Phần tử points không hợp lệ: {item!r}")
    else:
        raise GeometrySpecError("Thiếu 'points'")

    if len(points) < 2:
        raise GeometrySpecError("Cần ít nhất 2 điểm để vẽ hình")

    def refs(value: Any) -> list[str]:
        if isinstance(value, str):
            return [part for part in re.split(r"[\s,]+", value) if part]
        if isinstance(value, (list, tuple)):
            return [str(item) for item in value]
        raise GeometrySpecError(f"Danh sách điểm không hợp lệ: {value!r}")

    def normalize_shape(item: Any, key: str = "points") -> dict:
        if isinstance(item, (list, tuple)):
            return {key: refs(item)}
        if isinstance(item, dict):
            result = dict(item)
            if key in result:
                result[key] = refs(result[key])
            elif "through" in result and key == "points":
                result[key] = refs(result["through"])
            else:
                raise GeometrySpecError(f"Thiếu '{key}' trong {item!r}")
            return result
        raise GeometrySpecError(f"Hình không hợp lệ: {item!r}")

    segments = [normalize_shape(item) for item in (raw.get("segments") or [])]
    lines = [normalize_shape(item) for item in (raw.get("lines") or [])]
    polygons = [normalize_shape(item) for item in (raw.get("polygons") or [])]

    circles: list[dict] = []
    for item in raw.get("circles") or []:
        if not isinstance(item, dict):
            raise GeometrySpecError(f"Đường tròn không hợp lệ: {item!r}")
        circle = dict(item)
        if "center" not in circle:
            raise GeometrySpecError(f"Đường tròn thiếu tâm: {item!r}")
        circle["center"] = str(circle["center"])
        if "radius" not in circle and "through" in circle:
            through = refs(circle["through"])
            circle["through"] = through
            center = points.get(circle["center"])
            if center is None:
                raise GeometrySpecError(f"Không thấy tâm {circle['center']}")
            if not through:
                raise GeometrySpecError("Đường tròn 'through' rỗng")
            if through[0] not in points:
                raise GeometrySpecError(f"Không thấy điểm {through[0]}")
            circle["radius"] = math.dist(center, points[through[0]])
        if "radius" not in circle:
            raise GeometrySpecError(f"Đường tròn thiếu bán kính: {item!r}")
        circle["radius"] = _as_float(circle["radius"])
        circles.append(circle)

    arcs: list[dict] = []
    for item in raw.get("arcs") or []:
        if not isinstance(item, dict) or "center" not in item:
            raise GeometrySpecError(f"Cung không hợp lệ: {item!r}")
        arc = dict(item)
        arc["center"] = str(arc["center"])
        arc["radius"] = _as_float(arc.get("radius", 0))
        if arc["radius"] <= 0:
            raise GeometrySpecError(f"Cung thiếu bán kính dương: {item!r}")
        arc["start_angle"] = _as_float(arc.get("start_angle", 0))
        arc["end_angle"] = _as_float(arc.get("end_angle", 90))
        arcs.append(arc)

    marks = list(raw.get("marks") or [])
    constraints = list(raw.get("constraints") or [])

    # Kiểm tra mọi tham chiếu điểm đều tồn tại.
    for kind, shapes in (("segments", segments), ("lines", lines), ("polygons", polygons)):
        for shape in shapes:
            for name in shape.get("points", []):
                if name not in points:
                    raise GeometrySpecError(f"{kind} tham chiếu điểm lạ {name}")
    for mark in marks:
        if not isinstance(mark, dict):
            continue
        if "vertex" in mark and str(mark["vertex"]) not in points:
            raise GeometrySpecError(f"mark tham chiếu điểm lạ {mark['vertex']}")
        if "segment" in mark:
            for name in refs(mark["segment"]):
                if name not in points:
                    raise GeometrySpecError(f"mark tham chiếu điểm lạ {name}")

    return {
        "title": str(raw.get("title", "") or ""),
        "points": points,
        "segments": segments,
        "lines": lines,
        "circles": circles,
        "arcs": arcs,
        "polygons": polygons,
        "marks": marks,
        "constraints": constraints,
    }


# ---------------------------------------------------------------------------
# Constraint solving / assessment
# ---------------------------------------------------------------------------
def _unit(a: Point, b: Point) -> Point:
    dx, dy = b[0] - a[0], b[1] - a[1]
    norm = math.hypot(dx, dy)
    if norm < 1e-12:
        return (0.0, 0.0)
    return (dx / norm, dy / norm)


def _angle_deg(vertex: Point, first: Point, second: Point) -> float:
    ux, uy = _unit(vertex, first)
    vx, vy = _unit(vertex, second)
    dot = max(-1.0, min(1.0, ux * vx + uy * vy))
    return math.degrees(math.acos(dot))


def _ray_point(vertex: str, ray: str, points: dict[str, Point]) -> str:
    """Chấp nhận 'AB' hoặc 'B' cho tia từ A."""
    if ray in points:
        return ray
    if len(ray) == 2 and ray[0] == vertex and ray[1] in points:
        return ray[1]
    if len(ray) >= 2 and ray[0] == vertex:
        candidate = ray[1:]
        if candidate in points:
            return candidate
    raise GeometrySpecError(f"Không hiểu tia {ray!r} từ {vertex}")


def _segment_points(value: Any) -> list[str]:
    if isinstance(value, (list, tuple)):
        return [str(item) for item in value]
    if isinstance(value, dict) and "points" in value:
        return [str(item) for item in value["points"]]
    raise GeometrySpecError(f"Đoạn thẳng không hợp lệ: {value!r}")


def _constraint_residuals(
    spec: dict, points: dict[str, Point], scale: float
) -> list[float]:
    residuals: list[float] = []
    safe_scale = max(scale, 1e-9)

    def get(name: str) -> Point:
        if name not in points:
            raise GeometrySpecError(f"Không thấy điểm {name}")
        return points[name]

    for index, constraint in enumerate(spec.get("constraints") or []):
        if not isinstance(constraint, dict):
            raise GeometrySpecError(f"Ràng buộc #{index + 1} không phải object")
        kind = str(constraint.get("type", "")).strip().lower()

        if kind == "distance":
            a, b = str(constraint["a"]), str(constraint["b"])
            value = _as_float(constraint["value"])
            residuals.append((math.dist(get(a), get(b)) - value) / safe_scale)
        elif kind == "equal_length":
            pairs = [_segment_points(item) for item in constraint["segments"]]
            if len(pairs) < 2 or any(len(pair) < 2 for pair in pairs):
                raise GeometrySpecError("equal_length cần ít nhất 2 đoạn")
            lengths = [math.dist(get(pair[0]), get(pair[1])) for pair in pairs]
            for length in lengths[1:]:
                residuals.append((length - lengths[0]) / safe_scale)
        elif kind == "angle":
            vertex = str(constraint["vertex"])
            arms = constraint.get("arms") or []
            if len(arms) < 2:
                raise GeometrySpecError("angle cần 2 tia")
            first = _ray_point(vertex, str(arms[0]), points)
            second = _ray_point(vertex, str(arms[1]), points)
            value = _as_float(constraint["value"])
            residuals.append((_angle_deg(get(vertex), get(first), get(second)) - value) / 90.0)
        elif kind == "midpoint":
            point = str(constraint["point"])
            of = [str(item) for item in constraint["of"]]
            if len(of) != 2:
                raise GeometrySpecError("midpoint cần đúng 2 điểm")
            target = (
                (get(of[0])[0] + get(of[1])[0]) / 2.0,
                (get(of[0])[1] + get(of[1])[1]) / 2.0,
            )
            residuals.append((get(point)[0] - target[0]) / safe_scale)
            residuals.append((get(point)[1] - target[1]) / safe_scale)
        elif kind == "collinear":
            names = [str(item) for item in constraint["points"]]
            if len(names) < 3:
                raise GeometrySpecError("collinear cần ít nhất 3 điểm")
            base = get(names[0])
            for name in names[1:]:
                ux, uy = _unit(base, get(name))
                for other in names[1:]:
                    if other == name:
                        continue
                    vx, vy = _unit(base, get(other))
                    residuals.append(ux * vy - uy * vx)
        elif kind in {"parallel", "perpendicular"}:
            pairs = [_segment_points(item) for item in constraint["segments"]]
            if len(pairs) != 2:
                raise GeometrySpecError(f"{kind} cần đúng 2 đoạn")
            ux, uy = _unit(get(pairs[0][0]), get(pairs[0][1]))
            vx, vy = _unit(get(pairs[1][0]), get(pairs[1][1]))
            if kind == "parallel":
                residuals.append(ux * vy - uy * vx)
            else:
                residuals.append(ux * vx + uy * vy)
        elif kind == "on_circle":
            point = str(constraint["point"])
            center = str(constraint["center"])
            radius = _as_float(constraint["radius"])
            residuals.append((math.dist(get(point), get(center)) - radius) / safe_scale)
        elif kind == "point_on_line":
            point = str(constraint["point"])
            line = _segment_points(constraint.get("line") or constraint.get("points"))
            if len(line) < 2:
                raise GeometrySpecError("point_on_line cần 2 điểm")
            ux, uy = _unit(get(line[0]), get(line[1]))
            vx, vy = _unit(get(line[0]), get(point))
            residuals.append(ux * vy - uy * vx)
        elif kind in {"tangent", "tangent_line"}:
            center = str(constraint["center"])
            line = _segment_points(constraint.get("line") or constraint.get("points"))
            radius = _as_float(constraint["radius"])
            # Khoảng cách từ tâm tới đường thẳng = bán kính.
            (x1, y1), (x2, y2) = get(line[0]), get(line[1])
            px, py = get(center)
            length = math.hypot(x2 - x1, y2 - y1)
            if length < 1e-12:
                residuals.append(safe_scale)
            else:
                distance = abs((x2 - x1) * (y1 - py) - (x1 - px) * (y2 - y1)) / length
                residuals.append((distance - radius) / safe_scale)
        else:
            # Ràng buộc lạ: bỏ qua thay vì làm hỏng hình.
            continue

    return residuals


def _spec_scale(spec: dict) -> float:
    points = list(spec["points"].values())
    if len(points) < 2:
        return 1.0
    xs = [point[0] for point in points]
    ys = [point[1] for point in points]
    return max(max(xs) - min(xs), max(ys) - min(ys), 1.0)


def assess_spec(spec: dict, tolerance: float = GEOMETRY_TOLERANCE) -> dict:
    """Kiểm tra các ràng buộc trên toạ độ hiện tại."""
    scale = _spec_scale(spec)
    try:
        residuals = _constraint_residuals(spec, spec["points"], scale)
    except (GeometrySpecError, KeyError, TypeError, ValueError) as error:
        return {
            "valid": False,
            "max_residual": None,
            "confidence": "low",
            "issues": [str(error)],
        }

    max_residual = max((abs(value) for value in residuals), default=0.0)
    issues: list[str] = []
    if residuals:
        if max_residual > tolerance:
            issues.append(
                f"Có ràng buộc lệch {max_residual:.4f} (ngưỡng {tolerance})"
            )
    confidence = "high"
    if max_residual > tolerance:
        confidence = "medium" if max_residual <= tolerance * 3 else "low"
    return {
        "valid": max_residual <= tolerance,
        "max_residual": round(max_residual, 8),
        "confidence": confidence,
        "issues": issues,
    }


def solve_constraints(spec: dict, max_nfev: int = 300) -> dict:
    """Điều chỉnh toạ độ để thoả ràng buộc, giữ hình gần vị trí ban đầu."""
    try:
        import numpy as np
        from scipy.optimize import least_squares
    except ImportError:
        return spec

    names = list(spec["points"].keys())
    initial = np.array(
        [coordinate for name in names for coordinate in spec["points"][name]],
        dtype=float,
    )
    scale = _spec_scale(spec)

    def vector_to_points(vector: np.ndarray) -> dict[str, Point]:
        return {
            name: (float(vector[2 * i]), float(vector[2 * i + 1]))
            for i, name in enumerate(names)
        }

    def residual(vector: np.ndarray) -> np.ndarray:
        points = vector_to_points(vector)
        values = _constraint_residuals(spec, points, scale)
        # Giữ hình gần toạ độ gợi ý để không bị lật/xoay ngoài ý muốn.
        regularizer = 0.002 * (vector - initial) / scale
        return np.array(values + list(regularizer), dtype=float)

    if not spec.get("constraints"):
        return spec

    try:
        result = least_squares(
            residual,
            initial,
            max_nfev=max_nfev,
            xtol=1e-12,
            ftol=1e-12,
            gtol=1e-12,
        )
    except Exception:  # noqa: BLE001 - hình vẫn có thể vẽ tạm
        return spec

    solved = dict(spec)
    solved["points"] = vector_to_points(result.x)
    return solved


# ---------------------------------------------------------------------------
# Render
# ---------------------------------------------------------------------------
def _draw_mark(ax, mark: dict, points: dict[str, Point], scale: float) -> None:
    kind = str(mark.get("type", "")).strip().lower()
    color = "#1f2937"

    if kind == "right_angle" and "vertex" in mark:
        vertex = str(mark["vertex"])
        rays = mark.get("rays") or []
        if len(rays) < 2:
            return
        first = _ray_point(vertex, str(rays[0]), points)
        second = _ray_point(vertex, str(rays[1]), points)
        origin = points[vertex]
        ux, uy = _unit(origin, points[first])
        vx, vy = _unit(origin, points[second])
        size = 0.06 * scale
        p1 = (origin[0] + ux * size, origin[1] + uy * size)
        p2 = (p1[0] + vx * size, p1[1] + vy * size)
        p3 = (origin[0] + vx * size, origin[1] + vy * size)
        ax.plot([p1[0], p2[0], p3[0]], [p1[1], p2[1], p3[1]], color=color, lw=1.2)

    elif kind == "equal_ticks" and "segment" in mark:
        names = [str(item) for item in _segment_points(mark["segment"])]
        if len(names) < 2:
            return
        a, b = points[names[0]], points[names[1]]
        ux, uy = _unit(a, b)
        nx, ny = -uy, ux
        mid = ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2)
        count = max(1, int(mark.get("count", 1)))
        size = 0.05 * scale
        for offset in range(count):
            shift = (offset - (count - 1) / 2) * size * 0.7
            center = (mid[0] + ux * shift, mid[1] + uy * shift)
            ax.plot(
                [center[0] - nx * size, center[0] + nx * size],
                [center[1] - ny * size, center[1] + ny * size],
                color=color,
                lw=1.2,
            )

    elif kind == "angle_arc" and "vertex" in mark:
        vertex = str(mark["vertex"])
        rays = mark.get("rays") or []
        if len(rays) < 2:
            return
        first = _ray_point(vertex, str(rays[0]), points)
        second = _ray_point(vertex, str(rays[1]), points)
        origin = points[vertex]
        angle_first = math.degrees(
            math.atan2(points[first][1] - origin[1], points[first][0] - origin[0])
        )
        angle_second = math.degrees(
            math.atan2(points[second][1] - origin[1], points[second][0] - origin[0])
        )
        # Vẽ cung nhỏ giữa hai tia.
        delta = (angle_second - angle_first) % 360
        if delta > 180:
            angle_first, angle_second = angle_second, angle_first
            delta = 360 - delta
        radius = 0.10 * scale
        arc = __import__("matplotlib.patches", fromlist=["Arc"]).Arc(
            origin,
            2 * radius,
            2 * radius,
            theta1=angle_first,
            theta2=angle_first + delta,
            color=color,
            lw=1.2,
        )
        ax.add_patch(arc)


def render_geometry(
    spec: dict,
    output_path: str | Path,
    title: str | None = None,
    dpi: int = GEOMETRY_DPI,
) -> Path:
    """Vẽ spec đã chuẩn hoá ra file PNG. Trả về đường dẫn tuyệt đối."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.patches import Arc, Circle, Polygon

    points = spec["points"]
    scale = _spec_scale(spec)
    fig, ax = plt.subplots(figsize=(6.4, 6.4))

    # Đa giác (tô nhẹ nếu có yêu cầu).
    for polygon in spec.get("polygons", []):
        names = polygon["points"]
        coords = [points[name] for name in names]
        patch = Polygon(
            coords,
            closed=True,
            fill=bool(polygon.get("fill", False)),
            facecolor="#dbeafe" if polygon.get("fill", False) else "none",
            edgecolor="#1f2937",
            lw=1.8,
        )
        ax.add_patch(patch)

    # Đoạn thẳng.
    for segment in spec.get("segments", []):
        names = segment["points"]
        if len(names) < 2:
            continue
        coords = [points[name] for name in names]
        style = str(segment.get("style", "solid"))
        ax.plot(
            [point[0] for point in coords],
            [point[1] for point in coords],
            color="#1f2937",
            lw=1.8 if style != "dashed" else 1.2,
            linestyle="--" if style == "dashed" else "-",
            zorder=2,
        )

    # Đường thẳng kéo dài.
    for line in spec.get("lines", []):
        names = line.get("points", [])
        if len(names) < 2 or names[0] not in points or names[1] not in points:
            continue
        (x1, y1), (x2, y2) = points[names[0]], points[names[1]]
        dx, dy = x2 - x1, y2 - y1
        norm = math.hypot(dx, dy)
        if norm < 1e-12:
            continue
        ux, uy = dx / norm, dy / norm
        extend = scale * 1.5
        style = str(line.get("style", "solid"))
        ax.plot(
            [x1 - ux * extend, x2 + ux * extend],
            [y1 - uy * extend, y2 + uy * extend],
            color="#4b5563",
            lw=1.2,
            linestyle="--" if style == "dashed" else "-",
            zorder=1,
        )

    # Đường tròn.
    for circle in spec.get("circles", []):
        cname = circle.get("center")
        if cname not in points:
            continue
        radius = circle.get("radius")
        if not isinstance(radius, (int, float)) or radius <= 0:
            continue
        center = points[cname]
        ax.add_patch(
            Circle(
                center,
                radius,
                fill=False,
                edgecolor="#1f2937",
                lw=1.7,
                zorder=2,
            )
        )
        ax.plot(*center, "o", color="#1f2937", ms=3.5, zorder=4)
        ax.annotate(
            cname,
            center,
            textcoords="offset points",
            xytext=(5, 5),
            fontsize=11,
            fontweight="bold",
        )

    # Cung tròn.
    for arc in spec.get("arcs", []):
        cname = arc.get("center")
        if cname not in points:
            continue
        radius = arc.get("radius")
        if not isinstance(radius, (int, float)) or radius <= 0:
            continue
        ax.add_patch(
            Arc(
                points[cname],
                2 * radius,
                2 * radius,
                theta1=arc.get("start_angle", 0),
                theta2=arc.get("end_angle", 180),
                color="#1f2937",
                lw=1.5,
            )
        )

    # Nhãn điểm, đẩy ra xa tâm hình.
    if points:
        centroid = (
            sum(point[0] for point in points.values()) / len(points),
            sum(point[1] for point in points.values()) / len(points),
        )
        for name, point in points.items():
            ux, uy = _unit(centroid, point)
            if ux == 0 and uy == 0:
                ux, uy = 0.0, 1.0
            offset = 0.05 * scale
            label = (point[0] + ux * offset, point[1] + uy * offset)
            ax.plot(*point, "o", color="#111827", ms=4, zorder=5)
            ax.annotate(
                name,
                label,
                ha="center",
                va="center",
                fontsize=12,
                fontweight="bold",
                color="#111827",
                zorder=6,
            )

    for mark in spec.get("marks", []):
        try:
            _draw_mark(ax, mark, points, scale)
        except (GeometrySpecError, KeyError, TypeError, ValueError):
            continue

    xs = [point[0] for point in points.values()]
    ys = [point[1] for point in points.values()]
    for circle in spec.get("circles", []):
        cname=circle.get('center')
        if cname not in points:
            continue
        center = points[cname]
        radius = circle["radius"]
        xs.extend([center[0] - radius, center[0] + radius])
        ys.extend([center[1] - radius, center[1] + radius])
    margin = max(0.15 * max(max(xs) - min(xs), max(ys) - min(ys), 1.0), 0.5)
    ax.set_xlim(min(xs) - margin, max(xs) + margin)
    ax.set_ylim(min(ys) - margin, max(ys) + margin)
    ax.set_aspect("equal", adjustable="box")
    ax.axis("off")
    if title is None:
        title = spec.get("title", "")
    if title:
        ax.set_title(str(title), fontsize=11)

    fig.tight_layout()
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=dpi, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    return path.resolve()


# ---------------------------------------------------------------------------
# Heuristic
# ---------------------------------------------------------------------------
GEOMETRY_KEYWORDS = (
    "tam giác",
    "hình vuông",
    "hình chữ nhật",
    "hình thang",
    "hình bình hành",
    "hình thoi",
    "hình tròn",
    "đường tròn",
    "tứ giác",
    "đa giác",
    "lục giác",
    "ngũ giác",
    "góc",
    "vuông góc",
    "song song",
    "trung điểm",
    "trung tuyến",
    "đường cao",
    "phân giác",
    "tiếp tuyến",
    "cát tuyến",
    "nội tiếp",
    "ngoại tiếp",
    "đồng quy",
    "thẳng hàng",
    "chu vi",
    "diện tích",
)

GEOMETRY_3D_KEYWORDS = (
    "hình trụ",
    "hình nón",
    "hình cầu",
    "mặt cầu",
    "hình chóp",
    "lăng trụ",
    "tứ diện",
    "khối đa diện",
    "không gian",
    "thiết diện",
    "thể tích",
)


def is_geometry_problem(question: str) -> bool:
    """Nhận diện sơ bộ bài hình học phẳng 2D (loại bài khối tròn xoay/3D)."""
    text = str(question or "").lower()
    if is_3d_geometry_problem(text):
        return False
    return any(keyword in text for keyword in GEOMETRY_KEYWORDS)


def is_3d_geometry_problem(question: str) -> bool:
    text = str(question or "").lower()
    return any(keyword in text for keyword in GEOMETRY_3D_KEYWORDS)


def spec_to_dict(spec: dict) -> dict:
    """Chuyển spec sang cấu trúc JSON-friendly (points thành list)."""
    result = dict(spec)
    result["points"] = {name: [round(x, 6), round(y, 6)] for name, (x, y) in spec["points"].items()}
    return result
