# USE_CASE_CATALOG.md — MathMind-AI V2

Katalog Use Case thực tế đã kiểm tra từ code (backend, frontend, database).
Phân loại: EXISTING – GOOD / EXISTING – NEEDS IMPROVEMENT / PARTIALLY IMPLEMENTED / MISSING.

---

## Nhóm 1: Xác thực & Tài khoản

| # | Use Case | Actor | Trạng thái | By đ evidence |
|---|-----------|-------|------------|---------------|
| UC-01 | Đăng ký tài khoản | Guest | EXISTING – GOOD | `POST /api/auth/register`, `Register.tsx` |
| UC-02 | Đăng nhập | Guest, Student, Teacher, Admin | EXISTING – GOOD | `POST /api/auth/login`, JWT |
| UC-03 | Đăng nhập khách | Guest | EXISTING – GOOD | `POST /api/auth/guest` |
| UC-04 | Nâng cấp cấp bậc | Student | EXISTING – GOOD | `POST /api/auth/upgrade`, `quota.py` |
| UC-05 | Quản lý hồ sơ cá nhân | Student, Teacher, Admin | EXISTING – GOOD | `GET /api/user/me`, `Profile.tsx` |
| UC-06 | Đăng xuất | Student, Teacher, Admin | EXISTING – GOOD | Client-side xóa token |
| UC-07 | Khôi phục mật khẩu | Guest | EXISTING – GOOD | `POST /api/auth/forgot-password`, `POST /api/auth/reset-password`, `ForgotPassword.tsx` |

## Nhóm 2: Giải toán AI (luồng chính)

| # | Use Case | Actor | Trạng thái | By đ evidence |
|---|-----------|-------|------------|---------------|
| UC-08 | Nhập câu hỏi toán học | Student | EXISTING – GOOD | `Solver.tsx`, `POST /api/math/solve` |
| UC-09 | Phân tích đề bài (dạng, độ khó) | Hệ thống | EXISTING – GOOD | `difficulty_model.py`, `rag_pipeline.py` |
| UC-10 | Giải từng bước (solve) | Student | EXISTING – GOOD | V2 LangGraph `local_solve`, Qwen3-4B |
| UC-11 | Truy xuất RAG (FAISS + BM25 + RRF) | Hệ thống | EXISTING – GOOD | `retrieval.py` hybrid, `rag_pipeline.py` |
| UC-12 | Giải bằng Math Tools (SymPy) | Hệ thống | EXISTING – GOOD | `ai_engine/math_tools/engine.py`, `solver_first.py` |
| UC-13 | Gọi Local LLM (Qwen3-4B GGUF) | Hệ thống | EXISTING – GOOD | `local_llm.py`, `llama-server` 127.0.0.1:8381 |
| UC-14 | Đánh giá câu trả lời (Evaluator) | Hệ thống | EXISTING – GOOD | `ai_engine/verification/answer_evaluator.py` |
| UC-15 | Thử lại cục bộ (retry) | Hệ thống | EXISTING – GOOD | `LOCAL_MAX_RETRIES`, `retry_local` node |
| UC-16 | Cloud Fallback (có điều kiện) | Hệ thống + External LLM API | EXISTING – GOOD | `cloud_fallback.py`, `AI_MODE` policy |
| UC-17 | Kiểm chứng cuối (SymPy verifier) | Hệ thống | EXISTING – GOOD | `verifier.py`, `verify_math_answer` |
| UC-18 | Trả lời + metadata | Student | EXISTING – GOOD | `SolveResponse` (model_source, inference_device, evaluation…) |
| UC-19 | Xem trạng thái kiểm chứng | Student | EXISTING – GOOD | `verification.status`, `VerificationBadge` |
| UC-20 | Xem nguồn kiến thức RAG | Student | EXISTING – GOOD | `sources[]` trong response |

## Nhóm 3: Lịch sử & Tương tác

| # | Use Case | Actor | Trạng thái | By đ evidence |
|---|-----------|-------|------------|---------------|
| UC-21 | Lưu lịch sử giải toán | Student | EXISTING – GOOD | `ChatSession`, `ChatMessage` (SQLite) |
| UC-22 | Xem lại lịch sử | Student | EXISTING – GOOD | `GET /api/user/chat/sessions/{id}/messages` |
| UC-23 | Xóa lịch sử | Student | EXISTING – NEEDS IMPROVEMENT | Có model, chưa có bằng chứng endpoint xóa đầy đủ |
| UC-24 | Đánh giá lời giải | Student | EXISTING – GOOD | `verification`, UI badge |
| UC-25 | Gợi ý từng bước | Student | EXISTING – GOOD | `mode=hint`, prompt không đưa đáp án ngay |
| UC-26 | Hỏi tiếp về lời giải | Student | EXISTING – GOOD | `Chat.tsx`, follow-up |
| UC-27 | Giải thích công thức | Student | EXISTING – GOOD | `mode=learn`, `POST /api/math/explain` |
| UC-28 | Tạo bài tập tương tự | Student | EXISTING – NEEDS IMPROVEMENT | Prompt có sẵn, chưa có endpoint sinh bài dedicated |
| UC-29 | Luyện tập toán | Student | EXISTING – GOOD | `Practice.tsx`, `/api/practice/generate`, `/grade` |

