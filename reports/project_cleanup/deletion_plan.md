# Deletion / Cleanup Plan (Phase 2)

## Status
**BLOCKED for destructive deletions** because git worktree contains many uncommitted modified/untracked files.  
Per TASK 07 safety rule, destructive deletion is paused until a protected checkpoint/backup exists.

No files were deleted.

## A. Safe-to-delete candidates (after checkpoint)

| Item | Size | Evidence | Risk | Restore |
|---|---:|---|---|---|
| `__pycache__/` (root) | ~0.28 MB | Python bytecode cache; regeneratable | Low | rerun python/tests |
| `**/__pycache__/` (project) | TBD | regeneratable bytecode | Low | rerun python |
| `.pytest_cache/` | ~0.04 MB | pytest cache; regeneratable | Low | rerun pytest |
| `backend_startup.log` | 1.4 KB | local runtime log | Low | regenerate by running backend |
| `trainmodelmath.log` | 7.2 KB | local log file | Low | none/regenerate |
| `tmp_getlog.py` | 803 B | temp helper script, no references found in source | Low-Med | git restore / backup |
| `tmp_klist.py` | 536 B | temp helper script | Low-Med | restore |
| `tmp_patch_cell8.py` | 4.9 KB | temp patch script; review before delete | Med | restore |
| `tmp_push_out.txt` | 268 B | temp output | Low | restore |
| `_tmp_audit.py` | 1.4 KB | created during this audit | Low | recreate |

## B. Review-required (do NOT delete now)

| Item | Size | Why review required |
|---|---:|---|
| `kaggle_out_v3/v5/v8/v9/v10/v12/v14/kaggle_out_stopped/kaggle_out/` | ~6.7 GB total | May contain training checkpoints/metrics used for model history; some may be removable duplicates but need manifest/checkpoint inspection |
| `kaggle_upload/` | ~1.54 GB | May contain packaged artifacts for Kaggle; review purpose |
| `tools/` | ~33.6 GB | Contains llama.cpp/build binaries; may be required for local inference setup |
| `datasets/` | ~350 MB | May be needed for training/evaluation reproducibility |
| `models/` | ~52.1 GB | **DO NOT DELETE** (GGUF/weights/adapters) |
| `.venv/` | ~4.95 GB | Regeneratable, but deleting breaks local run until recreated |
| `frontend/node_modules/` (inside frontend) | large portion of frontend size | Regeneratable via npm install; do not delete without confirming package-lock and user intent |
| `web/` | ~3.1 MB | Possible legacy UI; verify no deployment/reference |
| `data/logs/`, `data/cache/` | TBD | check for important run logs vs temp cache |
| old eval CSVs (`data/evaluation/run1.csv`, `v3_geo_run1.csv`, `v3b_geo_run1.csv`) | small | confirm superseded by runs/official baselines |
| `_env_dump.txt` | 4.5 KB | may contain local environment info; should not be committed; deletion ok after review |

## C. Requested scope override (user): remove Teacher/Parent actors

User explicitly requested deleting parent and teacher actors, overriding TASK 07 preservation guidance.

### Planned code areas (audit references before edit)
- Backend routes: `backend/app/api/teacher.py`, `backend/app/api/parent.py`, includes in `backend/app/main.py`
- Backend models/schemas: `backend/app/models/teacher.py`, `backend/app/models/parent.py`, `backend/app/schemas/teacher.py`, `backend/app/schemas/parent.py`, `backend/app/models/__init__.py`
- Auth/roles: `backend/app/api/auth.py`, `backend/app/core/security.py`, `backend/app/schemas/user.py`, `backend/app/models/user.py`
- Frontend routes/pages/components: `frontend/src/App.tsx`, `MainLayout.tsx`, `Navbar.tsx`, `RequireTeacher.tsx`, `RequireParent.tsx`, `TeacherDashboard.tsx`, `TeacherClassDetail.tsx`, `ParentDashboard.tsx`, `ParentChildReport.tsx`, profile/admin pages
- Tests: `frontend/src/pages/TeacherParentSmoke.test.tsx` and backend tests referencing teacher/parent

### Risks
- Breaks login/role routing if role assumptions remain.
- DB schema/migration compatibility risk.
- Admin/monitoring/user-management may reference roles.
- Existing modified files in worktree increase merge/overwrite risk.

### Required before execution
1. Protected checkpoint (git stash/commit/backup) approved by user.
2. Confirm removal depth: UI only vs full role/API/DB removal.
3. Update tests and docs accordingly.

## D. Recommended safe execution order (when unblocked)
1. Create backup/checkpoint of current worktree.
2. Remove only regeneratable caches (`__pycache__`, `.pytest_cache`) and confirmed temp files.
3. Remove teacher/parent actor code in small slices with tests after each slice.
4. Re-run backend/frontend/tests.
5. Only then consider large artifact folders (`kaggle_out*`, `tools`, `.venv`) with explicit confirmation.
