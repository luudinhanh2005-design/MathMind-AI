# MathMind-AI V2 — Audit kiến trúc & phạm vi nâng cấp

> Tài liệu này ghi lại **hiện trạng thực tế đã đọc từ mã nguồn** trước khi nâng
> cấp, và phạm vi V2. Không có tuyên bố nào về tính năng chưa được kiểm chứng.

## 1. Hiện trạng trước V2 (đã xác minh)

### Model & runtime
| Thành phần | Hiện trạng |
|---|---|
| Base model | `models/qwen3-4b/` (Qwen3-4B gốc, không dùng trực tiếp để trả lời) |
| LoRA adapter | `models/qwen3_4b_math_final/` (V1, hoàn tất ~1569 step) và `qwen3_4b_math_final_v2/` (V2 geometry **chưa hoàn tất**, dừng ~1630/4126, không có adapter cuối) |
| Merged model | `models/qwen3-4b-merged/`, `models/qwen3-4b-merged-v3/` |
| GGUF đang phục vụ | `models/qwen3-4b-gguf/Qwen3-4B-math-v3-merged-Q4_K_M.gguf` (~2.33 GB) |
| Runtime | `tools/gguf/bin/llama/llama-server.exe`, OpenAI-compatible tại `http://127.0.0.1:8381` |
| Cấu hình `.env` | `LLM_PROVIDER=local`, `LOCAL_BACKEND=gguf` |

**Kết luận quan trọng:** model đang chạy là **merged GGUF**, không phải base
Qwen3-4B thuần và không nạp LoRA runtime. V2 **không retrain, không thay model,
không xoá checkpoint**.

### Pipeline hiện có
- `rag_pipeline.py`: phân loại độ khó → retrieve FAISS → solver-first → prompt →
  gọi LLM → verifier SymPy → linter → repair.
- `retrieval.py`: FAISS `IndexFlatIP`, embedding `bkai-foundation-models/vietnamese-bi-encoder`
  (768 chiều), 7.495 tài liệu, top-k mặc định 8 (16 cho bài khó), gate cosine 0.55.
- `router.py` / `llm_client.py`: nhiều provider; **khi `providers=None`, router tự
  động fallback sang cloud** — hành vi này **không đáp ứng** yêu cầu "cloud chỉ
  sau khi local thất bại theo chính sách".
- `verifier.py`: trả `verified` / `failed` / `unverified`.
- `solver_first.py`, `math_utils.py`, `answer_linter.py`: tất định, không gọi LLM.
- Backend FastAPI (`backend/app`): `/api/math/solve`, `/api/math/solve/stream`,
  `/api/math/verify`, `/api/math/figure`; JWT; SQLite.
- Frontend React/Vite: `Solver.tsx` gọi `/api/math/solve/stream` (SSE) và
  `/api/math/solve` (fallback).

### Hạn chế đã biết
- Không có BM25 / RRF / cross-encoder reranker.
- Không có bộ đánh giá câu trả lời trước khi retry/fallback.
- Cloud fallback không có điều kiện, không có xác nhận người dùng.
- Chưa có endpoint trạng thái model/hardware.
- Docker backend không chạy được GGUF/CUDA local.
- Difficulty classifier test accuracy 0.6649.
- V2 geometry fine-tune chưa hoàn tất.

## 2. Phạm vi V2

V2 **bọc** các module cũ thay vì viết lại:
1. **Local-first**: Qwen3-4B GGUF luôn được thử trước.
2. **Hardware auto-detect**: kiểm tra NVIDIA driver, VRAM, backend CUDA thật
   (`ggml-cuda*.dll`), chọn `gpu` / `gpu_partial` / `cpu`, có lý do minh bạch.
3. **LangGraph orchestration**: `prepare → rag_retrieval → math_tools →
   local_solve → evaluate_local → (retry) → (cloud) → verify → format`.
4. **Hybrid RAG**: FAISS + BM25 (thuần Python) + RRF; reranker tùy chọn, mặc
   định tắt.
5. **Math tools tất định**: đạo hàm, tích phân, giới hạn, tổ hợp/chỉnh hợp,
   ƯCLN/BCNN, phân tích thừa số, số nguyên tố, đồ thị, đại số.
6. **Answer evaluator**: dựa trên tín hiệu kiểm chứng được (SymPy, linter, độ
   đầy đủ, đối chiếu math tool), **không** dùng "confidence" model tự khai.
7. **Cloud fallback có điều kiện**: chỉ sau khi local thử và evaluator kết luận
   chưa đạt, tuân theo `AI_MODE` và cờ chính sách; `local_only` tuyệt đối.
8. **API V2** tại `/api/ai/*`, giữ nguyên `/api/math/*`.
9. **Frontend**: hiển thị trạng thái model/thiết bị thật thay vì nhãn cứng
   "Online • Groq/Llama".

## 3. Bảo tồn
- Không sửa/xoá bất kỳ checkpoint, adapter, merged model, GGUF, dataset nào.
- Không đổi schema DB, không đổi route cũ, không đổi response cốt lõi của
  `/api/math/solve` (chỉ **thêm** trường metadata V2).
- Frontend stack, SQLite, JWT, các trang hiện có giữ nguyên.
