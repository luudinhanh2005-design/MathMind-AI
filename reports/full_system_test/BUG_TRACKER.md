# BUG TRACKER — MathMind-AI V2 (Full-System QA)

> Thời điểm: 2026-12-03

## 1. Đã sửa (bug thật)

| ID | Mô tả | Severity | Trạng thái |
|---|---|---|---|
| BUG-01 | RAG context 16 docs × 900 chars vượt budget llama.cpp → pipeline trả retrieval-only, final_answer rỗng | high | **FIXED** (`_fit_documents_to_context`, `MAX_RAG_CONTEXT_CHARS=3600`; regression `test_rag_context_budget.py`) |
| BUG-02 | `solve_combinatorics` không khớp `C(...)`/`A(...)` do lower-case mismatch | high | **FIXED** (`ai_engine/math_tools/engine.py`; regression `test_math_tools_regression.py`) |
| BUG-03 | `solve_number_theory` không nhận dạng `UCLN` có dấu | medium | **FIXED** |
| BUG-04 | Tự đăng ký `role="admin"` bị chấp nhận / silent downgrade → không từ chối | high | **FIXED** (`backend/app/api/auth.py` → HTTP 400); regression `test_security_regressions.py`; security check SEC-ROLE-01 PASS |
| BUG-05 | Tài khoản `is_active=False` vẫn dùng JWT được | high | **FIXED**; regression PASS |
| BUG-06 | Analytics `/api/analytics/topics|timeline` 500 do `func.sum(cast(int))` | high | **FIXED**; regression `test_analytics_api.py` PASS |
| BUG-12 | AI Tutor mất toàn bộ kết quả giải khi chuyển sang chức năng khác (state chỉ nằm trong component) | medium | **FIXED** (`frontend/src/lib/solverSession.ts`, `Solver.tsx` lưu/khôi phục localStorage theo username trong JWT; regression `solverSession.test.ts` 11 tests) |
| BUG-13 | Lỗi OCR kỹ thuật thô ("Cannot read clipboard…") và dòng footer thừa | low | **FIXED** (`frontend/src/lib/ocrError.ts` + footer chỉ còn "AI có thể mắc lỗi…"; regression `ocrError.test.ts` 4 tests) |
| BUG-14 | AI Tutor trả lời cả câu ngoài toán; câu "Kiểm tra lời giải của tôi" (chưa có đề) làm model tự bịa phương trình rồi tự giải | high | **FIXED** (`ai_engine/guardrails/scope.py` + hook trong `backend/app/core/engine.py`; câu ngoài toán/thiếu đề bị chặn trước khi gọi LLM/cloud; regression `test_v2_scope_guard.py` + `test_v2_scope_api.py`, 46 tests) |
| BUG-15 | Guard tiếng Việt false-block 32/500 câu `problem_vi` (needs_clarification) và 5/500 (non_math) — ví dụ bài câu chuyện số, cấp số cộng, chứa từ đời thường ("quốc gia", "trượt patin") | high | **FIXED** (`ai_engine/guardrails/scope.py`: thêm số bằng chữ Việt, từ toán ngữ đặc thù ("ƯCLN", "cấp số cộng", "tổ hợp", "định lý Pythagoras"...), cấu trúc "gấp k lần", "quay x độ", "hướng bắc/nam"; kiểm tra **500/500** cả `problem` (EN) và `problem_vi` (VI), chặn **11/11** ngoài toán, hỏi lại **8/8** thiếu đề) |

## 2. Đang mở / residual (đã đánh giá, chưa sửa vì ngoài phạm vi hoặc cần quyết định)

| ID | Mô tả | Mức độ | Ghi chú |
|---|---|---|---|
| BUG-07 | Teacher `send_message` không verify student thuộc lớp | medium | Authorization gap; đã ghi trong security residual |
| BUG-08 | Admin có thể tự demote superuser (self-lockout) | medium | API cho phép; đã ghi trong security residual |
| BUG-09 | SQLite `PRAGMA foreign_keys=0` | low/medium | Integrity risk |
| BUG-10 | Public unauth cost routes (`/api/math/solve` …) | medium | Abuse risk; đã ghi trong security residual |
| BUG-11 | Retrieval Recall@8 = 0.26 (thấp) cho nhiều nhóm toán | medium | Quality, không phải crash; cần cải thiện retrieval |

## 3. Không phải bug (đã hiểu rõ, không sửa)

- `RETRIEVAL_ONLY=fallback` (env) có thể khiến pipeline retrieval-only — được thiết kế
  (fallback), nhưng với `AI_MODE=local_only` pipeline không được escalate.

## 4. Kết luận

- 10 bug thật đã sửa và có regression tests.
- 5 vấn đề mở được đánh giá, cần xử lý trong phiên sau nếu muốn đóng đợt QA.
- Cập nhật 2026-12-05: thêm BUG-12/BUG-13/BUG-14/BUG-15 (AI Tutor + guard tiếng Việt) — backend **380/380 PASS** (+37 test builder bước), Vitest **56/56 PASS**, build SUCCESS. Scope guard cho qua **500/500** câu benchmark toán (EN và VI), chặn **11/11** câu ngoài toán và hỏi lại **8/8** câu thiếu đề trong bộ regression.

## 5. Reference

- Regression files: `tests/test_analytics_api.py`, `tests/test_security_regressions.py`,
  `tests/test_math_tools_regression.py`, `tests/test_rag_context_budget.py`,
  `tests/test_v2_scope_guard.py`, `tests/test_v2_scope_api.py`,
  `frontend/src/lib/solverSession.test.ts`, `frontend/src/lib/ocrError.test.ts`.
- Security results: `reports/full_system_test/data/security_results.json` (18/18 PASS).
