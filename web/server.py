"""FastAPI server cho MathMind-AI.

Chạy:  ``python -m web.server`` hoặc (sau khi cài package) ``mathmind-ui``.
Mặc định chỉ lắng nghe trên ``127.0.0.1:8080`` (chỉ máy local).
"""

from __future__ import annotations

import json
import threading
import uuid
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

import quota
import router
from config import (
    DATA_DIR,
    FIGURE_DIR,
    VISION_ENABLED,
    VISION_MAX_IMAGE_BYTES,
    runtime_config,
    setup_utf8,
)
from web.history import (
    clear_runs,
    delete_run,
    get_run,
    get_settings,
    init_db,
    list_runs,
    set_settings,
)
from web.schemas import AskRequest, ExplainRequest, FigureRequest, SettingsRequest
from web.service import Service, UIRequest

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
UPLOAD_DIR = DATA_DIR / "uploads"
VISION_TMP = DATA_DIR / "vision_tmp"
FIGURE_DIR.mkdir(parents=True, exist_ok=True)
STATIC_DIR.mkdir(parents=True, exist_ok=True)

service = Service()


@asynccontextmanager
async def lifespan(app: FastAPI):
    VISION_TMP.mkdir(parents=True, exist_ok=True)
    UPLOAD_DIR.mkdir(parents=True, exist_ok=True)
    # Nạp RAGPipeline trong thread nền: server lên ngay, /api/health báo
    # "loading" cho đến khi FAISS + embedding sẵn sàng.
    init_db()
    threading.Thread(target=service.start, daemon=True).start()
    yield


app = FastAPI(
    title="MathMind-AI",
    docs_url=None,
    redoc_url=None,
    lifespan=lifespan,
)

app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")
app.mount("/figures", StaticFiles(directory=FIGURE_DIR), name="figures")


def _split_providers(value: str | None) -> list[str] | None:
    if not value:
        return None
    providers = [
        item.strip().lower() for item in value.split(",") if item.strip()
    ]
    return providers or None


def _to_ui_request(req: AskRequest) -> UIRequest:
    return UIRequest(
        question=req.question.strip(),
        top_k=req.top_k,
        use_rag=req.use_rag,
        providers=_split_providers(req.providers),
        model=req.model,
        temperature=req.temperature,
        max_tokens=req.max_tokens,
        reasoning_effort=req.reasoning_effort,
        source="web",
    )


def sse(event: dict) -> str:
    return f"data: {json.dumps(event, ensure_ascii=False)}\n\n"


# ---------------------------------------------------------------------------
# Static / trang chủ
# ---------------------------------------------------------------------------
@app.get("/")
def index():
    return FileResponse(STATIC_DIR / "index.html")


# ---------------------------------------------------------------------------
# Trạng thái / cấu hình
# ---------------------------------------------------------------------------
@app.get("/api/health")
def api_health():
    return service.health()


@app.get("/api/config")
def api_config():
    return runtime_config()


@app.get("/api/providers")
def api_providers():
    return {
        "providers": router.provider_status(),
        "quota": quota.snapshot(),
    }


