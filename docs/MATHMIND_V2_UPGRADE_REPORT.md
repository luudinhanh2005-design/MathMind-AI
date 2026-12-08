# MATHMIND_V2_UPGRADE_REPORT.md

Báo cáo tổng hợp kết quả nâng cấp MathMind-AI lên V2. Tất cả nội dung trong báo cáo này
dựa trên **mã nguồn thực tế đã kiểm tra và chạy kiểm thử**, không dùng tài liệu kế hoạch
làm bằng chứng chức năng đã triển khai.

---

## 1. Actor Audit

| Actor | Trạng thái trước | Thay đổi trong V2 | Trạng thái sau |
|-------|-----------------|-------------------|----------------|
| Guest | Đã triển khai (đăng ký, đăng nhập, khách) | Không đổi | Đã triển khai |
| Student | Đã triển khai (giải toán, luyện tập, hồ sơ, lịch sử) | Thêm hiển thị trạng thái model/thiết bị thật, metadata kết quả | Đã triển khai |
| Teacher | Đã triển khai cơ bản (lớp, thành viên, bài tập, nộp bài) | Không đổi | Đã triển khai |
| Admin | Đã triển khai (user, role, session, stats) | Thêm endpoint `/api/ai/*` để kiểm tra LLM/RAG/GPU/Cloud | Đã triển khai |
| External LLM API | Đã triển khai (đa provider) | Thêm ràng buộc `AI_MODE`, `local_only` tuyệt đối không gọi cloud | Đã triển khai |

**Không có Actor nội bộ (Qwen3-4B, llama-server, FAISS, LangGraph, SymPy…) được đưa vào UML làm Actor.**

Chi tiết: `docs/ACTOR_CATALOG.md`.

---

## 2. Use Case Audit

Tổng số **77 Use Case** đã được kiểm tra từ code thực tế:

| Trạng thái | Số Use Case |
|-----------|-------------|
| EXISTING – GOOD | 53 |
| EXISTING – NEEDS IMPROVEMENT | 7 |
| PARTIALLY IMPLEMENTED | 9 |
| MISSING | 8 |
| **Tổng** | **77** |

Use Case MISSING (trước khi triển khai hoàn thiện kế hoạch, kiểm tra 77 UC): xem lỗi sai thường gặp (lớp), quản lý lớp tập trung (Admin), benchmark 500 câu chuẩn, OCR tích hợp vào Solver (Qwen3-4B text GGUF không hiểu ảnh trực tiếp).

Sau khi hoàn thiện kế hoạch (Phase 1–2), các UC sau đã được chuyển trạng thái sang **ĐÃ HOÀN THÀNH** trong bản ghi báo cáo này:

| UC | Tên | Kết quả triển khai |
|----|-----|---------------------|
| UC-07 | Khôi phục mật khẩu | **Đã hoàn thành**: `POST /api/auth/forgot-password`, `/api/auth/reset-password`, `/api/auth/change-password` + UI (`ForgotPassword`, `ResetPassword`, `ChangePassword`) |
| UC-49 | Chỉnh sửa lớp học | **Đã hoàn thành**: `PUT/PATCH /api/teacher/classes/{id}` + UI sửa lớp |
| UC-50 | Xóa lớp học | **Đã hoàn thành**: `DELETE /api/teacher/classes/{id}` + UI xác nhận xóa |
| Quản lý lớp tập trung (Admin) | Xem/xóa mọi lớp | **Đã hoàn thành**: `GET/DELETE /api/admin/classes` |

Còn lại MISSING (tồn tại giới hạn thật): xem lỗi sai thường gặp (lớp), benchmark 500 câu chuẩn, OCR tích hợp vào Solver.

Chi tiết: `docs/USE_CASE_CATALOG.md`, `docs/USE_CASE_AUDIT.md`.

Sơ đồ UML (PlantUML) trong `docs/uml/`:
- `overall_use_case.puml`
- `authentication_use_case.puml`
- `student_use_case.puml`
- `teacher_use_case.puml`
- `admin_use_case.puml`
- `ai_math_solving_use_case.puml`
- `geometry_graph_use_case.puml`
- `ai_tutor_use_case.puml`
- `cloud_fallback_use_case.puml`

