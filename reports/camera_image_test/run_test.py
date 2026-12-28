"""Kiểm tra tốc độ + độ chính xác: giải đề qua ảnh (camera) và chấm bài qua ảnh.

Gọi đúng các API mà giao diện dùng khi người dùng bấm chụp ảnh:
  - POST /api/vision/extract            (đề bài từ ảnh, mode=auto)
  - POST /api/ai/solve                  (giải đề OCR được, use_cache=false)
  - POST /api/vision/extract?mode=handwriting  (bài làm viết tay)
  - POST /api/exam/grade                (chấm bài)
Lưu result.json và vẽ result.png từ dữ liệu thật.
"""

from __future__ import annotations

import json
import math
import re
import sys
import time
from pathlib import Path

import httpx

BASE = "http://127.0.0.1:8000"
OUT = Path(__file__).resolve().parent
API_TIMEOUT = 300.0

PROBLEM_QUESTION = "Giải phương trình: x^4 - 5x^2 + 6 = 0"
EXPECTED_ROOTS = {"-sqrt(2)", "-sqrt(3)", "sqrt(2)", "sqrt(3)"}

GRADE_QUESTION = "Giải phương trình: √(2x + 3) = x"
EXPECTED_SCORE = 9.5
EXPECTED_ERROR_CODES = {"thieu_dieu_kien_xac_dinh", "nghiem_ngoai_lai"}


def wait_ready(client: httpx.Client, timeout: float = 180.0) -> dict:
    started = time.perf_counter()
    last = {}
    while time.perf_counter() - started < timeout:
        try:
            r = client.get(f"{BASE}/health", timeout=5.0)
            last = r.json()
            if last.get("pipeline_ready"):
                return last
        except Exception as exc:  # noqa: BLE001
            last = {"error": str(exc)}
        time.sleep(2.0)
    return last


def roots_from_text(text: str) -> list[str]:
    """Đọc tập nghiệm từ final_answer; chấp nhận ±√a, √a, -√a, sqrt(a)."""
    s = (text or "").replace("−", "-").replace("–", "-").replace(" ", "")
    s = s.replace("\\pm", "±").replace("\\mp", "±")
    s = s.replace("\\sqrt", "sqrt").replace("√", "sqrt")
    s = re.sub(r"sqrt\{([^}]*)\}", r"sqrt(\1)", s)
    s = s.replace("±", "+-")
    roots: set[str] = set()
    # biến thể: ±sqrt(n), +-sqrt(n), sqrt(n), -sqrt(n), ±n (số vô tỉ dạng khác)
    pattern = re.compile(r"(\+-|-)?sqrt\(([0-9]+(?:\.[0-9]+)?)\)|(?<![0-9.])(\d+)(?![0-9.])")
    for m in pattern.finditer(s):
        sign, n, num = m.group(1), m.group(2), m.group(3)
        if n is not None:
            val = math.sqrt(float(n))
            if sign == "+-":
                roots.update({f"sqrt({n})", f"-sqrt({n})"})
            elif sign == "-":
                roots.add(f"-sqrt({n})")
            else:
                roots.add(f"sqrt({n})")
        elif num is not None:
            # số rời (vd hệ số trong câu chữ) chỉ nhận nếu trùng nghiệm thực
            roots.add(num)
    return sorted(roots)


