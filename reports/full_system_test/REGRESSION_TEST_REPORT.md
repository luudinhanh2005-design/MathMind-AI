# REGRESSION TEST REPORT — MathMind-AI V2

> Thời điểm: 2026-12-03

## 1. Các regression tests đã thêm / sửa

| File | Nội dung | Kết quả |
|---|---|---|
| `tests/test_analytics_api.py` | `/api/analytics/topics|timeline` không còn 500 | **PASS** |
| `tests/test_security_regressions.py` | Self-registration admin → 400; deactivated token → 401 | **PASS** |
| `tests/test_math_tools_regression.py` | `C()`/`A()` case-insensitive; UCLN unaccented | **PASS** (3 tests) |
| `tests/test_rag_context_budget.py` | Context trim không vượt budget | **PASS** (2 tests) |
| `frontend/src/lib/solverSession.test.ts` | Lưu/khôi phục phiên AI Tutor; bỏ placeholder rỗng, blob preview; giới hạn 60 tin; khóa ổn định theo JWT `sub`; giữ `scopeIntent` | **PASS** (12 tests) |
| `frontend/src/lib/ocrError.test.ts` | Không lộ lỗi kỹ thuật OCR; thông báo ảnh quá lớn/sai định dạng | **PASS** (4 tests) |
| `tests/test_v2_scope_guard.py` | Scope guard: 16 câu toán, 11 câu ngoài toán, 8 câu thiếu đề; bug "Kiểm tra lời giải của tôi" không tự bịa đề; payload UI-safe | **PASS** (39 tests) |
| `tests/test_v2_scope_api.py` | Engine chặn câu ngoài toán **trước** pipeline/slot/LLM; stream không có stage `generate`; payload khớp `SolveResponse`; HTTP `/api/math/solve` trả `scope`; `enforce_scope=False` cho benchmark nội bộ | **PASS** (7 tests) |
| `tests/test_v2_solution_steps.py` | Builder bước: mẫu đại số/số học/giải tích/hình học/xác suất/số học cao cấp/đồ thị; không nhận dạng → `None`, không bịa số | **PASS** (24 tests) |
| `tests/test_v2_solution_steps_groups.py` | Tích hợp 8 nhóm benchmark qua builder: mẫu mỗi nhóm đúng + toàn bộ câu benchmark không crash | **PASS** (13 tests) |

## 2. Kết quả tổng

- Backend suite đầy đủ: **380/380 PASS** (exit 0; +46 test scope guard + 37 test step builder so với baseline).
- Frontend Vitest: **56/56 PASS** (8 files, gồm 16 regression test AI Tutor); `npm run build` exit 0.
- Scope guard trên **500/500** câu benchmark toán: cho qua 100%, không chặn nhầm.
- Scope guard trên bộ regression: chặn **11/11** câu ngoài toán, hỏi lại **8/8** câu thiếu đề.
- Không có lời gọi local LLM/cloud nào cho câu bị chặn (kiểm chứng bằng mock pipeline).
- Các regression trên đều PASS → các bug thật đã sửa không tái phát trong suite.

## 3. Kết luận

- Regression coverage cho mọi bug thật đã sửa trong đợt QA này.
