# -*- coding: utf-8 -*-
"""Dựng slide thuyết trình MathMind-AI.

Chạy: .venv/Scripts/python.exe scripts/build_slides.py
Ảnh: slides/assets/ — Kết quả: slides/MathMind-ThuyetTrinh.pptx
"""
from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.shapes import MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Inches, Pt

ROOT = Path(__file__).resolve().parent.parent
SHOTS = ROOT / "slides" / "assets"
OUT = ROOT / "slides" / "MathMind-ThuyetTrinh.pptx"

# ---- Bảng màu theo DESIGN_SYSTEM.md ----
INDIGO = RGBColor(0x4F, 0x46, 0xE5)
INDIGO_DARK = RGBColor(0x31, 0x2E, 0x81)
INDIGO_MID = RGBColor(0x43, 0x38, 0xCA)
INDIGO_SOFT = RGBColor(0xEE, 0xF2, 0xFF)
VIOLET = RGBColor(0x7C, 0x3A, 0xED)
SLATE900 = RGBColor(0x0F, 0x17, 0x2A)
SLATE700 = RGBColor(0x33, 0x41, 0x55)
SLATE600 = RGBColor(0x47, 0x55, 0x69)
SLATE500 = RGBColor(0x64, 0x74, 0x8B)
SLATE400 = RGBColor(0x94, 0xA3, 0xB8)
SLATE300 = RGBColor(0xCB, 0xD5, 0xE1)
SLATE200 = RGBColor(0xE2, 0xE8, 0xF0)
SLATE100 = RGBColor(0xF1, 0xF5, 0xF9)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
GREEN = RGBColor(0x22, 0xC5, 0x5E)
GREEN_SOFT = RGBColor(0xF0, 0xFD, 0xF4)

FONT = "Segoe UI"
W, H = 13.333, 7.5  # inch, 16:9

prs = Presentation()
prs.slide_width = Inches(W)
prs.slide_height = Inches(H)
BLANK = prs.slide_layouts[6]


def new_slide():
    return prs.slides.add_slide(BLANK)


def bg(slide, color):
    sh = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, Inches(W), Inches(H))
    sh.fill.solid()
    sh.fill.fore_color.rgb = color
    sh.line.fill.background()
    sh.shadow.inherit = False
    return sh


def box(slide, x, y, w, h, fill=SLATE100, border=None, radius=0.06, shape=MSO_SHAPE.ROUNDED_RECTANGLE):
    sh = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    if shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        sh.adjustments[0] = radius
    sh.fill.solid()
    sh.fill.fore_color.rgb = fill
    if border is None:
        sh.line.fill.background()
    else:
        sh.line.color.rgb = border
        sh.line.width = Pt(1)
    sh.shadow.inherit = False
    return sh


def tbox(slide, x, y, w, h, anchor=MSO_ANCHOR.TOP):
    t = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = t.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = Inches(0.02)
    tf.margin_top = tf.margin_bottom = Inches(0.02)
    return tf


def para(tf, segs, first=False, size=15, color=SLATE700, space_after=6, line_spacing=1.12,
         align=PP_ALIGN.LEFT, bold=False):
    """segs: str hoặc list dict {"t","b","c","s"}."""
    p = tf.paragraphs[0] if first else tf.add_paragraph()
    p.alignment = align
    p.space_after = Pt(space_after)
    p.line_spacing = line_spacing
    if isinstance(segs, str):
        segs = [{"t": segs}]
    for seg in segs:
        r = p.add_run()
        r.text = seg["t"]
        r.font.name = FONT
        r.font.size = Pt(seg.get("s", size))
        r.font.bold = seg.get("b", bold)
        r.font.color.rgb = seg.get("c", color)
    return p


def bullets(tf, items, size=15, color=SLATE700, gap=10, first=True, lead_color=SLATE900):
    """items: list str hoặc (lead, rest)."""
    for item in items:
        if isinstance(item, tuple):
            segs = [
                {"t": "•  ", "b": True, "c": INDIGO},
                {"t": item[0], "b": True, "c": lead_color},
                {"t": item[1], "c": color},
            ]
        else:
            segs = [{"t": "•  ", "b": True, "c": INDIGO}, {"t": item, "c": color}]
        para(tf, segs, first=first, size=size, space_after=gap)
        first = False


def header(slide, kicker, title, num):
    box(slide, 0.7, 0.42, 0.42, 0.07, fill=INDIGO, shape=MSO_SHAPE.RECTANGLE)
    tf = tbox(slide, 0.7, 0.52, 10.0, 0.32)
    para(tf, [{"t": kicker.upper(), "b": True, "c": INDIGO, "s": 12}], first=True, space_after=0)
    tf = tbox(slide, 0.7, 0.82, 11.9, 0.7)
    para(tf, [{"t": title, "b": True, "c": SLATE900, "s": 30}], first=True, space_after=0,
         line_spacing=1.0)
    # footer
    box(slide, 0.7, 7.06, 11.93, 0.012, fill=SLATE200, shape=MSO_SHAPE.RECTANGLE)
    tf = tbox(slide, 0.7, 7.11, 8.0, 0.28)
    para(tf, [{"t": "MathMind-AI — Trợ lý giải toán tiếng Việt có kiểm chứng", "c": SLATE400, "s": 10}],
         first=True, space_after=0)
    tf = tbox(slide, 11.6, 7.11, 1.03, 0.28)
    para(tf, [{"t": f"{num} / 14", "c": SLATE400, "s": 10}], first=True, space_after=0,
         align=PP_ALIGN.RIGHT)


def picture_fit(slide, name, x, y, w, h, border=True):
    path = SHOTS / name
    iw, ih = Image.open(path).size
    s = min(w / iw, h / ih)
    pw, ph = iw * s, ih * s
    left = x + (w - pw) / 2
    top = y + (h - ph) / 2
    pic = slide.shapes.add_picture(str(path), Inches(left), Inches(top), Inches(pw), Inches(ph))
    if border:
        try:
            pic.line.color.rgb = SLATE200
            pic.line.width = Pt(1)
        except Exception:
            pass
    return pic