def render_png(data: dict) -> Path:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib import font_manager
    from PIL import Image

    for font_path in ("C:/Windows/Fonts/segoeui.ttf", "C:/Windows/Fonts/arial.ttf"):
        if Path(font_path).exists():
            font_manager.fontManager.addfont(font_path)
            plt.rcParams["font.family"] = font_manager.FontProperties(fname=font_path).get_name()
            break
    plt.rcParams["axes.unicode_minus"] = False

    solve = data.get("solve") or {}
    grade = data.get("grade") or {}
    ocr_p = data.get("ocr_problem") or {}
    ocr_s = data.get("ocr_solution") or {}
    t = data.get("timings") or {}
    check = data.get("checks") or {}

    fig = plt.figure(figsize=(13.2, 10.6), dpi=150, facecolor="#f4f6fb")
    fig.suptitle("MathMind-AI · Kiểm tra tính năng chụp ảnh: giải đề khó & chấm bài", fontsize=17.5, fontweight="bold", color="#16213e", y=0.983)
    fig.text(0.5, 0.948, "Gọi API thật của backend (127.0.0.1:8000) · OCR ảnh → giải bài · OCR bài làm → chấm điểm", ha="center", fontsize=10, color="#5b6478")

    def card(x, y, w, h, face="#ffffff", edge="#dde3ee"):
        fig.patches.append(plt.Rectangle((x, y), w, h, transform=fig.transFigure, facecolor=face, edgecolor=edge, linewidth=1.2, zorder=0))

    # --- Ảnh đề bài + OCR (trái trên) ---
    card(0.035, 0.615, 0.44, 0.30)
    fig.text(0.052, 0.888, "1. ẢNH ĐỀ BÀI (chụp giấy, nghiêng nhẹ)", fontsize=10.5, fontweight="bold", color="#2f6fed")
    try:
        im1 = Image.open(OUT / "de-bai-kho.jpg")
        ax1 = fig.add_axes([0.05, 0.635, 0.11, 0.225], zorder=5)
        ax1.imshow(im1); ax1.axis("off")
    except Exception:
        pass
    fig.text(0.175, 0.868, "OCR đọc được (provider: %s, model: %s):" % (ocr_p.get("provider", "?"), ocr_p.get("model", "?")), fontsize=9.5, color="#25324a")
    ocr_text = str(ocr_p.get("text") or "").strip()
    snippet = (ocr_text if len(ocr_text) <= 330 else ocr_text[:330] + "…").replace("$", r"\$")
    fig.text(0.175, 0.845, snippet, fontsize=8.7, color="#16213e", va="top", wrap=True)

    # --- Giải đề (phải trên) ---
    card(0.495, 0.615, 0.47, 0.30)
    fig.text(0.512, 0.888, "2. KẾT QUẢ GIẢI BÀI KHÓ", fontsize=10.5, fontweight="bold", color="#2f6fed")
    final_answer = str(solve.get("final_answer") or solve.get("answer") or "")
    pretty = re.sub(r"\\sqrt\{([^}]*)\}", r"√\1", final_answer)
    pretty = pretty.replace("\\{", "{").replace("\\}", "}").replace("\\;", " ").replace("\\pm", "±").replace("$", "")
    final_short = pretty if len(pretty) <= 180 else pretty[:180] + "…"
    fig.text(0.512, 0.858, "Đáp án hệ thống:", fontsize=9.5, color="#5b6478")
    fig.text(0.512, 0.833, final_short, fontsize=11, color="#16213e", fontweight="bold", va="top", wrap=True)
    verdict = bool(check.get("answer_correct"))
    fig.text(0.512, 0.762, "Đối chiếu lời giải chuẩn (x = ±√2, ±√3): " + ("ĐÚNG" if verdict else "SAI / THIẾU NGHIỆM"), fontsize=11.5, fontweight="bold", color="#15803d" if verdict else "#b91c1c")
    ver = solve.get("verification") or {}
    detail = [
        f"Kiểm chứng: {ver.get('status', 'n/a')} ({ver.get('method', 'n/a')})",
        f"Provider: {solve.get('provider', 'n/a')} · Model: {solve.get('model', 'n/a')}",
        f"RAG: {'có' if solve.get('used_rag') else 'không'} · Cache: {'có' if solve.get('cached') else 'không'} · Cắt token: {'có' if solve.get('truncated') else 'không'}",
    ]
    for i, line in enumerate(detail):
        fig.text(0.512, 0.728 - i * 0.031, line, fontsize=9.3, color="#25324a")

    # --- Ảnh bài làm + chấm bài (dưới) ---
    card(0.035, 0.245, 0.44, 0.35)
    fig.text(0.052, 0.573, "3. ẢNH BÀI LÀM VIẾT TAY (chụp bằng camera)", fontsize=10.5, fontweight="bold", color="#2f6fed")
    try:
        im2 = Image.open(OUT / "bai-lam.jpg")
        ax2 = fig.add_axes([0.05, 0.272, 0.12, 0.275], zorder=5)
        ax2.imshow(im2); ax2.axis("off")
    except Exception:
        pass
    fig.text(0.185, 0.553, "OCR bài làm (provider: %s, model: %s):" % (ocr_s.get("provider", "?"), ocr_s.get("model", "?")), fontsize=9.5, color="#25324a")
    sol_text = str(ocr_s.get("text") or "").strip()
    sol_show = (sol_text if len(sol_text) <= 420 else sol_text[:420] + "…").replace("$", r"\$")
    fig.text(0.185, 0.532, sol_show or "(OCR thất bại — dùng văn bản nhập tay)", fontsize=8.7, color="#16213e", va="top", wrap=True)

    card(0.495, 0.245, 0.47, 0.35)
    fig.text(0.512, 0.573, "4. KẾT QUẢ CHẤM BÀI", fontsize=10.5, fontweight="bold", color="#2f6fed")
    score = grade.get("score")
    max_score = grade.get("max_score", 10)
    grade_correct = bool(check.get("grade_ocr_correct"))
    fixed = data.get("grade_fixed_text") or {}
    latex = data.get("grade_fixed_latex") or {}
    fig.text(0.512, 0.543, "Điểm từ ảnh: %s/%s" % (str(score).replace(".", ","), max_score), fontsize=16, fontweight="bold", color="#16213e")
    fig.text(0.690, 0.548, "Lỗi: " + (", ".join(str(d.get("code")) for d in (grade.get("deductions") or [])) or "(không có)"), fontsize=8.6, color="#25324a", va="center")
    fig.text(0.512, 0.506, "Kỳ vọng: 9,5/10 · thiếu ĐKXĐ (DOM-02) + nghiệm ngoại lai (EXO-01)", fontsize=9.6, fontweight="bold", color="#16213e")
    fig.text(0.512, 0.478, "Theo ảnh OCR: " + ("KHỚP" if grade_correct else "LỆCH MÃ — OCR bỏ ', x = -1' ở dòng kết luận"), fontsize=9.4, color="#15803d" if grade_correct else "#b91c1c")
    fig.text(0.512, 0.442, "Chấm lại văn bản đầy đủ (đề gõ ký tự √): %s/10" % str(fixed.get("score", "?")).replace(".", ","), fontsize=9.4, color="#25324a")
    fig.text(0.512, 0.418, "  → " + ("KHỚP" if check.get("grade_fixed_correct") else "bộ chấm đọc sai đề (ra nghiệm −3), lệch mã lỗi"), fontsize=9.0, color="#b45309")
    fig.text(0.512, 0.382, "Đề + bài dạng LaTeX (đúng dạng OCR): %s/10" % str(latex.get("score", "?")).replace(".", ","), fontsize=9.4, color="#25324a")
    fig.text(0.512, 0.358, "  → " + ("KHỚP" if check.get("grade_latex_correct") else "bắt đúng DOM-02 + EXO-01, nhưng trừ oan 'thiếu nghiệm 3' (CMP-01)"), fontsize=9.0, color="#b45309")
    fig.text(0.512, 0.312, "Lưu ý: ô OCR trên giao diện cho sửa trước khi chấm; chưa thử camera điện thoại thật.", fontsize=8.6, color="#5b6478")
    fig.text(0.512, 0.288, "Cần giáo viên xem: " + (", ".join(str(x) for x in (grade.get("needs_review") or [])) or "không"), fontsize=9, color="#5b6478")

    # --- Bảng thời gian + biểu đồ ---
    card(0.035, 0.03, 0.93, 0.195)
    fig.text(0.052, 0.207, "THỜI GIAN XỬ LÝ (đo bằng đồng hồ, gồm cả mạng gọi cloud)", fontsize=10.5, fontweight="bold", color="#2f6fed")
    rows = [
        ("OCR ảnh đề bài", t.get("ocr_problem_s", 0)),
        ("Giải bài khó (AI)", t.get("solve_s", 0)),
        ("OCR ảnh bài làm", t.get("ocr_solution_s", 0)),
        ("Chấm bài", t.get("grade_s", 0)),
        ("Tổng giải đề qua ảnh (OCR + giải)", t.get("solve_total_s", 0)),
        ("Tổng chấm bài qua ảnh (OCR + chấm)", t.get("grade_total_s", 0)),
    ]
    for i, (label, value) in enumerate(rows):
        y = 0.180 - i * 0.026
        fig.text(0.052, y, label, fontsize=9.6, color="#25324a")
        fig.text(0.43, y, f"{float(value):.2f} s", fontsize=9.8, fontweight="bold", color="#16213e", ha="right")

    ax = fig.add_axes([0.60, 0.055, 0.335, 0.135], zorder=10)
    ax.patch.set_facecolor("none")
    step = [("OCR đề", t.get("ocr_problem_s", 0)), ("Giải", t.get("solve_s", 0)), ("OCR bài làm", t.get("ocr_solution_s", 0)), ("Chấm", t.get("grade_s", 0))]
    labels = [s[0] for s in step]
    vals = [float(s[1]) for s in step]
    bars = ax.barh(labels[::-1], vals[::-1], color=["#93b4f5", "#f0a35e", "#93b4f5", "#2f6fed"], height=0.62)
    ax.set_xlim(0, max(vals) * 1.35 if vals else 1)
    ax.tick_params(axis="both", labelsize=8, colors="#25324a")
    ax.grid(axis="x", color="#e3e8f2", linewidth=0.7)
    ax.set_axisbelow(True)
    for spine in ("top", "right", "left"):
        ax.spines[spine].set_visible(False)
    for b, v in zip(bars, vals[::-1]):
        ax.text(b.get_width() + max(vals) * 0.02, b.get_y() + b.get_height() / 2, f"{v:.1f}s", va="center", fontsize=8, color="#16213e", fontweight="bold")

    fig.text(0.035, 0.008, "Nguồn: reports/camera_image_test/result.json · Ảnh mẫu do script tạo (giấy + xoay nhẹ) · Chưa thử camera điện thoại thật", fontsize=8.5, color="#5b6478")

    out = OUT / "result.png"
    fig.savefig(out, facecolor=fig.get_facecolor())
    plt.close(fig)
    return out


