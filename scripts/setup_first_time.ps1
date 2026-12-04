# ComfyUI MiniMax H3 - First-Time Setup
try { [System.Console]::OutputEncoding = [System.Text.Encoding]::UTF8 } catch {}
$OutputEncoding = [System.Text.Encoding]::UTF8

Write-Host "============================================================" -ForegroundColor Cyan
Write-Host "   CAI DAT LAN DAU - COMFYUI MINIMAX H3 (GOOGLE COLAB)" -ForegroundColor Cyan
Write-Host "============================================================" -ForegroundColor Cyan
Write-Host ""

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

function Ensure-ColabSshKey {
    $sshDir = Join-Path $env:USERPROFILE ".ssh"
    $edPub  = Join-Path $sshDir "id_ed25519.pub"
    $edPriv = Join-Path $sshDir "id_ed25519"
    $ecPub  = Join-Path $sshDir "id_ecdsa.pub"
    $ecPriv = Join-Path $sshDir "id_ecdsa"

    if (Test-Path -LiteralPath $edPub) { return $edPriv }
    if (Test-Path -LiteralPath $ecPub) { return $ecPriv }

    $keygenCmd = Get-Command "ssh-keygen" -ErrorAction SilentlyContinue
    if (-not $keygenCmd) { return $null }

    New-Item -ItemType Directory -Path $sshDir -Force | Out-Null

    if (Test-Path -LiteralPath $edPriv) {
        Write-Host "  -> Tim thay khoa rieng ed25519. Dang trich xuat $edPub ..." -ForegroundColor Gray
        $pubLine = (& $keygenCmd.Source -y -f $edPriv 2>$null | Select-Object -First 1)
        if ($pubLine) {
            [System.IO.File]::WriteAllText($edPub, ($pubLine.Trim() + "`n"), [System.Text.UTF8Encoding]::new($false))
            if (Test-Path -LiteralPath $edPub) { return $edPriv }
        }
        return $null
    }

    Write-Host "  -> Chua co SSH key ed25519. Dang tao tu dong tai $edPriv ..." -ForegroundColor Gray
    Start-Process -FilePath $keygenCmd.Source -ArgumentList "-t ed25519 -N `"`" -f `"$edPriv`" -q" -Wait -NoNewWindow
    if (Test-Path -LiteralPath $edPub) { return $edPriv }
    return $null
}

Write-Host "[1/4] Kiem tra cong cu cai dat (uv / python)..." -ForegroundColor Yellow
$uvCmd = Get-Command "uv" -ErrorAction SilentlyContinue
$pyCmd = Get-Command "python" -ErrorAction SilentlyContinue

if ($uvCmd) {
    Write-Host "  -> Tim thay 'uv'. Dang cai dat/cap nhat google-colab-cli..." -ForegroundColor Gray
    & $uvCmd.Source tool install --upgrade google-colab-cli
    if ($LASTEXITCODE -ne 0) {
        Write-Host "[LOI] Khong the cai dat google-colab-cli qua uv." -ForegroundColor Red
        exit 1
    }
    & $uvCmd.Source tool update-shell 2>$null | Out-Null
}
elseif ($pyCmd) {
    Write-Host "  -> Tim thay 'python'. Dang cai dat/cap nhat google-colab-cli qua pip..." -ForegroundColor Gray
    & $pyCmd.Source -m pip install --user --upgrade google-colab-cli
    if ($LASTEXITCODE -ne 0) {
        Write-Host "[LOI] Khong the cai dat google-colab-cli qua pip." -ForegroundColor Red
        exit 1
    }
}
else {
    Write-Host "[LOI] May tinh chua co 'uv' hoac 'python'." -ForegroundColor Red
    Write-Host "Vui long cai Python 3.10+ (https://www.python.org/downloads/) roi chay lai file nay." -ForegroundColor Yellow
    exit 1
}

Write-Host ""
Write-Host "[2/4] Tim duong dan colab.exe..." -ForegroundColor Yellow
$colabExe = Resolve-ColabExecutable
if (-not $colabExe) {
    Write-Host "[LOI] Da cai google-colab-cli nhung khong tim thay colab.exe." -ForegroundColor Red
    Write-Host "Thu mo cua so PowerShell moi hoac them thu muc Scripts cua Python vao PATH." -ForegroundColor Yellow
    exit 1
}
Write-Host "  -> Da tim thay: $colabExe" -ForegroundColor Green

Write-Host ""
Write-Host "[3/4] Kiem tra OpenSSH Client & SSH key tren Windows..." -ForegroundColor Yellow
$sshCmd = Get-Command "ssh" -ErrorAction SilentlyContinue
if ($sshCmd) {
    Write-Host "  -> OpenSSH Client da san sang: $($sshCmd.Source)" -ForegroundColor Green
    $sshKeyPath = Ensure-ColabSshKey
    if ($sshKeyPath) {
        Write-Host "  -> SSH key ed25519/ecdsa san sang: $sshKeyPath" -ForegroundColor Green
    }
    else {
        Write-Host "  [CANH BAO] Khong tao duoc SSH key ed25519 (se tu dung Cloudflare Tunnel khi can)." -ForegroundColor DarkYellow
    }
}
else {
    Write-Host "  [CANH BAO] Chua thay OpenSSH Client (ssh.exe) tren Windows." -ForegroundColor DarkYellow
    Write-Host "  Ban co the bat trong: Settings -> System -> Optional features -> OpenSSH Client." -ForegroundColor DarkYellow
    Write-Host "  (Khong bat buoc: neu thieu ssh.exe, Start-ComfyH3.bat se tu chuyen sang Cloudflare Tunnel)." -ForegroundColor Gray
}

Write-Host ""
Write-Host "[4/4] Dang nhap tai khoan Google Colab (chi can lam 1 lan)..." -ForegroundColor Yellow
Write-Host "Trinh duyet se mo trang xac thuc Google (OAuth2). Hay dang nhap tai khoan Colab Pro cua ban." -ForegroundColor Cyan
& $colabExe --auth=oauth2 sessions
if ($LASTEXITCODE -ne 0) {
    Write-Host "[LOI] Dang nhap Google Colab that bai." -ForegroundColor Red
    exit 1
}

Write-Host ""
Write-Host "============================================================" -ForegroundColor Green
Write-Host "   CAI DAT HOAN TAT! Tu nay chi can click Start-ComfyH3.bat" -ForegroundColor Green
Write-Host "============================================================" -ForegroundColor Green
exit 0
