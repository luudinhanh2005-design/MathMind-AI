"""Kiểm tra tốc độ + độ chính xác của MathMind-AI trên 1 bài toán.

Chạy pipeline thật qua CLI (ask.py --no-cache --json), đo thời gian tổng bằng
đồng hồ, lưu kết quả JSON và xuất ảnh báo cáo PNG từ dữ liệu thật.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = Path(__file__).resolve().parent
PYTHON = ROOT / ".venv" / "Scripts" / "python.exe"

QUESTION = "Giải phương trình x^2 - 5x + 6 = 0"
EXPECTED = {"2", "3"}


def check_answer(final_answer: str) -> tuple[bool, list[str]]:
    numbers = re.findall(r"-?\d+(?:/\d+)?", final_answer or "")
    found = set(numbers)
    return EXPECTED.issubset(found), sorted(found)


def render_png(data: dict, wall_s: float, correct: bool, found: list[str]) -> Path:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib import font_manager

    for font_path in ("C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf"):
        if Path(font_path).exists():
            font_manager.fontManager.addfont(font_path)
            plt.rcParams["font.family"] = font_manager.FontProperties(
                fname=font_path
            ).get_name()
            break
    plt.rcParams["axes.unicode_minus"] = False

    timings = data.get("timings") or {}
    verification = data.get("verification") or {}
    status = verification.get("status", "n/a")
    status_vi = {"verified": "Đã kiểm chứng (SymPy)", "unverified": "Chưa kiểm chứng được", "failed": "Thất bại"}.get(status, status)

    fig = plt.figure(figsize=(12.8, 8.6), dpi=150, facecolor="#f4f6fb")
    fig.suptitle("MathMind-AI · Kiểm tra tốc độ & độ chính xác (1 bài)", fontsize=19, fontweight="bold", color="#16213e", y=0.965)
    fig.text(0.5, 0.925, "Chạy thật qua CLI ask.py  ·  --no-cache  ·  không dùng cache", ha="center", fontsize=10.5, color="#5b6478")

    def card(x, y, w, h, face="#ffffff", edge="#dde3ee"):
        fig.patches.append(plt.Rectangle((x, y), w, h, transform=fig.transFigure, facecolor=face, edgecolor=edge, linewidth=1.2, zorder=0))

    # Card 1: đề bài + kết quả
    card(0.04, 0.56, 0.57, 0.33)
    fig.text(0.065, 0.845, "ĐỀ BÀI", fontsize=11, fontweight="bold", color="#2f6fed")
    fig.text(0.065, 0.795, QUESTION, fontsize=15, color="#16213e")
    fig.text(0.065, 0.705, "ĐÁP ÁN HỆ THỐNG TRẢ VỀ", fontsize=11, fontweight="bold", color="#2f6fed")
    fig.text(0.065, 0.655, f"x = {data.get('final_answer', '')}", fontsize=20, fontweight="bold", color="#16213e")
    verdict_color = "#15803d" if correct else "#b91c1c"
    verdict = "ĐÚNG" if correct else "SAI"
    fig.text(0.065, 0.595, f"Đối chiếu lời giải chuẩn: {verdict}  (nghiệm đúng x = 2 và x = 3; hệ thống trả: {', '.join(found) or '—'})", fontsize=11, color=verdict_color, fontweight="bold")

    # Card 2: kiểm chứng + cấu hình
    card(0.63, 0.56, 0.33, 0.33)
    fig.text(0.655, 0.845, "KIỂM CHỨNG & CẤU HÌNH", fontsize=11, fontweight="bold", color="#2f6fed")
    lines = [
        f"Kiểm chứng: {status_vi}",
        f"Phương pháp: {verification.get('method', 'n/a')}",
        f"Provider: {data.get('provider', 'n/a')}",
        f"Model: {data.get('model', 'n/a')}",
        f"RAG: {'có' if data.get('used_rag') else 'không'} ({timings.get('context_docs_used', 0)} bài tham khảo)",
        f"Cache: {'có' if data.get('cached') else 'không'}",
        f"Bị cắt token: {'có' if data.get('truncated') else 'không'}",
    ]
    for i, line in enumerate(lines):
        fig.text(0.655, 0.795 - i * 0.036, line, fontsize=10.5, color="#25324a")

    # Card 3: bảng thời gian + biểu đồ
    card(0.04, 0.07, 0.92, 0.45)
    fig.text(0.065, 0.485, "THỜI GIAN XỬ LÝ (ms)", fontsize=11, fontweight="bold", color="#2f6fed")

    rows = [
        ("Tổng (đồng hồ ngoài, gồm khởi động Python)", round(wall_s * 1000, 1)),
        ("Tổng trong pipeline (total_ms)", timings.get("total_ms", 0)),
        ("Truy xuất RAG (retrieve_ms)", timings.get("retrieve_ms", 0)),
        ("Gọi LLM (llm_ms)", timings.get("llm_ms", 0)),
        ("Bộ giải tất định / solver_first_ms", timings.get("solver_first_ms", 0)),
        ("Phân loại độ khó (classify_ms)", timings.get("classify_ms", 0)),
        ("Kiểm chứng SymPy (verify_ms)", timings.get("verify_ms", 0)),
        ("Lint đáp án (linter_ms)", timings.get("linter_ms", 0)),
    ]
    y = 0.435
    for label, value in rows:
        fig.text(0.065, y, label, fontsize=10.5, color="#25324a")
        fig.text(0.40, y, f"{float(value):,.1f} ms".replace(",", "."), fontsize=10.5, fontweight="bold", color="#16213e", ha="right")
        y -= 0.045

    # Biểu đồ thanh các bước (bỏ tổng)
    ax = fig.add_axes([0.545, 0.105, 0.39, 0.345], zorder=10)
    ax.patch.set_facecolor("none")
    steps = [
        ("Truy xuất RAG", timings.get("retrieve_ms", 0)),
        ("Gọi LLM", timings.get("llm_ms", 0)),
        ("Solver tất định", timings.get("solver_first_ms", 0)),
        ("Phân loại", timings.get("classify_ms", 0)),
        ("Kiểm chứng SymPy", timings.get("verify_ms", 0)),
        ("Lint đáp án", timings.get("linter_ms", 0)),
    ]
    labels = [s[0] for s in steps][::-1]
    values = [float(s[1]) for s in steps][::-1]
    colors = ["#93b4f5", "#93b4f5", "#93b4f5", "#93b4f5", "#f0a35e", "#2f6fed"]
    bars = ax.barh(labels, values, color=colors, height=0.6)
    ax.set_xlim(0, max(values) * 1.28 if values else 1)
    ax.set_title("Phân rã thời gian từng bước", fontsize=11, color="#25324a", loc="left")
    ax.tick_params(axis="both", labelsize=9.5, colors="#25324a")
    ax.grid(axis="x", color="#e3e8f2", linewidth=0.8)
    ax.set_axisbelow(True)
    for spine in ("top", "right", "left"):
        ax.spines[spine].set_visible(False)
    ax.spines["bottom"].set_color("#d5dcea")
    for bar, value in zip(bars, values):
        ax.text(bar.get_width() + max(values) * 0.015, bar.get_y() + bar.get_height() / 2, f"{value:,.0f} ms".replace(",", "."), va="center", fontsize=9.5, color="#16213e", fontweight="bold")

    fig.text(0.04, 0.025, f"Thời gian chạy đo được: {wall_s:.2f} s  ·  Thời gian trong pipeline: {float(timings.get('total_ms', 0))/1000:.2f} s  ·  Nguồn: reports/one_problem_test/result.json", fontsize=9, color="#5b6478")

    out = OUT_DIR / "result.png"
    fig.savefig(out, facecolor=fig.get_facecolor())
    plt.close(fig)
    return out


def main() -> None:
    if "--png-only" in sys.argv:
        data = json.loads((OUT_DIR / "result.json").read_text(encoding="utf-8"))
        test = data.get("_test") or {}
        correct = bool(test.get("correct"))
        found = list(test.get("found") or [])
        wall_s = float(test.get("wall_s") or 0.0)
        png = render_png(data, wall_s, correct, found)
        print(f"Đã xuất lại ảnh: {png}")
        return
    env = dict(os.environ, PYTHONUTF8="1", PYTHONIOENCODING="utf-8")
    started = time.perf_counter()
    proc = subprocess.run(
        [str(PYTHON), str(ROOT / "ask.py"), QUESTION, "--no-cache", "--no-draw", "--json"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
        timeout=600,
    )
    wall_s = time.perf_counter() - started
    if proc.returncode != 0:
        print("ask.py lỗi:", proc.returncode)
        print(proc.stderr[-2000:])
        sys.exit(1)

    data = json.loads(proc.stdout)
    correct, found = check_answer(str(data.get("final_answer", "")))
    data["_test"] = {
        "question": QUESTION,
        "expected": sorted(EXPECTED),
        "found": found,
        "correct": correct,
        "wall_s": round(wall_s, 2),
    }
    (OUT_DIR / "result.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    png = render_png(data, wall_s, correct, found)
    print(json.dumps({
        "wall_s": round(wall_s, 2),
        "provider": data.get("provider"),
        "model": data.get("model"),
        "final_answer": data.get("final_answer"),
        "correct": correct,
        "verification": data.get("verification"),
        "timings": data.get("timings"),
        "used_rag": data.get("used_rag"),
        "sources_used": (data.get("timings") or {}).get("context_docs_used"),
        "truncated": data.get("truncated"),
        "png": str(png),
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