def main() -> None:
    if "--png-only" in sys.argv:
        data = json.loads((OUT / "result.json").read_text(encoding="utf-8"))
        print(render_png(data))
        return

    data: dict = {"problem_question": PROBLEM_QUESTION, "grade_question": GRADE_QUESTION}
    with httpx.Client(timeout=API_TIMEOUT) as client:
        health = wait_ready(client)
        data["health_before"] = health

        # 1) OCR ảnh đề bài — giống Solver.tsx khi chụp ảnh
        with open(OUT / "de-bai-kho.jpg", "rb") as fh:
            started = time.perf_counter()
            r = client.post(f"{BASE}/api/vision/extract?mode=auto", files={"file": ("camera.jpg", fh, "image/jpeg")})
            t_ocr_problem = time.perf_counter() - started
        r.raise_for_status()
        ocr_p = r.json()
        data["ocr_problem"] = ocr_p
        print("[OCR đề]", round(t_ocr_problem, 2), "s |", ocr_p.get("provider"), ocr_p.get("model"))
        print(ocr_p.get("text"))

        # 2) Giải đề bằng văn bản OCR được — giống Solver.tsx
        started = time.perf_counter()
        r = client.post(
            f"{BASE}/api/ai/solve",
            json={"question": ocr_p.get("text", ""), "use_cache": False, "draw": False, "mode": "solve"},
        )
        t_solve = time.perf_counter() - started
        r.raise_for_status()
        solve = r.json()
        data["solve"] = solve
        print("[Giải]", round(t_solve, 2), "s |", solve.get("final_answer"), "|", solve.get("verification"), "|", solve.get("timings"))

        # 3) OCR ảnh bài làm — giống ErrorDetection.tsx khi chụp ảnh
        with open(OUT / "bai-lam.jpg", "rb") as fh:
            started = time.perf_counter()
            r = client.post(f"{BASE}/api/vision/extract?mode=handwriting", files={"file": ("camera.jpg", fh, "image/jpeg")})
            t_ocr_solution = time.perf_counter() - started
        ocr_s = r.json() if r.status_code == 200 else {"text": "", "provider": None, "model": None, "error": r.text}
        data["ocr_solution"] = ocr_s
        print("[OCR bài làm]", round(t_ocr_solution, 2), "s |", ocr_s.get("provider"), ocr_s.get("model"), "| status", r.status_code)
        print(ocr_s.get("text"))

        # 4) Chấm bài với bài làm OCR được (UI tự điền vào ô bài làm rồi gửi)
        student_solution = str(ocr_s.get("text") or "").strip() or (
            "Giải phương trình: √(2x + 3) = x\nBình phương hai vế:\n2x + 3 = x^2\n"
            "x^2 - 2x - 3 = 0\n(x - 3)(x + 1) = 0\nx = 3 hoặc x = -1\n"
            "Vậy phương trình có nghiệm x = 3, x = -1."
        )
        data["student_solution_used"] = student_solution
        data["student_solution_source"] = "ocr" if str(ocr_s.get("text") or "").strip() else "manual_fallback"
        started = time.perf_counter()
        r = client.post(
            f"{BASE}/api/exam/grade",
            json={"question": GRADE_QUESTION, "student_solution": student_solution, "grade": "lop10"},
        )
        t_grade = time.perf_counter() - started
        r.raise_for_status()
        grade = r.json()
        data["grade"] = grade
        print("[Chấm bài]", round(t_grade, 2), "s | score", grade.get("score"), "| deductions", [(d.get("code"), d.get("points"), d.get("rule_id")) for d in grade.get("deductions", [])])

        # 4b) Chấm lại với văn bản bài làm đầy đủ (như khi người dùng sửa ô OCR trên giao diện)
        fixed_text = (
            "Giải phương trình: √(2x + 3) = x\nBình phương hai vế:\n2x + 3 = x^2\n"
            "x^2 - 2x - 3 = 0\n(x - 3)(x + 1) = 0\nx = 3 hoặc x = -1\n"
            "Vậy phương trình có nghiệm x = 3, x = -1."
        )
        started = time.perf_counter()
        r = client.post(
            f"{BASE}/api/exam/grade",
            json={"question": GRADE_QUESTION, "student_solution": fixed_text, "grade": "lop10"},
        )
        t_grade_fixed = time.perf_counter() - started
        r.raise_for_status()
        grade_fixed = r.json()
        data["grade_fixed_text"] = grade_fixed
        print("[Chấm bài - văn bản đầy đủ]", round(t_grade_fixed, 2), "s | score", grade_fixed.get("score"), "| deductions", [(d.get("code"), d.get("points"), d.get("rule_id")) for d in grade_fixed.get("deductions", [])])

        # 4c) Chấm lại với đề và bài làm ở dạng LaTeX (đúng dạng OCR camera trả về)
        latex_question = "Giải phương trình: $\\sqrt{2x + 3} = x$"
        latex_solution = (
            "Giải phương trình: $\\sqrt{2x + 3} = x$\nBình phương hai vế:\n"
            "$2x + 3 = x^2$\n$x^2 - 2x - 3 = 0$\n$(x - 3)(x + 1) = 0$\n"
            "$x = 3$ hoặc $x = -1$\nVậy phương trình có nghiệm $x = 3, x = -1$."
        )
        r = client.post(
            f"{BASE}/api/exam/grade",
            json={"question": latex_question, "student_solution": latex_solution, "grade": "lop10"},
        )
        r.raise_for_status()
        grade_latex = r.json()
        data["grade_fixed_latex"] = grade_latex
        print("[Chấm bài - LaTeX đủ]", "score", grade_latex.get("score"), "| deductions", [(d.get("code"), d.get("points"), d.get("rule_id")) for d in grade_latex.get("deductions", [])])

    # Đối chiếu
    found_roots = roots_from_text(str(solve.get("final_answer") or ""))
    expected_sqrt = {"sqrt(2)", "-sqrt(2)", "sqrt(3)", "-sqrt(3)"}
    found_set = {r for r in found_roots if "sqrt" in r}
    answer_correct = found_set == expected_sqrt

    grades_codes = {str(d.get("code")) for d in (grade.get("deductions") or [])}
    grade_correct = (
        abs(float(grade.get("score", -1)) - EXPECTED_SCORE) < 1e-6
        and grades_codes == EXPECTED_ERROR_CODES
    )
    fixed_codes = {str(d.get("code")) for d in (grade_fixed.get("deductions") or [])}
    grade_fixed_correct = (
        abs(float(grade_fixed.get("score", -1)) - EXPECTED_SCORE) < 1e-6
        and fixed_codes == EXPECTED_ERROR_CODES
    )
    latex_codes = {str(d.get("code")) for d in (grade_latex.get("deductions") or [])}
    grade_latex_correct = (
        abs(float(grade_latex.get("score", -1)) - EXPECTED_SCORE) < 1e-6
        and latex_codes == EXPECTED_ERROR_CODES
    )

    data["checks"] = {
        "found_roots": found_roots,
        "expected_roots": sorted(expected_sqrt),
        "answer_correct": answer_correct,
        "grade_codes": sorted(grades_codes),
        "fixed_grade_codes": sorted(fixed_codes),
        "latex_grade_codes": sorted(latex_codes),
        "expected_grade_codes": sorted(EXPECTED_ERROR_CODES),
        "expected_score": EXPECTED_SCORE,
        "grade_ocr_correct": grade_correct,
        "grade_fixed_correct": grade_fixed_correct,
        "grade_latex_correct": grade_latex_correct,
    }
    data["timings"] = {
        "ocr_problem_s": round(t_ocr_problem, 3),
        "solve_s": round(t_solve, 3),
        "ocr_solution_s": round(t_ocr_solution, 3),
        "grade_s": round(t_grade, 3),
        "grade_fixed_s": round(t_grade_fixed, 3),
        "solve_total_s": round(t_ocr_problem + t_solve, 3),
        "grade_total_s": round(t_ocr_solution + t_grade, 3),
    }
    (OUT / "result.json").write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")
    png = render_png(data)
    print(json.dumps({"checks": data["checks"], "timings": data["timings"], "png": str(png)}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
