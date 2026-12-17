"""Máy tính tất định: SymPy/math tools trước, tuyệt đối không gọi LLM/RAG.

``calculate_inline`` là phần tính thuần, chạy bên trong worker tiến trình của
``math_constraints.sandbox`` để có timeout thật. ``calculate`` là cửa vào cho
backend: chạy trong worker, kiểm tra lại ràng buộc rồi mới trả kết quả.
"""

from __future__ import annotations

import logging
import os
import re
import time
from typing import Any

import sympy as sp
from sympy.parsing.sympy_parser import (
    convert_xor,
    implicit_multiplication_application,
    parse_expr,
    rationalize,
    standard_transformations,
)

logger = logging.getLogger(__name__)

MAX_CALCULATOR_INPUT = 2000
DEFAULT_TIMEOUT_S = 3.0

_MISSING = (
    "Máy tính chưa hỗ trợ dạng này. Bạn có thể nhập biểu thức/phương trình rõ ràng hơn "
    "hoặc mở trang Giải toán để dùng AI."
)

_TRANSFORMATIONS = standard_transformations + (
    implicit_multiplication_application,
    convert_xor,
    rationalize,
)

_FUNCTIONS: dict[str, Any] = {
    "sqrt": sp.sqrt,
    "sin": sp.sin,
    "cos": sp.cos,
    "tan": sp.tan,
    "cot": sp.cot,
    "sec": sp.sec,
    "csc": sp.csc,
    "asin": sp.asin,
    "acos": sp.acos,
    "atan": sp.atan,
    "arcsin": sp.asin,
    "arccos": sp.acos,
    "arctan": sp.atan,
    "sinh": sp.sinh,
    "cosh": sp.cosh,
    "tanh": sp.tanh,
    "log": sp.log,
    "ln": sp.log,
    "exp": sp.exp,
    "abs": sp.Abs,
    "floor": sp.floor,
    "ceil": sp.ceiling,
    "factorial": sp.factorial,
    "gcd": sp.gcd,
    "lcm": sp.lcm,
    "root": lambda x, n: sp.root(x, n),
}
_CONSTANTS: dict[str, Any] = {
    "pi": sp.pi,
    "oo": sp.oo,
    "inf": sp.oo,
    "infty": sp.oo,
    "E": sp.E,
    "e": sp.E,
    "Delta": sp.Symbol("Delta", real=True),
    "alpha": sp.Symbol("alpha", real=True),
    "beta": sp.Symbol("beta", real=True),
    "theta": sp.Symbol("theta", real=True),
    "lambda": sp.Symbol("lambda", real=True),
    "mu": sp.Symbol("mu", real=True),
    "sigma": sp.Symbol("sigma", real=True),
}

_LOCAL_DICT: dict[str, Any] = {**_FUNCTIONS, **_CONSTANTS}
for _letter in "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ":
    if _letter not in _LOCAL_DICT:
        _LOCAL_DICT[_letter] = sp.Symbol(_letter, real=True)

_SUPERSCRIPT_TRANSLATION = str.maketrans(
    {
        "⁰": "**0",
        "¹": "**1",
        "²": "**2",
        "³": "**3",
        "⁴": "**4",
        "⁵": "**5",
        "⁶": "**6",
        "⁷": "**7",
        "⁸": "**8",
        "⁹": "**9",
    }
)

_LATEX_FUNCTIONS = (
    "arcsin",
    "arccos",
    "arctan",
    "sinh",
    "cosh",
    "tanh",
    "sqrt",
    "sin",
    "cos",
    "tan",
    "cot",
    "sec",
    "csc",
    "log",
    "ln",
    "exp",
    "abs",
    "gcd",
    "lcm",
)

_COMMAND_PREFIX = re.compile(
    r"^(?:(?:hãy\s+)?tính(?:\s+giá\s+trị)?|"
    r"(?:hãy\s+)?giải\s+phương\s+trình|"
    r"(?:hãy\s+)?rút\s+gọn(?:\s+biểu\s+thức)?)\s+",
    re.IGNORECASE,
)

