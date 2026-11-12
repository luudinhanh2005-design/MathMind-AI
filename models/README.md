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

## Tải base thủ công (khi không dùng script)

```powershell
.\.venv\Scripts\python.exe local_llm.py --download-base Qwen/Qwen3-4B
# hoặc chỉ định thư mục đích
.\.venv\Scripts\python.exe local_llm.py --download-base Qwen/Qwen3-4B D:\MathMind-AI\models\qwen3-4b
```

Chạy lại lệnh này nhiều lần vẫn an toàn: phần đã tải sẽ được giữ, chỉ tải tiếp.

Kiểm tra base đã đủ file chưa (portable, không cần mạng):

```powershell
.\.venv\Scripts\python.exe local_llm.py --check-base models\qwen3-4b
```

Base chỉ được coi là dùng được khi có `config.json` **và đủ toàn bộ shard**
trọng số (đọc từ `model.safetensors.index.json`). Thiếu 1 shard là app tự
chuyển sang provider dự phòng thay vì nạp model lỗi.

## Hiệu năng thực đo (GTX 1660 Ti 6GB, Xeon E5-2670 v2)

| Cấu hình | Tốc độ | Ghi chú |
|---|---|---|
| bnb 4-bit NF4, compute fp16 | **~2.5 tok/s** | mặc định |
| bnb 4-bit NF4, compute fp32 | ~1.5 tok/s | chậm hơn, không dùng |

- Nạp model: ~16–40s (tuỳ đĩa). Nạp xong giữ trong VRAM, các câu sau không nạp lại.
- VRAM dùng: ~3.9 GB / 6 GB.
- Một câu toán điển hình (100–200 token) mất **40–80 giây**.

Vì sao chậm: GTX 1660 Ti (TU116) **không có tensor core**, nên các kernel fp16
đi qua đường wmma bị chậm. Đo trực tiếp trên máy này: fp16 = 0.29 TFLOPS còn
fp32 = 2.85 TFLOPS. Nghịch lý là fp32 nhanh hơn fp16 ~10x, nhưng khi dùng
bitsandbytes thì chi phí giải lượng tử (dequant) lại chiếm phần lớn, nên
compute fp32 không giúp được gì.

Nếu cần nhanh hơn nhiều, hướng hiệu quả nhất là **GGUF + llama.cpp** (Q4_K_M
thường đạt 25–40 tok/s trên 1660 Ti) thay vì bitsandbytes. Cách đó cần chuyển
base + adapter sang GGUF, tức thêm một bước build.

Giảm `LOCAL_MAX_NEW_TOKENS` trong `.env` để chặn trường hợp xấu nhất.

## Lỗi thường gặp

**`torch.cuda.is_available()` = False dù đã cài torch**

Rất dễ gặp: `pip install --upgrade torch` từ index CUDA **không làm gì** nếu bản
CPU đang có version cao hơn bản CUDA mới nhất. Kiểm tra:

```powershell
.\.venv\Scripts\python.exe -c "import torch; print(torch.__version__, torch.version.cuda)"
```

Nếu thấy `+cpu` hoặc `None`, cài lại đúng version với đuôi CUDA:

```powershell
.\.venv\Scripts\python.exe -m pip install --force-reinstall --no-deps "torch==2.14.1+cu126" --index-url https://download.pytorch.org/whl/cu126
```

(`setup_local_model.ps1` đã tự làm việc này: đọc version đang có rồi thử
`cu126` → `cu128` → `cu129`.)

**`bitsandbytes` lỗi khi nạp 4-bit**

Chạy CPU float32 để kiểm tra adapter vẫn đúng:

```powershell
$env:LOCAL_LOAD_IN_4BIT='0'
.\.venv\Scripts\python.exe local_llm.py --selftest "Tính 2 + 2"
```

**Tải base bị đứt giữa đường**

Chạy lại đúng lệnh `--download-base`. `snapshot_download` tự resume.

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
