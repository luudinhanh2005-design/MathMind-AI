# PROJECT_AUDIT_REPORT — MathMind-AI

> Báo cáo kiểm tra, phân tích và lập tài liệu toàn diện về project **MathMind-AI**.
> Nguồn phân tích: source code và tài nguyên thực tế trong `D:\MathMind-AI` (ngày kiểm tra: 2026-11-30).
> Chỉ báo cáo dựa trên bằng chứng tìm thấy trong project. Không coi tài liệu kế hoạch là chức năng đã triển khai.

---

## 1. Tổng quan project

**MathMind-AI** là nền tảng học toán AI tiếng Việt, gồm:
- **Frontend** SPA React (Vite) cho học sinh/giáo viên/phụ huynh/admin.
- **Backend** FastAPI + SQLite (SQLAlchemy) cung cấp REST API.
- **AI Engine** RAG (FAISS + embedding tiếng Việt) + LLM đa provider (cloud free tier + model local Qwen3-4B fine-tune) + SymPy verifier + SymPy solver-first + geometry pipeline.
- **Dữ liệu**: Vietnamese-MATH (7 nhóm, ~12.5k bài) làm Knowledge Base; SFT JSONL cho fine-tune; Viet-Geometry-VQA; vi_gsm8k; FormalGeo7K.

**Entry point:**
- Frontend: `frontend/src/main.tsx`, router `frontend/src/App.tsx`.
- Backend: `backend/app/main.py` (FastAPI app), chạy `uvicorn app.main:app`.
- AI core (CLI/import): các module gốc `rag_pipeline.py`, `config.py`, `router.py`.

**Mức độ hoàn thiện thực tế (ước lượng):** ~75–80% cho lõi giải toán/RAG; nhiều module giáo viên/phụ huynh/admin có code và DB schema nhưng chưa có bằng chứng kiểm thử E2E đầy đủ. Fine-tune V2 (geometry) **chưa hoàn thành**.

---

## 2. Cây thư mục (tóm tắt)

```
MathMind-AI/
├── .env / .env.example
├── config.py                 # Cấu hình trung tâm AI engine
├── rag_pipeline.py           # Pipeline RAG chính
├── retrieval.py              # FAISS retriever
├── router.py / llm_client.py # Gọi LLM đa provider
├── local_llm.py              # Model local Qwen3 + LoRA (HF/GGUF)
├── verifier.py               # SymPy verifier
├── solver_first.py           # SymPy solver-first
├── geometry.py / geometry_pipeline.py / geometry_verify.py
├── vision.py                 # OCR ảnh
├── explain.py                # Explanation mode
├── prompts.py                # Prompt tiếng Việt
├── difficulty_model.py       # Phân loại easy/hard
├── cache.py / quota.py / observability.py / math_utils.py
├── answer_linter.py
├── backend/                  # FastAPI app
│   ├── app/main.py
│   ├── app/api/              # 16 router
│   ├── app/models/           # SQLAlchemy models
│   ├── app/services/
│   ├── app/core/
│   └── data/mathmind.db
├── frontend/                 # React + Vite
│   ├── src/App.tsx
│   ├── src/pages/            # 22 trang
│   ├── src/components/
│   └── src/services/api.ts
├── data/
│   ├── processed/            # MATH CSV, SFT JSONL
│   ├── vector_db/            # math.index, documents.json, config.json
│   ├── evaluation/           # eval CSV/JSON
│   └── raw/                  # vi_gsm8k, formalgeo7k
├── datasets/
│   └── Viet-Geometry-VQA/    # 4,072 mẫu
├── models/                   # base/adapters/merged/GGUF (≈31GB)
├── tools/                    # notebook train, setup, merge_lora.py
├── scripts/formalgeo7k/      # xử lý FormalGeo
├── tests/                    # 27 pytest
├── experiments/              # probe scripts
├── reports/                  # báo cáo eval
├── kaggle_out/, kaggle_out_v5/, kaggle_upload/
├── .venv/, frontend/node_modules/  # bỏ qua khi liệt kê
├── Dockerfile, docker-compose.yml
└── requirements.txt, requirements-local.txt
```

**Thống kê:** ~68.065 file tổng (bao gồm `.venv` 49.136 file, `node_modules` 13.393 file, `models` 159 file). Thư mục source chính: backend 117 file, frontend src ~60 file, root AI modules ~40 file, tests 27 file.

---

## 3. Danh sách công nghệ

