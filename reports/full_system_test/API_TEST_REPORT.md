# API TEST REPORT — MathMind-AI V2

> Thời điểm: 2026-12-03

## 1. Tổng quan

- **104 routes** FastAPI tổng (99 app + 5 docs).
- Inventory đầy đủ: method, path, module, dependencies, referenced-in-tests.

## 2. Kết quả theo nhóm

| Nhóm | Cases | Pass | Fail | Ghi chú |
|---|---:|---:|---:|---|
| API functional (actor) | 137 | **137** | 0 | 87/104 route thực thi |
| Auth matrix | 102 | **102** | 0 | Quota/permission matrix |
| Health / config / solve / verify / explain / figure / stream | — | — | — | Được smoke trong perf |

## 3. Phân tích nổi bật

- `/api/analytics/topics` và `/api/analytics/timeline` ban đầu **500** do `func.sum(cast(int))`.
  Đã sửa → regression test PASS.
- `/api/math/solve`, `/api/math/verify` trả đúng contract `SolveResponse` (provider, final_answer,
  verification, evaluation, usage, timings).
- Tất cả 200/4xx có kiểm chứng cho luồng auth/permission.

## 4. Kết luận

- Không còn lỗi API trong phạm vi đã test. Toàn bộ route có dependencies auth chuẩn.
