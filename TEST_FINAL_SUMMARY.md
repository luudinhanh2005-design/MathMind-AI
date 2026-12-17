# FINAL TEST SUMMARY — Math Constraints

## Trạng thái: 1558/1558 tests pass

```powershell
.\.venv\Scripts\python.exe -m pytest tests -p no:cacheprovider -W ignore
# 1558 passed in ~113s
```

Bao gồm 124 case của `tests/test_math_constraints.py` và 4 case ALG-04/05:

- `test_alg04_system_claim_fail_and_pass`
- `test_alg04_from_text_vietnamese`
- `test_alg05_quadratic_claim_three_states`
- `test_alg05_from_text_vietnamese`

## Đã hoàn thành

1. **`math_constraints/parser.py`** — `extract_boxed_answers` (brace lồng),
   `parse_answer_candidates` (ưu tiên boxed), `extract_equations` (bỏ stopword
   tiếng Việt), `parse_expression` (`^`→`**`, `3x`→`3*x`).
2. **`math_constraints/step_verifier.py`** — so tập nghiệm bằng SymPy:
   `STEP-01` mất nghiệm, `STEP-02` nghiệm ngoại lai, `STEP-03` chia cho biểu
   thức chứa ẩn thiếu điều kiện, `STEP-04` nhân bất phương trình với biểu thức
   chưa xét dấu. Dòng điều kiện (`x ≠ 0`) và bất đẳng thức được xử lý.
   - `log(x)` không ghi cơ số được thử thêm quy ước cơ số 10 (phổ thông VN)
     trước khi kết luận FAIL; `ln`/`log_{n}` giữ nguyên.
   - Các dòng liệt kê nghiệm liên tiếp (`x = 2`, `x = -2`) được gộp thành một
     tập; dòng chỉ chứa `\boxed{...}` không tính là bước biến đổi.
3. **`math_constraints/answer_extractor.py`** — bóc `\boxed{}` (brace lồng),
   bỏ `\text{}`, đa nghiệm (`x_1=1, x_2=2`, `1; 2`, `\{1;2\}`, `S={1,2}`,
   `x = \pm 2`, `\text{hoặc}`), cặp `(x,y)=(1,2)`, phân số/căn bậc hai,
   bỏ `<think>`, giữ giá trị chính xác (`sqrt(2)`).
   - Chuỗi có dấu hiệu thô nhưng không bóc được → `EXT-00 UNKNOWN` thay vì
     fallback đáp án thô (tránh chấm oan).
4. **`math_constraints/self_correction.py`** — `build_retry_prompt` +
   `solve_with_self_correction` (PASS > UNKNOWN > FAIL).
5. **`math_constraints/observability.py`** — log JSONL + `summarize_unknown`
   (unknown_rate, by_rule, top_unknown_rules).
6. **Pipeline** — `evaluate_answer(..., solution=..., variable=...)` chạy thêm
   stage `steps`; stage `answer` tự chuẩn hoá đầu ra LLM thô.
7. **Nối production** — `verifier.verify_answer(question, solution, final_answer)`
   dùng `solution`; node `verify` và math tools truyền lời giải; STEP chạy cả
   khi pipeline tắt. Bật/tắt bằng `MATH_CONSTRAINTS_STEPS` (mặc định bật).
8. **CLI** — `tools/quick_test.py` (rule + latency + `--stats`),
   `tools/filter_sft_data.py` (lọc SFT chỉ giữ PASS, JSON/JSONL).

## Test mới

- `tests/test_answer_extractor.py`
- `tests/test_step_verifier.py`
- `tests/test_observability_self_correction.py`
- `tests/test_sft_filter.py`

Tổng: 72 test mới so với mốc 1485, toàn bộ pass.

## Còn lại (chưa làm)

- Web UI xem rule/latency/UNKNOWN (mới có CLI + log JSONL).
- Self-correction nối vào retry của orchestration (hiện là API thư viện).
- P0/P1 hình học: Proof Obligation Tracking, Geometry Proof Planner,
  Geometry Theorem Engine, Solution Consistency Checker.
- Interval `x \in (1; 2)` / `x \in [1; 2]` chưa bóc (đang trả `EXT-00 UNKNOWN`).
