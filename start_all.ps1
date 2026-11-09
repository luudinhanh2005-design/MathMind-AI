# start_all.ps1 - Khởi động Backend + Frontend MathMind AI
# Thoát ngay sau khi khởi động; processes chạy nền độc lập.
$Host.UI.RawUI.WindowTitle = "MathMind AI"
chcp 65001 > $null

$PROJECT_ROOT = "D:\MathMind-AI"
$BACKEND_DIR = "$PROJECT_ROOT\backend"
$FRONTEND_DIR = "$PROJECT_ROOT\frontend"
$VENV_PYTHON = "$PROJECT_ROOT\.venv\Scripts\python.exe"

Write-Host "=== MathMind AI ===" -ForegroundColor Cyan

if (-not (Test-Path $VENV_PYTHON)) {
    Write-Error "Không tìm thấy: $VENV_PYTHON"
    exit 1
}

# --- Backend ---
Write-Host "[1/2] Khởi động Backend (cửa sổ riêng)..." -ForegroundColor Yellow
$backend = Start-Process -FilePath $VENV_PYTHON -ArgumentList "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000" -WorkingDirectory $BACKEND_DIR -PassThru -WindowStyle Normal

Write-Host "   Chờ backend sẵn sàng (tối đa 90 giây)..." -ForegroundColor Gray
$ready = $false
for ($i = 0; $i -lt 90; $i++) {
    Start-Sleep -Seconds 1
    try {
        $r = Invoke-RestMethod -Uri "http://127.0.0.1:8000/health" -TimeoutSec 2 -ErrorAction Stop
        if ($r.status -eq "ok") { $ready = $true; break }
    } catch {}
}
if (-not $ready) {
    Write-Error "Backend chưa sẵn sàng sau 90 giây"
    exit 1
}
Write-Host "   Backend OK -> http://127.0.0.1:8000" -ForegroundColor Green

# --- Frontend ---
Write-Host "[2/2] Khởi động Frontend..." -ForegroundColor Yellow
$frontend = Start-Process -FilePath "cmd.exe" -ArgumentList "/c", "npm", "run", "dev", "--", "--host", "127.0.0.1", "--port", "5173" -WorkingDirectory $FRONTEND_DIR -PassThru -WindowStyle Normal

Write-Host "" -ForegroundColor Cyan
Write-Host "=== Đã khởi động! ===" -ForegroundColor Green
Write-Host "Backend : http://127.0.0.1:8000" -ForegroundColor White
Write-Host "Frontend: http://localhost:5173" -ForegroundColor White
Write-Host "Docs    : http://127.0.0.1:8000/docs" -ForegroundColor White
Write-Host "" -ForegroundColor Gray
Write-Host "Backend và Frontend chạy trong cửa sổ riêng. Đóng cửa sổ để dừng." -ForegroundColor Gray
