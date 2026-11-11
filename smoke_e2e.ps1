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

# --- Khóa học: 13 khóa, bài học, luyện tập gắn bài, XP idempotent ---
$script:lessonId = $null

Step "GET /api/courses (13 khóa)" {
    $r = Invoke-RestMethod -Uri "$Base/api/courses" -Method Get -TimeoutSec 20
    if ($r.Count -ne 13) { throw "phải có 13 khóa học, nhận: $($r.Count)" }
    $bad = @($r | Where-Object { $_.lessons_count -ne 4 })
    if ($bad.Count -gt 0) { throw "mỗi khóa phải có 4 bài" }
}

Step "GET /api/courses/toan-1" {
    $r = Invoke-RestMethod -Uri "$Base/api/courses/toan-1" -Method Get -TimeoutSec 15
    if ($r.chapters.Count -ne 2) { throw "phải có 2 chương, nhận: $($r.chapters.Count)" }
    if ($r.lessons_count -ne 4) { throw "phải có 4 bài, nhận: $($r.lessons_count)" }
    if (-not $r.next_lesson_slug) { throw "không có next_lesson_slug" }
    $script:lessonId = $r.chapters[0].lessons[0].id
}

Step "GET /api/courses/lessons/{slug}" {
    $r = Invoke-RestMethod -Uri "$Base/api/courses/lessons/toan-1-doc-viet-so" -Method Get -TimeoutSec 15
    if (-not $r.content) { throw "bài học không có nội dung" }
    if ($r.formulas.Count -lt 2) { throw "phải có ít nhất 2 công thức" }
    if ($r.examples.Count -lt 2) { throw "phải có ít nhất 2 ví dụ" }
    if ($r.practice.mode -ne "generator") { throw "Toán 1 phải dùng generator" }
}

Step "POST /api/courses/lessons/{id}/complete (+10, idempotent)" {
    $h = @{ Authorization = "Bearer $script:token" }
    $first = Invoke-RestMethod -Uri "$Base/api/courses/lessons/$($script:lessonId)/complete" -Method Post -Headers $h -TimeoutSec 20
    if ($first.xp_awarded -ne 10) { throw "lần đầu phải +10 XP, nhận: $($first.xp_awarded)" }
    $second = Invoke-RestMethod -Uri "$Base/api/courses/lessons/$($script:lessonId)/complete" -Method Post -Headers $h -TimeoutSec 20
    if ($second.xp_awarded -ne 0) { throw "lần hai không được cộng XP, nhận: $($second.xp_awarded)" }
    if ($second.total_xp -ne $first.total_xp) { throw "tổng XP bị thay đổi khi hoàn thành lại" }
}

Step "GET /api/courses/toan-1 (tiến độ 25%)" {
    $h = @{ Authorization = "Bearer $script:token" }
    $r = Invoke-RestMethod -Uri "$Base/api/courses/toan-1" -Method Get -Headers $h -TimeoutSec 15
    if ($r.completed_lessons -ne 1) { throw "phải có 1 bài hoàn thành, nhận: $($r.completed_lessons)" }
    if ([math]::Round($r.progress_percent) -ne 25) { throw "tiến độ phải là 25%, nhận: $($r.progress_percent)" }
}

Step "POST /api/courses/lessons/{id}/complete (lớp 6: +15)" {
    $h = @{ Authorization = "Bearer $script:token" }
    $upper = Invoke-RestMethod -Uri "$Base/api/courses/lessons/toan-6-so-nguyen" -Method Get -TimeoutSec 15
    $r = Invoke-RestMethod -Uri "$Base/api/courses/lessons/$($upper.id)/complete" -Method Post -Headers $h -TimeoutSec 20
    if ($r.xp_awarded -ne 15) { throw "lớp 6 phải +15 XP, nhận: $($r.xp_awarded)" }
}

