"""Unit tests cho pipeline đọc ảnh đề toán (vision.py)."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

from PIL import Image, ImageDraw, ImageFont

import vision


def _find_vi_font(size: int = 20):
    for candidate in (
        r"C:\Windows\Fonts\arial.ttf",
        r"C:\Windows\Fonts\segoeui.ttf",
        r"C:\Windows\Fonts\times.ttf",
    ):
        if Path(candidate).exists():
            return ImageFont.truetype(candidate, size)
    return ImageFont.load_default()


def test_tidy_math_env_fixes_pix2text_cases():
    raw = r"\begin{cases} {2 x+y=5} \ {3 x-2 y=4} \ \end{cases}"
    cleaned = vision._tidy_math_env(raw)
    assert cleaned == r"\begin{cases} 2x+y=5 \\ 3x-2y=4 \end{cases}"


def test_clean_ocr_text_preserves_inline_dollar_and_cases():
    raw = (
        "Giải hệ phương trình bằng quy tắc Cramer\n"
        r"\begin{cases} {2 x+y=5} \ {3 x-2 y=4} \ \end{cases} và $\frac{1}{2}$"
    )
    cleaned = vision._clean_ocr_text(raw)
    assert "Giải hệ phương trình bằng quy tắc Cramer" in cleaned
    assert r"\begin{cases} 2x+y=5 \\ 3x-2y=4 \end{cases}" in cleaned
    assert r"$\frac{1}{2}$" in cleaned


def test_text_quality_rejects_gibberish_without_diacritics():
    garbled = (
        "GauaAGitpanintrin nintn an tn en t Comet hnic ontn ht hi Gouss\n"
        r"\begin{cases} {2 x+y=5} \ {3 x-2 y=4} \ \end{cases}"
    )
    good = (
        "Giải hệ phương trình bằng quy tắc Cramer\n"
        r"\begin{cases} 2x + y = 5 \\ 3x - 2y = 4 \end{cases}"
    )
    assert vision._text_quality(garbled, None) < vision._MIN_QUALITY
    assert vision._text_quality(good, 0.85) >= vision._MIN_QUALITY


def test_recover_cases_lines_folds_brace_system():
    lines = [
        "Giải hệ phương trình",
        "{2x + y = 5",
        "3x - 2y = 4",
    ]
    folded = vision._recover_cases_lines(lines)
    assert folded == [
        "Giải hệ phương trình",
        r"\begin{cases} 2x + y = 5 \\ 3x - 2y = 4 \end{cases}",
    ]


def test_postprocess_vlm_text_preserves_vietnamese_and_latex():
    raw = (
        "```latex\n"
        "Giải hệ phương trình bằng quy tắc Cramer\n\n"
        "\\begin{cases}\n"
        "2x + y = 5 \\\\\n"
        "3x - 2y = 4\n"
        "\\end{cases}\n"
        "và phân số $\\frac{1}{2}$\n"
        "```"
    )
    out = vision._postprocess_vlm_text(raw)
    assert "Giải hệ phương trình bằng quy tắc Cramer" in out
    assert r"\begin{cases} 2x + y = 5 \\ 3x - 2y = 4 \end{cases}" in out
    assert r"$\frac{1}{2}$" in out

    wrapped = r"Giải hệ: $\begin{cases} 2x + y = 5 \\ 3x - 2y = 4 \end{cases}$"
    assert vision._postprocess_vlm_text(wrapped) == (
        r"Giải hệ: \begin{cases} 2x + y = 5 \\ 3x - 2y = 4 \end{cases}"
    )


def test_extract_problem_respects_vlm_first_and_falls_back(tmp_path, monkeypatch):
    img_path = tmp_path / "sample.png"
    Image.new("RGB", (200, 100), (255, 255, 255)).save(img_path)

    calls: list[list[str]] = []

    def fake_generate(messages, providers=None, **kwargs):
        calls.append(list(providers or []))
        return SimpleNamespace(
            text="Giải phương trình $x^{2} - 5x + 6 = 0$",
            provider="gemini",
            model="gemini-3.5-flash",
            cached=False,
        )

    monkeypatch.setattr(vision.router, "generate", fake_generate)
    res = vision.extract_problem_from_image(
        img_path, providers=["gemini", "easyocr"], use_cache=False
    )
    assert calls == [["gemini"]]
    assert res["provider"] == "gemini"
    assert "Giải phương trình" in res["text"]

    # Khi VLM lỗi -> tự fallback sang local provider kế tiếp
    def failing_generate(messages, providers=None, **kwargs):
        raise RuntimeError("network down")

    monkeypatch.setattr(vision.router, "generate", failing_generate)
    monkeypatch.setitem(
        vision._LOCAL_PROVIDERS,
        "easyocr",
        lambda p: {
            "text": "Giải phương trình $x^2 - 4 = 0$",
            "provider": "easyocr",
            "model": "easyocr-vi-en",
            "cached": False,
            "quality": 0.9,
            "warning": "",
            "image": str(p),
        },
    )
    res_fallback = vision.extract_problem_from_image(
        img_path, providers=["gemini", "easyocr"], use_cache=False
    )
    assert res_fallback["provider"] == "easyocr"
    assert "Giải phương trình" in res_fallback["text"]


def test_easyocr_reads_dark_and_light_printed_vietnamese(tmp_path):
    font = _find_vi_font(22)
    for name, bg, fg in (
        ("dark.png", (0, 0, 0), (255, 255, 255)),
        ("light.png", (255, 255, 255), (0, 0, 0)),
    ):
        img = Image.new("RGB", (500, 160), bg)
        draw = ImageDraw.Draw(img)
        draw.text((18, 16), "Giải hệ phương trình bằng quy tắc Cramer", fill=fg, font=font)
        draw.text((28, 62), "{2x + y = 5", fill=fg, font=font)
        draw.text((28, 98), "3x - 2y = 4", fill=fg, font=font)
        p = tmp_path / name
        img.save(p)

        res = vision._extract_with_easyocr(p)
        text = res["text"]
        assert "Giải" in text and "phương trình" in text
        assert "2x" in text and "5" in text
        assert "3x" in text and "4" in text
        assert res["quality"] >= vision._MIN_QUALITY
