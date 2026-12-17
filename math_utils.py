"""Tiện ích toán học dùng chung: trích và chuẩn hoá đáp án."""

from __future__ import annotations

import re
import unicodedata


def normalize_question(text: str) -> str:
    """Chuẩn hoá đề bài để dùng làm cache key / so sánh trùng lặp.

    Không làm thay đổi nghĩa toán học: bỏ delimiter $, đưa về Unicode NFC,
    gộp khoảng trắng, chuyển chữ thường.
    """
    if not text:
        return ""
    value = unicodedata.normalize("NFC", str(text))
    value = value.replace("$", " ")
    value = re.sub(r"\\\(|\\\)|\\\[|\\\]", " ", value)
    value = re.sub(r"\s+", " ", value)
    return value.strip().lower()


_ASY_BLOCK_RE = re.compile(r"\[asy\][\s\S]*?(?:\[/asy\]|$)", re.IGNORECASE)
_ASY_ENV_RE = re.compile(
    r"\\begin\{asy\}[\s\S]*?(?:\\end\{asy\}|$)", re.IGNORECASE
)
_ASY_LINE_RE = re.compile(
    r"^\s*(?:unitsize|size|import|include|draw|fill|filldraw|label|dot|"
    r"pair|path|pen|transform|picture|real|int|bool|string|Label|guide|"
    r"frame|arrowbar)\b.*;\s*$",
    re.IGNORECASE,
)
_MARKDOWN_FENCE_RE = re.compile(r"^\s*```[a-zA-Z0-9_-]*\s*$")


def strip_diagram_code(text: str) -> str:
    r"""Bỏ mã vẽ hình (Asymptote) mà model đôi khi chèn vào lời giải.

    Model local được học từ dữ liệu có kèm khối ``[asy]...[/asy]``. Khối này
    không phải lời giải, lại chứa ``$A$``, ``label(...)`` khiến frontend hiểu
    nhầm là công thức và in lặp ký tự. Chỉ lọc mã vẽ, giữ nguyên nội dung toán.
    """
    if not text:
        return text
    raw = str(text)
    if not re.search(
        r"\[asy\]|\[/asy\]|\\begin\{asy\}|\\end\{asy\}|"
        r"^\s*(?:unitsize|draw|label|fill|filldraw|pair|path|pen)\b",
        raw,
        flags=re.IGNORECASE | re.MULTILINE,
    ):
        return raw

    cleaned = raw.replace("\r\n", "\n").replace("\r", "\n")
    cleaned = _ASY_BLOCK_RE.sub("", cleaned)
    cleaned = _ASY_ENV_RE.sub("", cleaned)
    # Khối chưa đóng (do output bị cắt token) hoặc thẻ sót lại.
    cleaned = re.sub(r"\[/?asy\]", "", cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r"\\begin\{asy\}|\\end\{asy\}", "", cleaned, flags=re.IGNORECASE)

    lines: list[str] = []
    for line in cleaned.split("\n"):
        if (
            _ASY_LINE_RE.match(line)
            or _MARKDOWN_FENCE_RE.match(line)
            or line.strip() == "```"
        ):
            continue
        lines.append(line.rstrip())
    cleaned = "\n".join(lines)
    cleaned = re.sub(r"\n{3,}", "\n\n", cleaned)
    return cleaned.strip()


def replace_final_boxed(text: str, new_value: str) -> str:
    r"""Thay nội dung ``\boxed{...}`` cuối cùng bằng ``new_value``.

    Якщо model không sinh \boxed{...}, đáp án sẽ được thêm vào cuối văn bản.
    Giữ nguyên các bước giải, chỉ sửa đáp án cuối.
    """
    if not text:
        return f"\\boxed{{{new_value}}}"
    matches = list(re.finditer(r"\\boxed\s*\{", str(text)))
    if not matches:
        return f"{str(text).rstrip()}\n\n\\boxed{{{new_value}}}"

    last = matches[-1]
    open_index = last.end() - 1  # vị trí dấu { của \boxed{
    end = _find_balanced(str(text), open_index, "{", "}")
    if end == -1:
        return f"{str(text).rstrip()}\n\n\\boxed{{{new_value}}}"
    return str(text[:open_index + 1]) + new_value + str(text[end:])


