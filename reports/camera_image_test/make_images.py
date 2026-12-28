"""Tạo ảnh mẫu cho bài kiểm tra tính năng chụp ảnh (đề khó + bài làm).

Ảnh được vẽ trên nền giấy rồi xoay nhẹ, thêm nhiễu để giống ảnh chụp camera.
"""

from __future__ import annotations

import io
import random
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager

OUT = Path(__file__).resolve().parent
FONT_REG = "C:/Windows/Fonts/segoeui.ttf"
FONT_BOLD = "C:/Windows/Fonts/segoeuib.ttf"
FONT_HAND = "C:/Windows/Fonts/Inkfree.ttf"
for _f in (FONT_REG, FONT_BOLD, FONT_HAND):
    font_manager.fontManager.addfont(_f)


def _font(path: str, size: int):
    family = ["Ink Free", "Segoe UI"] if path == FONT_HAND else None
    if family:
        return font_manager.FontProperties(family=family, size=size)
    return font_manager.FontProperties(fname=path, size=size)


def _photoify(img: Image.Image, angle: float, seed: int) -> Image.Image:
    """Xoay nhẹ + đặt lên nền bàn + nhiễu để mô phỏng ảnh chụp điện thoại."""
    rnd = random.Random(seed)
    wr, hr = img.width + 140, img.height + 140
    bg = Image.new("RGB", (wr, hr), (214, 208, 198))
    arr = np.asarray(bg).astype(np.int16)
    grad = np.linspace(-10, 10, wr)[None, :, None]
    arr = np.clip(arr + grad, 0, 255).astype(np.uint8)
    bg = Image.fromarray(arr)
    rotated = img.convert("RGB").rotate(angle, resample=Image.BICUBIC, expand=True, fillcolor=(238, 236, 230))
    x = (wr - rotated.width) // 2 + rnd.randint(-10, 10)
    y = (hr - rotated.height) // 2 + rnd.randint(-10, 10)
    bg.paste(rotated, (x, y))
    noise = np.random.default_rng(seed).normal(0, 4.0, (hr, wr, 3))
    out = np.clip(np.asarray(bg).astype(np.float32) + noise, 0, 255).astype(np.uint8)
    return Image.fromarray(out).filter(ImageFilter.GaussianBlur(radius=0.4))


def make_problem() -> Path:
    fig = plt.figure(figsize=(8.27, 10.6), dpi=150, facecolor="#fbfaf6")
    fig.text(0.5, 0.945, "ĐỀ KIỂM TRA CHƯƠNG IV — TOÁN 10", ha="center", fontproperties=_font(FONT_BOLD, 19), color="#1f2937")
    fig.text(0.08, 0.895, "Thời gian: 45 phút (không kể thời gian phát đề)", fontproperties=_font(FONT_REG, 12), color="#374151")
    fig.lines.append(plt.Line2D([0.08, 0.92], [0.878, 0.878], transform=fig.transFigure, color="#9ca3af", linewidth=1))
    fig.text(0.08, 0.838, "Câu 1 (2,0 điểm). Giải phương trình sau:", fontproperties=_font(FONT_BOLD, 14.5), color="#111827")
    fig.text(0.5, 0.775, r"$x^{4} - 5x^{2} + 6 = 0$", ha="center", fontproperties=_font(FONT_REG, 30), color="#111827")
    fig.text(0.08, 0.705, "Hình vẽ minh họa đồ thị hàm số y = x\u2074 \u2212 5x\u00b2 + 6:", fontproperties=_font(FONT_REG, 13.5), color="#111827")

    ax = fig.add_axes([0.30, 0.26, 0.40, 0.38])
    xs = np.linspace(-2.6, 2.6, 500)
    ys = xs**4 - 5 * xs**2 + 6
    ax.plot(xs, ys, color="#1d4ed8", linewidth=2.4)
    ax.axhline(0, color="#111827", linewidth=1.2)
    ax.axvline(0, color="#111827", linewidth=1.2)
    ax.set_xlim(-2.6, 2.6)
    ax.set_ylim(-2.4, 8.2)
    ax.grid(True, color="#e5e7eb", linewidth=0.8)
    ax.set_xticks([-2, -1.7, -1, 0, 1, 1.7, 2])
    ax.set_xticklabels(["-2", "-1,7", "-1", "0", "1", "1,7", "2"], fontsize=9)
    ax.set_yticks([-2, 0, 2, 4, 6, 8])
    ax.set_yticklabels(["-2", "0", "2", "4", "6", "8"], fontsize=9)
    ax.set_title("Đồ thị (C): y = x\u2074 \u2212 5x\u00b2 + 6", fontproperties=_font(FONT_REG, 12), color="#111827")
    for xr in (-1.732, -1.414, 1.414, 1.732):
        yr = xr**4 - 5 * xr**2 + 6
        ax.plot([xr], [yr], "o", color="#dc2626", markersize=6)
    ax.annotate("-1,7", (-1.72, 0.35), fontsize=9, color="#dc2626", ha="right")
    ax.annotate("1,7", (1.72, 0.35), fontsize=9, color="#dc2626", ha="left")
    fig.text(0.92, 0.05, "--- Hết ---", ha="right", fontproperties=_font(FONT_REG, 11), color="#4b5563")

    buf = io.BytesIO()
    fig.savefig(buf, format="PNG", facecolor=fig.get_facecolor())
    plt.close(fig)
    buf.seek(0)
    img = Image.open(buf).convert("RGB")
    out = _photoify(img, angle=-2.0, seed=8)
    path = OUT / "de-bai-kho.jpg"
    out.save(path, quality=88)
    return path


def make_student_work() -> Path:
    lines = [
        ("Bài làm", 46, 0.05),
        ("Giải phương trình: \u221a(2x + 3) = x", 40, 0.05),
        ("Bình phương hai vế:", 40, 0.05),
        ("2x + 3 = x\u00b2", 42, 0.12),
        ("x\u00b2 \u2212 2x \u2212 3 = 0", 42, 0.12),
        ("(x \u2212 3)(x + 1) = 0", 42, 0.12),
        ("x = 3 hoặc x = \u22121", 42, 0.12),
        ("Vậy phương trình có nghiệm x = 3, x = \u22121.", 40, 0.05),
    ]
    plt.rcParams["font.family"] = ["Ink Free", "Segoe UI"]
    fig = plt.figure(figsize=(8.27, 9.0), dpi=150, facecolor="#fdfcf7")
    y = 0.88
    for text, size, indent in lines:
        fig.text(0.08 + indent, y, text, fontproperties=_font(FONT_HAND, size), color="#111827")
        y -= 0.105
    buf = io.BytesIO()
    fig.savefig(buf, format="PNG", facecolor=fig.get_facecolor())
    plt.close(fig)
    buf.seek(0)
    img = Image.open(buf).convert("RGB")
    out = _photoify(img, angle=1.7, seed=12)
    path = OUT / "bai-lam.jpg"
    out.save(path, quality=88)
    return path


if __name__ == "__main__":
    print(make_problem())
    print(make_student_work())
