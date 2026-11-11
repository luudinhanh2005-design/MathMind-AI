"""Ngân hàng câu hỏi luyện tập lấy từ bộ MATH tiếng Việt có sẵn trong repo.

Nguồn: ``data/processed/math_all_train.csv`` (7.495 câu, có ``reference_answer``
và ``solution_vi``). Mục tiêu: luyện tập **không cần gọi LLM**, đáp án tin cậy,
không tốn quota và tái lập được.

Toàn bộ dữ liệu được nạp một lần (lazy singleton) khi request đầu tiên cần.
"""

from __future__ import annotations

import csv
import hashlib
import random
import re
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable, Optional, Sequence

from app.core.config import PROCESSED_DIR

BANK_CSV = PROCESSED_DIR / "math_all_train.csv"

# Backend chạy với cwd=backend/ -> PROCESSED_DIR = backend/data/processed (rỗng).
# CSV thật nằm ở data/processed của project root; thử lần lượt để chắc chắn.
_CSV_CANDIDATES = [
    BANK_CSV,
    Path(__file__).resolve().parents[3] / "data" / "processed" / "math_all_train.csv",
]


def resolve_bank_csv() -> Optional[Path]:
    for candidate in _CSV_CANDIDATES:
        if candidate.exists():
            return candidate
    return None

TOPIC_BY_SUBJECT = {
    "algebra": "Đại số",
    "intermediate_algebra": "Đại số",
    "geometry": "Hình học",
    "prealgebra": "Số học",
    "number_theory": "Số học",
    "counting_and_probability": "Tổ hợp & Xác suất",
    "precalculus": "Lượng giác & Giải tích",
}

# Chấp nhận cả tên chủ đề cũ của UI (Xác suất, Tổ hợp, Lượng giác...)
TOPIC_ALIASES = {
    "đại số": "Đại số",
    "hình học": "Hình học",
    "số học": "Số học",
    "xác suất": "Tổ hợp & Xác suất",
    "tổ hợp": "Tổ hợp & Xác suất",
    "tổ hợp & xác suất": "Tổ hợp & Xác suất",
    "xác suất & tổ hợp": "Tổ hợp & Xác suất",
    "lượng giác": "Lượng giác & Giải tích",
    "giải tích": "Lượng giác & Giải tích",
    "lượng giác & giải tích": "Lượng giác & Giải tích",
    "precalculus": "Lượng giác & Giải tích",
}

DIFFICULTY_BY_LEVEL = {1: "Dễ", 2: "Dễ", 3: "Trung bình", 4: "Khó", 5: "Nâng cao"}
LEVELS_BY_DIFFICULTY = {
    "Dễ": (1, 2),
    "Trung bình": (3,),
    "Khó": (4,),
    "Nâng cao": (5,),
}

DIFFICULTY_ALIASES = {
    "dễ": "Dễ",
    "de": "Dễ",
    "trung bình": "Trung bình",
    "trung binh": "Trung bình",
    "khó": "Khó",
    "kho": "Khó",
    "nâng cao": "Nâng cao",
    "nang cao": "Nâng cao",
}

MAX_QUESTION_CHARS = 900
MAX_ANSWER_CHARS = 120

_LEVEL_RE = re.compile(r"(\d)")
_NUMBER_RE = re.compile(r"^[+-]?\d+(?:[.,]\d+)?$")
_FRAC_RE = re.compile(r"^\\?frac\{?([+-]?\d+(?:[.,]\d+)?)\}?\{?([+-]?\d+(?:[.,]\d+)?)\}?$")


@dataclass(frozen=True)
class BankQuestion:
    hash: str
    subject: str
    topic: str
    level: int
    difficulty: str
    question: str
    answer: str
    solution: str


def normalize_topic(topic: str) -> str:
    key = (topic or "").strip().lower()
    return TOPIC_ALIASES.get(key, topic.strip())


def normalize_difficulty(difficulty: str) -> str:
    key = (difficulty or "").strip().lower()
    return DIFFICULTY_ALIASES.get(key, difficulty.strip())


def _parse_level(raw: str) -> Optional[int]:
    match = _LEVEL_RE.search(str(raw or ""))
    if not match:
        return None
    level = int(match.group(1))
    return level if 1 <= level <= 5 else None


def _is_true(value: object) -> bool:
    return str(value).strip().lower() in {"true", "1", "yes"}


def stable_hash(*parts: str) -> str:
    raw = "|".join(str(part) for part in parts)
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:16]


