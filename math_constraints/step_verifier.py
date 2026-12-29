"""Step-by-Step Reasoning Verifier.

Kiểm tra tính tương đương giữa hai dòng biến đổi liên tiếp của lời giải:

- ``Step_i`` và ``Step_{i+1}`` có **cùng tập nghiệm** không?
- Tập nghiệm bị thu hẹp → ``loss_of_solutions`` (thường do chia hai vế cho
  biểu thức chứa ẩn mà không loại nghiệm).
- Tập nghiệm bị mở rộng → ``extra_solutions`` (thường do bình phương hai vế).
- Phát hiện phép biến đổi cấm: chia cho biểu thức chứa ẩn mà không có điều
  kiện ``≠ 0``, hoặc nhân hai vế bất phương trình với biểu thức chưa rõ dấu.

Nguyên tắc an toàn: khi không parse/solve được thì trả ``UNKNOWN`` (không kết
luận), **không** báo FAIL oan.
"""

from __future__ import annotations

import re
import time

import sympy as sp

from .parser import parse_expression
from .status import (
    ConstraintResult,
    Status,
    fail_result,
    pass_result,
    unknown_result,
)

_MAX_STEPS = 40

_STEP_PREFIX_RE = re.compile(
    r"^\s*(?:(?:bước|buoc|step)\s*\d+\s*[:.)-]?|\d+\s*[.)]|[-*•+>]|"
    r"=>|<=>|⇔|→)\s*",
    re.IGNORECASE,
)
_STEP_SPLIT_RE = re.compile(r"\n|\\\\|(?:=>|<=>|⇔|→)")
_INEQUALITY_RE = re.compile(r"<=|>=|\\le\b|\\ge\b|\\lt\b|\\gt\b|[<>≤≥]")
_SQUARE_HINT_RE = re.compile(r"b[iì]nh\s*ph[uư][oơ]ng|binh\s*phuong", re.IGNORECASE)
_DIVIDE_HINT_RE = re.compile(
    r"(?:chia|chia\s+c[ảa]\s+hai\s+v[ếe])\s+(?:c[ảa]\s+)?hai\s+v[ếe]\s+cho\s+(.+?)(?:[.,;]|$)",
    re.IGNORECASE,
)
_MULTIPLY_HINT_RE = re.compile(
    r"(?:nh[âa]n|nhan)\s+(?:c[ảa]\s+)?hai\s+v[ếe]\s+(?:v[ớo]i|cho)\s+(.+?)(?:[.,;]|$)",
    re.IGNORECASE,
)
_DIVISION_PATTERNS = (
    re.compile(r"\\frac\s*\{[^{}]*\}\s*\{\s*([^{}]*[A-Za-z][^{}]*)\s*\}"),
    re.compile(r"/\s*\(?\s*([A-Za-z][A-Za-z0-9_]*)\s*\)?"),
    re.compile(r"\\div\s*\(?\s*([A-Za-z][A-Za-z0-9_]*)\s*\)?"),
)
# Ký hiệu đạo hàm có ``d``/``dx`` ở mẫu số (ví dụ \frac{d}{dx}, dy/dx,
# \frac{\mathrm{d}}{\mathrm{d}x}). Đây là toán tử vi phân, không phải phép
# chia hai vế cho biểu thức chứa ẩn.
_DERIVATIVE_NOTATION_PATTERNS = (
    re.compile(
        r"\\(?:[dtc]?frac)\s*"
        r"\{\s*(?:(?:\\(?:mathrm|text|operatorname)\s*\{\s*d\s*\})|d|\\partial|∂)"
        r"(?:\s*\^\s*(?:\{[^{}]*\}|[A-Za-z0-9]+))?"
        r"(?:\s*[A-Za-z]|\s*\([^{}]*\))?\s*\}\s*"
        r"\{\s*(?:(?:\\(?:mathrm|text|operatorname)\s*\{\s*d\s*\})|d|\\partial|∂)"
        r"(?:\s*\^\s*(?:\{[^{}]*\}|[A-Za-z0-9]+))?"
        r"\s*[A-Za-z]"
        r"(?:\s*\^\s*(?:\{[^{}]*\}|[A-Za-z0-9]+))?\s*\}",
        re.IGNORECASE,
    ),
    re.compile(
        r"(?<![A-Za-z])"
        r"(?:(?:\\(?:mathrm|text|operatorname)\s*\{\s*d\s*\})|d|\\partial|∂)"
        r"(?:\s*\^\s*(?:\{[^{}]*\}|[A-Za-z0-9]+))?"
        r"(?:\s*[A-Za-z]|\s*\([^{}]*\))?\s*/\s*"
        r"(?:(?:\\(?:mathrm|text|operatorname)\s*\{\s*d\s*\})|d|\\partial|∂)"
        r"(?:\s*\^\s*(?:\{[^{}]*\}|[A-Za-z0-9]+))?"
        r"\s*[A-Za-z](?:\s*\^\s*(?:\{[^{}]*\}|[A-Za-z0-9]+))?",
        re.IGNORECASE,
    ),
)
_CONDITION_PAIR_RE = re.compile(
    r"([A-Za-z])\s*(?:\\ne|\\neq|≠|!=|kh[aá]c)\s*([+-]?\d+(?:[.,]\d+)?)",
    re.IGNORECASE,
)
_CONDITION_EXPR_RE = re.compile(
    r"([^,;()]+?)\s*(?:\\ne|\\neq|≠|!=)\s*0"
)
_CONDITION_PAREN_RE = re.compile(
    r"\s*\([^()]*(?:kh[aá]c|≠|!=|\\ne)[^()]*\)",
    re.IGNORECASE,
)
_FUNCTION_NAMES = {
    "sqrt", "sin", "cos", "tan", "cot", "log", "ln", "exp", "abs",
}
_SAFE_WORDS = _FUNCTION_NAMES | {"pi", "oo", "inf", "e"}
_LOG_RE = re.compile(r"\\log\b|(?<![A-Za-z\\])log\s*\(")
_BOXED_ONLY_RE = re.compile(r"^\s*\\{1,2}boxed\s*\{.*\}\s*$", re.DOTALL)