Step "POST /api/practice/generate?lesson_id (generator)" {
    $h = @{ Authorization = "Bearer $script:token" }
    $r = Invoke-RestMethod -Uri "$Base/api/practice/generate?lesson_id=$($script:lessonId)&question_type=trac_nghiem" -Method Post -Headers $h -TimeoutSec 30
    if ($r.source -ne "generator") { throw "bài lớp 1 phải sinh câu hỏi, nhận: $($r.source)" }
    if ($r.options.Count -ne 4) { throw "trắc nghiệm phải có 4 phương án" }
    if (-not $r.question_id) { throw "không có question_id" }
}

Step "GET /api/courses/formulas/list (>=120)" {
    $r = Invoke-RestMethod -Uri "$Base/api/courses/formulas/list" -Method Get -TimeoutSec 30
    if ($r.Count -lt 120) { throw "phải có ít nhất 120 công thức, nhận: $($r.Count)" }
    $sample = $r | Where-Object { $_.slug -eq "dinh-ly-pythagoras" } | Select-Object -First 1
    if (-not $sample) { throw "thiếu công thức Pythagoras" }
    if (-not $sample.variables -or -not $sample.tags) { throw "thiếu ký hiệu hoặc tag" }
    if ($sample.grade -ne 8 -or $sample.stage -ne "thcs") { throw "phân loại Pythagoras sai" }
}

Step "GET /api/courses/formulas/list?stage + category" {
    $thcs = Invoke-RestMethod -Uri "$Base/api/courses/formulas/list?stage=thcs" -Method Get -TimeoutSec 20
    if ($thcs.Count -lt 20) { throw "THCS phải có nhiều công thức, nhận: $($thcs.Count)" }
    $bad = @($thcs | Where-Object { $_.stage -ne "thcs" })
    if ($bad.Count -gt 0) { throw "lọc stage trả về sai cấp học" }

    $cat = [uri]::EscapeDataString("Hình học")
    $hinh = Invoke-RestMethod -Uri "$Base/api/courses/formulas/list?category=$cat" -Method Get -TimeoutSec 20
    if ($hinh.Count -lt 20) { throw "Hình học phải có nhiều công thức, nhận: $($hinh.Count)" }
    $expectedCat = $hinh[0].category
    if (-not $expectedCat) { throw "kết quả thiếu category" }
    $badCat = @($hinh | Where-Object { $_.category -ne $expectedCat })
    if ($badCat.Count -gt 0) { throw "lọc category trả về sai chủ đề" }
}

Step "GET /api/courses/formulas/list?q (không dấu)" {
    $q = [uri]::EscapeDataString("phuong trinh bac hai")
    $r = Invoke-RestMethod -Uri "$Base/api/courses/formulas/list?q=$q" -Method Get -TimeoutSec 20
    if ($r.Count -lt 1) { throw "tìm kiếm không dấu không trả về kết quả" }
    $slugs = @($r | ForEach-Object { $_.slug })
    if ($slugs -notcontains "cong-thuc-nghiem-bac-hai") { throw "thiếu công thức nghiệm bậc hai" }
}

Step "GET /api/courses/formulas/{slug} (bài liên quan)" {
    $r = Invoke-RestMethod -Uri "$Base/api/courses/formulas/to-hop" -Method Get -TimeoutSec 15
    if ($r.slug -ne "to-hop") { throw "sai công thức" }
    if ($r.lesson.slug -ne "toan-11-hoan-vi-chinh-hop") { throw "sai bài học liên quan" }
    if ($r.lesson.course_slug -ne "toan-11") { throw "sai khóa học liên quan" }
}

Step "GET /api/courses/formulas/{slug} (404)" {
    try {
        Invoke-RestMethod -Uri "$Base/api/courses/formulas/khong-ton-tai" -Method Get -TimeoutSec 15 | Out-Null
        throw "phải trả về 404"
    } catch {
        if ($_.Exception.Response.StatusCode.value__ -ne 404) { throw }
    }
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
