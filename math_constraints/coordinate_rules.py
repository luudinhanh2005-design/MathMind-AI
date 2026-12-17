"""Rule hình giải tích đọc từ văn bản có toạ độ rõ ràng (OXY/OXYZ).

Chỉ nhận dạng khi đề ghi đúng dạng ``A(1; 2)``, ``d: y = 2x + 1``,
``d: 2x - y + 1 = 0``, ``(P): x + y + z - 3 = 0`` và câu khẳng định
``A thuộc d`` / ``d đi qua A``. Thiếu bất kỳ mảnh nào → không kết luận.
"""

from __future__ import annotations

import re
from typing import Iterable

from .analytic import (
    check_point_on_line,
    check_point_on_line_slope,
    check_point_on_plane,
)
from .context import normalize_text
from .status import ConstraintResult

_NUM = r"[+-]?\d+(?:[.,]\d+)?"
_TERM = r"[+-]?\s*(?:\d+(?:[.,]\d+)?)?"


def _num(value: str) -> float | None:
    try:
        number = float(value.replace(" ", "").replace(",", "."))
    except (TypeError, ValueError):
        return None
    return number


def _signed(value: str | None) -> float | None:
    """Chuyển hệ số dạng ``""``, ``"+"``, ``"-"``, ``"- 2"`` thành số."""

    if value is None:
        return 1.0
    text = value.replace(" ", "")
    if text in {"", "+"}:
        return 1.0
    if text == "-":
        return -1.0
    return _num(text)


def _parse_points_2d(text: str) -> dict[str, tuple[float, float]]:
    points: dict[str, tuple[float, float]] = {}
    for match in re.finditer(
        rf"\b([a-z])\s*\(\s*({_NUM})\s*[;:,]\s*({_NUM})\s*\)",
        text,
    ):
        x = _num(match.group(2))
        y = _num(match.group(3))
        if x is not None and y is not None:
            points.setdefault(match.group(1), (x, y))
    return points


def _parse_points_3d(text: str) -> dict[str, tuple[float, float, float]]:
    points: dict[str, tuple[float, float, float]] = {}
    for match in re.finditer(
        rf"\b([a-z])\s*\(\s*({_NUM})\s*[;:,]\s*({_NUM})\s*[;:,]\s*({_NUM})\s*\)",
        text,
    ):
        values = [_num(match.group(index)) for index in (2, 3, 4)]
        if all(value is not None for value in values):
            points.setdefault(match.group(1), tuple(values))  # type: ignore[arg-type]
    return points


def _parse_lines_2d(
    text: str,
) -> tuple[dict[str, tuple[float, float]], dict[str, tuple[float, float, float]]]:
    slope_lines: dict[str, tuple[float, float]] = {}
    general_lines: dict[str, tuple[float, float, float]] = {}

    for match in re.finditer(
        rf"\b([a-z])\s*:\s*y\s*=\s*({_TERM})\s*\*?\s*x\s*"
        rf"([+-]\s*\d+(?:[.,]\d+)?)?",
        text,
    ):
        slope = _signed(match.group(2))
        intercept = _num(match.group(3)) if match.group(3) else 0.0
        if slope is not None and intercept is not None:
            slope_lines.setdefault(match.group(1), (slope, intercept))

    for match in re.finditer(
        rf"\b([a-z])\s*:\s*({_TERM})\s*\*?\s*x\s*({_TERM})\s*\*?\s*y\s*"
        rf"([+-]\s*\d+(?:[.,]\d+)?)?\s*=\s*0",
        text,
    ):
        a = _signed(match.group(2))
        b = _signed(match.group(3))
        c = _num(match.group(4)) if match.group(4) else 0.0
        if a is not None and b is not None and c is not None:
            general_lines.setdefault(match.group(1), (a, b, c))

    return slope_lines, general_lines


def _parse_planes_3d(
    text: str,
) -> dict[str, tuple[float, float, float, float]]:
    planes: dict[str, tuple[float, float, float, float]] = {}
    for match in re.finditer(
        rf"\(?([a-z])\)?\s*:\s*({_TERM})\s*\*?\s*x\s*({_TERM})\s*\*?\s*y\s*"
        rf"({_TERM})\s*\*?\s*z\s*([+-]\s*\d+(?:[.,]\d+)?)?\s*=\s*0",
        text,
    ):
        a = _signed(match.group(2))
        b = _signed(match.group(3))
        c = _signed(match.group(4))
        d = _num(match.group(5)) if match.group(5) else 0.0
        if None not in (a, b, c, d):
            planes.setdefault(match.group(1), (a, b, c, d))  # type: ignore[arg-type]
    return planes


def _memberships(
    text: str,
    points: Iterable[str],
    targets: Iterable[str],
) -> set[tuple[str, str]]:
    point_keys = set(points)
    target_keys = set(targets)
    pairs: set[tuple[str, str]] = set()

    for match in re.finditer(
        r"\b([a-z])\s*(?P<neg>khong\s+|chua\s+)?"
        r"(?:thuoc|nam tren|nam trong|∈)\s*"
        r"(?:duong thang\s*|mat phang\s*)?\(?([a-z])\)?",
        text,
    ):
        if match.group("neg"):
            continue
        point, target = match.group(1), match.group(3)
        if point in point_keys and target in target_keys:
            pairs.add((point, target))

    for match in re.finditer(
        r"\b([a-z])\s*(?P<neg>khong\s+|chua\s+)?di qua\s*([a-z])\b", text
    ):
        if match.group("neg"):
            continue
        target, point = match.group(1), match.group(3)
        if point in point_keys and target in target_keys:
            pairs.add((point, target))

    return pairs


def check_coordinate_givens(question: str) -> list[ConstraintResult]:
    """Chạy OXY-01/OXYZ-01 trên dữ kiện toạ độ đọc trực tiếp từ đề."""

    if not question or "(" not in question:
        return []
    text = normalize_text(question)

    results: list[ConstraintResult] = []

    # --- Oxy ---
    points_2d = _parse_points_2d(text)
    slope_lines, general_lines = _parse_lines_2d(text)
    line_keys = set(slope_lines) | set(general_lines)
    if points_2d and line_keys:
        for point, line in _memberships(text, points_2d, line_keys):
            x, y = points_2d[point]
            if line in slope_lines:
                slope, intercept = slope_lines[line]
                results.append(
                    check_point_on_line_slope(x, y, slope, intercept)
                )
            if line in general_lines:
                a, b, c = general_lines[line]
                results.append(check_point_on_line(x, y, a, b, c))

    # --- Oxyz ---
    points_3d = _parse_points_3d(text)
    planes = _parse_planes_3d(text)
    if points_3d and planes:
        for point, plane in _memberships(text, points_3d, planes):
            x, y, z = points_3d[point]
            a, b, c, d = planes[plane]
            results.append(check_point_on_plane(x, y, z, a, b, c, d))

    return results