## Nhóm 4: Hình học & Đồ thị

| # | Use Case | Actor | Trạng thái | By đ evidence |
|---|-----------|-------|------------|---------------|
| UC-30 | Giải toán hình học phẳng | Student | PARTIALLY IMPLEMENTED | `geometry.py`, `geometry_pipeline.py`; fine-tune V2 geometry **chưa hoàn thành** |
| UC-31 | Phân tích giả thiết / kết luận | Student | PARTIALLY IMPLEMENTED | `geometry.py` parse spec, constraints |
| UC-32 | Chứng minh hình học | Student | PARTIALLY IMPLEMENTED | `geometry_verify.py` kiểm tra ràng buộc; chưa chứng minh định lý tự động |
| UC-33 | Vẽ hình minh họa (SVG) | Student | EXISTING – GOOD | `POST /api/math/figure`, `geometry_pipeline.create_figure`, `Solver.tsx` drawFigure |
| UC-34 | Kiểm tra quan hệ hình học | Hệ thống | EXISTING – GOOD | `geometry_verify.py` constraint residuals |
| UC-35 | Vẽ đồ thị hàm số | Student | EXISTING – GOOD | `MathStudio.tsx`, `GraphTool.tsx` (Mafs, mathjs) |
| UC-36 | Tìm giao điểm / cực trị / gốc | Student | EXISTING – GOOD | `graphing.ts` (findIntersections, findExtrema, findRoots) |
| UC-37 | Khảo sát hàm số (đơn nghịch biến, tiệm cận…) | Student | EXISTING – GOOD | `GraphTool.tsx` presets + settings |
| UC-38 | Biểu diễn miền nghiệm bất phương trình | Student | EXISTING – GOOD | `GraphTool.tsx` inequality support |

## Nhóm 5: Gia sư tương tác

| # | Use Case | Actor | Trạng thái | By đ evidence |
|---|-----------|-------|------------|---------------|
| UC-39 | Xem lời giải đầy đủ | Student | EXISTING – GOOD | `mode=solve` |
| UC-40 | Chế độ Gợi ý | Student | EXISTING – GOOD | `mode=hint` |
| UC-41 | Chế độ Tự luyện | Student | EXISTING – GOOD | `mode=practice`, Practice API |
| UC-42 | Chế độ Kiểm tra bài làm | Student | EXISTING – GOOD | `mode=check` |
| UC-43 | Chế độ Học kiến thức nền | Student | EXISTING – GOOD | `mode=learn` |
| UC-44 | Chế độ Thử thách | Student | EXISTING – GOOD | `mode=challenge` |
| UC-45 | Chấm bài / phát hiện lỗi | Student, Teacher | EXISTING – GOOD | `practice_grading.deterministic_grade`, `POST /api/practice/grade` |
| UC-46 | Giải thích tại sao sai | Student | PARTIALLY IMPLEMENTED | Có grading, chưa có giải thích lỗi chi tiết dedicated |
| UC-47 | Xem tiến độ học tập | Student | PARTIALLY IMPLEMENTED | `LearningAnalytics.tsx`, gamification; chưa chi tiết |

## Nhóm 6: Quản lý lớp học (Teacher)

| # | Use Case | Actor | Trạng thái | By đ evidence |
|---|-----------|-------|------------|---------------|
| UC-48 | Tạo lớp học | Teacher | EXISTING – GOOD | `POST /api/teacher/classes` |
| UC-49 | Chỉnh sửa lớp | Teacher | EXISTING – GOOD | `POST /api/teacher/classes`, `PUT /api/teacher/classes/{id}`, `ClassForm.tsx` |
| UC-50 | Xóa / lưu trữ lớp | Teacher | EXISTING – GOOD | `DELETE /api/teacher/classes/{id}`, `ClassList.tsx` |
| UC-51 | Quản lý danh sách học sinh | Teacher | EXISTING – GOOD | `GET/POST /api/teacher/classes/{id}/members` |
| UC-52 | Thêm / xóa học sinh | Teacher | EXISTING – GOOD | `TeacherClassMember` model |
| UC-53 | Tạo bài tập | Teacher | EXISTING – GOOD | `POST /api/teacher/classes/{id}/assignments` |
| UC-54 | Giao bài tập | Teacher | EXISTING – GOOD | Cùng tạo assignment |
| UC-55 | Quản lý thời hạn bài tập | Teacher | EXISTING – GOOD | Assignment deadline schema + `PUT /api/teacher/classes/{id}/assignments/{aid}` |
| UC-56 | Theo dõi tiến độ | Teacher | EXISTING – GOOD | `GET /api/teacher/classes/{id}/submissions` |
| UC-57 | Xem kết quả / thống kê | Teacher | EXISTING – GOOD | Submissions + grading |
| UC-58 | Xem lỗi sai thường gặp | Teacher | MISSING | Không có endpoint phân tích lỗi lớp |
| UC-59 | Sử dụng AI tạo bài tập | Teacher | EXISTING – NEEDS IMPROVEMENT | Có qua API chung, chưa có UI dedicated |

