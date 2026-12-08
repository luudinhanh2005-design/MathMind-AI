# 07 — Benchmark Manifest Spec

## Vị trí
`data/evaluation/runs/<run_id>/manifest.json` (tự tạo bởi `evaluate_rag.py`).

## Trường
```json
{
  "run_id": "...",
  "created_at_epoch": 0.0,
  "dataset": {"path": "...", "sha256": "..."},
  "model": {
    "gguf_model_path": "...",
    "model_name": "...",
    "server": {"id": "...", "size": 0, "ftype": "...", "url": "..."},
    "size_bytes": 0,
    "mtime_epoch": 0.0,
    "sha256": "..."
  },
  "code": {"git_commit": "...", "prompt_version": "..."},
  "config": {"...": "runtime_config snapshot"},
  "args": {"no_rag": true, "no_cache": true, "limit": 100, "top_k": 8, "min_score": null, "provider": "local", "workers": 1},
  "environment": {"python": "3.x.y", "platform": "..."}
}
```

## Quy tắc
- Giá trị lấy từ cấu hình/runtime thực tế, không hardcode.
- Nếu không lấy được: `UNKNOWN` hoặc null + error field.
- GGUF sha256 tính bằng streaming (không load cả file vào RAM). Có thể tốn vài giây cho file 2.3GB.
- Manifest không chứa API key/token.

## Hạn chế hiện tại
- Chưa ghi temperature/top_p/seed từ llama-server runtime (chưa có API đọc). Ghi trong config/args những gì hệ thống biết.
- Không thay generation params để tăng accuracy.
