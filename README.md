# MathMind-AI

**Vietnamese Math Tutoring Assistant** — RAG + LangGraph agent + fine-tuned LLM.
`Python` · `PyTorch` · `Transformers/PEFT` · `LangGraph` · `FastAPI` · `React` · `FAISS` · `SymPy` · `llama.cpp` · `Docker`

- **RAG:** Built a Vietnamese math retrieval system (BKAI embeddings, FAISS, BM25 + RRF hybrid
  search, optional reranker) that finds similar solved problems to guide the LLM and reduce
  made-up answers.
- **Fine-tuned LLM:** Fine-tuned Qwen3-4B with QLoRA on a self-built Vietnamese math dataset
  (16.5K samples; cleaned, deduplicated, no train/test leakage); merged and quantized (Q4_K_M)
  to write step-by-step solutions locally with llama.cpp.
- **Agent (LangGraph):** Designed a 9-node workflow (retrieve → math tools → local solve →
  evaluate → retry → cloud fallback → verify) that decides when to use tools, retry, or call a
  cloud model.
- **Math tools:** Used SymPy and a geometry solver for problems with exact answers, so the LLM
  only explains the solution.
- **Hallucination control:** Built an evaluator (PASS / NEED_RETRY / NEED_CLOUD) that checks
  answers with verifiable signals (SymPy recomputation, tool cross-check, format and step-count
  checks) instead of the model's own confidence, then retries or escalates to a cloud model
  when needed.
- **Vision (OCR):** Added image input with a VLM that reads the problem, with a preview so users
  can fix OCR errors before solving.
- **Speed & product:** Sped up the local model with a persistent llama.cpp server and 4-bit
  quantization; shipped as a working web app (FastAPI + React) with automated tests.

## Luồng xử lý

```
Câu hỏi
  → BKAI Vietnamese bi-encoder (embedding)
  → FAISS top-k (7.495 bài Vietnamese-MATH)
  → prompt có bài tham khảo
  → Router: Groq → Gemini → OpenRouter → Mistral → Cloudflare → Qwen → Ollama → (retrieval-only khi hết LLM)
  → lời giải + đáp án \boxed{}
  → SymPy verifier (verified / unverified / failed) + retry 1 lần
```

## V2 (local-first Qwen3-4B + LangGraph + Hybrid RAG)

V2 bọc pipeline hiện có, **không retrain và không thay model**:

- Qwen3-4B merged GGUF (`Qwen3-4B-math-v3-merged-Q4_K_M.gguf`) chạy local
  qua llama-server `127.0.0.1:8381`, là provider **chính**.
- Tự dò GPU/VRAM/backend CUDA, chọn `gpu` / `gpu_partial` / `cpu` và ghi rõ lý do.
- LangGraph điều phối: retrieve → math tools → local solve → evaluator →
  retry → cloud (có điều kiện) → verify.
- Hybrid RAG: FAISS + BM25 + RRF; reranker tùy chọn (mặc định tắt).
- Cloud chỉ sau khi local không đạt và theo `AI_MODE`; `local_only` tuyệt đối.
- API mới `/api/ai/*`; `/api/math/*` giữ nguyên tương thích.

Chi tiết: [`docs/V2_ARCHITECTURE_AUDIT.md`](docs/V2_ARCHITECTURE_AUDIT.md) và
[`docs/V2_IMPLEMENTATION.md`](docs/V2_IMPLEMENTATION.md).

## Trạng thái

| Phần | Nội dung | Trạng thái |
|---|---|---|
| 0 | Môi trường, dependencies, git | Xong |
| 1 | Config, đường dẫn, UTF-8 | Xong |
| 2 | Retrieval + test | Xong |
| 3 | Eval set + đo retrieval | Xong |
| 4 | LLM client, router, quota, cache | Xong |
| 5–6 | Prompt, RAG pipeline, `ask.py` | Xong |
| 7 | Đánh giá RAG end-to-end | Xong (chờ API key để chạy) |
| 8 | README, đóng gói | Xong |
| 9 | Verifier SymPy + retry khi sai | Xong |
| 10–11 | Fine-tune 1.5B trên Colab | Tuỳ chọn |
| 12 | Local web UI (FastAPI + SSE streaming) | Xong |

## Yêu cầu

