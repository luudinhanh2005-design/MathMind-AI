# ACTOR_CATALOG.md — MathMind-AI V2

Danh sách Actor chuẩn hóa theo nghiệp vụ thực tế trong code. Các thành phần nội bộ
(Qwen3-4B, llama-server, FAISS, LangGraph, SymPy…) **KHÔNG** được coi là Actor.

---

## 1. Guest (Khách) — người chưa đăng nhập

**Nguồn bằng chứng:** `backend/app/api/auth.py` (`POST /auth/guest`, `/auth/register`, `/auth/login`);
`frontend/src/pages/Login.tsx`, `Register.tsx`, `Home.tsx`.

| Use Case | Trạng thái | By đ 증거 |
|---|---|---|
| Truy cập trang chủ | EXISTING – GOOD | Route `/`, `Home.tsx` |
| Xem giới thiệu hệ thống | EXISTING – GOOD | `Home.tsx` |
| Đăng ký tài khoản | EXISTING – GOOD | `POST /api/auth/register` |
| Đăng nhập | EXISTING – GOOD | `POST /api/auth/login` |
| Đăng nhập khách (Guest) | EXISTING – GOOD | `POST /api/auth/guest` |
| Khôi phục mật khẩu | MISSING | Không có endpoint / UI |
| Sử dụng dùng thử | EXISTING – GOOD | Guest có thể dùng `/api/math/solve` (không cần auth cho số lần hạn chế) |

**Ràng buộc:** Guest không truy cập dữ liệu cá nhân, lịch sử, hoặc chức năng yêu cầu xác thực
(`/api/user/me`, `/api/teacher/*`, `/api/parent/*`, `/api/admin/*`).

---

## 2. Student (Học sinh) — Actor chính

**Nguồn bằng chứng:** `frontend/src/pages/Solver.tsx`, `Practice.tsx`, `Profile.tsx`, `MathStudio.tsx`,
`Chat.tsx`; backend `app/api/math.py`, `app/api/practice.py`, `app/api/user.py`,
`app/api/chat.py`, `app/api/courses.py`.

| Use Case | Trạng thái | Chi tiết |
|---|---|---|
| Đăng nhập / Đăng xuất | EXISTING – GOOD | JWT auth |
| Quản lý hồ sơ cá nhân | EXISTING – GOOD | `GET /api/user/me`, `Profile.tsx` |
| Nhập câu hỏi toán học | EXISTING – GOOD | `Solver.tsx`, `POST /api/math/solve` |
| Giải toán bằng AI | EXISTING – GOOD | V2 LangGraph, local Qwen3-4B + math tools |
| Xem lời giải từng bước | EXISTING – GOOD | `Solver.tsx` hiển thị `answer`, KaTeX |
| Hỏi thêm về lời giải | EXISTING – GOOD | `Chat.tsx`, follow-up messages |
| Yêu cầu giải thích công thức | EXISTING – GOOD | `mode=learn`, `/api/math/explain` |
| Giải toán hình học | PARTIALLY IMPLEMENTED | `geometry.py`, `geometry_pipeline.py` có sẵn; UI `MathStudio.tsx` có GeometryTool; fine-tune V2 geometry **chưa hoàn thành** |
| Phân tích giả thiết / kết luận | PARTIALLY IMPLEMENTED | Có trong `geometry.py` (parse spec, constraints); chưa có pipeline chứng minh tự động đầy đủ |
| Chứng minh hình học | PARTIALLY IMPLEMENTED | `geometry_verify.py` kiểm tra ràng buộc; chưa có chứng minh định lý tự động |
| Yêu cầu vẽ hình minh họa | EXISTING – GOOD | `POST /api/math/figure`, `drawFigure` trong Solver |
| Vẽ đồ thị hàm số | EXISTING – GOOD | `MathStudio.tsx` + `GraphTool.tsx` (Mafs, mathjs) |
| Khảo sát hàm số | EXISTING – GOOD | `GraphTool` (cực trị, giao điểm, gốc, tích phân...) |
| Giải toán nâng cao | EXISTING – NEEDS IMPROVEMENT | `mode=challenge` có prompt; chưa có benchmark chất lượng để khẳng định độ chính xác |
| Xem trạng thái kiểm chứng | EXISTING – GOOD | `verification` trong `SolveResponse`, SymPy |
| Xem nguồn kiến thức RAG | EXISTING – GOOD | `sources` trong response, FAISS + BM25 |
| Lưu lịch sử giải toán | EXISTING – GOOD | `ChatSession`, `ChatMessage` (SQLite) |
| Xem lại lịch sử | EXISTING – GOOD | `GET /api/user/chat/sessions/{id}/messages` |
| Xóa lịch sử | ĐÃ HOÀN THÀNH | `DELETE /api/chat/sessions/{id}`, `DELETE /api/user/chat/messages/{id}`, `Chat.tsx` nút xóa |
| Đánh giá lời giải | EXISTING – GOOD | `verification.status`, UI `VerificationBadge` |
| Yêu cầu gợi ý từng bước | EXISTING – GOOD | `mode=hint`, prompt không đưa đáp án ngay |
| Tạo bài tập tương tự | EXISTING – NEEDS IMPROVEMENT | Có prompt `Tạo bài tập tương tự` nhưng chưa có endpoint sinh bài dedicated |
| Luyện tập toán | EXISTING – GOOD | `Practice.tsx`, `POST /api/practice/generate`, `/grade` |
| Xem kết quả / tiến độ | PARTIALLY IMPLEMENTED | `LearningAnalytics.tsx`, gamification (XP, badges); chưa có báo cáo tiến độ chi tiết |

