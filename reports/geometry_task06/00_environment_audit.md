# 00 — Environment Audit (TASK 06)

## Thời điểm
- Audit lúc: 2026-12-08 (local session)
- Working dir: E:\MathMind-AI

## Model (đã xác minh)
- llama-server `/v1/models`: **đúng model v5**
- Model path: `E:\MathMind-AI\models\qwen3-4b-gguf\Qwen3-4B-math-v5-merged-Q4_K_M.gguf`
- Filename: `Qwen3-4B-math-v5-merged-Q4_K_M.gguf`
- SHA256: `cbae94b49845e2cb3c38c17862b3626d33812e1a95091816a1bd805ae44ca9f3`
- Size bytes: 2497280576 (2.33 GiB)
- Last write: 2026-12-07T17:48:32.6308835+07:00
- Quantization (server meta): Q4_K - Medium
- n_ctx: 12288 (server), n_ctx_train: 40960
- n_params: 4,022,468,096
- Server URL: http://127.0.0.1:8381
- Backend runtime: llama.cpp / llama-server (owned_by=llamacpp)

## Lưu ý xác minh
- Đã xác minh bằng `/v1/models` thực tế, không chỉ dựa vào `.env`.
- `.env` cũng trỏ tới cùng file v5 (đã xác nhận ở TASK 05 session).

## Git
- `git` không có trong PATH trên máy này (`git` command not found).
- Git commit hiện tại: **UNKNOWN** (không truy vấn được).
- Working tree clean/dirty: **UNKNOWN**.

## Thay đổi liên quan benchmark (đang có trong workspace)
Từ TASK 05 (đã có trước TASK 06):
- `rag_pipeline.py` — thêm geometry_trace (observability only)
- `evaluate_rag.py` — thêm geometry_trace column + manifest.json
- `answer_equivalence.py` — fix `\mbox{}` unit normalization (có test)
- `scripts/offline_rescore.py`, `scripts/geometry_trace_summary.py`
- `tests/test_answer_equivalence_task05.py`
- `reports/geometry_task05/*`

Các thay đổi này ảnh hưởng instrumentation/evaluator normalization (đã test). Không thay đổi solver logic/target extraction/verifier acceptance/promotion guard.

## Dataset
- `data/evaluation/rag_eval_geometry.csv` (100 câu, sha256 sẽ ghi trong manifest run)

## Quyết định
- Model đúng v5: **YES** -> đủ điều kiện chạy benchmark.
- Server sẵn sàng: **YES** (health/models OK sau khi start_llama.ps1).