_GUARDED_KINDS = {"equation", "system", "inequality", "derivative", "simplify"}

_LATEX_GREEK = {
    "\\Delta": "Delta",
    "\\alpha": "alpha",
    "\\beta": "beta",
    "\\theta": "theta",
    "\\lambda": "lambda",
    "\\mu": "mu",
    "\\sigma": "sigma",
}


def normalize_calculator_text(text: str) -> str:
    """Đưa LaTeX/Unicode thường gặp về biểu thức thuần mà parser hiểu được."""

    s = str(text or "").strip()
    if not s or len(s) > MAX_CALCULATOR_INPUT:
        return ""
    s = s.strip("`").strip()
    s = s.replace("$", "")
    for source, target in (
        ("−", "-"),
        ("–", "-"),
        ("×", "*"),
        ("·", "*"),
        ("÷", "/"),
        ("＝", "="),
        ("≤", "<="),
        ("≥", ">="),
        ("≠", "!="),
        ("π", "pi"),
        ("∞", "oo"),
        ("√", "sqrt"),
    ):
        s = s.replace(source, target)
    s = s.translate(_SUPERSCRIPT_TRANSLATION)
    # sqrt Unicode: √(x) / √x -> sqrt(...)
    s = re.sub(r"sqrt\s*\(([^()]+)\)", r"sqrt(\1)", s)
    s = re.sub(r"sqrt\s*([0-9A-Za-z]+)", r"sqrt(\1)", s)
    # Bỏ \left. / \right., rồi bỏ \left / \right; \{ \} thành ngoặc thường.
    s = re.sub(r"\\(?:left|right)\s*\.", "", s)
    s = s.replace("\\left", "").replace("\\right", "")
    s = s.replace("\\{", "(").replace("\\}", ")")
    s = s.replace("\\dfrac", "\\frac").replace("\\tfrac", "\\frac")
    s = re.sub(r"\\[,;:! ]", "", s)
    s = s.replace("\\quad", " ").replace("\\qquad", " ")
    s = s.replace("\\cdot", "*").replace("\\times", "*").replace("\\div", "/")
    for command, target in (
        ("\\leq", "<="),
        ("\\le", "<="),
        ("\\geq", ">="),
        ("\\ge", ">="),
        ("\\neq", "!="),
        ("\\ne", "!="),
        ("\\infty", "oo"),
        ("\\pi", "pi"),
        ("\\%", "%"),
    ):
        s = s.replace(command, target)
    for command, target in _LATEX_GREEK.items():
        s = s.replace(command, target)
    s = re.sub(r"\\(?:operatorname|mathrm|mathbf|text)\{([^{}]*)\}", r"\1", s)
    # \frac{a}{b} -> ((a)/(b)), làm từ trong ra ngoài để hỗ trợ phân số lồng nhau.
    for _ in range(12):
        updated = re.sub(
            r"\\frac\s*\{([^{}]+)\}\s*\{([^{}]+)\}",
            r"((\1)/(\2))",
            s,
        )
        if updated == s:
            break
        s = updated
    # \sqrt[n]{x} -> root(x, n); \sqrt{x} -> sqrt(x)
    for _ in range(8):
        updated = re.sub(
            r"\\sqrt\s*\[([^\]]+)\]\s*\{([^{}]+)\}",
            r"root((\2),(\1))",
            s,
        )
        if updated == s:
            break
        s = updated
    for _ in range(8):
        updated = re.sub(r"\\sqrt\s*\{([^{}]+)\}", r"sqrt(\1)", s)
        if updated == s:
            break
        s = updated
    # Lũy thừa có ngoặc: x^{2} / x^{\frac{1}{2}} -> **(...), làm trước khi đổi { }.
    for _ in range(8):
        updated = re.sub(r"\^\s*\{([^{}]+)\}", r"**(\1)", s)
        if updated == s:
            break
        s = updated
    for command in _LATEX_FUNCTIONS:
        s = s.replace("\\" + command, command)
    s = s.replace("{", "(").replace("}", ")")
    # |x| / \left|x\right| -> abs(x), vài lớp lồng nhau là đủ cho Máy tính.
    for _ in range(4):
        updated = re.sub(r"\|([^|]+)\|", r"abs(\1)", s)
        if updated == s:
            break
        s = updated
    # Lũy thừa không ngoặc: x^2 -> x**2, x^-1 -> x**(-1).
    s = re.sub(r"\^\s*-\s*([0-9A-Za-z]+)", r"**(-\1)", s)
    s = re.sub(r"\^([0-9A-Za-z]+)", r"**\1", s)
    # Phần trăm dạng hậu tố: 50% -> (50)/100.
    s = re.sub(r"(\d+(?:\.\d+)?|\))\s*%", r"(\1)/100", s)
    s = re.sub(r"\s+", " ", s).strip()
    s = re.sub(r"\s*=\s*\?$", "", s).strip()
    if s.endswith("="):
        s = s[:-1].strip()
    return s