# ---------------------------------------------------------------------------
# Tiện ích chuỗi
# ---------------------------------------------------------------------------


def _normalize_text(text: str) -> str:
    """Chuẩn hoá để tìm điều kiện: bỏ khoảng trắng/backslash, lowercase."""

    value = (text or "").lower()
    value = value.replace("\\left", "").replace("\\right", "")
    value = re.sub(r"\\(?:ne|neq)\b", "!=", value)
    value = value.replace("≠", "!=")
    value = re.sub(r"\s+", "", value)
    value = value.replace("\\", "")
    return value


def _strip_step_prefix(text: str) -> str:
    value = (text or "").strip()
    for _ in range(2):
        updated = _STEP_PREFIX_RE.sub("", value, count=1).strip()
        if updated == value:
            break
        value = updated
    return value.strip().strip("$").strip()


def _with_log_base10(text: str) -> str:
    """Đổi ``log(...)`` không ghi cơ số sang cơ số 10 (quy ước phổ thông VN).

    ``ln`` và ``log_{n}`` giữ nguyên. Chỉ dùng khi so bước giải thất bại với
    quy ước log tự nhiên của SymPy, tránh FAIL oan.
    """

    value = text or ""
    value = re.sub(
        r"(\\log)\s*(?!\s*_)(?=\s*\()", r"\\log_{10}", value
    )
    value = re.sub(
        r"(?<![A-Za-z\\])(log)\s*(?!\s*_)(?=\s*\()", r"log_{10}", value
    )
    return value


def _strip_condition_notes(text: str) -> str:
    """Bỏ ghi chú điều kiện trong ngoặc: ``(x khác 0)``."""

    return _CONDITION_PAREN_RE.sub("", text or "").strip()


def _is_condition_line(text: str) -> bool:
    """Dòng chỉ nêu điều kiện (``x ≠ 0``) chứ không phải bước biến đổi."""

    if not _INEQUALITY_RE.search(text) and not _CONDITION_PAIR_RE.search(text):
        return False
    # Có dấu "=" của phương trình thì vẫn là bước biến đổi.
    stripped = _strip_condition_notes(text)
    return stripped.count("=") == 0 and not _INEQUALITY_RE.search(stripped)