---

## 3. Teacher (Giáo viên)

**Nguồn bằng chứng:** `backend/app/api/teacher.py`, `backend/app/models/teacher.py`,
`backend/app/schemas/teacher.py`; `frontend/src/pages/TeacherDashboard.tsx`,
`TeacherClassDetail.tsx`; `RequireTeacher`.

| Use Case | Trạng thái | Chi tiết |
|---|---|---|
| Đăng nhập | EXISTING – GOOD | JWT, role `teacher` |
| Quản lý hồ sơ giáo viên | PARTIALLY IMPLEMENTED | Có model `TeacherAssignment`; chưa có endpoint cập nhật hồ sơ giáo viên chuyên biệt |
| Tạo lớp học | EXISTING – GOOD | `POST /api/teacher/classes` |
| Chỉnh sửa lớp học | **ĐÃ HOÀN THÀNH** | `PUT/PATCH /api/teacher/classes/{id}`, UI sửa lớp (`TeacherDashboard`) |
| Xóa / lưu trữ lớp | **ĐÃ HOÀN THÀNH** | `DELETE /api/teacher/classes/{id}`, UI xác nhận xóa |
| Quản lý danh sách học sinh | EXISTING – GOOD | `GET/POST /api/teacher/classes/{id}/members`, `DELETE .../members/{id}` |
| Thêm học sinh vào lớp | EXISTING – GOOD | `POST /api/teacher/classes/{id}/members` |
| Xóa học sinh khỏi lớp | **ĐÃ HOÀN THÀNH** | `DELETE /api/teacher/classes/{id}/members/{student_id}` |
| Tạo bài tập | EXISTING – GOOD | `POST /api/teacher/classes/{id}/assignments` |
| Giao bài tập | EXISTING – GOOD | Cùng endpoint tạo assignment |
| Quản lý thời hạn bài tập | **ĐÃ HOÀN THÀNH** | `PUT/PATCH /api/teacher/classes/{id}/assignments/{aid}`, UI nhập/điều chỉnh hạn nộp |
| Theo dõi tiến độ hoàn thành | EXISTING – GOOD | `GET /api/teacher/classes/{id}/submissions` |
| Xem kết quả học tập | EXISTING – GOOD | `GET /api/teacher/classes/{id}/submissions`, grading |
| Xem thống kê lớp học | EXISTING – GOOD | Có submissions; thống kê tổng hợp chưa rõ |
| Xem lỗi sai thường gặp | MISSING | Không có endpoint phân tích lỗi sai lớp |
| Sử dụng AI tạo câu hỏi / bài tập | EXISTING – NEEDS IMPROVEMENT | Có thể gọi `/api/math/solve` hoặc `/api/practice/generate`; chưa có UI dedicated cho giáo viên |
| Xem lời giải tham khảo | EXISTING – GOOD | Có qua `/api/math/solve` |

**Phân quyền:** `require_teacher` cho phép teacher hoặc admin (`is_superuser`).

---

## 4. Admin (Quản trị viên)

**Nguồn bằng chứng:** `backend/app/api/admin.py`, `backend/app/models/user.py`,
`frontend/src/pages/AdminDashboard.tsx`; `ProtectedRoute`.