class _Bank:
    """Chỉ mục trong bộ nhớ, dựng một lần."""

    def __init__(self, rows: Sequence[BankQuestion]) -> None:
        self.rows = list(rows)
        self.by_bucket: dict[tuple[str, str], list[BankQuestion]] = {}
        self.by_topic: dict[str, list[BankQuestion]] = {}
        self.by_difficulty: dict[str, list[BankQuestion]] = {}
        for item in self.rows:
            self.by_bucket.setdefault((item.topic, item.difficulty), []).append(item)
            self.by_topic.setdefault(item.topic, []).append(item)
            self.by_difficulty.setdefault(item.difficulty, []).append(item)

    def topics(self) -> list[str]:
        order = ["Đại số", "Hình học", "Số học", "Tổ hợp & Xác suất", "Lượng giác & Giải tích"]
        return [topic for topic in order if topic in self.by_topic]

    def candidates(
        self, topic: str, difficulty: str, exclude: set[str]
    ) -> list[BankQuestion]:
        bucket = self.by_bucket.get((topic, difficulty), [])
        pool = [item for item in bucket if item.hash not in exclude]
        if pool:
            return pool
        # Đã làm hết câu ở mức này -> nới lỏng: cùng chủ đề, mọi độ khó.
        pool = [item for item in self.by_topic.get(topic, []) if item.hash not in exclude]
        if pool:
            return pool
        # Nới lỏng lần cuối: cùng độ khó, mọi chủ đề.
        pool = [item for item in self.by_difficulty.get(difficulty, []) if item.hash not in exclude]
        if pool:
            return pool
        # Người dùng đã làm hết ngân hàng -> cho phép lặp lại.
        return list(bucket) or list(self.rows)


_lock = threading.Lock()
_bank: Optional[_Bank] = None


def _load_rows() -> list[BankQuestion]:
    bank_csv = resolve_bank_csv()
    if bank_csv is None:
        return []
    rows: list[BankQuestion] = []
    with bank_csv.open("r", encoding="utf-8-sig", newline="") as handle:
        for record in csv.DictReader(handle):
            if _is_true(record.get("has_diagram")):
                continue  # câu cần hình: bỏ khỏi luyện tập
            subject = (record.get("subject") or "").strip().lower()
            topic = TOPIC_BY_SUBJECT.get(subject)
            if not topic:
                continue
            level = _parse_level(record.get("level") or "")
            if level is None:
                continue
            question = (record.get("problem_vi") or record.get("problem") or "").strip()
            answer = (record.get("reference_answer") or "").strip()
            solution = (record.get("solution_vi") or record.get("solution") or "").strip()
            if not question or not answer:
                continue
            if len(question) > MAX_QUESTION_CHARS or len(answer) > MAX_ANSWER_CHARS:
                continue
            rows.append(
                BankQuestion(
                    hash=stable_hash(subject, question, answer),
                    subject=subject,
                    topic=topic,
                    level=level,
                    difficulty=DIFFICULTY_BY_LEVEL[level],
                    question=question,
                    answer=answer,
                    solution=solution,
                )
            )
    return rows


def get_bank() -> _Bank:
    global _bank
    if _bank is None:
        with _lock:
            if _bank is None:
                _bank = _Bank(_load_rows())
    return _bank


def topic_names() -> list[str]:
    return get_bank().topics()


def bank_size() -> int:
    return len(get_bank().rows)


def sample_question(
    topic: str,
    difficulty: str,
    exclude: Iterable[str] = (),
    rng: Optional[random.Random] = None,
) -> Optional[BankQuestion]:
    bank = get_bank()
    if not bank.rows:
        return None
    topic = normalize_topic(topic)
    difficulty = normalize_difficulty(difficulty)
    pool = bank.candidates(topic, difficulty, set(exclude))
    if not pool:
        return None
    return (rng or random).choice(pool)


# ---------------------------------------------------------------------------
# Sinh phương án nhiễu / câu đúng-sai (không gọi LLM)
# ---------------------------------------------------------------------------
def _norm(text: str) -> str:
    return re.sub(r"[\s$`]+", "", str(text or "")).strip().lower()


def _as_number(text: str) -> Optional[float]:
    cleaned = _norm(text).rstrip(".")
    fraction = _FRAC_RE.match(cleaned)
    if fraction:
        try:
            numerator = float(fraction.group(1).replace(",", "."))
            denominator = float(fraction.group(2).replace(",", "."))
            if denominator:
                return numerator / denominator
        except ValueError:
            return None
    if _NUMBER_RE.match(cleaned):
        try:
            return float(cleaned.replace(",", "."))
        except ValueError:
            return None
    return None


def _format_number(value: float) -> str:
    if abs(value - round(value)) < 1e-9:
        return str(int(round(value)))
    return f"{value:.4f}".rstrip("0").rstrip(".")