def split_solution_steps(solution: str) -> list[str]:
    """Tách lời giải thành các dòng (bỏ tiền tố ``Bước 1:``...)."""

    if not isinstance(solution, str):
        return []
    steps: list[str] = []
    for raw in _STEP_SPLIT_RE.split(solution):
        value = _strip_step_prefix(raw)
        value = value.strip().rstrip(".;:").strip()
        if not value:
            continue
        # Dòng chỉ chứa đáp án cuối "\boxed{...}" không phải bước biến đổi.
        if _BOXED_ONLY_RE.match(value):
            continue
        steps.append(value)
        if len(steps) >= _MAX_STEPS:
            break
    return steps


# ---------------------------------------------------------------------------
# Parse bước giải
# ---------------------------------------------------------------------------


def _has_text_words(value: str) -> bool:
    """Có từ chữ không phải hàm toán (dấu hiệu văn xuôi tiếng Việt)?"""

    for word in re.findall(r"[A-Za-z]{2,}", value):
        if word.lower() not in _SAFE_WORDS:
            return True
    return False


def _parse_equation(text: str):
    """Parse một dòng thành ``(lhs, rhs)``; ``None`` nếu là bất đẳng thức/chữ."""

    value = _strip_condition_notes(_strip_step_prefix(text))
    if not value or _INEQUALITY_RE.search(value):
        return None
    if value.count("=") != 1:
        return None
    left_text, right_text = value.split("=", 1)
    if _has_text_words(left_text) or _has_text_words(right_text):
        return None
    left = parse_expression(left_text)
    right = parse_expression(right_text)
    if left is None or right is None:
        return None
    symbols = left.free_symbols | right.free_symbols
    if any(len(symbol.name) > 2 for symbol in symbols):
        return None
    return left, right


def _parse_relation(text: str):
    """Parse một dòng bất đẳng thức thành ``sympy.Rel``; ``None`` nếu không rõ."""

    value = _strip_condition_notes(_strip_step_prefix(text))
    if not value or not _INEQUALITY_RE.search(value):
        return None
    value = (
        value.replace("\\le", "<=").replace("\\ge", ">=")
        .replace("\\lt", "<").replace("\\gt", ">")
        .replace("≤", "<=").replace("≥", ">=")
    )
    match = re.search(r"<=|>=|<|>", value)
    if match is None:
        return None
    left_text = value[: match.start()]
    right_text = value[match.end():]
    if _has_text_words(left_text) or _has_text_words(right_text):
        return None
    left = parse_expression(left_text)
    right = parse_expression(right_text)
    if left is None or right is None:
        return None
    operator = match.group(0)
    builder = {"<": sp.Lt, "<=": sp.Le, ">": sp.Gt, ">=": sp.Ge}[operator]
    return builder(left, right)


def _split_assignment_segments(text: str) -> list[str]:
    """Tách ``x = 2, x = -2`` thành từng mệnh đề (bỏ qua trong ngoặc)."""

    parts: list[str] = []
    depth = 0
    current: list[str] = []
    for char in text:
        if char in "{(":
            depth += 1
        elif char in "})":
            depth = max(depth - 1, 0)
        if depth == 0 and char in ",;":
            parts.append("".join(current))
            current = []
            continue
        current.append(char)
    parts.append("".join(current))
    return [part.strip() for part in parts if part.strip()]


def _assignment_solutions(text: str):
    """Parse ``x = 2, x = -2`` / ``x_1 = 1, x_2 = 2`` -> ``(set, biến)``."""

    value = _strip_condition_notes(_strip_step_prefix(text))
    if not value:
        return None
    segments = _split_assignment_segments(value)
    if not segments:
        return None
    variable = None
    values = set()
    for segment in segments:
        match = re.match(
            r"^([A-Za-z])(?:_\{?[A-Za-z0-9]+\}?)?\s*=\s*(.+)$", segment
        )
        if match is None:
            return None
        name = match.group(1)
        if variable is None:
            variable = sp.Symbol(name)
        elif variable.name != name:
            return None
        if _has_text_words(match.group(2)):
            return None
        parsed = parse_expression(match.group(2))
        if parsed is None or parsed.free_symbols:
            return None
        values.add(parsed)
    return values, variable


def _assignment_symbol_name(line: str) -> str | None:
    """Tên biến nếu ``line`` là dòng gán nghiệm thuần (``x = 2``)."""

    parsed = _assignment_solutions(line)
    if parsed is None or parsed[1] is None:
        return None
    return parsed[1].name