def notes(slide, text):
    slide.notes_slide.notes_text_frame.text = text


def stat_card(slide, x, y, w, h, value, label, fill=INDIGO_SOFT, vcolor=INDIGO, vsize=28):
    box(slide, x, y, w, h, fill=fill, border=SLATE200)
    tf = tbox(slide, x + 0.15, y + 0.08, w - 0.3, h - 0.16, anchor=MSO_ANCHOR.MIDDLE)
    para(tf, [{"t": value, "b": True, "c": vcolor, "s": vsize}], first=True, space_after=2,
         align=PP_ALIGN.CENTER, line_spacing=1.0)
    para(tf, [{"t": label, "c": SLATE600, "s": 11.5}], align=PP_ALIGN.CENTER, space_after=0,
         line_spacing=1.0)


# =====================================================================
# SLIDE 1 — Trang bìa
# =====================================================================
s = new_slide()
bg(s, INDIGO_DARK)
box(s, 0, 0, W, 0.14, fill=INDIGO, shape=MSO_SHAPE.RECTANGLE)
# vòng tròn trang trí
c = box(s, 9.0, -1.6, 6.0, 6.0, fill=INDIGO_MID, shape=MSO_SHAPE.OVAL)
c.fill.transparency = 0.55
c2 = box(s, 10.6, 4.6, 4.4, 4.4, fill=VIOLET, shape=MSO_SHAPE.OVAL)
c2.fill.transparency = 0.6

tf = tbox(s, 0.9, 1.45, 8.5, 0.4)
para(tf, [{"t": "BÁO CÁO ĐỒ ÁN", "b": True, "c": RGBColor(0xA5, 0xB4, 0xFC), "s": 14}], first=True, space_after=0)
tf = tbox(s, 0.9, 1.9, 10.5, 1.3)
para(tf, [{"t": "MathMind-AI", "b": True, "c": WHITE, "s": 60}], first=True, space_after=0, line_spacing=1.0)
tf = tbox(s, 0.9, 3.2, 10.5, 0.6)
para(tf, [{"t": "Trợ lý giải toán tiếng Việt có kiểm chứng", "c": RGBColor(0xE0, 0xE7, 0xFF), "s": 24}],
     first=True, space_after=0)

box(s, 0.9, 4.15, 7.6, 1.0, fill=RGBColor(0x43, 0x38, 0xCA), border=RGBColor(0x81, 0x8C, 0xF8), radius=0.12)
tf = tbox(s, 1.15, 4.2, 7.1, 0.9, anchor=MSO_ANCHOR.MIDDLE)
para(tf, [{"t": "“MathMind không chỉ trả lời — hệ thống kiểm chứng câu trả lời trước khi trả về.”",
           "b": True, "c": WHITE, "s": 17}], first=True, space_after=0)

tf = tbox(s, 0.9, 5.75, 9.0, 1.0)
para(tf, [{"t": "Nhóm thực hiện: [Tên nhóm / tác giả]", "c": RGBColor(0xC7, 0xD2, 0xFE), "s": 14}], first=True, space_after=4)
para(tf, [{"t": "Người hướng dẫn: [Tên giảng viên]   ·   Ngày báo cáo: [Ngày / Tháng / Năm]",
           "c": RGBColor(0xC7, 0xD2, 0xFE), "s": 14}], space_after=0)
notes(s, "Em xin trình bày đề tài MathMind-AI — trợ lý giải toán tiếng Việt có kiểm chứng. Hệ thống không chỉ đưa đáp án mà còn kiểm tra lời giải bằng công cụ toán trước khi trả về.")

# =====================================================================
# SLIDE 2 — Đặt vấn đề
# =====================================================================
s = new_slide()
header(s, "Đặt vấn đề", "Vì sao cần MathMind-AI?", 2)
cards = [
    ("01", "Học sinh cần lời giải từng bước bằng tiếng Việt",
     "Không chỉ một đáp án cuối — cần hiểu từng bước biến đổi."),
    ("02", "AI hiện nay dễ “bịa” bước giải",
     "Sai ở bước trung gian nhưng vẫn trình bày tự tin như đúng."),
    ("03", "Công cụ nước ngoài chưa tốt với chương trình Việt Nam",
     "Lời giải chưa bám văn phong và chương trình phổ thông Việt Nam."),
]
y = 1.85
for num, title, desc in cards:
    box(s, 0.7, y, 7.2, 1.35, fill=SLATE100, border=SLATE200)
    b = box(s, 0.95, y + 0.38, 0.6, 0.6, fill=INDIGO, shape=MSO_SHAPE.OVAL)
    tf = tbox(s, 0.95, y + 0.38, 0.6, 0.6, anchor=MSO_ANCHOR.MIDDLE)
    para(tf, [{"t": num, "b": True, "c": WHITE, "s": 16}], first=True, space_after=0, align=PP_ALIGN.CENTER)
    tf = tbox(s, 1.8, y + 0.16, 5.9, 1.05, anchor=MSO_ANCHOR.MIDDLE)
    para(tf, [{"t": title, "b": True, "c": SLATE900, "s": 17}], first=True, space_after=3, line_spacing=1.05)
    para(tf, [{"t": desc, "c": SLATE600, "s": 13}], space_after=0, line_spacing=1.05)
    y += 1.6
picture_fit(s, "home.png", 8.35, 1.85, 4.3, 4.85)
notes(s, "Công cụ AI hiện nay trả lời nhanh nhưng dễ sai ở bước trung gian. Học sinh thì cần đúng cả bước, không chỉ đáp án.")

# =====================================================================
# SLIDE 3 — Mục tiêu và phạm vi
# =====================================================================
s = new_slide()
header(s, "Mục tiêu và phạm vi", "Hệ thống cần làm được gì?", 3)
box(s, 0.7, 1.8, 5.85, 4.95, fill=SLATE100, border=SLATE200)
tf = tbox(s, 1.0, 1.98, 5.3, 0.45)
para(tf, [{"t": "MỤC TIÊU", "b": True, "c": INDIGO, "s": 13}], first=True, space_after=0)
tf = tbox(s, 1.0, 2.45, 5.3, 4.1)
bullets(tf, [
    ("Giải toán tiếng Việt từng bước", " — từ đề bài đến kết luận."),
    ("Kiểm chứng bằng SymPy", " — kết luận toán do công cụ tất định tính."),
    ("Chạy offline", " — model Qwen3-4B fine-tune chạy ngay trên máy, không cần internet."),
    ("Giao diện học tập đầy đủ", " — giải, chấm bài, luyện tập, quản trị."),
], size=16, gap=14)

