# Cấu hình

Toàn bộ cấu hình nằm trong `.env` ở thư mục gốc (mẫu: [`.env.example`](../.env.example)).
README chỉ liệt kê các biến cần biết trước; tài liệu này gom đầy đủ các nhóm biến.

- Biến không có trong `.env` sẽ dùng giá trị mặc định trong code.
- Sau khi sửa `.env`, xem cấu hình hiệu lực: `.\.venv\Scripts\python.exe ask.py --show-config`.
- Không commit `.env` (đã nằm trong `.gitignore`).

## 1. Chế độ chạy AI (`AI_MODE`)

| Giá trị | Hành vi |
|---|---|
| `local_first` | Mặc định trong code: local (`local_solve`) trước, cloud chỉ sau evaluator + policy |
| `cloud_first` | Cloud (`cloud_solve`) trước (Groq → Gemini), local khi cloud lỗi / bị chặn. `.env.example` đang đặt giá trị này |
| `local_only` | Không gọi cloud, kể cả khi local lỗi |
| `cloud_fallback_disabled` | Không cloud; khác `local_only` ở ngữ nghĩa cấu hình |

Bật orchestrator V2: `V2_ORCHESTRATOR_ENABLED=1` (mặc định), `LANGGRAPH_ENABLED=1`.
Các biến cloud fallback:

| Biến | Mặc định | Ý nghĩa |
|---|---|---|
| `CLOUD_FALLBACK_ENABLED` | `1` | Cho phép nhánh cloud fallback |
| `CLOUD_FALLBACK_REQUIRE_CONFIRMATION` | `0` | Hỏi xác nhận trước khi gửi cloud |
| `CLOUD_FALLBACK_ON_LOW_CONFIDENCE` | `1` | Fallback khi evaluator thấy không chắc chắn |
| `CLOUD_FALLBACK_ON_VERIFICATION_FAILURE` | `1` | Fallback khi verifier báo `failed` |
| `CLOUD_FALLBACK_ON_LOCAL_SERVER_ERROR` | `0` | Fallback khi llama-server lỗi |
| `CLOUD_FALLBACK_MAX_RETRIES` | `1` | Số lần gọi cloud tối đa |
| `LOCAL_MAX_RETRIES` | `1` | Số lần local tự sửa |
| `EVALUATOR_MIN_STEPS` | `2` | Số bước tối thiểu để evaluator xét đạt |

## 2. Model local (`llama-server`, GGUF)

| Biến | Mặc định | Ý nghĩa |
|---|---|---|
| `LLM_PROVIDER` | `groq` trong `.env.example`; đặt `local` nếu muốn local-first | Provider chính |
| `LOCAL_BACKEND` | `gguf` | `gguf` (llama-server, nhanh) hoặc `hf` (transformers 4-bit, chậm hơn) |
| `LOCAL_GGUF_MODEL` | — | Đường dẫn file `.gguf` (ví dụ `models\qwen3-4b-gguf\Qwen3-4B-math-v5-merged-Q4_K_M.gguf`) |
| `LOCAL_SERVER_EXE` | — | Đường dẫn `llama-server.exe` |
| `LOCAL_SERVER_PORT` | `8381` | Cổng llama-server |
| `LOCAL_SERVER_URL` | `http://127.0.0.1:8381` | URL OpenAI-compatible của llama-server |
| `LOCAL_AUTO_START` | `1` | Tự khởi động llama-server khi cần |
| `LOCAL_SERVER_STARTUP_S` | `180` | Thời gian chờ llama-server khởi động (giây) |
| `LOCAL_N_GPU_LAYERS` | `-1` | `-1` = tự động theo GPU/VRAM |
| `LOCAL_MAX_CONTEXT` | `8192` (máy tác giả dùng `12288`) | Context tối đa |
| `LOCAL_MAX_NEW_TOKENS` | `512` | Token sinh tối đa mỗi lượt local |
| `LOCAL_ENABLE_THINKING` | `0` | Bật chế độ suy nghĩ của Qwen3 |
| `LOCAL_PRELOAD` | `1` | Nạp sẵn model khi khởi động |
| `LOCAL_ADAPTER`, `LOCAL_BASE_MODEL`, `LOCAL_LOAD_IN_4BIT`, `LOCAL_ALLOW_DOWNLOAD` | — | Dùng cho backend `hf` (LoRA adapter) |
| `LOCAL_LORA_GGUF` | — | LoRA runtime trên llama-server (chậm hơn bản merged ~4–5×) |
| `HARDWARE_AUTO_DETECT` | `1` | Tự dò GPU/VRAM/backend |
| `INFERENCE_DEVICE` | `auto` | `gpu` / `gpu_partial` / `cpu` / `auto` |
| `GPU_OFFLOAD_AUTO`, `CPU_THREADS_AUTO` | `1` | Tự chọn số layer GPU và số luồng CPU |