def _latex_question_to_tool_text(question: str) -> str:
    """Đổi dạng LaTeX của bàn phím (lim/int/d/dx) sang câu mà tool đã hiểu."""

    s = str(question or "").strip()
    if not s or "\\" not in s:
        return s
    s = s.replace("\\,", " ").replace("\\;", " ").replace("\\!", "")
    s = s.replace("\\dfrac", "\\frac").replace("\\tfrac", "\\frac")
    s = s.replace("\\rightarrow", "\\to")
    derivative = re.match(
        r"^\\frac\s*\{\s*d\s*\}\s*\{\s*d\s*([A-Za-z])\s*\}\s*(.+)$", s
    )
    if derivative:
        expr = normalize_calculator_text(derivative.group(2))
        return f"tính đạo hàm của {expr}"
    limit = re.match(
        r"^\\lim\s*_\s*\{\s*([A-Za-z])\s*\\to\s*([^{}]+?)\s*\}\s*(.+)$", s
    )
    if limit:
        var = limit.group(1)
        point = normalize_calculator_text(limit.group(2))
        expr = normalize_calculator_text(limit.group(3))
        return f"lim ({expr}) {var}->{point}"
    definite = re.match(
        r"^\\int\s*_\s*\{\s*([^{}]+?)\s*\}\s*\^\s*\{\s*([^{}]+?)\s*\}\s*(.+?)\s*d([A-Za-z])\s*$",
        s,
    )
    if definite:
        low = normalize_calculator_text(definite.group(1))
        high = normalize_calculator_text(definite.group(2))
        expr = normalize_calculator_text(definite.group(3))
        return f"tích phân của {expr} từ {low} đến {high}"
    indefinite = re.match(r"^\\int\s*(.+?)\s*d([A-Za-z])\s*$", s)
    if indefinite:
        expr = normalize_calculator_text(indefinite.group(1))
        return f"tích phân của {expr}"
    return s


def _strip_command_prefix(text: str) -> str:
    s = _COMMAND_PREFIX.sub("", text, count=1).strip()
    # Không cắt "!" vì đó có thể là giai thừa (10!).
    return s.rstrip(" .?;:")


