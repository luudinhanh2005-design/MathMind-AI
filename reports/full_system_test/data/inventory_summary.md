# Inventory (static)

- FastAPI routes: **104**
- DB tables: **20**
- Frontend routes: **30**
- Distinct frontend API paths: **35**

## API endpoints

| Method | Path | Module | Dependencies | Referenced in tests |
|---|---|---|---|---|
| GET | `/api/admin/classes` | admin | admin_list_classes, _require_admin, get_current_user, <fastapi.security.oauth2.OAuth2PasswordBearer object at 0x000001D506F23BE0>, get_db | yes |
| DELETE | `/api/admin/classes/{klass_id}` | admin | admin_delete_class, _require_admin, get_current_user, <fastapi.security.oauth2.OAuth2PasswordBearer object at 0x000001D506F23BE0>, get_db | yes |
| GET | `/api/admin/parent-links` | admin | admin_list_parent_links, _require_admin, get_current_user, <fastapi.security.oauth2.OAuth2PasswordBearer object at 0x000001D506F23BE0>, get_db | yes |
| POST | `/api/admin/parent-links` | admin | admin_create_parent_link, _require_admin, get_current_user, <fastapi.security.oauth2.OAuth2PasswordBearer object at 0x000001D506F23BE0>, get_db | yes |
| DELETE | `/api/admin/parent-links/{link_id}` | admin | admin_delete_parent_link, _require_admin, get_current_user, <fastapi.security.oauth2.OAuth2PasswordBearer object at 0x000001D506F23BE0>, get_db | yes |
| GET | `/api/admin/sessions` | admin | admin_list_sessions, _require_admin, get_current_user, <fastapi.security.oauth2.OAuth2PasswordBearer object at 0x000001D506F23BE0>, get_db | no |
| GET | `/api/admin/stats` | admin | admin_stats, _require_admin, get_current_user, <fastapi.security.oauth2.OAuth2PasswordBearer object at 0x000001D506F23BE0>, get_db | no |
| GET | `/api/admin/users` | admin | admin_list_users, _require_admin, get_current_user, <fastapi.security.oauth2.OAuth2PasswordBearer object at 0x000001D506F23BE0>, get_db | no |
| DELETE | `/api/admin/users/{user_id}` | admin | admin_delete_user, _require_admin, get_current_user, <fastapi.security.oauth2.OAuth2PasswordBearer object at 0x000001D506F23BE0>, get_db | no |
| POST | `/api/admin/users/{user_id}/role` | admin | admin_set_role, _require_admin, get_current_user, <fastapi.security.oauth2.OAuth2PasswordBearer object at 0x000001D506F23BE0>, get_db | no |
| POST | `/api/admin/users/{user_id}/toggle-active` | admin | admin_toggle_active, _require_admin, get_current_user, <fastapi.security.oauth2.OAuth2PasswordBearer object at 0x000001D506F23BE0>, get_db | no |
| POST | `/api/admin/users/{user_id}/toggle-superuser` | admin | admin_toggle_superuser, _require_admin, get_current_user, <fastapi.security.oauth2.OAuth2PasswordBearer object at 0x000001D506F23BE0>, get_db | no |
| POST | `/api/ai/feedback` | ai | feedback | yes |
| GET | `/api/ai/hardware` | ai | hardware | yes |
| GET | `/api/ai/health` | ai | ai_health | yes |
| POST | `/api/ai/model/start` | ai | model_start, get_current_user, <fastapi.security.oauth2.OAuth2PasswordBearer object at 0x000001D506F23BE0>, get_db | yes |
| GET | `/api/ai/model/status` | ai | model_status | yes |
| POST | `/api/ai/model/stop` | ai | model_stop, get_current_user, <fastapi.security.oauth2.OAuth2PasswordBearer object at 0x000001D506F23BE0>, get_db | yes |
| GET | `/api/ai/providers` | ai | providers | yes |
| GET | `/api/ai/rag/status` | ai | rag_status | yes |
| GET | `/api/ai/settings` | ai | ai_settings | yes |
| PUT | `/api/ai/settings` | ai | update_ai_settings, get_current_user, <fastapi.security.oauth2.OAuth2PasswordBearer object at 0x000001D506F23BE0>, get_db | yes |
| POST | `/api/ai/solve` | ai | ai_solve | yes |
| GET | `/api/analytics/overview` | analytics | analytics_overview, get_current_user, <fastapi.security.oauth2.OAuth2PasswordBearer object at 0x000001D506F23BE0>, get_db | no |
| GET | `/api/analytics/timeline` | analytics | analytics_timeline, get_current_user, <fastapi.security.oauth2.OAuth2PasswordBearer object at 0x000001D506F23BE0>, get_db | no |
| GET | `/api/analytics/topics` | analytics | analytics_by_topic, get_current_user, <fastapi.security.oauth2.OAuth2PasswordBearer object at 0x000001D506F23BE0>, get_db | no |
| POST | `/api/auth/change-password` | auth | change_password, get_current_user, <fastapi.security.oauth2.OAuth2PasswordBearer object at 0x000001D506F23BE0>, get_db | yes |
| POST | `/api/auth/forgot-password` | auth | forgot_password, get_db | yes |
| POST | `/api/auth/guest` | auth | guest_login, get_db | yes |
| POST | `/api/auth/login` | auth | login, get_db | yes |
| POST | `/api/auth/register` | auth | register, get_db | yes |
| POST | `/api/auth/reset-password` | auth | reset_password, get_db | yes |
| POST | `/api/auth/upgrade` | auth | upgrade_guest, get_db, get_current_user, <fastapi.security.oauth2.OAuth2PasswordBearer object at 0x000001D506F23BE0> | yes |
| DELETE | `/api/chat/messages/{message_id}` | chat | delete_message, get_current_user, <fastapi.security.oauth2.OAuth2PasswordBearer object at 0x000001D506F23BE0>, get_db | no |
| GET | `/api/chat/sessions` | chat | list_sessions, get_current_user, <fastapi.security.oauth2.OAuth2PasswordBearer object at 0x000001D506F23BE0>, get_db | yes |
| POST | `/api/chat/sessions` | chat | create_session, get_current_user, <fastapi.security.oauth2.OAuth2PasswordBearer object at 0x000001D506F23BE0>, get_db | yes |
| DELETE | `/api/chat/sessions/{session_id}` | chat | delete_session, get_current_user, <fastapi.security.oauth2.OAuth2PasswordBearer object at 0x000001D506F23BE0>, get_db | yes |
| POST | `/api/chat/sessions/{session_id}/solve` | chat | solve_in_session, get_current_user, <fastapi.security.oauth2.OAuth2PasswordBearer object at 0x000001D506F23BE0>, get_db | yes |
| GET | `/api/config` | app.main | get_config | yes |
| GET | `/api/courses` | courses | list_courses, get_db, get_current_user_optional, <fastapi.security.oauth2.OAuth2PasswordBearer object at 0x000001D506F23BE0> | yes |
| GET | `/api/courses/` | courses | list_courses, get_db, get_current_user_optional, <fastapi.security.oauth2.OAuth2PasswordBearer object at 0x000001D506F23BE0> | yes |
| GET | `/api/courses/formulas/list` | courses | list_formulas, get_db | yes |
| GET | `/api/courses/formulas/{slug}` | courses | get_formula, get_db | yes |
| GET | `/api/courses/lessons/{identifier}` | courses | get_lesson, get_db, get_current_user_optional, <fastapi.security.oauth2.OAuth2PasswordBearer object at 0x000001D506F23BE0> | yes |
| POST | `/api/courses/lessons/{lesson_id}/complete` | courses | complete_lesson, get_current_user_optional, <fastapi.security.oauth2.OAuth2PasswordBearer object at 0x000001D506F23BE0>, get_db | yes |
| GET | `/api/courses/{identifier}` | courses | get_course, get_db, get_current_user_optional, <fastapi.security.oauth2.OAuth2PasswordBearer object at 0x000001D506F23BE0> | yes |
| POST | `/api/error-detection/check` | error_detection | check_student_work | no |
| POST | `/api/gamification/award-xp` | gamification | award_xp, get_current_user, <fastapi.security.oauth2.OAuth2PasswordBearer object at 0x000001D506F23BE0>, get_db | no |
| GET | `/api/gamification/badges` | gamification | list_badges, get_db | no |
| GET | `/api/gamification/leaderboard` | gamification | leaderboard, get_current_user, <fastapi.security.oauth2.OAuth2PasswordBearer object at 0x000001D506F23BE0>, get_db | no |
| GET | `/api/gamification/me` | gamification | my_gamification, get_current_user, <fastapi.security.oauth2.OAuth2PasswordBearer object at 0x000001D506F23BE0>, get_db | no |
| GET | `/api/math/config` | math | math_config | no |
| POST | `/api/math/explain` | math | explain_endpoint | no |
| POST | `/api/math/figure` | math | create_figure | no |
| POST | `/api/math/solve` | math | solve_endpoint, get_db | no |
| POST | `/api/math/solve/stream` | math | solve_stream_endpoint | no |
| POST | `/api/math/verify` | math | verify_endpoint | no |
| GET | `/api/me` | app.main | read_me, get_current_user, <fastapi.security.oauth2.OAuth2PasswordBearer object at 0x000001D506F23BE0>, get_db | no |
| GET | `/api/monitoring/hardware` | monitoring | monitoring_hardware, _require_admin, get_current_user, <fastapi.security.oauth2.OAuth2PasswordBearer object at 0x000001D506F23BE0>, get_db | no |
| GET | `/api/monitoring/system` | monitoring | monitoring_system, _require_admin, get_current_user, <fastapi.security.oauth2.OAuth2PasswordBearer object at 0x000001D506F23BE0>, get_db | yes |
| GET | `/api/parent/children` | parent | list_children, require_parent, get_current_user, <fastapi.security.oauth2.OAuth2PasswordBearer object at 0x000001D506F23BE0>, get_db | yes |
| GET | `/api/parent/children/{student_id}/lesson-progress` | parent | child_lesson_progress, require_parent, get_current_user, <fastapi.security.oauth2.OAuth2PasswordBearer object at 0x000001D506F23BE0>, get_db | yes |
| GET | `/api/parent/children/{student_id}/messages` | parent | child_messages, require_parent, get_current_user, <fastapi.security.oauth2.OAuth2PasswordBearer object at 0x000001D506F23BE0>, get_db | yes |
| POST | `/api/parent/children/{student_id}/messages` | parent | send_message_to_teacher, require_parent, get_current_user, <fastapi.security.oauth2.OAuth2PasswordBearer object at 0x000001D506F23BE0>, get_db | yes |
| GET | `/api/parent/children/{student_id}/messages/sent` | parent | list_sent_messages, require_parent, get_current_user, <fastapi.security.oauth2.OAuth2PasswordBearer object at 0x000001D506F23BE0>, get_db | yes |
| GET | `/api/parent/children/{student_id}/stats` | parent | child_stats, require_parent, get_current_user, <fastapi.security.oauth2.OAuth2PasswordBearer object at 0x000001D506F23BE0>, get_db | yes |
| GET | `/api/practice/attempts` | practice | list_attempts, get_current_user, <fastapi.security.oauth2.OAuth2PasswordBearer object at 0x000001D506F23BE0>, get_db | yes |
| POST | `/api/practice/attempts` | practice | create_attempt, get_current_user, <fastapi.security.oauth2.OAuth2PasswordBearer object at 0x000001D506F23BE0>, get_db | yes |
| POST | `/api/practice/generate` | practice | generate_practice, get_current_user, <fastapi.security.oauth2.OAuth2PasswordBearer object at 0x000001D506F23BE0>, get_db | yes |
| POST | `/api/practice/grade` | practice | grade_practice, get_current_user, <fastapi.security.oauth2.OAuth2PasswordBearer object at 0x000001D506F23BE0>, get_db | yes |
| GET | `/api/practice/history` | practice | list_attempts, get_current_user, <fastapi.security.oauth2.OAuth2PasswordBearer object at 0x000001D506F23BE0>, get_db | yes |
| GET | `/api/practice/stats` | practice | practice_stats, get_current_user, <fastapi.security.oauth2.OAuth2PasswordBearer object at 0x000001D506F23BE0>, get_db | yes |
| GET | `/api/practice/topics` | practice | practice_topics | yes |
| GET | `/api/teacher/classes` | teacher | list_classes, require_teacher, get_current_user, <fastapi.security.oauth2.OAuth2PasswordBearer object at 0x000001D506F23BE0>, get_db | yes |
| POST | `/api/teacher/classes` | teacher | create_class, require_teacher, get_current_user, <fastapi.security.oauth2.OAuth2PasswordBearer object at 0x000001D506F23BE0>, get_db | yes |
| DELETE | `/api/teacher/classes/{klass_id}` | teacher | delete_class, require_teacher, get_current_user, <fastapi.security.oauth2.OAuth2PasswordBearer object at 0x000001D506F23BE0>, get_db | yes |
| GET | `/api/teacher/classes/{klass_id}` | teacher | get_class, require_teacher, get_current_user, <fastapi.security.oauth2.OAuth2PasswordBearer object at 0x000001D506F23BE0>, get_db | yes |
| PATCH,PUT | `/api/teacher/classes/{klass_id}` | teacher | update_class, require_teacher, get_current_user, <fastapi.security.oauth2.OAuth2PasswordBearer object at 0x000001D506F23BE0>, get_db | yes |
| GET | `/api/teacher/classes/{klass_id}/assignments` | teacher | list_assignments, require_teacher, get_current_user, <fastapi.security.oauth2.OAuth2PasswordBearer object at 0x000001D506F23BE0>, get_db | yes |
| POST | `/api/teacher/classes/{klass_id}/assignments` | teacher | create_assignment, require_teacher, get_current_user, <fastapi.security.oauth2.OAuth2PasswordBearer object at 0x000001D506F23BE0>, get_db | yes |
| DELETE | `/api/teacher/classes/{klass_id}/assignments/{assignment_id}` | teacher | delete_assignment, require_teacher, get_current_user, <fastapi.security.oauth2.OAuth2PasswordBearer object at 0x000001D506F23BE0>, get_db | yes |
| PATCH,PUT | `/api/teacher/classes/{klass_id}/assignments/{assignment_id}` | teacher | update_assignment, require_teacher, get_current_user, <fastapi.security.oauth2.OAuth2PasswordBearer object at 0x000001D506F23BE0>, get_db | yes |
| GET | `/api/teacher/classes/{klass_id}/members` | teacher | list_members, require_teacher, get_current_user, <fastapi.security.oauth2.OAuth2PasswordBearer object at 0x000001D506F23BE0>, get_db | yes |
| POST | `/api/teacher/classes/{klass_id}/members` | teacher | add_member, require_teacher, get_current_user, <fastapi.security.oauth2.OAuth2PasswordBearer object at 0x000001D506F23BE0>, get_db | yes |
| GET | `/api/teacher/classes/{klass_id}/members/detail` | teacher | list_members_detail, require_teacher, get_current_user, <fastapi.security.oauth2.OAuth2PasswordBearer object at 0x000001D506F23BE0>, get_db | yes |
| DELETE | `/api/teacher/classes/{klass_id}/members/{student_id}` | teacher | remove_member, require_teacher, get_current_user, <fastapi.security.oauth2.OAuth2PasswordBearer object at 0x000001D506F23BE0>, get_db | yes |
| GET | `/api/teacher/classes/{klass_id}/submissions` | teacher | list_submissions, require_teacher, get_current_user, <fastapi.security.oauth2.OAuth2PasswordBearer object at 0x000001D506F23BE0>, get_db | yes |
| GET | `/api/teacher/messages` | teacher | list_messages, require_teacher, get_current_user, <fastapi.security.oauth2.OAuth2PasswordBearer object at 0x000001D506F23BE0>, get_db | yes |
| POST | `/api/teacher/messages` | teacher | send_message, require_teacher, get_current_user, <fastapi.security.oauth2.OAuth2PasswordBearer object at 0x000001D506F23BE0>, get_db | yes |
| GET | `/api/teacher/parent-messages` | teacher | list_parent_messages, require_teacher, get_current_user, <fastapi.security.oauth2.OAuth2PasswordBearer object at 0x000001D506F23BE0>, get_db | yes |
| POST | `/api/teacher/submissions/{submission_id}/grade` | teacher | grade_submission, require_teacher, get_current_user, <fastapi.security.oauth2.OAuth2PasswordBearer object at 0x000001D506F23BE0>, get_db | yes |
| POST | `/api/user/chat/messages` | user | create_chat_message, get_current_user, <fastapi.security.oauth2.OAuth2PasswordBearer object at 0x000001D506F23BE0>, get_db | yes |
| DELETE | `/api/user/chat/messages/{message_id}` | user | delete_chat_message, get_current_user, <fastapi.security.oauth2.OAuth2PasswordBearer object at 0x000001D506F23BE0>, get_db | yes |
| GET | `/api/user/chat/sessions` | user | list_chat_sessions, get_current_user, <fastapi.security.oauth2.OAuth2PasswordBearer object at 0x000001D506F23BE0>, get_db | yes |
| DELETE | `/api/user/chat/sessions/{session_id}` | user | delete_chat_session, get_current_user, <fastapi.security.oauth2.OAuth2PasswordBearer object at 0x000001D506F23BE0>, get_db | yes |
| GET | `/api/user/chat/sessions/{session_id}/messages` | user | get_chat_messages, get_current_user, <fastapi.security.oauth2.OAuth2PasswordBearer object at 0x000001D506F23BE0>, get_db | yes |
| GET | `/api/user/me` | user | get_me, get_current_user, <fastapi.security.oauth2.OAuth2PasswordBearer object at 0x000001D506F23BE0>, get_db | yes |
| GET | `/api/user/practice/history` | user | list_practice_history, get_current_user, <fastapi.security.oauth2.OAuth2PasswordBearer object at 0x000001D506F23BE0>, get_db | yes |
| POST | `/api/vision/extract` | vision | extract_vision | no |
| GET,HEAD | `/docs` | fastapi.applications | - | no |
| GET,HEAD | `/docs/oauth2-redirect` | fastapi.applications | - | no |
| GET | `/health` | app.main | health | no |
| GET,HEAD | `/openapi.json` | fastapi.applications | - | no |
| GET,HEAD | `/redoc` | fastapi.applications | - | no |

