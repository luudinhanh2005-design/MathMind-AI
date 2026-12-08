# PERFORMANCE REPORT — MathMind-AI V2

> Thời điểm: 2026-12-03

## 1. LLM Throughput (llama-server `/metrics`, sau restart có `--metrics`)

- Predicted tokens: 288 over 17.992 s → **16.01 tok/s**.
- Prompt: 28 tokens / 1.097 s → **25.52 tok/s**.
- Wall: 19.11 s / 288 tokens → **15.07 tok/s**.

## 2. API Microbenchmark (TestClient, isolated DB)

| Endpoint | Requests | Mean ms | P95 ms | Throughput (rps) | Errors |
|---|---:|---:|---:|---:|---:|
| GET /health | 200 | 31.67 | 38.15 | **248.62** | 0 |
| GET /api/math/config | 100 | 29.64 | 37.02 | **261.49** | 0 |
| POST /api/math/verify | 50 | 46.12 | 56.8 | **164.49** | 0 |

## 3. Stability

- 300 requests (GET /health + GET /api/math/config), 8 workers → **300/300 OK**,
  mean 30.49 ms, p95 37.07 ms, max 45.5 ms.

## 4. Solve endpoints (perf_test --with-solve)

- Math tools: factorial → 120 (200, 8.59s); gcd → 6 (200, 13.14s); combination → 210 (200, 9.53s).
- LLM simple: "Tính 7*8." → 56 (200, 6.59s, provider local).

## 5. Resources

- RAM: tổng ~32692 MiB, dùng ~7.8–12 GiB, ~24–36%.
- llama-server RSS: ~3.0 GiB.
- GPU: GTX 1660 Ti, 6144 MiB, dùng ~2.2 GiB, util ~5%.

## 6. Kết luận

- Hệ thống ổn định, latency thấp, throughput API cao (hàng trăm rps), LLM ~16 tok/s.
- Không có lỗi stability trong 300 request.

## 7. Ghi chú

- Trước khi restart llama-server có `--metrics`, `/metrics` trả 501 → throughput không đo được.
  Đã restart qua `scripts/full_system_test/start_llama.py` (có `--metrics`) → metrics OK.
