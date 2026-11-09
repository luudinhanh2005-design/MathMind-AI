"""Render đáp án cho CLI (terminal).

Mục tiêu: hiển thị lời giải toán (Markdown + LaTeX) rõ ràng trên terminal,
không làm ảnh hưởng đến Web UI (Web UI vẫn dùng KaTeX riêng).
"""

from __future__ import annotations

import re
from typing import Final

from rich.console import Console
from rich.markdown import Markdown

# ---------------------------------------------------------------------------
# Bảng ánh xạ ký hiệu LaTeX -> Unicode (dùng cho terminal)
# ---------------------------------------------------------------------------

_GREEK: Final[dict[str, str]] = {
    r"\alpha": "α",
    r"\beta": "β",
    r"\gamma": "γ",
    r"\delta": "δ",
    r"\epsilon": "ε",
    r"\varepsilon": "ε",
    r"\zeta": "ζ",
    r"\eta": "η",
    r"\theta": "θ",
    r"\vartheta": "ϑ",
    r"\iota": "ι",
    r"\kappa": "κ",
    r"\lambda": "λ",
    r"\mu": "μ",
    r"\nu": "ν",
    r"\xi": "ξ",
    r"\omicron": "ο",
    r"\pi": "π",
    r"\rho": "ρ",
    r"\sigma": "σ",
    r"\varsigma": "ς",
    r"\tau": "τ",
    r"\upsilon": "υ",
    r"\phi": "φ",
    r"\varphi": "φ",
    r"\chi": "χ",
    r"\psi": "ψ",
    r"\omega": "ω",
    r"\Gamma": "Γ",
    r"\Delta": "Δ",
    r"\Theta": "Θ",
    r"\Lambda": "Λ",
    r"\Xi": "Ξ",
    r"\Pi": "Π",
    r"\Sigma": "Σ",
    r"\Upsilon": "Υ",
    r"\Phi": "Φ",
    r"\Psi": "Ψ",
    r"\Omega": "Ω",
}

_OPERATORS: Final[dict[str, str]] = {
    r"\pm": "±",
    r"\mp": "∓",
    r"\times": "×",
    r"\div": "÷",
    r"\cdot": "·",
    r"\leq": "≤",
    r"\geq": "≥",
    r"\leqslant": "≤",
    r"\geqslant": "≥",
    r"\neq": "≠",
    r"\ne": "≠",
    r"\approx": "≈",
    r"\simeq": "≈",
    r"\cong": "≅",
    r"\equiv": "≡",
    r"\infty": "∞",
    r"\propto": "∝",
    r"\angle": "∠",
    r"\measuredangle": "∠",
    r"\perp": "⊥",
    r"\parallel": "∥",
    r"\triangle": "△",
    r"\square": "□",
    r"\circ": "°",
    r"\circ ": "°",
    r"\degree": "°",
}

_FUNCTIONS: Final[dict[str, str]] = {
    r"\sin": "sin",
    r"\cos": "cos",
    r"\tan": "tan",
    r"\log": "log",
    r"\ln": "ln",
    r"\log_{10}": "log10",
    r"\exp": "exp",
    r"\lim": "lim",
    r"\sum": "∑",
    r"\prod": "∏",
    r"\int": "∫",
    r"\oint": "∮",
    r"\partial": "∂",
    r"\nabla": "∇",
    r"\forall": "∀",
    r"\exists": "∃",
    r"\in": "∈",
    r"\notin": "∉",
    r"\subset": "⊂",
    r"\subseteq": "⊆",
    r"\supset": "⊃",
    r"\supseteq": "⊇",
    r"\cup": "∪",
    r"\cap": "∩",
    r"\emptyset": "∅",
    r"\varnothing": "∅",
    r"\mathbb{R}": "ℝ",
    r"\mathbb{N}": "ℕ",
    r"\mathbb{Z}": "ℤ",
    r"\mathbb{Q}": "ℚ",
}

