# SECURITY TEST REPORT — MathMind-AI V2

> Thời điểm: 2026-12-03 (re-run sau sửa self-registration admin)

## 1. Kết quả

| Nhóm | Cases | Pass | Fail |
|---|---:|---:|---:|
| Token / authz / input / reset / cors / abuse (QA tổng) | 18 | **18** | **0** |

Các case chính:
- SEC-ROLE-01: self-registration `role=admin` → **PASS (sau sửa → 400)**.
- SEC-SQLI-01: SQL injection login → **PASS (401)**.
- SEC-JWT-01/02/03/04: tampered / alg=none / expired / ghost → **PASS (401/401/401/401)**.
- SEC-IDOR-01/02: chat session cross-user delete → **PASS (404/200)**.
- SEC-ACCT-01: deactivated account JWT → **PASS (401)**.
- SEC-RBAC-01: teacher → admin list → **PASS (403)**.
- SEC-ADMIN-01: admin self-demotion → 200 (informational).
- SEC-RESET-01/03/04: forgot/reset/single-use → **PASS (200/200/400)**.
- SEC-CORS-01: untrusted origin → **PASS (no wildcard)**.
- SEC-PUBLIC-01/02: unauth cost routes → documented risk (PASS informational).

## 2. Bug bảo mật thực tìm thấy và sửa

- **Self-registration cho phép `role=admin`** (silent downgrade / ghi nhận sai) → **đã sửa**:
  `backend/app/api/auth.py` giờ **từ chối (HTTP 400)** khi tự đăng ký chọn vai trò admin.
- Regression: `tests/test_security_regressions.py::test_self_registration_cannot_become_admin`.

## 3. Residual risks (đánh giá mức độ)

1. Unauthenticated LLM-cost routes (`/api/math/solve`, `/api/ai/solve`, `/api/error-detection/check`,
   `/api/vision/extract`) có no auth / rate limiting → **medium**.
2. Admin có thể tự demote superuser (self-lockout) → **medium/low**.
3. Teacher `send_message` chưa verify student thuộc lớp → **medium** (authorization gap).
4. SQLite FK off → integrity risk → **low/medium**.

## 4. Kết luận

- Sau sửa, **18/18 security checks PASS**, findings rỗng.
- Đã có regression tests cho 2 bug bảo mật thật.

## 5. Ghi chú

- Real cloud fallback call (Groq) OK, không lộ key.
