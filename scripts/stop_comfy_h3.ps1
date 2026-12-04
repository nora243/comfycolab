# ComfyUI MiniMax H3 - Stop Colab Session (Multi-Account Support)
param(
    [switch]$NoPause,
    [switch]$SkipDownload,
    [string]$BaseUrl = "",
    [string]$AccountProfile = ""
)

try { [System.Console]::OutputEncoding = [System.Text.Encoding]::UTF8 } catch {}
$OutputEncoding = [System.Text.Encoding]::UTF8

$ProjectRoot = Split-Path -Parent $PSScriptRoot
$Acc2Cred    = Join-Path $ProjectRoot ".cache\acc2\adc_credentials.json"

if ([string]::IsNullOrWhiteSpace($AccountProfile)) {
    if (Test-Path -LiteralPath $Acc2Cred) {
        Write-Host "Chon tai khoan can dong bo & tat GPU Colab:" -ForegroundColor Cyan
        Write-Host "  [1] Tai khoan 1 (Mac dinh - phien 'comfy-h3')"
        Write-Host "  [2] Tai khoan 2 (phien 'comfy-h3-acc2')"
        $pChoice = (Read-Host "Nhap lua chon [1/2, mac dinh 1]").Trim()
        $AccountProfile = if ($pChoice -eq "2") { "acc2" } else { "acc1" }
    }
    else {
        $AccountProfile = "acc1"
    }
}

if ($AccountProfile -eq "acc2") {
    $SessionName     = "comfy-h3-acc2"
    $CacheDir        = Join-Path $ProjectRoot ".cache\acc2"
    $SessionsCfgPath = Join-Path $CacheDir "sessions.json"
    $env:GOOGLE_APPLICATION_CREDENTIALS = $Acc2Cred
    $ColabGlobalArgs = @("--auth=adc", "--config", $SessionsCfgPath)
}
else {
    $SessionName     = "comfy-h3"
    $CacheDir        = Join-Path $ProjectRoot ".cache"
    $env:GOOGLE_APPLICATION_CREDENTIALS = $null
    $ColabGlobalArgs = @()
}

$PidFile     = Join-Path $CacheDir "tunnel.pid"
$LastUrlFile = Join-Path $CacheDir "last_url.txt"

function Resolve-ColabExecutable {
    $cmd = Get-Command "colab" -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }

    $candidates = @(
        (Join-Path $env:USERPROFILE ".local\bin\colab.exe"),
        (Join-Path $env:APPDATA "uv\tools\google-colab-cli\Scripts\colab.exe"),
        (Join-Path $env:LOCALAPPDATA "uv\tools\google-colab-cli\Scripts\colab.exe")
    )

    foreach ($pattern in @(
        (Join-Path $env:APPDATA "Python\Python*\Scripts\colab.exe"),
        (Join-Path $env:LOCALAPPDATA "Programs\Python\Python*\Scripts\colab.exe")
    )) {
        $foundItems = Get-ChildItem -Path $pattern -ErrorAction SilentlyContinue
        foreach ($m in $foundItems) { $candidates += $m.FullName }
    }

    $pyCmd = Get-Command "python" -ErrorAction SilentlyContinue
    if ($pyCmd) {
        $userScripts = & python -c "import sysconfig; print(sysconfig.get_path('scripts', 'nt_user'))" 2>$null
        $sysScripts  = & python -c "import sysconfig; print(sysconfig.get_path('scripts'))" 2>$null
        if ($userScripts) { $candidates += (Join-Path $userScripts.Trim() "colab.exe") }
        if ($sysScripts)  { $candidates += (Join-Path $sysScripts.Trim() "colab.exe") }
    }

    foreach ($path in $candidates) {
        if ($path -and (Test-Path -LiteralPath $path)) {
            return $path
        }
    }
    return $null
}

$colabExe = Resolve-ColabExecutable
if (-not $colabExe) {
    Write-Host "[LOI] Khong tim thay colab.exe." -ForegroundColor Red
    exit 1
}

if (-not $SkipDownload) {
    Write-Host "[1/3] Dong bo video ket qua truoc khi tat GPU..." -ForegroundColor Yellow
    try {
        & (Join-Path $PSScriptRoot "download_outputs.ps1") -NoPause -BaseUrl $BaseUrl -AccountProfile $AccountProfile
    }
    catch {
        Write-Host "  [CANH BAO] Bo qua dong bo ket qua do phien da ngat hoac loi mang." -ForegroundColor DarkYellow
    }
}

Write-Host "[2/3] Dong ket noi SSH Tunnel cuc bo..." -ForegroundColor Yellow
if (Test-Path -LiteralPath $PidFile) {
    $rawPid = (Get-Content -LiteralPath $PidFile -ErrorAction SilentlyContinue | Select-Object -First 1)
    if ($rawPid -match '^\d+$') {
        & taskkill.exe /T /F /PID $rawPid 2>$null | Out-Null
    }
    Remove-Item -LiteralPath $PidFile -Force -ErrorAction SilentlyContinue
}

Write-Host "[3/3] Dang tat phien Colab '$SessionName' de ngung tieu hao Compute Units..." -ForegroundColor Yellow
& $colabExe @ColabGlobalArgs stop -s $SessionName 2>$null
if ($LASTEXITCODE -ne 0) {
    & $colabExe @ColabGlobalArgs stop $SessionName 2>$null
}
Remove-Item -LiteralPath $LastUrlFile -Force -ErrorAction SilentlyContinue

if ($LASTEXITCODE -eq 0) {
    Write-Host "[THANH CONG] Da tat GPU Colab '$SessionName' an toan." -ForegroundColor Green
}
else {
    Write-Host "[THONG BAO] Phien '$SessionName' co the da tu tat truoc do." -ForegroundColor Gray
}
exit 0