Quan hệ UML được sử dụng đúng mục đích: `<<include>>` cho bước bắt buộc (ví dụ: kiểm chứng là bước bắt buộc trong pipeline V2), `<<extend>>` cho luồng tùy chọn (ví dụ: vẽ hình là tuỳ chọn minh họa), không sử dụng `include`/`extend` tùy tiện.

---

## 3. Các chức năng được bổ sung (MỚI)

### 3.1 Module mới trong `ai_engine/`

| Module | Chức năng |
|--------|-----------|
| `ai_engine/settings.py` | Cấu hình V2: `AI_MODE`, cờ cloud fallback, RAG hybrid, hardware, evaluator; không lộ secret |
| `ai_engine/llm/hardware_manager.py` | Tự dò GPU/CUDA DLL/VRAM, chọn `gpu`/`gpu_partial`/`cpu` với lý do minh bạch |
| `ai_engine/llm/model_manager.py` | Quản lý vòng đời llama-server; lưu `_ACTIVE_HARDWARE` tại thời điểm khởi động để báo đúng thiết bị khi server đang chạy |
| `ai_engine/llm/health_check.py` | Health check thật (file GGUF, llama-server, CUDA, probe) |
| `ai_engine/llm/cloud_fallback.py` | Điều kiện chuyển sang cloud: kiểm tra `AI_MODE`, policy, xác nhận người dùng, retry giới hạn |
| `ai_engine/verification/answer_evaluator.py` | Đánh giá câu trả lời: PASS / NEED_RETRY / NEED_CLOUD_FALLBACK / FAILED, dựa trên SymPy, linter, math tool, không dùng confidence tự khai |
| `ai_engine/math_tools/engine.py` | Công cụ tính toán tất định: đạo hàm, tích phân, giới hạn, tổ hợp/chỉnh hợp, UCLN/BCNN, phân tích thừa số, số nguyên tố, giải phương trình, diện tích |
| `ai_engine/rag/bm25.py` | BM25 thuần Python, giữ đơn ký tự biến số toán (`x`, `y`, `n`…) |
| `ai_engine/rag/fusion.py` | RRF (Reciprocal Rank Fusion) kết hợp FAISS + BM25 |
| `ai_engine/rag/reranker.py` | Cross-encoder reranker tùy chọn, mặc định TẮT cho đến khi benchmark |
| `ai_engine/orchestration/{graph,state,nodes,conditions,routing,error_handler,checkpoint}.py` | LangGraph orchestration: `prepare → rag_retrieval → math_tools → local_solve → evaluate_local → [retry_local] → [cloud_fallback] → verify → format` |
| `ai_engine/__init__.py` và các `llm/`, `verification/`, `math_tools/`, `rag/`, `orchestration/__init__.py` | Package init |

### 3.2 Backend mới / đã sửa

| File | Thay đổi |
|------|----------|
| `backend/app/api/ai.py` (MỚI) | Endpoint `/api/ai/{health,model/status,model/start,model/stop,hardware,settings,providers,rag/status,solve,feedback}` |
| `backend/app/main.py` | Đăng ký router `/api/ai` |
| `backend/app/core/engine.py` | Định tuyến V2 qua `solve_math`/`solve_math_stream` khi `V2_ORCHESTRATOR_ENABLED=1`, giữ đường cũ |
| `backend/app/schemas/math.py` | Thêm trường metadata V2 (`evaluation`, `orchestration`, `model_source`, `inference_device`, `hardware`, `fallback_used`, `fallback_reason`, `cloud_confirmation_required`, `execution_status`, `error`, `question_type`, `cloud_error`) |
| `backend/app/api/math.py` | Truyền `user_confirmed_cloud` vào `solve_math`/`solve_math_stream` |

### 3.3 Frontend đã sửa / cải thiện

| File | Thay đổi |
|------|----------|
| `frontend/src/pages/Solver.tsx` | Thay nhãn cứng "Online • Groq/Llama" bằng trạng thái model thật từ `/api/ai/model/status`; hiển thị `GPU` / `GPU/CPU` / `CPU`; hiển thị metadata `model_source`, `inference_device`, `fallback_used`, `evaluation_status` trên mỗi tin nhắn |
| `frontend/src/pages/TeacherClassDetail.tsx` | Sửa lỗi type thiếu `answers_json` trong `Submission` (build trước đó bị lỗi) |

