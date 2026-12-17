"""Geometry Theorem Engine (P0).

Nền tảng kiểm chứng chứng minh hình học: mỗi định lý có **điều kiện áp
dụng** và **kết luận suy ra**. Dùng để:

- Kiểm tra một bước chứng minh có được phép dùng định lý đó hay không.
- Gợi ý định lý nào nên dùng tiếp theo từ dữ kiện đã có.

Module **không** phụ thuộc SymPy/numpy để chạy nhẹ.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class GeometryTheorem:
    """Một định lý hình học."""

    id: str
    name: str
    conditions: list[str] = field(default_factory=list)
    conclusion: str = ""
    applies_to: list[str] = field(default_factory=list)


# ---------------------------------------------------------------------------
# Kho định lý phổ thông phổ thông (TP học cấp 2 VN)
# ---------------------------------------------------------------------------

THEOREMS: dict[str, GeometryTheorem] = {
    "PYTHAGORAS": GeometryTheorem(
        id="PYTHAGORAS",
        name="Định lý Pythagoras",
        conditions=["tam giác vuông"],
        conclusion="cạnh huyền^2 = tổng bình phương hai cạnh góc vuông",
        applies_to=["triangle"],
    ),
    "THALES": GeometryTheorem(
        id="THALES",
        name="Định lý Talet",
        conditions=["đường thẳng song song cắt hai cạnh tam giác"],
        conclusion="chia hai cạnh đó thành tỉ lệ bằng nhau",
        applies_to=["triangle"],
    ),
    "SIMILAR_TRIANGLES": GeometryTheorem(
        id="SIMILAR_TRIANGLES",
        name="Hai tam giác đồng dạng",
        conditions=["hai góc tương ứng bằng nhau"],
        conclusion="ba cạnh tương ứng tỉ lệ bằng nhau",
        applies_to=["triangle"],
    ),
    "TANGENT_RADIUS": GeometryTheorem(
        id="TANGENT_RADIUS",
        name="Tiếp tuyến vuông góc bán kính",
        conditions=["đường thẳng tiếp tuyến đường tròn", "điểm tiếp xúc"],
        conclusion="bán kính đi qua điểm tiếp xúc vuông góc với tiếp tuyến",
        applies_to=["circle"],
    ),
    "INSCRIBED_ANGLE": GeometryTheorem(
        id="INSCRIBED_ANGLE",
        name="Góc nội tiếp bằng nửa góc tâm",
        conditions=["góc nội tiếp", "góc tâm chắn cùng cung"],
        conclusion="số đo góc nội tiếp bằng nửa số đo góc tâm",
        applies_to=["circle"],
    ),
    "TRIANGLE_ANGLE_SUM": GeometryTheorem(
        id="TRIANGLE_ANGLE_SUM",
        name="Tổng ba góc tam giác bằng 180 độ",
        conditions=["tam giác"],
        conclusion="tổng ba góc nội tiếp bằng 180°",
        applies_to=["triangle"],
    ),
    "CHORD_PERPENDICULAR": GeometryTheorem(
        id="CHORD_PERPENDICULAR",
        name="Đường kính vuông góc cắt trung hoán dây",
        conditions=["đường kính", "dây cung", "vuông góc"],
        conclusion="chia dây cung thành hai phần bằng nhau",
        applies_to=["circle"],
    ),
}


def list_theorems() -> list[GeometryTheorem]:
    """Trả toàn bộ định lý trong kho."""

    return list(THEOREMS.values())


def get_theorem(theorem_id: str) -> GeometryTheorem | None:
    """Lấy định lý theo ID."""

    return THEOREMS.get(theorem_id)


def check_theorem_applies(
    theorem_id: str, givens: list[str], goal: str | None = None
) -> tuple[bool, list[str]]:
    """Kiểm tra định lý ``theorem_id`` có thể áp dụng với ``givens`` hay không.

    Trả về ``(áp_dụng_được, điều_kien_thieu)``. So khớp đơn giản bằng từ khoá
    (case-insensitive); chưa dùng logic hình thức.
    """

    theorem = THEOREMS.get(theorem_id)
    if theorem is None:
        return False, [f"Không tìm thấy định lý {theorem_id}"]

    text = " ".join(givens) + " " + (goal or "")
    text_lower = text.lower()
    missing: list[str] = []
    for condition in theorem.conditions:
        # Chuyển điều kiện thành từ khoá đơn giản để tìm.
        keywords = [w for w in condition.split() if len(w) > 2]
        if not any(kw.lower() in text_lower for kw in keywords):
            missing.append(condition)
    return (len(missing) == 0), missing


def suggest_theorems(givens: list[str], goal: str | None = None) -> list[str]:
    """Gợi ý ID định lý có thể áp dụng, sắp xếp theo số điều kiện thỏa mãn."""

    text = " ".join(givens) + " " + (goal or "")
    text_lower = text.lower()
    scored: list[tuple[int, str]] = []
    for theorem in THEOREMS.values():
        satisfied = 0
        for condition in theorem.conditions:
            keywords = [w for w in condition.split() if len(w) > 2]
            if keywords and any(kw.lower() in text_lower for kw in keywords):
                satisfied += 1
        if satisfied > 0:
            scored.append((satisfied, theorem.id))
    scored.sort(reverse=True)
    return [theorem_id for _, theorem_id in scored]


__all__ = [
    "GeometryTheorem",
    "THEOREMS",
    "list_theorems",
    "get_theorem",
    "check_theorem_applies",
    "suggest_theorems",
]