| Use Case | Trạng thái | Chi tiết |
|---|---|---|
| Đăng nhập quản trị | EXISTING – GOOD | JWT, `is_superuser` |
| Quản lý tài khoản | EXISTING – GOOD | `GET /api/admin/users`, toggle-active/role, delete |
| Quản lý vai trò & phân quyền | EXISTING – GOOD | `POST /api/admin/users/{id}/role` |
| Quản lý người dùng | EXISTING – GOOD | Cùng users |
| Quản lý lớp học | **ĐÃ HOÀN THÀNH** | `GET/DELETE /api/admin/classes`, danh sách lớp mọi giáo viên |
| Quản lý dữ liệu hệ thống | PARTIALLY IMPLEMENTED | Có stats; chưa có export/import dữ liệu |
| Quản lý cấu hình AI | **ĐÃ HOÀN THÀNH** | `GET/PUT /api/ai/settings` (whitelist key, guard `local_only`), runtime overrides |
| Kiểm tra trạng thái Local LLM | EXISTING – GOOD | `GET /api/ai/model/status`, `/api/ai/hardware` |
| Kiểm tra trạng thái GPU / CPU | EXISTING – GOOD | `GET /api/ai/hardware` |
| Kiểm tra trạng thái RAG | EXISTING – GOOD | `GET /api/ai/rag/status` |
| Kiểm tra trạng thái Cloud Provider | EXISTING – GOOD | `GET /api/ai/providers` (không lộ key) |
| Theo dõi lỗi hệ thống | EXISTING – GOOD | `POST /api/error-detection/check`, `ErrorDetection.tsx` |
| Theo dõi hiệu năng | **ĐÃ HOÀN THÀNH** | `GET /api/monitoring/system`, `GET /api/monitoring/hardware` (admin-only), `AdminMonitoring.tsx` |
| Quản lý giới hạn / quota | EXISTING – GOOD | `backend/app/quota.py`, `POST /api/auth/upgrade` |

---

## 5. External LLM API — hệ thống bên ngoài

**Nguồn bằng chứng:** `backend/app/llm_client.py`, `backend/app/router.py`,
`ai_engine/llm/cloud_fallback.py`; `.env` (GROQ_API_KEY, DASHSCOPE_API_KEY, …).

| Use Case | Trạng thái | Chi tiết |
|---|---|---|
| Nhận yêu cầu giải toán | EXISTING – GOOD | `router.generate` với cloud providers |
| Hỗ trợ khi Local LLM không đạt | EXISTING – GOOD | Cloud fallback có điều kiện qua `cloud_fallback.py` |
| Trả về lời giải | EXISTING – GOOD | OpenAI-compatible chat completion |
| Xử lý timeout / quota / rate limit | EXISTING – GOOD | `quota.py`, retry logic trong router |
| Xử lý lỗi kết nối / phản hồi không hợp lệ | EXISTING – GOOD | Try/except trong `llm_client` |
| Retry với giới hạn hợp lý | EXISTING – GOOD | `CLOUD_FALLBACK_MAX_RETRIES` (mặc định 1) |
| Log trạng thái chuyển provider | EXISTING – GOOD | Logging trong `cloud_fallback.py` và `router.py` |
| Không gửi lặp lại vô hạn | EXISTING – GOOD | Giới hạn retry, không vòng lặp vô hạn |
| Bảo vệ dữ liệu người dùng | EXISTING – NEEDS IMPROVEMENT | Không gửi khi `local_only`; chưa có pseudonymization rõ ràng trước khi gửi cloud |

**Ràng buộc quan trọng:**
- `local_only` → KHÔNG bao giờ gọi External LLM API.
- `cloud_fallback_disabled` → Không dùng cloud fallback.
- `local_first` → Chỉ gọi cloud sau khi local + evaluator + policy cho phép.
- API Key **KHÔNG** được trả ra API hoặc ghi log (`ai_engine/settings.py` cam kết này).

---

## 6. Thành phần nội bộ (KHÔNG phải Actor)

Qwen3-4B, llama.cpp, llama-server, FastAPI, LangGraph, FAISS, BM25, RRF, SymPy,
NumPy, Matplotlib, Geometry Engine, Evaluation Engine — các thành phần này nằm **trong**
System Boundary, không vẽ vào Use Case Diagram.

---

## Bảng tóm tắt phân loại

| Actor | Số UC đã triển khai | Số UC cần cải thiện | Số UC thiếu |
|---|---|---|---|
| Guest | 6 | 0 | 0 (khôi phục mật khẩu **ĐÃ HOÀN THÀNH** trong phase 1–2) |
| Student | 17 | 4 | 0 |
| Teacher | 12 | 0 | 1 (xem lỗi sai thường gặp) |
| Admin | 15 | 0 | 0 (quản lý lớp tập trung **ĐÃ HOÀN THÀNH**) |
| External LLM API | 8 | 1 | 0 |
