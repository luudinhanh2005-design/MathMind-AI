"""Cấu hình trung tâm cho MathMind-AI.

Mọi đường dẫn đều neo theo thư mục gốc của project để script chạy được
từ bất kỳ thư mục nào.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")

# ---------------------------------------------------------------------------
# Đường dẫn dữ liệu
# ---------------------------------------------------------------------------
DATA_DIR = BASE_DIR / "data"
PROCESSED_DIR = DATA_DIR / "processed"
VECTOR_DB_DIR = DATA_DIR / "vector_db"
EVAL_DIR = DATA_DIR / "evaluation"
LOG_DIR = DATA_DIR / "logs"

TRAIN_CSV = PROCESSED_DIR / "algebra_train.csv"
TEST_CSV = PROCESSED_DIR / "algebra_test.csv"
TRAIN_CLASSIFIED_CSV = PROCESSED_DIR / "algebra_train_classified.csv"
MULTILABEL_V1_CSV = PROCESSED_DIR / "algebra_train_multilabel.csv"
MULTILABEL_V2_CSV = PROCESSED_DIR / "algebra_train_multilabel_v2.csv"
MULTILABEL_V3_CSV = PROCESSED_DIR / "algebra_train_multilabel_v3.csv"
GOLD_MULTILABEL_CSV = EVAL_DIR / "gold_multilabel_100.csv"
RAG_EVAL_CSV = EVAL_DIR / "rag_eval_100.csv"

INDEX_PATH = VECTOR_DB_DIR / "algebra.index"
DOCUMENTS_PATH = VECTOR_DB_DIR / "documents.json"
VECTOR_CONFIG_PATH = VECTOR_DB_DIR / "config.json"

# ---------------------------------------------------------------------------
# Retrieval
# ---------------------------------------------------------------------------
EMBEDDING_MODEL = os.getenv(
    "EMBEDDING_MODEL",
    "bkai-foundation-models/vietnamese-bi-encoder",
)
TOP_K = int(os.getenv("TOP_K", "4"))
MIN_SCORE = float(os.getenv("MIN_SCORE", "0.25"))
MAX_CONTEXT_CHARS = int(os.getenv("MAX_CONTEXT_CHARS", "600"))
LABEL_BOOST = float(os.getenv("LABEL_BOOST", "0.03"))
DEDUPE = os.getenv("DEDUPE", "1") not in {"0", "false", "False"}

# ---------------------------------------------------------------------------
# LLM (điền trong .env; mặc định Groq free tier)
# ---------------------------------------------------------------------------
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "groq")
LLM_MODEL = os.getenv("LLM_MODEL", "")
LLM_FALLBACKS = [
    item.strip()
    for item in os.getenv("LLM_FALLBACKS", "qwen,openrouter,ollama").split(",")
    if item.strip()
]
TEMPERATURE = float(os.getenv("TEMPERATURE", "0.2"))
MAX_OUTPUT_TOKENS = int(os.getenv("MAX_OUTPUT_TOKENS", "1200"))
REQUEST_TIMEOUT = float(os.getenv("REQUEST_TIMEOUT", "120"))

# Giới hạn quota ước tính theo ngày cho từng provider (0 = không giới hạn).
DAILY_REQUEST_LIMITS = {
    "groq": int(os.getenv("GROQ_DAILY_REQUESTS", "900")),
    "qwen": int(os.getenv("QWEN_DAILY_REQUESTS", "900")),
    "openrouter": int(os.getenv("OPENROUTER_DAILY_REQUESTS", "45")),
    "ollama": 0,
}

# ---------------------------------------------------------------------------
# Tiện ích
# ---------------------------------------------------------------------------
def ensure_dirs() -> None:
    for path in (PROCESSED_DIR, VECTOR_DB_DIR, EVAL_DIR, LOG_DIR):
        path.mkdir(parents=True, exist_ok=True)


def setup_utf8() -> None:
    """Tránh lỗi UnicodeEncodeError trên console Windows (cp1252)."""
    for stream in (sys.stdout, sys.stderr, sys.stdin):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