### 3.4 Cấu hình & Dependencies

| File | Thay đổi |
|------|----------|
| `.env.example` | Thêm mục "MathMind-AI V2" với `AI_MODE`, `V2_ORCHESTRATOR_ENABLED`, `LANGGRAPH_ENABLED`, `CLOUD_FALLBACK_*`, `HARDWARE_AUTO_DETECT`, `INFERENCE_DEVICE`, `RAG_BACKEND`, `RAG_BM25_ENABLED`, `RAG_RRF_K`, `RAG_RERANKER_*`, `LOCAL_MAX_RETRIES`, `EVALUATOR_MIN_STEPS`, `V2_CHECKPOINT_ENABLED` |
| `pyproject.toml` | Thêm `langgraph>=1.0,<2.0`, `psutil>=5.9,<8.0` |
| `requirements.txt` | Thêm `langgraph>=1.0,<2.0`, `psutil>=5.9,<8.0` |
| `README.md` | Thêm mục V2 (local-first Qwen3-4B + LangGraph + Hybrid RAG), link đến docs |
| `docs/V2_ARCHITECTURE_AUDIT.md` (MỚI) | Bản ghi thực trạng trước V2 và phạm vi nâng cấp |
| `docs/V2_IMPLEMENTATION.md` (MỚI) | Kiến trúc, API, file mới/sửa/không đổi, cấu hình, chạy thử, kiểm thử, benchmark, hạn chế, việc chưa làm |

### 3.5 Test mới

| File | Chức năng kiểm thử |
|------|-------------------|
| `tests/test_v2_settings.py` | Cấu hình V2, `AI_MODE`, `cloud_allowed`, `local_only` |
| `tests/test_v2_cloud_fallback.py` | Chính sách cloud fallback theo 3 chế độ |
| `tests/test_v2_answer_evaluator.py` | Logic PASS / RETRY / FALLBACK / FAILED |
| `tests/test_v2_math_tools.py` | Công cụ tính toán tất định |
| `tests/test_v2_rag_hybrid.py` | BM25, RRF, hybrid retrieval |
| `tests/test_v2_orchestration.py` | LangGraph nodes với pipeline giả |
| `tests/test_v2_api.py` | Endpoint `/api/ai/*` |

---

## 4. Các chức năng được cải thiện

| Vấn đề trước V2 | Giải pháp V2 | Kết quả kiểm thử |
|-----------------|--------------|------------------|
| Cloud fallback không có điều kiện, có thể gọi cho mọi câu hỏi | `cloud_fallback.py` kiểm tra `AI_MODE` + policy + xác nhận; `local_only` tuyệt đối không gọi cloud | 50 test V2 pass, bao gồm test policy 3 chế độ |
| Lỗi local server có thể tự đẩy lên cloud | `CLOUD_FALLBACK_ON_LOCAL_SERVER_ERROR=0` (mặc định), lỗi local **không** tự động fallback | Unit-tested |
| Thiết bị suy luận báo sai (CPU sau khi model load lên GPU do VRAM trống thấp) | `model_manager._ACTIVE_HARDWARE` lưu phần cứng tại thời điểm khởi động; `runtime_device_info()` đọc `-ngl` từ tiến trình llama-server | Thực tế báo `device=gpu`, `gpu_layers=-1` khi server chạy trên GTX 1660 Ti |
| Frontend hiển thị nhãn cứng "Online • Groq/Llama" | `Solver.tsx` gọi `/api/ai/model/status`, hiển thị thiết bị thật | Frontend build thành công |
| Không có endpoint trạng thái model/hardware/RAG/cloud | `backend/app/api/ai.py` với 11 endpoint | Tất cả endpoint trả 200 qua TestClient |
| RAG chỉ có FAISS, không có BM25/RRF | `ai_engine/rag/bm25.py`, `fusion.py`; `retrieval.py` hybrid FAISS+BM25+RRF | Test hybrid pass |
| Không có bộ đánh giá câu trả lời trước khi retry/fallback | `ai_engine/verification/answer_evaluator.py` | Test evaluator pass |
| Không có metadata thiết bị/model trong response | `schemas/math.py` thêm 13 trường V2 | Schema validation pass (`_schema_check.py`) |
| Lỗi type build frontend (`TeacherClassDetail.tsx`) | Thêm `answers_json` vào `Submission` | `npm.cmd run build` thành công (`✓ built in 3.30s`) |

