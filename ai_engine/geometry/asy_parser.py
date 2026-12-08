"""Safe static parser cho Asymptote ([asy]...[/asy]) trong dữ liệu hình học.

Tuyệt đối KHÔNG thực thi mã Asymptote (không dùng eval/exec). Chỉ phân tích
tĩnh các cú pháp hình học đã định nghĩa và có test; phần chưa hỗ trợ được
ghi nhận rõ ràng vào ``unsupported_statements``.
"""

from __future__ import annotations

import re
from typing import Any

import sympy as sp
from sympy.parsing.sympy_parser import (
    convert_xor,
    implicit_multiplication_application,
    parse_expr,
    standard_transformations,
)

from ai_engine.geometry.schemas import DiagramData, PARSED, UNSUPPORTED

_ASY_BLOCK_RE = re.compile(r"\[asy\](.*?)\[/asy\]", re.DOTALL | re.IGNORECASE)
_TRANSFORMS = standard_transformations + (
    implicit_multiplication_application,
    convert_xor,
)
_SAFE_NUM_RE = re.compile(r"^[0-9+\-*/^().\s]+$")
_BOILERPLATE_PREFIXES = (
    "size(",
    "defaultpen(",
    "import ",
    "unitsize(",
    "pair ",
    "real ",
    "int ",
    "path ",
    "picture ",
)


def extract_asy_block(text: str) -> str:
    match = _ASY_BLOCK_RE.search(str(text or ""))
    return match.group(1).strip() if match else ""


def _safe_eval_number(raw: str) -> float | None:
    expr = str(raw or "").strip()
    expr = expr.replace("sqrt", "sqrt")
    if not expr or len(expr) > 80:
        return None
    if not re.match(r"^[0-9A-Za-z_+\-*/^().\s]+$", expr):
        return None
    if "__" in expr:
        return None
    try:
        parsed = parse_expr(
            expr,
            local_dict={"sqrt": sp.sqrt, "pi": sp.pi, "sin": sp.sin, "cos": sp.cos},
            transformations=_TRANSFORMS,
            evaluate=True,
        )
        val = float(sp.N(parsed))
        return round(val, 6)
    except Exception:  # noqa: BLE001
        return None


def _strip_comments(code: str) -> str:
    code = re.sub(r"//.*?$", "", code, flags=re.MULTILINE)
    code = re.sub(r"/\*.*?\*/", "", code, flags=re.DOTALL)
    return code


