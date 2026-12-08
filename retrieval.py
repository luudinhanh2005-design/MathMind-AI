"""Truy xuất bài toán tương tự từ FAISS, có lọc/boost theo nhãn.

Thiết kế:
- Load model + index + documents một lần (lazy singleton).
- Lấy nhiều ứng viên (candidate_k), rerank theo cosine + độ trùng nhãn.
- Nhãn của query được suy ra từ "đồng thuận" của các ứng viên, vì classifier
  hiện tại được viết cho đề tiếng Anh còn dữ liệu truy vấn là tiếng Việt.
- Dedupe đề bài trùng nhau và cắt lời giải quá dài trước khi đưa vào prompt.
"""

from __future__ import annotations

import json
import re
import threading
from collections import Counter
from copy import deepcopy
from dataclasses import dataclass, field
from typing import Iterable, Sequence

import faiss
import numpy as np
from sentence_transformers import SentenceTransformer

from config import (
    DEDUPE,
    DOCUMENTS_PATH,
    EMBEDDING_MODEL,
    INDEX_PATH,
    LABEL_BOOST,
    LEXICAL_BOOST,
    MAX_CONTEXT_CHARS,
    MIN_SCORE,
    RAG_BACKEND,
    RAG_BM25_ENABLED,
    RAG_RERANKER_ALLOW_DOWNLOAD,
    RAG_RERANKER_ENABLED,
    RAG_RERANKER_MODEL,
    RAG_RERANKER_TOP_N,
    RAG_RRF_K,
    TOP_K,
    VECTOR_CONFIG_PATH,
)

CANDIDATE_K = 40
CONSENSUS_THRESHOLD = 0.30
MAX_CONSENSUS_LABELS = 3

STOPWORDS = {
    "và", "của", "là", "cho", "có", "các", "một", "tính", "tìm", "giải",
    "bao", "nhiêu", "giá", "trị", "số", "hãy", "được", "trong", "với",
    "thì", "nếu", "khi", "để", "từ", "này", "đó", "những", "theo", "ra",
    "vào", "lên", "xuống", "bằng", "hay", "hoặc", "nhưng", "vì", "nên",
    "ở", "tại", "đã", "đang", "sẽ", "không", "cần", "phải", "gì", "nào",
    "sao", "đâu", "ai", "cái", "con", "chiếc", "người", "ta", "chúng",
    "mình", "bạn", "em", "anh", "chị", "ông", "bà", "họ", "nó", "đi",
    "đến", "rồi", "cũng", "chỉ", "còn", "rất", "quá", "lắm", "nhất",
    "hơn", "kém", "mấy", "vậy", "thế", "nhé", "nha", "ơi", "hỏi", "làm",
}

_TOKEN_RE = re.compile(r"[0-9a-zA-ZÀ-ỹ]+", re.UNICODE)


@dataclass
class Document:
    id: int
    problem: str
    solution: str
    labels: list[str] = field(default_factory=list)
    score: float = 0.0
    cosine_score: float = 0.0
    lexical_score: float = 0.0
    subject: str = ""
    type: str = ""
    level: str = ""
    has_diagram: bool = False
    diagram_code: str = ""

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "problem": self.problem,
            "solution": self.solution,
            "labels": self.labels,
            "score": round(self.score, 6),
            "cosine_score": round(self.cosine_score, 6),
            "lexical_score": round(self.lexical_score, 6),
            "subject": self.subject,
            "type": self.type,
            "level": self.level,
            "has_diagram": self.has_diagram,
        }


def _normalize_text(text: str) -> str:
    text = re.sub(r"\s+", " ", str(text)).strip().lower()
    return text


def _content_tokens(text: str) -> set[str]:
    tokens = {token.lower() for token in _TOKEN_RE.findall(str(text))}
    return {token for token in tokens if token not in STOPWORDS}


def _token_weight(token: str) -> float:
    if token.isdigit():
        return 0.4
    return 1.0 if len(token) >= 3 else 0.5


