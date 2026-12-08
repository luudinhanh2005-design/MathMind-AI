# Phân tích lỗi – Clean baseline v5

- Run ID: `smoke_verify`
- Model: `Qwen3-4B-math-v5-merged-Q4_K_M`
- Provider: `local`
- RAG: `tắt`
- Số câu: 2/2 chấm được, lỗi runtime: 0
- Accuracy: **0.00%**
- Legacy accuracy: 0.00%
- Bộ chấm: PASS=0, FAIL=2, UNPARSEABLE=0
- Evaluator sửa được false negative: 0 câu

## Theo Level

| Level | n | Đúng | Accuracy |
|---|---|---|---|
| Level 4 | 2 | 0 | 0.00% |

## Theo nhóm hình học

| Nhóm | n | Đúng | Accuracy |
|---|---|---|---|
| circle | 1 | 0 | 0.00% |
| triangle | 1 | 0 | 0.00% |

## Theo nguyên nhân

| Nguyên nhân | n |
|---|---|
| input_representation_candidate | 1 |
| model_error | 1 |

## Danh sách câu sai / cần soát

| ID | Level | Hình | Nhóm | Đáp án chuẩn | Model trả | Verdict | Nguyên nhân |
|---|---|---|---|---|---|---|---|
| 3199 | Level 4 | có | circle | `80` | `120` | FAIL | input_representation_candidate |
| 3259 | Level 4 | không | triangle | `106^\circ` | `74^\circ` | FAIL | model_error |

## Câu UNPARSEABLE (cần soát tay)

Không có.