# ---------------------------------------------------------------------------
# Hỏi-đáp
# ---------------------------------------------------------------------------
@app.post("/api/ask")
def api_ask(req: AskRequest):
    try:
        return service.ask(_to_ui_request(req))
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@app.post("/api/ask/stream")
def api_ask_stream(req: AskRequest):
    if service.pipeline is None:
        if service.status == "error":
            raise HTTPException(
                status_code=503,
                detail=service.error or "Không nạp được pipeline",
            )
        raise HTTPException(status_code=503, detail="Pipeline đang nạp, thử lại sau ít chút.")

    ui_request = _to_ui_request(req)

    def event_source():
        try:
            for event in service.stream(ui_request):
                yield sse(event)
        except Exception as exc:  # noqa: BLE001 - không được để treo SSE
            yield sse({"type": "error", "kind": "server", "error": str(exc)})

    return StreamingResponse(
        event_source(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )


# ---------------------------------------------------------------------------
# Vision / explain / figure
# ---------------------------------------------------------------------------
@app.post("/api/vision")
def api_vision(
    file: UploadFile = File(...),
    hint: str = Form(""),
):
    if not VISION_ENABLED:
        raise HTTPException(status_code=503, detail="VISION_ENABLED=0")

    content_type = (file.content_type or "").lower()
    if not content_type.startswith("image/"):
        raise HTTPException(
            status_code=400,
            detail="Chỉ hỗ trợ ảnh PNG/JPG/WEBP/GIF.",
        )
    data = file.file.read()
    if not data:
        raise HTTPException(status_code=400, detail="Ảnh rỗng.")
    if len(data) > VISION_MAX_IMAGE_BYTES:
        raise HTTPException(
            status_code=400,
            detail=f"Ảnh vượt quá {VISION_MAX_IMAGE_BYTES // (1024 * 1024)} MB.",
        )

    suffix = Path(file.filename or "image.png").suffix.lower() or ".png"
    if suffix not in {".png", ".jpg", ".jpeg", ".webp", ".gif"}:
        suffix = ".png"
    target = VISION_TMP / f"{uuid.uuid4().hex}{suffix}"
    target.write_bytes(data)

    from vision import VisionError, extract_problem_from_image

    try:
        info = extract_problem_from_image(str(target), hint=hint, use_cache=True)
    except (VisionError, router.AllProvidersFailed) as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    finally:
        try:
            target.unlink(missing_ok=True)
        except OSError:
            pass

    return {"text": info.get("text", ""), "provider": info.get("provider"), "model": info.get("model")}


@app.post("/api/explain")
def api_explain(req: ExplainRequest):
    from explain import explain_solution

    try:
        result = explain_solution(
            req.question,
            req.answer,
            providers=_split_providers(req.providers),
            model=req.model,
            use_cache=True,
            max_tokens=req.max_tokens or 3000,
        )
    except router.AllProvidersFailed as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return {"text": result.get("text", "")}


@app.post("/api/figure")
def api_figure(req: FigureRequest):
    from geometry import is_3d_geometry_problem
    from geometry_pipeline import GeometrySpecError, create_figure

    if is_3d_geometry_problem(req.question):
        raise HTTPException(
            status_code=400,
            detail="Bài có yếu tố 3D; hiện chỉ hỗ trợ hình phẳng 2D.",
        )
    try:
        figure = create_figure(
            req.question,
            req.answer,
            output_path=None,
            providers=_split_providers(req.providers),
            model=req.model,
            use_cache=True,
        )
    except (GeometrySpecError, router.AllProvidersFailed) as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    path = Path(figure.get("path", ""))
    figure = dict(figure)
    figure["url"] = f"/figures/{path.name}" if path.name else ""
    return {"figure": figure}


# ---------------------------------------------------------------------------
# Lịch sử / cài đặt
# ---------------------------------------------------------------------------
@app.get("/api/history")
def api_history(limit: int = 30, offset: int = 0, q: str = ""):
    limit = max(1, min(100, limit))
    offset = max(0, offset)
    items = list_runs(limit=limit, offset=offset)
    if q:
        needle = q.lower()
        items = [
            item for item in items if needle in (item.get("question") or "").lower()
        ]
    return {"items": items}


@app.get("/api/history/{run_id}")
def api_history_get(run_id: int):
    item = get_run(run_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Không tìm thấy lịch sử.")
    return item


@app.delete("/api/history/{run_id}")
def api_history_delete(run_id: int):
    return {"deleted": delete_run(run_id)}


@app.delete("/api/history")
def api_history_clear():
    return {"deleted": clear_runs()}


@app.get("/api/settings")
def api_settings_get():
    return {"settings": get_settings()}


@app.post("/api/settings")
def api_settings_set(req: SettingsRequest):
    allowed = {
        "theme",
        "top_k",
        "max_tokens",
        "temperature",
        "reasoning_effort",
        "default_provider",
        "self_consistency",
    }
    payload = {
        key: str(value)
        for key, value in req.settings.items()
        if key in allowed
    }
    if payload:
        set_settings(payload)
    return {"ok": True, "settings": get_settings()}


def run(host: str | None = None, port: int | None = None) -> None:
    import uvicorn

    setup_utf8()
    import os

    bind_host = host or os.getenv("UI_HOST", "127.0.0.1")
    bind_port = int(port or os.getenv("UI_PORT", "8080"))
    print(f"MathMind-AI UI: http://{bind_host}:{bind_port}")
    uvicorn.run(app, host=bind_host, port=bind_port, log_level="info")


if __name__ == "__main__":
    run()
