"""SQLAlchemy database session and base."""

from __future__ import annotations

from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker

from app.core.config import DATABASE_URL

engine = create_engine(
    DATABASE_URL,
    connect_args={"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {},
)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """Tạo tất cả bảng từ models."""
    import app.models  # noqa: F401 - import để đăng ký models vào Base.metadata
    Base.metadata.create_all(bind=engine)
    _ensure_practice_columns()
    _ensure_course_columns()
    _ensure_user_columns()


# Cột thêm sau (DB cũ đã có dữ liệu) -> ALTER TABLE idempotent thay vì xoá bảng.
_PRACTICE_COLUMNS = {
    "question_type": "VARCHAR(30)",
    "options_json": "TEXT",
    "score": "FLOAT",
    "time_spent_ms": "INTEGER",
    "session_id": "VARCHAR(64)",
    "question_hash": "VARCHAR(64)",
    "verified": "BOOLEAN",
    "source": "VARCHAR(32)",
}


def _ensure_practice_columns() -> None:
    """Bổ sung cột mới cho bảng practice_attempts trên DB SQLite cũ."""
    if not DATABASE_URL.startswith("sqlite"):
        return
    with engine.begin() as connection:
        rows = connection.exec_driver_sql("PRAGMA table_info(practice_attempts)").fetchall()
        if not rows:
            return
        existing = {row[1] for row in rows}
        for name, ddl in _PRACTICE_COLUMNS.items():
            if name not in existing:
                connection.exec_driver_sql(
                    f"ALTER TABLE practice_attempts ADD COLUMN {name} {ddl}"
                )
        connection.exec_driver_sql(
            "CREATE INDEX IF NOT EXISTS ix_practice_attempts_session_id "
            "ON practice_attempts (session_id)"
        )
        connection.exec_driver_sql(
            "CREATE INDEX IF NOT EXISTS ix_practice_attempts_question_hash "
            "ON practice_attempts (question_hash)"
        )


_USER_COLUMNS = {
    "role": "VARCHAR(20) DEFAULT 'student'",
}


def _ensure_user_columns() -> None:
    """Bổ sung cột `role` cho bảng users trên DB SQLite cũ (idempotent)."""
    if not DATABASE_URL.startswith("sqlite"):
        return
    with engine.begin() as connection:
        rows = connection.exec_driver_sql("PRAGMA table_info(users)").fetchall()
        if not rows:
            return
        existing = {row[1] for row in rows}
        if "role" not in existing:
            connection.exec_driver_sql("ALTER TABLE users ADD COLUMN role VARCHAR(20) DEFAULT 'student'")


_COURSE_COLUMNS = {
    "courses": {
        "slug": "VARCHAR(120)",
        "grade": "INTEGER",
        "stage": "VARCHAR(20)",
        "order_index": "INTEGER DEFAULT 0",
    },
    "chapters": {
        "slug": "VARCHAR(140)",
    },
    "lessons": {
        "slug": "VARCHAR(160)",
        "summary": "TEXT",
        "objectives_json": "TEXT",
        "formulas_json": "TEXT",
        "examples_json": "TEXT",
        "practice_json": "TEXT",
        "estimated_minutes": "INTEGER",
    },
    "formulas": {
        "slug": "VARCHAR(160)",
        "grade": "INTEGER",
        "stage": "VARCHAR(20)",
        "variables_json": "TEXT",
        "tags_json": "TEXT",
        "lesson_slug": "VARCHAR(160)",
        "order_index": "INTEGER DEFAULT 0",
        "is_published": "BOOLEAN DEFAULT 1",
    },
}


def _ensure_course_columns() -> None:
    """Bổ sung cột mới cho bảng khóa học trên DB SQLite cũ (idempotent)."""
    if not DATABASE_URL.startswith("sqlite"):
        return
    with engine.begin() as connection:
        for table, columns in _COURSE_COLUMNS.items():
            rows = connection.exec_driver_sql(f"PRAGMA table_info({table})").fetchall()
            if not rows:
                continue
            existing = {row[1] for row in rows}
            for name, ddl in columns.items():
                if name not in existing:
                    connection.exec_driver_sql(
                        f"ALTER TABLE {table} ADD COLUMN {name} {ddl}"
                    )
        connection.exec_driver_sql(
            "CREATE INDEX IF NOT EXISTS ix_courses_slug ON courses (slug)"
        )
        connection.exec_driver_sql(
            "CREATE INDEX IF NOT EXISTS ix_formulas_slug ON formulas (slug)"
        )