def _merge_assignment_lines(chain):
    """Gộp các dòng gán nghiệm liên tiếp (``x = 2`` rồi ``x = -2``).

    LLM thường liệt kê mỗi nghiệm một dòng; nếu so từng cặp sẽ báo "mất
    nghiệm" oan. Gộp chúng thành ``x = 2, x = -2`` trước khi so tập nghiệm.
    """

    merged: list[tuple[int, str]] = []
    for index, line in chain:
        key = _assignment_symbol_name(line)
        if merged:
            previous_index, previous_line = merged[-1]
            if key is not None and key == _assignment_symbol_name(previous_line):
                merged[-1] = (previous_index, f"{previous_line}, {line}")
                continue
        merged.append((index, line))
    return merged


# ---------------------------------------------------------------------------
# Giải và so tập nghiệm
# ---------------------------------------------------------------------------


def _finite_solutions(solution):
    """Đổi kết quả ``solveset`` thành ``set`` hữu hạn; ``None`` nếu không rõ."""

    if solution is None:
        return None
    if solution is sp.S.EmptySet:
        return set()
    if isinstance(solution, sp.FiniteSet):
        return set(solution)
    if isinstance(solution, sp.Union):
        values = set()
        for item in solution.args:
            part = _finite_solutions(item)
            if part is None:
                return None
            values |= part
        return values
    return None


def _solve_equation(left, right, variable):
    """Tập nghiệm thực (hữu hạn) của ``left = right``; ``None`` nếu không rõ."""

    try:
        expression = sp.together(left - right)
        solution = sp.solveset(expression, variable, domain=sp.S.Reals)
    except Exception:  # noqa: BLE001
        try:
            values = sp.solve(sp.Eq(left, right), variable)
        except Exception:  # noqa: BLE001
            return None
        if not isinstance(values, list) or not values:
            return None
        result = set()
        for value in values:
            if not isinstance(value, sp.Basic):
                return None
            if value.has(sp.I, sp.zoo, sp.nan, sp.oo, -sp.oo):
                return None
            result.add(value)
        return result
    return _finite_solutions(solution)


def _solve_relation(relation, variable):
    """Tập nghiệm của bất đẳng thức; ``None`` nếu không giải được."""

    try:
        from sympy.solvers.inequalities import solve_univariate_inequality

        return solve_univariate_inequality(relation, variable, relational=False)
    except Exception:  # noqa: BLE001
        return None


def _same_value(first, second) -> bool:
    try:
        return bool(sp.simplify(first - second) == 0)
    except Exception:  # noqa: BLE001
        return False


def _set_difference(first: set, second: set) -> list:
    return [
        value
        for value in sorted(first, key=sp.default_sort_key)
        if not any(_same_value(value, other) for other in second)
    ]


def _sets_equivalent(first, second):
    """So hai tập SymPy; ``None`` nếu không kết luận được."""

    try:
        if first == second:
            return True
        difference = first.symmetric_difference(second)
        if difference == sp.S.EmptySet:
            return True
        simplified = sp.simplify(difference)
        if simplified == sp.S.EmptySet:
            return True
        return False
    except Exception:  # noqa: BLE001
        return None


def _format_solutions(values) -> str:
    if isinstance(values, set):
        return ", ".join(str(value) for value in sorted(values, key=sp.default_sort_key))
    return str(values)


def _collect_conditions(text: str) -> list[tuple[str | None, sp.Expr]]:
    """Thu điều kiện dạng ``x ≠ 0`` hoặc ``expr ≠ 0`` trong một dòng."""

    conditions: list[tuple[str | None, sp.Expr]] = []
    for match in _CONDITION_PAIR_RE.finditer(text or ""):
        raw = match.group(2).replace(",", ".")
        try:
            value = sp.sympify(raw)
        except Exception:  # noqa: BLE001
            continue
        conditions.append((match.group(1).lower(), value))
    for match in _CONDITION_EXPR_RE.finditer(text or ""):
        expression = parse_expression(match.group(1).strip())
        if expression is not None and expression != 0:
            conditions.append((None, expression))
    return conditions


