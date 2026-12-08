# Project Cleanup Audit (Before)

Date: 2026-12-08  
Repo: `D:\MathMind-AI`  
Branch: `feature/ai-runtime-hardening-20260328`

## 1) Git safety status (BLOCKER for destructive deletion)

- `git status --short` shows **many modified and untracked files** (backend/frontend/config/tests/ai_engine + untracked run data + local reports).
- Per TASK 07: *"Nếu repository không có Git hoặc có thay đổi chưa được bảo vệ, phải dừng thao tác xóa..."*.
- Repo has Git, but worktree is **not clean/protected**. Therefore:
  - **No destructive deletions performed in this audit phase.**
  - Any deletion requires a protected checkpoint/backup that does not overwrite user changes.

## 2) Size / structure snapshot (measured, excluding `.git` in totals below)

Total (excluding `.git`): **70,937 files / 7,125 dirs / 99,808.42 MB**  
Total (including `.git`): **72,270 files / 7,412 dirs / 99,888.23 MB**

### Largest top-level items

| Path | Files | Dirs | Size (MB) | Notes |
|---|---:|---:|---:|---|
| `models/` | 197 | 23 | 52,120.58 | Local model weights/GGUF/adapters (DO NOT DELETE) |
| `tools/` | 4,443 | 407 | 33,621.94 | llama.cpp/build tools/binaries (review; likely needed for local inference) |
| `.venv/` | 50,989 | 5,317 | 4,950.95 | Local Python env (regeneratable) |
| `kaggle_upload/` | 79 | 15 | 1,537.94 | Training/upload artifacts (review) |
| `kaggle_out_v12/` | 50 | 9 | 1,522.46 | Training outputs/checkpoints? (review, may contain model artifacts) |
| `kaggle_out_v8/` | 50 | 9 | 1,522.43 | Training outputs (review) |
| `kaggle_out_v14/` | 48 | 8 | 862.03 | Training outputs (review) |
| `kaggle_out_v10/` | 26 | 7 | 762.32 | Training outputs (review) |
| `kaggle_out_v5/` | 40 | 6 | 721.20 | Training outputs (review) |
| `kaggle_out_stopped/` | 40 | 6 | 721.15 | Training outputs (review) |
| `kaggle_out_v9/` | 28 | 5 | 522.10 | Training outputs (review) |
| `datasets/` | 4 | 2 | 349.58 | Dataset files (review carefully; may be required/regeneratable) |
| `frontend/` | 13,435 | 971 | 237.20 | Frontend source + likely `node_modules` |
| `data/` | 764 | 238 | 230.23 | App data/eval/vector DB/logs/cache (mixed: keep + review) |
| `kaggle_out/` | 4 | 2 | 116.43 | Training outputs (review) |
| `web/` | 100 | 8 | 3.08 | Legacy/static web? (review) |
| `reports/` | 132 | 8 | 2.79 | Audit/benchmark reports (keep important ones) |
| `backend/` | 122 | 24 | 1.25 | Backend source (keep) |
| `tests/` | 103 | 1 | 0.68 | Tests (keep) |
| `ai_engine/` | 102 | 19 | 0.67 | AI engine source (keep) |
| `__pycache__/` | 25 | 0 | 0.28 | Python bytecode cache (regeneratable) |
| `.pytest_cache/` | 5 | 2 | 0.04 | Pytest cache (regeneratable) |

## 3) Important components detected (KEEP)

- AI/Math: `ai_engine/`, `solver_first.py`, `rag_pipeline.py`, `retrieval.py`, `verifier.py`, `geometry_verify.py`, `llm_client.py`, `local_llm.py`, `config.py`
- Geometry (TASK 02/03): `ai_engine/geometry/` including `target_extractor.py`, `parser.py`, `schemas.py`, `verifier.py`, `solvers/`, `asy_parser.py`
- Backend: `backend/app/` (FastAPI, auth, DB, APIs)
- Frontend: `frontend/`
- Evaluation: `data/evaluation/`, `evaluate_rag.py`, `answer_equivalence.py`, `reports/geometry_*`, baseline runs
- Startup/setup: `setup.ps1`, `start_all.ps1`, `start_backend.ps1`, `start_llama.ps1`, `setup_local_model.ps1`

