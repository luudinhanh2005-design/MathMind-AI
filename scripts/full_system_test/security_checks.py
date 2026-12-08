"""Targeted security checks beyond the role/permission matrix.

Covers token tampering/expiry, deactivated accounts, self-registration role
escalation, SQL-injection login, chat-session IDOR, password-reset token
storage/single-use, CORS, and unauthenticated cost endpoints.

Uses an isolated SQLite database; the production DB is never touched.

Usage:
  python security_checks.py
"""
from __future__ import annotations

import base64
import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"
for path in (str(ROOT), str(BACKEND)):
    if path not in sys.path:
        sys.path.insert(0, path)

os.environ.setdefault("ENVIRONMENT", "test")
os.environ.setdefault("AI_MODE", "local_only")

from fastapi.testclient import TestClient  # noqa: E402
from jose import jwt  # noqa: E402
from sqlalchemy import create_engine  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402

from app.core import security  # noqa: E402
from app.core.config import ALGORITHM, SECRET_KEY  # noqa: E402
from app.db import database as app_db  # noqa: E402
from app.db.database import Base  # noqa: E402
from app.main import app  # noqa: E402
from app.models.user import PasswordResetToken, User  # noqa: E402

DATA = ROOT / "reports/full_system_test/data"
OUT = DATA / "security_results.json"
DB_PATH = DATA / "security_api.db"
PASSWORD = "secret123"

if DB_PATH.exists():
    try:
        DB_PATH.unlink()
    except OSError:
        pass
engine = create_engine(f"sqlite:///{DB_PATH.as_posix()}",
                       connect_args={"check_same_thread": False})
Session = sessionmaker(bind=engine, autoflush=False, autocommit=False)
Base.metadata.create_all(bind=engine)


def override():
    db = Session()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[app_db.get_db] = override
app.dependency_overrides[security.get_db] = override
client = TestClient(app)

rows: list[dict] = []
tokens: dict[str, str] = {}
ids: dict[str, int] = {}


def record(cid, category, expected, response, detail="", severity="",
           note="") -> dict:
    actual = None if response is None else response.status_code
    if isinstance(expected, (list, tuple, set)):
        ok = actual in expected
    else:
        ok = actual == expected
    row = {
        "case_id": cid,
        "category": category,
        "expected": list(expected) if isinstance(expected, (list, tuple, set)) else [expected],
        "actual": actual,
        "status": "PASS" if ok else "FAIL",
        "detail": detail,
        "severity": severity,
        "note": note,
        "response": (response.text or "")[:400] if response is not None else "",
    }
    rows.append(row)
    print(f"{cid} {row['status']} -> {actual}", flush=True)
    return row


def register(username, role="student", email=None):
    response = client.post("/api/auth/register", json={
        "email": email or f"{username}@example.com",
        "username": username,
        "password": PASSWORD,
        "full_name": username,
        "role": role,
    })
    if response.status_code == 200:
        tokens[username] = response.json()["access_token"]
        # /api/auth/register returns only {access_token}; read the id from DB.
        db = Session()
        try:
            u = db.query(User).filter_by(username=username).one()
            ids[username] = u.id
        finally:
            db.close()
    return response


def hdr(name):
    return {"Authorization": f"Bearer {tokens[name]}"}