| Nhóm | Công nghệ | Bằng chứng |
|---|---|---|
| Frontend | React 19.3, Vite 8.3, TypeScript 7, TailwindCSS 3.4, React Router 7 | `frontend/package.json` |
| Frontend math | KaTeX 0.19, Mafs 0.21, MathJS 15 | `frontend/package.json` |
| Frontend HTTP | Axios 1.21 | `frontend/src/services/api.ts` |
| Backend | FastAPI, Uvicorn, SQLAlchemy 2, Pydantic 2 | `backend/requirements.txt` |
| DB | SQLite (`sqlite:///./data/mathmind.db`) | `backend/app/core/config.py:27` |
| Auth | JWT (python-jose), bcrypt | `backend/app/core/security.py` |
| AI base | Qwen3-4B (`Qwen/Qwen3-4B`), 36 layers, hidden 2560, vocab 151936 | `models/qwen3-4b/config.json` |
| Fine-tune | LoRA r=16, alpha=32, dropout 0.05, target 7 modules, task CAUSAL_LM | `models/qwen3_4b_math_final/adapter_config.json` |
| Inference local | GGUF Q4_K_M qua `llama-server` (llama.cpp CUDA), fallback HF 4-bit | `local_llm.py`, `.env` |
| Cloud LLM | Groq, Qwen/DashScope, OpenRouter, Ollama, Gemini, Mistral, Cloudflare Workers AI | `llm_client.py`, `router.py` |
| Embedding | `bkai-foundation-models/vietnamese-bi-encoder` (768-dim) | `config.py:51-54`, `data/vector_db/config.json` |
| Vector DB | FAISS `IndexFlatIP`, 7.495 tài liệu | `retrieval.py`, `data/vector_db/config.json` |
| Math/Symbolic | SymPy, scipy, numpy, matplotlib | `verifier.py`, `geometry.py` |
| OCR/Vision | OpenRouter vision models (gemma3:4b local Ollama theo `.env`) | `vision.py`, `backend/app/api/vision.py` |
| Testing | pytest (27 file), vitest (5 file) | `tests/`, `frontend/src/**/*.test.*` |
| Deployment | Docker, docker-compose, nginx | `Dockerfile`, `docker-compose.yml`, `frontend/Dockerfile` |

---

## 4. Phân tích Frontend

**Công nghệ:** React 19 + Vite + TypeScript + Tailwind. Entry `frontend/src/main.tsx`, router `frontend/src/App.tsx`.

**Các trang (route):**
- Public: `/` Home, `/login`, `/register`.
- App shell: `/solve` Solver, `/chat` Chat, `/practice` Practice, `/profile`, `/studio`/`/geometry`/`/graphing` MathStudio, `/vision` VisionOCR, `/analytics`, `/error-check`, `/courses`, `/courses/:slug`, `/courses/:slug/lessons/:lesson`, `/formulas`.
- Teacher: `/teacher`, `/teacher/classes/:id` (RequireTeacher).
- Parent: `/parent`, `/parent/children/:id` (RequireParent).
- Admin: `/admin` (ProtectedRoute).

**Component chính:**
- `components/MathText.tsx`/`MathExpr.tsx` render KaTeX.
- `components/studio/graph/GraphTool.tsx`, `GraphCanvas.tsx` vẽ đồ thị (Mafs).
- `components/studio/geometry/GeometryTool.tsx` hình học.
- `components/practice/*` luyện tập.
- `context/APIContext.tsx` baseUrl/token.

**Gọi API:** `services/api.ts` tạo Axios client, baseURL `http://127.0.0.1:8000` (dev) hoặc `/api` (Docker), interceptor JWT, tự gia hạn phiên khách khi 401.

**Trạng thái:**
- HOÀN THÀNH: routing, auth UI, solver UI, practice UI, courses/formulas UI, analytics, error detection, vision OCR, studio graph/geometry.
- ĐANG PHÁT TRIỂN: responsive polish, một số page lazy-loaded; không có bằng chứng test E2E đầy đủ.

**Hạn chế:** Frontend không có proxy dev config rõ ràng ngoài baseURL; phụ thuộc backend chạy cổng 8000. Không có service worker/offline.

---

## 5. Phân tích Backend

**Framework:** FastAPI trong `backend/app/main.py`. Đăng ký 16 router: auth, math, user, chat, practice, vision, admin, analytics, error-detection, courses, gamification, teacher, parent.

**API chính (rút gọn):**