def _parse_safe_expression(text: str) -> sp.Expr | None:
    candidate = str(text or "").strip()
    if not candidate or len(candidate) > 600 or "__" in candidate:
        return None
    if not re.fullmatch(r"[0-9A-Za-z_+\-*/().,\s]+", candidate):
        return None
    for token in re.findall(r"[A-Za-z_][A-Za-z0-9_]*", candidate):
        if token in _FUNCTIONS or token in _CONSTANTS:
            continue
        if len(token) != 1 or not token.isalpha():
            return None
        # f(x), C(5,2), A(5,2)... không tự đoán là hàm/biến số.
        if re.search(rf"(?<![A-Za-z0-9_]){re.escape(token)}\s*\(", candidate):
            return None
    try:
        expr = parse_expr(
            candidate,
            local_dict=dict(_LOCAL_DICT),
            transformations=_TRANSFORMATIONS,
            evaluate=True,
        )
    except Exception:  # noqa: BLE001 - cú pháp không chắc chắn
        return None
    if not isinstance(expr, sp.Expr):
        return None
    if expr.has(sp.nan, sp.zoo):
        return None
    return expr


def _format_value(value: Any) -> str:
    try:
        text = sp.sstr(value)
    except Exception:  # noqa: BLE001
        text = str(value)
    return text.replace("oo", "∞") if text in {"oo", "-oo", "+oo"} else text


def _approximation(expr: sp.Expr) -> str:
    try:
        if expr.free_symbols or expr.has(sp.nan, sp.zoo, sp.oo, -sp.oo):
            return ""
        exact = _format_value(expr)
        numeric = sp.N(expr, 12)
        if numeric.has(sp.nan, sp.zoo):
            return ""
        text = sp.sstr(numeric)
        if "e" not in text.lower() and "." in text:
            text = text.rstrip("0").rstrip(".")
        return "" if text == exact else text
    except Exception:  # noqa: BLE001 - xấp xỉ chỉ là thông tin phụ
        return ""


def _humanize_tool_answer(answer: str) -> str:
    mapping = {
        "vô nghiệm": "Vô nghiệm",
        "vo nghiem": "Vô nghiệm",
        "vô số nghiệm": "Vô số nghiệm",
        "moi so thuc": "Mọi số thực",
        "oo": "∞",
        "-oo": "-∞",
    }
    return mapping.get(answer.strip(), answer.strip())


def _format_roots(symbol: sp.Symbol, roots: list[sp.Expr]) -> str:
    def sort_key(value: sp.Expr) -> tuple[int, float, str]:
        try:
            number = complex(sp.N(value, 16))
            if abs(number.imag) < 1e-12:
                return (0, float(number.real), sp.sstr(value))
        except Exception:  # noqa: BLE001
            pass
        return (1, 0.0, sp.sstr(value))

    unique: list[sp.Expr] = []
    for root in roots:
        if not any(sp.simplify(root - previous) == 0 for previous in unique):
            unique.append(root)
    formatted = [_format_value(sp.simplify(root)) for root in sorted(unique, key=sort_key)]
    return ", ".join(formatted)