- Windows 10/11, **Python 3.10–3.12** (chưa hỗ trợ 3.13+)
- **Node.js >= 18** (cho frontend)
- RAM tối thiểu 4 GB (khuyến nghị 8 GB)
- Không cần GPU
- Khoảng 2 GB dung lượng cho model embedding + dữ liệu
- Tuỳ chọn: [Ollama](https://ollama.com/download) nếu muốn chạy offline / đọc ảnh đề bài

## Cài đặt

```powershell
cd D:\MathMind-AI
.\setup.ps1
```

`setup.ps1` tự làm: tạo `.venv` → cài torch CPU + `requirements.txt` → `npm install`
cho frontend → tạo `.env` từ `.env.example` → tải trước model embedding (~470 MB)
→ chạy `check_setup.py`.

Tuỳ chọn:

```powershell
.\setup.ps1 -WithOllama    # kèm ollama pull qwen2.5:1.5b + gemma3:4b (OCR ảnh)
.\setup.ps1 -SkipFrontend  # chỉ backend
.\setup.ps1 -SkipModels    # không tải trước model embedding
.\setup.ps1 -SkipCheck     # không chạy check_setup.py
```

> Nếu PowerShell chặn script:
> `Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned -Force`

Hoặc làm thủ công:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install torch --index-url https://download.pytorch.org/whl/cpu
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
cmd /c "cd frontend && npm install"
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -c "from sentence_transformers import SentenceTransformer; from config import EMBEDDING_MODEL; SentenceTransformer(EMBEDDING_MODEL)"
```

Sau đó mở `.env` và điền ít nhất một key:

```dotenv
GROQ_API_KEY=your_key_here
```

Lấy key miễn phí tại <https://console.groq.com/keys>.

Nếu không muốn sửa `.env` thủ công, dùng công cụ nhập key ẩn:

```powershell
# Mặc định Groq; chọn provider khác bằng --provider
.\.venv\Scripts\python.exe set_key.py --provider gemini
.\.venv\Scripts\python.exe set_key.py --provider cloudflare
.\.venv\Scripts\python.exe set_key.py --provider qwen
```

Key không hiện trên màn hình và không bị in đầy đủ sau khi lưu.

### Cài như một package (tuỳ chọn)

```powershell
.\.venv\Scripts\python.exe -m pip install -e .
mathmind "Giải phương trình x^2 - 5x + 6 = 0"
mathmind-eval --limit 5
```

Khi đã cài, có thể chạy `mathmind` từ bất kỳ thư mục nào.

Kiểm tra môi trường:

```powershell
.\.venv\Scripts\python.exe check_setup.py
# Kiểm tra cả kết nối LLM (tốn 1 request nhỏ)
.\.venv\Scripts\python.exe check_setup.py --llm
```

`check_setup.py` trả mã 0 khi sẵn sàng, mã 1 khi còn thiếu file/provider.

Chỉ cần **một** provider là pipeline chạy được. Các provider còn lại là fallback.

### Provider mặc định

| Provider | Model mặc định | Vai trò | Giới hạn client-side |
|---|---|---|---|
| Groq | `openai/gpt-oss-120b` | Chính | 900–1.000 request/ngày (free tier thay đổi theo thời gian) |
| Gemini | `gemini-3.6-flash` | Fallback 1 | ~250 request/ngày tuỳ project/model (chỉnh bằng `GEMINI_DAILY_REQUESTS`) |
| OpenRouter | `nvidia/nemotron-3-ultra-550b-a55b:free` | Fallback 2 | ~50 request/ngày |
| Mistral | `mistral-small-latest` | Fallback 3 | ~250 request/ngày (tuỳ tài khoản) |
| Cloudflare Workers AI | `@cf/openai/gpt-oss-120b` | Fallback 4 | ~500 "request"/ngày client-side (thực tế đếm theo 10.000 neurons/ngày) |
| Qwen / DashScope | `qwen-plus` | Fallback 5 | ~900 request/ngày |
| Ollama | `qwen2.5:1.5b` (`.env.example`) | Offline, máy yếu | Không giới hạn |

Lấy key miễn phí:
- Groq: <https://console.groq.com/keys>
- Gemini: <https://aistudio.google.com/apikey>
- Mistral: <https://console.mistral.ai/api-keys/>
- Cloudflare Workers AI: <https://dash.cloudflare.com/profile/api-tokens> (+ Account ID)
- Qwen: <https://dashscope.console.aliyun.com>

Provider chưa có key sẽ tự bị bỏ qua. **Gemini đi ngược ràng buộc “no Gemini” ban
đầu; dự án hiện hỗ trợ theo yêu cầu người dùng, và vẫn có thể tắt bằng cách không
điền `GEMINI_API_KEY`.**

Có thể đặt `LLM_PROVIDER=auto` để router tự thử theo `AUTO_PROVIDER_ORDER`
(mặc định `groq,gemini,openrouter,mistral,cloudflare,qwen,ollama`), tự bỏ qua
provider chưa có key hoặc hết quota. Xem trạng thái thực tế:

```powershell
.\.venv\Scripts\python.exe ask.py --provider-status
.\.venv\Scripts\python.exe router.py --quota
```

Model free tier thay đổi theo thời gian. Nếu gặp `model_not_found`, lấy danh sách mới:

```powershell
.\.venv\Scripts\python.exe experiments\provider_probe.py groq
```

Đổi model trong `.env`, ví dụ:

```dotenv
GROQ_MODEL=openai/gpt-oss-120b
QWEN_MODEL=qwen-max
```

## Sử dụng

```powershell
# Hỏi một bài
.\.venv\Scripts\python.exe ask.py "Giải phương trình x^2 - 5x + 6 = 0"

# Kèm nguồn tham khảo
.\.venv\Scripts\python.exe ask.py "Tính diện tích hình tròn bán kính 5" --sources

# Chế độ tương tác
.\.venv\Scripts\python.exe ask.py

# Xuất JSON (dùng cho tích hợp khác)
.\.venv\Scripts\python.exe ask.py "..." --json

# Không dùng RAG (so sánh)
.\.venv\Scripts\python.exe ask.py "..." --no-rag

# Không tự vẽ hình (tắt vẽ mặc định)
.\.venv\Scripts\python.exe ask.py "..." --no-draw

# Xem cấu hình hiệu lực sau khi áp dụng .env (TOP_K, reasoning, self-consistency)
.\.venv\Scripts\python.exe ask.py --show-config

# Bật self-consistency (chạy LLM 3 lần, bỏ phiếu đáp án; chậm hơn ~3 lần)
.\.venv\Scripts\python.exe ask.py "..." --self-consistency

# Ép mức reasoning cho Groq gpt-oss
.\.venv\Scripts\python.exe ask.py "..." --reasoning-effort high

# Chỉ tìm bài tương tự, không gọi LLM (retrieval-only)
.\.venv\Scripts\python.exe search_rag.py "Tính diện tích hình tròn bán kính 5"
.\.venv\Scripts\python.exe ask.py "Tính diện tích hình tròn bán kính 5" --no-llm

# Xem thứ tự provider + quota còn lại
.\.venv\Scripts\python.exe ask.py --provider-status

# Kiểm tra provider/quota
.\.venv\Scripts\python.exe router.py --quota
.\.venv\Scripts\python.exe router.py --prompt "1+1 bằng mấy?"
```

### Ollama offline

```powershell
ollama pull qwen2.5:1.5b
ollama serve
```

Sau đó thêm `ollama` vào `LLM_FALLBACKS` (mặc định đã có).

### Máy yếu không GPU (cloud-first + retrieval-only)

Nút thắt của máy yếu là **sinh lời giải bằng LLM**. Embedding + FAISS + SymPy
verifier đều chạy CPU được, nên cấu hình khuyến nghị là **local RAG + LLM free**:

```dotenv
LLM_PROVIDER=groq
LLM_FALLBACKS=openrouter,qwen,ollama
RETRIEVAL_ONLY=fallback
```

Thứ tự khi hết quota/key: Groq → Gemini → OpenRouter → Mistral → Cloudflare → Qwen → Ollama → retrieval-only.
`LLM_PROVIDER=auto` tự thử theo `AUTO_PROVIDER_ORDER` và bỏ qua provider hết
quota/chưa cấu hình.

`RETRIEVAL_ONLY` điều khiển chế độ chỉ tra cứu:

| Giá trị | Ý nghĩa |
|---|---|
| `always` | Luôn chỉ trả bài tương tự, không gọi LLM. |
| `fallback` | Chỉ khi **tất cả** provider đều thất bại (mặc định). |
| `off` | Không dùng; hết LLM thì báo lỗi. |

Không chạy Ollama 7B trên máy yếu. Nếu cần chạy hoàn toàn offline, dùng
`qwen2.5:1.5b` hoặc `qwen2.5:3b` và vẫn giữ retrieval-only làm lưới an toàn.

### Giao diện web (local)

MathMind-AI có local web UI chạy trên chính máy này (chỉ `127.0.0.1`, không mở
ra mạng ngoài, không cần đăng nhập):

```powershell
.\.venv\Scripts\python.exe -m web.server
# hoặc, sau khi pip install -e . :
mathmind-ui
```

Mặc định mở <http://127.0.0.1:8080> (đổi bằng `UI_HOST` / `UI_PORT` trong `.env`).

Tính năng:

- **Streaming token**: lời giải hiện dần, render LaTeX ngay bằng KaTeX (bundle local, không CDN).
- **Kiểm chứng SymPy inline**: chip `verified` / `unverified` / `failed` kèm lý do.
- **Panel nguồn**: điểm số, nhãn, Level, trích đoạn từng bài mẫu.
- **Vẽ hình 2D** và **giải thích chi tiết** ngay trong hội thoại.
- **Đính kèm ảnh đề bài** trong AI Tutor: upload → AI đọc (vision OCR) → bạn kiểm tra/sửa đề → bấm "Giải ngay" (luồng preview an toàn với lỗi OCR).
- **Đọc ảnh đề bài**: đọc bằng vision rồi giải luôn.
- **Lịch sử** lưu SQLite tại `data/ui/history.db` (mở lại, xoá từng mục).
- **Quota theo provider** ngay trên sidebar; **cài đặt** theme sáng/tối, `top_k`, `max_tokens`, `temperature`, reasoning, provider mặc định.
- Máy yếu: chỉ chạy **một** lời giải tại một thời điểm (tuần tự) để không quá tải RAM.

Cấu trúc: `web/server.py` (FastAPI + SSE) · `web/service.py` (singleton `RAGPipeline` + lock) · `web/history.py` (SQLite) · `web/static/` (HTML/CSS/JS + vendor KaTeX, markdown-it, DOMPurify) · test: `tests/test_web_api.py`.

### Đọc ảnh đề bài

Ba cách đọc ảnh, cấu hình bằng `VISION_PROVIDER` trong `.env` (phân tách bằng dấu phẩy, thử lần lượt):

| Giá trị | Mô tả |
|---|---|
| `easyocr` | OCR chữ Việt có dấu + tiếng Anh, chạy CPU — phù hợp đề in/screenshot |
| `easyocr,pix2text` | EasyOCR cho chữ, Pix2Text fallback cho công thức |
| `openrouter` / `ollama` | VLM đọc ảnh (cần `OPENROUTER_API_KEY` hoặc Ollama) |

Cài OCR local (CPU, không cần GPU):

```powershell
pip install -r requirements-ocr.txt
```

Ảnh tối đa 8 MB. Trước khi OCR, ảnh nền tối được tự đảo sang nền trắng, ảnh nhỏ được phóng to và làm nét; kết quả được chuẩn hoá (bỏ `$...$`, `\mathbf{}`, đổi `x²` → `x^2`, sửa nhãn `A/B/C/D`).

### Cấu hình retrieval & routing

| Biến | Mặc định | Ý nghĩa |
|---|---|---|
| `TOP_K` | `8` | Số bài tham khảo cho câu dễ/trung bình. |
| `TOP_K_MAX` | `16` | Trần khi bài khó cần gấp đôi ngữ cảnh. |
| `MAX_CONTEXT_CHARS` | `600` | Độ dài lời giải tham khảo đưa vào prompt (mỗi bài). |
| `MAX_CONTEXT_CHARS_HARD` | `900` | Như trên nhưng cho bài khó. |
| `MIN_SCORE` | `0.25` | Ngưỡng cosine tối thiểu để giữ một bài. |
| `LEXICAL_BOOST` | `0.15` | Trọng số cộng thêm khi khớp từ khóa toán. |
| `HARD_PROVIDERS` | *(trống)* | Thứ tự provider riêng cho bài khó, ví dụ `groq,qwen,ollama`. Để trống = giữ nguyên `LLM_PROVIDER`. |
| `REASONING_EFFORT` | `auto` | `auto` = không gửi tham số (tránh lỗi 400); hoặc `none/low/medium/high`. |
| `REASONING_EFFORT_HARD` | `high` | Mức reasoning riêng cho bài khó khi `REASONING_EFFORT=auto`. |
| `SELF_CONSISTENCY` | `0` | Bật self-consistency cho mọi câu. |
| `SELF_CONSISTENCY_N` | `3` | Số lần sinh để bỏ phiếu. |
| `SELF_CONSISTENCY_AUTO_HARD` | `0` | `1` = tự bật self-consistency cho bài khó. |
| `RETRIEVAL_ONLY` | `fallback` | `always` / `fallback` / `off`: chỉ trả bài tương tự thay vì gọi LLM. |
| `AUTO_PROVIDER_ORDER` | `groq,gemini,openrouter,mistral,cloudflare,qwen,ollama` | Thứ tự thử khi `LLM_PROVIDER=auto`. |

### Cấu hình hiệu năng & độ chính xác (Sprint 0–2)

| Biến | Mặc định | Ý nghĩa |
|---|---|---|
| `MAX_OUTPUT_TOKENS_SOLVE` | `1800` | Giới hạn output cho chế độ Giải (bài khó không bị cắt `\boxed{}`). |
| `MAX_OUTPUT_TOKENS_*` | `900/350/1000/1200` | Giới hạn output cho Learn/Hint/Check/Challenge. |
| `PROVIDER_TIMEOUT` | `30` | Timeout cho một lần gọi provider. |
| `SOLVE_MAX_CONCURRENCY` | `2` | Số request giải tối đa chạy song song; quá tải trả `429`. |
| `SOLVE_QUEUE_TIMEOUT_S` | `30` | Chờ slot giải bao lâu trước khi từ chối. |
| `CIRCUIT_BREAKER_S` | `60` | Phạt provider bao nhiêu giây sau lỗi kết nối/timeout. |
| `VERIFY_WORKER` | `inline` | Cách chạy verifier: `inline` (nhanh nhờ pre-filter) / `subprocess` / `pool`. |
| `SOLVER_FIRST_ENABLED` | `1` | SymPy giải trực tiếp bài chắc chắn trước khi gọi LLM. |
| `RAG_GATE_COSINE` | `0.55` | Bài tham khảo cosine cao nhất dưới ngưỡng -> bỏ context. |
| `RAG_CONTEXT_SHOW_ANSWERS` | `1` | `0` = ẩn đáp án bài tham khảo trong context (A/B test). |
| `QUESTION_CACHE_MAXSIZE` | `256` | Cache RAM ở tầng câu hỏi. |

**Solver-first**: với phương trình/hệ/bất phương trình một ẩn chắc chắn, SymPy
giải trực tiếp. LLM chỉ viết lời giải dẫn tới đáp án đó. Nếu model đưa đáp án
khác, `\boxed{}` cuối được thay bằng đáp án tất định. Kiểm chứng được báo
`method="sympy_solve"`, `status="verified"`.

**Verify fail-fast**: word problem / chứng minh / không có phương trình -> `unverified`
tức thì (<1ms) thay vì treo SymPy. Bài toán có phương trình/bất đẳng thức -> kiểm
chứng bằng SymPy, dưới 1 giây. Chỉ `subprocess`/`pool` khi cần timeout cứng.

**Vẽ hình** là on-demand: UI nút "Vẽ hình" gọi `POST /api/math/figure`, không chặn
lời giải.

### Kiểm thử hồi quy local

```powershell
python check_regression.py                # pytest (bắt buộc) + bench 10 câu
python check_regression.py --skip-bench   # chỉ pytest, không cần LLM
python check_regression.py --save-baseline
```

### Smoke test end-to-end

Khi backend đang chạy (`.\start_all.ps1` hoặc Docker), kiểm tra nhanh toàn luồng:

```powershell
.\smoke_e2e.ps1                         # 7 bước: health, register, login, solve, gamification, courses, admin
```

### Chạy bằng Docker

Yêu cầu: Docker + Docker Compose. Image backend tự cài đầy đủ phụ thuộc (torch, FAISS);
FAISS index và dữ liệu RAG được mount từ `./data` vào container. Trước lần đầu chạy,
đảm bảo `data/vector_db/` tồn tại (tạo bằng `python build_vector_db.py`).

```powershell
# 1. Chuẩn bị biến môi trường (nếu chưa có .env, dùng mặc định development)
copy .env.example .env
# 2. Khởi động toàn hệ thống (backend + frontend)
docker compose up --build
# Hoặc chạy nền:
docker compose up -d --build
```

Mở: <http://localhost> (nginx phục vụ frontend, `/api/...` proxy vào backend, cổng 8000).

Cấu hình production — **bắt buộc**:

```powershell
# Tạo SECRET_KEY ngẫu nhiên:
python -c "import secrets; print(secrets.token_hex(32))"
# .env:
ENVIRONMENT=production
SECRET_KEY=<chuỗi-ngẫu-nhiên>
ALLOWED_ORIGINS=https://your-domain.example.com
```

Nếu `ENVIRONMENT=production`, app từ chối khởi động khi `SECRET_KEY` đang ở giá trị
mặc định. `ALLOWED_ORIGINS` khai báo danh sách domain được phép gọi API (phân cách phẩy).

Cổng mặc định: backend `8000`, frontend `80`. Đổi qua `BACKEND_PORT`, `FRONTEND_PORT`
trong `.env`. Dừng: `docker compose down`.

Phân loại dễ/khó dùng `classify_difficulty()` trong `config.py`, gọi mô hình nhỏ
trong `difficulty_model.py` (đặc trưng: độ dài, mật độ LaTeX, số biểu thức, nhóm
chủ đề). Trọng số nằm ở `data/models/difficulty.json`, tạo lại bằng
`train_difficulty.py`. Bài khó lấy gấp đôi ngữ cảnh và dùng mức reasoning cao hơn.

Đo trên 4.996 câu MATH held-out (`Level 4-5` = hard):

| Bản | Accuracy | Precision | Recall |
|---|---|---|---|
| Từ khóa cũ | 55,7% | 56,3% | 57,0% |
| Mô hình hiện tại | **66,5%** | **64,5%** | **75,6%** |

Ưu tiên recall: bỏ sót bài khó (đi nhánh dễ) tốn kém hơn việc cấp thêm ngữ cảnh
cho một bài dễ. Kiểm tra lại bất cứ lúc nào:

```powershell
.\.venv\Scripts\python.exe validate_difficulty.py --csv data/processed/math_all_test.csv
```

## Đánh giá

```powershell
# Retrieval (không cần API key)
.\.venv\Scripts\python.exe evaluate_retrieval.py

# RAG end-to-end (cần API key hoặc Ollama)
.\.venv\Scripts\python.exe evaluate_rag.py --limit 20

# Song song cho provider cloud (Ollama nên để workers=1)
.\.venv\Scripts\python.exe evaluate_rag.py --limit 20 --workers 3

# Chạy tiếp: bỏ qua các câu đã chấm xong trong file predictions cũ
.\.venv\Scripts\python.exe evaluate_rag.py --limit 20 --resume

# So sánh không dùng RAG
.\.venv\Scripts\python.exe evaluate_rag.py --limit 20 --no-rag
```

Kết quả được ghi lại **sau mỗi câu**, nên có thể Ctrl+C giữa chừng mà không mất
phần đã chấm. Báo cáo có thêm cột `difficulty` và mục `by_difficulty` để so sánh
nhánh dễ/khó.

### So sánh 2 lần eval

```powershell
.\.venv\Scripts\python.exe compare_reports.py old_report.json new_report.json
# Ghi ra Markdown để dán vào báo cáo
.\.venv\Scripts\python.exe compare_reports.py old.json new.json --markdown compare.md
```

Script in bảng chênh lệch accuracy/latency/token theo Level và độ khó, kèm phần
**cấu hình thay đổi** giữa hai lần chạy.

### Phân tích câu sai

```powershell
.\.venv\Scripts\python.exe analyze_errors.py data/evaluation/hard_predictions.csv --eval-csv data/evaluation/rag_eval_hard.csv
```

Gom câu sai theo Level/type/trạng thái kiểm chứng, gắn nhãn lý do (bị cắt token,
không trích được đáp án, bài chữ/đơn vị, sai nội dung toán) và in mẫu để đọc.

### Log có cấu trúc

Mỗi lần trả lời ghi một dòng vào `data/logs/runs.jsonl`:

```json
{"ts": "...", "git_commit": "46b1e80", "config_hash": "52c7de98da9f",
 "source": "eval", "provider": "ollama", "model": "qwen2.5:7b",
 "latency": 60.7, "difficulty": "hard", "top_k": 16,
 "verification": "unverified", "total_tokens": 1234, "prompt_version": "7f7916ee"}
```

Tắt bằng `RUN_LOG_ENABLED=0`. Log không bao giờ làm hỏng câu trả lời (lỗi ghi bị bỏ qua).

Baseline retrieval hiện tại trên 100 câu test (91 câu có nhãn để chấm):

| Chỉ số | Kết quả |
|---|---|
| Coverage@4 (có ít nhất 1 bài) | **100%** |
| Label hit@1 | **95,6%** |
| Label hit@4 | **98,9%** |
| Label MRR | **0,970** |
| Cosine top-1 trung bình | 0,705 |

Retrieval dùng hybrid rerank: cosine của BKAI + boost nhãn + boost khớp từ khoá toán
(`LEXICAL_BOOST=0.15`). Nhờ vậy các câu ngắn như "diện tích hình tròn bán kính 5"
trả về đúng nhóm hình học thay vì bài cùng động từ "tính".

`Answer hit@4` chỉ 5% vì tập test là bài **khác** tập train; trùng đáp án cuối không phải thước đo tốt cho mức tương đồng đề bài. Dùng `label hit` và đánh giá end-to-end thay thế.

### Kết quả end-to-end (Groq `openai/gpt-oss-120b`)

| Lần chạy | Số câu | Kết quả |
|---|---|---|
| 1 | 20 | 20/20 đúng |
| 2 | 40 | 40/40 đúng |
| 3 | 100 | 98/100 đúng |
| 4 (sau khi sửa lỗi chấm) | 87 | 86/86 câu chấm được đúng, 1 câu hết quota |
| 5 (quota reset, verifier + sửa chấm) | 100 | **99/100 đúng**, 1 câu bị cắt |

Hai lỗi ở lần 3 đã được sửa:

- `\frac83` không được chuẩn hoá thành `8/3`.
- Câu Level 5 bị cắt vì hết 3.000 token; router giờ tự tăng lên 6.000 → 12.000 → 16.000 token.

Lần 4 dừng ở câu 87 vì **hết quota token/ngày** của cả Groq và OpenRouter free tier, không phải lỗi code.

Lần 5 đã chấm đủ 100 câu. Câu sai duy nhất (Level 5, đếm tam giác Pythagore) bị
`truncated`: model reasoning dùng hết ngân sách token trước khi kịp đưa `\boxed{}`.
Đây là giới hạn của model reasoning trên free tier, không phải lỗi verifier; eval giờ
ghi rõ cột `truncated` và in `SAI (CẮT)`. Tăng `MAX_TRUNCATION_TOKENS` hoặc fallback
sang model không reasoning sẽ xử lý được, nhưng tốn quota hơn.

Kết quả được ghi vào:

- `data/evaluation/rag_report.json`
- `data/evaluation/rag_predictions.csv`

### Kiểm chứng đáp án bằng SymPy

Sau khi trích `\boxed{}`, pipeline kiểm chứng đáp án bằng SymPy (miễn phí, không gọi API):

| Trạng thái | Ý nghĩa |
|---|---|
| `verified` | Thay nghiệm vào phương trình/hệ đều thỏa mãn. |
| `failed` | Chắc chắn không thỏa mãn, kể cả nghiệm ngoại lai (mẫu số bằng 0). |
| `unverified` | Không đủ chắc chắn: bài đếm, chứng minh, đại lượng suy ra, hình học chưa đủ dữ kiện... |

Nguyên tắc thiết kế: **thà `unverified` còn hơn `failed` sai**. Verifier chỉ kết luận
`failed` khi đã trích chắc chắn phương trình, parse được đáp án và phép thế cho kết quả
khác 0 rõ ràng. Vì vậy false negative trên câu đã đúng phải bằng 0.

Verifier cũng không kết luận `failed` chỉ vì đề *có* dấu bất phương trình: dấu đó có
thể là điều kiện phụ (`cho x > 0`) hoặc ràng buộc của bài đếm (`bao nhiêu số nguyên
n thỏa mãn ... < 25`). Chỉ khi đề thực sự hỏi giải bất phương trình, hoặc đáp án tự nó
là bất phương trình/khoảng nghiệm, nhánh bất phương trình mới chạy.

Khi verifier báo `failed`, pipeline gửi lại lời giải kèm lý do và yêu cầu model sửa
đúng **một lần** (`VERIFY_MAX_RETRIES=1`). Nếu lần sửa vẫn `failed`, đáp án được giữ
lại và CLI in cảnh báo `[✗]`.

Cấu hình trong `.env`:

| Biến | Mặc định | Ý nghĩa |
|---|---|---|
| `VERIFY_ENABLED` | `1` | Bật/tắt kiểm chứng. |
| `VERIFY_MODE` | `auto` | `auto` hoặc `off`. |
| `VERIFY_TIMEOUT` | `5` | Giây; chạy SymPy trong tiến trình con để không treo CLI. `0` = chạy trực tiếp (dùng cho batch). |
| `VERIFY_MAX_RETRIES` | `1` | Số lần nhờ LLM sửa khi `failed`. |

Đo offline trên 100 dự đoán của lần chạy đầy đủ (không tốn API):

```powershell
.\.venv\Scripts\python.exe experiments\verify_predictions.py
```

| Chỉ số | Kết quả |
|---|---|
| Verified | 2/100 (2%) |
| Failed | 0/100 |
| Unverified | 98/100 (98%) |
| False negative thô (đúng nhưng bị `failed`) | **0/100 (0%)** |

Tỉ lệ `unverified` cao là dự kiến: phần lớn eval set là bài đếm, bài chữ, hình học và
đại lượng suy ra, không phải dạng "giải phương trình" thuần túy. Verifier cố tình không
đoán bừa. Báo cáo chi tiết ở `data/evaluation/verifier_report.json`.

Ngoài ra `evaluate_rag.py` vẫn giữ một guard: nếu đáp án khớp reference nhưng verifier
báo `failed`, trạng thái được hạ xuống `unverified` và **false negative thô vẫn được
ghi riêng** trong cột `verification_raw_status` / `rag_report.json`.

### Kiểm chứng ràng buộc toán học (`math_constraints/`)

`math_constraints/` là lớp kiểm tra deterministic (không gọi LLM, không thêm token,
không sửa đáp án) dùng để chặn các đáp án vi phạm điều kiện toán học chắc chắn.
Mặc định `UNKNOWN` (không đủ dữ kiện); chỉ kết luận `FAIL` khi chắc chắn, mục tiêu
là false-reject = 0%.

**Các rule chính (mã và module):**

| Rule | Nhóm | Ý nghĩa | Module |
|---|---|---|---|
| DOM-01..11 | miền xác định | mẫu ≠ 0, căn ≥ 0, log > 0, tan/cot xác định, độ dài/tích thể tích > 0, xác suất ∈ [0,1], hệ số lượng giác ∈ [-1,1], chữ số, số nguyên, vận tốc | `domain.py` |
| EXO-01..03 | nghiệm ngoại lai | thế nghiệm vào phương trình gốc, nghiệm phức, ngoài khoảng | `roots.py` |
| ALG-01..05 | đại số | Δ, Vieta, dấu nghiệm, tham số (a=0), |kc|sin x + b cos x| ≤ c | `algebra_rules.py` |
| GEO-01..24+ | hình học | bất đẳng thức tam giác, góc, tiếp xúc, Heron, … | `geometry_rules.py` |
| EQV-01/02 | tương đương | hiệu biểu thức rút gọn = 0; numeric spot-check 10 điểm | `equivalence.py` |
| SET-01 | tập nghiệm | khoảng/đoạn/hợp/giao/`R \\ {0}`/tập hữu hạn | `intervals.py` |
| UNIT-01/02 | đơn vị | quy đổi cùng chiều trước khi so; cảnh báo trộn đơn vị (advisory) | `units.py` |
| TRG-01/02 | lượng giác | sin/cos trong [-1,1]; độ–radian mơ hồ → UNKNOWN | `trig_rules.py` |
| CMP-01 | đầy đủ nghiệm | phát hiện đáp án **thiếu nghiệm** của phương trình đa thức/hữu tỉ bậc ≤ 4 | `completeness.py` |
| SBOX-00 | hạ tầng | vượt budget/timeout trong sandbox → UNKNOWN | `sandbox.py`, `pipeline.py` |

**Pipeline** (`pipeline evaluate_answer`) chạy theo thứ tự:
Pre-solve → CMP-01 → Roots → Answer → TRG-01/02, dừng sớm khi chắc chắn `FAIL`.
Mọi bước nặng chạy trong worker sandbox (subprocess + timeout 1.5 s + complexity gate),
để biểu thức xấu không treo request (Windows không có `signal.alarm`).

**Cấu hình trong `.env`:**

| Biến | Mặc định | Ý nghĩa |
|---|---|---|
| `MATH_CONSTRAINTS_P2_ENABLED` | `1` | ALG-01/02 (đã đạt ngưỡng GO: catch 100%, false-reject 0%, p95 ≈ 15ms). |
| `MATH_CONSTRAINTS_PIPELINE` | `0` | Bật pipeline gom Pre-solve → CMP → Roots → Answer → Trig. Nên gọi `math_constraints.warmup()` lúc startup. |
| `MATH_CONSTRAINTS_CMP_ENABLED` | `0` | CMP-01 phát hiện thiếu nghiệm (chỉ phương trình đa thức/hữu tỉ bậc ≤ 4). |
| `ANSWER_SETS_ENABLED` | `0` | So tập nghiệm/khoảng trong `answer_equivalence.compare_answers` (SET-01). |
| `MATH_CONSTRAINTS_ADVISORY` | `0` | Ghi log làn B, không đổi `certain`/status. |

Thứ tự rollout khuyến nghị: `CMP_ENABLED=1` → theo dõi false-reject; sau đó
`ANSWER_SETS_ENABLED=1`; cuối cùng `PIPELINE=1`. Rollback chỉ cần đặt env về `0`.

Chạy benchmark deterministic (không gọi LLM):

```powershell
$env:PYTHONPATH='E:\MathMind-AI'
$env:PYTHONIOENCODING='utf-8'
.\.venv\Scripts\python.exe scripts\evaluate_constraints.py --min-trap 95 --max-false-reject 0 --show-failures
```

Khi branch này được merge vào CI, bước benchmark trong
`.github/workflows/ci.yml` sẽ chặn build nếu trap < 95% hoặc valid false-reject > 0.

### Kiểm chứng hình học 2D

`geometry_verify.py` tính giá trị kỳ vọng cho một số dạng hình học phẳng có công thức
và dữ kiện số rõ ràng, rồi để `verifier.py` so khớp với đáp án:

- diện tích / chu vi hình tròn từ bán kính, đường kính hoặc hai đầu đường kính (toạ độ);
- diện tích / chu vi hình chữ nhật, hình vuông;
- diện tích tam giác từ đáy–chiều cao hoặc ba cạnh (Heron), chu vi tam giác;
- độ dài đoạn thẳng từ toạ độ hai điểm, cạnh huyền tam giác vuông;
- góc thứ ba của tam giác khi biết hai góc;
- tổng các góc trong của đa giác.

Quy tắc an toàn: module **chỉ nâng lên `verified` khi chắc chắn**, mọi trường hợp còn
lại (thiếu dữ kiện, đề mơ hồ, có hình vẽ, đáp án không khớp) đều là `unverified`.
Hình học **không bao giờ** trả `failed`. Bài 3D (hình trụ, nón, cầu, thể tích...) bị
loại khỏi phạm vi. Kiểm thử: `tests/test_geometry_verify.py`.

Đo trên 100 reference answer của `rag_eval_geometry.csv`: 3 `verified`, 97 `unverified`,
**0 `failed`**. Tỉ lệ verified thấp là cố ý — phần lớn bài hình học cần hình vẽ hoặc
nhiều bước suy luận, không nằm trong nhóm công thức đóng.

## Cấu trúc project

| File | Vai trò |
|---|---|
| `config.py` | Đường dẫn, model, quota, provider |
| `retrieval.py` | FAISS retrieval, rerank theo nhãn/subject/type/level, format context |
| `build_vector_db.py` | Rebuild FAISS index từ toàn bộ 7 nhóm bài |
| `search_rag.py` | CLI chỉ retrieval |
| `router.py` | Groq-first, fallback, retry, cache |
| `llm_client.py` | Wrapper OpenAI-compatible cho 4 provider |
| `quota.py` | Đếm request theo ngày |
| `cache.py` | Cache phản hồi trên đĩa |
| `prompts.py` | Prompt tiếng Việt (giải, hình học spec, giải thích, vision) |
| `rag_pipeline.py` | Ghép retrieval + LLM + trích `\boxed{}` + tự vẽ hình 2D |
| `ask.py` | CLI chính (`--draw`, `--image`, `--explain`, `--no-draw`) |
| `build_eval_set.py` | Tạo eval set 100 câu từ algebra |
| `build_hard_eval.py` | Tạo eval set Hard (L4–5) + hình học từ MATH |
| `evaluate_retrieval.py` | Đo retrieval |
| `evaluate_rag.py` | Đo end-to-end (song song, resume, lưu sau mỗi câu) |
| `compare_reports.py` | So sánh 2 report eval (accuracy, latency, config) |
| `analyze_errors.py` | Phân tích câu sai theo Level/type/lý do |
| `observability.py` | Ghi log JSONL từng câu (provider, latency, token, verifier) |
| `math_utils.py` | Trích/chuẩn hoá/so sánh đáp án |
| `verifier.py` | Kiểm chứng đáp án bằng SymPy (3 trạng thái, timeout, retry) |
| `geometry_verify.py` | Tính giá trị kỳ vọng hình học 2D đủ dữ kiện (chỉ verified/unverified) |
| `geometry.py` | Chuẩn hoá JSON spec, giải ràng buộc (scipy), đánh giá, render matplotlib |
| `geometry_pipeline.py` | LLM sinh spec JSON → giải ràng buộc → đánh giá → render PNG |
| `vision.py` | Đọc đề từ ảnh qua OpenRouter vision (nemotron/gemma VL) |
| `web/server.py` | Local web UI: FastAPI + SSE streaming, static, API |
| `web/service.py` | Singleton RAGPipeline cho web + lock tuần tự |
| `web/history.py` | SQLite lịch sử hỏi-đáp (`data/ui/history.db`) |
| `explain.py` | Viết lại lời giải chi tiết (sư phạm) |
| `prepare_math_data.py` | Tải 7 nhóm bài Vietnamese-MATH (12.500 bài) |
| `download_viet_geo_vqa.py` | Tải dataset Viet-Geometry-VQA từ Hugging Face (gated) |

Dữ liệu:

- `data/processed/math_all_train.csv` — 7.495 bài train (7 nhóm: algebra, prealgebra, intermediate_algebra, geometry, counting_and_probability, number_theory, precalculus)
- `data/processed/math_all_test.csv` — 4.996 bài test
- `data/processed/viet_geo_vqa.csv` — dataset Viet-Geometry-VQA (tải bằng `download_viet_geo_vqa.py`, cần quyền truy cập gated)
- `data/processed/algebra_train_multilabel_v3.csv` — 1.744 bài algebra (cũ, còn giữ lại)
- `data/evaluation/rag_eval_100.csv` — eval set algebra 100 câu
- `data/evaluation/rag_eval_hard.csv` — eval set Hard Level 4–5 (150 câu, nhiều môn)
- `data/evaluation/rag_eval_geometry.csv` — eval set hình học 100 câu
- `data/vector_db/` — FAISS index 7.495 tài liệu (768 dims) + documents
- `data/figures/` — hình vẽ 2D đầu ra (PNG)

## Tải dataset Viet-Geometry-VQA (bổ sung hình học tiếng Việt)

Dataset này là **gated** (cần đăng ký truy cập trên Hugging Face):

```powershell
# 1. Đăng ký truy cập trên https://huggingface.co/datasets/5CD-AI/Viet-Geometry-VQA
# 2. Tạo token tại https://huggingface.co/settings/tokens
# 3. Tải dataset về
.\.venv\Scripts\python.exe download_viet_geo_vqa.py --hf-token your_hf_token

# Kết quả sẽ lưu tại data/processed/viet_geo_vqa.csv
```

Sau khi tải, bạn có thể hợp nhất vào corpus chính và rebuild FAISS index:

```powershell
# Hợp nhất Viet-Geometry-VQA vào math_all_train.csv (tùy chọn, thủ công)
# Sau đó rebuild index
.\.venv\Scripts\python.exe build_vector_db.py
```

## Cache và quota

- Cache mặc định bật, TTL 30 ngày, lưu ở `data/cache/`.
- Cùng câu hỏi + cùng model → không gọi API lần hai.
- Quota client-side lưu ở `data/logs/quota.json`, tự reset mỗi ngày.
- Gặp HTTP 429 → router đánh dấu provider hết quota và chuyển fallback.
- Đặt `CACHE_ENABLED=0` để tắt cache.

## Giới hạn cần biết

- Corpus hiện có **7.495 bài** (7 nhóm: đại số, tiền đại số, đại số trung gian, hình học, đếm/xác suất, số học, tiền giải tích). Hình học vẫn ít bài tham khảo (870 bài), nên bài hình học khó có thể không có ngữ cảnh gần đúng.
- Vẽ hình 2D hiện chỉ hỗ trợ hình phẳng (tam giác, đường tròn, tứ giác...). Hình không gian (hình trụ, nón, cầu...) chưa hỗ trợ.
- Retrieval tốt không đồng nghĩa lời giải đúng. LLM vẫn có thể sai số học hoặc logic.
- Bài chứng minh / Olympic / bài rất khó: chỉ nên xem là gợi ý, không đảm bảo đúng.
- Đáp án được trích từ `\boxed{}` **cuối cùng**; nếu model không tạo `\boxed{}` thì `final_answer` rỗng.
- Nếu output bị cắt vì hết token, router tự tăng giới hạn (3k → 6k → 12k → 16k) và đánh dấu `truncated` nếu vẫn chưa xong. Model reasoning có thể đốt hết ngân sách trước khi ra `\boxed{}`; khi đó eval in `SAI (CẮT)` thay vì tính là sai kiến thức.
- Free tier giới hạn **token/ngày**, không chỉ số request. Chạy eval 100 câu có thể chạm trần; khi đó router báo hết quota và chuyển fallback.
- Free tier của Gemini/Mistral/Cloudflare thay đổi theo thời gian; quota client-side chỉ là ước lượng (Cloudflare thực tế đếm theo **neurons**, không phải số request). Nếu gặp `model_not_found`, đổi `GEMINI_MODEL` / `MISTRAL_MODEL` / `CLOUDFLARE_MODEL` trong `.env`.
- Verifier kiểm chứng phương trình/hệ phương trình một ẩn, một số bất phương trình, và một số dạng hình học 2D có công thức đóng. Bài đếm, chứng minh, hình học cần hình vẽ và đại lượng suy ra vẫn là `unverified` (an toàn, không đoán bừa). Nếu verifier báo `failed`, pipeline thử sửa lời giải một lần.
- False negative của verifier trên reference answer của cả 3 eval set hiện là **0%** (0 `failed`). Không dùng guard trong `evaluate_rag.py` để che lỗi: nếu phát hiện câu đúng bị `failed`, hãy sửa parser của `verifier.py` và thêm test hồi quy.

## Roadmap

1. ~~`difficulty.py`~~ — đã thay bằng mô hình nhỏ trong `difficulty_model.py`, chọn model và số lần self-consistency theo độ khó.
2. ~~Mở rộng verifier sang bất phương trình, khoảng nghiệm~~ và hình học 2D cơ bản — đã xong; còn rút gọn biểu thức và hình học cần hình vẽ.
3. Self-consistency (best-of-3) cho bài khó.
4. Mở rộng corpus (MATH, OlympiadBench, đề thi Việt Nam) và rebuild index.
5. Fine-tune Qwen2.5-1.5B bằng QLoRA trên Colab (tuỳ chọn, chỉ để học format).

## Xử lý lỗi thường gặp

**`UnicodeEncodeError` trên PowerShell**
Các script đã gọi `setup_utf8()`. Nếu vẫn lỗi, chạy:

```powershell
$env:PYTHONUTF8=1
chcp 65001
```

**Cảnh báo symlink HuggingFace**
Chỉ là cảnh báo cache, không ảnh hưởng. Có thể bỏ qua hoặc bật Developer Mode.

**`ModuleNotFoundError: config`**
Chạy script từ thư mục gốc project, không `cd` vào thư mục con.

**Tiếng Việt bị lỗi khi pipe input trong PowerShell**
Truyền đề bài qua tham số thay vì pipe:

```powershell
.\.venv\Scripts\python.exe search_rag.py "Tính diện tích hình tròn bán kính 5"
```

PowerShell 5.1 có thể pipe sai bảng mã, làm hỏng dấu tiếng Việt dù màn hình vẫn hiển thị đúng.

**Router báo "chưa có API key"**
Chưa có `.env` hoặc key rỗng. Copy `.env.example` → `.env` và điền key.

**Ollama connection error**
Chưa chạy `ollama serve` hoặc chưa pull model.

## Dữ liệu và license

Dữ liệu toán được chuyển ngữ phục vụ học tập/nghiên cứu. Kiểm tra license của dataset gốc
trước khi phân phối lại hoặc dùng thương mại.


## Ch?y tr?n m?y kh?c (Windows)

1. **Clone project**
   ```powershell
   git clone https://github.com/luudinhanh2005-design/MathMind-AI.git
   cd MathMind-AI
   ```

2. **C?i m?i tr??ng**
   ```powershell
   .\setup.ps1
   ```
   Script s? t?o `.venv`, c?i dependencies Python, `npm install` cho frontend, v? t?o `.env` t? `.env.example` (n?u ch?a c?).

3. **T?i model GGUF m?c ??nh**
   - T?i file: `Qwen3-4B-math-v5-merged-Q4_K_M.gguf` (~2.33 GB) t? link Drive/HuggingFace c?a nh?m.
   - ??t v?o: `models\qwen3-4b-gguf\Qwen3-4B-math-v5-merged-Q4_K_M.gguf`

4. **C?p nh?t `.env` theo m?y m?i**
   - `LOCAL_GGUF_MODEL=<???ng d?n t?i file .gguf tr?n m?y m?i>`
   - `LOCAL_MODEL_PATH=<???ng d?n t?i file .gguf tr?n m?y m?i>`
   - `LOCAL_SERVER_EXE=<???ng d?n t?i llama-server.exe tr?n m?y m?i>`
   - `LOCAL_LLAMA_SERVER_EXE=<???ng d?n t?i llama-server.exe tr?n m?y m?i>`

   > Kh?ng gi? nguy?n ???ng d?n `E:\MathMind-AI\...` n?u m?y kh?c d?ng ?/th? m?c kh?c.

5. **Ch?y project**
   ```powershell
   .\start_all.ps1
   ```
   Ho?c ch?y ri?ng:
   ```powershell
   .\start_backend.ps1
   .\start_llama.ps1
   cd frontend; npm run dev
   ```

**Ghi ch?:** Repo GitHub ch? ch?a source code (kh?ng ch?a model n?ng, `.env`, `datasets` l?n, `kaggle_out` artifacts). Model c?n t?i ri?ng.