_DUMMY: Final[dict[str, str]] = {
    r"\left": "",
    r"\right": "",
    r"\bigl": "",
    r"\bigr": "",
    r"\Bigl": "",
    r"\Bigr": "",
    r"\biggl": "",
    r"\biggr": "",
    r"\langle": "⟨",
    r"\rangle": "⟩",
    r"\lfloor": "⌊",
    r"\rfloor": "⌋",
    r"\lceil": "⌈",
    r"\rceil": "⌉",
    r"\!": "",  # negative thin space
    r"\,": " ",  # thin space
    r"\:": " ",  # medium space
    r"\;": " ",  # thick space
    r"\quad": "   ",  # em quad
    r"\qquad": "      ",  # two em quads
}

_BRACKETS: Final[dict[str, str]] = {
    "(": "(",
    ")": ")",
    "[": "[",
    "]": "]",
    "{": "{",
    "}": "}",
    r"\lbrace": "{",
    r"\rbrace": "}",
    r"\lfloor": "⌊",
    r"\rfloor": "⌋",
    r"\lceil": "⌈",
    r"\rceil": "⌉",
}


def _compile_mappings() -> dict[str, str]:
    """Gộp tất cả bảng ánh xạ, giữ thứ tự từ dài đến ngắn để khớp đúng."""
    merged: dict[str, str] = {}
    merged.update(_GREEK)
    merged.update(_OPERATORS)
    merged.update(_FUNCTIONS)
    merged.update(_DUMMY)
    merged.update(_BRACKETS)
    # Sắp xếp theo độ dài giảm để khớp '\\geqslant' trước '\\geq' v.v.
    return dict(sorted(merged.items(), key=lambda item: -len(item[0])))


_MAPPINGS: Final[dict[str, str]] = _compile_mappings()


def _escape_latex(text: str) -> str:
    """Thoát các ký tự đặc biệt LaTeX còn sót."""
    replacements = {
        "&": "\\&",
        "%": "\\%",
        "$": "\\$",
        "#": "\\#",
        "_": "\\_",
    }
    for old, new in replacements.items():
        text = text.replace(old, new)
    return text


def _convert_latex_tokens(expr: str) -> str:
    """Thay thế các ký hiệu LaTeXknown bằng Unicode."""
    # Chuẩn hóa khoảng trắng trong expr để dễ khớp.
    result = expr
    for latex, uni in _MAPPINGS.items():
        result = result.replace(latex, uni)
    return result


def _convert_fractions(expr: str) -> str:
    """Chuyển \\frac{a}{b} sang a/b (hoặc a trên b nếu phức tạp)."""
    pattern = re.compile(r"\\frac\s*\{([^{}]*(?:\{[^{}]*\}[^{}]*)*)\}\s*\{([^{}]*(?:\{[^{}]*\}[^{}]*)*)\}")

    def repl(match: re.Match[str]) -> str:
        numerator = match.group(1).strip()
        denominator = match.group(2).strip()
        if not numerator or not denominator:
            return match.group(0)
        # Nếu numerator/denominator quá dài, dùng dạng a/b đơn giản.
        return f"({_convert_latex_tokens(numerator)})/({_convert_latex_tokens(denominator)})"

    return pattern.sub(repl, expr)


def _convert_sqrt(expr: str) -> str:
    """Chuyển \\sqrt{a} sang √(a), \\sqrt[n]{a} sang n√(a)."""
    pattern = re.compile(r"\\sqrt(?:\[([^\]]*)\])?\s*\{([^{}]*(?:\{[^{}]*\}[^{}]*)*)\}")

    def repl(match: re.Match[str]) -> str:
        index = match.group(1)
        radicand = match.group(2).strip()
        if not radicand:
            return match.group(0)
        inner = _convert_latex_tokens(radicand)
        if index:
            return f"{index}√({inner})"
        return f"√({inner})"

    return pattern.sub(repl, expr)