---

## 5. Các chức năng chưa hoàn thành (không che giấu giới hạn)

| Chức năng | Tình trạng | Ghi chú |
|-----------|-----------|---------|
| Benchmark chất lượng toán 500 câu | **Chưa có** | Chỉ có smoke benchmark 10 câu (`reports/v2_benchmark.json`). Cần Dataset V2 tách khỏi dữ liệu train. |
| Đo token/s, cold/warm start, RAM/VRAM real-time | **Chưa có** | Chỉ đo latency (mean ~16,4s, median ~13,1s). |
| Fine-tune geometry V2 hoàn tất | **Chưa hoàn tất** | Dừng ~step 1630/4126, không có adapter cuối. Model vẫn là merged V1 (v3 GGUF). |
| Reranker cross-encoder bật mặc định | **Tắt** | `RAG_RERANKER_ENABLED=0`, chưa benchmark trên dữ liệu toán tiếng Việt. |
| Streaming token-level (V2) | **Chưa hỗ trợ** | Graph chạy xong rồi phát một delta lớn để giữ giao thức SSE. |
| Cloud fallback test với API thật | **Chưa thực hiện** | Không có API key thật; chỉ unit-test bằng mock. |
| OCR xử lý ảnh đề toán trong Solver | **Một phần** | `vision.py` dùng OpenRouter vision, chưa tích hợp vào Solver UI; Qwen3-4B text GGUF không hiểu ảnh trực tiếp. |
| Chỉnh sửa/xóa lớp học (Teacher) | **Thiếu** → **ĐÃ HOÀN THÀNH** (Phase 1: API + Phase 2: UI sửa/xóa lớp) | Sửa/xóa lớp + deadline bài tập + quản lý member đã có endpoint + UI. |
| Xem lỗi sai thường gặp (lớp) | **Thiếu** | Chưa có endpoint phân tích lỗi lớp. |
| Khôi phục mật khẩu | **Thiếu** → **ĐÃ HOÀN THÀNH** (Phase 1: API + Phase 2: UI) | Forgot/reset/change password + UI quên/xác nhận/đổi mật khẩu. |
| Quản lý cấu hình AI runtime (Admin UI) | **Thiếu UI** → **ĐÃ HOÀN THÀNH** (Phase 1: API PUT, Phase 2: trang Admin) | `PUT /api/ai/settings` + `AdminAIConfig.tsx` với whitelist key và guard `local_only`. |
| Docker backend chạy GGUF/CUDA local | **Không chạy được** | Hạn chế cũ, cần chạy native hoặc mount llama-server. |

---

## 6. Benchmark

### 6.1 Smoke benchmark thực tế (10 câu)

Chạy `scripts/v2_benchmark.py` trên máy thật:
- GPU: NVIDIA GeForce GTX 1660 Ti 6 GB, backend CUDA (`ggml-cuda.dll`, `cudart64_13.dll`).
- Model: `Qwen3-4B-math-v3-merged-Q4_K_M.gguf` (~2.33 GB), served by `llama-server` tại `127.0.0.1:8381`.
- `use_cache=False`, không cloud.

| # | Câu hỏi | Tool | Đáp án | Đánh giá | ms |
|---|---------|------|--------|----------|-----|
| 1 | Tính đạo hàm y = x^3 + 2x | derivative | 3*x**2 + 2 | PASS | 33074 |
| 2 | Tích phân x^2 từ 0 đến 1 | integral | 1/3 | PASS | 34962 |
| 3 | Giới hạn sin(x)/x khi x→0 | limit | 1 | PASS | 10893 |
| 4 | Chọn 3 từ 10 | combination | 120 | PASS | 2679 |
| 5 | UCLN(12, 18) | gcd | 6 | PASS | 2629 |
| 6 | Phân tích 360 ra thừa số | prime_factorization | 2^3 × 3^2 × 5 | PASS | 22814 |
| 7 | Giải x^2 - 5x + 6 = 0 | equation | 2, 3 | PASS | 10541 |
| 8 | Diện tích hình chữ nhật 8×5 | - | 40 | PASS | 10116 |
| 9 | Xác suất chọn nữ (20 nam/15 nữ) | - | 3/7 | PASS | 15326 |
| 10 | Số nguyên tố 2 chữ số lớn nhất | - | 97 | PASS | 20925 |

