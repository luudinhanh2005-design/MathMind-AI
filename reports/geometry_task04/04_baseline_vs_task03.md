# 04 — Baseline vs TASK 03 (per-question diff)

## Điều kiện so sánh
- Cùng dataset sha256, cùng 100 ID, cùng prompt c9df9fa1, cùng model name+size+ftype (Q4_K-Medium), cùng no-RAG/no-cache/local.
- **Caveat:** baseline git `ed34bac` / path D:, TASK 03 git `unknown` / path E:. Workspace hiện có code geometry TASK 03 => có thể khác code runtime. Kết quả cũng chịu ảnh hưởng nondeterminism LLM.
- Vì có caveat, diff dưới đây là **so sánh run-to-run**, không phải bằng chứng chắc chắn về hiệu quả code TASK 03.

## 1) Nhóm diff
| Nhóm | Số câu |
|---|---:|
| Improved | 8 |
| Regressed | 6 |
| Preserved_PASS | 28 |
| Preserved_FAIL | 44 |
| Preserved_UNPARSEABLE | 8 |
| Preserved_mixed_FAIL_to_UNPARSEABLE | 4 |
| Preserved_mixed_UNPARSEABLE_to_FAIL | 2 |
| Uncomparable | 0 |

**Net PASS:** +2 (34 -> 36). **Nguyên nhân net:** 8 Improved - 6 Regressed = +2. Đồng thời `legacy_accuracy` vẫn 34% và `evaluator_corrections=2` (TASK 03) => phần tăng không phải do model giải đúng hơn một cách rõ ràng; có yếu tố evaluator/nondeterminism.

## 2) Improved (Baseline FAIL/UNPARSEABLE -> TASK 03 PASS) — 8 câu
| id | level | has_diagram | reference | baseline_pred | task03_pred | base_method | task_method |
|---:|---|---:|---|---|---|---|---|
| 3327 | Level 5 | False | 22^\circ | 48^\circ | 22^\circ | numeric | exact |
| 3323 | Level 2 | True | 2\pi | 7\pi-18\sqrt{3} | 2\pi | numeric | exact |
| 3355 | Level 1 | False | 21 | \frac{12}{7} | 21 | numeric | exact |
| 3031 | Level 4 | False | \frac{9\pi}{2} | 9\pi | \frac{9}{2} \pi | numeric | symbolic |
| 3035 | Level 3 | False | \frac{17}{2} | \frac{21}{2} | \frac{17}{2} | numeric | exact |
| 3081 | Level 2 | False | 36 | 144 | 36 | numeric | exact |
| 3059 | Level 3 | False | 4 | 5 | 4 | numeric | exact |
| 3162 | Level 4 | True | 9 | \frac{23}{2} | 9 | numeric | exact |

Nhận xét: cả 8 câu đều là baseline sai/trả lời khác, TASK 03 trả lời đúng. Không có bằng chứng cho thấy solver hình học tạo ra đáp án trực tiếp trong predictions; nhiều khả năng là biến động LLM (nondeterminism) giữa 2 lần chạy. INSUFFICIENT_EVIDENCE để gán cho code TASK 03.

## 3) Regressed (Baseline PASS -> TASK 03 FAIL/UNPARSEABLE) — 6 câu
| id | level | has_diagram | reference | baseline_pred | task03_pred | base_method | task_method |
|---:|---|---:|---|---|---|---|---|
| 3397 | Level 4 | True | \sqrt{34} | \sqrt{34} | 5\sqrt{2} | exact | numeric |
| 3266 | Level 4 | False | 50 | 50 | 50.27 | exact | numeric |
| 3046 | Level 4 | True | 224 | 224 | 128 | exact | numeric |
| 3142 | Level 4 | False | 4 | 4 | \frac{4\sqrt{7/11}}{1} | exact | unparseable |
| 3038 | Level 2 | False | 100^\circ | 100^\circ | 50 | exact | numeric |
| 3258 | Level 5 | False | 7 | 7 | 6 | exact | numeric |

Nhận xét: 6 câu baseline đúng nhưng TASK 03 sai/không parse được. Cùng model/prompt/dataset. Đây là tín hiệu **regression run-to-run**; nguyên nhân có thể là nondeterminism LLM hoặc ảnh hưởng ngầm từ code/prompt path. Không có trace solver-per-question => INSUFFICIENT_EVIDENCE cho nguyên nhân code.

## 4) Mixed (đổi trạng thái nhưng vẫn không PASS)
### FAIL -> UNPARSEABLE (4)
| id | level | has_diagram | reference | baseline_pred | task03_pred | base_method | task_method |
|---:|---|---:|---|---|---|---|---|
| 3211 | Level 1 | True | 25\pi | 9\pi | \pi r^2 | numeric | unparseable |
| 3218 | Level 4 | False | \sqrt{15} | 9\sqrt{105} | \frac{6 \sqrt{105}}{7} | numeric | unparseable |
| 3330 | Level 5 | False | 54^\circ | 18^\circ | \text{Không đủ thông tin để xác định góc } \angle FDE. | numeric | unparseable |
| 3188 | Level 4 | False | 4 | 3 | \frac{3\sqrt{7}}{2} | numeric | unparseable |

### UNPARSEABLE -> FAIL (2)
| id | level | has_diagram | reference | baseline_pred | task03_pred | base_method | task_method |
|---:|---|---:|---|---|---|---|---|
| 3375 | Level 5 | False | 20+\sqrt{2} | \text{Không thể tính chu vi của bát giác.} | 21 | empty | numeric |
| 3362 | Level 5 | False | \frac{108}{25} | \frac{1}{3}\left$\frac{25}{4}-\frac{25\sqrt{3}}{2}+15\right$ | \frac{125}{484} | unparseable | numeric |

## 5) Theo Level
| Level | Baseline PASS | TASK 03 PASS | Delta | Regressed | Improved |
|---|---:|---:|---:|---:|---:|
| Level 1 | 9 | 10 | +1 | 0 | 1 |
| Level 2 | 10 | 11 | +1 | 1 | 2 |
| Level 3 | 7 | 9 | +2 | 0 | 2 |
| Level 4 | 7 | 5 | -2 | 4 | 2 |
| Level 5 | 1 | 1 | +0 | 1 | 1 |

## 6) Theo có hình / không hình
| has_diagram | n | Baseline PASS | TASK 03 PASS | Delta |
|---|---:|---:|---:|---:|
| False | 71 | 29 | 31 | +2 |
| True | 29 | 5 | 5 | +0 |

## 7) Kết luận so sánh
- Không có bằng chứng cho cải thiện thực chất từ TASK 03 code. +2 PASS nằm trong biên dao động run-to-run và có evaluator_corrections=2.
- Level 4 giảm 7->5 (regressed 3, improved 1) là tín hiệu xấu nhưng chưa chứng minh do code; có thể do nondeterminism.
- Level 5 gần như bão hòa thấp (1/20 cả hai run).
- UNPARSEABLE tăng 10->13: cần xử lý riêng (Phase 4).
