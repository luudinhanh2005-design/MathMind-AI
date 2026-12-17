# CẬP NHẬT HỒ SƠ ĐỀ TÀI MATHMIND-AI (so với commit `ed34bac`)

> **Phạm vi so sánh:** commit `ed34bac` (2026-11-28) → **mã nguồn hiện tại trong thư mục làm việc** tại thời điểm lập tài liệu (2026-12-17), gồm nhánh `master` tại `e870e8c` **và các thay đổi chưa commit/untracked** đang có trên đĩa.
> **Lý do ghi rõ:** `git status --short` cho thấy nhiều file đã sửa/xóa nhưng chưa commit (ví dụ xóa `backend/app/api/teacher.py`, `backend/app/api/parent.py`; thêm `math_constraints/`). Vì vậy:
> - Mục 1 thống kê riêng phạm vi commit `ed34bac..HEAD` (theo yêu cầu) và phạm vi working tree.
> - Các mục 2–8 phản ánh **code đang có thật trên đĩa hiện tại**; điểm nào lệch giữa HEAD và working tree được ghi chú.
> - Mọi số dòng lấy từ file hiện tại (trừ khi ghi rõ `git show ed34bac:...`).

---

## 1. TỔNG QUAN THAY ĐỔI

### 1.1. Commit mới (`git log ed34bac..HEAD`)

Nhánh hiện tại: `master`. Có **2 commit mới**:

| STT | Hash | Thời gian | Tác giả | Mô tả |
|---|---|---|---|---|
| 1 | `6a55ecc` | 2026-12-09 05:12 | MathMind-AI | `chore: sync source code and setup updates` |
| 2 | `e870e8c` | 2026-12-09 05:51 | MathMind-AI | `docs: add setup guide for running on another machine` |

- Commit gốc: `ed34bacc2840eefd81eddbce3d79277109c7ff4e` — 2026-11-28 03:38:23 +0700 — `feat: add parent lesson progress, messages endpoints + frontend pages; add smoke tests`.
- Khoảng thời gian: **2026-11-28 → 2026-12-09** (11 ngày).

### 1.2. Số file thay đổi theo commit range `ed34bac..HEAD`

Lệnh: `git diff --stat ed34bac..HEAD` và `git diff --name-status ed34bac..HEAD`.

| Loại | Số file |
|---|---:|
| Thêm (`A`) | 476 |
| Sửa (`M`) | 53 |
| Xóa (`D`) | 1 |
| **Tổng** | **530** |

- Tổng dòng: **+107.005 / -1.161** (`git diff --shortstat ed34bac..HEAD`).
- File bị xóa duy nhất trong commit range: `frontend/src/pages/Chat.tsx`.
- Phần lớn file thêm là báo cáo/dữ liệu/script, không phải code chạy:
  - `reports/full_system_test/` (91 file), `reports/geometry_task07/` (43), `reports/geometry_task06/` (20), `reports/geometry_task05/` (14), `reports/geometry_task04/` (11), `reports/geometry_solver/` (10), `reports/geometry_error_audit/` (9), `reports/formalgeo7k/` (8), `reports/geometry_precision/` (5), `reports/project_cleanup/` (6), `reports/_smoke_clean/` (5);
  - `data/evaluation/` (62), `scripts/full_system_test/` (30), `data/intermediate/` (8), `scripts/formalgeo7k/` (5), `tools/` (5), `docs/uml/` (9).
- Phần code chính được thêm trong commit range: gói `ai_engine/` (khoảng 46 file `.py`), `backend/app/api/ai.py`, `backend/app/api/monitoring.py`, 28 file trong `frontend/src/` (trang admin, thành phần solver, thư viện phụ trợ), 29 file test mới trong `tests/`.

### 1.3. Thay đổi chưa commit đang có trong working tree (tính đến 2026-12-17)

`git status --short`: **74 mục** đã track bị sửa/xóa + nhiều file/thư mục untracked (`git ls-files --others --exclude-standard`: **109 file**).

- So với `ed34bac`, working tree đã track có: **468 A, 55 M, 16 D, 1 R** (`git diff --name-status ed34bac`).
- Nếu tính cả 109 file untracked: khoảng **649 file** khác `ed34bac`.
- Các thay đổi working tree đáng chú ý (chưa commit):
  - **Xóa** mô-đun teacher/parent: `backend/app/api/teacher.py`, `backend/app/api/parent.py`, `backend/app/models/teacher.py`, `backend/app/models/parent.py`, `backend/app/schemas/teacher.py`, `backend/app/schemas/parent.py`, `frontend/src/components/RequireParent.tsx`, `frontend/src/pages/TeacherDashboard.tsx`, `frontend/src/pages/TeacherClassDetail.tsx`, `frontend/src/pages/ParentDashboard.tsx`, `frontend/src/pages/ParentChildReport.tsx`, `frontend/src/pages/TeacherParentSmoke.test.tsx`, `tests/test_parent_api.py`, `tests/test_teacher_api.py`.
  - **Thêm toàn bộ gói `math_constraints/`** (31 file `.py`, khoảng 11.338 dòng) và 31 file test ràng buộc mới trong `tests/` — hiện **đang được code production import** (`backend/app/api/math.py:31`, `backend/app/api/admin.py:158`, `verifier.py:1711`, `rag_pipeline.py:453`).
  - Thêm `ai_engine/geometry/figure_templates.py`, `ai_engine/steps/verify.py` và nhiều file `ai_engine/steps/*.py`, `tests/test_geometry_*` mới.
- `docs/MATH_CONSTRAINTS.md` dòng 300 tự xác nhận: “Toàn bộ thay đổi của lớp ràng buộc hiện **chưa commit**.”

> **Cảnh báo:** code hiện tại (working tree) không chạy được nếu thiếu các thư mục untracked (`math_constraints/`, `ai_engine/geometry/figure_templates.py`, `ai_engine/steps/verify.py`...). Nếu chỉ checkout `e870e8c` sẽ thiếu các phần này.

---

## 2. CHỨC NĂNG MỚI

### 2.1. Orchestration V2 (LangGraph) — local-first / cloud-first

- **Mô tả:** bọc pipeline giải toán cũ bằng đồ thị LangGraph gồm các node: `prepare → rag_retrieval → math_tools → local_solve → evaluate_local → (self_correct/evaluate_retry) → (cloud_fallback) → verify → format`. Khi chưa cài LangGraph, `Orchestrator` tự chạy tuần tự cùng thứ tự (`ai_engine/orchestration/graph.py:25-28`, `:145-185`).
- **Hai chế độ:** `local_first` (mặc định, local trước, cloud có điều kiện) và `cloud_first` (gọi cloud trước, local là fallback, `ai_engine/orchestration/graph.py:52-111`). `AI_MODE` hợp lệ: `local_first`, `local_only`, `cloud_fallback_disabled`, `cloud_first` (`ai_engine/settings.py:85`).
- **Tác nhân:** Học sinh/khách dùng thư viện giải toán; Admin cấu hình chế độ AI.
- **Luồng ngắn:** `backend/app/core/engine.py:625-645` → `get_orchestrator(pipeline).solve(...)` → các node trong `ai_engine/orchestration/nodes.py` (node `self_correct` tại dòng 358 gọi `math_constraints.self_correction.solve_with_self_correction`; node `verify` tại dòng 651 dùng `verifier`).
- **File/module:** `ai_engine/orchestration/{graph,state,nodes,conditions,routing,error_handler,checkpoint,__init__}.py`; `ai_engine/settings.py`.
- **API:** `POST /api/ai/solve` (dòng `backend/app/api/ai.py:214`, **không cần đăng nhập**) — cùng schema `SolveRequest`; `POST /api/math/solve` (`backend/app/api/math.py:45`, không cần đăng nhập) và `POST /api/math/solve/stream` (`:76`, SSE) tự chuyển sang V2 khi `V2_ORCHESTRATOR_ENABLED=1` (`backend/app/core/engine.py:99-106`, `:631-639`).
- **CSDL mới/sửa:** KHÔNG TÌM THẤY (orchestration không tạo bảng/cột mới).
- **Màn hình:** `frontend/src/pages/Solver.tsx` (hiển thị metadata V2, lời giải từng bước).
- **Thư viện mới:** `langgraph>=1.0,<2.0`, `psutil>=5.9,<8.0` (`requirements.txt:15-17`, `pyproject.toml:25-26`).

### 2.2. Dashboard AI, hardware, model manager, cloud fallback có điều kiện

