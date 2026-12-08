"""End-to-end API, actor and permission tests on an isolated SQLite database.

Runs the real FastAPI app through Starlette's TestClient with ``get_db``
overridden to a throw-away database under ``reports/full_system_test/data``.
No real user data and no production DB is touched.

Outputs:
  reports/full_system_test/data/api_actor_results.json
  reports/full_system_test/data/auth_matrix.csv
"""
from __future__ import annotations

import base64
import csv
import json
import os
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BACKEND = ROOT / "backend"
for path in (str(ROOT), str(BACKEND)):
    if path not in sys.path:
        sys.path.insert(0, path)

os.environ.setdefault("ENVIRONMENT", "test")
os.environ.setdefault("AI_MODE", "local_only")

from fastapi.testclient import TestClient  # noqa: E402
from sqlalchemy import create_engine, func  # noqa: E402
from sqlalchemy.orm import sessionmaker  # noqa: E402

from app.core import security  # noqa: E402
from app.db import database as app_db  # noqa: E402
from app.db.database import Base  # noqa: E402
from app.main import app  # noqa: E402
from app.models.chat import ChatMessage, ChatSession  # noqa: E402
from app.models.course import Chapter, Course, Formula, Lesson, LessonProgress  # noqa: E402
from app.models.gamification import Badge, UserStats  # noqa: E402
from app.models.parent import ParentChild, ParentMessage  # noqa: E402
from app.models.practice import PracticeAttempt  # noqa: E402
from app.models.teacher import (  # noqa: E402
    TeacherAssignment,
    TeacherClass,
    TeacherClassMember,
    TeacherMessage,
    TeacherSubmission,
)
from app.models.user import PasswordResetToken, User  # noqa: E402

OUT_DIR = ROOT / "reports/full_system_test/data"
OUT_DIR.mkdir(parents=True, exist_ok=True)
DB_PATH = OUT_DIR / "e2e_api.db"
JSON_OUT = OUT_DIR / "api_actor_results.json"
MATRIX_CSV = OUT_DIR / "auth_matrix.csv"
INVENTORY = OUT_DIR / "api_inventory.json"

# Snapshot persisted AI runtime overrides so the E2E run does not leak test
# settings into the developer's environment / other tests.
SETTINGS_FILE = ROOT / "data/settings/ai_runtime.json"
_SETTINGS_BACKUP = SETTINGS_FILE.read_text(encoding="utf-8") if SETTINGS_FILE.exists() else None

if DB_PATH.exists():
    try:
        DB_PATH.unlink()
    except OSError:
        pass

engine = create_engine(
    f"sqlite:///{DB_PATH.as_posix()}",
    connect_args={"check_same_thread": False},
)
TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)
Base.metadata.create_all(bind=engine)
setup_db = TestingSession()


def _override_db():
    db = TestingSession()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[app_db.get_db] = _override_db
app.dependency_overrides[security.get_db] = _override_db
client = TestClient(app)  # no context manager -> lifespan/startup is not run

PASSWORD = "secret123"
cases: list[dict] = []
tokens: dict[str, str] = {}
ids: dict[str, int] = {}
matrix_rows: list[dict] = []


def record(case_id, category, actor, method, path, expected, response, detail="",
           blocked=False, severity="", note=""):
    actual = None if response is None else response.status_code
    if blocked:
        status = "BLOCKED"
    elif isinstance(expected, (list, tuple, set)):
        status = "PASS" if actual in expected else "FAIL"
    else:
        status = "PASS" if actual == expected else "FAIL"
    body = ""
    if response is not None:
        text = response.text or ""
        body = text[:600]
    row = {
        "case_id": case_id,
        "category": category,
        "actor": actor,
        "method": method,
        "path": path,
        "expected": expected if isinstance(expected, (list, tuple, set)) else [expected],
        "actual": actual,
        "status": status,
        "detail": detail,
        "severity": severity,
        "note": note,
        "response_excerpt": body,
    }
    cases.append(row)
    print(f"{case_id} {status} {method} {path} -> {actual}", flush=True)
    return row


def hdr(name):
    token = tokens.get(name)
    return {"Authorization": f"Bearer {token}"} if token else {}


def register(username, email=None, role="student", password=PASSWORD):
    payload = {
        "email": email or f"{username}@example.com",
        "username": username,
        "password": password,
        "full_name": username,
        "role": role,
    }
    response = client.post("/api/auth/register", json=payload)
    if response.status_code == 200:
        tokens[username] = response.json()["access_token"]
    return response


def uid(username):
    user = setup_db.query(User).filter(User.username == username).first()
    return user.id if user else None


def seed_content():
    course = Course(
        title="Toán 12 - Giải tích", description="Khóa thử nghiệm", subject="math",
        level="THPT", slug="toan-12-giai-tich", grade=12, stage="thpt",
        order_index=1, is_published=True,
    )
    setup_db.add(course)
    setup_db.commit()
    setup_db.refresh(course)
    chapter = Chapter(course_id=course.id, title="Chương 1 - Ứng dụng đạo hàm",
                      slug="chuong-1", order_index=1)
    setup_db.add(chapter)
    setup_db.commit()
    setup_db.refresh(chapter)
    lesson = Lesson(
        chapter_id=chapter.id, title="Bài 1 - Tính đơn điệu", slug="bai-1-don-dieu",
        content="Nội dung bài học thử nghiệm.", summary="Tóm tắt",
        objectives_json='["Mục tiêu 1"]', formulas_json="[]", examples_json="[]",
        practice_json='{"mode":"bank","topic":"Đại số","difficulty":"Dễ","count":4}',
        estimated_minutes=30, order_index=1,
    )
    setup_db.add(lesson)
    formula = Formula(
        name="Đạo hàm của x^n", latex="(x^n)' = n x^{n-1}", category="Đạo hàm",
        description="Quy tắc lũy thừa", slug="dao-ham-x-n", grade=12, stage="thpt",
        variables_json='[{"symbol":"n","meaning":"số mũ"}]',
        tags_json='["đạo hàm","lũy thừa"]', lesson_slug="bai-1-don-dieu",
        order_index=1, is_published=True,
    )
    setup_db.add(formula)
    setup_db.add(Badge(name="Người mới", description="Bắt đầu", icon="🌱", xp_required=0))
    setup_db.add(Badge(name="Học sinh giỏi", description="100 XP", icon="⭐", xp_required=100))
    setup_db.commit()
    setup_db.refresh(lesson)
    ids["course"] = course.id
    ids["chapter"] = chapter.id
    ids["lesson"] = lesson.id
    ids["course_slug"] = course.slug
    ids["lesson_slug"] = lesson.slug
    ids["formula_slug"] = formula.slug


