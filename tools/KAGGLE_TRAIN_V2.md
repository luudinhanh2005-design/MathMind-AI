# Train V2 trên Kaggle — Viet-Geometry-VQA

Tất cả lệnh chạy trong `D:\MathMind-AI` (PowerShell). Không cần GPU local.

## 0. Đã chuẩn bị sẵn

| Thư mục | Nội dung | Dung lượng |
|---|---|---|
| `kaggle_upload\viet-geometry-vqa` | dataset `save_to_disk` (4.072 mẫu) | 350 MB |
| `kaggle_upload\v1-adapter` | adapter V1 checkpoint-1730 + tokenizer + chat template | 137 MB |
| `kaggle_upload\v1-sft` | `train.jsonl` V1 (13.136 mẫu) để trộn replay | 40 MB |
| `tools\kaggle_train_viet_geometry_vqa.ipynb` | notebook 10 cell | — |
| `tools\kernel-metadata.json` | id `mink26/mathmind-train-viet-geometry-vqa` | — |

## 1. Upload 3 dataset (chỉ lần đầu)

```powershell
cd D:\MathMind-AI
kaggle datasets create -p kaggle_upload\viet-geometry-vqa --dir-mode zip
kaggle datasets create -p kaggle_upload\v1-adapter --dir-mode zip
kaggle datasets create -p kaggle_upload\v1-sft --dir-mode zip
```

Nếu báo `already exists` (đã upload trước đó), dùng `version`:

```powershell
kaggle datasets version -p kaggle_upload\v1-adapter -m "cap nhat adapter V1" --dir-mode zip
```

Kiểm tra:

```powershell
kaggle datasets list -m
```

## 2. Chạy notebook (train ngầm, tắt máy được)

```powershell
cd D:\MathMind-AI
kaggle kernels push -p tools
```

Lệnh này upload notebook + chạy ngay (tương đương Save & Run All). Sau khi lệnh trả về,
**có thể tắt máy**.

Theo dõi:

```powershell
kaggle kernels status mink26/mathmind-train-viet-geometry-vqa
```

Tải kết quả:

```powershell
kaggle kernels output mink26/mathmind-train-viet-geometry-vqa -p kaggle_out
```

Hoặc vào web: Kaggle → Your Work → notebook → tab Output.

## 3. Dữ liệu notebook tạo ra (số liệu thật, đã test local)

| Bước | Kết quả |
|---|---|
| Dòng Viet-Geometry-VQA giữ lại | 2.913 / 4.072 (loại 1.159 dòng không phải hình học) |
| Cặp Q/A sau dedup | 14.542 |
| Replay V1 (20%) | 2.908 |
| Train / Val | 16.578 / 872 (val eval rút còn 300 mẫu) |
| Token p50 / p95 | 824 / 1.161 (bỏ mẫu > 1.536) |
| Bước tối ưu (2 epoch, bs 1, accum 8) | ~4.146 |

Thời gian ước tính trên T4: **1,5 – 2,5 giờ**.

## 4. Output cần tải về

```
MathMind-AI-V2/
  final_adapter/            <- adapter V2 (dùng để merge/quantize)
  checkpoints/              <- checkpoint-100, 200, ... (giữ 3 gần nhất)
  logs/training_report.json
  logs/training_log.csv
  eval/sample_predictions.json
MathMind-AI-V2-output.zip   <- tất cả ở trên
```

## 5. Sau khi train xong (làm trên máy local)

1. Giải nén, đặt `final_adapter` vào `D:\MathMind-AI\models\qwen3_4b_math_geometry\`.
2. Merge adapter vào base (script merge hiện có) → tên file GGUF **phải chứa `merged`**.
3. Quantize Q4_K_M, trỏ `.env` sang file mới, restart llama-server cổng 8381.
4. Chạy `evaluate_rag.py` trên 100 câu để so với mốc v3b (25,0%).

## Ghi chú kỹ thuật

- Adapter V1 được nạp `is_trainable=True` và **train tiếp**, không merge, không tạo LoRA mới.
- Không tìm thấy adapter → notebook `raise FileNotFoundError`, dừng ngay (không train từ base).
- Chat template bật `enable_thinking=False` để khớp lúc inference ở backend.
- Mask prompt: chỉ tính loss trên phần trả lời (giống V1).
- Checkpoint mỗi 100 bước; chạy lại notebook sẽ tự resume từ checkpoint mới nhất.
- Dataset này **không có `\boxed{}`** (toàn chứng minh), nên trộn 20% replay V1 để giữ thói quen
  trả lời có `\boxed{}` và không quên kiến thức đại số.
