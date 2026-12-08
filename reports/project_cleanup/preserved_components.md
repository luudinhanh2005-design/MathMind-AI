# Preserved Components

The following were preserved (no deletions/logic changes):

- `models/` (GGUF/weights)
- `data/vector_db/` (FAISS index/config/docs)
- `data/evaluation/` baselines and geometry datasets/runs
- `ai_engine/` including `ai_engine/geometry/` TASK 02/03 fixes
- `backend/` and `frontend/` source
- `tests/`
- setup/start scripts (`setup.ps1`, `start_all.ps1`, `start_llama.ps1`, `start_backend.ps1`, `setup_local_model.ps1`)
- `.env` and DB files

Note: user requested deleting teacher/parent actors, but this was not executed because deletion/refactor is blocked pending protected checkpoint and detailed reference audit.