def _convert_powers_and_subscripts(expr: str) -> str:
    """Chuyển x^{n} sang x^n, x_{n} sang x_n, \\circ thành °."""
    # Xử lý ^\\circ -> ° trước (vì \\circ bắt đầu bằng \\, không phải [A-Za-z0-9)\]).
    result = re.sub(r"\^\s*\\circ\s*", "°", expr)
    # Xử lý x^{n} sang x^n, x_{n} sang x_n. Cho phép ký tự trước ^/_ là } (ví dụ
    # \\sum_{i=1}^{n}: sau khi xử lý _{i=1}, ký tự } đứng trước ^{n}).
    result = re.sub(r"([^\s\\])\s*\^\s*\{([^{}]+)\}", r"\1^\2", result)
    result = re.sub(r"([^\s\\])\s*_\s*\{([^{}]+)\}", r"\1_\2", result)
    # Dạng đơn ký tự: x^2 -> x^2 (giữ nguyên, đã dễ đọc), x_1 -> x_1
    result = re.sub(r"([^\s\\])\s*\^\s*([A-Za-z0-9])", r"\1^\2", result)
    result = re.sub(r"([^\s\\])\s*_\s*([A-Za-z0-9])", r"\1_\2", result)
    return result


def _convert_aligned(expr: str) -> str:
    """Chuyển \\begin{aligned}...\end{aligned} thành các dòng texte."""
    pattern = re.compile(
        r"\\begin\{aligned\}\s*(.*?)\\end\{aligned\}", re.DOTALL
    )

    def repl(match: re.Match[str]) -> str:
        body = match.group(1)
        lines: list[str] = []
        for raw_line in body.split("\\\\"):
            raw_line = raw_line.strip()
            if not raw_line:
                continue
            # Tách bằng & để căn cột (lấy phần sau & nếu có).
            if "&" in raw_line:
                parts = [p.strip() for p in raw_line.split("&")]
                # Trong aligned LaTeX, & là điểm căn. Dấu = (nếu có) đã nằm
                # trong một trong hai phần, nên chỉ cần nối lại bằng khoảng
                # trắng. Ví dụ: "x + y &= 5" -> ["x + y", "= 5"] -> "x + y = 5".
                line = " ".join(p for p in parts if p)
            else:
                line = raw_line
            lines.append(_convert_latex_tokens(line))
        return "\n".join(lines)

    return pattern.sub(repl, expr)


def _convert_cases(expr: str) -> str:
    """Chuyển \\begin{cases}...\end{cases} thành từng trường hợp."""
    pattern = re.compile(r"\\begin\{cases\}\s*(.*?)\\end\{cases\}", re.DOTALL)

    def repl(match: re.Match[str]) -> str:
        body = match.group(1)
        lines: list[str] = []
        for raw_line in body.split("\\\\"):
            raw_line = raw_line.strip()
            if not raw_line:
                continue
            if "&" in raw_line:
                condition = raw_line.split("&", 1)[1].strip()
                expression = raw_line.split("&", 1)[0].strip()
                lines.append(
                    f"{_convert_latex_tokens(expression)}, nếu {_convert_latex_tokens(condition)}"
                )
            else:
                lines.append(_convert_latex_tokens(raw_line))
        return "\n".join(lines)

    return pattern.sub(repl, expr)


def _convert_matrix_like(expr: str) -> str:
    """Chuyển pmatrix, bmatrix, vmatrix thành dạng ma trận đơn giản."""
    envs = ("pmatrix", "bmatrix", "vmatrix", "matrix")
    for env in envs:
        pattern = re.compile(
            r"\\begin\{" + env + r"\}\s*(.*?)\\end\{" + env + r"\}", re.DOTALL
        )

        def repl(match: re.Match[str]) -> str:
            body = match.group(1)
            rows: list[str] = []
            for raw_row in body.split("\\\\"):
                raw_row = raw_row.strip()
                if not raw_row:
                    continue
                cells = [c.strip() for c in raw_row.split("&")]
                rows.append(" | ".join(_convert_latex_tokens(c) for c in cells))
            if not rows:
                return ""
            return "[ " + " || ".join(rows) + " ]"

        expr = pattern.sub(repl, expr)
    return expr