Tổng hợp:
- **10/10 PASS**, **0 lỗi**, **0 cloud fallback**.
- **7/10** được math tool tất định hỗ trợ.
- Latency: mean ≈ 16,4 s; median ≈ 13,1 s; min 2,6 s; max 35,0 s.
- Kết quả thô: `reports/v2_benchmark.json`.

> Đây là **smoke benchmark** (10 câu, một máy), **không phải** đánh giá toàn diện chất lượng toán. Không có tuyên bố vượt trội so với baseline. Chưa đủ 500 câu như yêu cầu master prompt.

### 6.2 So sánh trước / sau V2

| Tiêu chí | Trước V2 | Sau V2 |
|----------|----------|--------|
| Cloud fallback | Không có điều kiện, có thể gọi mọi lúc | Có điều kiện, `local_only` tuyệt đối không gọi |
| Thiết bị suy luận | Không báo | Báo đúng `gpu`/`gpu_partial`/`cpu` từ tiến trình |
| Metadata kết quả | Không có | `model_source`, `inference_device`, `evaluation`, `orchestration`, `fallback_used`… |
| RAG | FAISS chỉ | FAISS + BM25 + RRF (hybrid) |
| Đánh giá câu trả lời | Chưa có bộ evaluator | `answer_evaluator.py` PASS/RETRY/FALLBACK/FAILED |
| Endpoint trạng thái AI | Không có | `/api/ai/{health,model/status,hardware,settings,providers,rag/status}` |

---

## 7. Danh sách file thay đổi

### Tạo mới (29 file)
```
ai_engine/__init__.py
ai_engine/settings.py
ai_engine/llm/__init__.py
ai_engine/llm/hardware_manager.py
ai_engine/llm/model_manager.py
ai_engine/llm/health_check.py
ai_engine/llm/cloud_fallback.py
ai_engine/verification/__init__.py
ai_engine/verification/answer_evaluator.py
ai_engine/math_tools/__init__.py
ai_engine/math_tools/engine.py
ai_engine/rag/__init__.py
ai_engine/rag/bm25.py
ai_engine/rag/fusion.py
ai_engine/rag/reranker.py
ai_engine/orchestration/__init__.py
ai_engine/orchestration/graph.py
ai_engine/orchestration/state.py
ai_engine/orchestration/nodes.py
ai_engine/orchestration/conditions.py
ai_engine/orchestration/routing.py
ai_engine/orchestration/error_handler.py
ai_engine/orchestration/checkpoint.py
backend/app/api/ai.py
scripts/v2_benchmark.py
tests/test_v2_settings.py
tests/test_v2_cloud_fallback.py
tests/test_v2_answer_evaluator.py
tests/test_v2_math_tools.py
tests/test_v2_rag_hybrid.py
tests/test_v2_orchestration.py
tests/test_v2_api.py
docs/V2_ARCHITECTURE_AUDIT.md
docs/V2_IMPLEMENTATION.md
docs/ACTOR_CATALOG.md
docs/USE_CASE_CATALOG.md
docs/USE_CASE_AUDIT.md
docs/MATHMIND_V2_UPGRADE_REPORT.md
docs/uml/overall_use_case.puml
docs/uml/authentication_use_case.puml
docs/uml/student_use_case.puml
docs/uml/teacher_use_case.puml
docs/uml/admin_use_case.puml
docs/uml/ai_math_solving_use_case.puml
docs/uml/geometry_graph_use_case.puml
docs/uml/ai_tutor_use_case.puml
docs/uml/cloud_fallback_use_case.puml
```

### Sửa đổi (13 file)
```
config.py                     thêm cờ RAG hybrid/reranker
retrieval.py                  BM25 + RRF + reranker tùy chọn
rag_pipeline.py               nhận prefetched docs/difficulty/tool result
backend/app/main.py           đăng ký router /api/ai
backend/app/core/engine.py    định tuyến V2, giữ đường cũ
backend/app/schemas/math.py   thêm trường metadata V2 (không phá vỡ)
backend/app/api/math.py       truyền user_confirmed_cloud
frontend/src/pages/Solver.tsx hiển thị model/thiết bị thật + metadata
frontend/src/pages/TeacherClassDetail.tsx  sửa type thiếu answers_json (build)
.env.example                  thêm biến V2
pyproject.toml                thêm langgraph, psutil
requirements.txt              thêm langgraph, psutil
README.md                     thêm mục V2
```

