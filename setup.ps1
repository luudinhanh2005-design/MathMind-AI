# Cài đặt MathMind-AI trên Windows (PowerShell)
$ErrorActionPreference = "Stop"

Set-Location $PSScriptRoot

if (-not (Test-Path ".venv")) {
    Write-Host "[1/3] Tạo môi trường ảo..." -ForegroundColor Cyan
    python -m venv .venv
}

Write-Host "[2/3] Cài torch CPU..." -ForegroundColor Cyan
.\.venv\Scripts\python.exe -m pip install --upgrade pip --quiet
.\.venv\Scripts\python.exe -m pip install torch --index-url https://download.pytorch.org/whl/cpu --quiet

Write-Host "[3/3] Cài dependencies..." -ForegroundColor Cyan
.\.venv\Scripts\python.exe -m pip install -r requirements.txt --quiet

if (-not (Test-Path ".env")) {
    Copy-Item ".env.example" ".env"
    Write-Host "Đã tạo .env từ .env.example." -ForegroundColor Yellow
}

Write-Host ""
Write-Host "Xong. Mở .env và điền GROQ_API_KEY, sau đó chạy:" -ForegroundColor Green
Write-Host '  .\.venv\Scripts\python.exe ask.py "Giải phương trình x^2 - 5x + 6 = 0"'