- **Mô tả:**
  - Dò phần cứng thật (CPU/RAM/GPU/VRAM/CUDA DLL), chọn `gpu` / `gpu_partial` / `cpu` kèm lý do: `ai_engine/llm/hardware_manager.py:37-60`, hàm `detect_hardware` dòng 175.
  - Quản lý vòng đời `llama-server` (start/stop/status/inventory/health probe): `ai_engine/llm/model_manager.py:143-490`.
  - Health check thật (file model, server, CUDA, probe): `ai_engine/llm/health_check.py:13-79`.
  - Cloud fallback chỉ xảy ra khi `AI_MODE` + policy + có xác nhận người dùng (`cloud_fallback.decide`, `ai_engine/llm/cloud_fallback.py:89-160`); `local_only` chặn tuyệt đối tại dòng 103-104.
  - Cấu hình runtime từ Admin lưu vào `data/settings/ai_runtime.json` với whitelist key (`ai_engine/settings.py:22-33`, `update_runtime_settings` dòng 240-286); `ai_mode=local_only` luôn ép tắt cloud (`:270-273`).
- **Tác nhân:** Admin (cấu hình, xem giám sát, bật/tắt model); mọi người dùng (health/status/settings/providers).
- **Luồng ngắn:** Admin mở `/admin/ai` → `GET /api/ai/settings` → `PUT /api/ai/settings` → ghi JSON runtime → reset cache settings (`ai_engine/settings.py:280-286`).
- **API mới** (router đăng ký tại `backend/app/main.py:206-207`):

| Method | Đường dẫn | Tham số chính | Đăng nhập/vai trò | Vị trí |
|---|---|---|---|---|
| GET | `/api/ai/health` | `deep` (query bool) | Không | `backend/app/api/ai.py:49` |
| GET | `/api/ai/model/status` | `deep` | Không | `:64` |
| POST | `/api/ai/model/start` | body `force` (tuỳ chọn) | **Admin** (`_is_admin`) | `:74` |
| POST | `/api/ai/model/stop` | body `force` | **Admin** | `:89` |
| GET | `/api/ai/hardware` | — | Không | `:101` |
| GET | `/api/ai/settings` | — | Không | `:108` |
| PUT | `/api/ai/settings` | các trường whitelist (`ai_mode`, `cloud_fallback_*`, `rag_*`, `local_*`...) | **Admin** | `:137` |
| GET | `/api/ai/providers` | — | Không | `:161` |
| GET | `/api/ai/rag/status` | — | Không | `:178` |
| POST | `/api/ai/solve` | `SolveRequest` (question, use_rag, mode, user_confirmed_cloud...) | Không | `:214` |
| POST | `/api/ai/feedback` | `question`, `answer`, `rating` 1–5, `comment`, `provider`, `model` | Không | `:240` |
| GET | `/api/monitoring/hardware` | — | **Admin** | `backend/app/api/monitoring.py:33` |
| GET | `/api/monitoring/system` | — | **Admin** | `:55` |

- **CSDL mới/sửa:** KHÔNG TÌM THẤY (feedback ghi JSONL `data/logs/v2_feedback.jsonl`, `backend/app/api/ai.py:240-267`; monitoring chỉ đếm bảng cũ).
- **Màn hình mới:** `frontend/src/pages/AdminAIConfig.tsx`, `frontend/src/pages/AdminMonitoring.tsx`; route `/admin/ai`, `/admin/monitoring` (`frontend/src/App.tsx:78-79`), bảo vệ bởi `RequireAdmin` (`frontend/src/App.tsx:74`, `frontend/src/components/RequireAdmin.tsx:1-30`).
- **Thư viện mới:** `psutil>=5.9,<8.0` (tuỳ chọn cho monitoring, `backend/app/api/monitoring.py:66-74`).

### 2.3. Hybrid RAG (FAISS + BM25 + RRF) và reranker tuỳ chọn

- **Mô tả:** thêm BM25 thuần Python giữ token toán học (`ai_engine/rag/bm25.py:1-103`), RRF (`ai_engine/rag/fusion.py:1-32`), reranker cross-encoder tuỳ chọn (`ai_engine/rag/reranker.py:1-106`). `Retriever` bật `hybrid` mặc định (`retrieval.py:155-174`), nạp BM25 tại dòng 202-213, trộn FAISS + BM25 bằng RRF tại `_hybrid_candidates` dòng 423-475, rerank tại dòng 355.
- **Tác nhân:** Học sinh/khách (mọi request giải toán có `use_rag=True`).
- **Cấu hình:** `RAG_BACKEND=hybrid`, `RAG_BM25_ENABLED=1`, `RAG_RRF_K=60`, `RAG_RERANKER_ENABLED=0` mặc định (`ai_engine/settings.py:164-166`, `:209-222`; `config.py` các biến mới `MAX_RAG_CONTEXT_CHARS`, `RAG_BACKEND`, `RAG_RERANKER_*`).
- **API liên quan:** `GET /api/ai/rag/status` (`backend/app/api/ai.py:178`), không cần đăng nhập.
- **CSDL:** KHÔNG TÌM THẤY.
- **Frontend:** không có màn hình mới riêng; trạng thái RAG hiển thị trong `AdminAIConfig.tsx`.
- **Thư viện:** không thêm mới (dùng `re`, `math`, `collections`, `sentence-transformers` sẵn có).

### 2.4. Lớp ràng buộc toán học deterministic `math_constraints` (UNCOMMITTED)

- **Mô tả:** hệ rule chấm đáp án 3 trạng thái `PASS / FAIL / UNKNOWN`, chỉ `FAIL` khi chắc chắn vi phạm toán; gồm miền xác định, nghiệm ngoại lai, bất đẳng thức, hình học phẳng/giải tích/không gian, đơn vị, tập nghiệm, tương đương biểu thức, phát hiện thiếu nghiệm, lượng giác, kiểm tra từng bước giải. Kiến trúc mô tả tại `docs/MATH_CONSTRAINTS.md`.
- **Thành phần chính:**
  - Pipeline gom bước `evaluate_answer`: `math_constraints/pipeline.py:116-214` (Pre-solve → CMP → Roots → Steps → Answer → Trig, short-circuit FAIL, chạy trong sandbox).
  - Sandbox worker subprocess + timeout + complexity gate: `math_constraints/sandbox.py`.
  - Kiểm tra từng bước `STEP-01..04` (mất nghiệm, nghiệm ngoại lai, chia thiếu điều kiện, nhân bất phương trình): `math_constraints/step_verifier.py`.
  - Bóc đáp án LLM (`\boxed`, đa nghiệm, khoảng): `math_constraints/answer_extractor.py`.
  - Self-correction: `math_constraints/self_correction.py`, nối vào node `self_correct` (`ai_engine/orchestration/nodes.py:358-447`).
  - Observability JSONL + thống kê UNKNOWN: `math_constraints/observability.py:31-200`.
  - Hình học nâng cao: `geometry_rules.py`, `geometry_structured.py`, `geometry_theorem.py`, `geometry_planner.py`, `geometry_obligation.py`, `solid.py`, `analytic.py`.
- **Tác nhân:** tự động trong luồng giải toán; Admin xem thống kê.
- **Luồng ngắn:** `solve_math` → orchestrator node `verify`/`evaluate_local` → `verifier.verify_answer(question, solution, final_answer)` → `_apply_constraint_checks` (`verifier.py:1683-1800`) → `math_constraints` (pipeline nếu bật cờ, ngược lại `check_answer` + `check_solution_steps`). Cũng được dùng ở `rag_pipeline.py:453-478` (pre-solve gate), `ai_engine/math_tools/engine.py:428-498`, `ai_engine/geometry/verifier.py:132-190`, `geometry_pipeline.py:87-90`.
- **Cờ bật/tắt mặc định:** `MATH_CONSTRAINTS_PIPELINE=0` (`math_constraints/pipeline.py:30`), `MATH_CONSTRAINTS_CMP_ENABLED=0` (`completeness.py:32`), `MATH_CONSTRAINTS_P2_ENABLED=0` (`math_constraints/__init__.py:348`), `MATH_CONSTRAINTS_ADVISORY=0` (`advisory.py:34`), observability tắt (`observability.py:30-31`).
- **API mới:**
  - `POST /api/math/check` — body `question`, `answer`; trả `overall_status` + danh sách rule; **không cần đăng nhập** (`backend/app/api/math.py:233-252`).
  - `GET /api/admin/constraints/stats` — **Admin** (`backend/app/api/admin.py:156-170`).
  - `POST /api/admin/constraints/reset-log` — **Admin** (`backend/app/api/admin.py:173-180`).
- **CSDL:** KHÔNG TÌM THẤY (log JSONL).
- **Frontend:** hiển thị cảnh báo ràng buộc trong `frontend/src/pages/Solver.tsx` (`constraintViolations`, dòng 125, 355-360, 413, 619) và component `ConclusionCard`/`StepCard` (badge cảnh báo).
- **Thư viện:** dùng SymPy có sẵn; không thêm thư viện mới trong `requirements.txt`.