| Nhóm | Endpoint | File |
|---|---|---|
| Health/Config | `GET /health`, `GET /api/config`, `GET /api/me` | `backend/app/main.py` |
| Auth | `POST /api/auth/register|login|guest|upgrade` | `backend/app/api/auth.py` |
| Math | `POST /api/math/solve`, `/solve/stream`, `/verify`, `/explain`, `/figure`, `GET /config` | `backend/app/api/math.py` |
| Chat | `POST /api/chat/sessions`, `/sessions/{id}/solve` | `backend/app/api/chat.py` |
| Practice | `GET /topics`, `POST /generate`, `/grade`, `/attempts`, `GET /history`, `/stats` | `backend/app/api/practice.py` |
| Vision | `POST /api/vision/extract` | `backend/app/api/vision.py` |
| Courses | `GET /api/courses`, `/{id}`, `/lessons/{id}`, `/formulas/list`, etc. | `backend/app/api/courses.py` |
| Gamification | `/api/gamification/me`, `/award-xp`, `/badges`, `/leaderboard` | `backend/app/api/gamification.py` |
| Teacher | `/api/teacher/classes`, members, assignments, submissions, messages | `backend/app/api/teacher.py` |
| Parent | `/api/parent/children`, stats, lesson-progress, messages | `backend/app/api/parent.py` |
| Admin | `/api/admin/stats`, users, sessions, parent-links | `backend/app/api/admin.py` |
| Analytics | `/api/analytics/overview`, `/topics`, `/timeline` | `backend/app/api/analytics.py` |
| Error detection | `POST /api/error-detection/check` | `backend/app/api/error_detection.py` |

**Middleware/CORS:** `allow_origins=["*"]` nếu `ENVIRONMENT=development`, ngược lại `ALLOWED_ORIGINS`. (`backend/app/main.py:37-43`)

**Startup:** `init_db()`, seed badges, sync course/formula content từ JSON, warmup pipeline + preload model local nền. (`backend/app/main.py:45-54`)

**Lưu ý bảo mật:** CORS wildcard ở dev; `SECRET_KEY` mặc định dev; production raise nếu không đổi. (`backend/app/core/config.py:138-145`)

---

## 6. Phân tích AI Model và Fine-tuning

### 6.1 Base model
- **Qwen3-4B** (`Qwen/Qwen3-4B`), kiến trúc `Qwen3ForCausalLM`, 36 layers, hidden 2560, 32 attention heads, 8 KV heads, vocab 151936, max position 40960. (`models/qwen3-4b/config.json`)

### 6.2 Adapter đã fine-tune
- LoRA: `peft_type=LORA`, r=16, alpha=32, dropout=0.05, target modules q/k/v/o/gate/up/down proj, task CAUSAL_LM. (`models/qwen3_4b_math_final/adapter_config.json`)
- Base path trong adapter: `Qwen/Qwen3-4B`.

### 6.3 Checkpoint huấn luyện
- `models/qwen3_4b_math_final/` (final adapter).
- `models/qwen3_4b_math_final_v2/` với `checkpoint-700`, `checkpoint-750` + optimizer/scaler/scheduler.
- `models/kaggle-out/qwen3_4b_math_full/` với `checkpoint-1400`, `checkpoint-1500`, `checkpoint-1569` (V1 full run, ~1569 steps).
- `kaggle_upload/` lưu checkpoint-1300/1600 để upload Kaggle.

### 6.4 Model đã merge
- `models/qwen3-4b-merged/` và `models/qwen3-4b-merged-v3/` (HF merged, safetensors).
- `models/qwen3-4b-gguf/`: `Qwen3-4B-math-v3-merged-Q4_K_M.gguf` (≈2.38GB), `Qwen3-4B-math-merged-Q4_K_M.gguf`, base `Qwen3-4B-Q4_K_M.gguf`, LoRA gguf `qwen3_4b_math_final.lora.gguf`.

### 6.5 Model thực sự được ứng dụng sử dụng
- `.env`: `LLM_PROVIDER=local`, `LOCAL_BACKEND=gguf`, `LOCAL_GGUF_MODEL=...\Qwen3-4B-math-v3-merged-Q4_K_M.gguf`, `LOCAL_PRELOAD=1`.
- `local_llm.py`: backend gguf chọn file merged (ưu tiên tên có "merged"), chạy `llama-server`, không attach LoRA khi đã merged.
- **Kết luận:** app dùng **GGUF merged v3** (Q4_K_M) qua llama-server, không dùng adapter runtime. Adapter HF chỉ là nguồn để merge.

### 6.6 Quy trình fine-tune
- Base: Qwen/Qwen3-4B.
- QLoRA 4-bit NF4, r=16, alpha=32, 7 target modules, paged_adamw_8bit, fp16 (T4 không bf16), gradient checkpointing, mask prompt (chỉ loss trên trả lời), drop mẫu quá dài, shuffle.
- Dữ liệu SFT: `data/processed/sft/train.jsonl` (13.136 mẫu) từ Vietnamese-MATH + vi_gsm8k.
- Phase V1: full kho ~1 epoch (checkpoint ~1569/1600).
- Phase V2 (Viet-Geometry-VQA): tiếp tục adapter V1, 2 epoch, 4126 steps, 20% replay V1; **chưa hoàn thành** (kaggle_out_v5 dừng ~step 1630/4126; kaggle_out dừng sớm do lỗi TrainingArguments). Không có `final_adapter` trong `kaggle_out`.
- Chat template: `enable_thinking=False` để khớp inference backend.

