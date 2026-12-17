"""Rule tối ưu P2 (OPT-01).

Kiểm tra một quy hoạch tuyến tính có miền nghiệm thực tế rỗng hay không bằng
``scipy.optimize.linprog`` (scipy 1.17.1). Chỉ kết luận ``FAIL`` khi solvers
xác nhận vô nghiệm; lỗi solver / dữ kiện không rõ trả ``UNKNOWN``.

Hàm này thuần túy (pure): nhận ma trận/vectơ của LP. Ngoài ra có helper
``check_linear_constraints_from_text`` để kiểm tra điểm đáp án có nằm trong
miền ràng buộc tuyến tính 2 biến (x, y) hay không — chỉ kết luận khi parse
chắc chắn.
"""

from __future__ import annotations

import re
from typing import Optional

import numpy as np
from scipy.optimize import linprog

from .context import normalize_text
from .status import ConstraintResult, Status, fail_result, pass_result, unknown_result


def check_linear_program_feasible(
    c,
    A_ub=None,
    b_ub=None,
    A_eq=None,
    b_eq=None,
    bounds=None,
    method: str = "highs",
) -> ConstraintResult:
    """OPT-01: kiểm tra tính khả nghiệm của LP ``min c^T x``.

    Trả ``FAIL`` nếu ``linprog`` xác nhận miền nghiệm rỗng (infeasible),
    ``PASS`` nếu tìm được nghiệm tối ưu, ``UNKNOWN`` nếu solver lỗi/hết thời gian.
    """

    try:
        c_arr = np.asarray(c, dtype=float)
    except Exception:  # noqa: BLE001
        return unknown_result("OPT-01", "Không đọc được hàm mục tiêu c.")
    result = linprog(
        c=c_arr,
        A_ub=A_ub,
        b_ub=b_ub,
        A_eq=A_eq,
        b_eq=b_eq,
        bounds=bounds,
        method=method,
    )
    if result.status == 0:
        return pass_result(
            "OPT-01",
            f"Miền nghiệm không rỗng (optimal value={result.fun:.6g}).",
        )
    if result.status == 2:
        return fail_result(
            "OPT-01",
            "Miền nghiệm rỗng (linprog báo infeasible).",
            offending_value={"message": result.message},
        )
    # status 1: iteration limit; 3: unbounded; 4: numerical issues; etc.
    return unknown_result(
        "OPT-01",
        f"Linprog không xác định được khả nghiệm (status={result.status}): {result.message}.",
    )


_NUM = r"[+-]?\d+(?:[.,]\d+)?"


def _to_float(value: str | None) -> float | None:
    if value is None:
        return None
    try:
        return float(value.replace(" ", "").replace(",", "."))
    except (TypeError, ValueError):
        return None


def _parse_linear_expr(expr: str) -> tuple[float, float, float] | None:
    """Parse biểu thức tuyến tính ax + by + c (vế trái) thành (a,b,c).

    Chỉ hỗ trợ biến x, y. Trả None nếu không chắc chắn.
    """
    s = expr.replace(" ", "").lower().replace("−", "-")
    if not s:
        return None
    # chỉ cho phép ký tự an toàn
    if not re.fullmatch(r"[0-9xy+\-.,*()]+", s):
        return None
    # tránh hàm số / mũ / ký hiệu khác
    if any(tok in s for tok in ("^", "sqrt", "sin", "cos", "tan", "log", "ln", "pi")):
        return None

    # tách term theo dấu +/-
    # chuẩn hóa: đưa về dạng +...
    if not s.startswith(("+", "-")):
        s = "+" + s
    terms = re.findall(r"[+-][^+-]+", s)
    if not terms:
        return None

    a = 0.0
    b = 0.0
    c = 0.0
    seen = False
    for term in terms:
        if not term:
            continue
        m = re.fullmatch(r"([+-])(?:(\d+(?:[.,]\d+)?)(?:\*)?)?([xy])", term)
        if m:
            sign = -1.0 if m.group(1) == "-" else 1.0
            coef = _to_float(m.group(2)) if m.group(2) is not None else 1.0
            if coef is None:
                return None
            if m.group(3) == "x":
                a += sign * coef
            else:
                b += sign * coef
            seen = True
            continue
        m2 = re.fullmatch(r"([+-])(\d+(?:[.,]\d+)?)", term)
        if m2:
            sign = -1.0 if m2.group(1) == "-" else 1.0
            val = _to_float(m2.group(2))
            if val is None:
                return None
            c += sign * val
            seen = True
            continue
        return None
    if not seen:
        return None
    return (a, b, c)


