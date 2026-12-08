# 10 — TASK 04 Final Report

## Trạng thái hoàn thành
- Đã đọc report/predictions baseline + TASK 03 + dataset.
- Đã diff đủ 100 câu theo ID.
- Đã phân tích 13 UNPARSEABLE.
- Đã audit module geometry (read-only).
- Đã tạo đủ file trong `reports/geometry_task04/`.
- Không sửa code production / model / evaluator / dataset.

## Câu trả lời bắt buộc

### 1) Nguyên nhân chính khiến chỉ đạt 36%?
Không có một nguyên nhân đơn lẻ. Bằng chứng cho thấy 3 lớp nguyên nhân chồng lên nhau: (a) **sai suy luận/tính toán hình học** (phần lớn FAIL, đặc biệt Level 4-5) — model cho đáp án sai; (b) **bài phụ thuộc hình / nhiều bước** mà model text-only không xử lý được; (c) **UNPARSEABLE/format/evaluator edge cases** (13 câu) làm mất điểm hoặc che lấp chất lượng thật. Ngoài ra benchmark có **nondeterminism** (6 regressed / 8 improved giữa 2 run cùng model) nên 36% không phải con số ổn định tuyệt đối.

### 2) 3 nhóm lỗi chiếm tỷ trọng lớn nhất?
1. **Mathematical_Reasoning (sai giá trị/công thức/bước)** — 29/64 câu không PASS (45.3%). 
2. **Diagram_Understanding/Mathematical_Reasoning** — 17/64 (26.6%). 
3. **Evaluator/Answer_Generation (UNPARSEABLE + format/parse/refusal)** — 11/64 (17.2%) (cộng thêm các case liên quan format trong FAIL nhỏ hơn).

### 3) Level 4 và Level 5 yếu vì sao?
- Level 4: 25% (5/20), giảm từ 35% baseline nhưng delta nằm trong churn run-to-run (regressed 3, improved 1). Bài L4 cần nhiều bước và chọn công thức đúng; model thường ra giá trị sai.
- Level 5: 5% (1/20), gần như không giải được. 15 FAIL + 4 UNPARSEABLE. Bài L5 có suy luận dài, đôi khi model trả công thức/chối trả lời/sai format.
- Không có bằng chứng cho thấy solver hiện tại cover được L4/L5.

### 4) Geometry Solver đang giúp hay cản trở?
**INSUFFICIENT_EVIDENCE cho tác động ròng.** Kiến trúc có guard (target eligibility, target match, verifier). Không thấy dấu hiệu solver gây false-positive hàng loạt. Nhưng cũng không có log per-question chứng minh solver được kích hoạt và giúp PASS câu nào trong run này.

### 5) Có cần mở rộng Geometry Solver không?
**Có, nhưng có chọn lọc và chỉ sau khi có observability.** Ưu tiên subtype cơ bản có dữ kiện rõ (angle sum, solid volume cơ bản, circle/triangle cơ bản) với guard SOLVED+VERIFIED+target_match. Không mở rộng mù cho bài diagram/phức tạp.

### 6) Có cần fine-tune Qwen3-4B-math-v5 không?
**Có thể, nhưng chưa phải bước đầu.** Level 4-5 yếu gợi ý giới hạn năng lực model. Tuy nhiên cần ổn định benchmark/evaluator/prompt trước (TASK 05-06) để đo đúng hiệu quả fine-tune.

### 7) Có cần bổ sung dataset hình học tiếng Việt không?
**Có.** Đây là hướng P2 hợp lý cho L4-L5 và bài có hình/diễn đạt tiếng Việt. Cần dữ liệu sạch, có đáp án chuẩn, holdout riêng.

### 8) Nên ưu tiên sửa code, prompt hay dữ liệu trước?
**Ưu tiên theo thứ tự:** (1) đo lường/evaluator hygiene/logging (code nhỏ, rủi ro thấp) — P0; (2) prompt + answer format — P1; (3) solver mở rộng có kiểm soát — P1; (4) dữ liệu/fine-tune — P2 sau khi benchmark ổn định.

### 9) TASK 05 nên làm chính xác những gì?
Xem `09_task05_roadmap.md`. Tóm tắt: thêm solver-per-question observability, viết tests cho 13 UNPARSEABLE, sửa evaluator chỉ khi có bằng chứng bug (vd `\mbox`), chuẩn hóa deterministic benchmark config.

### 10) Thay đổi nào có khả năng cải thiện accuracy và cách chứng minh?
- **Evaluator normalization (P0):** có thể chuyển một số UNPARSEABLE false-negative (vd 3254) thành PASS/đúng verdict; chứng minh bằng unit test + rescoring offline cùng predictions.
- **Prompt format final answer (P1):** giảm UNPARSEABLE do công thức/từ chối; chứng minh bằng rerun cùng model v5 deterministic, so delta UNPARSEABLE.
- **Solver subtype có guard (P1):** tăng PASS nhóm cơ bản; chứng minh bằng A/B có log solver activation và regression check.
- **Fine-tune (P2):** có thể cải thiện L4-L5; chứng minh bằng holdout + cùng benchmark 100 câu + run lặp.

## Hạn chế bằng chứng
- Không có solver-per-question trace trong 2 run.
- TASK 03 git_commit unknown.
- Model path khác ổ (D: vs E:) nhưng cùng tên/size/ftype.
- Có nondeterminism run-to-run.

## Kết luận cuối
Không nên kết luận TASK 03 cải thiện accuracy thực chất. Mốc đáng tin hiện tại là **36% (PASS 36 / FAIL 51 / UNPARSEABLE 13)** trên v5 no-RAG no-cache, nhưng cần benchmark deterministic + observability trước khi quyết định mở rộng solver hay fine-tune.