def _strip_latex_command_wrappers(expr: str) -> str:
    """Xoá các lệnh LaTeX không mang ý nghĩa hiển thị (\\text, \\mathrm…)."""
    # \\text{...} -> nội dung
    expr = re.sub(r"\\text\s*\{(.*?)\}", r"\1", expr, flags=re.DOTALL)
    expr = re.sub(r"\\mathrm\s*\{(.*?)\}", r"\1", expr, flags=re.DOTALL)
    expr = re.sub(r"\\textbf\s*\{(.*?)\}", r"\1", expr, flags=re.DOTALL)
    expr = re.sub(r"\\textit\s*\{(.*?)\}", r"\1", expr, flags=re.DOTALL)
    return expr


def latex_to_text(expr: str) -> str:
    """Chuyển một biểu thức LaTeX **đã được tách khỏi delimiter** sang văn bản Unicode.

    Trả về chuỗi đã chuyển. Nếu biểu thức quá phức tạp (ví dụ ma trận lớn,
    tích hợp đa biến) mà các mẫu trên không xử lý hết, vẫn trả về nguyên văn
    kèm chú thích để người dùng biết đây là công thức LaTeX chưa chuyển được.
    """
    original = expr
    result = expr

    # 1. Xoá các lệnh chỉ định định dạng (text, v.v.) để không để lại curious brace.
    result = _strip_latex_command_wrappers(result)

    # 2. Xử lý các cấu trúc nhiều dòng trước.
    result = _convert_aligned(result)
    result = _convert_cases(result)
    result = _convert_matrix_like(result)

    # 3. Xử lý phân số, căn thức, lũy thừa/chỉ số dưới.
    result = _convert_fractions(result)
    result = _convert_sqrt(result)
    result = _convert_powers_and_subscripts(result)

    # 4. Thay thế ký hiệu LaTeX -> Unicode.
    result = _convert_latex_tokens(result)

    # 5. Xoá các ký tự LaTeX còn sót (\, \, {}, ^, _) nếu không phải phần của
    #    văn bản thường đã được chuyển ở trên.
    result = re.sub(r"\\[a-zA-Z]+\*?", "", result)
    result = result.replace("{", "").replace("}", "")
    result = result.replace("^", "^").replace("_", "_")
    result = result.replace("^°", "°")
    result = result.replace(" , ", ", ")
    result = re.sub(r"\s+", " ", result).strip()

    # Nếu sau khi chuyển vẫn còn nhiều ký hiệu LaTeX thô, coi là quá phức tạp
    # cho terminal -> fallback nguyên văn.
    if re.search(r"\\[a-zA-Z]|\\frac|\\sqrt|\\begin|\\end", result):
        return f"[Công thức LaTeX: {original}]"

    return result


# ---------------------------------------------------------------------------
# Tách delimiter và render toàn bộ văn bản
# ---------------------------------------------------------------------------

_DELIMITER_PATTERN = re.compile(
    r"(\$\$.*?\$\$|\$[^$].*?\$|\\\(.*?\\\)|\\\[.*?\\\])", re.DOTALL
)

# Các ký hiệu cho thấy bên trong ngoặc là công thức LaTeX.
_LATEXY_IN_PAREN = re.compile(r"\\|[\{\}^_]")

# Lệnh LaTeX trần tả (không có delimiter $...$): \command{arg1}{arg2}...
# Quét theo ký tự để xử lý đúng nhiều cặp ngoặc nhọn lồng nhau.
_BARE_LATEX_CMD = re.compile(r"\\[a-zA-Z]+\*?")