Cách tạo model từ adapter (merge + lượng tử hoá Q4_K_M): xem [`models/README.md`](../models/README.md).

## 3. Provider cloud

| Provider | Biến key | Model (`.env.example`) | Vai trò | Quota client-side |
|---|---|---|---|---|
| Groq | `GROQ_API_KEY` | `openai/gpt-oss-120b` | Chính khi `cloud_first` | `GROQ_DAILY_REQUESTS=900` |
| Gemini | `GEMINI_API_KEY` | `gemini-3.8-flash` | Cloud / fallback | `GEMINI_DAILY_REQUESTS=250` |
| OpenRouter | `OPENROUTER_API_KEY` | `nvidia/nemotron-3-ultra-550b-a55b:free` | Fallback | `OPENROUTER_DAILY_REQUESTS=45` |
| Mistral | `MISTRAL_API_KEY` | `mistral-small-latest` | Fallback | `MISTRAL_DAILY_REQUESTS=0` (free API đang trả 402; bật nếu có gói trả phí) |
| Cloudflare Workers AI | `CLOUDFLARE_API_TOKEN` + `CLOUDFLARE_ACCOUNT_ID` | `@cf/openai/gpt-oss-120b` | Fallback | `CLOUDFLARE_DAILY_REQUESTS=500` (thực tế đếm theo neurons) |
| Qwen / DashScope | `DASHSCOPE_API_KEY` | `qwen-plus` | Fallback | `QWEN_DAILY_REQUESTS=900` |
| Ollama | — | `qwen2.5:1.5b` (`OLLAMA_MODEL`) | Offline, máy yếu | Không giới hạn (client-side) |

Lấy key miễn phí:

- Groq: <https://console.groq.com/keys>
- Gemini: <https://aistudio.google.com/apikey>
- OpenRouter: <https://openrouter.ai/keys>
- Mistral: <https://console.mistral.ai/api-keys/>
- Cloudflare Workers AI: <https://dash.cloudflare.com/profile/api-tokens> (+ Account ID)
- Qwen / DashScope: <https://dashscope.console.aliyun.com>

Provider chưa có key sẽ tự bị bỏ qua. Có thể đặt `LLM_PROVIDER=auto` để router thử theo
`AUTO_PROVIDER_ORDER` (mặc định `groq,gemini,openrouter,mistral,cloudflare,qwen,ollama`).

```powershell
.\.venv\Scripts\python.exe ask.py --provider-status
.\.venv\Scripts\python.exe router.py --quota
# Model free tier thay đổi theo thời gian — lấy danh sách mới khi gặp model_not_found:
.\.venv\Scripts\python.exe experiments\provider_probe.py groq
```

Nhập key ẩn (không hiện trên màn hình):

```powershell
.\.venv\Scripts\python.exe set_key.py --provider gemini
.\.venv\Scripts\python.exe set_key.py --provider openrouter
.\.venv\Scripts\python.exe set_key.py --provider cloudflare
.\.venv\Scripts\python.exe set_key.py --provider qwen
```

## 4. Retrieval & sinh lời giải