box(s, 6.78, 1.8, 5.85, 4.95, fill=INDIGO_SOFT, border=RGBColor(0xC7, 0xD2, 0xFE))
tf = tbox(s, 7.08, 1.98, 5.3, 0.45)
para(tf, [{"t": "PHẠM VI", "b": True, "c": INDIGO, "s": 13}], first=True, space_after=0)
tf = tbox(s, 7.08, 2.45, 5.3, 0.6)
para(tf, [{"t": "Cấp 2–3 · 7 nhóm toán phổ thông", "b": True, "c": SLATE900, "s": 18}], first=True, space_after=0)
groups = ["Đại số", "Số học", "Giải tích", "Xác suất", "Hình học", "Tiền giải tích", "Đa bước"]
gx, gy = 7.08, 3.25
for i, g in enumerate(groups):
    col, row = i % 2, i // 2
    x = gx + col * 2.62
    y = gy + row * 0.78
    box(s, x, y, 2.45, 0.58, fill=WHITE, border=RGBColor(0xC7, 0xD2, 0xFE), radius=0.3)
    tf = tbox(s, x, y, 2.45, 0.58, anchor=MSO_ANCHOR.MIDDLE)
    para(tf, [{"t": g, "b": True, "c": INDIGO_MID, "s": 14}], first=True, space_after=0, align=PP_ALIGN.CENTER)
notes(s, "Mục tiêu: giải toán tiếng Việt từng bước, kiểm chứng bằng SymPy, chạy local, có giao diện học tập đầy đủ. Phạm vi là 7 nhóm toán phổ thông cấp 2–3.")

# =====================================================================
# SLIDE 4 — Tổng quan hệ thống
# =====================================================================
s = new_slide()
header(s, "Tổng quan hệ thống", "Ba tầng: giao diện → backend → lõi AI", 4)
row1 = [
    (0.7, 3.4, "React 19 (Vite)", "Giao diện web"),
    (4.6, 4.0, "FastAPI (SQLite)", "JWT · luyện tập · chấm bài · admin"),
    (9.1, 3.53, "LangGraph", "Điều phối 9 node"),
]
for x, w, title, sub in row1:
    box(s, x, 1.8, w, 0.95, fill=INDIGO_SOFT, border=RGBColor(0xC7, 0xD2, 0xFE), radius=0.1)
    tf = tbox(s, x + 0.12, 1.84, w - 0.24, 0.87, anchor=MSO_ANCHOR.MIDDLE)
    para(tf, [{"t": title, "b": True, "c": INDIGO_DARK, "s": 17}], first=True, space_after=1, align=PP_ALIGN.CENTER, line_spacing=1.0)
    para(tf, [{"t": sub, "c": SLATE600, "s": 11.5}], space_after=0, align=PP_ALIGN.CENTER, line_spacing=1.0)
for ax in (4.12, 8.62):
    tf = tbox(s, ax, 1.95, 0.46, 0.6, anchor=MSO_ANCHOR.MIDDLE)
    para(tf, [{"t": "→", "b": True, "c": INDIGO, "s": 26}], first=True, space_after=0, align=PP_ALIGN.CENTER)
tf = tbox(s, 6.2, 2.78, 0.95, 0.5, anchor=MSO_ANCHOR.MIDDLE)
para(tf, [{"t": "↓", "b": True, "c": INDIGO, "s": 24}], first=True, space_after=0, align=PP_ALIGN.CENTER)

row2 = [
    ("RAG lai", ["FAISS (BKAI, 768 chiều) + BM25 + RRF", "7.495 bài Vietnamese-MATH", "Ngưỡng cosine bỏ ngữ cảnh nhiễu"]),
    ("Công cụ toán tất định", ["SymPy: phương trình, hệ, bất phương trình", "8 builder lời giải từng bước", "39 module math_constraints"]),
    ("LLM", ["Offline: Qwen3-4B GGUF Q4_K_M, cổng 8381", "Online: Groq gpt-oss-120b, dự phòng Gemini", "~16 token/giây trên GTX 1660 Ti"]),
]
for i, (title, lines) in enumerate(row2):
    x = 0.7 + i * 4.1
    box(s, x, 3.35, 3.75, 2.5, fill=WHITE, border=SLATE200, radius=0.07)
    box(s, x, 3.35, 3.75, 0.08, fill=VIOLET if i == 1 else INDIGO, shape=MSO_SHAPE.RECTANGLE)
    tf = tbox(s, x + 0.2, 3.55, 3.35, 0.45)
    para(tf, [{"t": title, "b": True, "c": SLATE900, "s": 17}], first=True, space_after=8)
    tf = tbox(s, x + 0.2, 4.08, 3.35, 1.7)
    for j, ln in enumerate(lines):
        para(tf, [{"t": "•  ", "b": True, "c": INDIGO}, {"t": ln, "c": SLATE600, "s": 12.5}],
             first=(j == 0), size=12.5, space_after=6, line_spacing=1.05)

box(s, 0.7, 6.05, 11.93, 0.62, fill=SLATE100, border=SLATE200, radius=0.15)
tf = tbox(s, 0.95, 6.05, 11.4, 0.62, anchor=MSO_ANCHOR.MIDDLE)
para(tf, [{"t": "AI_MODE", "b": True, "c": INDIGO},
          {"t": "  ·  local_first (mặc định) — local trước, cloud chỉ sau evaluator  ·  local_only chặn cloud  ·  cloud_first gọi cloud trước",
           "c": SLATE600, "s": 12.5}], first=True, space_after=0)
