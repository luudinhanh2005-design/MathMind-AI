# Báo cáo Baseline — P0 (Qwen3-4B Math + LoRA, GGUF + llama.cpp)

Thời gian chạy: 2026-11-21 23:35:36 → 2026-11-22 04:12:26 (P0 chạy 2 lần do server crash giữa chừng ở MIX100)
Model: `Qwen3-4B-math-merged-Q4_K_M` (GGUF Q4_K_M qua llama.cpp, port 8381)
Commit: `ca08f84` | Prompt: `b367df35` | Provider: `local` (llama.cpp backend)

## Tổng hợp các bộ eval (P0)

| Bộ eval | Số câu | Correct | Accuracy | Verified | Failed | Unverified | Retried | Truncated |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `rag_eval_geometry` | 100 | 21 | **21.00%** | 3 | 0 | 87 | 2 | 0 |
| `rag_eval_hard` | 150 | 22 | **14.67%** | 0 | 1 | 126 | 3 | 0 |
| `rag_eval_mix100` | 100 | 40 | **40.00%** | 5 | 0 | 90 | 3 | 0 |
| **Tổng** | **350** | **83** | **23.71%** | **8** | **1** | **303** | **8** | **0** |

> Lưu ý: accuracy chỉ tính câu có prediction (không tính lỗi). Tổng đúng = 21 + 22 + 40 = 83/350.

## Chi tiết theo bộ

### 1. `rag_eval_geometry` — 100 câu hình học (ưu tiên số 1)

- **Correct: 21/100 (21.00%)** — khả năng giải hình học còn rất thấp.
- **Verified: 3 (3%)**, Failed: 0, Unverified: 87, Retried: 2.
- Theo độ khó Level: L1 40%, L2 20%, L3 30%, L4 10%, L5 5%.
- Theo độ khó: easy 21 câu → 19.05%, hard 79 câu → 21.52%.

### 2. `rag_eval_hard` — 150 câu khó (word problem / đại số + geometry)

- **Correct: 22/150 (14.67%)** — mức thấp nhất trong các bộ.
- **Verified: 0 (0%)**, Failed: 1, Unverified: 126, Retried: 3.
- Theo độ khó: Level 4 → 21.33%, Level 5 → 8.00%.
- Theo độ khó: easy 38 câu → 31.58%, hard 112 câu → 8.93%.

### 3. `rag_eval_mix100` — 100 câu trộn

- **Correct: 40/100 (40.00%)** — cao hơn các bộ riêng lẻ, cho thấy phần lớn câu dễ.
- **Verified: 5 (5%)**, Failed: 0, Unverified: 90, Retried: 3.

## Các chỉ số chung (5 chỉ số chính)

1. **Correct (đúng)**: tổng hợp đúng của các bộ.
   - geometry: 21/100 | hard: 22/150 | mix100: 40/100 | tổng: 83/350 (**23.71%**).
2. **Verified (kiểm chứng)**: model có đáp án được verifier công nhận.
   - geometry: 3/100, hard: 0/150, mix100: 5/100 → tổng **8/350 (2.29%)**.
3. **Failed (thất bại)**: verifier kết luận đáp án sai.
   - geometry: 0, hard: 1, mix100: 0 → tổng **1/350**.
4. **Truncated (bị cắt)**: model output quá dài / context chặn.
   - Toàn bộ các bộ đều **0** câu bị cắt.
5. **Đúng format nhưng sai (format OK, giá trị sai)**: các câu model sinh ra có dạng công thức/`$\boxed{...}$` nhưng giá trị không khớp đáp án chuẩn.
   - Cần đối chiếu với predictions CSV; trong các bộ baseline hiện tại: số câu SAI có prediction dạng toán học bị loại ở mức "unverified" do verifier không bắt được cấu trúc.

## Phân tích nhanh

- Tỷ lệ **verified rất thấp** so với accuracy: verifier (hard) thường không parse được câu word problem, nên "unverified" chiếm phần lớn — chưa chắc model thật sự sai.
- **Bộ khó (hard) là điểm yếu nhất** (14.67%), đặc biệt các câu hard thuộc Level 5 (8%).
- **Hình học (geometry)**: chỉ 21% đúng, verified 3% — đây là mảng ưu tiên số 1 trong kế hoạch.
- **Mix100** có accuracy cao hơn nhờ thành phần câu dễ hơn.

## Output

- Báo cáo JSON: `data/evaluation/baseline_{geometry,hard,mix100}.json`
- Dự đoán: `data/evaluation/baseline_{geometry,hard,mix100}.csv`
- Log: `data/evaluation/p0_run.log`, `data/evaluation/p0_run2.log`
- Eval CSV nguồn: `data/evaluation/rag_eval_{geometry,hard,100}.csv`
