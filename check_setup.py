"""Kiểm tra nhanh môi trường trước khi dùng.

    python check_setup.py
    python check_setup.py --llm     # gọi thử 1 request nhỏ (tốn quota)

Trả mã 1 nếu thiếu file index hoặc chưa cấu hình provider nào.
"""

from __future__ import annotations

import argparse
import sys
import urllib.request

from config import (
    DOCUMENTS_PATH,
    INDEX_PATH,
    LLM_PROVIDER,
    PROVIDER_BASE_URLS,
    PROVIDER_MODELS,
    VECTOR_CONFIG_PATH,
    runtime_config,
    setup_utf8,
)
from llm_client import is_configured


def _ollama_reachable(timeout: float = 2.0) -> bool:
    url = PROVIDER_BASE_URLS["ollama"].rstrip("/") + "/models"
    try:
        with urllib.request.urlopen(url, timeout=timeout) as response:
            return response.status == 200
    except Exception:  # noqa: BLE001
        return False


def _status(ok: bool, label: str, detail: str = "") -> bool:
    mark = "[OK]  " if ok else "[LỖI] "
    print(f"{mark}{label}" + (f" — {detail}" if detail else ""))
    return ok


def main() -> None:
    setup_utf8()
    parser = argparse.ArgumentParser(description="Kiểm tra cài đặt MathMind-AI")
    parser.add_argument("--llm", action="store_true", help="Gọi thử provider")
    parser.add_argument("--skip-retrieval", action="store_true")
    args = parser.parse_args()

    print(f"Python: {sys.version.split()[0]}")
    print(f"Provider chính: {LLM_PROVIDER}\n")

    effective = runtime_config()
    print("Cấu hình hiệu lực (sau .env):")
    print(
        f"  TOP_K={effective['top_k']} (trần {effective['top_k_max']})"
        f" | MIN_SCORE={effective['min_score']}"
        f" | CONTEXT={effective['max_context_chars']} ký tự"
    )
    print(
        f"  reasoning={effective['reasoning_effort']}"
        f" | reasoning bài khó={effective['reasoning_effort_hard']}"
    )
    print(
        f"  self-consistency={effective['self_consistency']}"
        f" (N={effective['self_consistency_n']},"
        f" auto-hard={effective['self_consistency_auto_hard']})"
    )
    print(
        f"  verifier={'bật' if effective['verify_enabled'] else 'tắt'}"
        f" (timeout {effective['verify_timeout']:g}s)\n"
    )

    ok = True
    for label, path in (
        ("FAISS index", INDEX_PATH),
        ("Documents", DOCUMENTS_PATH),
        ("Vector config", VECTOR_CONFIG_PATH),
    ):
        ok = _status(path.exists(), label, str(path)) and ok

    configured = []
    for name in PROVIDER_MODELS:
        available = is_configured(name)
        if name == "ollama":
            available = available and _ollama_reachable()
        if available:
            configured.append(name)
        _status(available, f"Provider {name}", PROVIDER_MODELS.get(name, ""))
    ok = _status(bool(configured), "Có ít nhất 1 provider", ", ".join(configured)) and ok

    if not args.skip_retrieval:
        try:
            from retrieval import get_retriever

            documents = get_retriever().retrieve(
                "Tính diện tích hình tròn bán kính 5", top_k=1
            )
            if documents:
                doc = documents[0]
                _status(
                    True,
                    "Retrieval",
                    f"cos={doc.cosine_score:.3f} | {doc.problem[:80]}",
                )
            else:
                ok = _status(False, "Retrieval", "không trả về tài liệu") and ok
        except Exception as error:  # noqa: BLE001
            ok = _status(False, "Retrieval", str(error)) and ok

    if args.llm:
        if not configured:
            _status(False, "Gọi LLM", "chưa có provider")
        else:
            from router import AllProvidersFailed, generate

            try:
                result = generate(
                    [{"role": "user", "content": "Trả lời đúng một từ: OK"}],
                    max_tokens=256,
                    use_cache=False,
                )
                _status(True, "Gọi LLM", f"{result.provider}/{result.model}: {result.text[:60]}")
            except AllProvidersFailed as error:
                ok = _status(False, "Gọi LLM", str(error)) and ok

    print("\nKết quả:", "SẴN SÀNG" if ok else "CẦN SỬA")
    raise SystemExit(0 if ok else 1)


if __name__ == "__main__":
    main()