notes(s, "Hệ thống gồm giao diện React, backend FastAPI và lõi AI. Lõi AI điều phối bằng LangGraph gồm 9 bước: chuẩn bị, truy xuất RAG, dùng công cụ toán, giải bằng model local, đánh giá, thử lại, fallback cloud nếu được phép, kiểm chứng, định dạng. Tránh liệt kê hết tên 9 node bằng miệng. Chỉ nói 5 nhóm: RAG → công cụ toán → model local → đánh giá/thử lại → kiểm chứng.")

# =====================================================================
# SLIDE 5 — Các tính năng chính
# =====================================================================
s = new_slide()
header(s, "Các tính năng chính", "Một ứng dụng, đủ cho việc học toán", 5)
feats = [
    ("Giải toán từng bước", " — nhập chữ hoặc ảnh (OCR)."),
    ("Tem kiểm chứng toán học", " — kiểm chứng từng bước."),
    ("Chấm bài & bắt bẫy mất điểm", ""),
    ("Math Studio", " — đồ thị, hình học 2D/3D, thanh trượt tham số m."),
    ("Luyện tập, khoá học, thư viện 150 công thức", ""),
    ("Tài khoản, phân biệt quyền, trang quản trị AI", ""),
]
tf = tbox(s, 0.7, 1.85, 5.4, 4.7)
for i, (lead, rest) in enumerate(feats):
    segs = [{"t": f"{i+1}.  ", "b": True, "c": INDIGO, "s": 16},
            {"t": lead, "b": True, "c": SLATE900, "s": 16}]
    if rest:
        segs.append({"t": rest, "c": SLATE600, "s": 15})
    para(tf, segs, first=(i == 0), space_after=18, line_spacing=1.1)

imgs = [
    ("solve-steps.png", "Giải toán từng bước"),
    ("verification-checklist.png", "Tem kiểm chứng toán học"),
    ("exam-grader.png", "Chấm bài & bắt bẫy mất điểm"),
    ("studio-3d.png", "Math Studio — mặt 3D"),
]
for i, (name, cap) in enumerate(imgs):
    col, row = i % 2, i // 2
    x = 6.35 + col * 3.2
    y = 1.75 + row * 2.55
    picture_fit(s, name, x, y, 3.05, 1.85)
    tf = tbox(s, x, y + 1.9, 3.05, 0.35)
    para(tf, [{"t": cap, "c": SLATE600, "s": 11.5}], first=True, space_after=0, align=PP_ALIGN.CENTER)
notes(s, "Điểm mạnh của hệ thống là nằm trong cùng một ứng dụng: giải bài, kiểm chứng, chấm bài và trực quan hoá.")

# =====================================================================
# SLIDE 6 — Luồng giải một bài toán
# =====================================================================
s = new_slide()
header(s, "Luồng giải một bài toán", "Ví dụ: 2x² − 5x + 2 = 0", 6)
box(s, 0.7, 1.8, 5.75, 0.72, fill=INDIGO_SOFT, border=RGBColor(0xC7, 0xD2, 0xFE), radius=0.15)
tf = tbox(s, 0.95, 1.8, 5.3, 0.72, anchor=MSO_ANCHOR.MIDDLE)
para(tf, [{"t": "Đề bài: ", "b": True, "c": INDIGO, "s": 16}, {"t": "2x² − 5x + 2 = 0", "b": True, "c": SLATE900, "s": 18}],
     first=True, space_after=0)
steps = [
    ("Chuẩn hoá đề", " + phân loại độ khó."),
    ("RAG lai", " — FAISS + BM25 + RRF, tìm bài tương tự trong 7.495 bài."),
    ("SymPy giải phương trình", " → Δ = 9, nghiệm {1/2; 2}."),
    ("Qwen3-4B local", " diễn đạt lời giải tiếng Việt."),
    ("Đánh giá → kiểm chứng", " SymPy + luật ràng buộc → trả về kèm tem kiểm chứng."),
]
y = 2.75
for i, (lead, rest) in enumerate(steps):
    b = box(s, 0.7, y, 0.46, 0.46, fill=INDIGO, shape=MSO_SHAPE.OVAL)
    tf = tbox(s, 0.7, y, 0.46, 0.46, anchor=MSO_ANCHOR.MIDDLE)
    para(tf, [{"t": str(i + 1), "b": True, "c": WHITE, "s": 15}], first=True, space_after=0, align=PP_ALIGN.CENTER)
    tf = tbox(s, 1.3, y - 0.04, 5.2, 0.55, anchor=MSO_ANCHOR.MIDDLE)
    para(tf, [{"t": lead, "b": True, "c": SLATE900, "s": 15}, {"t": rest, "c": SLATE600, "s": 14.5}],
         first=True, space_after=0, line_spacing=1.0)
    y += 0.68
picture_fit(s, "solve-steps.png", 6.75, 1.8, 5.85, 3.65)
box(s, 6.75, 5.6, 5.85, 1.1, fill=INDIGO_SOFT, border=RGBColor(0xC7, 0xD2, 0xFE), radius=0.1)
tf = tbox(s, 6.95, 5.68, 5.45, 0.95, anchor=MSO_ANCHOR.MIDDLE)
para(tf, [{"t": "Điểm cốt lõi: ", "b": True, "c": INDIGO, "s": 14.5},
          {"t": "bước tính toán do SymPy làm, model chỉ viết lại cho dễ hiểu. Nếu model làm sai, evaluator bắt được và cho thử lại hoặc mới chuyển cloud.",
           "c": SLATE700, "s": 13.5}], first=True, space_after=0, line_spacing=1.08)
notes(s, "Điểm cốt lõi: bước tính toán do SymPy làm, model chỉ viết lại cho dễ hiểu. Nếu model làm sai, evaluator bắt được và cho thử lại hoặc mới chuyển cloud.")