### 2.5. Bộ dựng lời giải từng bước & gia sư theo bước (Step Tutor)

- **Mô tả:**
  - Builder tất định cho từng nhóm toán: số học/lý thuyết số (`ai_engine/steps/number_theory.py`), giải tích (`calculus.py`), xác suất (`probability.py`), hình học (`geometry.py`), hàm số/đồ thị (`precalculus_graph.py`), nhiều bước (`advanced_multistep.py`), phương trình/hệ/bất phương trình (`quadratic.py`), số học (`arithmetic.py`), điều phối tại `ai_engine/steps/builder.py:19-33`, hàm `build_solution` dòng 280; fallback tách bước từ lời giải model (`builder.py:169`) và gắn cảnh báo bước nghi sai (`ai_engine/steps/verify.py:39`).
  - Gia sư theo bước: `step_tutor` trong `backend/app/core/engine.py:921-1050` — kiểm tra phạm vi bằng scope guard, chỉ gọi model local (`providers=["local"]`), không RAG, không cloud fallback.
- **Tác nhân:** Học sinh/khách.
- **API:** `POST /api/math/step-tutor` — body `question`, `step` (`id, order, title, body, math`), `message` (1–2000 ký tự), `history`; **không cần đăng nhập** (`backend/app/api/math.py:121-141`, schema `backend/app/schemas/math.py:99-121`).
- **CSDL:** KHÔNG TÌM THẤY.
- **Màn hình:** các component mới `frontend/src/components/solver/{SolutionHeader,StepList,StepCard,StepTutor,ConclusionCard,SolutionGraph,MathBlock,SolveBar}.tsx`; dùng trong `frontend/src/pages/Solver.tsx:19-23, 311, 933-1035`; lưu phiên bằng `frontend/src/lib/solverSession.ts`; tô đỏ "chỗ dễ sai" bằng `frontend/src/lib/emphasis.ts`.
- **Thư viện:** KHÔNG TÌM THẤY thư viện mới.

### 2.6. Geometry Engine V2 (parser, solver, verifier, dựng hình có kiểm chứng)

- **Mô tả:**
  - Parser đề hình học (kể cả chứng minh): `ai_engine/geometry/parser.py:106`, `asy_parser.py:75`, trích mục tiêu `target_extractor.py:275`.
  - Modular solver: tam giác (`solvers/triangle.py:46`), tứ giác (`quadrilateral.py:23`), đa giác (`polygon.py:39`), đường tròn (`circle.py:26`), toạ độ (`coordinate.py:35`), khối 3D (`solid.py:23` — lập phương, hộp, lăng trụ, chóp, trụ, nón, cầu), điều phối `solvers/multistep.py:140`.
  - Verifier hình học: đối chiếu đáp án solver/LLM + ràng buộc `math_constraints` (`ai_engine/geometry/verifier.py:132-190`, `:196`).
  - Dựng hình 2D có kiểm chứng: `geometry_pipeline.py:261` — thử template tất định trước (`ai_engine/geometry/figure_templates.py:36`), nếu không được thì gọi LLM tối đa 3 lượt và **chỉ trả hình khi đã kiểm chứng**; API `POST /api/math/figure` (`backend/app/api/math.py:171-231`) trả 422 nếu hình chưa kiểm chứng; ảnh được phục vụ tĩnh tại `/figures` (`backend/app/main.py:223`).
- **Tác nhân:** Học sinh/khách.
- **Quy tắc phạm vi:** API `/api/math/figure` từ chối bài 3D bằng `is_3d_geometry_problem` (`geometry.py:750`, trả `reason: "3d_unsupported"` tại `backend/app/api/math.py:191-198`).
- **CSDL:** KHÔNG TÌM THẤY.
- **Màn hình:** `Solver.tsx` gọi `/api/math/figure` (dòng 480) và hiển thị hình; `frontend/src/lib/figureUrl.ts` xử lý URL ảnh; `VisionOCR.tsx` và `Solver.tsx` có OCR/preview.
- **Thư viện:** `matplotlib>=3.8,<3.10` (`requirements.txt:12`, `pyproject.toml:20`) cho vẽ hình.

### 2.7. Scope Guard (chặn câu hỏi ngoài phạm vi toán)

- **Mô tả:** phân loại `math / non_math / needs_clarification` bằng regex và tín hiệu toán tiếng Việt/Anh, chặn trước khi gọi LLM (`ai_engine/guardrails/scope.py:425-519`, `build_blocked_payload` dòng 521).
- **Tích hợp:** `_scope_block` trong `backend/app/core/engine.py:108-128`, gọi ở `solve_math` dòng 595, `solve_math_stream` dòng 724, `step_tutor` dòng 921+.
- **API:** dùng chung `/api/math/solve`, `/api/math/solve/stream`, `/api/math/step-tutor`, `/api/ai/solve` (không cần đăng nhập). Trường trả về mới `scope` trong `SolveResponse` (`backend/app/schemas/math.py:95-96`).
- **CSDL/màn hình/thư viện mới:** KHÔNG TÌM THẤY.

### 2.8. Khôi phục / đặt lại / đổi mật khẩu

- **Mô tả:** tạo token đặt lại (lưu hash SHA-256, hạn 30 phút, vô hiệu token cũ), đặt lại mật khẩu bằng token dùng 1 lần, đổi mật khẩu khi đang đăng nhập; độ dài mật khẩu tối thiểu 6 (`backend/app/api/auth.py:37-38`, `:160-234`). **Không gửi email**: môi trường khác `production` trả `reset_token` trực tiếp trong response; production trả thông báo chung (`auth.py:162-194`).
- **Tác nhân:** Khách/người dùng quên mật khẩu; người dùng đã đăng nhập.
- **API mới:**

| Method | Đường dẫn | Body | Đăng nhập |
|---|---|---|---|
| POST | `/api/auth/forgot-password` | `email` | Không (`auth.py:160`) |
| POST | `/api/auth/reset-password` | `token`, `new_password` | Không (`auth.py:197`) |
| POST | `/api/auth/change-password` | `current_password`, `new_password` | **Có JWT** (`auth.py:220`) |

  Schema: `ForgotPasswordIn`, `ResetPasswordIn`, `ChangePasswordIn` (`backend/app/schemas/user.py:113-122`).
- **CSDL mới:** bảng `password_reset_tokens` (`backend/app/models/user.py:36-49`): `id` PK, `user_id` FK → `users.id` (indexed, not null), `token_hash` varchar(64) unique, `expires_at` datetime, `used` bool default false, `created_at` datetime.
- **Màn hình mới:** `ForgotPassword.tsx`, `ResetPassword.tsx`, `ChangePassword.tsx`; route công khai `/forgot-password`, `/reset-password` (`frontend/src/App.tsx:50-51`) và `/change-password` sau `ProtectedRoute` (`App.tsx:69-70`).
- **Thư viện:** `hashlib`, `secrets` (stdlib); KHÔNG TÌM THẤY thư viện email.

### 2.9. Xóa lịch sử chat/tin nhắn

- **Mô tả:** xóa phiên chat (kèm tin nhắn) và xóa từng tin nhắn, chỉ chủ sở hữu.
- **Tác nhân:** Người dùng đã đăng nhập.
- **API mới (JWT bắt buộc):**
  - `GET /api/chat/sessions` — liệt kê phiên của user (`backend/app/api/chat.py:38-59`).
  - `DELETE /api/chat/sessions/{session_id}` (`chat.py:61-79`).
  - `DELETE /api/chat/messages/{message_id}` (`chat.py:81-101`).
  - `DELETE /api/user/chat/sessions/{session_id}` (`backend/app/api/user.py:55-73`).
  - `DELETE /api/user/chat/messages/{message_id}` (`user.py:75-95`).
- **CSDL:** dùng bảng cũ `chat_sessions`, `chat_messages`; KHÔNG có bảng/cột mới.
- **Màn hình:** `frontend/src/pages/Chat.tsx` đã bị xóa; hiện KHÔNG TÌM THẤY nút xóa lịch sử trong giao diện chat riêng (trang `Chat` không còn route trong `App.tsx`).

### 2.10. Luyện tập: mô tả đề tùy chỉnh bằng `prompt`

- **Mô tả:** `POST /api/practice/generate` nhận thêm tham số `prompt` (tối đa 300 ký tự); khi có `prompt` thì bỏ qua ngân hàng câu hỏi và sinh đề bằng LLM theo yêu cầu riêng; nếu LLM lỗi với câu tự luận thì quay về ngân hàng (`backend/app/api/practice.py:124`, `:135-142`, `:197`, `:227-262`, `:317-333`).
- **Tác nhân:** Học sinh đã đăng nhập (`current_user=Depends(get_current_user)` tại `practice.py`).
- **CSDL:** KHÔNG có cột mới (dùng các cột `practice_attempts` đã có).
- **Màn hình:** `frontend/src/pages/Practice.tsx` (không phải file mới); nút "tạo đề tương tự" ở `Solver.tsx` dùng `/api/practice/generate` (dòng 679) qua `frontend/src/lib/similarProblem.ts:1-12`.