def parse_asy(text_or_asy: str) -> DiagramData:
    """Phân tích tĩnh khối ``[asy]...[/asy]`` thành ``DiagramData``."""
    raw = extract_asy_block(text_or_asy)
    if not raw:
        candidate = str(text_or_asy or "").strip()
        if any(tok in candidate for tok in ("draw(", "pair ", "label(", "Circle(")):
            raw = candidate
    if not raw:
        return DiagramData(status=UNSUPPORTED, raw_asy="")

    cleaned = _strip_comments(raw)
    statements = [stmt.strip() for stmt in cleaned.split(";") if stmt.strip()]

    objects: list[dict[str, Any]] = []
    relations: list[dict[str, Any]] = []
    unsupported: list[str] = []
    point_coords: dict[str, list[float]] = {}
    seen_segments: set[tuple[str, str]] = set()

    def add_point(pid: str, coords: list[float] | None = None) -> None:
        if coords is not None:
            point_coords[pid] = coords
        for obj in objects:
            if obj.get("type") == "point" and obj.get("id") == pid:
                if coords is not None and "coordinates" not in obj:
                    obj["coordinates"] = coords
                return
        entry: dict[str, Any] = {"type": "point", "id": pid}
        if coords is not None:
            entry["coordinates"] = coords
        objects.append(entry)

    def add_segment(p1: str, p2: str) -> None:
        if p1 == p2:
            return
        key = tuple(sorted((p1, p2)))
        if key in seen_segments:
            return
        seen_segments.add(key)  # type: ignore[arg-type]
        add_point(p1)
        add_point(p2)
        objects.append({"type": "segment", "from": p1, "to": p2})

    for stmt in statements:
        handled = False

        # 1) Khai báo điểm tọa độ: pair A = (0,0), B = (4,0);
        if stmt.startswith("pair "):
            body = stmt[5:].strip()
            for assign in re.finditer(
                r"\b([A-Za-z]\w*)\s*=\s*\(\s*([^,()]+)\s*,\s*([^,()]+)\s*\)",
                body,
            ):
                pid = assign.group(1)
                x_val = _safe_eval_number(assign.group(2))
                y_val = _safe_eval_number(assign.group(3))
                if x_val is not None and y_val is not None:
                    add_point(pid, [x_val, y_val])
                    handled = True

            # pair M = midpoint(A--B)
            for mid in re.finditer(
                r"\b([A-Za-z]\w*)\s*=\s*midpoint\(\s*([A-Za-z]\w*)\s*--\s*([A-Za-z]\w*)\s*\)",
                body,
            ):
                pid, a, b = mid.group(1), mid.group(2), mid.group(3)
                add_point(pid)
                add_point(a)
                add_point(b)
                relations.append({"relation": "midpoint", "point": pid, "objects": [a, b]})
                handled = True

            # pair P = foot(A, B, C)
            for foot in re.finditer(
                r"\b([A-Za-z]\w*)\s*=\s*foot\(\s*([A-Za-z]\w*)\s*,\s*([A-Za-z]\w*)\s*,\s*([A-Za-z]\w*)\s*\)",
                body,
            ):
                pid, a, b, c = foot.group(1), foot.group(2), foot.group(3), foot.group(4)
                add_point(pid)
                relations.append(
                    {"relation": "altitude_foot", "point": pid, "from": a, "line": [b, c]}
                )
                relations.append(
                    {"relation": "right_angle", "points": [a, pid, c]}
                )
                handled = True

            # pair H = intersectionpoint(A--P, B--Q)
            for inter in re.finditer(
                r"\b([A-Za-z]\w*)\s*=\s*intersectionpoint\(\s*([A-Za-z]\w*)\s*--\s*([A-Za-z]\w*)\s*,\s*([A-Za-z]\w*)\s*--\s*([A-Za-z]\w*)\s*\)",
                body,
            ):
                pid = inter.group(1)
                add_point(pid)
                relations.append(
                    {
                        "relation": "intersection",
                        "point": pid,
                        "lines": [
                            [inter.group(2), inter.group(3)],
                            [inter.group(4), inter.group(5)],
                        ],
                    }
                )
                handled = True

        # 2) draw(rightanglemark(A, B, C, ...))
        ram = re.search(
            r"rightanglemark\(\s*([A-Za-z]\w*)\s*,\s*([A-Za-z]\w*)\s*,\s*([A-Za-z]\w*)",
            stmt,
        )
        if ram:
            p1, p2, p3 = ram.group(1), ram.group(2), ram.group(3)
            add_point(p1)
            add_point(p2)
            add_point(p3)
            relations.append({"relation": "right_angle", "points": [p1, p2, p3]})
            handled = True

        # 3) draw(Circle(O, r)) hoặc draw(circle(O, r))
        circ = re.search(
            r"draw\(\s*[Cc]ircle\(\s*([A-Za-z]\w*|\([^)]+\))\s*,\s*([^,)]+)",
            stmt,
        )
        if circ:
            center = circ.group(1).strip()
            r_val = _safe_eval_number(circ.group(2))
            circle_obj: dict[str, Any] = {"type": "circle", "center": center}
            if r_val is not None:
                circle_obj["radius"] = r_val
            objects.append(circle_obj)
            handled = True

        # 4) draw(A--B--C--cycle) hoặc draw(A--P^^B--Q)
        if stmt.startswith("draw(") and "--" in stmt and not ram:
            inner = stmt[5:-1] if stmt.endswith(")") else stmt[5:]
            # Tách theo ^^ nếu có nhiều đường vẽ
            for part in inner.split("^^"):
                tokens = [tok.strip() for tok in part.split("--") if tok.strip()]
                is_cycle = False
                if tokens and tokens[-1] == "cycle":
                    is_cycle = True
                    tokens = tokens[:-1]
                clean_pts = [tok for tok in tokens if re.match(r"^[A-Za-z]\w*$", tok)]
                for idx in range(len(clean_pts) - 1):
                    add_segment(clean_pts[idx], clean_pts[idx + 1])
                if is_cycle and len(clean_pts) >= 3:
                    add_segment(clean_pts[-1], clean_pts[0])
                if len(clean_pts) >= 2:
                    handled = True

        # 5) label("$A$", A, ...)
        if stmt.startswith("label("):
            lbl = re.match(
                r'label\(\s*"\$?([A-Za-z]\w*)\$?"\s*,\s*([A-Za-z]\w*)',
                stmt,
            )
            if lbl:
                add_point(lbl.group(1))
                handled = True

        # 6) Boilerplate vô hại
        if not handled and any(stmt.startswith(prefix) for prefix in _BOILERPLATE_PREFIXES):
            handled = True

        if not handled:
            unsupported.append(stmt[:120])

    status = PARSED if (objects or relations) else UNSUPPORTED
    return DiagramData(
        objects=objects,
        relations=relations,
        status=status,
        unsupported_statements=unsupported,
        raw_asy=raw,
    )