def _convert_bare_latex(text: str) -> str:
    """Chuyển các lệnh LaTeX trần tả (không có delimiter $...$) trong văn bản.

    Ví dụ: \\frac{8-7x}{6} -> (8-7x)/(6), \\angle BEC -> ∠ BEC.
    Chỉ ảnh hưởng đến đoạn chứa backslash (tiếng Việt không dùng backslash).
    """
    result: list[str] = []
    i = 0
    n = len(text)
    while i < n:
        if text[i] == "\\":
            # Đọc tên lệnh (backslash + chữ cái)
            j = i + 1
            while j < n and text[j].isalpha():
                j += 1
            cmd = text[i:j]
            i = j
            # Đọc tất cả các nhóm {arg} liền sau lệnh
            args: list[str] = []
            while i < n and text[i] == "{":
                depth = 1
                j = i + 1
                while j < n and depth > 0:
                    if text[j] == "{":
                        depth += 1
                    elif text[j] == "}":
                        depth -= 1
                    j += 1
                if depth == 0:
                    args.append(text[i + 1 : j - 1])  # nội dung không kèm ngoặc
                    i = j
                else:
                    break
            if args:
                # cmd đã chứa kí tự backslash đầu tiên (từ text[i:j])
                rebuilt = cmd + "".join("{" + a + "}" for a in args)
                result.append(latex_to_text(rebuilt))
            else:
                # Lệnh không có đối số (ví dụ \\circ, \\pm) -> chuyển trực tiếp
                converted = _convert_latex_tokens(cmd)
                result.append(converted if converted != cmd else cmd)
        else:
            result.append(text[i])
            i += 1
    return "".join(result)


def _find_balanced(text: str, start: int, open_ch: str, close_ch: str) -> int:
    """Tìm vị trí đóng ngoặc cân bằng bắt đầu từ ``start`` (vị trí mở ngoặc)."""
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


def _convert_paren_math(text: str) -> str:
    """Chuyển ``( ... )`` hoặc ``[ ... ]`` chứa LaTeX thành Unicode.

    Chỉ xử lý khi nội dung trong ngoặc chứa ký hiệu LaTeX (\\, {, }, ^, _).
    Ngoặc đơn thuần của văn tiếng Việt (ví dụ "(3) và (2)") giữ nguyên.
    """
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
                if _LATEXY_IN_PAREN.search(inner):
                    out.append(latex_to_text(inner))
                    i = end + 1
                    continue
        out.append(ch)
        i += 1
    return "".join(out)


def render_cli(text: str) -> str:
    """Render toàn bộ văn bản có chứa Markdown + LaTeX cho terminal.

    Quy tắc:
    - Nội dung trong $...$, $$...$$, \(...\), \[...\] -> chuyển LaTeX sang Unicode.
    - Ngoặc (...) / [...] chứa ký hiệu LaTeX -> chuyển nội dung sang Unicode,
      ngoặc đơn thuần của văn tiếng Việt giữ nguyên.
    - Ngoại ra: giữ nguyên văn bản (tiếng Việt, Markdown cơ bản).
    """
    if not text:
        return ""

    parts: list[str] = []
    last_end = 0
    for match in _DELIMITER_PATTERN.finditer(text):
        # Phần văn bản trước delimiter.
        if match.start() > last_end:
            parts.append(
                latex_to_text(_convert_paren_math(text[last_end : match.start()]))
            )

        delimiter_block = match.group(0)
        inner = delimiter_block

        # Xoá các wrapper delimiter để chỉ lấy bản thân biểu thức.
        if inner.startswith("$$") and inner.endswith("$$"):
            inner = inner[2:-2].strip()
        elif inner.startswith("$") and inner.endswith("$"):
            inner = inner[1:-1].strip()
        elif inner.startswith("\\(") and inner.endswith("\\)"):
            inner = inner[2:-2].strip()
        elif inner.startswith("\\[") and inner.endswith("\\]"):
            inner = inner[2:-2].strip()

        parts.append(latex_to_text(inner))
        last_end = match.end()

    if last_end < len(text):
        parts.append(latex_to_text(_convert_paren_math(text[last_end:])))

    return "".join(parts)