def extract_boxed(text: str) -> str:
    r"""Trích nội dung trong ``\\boxed{...}`` **cuối cùng**.

    Model đôi khi lỡ đóng khung cả kết quả trung gian; đáp án cuối cùng nằm ở
    lần xuất hiện sau cùng. Hỗ trợ ngoặc lồng nhau. Trả về chuỗi rỗng nếu
    không tìm thấy.
    """
    if not text:
        return ""
    raw = str(text)
    for match in reversed(list(re.finditer(r"\\boxed\s*\{", raw))):
        start = match.end()
        depth = 1
        index = start
        while index < len(raw) and depth > 0:
            char = raw[index]
            if char == "{":
                depth += 1
            elif char == "}":
                depth -= 1
            index += 1
        if depth == 0:
            return raw[start : index - 1].strip()
    return ""


def _to_sympy(text: str):
    """Chuyển đáp án đã chuẩn hoá sang biểu thức sympy (best effort)."""
    import sympy

    expr = text
    expr = re.sub(r"\\text\{[^{}]*\}", "", expr)
    expr = expr.replace("\\cdot", "*").replace("\\times", "*")
    expr = expr.replace("\\sqrt", "sqrt").replace("\\pi", "pi")
    expr = expr.replace("\\infty", "oo").replace("\\%", "/100")
    expr = expr.replace("^", "**")
    expr = re.sub(r"(?<=\d),(?=\d{3}\b)", "", expr)
    return sympy.sympify(expr)


def _strip_trailing_units(text: str) -> str:
    """Bỏ hậu tố đơn vị dạng ``\\text{...}`` ở cuối đáp án.

    Ví dụ: ``65 \\text{ vé trẻ em }`` -> ``65``;
    ``2500\\ \\text{ft}^{2}`` -> ``2500``.
    """
    stripped = re.sub(
        r"\\text\s*\{[^{}]*\}\s*(?:\^\s*\{?[^{}]*\}?)?\s*$",
        "",
        str(text).strip(),
    )
    return stripped.rstrip("\\ \t\n")


def _split_top_level_tokens(text: str) -> list[str]:
    """Tách theo dấu phẩy ở tầng ngoài cùng, tôn trọng ngoặc lồng nhau."""
    depth = 0
    parts: list[str] = []
    current: list[str] = []
    for char in str(text):
        if char in "([{":
            depth += 1
        elif char in ")]}":
            depth = max(0, depth - 1)
        if char == "," and depth == 0:
            parts.append("".join(current))
            current = []
        else:
            current.append(char)
    parts.append("".join(current))
    return [part.strip() for part in parts if part.strip()]


def _as_set(text: str) -> list[str] | None:
    r"""Nhận dạng đáp án dạng tập ``{2,3}`` và trả về list phần tử đã sort."""
    match = re.fullmatch(r"\{(.*)\}", str(text).strip())
    if not match:
        return None
    tokens = _split_top_level_tokens(match.group(1))
    if len(tokens) < 2:
        return None
    return sorted(tokens)


def _strip_condition_tail(text: str) -> str:
    r"""Bỏ phần điều kiện miền ở cuối đáp án (không làm đổi đáp án).

    Ví dụ: ``b - 1 $b\\neq 1$`` -> ``b - 1``. Cho phép có ``}`` và ``$`` dính
    theo sau (model hay sinh ``\\text{$}`` ở cuối).
    """
    text = str(text)
    pattern = r"\$[^$]*(?:\\(?:neq|ne|geq|leq|ge|le|gt|lt|geqslant|leqslant)|[<>]=?|≠|≥|≤)[^$]*\$[\s\}\$]*$"
    for _ in range(3):
        new_text = re.sub(pattern, "", text, flags=re.I)
        if new_text == text:
            break
        text = new_text
    # Bỏ \text{...} cuối chứa điều kiện (không cần có $ bao).
    text = re.sub(
        r"(?:\\text|\\textrm|\\mathrm)\s*\{[^{}]*(?:\\(?:neq|ne|geq|leq|ge|le|gt|lt|geqslant|leqslant)|[<>]=?|≠|≥|≤)[^{}]*\}\s*$",
        "",
        text,
        flags=re.I,
    )
    # Bỏ đuôi \text{ chưa đóng ở cuối (model sinh thiếu ngoặc).
    text = re.sub(
        r"(?:\\text|\\textrm|\\mathrm)\s*\{[^{}]*$",
        "",
        text,
        flags=re.I,
    )
    # Bỏ từ nối điều kiện ở cuối.
    text = re.sub(r"(?:với|điều\s+kiện|trong\s+đó)\s*$", "", text, flags=re.I)
    return text


