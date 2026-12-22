# Xử lý lỗi thường gặp

## 1. Lỗi môi trường

**`ModuleNotFoundError: config`**
Chạy lệnh từ thư mục gốc repo, không `cd` vào thư mục con. Các script dùng import phẳng
(`config`, `retrieval`, …) nên cần `PYTHONPATH` là thư mục gốc.

**`UnicodeEncodeError` trên PowerShell**
Các script đã gọi `setup_utf8()`. Nếu vẫn lỗi:

```powershell
$env:PYTHONUTF8=1
chcp 65001
```

**Tiếng Việt bị lỗi khi pipe input**
PowerShell 5.1 có thể pipe sai bảng mã, làm hỏng dấu tiếng Việt dù màn hình vẫn hiển thị đúng.
Truyền đề bài qua tham số thay vì pipe:

```powershell
.\.venv\Scripts\python.exe search_rag.py "Tính diện tích hình tròn bán kính 5"
```

**Cảnh báo symlink HuggingFace**
Chỉ là cảnh báo cache của HuggingFace, không ảnh hưởng. Có thể bỏ qua hoặc bật Developer Mode
trên Windows.

**PowerShell chặn script `.ps1`**

```powershell
Set-ExecutionPolicy -Scope CurrentUser -ExecutionPolicy RemoteSigned -Force
```

**Thiếu `llama-server.exe` / không tìm thấy model GGUF**
Kiểm tra `LOCAL_GGUF_MODEL`, `LOCAL_SERVER_EXE` trong `.env` trỏ đúng file trên máy hiện tại.
Cách tải / tự tạo model: [`models/README.md`](../models/README.md). Kiểm tra nhanh:

```powershell
.\.venv\Scripts\python.exe local_llm.py
```

## 2. Lỗi provider / LLM

**Router báo "chưa có API key"**
Chưa có `.env` hoặc key rỗng. Copy `.env.example` → `.env` và điền ít nhất một key, hoặc chạy
local-first (Cách 1 trong README). Xem trạng thái:

```powershell
.\.venv\Scripts\python.exe ask.py --provider-status
.\.venv\Scripts\python.exe router.py --quota
```

**`model_not_found`**
Model free tier đổi tên theo thời gian. Lấy danh sách mới rồi cập nhật `.env`:

```powershell
.\.venv\Scripts\python.exe experiments\provider_probe.py groq
```

```dotenv
GROQ_MODEL=openai/gpt-oss-120b
GEMINI_MODEL=gemini-3.8-flash
MISTRAL_MODEL=mistral-small-latest
CLOUDFLARE_MODEL=@cf/openai/gpt-oss-120b
```

**Hết quota giữa lúc eval**
Free tier giới hạn **token/ngày**, không chỉ số request. Router sẽ báo hết quota và chuyển
fallback; chạy tiếp bằng `evaluate_rag.py --resume` khi quota reset.

**Ollama connection error**
Chưa chạy `ollama serve` hoặc chưa pull model:

```powershell
ollama serve
ollama pull qwen2.5:1.5b
```

## 3. Lỗi khi chạy web app

**Cổng đã bị chiếm**
Đổi `BackendPort` / `FrontendPort` khi chạy `start_all.ps1`, hoặc `UI_PORT` cho web UI tối giản.
Kiểm tra tiến trình đang giữ cổng:

```powershell
Get-NetTCPConnection -LocalPort 8000,5173,8381 -State Listen | Select-Object LocalPort, OwningProcess
```

**Frontend gọi API bị CORS / sai địa chỉ**
Frontend dev dùng proxy `/api` → `http://127.0.0.1:8000` (xem `frontend/vite.config.ts`). Khi
chạy Docker, `/api` do nginx proxy. Nếu tách backend ra máy khác, khai báo `ALLOWED_ORIGINS`.

