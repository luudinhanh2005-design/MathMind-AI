# Cài đặt model local (Qwen3-4B + LoRA adapter)

Thư mục này chứa adapter và base model. **Không commit weights vào git.**

## Cấu trúc mong đợi

```
models/
├── qwen3_4b_math_final/            ← chỉ cần thả nguyên thư mục vào đây
│   ├── adapter_config.json
│   └── adapter_model.safetensors
└── qwen3-4b/                       ← base model (script tự tải)
    ├── config.json
    ├── tokenizer.json
    └── model-0000x-of-0000x.safetensors
```

Tên thư mục adapter không quan trọng. Module tự dò mọi thư mục con có
`adapter_config.json`, ưu tiên thư mục có chữ `final`.

## Các bước

1. Copy thư mục adapter vào đây:
   ```powershell
   Copy-Item "D:\duong\dan\qwen3_4b_math_final" "D:\MathMind-AI\models\" -Recurse
   ```

2. Chạy một lần:
   ```powershell
   cd D:\MathMind-AI
   powershell -NoProfile -ExecutionPolicy Bypass -File .\setup_local_model.ps1
   ```

Script sẽ:
- cài `peft`, `accelerate`, `bitsandbytes`, `huggingface_hub`;
- cài torch bản CUDA nếu máy chưa có;
- đọc `base_model_name_or_path` trong `adapter_config.json` và tải base về;
- chạy thử một câu hỏi.

3. Khởi động lại backend. `.env` đã đặt `LLM_PROVIDER=local`; nếu model local
   chưa sẵn sàng, router tự chuyển sang `LLM_FALLBACKS`.

## Kiểm tra nhanh

```powershell
.\.venv\Scripts\python.exe local_llm.py
.\.venv\Scripts\python.exe local_llm.py --selftest "Giải x^2 - 5x + 6 = 0"
```

## Nhiều model về sau

Thả thêm thư mục adapter vào đây. Tất cả adapter cùng base sẽ dùng chung một
base trong VRAM và được đổi bằng `set_adapter` (dưới 1 giây). Chọn model mặc
định bằng biến `LOCAL_ADAPTER=<tên-thư-mục>` trong `.env`.

## Lưu ý

- Base và adapter phải khớp nhau. Nếu `base_model_name_or_path` ghi
  `Qwen/Qwen3-4B-Instruct-2507` thì không dùng base `Qwen3-4B`.
- Không copy `checkpoint-*`, `optimizer.pt`, `scheduler.pt`, `rng_state.pth`.
- Chỉ dùng `adapter_model.safetensors` (~66–132MB); nếu thấy file ~8GB thì đó
  là merged model, cách nạp khác.
