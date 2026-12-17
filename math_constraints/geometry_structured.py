"""Kiểm tra ràng buộc hình học từ dữ liệu có cấu trúc.

Ưu tiên đọc ``GeometryProblem.givens/relations/objects`` (và
``GeometrySolution``) thay vì regex trên text. Nếu không có dữ liệu cấu trúc
hoặc dữ liệu không đủ, fallback về ``check_geometry_givens``.

Nguyên tắc: không đoán; thiếu dữ kiện thì bỏ qua hoặc ``UNKNOWN``.
"""

from __future__ import annotations

import time
from typing import Any, Iterable

from .analytic import (
    check_point_on_line,
    check_point_on_plane,
    check_vectors_parallel_2d,
    check_vectors_perpendicular_2d,
)
from .geometry_rules import (
    check_angle_side_order,
    check_geometry_givens,
    check_law_of_cosines,
    check_polygon_angle_sum,
    check_pythagoras,
    check_triangle_inequality,
)
from .status import (
    ConstraintReport,
    ConstraintResult,
    make_report,
    unknown_result,
)


def _get(obj: Any, key: str, default: Any = None) -> Any:
    if isinstance(obj, dict):
        return obj.get(key, default)
    return getattr(obj, key, default)


def _number(value: Any) -> float | None:
    try:
        number = float(value)
    except (TypeError, ValueError):
        return None
    if number != number or number in (float("inf"), float("-inf")):
        return None
    return number


def _iter_relations(problem: Any) -> list[Any]:
    relations: list[Any] = []
    for attribute in ("givens", "relations"):
        value = _get(problem, attribute)
        if isinstance(value, (list, tuple)):
            relations.extend(value)
    return relations


def _triangle_vertices(problem: Any) -> list[str]:
    vertices: list[str] = []
    objects = _get(problem, "objects") or []
    if not isinstance(objects, (list, tuple)):
        return vertices
    for obj in objects:
        if str(_get(obj, "type", "")).lower() != "triangle":
            continue
        identifier = str(_get(obj, "id", "")).strip().upper()
        if len(identifier) == 3 and identifier.isalpha() and identifier not in vertices:
            vertices.append(identifier)
    return vertices


def _collect_lengths(relations: Iterable[Any]) -> dict[frozenset[str], float]:
    lengths: dict[frozenset[str], float] = {}
    for relation in relations:
        if str(_get(relation, "relation", "")).lower() != "length":
            continue
        objects = _get(relation, "objects") or []
        value = _number(_get(relation, "value"))
        if len(objects) != 2 or value is None:
            continue
        first, second = str(objects[0]).upper(), str(objects[1]).upper()
        if first == second:
            continue
        lengths[frozenset((first, second))] = value
    return lengths


def _collect_angles(relations: Iterable[Any]) -> dict[str, float]:
    """Trả map ``đỉnh -> số đo góc`` (chỉ khi xác định được đỉnh)."""

    angles: dict[str, float] = {}
    for relation in relations:
        if str(_get(relation, "relation", "")).lower() != "angle":
            continue
        points = _get(relation, "points") or []
        value = _number(_get(relation, "value"))
        if value is None or not isinstance(points, (list, tuple)) or not points:
            continue
        vertex = points[1] if len(points) >= 3 else points[0]
        vertex = str(vertex).strip().upper()
        if len(vertex) == 1 and vertex.isalpha():
            angles[vertex] = value
    return angles


def _collect_right_vertices(relations: Iterable[Any]) -> set[str]:
    vertices: set[str] = set()
    for relation in relations:
        if str(_get(relation, "relation", "")).lower() != "right_angle":
            continue
        points = _get(relation, "points") or []
        if not isinstance(points, (list, tuple)) or not points:
            continue
        vertex = points[1] if len(points) >= 3 else points[0]
        vertex = str(vertex).strip().upper()
        if len(vertex) == 1 and vertex.isalpha():
            vertices.add(vertex)
    return vertices


def _side(
    lengths: dict[frozenset[str], float], first: str, second: str
) -> float | None:
    return lengths.get(frozenset((first.upper(), second.upper())))