def _solve_equation_text(text: str) -> dict[str, Any] | None:
    if text.count("=") != 1:
        return None
    left_text, right_text = (part.strip() for part in text.split("=", 1))
    if not left_text or not right_text:
        return None
    left = _parse_safe_expression(left_text)
    right = _parse_safe_expression(right_text)
    if left is None or right is None:
        return None
    symbols = sorted(left.free_symbols | right.free_symbols, key=lambda item: item.name)
    if not symbols:
        try:
            difference = sp.simplify(left - right)
            if difference.has(sp.nan, sp.zoo):
                return None
            answer = "Đúng" if difference == 0 else "Sai"
        except Exception:  # noqa: BLE001
            return None
        return {
            "kind": "comparison",
            "answer": answer,
            "method": "sympy_exact",
            "steps": [f"So sánh {left_text} và {right_text}: {answer.lower()}."],
            "approximation": "",
            "exact": True,
        }
    if len(symbols) != 1:
        return None
    symbol = symbols[0]
    try:
        raw_solutions = sp.solve(sp.Eq(left, right), symbol)
    except Exception:  # noqa: BLE001
        return None
    if isinstance(raw_solutions, dict):
        return None
    if not isinstance(raw_solutions, (list, tuple, set)):
        return None
    valid: list[sp.Expr] = []
    original_difference = left - right
    for solution in raw_solutions:
        if not isinstance(solution, sp.Expr) or solution.has(sp.nan, sp.zoo):
            continue
        # Mặc định Toán phổ thông: chỉ nhận nghiệm thực.
        if solution.is_real is False:
            continue
        try:
            residual = sp.simplify(original_difference.subs(symbol, solution))
            if residual.has(sp.nan, sp.zoo):
                continue
            if residual != 0:
                continue
        except Exception:  # noqa: BLE001 - không xác minh được thì không nhận
            continue
        valid.append(solution)
    has_symbolic_denominator = False
    for side in (left, right):
        try:
            _num, denominator = sp.fraction(sp.together(side))
            if denominator.free_symbols:
                has_symbolic_denominator = True
        except Exception:  # noqa: BLE001
            has_symbolic_denominator = True
    if valid:
        answer = _format_roots(symbol, valid)
        if len(answer) > 160:
            return None
        return {
            "kind": "equation",
            "answer": answer,
            "method": "sympy_solve_verified",
            "steps": [
                f"Giải phương trình {left_text} = {right_text} trên tập số thực.",
                f"Thay nghiệm vào phương trình gốc để kiểm tra: {answer}.",
            ],
            "approximation": "",
            "exact": True,
            "variable": symbol.name,
        }
    if raw_solutions:
        # Có nghiệm nhưng tất cả bị loại (ảo/ngoại lai/không kiểm chứng được).
        return {
            "kind": "equation",
            "answer": "Vô nghiệm",
            "method": "sympy_solve_verified",
            "steps": [f"Không có nghiệm thực nào thỏa mãn phương trình {left_text} = {right_text}."],
            "approximation": "",
            "exact": True,
            "variable": symbol.name,
        }
    try:
        simplified = sp.simplify(original_difference)
    except Exception:  # noqa: BLE001
        return None
    if simplified == 0:
        if has_symbolic_denominator:
            answer = "Vô số nghiệm (với điều kiện biểu thức xác định)"
        else:
            answer = "Vô số nghiệm"
        return {
            "kind": "equation",
            "answer": answer,
            "method": "sympy_identity",
            "steps": ["Hai vế tương đương với nhau tại mọi giá trị hợp lệ của biến."],
            "approximation": "",
            "exact": True,
            "variable": symbol.name,
        }
    return {
        "kind": "equation",
        "answer": "Vô nghiệm",
        "method": "sympy_solve",
        "steps": [f"Phương trình {left_text} = {right_text} không có nghiệm thực."],
        "approximation": "",
        "exact": True,
        "variable": symbol.name,
    }


def _try_expression_text(text: str) -> dict[str, Any] | None:
    if not text or "=" in text or re.search(r"[<>!]", text):
        return None
    # Chặn lũy thừa số quá lớn ngay trước khi SymPy kịp tính.
    for match in re.finditer(r"\*\*\s*\(?\s*(\d+)", text):
        if int(match.group(1)) > 10000:
            return None
    expr = _parse_safe_expression(text)
    if expr is None:
        return None
    try:
        simplified = sp.simplify(expr)
    except Exception:  # noqa: BLE001
        return None
    if simplified.has(sp.nan, sp.zoo, sp.oo, -sp.oo):
        return None
    answer = _format_value(simplified)
    if not answer or len(answer) > 200:
        return None
    return {
        "kind": "expression" if simplified.free_symbols else "arithmetic",
        "answer": answer,
        "method": "sympy_exact",
        "steps": [
            f"Biểu thức: {text}",
            f"Kết quả chính xác: {answer}",
        ],
        "approximation": _approximation(simplified),
        "exact": True,
    }


def _try_direct_calculation(question: str, normalized: str) -> dict[str, Any] | None:
    text = _strip_command_prefix(normalized)
    if not text:
        return None
    if "=" in text:
        return _solve_equation_text(text)
    return _try_expression_text(text)


