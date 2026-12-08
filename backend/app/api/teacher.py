"""API routes cho luồng Teacher: quản lý lớp, bài tập, chấm bài, nhắn tin."""

from __future__ import annotations

import json
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.security import get_current_user, get_db, get_user_by_email, get_user_by_username
from app.models.parent import ParentMessage
from app.models.teacher import TeacherAssignment, TeacherClass, TeacherClassMember, TeacherMessage, TeacherSubmission
from app.models.user import User
from app.schemas.teacher import (
    TeacherAssignmentCreate,
    TeacherAssignmentOut,
    TeacherAssignmentUpdate,
    TeacherClassCreate,
    TeacherClassMemberAdd,
    TeacherClassMemberOut,
    TeacherClassOut,
    TeacherClassUpdate,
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


def _get_klass(db: Session, klass_id: int, current_user: User) -> TeacherClass:
    """Lấy lớp và kiểm tra quyền sở hữu (admin được xem mọi lớp)."""
    klass = db.query(TeacherClass).filter(TeacherClass.id == klass_id).first()
    if not klass:
        raise HTTPException(status_code=404, detail="Không tìm thấy lớp")
    if not current_user.is_superuser and klass.teacher_id != current_user.id:
        raise HTTPException(status_code=403, detail="Lớp này thuộc giáo viên khác")
    return klass


def _class_out(klass: TeacherClass) -> TeacherClassOut:
    return TeacherClassOut(
        id=klass.id,
        teacher_id=klass.teacher_id,
        name=klass.name,
        grade=klass.grade,
        description=klass.description,
        created_at=klass.created_at,
        student_ids=[m.student_id for m in klass.members],
    )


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
    return _class_out(klass)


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
    return [_class_out(klass) for klass in classes]


@router.get("/classes/{klass_id}", response_model=TeacherClassOut, tags=["teacher"])
def get_class(
    klass_id: int,
    current_user: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    """Chi tiết một lớp (kèm tên lớp cho trang quản lý)."""
    klass = _get_klass(db, klass_id, current_user)
    return _class_out(klass)


@router.api_route("/classes/{klass_id}", methods=["PUT", "PATCH"], response_model=TeacherClassOut, tags=["teacher"])
def update_class(
    klass_id: int,
    payload: TeacherClassUpdate,
    current_user: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    """Cập nhật tên/khối/mô tả lớp. Chỉ field gửi lên mới thay đổi."""
    klass = _get_klass(db, klass_id, current_user)
    data = payload.model_dump(exclude_unset=True)
    if "name" in data and data["name"] is not None:
        name = str(data["name"]).strip()
        if not name:
            raise HTTPException(status_code=400, detail="Tên lớp không được để trống")
        klass.name = name
    if "grade" in data and data["grade"] is not None:
        grade = int(data["grade"])
        if grade < 1 or grade > 12:
            raise HTTPException(status_code=400, detail="Khối phải nằm trong khoảng 1-12")
        klass.grade = grade
    if "description" in data:
        klass.description = data["description"]
    db.commit()
    db.refresh(klass)
    return _class_out(klass)


@router.delete("/classes/{klass_id}", tags=["teacher"])
def delete_class(
    klass_id: int,
    current_user: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    """Xóa lớp kèm thành viên và bài tập (cascade)."""
    klass = _get_klass(db, klass_id, current_user)
    db.delete(klass)
    db.commit()
    return {"message": f"Đã xóa lớp {klass_id}", "id": klass_id}


@router.get("/classes/{klass_id}/members", response_model=list[int], tags=["teacher"])
def list_members(
    klass_id: int,
    current_user: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    """Danh sách học sinh (user id) trong lớp."""
    klass = _get_klass(db, klass_id, current_user)
    return [m.student_id for m in klass.members]


@router.get("/classes/{klass_id}/members/detail", response_model=list[TeacherClassMemberOut], tags=["teacher"])
def list_members_detail(
    klass_id: int,
    current_user: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    """Danh sách học sinh kèm username/họ tên để hiển thị trên UI."""
    klass = _get_klass(db, klass_id, current_user)
    result: list[TeacherClassMemberOut] = []
    for member in klass.members:
        student = db.query(User).filter(User.id == member.student_id).first()
        if not student:
            continue
        result.append(
            TeacherClassMemberOut(
                student_id=student.id,
                username=student.username,
                full_name=student.full_name,
                email=student.email,
                is_active=bool(student.is_active),
                joined_at=member.joined_at,
            )
        )
    return result


@router.post("/classes/{klass_id}/members", status_code=201, tags=["teacher"])
def add_member(
    klass_id: int,
    payload: TeacherClassMemberAdd,
    current_user: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    """Thêm học sinh vào lớp theo username (hoặc email)."""
    klass = _get_klass(db, klass_id, current_user)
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


@router.delete("/classes/{klass_id}/members/{student_id}", tags=["teacher"])
def remove_member(
    klass_id: int,
    student_id: int,
    current_user: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    """Xóa một học sinh khỏi lớp."""
    _get_klass(db, klass_id, current_user)
    member = (
        db.query(TeacherClassMember)
        .filter(
            TeacherClassMember.klass_id == klass_id,
            TeacherClassMember.student_id == student_id,
        )
        .first()
    )
    if not member:
        raise HTTPException(status_code=404, detail="Học sinh không thuộc lớp này")
    db.delete(member)
    db.commit()
    return {"message": "Đã xóa học sinh khỏi lớp", "class_id": klass_id, "student_id": student_id}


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
    klass = _get_klass(db, klass_id, current_user)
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
    klass = _get_klass(db, klass_id, current_user)
    assignments = (
        db.query(TeacherAssignment)
        .filter(TeacherAssignment.klass_id == klass.id)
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


def _get_assignment(db: Session, klass_id: int, assignment_id: int, current_user: User) -> TeacherAssignment:
    klass = _get_klass(db, klass_id, current_user)
    assignment = (
        db.query(TeacherAssignment)
        .filter(TeacherAssignment.id == assignment_id, TeacherAssignment.klass_id == klass.id)
        .first()
    )
    if not assignment:
        raise HTTPException(status_code=404, detail="Không tìm thấy bài tập")
    return assignment


@router.api_route(
    "/classes/{klass_id}/assignments/{assignment_id}",
    methods=["PUT", "PATCH"],
    response_model=TeacherAssignmentOut,
    tags=["teacher"],
)
def update_assignment(
    klass_id: int,
    assignment_id: int,
    payload: TeacherAssignmentUpdate,
    current_user: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    """Cập nhật bài tập, đặc biệt là hạn nộp (due_at)."""
    assignment = _get_assignment(db, klass_id, assignment_id, current_user)
    data = payload.model_dump(exclude_unset=True)
    if "title" in data and data["title"] is not None:
        title = str(data["title"]).strip()
        if not title:
            raise HTTPException(status_code=400, detail="Tiêu đề không được để trống")
        assignment.title = title
    if "content_json" in data and data["content_json"] is not None:
        assignment.content_json = data["content_json"] or "{}"
    if "due_at" in data:
        assignment.due_at = data["due_at"]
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


@router.delete("/classes/{klass_id}/assignments/{assignment_id}", tags=["teacher"])
def delete_assignment(
    klass_id: int,
    assignment_id: int,
    current_user: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    """Xóa bài tập (kèm submission nhờ quan hệ DB)."""
    assignment = _get_assignment(db, klass_id, assignment_id, current_user)
    # Xóa submission trước để tránh vi phạm khóa ngoại trên SQLite bật FK.
    db.query(TeacherSubmission).filter(TeacherSubmission.assignment_id == assignment.id).delete()
    db.query(TeacherMessage).filter(TeacherMessage.assignment_id == assignment.id).update(
        {TeacherMessage.assignment_id: None}
    )
    db.delete(assignment)
    db.commit()
    return {"message": "Đã xóa bài tập", "id": assignment_id}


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
    klass = _get_klass(db, klass_id, current_user)
    query = db.query(TeacherSubmission).join(
        TeacherAssignment, TeacherSubmission.assignment_id == TeacherAssignment.id
    ).filter(TeacherAssignment.klass_id == klass.id)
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
    assignment = db.query(TeacherAssignment).filter(TeacherAssignment.id == submission.assignment_id).first()
    if assignment:
        klass = db.query(TeacherClass).filter(TeacherClass.id == assignment.klass_id).first()
        if klass and not current_user.is_superuser and klass.teacher_id != current_user.id:
            raise HTTPException(status_code=403, detail="Bài làm thuộc lớp của giáo viên khác")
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


@router.get("/messages", response_model=list[TeacherMessageOut], tags=["teacher"])
def list_messages(
    student_id: int | None = None,
    current_user: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    """Danh sách tin nhắn giáo viên đã gửi (lọc theo học sinh nếu cần)."""
    query = db.query(TeacherMessage).filter(TeacherMessage.teacher_id == current_user.id)
    if student_id is not None:
        query = query.filter(TeacherMessage.student_id == student_id)
    messages = query.order_by(TeacherMessage.created_at.desc()).limit(200).all()
    return [
        TeacherMessageOut(
            id=m.id,
            teacher_id=m.teacher_id,
            student_id=m.student_id,
            assignment_id=m.assignment_id,
            content=m.content,
            created_at=m.created_at,
        )
        for m in messages
    ]


@router.get("/parent-messages", tags=["teacher"])
def list_parent_messages(
    student_id: int | None = None,
    current_user: User = Depends(require_teacher),
    db: Session = Depends(get_db),
):
    """Tin nhắn phụ huynh gửi cho giáo viên hiện tại (lọc theo học sinh)."""
    query = db.query(ParentMessage)
    if not current_user.is_superuser:
        query = query.filter(ParentMessage.teacher_id == current_user.id)
    if student_id is not None:
        query = query.filter(ParentMessage.student_id == student_id)
    rows = query.order_by(ParentMessage.created_at.desc()).limit(200).all()
    parent_ids = {row.parent_id for row in rows}
    parents = {
        user.id: user
        for user in db.query(User).filter(User.id.in_(parent_ids)).all()
    } if parent_ids else {}
    result = []
    for row in rows:
        parent = parents.get(row.parent_id)
        student = db.query(User).filter(User.id == row.student_id).first()
        result.append(
            {
                "id": row.id,
                "parent_id": row.parent_id,
                "parent_username": parent.username if parent else None,
                "parent_full_name": parent.full_name if parent else None,
                "student_id": row.student_id,
                "student_username": student.username if student else None,
                "subject": row.subject,
                "content": row.content,
                "created_at": row.created_at,
            }
        )
    return result