# =====================================================================
# SLIDE 7 — RAG lai
# =====================================================================
s = new_slide()
header(s, "Điểm nhấn 1 — RAG lai", "Tìm bài đã giải tương tự để giảm “bịa”", 7)
tf = tbox(s, 0.7, 1.85, 6.0, 3.7)
bullets(tf, [
    ("Kho 7.495 bài Vietnamese-MATH", " làm ngữ cảnh tham khảo cho model."),
    ("Tìm kiếm lai:", " FAISS (BKAI embedding 768 chiều) + BM25 + RRF, reranker tuỳ chọn."),
    ("Ngưỡng cosine", " để bỏ ngữ cảnh nhiễu."),
    ("Câu ngắn như “diện tích hình tròn bán kính 5”", " vẫn ra đúng nhóm hình học."),
], size=16, gap=16)
stat_card(s, 7.15, 1.9, 5.45, 1.25, "95,6%", "Hit@1 — tìm đúng bài tương tự ở top 1", vsize=32)
stat_card(s, 7.15, 3.3, 5.45, 1.25, "98,9%", "Hit@4 — đúng trong 4 bài đầu", vsize=32)
stat_card(s, 7.15, 4.7, 5.45, 1.25, "0,970", "MRR — thứ hạng trung bình nghịch đảo", vsize=32)
tf = tbox(s, 7.15, 6.05, 5.45, 0.35)
para(tf, [{"t": "Đo trên 100 câu hỏi, trong đó 91 câu có nhãn.", "c": SLATE500, "s": 12}], first=True, space_after=0)
notes(s, "RAG giúp model tham khảo bài đã giải tương tự, giảm bịa. Tìm kiếm lai kết hợp ngữ nghĩa và từ khoá toán nên câu ngắn như 'diện tích hình tròn bán kính 5' vẫn ra đúng nhóm hình học.")

# =====================================================================
# SLIDE 8 — Model Qwen3-4B local
# =====================================================================
s = new_slide()
header(s, "Điểm nhấn 2 — Model local", "Qwen3-4B fine-tune, chạy ngay trên máy cá nhân", 8)
tf = tbox(s, 0.7, 1.85, 6.2, 4.6)
bullets(tf, [
    ("Qwen3-4B fine-tune bằng QLoRA", " 4-bit, LoRA r = 16."),
    ("16.503 mẫu train", " (13.595 hình học + 2.908 toán V1), 2 epoch, train loss 0,42."),
    ("Gộp adapter → GGUF Q4_K_M", " (~2,33 GB), phục vụ bằng llama-server cổng 8381."),
    ("GPU GTX 1660 Ti 6 GB", ": ~16 token/giây; không có GPU vẫn chạy CPU."),
    ("4B đủ nhỏ cho máy cá nhân", " — phần tính toán chính xác đã giao cho SymPy."),
], size=16, gap=14)
stats = [
    ("16.503", "mẫu train"),
    ("2", "epoch"),
    ("0,42", "train loss"),
    ("~2,33 GB", "GGUF Q4_K_M"),
]
for i, (v, l) in enumerate(stats):
    col, row = i % 2, i // 2
    x = 7.2 + col * 2.85
    y = 1.95 + row * 1.75
    stat_card(s, x, y, 2.65, 1.5, v, l, vsize=26)
box(s, 7.2, 5.55, 5.5, 0.85, fill=GREEN_SOFT, border=RGBColor(0xBB, 0xF7, 0xD0), radius=0.12)
tf = tbox(s, 7.4, 5.55, 5.1, 0.85, anchor=MSO_ANCHOR.MIDDLE)
para(tf, [{"t": "Chạy local-first: ", "b": True, "c": RGBColor(0x16, 0xA3, 0x4A), "s": 13.5},
          {"t": "không cần gửi đề bài ra cloud.", "c": SLATE700, "s": 13.5}], first=True, space_after=0)
notes(s, "Model 4B đủ nhỏ để chạy trên máy cá nhân, nhưng được huấn luyện thêm trên dữ liệu toán tiếng Việt nên viết lời giải đúng văn phong và bám chương trình hơn.")

# =====================================================================
# SLIDE 9 — Kiểm chứng chống "bịa"
# =====================================================================
s = new_slide()
header(s, "Điểm nhấn 3 — Kiểm chứng", "Không tin model — tính lại và đối chiếu luật toán", 9)
tf = tbox(s, 0.7, 1.8, 6.0, 4.4)
bullets(tf, [
    ("Kết quả kiểm chứng", " có 3 mức: khớp (verified), chưa đủ căn cứ (unverified), sai (failed). Thà ghi “chưa kiểm được” còn hơn báo sai."),
    ("Bắt lỗi toán thường gặp:", " chia cho 0, căn của số âm, nghiệm ngoại lai, sai dấu, sai đơn vị."),
    ("Bài có tham số m:", " chia từng trường hợp theo mốc m — ví dụ m = 1 là bậc nhất, m ≠ 1 mới là bậc hai."),
    ("Chưa đạt thì sao?", " — thử lại 1 lần; vẫn chưa đạt mới chuyển cloud nếu được phép."),
    ("Câu hỏi không phải toán:", " chặn ngay từ đầu — 500/500 câu toán qua, 11/11 câu ngoài toán bị chặn."),
], size=14, gap=9)
picture_fit(s, "verification-checklist.png", 6.95, 1.75, 5.65, 3.1)
trio = [("176/176", "ca bẫy bị bắt"), ("0/168", "chấm oan"), ("≈ 8,8 ms", "p95 bộ luật")]
for i, (v, l) in enumerate(trio):
    x = 6.95 + i * 1.95
    stat_card(s, x, 5.1, 1.8, 1.15, v, l, vsize=19)
tf = tbox(s, 6.95, 6.33, 5.65, 0.35)
para(tf, [{"t": "Bộ luật toán — kết quả benchmark lưu trong repo.", "c": SLATE500, "s": 11.5}], first=True, space_after=0)
notes(s, "Đây là điểm khác biệt lớn nhất so với chatbot thường. Hệ thống không tin model. Kết quả được SymPy tính lại, ra ba mức: verified là khớp, unverified là chưa đủ căn cứ, failed là sai. Hệ thống thà để unverified còn hơn báo sai, và tự sửa một lần khi failed. 39 module luật toán kiểm tra điều kiện xác định, điều kiện ràng buộc, tham số và biện luận theo tham số, nghiệm ngoại lai, dấu, đơn vị, tập nghiệm và tính tương đương từng bước. Đánh giá có bốn mức: PASS, NEED_RETRY, NEED_CLOUD_FALLBACK, FAILED. Cuối cùng, bộ chặn câu ngoài toán chặn trước khi gọi model: 500 trên 500 câu toán đi qua, 11 trên 11 câu ngoài toán bị chặn.")