# ---------------------------------------------------------------------------
# Functional / security cases
# ---------------------------------------------------------------------------
def run_functional():
    # ---- Auth -------------------------------------------------------------
    r = register("admin1", "admin1@example.com")
    record("F-AUTH-01a", "auth", "anonymous", "POST", "/api/auth/register", 200, r,
           "first real user becomes superuser")
    ids["admin1"] = uid("admin1")
    me = client.get("/api/me", headers=hdr("admin1"))
    ok = me.status_code == 200 and me.json().get("is_superuser") is True
    record("F-AUTH-01b", "auth", "admin", "GET", "/api/me", 200, me,
           "is_superuser" if ok else f"is_superuser={me.json().get('is_superuser')}")

    r = client.post("/api/auth/register", json={
        "email": "admin1@example.com", "username": "someone_else",
        "password": PASSWORD, "role": "student"})
    record("F-AUTH-02", "auth", "anonymous", "POST", "/api/auth/register", 400, r,
           "duplicate email rejected")

    for name, role in [("teacher1", "teacher"), ("teacher2", "teacher"),
                       ("student1", "student"), ("student2", "student"),
                       ("parent1", "parent"), ("parent2", "parent")]:
        resp = register(name, role=role)
        ids[name] = uid(name)
        record(f"F-AUTH-03-{name}", "auth", "anonymous", "POST", "/api/auth/register",
               200, resp, f"register role={role}")

    r = client.post("/api/auth/login", json={"username": "student1", "password": PASSWORD})
    record("F-AUTH-04a", "auth", "student", "POST", "/api/auth/login", 200, r, "valid login")
    r = client.post("/api/auth/login", json={"username": "student1", "password": "wrong-pass"})
    record("F-AUTH-04b", "auth", "anonymous", "POST", "/api/auth/login", 401, r,
           "wrong password rejected")

    r = client.post("/api/auth/guest")
    ok = r.status_code == 200 and "access_token" in r.json()
    if ok:
        tokens["guest1"] = r.json()["access_token"]
    record("F-AUTH-05", "auth", "anonymous", "POST", "/api/auth/guest", 200, r,
           "guest account created")
    guest_row = setup_db.query(User).filter(User.email.like("%@guest.local")).first()
    guest_username = guest_row.username if guest_row else None
    ids["guest1"] = uid(guest_username)
    gme = client.get("/api/user/me", headers=hdr("guest1"))
    record("F-AUTH-05b", "auth", "guest", "GET", "/api/user/me", 200, gme,
           f"guest role={gme.json().get('role') if gme.status_code==200 else 'n/a'}")

    r = client.post("/api/auth/upgrade", headers=hdr("guest1"), json={
        "email": "upgraded@example.com", "username": "upgraded_user",
        "password": "newpass123", "full_name": "Upgraded", "role": "student"})
    if r.status_code == 200:
        tokens["upgraded"] = r.json()["access_token"]
    record("F-AUTH-06a", "auth", "guest", "POST", "/api/auth/upgrade", 200, r,
           "guest upgraded, username changed")
    r2 = client.get("/api/user/me", headers=hdr("upgraded"))
    record("F-AUTH-06b", "auth", "upgraded", "GET", "/api/user/me", 200, r2,
           "new token valid after upgrade")

    r = client.post("/api/auth/forgot-password", json={"email": "student1@example.com"})
    token = (r.json() or {}).get("reset_token") if r.status_code == 200 else None
    record("F-AUTH-07a", "auth", "anonymous", "POST", "/api/auth/forgot-password", 200, r,
           "reset token issued" if token else "no reset_token returned")
    if token:
        r2 = client.post("/api/auth/reset-password",
                         json={"token": token, "new_password": "resetpass1"})
        record("F-AUTH-07b", "auth", "anonymous", "POST", "/api/auth/reset-password", 200, r2,
               "password reset with token")
        r3 = client.post("/api/auth/reset-password",
                         json={"token": token, "new_password": "resetpass2"})
        record("F-AUTH-07c", "auth", "anonymous", "POST", "/api/auth/reset-password", 400, r3,
               "reset token is single-use")
        r4 = client.post("/api/auth/login",
                         json={"username": "student1", "password": "resetpass1"})
        record("F-AUTH-07d", "auth", "student", "POST", "/api/auth/login", 200, r4,
               "login with new password")
        if r4.status_code == 200:
            tokens["student1"] = r4.json()["access_token"]
        # restore password for the rest of the run
        client.post("/api/auth/change-password", headers=hdr("student1"),
                    json={"current_password": "resetpass1", "new_password": PASSWORD})
        r5 = client.post("/api/auth/login", json={"username": "student1", "password": PASSWORD})
        if r5.status_code == 200:
            tokens["student1"] = r5.json()["access_token"]

    r = client.post("/api/auth/change-password", headers=hdr("student1"),
                    json={"current_password": "not-it", "new_password": "abcdef1"})
    record("F-AUTH-08a", "auth", "student", "POST", "/api/auth/change-password", 400, r,
           "wrong current password rejected")
    r = client.post("/api/auth/change-password", json={
        "current_password": PASSWORD, "new_password": "abcdef1"})
    record("F-AUTH-08b", "auth", "anonymous", "POST", "/api/auth/change-password", 401, r,
           "change-password requires auth")

    # ---- Courses ----------------------------------------------------------
    r = client.get("/api/courses")
    ok = r.status_code == 200 and any(c["slug"] == ids["course_slug"] for c in r.json())
    record("F-COURSE-01", "courses", "anonymous", "GET", "/api/courses", 200, r,
           f"{len(r.json()) if r.status_code==200 else 0} courses, seeded found={ok}")
    r = client.get(f"/api/courses/{ids['course_slug']}")
    ok = r.status_code == 200 and r.json().get("slug") == ids["course_slug"]
    record("F-COURSE-02", "courses", "anonymous", "GET", "/api/courses/{slug}", 200, r,
           f"course detail ok={ok}")
    r = client.get(f"/api/courses/{ids['course']}")
    record("F-COURSE-02b", "courses", "anonymous", "GET", "/api/courses/{id}", 200, r,
           "lookup by numeric id")
    r = client.get(f"/api/courses/lessons/{ids['lesson_slug']}")
    record("F-COURSE-03a", "courses", "anonymous", "GET", "/api/courses/lessons/{slug}", 200, r,
           "lesson detail")
    r = client.post(f"/api/courses/lessons/{ids['lesson']}/complete", headers=hdr("student1"))
    first_xp = r.json().get("xp_awarded") if r.status_code == 200 else None
    record("F-COURSE-03b", "courses", "student", "POST", "/api/courses/lessons/{id}/complete",
           200, r, f"xp_awarded={first_xp}")
    r = client.post(f"/api/courses/lessons/{ids['lesson']}/complete", headers=hdr("student1"))
    second_xp = r.json().get("xp_awarded") if r.status_code == 200 else None
    record("F-COURSE-03c", "courses", "student", "POST", "/api/courses/lessons/{id}/complete",
           200, r, f"idempotent xp_awarded={second_xp}")
    r = client.post(f"/api/courses/lessons/{ids['lesson']}/complete")
    record("F-COURSE-03d", "courses", "anonymous", "POST", "/api/courses/lessons/{id}/complete",
           401, r, "requires login")
    r = client.get("/api/courses/formulas/list?q=dao%20ham")
    record("F-COURSE-04a", "courses", "anonymous", "GET", "/api/courses/formulas/list", 200, r,
           f"{len(r.json()) if r.status_code==200 else 0} formulas")
    r = client.get(f"/api/courses/formulas/{ids['formula_slug']}")
    record("F-COURSE-04b", "courses", "anonymous", "GET", "/api/courses/formulas/{slug}", 200, r,
           "formula detail")
    r = client.get("/api/courses/khong-ton-tai")
    record("F-COURSE-05", "courses", "anonymous", "GET", "/api/courses/{unknown}", 404, r,
           "unknown course 404")

    # ---- Practice ---------------------------------------------------------
    r = client.get("/api/practice/topics")
    record("F-PRAC-01", "practice", "anonymous", "GET", "/api/practice/topics", 200, r,
           "topics public")
    r = client.get("/api/practice/topics", headers=hdr("student1"))
    r = client.post("/api/practice/generate?use_bank=true", headers=hdr("student1"), json={})
    gen = r.json() if r.status_code == 200 else {}
    record("F-PRAC-02", "practice", "student", "POST", "/api/practice/generate", 200, r,
           f"source={gen.get('source')} verified={gen.get('verified')}")
    if gen.get("question_id"):
        # deterministic grade: answer from the signed token is not exposed, so
        # submit an obviously wrong answer to exercise the deterministic path.
        r = client.post("/api/practice/grade", headers=hdr("student1"),
                        json={"question_id": gen["question_id"], "answer": "___wrong___"})
        record("F-PRAC-03", "practice", "student", "POST", "/api/practice/grade", 200, r,
               f"is_correct={r.json().get('is_correct') if r.status_code==200 else 'n/a'}")
        r = client.post("/api/practice/grade", headers=hdr("student1"),
                        json={"question_id": "invalid-token", "answer": "1"})
        record("F-PRAC-04", "practice", "student", "POST", "/api/practice/grade", 400, r,
               "tampered question token rejected")
    r = client.get("/api/practice/history", headers=hdr("student1"))
    record("F-PRAC-05", "practice", "student", "GET", "/api/practice/history", 200, r,
           f"{len(r.json()) if r.status_code==200 else 0} attempts")
    r = client.get("/api/practice/stats", headers=hdr("student1"))
    record("F-PRAC-06", "practice", "student", "GET", "/api/practice/stats", 200, r,
           "stats")
    r = client.post("/api/practice/generate", json={})
    record("F-PRAC-07", "practice", "anonymous", "POST", "/api/practice/generate", 401, r,
           "generate requires auth")
    r = client.post("/api/practice/attempts", headers=hdr("student1"), json={
        "topic": "Đại số", "difficulty": "Dễ", "question": "2+2=?",
        "user_answer": "4", "correct_answer": "4", "is_correct": True,
        "question_type": "tu_luan"})
    record("F-PRAC-08", "practice", "student", "POST", "/api/practice/attempts", 200, r,
           "legacy attempt create")

    # ---- Gamification -----------------------------------------------------
    r = client.get("/api/gamification/badges")
    record("F-GAME-01", "gamification", "anonymous", "GET", "/api/gamification/badges", 200, r,
           f"{len(r.json()) if r.status_code==200 else 0} badges")
    r = client.get("/api/gamification/me", headers=hdr("student1"))
    record("F-GAME-02", "gamification", "student", "GET", "/api/gamification/me", 200, r,
           f"xp={r.json().get('xp') if r.status_code==200 else 'n/a'}")
    r = client.post("/api/gamification/award-xp?amount=100&reason=solve",
                    headers=hdr("student1"))
    record("F-GAME-03", "gamification", "student", "POST", "/api/gamification/award-xp", 200, r,
           f"xp={r.json().get('xp') if r.status_code==200 else 'n/a'}")
    r = client.get("/api/gamification/leaderboard", headers=hdr("student1"))
    record("F-GAME-04", "gamification", "student", "GET", "/api/gamification/leaderboard", 200, r,
           "leaderboard")

    # ---- Analytics --------------------------------------------------------
    for path in ["/api/analytics/overview", "/api/analytics/topics", "/api/analytics/timeline"]:
        r = client.get(path, headers=hdr("student1"))
        record(f"F-ANA-{path.rsplit('/',1)[-1]}", "analytics", "student", "GET", path, 200, r,
               "analytics")

    # ---- Chat + IDOR ------------------------------------------------------
    r = client.post("/api/chat/sessions", headers=hdr("student1"), json={"title": "Phiên 1"})
    sid = r.json().get("id") if r.status_code == 200 else None
    record("F-CHAT-01", "chat", "student", "POST", "/api/chat/sessions", 200, r, "session created")
    r = client.get("/api/chat/sessions", headers=hdr("student1"))
    record("F-CHAT-02", "chat", "student", "GET", "/api/chat/sessions", 200, r,
           f"{len(r.json()) if r.status_code==200 else 0} sessions")
    mid = None
    if sid:
        r = client.post("/api/user/chat/messages", headers=hdr("student1"),
                        json={"session_id": sid, "role": "user", "content": "2+2=?"})
        mid = r.json().get("id") if r.status_code == 200 else None
        record("F-CHAT-03", "chat", "student", "POST", "/api/user/chat/messages", 200, r,
               "message created")
        r = client.get(f"/api/user/chat/sessions/{sid}/messages", headers=hdr("student1"))
        record("F-CHAT-04", "chat", "student", "GET", "/api/user/chat/sessions/{id}/messages",
               200, r, f"{len(r.json()) if r.status_code==200 else 0} messages")
        # IDOR: student2 must not read/write/delete student1's session
        r = client.get(f"/api/user/chat/sessions/{sid}/messages", headers=hdr("student2"))
        record("SEC-CHAT-01", "idor", "student2", "GET",
               "/api/user/chat/sessions/{id}/messages", 404, r, "cross-user chat read blocked")
        r = client.post("/api/user/chat/messages", headers=hdr("student2"),
                        json={"session_id": sid, "role": "user", "content": "hijack"})
        record("SEC-CHAT-02", "idor", "student2", "POST", "/api/user/chat/messages", 404, r,
               "cross-user chat write blocked")
        r = client.delete(f"/api/user/chat/sessions/{sid}", headers=hdr("student2"))
        record("SEC-CHAT-03", "idor", "student2", "DELETE",
               "/api/user/chat/sessions/{id}", 404, r, "cross-user session delete blocked")
        if mid:
            r = client.delete(f"/api/user/chat/messages/{mid}", headers=hdr("student2"))
            record("SEC-CHAT-04", "idor", "student2", "DELETE",
                   "/api/user/chat/messages/{id}", 404, r, "cross-user message delete blocked")
            r = client.delete(f"/api/user/chat/messages/{mid}", headers=hdr("student1"))
            record("F-CHAT-05", "chat", "student", "DELETE", "/api/user/chat/messages/{id}",
                   200, r, "owner deletes message")
        r = client.delete(f"/api/chat/sessions/{sid}", headers=hdr("student1"))
        record("F-CHAT-06", "chat", "student", "DELETE", "/api/chat/sessions/{id}", 200, r,
               "owner deletes session")

    # ---- Teacher ----------------------------------------------------------
    r = client.post("/api/teacher/classes", headers=hdr("teacher1"),
                    json={"name": "Toán 12A", "grade": 12, "description": "Lớp thử"})
    klass = r.json().get("id") if r.status_code == 200 else None
    record("F-TEA-01", "teacher", "teacher", "POST", "/api/teacher/classes", 200, r,
           "class created")
    if klass:
        r = client.get(f"/api/teacher/classes/{klass}", headers=hdr("teacher1"))
        record("F-TEA-02", "teacher", "teacher", "GET", "/api/teacher/classes/{id}", 200, r,
               "get own class")
        r = client.put(f"/api/teacher/classes/{klass}", headers=hdr("teacher1"),
                       json={"name": "Toán 12A - Nâng cao", "grade": 12})
        record("F-TEA-03", "teacher", "teacher", "PUT", "/api/teacher/classes/{id}", 200, r,
               "update own class")
        r = client.get("/api/teacher/classes", headers=hdr("teacher1"))
        record("F-TEA-04", "teacher", "teacher", "GET", "/api/teacher/classes", 200, r,
               f"{len(r.json()) if r.status_code==200 else 0} classes")
        r = client.post(f"/api/teacher/classes/{klass}/members", headers=hdr("teacher1"),
                        json={"username": "student1"})
        record("F-TEA-05", "teacher", "teacher", "POST",
               "/api/teacher/classes/{id}/members", 201, r, "add student")
        r = client.post(f"/api/teacher/classes/{klass}/members", headers=hdr("teacher1"),
                        json={"username": "khong_ton_tai"})
        record("F-TEA-06", "teacher", "teacher", "POST",
               "/api/teacher/classes/{id}/members", 404, r, "unknown student 404")
        r = client.get(f"/api/teacher/classes/{klass}/members", headers=hdr("teacher1"))
        record("F-TEA-07", "teacher", "teacher", "GET",
               "/api/teacher/classes/{id}/members", 200, r, "member ids")
        r = client.get(f"/api/teacher/classes/{klass}/members/detail",
                       headers=hdr("teacher1"))
        record("F-TEA-08", "teacher", "teacher", "GET",
               "/api/teacher/classes/{id}/members/detail", 200, r, "member details")
        r = client.post(f"/api/teacher/classes/{klass}/assignments", headers=hdr("teacher1"),
                        json={"title": "Bài tập 1", "content_json": "{}",
                              "due_at": (datetime.utcnow() + timedelta(days=3)).isoformat()})
        assignment = r.json().get("id") if r.status_code == 200 else None
        record("F-TEA-09", "teacher", "teacher", "POST",
               "/api/teacher/classes/{id}/assignments", 200, r, "assignment created")
        if assignment:
            r = client.put(f"/api/teacher/classes/{klass}/assignments/{assignment}",
                           headers=hdr("teacher1"), json={"title": "Bài tập 1 (sửa)"})
            record("F-TEA-10", "teacher", "teacher", "PUT",
                   "/api/teacher/classes/{id}/assignments/{aid}", 200, r, "assignment updated")
            # seed a submission directly (no student submission endpoint)
            sub = TeacherSubmission(assignment_id=assignment, student_id=ids["student1"],
                                    teacher_id=ids["teacher1"],
                                    answers_json='{"q1":"4"}', status="submitted",
                                    submitted_at=datetime.utcnow())
            setup_db.add(sub)
            setup_db.commit()
            setup_db.refresh(sub)
            r = client.get(f"/api/teacher/classes/{klass}/submissions",
                           headers=hdr("teacher1"))
            record("F-TEA-11", "teacher", "teacher", "GET",
                   "/api/teacher/classes/{id}/submissions", 200, r, "list submissions")
            r = client.post(f"/api/teacher/submissions/{sub.id}/grade", headers=hdr("teacher1"),
                            json={"score": 9.5, "feedback": "Tốt"})
            record("F-TEA-12", "teacher", "teacher", "POST",
                   "/api/teacher/submissions/{sid}/grade", 200, r, "grade submission")
            # IDOR: teacher2 must not grade teacher1's submission
            r = client.post(f"/api/teacher/submissions/{sub.id}/grade", headers=hdr("teacher2"),
                            json={"score": 1})
            record("SEC-TEA-01", "idor", "teacher2", "POST",
                   "/api/teacher/submissions/{sid}/grade", 403, r,
                   "cross-teacher grading blocked")
            r = client.get(f"/api/teacher/classes/{klass}/submissions",
                           headers=hdr("teacher2"))
            record("SEC-TEA-02", "idor", "teacher2", "GET",
                   "/api/teacher/classes/{id}/submissions", 403, r,
                   "cross-teacher submissions blocked")
        r = client.get(f"/api/teacher/classes/{klass}", headers=hdr("teacher2"))
        record("SEC-TEA-03", "idor", "teacher2", "GET",
               "/api/teacher/classes/{id}", 403, r, "cross-teacher class read blocked")
        r = client.put(f"/api/teacher/classes/{klass}", headers=hdr("teacher2"),
                       json={"name": "Hijack"})
        record("SEC-TEA-04", "idor", "teacher2", "PUT",
               "/api/teacher/classes/{id}", 403, r, "cross-teacher class update blocked")
        r = client.delete(f"/api/teacher/classes/{klass}", headers=hdr("teacher2"))
        record("SEC-TEA-05", "idor", "teacher2", "DELETE",
               "/api/teacher/classes/{id}", 403, r, "cross-teacher class delete blocked")
        r = client.get(f"/api/teacher/classes/{klass}/members", headers=hdr("student1"))
        record("F-TEA-13", "rbac", "student", "GET",
               "/api/teacher/classes/{id}/members", 403, r, "student blocked from teacher API")
        r = client.post("/api/teacher/classes", headers=hdr("student1"),
                        json={"name": "x"})
        record("F-TEA-14", "rbac", "student", "POST", "/api/teacher/classes", 403, r,
               "student cannot create class")
        r = client.post("/api/teacher/messages", headers=hdr("teacher1"),
                        json={"student_id": ids["student1"], "content": "Chào em"})
        record("F-TEA-15", "teacher", "teacher", "POST", "/api/teacher/messages", 200, r,
               "teacher message")
        r = client.get("/api/teacher/messages", headers=hdr("teacher1"))
        record("F-TEA-16", "teacher", "teacher", "GET", "/api/teacher/messages", 200, r,
               "teacher messages list")

    # ---- Admin parent link + Parent --------------------------------------
    r = client.post("/api/admin/parent-links", headers=hdr("admin1"),
                    json={"parent_id": ids["parent1"], "student_id": ids["student1"]})
    link_id = r.json().get("id") if r.status_code == 200 else None
    record("F-PAR-01", "parent", "admin", "POST", "/api/admin/parent-links", 200, r,
           "admin links parent-student")
    r = client.post("/api/admin/parent-links", headers=hdr("admin1"),
                    json={"parent_id": ids["parent1"], "student_id": ids["student1"]})
    record("F-PAR-02", "parent", "admin", "POST", "/api/admin/parent-links", 400, r,
           "duplicate link rejected")
    r = client.post("/api/admin/parent-links", headers=hdr("admin1"),
                    json={"parent_id": ids["parent1"], "student_id": ids["parent1"]})
    record("F-PAR-03", "parent", "admin", "POST", "/api/admin/parent-links", 400, r,
           "self link rejected")
    r = client.get("/api/parent/children", headers=hdr("parent1"))
    record("F-PAR-04", "parent", "parent", "GET", "/api/parent/children", 200, r,
           f"{len(r.json()) if r.status_code==200 else 0} children")
    for suffix in ["stats", "lesson-progress", "messages"]:
        r = client.get(f"/api/parent/children/{ids['student1']}/{suffix}",
                       headers=hdr("parent1"))
        record(f"F-PAR-05-{suffix}", "parent", "parent", "GET",
               f"/api/parent/children/{{id}}/{suffix}", 200, r, suffix)
    r = client.get(f"/api/parent/children/{ids['student1']}/stats", headers=hdr("parent2"))
    record("SEC-PAR-01", "idor", "parent2", "GET",
           "/api/parent/children/{id}/stats", 404, r, "unlinked parent blocked")
    r = client.post(f"/api/parent/children/{ids['student1']}/messages", headers=hdr("parent2"),
                    json={"content": "hijack"})
    record("SEC-PAR-02", "idor", "parent2", "POST",
           "/api/parent/children/{id}/messages", 404, r, "unlinked parent cannot message")
    r = client.post(f"/api/parent/children/{ids['student1']}/messages", headers=hdr("parent1"),
                    json={"content": "Cô cho em hỏi bài", "subject": "Học tập"})
    record("F-PAR-06", "parent", "parent", "POST",
           "/api/parent/children/{id}/messages", 201, r, "parent sends message")
    r = client.get(f"/api/parent/children/{ids['student1']}/messages/sent",
                   headers=hdr("parent1"))
    record("F-PAR-07", "parent", "parent", "GET",
           "/api/parent/children/{id}/messages/sent", 200, r, "sent messages")
    r = client.get("/api/parent/children", headers=hdr("teacher1"))
    record("F-PAR-08", "rbac", "teacher", "GET", "/api/parent/children", 403, r,
           "teacher blocked from parent API")
    r = client.get("/api/parent/children", headers=hdr("student1"))
    record("F-PAR-09", "rbac", "student", "GET", "/api/parent/children", 403, r,
           "student blocked from parent API")
    r = client.get("/api/teacher/parent-messages", headers=hdr("teacher1"))
    record("F-PAR-10", "parent", "teacher", "GET", "/api/teacher/parent-messages", 200, r,
           "teacher sees parent messages")

    # ---- Admin ------------------------------------------------------------
    for path in ["/api/admin/stats", "/api/admin/users", "/api/admin/sessions",
                 "/api/admin/classes", "/api/admin/parent-links"]:
        r = client.get(path, headers=hdr("admin1"))
        record(f"F-ADM-{path.rsplit('/',1)[-1]}", "admin", "admin", "GET", path, 200, r,
               "admin read")
    r = client.get("/api/admin/users?q=student&role=student", headers=hdr("admin1"))
    record("F-ADM-FILTER", "admin", "admin", "GET", "/api/admin/users?q=&role=", 200, r,
           f"{len(r.json()) if r.status_code==200 else 0} filtered users")
    r = client.post(f"/api/admin/users/{ids['student2']}/role", headers=hdr("admin1"),
                    json={"role": "teacher"})
    record("F-ADM-ROLE", "admin", "admin", "POST", "/api/admin/users/{id}/role", 200, r,
           "set role teacher")
    r = client.post(f"/api/admin/users/{ids['student2']}/role", headers=hdr("admin1"),
                    json={"role": "superadmin"})
    record("F-ADM-ROLE-BAD", "admin", "admin", "POST", "/api/admin/users/{id}/role", 400, r,
           "invalid role rejected")
    client.post(f"/api/admin/users/{ids['student2']}/role", headers=hdr("admin1"),
                json={"role": "student"})
    r = client.post(f"/api/admin/users/{ids['student2']}/toggle-active", headers=hdr("admin1"))
    record("F-ADM-TOGGLE", "admin", "admin", "POST",
           "/api/admin/users/{id}/toggle-active", 200, r, "toggle active")
    client.post(f"/api/admin/users/{ids['student2']}/toggle-active", headers=hdr("admin1"))
    r = client.post(f"/api/admin/users/{ids['student2']}/toggle-superuser", headers=hdr("admin1"))
    record("F-ADM-TOGGLE-SUPER", "admin", "admin", "POST",
           "/api/admin/users/{id}/toggle-superuser", 200, r,
           f"is_superuser now={r.json().get('is_superuser') if r.status_code==200 else 'n/a'}")
    # restore
    client.post(f"/api/admin/users/{ids['student2']}/toggle-superuser", headers=hdr("admin1"))
    r = client.delete(f"/api/admin/users/{ids['admin1']}", headers=hdr("admin1"))
    record("F-ADM-DEL-SUPER", "admin", "admin", "DELETE", "/api/admin/users/{id}", 400, r,
           "cannot delete superuser")
    for role in ["teacher1", "student1", "parent1"]:
        r = client.get("/api/admin/stats", headers=hdr(role))
        record(f"F-ADM-RBAC-{role}", "rbac", role, "GET", "/api/admin/stats", 403, r,
               f"{role} blocked from admin API")
    if link_id:
        r = client.delete(f"/api/admin/parent-links/{link_id}", headers=hdr("admin1"))
        record("F-ADM-LINK-DEL", "admin", "admin", "DELETE",
               "/api/admin/parent-links/{id}", 200, r, "delete parent link")
        # restore link for later parent checks already done
        client.post("/api/admin/parent-links", headers=hdr("admin1"),
                    json={"parent_id": ids["parent1"], "student_id": ids["student1"]})

    # delete a throw-away non-admin user
    register("delete_me", role="student")
    did = uid("delete_me")
    r = client.delete(f"/api/admin/users/{did}", headers=hdr("admin1"))
    record("F-ADM-DEL-USER", "admin", "admin", "DELETE", "/api/admin/users/{id}", 200, r,
           "delete non-admin user")

    # ---- Monitoring -------------------------------------------------------
    r = client.get("/api/monitoring/system", headers=hdr("admin1"))
    record("F-MON-01", "monitoring", "admin", "GET", "/api/monitoring/system", 200, r,
           "system metrics")
    r = client.get("/api/monitoring/hardware", headers=hdr("admin1"))
    record("F-MON-02", "monitoring", "admin", "GET", "/api/monitoring/hardware", 200, r,
           "hardware metrics")
    r = client.get("/api/monitoring/system", headers=hdr("teacher1"))
    record("F-MON-03", "rbac", "teacher", "GET", "/api/monitoring/system", 403, r,
           "teacher blocked from monitoring")
    r = client.get("/api/monitoring/system")
    record("F-MON-04", "rbac", "anonymous", "GET", "/api/monitoring/system", 401, r,
           "monitoring requires auth")

    # ---- AI settings / status --------------------------------------------
    r = client.get("/api/ai/settings")
    settings = r.json() if r.status_code == 200 else {}
    leaked = [k for k in settings if any(s in k.lower() for s in
                                         ("key", "secret", "token", "password"))]
    record("F-AI-01", "ai", "anonymous", "GET", "/api/ai/settings", 200, r,
           f"secret-like keys={leaked}")
    r = client.put("/api/ai/settings", headers=hdr("teacher1"),
                   json={"ai_mode": "local_only"})
    record("F-AI-02", "rbac", "teacher", "PUT", "/api/ai/settings", 403, r,
           "non-admin cannot change AI settings")
    r = client.put("/api/ai/settings", headers=hdr("admin1"),
                   json={"ai_mode": "local_only", "cloud_fallback_enabled": True})
    body = r.json() if r.status_code == 200 else {}
    record("F-AI-03", "ai", "admin", "PUT", "/api/ai/settings", 200, r,
           f"local_only={body.get('local_only')} cloud_enabled={body.get('cloud_fallback_enabled')} "
           f"(must be False)")
    r = client.put("/api/ai/settings", headers=hdr("admin1"), json={"rag_top_k": 999})
    record("F-AI-04", "ai", "admin", "PUT", "/api/ai/settings", 422, r,
           "out-of-range rag_top_k rejected")
    r = client.put("/api/ai/settings", headers=hdr("admin1"),
                   json={"ai_mode": "local_first", "cloud_fallback_enabled": False})
    record("F-AI-05", "ai", "admin", "PUT", "/api/ai/settings", 200, r,
           "restore local_first")
    for path in ["/api/ai/providers", "/api/ai/rag/status", "/api/ai/health",
                 "/api/ai/hardware", "/api/ai/model/status"]:
        r = client.get(path)
        record(f"F-AI-{path.rsplit('/',1)[-1]}", "ai", "anonymous", "GET", path, 200, r,
               "ai status endpoint")

    # ---- Math (no-LLM verticals) -----------------------------------------
    r = client.get("/api/math/config")
    record("F-MATH-01", "math", "anonymous", "GET", "/api/math/config", 200, r,
           "math config")
    r = client.post("/api/math/verify", json={"question": "Tính 2+2", "final_answer": "4"})
    record("F-MATH-02", "math", "anonymous", "POST", "/api/math/verify", 200, r,
           f"verify 2+2=4 -> {r.json().get('status') if r.status_code==200 else 'n/a'}")
    r = client.post("/api/math/verify", json={"question": "Giải x^2-5x+6=0",
                                              "final_answer": "x=99"})
    record("F-MATH-03", "math", "anonymous", "POST", "/api/math/verify", 200, r,
           f"verify wrong root -> {r.json().get('status') if r.status_code==200 else 'n/a'}")
    r = client.post("/api/math/solve", json={
        "question": "Tính 2+2", "no_llm": True, "use_rag": False, "use_cache": False,
        "max_tokens": 64})
    record("F-MATH-04", "math", "anonymous", "POST", "/api/math/solve", 200, r,
           f"no_llm solve -> provider={r.json().get('provider') if r.status_code==200 else 'n/a'} "
           f"answer={str(r.json().get('final_answer'))[:40] if r.status_code==200 else ''}",
           note="no_llm path should not call the model")
    r = client.post("/api/math/solve", json={"question": ""})
    record("F-MATH-05", "math", "anonymous", "POST", "/api/math/solve", 422, r,
           "empty question rejected")

    # ---- Token / account security ----------------------------------------
    expired = security.create_access_token({"sub": "student1"},
                                           expires_delta=timedelta(minutes=-5))
    r = client.get("/api/user/me", headers={"Authorization": f"Bearer {expired}"})
    record("SEC-JWT-01", "security", "student", "GET", "/api/user/me", 401, r,
           "expired JWT rejected")
    tampered = tokens["student1"][:-4] + "AAAA"
    r = client.get("/api/user/me", headers={"Authorization": f"Bearer {tampered}"})
    record("SEC-JWT-02", "security", "student", "GET", "/api/user/me", 401, r,
           "tampered JWT rejected")
    r = client.get("/api/user/me", headers={"Authorization": "Bearer not-a-jwt"})
    record("SEC-JWT-03", "security", "anonymous", "GET", "/api/user/me", 401, r,
           "malformed bearer rejected")

    # role escalation at registration: a self-registered "admin" must not gain
    # admin-only AI settings access.
    r = register("evil_admin", role="admin")
    evil_token = tokens.get("evil_admin")
    if evil_token:
        r2 = client.put("/api/ai/settings", headers={"Authorization": f"Bearer {evil_token}"},
                        json={"ai_mode": "local_only"})
        expected = 403
        record("SEC-ROLE-01", "security", "evil_admin", "PUT", "/api/ai/settings", expected, r2,
               "self-registered role=admin must not change AI settings", severity="HIGH")
        r3 = client.get("/api/admin/stats", headers={"Authorization": f"Bearer {evil_token}"})
        record("SEC-ROLE-02", "security", "evil_admin", "GET", "/api/admin/stats", 403, r3,
               "self-registered role=admin must not access admin API", severity="HIGH")
    else:
        record("SEC-ROLE-01", "security", "anonymous", "POST", "/api/auth/register", 200, r,
               "registration response", severity="HIGH")

    # deactivated account must not keep working with an existing token
    register("inactive_user", role="student")
    iid = uid("inactive_user")
    inactive_token = tokens["inactive_user"]
    client.post(f"/api/admin/users/{iid}/toggle-active", headers=hdr("admin1"))
    r = client.get("/api/user/me", headers={"Authorization": f"Bearer {inactive_token}"})
    record("SEC-ACTIVE-01", "security", "inactive", "GET", "/api/user/me", 401, r,
           "deactivated account token rejected", severity="HIGH")

    # SQL injection attempts must not bypass auth
    r = client.post("/api/auth/login",
                    json={"username": "' OR 1=1--", "password": "x"})
    record("SEC-SQLI-01", "security", "anonymous", "POST", "/api/auth/login", 401, r,
           "SQLi login rejected")
    r = client.get("/api/admin/users?q=%27%20OR%201%3D1--", headers=hdr("admin1"))
    record("SEC-SQLI-02", "security", "admin", "GET", "/api/admin/users?q=", 200, r,
           "SQLi in admin filter does not error")

    # password/hash exposure
    r = client.get("/api/user/me", headers=hdr("student1"))
    body = r.json() if r.status_code == 200 else {}
    record("SEC-HASH-01", "security", "student", "GET", "/api/user/me", 200, r,
           "no hashed_password in profile" if "hashed_password" not in body else "HASH LEAKED",
           severity="HIGH" if "hashed_password" in body else "")
    r = client.get("/api/admin/users", headers=hdr("admin1"))
    body = r.json() if r.status_code == 200 else []
    leaked = bool(body) and any("hashed_password" in u for u in body)
    record("SEC-HASH-02", "security", "admin", "GET", "/api/admin/users", 200, r,
           "no hashed_password in admin user list" if not leaked else "HASH LEAKED",
           severity="HIGH" if leaked else "")

    hashes = [u.hashed_password for u in setup_db.query(User).all()]
    bad = [h for h in hashes if not (h.startswith("$2a$") or h.startswith("$2b$"))]
    record("SEC-HASH-03", "security", "system", "DB", "users.hashed_password", 0, None,
           f"{len(bad)} non-bcrypt hashes of {len(hashes)}")
    cases[-1]["actual"] = len(bad)
    cases[-1]["status"] = "PASS" if not bad else "FAIL"


