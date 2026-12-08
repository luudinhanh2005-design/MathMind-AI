# PROJECT STRUCTURE AUDIT — MathMind-AI V2

> Audit ngày 2026-12-03, dựa trên code inspection (read-only) và inventory script.

## 1. Tổng quan

| Thành phần | Số lượng / Trạng thái |
|---|---|
| FastAPI routes (app + docs) | **104** (99 app + 5 docs) |
| Database tables | **20** |
| Frontend routes | **30** |
| Distinct frontend API paths | **35** |
| Backend test files | 34 |
| Backend tests (tổng) | **334** (đã chạy) |
| Frontend test files | 6 |
| Frontend tests | **40** (đã chạy) |

## 2. Phân loại routes theo module

- **auth**: register, login, guest, upgrade, forgot-password, reset-password, change-password (7)
- **user**: me, chat sessions/messages (6)
- **math**: config, solve, solve/stream, explain, verify, figure (6)
- **ai**: settings, model/{start,stop,status}, providers, rag/status, hardware, health, feedback, solve (10)
- **analytics**: overview, timeline, topics (3)
- **teacher**: classes, assignments, members, messages, submissions, grades (≈25)
- **parent**: children, messages, stats (≈6)
- **practice**: attempts, generate, grade, history, stats, topics (7)
- **admin**: users, classes, parent-links, sessions, stats, toggle-active, toggle-superuser, role (≈14)
- **monitoring**: system, hardware (2)
- **chat**: sessions, messages (5)
- **courses**: list, detail, lessons, formulas, complete (≈9)
- **gamification**: badges, leaderboard, me, award-xp (4)
- **error-detection**: check (1)
- **vision**: extract (1)

## 3. Cấu trúc source chính

```
D:\MathMind-AI
├── backend\app
│   ├── api\          (auth, user, math, ai, analytics, teacher, parent, practice, admin, monitoring, chat, courses, gamification, error_detection, vision, app, main)
│   ├── core\         (security, config, engine, ...)
│   ├── db\           (database, models/* -> 20 tables)
│   ├── schemas\      (math, user, teacher, parent, practice, ai, ...)
│   └── main.py       (app entry, 104 routes)
├── ai_engine\        (V2 orchestration)
│   ├── orchestration\ (graph, nodes, conditions, state)
│   ├── llm\          (llm_client, cloud_fallback, local_llm, router, ...)
│   ├── math_tools\   (engine, ...)
│   ├── verification\ (answer_evaluator, verifier, ...)
│   ├── rag\          (retrieval hybrid FAISS+BM25+RRF, reranker, bm25)
│   ├── settings.py   (WRITABLE_SETTINGS, update_runtime_settings, local_only guard)
│   └── ...
├── rag_pipeline.py, retrieval.py, prompts.py, config.py, ...
├── frontend\         (React + Vite + TS + Vitest)
├── tests\            (334 backend tests)
├── scripts\full_system_test\  (QA scripts)
└── reports\full_system_test\  (deliverables + data)
```

## 4. Kết luận

- Cấu trúc tổng quan nhất quán: backend FastAPI + ai_engine V2 + frontend React.
- Không có route API mơ hồ; mọi module có dependency auth rõ ràng trong inventory.
- Khối lượng route hợp lý cho một hệ sinh thái giáo dục toán có auth/ai/analytics.

## 5. Ghi chú mở

- SQLite FK đang tắt (`PRAGMA foreign_keys=0`) → integrity risk (đã ghi trong SECURITY/DATABASE reports).
- Admin self-demotion có thể gây self-lockout (đã ghi residual risk).