### 2.11. OCR/Vision mở rộng

- **Mô tả:** `POST /api/vision/extract` nhận thêm query `mode` (`auto` / `printed` / `handwriting`) để chọn provider: `handwriting` → `gemini, openrouter, ollama`; `printed` → `easyocr, pix2text, gemini`; trả thêm `model`, `warning` (`backend/app/api/vision.py:14-52`). `vision.py` bổ sung tiền xử lý ảnh, chống nghiêng, đọc ma trận/bảng bằng EasyOCR, tiệm cận, warmup (`vision.py:52`, `:141`, `:167`, `:473-511`, `:584`, `:621`).
- **Tác nhân:** Học sinh/khách (`/vision` là trang công khai trong `App.tsx:60`).
- **CSDL:** KHÔNG TÌM THẤY.
- **Màn hình:** `frontend/src/pages/VisionOCR.tsx` cập nhật (preview ảnh dòng 298-300, gọi `/api/vision/extract` dòng 168, sau đó gọi `/api/math/solve` dòng 208); lỗi OCR thân thiện qua `frontend/src/lib/ocrError.ts`.
- **Thư viện mới:** file `requirements-ocr.txt` (untracked): `easyocr>=1.7,<2.0`, `pix2text>=1.1,<2.0`, `rapidocr==3.9.2`.

### 2.12. Trang quản trị người dùng / lớp học (frontend) và trang đổi mật khẩu

- **Màn hình mới:** `frontend/src/pages/AdminUserManagement.tsx`, `AdminClassManagement.tsx`, `AdminAIConfig.tsx`, `AdminMonitoring.tsx`; route `/admin/users`, `/admin/classes`, `/admin/ai`, `/admin/monitoring` (`App.tsx:74-80`). `RequireAdmin` chuyển từ `RequireTeacher.tsx` (rename R086, `frontend/src/components/RequireAdmin.tsx`).
- **API tương ứng hiện có:** `/api/admin/users` (lọc `q`, `role`), toggle-active/superuser, role, DELETE user (`backend/app/api/admin.py:40-133`); `/api/monitoring/*`; `/api/ai/*`.
- **Lưu ý:** `AdminClassManagement.tsx` gọi `GET /api/admin/classes` (dòng 32) và `DELETE /api/admin/classes/{id}` (dòng 59) — **các endpoint này KHÔNG có trong backend hiện tại** (xem mục 4, 5).

### 2.13. Thư viện/công nghệ mới thêm (tổng hợp)

| Thư viện | Phiên bản | Nơi khai báo | Dùng cho |
|---|---|---|---|
| `langgraph` | `>=1.0,<2.0` | `requirements.txt:16`, `pyproject.toml:25` | Orchestration V2 |
| `psutil` | `>=5.9,<8.0` | `requirements.txt:17`, `pyproject.toml:26` | Dò phần cứng + monitoring |
| `matplotlib` | `>=3.8,<3.10` | `requirements.txt:12`, `pyproject.toml:20` | Vẽ hình 2D |
| `easyocr` | `>=1.7,<2.0` | `requirements-ocr.txt:7` (untracked) | OCR đề in |
| `pix2text` | `>=1.1,<2.0` | `requirements-ocr.txt:8` | OCR công thức |
| `rapidocr` | `==3.9.2` | `requirements-ocr.txt:9` | Phụ thuộc ghim cho pix2text |

- Frontend: `frontend/package.json` **không đổi** so với `ed34bac` (cùng dependencies/devDependencies).

---

## 3. CHỨC NĂNG ĐƯỢC SỬA / CẢI TIẾN

### 3.1. Backend

- **Định tuyến 2 đường trong engine** (`backend/app/core/engine.py:574-703`):
  - Thay đổi: `solve_math` chạy scope guard trước (dòng 595), thử giải máy tính tất định `_try_calculator_answer` (dòng 321, gọi ở 605-613), thử nghiệm hình học tất định `_deterministic_geometry_solution` (dòng 465, gọi ở 615-620), rồi mới chọn V2 orchestrator (dòng 625-645) hay pipeline cũ.
  - `solve_math_stream` cũng đi qua scope guard + V2 (dòng 705-820).
  - `step_tutor` là hàm mới chỉ local (`engine.py:921`).
- **Kiểm chứng đáp án** (`verifier.py`): `verify_answer(question, solution, final_answer)` truyền cả lời giải; `_apply_constraint_checks` chạy `math_constraints` (pipeline nếu bật cờ, ngược lại `check_answer` + `check_solution_steps` + consistency), nâng trạng thái `failed` khi vi phạm (`verifier.py:1683-1800`, `:1838-1906`). Schema `VerificationSchema` thêm `constraint_results` (`backend/app/schemas/math.py:55`).
- **`rag_pipeline.py`:** nhận `prefetched_documents`, `prefetched_difficulty`, `prefetched_tool_result` (`rag_pipeline.py:439-441`), pre-solve gate bằng `check_pre_solve` (dòng 453-478), đưa `constraint_violations` và `constraint_results` ra payload (`rag_pipeline.py:130-180`).
- **`ai_engine/math_tools/engine.py`:** thêm kiểm tra ràng buộc sau khi tool giải (`_apply_constraint_guards`, dòng 428-498).
- **Chặn tài khoản bị khóa:** `get_current_user` từ chối `is_active=False` (`backend/app/core/security.py:83-107`).
- **Đăng ký tài khoản:** tự đăng ký chỉ được `role=student`; user thật đầu tiên thành `is_superuser`; trả token ngay (`backend/app/api/auth.py:60-89`). Guest/upgrade đã có từ `ed34bac`.
- **Admin:** `GET /api/admin/users` nhận lọc `q`, `role` (`admin.py:40-71`); thêm `POST /users/{id}/role` chỉ nhận `student|admin` (`admin.py:101-118`); thêm `DELETE /users/{id}` chặn xóa admin (`admin.py:120-133`); thêm thống kê/reset log ràng buộc (`admin.py:156-180`).
- **Analytics:** sửa SQL đếm đúng với SQLite bằng `case(...)` thay cho `.cast(int)` (`backend/app/api/analytics.py:78`, `:106`).
- **Practice:** thêm `prompt` (xem 2.10).
- **Vision API:** thêm `mode` và 3 trường trả về (xem 2.11).
- **Main:** bỏ đăng ký router `teacher`, `parent`; thêm `/api/ai`, `/api/monitoring` (`backend/app/main.py:195-207`); mount `/figures` (`:223`); startup warmup vision → pipeline → local model tuần tự (`main.py:45-51`, `:84-121`).

### 3.2. AI engine

- **Evaluator** (`ai_engine/verification/answer_evaluator.py`): trạng thái `PASS / NEED_RETRY / NEED_CLOUD_FALLBACK / FAILED` (dòng 17-20); chấm theo tín hiệu: có lời giải, có đáp án cuối, không bị cắt, đủ bước (`_step_count` dòng 55), khớp math tool, SymPy verified/failed/unverified, answer linter; `unverified` không bị coi là sai (dòng 224-228). `evaluate_cloud` không chấp nhận đáp án cloud nếu SymPy báo sai (dòng 243-268).
- **Config mặc định mới** (`ai_engine/settings.py:153-228`): `AI_MODE=local_first`, `V2_ORCHESTRATOR_ENABLED=1`, `LANGGRAPH_ENABLED=1`, `CLOUD_FALLBACK_REQUIRE_CONFIRMATION=1`, `CLOUD_FALLBACK_ON_LOCAL_SERVER_ERROR=0`, `EVALUATOR_MIN_STEPS=2`, `LOCAL_MAX_RETRIES=1`, `RAG_BACKEND=hybrid`, `RAG_BM25_ENABLED=1`, `RAG_RERANKER_ENABLED=0`, `RAG_TOP_K=5`, `RAG_CANDIDATE_K=40`, `LOCAL_MAX_CONCURRENCY=1`.
- **Retrieval** (`retrieval.py`): nhận cờ hybrid/BM25/reranker ở `Retriever.__init__` dòng 144-174; khi hybrid lỗi thì vẫn dùng FAISS (dòng 211-213); RRF cộng boost 0.15 vào score (dòng 350-352); ghi `last_retrieval` chi tiết backend/RRF.
- **Guardrails scope** chặn câu ngoài toán trước khi chiếm slot suy luận (`backend/app/core/engine.py:108-128`; `ai_engine/guardrails/scope.py`).
- **Evaluator + self_correct** nối vào graph: `graph.py:41-42`, `:85-112`; `nodes.py:358-447`.
- **Geometry solver/verifier** bổ sung target eligibility, chống trả lời sai mục tiêu (`ai_engine/geometry/solvers/multistep.py:37-137`), đối chiếu ràng buộc (`ai_engine/geometry/verifier.py:132-190`).

