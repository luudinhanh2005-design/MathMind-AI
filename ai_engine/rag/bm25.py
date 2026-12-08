"""BM25 thuần Python cho Hybrid RAG.

Không phụ thuộc rank_bm25, không gọi cloud. Tokenize giữ thuật ngữ toán học
(biến, số mũ, phân số, ký hiệu) và từ tiếng Việt.
"""

from __future__ import annotations

import math
import re
import unicodedata
from collections import Counter
from typing import Iterable, Sequence

_TOKEN_RE = re.compile(
    r"[a-zA-Zàáảãạăằắẳẵặâầấẩẫậđèéẻẽẹêềếểễệìíỉĩịòóỏõọôồốổỗộơờớởỡợùúủũụưừứửữựỳýỷỹỵ"
    r"0-9]+(?:[.,][0-9]+)?|[\+\-\*/^=<>≤≥√π∞%()\[\]{}]"
)
_STOP = {
    "và", "của", "cho", "với", "là", "có", "các", "một", "những", "được",
    "trong", "khi", "thì", "từ", "đến", "hãy", "tính", "giải", "bài", "toán",
    "the", "a", "an", "of", "to", "and", "is", "in", "for",
}
# Giữ biến một ký tự vì trong toán "x", "y", "n"... là tín hiệu quan trọng.
_SINGLE_KEEP = set("xyzabcmntuvw")


def tokenize(text: str) -> list[str]:
    normalized = unicodedata.normalize("NFKC", str(text or "")).lower()
    normalized = (
        normalized.replace("−", "-")
        .replace("–", "-")
        .replace("×", "*")
        .replace("÷", "/")
        .replace("\\", " ")
    )
    tokens = []
    for token in _TOKEN_RE.findall(normalized):
        if token in _STOP or len(token) == 0:
            continue
        if (
            len(token) == 1
            and token.isalpha()
            and token not in _SINGLE_KEEP
        ):
            continue
        if len(token) == 1 and not token.isalnum() and token not in "+-*/^=<>()":
            continue
        tokens.append(token)
    return tokens


class BM25Index:
    def __init__(
        self,
        documents: Sequence[str],
        *,
        k1: float = 1.5,
        b: float = 0.75,
    ) -> None:
        self.documents = list(documents)
        self.k1 = float(k1)
        self.b = float(b)
        self._tokenized = [tokenize(doc) for doc in self.documents]
        self._lengths = [len(tokens) for tokens in self._tokenized]
        self.doc_count = len(self._tokenized)
        self.avg_length = (
            sum(self._lengths) / self.doc_count if self.doc_count else 0.0
        )
        self._freqs = [Counter(tokens) for tokens in self._tokenized]
        df: Counter[str] = Counter()
        for freq in self._freqs:
            df.update(freq.keys())
        self._idf = {
            term: math.log(1 + (self.doc_count - count + 0.5) / (count + 0.5))
            for term, count in df.items()
        }

    def search(self, query: str, top_k: int = 40) -> list[tuple[int, float]]:
        tokens = tokenize(query)
        if not tokens or not self.doc_count:
            return []
        scores: list[tuple[int, float]] = []
        for index, freq in enumerate(self._freqs):
            length = self._lengths[index] or 1
            score = 0.0
            for token in tokens:
                tf = freq.get(token, 0)
                if not tf:
                    continue
                idf = self._idf.get(token, 0.0)
                denom = tf + self.k1 * (
                    1 - self.b + self.b * length / (self.avg_length or 1)
                )
                score += idf * tf * (self.k1 + 1) / (denom or 1)
            if score > 0:
                scores.append((index, score))
        scores.sort(key=lambda item: item[1], reverse=True)
        return scores[: max(1, int(top_k))]


def rank_ids(results: Iterable[tuple[int, float]]) -> list[int]:
    return [int(index) for index, _ in results]
