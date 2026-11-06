"""Chạy lại một câu bị cắt output với giới hạn token lớn hơn."""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from config import RAG_EVAL_CSV, setup_utf8
from rag_pipeline import RAGPipeline


def main() -> None:
    setup_utf8()
    index = int(sys.argv[1]) if len(sys.argv) > 1 else 91
    max_tokens = int(sys.argv[2]) if len(sys.argv) > 2 else 6000

    row = pd.read_csv(RAG_EVAL_CSV).iloc[index]
    print("Q:", row["problem_vi"][:200])
    print("REF:", row["reference_answer"])
    print("max_tokens:", max_tokens)

    result = RAGPipeline().answer(
        row["problem_vi"], max_tokens=max_tokens, use_cache=False
    )
    print("PRED:", repr(result.final_answer))
    print("LEN:", len(result.answer))
    print("TAIL:", result.answer[-300:])


if __name__ == "__main__":
    main()
