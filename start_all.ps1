param(
    [switch]$SkipFrontend,
    [switch]$SkipLlama,
    [switch]$BackendOnly,
    [string]$BackendHost = "127.0.0.1",
    [int]$BackendPort = 8000,
    [string]$FrontendHost = "127.0.0.1",
    [int]$FrontendPort = 5173
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ProjectRoot

$Host.UI.RawUI.WindowTitle = "MathMind AI"
try { chcp 65001 > $null } catch { }

function Get-DotEnvValue([string]$Path, [string]$Key) {
    if (-not (Test-Path $Path)) { return "" }
    $line = Select-String -Path $Path -Pattern ("^" + [regex]::Escape($Key) + "=(.*)$") | Select-Object -First 1
    if (-not $line) { return "" }
    return $line.Matches[0].Groups[1].Value.Trim()
}

function Test-HttpReady([string]$Url) {
    try {
        $r = Invoke-RestMethod -Uri $Url -TimeoutSec 2 -ErrorAction Stop
        return $true
    } catch {
        try {
            $r2 = Invoke-WebRequest -Uri $Url -TimeoutSec 2 -UseBasicParsing -ErrorAction Stop
            return $r2.StatusCode -ge 200 -and $r2.StatusCode -lt 500
        } catch { return $false }
    }
}

$VenvPython = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
$BackendDir = Join-Path $ProjectRoot "backend"
$FrontendDir = Join-Path $ProjectRoot "frontend"
$EnvPath = Join-Path $ProjectRoot ".env"

if (-not (Test-Path $VenvPython)) {
    throw "Không tìm thấy $VenvPython. Hãy chạy .\setup.ps1 trước."
}

if ($BackendOnly) { $SkipFrontend = $true }

$aiMode = Get-DotEnvValue $EnvPath "AI_MODE"
if (-not $aiMode) { $aiMode = "local_first" }
$localBackend = Get-DotEnvValue $EnvPath "LOCAL_BACKEND"
if (-not $localBackend) { $localBackend = "gguf" }

Write-Host "=== MathMind AI ===" -ForegroundColor Cyan
Write-Host "Project: $ProjectRoot" -ForegroundColor DarkGray
Write-Host "AI_MODE: $aiMode | LOCAL_BACKEND: $localBackend" -ForegroundColor DarkGray

# --- Llama server (Profile A local) ---
if (-not $SkipLlama -and $aiMode -ne "cloud") {
    $llamaPort = Get-DotEnvValue $EnvPath "LOCAL_SERVER_PORT"
    if (-not $llamaPort) { $llamaPort = "8381" }
    $llamaUrl = "http://127.0.0.1:$llamaPort"
    $llamaHealth = "$llamaUrl/health"

    $llamaReady = $false
    try { $llamaReady = Test-HttpReady $llamaHealth } catch { $llamaReady = $false }
    if ($llamaReady) {
        Write-Host "[1/3] llama-server đã chạy -> $llamaUrl" -ForegroundColor Green
    } else {
        Write-Host "[1/3] Khởi động llama-server..." -ForegroundColor Yellow
        $llamaScript = Join-Path $ProjectRoot "start_llama.ps1"
        if (-not (Test-Path $llamaScript)) {
            throw "Thiếu start_llama.ps1"
        }
        & powershell -ExecutionPolicy Bypass -File $llamaScript -Port ([int]$llamaPort)
        if ($LASTEXITCODE -ne 0) { throw "Không khởi động được llama-server." }
    }
} else {
    Write-Host "[1/3] Bỏ qua llama-server" -ForegroundColor DarkGray
}

# --- Backend ---
Write-Host "[2/3] Khởi động Backend..." -ForegroundColor Yellow
$backendReady = $false
try {
    $r = Invoke-RestMethod -Uri "http://${BackendHost}:${BackendPort}/health" -TimeoutSec 2 -ErrorAction Stop
    if ($r.status -eq "ok") { $backendReady = $true }
} catch {}
if ($backendReady) {
    Write-Host "   Backend đã chạy -> http://${BackendHost}:${BackendPort}" -ForegroundColor Green
} else {
    $backendArgs = @(
        "-m", "uvicorn", "app.main:app",
        "--host", $BackendHost,
        "--port", "$BackendPort"
    )
    $env:PYTHONUTF8 = '1'
    $env:PYTHONIOENCODING = 'utf-8'
    $env:PYTHONPATH = "$BackendDir;$ProjectRoot"
    $backend = Start-Process -FilePath $VenvPython -ArgumentList $backendArgs -WorkingDirectory $BackendDir -PassThru -WindowStyle Normal

    Write-Host "   Chờ backend sẵn sàng (tối đa 120 giây)..." -ForegroundColor Gray
    $ready = $false
    for ($i = 0; $i -lt 120; $i++) {
        Start-Sleep -Seconds 1
        try {
            $r = Invoke-RestMethod -Uri "http://${BackendHost}:${BackendPort}/health" -TimeoutSec 2 -ErrorAction Stop
            if ($r.status -eq "ok") { $ready = $true; break }
        } catch {}
        if ($backend.HasExited) { break }
    }
    if (-not $ready) {
        if ($backend.HasExited) {
            throw "Backend thoát sớm (exit code $($backend.ExitCode)). Kiểm tra cửa sổ backend/log."
        }
        throw "Backend chưa sẵn sàng sau 120 giây."
    }
    Write-Host "   Backend OK -> http://${BackendHost}:${BackendPort}" -ForegroundColor Green
}

# --- Frontend ---
if (-not $SkipFrontend) {
    Write-Host "[3/3] Khởi động Frontend..." -ForegroundColor Yellow
    if (-not (Test-Path (Join-Path $FrontendDir "package.json"))) {
        throw "Không tìm thấy frontend/package.json"
    }
    $npmCmd = Get-Command npm -ErrorAction SilentlyContinue
    if (-not $npmCmd) {
        throw "Không tìm thấy npm. Cài Node.js >= 18 hoặc chạy với -SkipFrontend."
    }
    if (-not (Test-Path (Join-Path $FrontendDir "node_modules"))) {
        Write-Host "   Thiếu frontend/node_modules, đang chạy npm install..." -ForegroundColor Yellow
        Push-Location $FrontendDir
        try {
            cmd /c "npm install --no-audit --no-fund"
            if ($LASTEXITCODE -ne 0) { throw "npm install thất bại." }
        } finally { Pop-Location }
    }
    $frontend = Start-Process -FilePath "cmd.exe" -ArgumentList "/c", "npm", "run", "dev", "--", "--host", $FrontendHost, "--port", "$FrontendPort" -WorkingDirectory $FrontendDir -PassThru -WindowStyle Normal
    Write-Host "   Frontend đang khởi động -> http://${FrontendHost}:${FrontendPort}" -ForegroundColor Green
} else {
    Write-Host "[3/3] Bỏ qua Frontend" -ForegroundColor DarkGray
}

Write-Host ""
Write-Host "=== Đã khởi động ===" -ForegroundColor Green
Write-Host "Backend : http://${BackendHost}:${BackendPort}" -ForegroundColor White
Write-Host "Docs    : http://${BackendHost}:${BackendPort}/docs" -ForegroundColor White
if (-not $SkipFrontend) {
    Write-Host "Frontend: http://${FrontendHost}:${FrontendPort}" -ForegroundColor White
}
Write-Host "Lưu ý: Backend/Frontend/llama-server chạy ở cửa sổ riêng. Đóng cửa sổ để dừng." -ForegroundColor DarkGray