| Biến | Mặc định | Ý nghĩa |
|---|---|---|
| `EMBEDDING_MODEL` | `bkai-foundation-models/vietnamese-bi-encoder` | Model embedding (768 chiều) |
| `TOP_K` | `8` | Số bài tham khảo cho câu dễ / trung bình |
| `TOP_K_MAX` | `16` | Trần khi bài khó cần gấp đôi ngữ cảnh |
| `MAX_CONTEXT_CHARS` | `600` | Độ dài lời giải tham khảo đưa vào prompt (mỗi bài) |
| `MAX_CONTEXT_CHARS_HARD` | `900` | Như trên cho bài khó |
| `MIN_SCORE` | `0.25` | Ngưỡng cosine tối thiểu để giữ một bài |
| `RAG_BACKEND` | `hybrid` | `hybrid` (FAISS + BM25 + RRF) hoặc chỉ vector |
| `RAG_BM25_ENABLED` | `1` | Bật BM25 trong hybrid |
| `RAG_RRF_K` | `60` | Hằng số RRF |
| `RAG_RERANKER_ENABLED` | `0` | Bật cross-encoder reranker (tắt mặc định) |
| `RAG_RERANKER_MODEL` | `BAAI/bge-reranker-v2-m3` | Model reranker |
| `RAG_RERANKER_ALLOW_DOWNLOAD`, `RAG_RERANKER_TOP_N` | `0`, `20` | Cho phép tải reranker / số ứng viên đưa vào rerank |
| `RAG_GATE_COSINE` | `0.55` | Bài tham khảo cosine cao nhất dưới ngưỡng → bỏ context |
| `RAG_CONTEXT_SHOW_ANSWERS` | `1` | `0` = ẩn đáp án bài tham khảo trong context (A/B test) |
| `LEXICAL_BOOST` | `0.15` | Cộng thêm khi khớp từ khoá toán |
| `LABEL_BOOST` | `0.03` | Cộng thêm khi khớp nhãn chủ đề |
| `DEDUPE` | `1` | Khử trùng bài tham khảo |
| `HARD_PROVIDERS` | *(trống)* | Thứ tự provider riêng cho bài khó, ví dụ `groq,qwen,ollama` |
| `REASONING_EFFORT` | `auto` | `auto` (không gửi tham số) hoặc `none/low/medium/high` |
| `REASONING_EFFORT_HARD` | `high` | Mức reasoning riêng cho bài khó khi `REASONING_EFFORT=auto` |
| `SELF_CONSISTENCY` | `0` | Bật self-consistency cho mọi câu |
| `SELF_CONSISTENCY_N` | `3` | Số lần sinh để bỏ phiếu |
| `SELF_CONSISTENCY_AUTO_HARD` | `0` | `1` = tự bật self-consistency cho bài khó |
| `RETRIEVAL_ONLY` | `fallback` | `always` / `fallback` / `off` — chỉ trả bài tương tự thay vì gọi LLM |
| `TEMPERATURE` | `0.2` | Nhiệt độ sinh |
| `LLM_MAX_RETRIES` | `2` | Số lần thử lại provider |
| `MAX_OUTPUT_TOKENS`, `MAX_OUTPUT_TOKENS_SOLVE` | `3000`, `1400` (`1800` trong code cũ) | Giới hạn output chung / chế độ Giải |
| `MAX_OUTPUT_TOKENS_LEARN/HINT/PRACTICE/CHECK/CHALLENGE` | `900/350/900/1000/1200` | Giới hạn output từng chế độ học |
| `REPAIR_MAX_TOKENS` | `800` | Token cho lượt sửa lời giải |

## 5. Hiệu năng, timeout & ổn định

| Biến | Mặc định | Ý nghĩa |
|---|---|---|
| `PROVIDER_TIMEOUT` | `60` | Timeout một lần gọi provider (giây) |
| `REQUEST_TIMEOUT` | `120` | Timeout request chung |
| `SOLVE_MAX_CONCURRENCY` | `1` | Số request giải chạy song song; quá tải trả `429` |
| `SOLVE_QUEUE_TIMEOUT_S` | `30` | Chờ slot giải trước khi từ chối |
| `SOLVE_DEADLINE_S` | `45` | Deadline một lượt giải |
| `CIRCUIT_BREAKER_S` | `60` | Phạt provider sau lỗi kết nối / timeout |
| `VERIFY_WORKER` | `inline` | `inline` (nhanh nhờ pre-filter) / `subprocess` / `pool` |
| `SOLVER_FIRST_ENABLED` | `1` | SymPy giải trực tiếp bài chắc chắn trước khi gọi LLM |
| `QUESTION_CACHE_MAXSIZE` | `256` | Cache RAM ở tầng câu hỏi |

**Solver-first:** với phương trình / hệ / bất phương trình một ẩn chắc chắn, SymPy giải trực
tiếp; LLM chỉ viết lời giải dẫn tới đáp án đó. Nếu model đưa đáp án khác, `\boxed{}` cuối được
thay bằng đáp án tất định; kiểm chứng báo `method="sympy_solve"`, `status="verified"`.

**Verify fail-fast:** bài chữ / chứng minh / không có phương trình → `unverified` ngay (<1ms).
**Vẽ hình** là on-demand: nút "Vẽ hình" gọi `POST /api/math/figure`, không chặn lời giải.

## 6. Kiểm chứng (`verifier.py`)

