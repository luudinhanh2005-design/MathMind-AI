"""API routes cho luồng Teacher: quản lý lớp, bài tập, chấm bài, nhắn tin."""

from __future__ import annotations

import json
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.security import get_current_user, get_db, get_user_by_email, get_user_by_username
from app.models.teacher import TeacherAssignment, TeacherClass, TeacherClassMember, TeacherMessage, TeacherSubmission
from app.models.user import User
from app.schemas.teacher import (
    TeacherAssignmentCreate,
    TeacherAssignmentOut,
    TeacherClassCreate,
    TeacherClassMemberAdd,
    TeacherClassOut,
    TeacherMessageCreate,
    TeacherMessageOut,
    TeacherSubmissionGradeIn,
    TeacherSubmissionOut,
)

router = APIRouter()


def require_teacher(current_user: User = Depends(get_current_user)) -> User:
    """Guard cho teacher: cho phép teacher hoặc admin (is_superuser)."""
    if not current_user.is_superuser and (current_user.role or "student") != "teacher":
        raise HTTPException(status_code=403, detail="Chỉ giáo viên (hoặc admin) mới thực hiện thao tác này")
    return current_user


# ---------------------------------------------------------------------------
# Lớp học
# ---------------------------------------------------------------------------
@router.post("/classes", response_model=TeacherClassOut, tags=["teacher"])
def create_class(
    klass_in: TeacherClassCreate,
    current_user: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    """Tạo lớp mới cho giáo viên."""
    klass = TeacherClass(
        teacher_id=current_user.id,
        name=klass_in.name,
        grade=klass_in.grade or 6,
        description=klass_in.description,
    )
    db.add(klass)
    db.commit()
    db.refresh(klass)
    return TeacherClassOut(
        id=klass.id,
        teacher_id=klass.teacher_id,
        name=klass.name,
        grade=klass.grade,
        description=klass.description,
        created_at=klass.created_at,
        student_ids=[m.student_id for m in klass.members],
    )


@router.get("/classes", response_model=list[TeacherClassOut], tags=["teacher"])
def list_classes(
    current_user: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    """Danh sách lớp do giáo viên hiện tại tạo."""
    classes = (
        db.query(TeacherClass)
        .filter(TeacherClass.teacher_id == current_user.id)
        .order_by(TeacherClass.created_at.desc())
        .all()
    )
    result = []
    for klass in classes:
        student_ids = [m.student_id for m in klass.members]
        result.append(
            TeacherClassOut(
                id=klass.id,
                teacher_id=klass.teacher_id,
                name=klass.name,
                grade=klass.grade,
                description=klass.description,
                created_at=klass.created_at,
                student_ids=student_ids,
            )
        )
    return result


@router.get("/classes/{klass_id}/members", response_model=list[int], tags=["teacher"])
def list_members(
    klass_id: int,
    current_user: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    """Danh sách học sinh (user id) trong lớp."""
    klass = db.query(TeacherClass).filter(TeacherClass.id == klass_id).first()
    if not klass:
        raise HTTPException(status_code=404, detail="Không tìm thấy lớp")
    return [m.student_id for m in klass.members]


@router.post("/classes/{klass_id}/members", status_code=201, tags=["teacher"])
def add_member(
    klass_id: int,
    payload: TeacherClassMemberAdd,
    current_user: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    """Thêm học sinh vào lớp theo username (hoặc email)."""
    klass = db.query(TeacherClass).filter(TeacherClass.id == klass_id).first()
    if not klass:
        raise HTTPException(status_code=404, detail="Không tìm thấy lớp")
    student = get_user_by_username(db, payload.username)
    if student is None:
        student = get_user_by_email(db, payload.username)
    if not student:
        raise HTTPException(status_code=404, detail="Không tìm thấy học sinh")
    if not student.is_active:
        raise HTTPException(status_code=400, detail="Học sinh đã bị khóa tài khoản")
    existing = db.query(TeacherClassMember).filter(
        TeacherClassMember.klass_id == klass_id,
        TeacherClassMember.student_id == student.id,
    ).first()
    if existing:
        raise HTTPException(status_code=400, detail="Học sinh đã thuộc lớp này")
    member = TeacherClassMember(klass_id=klass_id, student_id=student.id)
    db.add(member)
    db.commit()
    return {"class_id": klass_id, "student_id": student.id, "username": student.username}


# ---------------------------------------------------------------------------
# Bài tập
# ---------------------------------------------------------------------------
@router.post("/classes/{klass_id}/assignments", response_model=TeacherAssignmentOut, tags=["teacher"])
def create_assignment(
    klass_id: int,
    payload: TeacherAssignmentCreate,
    current_user: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    """Tạo bài tập cho lớp (snapshot nội dung JSON + deadline)."""
    klass = db.query(TeacherClass).filter(TeacherClass.id == klass_id).first()
    if not klass:
        raise HTTPException(status_code=404, detail="Không tìm thấy lớp")
    if klass.teacher_id != current_user.id:
        raise HTTPException(status_code=403, detail="Lớp này thuộc giáo viên khác")
    assignment = TeacherAssignment(
        klass_id=klass.id,
        teacher_id=current_user.id,
        title=payload.title,
        content_json=payload.content_json or "{}",
        due_at=payload.due_at,
    )
    db.add(assignment)
    db.commit()
    db.refresh(assignment)
    return TeacherAssignmentOut(
        id=assignment.id,
        klass_id=assignment.klass_id,
        teacher_id=assignment.teacher_id,
        title=assignment.title,
        content_json=assignment.content_json,
        due_at=assignment.due_at,
        created_at=assignment.created_at,
    )


@router.get("/classes/{klass_id}/assignments", response_model=list[TeacherAssignmentOut], tags=["teacher"])
def list_assignments(
    klass_id: int,
    current_user: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    """Danh sách bài tập của lớp."""
    klass = db.query(TeacherClass).filter(TeacherClass.id == klass_id).first()
    if not klass:
        raise HTTPException(status_code=404, detail="Không tìm thấy lớp")
    assignments = (
        db.query(TeacherAssignment)
        .filter(TeacherAssignment.klass_id == klass_id)
        .order_by(TeacherAssignment.created_at.desc())
        .all()
    )
    return [
        TeacherAssignmentOut(
            id=a.id,
            klass_id=a.klass_id,
            teacher_id=a.teacher_id,
            title=a.title,
            content_json=a.content_json,
            due_at=a.due_at,
            created_at=a.created_at,
        )
        for a in assignments
    ]


# ---------------------------------------------------------------------------
# Submission + chấm điểm
# ---------------------------------------------------------------------------
@router.get("/classes/{klass_id}/submissions", response_model=list[TeacherSubmissionOut], tags=["teacher"])
def list_submissions(
    klass_id: int,
    assignment_id: int | None = None,
    student_id: int | None = None,
    current_user: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    """Danh sách submission của lớp; lọc theo assignment và/hoặc học sinh."""
    klass = db.query(TeacherClass).filter(TeacherClass.id == klass_id).first()
    if not klass:
        raise HTTPException(status_code=404, detail="Không tìm thấy lớp")
    query = db.query(TeacherSubmission).join(
        TeacherAssignment, TeacherSubmission.assignment_id == TeacherAssignment.id
    ).filter(TeacherAssignment.klass_id == klass_id)
    if assignment_id is not None:
        query = query.filter(TeacherSubmission.assignment_id == assignment_id)
    if student_id is not None:
        query = query.filter(TeacherSubmission.student_id == student_id)
    submissions = query.order_by(TeacherSubmission.submitted_at.desc()).all()
    return [
        TeacherSubmissionOut(
            id=s.id,
            assignment_id=s.assignment_id,
            student_id=s.student_id,
            teacher_id=s.teacher_id,
            answers_json=s.answers_json,
            status=s.status,
            score=s.score,
            feedback_json=s.feedback_json,
            submitted_at=s.submitted_at,
            graded_at=s.graded_at,
        )
        for s in submissions
    ]


@router.post("/submissions/{submission_id}/grade", response_model=TeacherSubmissionOut, tags=["teacher"])
def grade_submission(
    submission_id: int,
    payload: TeacherSubmissionGradeIn,
    current_user: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    """Chấm bài: ghi score + feedback, đánh dấu đã chấm."""
    submission = db.query(TeacherSubmission).filter(TeacherSubmission.id == submission_id).first()
    if not submission:
        raise HTTPException(status_code=404, detail="Không tìm thấy submission")
    submission.status = "graded"
    submission.score = float(payload.score)
    submission.feedback_json = json.dumps(
        {"score": payload.score, "feedback": payload.feedback, "graded_by": current_user.id, "graded_at": datetime.utcnow().isoformat()},
        ensure_ascii=False,
    )
    submission.graded_at = datetime.utcnow()
    db.commit()
    db.refresh(submission)
    return TeacherSubmissionOut(
        id=submission.id,
        assignment_id=submission.assignment_id,
        student_id=submission.student_id,
        teacher_id=submission.teacher_id,
        answers_json=submission.answers_json,
        status=submission.status,
        score=submission.score,
        feedback_json=submission.feedback_json,
        submitted_at=submission.submitted_at,
        graded_at=submission.graded_at,
    )


# ---------------------------------------------------------------------------
# Tin nhắn teacher → student
# ---------------------------------------------------------------------------
@router.post("/messages", response_model=TeacherMessageOut, tags=["teacher"])
def send_message(
    payload: TeacherMessageCreate,
    current_user: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    """Gửi tin nhắn cho học sinh trong lớp."""
    message = TeacherMessage(
        teacher_id=current_user.id,
        student_id=payload.student_id,
        assignment_id=payload.assignment_id,
        content=payload.content,
    )
    db.add(message)
    db.commit()
    db.refresh(message)
    return TeacherMessageOut(
        id=message.id,
        teacher_id=message.teacher_id,
        student_id=message.student_id,
        assignment_id=message.assignment_id,
        content=message.content,
        created_at=message.created_at,
    )
