# 08 — Reproducibility Report

## Những gì đã kiểm chứng
- Model identity (TASK 03 run): `Qwen3-4B-math-v5-merged-Q4_K_M.gguf`, size 2,491,323,904 bytes, ftype Q4_K-Medium, server URL `http://127.0.0.1:8381`.
- Dataset identity: cùng sha256 `37f24dc5...` cho baseline và TASK 03.
- Prompt version: `c9df9fa1`.
- Config: no-RAG, no-cache, provider local, workers 1, top_k 8.

## Dấu hiệu nondeterminism (quan sát, không phải thử nghiệm lặp có kiểm soát)
So sánh baseline vs TASK 03 (cùng model/prompt/dataset/config, khác thời điểm):
- Improved 8, Regressed 6, net +2 PASS.
- Câu regressed có đáp án sai khác hẳn (vd 50->50.27, 224->128, 100°->50) — phù hợp với biến động generation.
- Đây là **bằng chứng gián tiếp** về nondeterminism run-to-run.

## Thử nghiệm lặp có kiểm soát
- **Chưa chạy** 2x100 lặp trong TASK 05 (chi phí inference lớn; cần ưu tiên test nhỏ trước). 
- Cũng chưa có cơ chế cố định seed/temperature từ phía pipeline đến llama-server trong config hiện tại.

## Khả năng tái lập hiện tại
| Yếu tố | Trạng thái |
|---|---|
| Dataset | Tốt (sha256 match) |
| Model file identity | Trung bình (name/size/ftype có; sha256 chưa tính cho run cũ; manifest mới sẽ có) |
| Code version | Yếu (TASK 03 git_commit unknown) |
| Generation determinism | Yếu (không có seed cố định được chứng minh; có dấu hiệu nondeterminism) |
| Observability solver | Mới có từ TASK 05 (run cũ không có) |

## Khuyến nghị
- Trước khi benchmark chính thức: set temperature=0/seed nếu llama-server hỗ trợ, ghi vào manifest.
- Chạy 2 lần nhỏ (20 câu) trước khi 100 câu.
- Dùng manifest.json cho mọi run mới.
