# Dependency Audit (Preliminary)

## Status: Preliminary only (no dependency removals)

### Files reviewed
- `requirements.txt`
- `pyproject.toml`
- `frontend/package.json` (present in repo)

### Findings (needs deeper reference check before removal)
- Python deps include runtime + ML/training/eval tools (FastAPI, sympy, faiss, sentence-transformers, torch, llama-cpp-python, etc.).
- Do not remove based on import search alone: some are used by scripts, local model backend, or optional paths.
- Frontend deps need usage check against routes/components/build.

### Action
- No dependency changes made.