# ---------------------------------------------------------------------------
# Đáp án cuối cùng cho CLI
# ---------------------------------------------------------------------------

_CONSOLE: Final[Console] = Console(width=100, force_terminal=True)


def format_cli_answer(result, show_sources: bool = False) -> str:
    """Định dạng toàn bộ RAGAnswer cho CLI dùng Rich + LaTeX-to-Unicode.

    Trả về một chuỗi chứa mã ANSI màu (Rich) để in trực tiếp qua print().
    """
    from rag_pipeline import Source  # import huỷ tránh vòngImports

    console = _CONSOLE
    with console.capture() as capture:
        # Tiêu đề.
        console.print("=" * 64, style="bold")
        console.print(
            f"Provider: {result.provider} | Model: {result.model}"
            f" | Cache: {'có' if result.cached else 'không'}"
            f" | RAG: {'có' if result.used_rag else 'không'}",
            style="dim",
        )
        console.print("=" * 64, style="bold")

        # Lời giải chính: render Markdown + LaTeX.
        answer_text = (result.answer or "").strip()
        if answer_text:
            rendered = render_cli(answer_text)
            console.print(Markdown(rendered), style="")

        if result.provider == "retrieval":
            console.print(
                "\n[i] Chế độ chỉ tra cứu: không gọi LLM, đây là bài tương tự.",
                style="dim",
            )
        if result.truncated:
            console.print(
                "\n[!] Lời giải có thể bị cắt vì giới hạn token; hãy kiểm tra lại.",
                style="yellow",
            )

        # Đáp án trích xuất.
        if result.final_answer:
            console.print(
                f"\nĐáp án trích xuất: {render_cli(result.final_answer)}",
                style="bold cyan",
            )

        # Kiểm chứng SymPy.
        if result.verification:
            v = result.verification
            if v.status == "verified":
                console.print(
                    f"\n[✓] Đã kiểm chứng bằng SymPy: {v.detail}",
                    style="green",
                )
            elif v.status == "failed":
                console.print(
                    f"\n[✗] Kiểm chứng thất bại: {v.detail}",
                    style="red",
                )
            else:
                console.print(
                    f"\n[?] Chưa kiểm chứng được: {v.detail}",
                    style="yellow",
                )

        # Hình vẽ.
        if result.figure:
            figure = result.figure
            assessment = figure.get("assessment") or {}
            console.print(f"\n[Hình] {figure.get('path')}")
            if assessment.get("confidence"):
                console.print(
                    f"       Độ tin cậy hình: {assessment['confidence']}"
                    f" (sai số {assessment.get('max_residual')})",
                    style="dim",
                )
            if assessment.get("issues"):
                console.print("       Lưu ý: " + "; ".join(assessment["issues"]))

        # Giải thích chi tiết.
        if result.explanation:
            console.print("\n" + "-" * 64, style="dim")
            console.print("GIẢI THÍCH CHI TIẾT", style="bold")
            console.print("-" * 64, style="dim")
            explanation_text = render_cli(result.explanation.strip())
            console.print(Markdown(explanation_text))

        # Nguồn tham khảo.
        if show_sources:
            console.print("\nNguồn tham khảo:", style="bold")
            if not result.sources:
                console.print("  (không có)", style="dim")
            else:
                for index, source in enumerate(result.sources, start=1):
                    labels = ", ".join(source.labels) or "không nhãn"
                    problem = source.problem.replace("\n", " ")[:150]
                    meta = "/".join(
                        item
                        for item in (source.subject, source.type, source.level)
                        if item
                    )
                    meta_part = f" | {meta}" if meta else ""
                    console.print(
                        f"  [{index}] score={source.cosine_score:.3f} | {labels}{meta_part}"
                    )
                    console.print(f"      {problem}", style="dim")

    return capture.get()