def _parse_constraints_2d(text: str) -> list[tuple[float, float, str, float]]:
    """Trả về list (a,b,op,rhs) cho ax+by op rhs, op in {<=,>=,==}."""
    constraints: list[tuple[float, float, str, float]] = []
    # tìm các bất đẳng thức / đẳng thức tuyến tính
    for match in re.finditer(
        r"([0-9xyXY+\-.,*\s()]+?)\s*(<=|>=|≤|≥|==|=)\s*([+-]?\d+(?:[.,]\d+)?)",
        text,
    ):
        left = match.group(1).strip().strip(",;")
        op = match.group(2)
        rhs = _to_float(match.group(3))
        if rhs is None:
            continue
        # bỏ qua nếu left quá dài hoặc có dấu '=' khác kiểu constraint rõ ràng
        if len(left) > 40:
            continue
        parsed = _parse_linear_expr(left)
        if parsed is None:
            continue
        a, b, c = parsed
        # đưa về ax + by op (rhs - c)
        norm_rhs = rhs - c
        norm_op = {"<=": "<=", "≤": "<=", ">=": ">=", "≥": ">=", "=": "==", "==": "=="}.get(op)
        if norm_op is None:
            continue
        # chỉ nhận ràng buộc thực sự có x hoặc y
        if abs(a) < 1e-12 and abs(b) < 1e-12:
            continue
        constraints.append((a, b, norm_op, norm_rhs))
    return constraints


def _parse_point_answer(answer: str) -> tuple[float, float] | None:
    """Parse đáp án điểm (x,y)."""
    if not answer:
        return None
    s = normalize_text(answer)
    # dạng (x;y) hoặc (x,y)
    m = re.search(rf"\(\s*({_NUM})\s*[;,\s]\s*({_NUM})\s*\)", s)
    if m:
        x = _to_float(m.group(1))
        y = _to_float(m.group(2))
        if x is not None and y is not None:
            return (x, y)
    # dạng x=..., y=...
    mx = re.search(rf"\bx\s*=\s*({_NUM})\b", s)
    my = re.search(rf"\by\s*=\s*({_NUM})\b", s)
    if mx and my:
        x = _to_float(mx.group(1))
        y = _to_float(my.group(1))
        if x is not None and y is not None:
            return (x, y)
    return None


def _violates_constraint(x: float, y: float, a: float, b: float, op: str, rhs: float) -> bool:
    lhs = a * x + b * y
    tol = 1e-6 * max(1.0, abs(lhs), abs(rhs))
    if op == "<=":
        return lhs > rhs + tol
    if op == ">=":
        return lhs < rhs - tol
    if op == "==":
        return abs(lhs - rhs) > tol
    return False


def check_linear_constraints_from_text(question: str, answer: str) -> list[ConstraintResult]:
    """OPT-01 (text): kiểm tra điểm đáp án có vi phạm ràng buộc tuyến tính 2 biến.

    Chỉ chạy khi:
    - đề có dấu hiệu bài tối ưu/ràng buộc;
    - parse được >=2 ràng buộc tuyến tính theo x,y;
    - đáp án cho ra một điểm (x,y) rõ ràng.

    Chỉ trả FAIL khi chắc chắn vi phạm. Không kết luận thì trả [].
    """
    question = question or ""
    answer = answer or ""
    q_lower = question.lower()
    if not any(
        kw in q_lower
        for kw in (
            "giá trị lớn nhất",
            "giá trị nhỏ nhất",
            "gtln",
            "gtnn",
            "cực trị",
            "tối ưu",
            "ràng buộc",
            "thỏa mãn",
            "thoả mãn",
            "miền nghiệm",
            "f(x,y)",
            "f(x; y)",
            "f =",
        )
    ):
        return []

    constraints = _parse_constraints_2d(question)
    # cần ít nhất 2 ràng buộc để tránh bắt nhầm bài thường
    if len(constraints) < 2:
        return []

    point = _parse_point_answer(answer)
    if point is None:
        return []

    x, y = point
    for a, b, op, rhs in constraints:
        if _violates_constraint(x, y, a, b, op, rhs):
            lhs = a * x + b * y
            return [
                fail_result(
                    "OPT-01",
                    "Điểm đáp án nằm ngoài miền ràng buộc của bài toán tối ưu.",
                    offending_value={
                        "x": x,
                        "y": y,
                        "constraint": f"{a}*x + {b}*y {op} {rhs}",
                        "lhs": lhs,
                    },
                )
            ]

    return [
        pass_result(
            "OPT-01",
            "Điểm đáp án thỏa mãn các ràng buộc tuyến tính nhận diện được.",
        )
    ]
