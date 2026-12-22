# Sử dụng

## 1. CLI (`ask.py`)

```powershell
# Hỏi một bài
.\.venv\Scripts\python.exe ask.py "Giải phương trình x^2 - 5x + 6 = 0"

# Kèm nguồn tham khảo
.\.venv\Scripts\python.exe ask.py "Tính diện tích hình tròn bán kính 5" --sources

# Chế độ tương tác
.\.venv\Scripts\python.exe ask.py

# Xuất JSON (dùng cho tích hợp khác)
.\.venv\Scripts\python.exe ask.py "..." --json

# Không dùng RAG (so sánh)
.\.venv\Scripts\python.exe ask.py "..." --no-rag

# Không tự vẽ hình (tắt vẽ mặc định)
.\.venv\Scripts\python.exe ask.py "..." --no-draw

# Xem cấu hình hiệu lực sau khi áp dụng .env (TOP_K, reasoning, self-consistency)
.\.venv\Scripts\python.exe ask.py --show-config

# Bật self-consistency (chạy LLM 3 lần, bỏ phiếu đáp án; chậm hơn ~3 lần)
.\.venv\Scripts\python.exe ask.py "..." --self-consistency

# Ép mức reasoning cho Groq gpt-oss
.\.venv\Scripts\python.exe ask.py "..." --reasoning-effort high

# Chỉ tìm bài tương tự, không gọi LLM (retrieval-only)
.\.venv\Scripts\python.exe search_rag.py "Tính diện tích hình tròn bán kính 5"
.\.venv\Scripts\python.exe ask.py "Tính diện tích hình tròn bán kính 5" --no-llm

# Xem thứ tự provider + quota còn lại
.\.venv\Scripts\python.exe ask.py --provider-status

# Kiểm tra provider / quota
.\.venv\Scripts\python.exe router.py --quota
.\.venv\Scripts\python.exe router.py --prompt "1+1 bằng mấy?"
```

> PowerShell 5.1 có thể pipe sai bảng mã làm hỏng dấu tiếng Việt: hãy truyền đề bài qua tham số
> (như trên) thay vì pipe `echo "..." | python ask.py`.

### Cài như một package (tuỳ chọn)

```powershell
.\.venv\Scripts\python.exe -m pip install -e .
mathmind "Giải phương trình x^2 - 5x + 6 = 0"
mathmind-eval --limit 5
```

Sau khi cài, có thể chạy `mathmind` từ bất kỳ thư mục nào. Kiểm tra môi trường:

```powershell
.\.venv\Scripts\python.exe check_setup.py          # kiểm tra file / provider
.\.venv\Scripts\python.exe check_setup.py --llm    # kiểm tra cả kết nối LLM (tốn 1 request nhỏ)
```

`check_setup.py` trả mã 0 khi sẵn sàng, mã 1 khi còn thiếu file / provider. Chỉ cần **một**
provider là pipeline chạy được; các provider còn lại là fallback.

## 2. Web app

### Chạy đầy đủ (khuyến nghị)

```powershell
.\setup.ps1          # lần đầu: tạo .venv, cài deps Python/Node, tạo .env, tải model embedding
.\start_all.ps1      # llama-server (:8381) + backend (:8000) + frontend (:5173)
```

- Giao diện: <http://127.0.0.1:5173> — đăng ký tài khoản ở `/register`, đăng nhập ở `/login`.
- Các trang chính: Giải toán (`/solve`), Luyện tập (`/practice`), Khoá học (`/courses`),
  Công thức (`/formulas`), Math Studio (`/studio`), Thư viện hình (`/gallery`), Máy tính /
  OCR (`/vision`), Sửa lỗi & Chấm bài (`/error-check`), Tiến độ (`/analytics`), Hồ sơ (`/profile`).
- Quản trị (`/admin`, `/admin/users`, `/admin/classes`, `/admin/ai`, `/admin/monitoring`):
  cần tài khoản admin.

Chạy riêng từng phần:

```powershell
.\start_llama.ps1        # chỉ llama-server với model GGUF trong .env
.\start_backend.ps1      # chỉ FastAPI backend
cd frontend; npm run dev # chỉ frontend (proxy /api -> 127.0.0.1:8000)
```

Tùy chọn của `start_all.ps1`: `-SkipFrontend`, `-SkipLlama`, `-BackendOnly`, `-BackendPort`,
`-FrontendPort`.

### Web UI tối giản

Ngoài frontend React còn có một web UI nhẹ chạy trên chính máy (chỉ `127.0.0.1`, không cần
đăng nhập):

```powershell
.\.venv\Scripts\python.exe -m web.server     # hoặc: mathmind-ui
```