def _try_matrix_calculation(raw: str) -> dict[str, Any] | None:
    text = raw.strip()
    match = re.search(r"\\begin\{(pmatrix|bmatrix|vmatrix|matrix)\}(.*?)\\end\{\1\}", text, re.S)
    if not match:
        match = re.search(r"\[\[\s*(.*?)\s*\]\]", text, re.S)
        if not match:
            return None
        rows_raw = [row.strip() for row in re.split(r"\]\s*\[\s*", match.group(1)) if row.strip()]
    else:
        rows_raw = [row.strip() for row in re.split(r"\\\\", match.group(2)) if row.strip()]
    if not rows_raw:
        return None
    rows: list[list[sp.Expr]] = []
    columns: int | None = None
    for row_raw in rows_raw:
        cells_raw = [cell.strip() for cell in row_raw.split("&") if cell.strip()]
        if not cells_raw:
            return None
        if columns is None:
            columns = len(cells_raw)
        elif len(cells_raw) != columns:
            return None
        cells: list[sp.Expr] = []
        for cell_raw in cells_raw:
            cell = _parse_safe_expression(_strip_command_prefix(normalize_calculator_text(cell_raw)))
            if cell is None or cell.free_symbols:
                return None
            cells.append(cell)
        rows.append(cells)
    if not rows or columns is None:
        return None
    try:
        matrix = sp.Matrix(rows)
    except Exception:  # noqa: BLE001
        return None
    lower = text.lower()
    operation = ""
    if any(key in lower for key in ("định thức", "determinant", "det ")):
        operation = "determinant"
    elif any(key in lower for key in ("nghịch đảo", "inverse")):
        operation = "inverse"
    elif any(key in lower for key in ("hạng", "rank")):
        operation = "rank"
    elif matrix.rows == matrix.cols and not any(
        key in lower for key in ("cộng", "nhân", "trừ", "chia")
    ):
        operation = "determinant"
    if not operation:
        return None
    try:
        if operation == "determinant":
            value = matrix.det()
            answer = _format_value(value)
        elif operation == "inverse":
            if matrix.det() == 0:
                return None
            value = matrix.inv()
            answer = _format_value(value)
        else:
            value = sp.Integer(matrix.rank())
            answer = _format_value(value)
    except Exception:  # noqa: BLE001
        return None
    return {
        "kind": f"matrix_{operation}",
        "answer": answer,
        "method": f"sympy_matrix_{operation}",
        "steps": [],
        "approximation": "",
        "exact": True,
    }


def _resolved_tool_result(kind: str, answer: str, data: dict[str, Any]) -> bool:
    if not answer.strip():
        return False
    unresolved_markers = ("Integral(", "Derivative(", "Limit(", "Sum(", "Product(", "UnevaluatedExpr(")
    if any(marker in answer for marker in unresolved_markers):
        return False
    if kind == "limit" and any(marker in answer for marker in ("nan", "zoo")):
        return False
    if kind == "integral":
        return bool(str(data.get("expression", "")).strip())
    return True