# =====================================================================
# SLIDE 10 — Kiểm soát cloud và bảo mật
# =====================================================================
s = new_slide()
header(s, "Kiểm soát cloud & bảo mật", "Groq cloud là online — Qwen local là offline", 10)
lanes = [
    (0.7, "ONLINE — Groq cloud", "gpt-oss-120b, dự phòng Gemini · cần internet", INDIGO_SOFT, RGBColor(0xC7, 0xD2, 0xFE)),
    (6.78, "OFFLINE — Qwen3-4B local", "Fine-tune, chạy ngay trên máy · không cần internet", GREEN_SOFT, RGBColor(0xBB, 0xF7, 0xD0)),
]
for x, title, sub, fill, border in lanes:
    box(s, x, 1.75, 5.85, 1.15, fill=fill, border=border, radius=0.1)
    tf = tbox(s, x + 0.22, 1.82, 5.4, 1.0, anchor=MSO_ANCHOR.MIDDLE)
    para(tf, [{"t": title, "b": True, "c": SLATE900, "s": 17}], first=True, space_after=2, line_spacing=1.0)
    para(tf, [{"t": sub, "c": SLATE600, "s": 12.5}], space_after=0, line_spacing=1.0)

modes = [
    ("local_first", "MẶC ĐỊNH TRONG CODE", "Offline trước; cloud chỉ sau khi evaluator cho phép.", True),
    ("local_only", "CHỈ OFFLINE", "Chặn tuyệt đối mọi lời gọi cloud.", False),
    ("cloud_fallback_disabled", "OFFLINE, KHÔNG DỰ PHÒNG", "Không có đường dự phòng sang cloud.", False),
    ("cloud_first", "BẢN DEMO ĐANG DÙNG", "Online trước; Qwen local khi cloud lỗi hoặc bị chặn.", True),
]
for i, (name, tag, desc, active) in enumerate(modes):
    x = 0.7 + i * 3.03
    box(s, x, 3.1, 2.8, 1.65, fill=WHITE if active else SLATE100,
        border=INDIGO if active else SLATE200, radius=0.08)
    tf = tbox(s, x + 0.16, 3.2, 2.5, 0.3)
    para(tf, [{"t": tag, "b": True, "c": INDIGO if active else SLATE500, "s": 9.5}], first=True, space_after=0)
    tf = tbox(s, x + 0.16, 3.5, 2.5, 0.42)
    para(tf, [{"t": name, "b": True, "c": SLATE900, "s": 14}], first=True, space_after=0, line_spacing=1.0)
    tf = tbox(s, x + 0.16, 3.94, 2.5, 0.72)
    para(tf, [{"t": desc, "c": SLATE600, "s": 11.5}], first=True, space_after=0, line_spacing=1.05)

tf = tbox(s, 0.7, 4.98, 11.9, 2.0)
bullets(tf, [
    ("Cloud fallback cần chính sách + xác nhận người dùng", " — chỉ khi chọn chế độ cho phép."),
    ("Đăng nhập JWT", " — tự đăng ký chỉ được vai trò học sinh; khoá tài khoản có hiệu lực ngay."),
    ("Dù chạy online hay offline", ", kết quả vẫn phải qua SymPy và bộ luật kiểm chứng."),
], size=14.5, gap=8)
notes(s, "Hệ thống có hai đường chạy. Đường online dùng Groq cloud — model gpt-oss-120b, dự phòng Gemini — nên cần internet. Đường offline dùng Qwen3-4B fine-tune chạy ngay trên máy, không cần internet. Trong code, mặc định là local_first: chạy offline trước, cloud chỉ sau khi evaluator cho phép. Chế độ local_only chặn tuyệt đối cloud. Bản em đang demo đặt cloud_first: gọi Groq trước, local Qwen là chốt cuối khi cloud lỗi. Dù chạy đường nào, kết quả vẫn phải qua SymPy và bộ luật kiểm chứng. Phần tài khoản dùng JWT. Tự đăng ký chỉ được vai trò học sinh. Khoá tài khoản có hiệu lực ngay.")

# =====================================================================
# SLIDE 11 — Demo
# =====================================================================
s = new_slide()
header(s, "Demo", "Ba phút trên hệ thống thật", 11)
tf = tbox(s, 8.6, 1.5, 4.0, 0.35)
para(tf, [{"t": "Ảnh dự phòng — dùng nếu demo lỗi", "c": SLATE400, "s": 11.5}], first=True, space_after=0, align=PP_ALIGN.RIGHT)
demo_imgs = [
    ("solve-steps.png", "Giải từng bước + đồ thị"),
    ("verification-checklist.png", "Tem kiểm chứng"),
    ("ocr-preview.png", "Đọc đề từ ảnh (OCR)"),
    ("exam-grader.png", "Chấm bài, chỉ bước mất điểm"),
    ("parameter-sandbox.png", "Thanh trượt tham số m"),
]
# hàng trên: 3 ảnh
for i in range(3):
    name, cap = demo_imgs[i]
    x = 0.7 + i * 4.075
    picture_fit(s, name, x, 1.9, 3.75, 2.05)
    tf = tbox(s, x, 3.98, 3.75, 0.32)
    para(tf, [{"t": cap, "c": SLATE600, "s": 11.5}], first=True, space_after=0, align=PP_ALIGN.CENTER)
# hàng dưới: 2 ảnh căn giữa
for i in range(3, 5):
    name, cap = demo_imgs[i]
    x = 2.75 + (i - 3) * 4.075
    picture_fit(s, name, x, 4.5, 3.75, 2.05)
    tf = tbox(s, x, 6.58, 3.75, 0.32)
    para(tf, [{"t": cap, "c": SLATE600, "s": 11.5}], first=True, space_after=0, align=PP_ALIGN.CENTER)
