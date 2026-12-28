"""Cấu hình backend cho MathMind AI (tái sử dụng từ CLI core)."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent.parent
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
# Hình vẽ do geometry_pipeline (dùng config.py gốc) ghi vào <project_root>/data/figures.
# Backend phải mount đúng thư mục đó thì URL /figures/... mới phục vụ được ảnh.
FIGURE_DIR = BASE_DIR.parent / "data" / "figures"

# ---------------------------------------------------------------------------
# Database
# ---------------------------------------------------------------------------
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./data/mathmind.db")

# ---------------------------------------------------------------------------
# LLM / Provider
# ---------------------------------------------------------------------------
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "groq")
LLM_MODEL = os.getenv("LLM_MODEL", "")
LLM_FALLBACKS = [
    item.strip()
    for item in os.getenv("LLM_FALLBACKS", "groq,openrouter,qwen,ollama").split(",")
    if item.strip()
]
HARD_PROVIDERS = [
    item.strip()
    for item in os.getenv("HARD_PROVIDERS", "").split(",")
    if item.strip()
]
RETRIEVAL_ONLY = os.getenv("RETRIEVAL_ONLY", "fallback")
AUTO_PROVIDER_ORDER = [
    item.strip()
    for item in os.getenv("AUTO_PROVIDER_ORDER", "groq,qwen,openrouter,ollama").split(",")
    if item.strip()
]

TEMPERATURE = float(os.getenv("TEMPERATURE", "0.2"))
MAX_OUTPUT_TOKENS = int(os.getenv("MAX_OUTPUT_TOKENS", "3000"))
REQUEST_TIMEOUT = float(os.getenv("REQUEST_TIMEOUT", "120"))
LLM_MAX_RETRIES = int(os.getenv("LLM_MAX_RETRIES", "2"))

REASONING_EFFORT = os.getenv("REASONING_EFFORT", "auto")
REASONING_EFFORT_HARD = os.getenv("REASONING_EFFORT_HARD", "high")

# ---------------------------------------------------------------------------
# Provider models (mặc định cho từng provider)
# ---------------------------------------------------------------------------
PROVIDER_MODELS = {
    "groq": os.getenv("GROQ_MODEL", "openai/gpt-oss-120b"),
    "qwen": os.getenv("QWEN_MODEL", "qwen-plus"),
    "openrouter": os.getenv("OPENROUTER_MODEL", "nvidia/nemotron-3-ultra-550b-a55b:free"),
    "ollama": os.getenv("OLLAMA_MODEL", "qwen2.5:7b"),
    "gemini": os.getenv("GEMINI_MODEL", "gemini-3.6-flash"),
    "mistral": os.getenv("MISTRAL_MODEL", "mistral-small-latest"),
    "cloudflare": os.getenv("CLOUDFLARE_MODEL", "@cf/openai/gpt-oss-120b"),
}

# API keys
PROVIDER_KEYS = {
    "groq": os.getenv("GROQ_API_KEY", ""),
    "qwen": os.getenv("DASHSCOPE_API_KEY", ""),
    "openrouter": os.getenv("OPENROUTER_API_KEY", ""),
    "ollama": None,  # không cần key
    "gemini": os.getenv("GEMINI_API_KEY", ""),
    "mistral": os.getenv("MISTRAL_API_KEY", ""),
    "cloudflare": os.getenv("CLOUDFLARE_API_TOKEN", ""),
}

# Base URLs
PROVIDER_BASE_URLS = {
    "groq": os.getenv("GROQ_BASE_URL", "https://api.groq.com/openai/v1"),
    "qwen": os.getenv("DASHSCOPE_BASE_URL", "https://dashscope-intl.aliyuncs.com/compatible-mode/v1"),
    "openrouter": os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1"),
    "ollama": os.getenv("OLLAMA_BASE_URL", "http://localhost:11434/v1"),
    "gemini": os.getenv("GEMINI_BASE_URL", "https://generativelanguage.googleapis.com/v1beta/openai/"),
    "mistral": os.getenv("MISTRAL_BASE_URL", "https://api.mistral.ai/v1"),
    "cloudflare": os.getenv("CLOUDFLARE_BASE_URL", "https://api.cloudflare.com/client/v4/accounts/"),
}

# Daily request limits (client-side quota)
DAILY_REQUEST_LIMITS = {
    "groq": int(os.getenv("GROQ_DAILY_REQUESTS", "900")),
    "qwen": int(os.getenv("QWEN_DAILY_REQUESTS", "900")),
    "openrouter": int(os.getenv("OPENROUTER_DAILY_REQUESTS", "45")),
    "ollama": 0,
    "gemini": int(os.getenv("GEMINI_DAILY_REQUESTS", "250")),
    "mistral": int(os.getenv("MISTRAL_DAILY_REQUESTS", "500")),
    "cloudflare": int(os.getenv("CLOUDFLARE_DAILY_REQUESTS", "10000")),
}

# Cần account_id cho Cloudflare
CLOUDFLARE_ACCOUNT_ID = os.getenv("CLOUDFLARE_ACCOUNT_ID", "")

SELF_CONSISTENCY = int(os.getenv("SELF_CONSISTENCY", "0"))
SELF_CONSISTENCY_N = int(os.getenv("SELF_CONSISTENCY_N", "3"))
SELF_CONSISTENCY_AUTO_HARD = int(os.getenv("SELF_CONSISTENCY_AUTO_HARD", "0"))

# ---------------------------------------------------------------------------
# Verifier
# ---------------------------------------------------------------------------
VERIFY_ENABLED = int(os.getenv("VERIFY_ENABLED", "1"))
VERIFY_MODE = os.getenv("VERIFY_MODE", "auto")
VERIFY_TIMEOUT = float(os.getenv("VERIFY_TIMEOUT", "5.0"))
VERIFY_MAX_RETRIES = int(os.getenv("VERIFY_MAX_RETRIES", "1"))

# ---------------------------------------------------------------------------
# Retrieval
# ---------------------------------------------------------------------------
EMBEDDING_MODEL = os.getenv("EMBEDDING_MODEL", "bkai-foundation-models/vietnamese-bi-encoder")
TOP_K = int(os.getenv("TOP_K", "8"))
TOP_K_MAX = int(os.getenv("TOP_K_MAX", "16"))
MIN_SCORE = float(os.getenv("MIN_SCORE", "0.25"))
MAX_CONTEXT_CHARS = int(os.getenv("MAX_CONTEXT_CHARS", "600"))
MAX_CONTEXT_CHARS_HARD = int(os.getenv("MAX_CONTEXT_CHARS_HARD", "900"))

# ---------------------------------------------------------------------------
# Security
# ---------------------------------------------------------------------------
ENVIRONMENT = os.getenv("ENVIRONMENT", "development").strip().lower()

# --- Gửi email (quên mật khẩu) qua SMTP ---
# Ví dụ Gmail: SMTP_HOST=smtp.gmail.com, SMTP_PORT=587, SMTP_USER=<email>,
# SMTP_PASSWORD=<mật khẩu ứng dụng 16 ký tự>, SMTP_FROM=<email>.
SMTP_HOST = os.getenv("SMTP_HOST", "").strip()
SMTP_PORT = int(os.getenv("SMTP_PORT", "587"))
SMTP_USER = os.getenv("SMTP_USER", "").strip()
SMTP_PASSWORD = os.getenv("SMTP_PASSWORD", "")
SMTP_FROM = os.getenv("SMTP_FROM", "").strip()
SMTP_USE_TLS = os.getenv("SMTP_USE_TLS", "1").strip().lower() not in {"0", "false", "no"}
SMTP_USE_SSL = os.getenv("SMTP_USE_SSL", "0").strip().lower() in {"1", "true", "yes"}
# URL trang frontend để tạo liên kết đặt lại mật khẩu trong email.
FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:5173").strip().rstrip("/")
SECRET_KEY = os.getenv("SECRET_KEY", "mathmind-dev-secret-key-change-in-production")
ALGORITHM = os.getenv("ALGORITHM", "HS256")
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30"))

if ENVIRONMENT == "production" and (
    SECRET_KEY == "mathmind-dev-secret-key-change-in-production"
    or not SECRET_KEY
):
    raise RuntimeError(
        "PRODUCTION đang dùng SECRET_KEY mặc định. "
        "Đặt SECRET_KEY ngẫu nhiên (python -c \"import secrets; print(secrets.token_hex(32))\") trong .env."
    )

ALLOWED_ORIGINS = [
    origin.strip()
    for origin in os.getenv(
        "ALLOWED_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173,http://localhost,http://127.0.0.1",
    ).split(",")
    if origin.strip()
]

# ---------------------------------------------------------------------------
# Vision / Geometry
# ---------------------------------------------------------------------------
VISION_ENABLED = int(os.getenv("VISION_ENABLED", "1"))
VISION_PROVIDER = os.getenv("VISION_PROVIDER", "gemini,easyocr,pix2text")
VISION_MODEL = os.getenv("VISION_MODEL", "gemini-3.5-flash")
GEOMETRY_ENABLED = int(os.getenv("GEOMETRY_ENABLED", "1"))

# ---------------------------------------------------------------------------
# Ensure directories
# ---------------------------------------------------------------------------
for _path in (DATA_DIR, PROCESSED_DIR, VECTOR_DB_DIR, EVAL_DIR, LOG_DIR, CACHE_DIR, FIGURE_DIR):
    _path.mkdir(parents=True, exist_ok=True)
LOG_DIR.mkdir(parents=True, exist_ok=True)
