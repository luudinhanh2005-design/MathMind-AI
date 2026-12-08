# 00 — Environment Audit (TASK 07.1)

## Model (xác minh thực tế)
- Endpoint: `http://127.0.0.1:8381` (llama-server, health=ok)
- `/v1/models` model: `E:\MathMind-AI\models\qwen3-4b-gguf\Qwen3-4B-math-v5-merged-Q4_K_M.gguf`
- GGUF SHA256: `cbae94b49845e2cb3c38c17862b3626d33812e1a95091816a1bd805ae44ca9f3`
- Size: 2,497,280,576 bytes
- Quantization: Q4_K - Medium
- n_ctx (server): 12288, n_ctx_train: 40960, n_params: 4,022,468,096
- Arch: qwen3, vocab 151936

## Inference config thực tế (từ /props)
- build_info: `b12606-e412c6f46`
- model_path (server): `E:\MathMind-AI\models\qwen3-4b-gguf\Qwen3-4B-math-v5-merged-Q4_K_M.gguf`
- total_slots: `4`
- default_generation_settings.params:
  - seed: 4294967295 (server default; 4294967295 = random sentinel)
  - temperature: 0.6000000238418579
  - top_k: 20
  - top_p: 0.949999988079071
  - min_p: 0.05000000074505806
  - repeat_penalty: 1.0
  - repeat_last_n: 64
  - presence_penalty: 0.0
  - frequency_penalty: 0.0
  - mirostat: 0
  - samplers: ['penalties', 'dry', 'top_n_sigma', 'top_k', 'typ_p', 'top_p', 'min_p', 'xtc', 'temperature']

## Client-side config (MathMind-AI)
- `config.TEMPERATURE`: 0.2 (client gửi trong payload)
- `local_llm.generate()` default: temperature=0.2, top_p=0.9
- `LOCAL_SEED`: được thêm trong TASK 07.1 (env). Khi set, payload gửi `seed=<int>`.
- `max_tokens` theo mode (`config.MODE_MAX_TOKENS`), solve default 1800.
- `cache_prompt`/thinking: `enable_thinking=False` (local_llm payload).
- `start_llama.ps1` không truyền seed/sampling flags; chỉ set model/host/port/ctx-size/n-gpu-layers/threads.

## Benchmark runner (`evaluate_rag.py`)
- Có `--run-id`, `--no-rag`, `--no-cache`, `--provider`, `--workers`, `--limit`, `--eval-csv`.
- Ghi `report.json`, `predictions.csv`, `manifest.json`.
- Manifest TASK 07.1 bổ sung: `server_props` (snapshot /props), `sampling.local_seed_env`.
- Không truyền seed trực tiếp qua CLI evaluate_rag; seed qua env `LOCAL_SEED`.

## Config drift / risk
- Git không có trong PATH => `git_commit=unknown`.
- Server sampling defaults (temp 0.6 etc.) khác client (temp 0.2) nhưng client override temp/top_p; các tham số khác (top_k/min_p/repeat_penalty) do server default nếu client không gửi.
- `local_llm` trước TASK 07.1 không gửi seed; TASK 07.1 thêm gửi seed khi `LOCAL_SEED` được set.
- Không có retry/fallback trong local-only benchmark (`provider=local`).
- Cache bị tắt (`--no-cache`).

## Geometry trace / solver
- TASK 05/06 trace đã có. TASK 07.1 repeat dùng `GEOMETRY_SOLVER_ENABLED=0` để cô lập LLM.
