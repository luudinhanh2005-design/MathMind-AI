"""OCR/vision cho đề toán từ ảnh.

Provider hỗ trợ:
- easyocr  : OCR chữ Việt + Anh (phù hợp đề in/screenshot), chạy CPU
- pix2text : OCR công thức toán -> LaTeX (local)
- vision model qua router (ollama/openrouter/...)

Cấu hình: VISION_PROVIDER có thể là 1 hoặc nhiều provider, phân tách bằng dấu phẩy.
Ví dụ: VISION_PROVIDER=easyocr,pix2text,ollama
"""

from __future__ import annotations

import base64
import logging
import mimetypes
import os
import re
import threading
import time
from pathlib import Path

import router
from config import (
    VISION_ENABLED,
    VISION_MAX_IMAGE_BYTES,
    VISION_MODEL,
    VISION_MODELS,
    VISION_PROVIDER,
)
from prompts import build_vision_messages

_PIX2TEXT = None
_EASYOCR_READER = None
_EASYOCR_LOCK = threading.Lock()

logger = logging.getLogger(__name__)

ALLOWED_MIME = {
    "image/png",
    "image/jpeg",
    "image/jpg",
    "image/webp",
    "image/gif",
}


class VisionError(RuntimeError):
    """Không đọc được ảnh hoặc không có OCR/vision provider khả dụng."""


def _open_exif_rgb(path: str | Path):
    """Mở ảnh và xoay đúng chiều theo EXIF (quan trọng với ảnh chụp giấy bằng điện thoại)."""
    from PIL import Image, ImageOps

    img = Image.open(path)
    img = ImageOps.exif_transpose(img)
    return img.convert("RGB")


def image_to_data_url(path: str | Path) -> str:
    image_path = Path(path)
    if not image_path.exists():
        raise VisionError(f"Không thấy ảnh: {image_path}")
    size = image_path.stat().st_size
    if size == 0:
        raise VisionError("Ảnh rỗng")
    if size > VISION_MAX_IMAGE_BYTES:
        raise VisionError(
            f"Ảnh quá lớn ({size / 1024 / 1024:.1f} MB); "
            f"giới hạn {VISION_MAX_IMAGE_BYTES / 1024 / 1024:.0f} MB"
        )

    mime, _ = mimetypes.guess_type(str(image_path))
    if mime not in ALLOWED_MIME:
        raise VisionError(
            f"Định dạng ảnh chưa hỗ trợ: {mime or 'không rõ'}. "
            "Dùng PNG, JPG, WEBP hoặc GIF."
        )

    raw_bytes = image_path.read_bytes()
    # Nếu ảnh có EXIF orientation khác 1 (chụp dọc/ngang trên điện thoại), xoay lại trước khi gửi VLM.
    if mime in {"image/jpeg", "image/jpg", "image/webp", "image/png"}:
        try:
            import io
            from PIL import Image, ImageOps

            with Image.open(io.BytesIO(raw_bytes)) as img:
                exif = img.getexif()
                orientation = exif.get(274, 1) if exif else 1
                if orientation != 1:
                    transposed = ImageOps.exif_transpose(img).convert("RGB")
                    buf = io.BytesIO()
                    transposed.save(buf, format="PNG")
                    raw_bytes = buf.getvalue()
                    mime = "image/png"
        except Exception:
            pass

    payload = base64.b64encode(raw_bytes).decode("ascii")
    return f"data:{mime};base64,{payload}"


# Ngưỡng độ sáng của "nền tối" khi ước lượng nền cục bộ.
_DARK_BG_LUMA = 90