def _filter_roots(values: set, conditions, variable) -> set:
    """Bỏ nghiệm vi phạm điều kiện ``x ≠ a`` hoặc ``expr ≠ 0``."""

    if not values or not conditions:
        return values
    kept = set()
    for root in values:
        rejected = False
        for name, condition in conditions:
            if name is not None:
                if variable is not None and name == variable.name:
                    if _same_value(root, condition):
                        rejected = True
                        break
                continue
            try:
                if _same_value(condition.subs(variable, root), 0):
                    rejected = True
                    break
            except Exception:  # noqa: BLE001
                continue
        if not rejected:
            kept.add(root)
    return kept


def _step_solution_set(text: str, variable=None, conditions=None, log_base=None):
    """Tập nghiệm của một dòng bước giải; trả ``(tập nghiệm|None, biến|None)``.

    ``tập nghiệm`` có thể là ``set`` hữu hạn hoặc ``sympy.Set`` (bất đẳng thức).
    """

    if log_base == 10:
        text = _with_log_base10(text)
    own_conditions = _collect_conditions(text)
    all_conditions = list(conditions or []) + own_conditions

    relation = _parse_relation(text)
    if relation is not None:
        symbols = relation.free_symbols
        if variable is None:
            if len(symbols) != 1:
                return None, None
            variable = next(iter(symbols))
        if symbols and variable not in symbols:
            return None, None
        return _solve_relation(relation, variable), variable

    equation = _parse_equation(text)
    if equation is not None:
        left, right = equation
        symbols = left.free_symbols | right.free_symbols
        if variable is None:
            if len(symbols) != 1:
                return None, None
            variable = next(iter(symbols))
        if symbols and variable not in symbols:
            return None, None
        values = _solve_equation(left, right, variable)
        if values is None:
            return None, None
        return _filter_roots(values, all_conditions, variable), variable

    assignment = _assignment_solutions(text)
    if assignment is not None:
        values, assignment_variable = assignment
        if variable is not None and variable.name != assignment_variable.name:
            return None, None
        if assignment_variable is None:
            return None, None
        return _filter_roots(values, all_conditions, assignment_variable), assignment_variable

    return None, None


def _step_variable(text: str):
    """Biến xuất hiện trong dòng (ưu tiên ký hiệu một chữ cái)."""

    symbols = set()
    equation = _parse_equation(text)
    if equation is not None:
        symbols = equation[0].free_symbols | equation[1].free_symbols
    else:
        relation = _parse_relation(text)
        if relation is not None:
            symbols = relation.free_symbols
    if symbols:
        if len(symbols) == 1:
            return next(iter(symbols))
        for symbol in sorted(symbols, key=lambda item: item.name):
            if symbol.name == "x":
                return symbol
        return sorted(symbols, key=lambda item: item.name)[0]
    assignment = _assignment_solutions(text)
    if assignment is not None:
        return assignment[1]
    match = re.search(r"\b([a-zA-Z])\b", _strip_step_prefix(text))
    return sp.Symbol(match.group(1)) if match else None


# ---------------------------------------------------------------------------
# Phép biến đổi cấm
# ---------------------------------------------------------------------------


def _has_nonzero_condition(steps: list[str], expression_text: str, variable) -> bool:
    """Đã có điều kiện ``expr ≠ 0`` (hoặc ``variable ≠ root``) chưa?"""

    normalized_steps = [_normalize_text(step) for step in steps]
    expression = parse_expression(expression_text)

    if expression is None:
        target = _normalize_text(expression_text)
        return any(
            f"{target}!=0" in step or f"0!={target}" in step
            for step in normalized_steps
        )

    if not expression.free_symbols:
        return True  # hằng số khác 0

    target = _normalize_text(sp.sstr(expression))
    for step in normalized_steps:
        if f"{target}!=0" in step or f"0!={target}" in step:
            return True

    try:
        roots = sp.solve(expression, variable) if variable is not None else []
    except Exception:  # noqa: BLE001
        roots = []
    if not isinstance(roots, list):
        roots = []

    name = str(getattr(variable, "name", "x")).lower()
    for step in normalized_steps:
        for root in roots:
            value = _normalize_text(sp.sstr(root))
            patterns = (
                f"{name}!={value}",
                f"{value}!={name}",
                f"{name}khac{value}",
                f"{name}khác{value}",
            )
            if any(pattern in step for pattern in patterns):
                return True
    return False


