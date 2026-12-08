# MathMind-AI V2 — Kiến trúc, cấu hình, vận hành, kết quả kiểm thử

## 1. Kiến trúc thực tế

```
React (Vite)  ──SSE/REST──►  FastAPI backend (backend/app)
                              │
                              ├─ /api/math/*  (giữ nguyên, tương thích)
                              ├─ /api/ai/*    (mới: status/health/solve/feedback)
                              │
                              └─ app.core.engine.solve_math
                                   │  V2_ORCHESTRATOR_ENABLED=1
                                   ▼
                         ai_engine.orchestration (LangGraph)
                         prepare → rag_retrieval → math_tools
                              → local_solve → evaluate_local
                              → [retry_local → evaluate_retry]
                              → [cloud_fallback]  (có điều kiện)
                              → verify → format
                                   │
            ┌──────────────────────┼───────────────────────┐
            ▼                      ▼                       ▼
   rag_pipeline.py        ai_engine.math_tools      ai_engine.llm
   (FAISS + BM25/RRF)     (SymPy tất định)          (hardware/model/cloud)
            │
            ▼
   local_llm.py → llama-server (Qwen3-4B merged GGUF, 127.0.0.1:8381)
```

LangGraph chỉ **điều phối**; suy luận local, math tools, verifier và cloud là
các thành phần độc lập. Nếu chưa cài LangGraph, `Orchestrator` chạy tuần tự
cùng thứ tự node (fallback nội bộ).

### Luồng quyết định
1. `prepare`: chuẩn hoá câu hỏi, phân loại độ khó/dạng bài.
2. `rag_retrieval`: retrieve hybrid, áp gate cosine.
3. `math_tools`: thử giải tất định; chỉ nhận khi **chắc chắn**.
4. `local_solve`: gọi pipeline với `providers=["local"]` — **không** để router
   tự fallback cloud.
5. `evaluate_local`: PASS / NEED_RETRY / NEED_CLOUD_FALLBACK / FAILED.
6. `retry_local`: tối đa `LOCAL_MAX_RETRIES`.
7. `cloud_fallback`: chỉ khi `decide()` cho phép (AI_MODE + policy + xác nhận).
8. `verify`: kiểm chứng cuối (SymPy/math tool), chọn payload local/cloud/tool.
9. `format`: trả response tương thích + metadata `evaluation`, `orchestration`,
   `model_source`, `inference_device`, `fallback_used`, `execution_status`.

### AI_MODE
| Giá trị | Hành vi cloud |
|---|---|
| `local_first` (mặc định) | Cloud chỉ sau local + evaluator + policy |
| `local_only` | **Tuyệt đối không** gọi cloud, kể cả khi local lỗi |
| `cloud_fallback_disabled` | Không cloud; khác `local_only` ở ngữ nghĩa cấu hình |

Lỗi local server **không** tự động chuyển cloud khi
`CLOUD_FALLBACK_ON_LOCAL_SERVER_ERROR=0` (mặc định).

## 2. API mới

| Method | Endpoint | Mô tả |
|---|---|---|
| GET | `/api/ai/health?deep=` | Health check thật (file GGUF, llama-server, CUDA, probe) |
| GET | `/api/ai/model/status?deep=` | Trạng thái model/thiết bị/runtime |
| POST | `/api/ai/model/start` | Admin khởi động llama-server |
| POST | `/api/ai/model/stop` | Admin dừng server do V2 quản lý |
| GET | `/api/ai/hardware` | CPU/RAM/GPU/VRAM/CUDA |
| GET | `/api/ai/settings` | Cấu hình V2 (không lộ secret) |
| GET | `/api/ai/providers` | Provider cloud đã cấu hình (không lộ key) |
| GET | `/api/ai/rag/status` | Backend RAG, BM25, reranker, index |
| POST | `/api/ai/solve` | Solve V2 (schema giống `/api/math/solve`) |
| POST | `/api/ai/feedback` | Ghi phản hồi JSONL |

`/api/math/solve` và `/api/math/solve/stream` giữ nguyên; khi V2 bật, chúng
tự dùng orchestrator và trả thêm metadata. Stream V2 phát một `delta` lớn sau
khi graph xong (không giả lập token streaming).

## 3. Tệp tạo mới / sửa đổi

