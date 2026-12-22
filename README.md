# MathMind-AI

**Trợ lý giải toán tiếng Việt** — RAG lai · LangGraph · Qwen3-4B (QLoRA → GGUF) · kiểm chứng bằng SymPy

[![CI](https://github.com/luudinhanh2005-design/MathMind-AI/actions/workflows/ci.yml/badge.svg)](https://github.com/luudinhanh2005-design/MathMind-AI/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/Python-3.10--3.12-blue)
![FastAPI](https://img.shields.io/badge/API-FastAPI-009688)
![React](https://img.shields.io/badge/UI-React%2019%20%2B%20Vite-61dafb)
![LLM](https://img.shields.io/badge/LLM-Qwen3--4B%20(QLoRA%2C%20GGUF)-7c3aed)

![Xem trước công thức AI đọc được từ ảnh bài làm (OCR)](docs/screenshots/ocr-preview.png)
![Trang lời giải từng bước với Gia sư AI](docs/screenshots/solve-steps.png)

MathMind-AI giải bài toán bằng tiếng Việt và trình bày lời giải từng bước: tìm bài đã giải
tương tự trong kho 7.495 bài (RAG lai), giải tất định bằng công cụ toán khi có thể, sinh lời
giải bằng Qwen3-4B fine-tune (QLoRA, lượng tử hoá Q4_K_M) chạy local qua `llama-server`, rồi
kiểm chứng đáp án bằng SymPy và bộ luật `math_constraints` trước khi trả về. Khi model local
không đạt, agent có thể chuyển sang model cloud theo chính sách cấu hình (`AI_MODE`).

## Mục lục

- [Tính năng](#tính-năng)
- [Giao diện](#giao-diện)
- [Kiến trúc](#kiến-trúc)
- [Bắt đầu nhanh](#bắt-đầu-nhanh)
- [Cấu hình tối thiểu](#cấu-hình-tối-thiểu)
- [Kiểm thử](#kiểm-thử)
- [Cấu trúc thư mục](#cấu-trúc-thư-mục)
- [Kết quả & bằng chứng](#kết-quả--bằng-chứng)
- [Tài liệu](#tài-liệu)
- [Giới hạn đã biết](#giới-hạn-đã-biết)
- [Xử lý lỗi thường gặp](#xử-lý-lỗi-thường-gặp)
- [Dữ liệu & giấy phép](#dữ-liệu--giấy-phép)

## Tính năng

- **Giải toán từng bước:** streaming câu trả lời, render LaTeX bằng KaTeX, tóm tắt kết luận,
  đồ thị tương tác ngay dưới lời giải, lưu lời giải và chia sẻ bằng link.
- **Gia sư AI:** hỏi đáp theo từng bước ("giải thích bước này", "tại sao lại làm vậy?",
  "kiểm tra giúp mình bước này"), gợi ý cách nhẩm nghiệm và bài tương tự.
- **RAG lai:** FAISS (BKAI Vietnamese bi-encoder, 768 chiều) + BM25 + RRF, reranker tuỳ chọn;
  7.495 bài Vietnamese-MATH làm ngữ cảnh tham khảo, có ngưỡng cosine để bỏ ngữ cảnh nhiễu.
- **Agent LangGraph (V2):** 9 node `prepare → rag_retrieval → math_tools → local_solve →
  evaluate_local → retry_local → cloud_fallback → verify → format`; local là chính, cloud chỉ
  sau khi evaluator cho phép; `AI_MODE=local_only` chặn tuyệt đối việc gọi cloud.
- **Công cụ toán tất định:** SymPy giải phương trình / hệ / bất phương trình một ẩn trước khi
  gọi LLM; 8 builder dựng lời giải từng bước (số học, số học nâng cao, giải tích, xác suất,
  hình học, tiền giải tích, đa bước, bậc hai) và 6 solver hình học; LLM chỉ diễn đạt lại.
- **Kiểm chứng đáp án:** verifier SymPy trả `verified` / `unverified` / `failed` (thà
  `unverified` còn hơn `failed` sai), tự sửa lời giải 1 lần khi `failed`; 39 module
  `math_constraints` kiểm tra miền xác định, nghiệm ngoại lai, dấu, đơn vị, tập nghiệm,
  bất đẳng thức, tương đương từng bước…; **Tem kiểm chứng toán học** gom kết quả thành 4 nhóm
  ngay trong trang Giải toán.
- **Hình học & trực quan tương tác:** vẽ hình phẳng 2D; Math Studio (đồ thị hàm số, hình học
  phẳng, khám phá tương tác với thanh trượt tham số, mặt 3D, khối 3D tự nhập); **Thư viện hình**
  lưu và chia sẻ hình; thanh trượt tham số `m` với mốc đặc biệt (tiếp xúc, giao điểm); kéo thả
  điểm / tâm khối / nhãn trên hình 3D.
- **Chấm bài:** nhập bài làm hoặc chụp ảnh, chọn thang điểm 10, nhận điểm dự kiến, lỗi mất
  điểm và nhận xét từng bước; chấm bằng luật SymPy / `math_constraints` (AI chỉ diễn đạt,
  tắt mặc định bằng `EXAM_GRADER_AI_ENABLED=0`).
- **Học tập:** Luyện tập (tự luận / trắc nghiệm / đúng–sai, XP, streak, lịch sử, hình trực quan
  kèm lời giải), Khoá học, Thư viện công thức, Sửa lỗi, Tiến độ học tập.
- **Đọc đề từ ảnh:** tải ảnh hoặc chụp trực tiếp bằng camera, OCR tiếng Việt (EasyOCR /
  Pix2Text) hoặc VLM, xem lại và sửa đề trước khi giải.
- **Cloud có kiểm soát:** fallback sang Groq / Gemini / OpenRouter / Mistral / Cloudflare /
  Qwen / Ollama theo `AI_MODE`; quota từng provider hiển thị ngay trên sidebar.
- **Tài khoản & quản trị:** đăng ký / đăng nhập JWT, trang quản trị người dùng, lớp học, cấu
  hình AI và giám sát.

## Giao diện

| Thư viện hình — lưu & chia sẻ hình, kéo tham số | Math Studio — khám phá tương tác, mặt 3D |
|---|---|
| <img src="docs/screenshots/gallery.png" alt="Thư viện hình: các thẻ hình có thanh trượt tham số, nút SVG/PNG" width="420"> | <img src="docs/screenshots/studio-3d.png" alt="Math Studio: mặt paraboloid 3D với thanh trượt tham số" width="420"> |
| **Khối 3D tự nhập điểm & phần tử** | **Biện luận tham số m — mốc đặc biệt** |
| <img src="docs/screenshots/geometry-3d.png" alt="Khối 3D tự nhập: chóp, cầu, khối hộp với toạ độ điểm" width="420"> | <img src="docs/screenshots/parameter-sandbox.png" alt="Thanh trượt tham số m: đường thẳng tiếp xúc parabol tại m = -1/4" width="420"> |
| **Luyện tập — XP, lời giải, hình trực quan** | **Tem kiểm chứng toán học từng bước** |
| <img src="docs/screenshots/practice.png" alt="Luyện tập: chỉnh xác, +30 XP, lời giải và đồ thị" width="420"> | <img src="docs/screenshots/verification-checklist.png" alt="Tem kiểm chứng toán học: điều kiện xác định, nghiệm ngoại lai, biện luận tham số, bước biến đổi" width="420"> |
| **Chấm bài — điểm dự kiến & nhận xét từng bước** | **Tiến độ học tập & hoạt động hình tương tác** |
| <img src="docs/screenshots/exam-grader.png" alt="Chấm bài: 10/10, nhận xét từng bước, lịch sử chấm" width="420"> | <img src="docs/screenshots/analytics.png" alt="Tiến độ: số bài đã giải, độ chính xác, hoạt động hình tương tác" width="420"> |

## Kiến trúc

```
React 19 (Vite) ──SSE/REST──► FastAPI (backend/app)
                                ├─ /api/math/*   giải, kiểm chứng, vẽ hình
                                ├─ /api/ai/*     trạng thái, giải, phản hồi
                                ├─ khoá học, luyện tập, chấm bài, tiến độ
                                └─ /api/admin/*  người dùng, lớp, cấu hình AI
                                       │  V2_ORCHESTRATOR_ENABLED=1
                                       ▼
                           LangGraph (ai_engine/orchestration)
   prepare → rag_retrieval → math_tools → local_solve → evaluate_local
           → [retry_local] → [cloud_fallback] → verify → format
                                       │
        ┌──────────────────────────────┼───────────────────────────────┐
        ▼                              ▼                               ▼
  RAG lai (retrieval.py)      SymPy / steps / geometry        LLM
  FAISS + BM25 + RRF          math_constraints/               Qwen3-4B GGUF (:8381)
                                                              hoặc provider cloud
```

- `AI_MODE=local_first` (mặc định trong code): local trước, cloud chỉ sau evaluator.
- `AI_MODE=cloud_first`: cloud (`cloud_solve`) trước, local khi cloud lỗi / bị chặn.
- `AI_MODE=local_only` / `cloud_fallback_disabled`: không gọi cloud.
- Nếu chưa cài LangGraph, orchestrator chạy tuần tự cùng thứ tự node.

Chi tiết: [docs/V2_IMPLEMENTATION.md](docs/V2_IMPLEMENTATION.md) và
[docs/V2_ARCHITECTURE_AUDIT.md](docs/V2_ARCHITECTURE_AUDIT.md).

## Bắt đầu nhanh

### Yêu cầu

- Windows 10/11 + PowerShell (các script `.ps1`)
- Python 3.10–3.12, Node.js ≥ 18
- ~3 GB đĩa cho model GGUF (~2,33 GB) + model embedding (~470 MB) — **weight không nằm trong repo**
- GPU NVIDIA tuỳ chọn: có thì nhanh hơn, không có vẫn chạy CPU
- Tuỳ chọn: Ollama, Docker Desktop

### Cách 1 — Chạy local (khuyến nghị)

```powershell
git clone https://github.com/luudinhanh2005-design/MathMind-AI.git
cd MathMind-AI
.\setup.ps1        # tạo .venv, cài Python/Node deps, tạo .env, tải model embedding
```

Tải model GGUF về `models\qwen3-4b-gguf\Qwen3-4B-math-v5-merged-Q4_K_M.gguf` (link tải và
cách tự tạo model từ adapter: [models/README.md](models/README.md)), rồi khai báo đường dẫn
trong `.env` theo máy của bạn:

```dotenv
AI_MODE=local_first
LLM_PROVIDER=local
LOCAL_BACKEND=gguf
LOCAL_GGUF_MODEL=<đường dẫn tới file .gguf>
LOCAL_SERVER_EXE=<đường dẫn tới llama-server.exe>
```

Khởi động toàn bộ hệ thống:

```powershell
.\start_all.ps1
```

| Thành phần | Địa chỉ |
|---|---|
| Giao diện web | http://127.0.0.1:5173 |
| API backend | http://127.0.0.1:8000 |
| llama-server | http://127.0.0.1:8381 |

Chạy riêng từng phần: `.\start_llama.ps1`, `.\start_backend.ps1`, hoặc `cd frontend; npm run dev`.
Kiểm tra môi trường trước khi chạy: `.\.venv\Scripts\python.exe check_setup.py`.

### Cách 2 — Docker (cloud-first / retrieval-only)

```powershell
copy .env.example .env      # điền ít nhất một provider key, ví dụ GROQ_API_KEY
docker compose up --build
```

Mở http://localhost (nginx phục vụ frontend, proxy `/api` vào backend cổng 8000). `.env.example`
đang đặt `AI_MODE=cloud_first`, `LLM_PROVIDER=groq`; Docker không chạy model GGUF local — muốn
local-first hãy dùng Cách 1. Không có API key vẫn chạy được chế độ chỉ tra cứu bài tương tự
(`RETRIEVAL_ONLY=always`).

### Cách 3 — Chỉ dùng CLI

```powershell
.\.venv\Scripts\python.exe ask.py "Giải phương trình x^2 - 5x + 6 = 0"
.\.venv\Scripts\python.exe ask.py --help
```

Hoặc cài như package: `pip install -e .` rồi dùng `mathmind "..."` và `mathmind-eval --limit 5`.
Xem thêm các cờ (`--sources`, `--json`, `--no-rag`, `--self-consistency`, `--image`, …) trong
[docs/USAGE.md](docs/USAGE.md).

## Cấu hình tối thiểu

| Biến | Mặc định | Ý nghĩa |
|---|---|---|
| `AI_MODE` | `local_first` (code); `.env.example` đặt `cloud_first` | `local_first` / `cloud_first` / `local_only` / `cloud_fallback_disabled` |
| `LLM_PROVIDER` | `groq` (`.env.example`) | Provider chính: `local` hoặc `groq`, `gemini`, `openrouter`, `mistral`, `cloudflare`, `qwen`, `ollama`, `auto` |
| `LOCAL_BACKEND` | `gguf` | `gguf` (llama-server) hoặc `hf` (transformers 4-bit) |
| `LOCAL_GGUF_MODEL`, `LOCAL_SERVER_EXE` | — | Đường dẫn file GGUF và `llama-server.exe` |
| `RETRIEVAL_ONLY` | `fallback` | `always` / `fallback` / `off` — chỉ trả bài tương tự khi không gọi được LLM |
| `VERIFY_ENABLED` | `1` | Bật/tắt kiểm chứng SymPy |
| `EXAM_GRADER_AI_ENABLED` | `0` | Bật nhận xét AI khi chấm bài (mặc định chỉ chấm bằng luật tất định) |

Toàn bộ biến (retrieval, routing, provider, quota, cache, verifier, math constraints, orchestrator):
[docs/CONFIGURATION.md](docs/CONFIGURATION.md) và [.env.example](.env.example).

## Kiểm thử

```powershell
python check_regression.py --skip-bench          # pytest, không cần LLM
python check_regression.py                       # pytest + bench 10 câu
.\smoke_e2e.ps1                                  # e2e toàn luồng (health, auth, solve, practice, courses, formulas, admin)

cd frontend; npx tsc -b; npx vitest run; npm run build
```

CI ([.github/workflows/ci.yml](.github/workflows/ci.yml)) chạy benchmark `math_constraints`
(chặn build nếu trap < 95% hoặc false-reject > 0%), kiểm tra import cốt lõi, `pytest` toàn bộ
và `mathmind --show-config`. Frontend hiện được kiểm tra thủ công (chưa nằm trong CI).

## Cấu trúc thư mục

```
backend/           FastAPI + SQLite: auth/JWT, khoá học, luyện tập, chấm bài, tiến độ, admin
frontend/          React 19 + Vite + TypeScript (KaTeX, mafs, three.js)
ai_engine/         LangGraph orchestration, RAG (BM25/RRF), math_tools, steps, geometry, guardrails, LLM
math_constraints/  Rule kiểm tra điều kiện toán học tất định (DOM, EXO, ALG, GEO, EQV, SET, UNIT, TRG, CMP, STEP…)
web/               Web UI tối giản (FastAPI + SSE)
data/              Dataset, FAISS index, eval set, hình vẽ, log
docs/              Kiến trúc, cấu hình, đánh giá, use case, UML, ảnh chụp trong docs/screenshots/
*.py (gốc)         Pipeline lõi dùng chung + CLI: rag_pipeline.py, retrieval.py, verifier.py,
                   solver_first.py, router.py, ask.py, evaluate_*.py, …
```

## Kết quả & bằng chứng

| Hạng mục | Kết quả | Nơi lưu |
|---|---|---|
| Constraint Engine (`math_constraints`) | Bắt **176/176** ca bẫy (100%); **0** chấm oan trên 168 ca hợp lệ (143 PASS, 25 UNKNOWN); p95 ≈ 8,8 ms | `reports/math_constraints/benchmark_latest.json` |
| Retrieval (100 câu, 91 có nhãn) | Label hit@1 **95,6%** · hit@4 **98,9%** · MRR **0,970** | `data/evaluation/retrieval_report.json` |
| End-to-end (Groq `openai/gpt-oss-120b`, 100 câu) | **99/100** đúng (1 câu bị cắt token) | `data/evaluation/rag_report.json` |
| Phân loại dễ/khó (4.996 câu MATH) | Accuracy **66,5%** · Precision 64,5% · Recall **75,6%** | `data/evaluation/` |
| Verifier SymPy (100 dự đoán) | 0 false negative; 98/100 `unverified` (cố ý thận trọng) | `data/evaluation/verifier_report.json` |
| Kiểm thử (20/12/2026) | 1.644 test Python pass · 131 test frontend pass · `tsc -b` sạch | [docs/EVALUATION.md](docs/EVALUATION.md) |

Cách đo, phân tích câu sai, so sánh nhiều lần chạy và ý nghĩa từng chỉ số:
[docs/EVALUATION.md](docs/EVALUATION.md).

## Tài liệu

| Tài liệu | Nội dung |
|---|---|
| [docs/USAGE.md](docs/USAGE.md) | Các lệnh CLI, cờ, web UI local, đọc ảnh đề, Ollama, máy yếu |
| [docs/CONFIGURATION.md](docs/CONFIGURATION.md) | Toàn bộ biến môi trường và bảng provider |
| [docs/EVALUATION.md](docs/EVALUATION.md) | Đánh giá retrieval, RAG, verifier, math constraints, hình học |
| [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md) | Lỗi thường gặp, chạy trên máy khác, Docker, tải dữ liệu |
| [docs/V2_IMPLEMENTATION.md](docs/V2_IMPLEMENTATION.md) | Kiến trúc V2, `AI_MODE`, vận hành, kết quả kiểm thử |
| [docs/V2_ARCHITECTURE_AUDIT.md](docs/V2_ARCHITECTURE_AUDIT.md) | Hiện trạng trước V2 và phạm vi nâng cấp |
| [docs/MATH_CONSTRAINTS.md](docs/MATH_CONSTRAINTS.md) | Các rule kiểm chứng ràng buộc toán học |
| [docs/USE_CASE_CATALOG.md](docs/USE_CASE_CATALOG.md) | Danh mục use case và tác nhân |
| [models/README.md](models/README.md) | Cài đặt và chạy model local (GGUF / LoRA / HF) |
| [docs/PROJECT_SUMMARY.md](docs/PROJECT_SUMMARY.md) | Tóm tắt dự án (English) |

## Giới hạn đã biết

- Kho tham chiếu 7.495 bài (7 nhóm), trong đó hình học còn ít (870 bài).
- Bài chứng minh, Olympic hoặc rất khó: chỉ nên xem lời giải là gợi ý, không đảm bảo đúng.
- Verifier trả `unverified` cho phần lớn bài đếm, bài chữ, hình học cần hình vẽ (cố ý thận
  trọng để tránh `failed` sai). Chỉ khi `failed` pipeline mới nhờ LLM sửa 1 lần.
- Vẽ hình hỗ trợ hình phẳng 2D và các dạng 3D có trong Math Studio (mặt, khối, khối tự nhập);
  hình học không gian phức tạp chưa hỗ trợ.
- Chấm bài hiện chấm theo bước bằng luật tất định; nhận xét bằng AI đang tắt mặc định.
- Free tier của provider cloud giới hạn token/ngày và thay đổi theo thời gian; quota client-side
  chỉ là ước lượng (Cloudflare đếm theo neurons).
- Model weights, `.env`, dataset lớn và artifact huấn luyện không nằm trong repo.

## Xử lý lỗi thường gặp

| Lỗi | Cách xử lý |
|---|---|
| `ModuleNotFoundError: config` | Chạy lệnh từ thư mục gốc repo, không `cd` vào thư mục con |
| Lỗi font tiếng Việt trên PowerShell | `$env:PYTHONUTF8=1; chcp 65001` |
| Router báo "chưa có API key" | Copy `.env.example` → `.env` và điền key, hoặc dùng Cách 1 với model local |
| `model_not_found` | Đổi `GROQ_MODEL` / `GEMINI_MODEL` / `MISTRAL_MODEL` / `CLOUDFLARE_MODEL` trong `.env` |
| Ollama connection error | Chạy `ollama serve` và `ollama pull <model>` |

Chi tiết: [docs/TROUBLESHOOTING.md](docs/TROUBLESHOOTING.md).

## Dữ liệu & giấy phép

- Dữ liệu toán được chuyển ngữ phục vụ học tập/nghiên cứu. Kiểm tra license của dataset gốc
  (Vietnamese-MATH, Viet-Geometry-VQA, MATH, …) trước khi phân phối lại hoặc dùng thương mại.
- Repo chưa có file `LICENSE` cho mã nguồn — vui lòng liên hệ tác giả trước khi sử dụng lại.

## Đóng góp

Issue và pull request đều được chào đón. Trước khi gửi PR, chạy `python check_regression.py --skip-bench`
và (nếu sửa frontend) `cd frontend; npx tsc -b; npx vitest run`.