def _divisor_contains_variable(divisor: str, variable) -> bool:
    value = (divisor or "").strip().strip("()").strip()
    if not value:
        return False
    if value.lower() in _FUNCTION_NAMES:
        return True
    expression = parse_expression(value)
    if expression is None:
        return False
    return bool(expression.free_symbols)


def _clean_operand(text: str) -> str:
    value = re.split(
        r"\s+(?:ta|duoc|được|suy|nen|nên|thi|thì)\b",
        (text or "").strip(),
        maxsplit=1,
        flags=re.IGNORECASE,
    )[0]
    return value.strip()


def _strip_derivative_notation(text: str) -> str:
    """Bỏ toán tử vi phân để ``dx`` không bị hiểu là mẫu số cần chia."""

    value = text or ""
    for pattern in _DERIVATIVE_NOTATION_PATTERNS:
        value = pattern.sub(" ", value)
    return value


_GEOMETRY_LABEL_RE = re.compile(r"^[A-Z]{2,}(?:_\{?[A-Za-z0-9]+\}?)?$")


def _is_geometry_label(divisor: str) -> bool:
    """Tên đoạn thẳng/hình vẽ (SA, OA, AB...) — không phải ẩn bị chia."""

    value = re.sub(r"\s+", "", divisor or "").strip("()")
    return bool(_GEOMETRY_LABEL_RE.fullmatch(value))


def _line_divisors(line: str) -> set[str]:
    """Biểu thức mẫu số/chia xuất hiện trong một dòng."""

    value = _strip_derivative_notation(line or "")
    divisors: set[str] = set()
    for pattern in _DIVISION_PATTERNS:
        for match in pattern.finditer(value):
            divisors.add(_clean_operand(match.group(1)))
    for match in _DIVIDE_HINT_RE.finditer(value):
        divisors.add(_clean_operand(match.group(1)))
    return {item for item in divisors if item}


def _forbidden_operations(
    steps_so_far: list[str],
    previous_line: str,
    line: str,
    variable,
) -> list[ConstraintResult]:
    """FAIL cho phép chia/nhân bị cấm *mới xuất hiện* ở ``line``."""

    results: list[ConstraintResult] = []
    var = variable or _step_variable(line)
    step_no = len(steps_so_far)

    previous_divisors = {
        _normalize_text(item) for item in _line_divisors(previous_line)
    }
    for divisor in _line_divisors(line):
        if _normalize_text(divisor) in previous_divisors:
            continue
        if _is_geometry_label(divisor):
            continue
        if not _divisor_contains_variable(divisor, var):
            continue
        if var is not None and _has_nonzero_condition(steps_so_far, divisor, var):
            continue
        results.append(
            fail_result(
                "STEP-03",
                (
                    f"Bước {step_no}: chia hai vế cho biểu thức chứa ẩn "
                    f"'{divisor}' mà không có điều kiện khác 0."
                ),
                offending_value=divisor,
                source="step_verifier",
            )
        )

    if _INEQUALITY_RE.search(_strip_condition_notes(line)):
        for match in _MULTIPLY_HINT_RE.finditer(line):
            factor = _clean_operand(match.group(1))
            expression = parse_expression(factor)
            has_variable = (
                bool(expression.free_symbols)
                if expression is not None
                else False
            )
            if not has_variable:
                continue
            if var is not None and _has_nonzero_condition(steps_so_far, factor, var):
                continue
            results.append(
                fail_result(
                    "STEP-04",
                    (
                        f"Bước {step_no}: nhân hai vế bất phương trình với "
                        f"'{factor}' nhưng chưa xét dấu biểu thức."
                    ),
                    offending_value=factor,
                    source="step_verifier",
                )
            )
    return results


# ---------------------------------------------------------------------------
# API công khai
# ---------------------------------------------------------------------------


def _quick_equivalent(first, second) -> bool:
    """So nhanh hai tập nghiệm; ``False`` nếu không kết luận được."""

    if first is None or second is None:
        return False
    if isinstance(first, set) and isinstance(second, set):
        return (
            not _set_difference(first, second)
            and not _set_difference(second, first)
        )
    return _sets_equivalent(first, second) is True


