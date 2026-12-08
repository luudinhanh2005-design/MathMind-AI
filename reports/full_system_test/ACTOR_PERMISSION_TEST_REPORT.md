# ACTOR PERMISSION TEST REPORT — MathMind-AI V2

> Thời điểm: 2026-12-03

## 1. Actors được kiểm tra

- Guest (anonymous)
- Student
- Teacher
- Parent
- Admin

## 2. Kết quả

| Nhóm | Cases | Pass | Fail |
|---|---:|---:|---:|
| Functional actor tests | 137 | **137** | 0 |
| Auth matrix | 102 | **102** | 0 |
| Isolated DB: 20 tables | — | — | — |

## 3. Phân quyền nổi bật

- Admin: full access qua `/api/admin/*` (list users, classes, parent-links, sessions, stats).
- Teacher: `/api/teacher/*` (classes, assignments, members, messages, submissions).
- Parent: `/api/parent/children/*`.
- Student: `/api/user/me`, `/api/user/chat/*`, `/api/practice/*`, `/api/math/*`.
- Guest: public routes + `/api/auth/*`.

## 4. Kết luận

- 102/102 auth-matrix cases PASS; 137/137 functional PASS.
- Không có actor test FAIL trong phiên cuối.

## 5. Ghi chú mở

- Teacher `send_message` chưa verify student thuộc lớp của teacher (gap đã ghi, chưa sửa).
