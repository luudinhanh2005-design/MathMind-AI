# Benchmark Comparison (TASK 03)

## Trạng thái chạy benchmark
- **Chưa hoàn tất** benchmark end-to-end No-RAG mới cho geometry trong phiên này do local model server (`127.0.0.1:8080`) không chạy / tiến trình bị gián đoạn khi resume.
- Run sai dataset (cần bỏ qua): `data/evaluation/runs/v5_geometry_precision_norag/` (đã chạy nhầm `rag_eval_100.csv`, accuracy 52% nhưng **không phải geometry benchmark**).
- Run đúng dataset nhưng dang dở: `data/evaluation/runs/v5_geometry_precision_norag_v2/` (`eval_csv=data/evaluation/rag_eval_geometry.csv`, `--no-rag --no-cache --provider local`, resume được; hiện mới có 28/100 dòng predictions, chưa có `report.json`).

## Baseline chính thức (No-RAG)
- Run: `data/evaluation/runs/v5_clean_norag_20261207/report.json`
- Accuracy: **34.00%** (34/100)
- PASS/FAIL/UNPARSEABLE: **34 / 56 / 10**
- Latency trung bình: **19.5s**
- Truncated: **0**

## Kết quả deterministic (không LLM, cùng 100 câu geometry)
- TASK 02 (audit cũ): 11 solver-solved, 8 false positive.
- TASK 03 sau fix: **3 solver-solved / 3 solver-verified / 0 false positive** (`reports/geometry_precision/solver_deterministic_audit.csv`).
- 11 case mục tiêu: **3 giữ đúng, 8 false positive bị chặn**.

## Tác động kỳ vọng lên end-to-end
- Kỳ vọng giảm/loại bỏ false-positive activation từ geometry solver (đặc biệt 8 case đã audit).
- Có thể làm một số câu trước đây bị solver ép sai quay về đường LLM (kết quả có thể đúng hoặc sai tùy sampling) — cần benchmark thực tế để xác nhận.
- Vì solver deterministic recall giảm (11 -> 3), cải thiện end-to-end nếu có sẽ chủ yếu đến từ việc **không làm hỏng** các câu LLM có thể tự làm đúng.

## Lệnh cần chạy để hoàn tất (khi llama-server sẵn sàng)
```powershell
cd D:\MathMind-AI
$env:PYTHONIOENCODING='utf-8'
.\.venv\Scripts\python.exe evaluate_rag.py --run-id v5_geometry_precision_norag_v2 --eval-csv data/evaluation/rag_eval_geometry.csv --no-rag --no-cache --limit 0 --provider local --resume
```

## Cần báo cáo sau khi run xong
- So sánh accuracy/PASS/FAIL/UNPARSEABLE vs `v5_clean_norag_20261207`.
- Solver solved/verified/false-positive activation trên run mới.
- 11 case: giữ đúng / hết kích hoạt sai / còn sai.
- Regression mới (nếu có) và nguyên nhân (code vs sampling).
- Latency, theo level/diagram.