def answers_equivalent(answer_a: str, answer_b: str) -> bool:
    """So sánh đáp án: khớp chuỗi chuẩn hoá hoặc tương đương đại số.

    Chỉ trả ``True`` khi bộ so sánh kết luận chắc chắn ``PASS``. Đáp án
    ``UNPARSEABLE`` được coi là ``False`` để không thổi phồng accuracy;
    gọi ``answer_equivalence.compare_answers()`` nếu cần verdict chi tiết.
    """
    from answer_equivalence import compare_answers

    return compare_answers(answer_a, answer_b)["verdict"] == "PASS"


def normalize_answer(answer: str) -> str:
    """Chuẩn hoá đáp án để so sánh thô (không thay thế sympy)."""
    text = str(answer).strip()
    text = re.sub(r"\\boxed\s*\{", "{", text)
    text = text.replace("\\$", "").replace("$", "")
    text = text.replace("\\left", "").replace("\\right", "")
    text = re.sub(
        r"\\(?:displaystyle|textstyle|scriptstyle|scriptscriptstyle)", "", text
    )
    # \dfrac/\tfrac -> \frac để xử lý chung cùng quy tắc dưới đây
    text = text.replace("\\dfrac", "\\frac").replace("\\tfrac", "\\frac")
    # \frac{a}{b} -> a/b, lặp để xử lý phân số lồng nhau.
    for _ in range(3):
        text = re.sub(
            r"\\(?:d|t)?frac\s*\{([^{}]*)\}\s*\{([^{}]*)\}",
            r"\1/\2",
            text,
        )
    # TeX cho phép \frac83 thay vì \frac{8}{3}.
    text = re.sub(
        r"\\(?:d|t)?frac\s*([0-9a-zA-Z])\s*([0-9a-zA-Z])",
        r"\1/\2",
        text,
    )
    # \sqrt[n]{x} -> (x)**(1/n)
    text = re.sub(
        r"\\sqrt\s*\[([^\]]*)\]\s*\{([^{}]*)\}",
        r"(\2)**(1/(\1))",
        text,
    )
    # \sqrt{x} -> sqrt(x), lặp để xử lý căn lồng nhau
    for _ in range(3):
        text = re.sub(
            r"\\sqrt\s*\{([^{}]*)\}",
            r"sqrt(\1)",
            text,
        )
    # \sqrt7 -> sqrt(7) (viết tắt không dùng ngoặc nhọn)
    text = re.sub(
        r"\\sqrt\s*([0-9a-zA-Z])",
        r"sqrt(\1)",
        text,
    )
    # Bỏ điều kiện miền kèm theo ở cuối, ví dụ "b-1\;(b\neq 1)".
    # Điều kiện không làm thay đổi đáp án, chỉ bổ sung ràng buộc.
    text = re.sub(
        r"\(\s*[^()]*(?:\\(?:neq|ne|geq|leq|ge|le|gt|lt)|[<>]=?)[^()]*\)\s*$",
        "",
        text,
    )
    text = text.replace("{", "").replace("}", "")
    text = re.sub(r"\\[,;:! ]", "", text)
    text = re.sub(r"\s+", "", text)
    text = text.strip(".")
    return text.lower()


# ---------------------------------------------------------------------------
# Gói LaTeX trần tả vào delimiter $...$ để Web UI/KaTeX render đúng.
# ---------------------------------------------------------------------------

_LATEX_MARKER = re.compile(r"\\(?:[a-zA-Z]+|\{|\}|\[|\]|[^a-zA-Z])")
_LATEX_ONLY_LINE = re.compile(
    r"^\s*\\(?:begin|end|frac|sqrt|sum|int|prod|lim|alpha|beta|gamma|delta|"
    r"theta|lambda|mu|pi|sigma|phi|omega|Delta|Sigma|Phi|Omega|angle|"
    r"cdot|times|div|leq|geq|neq|approx|infty|cdot|circ|pm|mp|approx|"
    r"cong|equiv|perp|parallel|triangle|square|subset|supset|cup|cap|"
    r"emptyset|in|notin|forall|exists|implies|iff|left|right|boxed|text|"
    r"mathbb|mathrm|mathbf|mathit)\b"
)


