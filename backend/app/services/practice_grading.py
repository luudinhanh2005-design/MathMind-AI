"""Chấm điểm bài luyện tập theo cách tất định trước khi cần tới LLM.

Thứ tự: chuẩn hoá theo loại câu -> so khớp chuỗi -> trích đáp án cuối
(``\\boxed{}``, "Vậy...", "= ...") -> tương đương đại số bằng SymPy.

Hàm chính trả về ``True`` / ``False`` / ``None``; ``None`` nghĩa là "không dám
kết luận", phía API sẽ gọi LLM chấm tiếp.
"""

from __future__ import annotations

import re
import sys
from pathlib import Path
from typing import Iterable, Optional, Sequence

_ROOT = Path(__file__).resolve().parents[3]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

try:  # math_utils nằm ở gốc project (dùng chung với CLI)
    import math_utils  # type: ignore
except Exception:  # noqa: BLE001 - thiếu module thì chỉ mất lớp so khớp đại số
    math_utils = None  # type: ignore

CHOICE_LABELS = "ABCDEFGH"

_TRUTHY = {"true", "đúng", "dung", "yes", "1", "phải", "đồng ý"}
_FALSY = {"false", "sai", "no", "0", "không", "khong", "không đúng"}

_BOXED_RE = re.compile(r"\\boxed\s*\{([^{}]*(?:\{[^{}]*\}[^{}]*)*)\}")
_FINAL_HINT_RE = re.compile(
    r"(?:vậy|vậy nên|do đó|kết luận|kết quả|đáp số|đáp án|nghiệm)[^:：\n]{0,30}[:：]?\s*(.+)$",
    re.IGNORECASE,
)
_LAST_EQUALS_RE = re.compile(r"=\s*([^=\n]{1,80})\s*$")
_NUMBER_RE = re.compile(r"^[+-]?\d+(?:[.,]\d+)?$")
_FRAC_RE = re.compile(r"^\\?frac\{?([+-]?\d+(?:[.,]\d+)?)\}?\{?([+-]?\d+(?:[.,]\d+)?)\}?$")


def _strip_math(value: str) -> str:
    text = str(value or "").strip()
    text = text.replace("$", "")
    text = text.replace("\\left", "").replace("\\right", "")
    text = text.strip()
    boxed = _BOXED_RE.search(text)
    if boxed:
        text = boxed.group(1)
    text = re.sub(r"^[A-Za-z]\s*[\.\):：]\s*", "", text)  # "A. 2" -> "2"
    text = text.strip().rstrip(".,;:")
    return text


def normalize_choice(value: str, options: Optional[Sequence[dict]] = None) -> Optional[str]:
    """Trả về nhãn A/B/C/D hoặc ``None`` nếu không xác định."""
    raw = str(value or "").strip()
    upper = raw.upper()
    if upper in CHOICE_LABELS:
        return upper
    match = re.match(r"^([A-H])[\s\.\)\]:：]", upper)
    if match:
        return match.group(1)
    text = _strip_math(raw).upper()
    if text in CHOICE_LABELS:
        return text
    if options:
        cleaned = re.sub(r"[\s$`]+", "", str(value or "")).lower()
        for option in options:
            option_text = re.sub(r"[\s$`]+", "", str(option.get("text", ""))).lower()
            if option_text and cleaned and (cleaned == option_text or cleaned in option_text):
                return str(option.get("id", "")).upper()[:1] or None
    return None


def normalize_boolean(value: str) -> Optional[bool]:
    text = _strip_math(value).lower()
    text = re.sub(r"[.!;:]+$", "", text).strip()
    if text in _TRUTHY:
        return True
    if text in _FALSY:
        return False
    if text.startswith("đúng") or text.startswith("phải"):
        return True
    if text.startswith("sai") or text.startswith("không"):
        return False
    return None


def extract_final_answer(text: str) -> Optional[str]:
    """Trích đáp án cuối cùng từ một lời giải tự luận."""
    raw = str(text or "").strip()
    if not raw:
        return None

    boxed = _BOXED_RE.findall(raw)
    if boxed:
        return boxed[-1].strip()

    lines = [line.strip() for line in raw.splitlines() if line.strip()]
    for line in reversed(lines[-4:] if len(lines) > 4 else lines):
        hint = _FINAL_HINT_RE.search(line)
        if hint:
            candidate = _strip_math(hint.group(1))
            if candidate:
                return candidate

    for line in reversed(lines):
        equals = _LAST_EQUALS_RE.search(line)
        if equals:
            candidate = _strip_math(equals.group(1))
            if candidate:
                return candidate

    if len(raw) <= 60:
        return _strip_math(raw)
    return None


def as_number(text: str) -> Optional[float]:
    cleaned = re.sub(r"[\s$`]", "", str(text or "")).rstrip(".")
    fraction = _FRAC_RE.match(cleaned)
    if fraction:
        try:
            denominator = float(fraction.group(2).replace(",", "."))
            if denominator:
                return float(fraction.group(1).replace(",", ".")) / denominator
        except ValueError:
            return None
    if _NUMBER_RE.match(cleaned):
        try:
            return float(cleaned.replace(",", "."))
        except ValueError:
            return None
    return None


def numbers_equal(left: float, right: float) -> bool:
    return abs(left - right) <= 1e-6 * max(1.0, abs(left), abs(right))


def _equivalent(left: str, right: str) -> bool:
    left = _strip_math(left)
    right = _strip_math(right)
    if not left or not right:
        return False
    if re.sub(r"\s+", "", left.lower()) == re.sub(r"\s+", "", right.lower()):
        return True
    left_num = as_number(left)
    right_num = as_number(right)
    if left_num is not None and right_num is not None:
        return numbers_equal(left_num, right_num)
    if math_utils is not None:
        try:
            return bool(math_utils.answers_equivalent(left, right))
        except Exception:  # noqa: BLE001 - đáp án lạ: coi như không kết luận
            return False
    return False


def _user_candidates(user_answer: str) -> Iterable[str]:
    yield user_answer
    extracted = extract_final_answer(user_answer)
    if extracted and extracted != user_answer:
        yield extracted


def deterministic_grade(
    question_type: str,
    user_answer: str,
    correct_answer: str,
    options: Optional[Sequence[dict]] = None,
) -> Optional[bool]:
    """Chấm tất định. ``None`` = không dám kết luận, cần LLM."""
    kind = (question_type or "tu_luan").strip().lower()

    if kind in {"trac_nghiem", "mcq", "multiple_choice"}:
        user_choice = normalize_choice(user_answer, options)
        correct_choice = normalize_choice(correct_answer, options)
        if not user_choice or not correct_choice:
            return None
        return user_choice == correct_choice

    if kind in {"dung_sai", "true_false", "truefalse"}:
        user_truth = normalize_boolean(user_answer)
        correct_truth = normalize_boolean(correct_answer)
        if user_truth is None or correct_truth is None:
            return None
        return user_truth == correct_truth

    # Tự luận
    candidates = list(_user_candidates(user_answer))
    if any(_equivalent(candidate, correct_answer) for candidate in candidates):
        return True

    # Chỉ kết luận SAI khi trích được đáp án cuối và nó là số khác biệt rõ ràng.
    numeric_correct = as_number(_strip_math(correct_answer))
    if numeric_correct is not None:
        for candidate in candidates[1:] or candidates:
            numeric_user = as_number(_strip_math(candidate))
            if numeric_user is not None:
                return numbers_equal(numeric_user, numeric_correct)
    return None
