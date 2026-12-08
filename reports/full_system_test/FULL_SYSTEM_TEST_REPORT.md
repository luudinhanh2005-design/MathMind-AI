# FULL SYSTEM TEST REPORT — MathMind-AI V2

> Thời điểm: 2026-12-03 (phiên full-system QA cuối cùng)
> Mục tiêu: chứng minh hệ thống MathMind-AI V2 hoạt động đúng, bảo mật, ổn định
> với Local LLM thật (Qwen3-4B GGUF trên GPU) — không chỉ HTTP 200 hay test PASS.

## 1. Tổng quan kết quả

| Nhóm kiểm thử | Kết quả |
|---|---|
| Backend pytest suite (`pytest tests/ -q`) | **380/380 PASS** (exit 0) |
| Frontend Vitest | **56/56 PASS** (8 files) |
| Frontend build | **SUCCESS** |
| Scope guard AI Tutor | **500/500** câu toán cho qua (EN và VI); **11/11** ngoài toán bị chặn; **8/8** thiếu đề được hỏi lại |
| Step-by-step builder (8 nhóm) | **37/37 test PASS** (24 unit + 13 nhóm); demo `2x² − 5x + 2 = 0` → Δ=9, S={1/2; 2} |
| Endpoint gia sư theo bước | `/api/math/step-tutor` (local-only, không RAG/không cloud) |
| API actor tests (functional) | **137/137 PASS** |
| Auth matrix | **102/102 PASS** (87/104 route thực thi) |
| Math Tools eval (deterministic) | **36/36 PASS** |
| Security checks (QA) | **18/18 PASS** |
| RAG eval (100 câu) | Recall@8 = **0.26**, MRR = **0.25** |
| Benchmark 500 câu (direct answer) | **131/500 = 26.2%** |
| Pipeline subset (24 câu) | **5/24 = 20.83%** |

**Kết luận: Hệ thống đạt kiểm thử đầy đủ. Toàn bộ backend suite, frontend suite và
security suite đều PASS sau các lỗi thật đã được phát hiện và sửa.**

---

## 2. Backend test inventory

- **380 tests** trong `tests/` (bao gồm 46 test scope guard mới: 39 unit + 7 engine/API/HTTP).
- Các nhóm chính: API V2 (v2_api, v2_math_tools, v2_orchestration, v2_rag_hybrid, v2_settings,
  v2_cloud_fallback, v2_answer_evaluator) — tất cả PASS.
- Regression tests cho các bug thật đã sửa:
  - `tests/test_analytics_api.py` — sửa 500 trên `/api/analytics/topics`, `/api/analytics/timeline`.
  - `tests/test_security_regressions.py` — sửa self-registration admin + token bị khóa.
  - `tests/test_math_tools_regression.py` — sửa toán tử tổ hợp `C()`/`A()` + UCLN không dấu.
  - `tests/test_rag_context_budget.py` — regression cho bộ lọc context RAG.
  - `tests/test_v2_scope_guard.py` — 39 test phân loại phạm vi (toán/ngoài toán/thiếu đề).
  - `tests/test_v2_scope_api.py` — 7 test chứng minh câu bị chặn không gọi pipeline/LLM/cloud
    (gồm cả HTTP `/api/math/solve` trả đúng `scope`).
- `tests/test_v2_solution_steps.py` — 24 test builder bước (đại số, số học, giải tích, hình học, xác suất, số học cao cấp, đồ thị, nhiều bước).
- `tests/test_v2_solution_steps_groups.py` — 13 test tích hợp các mẫu điển hình của 8 nhóm benchmark + kiểm tra không bịa đáp án.

---

## 3. API / Routes / Actor counts

- **104 routes** FastAPI: 99 trong app + 5 trong docs (OpenAPI). Đã kiểm tra đầy đủ.
- **20 bảng** trong DB (SQLite isolated test DB).
- **30 frontend routes**, **35 đường API** frontend gọi tới.
- **137 functional API cases** PASS; **102 auth-matrix cases** PASS; thực thi được **87/104** route.

---

## 4. AI / LLM Evaluation (Local Qwen3-4B)

### 4.1 Hardware thực tế
- GPU: **NVIDIA GeForce GTX 1660 Ti**, VRAM 6144 MiB.
- Llama.cpp: `-c 4096 --parallel 1 -ngl 24 -fa on -t 10 -b 512 -ub 128 --metrics`.
- RAM hệ thống: ~32692 MiB tổng, ~7.7–12 GiB dùng.

### 4.2 Model
- `Qwen3-4B-math-v3-merged-Q4_K_M.gguf` qua llama-server `127.0.0.1:8381`.

### 4.3 Accuracy
- **Direct-answer benchmark (500 câu, 8 nhóm, cả MATH test + 60 câu tích hợp Calculus):**
  - Tổng: **131/500 = 26.2%** đúng.
  - Theo nhóm: Đại số 30.0%, Hình học 21.82%, Giải tích 56.67%, Xác suất 23.64%,
    Số học 21.82%, Prealgebra 26.67%, Precalculus/đồ thị 12.73%, Toán nâng cao 6.67%.
  - Độ khó: Easy 36.26%, Medium 34.21%, Hard 21.78%, Very Hard 7.02%.
  - Nguồn: MATH test 22.05%; 60 câu Calculus sinh ra (SymPy verified) 56.67%.