notes(s, "Chuẩn bị trước: chạy .\\start_all.ps1; mở sẵn http://127.0.0.1:5173; đăng nhập sẵn một tài khoản học sinh; tắt thông báo Windows; tăng cỡ chữ trình duyệt (Ctrl +) để người xem thấy rõ.\n\n"
      "Kịch bản 8 bước (~2 phút 45 giây):\n"
      "1. Vào / (trang chủ) — 'Đây là giao diện chính.' (10 giây)\n"
      "2. Vào /solve, nhập 2x² − 5x + 2 = 0, bấm Giải — 'Hệ thống giải và hiện từng bước.' (25 giây)\n"
      "3. Chỉ vào hộp 'Tem kiểm chứng toán học' và đồ thị — 'SymPy kiểm tra điều kiện xác định, nghiệm, từng bước biến đổi.' (20 giây)\n"
      "4. Bấm 'Giải thích bước này' — 'Học sinh hỏi lại ngay tại bước chưa hiểu.' (20 giây)\n"
      "5. Vào /solve, bấm chụp/tải ảnh đề — 'Có thể nhập đề bằng ảnh; AI đọc đề và cho sửa trước khi giải.' (25 giây)\n"
      "6. Vào /error-check, dán đề + bài làm có lỗi, bấm Chấm — 'Chấm thang 10, chỉ ra bước mất điểm.' (30 giây)\n"
      "7. Vào /studio, kéo thanh trượt tham số m — 'Toán không chỉ để giải mà còn để khám phá.' (20 giây)\n"
      "8. Vào /analytics hoặc /practice — 'Có luyện tập, XP và theo dõi tiến độ.' (15 giây)\n\n"
      "Nếu một bước quá 15 giây (model đang sinh), nói tiếp ý nghĩa của bước đó thay vì im lặng.\n"
      "Dự phòng: nếu app lỗi hoặc model không lên, chuyển ngay sang 5 ảnh trong slide này.\n"
      "Không demo: đăng ký tài khoản mới, trang admin, đổi cấu hình AI — dễ mất thời gian và lộ dữ liệu.")

# =====================================================================
# SLIDE 12 — Kết quả và bằng chứng
# =====================================================================
s = new_slide()
header(s, "Kết quả & bằng chứng", "Số liệu có báo cáo lưu trong repo", 12)
rows = [
    ("Hạng mục", "Kết quả", "Nơi lưu"),
    ("Constraint engine (math_constraints)", "Bắt 176/176 ca bẫy; 0 chấm oan/168 ca hợp lệ; p95 ≈ 8,8 ms", "reports/math_constraints/"),
    ("Retrieval (100 câu, 91 có nhãn)", "hit@1 95,6%; hit@4 98,9%; MRR 0,970", "data/evaluation/retrieval_report.json"),
    ("End-to-end (Groq gpt-oss-120b, 100 câu)", "99/100 đúng (1 câu bị cắt token)", "data/evaluation/rag_report.json"),
    ("Verifier SymPy (100 dự đoán)", "0 âm tính giả; 98/100 unverified (cố ý thận trọng)", "data/evaluation/verifier_report.json"),
    ("Kiểm thử (20/12/2026)", "1.644 test Python pass; 131 test frontend pass; tsc -b sạch", "data/evaluation/"),
]
tw = [3.55, 5.55, 2.83]
tbl_shape = s.shapes.add_table(len(rows), 3, Inches(0.7), Inches(1.8), Inches(sum(tw)), Inches(4.0))
tbl = tbl_shape.table
for i, w in enumerate(tw):
    tbl.columns[i].width = Inches(w)
tbl.rows[0].height = Inches(0.5)
for r in range(1, len(rows)):
    tbl.rows[r].height = Inches(0.66)
for r, row in enumerate(rows):
    for cidx, val in enumerate(row):
        cell = tbl.cell(r, cidx)
        cell.fill.solid()
        cell.fill.fore_color.rgb = INDIGO if r == 0 else (SLATE100 if r % 2 == 0 else WHITE)
        cell.margin_left = cell.margin_right = Inches(0.1)
        cell.margin_top = cell.margin_bottom = Inches(0.04)
        cell.vertical_anchor = MSO_ANCHOR.MIDDLE
        tf = cell.text_frame
        tf.word_wrap = True
        p = tf.paragraphs[0]
        p.space_after = Pt(0)
        run = p.add_run()
        run.text = val
        run.font.name = FONT
        run.font.size = Pt(13 if r == 0 else 12)
        run.font.bold = (r == 0) or (cidx == 1 and r > 0)
        run.font.color.rgb = WHITE if r == 0 else (SLATE900 if cidx == 1 else SLATE600)

box(s, 0.7, 6.1, 11.93, 0.62, fill=INDIGO_SOFT, border=RGBColor(0xC7, 0xD2, 0xFE), radius=0.15)
tf = tbox(s, 0.95, 6.1, 11.4, 0.62, anchor=MSO_ANCHOR.MIDDLE)
para(tf, [{"t": "Lưu ý: ", "b": True, "c": INDIGO, "s": 12.5},
          {"t": "99/100 là kết quả của model cloud Groq — không phải model local. Toàn bộ cách đo và phân tích câu sai nằm trong data/evaluation/.",
           "c": SLATE600, "s": 12.5}], first=True, space_after=0)
notes(s, "Toàn bộ số liệu có báo cáo lưu trong repo. Em dẫn hai số nổi bật: bộ luật toán bắt đủ 176 ca bẫy và không chấm oan câu nào; retrieval tìm đúng bài tương tự ở top 1 gần 96%. Nếu bị hỏi về độ chính xác model local: Model local 4B yếu hơn model cloud ở bài khó; hệ thống bù bằng công cụ SymPy, RAG và bước kiểm chứng, và chỉ chuyển cloud khi chính sách cho phép. Con số 99/100 là của model cloud Groq.")

