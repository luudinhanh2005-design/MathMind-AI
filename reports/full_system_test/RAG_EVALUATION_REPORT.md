# RAG EVALUATION REPORT — MathMind-AI V2

> Thời điểm: 2026-12-03
> Retriever: hybrid FAISS (dense) + BM25 (sparse) + RRF; gate MIN_SCORE=0.45.

## 1. Kết quả (100 câu benchmark)

| Metric | Ungated | Production gate (MIN_SCORE=0.45) |
|---|---|---:|
| Recall@8 | **0.26** | **0.26** |
| MRR | **0.25** | **0.25** |
| Answer Recall@8 | **0.29** | **0.26** |
| Coverage@8 | 1.0 | **0.97** |

- Mean top-1 cosine (gate): 0.6892.

## 2. Theo nhóm (gate)

- Geometry: Recall@8 = 0.85, MRR = 0.8.
- Number theory: Recall@8 = 0.9, MRR = 0.9.
- Các nhóm còn lại: Recall@8 = 0.0 (algebra, calculus, prealgebra, precalculus_graph, probability, advanced_multistep).

## 3. Context budget fix

- Thêm `_fit_documents_to_context` với `MAX_RAG_CONTEXT_CHARS=3600`.
- Sau fix: rag_context_smoke cho thấy context_chars ~3300, docs được trim, provider → `local`, evaluation PASS.

## 4. Kết luận

- Retrieval độ khá thấp cho toán đồ (Recall@8 ~0.26); retrieval mạnh cho geometry/number_theory.
- Context overflow từng gây retrieval-only → đã sửa, chưa regression.

## 5. Hạn chế

- Recall là subject-level mapping, không phải per-question human judgement.
- Answer recall là lower bound (giải tương ứng có thể không có trong corpus).
