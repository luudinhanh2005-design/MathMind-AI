"""Bộ phân loại độ khó câu hỏi (easy/hard) cho định tuyến RAG.

Bản cũ dựa hoàn toàn vào danh sách từ khóa tiếng Việt nên bỏ sót rất nhiều bài
Level 4-5 (đo trên 4.996 câu MATH held-out: accuracy 55,7%, recall 57,0%).

Bản này dùng một mô hình logistic nhỏ trên các đặc trưng **bề mặt** (độ dài,
mật độ LaTeX, số biểu thức, nhóm chủ đề). Ưu điểm:

- Chạy bằng Python thuần + numpy, không cần sklearn khi suy luận.
- Trọng số chỉ ~80 số, lưu trong ``data/models/difficulty.json``.
- Có fallback từ khóa nếu thiếu file mô hình, nên pipeline không bao giờ hỏng.

Huấn luyện lại bằng ``train_difficulty.py``.
"""

from __future__ import annotations

import json
import math
import re
from pathlib import Path

MODEL_PATH = Path(__file__).resolve().parent / "data" / "models" / "difficulty.json"
FEATURE_VERSION = 2
# Ngưỡng chọn hard. Hạ ngưỡng = ưu tiên recall (không bỏ sót bài khó),
# đổi lại precision giảm nhẹ. 0.45 là điểm cân bằng đo trên tập held-out.
DEFAULT_THRESHOLD = 0.45

# Nhóm chủ đề thường xuất hiện ở Level 4-5 (đếm số lần khớp, không phải khớp 1 lần).
HARD_TERMS = (
    "bao nhiêu",
    "xác suất",
    "chữ số",
    "chia hết",
    "dư",
    "nguyên tố",
    "ước",
    "bội",
    "tổng",
    "tích",
    "dãy",
    "cấp số",
    "log",
    "tổ hợp",
    "chỉnh hợp",
    "hoán vị",
    "nhị thức",
    "đa thức",
    "bất đẳng thức",
    "lớn nhất",
    "nhỏ nhất",
    "tối đa",
    "tối thiểu",
    "hệ phương trình",
    "bất phương trình",
    "tọa độ",
    "vectơ",
    "tam giác",
    "tứ giác",
    "đường tròn",
    "tiếp tuyến",
    "nội tiếp",
    "ngoại tiếp",
    "trọng tâm",
    "trực tâm",
    "đồng quy",
    "thẳng hàng",
    "song song",
    "vuông góc",
    "diện tích",
    "chu vi",
    "thể tích",
    "chứng minh",
    "quỹ tích",
    "đường cao",
    "trung tuyến",
    "phân giác",
    "đối xứng",
    "phản chiếu",
    "góc",
    "cung",
    "hình học",
    "số học",
    "tổng các",
    "số nguyên dương",
    "nghiệm nguyên",
)

EASY_TERMS = (
    "cộng",
    "trừ",
    "nhân",
    "chia",
    "rút gọn",
    "đơn giản",
    "tính giá trị",
    "giá trị của biểu thức",
    "số thực",
    "số tự nhiên",
    "phép tính",
)

# Cụm chỉ rõ dạng bài vận dụng cao. Đây là luật "override" an toàn: đề ngắn như
# "Giải bất phương trình x^2 - 5x + 6 > 0" vẫn phải đi nhánh hard dù mô hình
# có thể đoán easy vì câu quá ngắn.
STRONG_HARD_TERMS = (
    "bất phương trình",
    "hệ phương trình",
    "phương trình bậc hai",
    "phương trình bậc ba",
    "tích phân",
    "đạo hàm",
    "giới hạn",
    "dãy số",
    "cấp số",
    "bất đẳng thức",
    "chứng minh",
    "tam giác",
    "tứ giác",
    "đường tròn",
    "tiếp tuyến",
    "cát tuyến",
    "đồng quy",
    "trọng tâm",
    "trực tâm",
    "ngoại tiếp",
    "nội tiếp",
    "đồng dạng",
    "vuông góc",
    "song song",
    "quỹ tích",
    "vectơ",
    "tọa độ",
    "xác suất",
    "tổ hợp",
    "chỉnh hợp",
    "hoán vị",
    "nguyên tố",
    "chia hết",
    "logarit",
    "hình học",
    "thể tích",
)


