# 09 — Improvement Roadmap (TASK 07 Proposal)

## P0 — Benchmark Reliability
1. Chuẩn hóa deterministic config cho llama-server (temperature=0/seed nếu hỗ trợ) và ghi vào manifest.
2. Chạy 2x20 repeat để đo biến động trước khi kết luận A/B.
3. Giữ run có trace + manifest làm chuẩn.

## P1 — Solver (chỉ khi có bằng chứng)
- Đã thấy 1 subtype có ích: `coordinate_shoelace_area` (2 promoted, 2 PASS, 0 FAIL).
- Không mở rộng đại trà. Nếu mở rộng: chọn subtype có dữ kiện rõ (triangle angle sum / circle area from radius) + target guard + verifier + tests + A/B.
- Thêm log reason taxonomy cho UNSUPPORTED để biết vì sao 69 case bị từ chối.

## P1 — Answer generation / format
- Prompt ép "Đáp án cuối: ..." (giảm refusal/symbolic UNPARSEABLE). A/B subset có kiểm soát.
- Không ép đoán bừa.

## P1 — Evaluator parse (cẩn trọng)
- Xử lý `\tfrac` trong tuple (case 3140) và sqrt/frac parse path; thêm test "wrong answer stays FAIL".
- Không nới lỏng equivalence.

## P2 — Fine-tuning
- Cân nhắc khi P0/P1 ổn định. L5=5% cho thấy giới hạn model.
- Cần dataset sạch, tách holdout, không lẫn 100 câu benchmark.

## TASK 07 đề xuất
**Tên:** Geometry Solver Coverage & Deterministic A/B
- Mục tiêu: đo biến động thật; tăng coverage solver an toàn cho 1-2 subtype.
- File: `ai_engine/geometry/solvers/*` (chỉ subtype được chọn), `rag_pipeline.py` (không đổi guard), tests, scripts.
- Tests: unit per subtype + regression existing 163+.
- Benchmark: 2x20 deterministic repeat + full 100 trace.
- Tiêu chí: promoted tăng có kiểm soát, 0 promoted regression, delta vượt biến động.
- Rủi ro: false positive solver, nondeterminism che kết quả.
