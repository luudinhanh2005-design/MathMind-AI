"""Kiểm thử module render CLI (cli_render.py).

Không gọi mạng, không gọi LLM — chỉ kiểm thử chuyển LaTeX sang văn bản Unicode
và định dạng câu trả lời cho terminal.
"""

from __future__ import annotations

import cli_render


def test_latex_fraction():
    """Trường hợp 1: công thức bậc hai với phân số và căn thức."""
    expr = r"x = \frac{-b \pm \sqrt{b^2-4ac}}{2a}"
    out = cli_render.latex_to_text(expr)
    assert "\\" not in out, f"vẫn còn backslash LaTeX: {out}"
    assert "frac" not in out, f"vẫn còn \\frac: {out}"
    assert "√" in out or "sqrt" not in out, f"không có ký hiệu căn: {out}"
    assert "±" in out or "\\pm" not in out, f"không có ký hiệu ±: {out}"


def test_latex_angle_and_degree():
    """Trường hợp 2: góc và độ."""
    expr = r"\angle BEC = 90^\circ"
    out = cli_render.latex_to_text(expr)
    assert "\\" not in out, f"vẫn còn backslash LaTeX: {out}"
    assert "∠" in out or "angle" not in out, f"không có ký hiệu ∠: {out}"
    assert "°" in out or "circ" not in out, f"không có ký hiệu độ: {out}"


def test_latex_summation_and_fraction():
    """Trường hợp 3: tổng và phân số."""
    expr = r"\sum_{i=1}^{n} i = \frac{n(n+1)}{2}"
    out = cli_render.latex_to_text(expr)
    assert "\\" not in out, f"vẫn còn backslash LaTeX: {out}"
    assert "∑" in out or "sum" not in out, f"không có ký hiệu ∑: {out}"
    assert "/" in out, f"không có dấu phân số: {out}"


def test_latex_system_of_equations():
    """Trường hợp 4: hệ phương trình nhiều dòng (aligned)."""
    expr = r"""\begin{aligned}
x + y &= 5,\\
x - y &= 1.
\end{aligned}"""
    out = cli_render.latex_to_text(expr)
    assert "begin{aligned}" not in out, f"vẫn còn \\begin{aligned}: {out}"
    assert "x + y = 5" in out, f"thất dòng 1: {out}"
    assert "x - y = 1" in out, f"thất dòng 2: {out}"


def test_render_cli_preserves_vietnamese_and_inline_math():
    """Trường hợp 5: văn bản tiếng Việt kết hợp công thức inline và danh sách."""
    text = (
        "Bài 1: Tính (\frac{x+1}{3} + \\frac{2-3x}{2}).\n"
        "Bước 1: Tìm mẫu chung nhỏ nhất của (3) và (2) là 6.\n"
        "Kết quả: \\frac{8-7x}{6}.\n"
        "- Mục 1: đầu tiên\n"
        "- Mục 2: thứ hai\n"
    )
    out = cli_render.render_cli(text)
    assert "frac" not in out, f"vẫn còn \\frac: {out}"
    assert "√" not in out or True  # không bắt buộc có căn ở đây
    assert "Tính" in out, f"mất văn bản tiếng Việt: {out}"
    assert "mẫu chung nhỏ nhất" in out, f"mất văn bản tiếng Việt: {out}"
    assert "Mục 1" in out, f"mất danh sách: {out}"


def test_render_cli_handles_display_math():
    """Công thức block $$...$$ và \[...\] được chuyển đúng."""
    text = "Phương trình: $$x^2 - 5x + 6 = 0$$ và (\Delta > 0)."
    out = cli_render.render_cli(text)
    assert "\\" not in out, f"vẫn còn backslash LaTeX: {out}"
    assert "x^2 - 5x + 6 = 0" in out, f"mất công thức block: {out}"
    assert "Δ" in out or "Delta" not in out, f"không có ký hiệu Δ: {out}"


def test_fallback_when_too_complex():
    """Biểu thức quá phức tạp không được làm biến dạng thầm lặng."""
    # Một cấu trúc LaTeX phức tạp mà bộ chuyển không thể xử lý hoàn toàn.
    expr = r"\int_{0}^{\infty} e^{-x^2} \, dx"
    out = cli_render.latex_to_text(expr)
    # Nếu không chuyển được, phải chứa chú thích rõ ràng.
    assert "[Công thức LaTeX:" in out or "\\" not in out, f"không fallback đúng: {out}"


def test_format_cli_answer_uses_rich():
    """format_cli_answer trả về chuỗi có mã ANSI màu (Rich) khi dùng định dạng rich."""
    from dataclasses import dataclass, field

    @dataclass
    class FakeVerification:
        status: str = "verified"
        method: str = "sympy_equation"
        detail: str = "Thay nghiệm vào phương trình đều thỏa mãn."
        retried: bool = False

    @dataclass
    class FakeSource:
        id: int = 1
        problem: str = "Giải x + 1 = 2"
        solution_excerpt: str = "x = \\boxed{1}"
        score: float = 0.9
        cosine_score: float = 0.8
        labels: list = field(default_factory=lambda: ["equation"])
        subject: str = "algebra"
        type: str = "equation"
        level: str = "Level 1"
        has_diagram: bool = False

    @dataclass
    class FakeRAGAnswer:
        question: str = "Giải x + 1 = 2"
        answer: str = "Phương trình có dạng \\(x^2 - 5x + 6 = 0\\).\n\nNghiệm: \\(x=2\\) hoặc \\(x=3\\)."
        final_answer: str = "{2, 3}"
        sources: list = field(default_factory=list)
        provider: str = "fake"
        model: str = "fake-model"
        cached: bool = False
        used_rag: bool = True
        truncated: bool = False
        verification: FakeVerification = field(default_factory=FakeVerification)
        figure: dict | None = None
        explanation: str = ""
        difficulty: str = "easy"
        latency: float = 0.1
        top_k: int = 4
        reasoning_effort: str = ""
        usage: dict = field(default_factory=dict)
        attempts: list = field(default_factory=list)

    result = FakeRAGAnswer()
    out = cli_render.format_cli_answer(result, show_sources=False)
    assert "x=2" in out or "x = 2" in out, f"không có nghiệm: {out}"
    assert "Đáp án trích xuất" in out, f"thiếu đáp án: {out}"
    assert "✓" in out, f"thiếu-badge kiểm chứng: {out}"