# ---------------------------------------------------------------------------
# Auth matrix over every app route
# ---------------------------------------------------------------------------
UNSAFE_MATRIX = {
    ("POST", "/api/ai/model/start"), ("POST", "/api/ai/model/stop"),
    ("POST", "/api/ai/solve"), ("POST", "/api/ai/feedback"),
    ("POST", "/api/math/solve"), ("POST", "/api/math/solve/stream"),
    ("POST", "/api/math/explain"), ("POST", "/api/math/figure"),
    ("POST", "/api/vision/extract"), ("POST", "/api/error-detection/check"),
    ("POST", "/api/practice/generate"), ("POST", "/api/practice/grade"),
    ("POST", "/api/practice/attempts"), ("POST", "/api/gamification/award-xp"),
    ("POST", "/api/auth/register"), ("POST", "/api/auth/login"),
    ("POST", "/api/auth/guest"), ("POST", "/api/auth/forgot-password"),
    ("POST", "/api/auth/reset-password"),
}
UNSAFE_PREFIX = (
    "/api/chat/sessions/",  # solve sub-path only but guard returns 404 first
)


def load_routes():
    data = json.loads(INVENTORY.read_text(encoding="utf-8"))
    routes = data.get("routes") or data.get("api_routes") or []
    if not routes:
        # inventory schema fallback: list of dicts with method/path
        routes = data if isinstance(data, list) else []
    return routes


