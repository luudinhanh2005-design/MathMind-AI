"""Models cho luồng Teacher: lớp học, bài tập, submission, tin nhắn."""

from __future__ import annotations

from datetime import datetime

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.database import Base
from app.models.user import User


class TeacherClass(Base):
    """Lớp học do giáo viên tạo."""

    __tablename__ = "teacher_classes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    teacher_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    grade: Mapped[int] = mapped_column(Integer, default=6, nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    teacher: Mapped["User"] = relationship("User")
    members: Mapped[list["TeacherClassMember"]] = relationship(back_populates="klass", cascade="all, delete-orphan")
    assignments: Mapped[list["TeacherAssignment"]] = relationship(back_populates="klass", cascade="all, delete-orphan")


class TeacherClassMember(Base):
    """Học sinh trong lớp."""

    __tablename__ = "teacher_class_members"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    klass_id: Mapped[int] = mapped_column(ForeignKey("teacher_classes.id"), index=True, nullable=False)
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True, nullable=False)
    joined_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    klass: Mapped["TeacherClass"] = relationship("TeacherClass", back_populates="members")
    student: Mapped[User] = relationship("User")


class TeacherAssignment(Base):
    """Bài tập do giáo viên giao cho lớp."""

    __tablename__ = "teacher_assignments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    klass_id: Mapped[int] = mapped_column(ForeignKey("teacher_classes.id"), index=True, nullable=False)
    teacher_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    content_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    due_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    klass: Mapped[TeacherClass] = relationship("TeacherClass", back_populates="assignments")


class TeacherSubmission(Base):
    """Bài làm + điểm giáo viên chấm."""

    __tablename__ = "teacher_submissions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    assignment_id: Mapped[int] = mapped_column(ForeignKey("teacher_assignments.id"), index=True, nullable=False)
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True, nullable=False)
    teacher_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True, nullable=True)
    answers_json: Mapped[str] = mapped_column(Text, nullable=False, default="{}")
    status: Mapped[str] = mapped_column(String(20), default="submitted", nullable=False)  # pending | graded
    score: Mapped[float] = mapped_column(Float, nullable=True)
    feedback_json: Mapped[str] = mapped_column(Text, nullable=True)
    submitted_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)
    graded_at: Mapped[datetime] = mapped_column(DateTime, nullable=True)

    assignment: Mapped[TeacherAssignment] = relationship("TeacherAssignment")


class TeacherMessage(Base):
    """Tin giáo viên → học sinh."""

    __tablename__ = "teacher_messages"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    teacher_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True, nullable=False)
    student_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True, nullable=False)
    assignment_id: Mapped[int | None] = mapped_column(ForeignKey("teacher_assignments.id"), nullable=True)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    assignment: Mapped[TeacherAssignment] = relationship("TeacherAssignment")