def _flatten_background(img):
    """Đưa ảnh về "chữ tối trên nền trắng" theo từng vùng mà không làm hỏng nét chữ.

    Dùng median theo vùng (thay vì resize bilinear làm lẫn chữ trắng vào nền) để
    ảnh nền tối hoặc trang trắng dán kèm khối nền tối đều cho ra nét chữ liền mạch.
    """
    import numpy as np
    from PIL import Image, ImageFilter

    arr = np.asarray(img).astype(np.float32)
    height, width = arr.shape[:2]
    darkest = arr.min(axis=2)
    brightest = arr.max(axis=2)

    # Nếu phần lớn ảnh là nền tối (vd: dark mode screenshot) -> đảo trực tiếp, không cắt mask cục bộ.
    if float(np.median(brightest)) < _DARK_BG_LUMA:
        return Image.fromarray(np.clip(255.0 - brightest, 0, 255).astype(np.uint8), mode="L")

    # Ước lượng nền bằng bản thu nhỏ + MedianFilter để chữ trắng không lọt vào mặt nạ nền.
    small_h = min(64, max(12, height // 8))
    small_w = max(12, int(width * small_h / max(1, height)))
    small = img.resize((small_w, small_h), Image.BILINEAR).filter(
        ImageFilter.MedianFilter(size=7)
    )
    background = np.asarray(
        small.resize((width, height), Image.BILINEAR)
    ).astype(np.float32)

    dark_mask = background.max(axis=2) < _DARK_BG_LUMA
    gray = np.where(dark_mask, 255.0 - brightest, darkest)
    return Image.fromarray(np.clip(gray, 0, 255).astype(np.uint8), mode="L")


def _estimate_skew(img) -> float:
    """Ước lượng góc nghiêng nhỏ (độ) bằng projection profile."""
    import numpy as np
    from PIL import Image

    small = img.copy()
    if max(small.size) > 600:
        scale = 600 / max(small.size)
        small = small.resize(
            (max(1, int(small.width * scale)), max(1, int(small.height * scale))),
            Image.BILINEAR,
        )
    ink = (np.asarray(small, dtype=np.float32) < 128).sum()
    if ink < 50:
        return 0.0

    best_angle, best_score = 0.0, -1.0
    for angle in (-3.0, -2.0, -1.5, -1.0, -0.5, 0.0, 0.5, 1.0, 1.5, 2.0, 3.0):
        rotated = small.rotate(angle, resample=Image.BILINEAR, fillcolor=255)
        rows = (np.asarray(rotated, dtype=np.float32) < 128).sum(axis=1)
        score = float(np.var(rows.astype(np.float32)))
        if score > best_score:
            best_angle, best_score = angle, score
    return best_angle


def _preprocess_image_for_ocr(path: str | Path):
    """Tiền xử lý nhẹ: xoay EXIF, phẳng nền về chữ tối/nền trắng, thêm viền trắng.

    Tránh phóng to quá mức hoặc UnsharpMask mạnh vì sẽ làm vỡ dấu tiếng Việt.
    Trả về PIL.Image (chế độ "L" — ảnh xám).
    """
    from PIL import Image, ImageOps

    img = _open_exif_rgb(path)
    img = _flatten_background(img)

    # Ảnh chụp nghiêng: xoay thẳng lại để dòng chữ/ma trận nằm ngang.
    angle = _estimate_skew(img)
    if abs(angle) >= 0.7:
        img = img.rotate(angle, resample=Image.BICUBIC, fillcolor=255)

    w, h = img.size
    # Chỉ phóng to nhẹ khi ảnh thực sự quá nhỏ (< 140px) để không làm nhòe nét chữ screenshot.
    min_side = min(w, h)
    if min_side < 140:
        scale = min(2.0, 180 / float(max(1, min_side)))
        img = img.resize(
            (max(1, int(w * scale)), max(1, int(h * scale))),
            Image.LANCZOS,
        )

    w, h = img.size
    # Giới hạn cạnh lớn để tránh chậm
    if max(w, h) > 1600:
        scale = 1600 / float(max(w, h))
        img = img.resize(
            (max(1, int(w * scale)), max(1, int(h * scale))),
            Image.LANCZOS,
        )

    img = ImageOps.autocontrast(img, cutoff=1)
    # Thêm viền trắng để OCR không bỏ sót ký tự sát mép ảnh (như dấu `{` hoặc dấu sắc/nặng).
    return ImageOps.expand(img, border=16, fill=255)


# ---------------------------------------------------------------------------
# Làm sạch output OCR (bỏ LaTeX/markdown thừa, giữ nội dung dễ đọc)
# ---------------------------------------------------------------------------
_WRAP_COMMANDS = (
    "mathbf|boldsymbol|bm|pmb|textbf|textit|mathrm|mathit|mathsf|mathtt|"
    "text|operatorname|overrightarrow|overline|underline|bar|hat|tilde|vec"
)

_LATEX_SYMBOLS = {
    r"\leq": "≤",
    r"\geq": "≥",
    r"\neq": "≠",
    r"\le": "≤",
    r"\ge": "≥",
    r"\ne": "≠",
    r"\approx": "≈",
    r"\times": "×",
    r"\div": "÷",
    r"\cdot": "·",
    r"\pm": "±",
    r"\mp": "∓",
    r"\infty": "∞",
    r"\alpha": "α",
    r"\beta": "β",
    r"\gamma": "γ",
    r"\delta": "δ",
    r"\theta": "θ",
    r"\lambda": "λ",
    r"\mu": "μ",
    r"\sigma": "σ",
    r"\Delta": "Δ",
    r"\Omega": "Ω",
    r"\angle": "∠",
    r"\perp": "⊥",
    r"\parallel": "∥",
    r"\notin": "∉",
    r"\in": "∈",
    r"\cup": "∪",
    r"\cap": "∩",
    r"\emptyset": "∅",
    r"\rightarrow": "→",
    r"\Rightarrow": "⇒",
    r"\Leftrightarrow": "⇔",
    r"\to": "→",
    r"\forall": "∀",
    r"\exists": "∃",
    r"\sum": "∑",
    r"\prod": "∏",
    r"\int": "∫",
    r"\circ": "°",
    r"\pi": "π",
}


_MATH_ENV_RE = re.compile(
    r"\\begin\{(pmatrix|bmatrix|vmatrix|matrix|array|cases|aligned|align\*?)\}"
    r".*?\\end\{\1\}",
    re.S,
)

# Phân số / căn: giữ nguyên LaTeX để hiển thị đúng như ảnh (KaTeX render).
_FRAC_RE = re.compile(r"\\frac\s*\{[^{}]*\}\s*\{[^{}]*\}")
_SQRT_RE = re.compile(r"\\sqrt\s*(?:\[[^\]]*\])?\s*\{[^{}]*\}")


def _tidy_math_env(block: str) -> str:
    """Chuẩn hoá khối LaTeX (cases, pmatrix...) nhưng KHÔNG phá cấu trúc."""
    text = str(block).strip()
    # Pix2Text thường xuất `\` đơn + khoảng trắng giữa các dòng thay vì `\\`
    text = re.sub(r"(?<!\\)\\(?=\s)", r"\\\\", text)
    # Gộp nhiều khoảng trắng quanh `\\` và `&`
    text = re.sub(r"\s*\\\\\s*", r" \\\\ ", text)
    text = re.sub(r"[ \t]*\n[ \t]*", " ", text)
    text = re.sub(r"\s*&\s*", " & ", text)
    # Bỏ `\\` dư ngay trước `\end{...}`
    text = re.sub(r"\s*\\\\\s*(?=\\end\{)", " ", text)
    # Gỡ cặp `{...}` dư bao trọn một nhánh trong cases/aligned (vd: `{2 x+y=5}` -> `2 x+y=5`)
    text = re.sub(
        r"(\\(?:begin|cases|aligned|align\*?)[^}]*\}|\s*\\\\\s*|\s*&\s*)\s*\{([^{}]+)\}(?=\s*(?:\\\\|\\end\{|&|$))",
        r"\1 \2",
        text,
    )
    # Nối hệ số và biến bị tách trong công thức (`2 x` -> `2x`, giữ nguyên `\frac`, `2 cm`)
    text = re.sub(r"(?<=\d)\s+(?=[A-Za-z](?:[\s+\-*=^_<>)\\&]|$))", "", text)
    text = re.sub(r"[ \t]{2,}", " ", text)
    return text.strip()


_INLINE_DOLLAR_RE = re.compile(r"\$\$[\s\S]*?\$\$|\$[^$\n]+\$")


def _clean_ocr_text(text: str) -> str:
    """Chuẩn hoá text OCR nhưng giữ nguyên LaTeX ($...$, \\cases, \\frac, \\sqrt)."""
    if not text:
        return ""
    s = str(text)

    # 1) Bảo vệ khối LaTeX có cấu trúc (ma trận, hệ phương trình, phân số, $...$)
    placeholders: list[str] = []

    def _stash(match: re.Match) -> str:
        placeholders.append(match.group(0))
        return f"\x00M{len(placeholders) - 1}\x00"

    for pattern in (_MATH_ENV_RE, _INLINE_DOLLAR_RE, _FRAC_RE, _SQRT_RE):
        s = pattern.sub(_stash, s)

    # markdown bold/italic
    s = s.replace("**", "").replace("__", "")

    # bỏ $ lẻ nếu có
    s = s.replace("$", "")

    # \frac{a}{b} -> (a)/(b)
    for _ in range(12):
        new = re.sub(
            r"\\frac\s*\{([^{}]*)\}\s*\{([^{}]*)\}",
            lambda m: f"({m.group(1)})/({m.group(2)})",
            s,
        )
        if new == s:
            break
        s = new

    # \sqrt{a} -> sqrt(a)
    s = re.sub(r"\\sqrt\s*\{([^{}]*)\}", r"sqrt(\1)", s)
    s = re.sub(r"\\sqrt\s*\[([^\]]*)\]\s*\{([^{}]*)\}", r"root(\2, \1)", s)

    # bỏ các lệnh định dạng, giữ nội dung bên trong
    wrap_re = re.compile(r"\\(" + _WRAP_COMMANDS + r")\s*\{([^{}]*)\}")
    for _ in range(12):
        new = wrap_re.sub(r"\2", s)
        if new == s:
            break
        s = new
    # lệnh còn sót không có ngoặc
    s = re.sub(r"\\(" + _WRAP_COMMANDS + r")\b\s*", "", s)

    # ký hiệu LaTeX phổ biến (lệnh dài thay trước)
    for cmd in sorted(_LATEX_SYMBOLS, key=len, reverse=True):
        s = re.sub(re.escape(cmd) + r"(?![A-Za-z])", _LATEX_SYMBOLS[cmd], s)

    # mũ / chỉ số: x^{2} -> x^2, a_{n} -> a_n
    s = re.sub(r"\^\s*\{([^{}]*)\}", r"^\1", s)
    s = re.sub(r"_\s*\{([^{}]*)\}", r"_\1", s)

    # khoảng cách LaTeX
    s = re.sub(r"\\[,;:!]", " ", s)
    s = s.replace("\\left", "").replace("\\right", "")

    # lệnh LaTeX còn sót: bỏ dấu backslash
    s = re.sub(r"\\([A-Za-z]+)", r"\1", s)

    # bỏ ngoặc nhóm còn lại
    s = s.replace("{", "").replace("}", "")

    # chỉ số trên Unicode (x², a³...) -> x^2 để solver hiểu
    superscripts = str.maketrans("⁰¹²³⁴⁵⁶⁷⁸⁹", "0123456789")
    if any(ch in s for ch in "⁰¹²³⁴⁵⁶⁷⁸⁹"):
        s = re.sub(
            r"([⁰¹²³⁴⁵⁶⁷⁸⁹]+)",
            lambda m: "^" + m.group(1).translate(superscripts),
            s,
        )

    # OCR hay đọc x² thành "x?", "x?_", "x? _"
    s = re.sub(
        r"(?<![A-Za-zÀ-ỹ])([A-Za-z])\?\s*_?\s*(?=[-+*/=),.;]|$)",
        r"\1^2",
        s,
    )
    # OCR đọc x² thành "x2" (không có dấu mũ) -> x^2
    s = re.sub(
        r"(?<![A-Za-z])([A-Za-z])([23])(?=[\s+\-*=),.;]|$)",
        r"\1^\2",
        s,
    )

    # OCR đọc dấu trừ thành gạch dưới giữa hai toán hạng: "x^2 _ 4x" -> "x^2 - 4x"
    s = re.sub(r"\s_\s", " - ", s)

    # ký hiệu toán dạng chữ
    s = re.sub(r"√\s*\(([^)]+)\)", r"sqrt(\1)", s)
    s = re.sub(r"√\s*([0-9A-Za-z]+)", r"sqrt(\1)", s)
    s = s.replace("√", "sqrt")
    s = s.replace("−", "-").replace("–", "-")

    # chuẩn hoá khoảng trắng
    s = s.replace("\u00a0", " ")
    s = re.sub(r"[ \t]+", " ", s)
    s = re.sub(r" *\n *", "\n", s)
    s = re.sub(r"\n{3,}", "\n\n", s)
    s = re.sub(r"\s+([.,;:!?])", r"\1", s)
    s = re.sub(r"([.,;:!?])(?=[A-Za-zÀ-ỹ0-9])", r"\1 ", s)
    # tách số/ký hiệu khỏi chữ tiếng Việt dính liền: "2đạt" -> "2 đạt"
    _vi = "À-ÖØ-öø-ỹĐđ"
    s = re.sub(rf"(?<=[0-9)\]}}])(?=[{_vi}])", " ", s)
    s = re.sub(rf"(?<=[{_vi}])(?=[0-9])", " ", s)
    s = re.sub(r"(?<![<>=!])\s*=\s*(?!=)", " = ", s)
    s = re.sub(r" {2,}", " ", s)

    # "Hàm sốy = ..." -> "Hàm số y = ..."
    s = re.sub(r"(?<=số)(?=[xyf]\s*(?:[-+*/=)]|$))", " ", s)

    s = _fix_option_labels(s)

    # 2) Khôi phục khối toán đã bảo vệ (giữ nguyên LaTeX để hiển thị đúng)
    for index, block in enumerate(placeholders):
        restored = _tidy_math_env(block) if _MATH_ENV_RE.match(block) else block.strip()
        s = s.replace(f"\x00M{index}\x00", restored)

    return s.strip()


_OPTION_LETTERS = "ABCDEFGH"


def _fix_option_labels(text: str) -> str:
    """Sửa nhãn đáp án bị OCR đọc sai (ví dụ G -> C) và thêm dấu chấm.

    Chỉ chạy khi ảnh thực sự có danh sách đáp án ``A.`` + ``B.``. Bắt buộc có
    dấu chấm/ngoặc sau chữ cái để không "đá" nhầm ``A =`` của ma trận.
    """
    if not re.search(r"(?m)^\s*B\s*[.)]\s", text):
        return text
    if not re.search(r"(?m)^\s*A\s*[.)]\s", text):
        return text

    lines = text.split("\n")
    expected = 0
    started = False
    for idx, line in enumerate(lines):
        if "\\begin{" in line or "&" in line or "\\\\" in line:
            # dòng ma trận, không phải đáp án
            continue
        match = re.match(r"^([A-H])\s*[.)]\s+(\S.*)$", line)
        if not match:
            continue
        letter = match.group(1)
        rest = match.group(2)
        if not started:
            if letter != "A":
                continue
            started = True
        if expected >= len(_OPTION_LETTERS):
            break
        if not re.search(r"[0-9=]", rest):
            continue

        labels = re.findall(r"(?:^|(?<=\s))([A-H])[.)]?\s", line)
        if len(labels) > 1:
            # nhiều đáp án nằm cùng một dòng: chỉ chuẩn hoá X -> x
            lines[idx] = re.sub(r"\bX\b(?=\s*=)", "x", line)
            expected += len(labels)
            continue

        # biến X viết hoa trong đáp án -> x
        body = re.sub(r"\bX\b(?=\s*=)", "x", rest)
        lines[idx] = f"{_OPTION_LETTERS[expected]}. {body}"
        expected += 1
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# EasyOCR: chữ Việt + Anh
# ---------------------------------------------------------------------------
def _get_easyocr():
    global _EASYOCR_READER
    if _EASYOCR_READER is not None:
        return _EASYOCR_READER
    with _EASYOCR_LOCK:
        if _EASYOCR_READER is not None:
            return _EASYOCR_READER
        try:
            import easyocr  # type: ignore
        except Exception as e:  # noqa: BLE001
            raise VisionError(
                "Chưa cài EasyOCR. Cài bằng: pip install easyocr"
            ) from e
        _EASYOCR_READER = easyocr.Reader(["vi", "en"], gpu=False, verbose=False)
    return _EASYOCR_READER


def _is_meta_device_error(error: Exception) -> bool:
    return "device meta" in str(error).lower()


def warmup() -> None:
    """Nạp sẵn model OCR lúc khởi động.

    Tránh race với luồng warmup RAG/``accelerate``: khi chạy song song, torch có
    thể tạo tham số EasyOCR trên "meta device" và mọi lần đọc ảnh đều lỗi.
    """
    providers = _parse_providers(None)
    if "easyocr" not in providers:
        return
    try:
        _get_easyocr()
        logger.info("EasyOCR đã sẵn sàng")
    except Exception as error:  # noqa: BLE001
        logger.warning("Không nạp trước được EasyOCR: %s", error)


_NUMBER_RE = re.compile(r"^-?\d+(?:[.,]\d+)?$")


def _normalize_number(token: str) -> str | None:
    """Chuẩn hoá một ô số OCR (``~2`` -> ``-2``); None nếu không phải số."""
    text = str(token or "").strip()
    text = (
        text.replace("−", "-")
        .replace("–", "-")
        .replace("—", "-")
        .replace("~", "-")
        .replace("_", "-")
    )
    text = text.replace(" ", "")
    if not _NUMBER_RE.match(text):
        return None
    return text.replace(",", ".")


def _easyocr_items(results: list) -> list[dict]:
    """Chuyển kết quả EasyOCR thành item có toạ độ đầy đủ."""
    items = []
    for entry in results or []:
        try:
            bbox, text, conf = entry[0], entry[1], float(entry[2])
        except Exception:
            continue
        text = str(text or "").strip()
        if not text or conf < 0.2:
            continue
        xs = [float(point[0]) for point in bbox]
        ys = [float(point[1]) for point in bbox]
        items.append(
            {
                "x0": min(xs),
                "x1": max(xs),
                "y0": min(ys),
                "y1": max(ys),
                "cx": (min(xs) + max(xs)) / 2,
                "cy": (min(ys) + max(ys)) / 2,
                "w": max(1.0, max(xs) - min(xs)),
                "h": max(1.0, max(ys) - min(ys)),
                "text": text,
                "conf": conf,
            }
        )
    return items


def _median(values: list[float]) -> float:
    ordered = sorted(values)
    return ordered[len(ordered) // 2] if ordered else 1.0


def _cluster_rows(items: list[dict]) -> list[dict]:
    """Gom item theo dòng (toạ độ y), sắp xếp trên -> dưới, trái -> phải."""
    if not items:
        return []
    tolerance = max(8.0, _median([item["h"] for item in items]) * 0.6)
    rows: list[dict] = []
    for item in sorted(items, key=lambda i: (i["cy"], i["x0"])):
        for row in rows:
            if abs(row["y"] - item["cy"]) <= tolerance:
                row["items"].append(item)
                row["y"] = sum(i["cy"] for i in row["items"]) / len(row["items"])
                break
        else:
            rows.append({"y": item["cy"], "items": [item]})
    rows.sort(key=lambda row: row["y"])
    for row in rows:
        row["items"].sort(key=lambda item: item["x0"])
    return rows


def _numeric_grid(items: list[dict], require_numbers: bool = True) -> dict | None:
    """Tìm khối phần tử xếp thành lưới: >=2 dòng, >=2 cột thẳng hàng."""
    rows = _cluster_rows(items)
    best: dict | None = None
    for start in range(len(rows)):
        for end in range(start + 1, len(rows)):
            block = rows[start : end + 1]
            cells: list[list[dict]] = []
            for row in block:
                values = [
                    item
                    for item in row["items"]
                    if not require_numbers
                    or _normalize_number(item["text"]) is not None
                ]
                if len(values) < 2:
                    cells = []
                    break
                cells.append(values)
            if not cells or len({len(row) for row in cells}) != 1:
                continue
            ncols = len(cells[0])
            tolerance = max(10.0, _median([item["w"] for row in cells for item in row]) * 0.9)
            aligned = True
            for col in range(ncols):
                centers = [row[col]["cx"] for row in cells]
                if max(centers) - min(centers) > tolerance:
                    aligned = False
                    break
            if not aligned:
                continue
            score = len(cells) * ncols
            if best is None or score > best["score"]:
                best = {"score": score, "rows": block, "cells": cells}
    return best


def _find_matrix_regions(image) -> list[dict]:
    """Dò vùng ma trận trực tiếp trên ảnh bằng connected components.

    Không dựa vào OCR để phát hiện: OCR hay bỏ sót gần hết số trong ma trận
    (nhất là số sát dấu ngoặc). Ở đây gom các ký tự cùng cỡ rồi tìm lưới
    dòng/cột thẳng hàng.
    """
    try:
        import cv2  # type: ignore
        import numpy as np  # type: ignore
    except Exception:  # noqa: BLE001
        return []

    arr = np.asarray(image.convert("L"))
    height = arr.shape[0]
    _, binary = cv2.threshold(
        arr, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU
    )
    # Nối dấu trừ với chữ số đứng sau để "-2" thành một khối duy nhất.
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (5, 3))
    merged = cv2.dilate(binary, kernel, iterations=1)
    count, _, stats, _ = cv2.connectedComponentsWithStats(merged, connectivity=8)

    glyphs: list[dict] = []
    for index in range(1, count):
        x, y, w, h, _area = stats[index]
        if h < height * 0.02 or h > height * 0.22:
            continue
        if w > h * 3.5 or w < h * 0.1:
            continue
        glyphs.append(
            {
                "x0": float(x),
                "x1": float(x + w),
                "y0": float(y),
                "y1": float(y + h),
                "cx": float(x) + w / 2,
                "cy": float(y) + h / 2,
                "w": float(w),
                "h": float(h),
            }
        )
    if len(glyphs) < 4:
        return []

    median_h = _median([glyph["h"] for glyph in glyphs])
    # Bỏ gạch ngang/kẻ bảng (thấp hơn hẳn ký tự).
    glyphs = [glyph for glyph in glyphs if glyph["h"] >= median_h * 0.5]
    if len(glyphs) < 4:
        return []

    regions: list[dict] = []
    used: set[int] = set()
    for _ in range(3):
        candidates = [glyph for glyph in glyphs if id(glyph) not in used]
        found = _numeric_grid(candidates, require_numbers=False)
        if not found:
            break
        flat = [glyph for row in found["cells"] for glyph in row]
        x0 = min(glyph["x0"] for glyph in flat)
        y0 = min(glyph["y0"] for glyph in flat)
        x1 = max(glyph["x1"] for glyph in flat)
        y1 = max(glyph["y1"] for glyph in flat)
        regions.append(
            {
                "bbox": (x0, y0, x1, y1),
                "rows": len(found["cells"]),
                "cols": len(found["cells"][0]),
                "center_y": (y0 + y1) / 2,
            }
        )
        used.update(id(glyph) for glyph in flat)
    return regions


def _band_runs(flags: list[bool], min_len: int) -> list[tuple[int, int]]:
    """Các dải liên tiếp có ink (dùng cho projection profile)."""
    runs: list[tuple[int, int]] = []
    start: int | None = None
    for index, flag in enumerate(flags):
        if flag and start is None:
            start = index
        elif not flag and start is not None:
            runs.append((start, index - 1))
            start = None
    if start is not None:
        runs.append((start, len(flags) - 1))
    return [(s, e) for s, e in runs if e - s + 1 >= min_len]


def _merge_runs(
    runs: list[tuple[int, int]], max_gap: int
) -> list[tuple[int, int]]:
    """Gộp các dải sát nhau (dấu trừ nằm rời khỏi chữ số)."""
    if not runs:
        return []
    merged = [runs[0]]
    for start, end in runs[1:]:
        last_start, last_end = merged[-1]
        if start - last_end - 1 <= max_gap:
            merged[-1] = (last_start, end)
        else:
            merged.append((start, end))
    return merged


def _find_bracket_regions(image) -> list[dict]:
    """Tìm vùng nằm giữa hai dấu ngoặc lớn (ma trận, định thức)."""
    try:
        import cv2  # type: ignore
        import numpy as np  # type: ignore
    except Exception:  # noqa: BLE001
        return []

    arr = np.asarray(image.convert("L"))
    height, width = arr.shape
    _, binary = cv2.threshold(
        arr, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU
    )
    count, _, stats, _ = cv2.connectedComponentsWithStats(binary, connectivity=8)

    pieces: list[dict] = []
    for index in range(1, count):
        x, y, w, h, _area = stats[index]
        # Ngoặc lớn: cao hơn hẳn chữ thường và rất mảnh.
        if h < height * 0.1:
            continue
        if w > max(10, h * 0.4):
            continue
        pieces.append({"x0": float(x), "x1": float(x + w), "y0": float(y), "y1": float(y + h)})
    if len(pieces) < 2:
        return []

    # Gom các mảnh rời của cùng một dấu ngoặc theo trục x.
    pieces.sort(key=lambda piece: piece["x0"])
    groups: list[dict] = []
    for piece in pieces:
        for group in groups:
            if abs(group["x0"] - piece["x0"]) <= max(8.0, (group["y1"] - group["y0"]) * 0.3):
                group["x0"] = min(group["x0"], piece["x0"])
                group["x1"] = max(group["x1"], piece["x1"])
                group["y0"] = min(group["y0"], piece["y0"])
                group["y1"] = max(group["y1"], piece["y1"])
                break
        else:
            groups.append(dict(piece))

    groups = [group for group in groups if group["y1"] - group["y0"] >= height * 0.25]
    if len(groups) < 2:
        return []
    groups.sort(key=lambda group: group["x0"])

    regions: list[dict] = []
    for left, right in zip(groups, groups[1:]):
        if right["x0"] <= left["x1"]:
            continue
        overlap = min(left["y1"], right["y1"]) - max(left["y0"], right["y0"])
        if overlap < 0.4 * min(left["y1"] - left["y0"], right["y1"] - right["y0"]):
            continue
        bbox = (
            left["x1"] + 1,
            max(left["y0"], right["y0"]),
            right["x0"] - 1,
            min(left["y1"], right["y1"]),
        )
        if bbox[2] - bbox[0] < 20 or bbox[3] - bbox[1] < 20:
            continue
        regions.append({"bbox": bbox, "center_y": (bbox[1] + bbox[3]) / 2})
    return regions


def _grid_from_region(image, bbox) -> tuple[list[list[str]] | None, float]:
    """Dựng lưới số trong vùng giữa hai ngoặc.

    Crop vùng giữa ngoặc, phóng to, OCR toàn vùng, rồi gom các token số thành
    lưới theo toạ độ (hàng/cột). OCR toàn vùng ổn định hơn OCR từng ô riêng lẻ
    (bộ dò không tách được ký tự đứng lẻ).
    """
    try:
        import cv2  # type: ignore
        import numpy as np  # type: ignore
        from PIL import Image, ImageFilter, ImageOps
    except Exception:  # noqa: BLE001
        return None, 0.0

    x0, y0, x1, y1 = [int(round(value)) for value in bbox]
    x0 = max(0, x0)
    y0 = max(0, y0)
    x1 = min(image.width, x1)
    y1 = min(image.height, y1)
    if x1 - x0 < 20 or y1 - y0 < 20:
        return None, 0.0

    crop = image.crop((x0, y0, x1, y1)).convert("L")
    arr = np.asarray(crop)
    _, binary = cv2.threshold(
        arr, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU
    )
    mask = binary > 0
    height, width = mask.shape

    row_runs = _band_runs(
        (mask.sum(axis=1) > max(2, width * 0.01)).tolist(), max(3, int(height * 0.03))
    )
    col_runs = _band_runs(
        (mask.sum(axis=0) > max(2, height * 0.01)).tolist(), max(2, int(width * 0.01))
    )
    row_runs = _merge_runs(row_runs, max(3, int(height * 0.02)))
    col_runs = _merge_runs(col_runs, max(3, int(width * 0.02)))
    row_runs = [run for run in row_runs if run[1] - run[0] <= height * 0.7]
    col_runs = [run for run in col_runs if run[1] - run[0] <= width * 0.7]

    if not (2 <= len(row_runs) <= 8 and 2 <= len(col_runs) <= 8):
        return None, 0.0

    total_cells = len(row_runs) * len(col_runs)

    # Phóng to vùng ma trận để bộ dò đọc rõ từng chữ số.
    scale = min(5.0, max(3.0, 1600.0 / max(crop.size)))
    big = crop.resize(
        (int(crop.width * scale), int(crop.height * scale)), Image.LANCZOS
    )
    big = ImageOps.autocontrast(big, cutoff=1)
    big = big.filter(ImageFilter.UnsharpMask(radius=2, percent=150, threshold=2))

    try:
        results = _get_easyocr().readtext(
            np.array(big), detail=1, paragraph=False, allowlist="0123456789-.,"
        )
    except Exception as error:  # noqa: BLE001
        logger.warning("OCR vùng ma trận thất bại: %s", error)
        return None, 0.0

    items = _easyocr_items(results)
    # Bỏ box cao bất thường (dấu ngoặc lớn còn sót, gạch kẻ bảng).
    if items:
        limit = _median([item["h"] for item in items]) * 2.2
        items = [item for item in items if item["h"] <= limit]
    if not items:
        return None, 0.0

    rows = _cluster_rows(items)
    if len(rows) != len(row_runs):
        return None, len(items) / total_cells

    # Gán từng số vào ô theo cột gần nhất (cho phép một số ô bị bỏ lỡ).
    col_centers = [(c0 + c1) / 2 for c0, c1 in col_runs]
    grid: list[list[str]] = []
    for row in rows:
        values = [
            item
            for item in row["items"]
            if _normalize_number(item["text"]) is not None
        ]
        values.sort(key=lambda item: item["cx"])
        row_values = ["?"] * len(col_runs)
        for item in values:
            cx = item["cx"]
            col_index = min(
                range(len(col_runs)), key=lambda i: abs(col_centers[i] - cx)
            )
            row_values[col_index] = _normalize_number(item["text"]) or "?"
        grid.append(row_values)

    numeric = sum(1 for row in grid for cell in row if cell != "?")
    ratio = numeric / total_cells if total_cells else 0.0
    if ratio < 0.5:
        return None, ratio
    return grid, ratio


def _matrix_latex(grid: list[list[str]]) -> str:
    rows = [" & ".join(str(cell) for cell in row) for row in grid]
    return "\\begin{pmatrix} " + " \\\\ ".join(rows) + " \\end{pmatrix}"


def _reread_matrix_cells(
    image, bbox: tuple[float, float, float, float], rows_count: int, cols_count: int
) -> list[list[str]] | None:
    """Crop riêng vùng ma trận, phóng to rồi OCR lại để lấy đúng từng ô số.

    OCR cả ảnh hay đọc sai số sát dấu ngoặc (0 -> "=", "-1" -> "11").
    """
    import numpy as np  # type: ignore
    from PIL import Image, ImageFilter, ImageOps

    x0, y0, x1, y1 = bbox
    pad_x = max(6.0, (x1 - x0) * 0.05)
    pad_y = max(4.0, (y1 - y0) * 0.1)
    box = (
        int(max(0, x0 - pad_x)),
        int(max(0, y0 - pad_y)),
        int(min(image.width, x1 + pad_x)),
        int(min(image.height, y1 + pad_y)),
    )
    crop = image.crop(box)
    if crop.width < 10 or crop.height < 10:
        return None
    scale = min(4.0, max(2.0, 1200.0 / max(crop.size)))
    crop = crop.resize(
        (int(crop.width * scale), int(crop.height * scale)), Image.LANCZOS
    )
    crop = ImageOps.autocontrast(crop, cutoff=1)
    crop = crop.filter(ImageFilter.UnsharpMask(radius=2, percent=150, threshold=2))

    try:
        results = _get_easyocr().readtext(
            np.array(crop),
            detail=1,
            paragraph=False,
            allowlist="0123456789-.,",
        )
    except Exception as error:  # noqa: BLE001
        logger.warning("OCR lại ma trận thất bại: %s", error)
        return None

    items = _easyocr_items(results)
    if not items:
        return None
    # Bỏ box cao bất thường (dấu ngoặc lớn, gạch kẻ bảng).
    limit = _median([item["h"] for item in items]) * 2.2
    items = [item for item in items if item["h"] <= limit]

    rows = [
        row
        for row in _cluster_rows(items)
        if any(_normalize_number(item["text"]) is not None for item in row["items"])
    ]
    if len(rows) != rows_count:
        return None

    grid: list[list[str]] = []
    for row in rows:
        values = [
            item
            for item in row["items"]
            if _normalize_number(item["text"]) is not None
        ]
        values.sort(key=lambda item: item["cx"])
        if len(values) != cols_count:
            return None
        grid.append([_normalize_number(item["text"]) or "?" for item in values])
    return grid


def _recover_matrices(
    image, items: list[dict]
) -> tuple[list[dict], list[dict], bool]:
    """Dựng lại ma trận; trả về (ma trận, item còn lại, có ma trận chưa đọc được)."""
    matrices: list[dict] = []
    unresolved = False

    bracket_regions = _find_bracket_regions(image)
    if bracket_regions:
        for region in bracket_regions:
            grid, ratio = _grid_from_region(image, region["bbox"])
            if grid:
                uncertain = any("?" in row for row in grid)
                matrices.append(
                    {
                        "latex": _matrix_latex(grid),
                        "center_y": region["center_y"],
                        "bbox": region["bbox"],
                        "uncertain": uncertain,
                    }
                )
                if uncertain:
                    unresolved = True
            elif ratio >= 0.5:
                # Vùng có ngoặc lớn và phần lớn ô là số nhưng đọc không chắc.
                unresolved = True
    else:
        for region in _find_matrix_regions(image):
            grid = _reread_matrix_cells(
                image, region["bbox"], region["rows"], region["cols"]
            )
            if grid:
                uncertain = any("?" in row for row in grid)
                matrices.append(
                    {
                        "latex": _matrix_latex(grid),
                        "center_y": region["center_y"],
                        "bbox": region["bbox"],
                        "uncertain": uncertain,
                    }
                )
                if uncertain:
                    unresolved = True
            else:
                unresolved = True

    remaining = list(items)
    for matrix in matrices:
        x0, y0, x1, y1 = matrix["bbox"]
        remaining = [
            item
            for item in remaining
            if not (
                x0 - 4 <= item["cx"] <= x1 + 4
                and y0 - 4 <= item["cy"] <= y1 + 4
            )
        ]
    return matrices, remaining, unresolved


def _recover_cases_lines(lines: list[str]) -> list[str]:
    """Gom nhóm phương trình bắt đầu bằng `{` thành khối `\\begin{cases}...\\end{cases}`."""
    result: list[str] = []
    idx = 0
    while idx < len(lines):
        line = lines[idx].strip()
        if line.startswith("{") and "}" not in line:
            first = line[1:].strip()
            if re.search(r"[=<>≤≥]", first):
                group = [first]
                j = idx + 1
                while j < len(lines):
                    nxt = lines[j].strip()
                    if not nxt or re.match(r"^[A-H][.)]\s", nxt):
                        break
                    # Dừng nếu dòng tiếp theo là câu chữ tiếng Việt dài
                    vi_words = re.findall(r"[A-Za-zÀ-ỹĐđ]{2,}", nxt)
                    if len(vi_words) >= 3:
                        break
                    if not re.search(r"[=<>≤≥]", nxt):
                        break
                    cleaned = nxt.lstrip("{").rstrip("}").strip()
                    if cleaned:
                        group.append(cleaned)
                    j += 1
                    if nxt.endswith("}"):
                        break
                if len(group) >= 2:
                    result.append(
                        "\\begin{cases} " + " \\\\ ".join(group) + " \\end{cases}"
                    )
                    idx = j
                    continue
        result.append(lines[idx])
        idx += 1
    return result


def _assemble_lines(items: list[dict], matrices: list[dict]) -> str:
    """Ghép item thành dòng, chèn ma trận/công thức vào đúng dòng như trong ảnh gốc."""
    rows = _cluster_rows(items)
    for matrix in matrices:
        if rows:
            target = min(rows, key=lambda row: abs(row["y"] - matrix["center_y"]))
            target.setdefault("extra", []).append(matrix["latex"])
        else:
            rows.append(
                {
                    "y": matrix["center_y"],
                    "items": [],
                    "extra": [matrix["latex"]],
                }
            )
            rows.sort(key=lambda row: row["y"])

    lines = []
    for row in rows:
        parts = [item["text"] for item in row["items"]]
        parts.extend(row.get("extra", []))
        line = " ".join(part for part in parts if part).strip()
        if line:
            lines.append(line)
    lines = _recover_cases_lines(lines)
    return "\n".join(lines)


def _text_quality(text: str, mean_conf: float | None = None) -> float:
    """Điểm chất lượng 0..1 của một kết quả OCR (dùng để quyết định fallback)."""
    value = (text or "").strip()
    if not value:
        return 0.0

    # Bỏ phần lệnh LaTeX trước khi đánh giá chất lượng chữ
    prose = _MATH_ENV_RE.sub(" ", value)
    prose = re.sub(r"\\[A-Za-z]+", " ", prose)

    score = 0.25 if len(value) >= 12 else 0.1
    if mean_conf is None:
        score += 0.15
    else:
        score += 0.35 * max(0.0, min(1.0, mean_conf))

    letters = re.findall(r"[A-Za-zÀ-ỹĐđ]", prose)
    if re.search(r"[À-ỹĐđ]", prose):
        score += 0.25
    elif len(letters) > 18:
        # Nhiều chữ nhưng mất sạch dấu tiếng Việt: dấu hiệu OCR sai bảng mã / CnOCR đọc tiếng Việt
        score -= 0.30

    # Phát hiện từ rác kiểu chữ hoa/thường lẫn lộn giữa từ (`GauaAGitpanintrin`)
    mixed_case = re.findall(r"\b[A-Za-z]*[a-z][A-Z][A-Za-z]*\b", prose)
    if mixed_case:
        score -= min(0.4, 0.25 * len(mixed_case))

    math_chars = len(re.findall(r"[0-9=+\-*/^()]", value))
    if value and math_chars / len(value) > 0.15:
        score += 0.2
    if "\\begin{" in value:
        score += 0.1

    junk = len(re.findall(r"[|¦¨¤§~`]", value))
    score -= min(0.3, junk * 0.05)
    return max(0.0, min(1.0, score))


def _extract_with_easyocr(image_path: str | Path) -> dict:
    global _EASYOCR_READER
    import numpy as np  # type: ignore

    img = _preprocess_image_for_ocr(image_path)
    array = np.array(img)

    results = None
    last_error: Exception | None = None
    for attempt in range(3):
        try:
            reader = _get_easyocr()
            results = reader.readtext(array, detail=1, paragraph=False)
            break
        except Exception as error:  # noqa: BLE001
            last_error = error
            # torch đang ở "meta device" do warmup chạy song song -> nạp lại
            if _is_meta_device_error(error) and attempt < 2:
                _EASYOCR_READER = None
                time.sleep(2.0)
                continue
            raise

    if results is None:
        raise VisionError(f"EasyOCR lỗi: {last_error}")

    items = _easyocr_items(results)
    if not items:
        raise VisionError("EasyOCR không đọc được nội dung từ ảnh.")

    matrices, remaining, unresolved = _recover_matrices(img, items)
    text = _clean_ocr_text(_assemble_lines(remaining, matrices))

    if not text:
        raise VisionError("EasyOCR không đọc được nội dung từ ảnh.")

    mean_conf = sum(item["conf"] for item in items) / len(items)
    quality = _text_quality(text, mean_conf)
    warning = ""
    if matrices:
        quality += 0.1
    if unresolved:
        quality -= 0.2
        warning = "Có ma trận nhưng chưa đọc chắc chắn — hãy kiểm tra lại từng số."

    return {
        "text": text.strip(),
        "provider": "easyocr",
        "model": "easyocr-vi-en",
        "cached": False,
        "quality": max(0.0, min(1.0, quality)),
        "warning": warning,
        "image": str(Path(image_path).resolve()),
    }


# ---------------------------------------------------------------------------
# Pix2Text: công thức toán
# ---------------------------------------------------------------------------
def _get_pix2text():
    global _PIX2TEXT
    if _PIX2TEXT is not None:
        return _PIX2TEXT
    try:
        from pix2text import Pix2Text  # type: ignore
    except Exception as e:  # noqa: BLE001
        raise VisionError(
            "Chưa cài Pix2Text. Cài bằng: pip install pix2text"
        ) from e
    try:
        _PIX2TEXT = Pix2Text.from_config()
    except Exception:
        _PIX2TEXT = Pix2Text()
    return _PIX2TEXT


def _block_bbox(position) -> tuple[float, float, float, float] | None:
    """Chuyển toạ độ 4 điểm của Pix2Text thành (x0, y0, x1, y1)."""
    try:
        xs = [float(pt[0]) for pt in position]
        ys = [float(pt[1]) for pt in position]
        return (min(xs), min(ys), max(xs), max(ys))
    except Exception:
        return None


def _is_useful_formula_block(block: dict) -> bool:
    """Chỉ giữ block công thức của Pix2Text khi thực sự có cấu trúc toán đáng dùng."""
    btype = str(block.get("type", "")).lower()
    if btype not in {"isolated", "embedding"}:
        return False
    score = float(block.get("score", 1.0) or 0.0)
    if score < 0.45:
        return False
    text = str(block.get("text", "")).strip()
    if not text:
        return False
    return bool(
        re.search(
            r"(\\begin\{|\\frac|\\sqrt|\\sum|\\int|\\lim|\\cdot|\\times|\^\{|_\{|[=<>+\-])",
            text,
        )
    )


def _merge_easyocr_and_pix2text(img, blocks: list[dict]) -> tuple[str, float | None]:
    """Ghép chữ tiếng Việt từ EasyOCR với block công thức chuẩn từ Pix2Text MFR."""
    import numpy as np  # type: ignore

    formula_items: list[dict] = []
    for block in blocks:
        if not _is_useful_formula_block(block):
            continue
        bbox = _block_bbox(block.get("position"))
        if not bbox:
            continue
        latex = str(block.get("text", "")).strip()
        if _MATH_ENV_RE.search(latex):
            latex = _tidy_math_env(latex)
        elif str(block.get("type", "")).lower() == "embedding" and not latex.startswith("$"):
            latex = f"${latex}$"
        x0, y0, x1, y1 = bbox
        formula_items.append(
            {
                "x0": x0,
                "x1": x1,
                "y0": y0,
                "y1": y1,
                "cx": (x0 + x1) / 2,
                "cy": (y0 + y1) / 2,
                "w": max(1.0, x1 - x0),
                "h": max(1.0, y1 - y0),
                "text": latex,
                "conf": float(block.get("score", 0.85) or 0.85),
                "is_formula": True,
            }
        )

    easy_items: list[dict] = []
    try:
        results = _get_easyocr().readtext(np.array(img), detail=1, paragraph=False)
        easy_items = _easyocr_items(results)
    except Exception as error:  # noqa: BLE001
        logger.debug("EasyOCR không khả dụng khi ghép Pix2Text: %s", error)

    if easy_items:
        # Bỏ các item EasyOCR nằm lọt trong vùng công thức đã có LaTeX chuẩn từ Pix2Text,
        # nhưng ưu tiên giữ nguyên EasyOCR cho text tiếng Việt và biểu thức đơn giản không có \frac/\cases.
        kept_formulas: list[dict] = []
        for fitem in formula_items:
            has_rich_latex = bool(
                re.search(r"(\\begin\{|\\frac|\\sqrt|\\sum|\\int|\\lim|\^\{|_\{)", fitem["text"])
            )
            if not has_rich_latex:
                continue
            kept_formulas.append(fitem)

        remaining_easy: list[dict] = []
        for item in easy_items:
            overlapped = any(
                f["x0"] - 6 <= item["cx"] <= f["x1"] + 6
                and f["y0"] - 6 <= item["cy"] <= f["y1"] + 6
                for f in kept_formulas
            )
            if not overlapped:
                remaining_easy.append(item)

        merged_items = remaining_easy + kept_formulas
        text = _clean_ocr_text(_assemble_lines(merged_items, []))
        confs = [i["conf"] for i in remaining_easy]
        mean_conf = (sum(confs) / len(confs)) if confs else None
        return text, mean_conf

    # Fallback cuối cùng nếu không có EasyOCR: chỉ lấy block từ Pix2Text (chuẩn hoá LaTeX)
    parts: list[str] = []
    for block in blocks:
        btype = str(block.get("type", "")).lower()
        raw = str(block.get("text", "")).strip()
        if not raw:
            continue
        if btype in {"isolated", "embedding"}:
            raw = _tidy_math_env(raw) if _MATH_ENV_RE.search(raw) else raw
        parts.append(raw)
    return _clean_ocr_text("\n".join(parts)), None


def _extract_with_pix2text(image_path: str | Path) -> dict:
    p2t = _get_pix2text()
    img = _preprocess_image_for_ocr(image_path)

    w, h = img.size
    mean_conf: float | None = None
    # Thử tách block text + formula để ghép EasyOCR tiếng Việt với Pix2Text MFR
    blocks = None
    try:
        raw_out = p2t.recognize_text_formula(img, return_text=False)
        if isinstance(raw_out, list):
            blocks = raw_out
    except TypeError:
        blocks = None

    if blocks is not None:
        text, mean_conf = _merge_easyocr_and_pix2text(img, blocks)
    elif max(w, h) <= 1000 and h <= w * 1.4:
        raw = p2t.recognize_formula(img)
        text = _clean_ocr_text(str(raw or "").strip())
    else:
        raw = p2t.recognize_text_formula(img)
        if isinstance(raw, list):
            raw = "\n".join(str(x).strip() for x in raw if str(x).strip())
        text = _clean_ocr_text(str(raw or "").strip())

    if not text:
        raise VisionError("Pix2Text không đọc được nội dung từ ảnh.")
    if not re.search(r"[0-9=+\-*/^\\]", text):
        raise VisionError(
            "Ảnh quá nhỏ/mờ hoặc không chứa công thức. "
            "Hãy crop sát đề và chụp lại rõ hơn."
        )

    return {
        "text": text,
        "provider": "pix2text",
        "model": "pix2text",
        "cached": False,
        "quality": _text_quality(text, mean_conf),
        "warning": "",
        "image": str(Path(image_path).resolve()),
    }


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------
_LOCAL_PROVIDERS = {
    "easyocr": _extract_with_easyocr,
    "pix2text": _extract_with_pix2text,
}

# Điểm tối thiểu để coi kết quả OCR local là "đủ tốt" (không cần fallback VLM).
_MIN_QUALITY = float(os.getenv("VISION_MIN_QUALITY", "0.55"))


def _postprocess_vlm_text(text: str) -> str:
    """Làm sạch markdown thừa trong output của VLM nhưng giữ nguyên tiếng Việt & LaTeX."""
    value = str(text or "").strip()
    value = re.sub(r"^```[a-zA-Z]*\s*", "", value)
    value = re.sub(r"\s*```\s*$", "", value)
    value = value.replace("**", "")
    # Gỡ $ hoặc $$ bọc quanh khối \begin{...}...\end{...} để MathText render display sạch, không sót dấu $
    value = re.sub(
        r"\${1,2}\s*(\\begin\{([a-zA-Z0-9*]+)\}[\s\S]*?\\end\{\2\})\s*\${1,2}",
        r"\1",
        value,
    )
    # Chuẩn hoá khối LaTeX (như cases/pmatrix) nếu VLM trả về nhiều dòng/khoảng trắng thừa
    value = _MATH_ENV_RE.sub(lambda m: _tidy_math_env(m.group(0)), value)
    value = re.sub(r"[ \t]+", " ", value)
    value = re.sub(r"\n{3,}", "\n\n", value)
    return value.strip()


def _parse_providers(providers: list[str] | None) -> list[str]:
    raw: list[str] = []
    if providers:
        raw.extend(providers)
    else:
        raw.extend(str(VISION_PROVIDER or "").split(","))
    result = []
    for item in raw:
        for part in str(item).split(","):
            part = part.strip().lower()
            if part and part not in result:
                result.append(part)
    return result or ["easyocr"]


def _models_for_provider(provider_name: str, explicit_model: str | None) -> list[str | None]:
    if explicit_model:
        return [explicit_model]
    if provider_name in {"gemini", "openrouter"}:
        candidates: list[str | None] = []
        for candidate in [VISION_MODEL, *VISION_MODELS]:
            if candidate and candidate not in candidates:
                candidates.append(candidate)
        return candidates or [None]
    return [None]


def _run_vlm_provider(
    provider_name: str,
    data_url: str,
    hint: str,
    model: str | None,
    use_cache: bool,
    image_path: str | Path,
) -> dict:
    messages = build_vision_messages(data_url, hint)
    last_error: Exception | None = None
    for candidate in _models_for_provider(provider_name, model):
        try:
            result = router.generate(
                messages,
                providers=[provider_name],
                model=candidate,
                temperature=0.0,
                max_tokens=3000,
                use_cache=use_cache,
            )
        except Exception as error:  # noqa: BLE001
            last_error = error
            continue

        text = _postprocess_vlm_text(result.text)
        upper = text.upper()
        if (
            not text
            or "KHONG DOC DUOC ANH" in upper
            or "KHÔNG ĐỌC ĐƯỢC ẢNH" in upper
        ):
            last_error = VisionError("Vision model không đọc được nội dung ảnh")
            continue
        return {
            "text": text,
            "provider": result.provider,
            "model": result.model,
            "cached": result.cached,
            "quality": max(0.85, _text_quality(text, None)),
            "warning": "",
            "image": str(Path(image_path).resolve()),
        }
    if last_error is not None:
        raise last_error
    raise VisionError(f"Vision provider '{provider_name}' không trả về kết quả")


def extract_problem_from_image(
    image_path: str | Path,
    hint: str = "",
    providers: list[str] | None = None,
    model: str | None = None,
    use_cache: bool = True,
) -> dict:
    """Đọc đề toán từ ảnh theo đúng thứ tự provider cấu hình."""
    if not VISION_ENABLED:
        raise VisionError("Tính năng đọc ảnh đang tắt (VISION_ENABLED=0)")

    data_url = image_to_data_url(image_path)
    chosen = _parse_providers(providers)
    last_error: Exception | None = None
    best: dict | None = None

    for name in chosen:
        if name in _LOCAL_PROVIDERS:
            try:
                result = _LOCAL_PROVIDERS[name](image_path)
            except Exception as e:  # noqa: BLE001
                logger.warning(
                    "OCR provider '%s' thất bại: %s", name, e, exc_info=True
                )
                last_error = e
                continue

            score = float(result.get("quality", 0.0))
            if best is None or score > float(best.get("quality", 0.0)):
                best = result
            if score >= _MIN_QUALITY:
                return result
            logger.info(
                "OCR '%s' chỉ đạt %.2f (< %.2f), chuyển provider kế tiếp",
                name,
                score,
                _MIN_QUALITY,
            )
            continue

        # Vision LLM provider qua router (chạy đúng tại vị trí được cấu hình)
        try:
            return _run_vlm_provider(
                name, data_url, hint, model, use_cache, image_path
            )
        except Exception as error:  # noqa: BLE001
            logger.warning("Vision provider '%s' thất bại: %s", name, error)
            last_error = error
            continue

    # Không provider nào đạt ngưỡng: vẫn trả kết quả tốt nhất đã có.
    if best is not None:
        return best

    raise VisionError(
        "Không gọi được OCR/vision model. Hãy cài EasyOCR (pip install easyocr) "
        "hoặc Pix2Text (pip install pix2text), hoặc cấu hình "
        "GEMINI_API_KEY/OPENROUTER_API_KEY/OLLAMA + VISION_MODEL. "
        f"Lỗi cuối: {last_error}"
    )