def _collect_points(problem: Any) -> dict[str, tuple[float, ...]]:
    """Thu toạ độ điểm từ ``objects`` và quan hệ ``point_coordinates``."""

    points: dict[str, tuple[float, ...]] = {}

    objects = _get(problem, "objects") or []
    if isinstance(objects, (list, tuple)):
        for obj in objects:
            if str(_get(obj, "type", "")).lower() != "point":
                continue
            identifier = str(_get(obj, "id", "")).strip().upper()
            properties = _get(obj, "properties") or {}
            values = _get(properties, "coordinates")
            if not identifier or not isinstance(values, (list, tuple)):
                continue
            numbers = [_number(value) for value in values]
            if len(numbers) in (2, 3) and all(
                value is not None for value in numbers
            ):
                points.setdefault(identifier, tuple(numbers))  # type: ignore[arg-type]

    for relation in _iter_relations(problem):
        if str(_get(relation, "relation", "")).lower() != "point_coordinates":
            continue
        objects = _get(relation, "objects") or []
        values = _get(relation, "value")
        if len(objects) != 1 or not isinstance(values, (list, tuple)):
            continue
        identifier = str(objects[0]).strip().upper()
        numbers = [_number(value) for value in values]
        if len(numbers) in (2, 3) and all(value is not None for value in numbers):
            points.setdefault(identifier, tuple(numbers))  # type: ignore[arg-type]

    return points


def _line_direction(problem: Any, line_id: str) -> tuple[float, float] | None:
    """Vectơ chỉ phương của đường ``y = a·x + b`` là ``(1; a)``."""

    for relation in _iter_relations(problem):
        if str(_get(relation, "relation", "")).lower() != "line_slope_intercept":
            continue
        objects = [str(item).strip().upper() for item in _get(relation, "objects") or []]
        if line_id not in objects:
            continue
        value = _get(relation, "value")
        if not isinstance(value, (list, tuple)) or len(value) != 2:
            continue
        slope = _number(value[0])
        if slope is not None:
            return (1.0, slope)
    return None


def _collect_line_equations(problem: Any) -> dict[str, tuple[float, float, float]]:
    """Thu phương trình đường thẳng 2D dạng ax + by + c = 0."""

    lines: dict[str, tuple[float, float, float]] = {}

    objects = _get(problem, "objects") or []
    if isinstance(objects, (list, tuple)):
        for obj in objects:
            if str(_get(obj, "type", "")).lower() != "line":
                continue
            identifier = str(_get(obj, "id", "")).strip().upper()
            properties = _get(obj, "properties") or {}
            values = _get(properties, "equation")
            if values is None:
                values = _get(properties, "coefficients")
            if not identifier or not isinstance(values, (list, tuple)):
                continue
            if len(values) == 3:
                nums = [_number(v) for v in values]
                if all(n is not None for n in nums):
                    lines[identifier] = (nums[0], nums[1], nums[2])  # type: ignore[assignment]
            elif len(values) == 2:
                # slope-intercept (m, b) -> m*x - y + b = 0
                slope = _number(values[0])
                intercept = _number(values[1])
                if slope is not None and intercept is not None:
                    lines[identifier] = (slope, -1.0, intercept)

    for relation in _iter_relations(problem):
        kind = str(_get(relation, "relation", "")).lower()
        objs = [str(i).strip().upper() for i in _get(relation, "objects") or []]
        if len(objs) != 1:
            continue
        identifier = objs[0]
        value = _get(relation, "value")
        if kind == "line_general":
            if isinstance(value, (list, tuple)) and len(value) == 3:
                nums = [_number(v) for v in value]
                if all(n is not None for n in nums):
                    lines.setdefault(identifier, (nums[0], nums[1], nums[2]))  # type: ignore[arg-type]
        elif kind == "line_slope_intercept":
            if isinstance(value, (list, tuple)) and len(value) == 2:
                slope = _number(value[0])
                intercept = _number(value[1])
                if slope is not None and intercept is not None:
                    lines.setdefault(identifier, (slope, -1.0, intercept))

    return lines


