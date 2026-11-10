FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONUTF8=1 \
    PYTHONIOENCODING=utf-8 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt

# Core AI engine (chỉ những file runtime cần thiết)
COPY rag_pipeline.py retrieval.py router.py verifier.py config.py cache.py quota.py \
     difficulty_model.py math_utils.py observability.py prompts.py explain.py \
     solver_first.py answer_linter.py geometry.py geometry_pipeline.py geometry_verify.py \
     vision.py ./

# Backend FastAPI
COPY backend/ ./backend/

ENV PYTHONPATH=/app/backend:/app
WORKDIR /app/backend

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=180s --retries=3 \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8000/health', timeout=5).read()" || exit 1

CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