### 6.7 Prompt/Chat template
- System prompt tiếng Việt trong `prompts.py:SYSTEM_PROMPT`, PROMPT_VERSION = sha1[:8].
- Modes: learn/solve/hint/practice/check/challenge.
- Solver-first inject đáp án SymPy vào prompt.

---

## 7. Phân tích Dataset

| Dataset | Số mẫu | Nội dung | Trạng thái | Đã train? | Đường dẫn |
|---|---|---|---|---|---|
| Vietnamese-MATH (7 configs) | 7.495 train / 4.996 test | 7 nhóm toán (algebra, prealgebra, intermediate_algebra, geometry, counting_and_probability, number_theory, precalculus), level 1-5 | Đã tải & xử lý | Dùng làm RAG KB + SFT | `data/processed/math_all_train.csv`, `math_all_test.csv` |
| FAISS Knowledge Base | 7.495 tài liệu (sau dedupe) | Embedding problem_vi, metadata subject/type/level/has_diagram | Hoàn thành | Dùng cho retrieval | `data/vector_db/{math.index,documents.json,config.json}` |
| SFT train | 13.136 train + 500 val + 1.498 bench | Vietnamese-MATH + vi_gsm8k, SFT messages | Hoàn thành | Đã dùng train V1 | `data/processed/sft/train.jsonl`, `val.jsonl` |
| vi_gsm8k | 7.473 train + 1.319 test | GSM8K tiếng Việt | Đã tải | Trộn vào SFT | `data/raw/vi_gsm8k/` |
| Viet-Geometry-VQA | 4.072 mẫu (2.913 sau lọc) | VQA hình học tiếng Việt | Đã tải | Dùng cho V2 (chưa hoàn thành) | `datasets/Viet-Geometry-VQA/`, `kaggle_out_v5/.../geometry_sft.jsonl` |
| FormalGeo7K | 5.595 train + 1.400 val | Hình học формализованная (ảnh + problem + answer) | Đã tải raw; script convert có | Chưa thấy output processed | `data/raw/formalgeo7k/`, `scripts/formalgeo7k/` |
| Eval sets | 100/100/... | gold_multilabel_100, rag_eval_100, rag_eval_hard, rag_eval_geometry | Hoàn thành | Dùng đánh giá | `data/evaluation/` |

**Bằng chứng train:** checkpoint V1 ~1569 steps, adapter config; V2 incomplete (log dừng step ~1630/4126). Không tìm thấy `final_adapter` cho V2.

---

## 8. Phân tích RAG

**Embedding:** `bkai-foundation-models/vietnamese-bi-encoder`, 768-dim, normalize. (`retrieval.py:168`, `config.py:51`)

**Vector DB:** FAISS `IndexFlatIP`, 7.495 docs, metadata subject/type/level/has_diagram/diagram_code. (`data/vector_db/config.json`)

**Retrieval pipeline (`retrieval.py`):**
1. Load model + index + documents (lazy singleton).
2. Encode query, FAISS search `candidate_k=40`.
3. Filter metadata (subject/type/level) nếu có.
4. Tính lexical boost (token overlap) + label boost (consensus labels từ candidates).
5. Rerank cosine + boost, dedupe problem, cut top_k.
6. Cache query results (128 entries).

**RAG trong pipeline (`rag_pipeline.py`):**
- Classify difficulty (easy/hard) -> top_k *2 cho hard (max 16).
- Retrieve documents.
- RAG relevance gate: nếu max cosine < 0.55 -> bỏ context.
- Format context (max 600/900 chars/solution, include answers).
- Build prompt, gọi LLM, verify, repair, geometry on-demand.
- Cache answer (RAM + disk) theo hash question+mode+top_k+prompt_version+config_hash.

**Top-K:** mặc định 8, hard 16. MIN_SCORE 0.25. TOP_K_MAX 16.

**Reranking:** không có cross-encoder; chỉ boost lexical + label consensus.

**Hybrid search:** cosine (dense) + lexical (sparse token overlap) = hybrid nhẹ. Không dùng BM25.

**Metadata:** subject, type, level, has_diagram, labels.

**Cập nhật KB:** chạy `prepare_math_data.py` + `build_vector_db.py`.