def _collect_plane_equations(problem: Any) -> dict[str, tuple[float, float, float, float]]:
    """Thu phương trình mặt phẳng ax + by + cz + d = 0."""

    planes: dict[str, tuple[float, float, float, float]] = {}

    objects = _get(problem, "objects") or []
    if isinstance(objects, (list, tuple)):
        for obj in objects:
            if str(_get(obj, "type", "")).lower() != "plane":
                continue
            identifier = str(_get(obj, "id", "")).strip().upper()
            properties = _get(obj, "properties") or {}
            values = _get(properties, "equation")
            if values is None:
                values = _get(properties, "coefficients")
            if (
                identifier
                and isinstance(values, (list, tuple))
                and len(values) == 4
            ):
                nums = [_number(v) for v in values]
                if all(n is not None for n in nums):
                    planes[identifier] = tuple(nums)  # type: ignore[arg-type]

    for relation in _iter_relations(problem):
        if str(_get(relation, "relation", "")).lower() != "plane_general":
            continue
        objs = [str(i).strip().upper() for i in _get(relation, "objects") or []]
        value = _get(relation, "value")
        if len(objs) != 1 or not isinstance(value, (list, tuple)) or len(value) != 4:
            continue
        nums = [_number(v) for v in value]
        if all(n is not None for n in nums):
            planes.setdefault(objs[0], tuple(nums))  # type: ignore[arg-type]

    return planes


def _point_membership_results(problem: Any) -> list[ConstraintResult]:
    """Kiểm tra quan hệ điểm thuộc đường/mặt phẳng từ dữ liệu có cấu trúc."""

    points = _collect_points(problem)
    if not points:
        return []

    lines = _collect_line_equations(problem)
    planes = _collect_plane_equations(problem)
    results: list[ConstraintResult] = []

    for relation in _iter_relations(problem):
        kind = str(_get(relation, "relation", "")).lower()
        if kind not in {"point_on_line", "point_on_plane"}:
            continue
        objs = [str(i).strip().upper() for i in _get(relation, "objects") or []]
        if len(objs) != 2:
            continue
        point_id, target_id = objs
        point = points.get(point_id)
        if point is None:
            continue

        if kind == "point_on_line":
            line = lines.get(target_id)
            if line is None or len(point) != 2:
                continue
            results.append(
                check_point_on_line(point[0], point[1], line[0], line[1], line[2])
            )
        else:
            plane = planes.get(target_id)
            if plane is None or len(point) != 3:
                continue
            results.append(
                check_point_on_plane(
                    point[0], point[1], point[2], plane[0], plane[1], plane[2], plane[3]
                )
            )

    return [
        ConstraintResult(
            rule_id=item.rule_id,
            status=item.status,
            message=item.message,
            offending_value=item.offending_value,
            source="structured",
        )
        for item in results
    ]


def _direction(
    problem: Any, name: str, points: dict[str, tuple[float, ...]]
) -> tuple[float, float] | None:
    name = name.strip().upper()
    if len(name) == 2 and all(vertex in points for vertex in name):
        start, end = points[name[0]], points[name[1]]
        if len(start) == 2 and len(end) == 2:
            return (end[0] - start[0], end[1] - start[1])
    return _line_direction(problem, name)


def _coordinate_results(problem: Any) -> list[ConstraintResult]:
    """OXY-03: song song/vuông góc kiểm tra bằng toạ độ có cấu trúc."""

    points = _collect_points(problem)
    if not points:
        return []

    results: list[ConstraintResult] = []
    for relation in _iter_relations(problem):
        kind = str(_get(relation, "relation", "")).lower()
        if kind not in {"parallel", "perpendicular"}:
            continue
        objects = _get(relation, "objects") or []
        if len(objects) != 2:
            continue
        first = _direction(problem, str(objects[0]), points)
        second = _direction(problem, str(objects[1]), points)
        if first is None or second is None:
            continue
        if kind == "parallel":
            results.append(
                check_vectors_parallel_2d(
                    first[0], first[1], second[0], second[1]
                )
            )
        else:
            results.append(
                check_vectors_perpendicular_2d(
                    first[0], first[1], second[0], second[1]
                )
            )
    return [
        ConstraintResult(
            rule_id=item.rule_id,
            status=item.status,
            message=item.message,
            offending_value=item.offending_value,
            source="structured",
        )
        for item in results
    ]