def _perturb_number(value: float, rng: random.Random) -> float:
    options = [value + 1, value - 1, -value, value * 2]
    if abs(value) > 1:
        options.append(value / 2)
    candidates = [item for item in options if abs(item - value) > 1e-9]
    return rng.choice(candidates) if candidates else value + 1


def _answer_kind(text: str) -> str:
    """Phân loại nhanh dạng đáp án để chọn phương án nhiễu cùng 'hình dạng'."""
    if _as_number(text) is not None:
        return "number"
    if re.fullmatch(r"[^A-Za-z]*[A-Za-z][^A-Za-z]*", str(text or "")):
        return "symbol"  # biến đơn lẻ: x, y, n...
    if re.search(r"[A-Za-z]", str(text or "")):
        return "expression"  # biểu thức đại số
    return "text"


def make_options(
    question: BankQuestion, rng: Optional[random.Random] = None, count: int = 4
) -> Optional[tuple[list[dict[str, str]], str]]:
    """Tạo 4 phương án A/B/C/D từ đáp án các câu cùng chủ đề/độ khó.

    Ưu tiên phương án nhiễu cùng "hình dạng" với đáp án đúng (số với số, biểu
    thức với biểu thức) để câu trắc nghiệm không vô nghĩa về mặt sư phạm.
    """
    rng = rng or random
    bank = get_bank()
    pool = list(bank.by_bucket.get((question.topic, question.difficulty), []))
    if len(pool) < count:
        pool = list(bank.by_topic.get(question.topic, []))
    rng.shuffle(pool)

    correct = question.answer.strip()
    correct_norm = _norm(correct)
    correct_kind = _answer_kind(correct)
    correct_number = _as_number(correct)

    def _acceptable(candidate: str) -> bool:
        candidate_norm = _norm(candidate)
        if not candidate_norm or candidate_norm in seen:
            return False
        if _same_value(candidate, correct):
            return False
        return True

    seen = {correct_norm}
    distractors: list[str] = []

    # Lượt 1: cùng dạng, cùng môn; lượt 2: cùng dạng; lượt 3: bất kỳ.
    passes = (
        [item for item in pool if item.subject == question.subject and _answer_kind(item.answer) == correct_kind],
        [item for item in pool if _answer_kind(item.answer) == correct_kind],
        pool,
    )
    for candidates in passes:
        for item in candidates:
            candidate = item.answer.strip()
            if not _acceptable(candidate):
                continue
            if correct_number is not None:
                candidate_number = _as_number(candidate)
                if candidate_number is not None and abs(candidate_number) > max(10.0, abs(correct_number) * 100):
                    continue  # tránh phương án quá xa rời rạc
            seen.add(_norm(candidate))
            distractors.append(candidate)
            if len(distractors) >= count - 1:
                break
        if len(distractors) >= count - 1:
            break

    if len(distractors) < count - 1:
        return None

    entries: list[tuple[str, bool]] = [(text, False) for text in distractors]
    entries.append((correct, True))
    rng.shuffle(entries)

    labels = "ABCD"
    options: list[dict[str, str]] = []
    correct_id = ""
    for index, (text, is_correct) in enumerate(entries):
        label = labels[index]
        options.append({"id": label, "text": text})
        if is_correct:
            correct_id = label
    return options, correct_id


def _same_value(left: str, right: str) -> bool:
    left_num = _as_number(left)
    right_num = _as_number(right)
    if left_num is not None and right_num is not None:
        return abs(left_num - right_num) <= 1e-9
    return _norm(left) == _norm(right)


def make_true_false(
    question: BankQuestion, rng: Optional[random.Random] = None
) -> tuple[str, str]:
    """Sinh câu đúng/sai từ một câu trong ngân hàng.

    Trả về ``(statement, correct_answer)`` với ``correct_answer`` là ``"true"``
    hoặc ``"false"`` (server giữ, client không thấy trước khi nộp).
    """
    rng = rng or random
    truth = rng.random() < 0.5
    numeric = _as_number(question.answer)

    if numeric is not None:
        shown = numeric if truth else _perturb_number(numeric, rng)
        shown_text = _format_number(shown)
    else:
        if truth:
            shown_text = question.answer.strip()
        else:
            pool = [
                item.answer.strip()
                for item in get_bank().by_topic.get(question.topic, [])
                if not _same_value(item.answer, question.answer)
            ]
            shown_text = rng.choice(pool) if pool else question.answer.strip() + " (sai)"

    statement = (
        f"{question.question}\n\n"
        f"**Khẳng định:** kết quả của bài toán là ${shown_text}$."
    )
    return statement, "true" if truth else "false"


def answer_pool_size(topic: str, difficulty: str) -> int:
    bank = get_bank()
    return len(bank.by_bucket.get((normalize_topic(topic), normalize_difficulty(difficulty)), []))
