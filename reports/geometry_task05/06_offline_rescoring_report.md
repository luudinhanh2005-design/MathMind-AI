# 06 — Offline Rescoring Report

## Công cụ
- Script: `scripts/offline_rescore.py`
- Input: predictions CSV gốc (không sửa file gốc)
- Output: `reports/geometry_task05/rescore_*_current_evaluator.csv`

## TASK 03 run (`task03_v5_norag_nocache_20261208`)
- n=100
- old: PASS 36 / FAIL 51 / UNPARSEABLE 13
- new: PASS 37 / FAIL 51 / UNPARSEABLE 12
- Changed: **1**
- Change: **id 3254** `UNPARSEABLE -> PASS` (`144 \mbox{ m}^3` vs `144\text{ m}^3`, equivalent)

## Baseline run (`v5_clean_norag_20261207`)
- n=100
- old: PASS 34 / FAIL 56 / UNPARSEABLE 10
- new: PASS 35 / FAIL 56 / UNPARSEABLE 9
- Changed: **1**
- Change: **id 3254** `UNPARSEABLE -> PASS` (same case)

## Đánh giá
- Không có regression.
- Chỉ 1 case thay đổi, có bằng chứng toán học tương đương và test.
- 5 case sqrt UNPARSEABLE **không** đổi thành PASS (vẫn UNPARSEABLE với evaluator hiện tại; nếu parse được sẽ là FAIL vì đáp án sai).
- Accuracy sau rescoring (nếu áp dụng evaluator fix): baseline 35%, task03 37%. Delta vẫn +2, vẫn không đủ kết luận cải thiện thực chất TASK 03.

## Ghi chú minh bạch
Fix \mbox được áp dụng trong `answer_equivalence.py` (production evaluator code) kèm test, vì đây là bug normalization có bằng chứng. Đây không phải thay đổi để "ăn điểm" mà là sửa parse unit LaTeX tương đương.
