# start_all.ps1 - Khởi động cùng lúc Backend + Frontend MathMind AI
$ErrorActionPreference = "Stop"
chcp 65001 > $null

$PROJECT_ROOT = "D:\MathMind-AI"
$BACKEND_DIR = "$PROJECT_ROOT\backend"
$FRONTEND_DIR = "$PROJECT_ROOT\frontend"
$VENV_PYTHON = "$PROJECT_ROOT\.venv\Scripts\python.exe"

Write-Host "=== MathMind AI - Khởi động Backend + Frontend ===" -ForegroundColor Cyan

if (-not (Test-Path $VENV_PYTHON)) {
    Write-Error "Không tìm thấy venv Python: $VENV_PYTHON"
    exit 1
}
if (-not (Test-Path "$BACKEND_DIR\app\main.py")) {
    Write-Error "Không tìm thấy backend: $BACKEND_DIR\app\main.py"
    exit 1
}
if (-not (Test-Path "$FRONTEND_DIR\package.json")) {
    Write-Error "Không tìm thấy frontend: $FRONTEND_DIR\package.json"
    exit 1
}

# --- Khởi động Backend ---
Write-Host "[1/2] Khởi động Backend (FastAPI, cổng 8000)..." -ForegroundColor Yellow
$backendProcess = Start-Process -FilePath $VENV_PYTHON -ArgumentList "-m", "uvicorn", "app.main:app", "--host", "127.0.0.1", "--port", "8000" -WorkingDirectory $BACKEND_DIR -PassThru -WindowStyle Hidden

Write-Host "   Đợi backend khởi động..." -ForegroundColor Gray
$backendReady = $false
for ($i = 0; $i -lt 30; $i++) {
    Start-Sleep -Seconds 1
    try {
        $response = Invoke-RestMethod -Uri "http://127.0.0.1:8000/health" -TimeoutSec 2 -ErrorAction Stop
        if ($response.status -eq "ok") {
            $backendReady = $true
            break
        }
    } catch {}
}
if (-not $backendReady) {
    Write-Error "Backend không khởi động được sau 30 giây"
    $backendProcess.Kill()
    exit 1
}
Write-Host "   Backend sẵn sàng (http://127.0.0.1:8000)" -ForegroundColor Green

# --- Khởi động Frontend ---
Write-Host "[2/2] Khởi động Frontend (React, cổng 5173)..." -ForegroundColor Yellow
$frontendProcess = Start-Process -FilePath "cmd.exe" -ArgumentList "/c", "npm", "run", "dev", "--", "--host", "127.0.0.1", "--port", "5173" -WorkingDirectory $FRONTEND_DIR -PassThru -WindowStyle Hidden

Write-Host "" -ForegroundColor Cyan
Write-Host "=== Đã khởi động thành công! ===" -ForegroundColor Green
Write-Host "Backend : http://127.0.0.1:8000" -ForegroundColor White
Write-Host "Frontend: http://localhost:5173" -ForegroundColor White
Write-Host "API docs: http://127.0.0.1:8000/docs" -ForegroundColor White
Write-Host "" -ForegroundColor Cyan
Write-Host "Nhấn Ctrl+C để dừng cả hai." -ForegroundColor Gray

try {
    while ($true) {
        Start-Sleep -Seconds 5
        if (-not $backendProcess.HasExited -and -not $frontendProcess.HasExited) { continue }
        if ($backendProcess.HasExited) { Write-Error "Backend đã dừng bất ngờ"; break }
        if ($frontendProcess.HasExited) { Write-Error "Frontend đã dừng bất ngờ"; break }
    }
} finally {
    Write-Host "Đang dừng các tiến trình..." -ForegroundColor Yellow
    if (-not $backendProcess.HasExited) { $backendProcess.Kill() }
    if (-not $frontendProcess.HasExited) { $frontendProcess.Kill() }
    Write-Host "Đã dừng." -ForegroundColor Gray
}