def _structured_results(problem: Any) -> list[ConstraintResult]:
    relations = _iter_relations(problem)
    triangles = _triangle_vertices(problem)
    if not relations or not triangles:
        return []

    lengths = _collect_lengths(relations)
    angles = _collect_angles(relations)
    right_vertices = _collect_right_vertices(relations)

    results: list[ConstraintResult] = []
    for name in triangles:
        vertices = list(name)
        sides = [
            _side(lengths, vertices[0], vertices[1]),
            _side(lengths, vertices[1], vertices[2]),
            _side(lengths, vertices[2], vertices[0]),
        ]
        if all(value is not None for value in sides):
            results.append(
                check_triangle_inequality(
                    sides[0], sides[1], sides[2]  # type: ignore[arg-type]
                )
            )

        right_vertex = next(
            (vertex for vertex in vertices if vertex in right_vertices), None
        )
        if right_vertex and all(value is not None for value in sides):
            others = [vertex for vertex in vertices if vertex != right_vertex]
            if len(others) == 2:
                leg_a = _side(lengths, right_vertex, others[0])
                leg_b = _side(lengths, right_vertex, others[1])
                hypotenuse = _side(lengths, others[0], others[1])
                if (
                    leg_a is not None
                    and leg_b is not None
                    and hypotenuse is not None
                ):
                    results.append(check_pythagoras(leg_a, leg_b, hypotenuse))

        vertex_angles = {
            vertex: angles[vertex] for vertex in vertices if vertex in angles
        }
        if len(vertex_angles) == 3:
            results.append(check_polygon_angle_sum(vertex_angles.values(), 3))

        # GEO-10: góc lớn hơn ứng với cạnh đối diện lớn hơn.
        known_vertices = [v for v in vertices if v in vertex_angles]
        for index, first in enumerate(known_vertices):
            for second in known_vertices[index + 1 :]:
                first_opposite = [v for v in vertices if v != first]
                second_opposite = [v for v in vertices if v != second]
                side_first = _side(lengths, *first_opposite)
                side_second = _side(lengths, *second_opposite)
                if side_first is not None and side_second is not None:
                    results.append(
                        check_angle_side_order(
                            angles[first],
                            side_first,
                            angles[second],
                            side_second,
                        )
                    )

        # GEO-15: định lý cosin từ hai cạnh kề và góc xen giữa.
        for vertex, angle in vertex_angles.items():
            opposite_vertices = [v for v in vertices if v != vertex]
            opposite_side = _side(lengths, *opposite_vertices)
            adjacent_a = _side(lengths, vertex, opposite_vertices[0])
            adjacent_b = _side(lengths, vertex, opposite_vertices[1])
            if (
                opposite_side is not None
                and adjacent_a is not None
                and adjacent_b is not None
            ):
                results.append(
                    check_law_of_cosines(
                        opposite_side, adjacent_a, adjacent_b, angle
                    )
                )

    return [
        ConstraintResult(
            rule_id=item.rule_id,
            status=item.status,
            message=item.message,
            offending_value=item.offending_value,
            source="structured",
        )
        for item in results
    ]


def _dedupe(results: Iterable[ConstraintResult]) -> list[ConstraintResult]:
    seen: set[tuple[str, str, str]] = set()
    unique: list[ConstraintResult] = []
    for item in results:
        key = (item.rule_id, item.status.value, item.message)
        if key in seen:
            continue
        seen.add(key)
        unique.append(item)
    return unique


def validate_geometry_solution(
    problem: Any,
    solution: Any = None,
) -> ConstraintReport:
    """Kiểm tra hình học từ dữ liệu có cấu trúc, fallback về text.

    ``problem`` có thể là ``GeometryProblem`` hoặc ``dict``. ``solution`` hiện
    chỉ dùng để nhận diện trạng thái (chưa cần cho các rule số học).
    """

    started = time.perf_counter()
    if problem is None:
        return make_report(
            [unknown_result("GEO-00", "Không có dữ liệu hình học có cấu trúc.")],
            latency_ms=(time.perf_counter() - started) * 1000,
        )

    # Kết hợp structured + text (text là fallback và bổ sung rule chưa có
    # biểu diễn cấu trúc); sau đó khử trùng lặp.
    results = _structured_results(problem)
    results.extend(_coordinate_results(problem))
    results.extend(_point_membership_results(problem))
    original_text = _get(problem, "original_text", "") or ""
    if str(original_text).strip():
        results.extend(check_geometry_givens(str(original_text)))

    results = _dedupe(results)
    if not results:
        results = [
            unknown_result(
                "GEO-00",
                "Không đủ dữ kiện hình học chắc chắn để kiểm tra.",
                source="structured",
            )
        ]

    return make_report(
        results,
        latency_ms=(time.perf_counter() - started) * 1000,
    )