### Tạo mới
```
ai_engine/__init__.py
ai_engine/settings.py
ai_engine/llm/__init__.py
ai_engine/llm/hardware_manager.py
ai_engine/llm/model_manager.py
ai_engine/llm/health_check.py
ai_engine/llm/cloud_fallback.py
ai_engine/verification/__init__.py
ai_engine/verification/answer_evaluator.py
ai_engine/math_tools/__init__.py
ai_engine/math_tools/engine.py
ai_engine/rag/__init__.py
ai_engine/rag/bm25.py
ai_engine/rag/fusion.py
ai_engine/rag/reranker.py
ai_engine/orchestration/__init__.py
ai_engine/orchestration/graph.py
ai_engine/orchestration/state.py
ai_engine/orchestration/nodes.py
ai_engine/orchestration/conditions.py
ai_engine/orchestration/routing.py
ai_engine/orchestration/error_handler.py
ai_engine/orchestration/checkpoint.py
backend/app/api/ai.py
scripts/v2_benchmark.py
tests/test_v2_settings.py
tests/test_v2_cloud_fallback.py
tests/test_v2_answer_evaluator.py
tests/test_v2_math_tools.py
tests/test_v2_rag_hybrid.py
tests/test_v2_orchestration.py
tests/test_v2_api.py
docs/V2_ARCHITECTURE_AUDIT.md
docs/V2_IMPLEMENTATION.md
```

### Sửa đổi (tối thiểu, có kiểm soát)
```
config.py                     thêm cờ RAG hybrid/reranker
retrieval.py                  BM25 + RRF + reranker tùy chọn
rag_pipeline.py               nhận prefetched docs/difficulty/tool result
backend/app/main.py           đăng ký router /api/ai
backend/app/core/engine.py    định tuyến V2, giữ đường cũ
backend/app/schemas/math.py   thêm trường metadata V2 (không phá vỡ)
backend/app/api/math.py       truyền user_confirmed_cloud
frontend/src/pages/Solver.tsx hiển thị model/thiết bị thật + metadata
frontend/src/pages/TeacherClassDetail.tsx  sửa type thiếu answers_json (build)
.env.example                  thêm biến V2
```

### Không thay đổi
Checkpoint, adapter, merged model, GGUF, dataset, DB schema, JWT, các trang
frontend khác, toàn bộ route `/api/*` cũ.

## 4. Cấu hình chính

| Biến | Mặc định | Ý nghĩa |
|---|---|---|
| `AI_MODE` | `local_first` | Chính sách local/cloud |
| `V2_ORCHESTRATOR_ENABLED` | `1` | Bật LangGraph orchestration |
| `CLOUD_FALLBACK_ENABLED` | `1` | Cho phép cloud fallback |
| `CLOUD_FALLBACK_REQUIRE_CONFIRMATION` | `1` | Cần `user_confirmed_cloud=true` |
| `CLOUD_FALLBACK_ON_LOCAL_SERVER_ERROR` | `0` | Không đẩy câu hỏi lên cloud khi server lỗi |
| `HARDWARE_AUTO_DETECT` | `1` | Tự dò GPU/CUDA/VRAM |
| `INFERENCE_DEVICE` | `auto` | `auto`/`cpu`/`gpu` |
| `RAG_BACKEND` | `hybrid` | `faiss` hoặc `hybrid` |
| `RAG_BM25_ENABLED` | `1` | Bật BM25 |
| `RAG_RERANKER_ENABLED` | `0` | Tắt đến khi benchmark |
| `LOCAL_MAX_RETRIES` | `1` | Số lần retry local |
| `EVALUATOR_MIN_STEPS` | `2` | Ngưỡng bước tối thiểu (mềm) |

Xem `.env.example` mục "MathMind-AI V2" để biết toàn bộ.

## 5. Chạy thử

```powershell
# 1) Kích hoạt venv
D:\MathMind-AI\.venv\Scripts\Activate.ps1

# 2) (tuỳ chọn) kiểm tra model/hardware trước khi chạy
python -c "from ai_engine.llm import health_check; print(health_check.check(deep=True))"

# 3) Chạy backend
cd D:\MathMind-AI\backend
uvicorn app.main:app --host 127.0.0.1 --port 8000

# 4) Chạy frontend
cd D:\MathMind-AI\frontend
npm.cmd run dev
```

Model local được `local_llm.py`/`model_manager.py` tự bật khi cần
(`LOCAL_AUTO_START=1`). llama-server chỉ bind `127.0.0.1`.

> Lưu ý môi trường: nếu tiến trình cha bị kill theo cây tiến trình (một số
> sandbox/CI), llama-server do script tạm khởi động có thể dừng theo. Khi chạy
> backend dài hạn thì server do backend quản lý và tồn tại bình thường.

## 6. Kết quả kiểm thử

### Unit/API tests
- Tổng: **315 test**, tất cả **pass** (`pytest -o addopts="" -q`).
- Trong đó **50 test V2** mới: settings, cloud policy, evaluator, math tools,
  BM25/RRF, orchestration với pipeline giả, route API.
- Frontend: `npm.cmd run build` **thành công** (đã sửa lỗi type có sẵn ở
  `TeacherClassDetail.tsx`).