def verify_step_equivalence(
    prev_expr: str, next_expr: str, variable=None, conditions=None
) -> dict:
    """So tập nghiệm của hai dòng liên tiếp.

    Trả về::

        {
            "equivalent": True/False/None,
            "issue": "none" | "loss_of_solutions" | "extra_solutions"
                     | "mixed" | "solutions_differ" | "unparsed",
            "detail": "...",
            "prev_solutions": "...",
            "next_solutions": "...",
        }
    """

    if isinstance(variable, str) and variable.strip():
        variable = sp.Symbol(variable.strip())
    symbol = variable if variable is not None else _step_variable(prev_expr)
    prev_set, symbol = _step_solution_set(prev_expr, symbol, conditions)
    next_set, symbol = _step_solution_set(next_expr, symbol, conditions)

    # Quy ước log: SymPy hiểu ``log`` là log tự nhiên, còn chương trình phổ
    # thông Việt Nam dùng ``log`` = cơ số 10. Nếu hai cách cho kết quả khác
    # nhau, thử lại với cơ số 10 trước khi kết luận sai.
    if (
        _LOG_RE.search(f"{prev_expr} {next_expr}")
        and not _quick_equivalent(prev_set, next_set)
    ):
        alt_prev, alt_symbol = _step_solution_set(
            prev_expr, symbol, conditions, log_base=10
        )
        alt_next, _ = _step_solution_set(
            next_expr, symbol, conditions, log_base=10
        )
        if _quick_equivalent(alt_prev, alt_next):
            prev_set, next_set = alt_prev, alt_next
            if alt_symbol is not None:
                symbol = alt_symbol

    if prev_set is None or next_set is None:
        return {
            "equivalent": None,
            "issue": "unparsed",
            "detail": "Không parse/giải được một trong hai bước (bất đẳng thức/chữ).",
            "prev_solutions": "",
            "next_solutions": "",
        }

    # Bất đẳng thức: tập nghiệm là Interval/Union -> so trực tiếp.
    if not isinstance(prev_set, set) or not isinstance(next_set, set):
        equivalent = _sets_equivalent(prev_set, next_set)
        if equivalent is None:
            return {
                "equivalent": None,
                "issue": "unparsed",
                "detail": "Không so được tập nghiệm bất đẳng thức.",
                "prev_solutions": _format_solutions(prev_set),
                "next_solutions": _format_solutions(next_set),
            }
        return {
            "equivalent": equivalent,
            "issue": "none" if equivalent else "solutions_differ",
            "detail": (
                "Hai bước có cùng tập nghiệm."
                if equivalent
                else "Tập nghiệm hai bước khác nhau."
            ),
            "prev_solutions": _format_solutions(prev_set),
            "next_solutions": _format_solutions(next_set),
        }

    lost = _set_difference(prev_set, next_set)
    extra = _set_difference(next_set, prev_set)

    if lost and extra:
        issue = "mixed"
        detail = (
            f"Mất nghiệm {_format_solutions(set(lost))}, "
            f"thêm nghiệm {_format_solutions(set(extra))}."
        )
    elif lost:
        issue = "loss_of_solutions"
        detail = f"Bước sau làm mất nghiệm: {_format_solutions(set(lost))}."
    elif extra:
        issue = "extra_solutions"
        detail = f"Bước sau sinh nghiệm ngoại lai: {_format_solutions(set(extra))}."
        if _SQUARE_HINT_RE.search(next_expr) or _SQUARE_HINT_RE.search(prev_expr):
            detail += " Nghi ngoại lai do bình phương hai vế."
    else:
        issue = "none"
        detail = "Hai bước có cùng tập nghiệm."

    return {
        "equivalent": issue == "none",
        "issue": issue,
        "detail": detail,
        "prev_solutions": _format_solutions(prev_set),
        "next_solutions": _format_solutions(next_set),
    }


