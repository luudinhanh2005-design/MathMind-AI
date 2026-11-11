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