**Sơ đồ RAG:**
```mermaid
flowchart LR
  Q[Question] --> D[Difficulty classifier]
  D --> R[Retriever: embed + FAISS top40]
  R --> G[Relevance gate cosine>=0.55]
  G --> C[Format context]
  C --> L[LLM router]
  L --> V[SymPy verifier]
  V -->|fail| Rep[Repair LLM]
  Rep --> V
  V --> Ans[Answer + boxed]
  Ans --> Cache[Answer cache]
```

---

## 9. Phân tích chức năng toán học

| Chức năng | Trạng thái | File xử lý | Model/Thư viện | Ghi chú |
|---|---|---|---|---|
| Giải đại số | HOÀN THÀNH | `rag_pipeline.py`, `solver_first.py` | LLM + SymPy | solver-first cho equation/system/inequality/derivative/simplify |
| Phương trình/hệ PT | HOÀN THÀNH | `solver_first.py`, `verifier.py` | SymPy solve/solveset | Override đáp án nếu parser chắc chắn |
| Bất phương trình | HOÀN THÀNH | `solver_first.py`, `verifier.py` | SymPy solve_univariate_inequality | |
| Toán số học | HOÀN THÀNH (qua LLM) | `rag_pipeline.py` | LLM | Không có solver riêng |
| Hình học phẳng | HOÀN THÀNH (vẽ 2D) | `geometry.py`, `geometry_pipeline.py`, `geometry_verify.py` | LLM sinh JSON spec + matplotlib + scipy | Chỉ 2D; 3D không vẽ |
| Hình học không gian | CHƯA TRIỂN KHAI (vẽ) | `geometry.py` chỉ detect 3D keyword | — | LLM giải text được, không render |
| Giải tích (đạo hàm, tích phân, giới hạn) | MỚI CÓ CODE (đạo hàm/rút gọn) | `solver_first.py` (_solve_derivative, _solve_simplify) | SymPy diff/simplify | Tích phân/giới hạn chỉ qua LLM |
| Xác suất/tổ hợp | HOÀN THÀNH (qua LLM) | `rag_pipeline.py` | LLM | Không có solver riêng |
| Giải từng bước | HOÀN THÀNH | `prompts.py`, `rag_pipeline.py` | LLM | Prompt yêu cầu từng bước |
| Gợi ý/hướng dẫn | HOÀN THÀNH | `prompts.py` mode hint/practice | LLM | |
| Kiểm tra kết quả SymPy | HOÀN THÀNH | `verifier.py` | SymPy | 3 trạng thái verified/failed/unverified |
| Solver-first SymPy | HOÀN THÀNH | `solver_first.py` | SymPy | |
| Vẽ đồ thị (frontend) | HOÀN THÀNH | `frontend/src/components/studio/graph/GraphTool.tsx`, `GraphCanvas.tsx` | Mafs/MathJS | Không có backend graph |
| Vẽ hình học | HOÀN THÀNH (backend+frontend) | `geometry_pipeline.py`, `backend/app/api/math.py:/figure` | matplotlib | on-demand |
| OCR ảnh đề toán | HOÀN THÀNH | `vision.py`, `backend/app/api/vision.py` | OpenRouter/Ollama vision | |
| Hỏi đáp tiếp theo về lời giải | ĐANG PHÁT TRIỂN | `explain.py`, `/api/math/explain` | LLM | Có endpoint explain |

---

## 10. Phân tích Database

**Loại:** SQLite qua SQLAlchemy. File `backend/data/mathmind.db` (0.34MB). (`backend/app/db/database.py`)

**Bảng và quan hệ:**
- `users` (id, email, username, hashed_password, full_name, is_active, is_superuser, role, created_at, updated_at)
- `chat_sessions` (id, user_id FK users, title, created_at, updated_at)
- `chat_messages` (id, session_id FK chat_sessions, role, content, created_at, metadata_json)
- `practice_attempts` (id, user_id FK users, topic, difficulty, question, user_answer, correct_answer, is_correct, explanation, question_type, options_json, score, time_spent_ms, session_id, question_hash, verified, source, created_at)
- `courses`, `chapters`, `lessons`, `lesson_progress`, `formulas`
- `user_stats`, `badges`, `user_badges`
- `parent_children` (parent_id, student_id)
- `teacher_classes`, `teacher_class_members`, `teacher_assignments`, `teacher_submissions`, `teacher_messages`

