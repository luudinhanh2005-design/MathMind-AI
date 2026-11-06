"""Chẩn đoán phản hồi provider: finish_reason, content, reasoning."""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from config import setup_utf8
from llm_client import get_client, resolve_model


def probe(provider: str, max_tokens: int = 256) -> None:
    client = get_client(provider)
    model = resolve_model(provider)
    print(f"\n=== {provider} / {model} ===")
    response = client.chat.completions.create(
        model=model,
        messages=[{"role": "user", "content": "Say OK"}],
        max_tokens=max_tokens,
        temperature=0,
    )
    choice = response.choices[0]
    message = choice.message
    print("finish_reason:", choice.finish_reason)
    print("content:", repr(message.content)[:300])
    print("content_len:", len(message.content or ""))
    for attr in ("reasoning", "reasoning_content"):
        value = getattr(message, attr, None)
        print(f"{attr}_len:", len(value or ""))
    print("usage:", getattr(response, "usage", None))


if __name__ == "__main__":
    setup_utf8()
    for name in sys.argv[1:] or ["groq", "openrouter"]:
        try:
            probe(name)
        except Exception as error:  # noqa: BLE001
            print(f"{name} LỖI: {error}")