### 3.3. Frontend

- **`frontend/src/pages/Solver.tsx`:** thay luồng hiển thị cũ bằng bộ component mới: `SolveBar`, `SolutionHeader`, `StepList`, `StepTutor`, `ConclusionCard` (dòng 19-23); gọi `/api/math/solve/stream` (dòng 513) và fallback `/api/math/solve` (dòng 605); gọi `/api/math/figure` (dòng 480); gọi `/api/math/step-tutor` (dòng 311); nút tạo đề tương tự gọi `/api/practice/generate` (dòng 679); hiển thị cảnh báo ràng buộc; lưu phiên vào localStorage (`frontend/src/lib/solverSession.ts`).
- **`frontend/src/pages/VisionOCR.tsx`:** preview ảnh, gửi ảnh lên `/api/vision/extract`, cho sửa văn bản OCR rồi gửi `/api/math/solve` (dòng 168, 208, 298).
- **`frontend/src/App.tsx`:** thêm lazy pages + route mới; thêm route `/chat`? KHÔNG TÌM THẤY (đã bỏ `Chat.tsx`); thêm `/forgot-password`, `/reset-password`, `/change-password`, `/admin/users`, `/admin/classes`, `/admin/ai`, `/admin/monitoring`; bọc admin bằng `RequireAdmin` (`App.tsx:14-79`).
- **`frontend/src/components/MainLayout.tsx`:** thêm mục admin con `/admin/users`, `/admin/classes`, `/admin/ai`, `/admin/monitoring` (dòng 51-56), kiểm tra vai trò admin qua `/api/me` (dòng 92+).
- **`frontend/src/lib/` thêm mới:** `emphasis.ts` (tô đỏ chỗ dễ sai), `ocrError.ts` (thông báo lỗi OCR), `similarProblem.ts` (sinh đề bậc hai tương tự), `solverSession.ts` (lưu phiên), `figureUrl.ts` (dựng URL ảnh), kèm test `.test.ts`.
- **`frontend/vite.config.ts`:** thêm proxy `/figures` → `http://127.0.0.1:8000` (dòng 20-24).
- **`frontend/src/pages/Login.tsx`, `Profile.tsx`, `Home.tsx`, `AdminDashboard.tsx`, `Navbar.tsx`, `MathExpr.tsx`, `GraphCanvas.tsx`:** sửa để thêm link quên/đổi mật khẩu, link quản trị, hiển thị math/hình.

### 3.4. Cấu hình / CI / khởi chạy

- **`.env.example`:** thêm 40 dòng mục “MathMind-AI V2” (AI_MODE, V2_ORCHESTRATOR_ENABLED, LANGGRAPH_ENABLED, CLOUD_FALLBACK_*, HARDWARE_AUTO_DETECT, INFERENCE_DEVICE, RAG_*, LOCAL_MAX_RETRIES, EVALUATOR_MIN_STEPS, V2_CHECKPOINT_ENABLED) — dòng 154-193.
- **`config.py`:** thêm `MAX_RAG_CONTEXT_CHARS`, `RAG_BACKEND`, `RAG_RERANKER_*`, `GEOMETRY_SOLVER_ENABLED`, `VISION_PROVIDER`, `VISION_MODEL` (qua `git diff ed34bac -- config.py`).
- **`.github/workflows/ci.yml`:** thêm bước chạy benchmark ràng buộc `python scripts/evaluate_constraints.py --min-trap 95 --max-false-reject 0 --show-failures` (dòng 24-28); bước `python -m pytest -q` (dòng 33-36) chạy toàn bộ `tests/` (gồm `tests/test_v2_*.py`).
- **Script khởi chạy:** `setup.ps1`, `start_all.ps1`, `start_backend.ps1` sửa; thêm `start_llama.ps1` (132 dòng) khởi động llama-server.
- **Test/ràng buộc:** thêm `scripts/evaluate_constraints.py`, `tools/quick_test.py`, `tools/filter_sft_data.py`, `tools/prepare_kaggle_upload.py`, `tools/build_kaggle_notebook.py`, notebook `tools/kaggle_train_viet_geometry_vqa.ipynb`.

---

## 4. CHỨC NĂNG BỊ XÓA HOẶC THAY THẾ

| Mục | Trạng thái | Bằng chứng |
|---|---|---|
| Trang chat riêng `frontend/src/pages/Chat.tsx` | **Đã xóa** (trong commit `ed34bac..HEAD`) | `git diff --name-status --diff-filter=D ed34bac..HEAD` → `D frontend/src/pages/Chat.tsx`; `frontend/src/App.tsx` không còn route `/chat` |
| Mô-đun giáo viên (`/api/teacher/*`: lớp, thành viên, bài tập, nộp bài, nhắn tin) | **Đã xóa khỏi code hiện tại** (working tree chưa commit) | `backend/app/api/teacher.py`, `backend/app/models/teacher.py`, `backend/app/schemas/teacher.py`, các trang `TeacherDashboard.tsx`, `TeacherClassDetail.tsx`, `RequireTeacher.tsx` bị xóa; `backend/app/main.py:195-207` không còn router teacher |
| Mô-đun phụ huynh (`/api/parent/*`) | **Đã xóa khỏi code hiện tại** (working tree chưa commit) | `backend/app/api/parent.py`, `models/parent.py`, `schemas/parent.py`, `ParentDashboard.tsx`, `ParentChildReport.tsx`, `RequireParent.tsx` bị xóa |
| Quản lý lớp tập trung của Admin (`GET/DELETE /api/admin/classes`, `GET/DELETE /api/admin/parent-links`) | **Có trong HEAD `e870e8c`** (`git show HEAD:backend/app/api/admin.py` dòng 188-281) nhưng **đã bị xóa trong working tree**; `backend/app/api/admin.py` hiện không còn | Đối chiếu `git show HEAD:...` với `backend/app/api/admin.py:1-180` |
| `RequireTeacher.tsx` | **Đổi tên/thay thế** thành `RequireAdmin.tsx` | `git diff --name-status ed34bac` → `R086 frontend/src/components/RequireTeacher.tsx → frontend/src/components/RequireAdmin.tsx` |
| Test teacher/parent (`tests/test_teacher_api.py`, `tests/test_parent_api.py`, `tests/test_completion_api.py`) | **Đã xóa** | `git status --short` / `git diff --name-status ed34bac` |
| Test hình học cũ (`tests/test_geometry_parser.py`, `test_geometry_solver.py`, `test_geometry_verifier.py`, `test_geometry_target_routing.py`, `test_geometry_integration.py`, `test_geometry_verify.py`) | **Đã xóa** trong working tree; thay bằng các bộ test mới untracked (`tests/test_geometry_p0_p1.py`, `test_geometry_figure_templates.py`, `test_geometry_figure_accuracy.py`, `test_geometry_diameter_tangent_p0.py`, `test_geometry_parser_proof.py`) | `git status --short` |
| Đăng ký router `teacher`/`parent` trong `main.py` | **Đã bỏ** | `git show ed34bac:backend/app/main.py` dòng 185-186 có 2 dòng include; `backend/app/main.py:195-207` không còn |
| Ghi chú lệch tài liệu | `docs/MATHMIND_V2_UPGRADE_REPORT.md:43-49, 155-157, 419-430` vẫn ghi các mục “ĐÃ HOÀN THÀNH” (teacher sửa/xóa lớp, Admin classes, parent message) — **không còn đúng với code hiện tại** | Đối chiếu code hiện tại ở trên |

---

## 5. TRẠNG THÁI "CHƯA LÀM" CŨ NAY ĐÃ XONG

