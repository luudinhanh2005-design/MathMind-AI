# 05 — Prompt Final Answer Experiment

## Trạng thái: NOT RUN (subset)

## Lý do
- TASK 06 đã chạy benchmark 100 câu chính (Phase 1). Chạy thêm 2x20 câu prompt A/B sẽ tiêu tốn thêm inference trên cùng llama-server và có nguy cơ nhiễu thời gian/nondeterminism; trong phiên này ưu tiên hoàn tất trace benchmark + solver A/B subset.
- Nondeterminism đã được quan sát (8 improved/6 regressed giữa các run; solver A/B subset cho thấy 4 khác biệt nhưng đều do LLM nondeterminism, không phải solver).

## Thiết kế đề xuất (để chạy sau)
- A: prompt hiện tại.
- B: prompt hiện tại + chỉ dẫn "Đáp án cuối: ..." + yêu cầu không bịa nếu không giải được.
- Subset 20 câu cố định (4/level), cùng model/config/seed (nếu có).
- So sánh: answer parse rate, UNPARSEABLE, accuracy, latency, truncation.
- Không ghi đè prompt production; dùng flag/biến thử nghiệm.

## Kỳ vọng dựa trên bằng chứng hiện có
- UNPARSEABLE task06 còn 5 (giảm từ 13). Trong đó 1 refusal, 1 symbolic, 3 parse limitation. Prompt có thể giúp nhóm refusal/symbolic; không sửa được parse limitation của evaluator.
