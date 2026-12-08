# 09 — TASK 05-08 Roadmap (đề xuất)

## TASK 05 (P0) — Benchmark Observability + Evaluator Hygiene
**Mục tiêu:** làm benchmark đáng tin và giảm false-UNPARSEABLE có bằng chứng.
- Thêm log per-question: solver_called/status/method/reference_injected, target_relation, parser status.
- Viết unit tests cho 13 UNPARSEABLE (đặc biệt 3254, 3058,3114,3218,3188,3142,3140).
- Chỉ sửa evaluator nếu test chứng minh parse/normalization bug (vd `\mbox` unit). Không sửa để "ăn điểm".
- Chuẩn hóa generation config deterministic cho benchmark (temperature/seed) và ghi vào report.
**Điều kiện hoàn thành:** có log mới; tests pass; rerun scoring offline cho predictions cũ; benchmark rerun cho delta ổn định.
**Không làm:** không sửa solver logic, không train.

## TASK 06 (P1) — Target/Prompt/Answer-format hardening
**Mục tiêu:** giảm UNPARSEABLE do model format và giảm nhầm target.
- Prompt: bắt buộc final answer dạng giá trị (không công thức biến), format LaTeX chuẩn.
- Target extractor: thêm test cho các mẫu góc/độ dài/diện tích bị nhầm.
- Answer postprocess an toàn (chỉ normalize format, không đổi giá trị).
**Đo:** UNPARSEABLE giảm; không tăng FAIL.

## TASK 07 (P1) — Solver mở rộng có kiểm soát (chỉ dạng chắc chắn)
**Mục tiêu:** tăng PASS ở dạng cơ bản có dữ kiện rõ.
- Chọn 2-3 subtype có bằng chứng (vd triangle angle sum, solid volume cơ bản, circle area khi đủ radius/diameter).
- Bật solver chỉ khi SOLVED+VERIFIED+target_match+confidence đủ.
- Bắt buộc log + A/B.
**Đo:** tăng PASS ở subtype mục tiêu; regression = 0 ngoài nhóm mục tiêu.

## TASK 08 (P2) — Data/Fine-tuning cho Level 4-5
**Mục tiêu:** cải thiện reasoning hình học khó.
- Thu thập/clean dữ liệu hình học tiếng Việt (có lời giải, đáp án chuẩn).
- Tách holdout geometry không overlap.
- Fine-tune nhỏ (LoRA) + đánh giá trước/sau trên cùng benchmark.
**Phụ thuộc:** TASK 05 (benchmark ổn định) hoàn thành.

## Thứ tự ưu tiên
TASK 05 -> TASK 06 -> TASK 07 -> TASK 08. Không đảo TASK 08 lên trước khi benchmark ổn định.
