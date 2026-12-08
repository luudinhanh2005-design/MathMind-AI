# 21 — Accuracy Improvement Plan (TASK 07.2)

## 1. Cơ sở ưu tiên
- Nguồn: Error Dataset 64 câu (`task06_trace_norag_nocache_20261208`).
- Nguyên tắc: ưu tiên hướng có bằng chứng, kiểm chứng được, chi phí thấp, rủi ro regression thấp. Không fine-tune khi chưa có data chất lượng; không tự động bật RAG.

## 2. Bảng ưu tiên

| Priority | Error group | Evidence count | Proposed solution | Estimated impact | Implementation cost | Verify | Regression risk |
|---:|---|---:|---|---|---|---|---|
| P1 | H. Evaluator `%` normalization | 2 (`3005`,`3434`) + TASK 05 audit | Sửa chuẩn hoá percent trong `answer_equivalence.py` (tách task riêng, có test) | +2 câu/100 (đúng score thực) | Low | Unit tests + rerun affected IDs | Low |
| P1 | B/E. Triangle cevian/inradius/orthocenter | 7 (`3035,3148,3188,3218,3259,3330,3362`) | Mở rộng solver subtype Candidate A (median/centroid/inradius/altitude-foot/angle relations) + SymPy verify | +4–7 câu | Medium | Unit tests + paired benchmark | Low-Med |
| P1 | E/D. Solid/area formula (text-only) | 6 (`3046,3111,3190,3249,3081,3019`) | Solver/SymPy formulas: frustum, box surface, cylinder ratio, displacement; strict input gate | +4–6 câu | Medium | Unit tests + targeted rerun | Low |
| P2 | C/E. Strategy/constraint reasoning | 7 (`2996,3248,3258,3153,3418,3372,3268`) | Prompt/rule-based checklist: triangle inequality, interval boundary, count cases, "minimum not possible" | +3–5 câu | Low-Med | Targeted eval set | Med (prompt drift) |
| P2 | A/E. Question/condition reading | 3 (`3111,3416,3366` target-like) | Prompt constraint extractor + post-check target ("asked for minimum/area/length") | +2–3 câu | Low | Unit tests for extraction | Low |
| P2 | B. Polygon composite | 3 (`3082,3158,3375`) | Candidate B solver subtype (orthogonal decomposition/equiangular closure) | +2–3 câu | Med-High | Unit tests + 20-subset | Med |
| P3 | E. Diagram-dependent geometry | 29 (đa số MEDIUM conf) | Không fine-tune mù; cần diagram-aware pipeline hoặc structured figure input; dùng text-only solver chỉ khi đủ dữ kiện | +3–8 câu (khó đo) | High | New diagram eval | High |
| P3 | RAG knowledge support | 10 câu `rag_can_help=PARTIAL` | RAG chỉ cho công thức/định lý (geometry theorems) khi retrieval chắc chắn; không bật global | +0–2 câu | Med | A/B with gate | Med (noise) |

## 3. Nhóm giải pháp

### Prompt improvement
- Thêm checklist ngắn (không đổi format output): đọc điều kiện ("không nắp", "tối thiểu"), kiểm bất đẳng thức tam giác, kiểm biên khoảng nghiệm, kiểm đơn vị `%`.
- Dùng khi: A/C/G nhẹ. Không dùng để "bịa" dữ kiện hình.

### Solver improvement
- Candidate A (Triangle cevian metrics): `3035,3188,3218,3362` + mở rộng an toàn cho `3259,3148,3330`.
- Candidate B (Polygon composite): `3082,3158,3375`.
- Bắt buộc: feature flag, verifier `VERIFIED` mới promote, log attempted/verified/promoted.

### SymPy/tool improvement
- Kiểm tra số học/đại số: tỷ lệ thể tích (`3081`), displacement (`3019`), hệ phương trình (`3275`), đếm nghiệm có biên (`3372`), tam giác inequality (`3418`,`3258`).
- SymPy có thể verify 61/64 câu lỗi (theo dataset) — nên dùng làm verifier sau khi có biểu thức có cấu trúc.

### Fine-tuning
- Chỉ cân nhắc sau khi có Error Dataset chất lượng cao + fixed evaluator + ổn định benchmark.
- Dữ liệu ưu tiên: diagram-to-relation reasoning, triangle center theorems, constraint reading, multi-step geometry.
- Không fine-tune cho 2 lỗi evaluator.

### Diagram understanding
- 29/64 lỗi phụ thuộc hình. Text-only model hiện tại thiếu tín hiệu hình học.
- Hướng dài hạn: multimodal input hoặc figure parser; ngắn hạn: tránh claim giải diagram-hard.

### RAG improvement
- Không mặc định bật RAG toàn bộ hình học. Chỉ bật khi gate retrieval phù hợp và câu thuộc nhóm công thức/định lý.
- Evidence hiện tại: chỉ 10/64 `rag_can_help=PARTIAL`.

### System improvement
- Fix evaluator `%` (P1, task riêng).
- Tách target-extractor task cho 17 UNSUPPORTED target-extraction IDs.
- Giữ manifest/sampling regime đã harden ở TASK 07.2.

## 4. Thứ tự thực hiện đề xuất (TASK 08/09)
1. Fix evaluator `%` + regression tests (không đổi semantics khác).
2. Ổn định benchmark regime (temp=0.2, 3 repeats, majority/range) — đã có bằng chứng từ 07.1/07.2.
3. Solver Candidate A + SymPy verify gate.
4. Prompt checklist cho condition/target/constraint (A/B tests trên subset).
5. Solver Candidate B.
6. Chỉ sau đó mới xem fine-tune v6 với data đã lọc.