## 4) Requested scope override (user-confirmed)

User requested: **delete parent and teacher actors** (despite TASK 07 preserve list).

Potentially affected areas (must audit references before removal):
- Backend API: `backend/app/api/parent.py`, `backend/app/api/teacher.py`, registration in `backend/app/main.py`
- Backend models/schemas/services: `backend/app/models/parent.py`, `backend/app/models/teacher.py`, `backend/app/schemas/parent.py`, `backend/app/schemas/teacher.py`, related service code
- Frontend: `TeacherDashboard.tsx`, `TeacherClassDetail.tsx`, `ParentDashboard.tsx`, `ParentChildReport.tsx`, `RequireTeacher.tsx`, `RequireParent.tsx`, route/nav references
- Tests: teacher/parent smoke/API tests
- DB schema/migrations/roles: needs careful review

This is functional removal (breaking change by design) and must be done with migration/compatibility decisions.

## 5) Obvious cleanup candidates (REVIEW_REQUIRED / REGENERATABLE)

### Safe/regeneratable (candidate)
- `__pycache__/` (root) and other `__pycache__` dirs
- `.pytest_cache/`
- `tmp_getlog.py`, `tmp_klist.py`, `tmp_patch_cell8.py`, `tmp_push_out.txt` (temp scripts/artifacts)
- `_env_dump.txt` (local debug dump; may contain environment info; review before deletion)
- `*.log` at root (`backend_startup.log`, `trainmodelmath.log`) if not needed

### Review required (large / possibly valuable)
- `kaggle_out*` folders and `kaggle_upload/` (may contain training checkpoints/metrics; do not delete blindly)
- `tools/` (contains llama.cpp binaries; may be required for local inference)
- `datasets/` (check if source datasets needed for reproducibility)
- `web/` (legacy UI? check references)
- `node_modules/` inside `frontend/` (regeneratable but only after confirming lockfile/package manager)
- `data/cache/`, `data/logs/`, old eval CSVs (`run1.csv`, `v3_geo_run1.csv`, etc.) (review value)
- `PROJECT_AUDIT_REPORT.md` / `_tmp_audit.py` (generated during audit)

### Not safe to delete
- `models/` GGUF/weights/adapters
- `data/vector_db/` (FAISS/index/config)
- `data/evaluation/rag_eval_geometry.csv` and benchmark baselines/reports
- `.env` (user local secrets/config)
- DB files/migrations/user data
- `ai_engine/geometry/*` and core AI/math/backend/frontend sources

## 6) Preliminary classification

| Category | Examples |
|---|---|
| KEEP | `ai_engine/`, `backend/`, `frontend/src`, `models/`, `data/vector_db/`, `tests/`, `setup*.ps1`, `start*.ps1` |
| SAFE_TO_DELETE (after protection) | `__pycache__/`, `.pytest_cache/`, root `tmp_*.py/txt` (after confirming not needed) |
| REVIEW_REQUIRED | `kaggle_out*`, `kaggle_upload/`, `tools/`, `datasets/`, `web/`, `data/logs`, old eval CSVs, `node_modules/` |
| REGENERATABLE | `.venv/`, `frontend/node_modules/`, caches, build artifacts |
| DUPLICATE | to be confirmed (kaggle_out versions possibly duplicates/superseded) |

## 7) Phase 1 conclusion

Audit completed (read-only). **Destructive cleanup is blocked** by dirty/unprotected worktree state per TASK 07 rules. Next step is a detailed deletion plan + explicit backup/checkpoint strategy, then user-approved/explicit scope handling for teacher/parent removal.
