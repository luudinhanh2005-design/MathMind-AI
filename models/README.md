# Model local (Qwen3 + LoRA adapter)

Thư mục này chứa adapter, base model và các file GGUF phục vụ suy luận.
**Không commit weights vào git** (thư mục này đã được `.gitignore` chặn, chỉ giữ README).

## Backend nào đang được dùng

`LOCAL_BACKEND` trong `.env` (mặc định `auto`):

| Backend | Động cơ | Tốc độ đo trên GTX 1660 Ti |
|---|---|---|
| `gguf` (mặc định) | `llama-server` (llama.cpp CUDA) | **~30 tok/s** (merged) / ~7.5 tok/s (LoRA runtime) |
| `hf` | transformers + bitsandbytes 4-bit | ~2.5 tok/s |

Với `auto`: backend `gguf` được chọn khi có ít nhất 1 file `*.gguf` và tìm thấy
`llama-server.exe`; ngược lại chuyển `hf`. Ép buộc bằng `LOCAL_BACKEND=hf|gguf`.

## Cấu trúc mong đợi

```
models/
├── qwen3_4b_math_final/              ← chỉ cần thả nguyên thư mục này vào
│   ├── adapter_config.json
│   ├── adapter_model.safetensors
│   └── qwen3_4b_math_final.lora.gguf ← setup tự tạo (LoRA runtime)
├── qwen3-4b/                         ← HF base (script tự tải, ~8GB)
├── qwen3-4b-gguf/
│   ├── Qwen3-4B-Q4_K_M.gguf          ← base GGUF (script tự tải, ~2.5GB)
│   └── Qwen3-4B-math-merged-Q4_K_M.gguf  ← bản đã gộp adapter (mặc định được chọn)
└── qwen3-4b-merged/                  ← (tạm) model HF đã gộp, setup tự xoá khi xong
```

Hai cách chạy backend GGUF:

1. **Merged (mặc định, nhanh nhất)** — adapter đã được gộp vào base. Chỉ cần file
   `*merged*.gguf`. `llama-server` nạp thẳng, không tính thêm LoRA.
2. **LoRA runtime** — `llama-server --lora ...gguf` trên base GGUF. Linh hoạt
   (đổi adapter) nhưng chậm hơn ~4–5x.

## Các bước để chạy lại từ đầu

```powershell
cd D:\MathMind-AI
powershell -NoProfile -ExecutionPolicy Bypass -File .\setup_local_model.ps1
```

Script sẽ: cài thư viện Python; tải llama.cpp CUDA (b12321, ~700MB) vào
`tools\gguf\bin\llama`; tải base GGUF Q4_K_M; clone llama.cpp (thêm
`tools\gguf\llama.cpp`) để convert LoRA; convert adapter sang GGUF; **gộp
adapter vào base** (chạy `torch` trên CPU, ~30–60s, cần tải HF base 8GB lần đầu);
quantize ra Q4_K_M; cuối cùng chạy selftest (`Tính 2 + 2`).

Bỏ qua merge (chỉ dùng LoRA runtime):

```powershell
.\setup_local_model.ps1 -NoMerge
```

Dùng HF backend:

```powershell
.\setup_local_model.ps1 -Backend hf
```

Giữ lại file trung gian để tiết kiệm đĩa:

```powershell
.\setup_local_model.ps1 -KeepIntermediates
```

## Chạy và kiểm tra

```powershell
# Khởi động backend (llama-server tự bật trên cổng 8381)
.\start_backend.ps1

# Kiểm tra trạng thái
.\.venv\Scripts\python.exe local_llm.py

# Câu hỏi thử
.\.venv\Scripts\python.exe local_llm.py --selftest "Giải x^2 - 5x + 6 = 0"
```

`local_llm.py` in ra JSON, các trường quan trọng:

- `backend`: `gguf` hay `hf`
- `gguf_model` / `gguf_model_is_merged` / `gguf_lora`
- `server_url` / `server_running`
- `available`: `true` khi sàn sàng phục vụ (router sẽ chọn provider này)

## Hiệu năng thực đo (GTX 1660 Ti 6GB, Xeon E5-2670 v2)

| Backend | Tốc độ suy luận | Câu toán 100–200 token |
|---|---|---|
| hf (bnb 4-bit) | ~2.5 tok/s | 40–90s |
| gguf + LoRA runtime | ~7.5 tok/s | 10–30s |
| gguf **merged** | **~30 tok/s** | **~4–7s** (đo end-to-end: 3.7s) |

GPU không tensor core: fp16 chỉ 0.29 TFLOPS nên bnb rất chậm; llama.cpp dùng
kernel MMQ riêng cho Turing, cộng SM hỗ trợ CUDA → nhanh hơn ~12 lần.

## Lỗi thường gặp

**`llama.dll` không nạp được / `0xc000001d` (illegal instruction)** —
wheel `llama-cpp-python` dùng AVX2/AVX512; CPU rất cũ không hỗ trợ. Dự án dùng
`llama-server` (binary), không dùng wheel này.

**`llama-server` không bật** — kiểm tra file exe ở
`tools\gguf\bin\llama\llama-server.exe`, hoặc đặt `LOCAL_SERVER_EXE=<đường dẫn>`.
Chạy thủ công để xem lỗi:

```powershell
& '.\tools\gguf\bin\llama\llama-server.exe' -m '.\models\qwen3-4b-gguf\Qwen3-4B-math-merged-Q4_K_M.gguf' -ngl 99 --port 8381
```

**Hết VRAM** — giảm `LOCAL_N_GPU_LAYERS` (vd `20`) hoặc dùng LoRA runtime model nhỏ hơn.

**Tải base bị đứt** — chạy lại; huggingface_hub tự resume.

**Selftest trả lời sai** — kiểm tra adapter/base có khớp không
(`base_model_name_or_path` trong `adapter_config.json` phải là `Qwen/Qwen3-4B`).

## Nhiều model về sau

Thả thêm `*.lora.gguf` vào đây. Backend gguf chọn LoRA theo `--lora`; hoặc merge
thành nhiều bản merged để đổi nhanh (merged + `set adapter` không cần VRAM thêm).
Hiện tại mỗi process chỉ phục vụ 1 model merged.