def _try_named_tools(question: str) -> dict[str, Any] | None:
    """Các tool ngôn ngữ tự nhiên hiện có; chỉ nhận kết quả chắc chắn."""

    from ai_engine.math_tools import engine as tools

    for tool, kind in (
        (tools.solve_combinatorics, "combinatorics"),
        (tools.solve_number_theory, "number_theory"),
        (tools.solve_limit, "limit"),
        (tools.solve_integral, "integral"),
        (tools.solve_derivative, "derivative"),
    ):
        try:
            result = tool(question)
        except Exception:  # noqa: BLE001 - tool không chắc chắn thì thử tiếp
            result = None
        if result is None or not result.certain:
            continue
        data = result.to_dict()
        raw_answer = str(data.get("answer", "") or "")
        if not _resolved_tool_result(kind, raw_answer, data):
            continue
        answer = _humanize_tool_answer(raw_answer)
        if kind == "integral" and "indefinite" in str(data.get("method", "")).lower():
            if not answer.endswith("+ C"):
                answer = f"{answer} + C"
        if not answer or len(answer) > 240:
            continue
        steps = [str(step) for step in (data.get("steps") or []) if str(step).strip()]
        return {
            "kind": str(data.get("kind", "") or kind),
            "answer": answer,
            "method": str(data.get("method", "") or "math_tool"),
            "steps": steps,
            "approximation": "",
            "exact": True,
        }
    try:
        from solver_first import try_solve

        raw = try_solve(question)
    except Exception:  # noqa: BLE001
        raw = None
    if not raw:
        return None
    kind = str(raw.get("kind", "") or "")
    if kind not in {"equation", "system", "inequality", "derivative", "simplify"}:
        return None
    answer = _humanize_tool_answer(str(raw.get("answer", "") or ""))
    if not answer or len(answer) > 240:
        return None
    return {
        "kind": kind,
        "answer": answer,
        "method": "sympy_solver_first",
        "steps": [str(step) for step in (raw.get("steps") or [])],
        "approximation": "",
        "exact": True,
    }


def calculate_inline(question: str) -> dict[str, Any] | None:
    """Tính thuần trong worker. Trả ``None`` nếu không chắc chắn/hỗ trợ."""

    raw = str(question or "").strip()
    if not raw or len(raw) > MAX_CALCULATOR_INPUT:
        return None
    normalized = normalize_calculator_text(raw)
    if not normalized:
        return None
    matrix = _try_matrix_calculation(raw)
    if matrix is not None:
        return matrix
    direct = _try_direct_calculation(raw, normalized)
    if direct is not None:
        return direct
    candidate = _try_named_tools(raw)
    if candidate is None and normalized != raw:
        candidate = _try_named_tools(normalized)
    if candidate is None:
        converted = _latex_question_to_tool_text(raw)
        if converted and converted != raw:
            candidate = _try_named_tools(converted)
    return candidate


def _timeout_from_env() -> float:
    try:
        value = float(os.getenv("CALCULATOR_TIMEOUT_S", str(DEFAULT_TIMEOUT_S)))
    except (TypeError, ValueError):
        value = DEFAULT_TIMEOUT_S
    return min(max(value, 0.2), 30.0)


def _response(status: str, *, question: str, reason: str = "", **extra: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "status": status,
        "question": question,
        "answer": "",
        "final_answer": "",
        "kind": "",
        "method": "",
        "exact": False,
        "approximation": "",
        "steps": [],
        "verification": {},
        "timings": {},
        "reason": reason,
    }
    payload.update(extra)
    return payload