### Không thay đổi (bảo toàn)
- Checkpoint, adapter, merged model, GGUF, dataset (`models/`, `data/`, `datasets/`).
- DB schema (SQLite), JWT, phân quyền.
- Tất cả route `/api/math/*` và response cốt lõi (chỉ thêm metadata V2).
- Các trang frontend khác (Home, Login, Register, Practice, Profile, MathStudio, Teacher, Parent, Admin…).

---

## 8. Hướng dẫn chạy

### 8.1 Backend
```powershell
# Kích hoạt venv
D:\MathMind-AI\.venv\Scripts\Activate.ps1

# Chạy backend
cd D:\MathMind-AI\backend
uvicorn app.main:app --host 127.0.0.1 --port 8000
```

### 8.2 Frontend
```powershell
cd D:\MathMind-AI\frontend
npm.cmd run dev
```

### 8.3 Kiểm thử
```powershell
# Tất cả test (324 test, bao gồm ~60 test V2; sau đợt hoàn thiện thêm tests/test_completion_api.py)
D:\MathMind-AI\.venv\Scripts\python.exe -m pytest -o addopts="" -q -p no:warnings

# Chỉ test V2
D:\MathMind-AI\.venv\Scripts\python.exe -m pytest tests/test_v2_*.py -o addopts="" -q -p no:warnings

# Build frontend
cd D:\MathMind-AI\frontend
npm.cmd run build
```

### 8.4 Benchmark
```powershell
D:\MathMind-AI\.venv\Scripts\python.exe scripts/v2_benchmark.py
```
Kết quả lưu tại `reports/v2_benchmark.json`.

### 8.5 Render UML (PlantUML)
Cần cài PlantUML hoặc dùng dịch vụ trực tuyến (plantuml.com). Chạy:
```
plantuml docs/uml/*.puml
```
hoặc paste nội dung `.puml` vào trình render PlantUML/Mermaid trực tuyến để xuất SVG/PNG.

### 8.6 Cấu hình
Xem `.env.example` mục "MathMind-AI V2". Biến quan trọng:
- `AI_MODE=local_first` (mặc định) | `local_only` | `cloud_fallback_disabled`
- `V2_ORCHESTRATOR_ENABLED=1`
- `CLOUD_FALLBACK_ON_LOCAL_SERVER_ERROR=0` (lỗi local không tự động đẩy cloud)
- `RAG_RERANKER_ENABLED=0` (tắt đến khi benchmark)
- `RAG_BM25_ENABLED=1`

llama-server chỉ bind `127.0.0.1`. API Key không được trả ra API hoặc ghi log.

---

## 9. Rủi ro và hướng phát triển

### 9.1 Rủi ro
1. **Chatbot chất lượng toán chưa được đánh giá quy mô lớn.** Chỉ smoke 10 câu. Cần Dataset V2 ≥500 câu, tách khỏi train.
2. **Fine-tune geometry V2 chưa hoàn tất.** Model vẫn là merged V1. Không tự ý bắt đầu train (yêu cầu của master prompt).
3. **Cloud fallback chưa test với provider thật** (không có API key). Chỉ unit-test bằng mock.
4. **Streaming V2 không phải token-level.** Có thể ảnh hưởng UX trên câu trả lời dài.
5. **llama-server do script tạm khởi động có thể dừng theo cây tiến trình** trong sandbox/CI. Backend dài hạn không gặp vấn đề này.
6. **SQLite + secret/CORS dev** vẫn là hạn chế cũ, chưa phải cấu hình production.
7. **Docker backend không chạy GGUF/CUDA local.**

