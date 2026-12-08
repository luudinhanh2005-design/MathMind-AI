# 04 — Benchmark Reliability Policy

## Dữ liệu quan sát
- 3 repeats, 20 câu, cùng config+seed=42, solver OFF: accuracy 55%, 50%, 50% (mean 51.67%, sample std 2.89pp).
- 2/20 câu verdict không ổn định.

## Quy tắc đề xuất (dựa trên dữ liệu hiện có)

### Khi nào chạy 1 lần
- Smoke test sau refactor nhỏ (không đổi logic).
- Debug pipeline/trace/manifest.

### Khi nào chạy 2-3 lần
- So sánh A/B (prompt/solver/config) trên subset 20 câu.
- Trước khi kết luận một thay đổi cải thiện/thụt lùi nhỏ (<5pp).

### Khi nào cần repeat + report variance
- Bất kỳ claim cải thiện accuracy <= 5pp trên 20-100 câu.
- Quyết định promote solver/subtype.

### Cách báo cáo
- Luôn ghi run_id + manifest.
- Với benchmark quan trọng: báo `mean ± std` và số câu unstable.
- Không so sánh hai run không tương đương config/model/dataset/evaluator.

### Ngưỡng regression (tạm thời, chưa đủ cơ sở thống kê mạnh)
- Trên subset 20: delta <= 1 câu (5pp) có thể là noise; cần repeat.
- Trên full 100: chưa có dữ liệu repeat; tạm coi <3pp là cần xác minh lại.
- **Chưa đủ dữ liệu** để đặt ngưỡng thống kê chính thức (cần nhiều repeats hơn).

### Quản lý run
- Không ghi đè run cũ.
- Mỗi run có manifest.json + report.json + predictions.csv.
- Ghi rõ solver ON/OFF, seed, temp, config.