def calculate(
    question: str,
    *,
    timeout_s: float | None = None,
    use_cache: bool = True,
) -> dict[str, Any]:
    """Cửa vào backend: worker có timeout, kiểm tra ràng buộc, không gọi AI."""

    from math_constraints.sandbox import (
        BudgetExceeded,
        SandboxError,
        SandboxUnavailable,
        run_with_budget,
    )

    raw = str(question or "").strip()
    started = time.perf_counter()
    if not raw:
        return _response(
            "unsupported",
            question=raw,
            reason="Vui lòng nhập biểu thức hoặc phương trình cần tính.",
            timings={"total_ms": 0.0},
        )
    if len(raw) > MAX_CALCULATOR_INPUT:
        return _response(
            "unsupported",
            question=raw[:200],
            reason=f"Đề quá dài ({len(raw)} ký tự). Máy tính chỉ nhận tối đa {MAX_CALCULATOR_INPUT} ký tự.",
            timings={"total_ms": round((time.perf_counter() - started) * 1000, 2)},
        )
    timeout = _timeout_from_env() if timeout_s is None else min(max(float(timeout_s), 0.05), 30.0)
    try:
        raw_result = run_with_budget(
            "calculator",
            {"question": raw},
            timeout=timeout,
            allow_inline=False,
            use_cache=use_cache,
        )
    except BudgetExceeded:
        elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
        return _response(
            "timeout",
            question=raw,
            reason=(
                f"Phép tính quá phức tạp hoặc vượt quá thời gian cho phép ({timeout:g} giây). "
                "Bạn có thể thử chia nhỏ bài toán hoặc mở trang Giải toán."
            ),
            timings={"total_ms": elapsed_ms, "timeout_s": timeout},
        )
    except SandboxUnavailable as error:
        logger.warning("calculator worker unavailable: %s", error)
        elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
        return _response(
            "error",
            question=raw,
            reason="Bộ tính toán tạm thời không sẵn sàng. Vui lòng thử lại sau.",
            timings={"total_ms": elapsed_ms},
        )
    except SandboxError as error:
        logger.warning("calculator failed: %s", error)
        elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
        return _response(
            "unsupported",
            question=raw,
            reason=_MISSING,
            timings={"total_ms": elapsed_ms},
        )
    except Exception as error:  # noqa: BLE001 - không để lỗi nội bộ lọt ra API
        logger.exception("calculator unexpected error: %s", error)
        elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
        return _response(
            "error",
            question=raw,
            reason="Không thể tính biểu thức này. Vui lòng kiểm tra lại cú pháp.",
            timings={"total_ms": elapsed_ms},
        )
    if not isinstance(raw_result, dict) or raw_result.get("status") == "unsupported":
        elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
        return _response(
            "unsupported",
            question=raw,
            reason=_MISSING,
            timings={"total_ms": elapsed_ms},
        )
    answer = str(raw_result.get("answer", "") or "").strip()
    kind = str(raw_result.get("kind", "") or "").strip()
    method = str(raw_result.get("method", "") or "").strip()
    steps = [str(step) for step in (raw_result.get("steps") or []) if str(step).strip()]
    if not answer:
        elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
        return _response(
            "unsupported",
            question=raw,
            reason=_MISSING,
            timings={"total_ms": elapsed_ms},
        )
    verify_started = time.perf_counter()
    if kind in _GUARDED_KINDS:
        try:
            from ai_engine.math_tools.engine import MathToolResult, _apply_constraint_guards

            checked = _apply_constraint_guards(
                raw,
                MathToolResult(
                    kind=kind,
                    answer=answer,
                    method=method,
                    steps=steps,
                    certain=True,
                ),
            )
        except Exception as error:  # noqa: BLE001 - không xác minh được thì không đoán
            logger.warning("calculator verification error: %s", error)
            checked = None
        if checked is None or not checked.certain or checked.constraint_violations:
            elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
            return _response(
                "unsupported",
                question=raw,
                reason="Máy tính chưa thể xác minh chắc chắn kết quả cho dạng này nên không hiển thị đáp án đoán.",
                timings={
                    "total_ms": elapsed_ms,
                    "verification_ms": round((time.perf_counter() - verify_started) * 1000, 2),
                },
            )
        answer = checked.answer
    verify_ms = round((time.perf_counter() - verify_started) * 1000, 2)
    elapsed_ms = round((time.perf_counter() - started) * 1000, 2)
    verification = {
        "status": "verified",
        "method": method or "sympy",
        "detail": "Kết quả được tính tất định bằng SymPy/math tools, không dùng AI/RAG.",
        "constraint_results": [],
        "constraint_violations": [],
    }
    return _response(
        "ok",
        question=raw,
        answer=answer,
        final_answer=answer,
        kind=kind,
        method=method,
        exact=bool(raw_result.get("exact", True)),
        approximation=str(raw_result.get("approximation", "") or ""),
        steps=steps,
        verification=verification,
        timings={"total_ms": elapsed_ms, "verification_ms": verify_ms},
    )


__all__ = [
    "calculate",
    "calculate_inline",
    "normalize_calculator_text",
    "DEFAULT_TIMEOUT_S",
]