def _lexical_from_tokens(query_tokens: set[str], document_tokens: set[str]) -> float:
    """Phiên bản nhanh của lexical_similarity khi đã có token set."""
    if not query_tokens:
        return 0.0
    total = sum(_token_weight(token) for token in query_tokens)
    if total <= 0:
        return 0.0
    matched = sum(
        _token_weight(token)
        for token in query_tokens
        if token in document_tokens
    )
    return matched / total


def lexical_similarity(query: str, document: str) -> float:
    """Tỉ lệ trọng số token nội dung của query xuất hiện trong document."""
    query_tokens = _content_tokens(query)
    if not query_tokens:
        return 0.0
    return _lexical_from_tokens(query_tokens, _content_tokens(document))


class Retriever:
    def __init__(
        self,
        model_name: str = EMBEDDING_MODEL,
        index_path=INDEX_PATH,
        documents_path=DOCUMENTS_PATH,
        config_path=VECTOR_CONFIG_PATH,
        min_score: float = MIN_SCORE,
        label_boost: float = LABEL_BOOST,
        lexical_boost: float = LEXICAL_BOOST,
        hybrid: bool | None = None,
        bm25_enabled: bool | None = None,
        reranker_enabled: bool | None = None,
    ) -> None:
        self.model_name = model_name
        self.index_path = index_path
        self.documents_path = documents_path
        self.config_path = config_path
        self.min_score = min_score
        self.label_boost = label_boost
        self.lexical_boost = lexical_boost
        self.hybrid = (
            str(RAG_BACKEND).strip().lower() == "hybrid"
            if hybrid is None
            else bool(hybrid)
        )
        self.bm25_enabled = (
            bool(RAG_BM25_ENABLED) if bm25_enabled is None else bool(bm25_enabled)
        )
        self.reranker_enabled = (
            bool(RAG_RERANKER_ENABLED)
            if reranker_enabled is None
            else bool(reranker_enabled)
        )

        self._model: SentenceTransformer | None = None
        self._index = None
        self._documents: list[dict] | None = None
        self._doc_token_sets: list[set[str]] | None = None
        self._bm25 = None
        self._reranker_note = ""
        self.last_retrieval: dict = {}
        self._loaded = False
        # Cache kết quả retrieve (query giống hệt nhau) để bỏ qua embedding/FAISS.
        self._query_cache: dict[tuple, list[Document]] = {}
        self._query_lock = threading.Lock()
        self._query_cache_max = 128

    # ------------------------------------------------------------------
    # Load
    # ------------------------------------------------------------------
    def _load(self) -> None:
        if self._loaded:
            return

        with self.config_path.open(encoding="utf-8") as f:
            config = json.load(f)
        with self.documents_path.open(encoding="utf-8") as f:
            documents = json.load(f)

        model_name = self.model_name or config.get("model_name", EMBEDDING_MODEL)
        self._model = SentenceTransformer(model_name)
        self._index = faiss.read_index(str(self.index_path))
        self._documents = documents
        # Tokenize một lần lúc load, không tokenize lại 40 ứng viên mỗi query.
        self._doc_token_sets = [
            _content_tokens(str(raw.get("problem", ""))) for raw in documents
        ]
        if self.hybrid and self.bm25_enabled:
            try:
                from ai_engine.rag.bm25 import BM25Index

                corpus = [
                    f"{raw.get('problem', '')} {str(raw.get('solution', ''))[:1200]}"
                    for raw in documents
                ]
                self._bm25 = BM25Index(corpus)
            except Exception as error:  # noqa: BLE001 - hybrid lỗi: vẫn dùng FAISS
                self._bm25 = None
                self.last_retrieval = {"bm25_error": type(error).__name__}
        self._loaded = True

    @property
    def size(self) -> int:
        self._load()
        return len(self._documents or [])

    # ------------------------------------------------------------------
    # Retrieve
    # ------------------------------------------------------------------
    def retrieve(
        self,
        query: str,
        top_k: int = TOP_K,
        label_filter: Sequence[str] | None = None,
        min_score: float | None = None,
        dedupe: bool = DEDUPE,
        candidate_k: int = CANDIDATE_K,
        drop_below_min_score: bool = True,
        subject_filter: Sequence[str] | None = None,
        type_filter: Sequence[str] | None = None,
        level_filter: Sequence[str] | None = None,
    ) -> list[Document]:
        """Trả về top_k tài liệu, điểm giảm dần.

        - label_filter: nếu truyền vào, ưu tiên tài liệu có nhãn này.
        - subject_filter/type_filter/level_filter: chỉ giữ tài liệu khớp
          metadata (dùng cho bài hình học hoặc bài khó).
        - min_score: ngưỡng cosine tối thiểu (mặc định lấy từ config).
        - dedupe: bỏ đề bài trùng nhau sau khi rerank.
        """
        self._load()
        assert self._model is not None and self._index is not None
        if not str(query).strip():
            return []

        threshold = self.min_score if min_score is None else min_score
        candidate_k = max(candidate_k, top_k)
        if subject_filter or type_filter or level_filter:
            candidate_k = max(candidate_k, 120)

        cache_key = (
            _normalize_text(query),
            int(top_k),
            round(float(threshold), 6),
            bool(dedupe),
            int(candidate_k),
            tuple(label_filter or []),
            tuple(subject_filter or []),
            tuple(type_filter or []),
            tuple(level_filter or []),
            bool(drop_below_min_score),
        )
        with self._query_lock:
            cached = self._query_cache.get(cache_key)
        if cached is not None:
            return deepcopy(cached)

        query_vector = self._model.encode(
            [query],
            normalize_embeddings=True,
            convert_to_numpy=True,
        ).astype("float32")
        query_tokens = _content_tokens(query)

        scores, indices = self._index.search(query_vector, candidate_k)

        candidates: list[Document] = []
        for cosine, idx in zip(scores[0], indices[0]):
            if idx == -1 or self._documents is None:
                continue
            raw = self._documents[int(idx)]
            doc_index = int(idx)
            if (
                self._doc_token_sets is not None
                and 0 <= doc_index < len(self._doc_token_sets)
            ):
                lexical_score = _lexical_from_tokens(
                    query_tokens, self._doc_token_sets[doc_index]
                )
            else:
                lexical_score = lexical_similarity(query, raw.get("problem", ""))
            candidates.append(
                Document(
                    id=int(idx),
                    problem=str(raw.get("problem", "")),
                    solution=str(raw.get("solution", "")),
                    labels=list(raw.get("labels", [])),
                    cosine_score=float(cosine),
                    score=float(cosine),
                    lexical_score=lexical_score,
                    subject=str(raw.get("subject", "") or ""),
                    type=str(raw.get("type", "") or ""),
                    level=str(raw.get("level", "") or ""),
                    has_diagram=bool(raw.get("has_diagram", False)),
                    diagram_code=str(raw.get("diagram_code", "") or ""),
                )
            )

        if not candidates and not (self.hybrid and self._bm25 is not None):
            return []

        if self.hybrid and self._bm25 is not None:
            candidates = self._hybrid_candidates(
                query=query,
                query_vector=query_vector,
                query_tokens=query_tokens,
                dense=candidates,
                candidate_k=candidate_k,
            )

        candidates = self._filter_metadata(
            candidates,
            subject_filter=subject_filter,
            type_filter=type_filter,
            level_filter=level_filter,
        )
        if not candidates:
            return []

        # Nhãn mục tiêu: ưu tiên filter do người dùng truyền, nếu không thì
        # suy ra từ đồng thuận của các ứng viên đủ điểm.
        target_labels = list(label_filter or [])
        if not target_labels:
            eligible = [c for c in candidates if c.cosine_score >= threshold]
            target_labels = self._consensus_labels(eligible or candidates)

        target_set = set(target_labels)
        for doc in candidates:
            boost = 0.0
            overlap = len(target_set.intersection(doc.labels))
            if target_set and overlap:
                boost += self.label_boost * (overlap / len(target_set))
            # Khớp từ khoá toán có trọng số cao hơn cosine một chút, giúp các
            # câu ngắn như "diện tích hình tròn" không bị bài cùng động từ lấn.
            boost += self.lexical_boost * doc.lexical_score
            # Hybrid RRF đóng góp thêm tín hiệu xếp hạng, không thay cosine.
            boost += 0.15 * float(getattr(doc, "rrf_score", 0.0) or 0.0)
            doc.score = doc.cosine_score + boost

        candidates.sort(key=lambda d: (d.score, d.cosine_score), reverse=True)
        candidates = self._maybe_rerank(query, candidates)
        if self.last_retrieval:
            self.last_retrieval["reranker"] = self._reranker_note or "disabled"

        if drop_below_min_score:
            # Giữ tối thiểu top_k nếu tất cả đều dưới ngưỡng? Không: pipeline
            # cần biết khi nào không có ngữ cảnh phù hợp.
            candidates = [c for c in candidates if c.cosine_score >= threshold]

        if dedupe:
            candidates = self._dedupe(candidates)

        result = candidates[:top_k]
        with self._query_lock:
            if len(self._query_cache) >= self._query_cache_max:
                self._query_cache.pop(next(iter(self._query_cache)))
            self._query_cache[cache_key] = deepcopy(result)
        return result

    def _make_document(
        self,
        index: int,
        raw: dict,
        query: str,
        cosine: float,
        query_tokens: set[str] | None = None,
    ) -> Document:
        doc_index = int(index)
        if (
            self._doc_token_sets is not None
            and 0 <= doc_index < len(self._doc_token_sets)
        ):
            lexical_score = _lexical_from_tokens(
                query_tokens or _content_tokens(query),
                self._doc_token_sets[doc_index],
            )
        else:
            lexical_score = lexical_similarity(query, raw.get("problem", ""))
        return Document(
            id=doc_index,
            problem=str(raw.get("problem", "")),
            solution=str(raw.get("solution", "")),
            labels=list(raw.get("labels", [])),
            cosine_score=float(cosine),
            score=float(cosine),
            lexical_score=lexical_score,
            subject=str(raw.get("subject", "") or ""),
            type=str(raw.get("type", "") or ""),
            level=str(raw.get("level", "") or ""),
            has_diagram=bool(raw.get("has_diagram", False)),
            diagram_code=str(raw.get("diagram_code", "") or ""),
        )

    def _cosine_for(self, index: int, query_vector) -> float:
        """Tính cosine cho ứng viên BM25 không nằm trong top FAISS."""
        if self._index is None:
            return 0.0
        try:
            vector = self._index.reconstruct(int(index))
            return float(
                np.dot(
                    np.asarray(vector, dtype="float32").reshape(-1),
                    np.asarray(query_vector, dtype="float32").reshape(-1),
                )
            )
        except Exception:  # noqa: BLE001 - index không hỗ trợ reconstruct
            return 0.0

    def _hybrid_candidates(
        self,
        *,
        query: str,
        query_vector,
        query_tokens: set[str],
        dense: list[Document],
        candidate_k: int,
    ) -> list[Document]:
        """Hợp nhất FAISS + BM25 bằng RRF, giữ cosine để gate/ngưỡng cũ."""
        if self._bm25 is None or self._documents is None:
            return dense
        bm25_hits = self._bm25.search(query, top_k=max(candidate_k, 120))
        bm25_docs: dict[int, Document] = {}
        for index, _score in bm25_hits:
            if index < 0 or index >= len(self._documents):
                continue
            raw = self._documents[index]
            bm25_docs[index] = self._make_document(
                index,
                raw,
                query,
                self._cosine_for(index, query_vector),
                query_tokens,
            )
        by_id: dict[int, Document] = {doc.id: doc for doc in dense}
        by_id.update(bm25_docs)  # BM25 version có cosine/reconstruct chính xác
        if not by_id:
            return dense

        from ai_engine.rag.fusion import fuse, normalize

        dense_ids = [doc.id for doc in sorted(dense, key=lambda d: d.cosine_score, reverse=True)]
        bm25_ids = [index for index, _ in bm25_hits]
        fused = fuse([dense_ids, bm25_ids], k=RAG_RRF_K, weights={0: 1.0, 1: 0.8})
        fused_scores = normalize(dict(fused))
        result: list[Document] = []
        for doc_id, _rrf in fused:
            doc = by_id.get(doc_id)
            if doc is None:
                continue
            doc.rrf_score = fused_scores.get(doc_id, 0.0)  # type: ignore[attr-defined]
            doc.score = doc.cosine_score + 0.15 * doc.rrf_score
            result.append(doc)
        self.last_retrieval = {
            "backend": "hybrid",
            "dense_candidates": len(dense),
            "bm25_candidates": len(bm25_hits),
            "fused_candidates": len(result),
            "rrf_k": RAG_RRF_K,
        }
        return result

    def _maybe_rerank(self, query: str, candidates: list[Document]) -> list[Document]:
        if not self.reranker_enabled or not candidates:
            return candidates
        try:
            from ai_engine.rag import reranker

            top_n = min(len(candidates), max(1, RAG_RERANKER_TOP_N))
            order, note = reranker.rerank(
                query,
                [doc.problem for doc in candidates[:top_n]],
                model_name=RAG_RERANKER_MODEL,
                allow_download=RAG_RERANKER_ALLOW_DOWNLOAD,
                top_n=top_n,
            )
            self._reranker_note = note
            head = candidates[:top_n]
            tail = candidates[top_n:]
            return [head[index] for index in order if 0 <= index < len(head)] + tail
        except Exception as error:  # noqa: BLE001
            self._reranker_note = f"error: {type(error).__name__}"
            return candidates

    def _consensus_labels(self, candidates: Iterable[Document]) -> list[str]:
        counts: Counter[str] = Counter()
        docs = list(candidates)
        for doc in docs:
            counts.update(set(doc.labels))
        if not docs:
            return []
        n = len(docs)
        labels = [
            label
            for label, count in counts.most_common()
            if count / n >= CONSENSUS_THRESHOLD
        ]
        return labels[:MAX_CONSENSUS_LABELS]

    @staticmethod
    def _filter_metadata(
        documents: Sequence[Document],
        subject_filter: Sequence[str] | None = None,
        type_filter: Sequence[str] | None = None,
        level_filter: Sequence[str] | None = None,
    ) -> list[Document]:
        subjects = {item.lower() for item in (subject_filter or [])}
        types = {item.lower() for item in (type_filter or [])}
        levels = {item.lower() for item in (level_filter or [])}

        result: list[Document] = []
        for doc in documents:
            if subjects and doc.subject.lower() not in subjects:
                continue
            if types and doc.type.lower() not in types:
                continue
            if levels and doc.level.lower() not in levels:
                continue
            result.append(doc)
        return result

    @staticmethod
    def _dedupe(documents: Sequence[Document]) -> list[Document]:
        seen: set[str] = set()
        result: list[Document] = []
        for doc in documents:
            key = _normalize_text(doc.problem)
            if key in seen:
                continue
            seen.add(key)
            result.append(doc)
        return result

    # ------------------------------------------------------------------
    # Format cho prompt
    # ------------------------------------------------------------------
    @staticmethod
    def format_context(
        documents: Sequence[Document],
        max_solution_chars: int = MAX_CONTEXT_CHARS,
        include_answer: bool = True,
    ) -> str:
        """Định dạng các bài tham khảo thành khối "Đề → Lời giải → Đáp án".

        Nêu đáp án cuối riêng giúp model bám đúng dạng kết quả cần trả về,
        thay vì phải tự đoán từ một đoạn lời giải dài. Đặt ``include_answer=False``
        để ẩn đáp án bài tham khảo (A/B test tránh neo đáp án sai).
        """
        from math_utils import extract_boxed

        blocks: list[str] = []
        for index, doc in enumerate(documents, start=1):
            solution = doc.solution.strip()
            answer = extract_boxed(solution)
            if len(solution) > max_solution_chars:
                solution = solution[:max_solution_chars].rstrip() + " ..."
            meta = "/".join(item for item in (doc.type, doc.level) if item)
            header = f"[{index}] Đề" + (f" ({meta})" if meta else "")
            lines = [f"{header}: {doc.problem.strip()}"]
            if solution:
                lines.append(f"    Lời giải: {solution}")
            if answer and include_answer:
                lines.append(f"    Đáp án cuối: {answer}")
            blocks.append("\n".join(lines))
        return "\n\n".join(blocks)


_default_retriever: Retriever | None = None


def get_retriever(**kwargs) -> Retriever:
    global _default_retriever
    if _default_retriever is None:
        _default_retriever = Retriever(**kwargs)
    return _default_retriever