**ERD (rút gọn):**
```mermaid
erDiagram
  users ||--o{ chat_sessions : owns
  chat_sessions ||--o{ chat_messages : has
  users ||--o{ practice_attempts : has
  users ||--o{ lesson_progress : has
  users ||--o{ user_stats : has
  users ||--o{ user_badges : has
  badges ||--o{ user_badges : granted
  courses ||--o{ chapters : has
  chapters ||--o{ lessons : has
  users }o--o{ teacher_classes : teacher
  teacher_classes ||--o{ teacher_class_members : has
  teacher_classes ||--o{ teacher_assignments : has
  teacher_assignments ||--o{ teacher_submissions : has
  parent_children }o--|| users : parent
  parent_children }o--|| users : student
```

**CRUD:** auth register/login/guest/upgrade; practice generate/grade/attempts/history/stats; courses/formulas read; teacher/parent/admin CRUD; chat sessions.

**Lưu lịch sử hội thoại:** `chat_messages` metadata_json lưu provider/model/verification/final_answer.

**Tài khoản:** role student/teacher/parent/admin; admin đầu tiên tự động khi số user thật = 0. (`backend/app/api/auth.py:52-60`)

---

## 11. Testing và Deployment

**Testing:**
- Backend/root: 27 file pytest trong `tests/` (auth guest, courses, formulas, practice, teacher/parent API, pipeline, verifier, math_utils, difficulty, router, quota, cache, observability, llm_client, local_llm).
- Frontend: 5 file vitest (MathText, geometry, graphing, mathText, TeacherParentSmoke).
- AI eval: scripts `evaluate_rag.py`, `evaluate_retrieval.py`, `evaluate_multilabel.py`; reports trong `data/evaluation/` và `reports/`.
- Chưa thấy CI workflow (`.github` chỉ 1 file) — cần kiểm tra thêm.

**Deployment:**
- `Dockerfile` (root) build backend (python 3.11-slim), cài requirements.txt, copy core modules + backend, port 8000, healthcheck.
- `backend/Dockerfile` (python 3.10) alternative.
- `frontend/Dockerfile` multi-stage node build + nginx.
- `docker-compose.yml`: backend + frontend, volume data/models, env từ .env.
- `.env.example` đầy đủ cấu hình.
- Setup scripts: `setup.ps1`, `setup_local_model.ps1`, `start_all.ps1`, `start_backend.ps1`, `run_p0.ps1`, `smoke_e2e.ps1`.

**Hạn chế deployment:** Model local GGUF cần GPU/CUDA; Docker backend mặc định `LLM_PROVIDER=groq` (cloud) vì image không có torch/CUDA. Volume models cần setup riêng. Healthcheck start_period 180s.

---

## 12. Sơ đồ kiến trúc

### 12.1 Tổng thể
```mermaid
flowchart TB
  U[User Browser] --> F[Frontend React/Vite]
  F -->|REST/SSE| B[Backend FastAPI]
  B --> DB[(SQLite)]
  B --> E[AI Engine]
  E --> RAG[RAG Pipeline]
  RAG --> RET[Retriever FAISS + Embedding]
  RAG --> LLM[LLM Router]
  LLM --> Cloud[Cloud Providers]
  LLM --> Local[Local Qwen3 GGUF llama-server]
  RAG --> Ver[SymPy Verifier]
  RAG --> Geo[Geometry Pipeline]
  Geo --> MPL[matplotlib]
  B --> Fig[/figures static/]
```

### 12.2 Frontend-Backend-AI-RAG-DB
```mermaid
flowchart LR
  FE[Frontend] -->|/api/*| BE[FastAPI]
  BE --> DB[(SQLite users/courses/practice/chat)]
  BE --> ENG[engine.solve_math]
  ENG --> PIPE[RAGPipeline.answer]
  PIPE --> RETR[Retriever]
  RETR --> FAISS[(FAISS index)]
  PIPE --> ROUTER[router.generate]
  ROUTER --> PROV[Cloud/Local]
  PIPE --> VER[verifier.verify_answer]
```

### 12.3 Luồng giải một bài toán
```mermaid
sequenceDiagram
  participant U as User
  participant FE as Frontend
  participant BE as Backend
  participant P as RAGPipeline
  participant R as Retriever
  participant L as LLM
  participant V as Verifier
  U->>FE: Nhập đề
  FE->>BE: POST /api/math/solve
  BE->>P: solve_math
  P->>P: classify difficulty
  P->>R: retrieve topK
  R-->>P: documents
  P->>P: RAG gate
  P->>L: generate (with context)
  L-->>P: solution text
  P->>V: verify final_answer
  V-->>P: verified/failed/unverified
  P-->>BE: RAGAnswer
  BE-->>FE: JSON
  FE-->>U: Render KaTeX
```