**Docker không dùng được model local**
Container không chạy llama-server/GGUF. Dùng Docker cho web stack + provider cloud /
retrieval-only, hoặc chạy local bằng `start_all.ps1`.

**`ENVIRONMENT=production` nhưng app không khởi động**
Phải đặt `SECRET_KEY` khác giá trị mặc định:

```powershell
python -c "import secrets; print(secrets.token_hex(32))"
```

## 4. Chạy trên máy khác (Windows)

Repo chỉ chứa source code: **không** có model nặng, `.env`, dataset lớn hay artifact huấn luyện.

1. **Clone project**

   ```powershell
   git clone https://github.com/luudinhanh2005-design/MathMind-AI.git
   cd MathMind-AI
   ```

2. **Cài môi trường**

   ```powershell
   .\setup.ps1
   ```

   Script tạo `.venv`, cài dependencies Python, `npm install` cho frontend, tạo `.env` từ
   `.env.example` (nếu chưa có) và tải trước model embedding.

3. **Tải model GGUF mặc định**
   - File: `Qwen3-4B-math-v5-merged-Q4_K_M.gguf` (~2,33 GB) — link Drive/HuggingFace của nhóm,
     hoặc tự tạo từ adapter theo [`models/README.md`](../models/README.md).
   - Đặt vào: `models\qwen3-4b-gguf\Qwen3-4B-math-v5-merged-Q4_K_M.gguf`

4. **Cập nhật `.env` theo máy mới** (đừng giữ đường dẫn `E:\MathMind-AI\...` của máy cũ)

   ```dotenv
   AI_MODE=local_first
   LLM_PROVIDER=local
   LOCAL_GGUF_MODEL=<đường dẫn tới file .gguf>
   LOCAL_SERVER_EXE=<đường dẫn tới llama-server.exe>
   ```

5. **Chạy**

   ```powershell
   .\start_all.ps1
   ```

   Hoặc chạy riêng: `.\start_llama.ps1`, `.\start_backend.ps1`, `cd frontend; npm run dev`.

## 5. Dữ liệu & FAISS index

**`data/vector_db/` chưa có**
Rebuild index từ corpus:

```powershell
.\.venv\Scripts\python.exe build_vector_db.py
```

**Dataset Viet-Geometry-VQA không tải được**
Dataset gated: cần đăng ký quyền truy cập trên Hugging Face rồi truyền token:

```powershell
.\.venv\Scripts\python.exe download_viet_geo_vqa.py --hf-token your_hf_token
```

Xem thêm [USAGE.md](USAGE.md#6-tải-dataset-viet-geometry-vqa-tuỳ-chọn).

## 6. Kiểm chứng / chấm bài

**Verifier trả `unverified` nhiều**
Đây là thiết kế an toàn: bài đếm, bài chữ, chứng minh, hình học cần hình vẽ không đủ dữ kiện để
kết luận. Chỉ khi `failed` pipeline mới nhờ LLM sửa một lần. Không hạ chuẩn verifier để "đẹp"
báo cáo — nếu phát hiện câu đúng bị `failed`, sửa parser của `verifier.py` và thêm test hồi quy.

**Chấm bài báo điểm lạ**
Chấm bài mặc định chạy bằng luật tất định (SymPy + `math_constraints`), AI chỉ diễn đạt và đang
tắt (`EXAM_GRADER_AI_ENABLED=0`). Kiểm tra lại đề / bài làm đã đúng định dạng chưa; bảng luật
trừ điểm nằm trong `math_constraints/` và báo cáo ở `reports/exam_grader/`.

## 7. Kiểm thử & CI

```powershell
python check_regression.py --skip-bench   # pytest, không cần LLM
python check_regression.py                # pytest + bench 10 câu
.\smoke_e2e.ps1                           # e2e khi backend đang chạy
```

Nếu `pytest` lỗi thu thập do trùng package `scripts`, kiểm tra đang chạy đúng Python của
`.venv` và `PYTHONPATH` là thư mục gốc repo.
