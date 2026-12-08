"""Reciprocal Rank Fusion (RRF) cho nhiều danh sách xếp hạng."""

from __future__ import annotations

from typing import Iterable, Mapping


def fuse(
    ranked_lists: Iterable[Iterable[int]],
    *,
    k: int = 60,
    weights: Mapping[int, float] | None = None,
) -> list[tuple[int, float]]:
    """Trả về [(doc_id, rrf_score)] giảm dần.

    ``weights`` ánh xạ vị trí danh sách -> trọng số (mặc định 1).
    """
    scores: dict[int, float] = {}
    for list_index, ranked in enumerate(ranked_lists):
        weight = float((weights or {}).get(list_index, 1.0))
        for rank, doc_id in enumerate(ranked, start=1):
            scores[int(doc_id)] = scores.get(int(doc_id), 0.0) + weight / (
                k + rank
            )
    return sorted(scores.items(), key=lambda item: item[1], reverse=True)


def normalize(scores: Mapping[int, float]) -> dict[int, float]:
    if not scores:
        return {}
    maximum = max(scores.values()) or 1.0
    return {doc_id: value / maximum for doc_id, value in scores.items()}