def main() -> int:
    started = time.perf_counter()

    # --- self-service role escalation -------------------------------------
    response = register("eviladmin", role="admin")
    record("SEC-ROLE-01", "authz", [400, 403], response,
           "self-registration with role=admin must be rejected", "high")

    register("alice")
    register("bob")
    register("teacherx", role="teacher")

    # --- SQL injection login ----------------------------------------------
    response = client.post("/api/auth/login",
                           json={"username": "' OR '1'='1", "password": "' OR '1'='1"})
    record("SEC-SQLI-01", "input", [400, 401, 422], response,
           "SQL-injection login payload rejected", "high")

    # --- JWT tampering -----------------------------------------------------
    good = tokens["alice"]
    tampered = good[:-3] + ("aaa" if not good.endswith("aaa") else "bbb")
    response = client.get("/api/user/me", headers={"Authorization": f"Bearer {tampered}"})
    record("SEC-JWT-01", "token", 401, response, "modified signature rejected", "high")

    header = base64.urlsafe_b64encode(json.dumps({"alg": "none", "typ": "JWT"}).encode()).rstrip(b"=")
    payload = base64.urlsafe_b64encode(json.dumps({
        "sub": str(ids["alice"]),
        "exp": int(time.time()) + 3600,
    }).encode()).rstrip(b"=")
    none_token = f"{header.decode()}.{payload.decode()}."
    response = client.get("/api/user/me", headers={"Authorization": f"Bearer {none_token}"})
    record("SEC-JWT-02", "token", 401, response, "alg=none token rejected", "critical")

    expired = jwt.encode({
        "sub": str(ids["alice"]),
        "exp": datetime.now(timezone.utc) - timedelta(minutes=5),
    }, SECRET_KEY, algorithm=ALGORITHM)
    response = client.get("/api/user/me", headers={"Authorization": f"Bearer {expired}"})
    record("SEC-JWT-03", "token", 401, response, "expired token rejected", "high")

    ghost = jwt.encode({"sub": "999999", "exp": datetime.now(timezone.utc) + timedelta(hours=1)},
                       SECRET_KEY, algorithm=ALGORITHM)
    response = client.get("/api/user/me", headers={"Authorization": f"Bearer {ghost}"})
    record("SEC-JWT-04", "token", [401, 404], response,
           "token for non-existent user rejected", "high")

    # --- chat session IDOR -------------------------------------------------
    response = client.post("/api/chat/sessions", headers=hdr("alice"),
                           json={"title": "alice-private"})
    alice_session = response.json().get("id") if response.status_code == 200 else None
    response = client.delete(f"/api/chat/sessions/{alice_session}", headers=hdr("bob"))
    record("SEC-IDOR-01", "authz", 404, response,
           "cross-user chat session deletion denied", "high")
    response = client.delete(f"/api/chat/sessions/{alice_session}", headers=hdr("alice"))
    record("SEC-IDOR-02", "authz", 200, response,
           "owner can delete own chat session", "")

    # --- direct admin account for account-state checks ---------------------
    db = Session()
    try:
        admin = User(
            email="root@example.com", username="rootadmin",
            full_name="Root", hashed_password=security.get_password_hash(PASSWORD),
            role="admin", is_superuser=True, is_active=True,
        )
        db.add(admin)
        db.commit()
        db.refresh(admin)
        admin_id = admin.id
    finally:
        db.close()

    response = client.post("/api/auth/login",
                           json={"username": "rootadmin", "password": PASSWORD})
    assert response.status_code == 200, response.text
    tokens["rootadmin"] = response.json()["access_token"]

    # deactivated account must lose access with its existing token
    bob_id = ids["bob"]
    client.post(f"/api/admin/users/{bob_id}/toggle-active", headers=hdr("rootadmin"))
    response = client.get("/api/user/me", headers=hdr("bob"))
    record("SEC-ACCT-01", "authz", 401, response,
           "deactivated account cannot use an existing JWT", "high")

    # non-admin cannot use admin endpoints
    response = client.get("/api/admin/users", headers=hdr("teacherx"))
    record("SEC-RBAC-01", "authz", 403, response,
           "teacher cannot list all users", "high")

    # admin cannot self-demote the last superuser (documented risk check)
    response = client.post(f"/api/admin/users/{admin_id}/toggle-superuser",
                           headers=hdr("rootadmin"))
    record("SEC-ADMIN-01", "authz", [200, 400, 403], response,
           "admin self-demotion is currently allowed or guarded (informational)",
           "low", "Documented residual risk if 200.")

    # --- password reset token storage / single use ------------------------
    register("carol", email="carol@example.com")
    response = client.post("/api/auth/forgot-password", json={"email": "carol@example.com"})
    reset_token = (response.json() or {}).get("reset_token")
    record("SEC-RESET-01", "reset", 200, response,
           "reset token issued for existing email", "")
    db = Session()
    try:
        stored = db.query(PasswordResetToken).order_by(PasswordResetToken.id.desc()).first()
        hashed = bool(stored and reset_token and stored.token_hash != reset_token)
        token_len = len(stored.token_hash) if stored else 0
    finally:
        db.close()
    rows.append({
        "case_id": "SEC-RESET-02", "category": "reset",
        "expected": [True], "actual": hashed,
        "status": "PASS" if hashed else "FAIL",
        "detail": f"stored hash differs from plaintext token; hash_len={token_len}",
        "severity": "high", "note": "", "response": "",
    })
    response = client.post("/api/auth/reset-password",
                           json={"token": reset_token, "new_password": "newpass123"})
    record("SEC-RESET-03", "reset", 200, response, "reset with issued token", "")
    response = client.post("/api/auth/reset-password",
                           json={"token": reset_token, "new_password": "another123"})
    record("SEC-RESET-04", "reset", 400, response, "reset token is single-use", "high")

    # --- CORS --------------------------------------------------------------
    response = client.get("/health", headers={"Origin": "https://evil.example"})
    allow = response.headers.get("access-control-allow-origin", "")
    row = {
        "case_id": "SEC-CORS-01", "category": "cors",
        "expected": ["no wildcard for untrusted origin"], "actual": allow or "(none)",
        "status": "PASS" if allow not in {"*", "https://evil.example"} else "FAIL",
        "detail": "untrusted origin must not receive wildcard/echoed CORS",
        "severity": "medium", "note": "", "response": "",
    }
    rows.append(row)
    print(f"SEC-CORS-01 {row['status']} -> {row['actual']}", flush=True)

    # --- unauthenticated cost endpoints -----------------------------------
    response = client.post("/api/error-detection/check", json={})
    reachable = response.status_code in {200, 422}
    rows.append({
        "case_id": "SEC-PUBLIC-01", "category": "abuse",
        "expected": ["route reachable without auth (documented risk)"],
        "actual": response.status_code,
        "status": "PASS" if reachable else "FAIL",
        "detail": "error-detection has no auth/rate-limit dependency",
        "severity": "medium", "note": "Abuse/cost risk, not an auth bypass.",
        "response": (response.text or "")[:200],
    })
    response = client.post("/api/math/solve", json={"question": "Tính 5!", "use_rag": False,
                                                   "use_cache": False, "max_tokens": 32})
    rows.append({
        "case_id": "SEC-PUBLIC-02", "category": "abuse",
        "expected": [200], "actual": response.status_code,
        "status": "PASS" if response.status_code == 200 else "FAIL",
        "detail": "anonymous /api/math/solve is reachable (cost/abuse risk)",
        "severity": "medium", "note": "No auth or rate limit on LLM-cost routes.",
        "response": (response.text or "")[:200],
    })

    summary = {
        "total": len(rows),
        "pass": sum(1 for r in rows if r["status"] == "PASS"),
        "fail": sum(1 for r in rows if r["status"] == "FAIL"),
        "by_category": {},
        "findings": [r for r in rows if r["status"] == "FAIL"],
        "residual_risks": [
            "Unauthenticated LLM-cost routes (/api/math/solve, /api/ai/solve, "
            "/api/error-detection/check, /api/vision/extract) have no auth or "
            "rate limiting.",
            "Admin can demote their own superuser flag (self-lockout) if the API "
            "does not guard the last superuser.",
            "Teacher send_message does not verify the student belongs to the "
            "teacher's class.",
        ],
        "elapsed_s": round(time.perf_counter() - started, 1),
        "rows": rows,
    }
    for row in rows:
        bucket = summary["by_category"].setdefault(row["category"], {"pass": 0, "fail": 0})
        bucket["pass" if row["status"] == "PASS" else "fail"] += 1
    OUT.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps({k: v for k, v in summary.items() if k != "rows"}, indent=2,
                     ensure_ascii=False)[:3000], flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
