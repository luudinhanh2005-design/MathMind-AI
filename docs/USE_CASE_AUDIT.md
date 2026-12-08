# USE_CASE_AUDIT.md — MathMind-AI V2

Kết quả audit Use Case từ mã nguồn thực tế (không dựa vào tài liệu kế hoạch).
Mỗi chức năng được phân loại một trong 4 trạng thái:

- **EXISTING – GOOD:** Đã có và hoạt động tốt.
- **EXISTING – NEEDS IMPROVEMENT:** Đã có nhưng cần nâng cấp.
- **PARTIALLY IMPLEMENTED:** Triển khai một phần, cần hoàn thiện.
- **MISSING:** Chưa có, cần xây dựng mới nếu thuộc phạm vi.

---

## 1. Actor đã tồn tại

| Actor | Trạng thái trong code | Ghi chú |
|-------|----------------------|---------|
| Guest | Đã triển khai | `/auth/guest`, `/auth/register`, `/auth/login` |
| Student | Đã triển khai | Solver, Practice, Profile, Chat, MathStudio |
| Teacher | Đã triển khai (cơ bản) | `teacher.py`: lớp, thành viên, bài tập, nộp bài, nhắn tin |
| Admin | Đã triển khai | `admin.py`: users, roles, sessions, stats |
| External LLM API | Đã triển khai | `llm_client.py`, `router.py`, `cloud_fallback.py` |

Không có Actor thừa. Thành phần nội bộ (Qwen3-4B, FAISS, SymPy, LangGraph…) không được đưa vào UML làm Actor.

---

## 2. Use Case có giao diện nhưng chưa có backend

| Use Case | Giao diện | Backend | Xử lý |
|-----------|-----------|---------|-------|
| Khôi phục mật khẩu | Có (`Login.tsx` có thể có nút) | **ĐÃ HOÀN THÀNH** (Phase 1) | `POST /api/auth/forgot-password`, `/api/auth/reset-password`, `/api/auth/change-password` |
| Chỉnh sửa lớp học | Có thể có UI | **ĐÃ HOÀN THÀNH** (Phase 1) | `PUT/PATCH /api/teacher/classes/{id}` |
| Xóa / lưu trữ lớp | Có thể có UI | **ĐÃ HOÀN THÀNH** (Phase 1) | `DELETE /api/teacher/classes/{id}` |
| Xem lỗi sai thường gặp (lớp) | Chưa rõ UI | **Chưa có endpoint** | Đánh dấu MISSING |

---

## 3. Chức năng backend đã có nhưng chưa tích hợp đầy đủ vào frontend

| Chức năng | Backend | Frontend | Tình trạng |
|-----------|---------|----------|------------|
| Quản lý cấu hình AI | `GET /api/ai/settings`, `PUT /api/ai/settings` | `AdminAIConfig.tsx` | **ĐÃ HOÀN THÀNH** (Phase 1 API + Phase 2 UI) |
| Kiểm tra Local LLM / GPU / CPU | `GET /api/ai/model/status`, `/api/ai/hardware` | `Solver.tsx`, `AdminMonitoring.tsx` | **ĐÃ HOÀN THÀNH** (Phase 2) |
| Kiểm tra RAG | `GET /api/ai/rag/status` | Chưa có UI | **CHƯA** |
| Kiểm tra Cloud Provider | `GET /api/ai/providers` | Chưa có UI | **CHƯA** |
| Xóa lịch sử giải toán | `DELETE /api/chat/sessions/{id}`, `DELETE /api/user/chat/messages/{id}` | `Chat.tsx` nút xóa | **ĐÃ HOÀN THÀNH** (Phase 1 + Phase 2) |
| Tạo bài tập tương tự | Có prompt trong `prompts.py` | Có gợi ý trong `Solver.tsx` | Chưa có endpoint sinh bài dedicated |

---

## 4. Chức năng đã triển khai nhưng hoạt động chưa chính xác / chưa kiểm thử đầy đủ

| Chức năng | Vấn đề | Mức độ |
|-----------|--------|--------|
| Fine-tune geometry V2 | Dừng ~step 1630/4126, không có adapter cuối | Cao — model vẫn là merged V1 |
| Reranker cross-encoder | Mặc định tắt, chưa benchmark | Trung bình |
| Streaming token-level (V2) | Graph chạy xong rồi phát một delta lớn, không phải token stream | Trung bình |
| Benchmark chất lượng toán | Chỉ smoke 10 câu, chưa đủ 500 câu như yêu cầu | Cao |
| Xóa lịch sử | Có model, chưa có bằng chứng endpoint xóa đầy đủ | Trung bình |
| Thống kê tiến độ học tập | Có analytics nhưng chưa chi tiết | Trung bình |

---

## 5. Chức năng chưa tồn tại (MISSING)

Cập nhật sau khi hoàn thiện kế hoạch (Phase 1–2): các mục sau đã được triển khai, chỉ giữ lại mục thật.

| Chức năng | Lý do | Phân loại |
|-----------|-------|-----------|
| Xem lỗi sai thường gặp (lớp) | Chưa có endpoint | MISSING |
| Quản lý lớp học tập trung (Admin) | Chưa có | **ĐÃ HOÀN THÀNH** (`GET/DELETE /api/admin/classes`) |
| Benchmark 500 câu chuẩn | Chỉ có smoke 10 câu | **MỚI**: MISSING (cần Dataset V2) |
| OCR xử lý ảnh đề toán (Qwen3-4B text GGUF không hiểu ảnh) | `vision.py` dùng OpenRouter vision, chưa tích hợp vào Solver | **MỚI**: PARTIALLY IMPLEMENTED |

---

## 6. Chức năng bị trùng lặp hoặc không còn được sử dụng

| Chức năng | Ghi chú |
|-----------|---------|
| `bench_solve.py`, `build_eval_set.py`, `build_hard_eval.py` | Script đánh giá cũ, có thể trùng với `scripts/v2_benchmark.py`; không xóa, chỉ đánh dấu là script hỗ trợ |
| `experiments/` | Thư mục probe, không phải source chính |
| `kaggle_out_stopped/`, `kaggle_out_v5/` | Output huấn luyện cũ, không dùng trong runtime |

---

## 7. Kết luận audit

- **77 Use Case** đã được liệt kê, trong đó **53 EXISTING – GOOD**, **7 NEEDS IMPROVEMENT**, **9 PARTIALLY IMPLEMENTED**, **8 MISSING** (audit trước khi triển khai hoàn thiện kế hoạch).
- Sau khi hoàn thiện kế hoạch (Phase 1–2), các UC "Khôi phục mật khẩu", "Chỉnh sửa lớp", "Xóa lớp" và "Quản lý lớp tập trung" chuyển sang trạng thái **ĐÃ HOÀN THÀNH**; số MISSING giảm đi tương ứng. Chi tiết tại `MATHMIND_V2_UPGRADE_REPORT.md` mục 10.
- **5 Actor** được chuẩn hóa (Guest, Student, Teacher, Admin, External LLM API). Không có Actor nội bộ bị ghi nhầm.
- Không có chức năng nào bị xóa. Tất cả API `/api/math/*` và `/api/ai/*` giữ nguyên tương thích.
- V2 không retrain, không thay model, không xóa checkpoint/GGUF/dataset.