def classify(deps):
    text = " ".join(str(d) for d in deps)
    if "_require_admin" in text:
        return "admin", True
    if "require_teacher" in text:
        return "teacher", True
    if "require_parent" in text:
        return "parent", True
    if "get_current_user" in text and "get_current_user_optional" not in text:
        return "authenticated", True
    return "public", False


def build_matrix():
    routes = load_routes()
    if not routes:
        # derive from OpenAPI if inventory shape differs
        spec = app.openapi()
        for path, methods in spec.get("paths", {}).items():
            for method in methods:
                if method.lower() in {"get", "post", "put", "patch", "delete"}:
                    routes.append({"method": method.upper(), "path": path,
                                   "dependencies": []})
    seen = set()
    for route in routes:
        path = route.get("path")
        if not path or not (path.startswith("/api") or path == "/health"):
            continue
        if path in {"/docs", "/redoc", "/openapi.json", "/docs/oauth2-redirect"}:
            continue
        deps = route.get("dependencies") or []
        raw_methods = route.get("methods")
        if not raw_methods:
            raw_methods = str(route.get("method", "GET")).split(",")
        if isinstance(raw_methods, str):
            raw_methods = raw_methods.split(",")
        for method in raw_methods:
            method = str(method).strip().upper()
            if not method or (method, path) in seen:
                continue
            seen.add((method, path))
            min_role, protected = classify(deps)
            url = "/".join(
                "999999" if part.startswith("{") else part
                for part in path.split("/")
            )
            unsafe = (method, path) in UNSAFE_MATRIX or method not in {"GET", "DELETE"}
            row = {"method": method, "path": path, "min_role": min_role,
                   "protected": protected, "unsafe": unsafe, "url": url}
            matrix_rows.append(row)

    # no-token check (safe: guard rejects before handler for protected routes)
    for row in matrix_rows:
        if row["unsafe"] and not row["protected"]:
            row["anonymous_status"] = "SKIP"
            continue
        try:
            r = client.request(row["method"], row["url"])
            row["anonymous_status"] = r.status_code
        except Exception as exc:  # noqa: BLE001
            row["anonymous_status"] = f"ERR:{type(exc).__name__}"

    # wrong-role checks (only for protected routes; guard rejects first)
    role_for_check = {"admin": "student1", "teacher": "parent1",
                      "parent": "teacher1", "authenticated": "student1"}
    for row in matrix_rows:
        if not row["protected"]:
            row["wrong_role_status"] = "SKIP"
            continue
        actor = role_for_check.get(row["min_role"], "student1")
        if row["unsafe"]:
            # Calling a protected side-effecting route with the wrong role is
            # safe because the dependency guard raises 403 before the handler.
            pass
        try:
            r = client.request(row["method"], row["url"], headers=hdr(actor))
            row["wrong_role_status"] = r.status_code
            row["wrong_role_actor"] = actor
        except Exception as exc:  # noqa: BLE001
            row["wrong_role_status"] = f"ERR:{type(exc).__name__}"

    # authorised access: GET/DELETE only, and never model start/stop
    for row in matrix_rows:
        if row["unsafe"]:
            row["authorised_status"] = "SKIP"
            continue
        actor = {"admin": "admin1", "teacher": "teacher1",
                 "parent": "parent1", "authenticated": "student1",
                 "public": "student1"}[row["min_role"]]
        try:
            r = client.request(row["method"], row["url"], headers=hdr(actor))
            row["authorised_status"] = r.status_code
            row["authorised_actor"] = actor
        except Exception as exc:  # noqa: BLE001
            row["authorised_status"] = f"ERR:{type(exc).__name__}"

    # assertions
    for row in matrix_rows:
        problems = []
        if row["protected"]:
            if row["anonymous_status"] != 401:
                problems.append(f"anonymous={row['anonymous_status']} (expected 401)")
            if row["min_role"] in {"admin", "teacher", "parent"} and \
                    row.get("wrong_role_status") not in (403, 401):
                problems.append(f"wrong_role={row.get('wrong_role_status')} (expected 403)")
        row["matrix_status"] = "PASS" if not problems else "FAIL"
        row["matrix_detail"] = "; ".join(problems)


