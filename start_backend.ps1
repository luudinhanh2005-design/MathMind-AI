param(
    [string]$BindHost = "127.0.0.1",
    [int]$Port = 8000
)

$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$VenvPython = Join-Path $ProjectRoot ".venv\Scripts\python.exe"
$BackendDir = Join-Path $ProjectRoot "backend"

if (-not (Test-Path $VenvPython)) {
    throw "Không tìm thấy Python venv: $VenvPython. Hãy chạy .\setup.ps1 trước."
}

$env:PYTHONUTF8 = '1'
$env:PYTHONIOENCODING = 'utf-8'
$env:PYTHONPATH = "$BackendDir;$ProjectRoot"

Set-Location $ProjectRoot
& $VenvPython -c "import uvicorn; uvicorn.run('app.main:app', host='$BindHost', port=$Port)"