def verify_solution_steps(steps, variable=None) -> dict:
    """Kiểm tra toàn bộ chuỗi bước giải (nhận list hoặc chuỗi nhiều dòng)."""

    started = time.perf_counter()
    if isinstance(variable, str) and variable.strip():
        variable = sp.Symbol(variable.strip())
    lines = (
        split_solution_steps(steps)
        if isinstance(steps, str)
        else [_strip_step_prefix(str(step)) for step in (steps or []) if str(step).strip()]
    )
    lines = [
        line
        for line in lines
        if line and not _BOXED_ONLY_RE.match(line)
    ]

    # Dòng điều kiện (x ≠ 0) không phải bước biến đổi nhưng vẫn dùng để lọc nghiệm.
    chain = [(index, line) for index, line in enumerate(lines) if not _is_condition_line(line)]
    # LLM liệt kê mỗi nghiệm một dòng: gộp lại trước khi so từng cặp.
    chain = _merge_assignment_lines(chain)

    if len(chain) < 2:
        return {
            "overall_valid": None,
            "status": Status.UNKNOWN.value,
            "steps_analyzed": 0,
            "step_results": [],
            "violations": [],
            "loss_of_solutions": False,
            "extra_solutions": False,
            "forbidden_violations": [],
            "latency_ms": (time.perf_counter() - started) * 1000,
        }

    step_results = []
    violations: list[ConstraintResult] = []
    seen_violations: set[str] = set()
    loss = False
    extra = False
    parsed_pairs = 0

    for status_index in range(1, len(chain)):
        prev_index, previous = chain[status_index - 1]
        current_index, current = chain[status_index]
        steps_so_far = lines[: current_index + 1]
        conditions = [
            condition
            for line in steps_so_far
            for condition in _collect_conditions(line)
        ]

        for item in _forbidden_operations(steps_so_far, previous, current, variable):
            if item.message in seen_violations:
                continue
            seen_violations.add(item.message)
            violations.append(item)

        verdict = verify_step_equivalence(previous, current, variable, conditions)
        step_results.append(
            {
                "step_pair": (prev_index, current_index),
                "prev": previous,
                "next": current,
                "result": verdict,
            }
        )
        if verdict["equivalent"] is False:
            if verdict["issue"] in {"loss_of_solutions", "mixed"}:
                loss = True
            if verdict["issue"] in {"extra_solutions", "mixed"}:
                extra = True
            rule_id = (
                "STEP-02"
                if verdict["issue"] == "extra_solutions"
                else "STEP-01"
            )
            message = (
                f"Bước {prev_index + 1}→{current_index + 1}: {verdict['detail']} "
                f"({previous} ⇒ {current})"
            )
            if message not in seen_violations:
                seen_violations.add(message)
                violations.append(
                    fail_result(
                        rule_id,
                        message,
                        offending_value={
                            "prev": previous,
                            "next": current,
                            "issue": verdict["issue"],
                        },
                        source="step_verifier",
                    )
                )
        elif verdict["equivalent"] is True:
            parsed_pairs += 1

    overall = None
    if any(item.status is Status.FAIL for item in violations):
        overall = False
    elif parsed_pairs == len(chain) - 1:
        overall = True

    return {
        "overall_valid": overall,
        "status": (
            Status.FAIL.value
            if overall is False
            else Status.PASS.value
            if overall is True
            else Status.UNKNOWN.value
        ),
        "steps_analyzed": len(step_results),
        "step_results": step_results,
        "violations": [
            {
                "rule_id": item.rule_id,
                "status": item.status.value,
                "message": item.message,
            }
            for item in violations
        ],
        "loss_of_solutions": loss,
        "extra_solutions": extra,
        "forbidden_violations": [
            item.message
            for item in violations
            if item.rule_id in {"STEP-03", "STEP-04"}
        ],
        "latency_ms": (time.perf_counter() - started) * 1000,
    }


def check_solution_steps(solution: str, variable=None) -> list[ConstraintResult]:
    """Phiên bản trả ``ConstraintResult`` để nối vào pipeline chấm điểm."""

    report = verify_solution_steps(solution, variable)
    results: list[ConstraintResult] = []

    for item in report["violations"]:
        results.append(
            ConstraintResult(
                rule_id=item["rule_id"],
                status=Status(item["status"]),
                message=item["message"],
                source="step_verifier",
            )
        )

    if not results:
        if report["overall_valid"] is True:
            results.append(
                pass_result(
                    "STEP-00",
                    f"Đã kiểm tra {report['steps_analyzed']} bước: tương đương.",
                    source="step_verifier",
                )
            )
        else:
            results.append(
                unknown_result(
                    "STEP-00",
                    "Chưa kết luận được toàn bộ chuỗi bước (thiếu dòng parse được).",
                    source="step_verifier",
                )
            )
    return results