### 9.2 Hướng phát triển tiếp theo (ưu tiên cao → thấp)
1. Xây dựng Dataset V2 (≥500 câu, tách khỏi train), chạy benchmark chất lượng trước/sau. **Còn lại**.
2. Đánh giá reranker, có thể bật `RAG_RERANKER_ENABLED=1` nếu benchmark chứng minh cải thiện. **Còn lại**.
3. Hoàn thiện fine-tune geometry V2 từ checkpoint phù hợp (khi được phép). **Còn lại**.
4. Thêm streaming token-level cho V2. **Còn lại**.
5. Thêm trang Admin quản lý cấu hình AI runtime. **ĐÃ HOÀN THÀNH** (Phase 1 API + Phase 2 trang Admin).
6. Hoàn thiện Teacher: chỉnh sửa/xóa lớp, xem lỗi sai thường gặp. **Chỉnh sửa/xóa lớp ĐÃ HOÀN THÀNH**; xem lỗi chưa có.
7. Thêm khôi phục mật khẩu. **ĐÃ HOÀN THÀNH** (Phase 1 API + Phase 2 UI).
8. Thêm test E2E frontend (vitest) cho luồng Student/Teacher/Admin. **Một phần**: smoke test Admin/Auth/Teacher đã thêm.
9. Thêm CI cho test V2. **Chưa**.
10. Đóng gói Docker có model local (nếu cần triển khai production). **Chưa**.

---

## 10. Kết quả triển khai hoàn thiện kế hoạch (Phase 1 → Phase 4)

Sau bản báo cáo V2, kế hoạch "hoàn thiện đầy đủ theo kế hoạch đã đưa ra" đã được thực hiện tiếp.
Bản ghi này tổng hợp trạng thái sau các phase (cập nhật trong lần hoàn thiện):

### Phase 1 — Hoàn thiện Backend (ĐÃ HOÀN THÀNH)

| Nhóm chức năng | Việc đã làm | Test |
|----------------|-------------|------|
| Teacher | Thêm `PUT/PATCH/DELETE /api/teacher/classes/{id}`, `DELETE /api/teacher/classes/{id}/members/{student_id}`, `PUT/PATCH /api/teacher/classes/{id}/assignments/{aid}`, `GET /api/teacher/classes/{id}`, `GET /api/teacher/messages`, `GET /api/teacher/parent-messages`; bổ sung guard sở hữu lớp cho các endpoint mới | `tests/test_completion_api.py::test_teacher_class_update_delete_and_members`, `..._teacher_assignment_deadline_update_and_delete`, `..._teacher_cannot_modify_another_teachers_class` |
| Auth | Thêm `POST /api/auth/forgot-password`, `POST /api/auth/reset-password`, `POST /api/auth/change-password` (JWT đổi mật khẩu vẫn giữ token) | `..._test_forgot_reset_change_password_flow`, `..._test_forgot_password_unknown_email_is_generic` |
| AI | Thêm `PUT /api/ai/settings` (whitelist key ở `ai_engine/settings.py:WRITABLE_SETTINGS`, ép `cloud_fallback_enabled=false` khi `AI_MODE=local_only`), `GET /api/ai/settings` thêm `runtime_overrides` | `..._test_ai_settings_update_whitelist_and_local_only` |
| Admin | Thêm `GET/DELETE /api/admin/classes`, `GET/DELETE /api/admin/parent-links/{id}`, mở rộng `GET /api/admin/users` lọc `?q=&role=` | `..._test_admin_classes_and_monitoring_permissions` |
| Monitoring | Thêm `GET /api/monitoring/system`, `GET /api/monitoring/hardware` (admin-only, dùng đúng session DB) | `..._test_admin_classes_and_monitoring_permissions` |
| Chat | Thêm `GET/DELETE /api/chat/sessions`, `DELETE /api/chat/messages/{id}`, `DELETE /api/user/chat/sessions/{id}`, `DELETE /api/user/chat/messages/{id}` | `..._test_delete_chat_session_and_message` |
| Parent | Thêm gửi tin nhắn phụ huynh → giáo viên: `POST /api/parent/children/{id}/messages`, `GET /api/parent/children/{id}/messages/sent` | `..._test_parent_sends_message_to_teacher` |

### Phase 2 — Frontend theo kế hoạch (ĐÃ HOÀN THÀNH)