| Mục trong hồ sơ cũ | Trạng thái hiện tại | Bằng chứng / Ghi chú |
|---|---|---|
| **Khôi phục mật khẩu** | **Đã làm (một phần: chưa gửi email)** | API `POST /api/auth/forgot-password` (`backend/app/api/auth.py:160`), `POST /api/auth/reset-password` (`:197`), `POST /api/auth/change-password` (`:220`); bảng `password_reset_tokens` (`backend/app/models/user.py:36-49`); UI `ForgotPassword.tsx`, `ResetPassword.tsx`, `ChangePassword.tsx` + route `App.tsx:50-51, 69-70`. **KHÔNG TÌM THẤY** code gửi email; môi trường dev trả token trực tiếp trong response (`auth.py:191-194`). |
| **Sửa/xóa lớp học** | **KHÔNG TÌM THẤY trong code hiện tại** (đã có ở commit HEAD rồi bị xóa chưa commit) | Working tree không có `backend/app/api/teacher.py` (chứa `PUT/PATCH/DELETE /api/teacher/classes/{id}` ở HEAD: `git show HEAD:backend/app/api/teacher.py:111,137`) và không có `GET/DELETE /api/admin/classes` (HEAD: `git show HEAD:backend/app/api/admin.py:237,281`). Trang `frontend/src/pages/AdminClassManagement.tsx:32,59` vẫn gọi `/api/admin/classes` nhưng backend không có endpoint → hiện không hoạt động. |
| **Endpoint xóa lịch sử** | **Đã làm (API), UI chat riêng đã bị xóa** | `DELETE /api/chat/sessions/{session_id}` (`backend/app/api/chat.py:61`), `DELETE /api/chat/messages/{message_id}` (`chat.py:81`), `DELETE /api/user/chat/sessions/{session_id}` (`backend/app/api/user.py:55`), `DELETE /api/user/chat/messages/{message_id}` (`user.py:75`). **KHÔNG TÌM THẤY** nút xóa trong UI hiện tại vì `frontend/src/pages/Chat.tsx` đã xóa. |
| **CI cho test V2** | **Đã có ở mức chạy toàn bộ pytest; KHÔNG có job riêng cho V2** | `.github/workflows/ci.yml:33-36` chạy `python -m pytest -q` trên toàn bộ `tests/` nên gồm `tests/test_v2_*.py`; thêm bước gate ràng buộc dòng 24-28. Không có bước/job riêng chỉ định `tests/test_v2_*.py` → phần “CI riêng cho V2” KHÔNG TÌM THẤY. |
| **Hình học 3D** | **Đã làm một phần (solver công thức 3D + rule kiểm tra), chưa có vẽ hình 3D** | Solver 3D: `ai_engine/geometry/solvers/solid.py:23-251` (lập phương, hộp, lăng trụ, chóp, trụ, nón, cầu). Rule 3D: `math_constraints/analytic.py` (OXYZ-01..04), `math_constraints/solid.py` (SOLID-01..03). API vẽ hình từ chối 3D: `backend/app/api/math.py:191-198` trả `reason: "3d_unsupported"`; `geometry.py:750` chỉ là hàm nhận diện. **Vẽ hình 3D: KHÔNG TÌM THẤY.** |
| **Adapter hình học V2** | **Có file adapter trên đĩa; không tìm thấy bằng chứng được nối làm model mặc định trong code** | `models/qwen3_4b_math_geo_v2/adapter_model.safetensors` (132.187.888 bytes, dated 2026-12-06) và `models/qwen3_4b_math_final_v2/` (adapter + `checkpoint-700`, `checkpoint-750`); log train `kaggle_out_v14/logs/training_report.json` ghi `dataset: Viet-Geometry-VQA`, `train_rows: 16503`, `epochs: 2`, `global_step: 4076`, `train_loss: 0.4217`. Ngoài ra có `models/qwen3-4b-v5-adapter/` và `models/qwen3-4b-v5-merged/`, GGUF `models/qwen3-4b-gguf/Qwen3-4B-math-v5-merged-Q4_K_M.gguf`. Tài liệu `docs/V2_IMPLEMENTATION.md` mục 7 (dòng 218-230) vẫn ghi “Fine-tune geometry V2 chưa hoàn tất”; hướng dẫn train `tools/KAGGLE_TRAIN_V2.md`. Việc chọn model nằm ở biến môi trường `LOCAL_GGUF_MODEL`/`LOCAL_ADAPTER` (`ai_engine/settings.py:167-168`) — không đọc `.env` để tránh lộ secret, nên **không xác nhận** có đang dùng adapter geo_v2 làm mặc định hay không. |
| **Reranker** | **Đã có code, mặc định TẮT, chưa có benchmark** | `ai_engine/rag/reranker.py:1-106` (cross-encoder local, không tự tải nếu `RAG_RERANKER_ALLOW_DOWNLOAD=0`); tích hợp `retrieval.py:355` và `_maybe_rerank`; mặc định `rag_reranker_enabled=_bool("RAG_RERANKER_ENABLED", False)` (`ai_engine/settings.py:214`). **Benchmark reranker: KHÔNG TÌM THẤY** (các tài liệu `docs/V2_IMPLEMENTATION.md:202-207`, `docs/MATHMIND_V2_UPGRADE_REPORT.md:352-353` ghi “chưa benchmark”). |
| **Docker chạy GGUF** | **KHÔNG TÌM THẤY** | `Dockerfile:11-15` chỉ copy các file `.py` cũ (`rag_pipeline.py`, `retrieval.py`, `config.py`…) và `backend/`; **không copy `ai_engine/`, `math_constraints/`, `models/`**, không cài CUDA/llama-server. `docker-compose.yml` chỉ có 2 service `backend` và `frontend`; backend mặc định `LLM_PROVIDER: groq` (`docker-compose.yml:15`), có volume `./models:/app/models` (`:30`) nhưng không có service `llama-server`/GGUF. |

---

## 6. SỐ LIỆU CẬP NHẬT

### 6.1. Kiểm thử Python (tự chạy ngày 2026-12-17)

- Lệnh đã chạy: `PYTHONPATH=E:/MathMind-AI ./ .venv/Scripts/python.exe -m pytest tests -q -o addopts= -p no:cacheprovider -W ignore --tb=no` (kèm shim nạp namespace `scripts` trỏ vào thư mục `scripts/` của project — xem ghi chú dưới).
- **Kết quả: 1 failed, 1545 passed — tổng 1546 test — thời gian 88,90 giây** (`exit code 1`).
- Test fail: `tests/test_security_regressions.py::test_self_registration_keeps_teacher_and_parent` (dòng 109-117) — test kỳ vọng tự đăng ký với `role=teacher/parent` thành công và `/api/teacher/classes`, `/api/parent/children` trả 200; hiện các router này đã bị xóa khỏi working tree nên test fail.
- **Lưu ý môi trường:** chạy trực tiếp `python -m pytest tests` bị **3 lỗi thu thập** (`tests/test_constraint_adversarial.py`, `test_constraint_benchmark.py`, `test_constraint_equivalent.py`) do `from scripts.evaluate_constraints import ...` nhưng trong `.venv/Lib/site-packages/` có gói tên `scripts` che mất thư mục `scripts/` của project (`ModuleNotFoundError: No module named 'scripts.evaluate_constraints'`). Đây là lỗi môi trường/đóng gói, không phải lỗi logic test.
- Số file test: **70** file `tests/test_*.py` hiện tại (so với **26** file tại `ed34bac`).
- Số liệu lịch sử trong file báo cáo (không tự chạy lại):
  - `TEST_FINAL_SUMMARY.md:3` ghi **1558/1558 pass** (báo cáo cũ, trước khi xóa teacher/parent).
  - `reports/full_system_test/test_results.json`: `backend_tests.total = 380, passed = 380`, ngày 2026-12-03.

### 6.2. CSDL

- **Số bảng theo model hiện tại: 13 bảng** (`grep __tablename__ backend/app/models/*.py`):
  `users`, `password_reset_tokens` (mới), `chat_sessions`, `chat_messages`, `practice_attempts`, `courses`, `chapters`, `lessons`, `lesson_progress`, `formulas`, `user_stats`, `badges`, `user_badges`.
- Tại `ed34bac`: **18 bảng** (13 bảng cũ + 5 bảng teacher/parent: `teacher_classes`, `teacher_class_members`, `teacher_assignments`, `teacher_submissions`, `teacher_messages`, `parent_children` — thực tế 6 bảng; trong đó 12 bảng còn giữ + thêm `password_reset_tokens` = 13).
- File SQLite thực tế `backend/data/mathmind.db` còn **20 bảng** (gồm 7 bảng cũ `parent_children`, `parent_messages`, `teacher_assignments`, `teacher_class_members`, `teacher_classes`, `teacher_messages`, `teacher_submissions` do chưa xóa khỏi file DB).
- Bảng mới duy nhất: `password_reset_tokens` (`id` PK, `user_id` FK→`users.id`, `token_hash` VARCHAR(64) UNIQUE, `expires_at` DATETIME, `used` BOOLEAN, `created_at` DATETIME) — `backend/app/models/user.py:36-49`.
- Cột mới/sửa khác: KHÔNG TÌM THẤY (cột `users.role` đã có từ `ed34bac`; `practice_attempts` không đổi trong khoảng so sánh này).

### 6.3. Endpoint API

