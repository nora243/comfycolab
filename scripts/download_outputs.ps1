# ComfyUI MiniMax H3 - Download Outputs (Multi-Account Support)
param(
    [switch]$NoPause,
    [string]$BaseUrl = "",
    [string]$AccountProfile = ""
)

try { [System.Console]::OutputEncoding = [System.Text.Encoding]::UTF8 } catch {}
$OutputEncoding = [System.Text.Encoding]::UTF8

$ProjectRoot = Split-Path -Parent $PSScriptRoot
$Acc2Cred    = Join-Path $ProjectRoot ".cache\acc2\adc_credentials.json"

if ([string]::IsNullOrWhiteSpace($AccountProfile)) {
    if (Test-Path -LiteralPath $Acc2Cred) {
        Write-Host "Chon tai khoan can tai video/anh:" -ForegroundColor Cyan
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
    $SshHost         = "colab-h3-acc2"
    $OutputsDir      = Join-Path $ProjectRoot "outputs\acc2"
    $CacheDir        = Join-Path $ProjectRoot ".cache\acc2"
    $SessionsCfgPath = Join-Path $CacheDir "sessions.json"
    $env:GOOGLE_APPLICATION_CREDENTIALS = $Acc2Cred
    $ColabGlobalArgs = @("--auth=adc", "--config", $SessionsCfgPath)
}
else {
    $SessionName     = "comfy-h3"
    $SshHost         = "colab-h3"
    $OutputsDir      = Join-Path $ProjectRoot "outputs"
    $CacheDir        = Join-Path $ProjectRoot ".cache"
    $env:GOOGLE_APPLICATION_CREDENTIALS = $null
    $ColabGlobalArgs = @()
}

$SshCfgPath  = Join-Path $CacheDir "ssh_config"
$LastUrlFile = Join-Path $CacheDir "last_url.txt"

New-Item -ItemType Directory -Path $OutputsDir -Force | Out-Null
New-Item -ItemType Directory -Path $CacheDir -Force | Out-Null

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

if ([string]::IsNullOrWhiteSpace($BaseUrl) -and (Test-Path -LiteralPath $LastUrlFile)) {
    $BaseUrl = (Get-Content -LiteralPath $LastUrlFile -Raw -ErrorAction SilentlyContinue).Trim()
}

$archiveLocal = Join-Path $CacheDir "comfy_outputs_sync.tar.gz"
Remove-Item -LiteralPath $archiveLocal -Force -ErrorAction SilentlyContinue

if (-not [string]::IsNullOrWhiteSpace($BaseUrl)) {
    Write-Host "Dang kiem tra va tai video/anh truc tiep qua ComfyUI Tunnel..." -ForegroundColor Yellow
    try {
        $resp = Invoke-WebRequest -Uri ($BaseUrl.TrimEnd('/') + "/h3_autoload/outputs_archive") -OutFile $archiveLocal -UseBasicParsing -TimeoutSec 120 -PassThru
        if ($resp.StatusCode -eq 204) {
            Remove-Item -LiteralPath $archiveLocal -Force -ErrorAction SilentlyContinue
            Write-Host "[THONG BAO] Chua co file video/anh nao trong thu muc output tren Colab." -ForegroundColor Gray
            exit 0
        }
        if ($resp.StatusCode -eq 200 -and (Test-Path -LiteralPath $archiveLocal) -and ((Get-Item -LiteralPath $archiveLocal).Length -gt 0)) {
            $countHeader = $resp.Headers["X-Packed-Count"]
            $countLabel = if ($countHeader) { "$countHeader file" } else { "cac file" }
            Write-Host "Dang giai nen $countLabel vao: $OutputsDir" -ForegroundColor Yellow
            & tar -xzf $archiveLocal -C $OutputsDir
            if ($LASTEXITCODE -eq 0) {
                Remove-Item -LiteralPath $archiveLocal -Force -ErrorAction SilentlyContinue
                Write-Host "[THANH CONG] Da luu $countLabel vao: $OutputsDir" -ForegroundColor Green
                exit 0
            }
        }
        Remove-Item -LiteralPath $archiveLocal -Force -ErrorAction SilentlyContinue
    }
    catch {
        Remove-Item -LiteralPath $archiveLocal -Force -ErrorAction SilentlyContinue
        Write-Host "  -> Chuyen sang kenh du phong Google Colab CLI..." -ForegroundColor DarkYellow
    }
}

$colabExe = Resolve-ColabExecutable
if (-not $colabExe) {
    Write-Host "[LOI] Khong tim thay colab.exe." -ForegroundColor Red
    exit 1
}

Write-Host "Dang dong goi video/anh tu /content/ComfyUI/output tren Colab..." -ForegroundColor Yellow
$packScript = Join-Path $ProjectRoot "colab\pack_outputs.py"
$packOut = (& $colabExe @ColabGlobalArgs exec -s $SessionName --timeout 0 -f $packScript 2>&1 | Out-String)
if ($LASTEXITCODE -ne 0) {
    Write-Host "  -> Kernel Colab mat ket noi, dang thu khoi dong lai kernel..." -ForegroundColor DarkYellow
    & $colabExe @ColabGlobalArgs restart-kernel -s $SessionName 2>$null | Out-Null
    $packOut = (& $colabExe @ColabGlobalArgs exec -s $SessionName --timeout 0 -f $packScript 2>&1 | Out-String)
}
Write-Host $packOut

$packedCount = 0
if ($packOut -match 'PACKED_COUNT=(\d+)') {
    $packedCount = [int]$Matches[1]
}

if ($packedCount -eq 0) {
    Write-Host "[THONG BAO] Chua co file video/anh nao trong thu muc output tren Colab." -ForegroundColor Gray
    exit 0
}

Write-Host "Dang tai $packedCount file ket qua ve may..." -ForegroundColor Yellow
& $colabExe @ColabGlobalArgs download -s $SessionName /content/comfy_outputs_sync.tar.gz $archiveLocal

if (-not (Test-Path -LiteralPath $archiveLocal)) {
    $scpCmd = Get-Command "scp" -ErrorAction SilentlyContinue
    if ($scpCmd -and (Test-Path -LiteralPath $SshCfgPath)) {
        Write-Host "  -> Thu tai qua scp du phong..." -ForegroundColor DarkYellow
        & $scpCmd.Source -F $SshCfgPath "${SshHost}:/content/comfy_outputs_sync.tar.gz" $archiveLocal
    }
}

if (-not (Test-Path -LiteralPath $archiveLocal)) {
    Write-Host "[LOI] Khong tai duoc file nen ket qua tu Colab." -ForegroundColor Red
    exit 1
}

Write-Host "Dang giai nen vao: $OutputsDir" -ForegroundColor Yellow
& tar -xzf $archiveLocal -C $OutputsDir
if ($LASTEXITCODE -ne 0) {
    Write-Host "[LOI] Giai nen that bai." -ForegroundColor Red
    exit 1
}

Remove-Item -LiteralPath $archiveLocal -Force -ErrorAction SilentlyContinue
Write-Host "[THANH CONG] Da luu $packedCount file vao: $OutputsDir" -ForegroundColor Green
exit 0
