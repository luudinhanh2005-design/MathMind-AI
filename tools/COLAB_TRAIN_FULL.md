# Hướng dẫn train lại Qwen3-4B Math trên Google Colab (toàn bộ 13.136 câu)

> Tài liệu này thay cho lần train 2.000 câu (22–24/11) — lần đó chỉ học được
> algebra + prealgebra vì file SFT xếp theo môn và script lấy N dòng đầu.

## 1. Vì sao phải train lại

| Vấn đề lần trước | Hậu quả | Đã sửa |
|---|---|---|
| Script lấy 2.000 dòng **đầu** của file xếp theo môn | Chỉ có algebra/prealgebra, **0 câu hình học** | `--shuffle` + `--max-rows 0` |
| `max_len 1024` | Cắt mất đáp án của **30 % câu hình học** | `--max-len 1536` + `--drop-overlong` |
| Loss tính cả đề bài | Đề chiếm ~80 % token → lãng phí | `--mask-prompt` |
| `bf16` trên T4 | Chậm 95 s/bước hoặc OOM | `fp16` + `8bit optim` + checkpointing |
| Colab ngắt giữa chừng | Mất tiến độ | checkpoint 100 bước + auto-resume + `--max-hours` |

## 2. File cần đưa lên Drive

| File trên máy | Đặt ở Drive |
|---|---|
| `tools/train_math_lora_colab.py` | `MyDrive/train_math_lora_colab.py` |
| `tools/colab_train_full.ipynb` | `MyDrive/colab_train_full.ipynb` |
| `data/processed/sft/train.jsonl` (39,7 MB) | `MyDrive/data/train.jsonl` (đã có từ lần trước, thiếu thì upload) |

## 3. Các bước chạy

1. Mở `colab_train_full.ipynb` trên Colab.
2. **Runtime → Change runtime type → T4 GPU**.
3. Chạy **cell 1 → 2 → 3 → 4** (cell 4 là Phase 1).
4. Phase 1 dài ~11,5 giờ → script tự dừng sau **5 giờ** và lưu checkpoint.
   Phiên sau chỉ cần chạy lại **cell 1 → 2 → 4**.
5. Khi Phase 1 đủ **~1.621 bước** (log `DA TRAIN XONG`) → chạy **cell 5** (Phase 2 hình học, ~3 giờ).
6. Chạy **cell 6** để xem file trên Drive, rồi tải adapter về máy.

> Mỗi phiên nên bấm vào tab Colab ~1 giờ/lần để tránh bị coi là idle.

## 4. Log kỳ vọng

```
Đọc 12962 mẫu từ /content/work/train.jsonl
=== KẾ HOẠCH TRAIN ===
Tổng mẫu           : 12962
Bỏ vì quá dài      : 174  {'precalculus': 69, ...}
Phân bố môn        : gsm8k 4000, geometry 1110, ...
Token p50/p90/p95  : 722 / 1043 / 1205 (max 2546)
Tổng bước          : ~1621
Ước lượng thời gian: ~11.5 giờ (26s/bước)
======================
Tiếp tục từ /content/drive/MyDrive/qwen3_4b_math_full/checkpoint-600   ← phiên 2+
{'loss': 0.68, ...}
```

- `s/it` ~**25–28** với batch 1.
- Loss: **1,2 → 0,55–0,65**. Nếu loss xuống dưới **0,2** quá sớm thì đang học vẹt —
  kiểm tra lại `--max-rows` có bị đặt khác 0 không.

## 5. Nếu gặp sự cố

| Hiện tượng | Xử lý |
|---|---|
| `CUDA out of memory` | Giữ `--batch-size 1` (đừng lên 2) |
| `Cannot connect to GPU backend` | Hết quota Colab → chờ reset hoặc dùng Kaggle |
| Runtime bị ngắt | Chạy lại cell 1 → 2 → 4, script tự resume từ checkpoint mới nhất |
| Loss = `nan` | Giảm `--lr 1e-4` rồi chạy lại từ checkpoint gần nhất |
| Muốn dừng sớm | Đóng tab; checkpoint gần nhất vẫn còn trên Drive |

## 6. Khi train xong

Tải từ `MyDrive/qwen3_4b_math_geo`:

- `adapter_model.safetensors` (~126 MB)
- `adapter_config.json`
- `tokenizer.json`, `tokenizer_config.json`, `chat_template.jinja`

Bỏ vào `D:\MathMind-AI\models\qwen3_4b_math_geo\`, rồi chạy:

```powershell
# 1. merge
.\.venv\Scripts\python.exe tools\gguf\merge_lora.py `
  --adapter models\qwen3_4b_math_geo --out models\qwen3-4b-merged-v3

# 2. convert f16
.\.venv\Scripts\python.exe tools\gguf\llama.cpp\convert_hf_to_gguf.py `
  models\qwen3-4b-merged-v3 --outfile tools\gguf\merged-v3-f16.gguf --outtype f16

# 3. quantize Q4_K_M
tools\gguf\bin\llama\llama-quantize.exe `
  tools\gguf\merged-v3-f16.gguf `
  models\qwen3-4b-gguf\Qwen3-4B-math-v3-merged-Q4_K_M.gguf Q4_K_M
```

Sau đó trỏ `.env`:

```ini
LOCAL_GGUF_MODEL=models/qwen3-4b-gguf/Qwen3-4B-math-v3-merged-Q4_K_M.gguf
```

Cuối cùng chạy P7 (350 câu) và so với baseline **23,71 %**.

## 7. Ước lượng thời gian tổng

| Việc | Thời gian |
|---|---:|
| Phase 1 (12.962 câu × 1 epoch) | ~11,5 giờ (3 phiên) |
| Phase 2 (1.110 câu hình học × 3 epoch) | ~3 giờ (1 phiên) |
| Merge + convert + quantize | ~15 phút |
| Smoke test + eval 20 câu | ~20 phút |
| P7 đầy đủ 350 câu | ~4,5 giờ |