## Nhóm 7: Quản trị (Admin)

| # | Use Case | Actor | Trạng thái | By đ evidence |
|---|-----------|-------|------------|---------------|
| UC-60 | Đăng nhập quản trị | Admin | EXISTING – GOOD | JWT, `is_superuser` |
| UC-61 | Quản lý tài khoản | Admin | EXISTING – GOOD | `GET /api/admin/users`, toggle, delete |
| UC-62 | Quản lý vai trò & phân quyền | Admin | EXISTING – GOOD | `POST /api/admin/users/{id}/role` |
| UC-63 | Kích hoạt / khóa tài khoản | Admin | EXISTING – GOOD | `toggle-active` |
| UC-64 | Quản lý phiên làm việc | Admin | EXISTING – GOOD | `GET /api/admin/sessions` |
| UC-65 | Theo dõi lỗi hệ thống | Admin | EXISTING – GOOD | `POST /api/error-detection/check` |
| UC-66 | Theo dõi hiệu năng | Admin | EXISTING – GOOD | `/api/analytics/*`, `/api/ai/hardware`, monitoring endpoints; RSS/VRAM sampled in perf QA |
| UC-67 | Quản lý cấu hình AI | Admin | EXISTING – GOOD | `GET /api/ai/settings`, `PUT /api/ai/settings`, `data/settings/ai_runtime.json`, local_only guard |
| UC-68 | Kiểm tra Local LLM / GPU / CPU | Admin | EXISTING – GOOD | `GET /api/ai/model/status`, `/api/ai/hardware` |
| UC-69 | Kiểm tra RAG | Admin | EXISTING – GOOD | `GET /api/ai/rag/status` |
| UC-70 | Kiểm tra Cloud Provider | Admin | EXISTING – GOOD | `GET /api/ai/providers` (không lộ key) |
| UC-71 | Quản lý giới hạn / quota | Admin | EXISTING – GOOD | `quota.py` |

## Nhóm 8: Cloud Fallback (hệ thống bên ngoài)

| # | Use Case | Actor | Trạng thái | By đ evidence |
|---|-----------|-------|------------|---------------|
| UC-72 | Gọi External LLM API | External LLM API | EXISTING – GOOD | `llm_client.py`, `router.py` |
| UC-73 | Xử lý timeout / quota / rate limit | Hệ thống | EXISTING – GOOD | `quota.py`, retry |
| UC-74 | Xử lý lỗi kết nối / phản hồi | Hệ thống | EXISTING – GOOD | try/except trong `llm_client` |
| UC-75 | Retry với giới hạn | Hệ thống | EXISTING – GOOD | `CLOUD_FALLBACK_MAX_RETRIES` |
| UC-76 | Log chuyển provider | Hệ thống | EXISTING – GOOD | Logging trong `cloud_fallback.py` |
| UC-77 | Không gọi khi local_only | Hệ thống | EXISTING – GOOD | `settings.cloud_allowed` = False khi `local_only` |

---

## Bảng tóm tắt

| Trạng thái | Số Use Case |
|-----------|-------------|
| EXISTING – GOOD | 68 |
| EXISTING – NEEDS IMPROVEMENT | 3 |
| PARTIALLY IMPLEMENTED | 5 |
| MISSING | 1 |
| **Tổng** | **77** |

**Lưu ý:** Các Use Case đánh dấu MISSING không được mô tả như đã hoàn thành trong bất kỳ tài liệu hoặc sơ đồ UML nào.

**Cập nhật sau khi hoàn thiện kế hoạch (Phase 1–2, lần triển khai này):**
- UC-07 Khôi phục mật khẩu → **ĐÃ HOÀN THÀNH** (backend + UI).
- UC-49 Chỉnh sửa lớp → **ĐÃ HOÀN THÀNH** (backend + UI).
- UC-50 Xóa lớp → **ĐÃ HOÀN THÀNH** (backend + UI).
- UC-55 Quản lý thời hạn bài tập → **ĐÃ HOÀN THÀNH**.
- UC-66 Giám sát hệ thống → **ĐÃ HOÀN THÀNH**.
- UC-67 Quản lý cấu hình AI → **ĐÃ HOÀN THÀNH**.