| Biến | Mặc định | Ý nghĩa |
|---|---|---|
| `VERIFY_ENABLED` | `1` | Bật/tắt kiểm chứng |
| `VERIFY_MODE` | `auto` | `auto` hoặc `off` |
| `VERIFY_TIMEOUT` | `5` | Giây; chạy SymPy trong tiến trình con để không treo CLI. `0` = chạy trực tiếp (batch) |
| `VERIFY_MAX_RETRIES` | `1` | Số lần nhờ LLM sửa khi `failed` |

## 7. Ràng buộc toán học (`math_constraints/`)

| Biến | Mặc định | Ý nghĩa |
|---|---|---|
| `MATH_CONSTRAINTS_P2_ENABLED` | `1` | ALG-01/02 (đạt ngưỡng GO: catch 100%, false-reject 0%, p95 ≈ 15 ms) |
| `MATH_CONSTRAINTS_PIPELINE` | `0` | Bật pipeline gom Pre-solve → CMP → Roots → Answer → Trig; nên gọi `math_constraints.warmup()` lúc startup |
| `MATH_CONSTRAINTS_CMP_ENABLED` | `0` | CMP-01 phát hiện thiếu nghiệm (phương trình đa thức / hữu tỉ bậc ≤ 4) |
| `ANSWER_SETS_ENABLED` | `0` | So tập nghiệm / khoảng trong `answer_equivalence.compare_answers` (SET-01) |
| `MATH_CONSTRAINTS_ADVISORY` | `0` | Ghi log làn B, không đổi `certain` / status |

Thứ tự rollout khuyến nghị: `CMP_ENABLED=1` → theo dõi false-reject → `ANSWER_SETS_ENABLED=1`
→ `PIPELINE=1`. Rollback chỉ cần đặt env về `0`. Chi tiết rule: [`MATH_CONSTRAINTS.md`](MATH_CONSTRAINTS.md).

## 8. Cache, quota & log

- Cache mặc định bật (`CACHE_ENABLED=1`), TTL 30 ngày (`CACHE_TTL_DAYS=30`), lưu ở `data/cache/`.
- Cùng câu hỏi + cùng model → không gọi API lần hai.
- Quota client-side lưu ở `data/logs/quota.json`, tự reset mỗi ngày; gặp HTTP 429 → router đánh
  dấu provider hết quota và chuyển fallback.
- Log có cấu trúc: mỗi lần trả lời ghi một dòng vào `data/logs/runs.jsonl`; tắt bằng
  `RUN_LOG_ENABLED=0`. Lỗi ghi log không làm hỏng câu trả lời.

## 9. Web UI local, OCR & chấm bài

| Biến | Mặc định | Ý nghĩa |
|---|---|---|
| `UI_HOST`, `UI_PORT` | `127.0.0.1`, `8080` | Địa chỉ web UI tối giản (`python -m web.server`) |
| `VISION_ENABLED` | `1` | Bật đọc ảnh đề bài |
| `VISION_PROVIDER` | `easyocr,pix2text` | Chuỗi provider thử lần lượt: `easyocr`, `pix2text`, `openrouter`, `ollama` |
| `VISION_MODEL` | `gemma3:4b` | Model VLM khi dùng Ollama |
| `VISION_MAX_IMAGE_BYTES` | `8388608` | Ảnh tối đa 8 MB |
| `EXAM_GRADER_AI_ENABLED` | `0` | Bật nhận xét AI khi chấm bài; `0` = chỉ chấm bằng luật SymPy / `math_constraints` |

## 10. Docker & production

```powershell
# 1. Chuẩn bị biến môi trường
copy .env.example .env
# 2. Khởi động backend + frontend
docker compose up --build      # hoặc: docker compose up -d --build
```

Mở <http://localhost> (nginx phục vụ frontend, `/api/...` proxy vào backend cổng 8000). Cổng mặc
định: backend `8000`, frontend `80`; đổi qua `BACKEND_PORT`, `FRONTEND_PORT` trong `.env`. Dừng:
`docker compose down`.

Cấu hình production — **bắt buộc**:

```powershell
python -c "import secrets; print(secrets.token_hex(32))"
```

```dotenv
ENVIRONMENT=production
SECRET_KEY=<chuỗi-ngẫu-nhiên>
ALLOWED_ORIGINS=https://your-domain.example.com
```

Khi `ENVIRONMENT=production`, app từ chối khởi động nếu `SECRET_KEY` còn ở giá trị mặc định.
`ALLOWED_ORIGINS` là danh sách domain được phép gọi API (phân cách phẩy).