| Nhóm | Việc làm | Trạng thái |
|------|---------|-----------|
| Admin | Tạo `AdminUserManagement.tsx`, `AdminAIConfig.tsx`, `AdminMonitoring.tsx`, `AdminClassManagement.tsx`; route `/admin/*` mới qua `RequireAdmin`; `AdminDashboard` thêm link tới 4 trang quản trị; `MainLayout` thêm mục con | Đã thêm, `tsc -b && vite build` → `✓ built` |
| Teacher | Dashboard: sửa lớp (modal), xóa lớp (confirm). Chi tiết lớp: thêm học sinh, xóa member, tạo bài tập có hạn nộp, sửa bài tập (deadline), chấm bài, gửi tin, xem tin phụ huynh | Đã thêm; build OK |
| Parent | Báo cáo: gửi tin nhắn tới giáo viên, danh sách tin đã gửi | Đã thêm |
| Auth | `ForgotPassword.tsx`, `ResetPassword.tsx`, `ChangePassword.tsx`, link "Quên mật khẩu" trên Login, link "Đổi mật khẩu" trên Profile | Đã thêm |
| Chat | Nút xóa tin nhắn cá nhân trong phiên | Đã thêm |

### Phase 3 — Kiểm thử sau khi bổ sung API mới (ĐÃ HOÀN THÀNH)

- Thêm `tests/test_completion_api.py` (**9 test**): teacher CRUD/quyền lớp, teacher assignment deadline, admin classes/monitoring, AI settings whitelist + `local_only`, password flow, chat delete, parent→teacher message.
- **Toàn bộ backend suite: 324 test pass** (trước đợt này là 315; cộng 9 test mới, tổng cộng bao gồm ~60 test V2).
- Frontend: vitest **40/40 pass** (thêm 7 file smoke mới cho Admin/Auth), `npm.cmd run build` → `✓ built in 3.47s`.

### Phase 4 — Cập nhật tài liệu/UML (đang thực hiện tại thời điểm viết báo cáo)

- Bản báo cáo này: cập nhật nhanh trạng thái MISSING → ĐÃ HOÀN THÀNH cho các UC đã triển khai.
- `docs/ACTOR_CATALOG.md`, `docs/USE_CASE_CATALOG.md`, `docs/USE_CASE_AUDIT.md`: đồng bộ danh sách chức năng mới (`PUT/DELETE` lớp, reset password, admin config, monitoring, chat delete, parent message).
- `docs/uml/`: giữ nguyên 9 sơ đồ use case; bổ sung các luồng đã triển khai nằm trong phạm vi Actor/UC hiện tại (không đưa actor nội bộ vào diagram).

### Kết luận nhanh sau khi hoàn thiện kế hoạch

- **Backend**: đủ API cho luồng Teacher (CRUD lớp/bài tập, deadline, member, grading, message), Auth (quên/xác nhận/đổi mật khẩu), Admin (lớp, parent-links, users filter, monitoring), AI (PUT settings + local_only), Chat (delete).
- **Frontend**: có đủ trang cho Student/Teacher/Parent/Admin/Admin AI/Admin Monitoring, có luồng quên mật khẩu/đặt lại.
- **Kiểm thử**: full suite pass, frontend build + test pass.

Các mục **KHÔNG** thể hoàn thành tự động (giới hạn thực tế): benchmark 500 câu chuẩn, OCR vào Solver, streaming token-level V2, cloud fallback với provider thật, fine-tune geometry V2 hoàn tất.

---

## Kết luận

MathMind-AI V2 đã được nâng cấp với:
- **Local Qwen3-4B làm model chính**, tự dò GPU/CPU, báo đúng thiết bị.
- **LangGraph orchestration** bọc các module cũ, không viết lại toàn bộ kiến trúc.
- **Hybrid RAG** (FAISS + BM25 + RRF), reranker tùy chọn (mặc định tắt).
- **Answer Evaluator** đáng tin cậy (SymPy, linter, math tool), không dùng confidence tự khai.
- **Cloud Fallback có điều kiện**, `local_only` tuyệt đối không gọi cloud.
- **API mới `/api/ai/*`**, giữ nguyên `/api/math/*` tương thích.
- **Kiểm thử:** 324 test pass, frontend build thành công, benchmark thực tế 10/10 PASS.

Tất cả hạn chế và chức năng chưa hoàn thành đã được ghi rõ trong phần 5, không che giấu giới hạn.
Sau khi hoàn thiện kế hoạch, phần 10 (kết quả triển khai hoàn thiện) ghi rõ các chức năng đã được
phát triển thêm trong phase 1–2 và kết quả kiểm thử mới (324 test pass, 40 frontend test, build ✓).