- Đếm từ decorator `@router.*`/`@app.*` trong `backend/app/api/*.py` + `backend/app/main.py`:
  - **Hiện tại: 74 endpoint** (`ai` 11, `admin` 9, `math` 8, `auth` 7, `practice` 7, `user` 7, `courses` 6, `chat` 5, `gamification` 4, `analytics` 3, `main` 3, `monitoring` 2, `error_detection` 1, `vision` 1).
  - Tại `ed34bac`: **63 endpoint**.
- Chênh lệch: **+25 endpoint mới** (11 `/api/ai/*`, 2 `/api/monitoring/*`, 3 auth password, 3 chat delete/list, 2 user delete, 2 math `/step-tutor` + `/check`, 2 admin constraints) và **-14 endpoint bị xóa** (9 `/api/teacher/*`, 4 `/api/parent/*`, 1 `/api/admin/parent-links`).
  - Ngoài ra tại HEAD `e870e8c` có thêm `GET/DELETE /api/admin/classes`, `GET/DELETE /api/admin/parent-links` nhưng các endpoint này đã bị xóa trong working tree.

### 6.4. Trang frontend

- **Hiện tại: 21 file trang** trong `frontend/src/pages/*.tsx` (không tính 1 file test `AdminAuthSmoke.test.tsx`), tương ứng **22 route** trong `frontend/src/App.tsx:47-83` (gồm route bắt tất cả `*`).
- Tại `ed34bac`: 18 file trang thực (19 nếu tính `TeacherParentSmoke.test.tsx`).
- Trang mới so với `ed34bac` (còn tồn tại): `ForgotPassword.tsx`, `ResetPassword.tsx`, `ChangePassword.tsx`, `AdminUserManagement.tsx`, `AdminAIConfig.tsx`, `AdminMonitoring.tsx`, `AdminClassManagement.tsx`.
- Trang bị xóa: `Chat.tsx`, `TeacherDashboard.tsx`, `TeacherClassDetail.tsx`, `ParentDashboard.tsx`, `ParentChildReport.tsx`.

### 6.5. Kết quả đánh giá / benchmark có trong repo

Các số liệu dưới đây là **đọc từ file báo cáo**, không chạy lại benchmark:

| Báo cáo | Thời điểm | Kết quả | File |
|---|---|---|---|
| Smoke benchmark V2 (10 câu, GPU GTX 1660 Ti, Qwen3-4B v3 GGUF, không cloud) | 2026-11-30 | `total=10`, `errors=0`, `tool_solved=7`, `fallback_used=0`, latency mean 16.396,1 ms / median 13.109,5 ms / min 2.629,3 ms / max 34.961,9 ms | `reports/v2_benchmark.json` |
| Benchmark `math_constraints` mặc định | `generated_at` 2026-12-14, `git_commit` `e870e8c` | Trap **176/176 (100%)**, valid **168/168**, false-reject **0.0%**, `tokens_added=0`; p50≈1,24 ms (trap) / 1,10 ms (valid), p95≈8,44 ms / 10,04 ms | `reports/math_constraints/benchmark_latest.json`, `.csv` |
| Benchmark riêng P2 (ALG-01/02) | — | Trap **38/38 (100%)**, valid **40/40 (0% false-reject)**; p50≈11,63 ms, p95≈14,77 ms | `reports/math_constraints/benchmark_p2.json`, `.csv` |
| Geometry TASK 07.2 (100 câu `rag_eval_geometry.csv`, model v5 GGUF) | 2026-12-08 | **36 PASS / 59 FAIL / 5 UNPARSEABLE** (accuracy 36%); 64 lỗi được phân tích; solver UNSUPPORTED 69, SOLVED 2 | `reports/geometry_task07/24_task072_final_report.md` |
| Bộ nhãn đa nhãn 100 câu (cũ) | — | `micro_f1=0.6921`, `exact_match=0.25`, `gold_rows=100` | `data/evaluation/evaluation_summary.json` |
| RAG eval 100 câu (cũ) | — | `accuracy=0.99`, `num_evaluated=100`, `mean_latency=1.81` | `data/evaluation/rag_report.json` |
| Full system test (lịch sử) | 2026-12-03 | backend pytest 380/380 pass; môi trường `local_only`, GGUF v3 | `reports/full_system_test/test_results.json` |

- **Benchmark mới cho reranker / 3D / cloud thật / 500 câu chuẩn: KHÔNG TÌM THẤY** trong `reports/` và `data/evaluation/`.

---

## 7. SƠ ĐỒ CẦN VẼ LẠI

### 7.1. Use case mới (V2 + quản trị + tài khoản)

```mermaid
flowchart LR
    Guest((Khách))
    Student((Học sinh))
    Admin((Admin))
    LLM[[LLM local/cloud]]

    subgraph MathMind["MathMind-AI (phần mới/changed)"]
        UC1[Giải toán V2 local-first]
        UC2[Gia sư theo từng bước]
        UC3[Kiểm tra đáp án bằng math_constraints]
        UC4[Vẽ hình 2D có kiểm chứng]
        UC5[Đọc ảnh đề toán]
        UC6[Quên/đặt lại mật khẩu]
        UC7[Đổi mật khẩu]
        UC8[Xóa phiên/tin nhắn chat]
        UC9[Cấu hình AI runtime]
        UC10[Giám sát hệ thống & AI]
        UC11[Xem thống kê ràng buộc UNKNOWN]
        UC12[Quản lý người dùng]
        UC13[Quản lý lớp học tập trung - thiếu backend]
    end

    Guest --> UC1
    Guest --> UC5
    Guest --> UC6
    Student --> UC1
    Student --> UC2
    Student --> UC3
    Student --> UC7
    Student --> UC8
    UC1 -.->|include| UC3
    UC1 -.->|extend| UC4
    UC4 -.->|include| UC3
    UC1 --> LLM
    Admin --> UC9
    Admin --> UC10
    Admin --> UC11
    Admin --> UC12
    Admin -.->|ghi chú: thiếu API| UC13
```

### 7.2. ERD (phần CSDL mới/sửa/đã bỏ model)

```mermaid
erDiagram
    USERS ||--o{ PASSWORD_RESET_TOKENS : "tạo token"
    USERS ||--o{ CHAT_SESSIONS : "sở hữu"
    CHAT_SESSIONS ||--o{ CHAT_MESSAGES : "chứa"
    USERS ||--o{ PRACTICE_ATTEMPTS : "làm"
    USERS ||--o| USER_STATS : "có"
    USERS ||--o{ USER_BADGES : "đạt"
    BADGES ||--o{ USER_BADGES : "được trao"
    COURSES ||--o{ CHAPTERS : "gồm"
    CHAPTERS ||--o{ LESSONS : "gồm"
    USERS ||--o{ LESSON_PROGRESS : "tiến độ"
    LESSONS ||--o{ LESSON_PROGRESS : "theo dõi"
    FORMULAS }o--o| LESSONS : "lesson_slug"

    USERS {
        int id PK
        string email UK
        string username UK
        string hashed_password
        bool is_active
        bool is_superuser
        string role "student|admin (code hiện tại)"
    }
    PASSWORD_RESET_TOKENS {
        int id PK
        int user_id FK
        string token_hash UK
        datetime expires_at
        bool used
        datetime created_at
    }
    CHAT_SESSIONS {
        int id PK
        int user_id FK
        string title
        datetime created_at
        datetime updated_at
    }
    CHAT_MESSAGES {
        int id PK
        int session_id FK
        string role
        text content
        text metadata_json
        datetime created_at
    }
    PRACTICE_ATTEMPTS {
        int id PK
        int user_id FK
        string topic
        string difficulty
        text question
        text user_answer
        text correct_answer
        bool is_correct
        string question_type
        text options_json
        float score
        int time_spent_ms
        string session_id
        string question_hash
        bool verified
        string source
        datetime created_at
    }
```

> Ghi chú ERD: các bảng `teacher_classes`, `teacher_class_members`, `teacher_assignments`, `teacher_submissions`, `teacher_messages`, `parent_children`, `parent_messages` **đã bị xóa khỏi model code** (chưa commit) nhưng vẫn còn trong file `backend/data/mathmind.db`. Sơ đồ ERD chính thức nên bỏ các bảng này (hoặc đánh dấu “legacy”).

### 7.3. Class diagram (kiến trúc `ai_engine` + `math_constraints`)