### 12.4 Fine-tuning model
```mermaid
flowchart LR
  DS[Vietnamese-MATH + vi_gsm8k] --> SFT[SFT JSONL 13136]
  SFT --> Train[QLoRA on Qwen3-4B (T4)]
  Train --> Ckpt[checkpoint-1569]
  Ckpt --> Adapter[LoRA adapter r16]
  Adapter --> Merge[Merge into base]
  Merge --> GGUF[GGUF Q4_K_M merged]
  GGUF --> Server[llama-server]
  V2[Viet-Geometry-VQA] --> Train2[V2 incomplete]
```

### 12.5 ERD (đã có ở mục 10).

---

## 13. Bảng trạng thái chức năng

| # | Chức năng | Trạng thái |
|---|---|---|
| 1 | Đăng ký/đăng nhập/guest/upgrade | HOÀN THÀNH |
| 2 | Giải toán đại số | HOÀN THÀNH |
| 3 | Giải phương trình/hệ PT | HOÀN THÀNH |
| 4 | Bất phương trình | HOÀN THÀNH |
| 5 | Toán số học | HOÀN THÀNH (qua LLM) |
| 6 | Hình học phẳng (giải + vẽ 2D) | HOÀN THÀNH |
| 7 | Hình học không gian (giải text) | HOÀN THÀNH (qua LLM); vẽ 3D CHƯA TRIỂN KHAI |
| 8 | Giải tích (đạo hàm/rút gọn) | MỚI CÓ CODE |
| 9 | Giải tích (tích phân/giới hạn) | HOÀN THÀNH (qua LLM) |
| 10 | Xác suất/tổ hợp | HOÀN THÀNH (qua LLM) |
| 11 | Giải từng bước | HOÀN THÀNH |
| 12 | Gợi ý/hướng dẫn | HOÀN THÀNH |
| 13 | Kiểm tra kết quả SymPy | HOÀN THÀNH |
| 14 | Solver-first SymPy | HOÀN THÀNH |
| 15 | Vẽ đồ thị (frontend) | HOÀN THÀNH |
| 16 | Vẽ hình học (backend+frontend) | HOÀN THÀNH |
| 17 | OCR ảnh đề toán | HOÀN THÀNH |
| 18 | Hỏi đáp tiếp theo về lời giải | ĐANG PHÁT TRIỂN |
| 19 | RAG retrieval | HOÀN THÀNH |
| 20 | Cache answer | HOÀN THÀNH |
| 21 | Practice/quiz | HOÀN THÀNH |
| 22 | Gamification XP/badge | HOÀN THÀNH |
| 23 | Courses/lessons/formulas | HOÀN THÀNH |
| 24 | Teacher flows | MỚI CÓ CODE (chưa E2E) |
| 25 | Parent flows | MỚI CÓ CODE (chưa E2E) |
| 26 | Admin dashboard | MỚI CÓ CODE |
| 27 | Analytics | HOÀN THÀNH |
| 28 | Error detection | HOÀN THÀNH |
| 29 | Fine-tune V1 | HOÀN THÀNH |
| 30 | Fine-tune V2 geometry | ĐANG PHÁT TRIỂN (chưa hoàn thành) |
| 31 | Deployment Docker | HOÀN THÀNH (cơ bản) |

---

## 14. Các vấn đề và hạn chế

### 14.1 10 vấn đề quan trọng nhất
1. **Fine-tune V2 (geometry) chưa hoàn thành**: kaggle_out_v5 dừng ~step 1630/4126; kaggle_out dừng sớm do lỗi `TrainingArguments` (evaluation_strategy). Không có `final_adapter` V2. (`kaggle_out_v5/.../log`, `kaggle_out/.../log`)
2. **Docker backend không chạy được model local**: image python slim không có torch/CUDA/llama-server; `requirements.txt` không có torch. Local model chỉ chạy host. (`Dockerfile`, `docker-compose.yml`)
3. **CORS wildcard ở development** + SECRET_KEY mặc định dev. (`backend/app/main.py:39`, `backend/app/core/config.py:134`)
4. **Frontend phụ thuộc backend cổng 8000**; không có proxy dev rõ ràng. (`frontend/src/context/APIContext.tsx:36-38`)
5. **RAG reranking còn đơn giản**: chỉ cosine + lexical/label boost, không cross-encoder; có thể neo đáp án sai. (`retrieval.py`)
6. **Verifier chỉ chắc chắn cho phương trình/bất PT/hình học cơ bản**; nhiều bài unverified. (`verifier.py`)
7. **Geometry chỉ 2D**, 3D không render. (`geometry.py` detect 3D keyword)
8. **Giải tích chưa có solver** cho tích phân/giới hạn; chỉ LLM. (`solver_first.py`)
9. **Teacher/Parent/Admin flows chưa có bằng chứng E2E** (chỉ API code). (`backend/app/api/teacher.py`, `parent.py`, `admin.py`)
10. **FormalGeo7K chưa xử lý** (data/processed/formalgeo7k rỗng) dù có script. (`scripts/formalgeo7k/`)