## Frontend routes

- `*`
- `/`
- `/admin`
- `/admin/ai`
- `/admin/classes`
- `/admin/monitoring`
- `/admin/users`
- `/analytics`
- `/change-password`
- `/chat`
- `/courses`
- `/courses/:courseSlug`
- `/courses/:courseSlug/lessons/:lessonSlug`
- `/error-check`
- `/forgot-password`
- `/formulas`
- `/geometry`
- `/graphing`
- `/login`
- `/parent`
- `/parent/children/:studentId`
- `/practice`
- `/profile`
- `/register`
- `/reset-password`
- `/solve`
- `/studio`
- `/teacher`
- `/teacher/classes/:klassId`
- `/vision`

## DB tables

- `badges`: 5 columns, 0 FKs
- `chapters`: 5 columns, 1 FKs
- `chat_messages`: 6 columns, 1 FKs
- `chat_sessions`: 5 columns, 1 FKs
- `courses`: 11 columns, 0 FKs
- `formulas`: 14 columns, 0 FKs
- `lesson_progress`: 8 columns, 2 FKs
- `lessons`: 12 columns, 1 FKs
- `parent_children`: 4 columns, 2 FKs
- `parent_messages`: 7 columns, 3 FKs
- `password_reset_tokens`: 6 columns, 1 FKs
- `practice_attempts`: 18 columns, 1 FKs
- `teacher_assignments`: 7 columns, 2 FKs
- `teacher_class_members`: 4 columns, 2 FKs
- `teacher_classes`: 6 columns, 1 FKs
- `teacher_messages`: 6 columns, 3 FKs
- `teacher_submissions`: 10 columns, 3 FKs
- `user_badges`: 4 columns, 2 FKs
- `user_stats`: 8 columns, 1 FKs
- `users`: 10 columns, 0 FKs