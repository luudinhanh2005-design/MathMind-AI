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
MODELS_DIR = BASE_DIR / "models"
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
TOP_K = int(os.getenv("TOP_K", "8"))
# Trần số bài tham khảo khi bài khó cần gấp đôi ngữ cảnh.
TOP_K_MAX = int(os.getenv("TOP_K_MAX", "16"))
MIN_SCORE = float(os.getenv("MIN_SCORE", "0.25"))
MAX_CONTEXT_CHARS = int(os.getenv("MAX_CONTEXT_CHARS", "600"))
# Bài khó được đọc lời giải tham khảo dài hơn (nhiều bước biến đổi hơn).
MAX_CONTEXT_CHARS_HARD = int(
    os.getenv("MAX_CONTEXT_CHARS_HARD", str(MAX_CONTEXT_CHARS * 3 // 2))
)
MAX_RAG_CONTEXT_CHARS = int(os.getenv("MAX_RAG_CONTEXT_CHARS", "3600"))
LABEL_BOOST = float(os.getenv("LABEL_BOOST", "0.03"))
LEXICAL_BOOST = float(os.getenv("LEXICAL_BOOST", "0.15"))
DEDUPE = os.getenv("DEDUPE", "1") not in {"0", "false", "False"}
# V2 hybrid retrieval: FAISS (dense) + BM25 (sparse) + RRF, reranker tùy chọn.
RAG_BACKEND = os.getenv("RAG_BACKEND", "hybrid").strip().lower()
if RAG_BACKEND not in {"faiss", "hybrid"}:
    RAG_BACKEND = "hybrid"
RAG_BM25_ENABLED = os.getenv("RAG_BM25_ENABLED", "1") not in {"0", "false", "False"}
RAG_RERANKER_ENABLED = os.getenv("RAG_RERANKER_ENABLED", "0") not in {"0", "false", "False"}
RAG_RRF_K = int(os.getenv("RAG_RRF_K", "60"))
RAG_RERANKER_MODEL = os.getenv("RAG_RERANKER_MODEL", "BAAI/bge-reranker-v2-m3")
RAG_RERANKER_ALLOW_DOWNLOAD = os.getenv(
    "RAG_RERANKER_ALLOW_DOWNLOAD", "0"
) not in {"0", "false", "False"}
RAG_RERANKER_TOP_N = int(os.getenv("RAG_RERANKER_TOP_N", "20"))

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
# Thứ tự provider riêng cho bài khó. Để trống = dùng LLM_PROVIDER như bình thường.
# Ví dụ: HARD_PROVIDERS=groq,qwen,ollama (chỉ nên bật khi còn quota).
HARD_PROVIDERS = [
    item.strip()
    for item in os.getenv("HARD_PROVIDERS", "").split(",")
    if item.strip()
]

# Chế độ chỉ tra cứu (không gọi LLM):
#   always   - luôn trả các bài tương tự, không sinh lời giải mới
#   fallback - chỉ dùng khi tất cả provider đều thất bại (mặc định)
#   off      - không dùng chế độ này
RETRIEVAL_ONLY = os.getenv("RETRIEVAL_ONLY", "fallback").strip().lower()
if RETRIEVAL_ONLY not in {"always", "fallback", "off"}:
    RETRIEVAL_ONLY = "fallback"

# Khi LLM_PROVIDER=auto, thử lần lượt theo thứ tự này. Provider hết quota hoặc
# chưa có key sẽ tự bị bỏ qua trong router.
AUTO_PROVIDER_ORDER = [
    item.strip()
    for item in os.getenv(
        "AUTO_PROVIDER_ORDER", "groq,gemini,openrouter,mistral,cloudflare,qwen,ollama"
    ).split(",")
    if item.strip()
]
TEMPERATURE = float(os.getenv("TEMPERATURE", "0.2"))
MAX_OUTPUT_TOKENS = int(os.getenv("MAX_OUTPUT_TOKENS", "3000"))
MAX_TRUNCATION_TOKENS = int(os.getenv("MAX_TRUNCATION_TOKENS", "32000"))
REQUEST_TIMEOUT = float(os.getenv("REQUEST_TIMEOUT", "120"))
LLM_MAX_RETRIES = int(os.getenv("LLM_MAX_RETRIES", "2"))
# Reasoning effort hợp lệ theo API OpenAI-compatible. "auto" (hoặc giá trị lạ)
# nghĩa là KHÔNG gửi tham số này, tránh lỗi 400 từ provider.
VALID_REASONING_EFFORTS = ("none", "low", "medium", "high")


def _normalize_reasoning(value: str) -> str:
    value = str(value).strip().lower()
    return value if value in VALID_REASONING_EFFORTS else ""


REASONING_EFFORT = _normalize_reasoning(os.getenv("REASONING_EFFORT", "auto"))
# Bài khó dùng mức reasoning cao hơn (chỉ áp dụng khi không có giá trị toàn cục).
REASONING_EFFORT_HARD = _normalize_reasoning(
    os.getenv("REASONING_EFFORT_HARD", "high")
)
# Self-consistency: chạy LLM N lần và bỏ phiếu đáp án. Chỉ bật cho bài khó.
SELF_CONSISTENCY = os.getenv("SELF_CONSISTENCY", "0") not in {"0", "false", "False"}
SELF_CONSISTENCY_N = int(os.getenv("SELF_CONSISTENCY_N", "3"))
# Nếu = 1, bài khó tự bật self-consistency kể cả khi SELF_CONSISTENCY=0.
SELF_CONSISTENCY_AUTO_HARD = os.getenv(
    "SELF_CONSISTENCY_AUTO_HARD", "0"
) not in {"0", "false", "False"}
CACHE_ENABLED = os.getenv("CACHE_ENABLED", "1") not in {"0", "false", "False"}
CACHE_TTL_DAYS = int(os.getenv("CACHE_TTL_DAYS", "30"))
# Cache ở tầng câu hỏi đầy đủ (RAM + disk), độc lập provider, giảm thời gian lặp.
QUESTION_CACHE_MAXSIZE = int(os.getenv("QUESTION_CACHE_MAXSIZE", "256"))
# Timeout cho một lần gọi provider (cloud). Ollama nội bộ vẫn dùng timeout này.
PROVIDER_TIMEOUT = float(os.getenv("PROVIDER_TIMEOUT", "30"))
# Deadline mong muốn cho một yêu cầu giải (thông tin cho API/Frontend).
SOLVE_DEADLINE_S = float(os.getenv("SOLVE_DEADLINE_S", "45"))
# Số request giải tối đa chạy đồng thời; tránh dồn rate limit.
SOLVE_MAX_CONCURRENCY = int(os.getenv("SOLVE_MAX_CONCURRENCY", "2"))
SOLVE_QUEUE_TIMEOUT_S = float(os.getenv("SOLVE_QUEUE_TIMEOUT_S", "30"))
# Thời gian "phạt" provider sau khi lỗi kết nối/timeout.
CIRCUIT_BREAKER_S = float(os.getenv("CIRCUIT_BREAKER_S", "60"))
# Cách chạy verifier: inline (mặc định, nhanh nhờ pre-filter) | pool | subprocess.
# pool có timeout cứng nhưng trên Windows spawn lại __main__ nặng, có thể quay vòng timeout.
VERIFY_WORKER = os.getenv("VERIFY_WORKER", "inline").strip().lower()
# Solver-first: SymPy giải trực tiếp bài chắc chắn trước khi gọi LLM.
SOLVER_FIRST_ENABLED = os.getenv("SOLVER_FIRST_ENABLED", "1") not in {"0", "false", "False"}
GEOMETRY_SOLVER_ENABLED = os.getenv("GEOMETRY_SOLVER_ENABLED", "1") not in {"0", "false", "False"}
# RAG relevance gate: bài tham khảo có cosine cao nhất dưới ngưỡng -> bỏ context.
RAG_GATE_COSINE = float(os.getenv("RAG_GATE_COSINE", "0.55"))
# Ẩn đáp án bài tham khảo trong context (A/B experiment, mặc định giữ).
RAG_CONTEXT_SHOW_ANSWERS = os.getenv(
    "RAG_CONTEXT_SHOW_ANSWERS", "1"
) not in {"0", "false", "False"}
# Giới hạn output theo mode để không phình "2 dòng gợi ý" thành 3000 tokens.
MODE_MAX_TOKENS = {
    "learn": int(os.getenv("MAX_OUTPUT_TOKENS_LEARN", "900")),
    "solve": int(os.getenv("MAX_OUTPUT_TOKENS_SOLVE", "1800")),
    "hint": int(os.getenv("MAX_OUTPUT_TOKENS_HINT", "350")),
    "practice": int(os.getenv("MAX_OUTPUT_TOKENS_PRACTICE", "900")),
    "check": int(os.getenv("MAX_OUTPUT_TOKENS_CHECK", "1000")),
    "challenge": int(os.getenv("MAX_OUTPUT_TOKENS_CHALLENGE", "1200")),
}
# Repair: chỉ sinh lại đáp án; không cần lời dài.
REPAIR_MAX_TOKENS = int(os.getenv("REPAIR_MAX_TOKENS", "800"))

# ---------------------------------------------------------------------------
# Ghi log có cấu trúc (mỗi câu trả lời 1 dòng JSONL)
# ---------------------------------------------------------------------------
RUN_LOG_ENABLED = os.getenv("RUN_LOG_ENABLED", "1") not in {"0", "false", "False"}
RUN_LOG_PATH = Path(os.getenv("RUN_LOG_PATH", str(LOG_DIR / "runs.jsonl")))

# ---------------------------------------------------------------------------
# Difficulty-based routing
# ---------------------------------------------------------------------------
# Từ vựng và trọng số nằm trong difficulty_model.py; file dữ liệu
# data/models/difficulty.json được tạo bởi train_difficulty.py.
def classify_difficulty(question: str) -> str:
    """Nhận diện độ khó của đề bài (``"hard"`` hoặc ``"easy"``).

    Dùng mô hình logistic nhỏ trong :mod:`difficulty_model` (đặc trưng bề mặt:
    độ dài, mật độ LaTeX, nhóm chủ đề). Nếu thiếu file trọng số, tự quay về
    luật từ khóa để pipeline vẫn chạy.

    Đo trên 4.996 câu MATH held-out (Level 4-5 = hard): accuracy 66,5%,
    precision 64,5%, recall 75,6% (bản từ khóa cũ: 55,7% / 57,0%).
    Ưu tiên recall vì bỏ sót bài khó tốn kém hơn việc cấp thêm ngữ cảnh.
    """
    from difficulty_model import classify

    return classify(question)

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


# ---------------------------------------------------------------------------
# Các provider dùng model OpenAI-compatible + free tier là chính. Model free
# tier và quota thay đổi theo thời gian; mọi giá trị đều chỉnh được trong .env.
# ---------------------------------------------------------------------------
def cloudflare_base_url(account_id: str) -> str:
    """Ghép base URL Workers AI từ Account ID; rỗng nếu chưa có."""
    account_id = str(account_id or "").strip()
    if not account_id:
        return ""
    return (
        f"https://api.cloudflare.com/client/v4/accounts/{account_id}/ai/v1"
    )


CLOUDFLARE_ACCOUNT_ID = os.getenv("CLOUDFLARE_ACCOUNT_ID", "").strip()

PROVIDER_MODELS = {
    "groq": os.getenv("GROQ_MODEL", "openai/gpt-oss-120b"),
    "qwen": os.getenv("QWEN_MODEL", "qwen-plus"),
    "openrouter": os.getenv(
        "OPENROUTER_MODEL", "nvidia/nemotron-3-ultra-550b-a55b:free"
    ),
    "ollama": os.getenv("OLLAMA_MODEL", "qwen2.5:1.5b"),
    "gemini": os.getenv("GEMINI_MODEL", "gemini-3.6-flash"),
    "mistral": os.getenv("MISTRAL_MODEL", "mistral-small-latest"),
    "cloudflare": os.getenv("CLOUDFLARE_MODEL", "@cf/openai/gpt-oss-120b"),
}

PROVIDER_BASE_URLS = {
    "groq": os.getenv("GROQ_BASE_URL", "https://api.groq.com/openai/v1"),
    "qwen": os.getenv(
        "DASHSCOPE_BASE_URL", "https://dashscope-intl.aliyuncs.com/compatible-mode/v1"
    ),
    "openrouter": os.getenv("OPENROUTER_BASE_URL", "https://openrouter.ai/api/v1"),
    "ollama": os.getenv("OLLAMA_BASE_URL", "http://localhost:11434/v1"),
    "gemini": os.getenv(
        "GEMINI_BASE_URL",
        "https://generativelanguage.googleapis.com/v1beta/openai/",
    ),
    "mistral": os.getenv("MISTRAL_BASE_URL", "https://api.mistral.ai/v1"),
    "cloudflare": os.getenv(
        "CLOUDFLARE_BASE_URL", cloudflare_base_url(CLOUDFLARE_ACCOUNT_ID)
    ),
}

PROVIDER_KEYS = {
    "groq": os.getenv("GROQ_API_KEY", ""),
    "qwen": os.getenv("DASHSCOPE_API_KEY", ""),
    "openrouter": os.getenv("OPENROUTER_API_KEY", ""),
    "ollama": "ollama",  # local, không cần key
    "gemini": os.getenv("GEMINI_API_KEY", ""),
    "mistral": os.getenv("MISTRAL_API_KEY", ""),
    "cloudflare": os.getenv("CLOUDFLARE_API_TOKEN", ""),
}

# Giới hạn quota ước tính theo ngày cho từng provider (0 = không giới hạn).
# Với Cloudflare Workers AI, hạn mức thật tính theo neurons/ngày chứ không
# phải số request; giá trị này chỉ để router tự bỏ qua khi gần hết.
DAILY_REQUEST_LIMITS = {
    "groq": int(os.getenv("GROQ_DAILY_REQUESTS", "900")),
    "qwen": int(os.getenv("QWEN_DAILY_REQUESTS", "900")),
    "openrouter": int(os.getenv("OPENROUTER_DAILY_REQUESTS", "45")),
    "ollama": 0,
    "local": 0,
    "gemini": int(os.getenv("GEMINI_DAILY_REQUESTS", "250")),
    "mistral": int(os.getenv("MISTRAL_DAILY_REQUESTS", "250")),
    "cloudflare": int(os.getenv("CLOUDFLARE_DAILY_REQUESTS", "500")),
}

# --- Model local nạp trực tiếp (Qwen3-4B + LoRA adapter, không cần Ollama) ---
# Chỉ cần thả thư mục adapter (adapter_config.json + adapter_model.safetensors)
# vào MODELS_DIR; LOCAL_ADAPTER để trống nghĩa là tự dò.
LOCAL_ADAPTER = os.getenv("LOCAL_ADAPTER", "").strip()
LOCAL_BASE_MODEL = os.getenv("LOCAL_BASE_MODEL", "").strip()
# Cho phép tải base từ HuggingFace ngay trong lần gọi đầu (mặc định tắt).
LOCAL_ALLOW_DOWNLOAD = os.getenv("LOCAL_ALLOW_DOWNLOAD", "0") == "1"
LOCAL_LOAD_IN_4BIT = os.getenv("LOCAL_LOAD_IN_4BIT", "1") == "1"
LOCAL_MAX_CONTEXT = int(os.getenv("LOCAL_MAX_CONTEXT", "8192"))
LOCAL_MAX_NEW_TOKENS = int(os.getenv("LOCAL_MAX_NEW_TOKENS", "1024"))
LOCAL_ENABLE_THINKING = os.getenv("LOCAL_ENABLE_THINKING", "0") == "1"
# Nạp sẵn model vào VRAM lúc backend khởi động (chậm khởi động nhưng request đầu nhanh).
LOCAL_PRELOAD = os.getenv("LOCAL_PRELOAD", "0") == "1"

# --- Backend suy luận: "gguf" (llama.cpp, nhanh hơn nhiều trên GPU không tensor
# core) hay "hf" (transformers + bitsandbytes). Để trống = tự chọn.
LOCAL_BACKEND = os.getenv("LOCAL_BACKEND", "").strip().lower()
# File .gguf của base model (hoặc bản đã gộp LoRA); trống = tự dò trong MODELS_DIR.
LOCAL_GGUF_MODEL = os.getenv("LOCAL_GGUF_MODEL", "").strip()
# File LoRA GGUF; trống = tự dò *.lora.gguf. Không dùng khi model đã merged.
LOCAL_LORA_GGUF = os.getenv("LOCAL_LORA_GGUF", "").strip()
# Số layer đẩy lên GPU: -1 = tất cả (Qwen3-4B Q4_K_M vừa 6GB), 0 = CPU.
LOCAL_N_GPU_LAYERS = int(os.getenv("LOCAL_N_GPU_LAYERS", "-1"))
# llama-server (OpenAI-compatible) mà backend GGUF gọi tới.
LOCAL_SERVER_PORT = int(os.getenv("LOCAL_SERVER_PORT", "8381"))
LOCAL_SERVER_URL = os.getenv(
    "LOCAL_SERVER_URL", f"http://127.0.0.1:{LOCAL_SERVER_PORT}"
).rstrip("/")
# Tự bật llama-server khi cần (1) hay bắt người dùng tự chạy (0).
LOCAL_AUTO_START = os.getenv("LOCAL_AUTO_START", "1") == "1"
# Đường dẫn llama-server.exe; trống = tự dò trong tools/gguf/bin/llama/ và models/bin/.
LOCAL_SERVER_EXE = os.getenv("LOCAL_SERVER_EXE", "").strip()
# Thời gian chờ server sẵn sàng (giây).
LOCAL_SERVER_STARTUP_S = float(os.getenv("LOCAL_SERVER_STARTUP_S", "180"))

# ---------------------------------------------------------------------------
# Tiện ích
# ---------------------------------------------------------------------------
def runtime_config() -> dict:
    """Cấu hình hiệu lực sau khi đã áp dụng .env (dùng để kiểm tra nhanh)."""
    return {
        "provider": LLM_PROVIDER,
        "fallbacks": LLM_FALLBACKS,
        "models": PROVIDER_MODELS,
        "top_k": TOP_K,
        "top_k_max": TOP_K_MAX,
        "min_score": MIN_SCORE,
        "max_context_chars": MAX_CONTEXT_CHARS,
        "max_context_chars_hard": MAX_CONTEXT_CHARS_HARD,
        "hard_providers": HARD_PROVIDERS,
        "auto_provider_order": AUTO_PROVIDER_ORDER,
        "retrieval_only": RETRIEVAL_ONLY,
        "reasoning_effort": REASONING_EFFORT or "auto (không gửi tham số)",
        "reasoning_effort_hard": REASONING_EFFORT_HARD or "off",
        "self_consistency": SELF_CONSISTENCY,
        "self_consistency_n": SELF_CONSISTENCY_N,
        "self_consistency_auto_hard": SELF_CONSISTENCY_AUTO_HARD,
        "verify_enabled": VERIFY_ENABLED,
        "verify_timeout": VERIFY_TIMEOUT,
        "provider_timeout": PROVIDER_TIMEOUT,
        "verify_worker": VERIFY_WORKER,
        "solver_first_enabled": SOLVER_FIRST_ENABLED,
        "rag_gate_cosine": RAG_GATE_COSINE,
        "rag_context_show_answers": RAG_CONTEXT_SHOW_ANSWERS,
        "solve_max_concurrency": SOLVE_MAX_CONCURRENCY,
        "solve_deadline_s": SOLVE_DEADLINE_S,
        "mode_max_tokens": MODE_MAX_TOKENS,
        "local_max_context": LOCAL_MAX_CONTEXT,
        "local_allow_download": LOCAL_ALLOW_DOWNLOAD,
        "local_backend": LOCAL_BACKEND or "auto",
        "local_gguf_model": LOCAL_GGUF_MODEL,
        "local_n_gpu_layers": LOCAL_N_GPU_LAYERS,
        "local_server_url": LOCAL_SERVER_URL,
        "local_server_auto_start": LOCAL_AUTO_START,
        "local_seed": os.getenv("LOCAL_SEED", ""),
        "geometry_solver_enabled": GEOMETRY_SOLVER_ENABLED,
        "temperature": TEMPERATURE,
        "max_output_tokens": MAX_OUTPUT_TOKENS,
        "local_enable_thinking": LOCAL_ENABLE_THINKING,
        "local_sampling_env": {
            "LOCAL_TEMPERATURE": os.getenv("LOCAL_TEMPERATURE", ""),
            "LOCAL_TOP_P": os.getenv("LOCAL_TOP_P", ""),
            "LOCAL_TOP_K": os.getenv("LOCAL_TOP_K", ""),
            "LOCAL_MIN_P": os.getenv("LOCAL_MIN_P", ""),
            "LOCAL_REPEAT_PENALTY": os.getenv("LOCAL_REPEAT_PENALTY", ""),
            "LOCAL_REPEAT_LAST_N": os.getenv("LOCAL_REPEAT_LAST_N", ""),
            "LOCAL_PRESENCE_PENALTY": os.getenv("LOCAL_PRESENCE_PENALTY", ""),
            "LOCAL_FREQUENCY_PENALTY": os.getenv("LOCAL_FREQUENCY_PENALTY", ""),
            "LOCAL_SEED": os.getenv("LOCAL_SEED", ""),
        },
    }


def ensure_dirs() -> None:
    for path in (PROCESSED_DIR, VECTOR_DB_DIR, EVAL_DIR, LOG_DIR, CACHE_DIR, FIGURE_DIR, MODELS_DIR):
        path.mkdir(parents=True, exist_ok=True)


def setup_utf8() -> None:
    """Tránh lỗi UnicodeEncodeError trên console Windows (cp1252)."""
    for stream in (sys.stdout, sys.stderr, sys.stdin):
        try:
            stream.reconfigure(encoding="utf-8")
        except (AttributeError, ValueError):
            pass