def _find_balanced(text: str, start: int, open_ch: str, close_ch: str) -> int:
    """Tìm vị trí đóng ngoặc cân bằng bắt đầu từ vị trí mở ngoặc ``start``."""
    depth = 1
    i = start + 1
    while i < len(text):
        if text[i] == open_ch:
            depth += 1
        elif text[i] == close_ch:
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return -1


def _is_mathy(inner: str) -> bool:
    """Kiểm tra chuỗi trong ngoặc có phải công thức LaTeX hay không."""
    # Có ký hiệu LaTeX (\frac, \sqrt, ^, _, \boxed...) hoặc nhiều ký hiệu toán.
    if _LATEX_MARKER.search(inner):
        return True
    # Có nhiều ký hiệu toán đơn lẻ (>2) như ∠, √, π... (đã được Unicode trước đó)
    math_chars = set("√π∠≤≥≠≠∞αβγθΔΣΦΩ∑∫∂∇∀∃∈⊂∪∩∅±×÷·°")
    return sum(1 for c in inner if c in math_chars) >= 2


def _convert_paren_math(text: str) -> str:
    """Chuyển ``( ... )`` / ``[ ... ]`` chứa LaTeX thành $...$ / $$...$$.

    Và bọc ``\\boxed{...}`` trần tả (không có delimiter) vào ``$...$`` để
    frontend (KaTeX) render đúng công thức toán học.

    Ngoặc đơn thuần của văn tiếng Việt ("(3) và (2)") giữ nguyên.
    """
    # Bước 1: bọc \boxed{...} trần tả vào $...$ (xử lý nested braces).
    result: list[str] = []
    i = 0
    n = len(text)
    while i < n:
        if text.startswith("\\boxed{", i):
            depth = 1
            j = i + len("\\boxed{")
            while j < n and depth > 0:
                if text[j] == "{":
                    depth += 1
                elif text[j] == "}":
                    depth -= 1
                j += 1
            if depth == 0:
                result.append(f"${text[i:j]}$")
                i = j
                continue
        result.append(text[i])
        i += 1
    text = "".join(result)

    # Bước 2: xử lý ngoặc đơn/ngoặc vuông chứa LaTeX như cũ.
    i = 0
    n = len(text)
    out: list[str] = []
    while i < n:
        ch = text[i]
        if ch in "([":
            close_ch = ")" if ch == "(" else "]"
            end = _find_balanced(text, i, ch, close_ch)
            if end != -1:
                inner = text[i + 1 : end]
                if _is_mathy(inner):
                    wrap = "$" if ch == "(" else "$$"
                    out.append(wrap + inner.strip() + wrap)
                    i = end + 1
                    continue
        out.append(ch)
        i += 1
    return "".join(out)


def _wrap_bare_latex(text: str) -> str:
    """Bọc lệnh LaTeX trần tả nằm ngoài delimiter $...$ vào $...$.

    Chỉ xử lý đoạn văn bản chưa nằm trong $...$, $$...$$, \(...\), \[...\].
    """
    result: list[str] = []
    last_end = 0
    for match in re.finditer(
        r"(\$\$.*?\$\$|\$[^$].*?\$|\\\(.*?\\\)|\\\[.*?\\\])", text, re.DOTALL
    ):
        if match.start() > last_end:
            result.append(_convert_paren_math(text[last_end : match.start()]))
        result.append(match.group(0))
        last_end = match.end()
    if last_end < len(text):
        result.append(_convert_paren_math(text[last_end:]))
    return "".join(result)


def wrap_math_segments(text: str) -> str:
    """Bọc các công thức LaTeX trần tả vào delimiter ``$...$``.

    Mục đích: Web UI (KaTeX) và các trình hiển thị khác có thể render đúng
    công thức ngay cả khi model LLM sinh LaTeX trong ngoặc đơn
    ``(\frac{x+1}{3})`` hoặc viết trần tả ``\frac{x+1}{3}`` mà không bọc
    delimiter.

    Nguyên tắc an toàn:
    - Văn bản thuần túy (tiếng Việt, ngoặc đơn "(3) và (2)") giữ nguyên.
    - Không đụng các đoạn đã có delimiter $...$ / $$...$$ / \(...\) / \[...\].
    - Không làm thay đổi cấu trúc dữ liệu đầu ra của backend; chỉ reforma
      văn bản hiển thị.
    """
    if not text:
        return text
    return _wrap_bare_latex(text)
