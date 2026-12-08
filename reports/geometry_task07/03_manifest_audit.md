# 03 — Manifest Audit

## Trước TASK 07.1
Manifest có: run_id, created_at, dataset path+sha256, model path/name/server/size/mtime/sha256, code git_commit+prompt_version, config snapshot, args, python/platform.

Thiếu/limited:
- Không có server `/props` snapshot (sampling defaults, build_info, total_slots).
- Không có seed.
- Không có client sampling params rõ ràng (temperature/top_p gửi thực tế).
- Không có hardware info.
- Không có start/end timestamp riêng.
- git_commit unknown (git không trong PATH).

## Sau TASK 07.1 (đã bổ sung)
- `sampling.local_seed_env`
- `sampling.temperature` (từ config)
- `server_props` (best-effort snapshot từ `/props`: build_info, default_generation_settings, total_slots, model_path)

## Vẫn còn thiếu / UNKNOWN
- git_commit / working tree: UNKNOWN (git không có trong PATH).
- Hardware chi tiết (GPU name/VRAM/driver): chưa thu thập tự động.
- llama-server CLI args thực tế (threads, gpu_layers, batch size, parallel) không lấy được từ `/props` đầy đủ; start_llama.ps1 cho biết ctx-size/gpu_layers/threads nhưng không ghi tự động vào manifest.
- Client top_p thực tế không ghi tường minh (mặc định local_llm.generate = 0.9).
- start/end timestamp: chỉ có created_at_epoch.

## Khuyến nghị
- Ghi thêm `client_sampling` (temperature, top_p, top_k nếu có, seed).
- Ghi `start_time`/`end_time` ISO.
- Ghi `hardware` (GPU via nvidia-smi best-effort).
- Ghi `solver_enabled`, `rag_enabled`, `cache_enabled` ở top-level manifest.