def write_matrix_csv():
    fields = ["method", "path", "min_role", "protected", "unsafe",
              "anonymous_status", "wrong_role_actor", "wrong_role_status",
              "authorised_actor", "authorised_status", "matrix_status", "matrix_detail"]
    with MATRIX_CSV.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        for row in matrix_rows:
            writer.writerow(row)


def db_checks():
    # table inventory
    from sqlalchemy import inspect
    inspector = inspect(engine)
    tables = sorted(inspector.get_table_names())
    counts = {}
    with engine.connect() as conn:
        for table in tables:
            try:
                counts[table] = int(conn.exec_driver_sql(
                    f"SELECT COUNT(*) FROM {table}"
                ).scalar())
            except Exception:
                counts[table] = None
        fk_on = conn.exec_driver_sql("PRAGMA foreign_keys").scalar()
    info = {"tables": tables, "table_count": len(tables), "counts": counts,
            "foreign_keys_pragma": fk_on}
    return info


def _restore_settings():
    try:
        if _SETTINGS_BACKUP is None:
            if SETTINGS_FILE.exists():
                SETTINGS_FILE.unlink()
        else:
            SETTINGS_FILE.parent.mkdir(parents=True, exist_ok=True)
            SETTINGS_FILE.write_text(_SETTINGS_BACKUP, encoding="utf-8")
    except OSError:
        pass