```mermaid
classDiagram
    class Orchestrator {
        +pipeline
        +ai_mode
        +solve(question, mode, use_rag, user_confirmed_cloud, ...)
        +graph_info()
    }
    class Nodes {
        +prepare(state)
        +retrieve(state)
        +math_tools(state)
        +local_solve(state)
        +evaluate_local(state)
        +retry_local(state)
        +self_correct(state)
        +cloud_solve(state)
        +cloud_fallback(state)
        +verify(state)
        +format_response(state)
    }
    class AnswerEvaluator {
        +evaluate(question, answer, final_answer, verification, tool_result, ...)
        +evaluate_cloud(...)
    }
    class CloudFallback {
        +decide(settings, evaluation, user_confirmed, ...)
        +generate(question, ...)
        +provider_status()
    }
    class HardwareManager {
        +detect_hardware(force)
    }
    class ModelManager {
        +inventory()
        +start_server()
        +stop_server()
        +status(deep)
        +runtime_device_info()
    }
    class Retriever {
        +hybrid
        +bm25_enabled
        +reranker_enabled
        +retrieve(query, top_k)
        +_hybrid_candidates(...)
        +_maybe_rerank(...)
    }
    class BM25Index {
        +search(query, top_k)
    }
    class Reranker {
        +available(model_name, allow_download)
        +load(model_name, allow_download)
        +rerank(query, documents, ...)
    }
    class MathToolResult {
        +kind
        +answer
        +method
        +certain
    }
    class GeometrySolver {
        +solve(problem, max_steps, timeout_s)
    }
    class GeometryParser {
        +parse(problem, asy_code)
    }
    class GeometryVerifier {
        +verify(problem, solution, llm_answer, llm_final_answer)
    }
    class ConstraintPipeline {
        +evaluate_answer(question, answer, roots, solution, variable, budget)
        +is_pipeline_enabled()
    }
    class StepVerifier {
        +check_solution_steps(solution)
    }
    class SelfCorrection {
        +solve_with_self_correction(question, generate, attempts)
    }

    Orchestrator --> Nodes
    Nodes --> AnswerEvaluator
    Nodes --> CloudFallback
    Nodes --> MathToolResult
    Nodes --> GeometryParser
    Nodes --> GeometrySolver
    Nodes --> GeometryVerifier
    Nodes --> ConstraintPipeline
    Nodes --> SelfCorrection
    Retriever --> BM25Index
    Retriever --> Reranker
    ConstraintPipeline --> StepVerifier
    ModelManager --> HardwareManager
```

### 7.4. Sequence diagram (luồng giải toán V2 hiện tại)

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant FE as Solver.tsx
    participant API as FastAPI /api/math/solve hoặc stream
    participant ENG as engine.solve_math
    participant O as Orchestrator (LangGraph)
    participant R as Retriever (FAISS+BM25+RRF)
    participant T as math_tools
    participant G as Geometry Engine
    participant M as llama-server local
    participant E as AnswerEvaluator
    participant MC as math_constraints/verifier
    participant C as Cloud fallback

    U->>FE: Nhập đề / tải ảnh OCR
    FE->>API: POST /api/math/solve (hoặc /solve/stream)
    API->>ENG: solve_math(question, mode, ...)
    ENG->>ENG: _scope_block (guardrails/scope.py)
    alt Câu ngoài phạm vi toán
        ENG-->>FE: payload bị chặn (scope)
    else Trong phạm vi toán
        ENG->>ENG: _try_calculator_answer (tất định)
        ENG->>O: solve(question)
        O->>O: prepare
        O->>R: rag_retrieval (hybrid + rerank nếu bật)
        O->>T: math_tools (SymPy tất định)
        alt Bài hình học
            O->>G: parse + solve + verify
        end
        O->>M: local_solve (providers=["local"])
        M-->>O: lời giải thô
        O->>E: evaluate_local
        alt NEED_RETRY
            O->>O: self_correct (math_constraints self_correction)
            O->>E: evaluate_retry
        end
        alt NEED_CLOUD_FALLBACK và policy cho phép
            O->>C: decide + generate (cần user_confirmed_cloud)
        end
        O->>MC: verify (verifier + constraint_results)
        MC-->>O: verified/failed/unverified + constraint_results
        O->>O: format_response (kèm metadata V2)
        O-->>ENG: response
        ENG-->>API: SolveResponse
        API-->>FE: lời giải + solution steps + metadata
        FE->>FE: hiển thị StepList, StepTutor, ConclusionCard
    end
```

### 7.5. Sơ đồ mới cần vẽ thêm cho phần sửa đổi (gợi ý)

- **Activity diagram** cho `math_constraints/pipeline.py`: Pre-solve → CMP → Roots → Steps → Answer → Trig → kết luận PASS/FAIL/UNKNOWN.
- **Sequence** cho luồng quên mật khẩu: `ForgotPassword` → `POST /api/auth/forgot-password` → tạo token hash → (dev trả token) → `ResetPassword` → `POST /api/auth/reset-password` → đổi mật khẩu.
- **Component diagram** cập nhật: thêm `math_constraints`, `ai_engine/geometry`, `ai_engine/steps`, bỏ `teacher`/`parent`; ghi rõ `AdminClassManagement` đang gọi endpoint chưa có.

---

## 8. ẢNH GIAO DIỆN

### 8.1. Màn hình mới cần chụp

| STT | Màn hình | File | Route | Ghi chú |
|---|---|---|---|---|
| 1 | Quên mật khẩu | `frontend/src/pages/ForgotPassword.tsx` | `/forgot-password` | Form nhập email, hiển thị token ở môi trường dev |
| 2 | Đặt lại mật khẩu | `frontend/src/pages/ResetPassword.tsx` | `/reset-password` | Nhận `token` qua query, nhập mật khẩu mới |
| 3 | Đổi mật khẩu | `frontend/src/pages/ChangePassword.tsx` | `/change-password` | Cần đăng nhập |
| 4 | Quản trị — Tổng quan (cập nhật) | `frontend/src/pages/AdminDashboard.tsx` | `/admin` | Có link tới các trang con |
| 5 | Quản trị — Người dùng | `frontend/src/pages/AdminUserManagement.tsx` | `/admin/users` | Lọc `q`/`role`, khóa/mở, xóa user |
| 6 | Quản trị — Lớp học | `frontend/src/pages/AdminClassManagement.tsx` | `/admin/classes` | **Lưu ý:** gọi `/api/admin/classes` hiện không có backend; nên chụp sau khi khôi phục hoặc chụp trạng thái lỗi và ghi rõ |
| 7 | Quản trị — Cấu hình AI | `frontend/src/pages/AdminAIConfig.tsx` | `/admin/ai` | AI_MODE, cloud fallback, RAG, model start/stop |
| 8 | Quản trị — Giám sát | `frontend/src/pages/AdminMonitoring.tsx` | `/admin/monitoring` | CPU/RAM/đĩa, model runtime, số bản ghi DB |
| 9 | Giải toán (giao diện V2 mới) | `frontend/src/pages/Solver.tsx` | `/solve` | Bước giải, StepTutor, hình vẽ, cảnh báo ràng buộc |
| 10 | Đọc ảnh OCR (cập nhật) | `frontend/src/pages/VisionOCR.tsx` | `/vision` | Preview ảnh, sửa văn bản OCR trước khi giải |

### 8.2. Màn hình cũ không còn để chụp

- `Chat.tsx`, `TeacherDashboard.tsx`, `TeacherClassDetail.tsx`, `ParentDashboard.tsx`, `ParentChildReport.tsx` — đã bị xóa khỏi code, cần loại khỏi danh mục ảnh giao diện của hồ sơ cũ (hoặc ghi rõ “chức năng đã bỏ”).

---

## PHỤ LỤC: TÓM TẮT CẢNH BÁO TRUNG THỰC

1. Working tree đang có **nhiều thay đổi chưa commit**, trong đó có việc **xóa teacher/parent** và **thêm `math_constraints`**. Tài liệu `docs/MATHMIND_V2_UPGRADE_REPORT.md` và `docs/USE_CASE_CATALOG.md` không còn khớp với code hiện tại ở các mục teacher/admin classes/parent messages.
2. `frontend/src/pages/AdminClassManagement.tsx` và `AdminMonitoring.tsx` đang tham chiếu dữ liệu/endpoint không tồn tại (`/api/admin/classes`; `dbCounts.teacher_classes`, `dbCounts.teacher_assignments` trong khi `backend/app/api/monitoring.py:58-63` chỉ trả `users`, `chat_sessions`, `chat_messages`, `practice_attempts`).
3. `tests/test_security_regressions.py:109-117` đang fail vì test cũ kỳ vọng teacher/parent còn tồn tại.
4. Chạy `python -m pytest tests` trực tiếp bị lỗi thu thập 3 file do xung đột tên gói `scripts` với `.venv/Lib/site-packages/scripts`; khi nạp đúng thư mục `scripts/` của project thì thu được kết quả **1545 pass / 1 fail**.
5. Các số liệu benchmark trong mục 6.5 là đọc từ báo cáo lưu sẵn, không phải chạy lại trong lần lập tài liệu này.