### Benchmark suy luận thật
Chạy `scripts/v2_benchmark.py` trên:
- GPU: NVIDIA GeForce GTX 1660 Ti 6 GB, backend CUDA (`ggml-cuda.dll`).
- Model: `Qwen3-4B-math-v3-merged-Q4_K_M.gguf`.
- 10 câu hỏi, `use_cache=False`, không cloud.

| # | Câu hỏi | Tool | Đáp án | Đánh giá | ms |
|---|---|---|---|---|---|
| 1 | Tính đạo hàm y = x^3 + 2x | derivative | 3*x**2 + 2 | PASS | 33074 |
| 2 | Tích phân x^2 từ 0 đến 1 | integral | 1/3 | PASS | 34962 |
| 3 | Giới hạn sin(x)/x khi x→0 | limit | 1 | PASS | 10893 |
| 4 | Chọn 3 từ 10 | combination | 120 | PASS | 2679 |
| 5 | ƯCLN(12, 18) | gcd | 6 | PASS | 2629 |
| 6 | Phân tích 360 ra thừa số | prime_factorization | 2^3 × 3^2 × 5 | PASS | 22814 |
| 7 | Giải x^2 - 5x + 6 = 0 | equation | 2, 3 | PASS | 10541 |
| 8 | Diện tích hình chữ nhật 8×5 | - | 40 | PASS | 10116 |
| 9 | Xác suất chọn nữ (20 nam/15 nữ) | - | 3/7 | PASS | 15326 |
| 10 | Số nguyên tố 2 chữ số lớn nhất | - | 97 | PASS | 20925 |

Tổng hợp:
- **10/10 PASS**, **0 lỗi**, **0 cloud fallback**.
- **7/10** được math tool tất định hỗ trợ.
- Latency: mean **≈ 16,4 s** (16.396 ms); median ≈ 13,1 s; min 2,6 s;
  max 35,0 s. (Số liệu lấy từ `latency_ms` trong JSON.)
- Kết quả thô: `reports/v2_benchmark.json`.

> Đây là benchmark nhỏ (10 câu) trên một máy, **không** phải đánh giá toàn diện
> chất lượng toán. Không có tuyên bố vượt trội so với baseline.

## 7. Hạn chế còn lại (trung thực)

1. **Chất lượng toán chưa được đánh giá quy mô lớn**: chưa có benchmark chuẩn
   (GSM8K/Toán Việt) trong V2; 10 câu chỉ là smoke test.
2. **Fine-tune geometry V2 chưa hoàn tất**; adapter V2 không có file cuối.
   Model vẫn là merged V1 (v3 GGUF).
3. **Reranker tắt mặc định**, chưa benchmark trên dữ liệu toán tiếng Việt.
4. **BM25 là bản thuần Python**, chưa tối ưu cho corpus lớn hơn 7.495 tài liệu.
5. **Streaming không phải token-level** ở đường V2: graph chạy xong rồi phát
   một delta lớn để giữ giao thức SSE của UI cũ.
6. **SQLite + secret/CORS dev** vẫn như cũ; chưa phải cấu hình production.
7. **Docker backend không chạy GGUF/CUDA local**; cần chạy native hoặc mount
   llama-server.
8. **Hardware detection dựa trên `nvidia-smi` + DLL + tiến trình**; không đo
   token/s thực tế. `gpu_partial` có thể xảy ra khi VRAM trống thấp.
9. **Evaluator dùng heuristic**; word problem không kiểm chứng được bằng SymPy
   sẽ ở trạng thái "PASS nhưng unverified" thay vì verified.
10. **`get_settings()` cache**: đổi biến môi trường cần khởi động lại tiến trình.
11. **Cloud fallback chưa được test với provider thật** trong phiên này (không
    có key); logic được unit-test bằng mock. Chưa chứng minh end-to-end cloud.
12. **llama-server khởi động bởi script tạm có thể dừng theo cây tiến trình**
    trong sandbox; backend dài hạn không gặp vấn đề này.

## 8. Dependencies bổ sung

| Package | Phiên bản đã cài | Dùng cho |
|---|---|---|
| `langgraph` | 1.2.24 | orchestration (có fallback tuần tự nếu thiếu) |
| `psutil` | có sẵn, khai báo tường minh | CPU/RAM và dò `-ngl` của llama-server |

Đã thêm vào `pyproject.toml` và `requirements.txt`:
```
langgraph>=1.0,<2.0
psutil>=5.9,<8.0
```

BM25, RRF, reranker, math tools, evaluator **không** thêm thư viện mới (dùng
`re`, `math`, `collections`, `sympy`, `sentence-transformers` sẵn có).

## 9. Việc chưa làm
- Benchmark chất lượng (độ chính xác) trên tập chuẩn.
- Đo token/s và so sánh GPU vs CPU có kiểm soát.
- Bật/đánh giá reranker.
- Huấn luyện hoàn tất V2 geometry adapter.
- CI cho test V2.
- Đóng gói Docker có model local.
