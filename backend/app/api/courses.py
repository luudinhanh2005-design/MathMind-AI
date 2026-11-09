"""API routes for courses and formula library."""

from __future__ import annotations

from typing import List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.core.security import get_db
from app.models.course import Course, Chapter, Lesson, Formula

router = APIRouter()


@router.get("/", tags=["courses"])
def list_courses(db=Depends(get_db)):
    return [
        {
            "id": c.id,
            "title": c.title,
            "description": c.description,
            "subject": c.subject,
            "level": c.level,
        }
        for c in db.query(Course).filter(Course.is_published == True).all()
    ]


@router.get("/{course_id}", tags=["courses"])
def get_course(course_id: int, db=Depends(get_db)):
    course = db.query(Course).filter(Course.id == course_id).first()
    if not course:
        raise HTTPException(status_code=404, detail="Không tìm thấy khóa học")
    return {
        "id": course.id,
        "title": course.title,
        "description": course.description,
        "subject": course.subject,
        "level": course.level,
        "chapters": [
            {
                "id": ch.id,
                "title": ch.title,
                "order_index": ch.order_index,
                "lessons": [
                    {
                        "id": l.id,
                        "title": l.title,
                        "order_index": l.order_index,
                    }
                    for l in ch.lessons
                ],
            }
            for ch in course.chapters
        ],
    }


@router.get("/lessons/{lesson_id}", tags=["courses"])
def get_lesson(lesson_id: int, db=Depends(get_db)):
    lesson = db.query(Lesson).filter(Lesson.id == lesson_id).first()
    if not lesson:
        raise HTTPException(status_code=404, detail="Không tìm thấy bài học")
    return {
        "id": lesson.id,
        "title": lesson.title,
        "content": lesson.content,
        "chapter_id": lesson.chapter_id,
    }


@router.get("/formulas/list", tags=["courses"])
def list_formulas(db=Depends(get_db)):
    return [
        {
            "id": f.id,
            "name": f.name,
            "latex": f.latex,
            "category": f.category,
            "description": f.description,
        }
        for f in db.query(Formula).all()
    ]
