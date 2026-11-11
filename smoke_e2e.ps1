<#
  smoke_e2e.ps1 - Smoke test nhanh cho MathMind AI (backend đang chạy).
  Dùng:  .\smoke_e2e.ps1 [-Base "http://127.0.0.1:8000"]
#>
param(
    [string]$Base = "http://127.0.0.1:8000"
)

$ErrorActionPreference = "Continue"
$script:results = @()

function Step($name, $scriptBlock) {
    try {
        & $scriptBlock
        $script:results += [pscustomobject]@{ Step = $name; Status = "PASS"; Detail = "" }
        Write-Host "[PASS] $name" -ForegroundColor Green
    } catch {
        $script:results += [pscustomobject]@{ Step = $name; Status = "FAIL"; Detail = $_.Exception.Message }
        Write-Host "[FAIL] $name : $($_.Exception.Message)" -ForegroundColor Red
    }
}

$stamp = [DateTime]::Now.ToString("yyyyMMddHHmmss")
$username = "smoke$stamp"
$password = "Smoke@123456"
$email = "smoke$stamp@example.com"

Step "GET /health" {
    $r = Invoke-RestMethod -Uri "$Base/health" -Method Get -TimeoutSec 15
    if ($r.status -ne "ok") { throw "status != ok" }
}

$token = $null
Step "POST /api/auth/register" {
    $body = @{ username = $username; password = $password; email = $email; full_name = "Smoke Test" } | ConvertTo-Json
    $r = Invoke-RestMethod -Uri "$Base/api/auth/register" -Method Post -Body $body -ContentType "application/json" -TimeoutSec 30
    if (-not $r.id) { throw "không có user id" }
}

Step "POST /api/auth/login" {
    $body = @{ username = $username; password = $password } | ConvertTo-Json
    $r = Invoke-RestMethod -Uri "$Base/api/auth/login" -Method Post -Body $body -ContentType "application/json" -TimeoutSec 30
    $script:token = $r.access_token
    if (-not $script:token) { throw "không có access_token" }
}

Step "POST /api/math/solve (2+2)" {
    $body = @{ question = "2 + 2 = ?"; mode = "solve"; use_rag = $false; use_cache = $false } | ConvertTo-Json
    $r = Invoke-RestMethod -Uri "$Base/api/math/solve" -Method Post -Body $body -ContentType "application/json" -TimeoutSec 120
    if (-not $r.answer) { throw "không có answer" }
}

Step "GET /api/gamification/me" {
    $h = @{ Authorization = "Bearer $script:token" }
    $r = Invoke-RestMethod -Uri "$Base/api/gamification/me" -Method Get -Headers $h -TimeoutSec 15
    if ($null -eq $r.xp) { throw "không có xp" }
}

# --- Luyện tập: ngân hàng câu hỏi + chấm điểm server-side ---
$script:practiceQuestionId = $null

Step "GET /api/practice/topics" {
    $r = Invoke-RestMethod -Uri "$Base/api/practice/topics" -Method Get -TimeoutSec 20
    if ($r.topics.Count -eq 0) { throw "không có chủ đề" }
}

Step "POST /api/practice/generate (trắc nghiệm)" {
    $h = @{ Authorization = "Bearer $script:token" }
    $topic = [uri]::EscapeDataString("Đại số")
    $difficulty = [uri]::EscapeDataString("Trung bình")
    $r = Invoke-RestMethod -Uri "$Base/api/practice/generate?topic=$topic&difficulty=$difficulty&question_type=trac_nghiem" -Method Post -Headers $h -TimeoutSec 30
    if (-not $r.question_id) { throw "không có question_id" }
    if ($r.options.Count -ne 4) { throw "không đủ 4 phương án" }
    $script:practiceQuestionId = $r.question_id
}

Step "POST /api/practice/grade (chấm tất định)" {
    $h = @{ Authorization = "Bearer $script:token" }
    $body = @{ question_id = $script:practiceQuestionId; answer = "A" } | ConvertTo-Json
    $r = Invoke-RestMethod -Uri "$Base/api/practice/grade" -Method Post -Body $body -ContentType "application/json" -Headers $h -TimeoutSec 30
    if ($null -eq $r.is_correct) { throw "không có is_correct" }
    if ($r.source -ne "deterministic") { throw "phải chấm tất định, nhận: $($r.source)" }
}

Step "GET /api/practice/stats" {
    $h = @{ Authorization = "Bearer $script:token" }
    $r = Invoke-RestMethod -Uri "$Base/api/practice/stats" -Method Get -Headers $h -TimeoutSec 15
    if ($r.total_attempts -lt 1) { throw "chưa ghi nhận lượt làm bài" }
}

Step "GET /api/courses" {
    $r = Invoke-RestMethod -Uri "$Base/api/courses" -Method Get -TimeoutSec 15
    if ($r.Count -eq 0) { throw "chưa có khóa học (seed không chạy?)" }
}

Step "GET /api/admin/stats (admin)" {
    # Tài khoản smoke vừa tạo không phải user ĐẦU TIÊN nên không phải admin -> 403 là ĐÚNG.
    # Chỉ chấp nhận: 403 (đúng logic) hoặc 200 (nếu đây là admin).
    $h = @{ Authorization = "Bearer $script:token" }
    try {
        $r = Invoke-RestMethod -Uri "$Base/api/admin/stats" -Method Get -Headers $h -TimeoutSec 15
        if ($null -eq $r.total_users) { throw "không có total_users" }
        Write-Host "      (user hiện tại là admin - OK)" -ForegroundColor DarkGray
    } catch {
        if ($_.Exception.Response.StatusCode.value__ -eq 403) {
            Write-Host "      (403 Forbidden - đúng logic cho user không phải admin đầu tiên)" -ForegroundColor DarkGray
        } else {
            throw
        }
    }
}

$failed = ($script:results | Where-Object Status -eq "FAIL").Count
Write-Host ""
$script:results | Format-Table -AutoSize
Write-Host ("Tong: {0} | PASS: {1} | FAIL: {2}" -f $script:results.Count, ($script:results.Count - $failed), $failed)

if ($failed -gt 0) { exit 1 } else { exit 0 }
