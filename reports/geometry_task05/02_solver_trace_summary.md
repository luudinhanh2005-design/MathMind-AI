# 02 — Solver Trace Summary

## Truy hồi lịch sử (bắt buộc ghi rõ)
**Không thể truy hồi lịch sử solver activation cho các run cũ** (`v5_clean_norag_20261207`, `task03_v5_norag_nocache_20261208`) vì các run này không có trường geometry trace per-question. 

Quan sát gián tiếp (không phải bằng chứng activation): trong cả 2 run, `verification.status` phần lớn `unverified` (baseline 95, task03 95), `verified=5/3` (theo report verifier counts) — nhưng đây là verification của pipeline nói chung, không phải geometry solver trace.

## Observability mới
- Từ TASK 05, `evaluate_rag.py` ghi `geometry_trace` JSON cho mỗi câu.
- `scripts/geometry_trace_summary.py` có thể tổng hợp run mới.

## Cách dùng cho run sau
```powershell
$env:PYTHONPATH='E:\MathMind-AI'; .\.venv\Scripts\python.exe scripts/geometry_trace_summary.py --csv data/evaluation/runs/<run_id>/predictions.csv
```

## Kết luận hiện tại
- Geometry solver thực sự được kích hoạt trên bao nhiêu câu (lịch sử): **UNKNOWN / không truy hồi được**.
- Số SOLVED/VERIFIED/promoted lịch sử: **UNKNOWN**.
- Chỉ các run sau TASK 05 mới trả lời được chính xác.
