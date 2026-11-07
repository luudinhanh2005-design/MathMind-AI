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
CACHE_DIR = DATA_DIR / "cache"

TRAIN_CSV = PROCESSED_DIR / "algebra_train.csv"
TEST_CSV = PROCESSED_DIR / "algebra_test.csv"
TRAIN_CLASSIFIED_CSV = PROCESSED_DIR / "algebra_train_classified.csv"
MULTILABEL_V1_CSV = PROCESSED_DIR / "algebra_train_multilabel.csv"
MULTILABEL_V2_CSV = PROCESSED_DIR / "algebra_train_multilabel_v2.csv"
MULTILABEL_V3_CSV = PROCESSED_DIR / "algebra_train_multilabel_v3.csv"
MATH_TRAIN_CSV = PROCESSED_DIR / "math_all_train.csv"
MATH_TEST_CSV = PROCESSED_DIR / "math_all_test.csv"
VIET_GEO_VQA_CSV = PROCESSED_DIR / "viet_geo_vqa.csv"
GOLD_MULTILABEL_CSV = EVAL_DIR / "gold_multilabel_100.csv"
RAG_EVAL_CSV = EVAL_DIR / "rag_eval_100.csv"
HARD_EVAL_CSV = EVAL_DIR / "rag_eval_hard.csv"
GEOMETRY_EVAL_CSV = EVAL_DIR / "rag_eval_geometry.csv"

INDEX_PATH = VECTOR_DB_DIR / "math.index"
DOCUMENTS_PATH = VECTOR_DB_DIR / "documents.json"
VECTOR_CONFIG_PATH = VECTOR_DB_DIR / "config.json"
FIGURE_DIR = DATA_DIR / "figures"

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
LEXICAL_BOOST = float(os.getenv("LEXICAL_BOOST", "0.15"))
DEDUPE = os.getenv("DEDUPE", "1") not in {"0", "false", "False"}

# ---------------------------------------------------------------------------
# LLM (điền trong .env; mặc định Groq free tier)
# ---------------------------------------------------------------------------
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "groq")
LLM_MODEL = os.getenv("LLM_MODEL", "")  # nếu đặt, chỉ override model của provider chính
LLM_FALLBACKS = [
    item.strip()
    for item in os.getenv("LLM_FALLBACKS", "qwen,openrouter,ollama").split(",")
    if item.strip()
]
TEMPERATURE = float(os.getenv("TEMPERATURE", "0.2"))
MAX_OUTPUT_TOKENS = int(os.getenv("MAX_OUTPUT_TOKENS", "3000"))
MAX_TRUNCATION_TOKENS = int(os.getenv("MAX_TRUNCATION_TOKENS", "32000"))
REQUEST_TIMEOUT = float(os.getenv("REQUEST_TIMEOUT", "120"))
LLM_MAX_RETRIES = int(os.getenv("LLM_MAX_RETRIES", "2"))
# Nếu bật, router sẽ ưu tiên model không reasoning khi gặp truncation trên bài khó.
REASONING_EFFORT = os.getenv("REASONING_EFFORT", "auto").strip().lower()
CACHE_ENABLED = os.getenv("CACHE_ENABLED", "1") not in {"0", "false", "False"}
CACHE_TTL_DAYS = int(os.getenv("CACHE_TTL_DAYS", "30"))

# ---------------------------------------------------------------------------
# Verifier (SymPy)
# ---------------------------------------------------------------------------
VERIFY_ENABLED = os.getenv("VERIFY_ENABLED", "1") not in {"0", "false", "False"}
VERIFY_MODE = os.getenv("VERIFY_MODE", "auto").strip().lower()
# > 0: chạy trong tiến trình con để có timeout thật; 0: chạy trực tiếp.
VERIFY_TIMEOUT = float(os.getenv("VERIFY_TIMEOUT", "5"))
VERIFY_MAX_RETRIES = int(os.getenv("VERIFY_MAX_RETRIES", "1"))

# ---------------------------------------------------------------------------
# Hình học 2D + đọc ảnh
# ---------------------------------------------------------------------------
GEOMETRY_ENABLED = os.getenv("GEOMETRY_ENABLED", "1") not in {"0", "false", "False"}
GEOMETRY_MAX_SPEC_TOKENS = int(os.getenv("GEOMETRY_MAX_SPEC_TOKENS", "2500"))
GEOMETRY_TOLERANCE = float(os.getenv("GEOMETRY_TOLERANCE", "0.02"))
GEOMETRY_DPI = int(os.getenv("GEOMETRY_DPI", "200"))

VISION_ENABLED = os.getenv("VISION_ENABLED", "1") not in {"0", "false", "False"}
VISION_PROVIDER = os.getenv("VISION_PROVIDER", "openrouter").strip().lower()
VISION_MODEL = os.getenv(
    "VISION_MODEL", "nvidia/nemotron-3.5-super-vl:free"
).strip()
VISION_MODELS = [
    item.strip()
    for item in os.getenv(
        "VISION_MODELS",
        "nvidia/nemotron-3.5-super-vl:free,google/gemma-4-26b-a4b-it:free",
    ).split(",")
    if item.strip()
]
VISION_MAX_IMAGE_BYTES = int(os.getenv("VISION_MAX_IMAGE_BYTES", str(8 * 1024 * 1024)))


PROVIDER_MODELS = {
    "groq": os.getenv("GROQ_MODEL", "openai/gpt-oss-120b"),
    "qwen": os.getenv("QWEN_MODEL", "qwen-plus"),
    "openrouter": os.getenv(
        "OPENROUTER_MODEL", "nvidia/nemotron-3-ultra-550b-a55b:free"
    ),
    "ollama": os.getenv("OLLAMA_MODEL", "qwen2.5:1.5b"),
}

PROVIDER_BASE_URLS = {
    "groq": os.getenv("GROQ_BASE_URL", "https://api.groq.com/openai/v1"),
    "qwen": os.getenv(
        "DASHSCOPE_BASE_URL", "https://dashscope-intl.aliyuncs.com/compatible-mode/v1"
    ),
    "openrouter": os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1"),
    "ollama": os.getenv("OLLAMA_BASE_URL", "http://localhost:11434/v1"),
}

PROVIDER_KEYS = {
    "groq": os.getenv("GROQ_API_KEY", ""),
    "qwen": os.getenv("DASHSCOPE_API_KEY", ""),
    "openrouter": os.getenv("OPENROUTER_API_KEY", ""),
    "ollama": "ollama",  # local, không cần key
}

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
    for path in (PROCESSED_DIR, VECTOR_DB_DIR, EVAL_DIR, LOG_DIR, CACHE_DIR, FIGURE_DIR):
        path.mkdir(parents=True, exist_ok=True)


def setup_utf8() -> None:
    """Tránh lỗi UnicodeEncodeError trên console Windows (cp1252)."""
    for stream in (sys.stdout, sys.stderr, sys.stdin):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