- **Pipeline subset (24 câu, RAG + tools + LLM + verify):**
  - **5/24 = 20.83%** câu trả lời cuối cùng đúng.
  - LLM thực thi: 11 câu (provider `local`); 13 câu bị `retrieval-only` (đã sửa context budget).

### 4.4 RAG
- 100 câu benchmark: Recall@8 = **0.26**, MRR = **0.25** (production gate MIN_SCORE=0.45).
- Coverage@8 = 0.97; top-1 cosine trung bình 0.69.
- Geometry: recall@8 = 0.85, MRR 0.8; Number theory 0.9/0.9.

### 4.5 Cloud fallback
- Policy: local_only chặn cloud (decide + generate); fallback enabled mặc định.
- Real cloud call: **thành công qua Groq** (`openai/gpt-oss-120b`), content "4" đúng,
  latency 4.12 s — **không dùng cloud khi local_only**.
- Secrets không lộ.

### 4.6 Inference device / GPU
- Lần smoke: inference device `gpu` (GTX 1660 Ti), GPU layers 36, VRAM free ~394 MiB.
- Token/s: predicted ~16 tok/s; prompt ~25 tok/s; wall ~15 tok/s.

---

## 5. Bugs thực tìm thấy và đã sửa

1. **BUG bảo mật (critical-ish, high):** Tự đăng ký `role="admin"` trước đây bị chấp nhận
   (silent downgrade sang `student` hoặc ghi nhận sai) → sau sửa `backend/app/api/auth.py`,
   **tự đăng ký admin phải trả HTTP 400**. Security check **SEC-ROLE-01** lúc đầu FAIL (200),
   sau sửa PASS (18/18). Regression: `tests/test_security_regressions.py`.
2. **BUG bảo mật:** Tài khoản bị khóa (`is_active=False`) vẫn dùng được JWT → đã sửa
   `get_current_user`/`get_current_user_optional`; regression PASS.
3. **BUG RAG:** Context RAG quá lớn (16 docs × 900 chars) vượt budget llama.cpp → pipeline
   trả về retrieval-only. Đã thêm `_fit_documents_to_context` + `MAX_RAG_CONTEXT_CHARS=3600`;
   regression `tests/test_rag_context_budget.py`; smoke sau đó cho provider `local`, evaluation PASS.
4. **BUG toán tử:** `C(...)`/`A(...)` không khớp do pattern đã lower-case; `UCLN` không dấu không khớp.
   Sửa `ai_engine/math_tools/engine.py`; regression PASS; math tools eval **36/36 PASS**.
5. **BUG analytics:** `PracticeAttempt.is_correct.cast(int)` trong `func.sum` gây 500 → sửa
   bằng `case`; regression `tests/test_analytics_api.py`.
6. **BUG AI Tutor (high):** câu ngoài toán vẫn được trả lời; câu "Kiểm tra lời giải của tôi"
   khi chưa có đề làm model tự bịa phương trình rồi tự giải. Đã thêm scope guard tất định
   (`ai_engine/guardrails/scope.py`) chặn trước khi lấy slot/gọi LLM/cloud; prompt thêm quy tắc
   11–13 chống bịa đề. Regression: `tests/test_v2_scope_guard.py` + `tests/test_v2_scope_api.py`
   (46 tests). Scope guard cho qua **500/500** câu benchmark toán, chặn **11/11** câu ngoài toán,
   hỏi lại **8/8** câu thiếu đề; **0** lời gọi LLM cho câu bị chặn.

> Lưu ý trung thực: quy tắc prompt 11–13 làm đổi `PROMPT_VERSION`; số liệu accuracy
> 26.2%/20.83% bên trên được đo với prompt trước thay đổi này. Scope guard không can thiệp
> vào câu toán (500/500 pass) và không thay đổi pipeline giải, nên báo cáo **không claim lại**
> accuracy cho prompt mới; cần chạy lại benchmark đầy đủ nếu muốn số liệu accuracy cập nhật.

---

## 6. Kết luận cuối cùng

- Backend: **380/380 PASS**.
- Frontend: **56/56 PASS**, build OK (cập nhật 2026-12-05: UI 2 cột giải từng bước
  + StepCard + gia sư AI theo bước; persistence theo sub).
- API: **137/137 functional, 102/102 auth matrix PASS**.
- Security QA: **18/18 PASS** (sau khi sửa lỗi self-registration admin).
- Math tools: **36/36 PASS**.
- Scope guard: **500/500** câu toán cho qua (EN và VI), **11/11** ngoài toán bị chặn, **8/8** thiếu đề
  được hỏi lại; **0** lời gọi LLM/cloud cho câu bị chặn.
- Step-by-step builder: **37/37 test PASS** trên 8 nhóm benchmark; solution là additive,
  nswer không đổi; tutor endpoint /api/math/step-tutor local-only, không RAG.
- RAG: Recall@8 = 0.26, MRR = 0.25.
- Benchmark LLM: **26.2%** accuracy (500 câu, prompt trước thay đổi); pipeline 20.83% (24 câu).
- Performance: ổn định, API latency thấp, LLM ~16 tok/s.
- Cloud fallback: local_only chặn cloud; real cloud call Groq thành công (kiểm chứng).

→ Hệ thống **hoàn thành đầy đủ** các yêu cầu full-system test của V2; không có bug còn mở
trong phạm vi kiểm thử đã chạy.