Mặc định mở <http://127.0.0.1:8080> (đổi bằng `UI_HOST` / `UI_PORT`). Tính năng: streaming
token + KaTeX (bundle local), chip kiểm chứng SymPy inline, panel nguồn, vẽ hình 2D, giải thích
chi tiết, đính kèm ảnh đề, lịch sử SQLite (`data/ui/history.db`), quota theo provider trên
sidebar, cài đặt theme / `top_k` / `max_tokens` / `temperature` / provider. Máy yếu chỉ chạy
một lời giải tại một thời điểm để không quá tải RAM.

Cấu trúc: `web/server.py` (FastAPI + SSE) · `web/service.py` (singleton `RAGPipeline` + lock) ·
`web/history.py` (SQLite) · `web/static/` (HTML/CSS/JS + vendor KaTeX, markdown-it, DOMPurify) ·
test: `tests/test_web_api.py`.

### Chạy bằng Docker

Xem mục 10 trong [CONFIGURATION.md](CONFIGURATION.md#10-docker--production).

## 3. Đọc ảnh đề bài

Ba cách đọc ảnh, cấu hình bằng `VISION_PROVIDER` (phân tách bằng dấu phẩy, thử lần lượt):

| Giá trị | Mô tả |
|---|---|
| `easyocr` | OCR chữ Việt có dấu + tiếng Anh, chạy CPU — phù hợp đề in / screenshot |
| `easyocr,pix2text` | EasyOCR cho chữ, Pix2Text fallback cho công thức (mặc định) |
| `openrouter` / `ollama` | VLM đọc ảnh (cần `OPENROUTER_API_KEY` hoặc Ollama với `VISION_MODEL`) |

Cài OCR local (CPU, không cần GPU):

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-ocr.txt
```

Ảnh tối đa 8 MB. Trước khi OCR, ảnh nền tối được tự đảo sang nền trắng, ảnh nhỏ được phóng to
và làm nét; kết quả được chuẩn hoá (bỏ `$...$`, `\mathbf{}`, đổi `x²` → `x^2`, sửa nhãn
`A/B/C/D`). Trên web app, ảnh đề được xem lại và sửa trước khi bấm **Giải ngay**; trang Giải
toán còn có nút chụp ảnh trực tiếp bằng camera.

## 4. Ollama offline

```powershell
ollama pull qwen2.5:1.5b
ollama serve
```

Sau đó thêm `ollama` vào `LLM_FALLBACKS` / đặt `LLM_PROVIDER=ollama` (hoặc chọn `ollama` trên
giao diện quản trị). Không nên chạy Ollama 7B trên máy yếu; nếu cần offline hoàn toàn hãy dùng
`qwen2.5:1.5b` hoặc `qwen2.5:3b` và giữ `RETRIEVAL_ONLY=fallback` làm lưới an toàn.

## 5. Máy yếu không GPU (cloud-first + retrieval-only)

Embedding + FAISS + SymPy đều chạy CPU. Cấu hình khuyến nghị cho máy yếu:

```dotenv
AI_MODE=cloud_first
LLM_PROVIDER=groq
LLM_FALLBACKS=openrouter,qwen,ollama
RETRIEVAL_ONLY=fallback
```

| Giá trị `RETRIEVAL_ONLY` | Ý nghĩa |
|---|---|
| `always` | Luôn chỉ trả bài tương tự, không gọi LLM |
| `fallback` | Chỉ khi **tất cả** provider đều thất bại (mặc định) |
| `off` | Không dùng; hết LLM thì báo lỗi |

## 6. Tải dataset Viet-Geometry-VQA (tuỳ chọn)

Dataset này là **gated** (cần đăng ký truy cập trên Hugging Face):

```powershell
# 1. Đăng ký truy cập trên https://huggingface.co/datasets/5CD-AI/Viet-Geometry-VQA
# 2. Tạo token tại https://huggingface.co/settings/tokens
# 3. Tải dataset về
.\.venv\Scripts\python.exe download_viet_geo_vqa.py --hf-token your_hf_token
# Kết quả lưu tại data/processed/viet_geo_vqa.csv

# 4. Hợp nhất vào corpus chính (tuỳ chọn, thủ công) rồi rebuild FAISS index
.\.venv\Scripts\python.exe build_vector_db.py
```

## 7. Kiểm thử nhanh

```powershell
python check_regression.py --skip-bench   # pytest, không cần LLM
python check_regression.py                # pytest + bench 10 câu
.\smoke_e2e.ps1                           # e2e khi backend đang chạy: health, register, login, solve, gamification, practice, courses, formulas, admin
```

Đánh giá retrieval / RAG / verifier: xem [EVALUATION.md](EVALUATION.md).
