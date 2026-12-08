"""Cross-encoder reranker local (tùy chọn, không gọi cloud).

Mặc định TẮT vì model reranker có thể nặng và chưa được benchmark trên dữ liệu
toán tiếng Việt của project. Bật bằng RAG_RERANKER_ENABLED=1 sau khi benchmark.
Không tự tải model từ Internet trừ khi RAG_RERANKER_ALLOW_DOWNLOAD=1.
"""

from __future__ import annotations

import logging
import threading
from pathlib import Path
from typing import Sequence

from ai_engine.settings import BASE_DIR

logger = logging.getLogger(__name__)
_LOCK = threading.Lock()
_MODEL = None
_LOAD_ERROR = ""


def _local_model_path(model_name: str) -> Path | None:
    path = Path(model_name)
    if path.is_dir():
        return path
    candidates = [
        BASE_DIR / "models" / model_name,
        BASE_DIR / "models" / "reranker",
    ]
    for candidate in candidates:
        if candidate.is_dir():
            return candidate
    return None


def available(model_name: str, allow_download: bool = False) -> tuple[bool, str]:
    local = _local_model_path(model_name)
    if local is not None:
        return True, f"local:{local}"
    if allow_download:
        return True, "download_allowed"
    return False, "model chưa có trên đĩa và RAG_RERANKER_ALLOW_DOWNLOAD=0"


def load(model_name: str, allow_download: bool = False):
    global _MODEL, _LOAD_ERROR
    ok, detail = available(model_name, allow_download)
    if not ok:
        _LOAD_ERROR = detail
        return None
    with _LOCK:
        if _MODEL is not None:
            return _MODEL
        try:
            from sentence_transformers import CrossEncoder

            local = _local_model_path(model_name)
            _MODEL = CrossEncoder(str(local) if local else model_name)
            _LOAD_ERROR = ""
            return _MODEL
        except Exception as error:  # noqa: BLE001
            _LOAD_ERROR = f"{type(error).__name__}: {error}"
            logger.warning("Không nạp được reranker local: %s", _LOAD_ERROR)
            return None


def rerank(
    query: str,
    documents: Sequence[str],
    *,
    model_name: str,
    allow_download: bool = False,
    top_n: int = 20,
) -> tuple[list[int], str]:
    """Trả về (thứ tự index sau rerank, ghi chú). Nếu lỗi: giữ nguyên thứ tự."""
    if not documents:
        return [], "empty"
    model = load(model_name, allow_download)
    if model is None:
        return list(range(len(documents))), f"unavailable: {_LOAD_ERROR}"
    try:
        pairs = [(query, doc) for doc in documents[: max(1, top_n)]]
        scores = model.predict(pairs)
        order = sorted(
            range(len(scores)),
            key=lambda index: float(scores[index]),
            reverse=True,
        )
        if len(documents) > len(order):
            order += list(range(len(order), len(documents)))
        return order, "ok"
    except Exception as error:  # noqa: BLE001
        return list(range(len(documents))), f"error: {type(error).__name__}"


def status(model_name: str, allow_download: bool = False) -> dict:
    ok, detail = available(model_name, allow_download)
    return {
        "enabled": True,
        "available": ok,
        "detail": detail,
        "model": model_name,
        "loaded": _MODEL is not None,
        "load_error": _LOAD_ERROR,
    }
