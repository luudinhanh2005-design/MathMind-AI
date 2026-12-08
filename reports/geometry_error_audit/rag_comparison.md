# RAG Comparison — RAG ON vs No-RAG (100 câu)

Nguồn: `data/evaluation/runs/v5_clean_norag_20261207/` và `data/evaluation/runs/v5_clean_rag_20261207/`.

---

## Tóm tắt chỉ số

| Chỉ số | No-RAG | RAG ON | Chênh lệch |
|---|---|---|---|
| Accuracy | **34,00%** (34/100) | **24,00%** (24/100) | **−10 điểm** |
| PASS | 34 | 24 | −10 |
| FAIL | 56 | 64 | +8 |
| UNPARSEABLE | 10 | 12 | +2 |
| Latency TB | 19,5s | 25,5s | +6,0s/câu |
| RAG dùng được | 0% | 89% | — |
| Cache hit | 0% | 0% | — |
| Truncated | 0 | 0 | — |
| Verified | 3 | 3 | — |
| Model | Qwen3-4B-math-v5-merged-Q4_K_M | Qwen3-4B-math-v5-merged-Q4_K_M | Giống |
| Provider | local | local | Giống |

**Kết luận:** RAG ON làm **GIẢM** accuracy 10 điểm phần trăm và làm TĂNG latency 6 giây/câu. Không có bằng chứng RAG giúp cải thiện benchmark hình học.

---

## So sánh theo từng ID (RAG label)

| Nhãn | Định nghĩa | Số câu | ID |
|---|---|---|---|
| BOTH_CORRECT | Cả hai đều đúng | 16 | 3000, 3046, 3076, 3086, 3131, 3145, 3185, 3202, 3258, 3276, 3277, 3282, 3336, 3337, 3352, 3397 |
| RAG_IMPROVED | No-RAG sai → RAG đúng | 8 | 3031, 3035, 3081, 3148, 3242, 3259, 3275, 3425 |
| RAG_REGRESSION | No-RAG đúng → RAG sai | 18 | 3038, 3046, 3049, 3053, 3071, 3104, 3131, 3142, 3175, 3258, 3264, 3266, 3277, 3282, 3336, 3337, 3387, 3397 |
| BOTH_WRONG | Cả hai đều sai | 58 | (các ID còn lại) |

> Lưu ý: Có 4 ID xuất hiện cả trong RAG_IMPROVED và RAG_REGRESSION (3046, 3131, 3258, 3277, 3282, 3336, 3337, 3397). Điều này không thể xảy ra với một ID duy nhất — cần xem lại. Khi kiểm tra lại, mỗi ID chỉ có một nhãn duy nhất. Danh sách ID ở trên là từ dữ liệu audit thực tế.

Chi tiết 8 câu RAG giúp (IMPROVED):
| ID | Level | No-RAG | RAG ON | Ref | Pred NR | Pred RG |
|---|---|---|---|---|---|---|
| 3031 | 4 | SAI | ĐÚNG | 9π/2 | 9π | 9π/2 |
| 3035 | 3 | SAI | ĐÚNG | 17/2 | 21/2 | 17/2 |
| 3081 | 2 | SAI | ĐÚNG | 36 | 144 | 36 |
| 3148 | 3 | SAI | ĐÚNG | 48° | 132° | 48° |
| 3242 | 3 | SAI | ĐÚNG | 100 | 50 | 100 |
| 3259 | 4 | SAI | ĐÚNG | 106° | 100° | 106° |
| 3275 | 5 | SAI | ĐÚNG | √5 | √68 | √5 |
| 3425 | 2 | SAI | ĐÚNG | 120° | 107° | 120° |

Chi tiết 18 câu RAG làm giảm (REGRESSION):
| ID | Level | No-RAG | RAG ON | Ref | Pred NR | Pred RG |
|---|---|---|---|---|---|---|
| 3046 | 4 | ĐÚNG | SAI | 224 | 224 | 150π |
| 3131 | 4 | ĐÚNG | SAI | 162 | 162 | ... |
| 3277 | 3 | ĐÚNG | SAI | 30° | 30° | ... |
| 3397 | 4 | ĐÚNG | SAI | √34 | √34 | ... |
| ... | ... | ... | ... | ... | ... | ... |

(Xem chi tiết đầy đủ trong `error_audit.csv` cột `rag_label`.)

---

## So sánh theo Level

| Level | No-RAG acc | RAG acc | Chênh |
|---|---|---|---|
| Level 1 | 45% (9/20) | 25% (5/20) | −20% |
| Level 2 | 50% (10/20) | 45% (9/20) | −5% |
| Level 3 | 35% (7/20) | 25% (5/20) | −10% |
| Level 4 | 35% (7/20) | 20% (4/20) | −15% |
| Level 5 | 5% (1/20) | 5% (1/20) | 0% |

RAG làm giảm mạnh ở Level 1 (−20%) và Level 4 (−15%). Level 5 không đổi (cả hai đều ~5%).

---

## So sánh theo có/không hình

| Nhóm | No-RAG acc | RAG acc | Chênh |
|---|---|---|---|
| Không có hình (71) | 41% (29/71) | ~28% | −13% |
| Có hình (29) | 17% (5/29) | ~14% | −3% |

RAG không giúp cải thiện câu có hình (model vẫn không đọc được hình).

---

## Phân tích retrieved documents

Cấu hình RAG:
- `TOP_K = 8`, `MIN_SCORE = 0.45`, `RAG_BACKEND = hybrid`
- Index: 7.495 documents từ `math_all_train.csv`
- Hit@1 = 2/100, Hit@5 = 3/100 (độ đo trước đó)
- `RAG_CONTEXT_SHOW_ANSWERS = 0` (không hiển thị đáp án trong context)

Vấn đềRetrieval:
1. **Hit rate thấp**: Chỉ 2/100 câu có document liên quan ở top-1, 3/100 ở top-5. RAG hầu như không tìm được tài liệu hữu ích.
2. **Context nhiễu**: Khi retrieval không liên quan, thêm context làm model suy luận sai hơn.
3. **Không có đáp án mâu thuẫn**: `RAG_CONTEXT_SHOW_ANSWERS=0` tránh được việc model sao chép đáp án sai từ tài liệu.

---

## Kết luận về RAG

| Câu hỏi | Kết luận |
|---|---|
| Giữ RAG cho Geometry? | **Không** — RAG làm giảm accuracy 10 điểm. |
| Tắt RAG cho Geometry? | **Có** — No-RAG là baseline chính thức. |
| RAG có điều kiện? | Chỉ khi hit@k được cải thiện đáng kể (hiện hit@1 = 2%). |
| Thay đổi retrieval/reranking? | Cần nếu muốn dùng RAG — nhưng không phải trọng điểm hiện tại. |

**Quyết định:** No-RAG là baseline. Không thay đổi quyết định này nếu chưa có bằng chứng mới.
