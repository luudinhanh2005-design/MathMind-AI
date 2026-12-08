# AI / LLM EVALUATION REPORT — MathMind-AI V2 (Local Qwen3-4B)

> Thời điểm: 2026-12-03
> Model: `Qwen3-4B-math-v3-merged-Q4_K_M.gguf` qua llama-server (127.0.0.1:8381)
> Backend: `local_only`

## 1. Hardware / Inference

- GPU: NVIDIA GeForce GTX 1660 Ti (6 GiB VRAM).
- llama.cpp args: `-c 4096 --parallel 1 -ngl 24 -fa on -t 10 -b 512 -ub 128 --metrics`.
- Inference device: **gpu** (GPU layers 36, VRAM free ~394 MiB trong smoke).
- Token throughput (real, từ llama-server `/metrics` sau restart có `--metrics`):
  - predicted: **16.01 tok/s**, prompt: **25.52 tok/s**, wall: **15.07 tok/s**.
- Latency smoke: ~153–83 s cho câu phức (chưa cắt ngủng trong smoke; benchmark mean 15.28 s).

## 2. Accuracy — Benchmark 500 câu

- Tổng: **131/500 = 26.2%** câu trả lời cuối cùng đúng.
- Theo nhóm: Đại số 30.0% | Hình học 21.82% | Giải tích 56.67% | Xác suất 23.64%
  | Số học 21.82% | Prealgebra 26.67% | Precalculus/đồ thị 12.73% | Toán nâng cao 6.67%.
- Độ khó: Easy 36.26% | Medium 34.21% | Hard 21.78% | Very Hard 7.02%.

## 3. Pipeline vs Direct answer

- **Direct answer (prefill `\boxed{`, max_tokens=32):** 26.2% accuracy (đầy đủ 500 câu).
- **Pipeline subset (24 câu, RAG + tools + LLM + verify):** **5/24 = 20.83%**.

## 4. Geometry / Graphing / Advanced

- Geometry deterministic: **4/4** render hợp lệ (constraint solve, max_residual 0.0).
- Geometry verifier: canonical **4/4** PASS; natural paraphrase **2/6** PASS (conservative).
- Graph: tool trả `data.samples` + critical points; frontend Mafs/mathjs.

## 5. RAG

- 100 câu: Recall@8 = **0.26**, MRR = **0.25**; answer recall@8 = 0.26; coverage = 0.97.
- Context budget fix: `_fit_documents_to_context` (MAX_RAG_CONTEXT_CHARS=3600) → smoke sau đó
  cho provider `local` và evaluation PASS.

## 6. Kết luận

- Local Qwen3-4B giải toán đúng ~1/4 số câu ngắn; pipeline + tools + verify ~1/5.
- Độ chính xác **thấp** nhưng thực tế (không phải do lỗi test). Cần nâng accuracy ở mức ≥80%.
- Không có fake metric; mọi con số từ chạy thật.

## 7. Hạn chế

- Chỉ chạy 24 câu pipeline (CPU/GPU chậm); không scale full 500 câu pipeline.
- Cloud fallback chưa test với provider thật (đã test Groq OK).
