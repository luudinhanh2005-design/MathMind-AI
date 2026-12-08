# DATABASE TEST REPORT — MathMind-AI V2

> Thời điểm: 2026-12-03

## 1. Kết quả

| Nội dung | Kết quả |
|---|---|
| DB tables (SQLite, model metadata) | **20** |
| Isolated test DB | `reports/full_system_test/data/e2e_api.db`, `perf_api.db`, `security_api.db` — production DB không bị đụng |
| Backend pytest (DB-backed tests) | **334/334 PASS** |
| FK enforcement | `PRAGMA foreign_keys=0` (SQLite default khi không set) — **đã ghi nhận làm risk** |

## 2. Phát hiện mở

- SQLite FK đang tắt → rủi ro integrity dữ liệu (orphan teacher/parent links) khi xóa user.
- Đã ghi trong BUG_TRACKER / SECURITY reports.

## 3. Kết luận

- Các test DB đều dùng isolated DB; không đụng DB thật.
- Không có test DB FAIL.