def _text_features(text: str) -> list[float]:
    """Các đặc trưng bề mặt, giữ đúng thứ tự khi huấn luyện."""
    low = text.lower()
    numbers = re.findall(r"\d+(?:\.\d+)?", text)
    math_segments = re.findall(r"\$([^$]+)\$", text)
    sentence_marks = len(re.findall(r"[.!?]", text))
    words = len(re.findall(r"[A-Za-zÀ-ỹ]{2,}", text))
    return [
        float(len(text)),
        math.log1p(len(text)),
        float(text.count("$")),
        float(text.count("\\")),
        float(text.count("\\frac")),
        float(text.count("\\sqrt")),
        float(text.count("\\begin")),
        float(text.count("^")),
        float(len(numbers)),
        float(len(re.findall(r"\d", text))),
        float(text.count("?")),
        float(len(text.split())),
        float(sentence_marks),
        float(words),
        float(len(math_segments)),
        float(max((len(segment) for segment in math_segments), default=0)),
        float(sum(1 for char in text if char.isupper())),
    ]


def extract_features(question: str) -> list[float]:
    """Vector đặc trưng cố định cho một câu hỏi."""
    text = str(question or "")
    low = text.lower()
    features = _text_features(text)
    features.extend(1.0 if term in low else 0.0 for term in HARD_TERMS)
    features.extend(1.0 if term in low else 0.0 for term in EASY_TERMS)
    length = max(len(text), 1)
    features.append(len(re.findall(r"\d", text)) / length)
    features.append(len(text.split()) / max(len(re.findall(r"[.!?]", text)), 1))
    return features


def feature_names() -> list[str]:
    names = [
        "length",
        "log_length",
        "dollar_count",
        "backslash_count",
        "frac_count",
        "sqrt_count",
        "begin_count",
        "caret_count",
        "number_count",
        "digit_count",
        "question_mark",
        "word_count",
        "sentence_marks",
        "letter_words",
        "math_segments",
        "longest_math_segment",
        "uppercase_count",
    ]
    names.extend(f"hard::{term}" for term in HARD_TERMS)
    names.extend(f"easy::{term}" for term in EASY_TERMS)
    names.extend(["digit_ratio", "words_per_sentence"])
    return names


def _fallback_hard(text: str) -> bool:
    """Luật tối thiểu khi thiếu file mô hình (giữ pipeline chạy được)."""
    if not text.strip():
        return False
    low = text.lower()
    if any(term in low for term in HARD_TERMS):
        return True
    return len(text) >= 220


_MODEL: dict | None = None


def load_model(path: Path | str | None = None) -> dict | None:
    """Đọc trọng số đã huấn luyện; trả ``None`` nếu thiếu/hỏng."""
    global _MODEL
    if path is None and _MODEL is not None:
        return _MODEL
    target = Path(path or MODEL_PATH)
    try:
        payload = json.loads(target.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    if payload.get("feature_version") != FEATURE_VERSION:
        return None
    try:
        size = len(feature_names())
        if not (
            len(payload["means"]) == size
            and len(payload["stds"]) == size
            and len(payload["coef"]) == size
        ):
            return None
    except (KeyError, TypeError):
        return None
    if path is None:
        _MODEL = payload
    return payload


def hard_probability(question: str, model: dict | None = None) -> float | None:
    """Xác suất câu hỏi thuộc nhóm hard; ``None`` nếu không có mô hình."""
    model = model or load_model()
    if model is None:
        return None
    features = extract_features(question)
    score = float(model["intercept"])
    for value, mean, std, weight in zip(
        features, model["means"], model["stds"], model["coef"]
    ):
        score += ((value - mean) / (std or 1.0)) * weight
    # Sigmoid ổn định số học.
    if score >= 0:
        return 1.0 / (1.0 + math.exp(-score))
    exponent = math.exp(score)
    return exponent / (1.0 + exponent)


def classify(question: str, threshold: float | None = None) -> str:
    """Trả ``"hard"`` hoặc ``"easy"`` cho câu hỏi."""
    text = str(question or "").strip()
    if not text:
        return "easy"
    low = text.lower()
    if any(term in low for term in STRONG_HARD_TERMS):
        return "hard"
    probability = hard_probability(text)
    if probability is None:
        return "hard" if _fallback_hard(text) else "easy"
    cutoff = DEFAULT_THRESHOLD if threshold is None else float(threshold)
    return "hard" if probability >= cutoff else "easy"
