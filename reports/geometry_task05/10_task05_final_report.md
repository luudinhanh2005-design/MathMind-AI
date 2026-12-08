# 10 — TASK 05 Final Report

## Tổng kết
TASK 05 hoàn thành phần observability, evaluator audit, offline rescoring, manifest, và báo cáo reproducibility. Không mở rộng solver, không đổi target extraction/solver eligibility/verifier acceptance, không đổi dataset/RAG/generation params.

## Thay đổi thực tế (có kiểm soát)
1. `rag_pipeline.py`: thêm `geometry_trace` per-question (observability only). Không đổi điều kiện promote.
2. `evaluate_rag.py`: ghi `geometry_trace` vào predictions + ghi `manifest.json` + import `platform/sys`.
3. `answer_equivalence.py`: fix bug normalization `\mbox{}` (chứng minh bằng test + offline rescoring). Không thay đổi logic tương đương toán học.
4. `scripts/offline_rescore.py`: công cụ rescoring độc lập.
5. `scripts/geometry_trace_summary.py`: tổng hợp trace cho run mới.
6. `tests/test_answer_equivalence_task05.py`: test tái hiện/guard.
7. Reports: `reports/geometry_task05/01..10`.

## 12 câu hỏi bắt buộc

### 1. Geometry Solver thực sự được kích hoạt trên bao nhiêu câu?
**Không thể truy hồi lịch sử** cho 2 run cũ (`v5_clean_norag_20261207`, `task03_v5_norag_nocache_20261208`) vì không có geometry trace per-question. Observability mới chỉ áp dụng cho run sau TASK 05.

### 2. Bao nhiêu câu Solver trả về SOLVED?
**UNKNOWN cho run cũ** (không có trace). Run mới sẽ có trong `geometry_trace.solver_status`.

### 3. Bao nhiêu câu được Verifier xác nhận?
Theo verifier pipeline-level trong report cũ: baseline verified 3, task03 verified 5. Nhưng đây không phải "geometry solver verified promoted count" per-question trace. **Không có trace per-question lịch sử**.

### 4. Bao nhiêu câu Solver được promote vào final answer?
**UNKNOWN cho run cũ**. Cần run mới có `geometry_trace.solver_promoted`.

### 5. Có câu nào Solver gây regression không? Có bằng chứng gì?
**Không có bằng chứng trực tiếp**. 6 regressions baseline->task03 là biến động đáp án LLM (cùng model/prompt, no-RAG), nhưng không có trace cho biết solver có inject reference hay không. Không được kết luận solver gây/không gây regression từ dữ liệu hiện có.

### 6. Trong 13 câu UNPARSEABLE, bao nhiêu câu do Model, Answer Extraction, Evaluator?
Phân loại theo bằng chứng (`03_unparseable_root_cause.csv`, `04_evaluator_audit.md`):
- **Model (no final answer / formula / refusal): 6** (3211, 3268, 3190, 3082, 3037, 3330)
- **Model invalid format (LaTeX hỏng): 1** (3140) — lỗi model format; evaluator đúng khi không parse.
- **Evaluator parse/normalization issue: 6** (3254, 3218, 3058, 3114, 3142, 3188). Trong đó **1** là false-negative thật (3254, \mbox unit). **5** là parse failure nhưng đáp án sai (nếu parse được sẽ là FAIL, không phải PASS).
- **Answer extraction failure riêng:** không tách riêng được bằng log extraction; không có bằng chứng vượt ngoài nhóm trên. Ghi nhận: INSUFFICIENT_EVIDENCE cho extraction-layer riêng.

### 7. Có evaluator false negative nào được chứng minh?
**Có 1 case chứng minh:** id 3254 (`144 \mbox{ m}^3` vs `144\text{ m}^3`) — UNPARSEABLE do thiếu nhận diện `\mbox` trong `_LATEX_UNIT_RE`. Sau fix + test: PASS. Không phải đáp án sai được nâng điểm.

### 8. Offline rescoring làm thay đổi bao nhiêu kết quả?
- TASK 03: **1/100** (3254 UNPARSEABLE -> PASS). PASS 36->37, UNPARSEABLE 13->12, FAIL giữ nguyên.
- Baseline: **1/100** (3254 UNPARSEABLE -> PASS). PASS 34->35.
- Không có regression.

### 9. Có thể tái lập benchmark hiện tại đến mức nào?
**Tái lập một phần.** Dataset/prompt/model name-size-ftype xác nhận được. Nhưng run cũ thiếu git_commit (TASK 03 unknown), thiếu model sha256, thiếu generation seed/temperature evidence, và có dấu hiệu nondeterminism (8 improved / 6 regressed giữa 2 run). Manifest mới cải thiện tái lập cho run tương lai.

### 10. Cần làm gì trong TASK 06 để cải thiện accuracy thực chất?
Theo bằng chứng TASK 04/05:
- P0: chạy benchmark mới có geometry trace để biết solver có cover không; chuẩn hóa deterministic config (temperature/seed nếu runtime hỗ trợ); rerun nhỏ 20 câu x2.
- P1: sửa prompt để ép final answer (giảm refusal/formula/format UNPARSEABLE); cải thiện LaTeX->sympy parsing cho \frac/\sqrt để chấm đúng hơn (sẽ biến 5 UNPARSEABLE sai thành FAIL, không tăng accuracy giả).
- P1: chỉ sau khi có trace coverage, mở rộng solver subtype có guard + A/B.
- P2: data/fine-tune cho L4-L5 (5%/25%).

## Tiêu chí hoàn thành (self-check)
- Observability per-question: **có cho run mới** (code + schema + summary script). Lịch sử cũ: không truy hồi được (đã ghi rõ).
- Phân biệt solver không chạy/abstain/chạy: **có trong trace schema**.
- Biết solver promoted hay không: **có (`solver_promoted`)**.
- 13 UNPARSEABLE: **đã phân tích đầy đủ** (1 evaluator bug proven, 5 parse-fail-but-wrong-answer, 6 model failures, 1 model format).
- Evaluator unit tests: **có**.
- Offline rescoring không đổi predictions gốc: **có**.
- Manifest: **có**.
- Nondeterminism report: **có (quan sát + hạn chế)**.
- Regression tests: **163 passed**.
- Đề xuất TASK 06: **có**.

## Giới hạn trung thực
- Không chạy 2x100 controlled repeat.
- Không có solver trace lịch sử.
- Chưa chứng minh tác động solver lên accuracy.
- Không tự ý nâng accuracy bằng evaluator nới lỏng; chỉ sửa bug \mbox có bằng chứng.