# =====================================================================
# SLIDE 13 — Giới hạn và hướng phát triển
# =====================================================================
s = new_slide()
header(s, "Giới hạn & hướng phát triển", "Nói thẳng giới hạn — đó là điểm cộng", 13)
box(s, 0.7, 1.85, 5.9, 4.95, fill=SLATE100, border=SLATE200)
tf = tbox(s, 1.0, 2.0, 5.3, 0.4)
para(tf, [{"t": "GIỚI HẠN", "b": True, "c": RGBColor(0xB4, 0x53, 0x09), "s": 13}], first=True, space_after=0)
tf = tbox(s, 1.0, 2.45, 5.35, 4.15)
bullets(tf, [
    "Kho hình học còn ít (870/7.495 bài); bài chứng minh/Olympic chỉ nên xem là gợi ý.",
    "Verifier trả unverified cho nhiều bài đếm, bài chữ, hình học — cố ý thận trọng.",
    "Hình học không gian phức tạp chưa hỗ trợ.",
    "Chấm bài theo luật; nhận xét AI đang tắt mặc định.",
    "Model local 4B còn hạn chế với bài rất khó; cloud dùng free tier nên quota thay đổi.",
], size=14, gap=11)

box(s, 6.83, 1.85, 5.8, 4.95, fill=INDIGO_SOFT, border=RGBColor(0xC7, 0xD2, 0xFE))
tf = tbox(s, 7.13, 2.0, 5.2, 0.4)
para(tf, [{"t": "HƯỚNG PHÁT TRIỂN", "b": True, "c": INDIGO, "s": 13}], first=True, space_after=0)
tf = tbox(s, 7.13, 2.45, 5.25, 4.15)
bullets(tf, [
    "Mở rộng dữ liệu hình học.",
    "Nâng model local cho bài khó.",
    "Bản Android (đã có kế hoạch).",
    "Báo cáo tiến độ chi tiết hơn.",
], size=15, gap=14)
notes(s, "Nói thẳng giới hạn: kho hình học còn ít, verifier cố ý thận trọng, hình học không gian phức tạp chưa hỗ trợ, chấm bài theo luật, model local 4B còn hạn chế với bài rất khó. Hướng phát triển: mở rộng dữ liệu hình học, nâng model local, bản Android, báo cáo tiến độ chi tiết hơn.")

# =====================================================================
# SLIDE 14 — Kết luận và cảm ơn
# =====================================================================
s = new_slide()
bg(s, INDIGO_DARK)
box(s, 0, 0, W, 0.14, fill=INDIGO, shape=MSO_SHAPE.RECTANGLE)
c = box(s, 9.6, -1.2, 5.6, 5.6, fill=INDIGO_MID, shape=MSO_SHAPE.OVAL)
c.fill.transparency = 0.55
c2 = box(s, -1.8, 4.2, 4.6, 4.6, fill=VIOLET, shape=MSO_SHAPE.OVAL)
c2.fill.transparency = 0.6

tf = tbox(s, 0.9, 0.85, 8.0, 0.4)
para(tf, [{"t": "KẾT LUẬN", "b": True, "c": RGBColor(0xA5, 0xB4, 0xFC), "s": 14}], first=True, space_after=0)
concl = [
    ("Hệ thống hoàn chỉnh", " — giải toán, kiểm chứng, học tập, quản trị."),
    ("Điểm khác biệt:", " kiểm chứng tất định — kết luận toán do SymPy và bộ luật tính; AI chỉ diễn đạt."),
    ("Sẵn sàng chạy local", " — dữ liệu học sinh có thể ở lại máy."),
]
y = 1.45
for i, (lead, rest) in enumerate(concl):
    b = box(s, 0.9, y + 0.08, 0.44, 0.44, fill=INDIGO, shape=MSO_SHAPE.OVAL)
    tf = tbox(s, 0.9, y + 0.08, 0.44, 0.44, anchor=MSO_ANCHOR.MIDDLE)
    para(tf, [{"t": "✓", "b": True, "c": WHITE, "s": 15}], first=True, space_after=0, align=PP_ALIGN.CENTER)
    tf = tbox(s, 1.55, y, 9.3, 0.62, anchor=MSO_ANCHOR.MIDDLE)
    para(tf, [{"t": lead, "b": True, "c": WHITE, "s": 18}, {"t": rest, "c": RGBColor(0xC7, 0xD2, 0xFE), "s": 17}],
         first=True, space_after=0, line_spacing=1.05)
    y += 0.78

box(s, 0.9, 4.0, 11.2, 0.95, fill=RGBColor(0x43, 0x38, 0xCA), border=RGBColor(0x81, 0x8C, 0xF8), radius=0.12)
tf = tbox(s, 1.15, 4.0, 10.7, 0.95, anchor=MSO_ANCHOR.MIDDLE)
para(tf, [{"t": "“MathMind không chỉ trả lời — hệ thống kiểm chứng câu trả lời trước khi trả về.”",
           "b": True, "c": WHITE, "s": 18}], first=True, space_after=0)

tf = tbox(s, 0.9, 5.35, 10.0, 0.9)
para(tf, [{"t": "Cảm ơn quý thầy cô và các bạn đã lắng nghe!", "b": True, "c": WHITE, "s": 26}], first=True, space_after=4)
para(tf, [{"t": "Em sẵn sàng nhận câu hỏi.", "c": RGBColor(0xC7, 0xD2, 0xFE), "s": 17}], space_after=0)
notes(s, "Nhắc lại thông điệp chốt: MathMind không chỉ trả lời — hệ thống kiểm chứng câu trả lời trước khi trả về. Cảm ơn và mời câu hỏi.")

OUT.parent.mkdir(parents=True, exist_ok=True)
try:
    prs.save(str(OUT))
except PermissionError:
    alt = OUT.with_name(OUT.stem + ".new.pptx")
    prs.save(str(alt))
    print(f"File {OUT.name} đang mở trong PowerPoint. Đã lưu bản mới vào {alt}. Đóng PowerPoint rồi chạy lại script.")
else:
    print(f"Đã tạo {OUT} ({len(prs.slides.__iter__.__self__._sldIdLst)} slide)")