### 14.2 Chức năng có code nhưng chưa kết nối
- `backend/data/mathmind.db` và frontend; không rõ migration tool (chỉ ALTER idempotent).
- `answer_linter.py` import trong pipeline; chưa kiểm tra chi tiết.
- `local_llm.py` HF backend yêu cầu base model tải đủ; không tự động tải nếu `LOCAL_ALLOW_DOWNLOAD=0`.
- `vision.py` dùng `VISION_PROVIDER` mặc định openrouter (root config) vs backend config ollama; có thể lệch.

### 14.3 Thành phần trùng lặp/không cần thiết
- Hai bộ config: root `config.py` và `backend/app/core/config.py` (khác default fallbacks).
- Hai Dockerfile backend.
- Nhiều bản model: qwen3-4b-merged vs merged-v3, nhiều checkpoint.
- `kaggle_out`, `kaggle_out_stopped`, `kaggle_out_v3`, `kaggle_out_v5` trùng dữ liệu.
- `models/` chứa cả base, adapters, merged, GGUF, cache huggingface.

### 14.4 Rủi ro hiệu năng/bảo mật/AI
- Hiệu năng: LLM cloud free tier quota; local GGUF cần GPU; RAG embedding load ~ seconds.
- Bảo mật: CORS wildcard dev; SECRET_KEY mặc định; SQLite không phù hợp production nhiều user.
- AI: difficulty classifier accuracy 66.5%; verifier unverified nhiều; model có thể hallucinate; fine-tune V2 incomplete.

---

## 15. Lộ trình phát triển

### Giai đoạn 1 – Hoàn thiện nền tảng
- Sửa lỗi TrainingArguments (evaluation_strategy) và hoàn thành V2 geometry (hoặc bỏ V2).
- Chuẩn hóa config (gộp root/backend config), CORS production, SECRET_KEY.
- Kết nối Frontend-Backend ổn định (proxy dev, env).
- E2E test cho teacher/parent/admin flows.
- Xử lý FormalGeo7K -> SFT nếu cần.

### Giai đoạn 2 – Nâng cấp AI
- Cải thiện RAG reranking (cross-encoder hoặc BM25 hybrid).
- Mở rộng solver-first cho giải tích (tích phân, giới hạn) và hình học số.
- Nâng cấp geometry 3D render (hoặc giữ LLM text).
- Hoàn thiện fine-tune geometry và đánh giá trên eval set.

### Giai đoạn 3 – Hoàn thiện sản phẩm
- Testing đầy đủ (unit/integration/API), CI.
- Tối ưu hiệu năng (cache, concurrency, quantization).
- Bảo mật (JWT refresh, rate limit, DB production).
- Deployment (Docker GPU image, healthcheck).
- Tài liệu và báo cáo đồ án.

---

## 16. Bằng chứng chính (file/dòng)

- Backend entry: `backend/app/main.py:31-54`, routers `:173-186`.
- AI engine: `backend/app/core/engine.py:51-162` (solve_math, stream).
- RAG: `rag_pipeline.py:270-858` (RAGPipeline.answer).
- Retrieval: `retrieval.py:126-320` (Retriever.retrieve).
- LLM router: `router.py:109-253` (generate), `llm_client.py:151-240` (chat).
- Local model: `local_llm.py:247-310` (status), `:588-641` (gguf).
- Verifier: `verifier.py:1668-1728` (verify_answer).
- Solver-first: `solver_first.py:338-389` (try_solve).
- Geometry: `geometry.py:99-211` (normalize_spec), `geometry_pipeline.py:49-130` (create_figure).
- Vision: `vision.py:59-108`.
- Config: `config.py:1-382`, `backend/app/core/config.py:1-169`.
- DB: `backend/app/db/database.py:28-35`, models `backend/app/models/*.py`.
- Data config: `data/vector_db/config.json` (7495 docs, 768-dim).
- Difficulty metrics: `data/models/difficulty.json` (acc 0.6649).
- Fine-tune: `tools/train_math_lora_colab.py`, `tools/build_kaggle_notebook.py`, `tools/KAGGLE_TRAIN_V2.md`.

---

*Kết thúc báo cáo.*
```

File created. Let me verify.<|end|><|start|><|start|>assistant to=shell<|channel|>analysis <|constrain|>xml<|message|><rfl:parameter name="command">
Test-Path "D:\MathMind-AI\PROJECT_AUDIT_REPORT.md"; (Get-Item "D:\MathMind-AI\PROJECT_AUDIT_REPORT.md").Length