def main():
    db_info = {}
    try:
        seed_content()
        run_functional()
        build_matrix()
        write_matrix_csv()
        db_info = db_checks()
    finally:
        _restore_settings()

    functional = [c for c in cases if c["category"] != "matrix"]
    passed = sum(1 for c in functional if c["status"] == "PASS")
    failed = [c for c in functional if c["status"] == "FAIL"]
    matrix_pass = sum(1 for r in matrix_rows if r["matrix_status"] == "PASS")
    matrix_fail = [r for r in matrix_rows if r["matrix_status"] == "FAIL"]
    covered = sum(1 for r in matrix_rows if r["anonymous_status"] != "SKIP")

    summary = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "functional_cases": len(functional),
        "functional_pass": passed,
        "functional_fail": len(failed),
        "matrix_routes": len(matrix_rows),
        "matrix_pass": matrix_pass,
        "matrix_fail": len(matrix_fail),
        "matrix_covered": covered,
        "db": db_info,
        "failures": [
            {k: c[k] for k in ("case_id", "category", "actor", "method", "path",
                               "expected", "actual", "detail", "severity")}
            for c in failed
        ],
        "matrix_failures": [
            {k: r[k] for k in ("method", "path", "min_role", "anonymous_status",
                               "wrong_role_status", "matrix_detail")}
            for r in matrix_fail
        ],
    }
    payload = {"summary": summary, "cases": cases, "matrix": matrix_rows}
    JSON_OUT.write_text(json.dumps(payload, indent=2, ensure_ascii=False, default=str),
                        encoding="utf-8")
    print("\n=== SUMMARY ===")
    print(json.dumps({k: v for k, v in summary.items()
                      if k not in {"failures", "matrix_failures", "db"}},
                     ensure_ascii=False, indent=2))
    print("DB:", json.dumps({k: db_info[k] for k in ("table_count", "foreign_keys_pragma")},
                            ensure_ascii=False))
    print("FAILURES:", len(failed), "MATRIX_FAILURES:", len(matrix_fail))


if __name__ == "__main__":
    main()
