# ComfyUI MiniMax H3 - Launcher (Multi-Account Support)
$ErrorActionPreference = "Continue"
try { [System.Console]::OutputEncoding = [System.Text.Encoding]::UTF8 } catch {}
$OutputEncoding = [System.Text.Encoding]::UTF8

$ProjectRoot = Split-Path -Parent $PSScriptRoot

function Write-Utf8NoBom {
    param(
        [string]$Path,
        [string]$Text
    )
    [System.IO.File]::WriteAllText($Path, $Text, [System.Text.UTF8Encoding]::new($false))
}

function Format-WinArg {
    param([string]$Value)
    if (-not $Value) { return '""' }
    if ($Value -match '\s') {
        return ('"' + $Value + '"')
    }
    return $Value
}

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

function Resolve-ColabPython {
    param([string]$ColabExe)
    $candidates = @(
        (Join-Path $env:APPDATA "uv\tools\google-colab-cli\Scripts\python.exe"),
        (Join-Path $env:LOCALAPPDATA "uv\tools\google-colab-cli\Scripts\python.exe")
    )
    if ($ColabExe) {
        $exeDir = Split-Path -Parent $ColabExe
        $parentDir = Split-Path -Parent $exeDir
        $candidates += (Join-Path $exeDir "python.exe")
        if ($parentDir) {
            $candidates += (Join-Path $parentDir "python.exe")
            $candidates += (Join-Path $parentDir "Scripts\python.exe")
        }
    }
    $pyCmd = Get-Command "python" -ErrorAction SilentlyContinue
    if ($pyCmd) { $candidates += $pyCmd.Source }

    foreach ($py in $candidates) {
        if ($py -and (Test-Path -LiteralPath $py)) {
            & $py -c "import colab_cli, google.auth, google_auth_oauthlib" 2>$null | Out-Null
            if ($LASTEXITCODE -eq 0) {
                return $py
            }
        }
    }
    return $null
}

function Select-AccountProfile {
    $acc2Dir = Join-Path $ProjectRoot ".cache\acc2"
    $acc2Cred = Join-Path $acc2Dir "adc_credentials.json"
    $acc2EmailFile = Join-Path $acc2Dir "account_email.txt"

    $acc2Label = "Chua dang nhap"
    if (Test-Path -LiteralPath $acc2Cred) {
        $acc2Label = "Da dang nhap"
        if (Test-Path -LiteralPath $acc2EmailFile) {
            $savedEmail = (Get-Content -LiteralPath $acc2EmailFile -Raw -ErrorAction SilentlyContinue)
            if ($savedEmail -and $savedEmail.Trim()) {
                $acc2Label = $savedEmail.Trim()
            }
        }
    }

    while ($true) {
        Write-Host "Chon tai khoan Google Colab Pro:" -ForegroundColor Cyan
        Write-Host "  [1] Tai khoan 1 (Mac dinh - Phien 'comfy-h3', Cong 8188)" -ForegroundColor Green
        Write-Host ("  [2] Tai khoan 2 ({0} - Phien 'comfy-h3-acc2', Cong 8189)" -f $acc2Label)
        Write-Host "  [R] Dang nhap lai Tai khoan 2"
        Write-Host "  [Q] Thoat"
        Write-Host ""
        $choice = (Read-Host "Nhap lua chon [1/2/R/Q, mac dinh 1]").Trim().ToUpperInvariant()

        switch ($choice) {
            ""  { return @{ Profile = "acc1"; Relogin = $false } }
            "1" { return @{ Profile = "acc1"; Relogin = $false } }
            "2" { return @{ Profile = "acc2"; Relogin = $false } }
            "R" { return @{ Profile = "acc2"; Relogin = $true } }
            "Q" { return $null }
            default {
                Write-Host "[CANH BAO] Lua chon khong hop le. Vui long nhap 1, 2, R hoac Q." -ForegroundColor DarkYellow
                Write-Host ""
            }
        }
    }
}

function Ensure-ColabSshKey {
    $sshDir = Join-Path $env:USERPROFILE ".ssh"
    $edPub  = Join-Path $sshDir "id_ed25519.pub"
    $edPriv = Join-Path $sshDir "id_ed25519"
    $ecPub  = Join-Path $sshDir "id_ecdsa.pub"
    $ecPriv = Join-Path $sshDir "id_ecdsa"

    if ((Test-Path -LiteralPath $edPub) -and (Test-Path -LiteralPath $edPriv)) { return $edPriv }
    if ((Test-Path -LiteralPath $ecPub) -and (Test-Path -LiteralPath $ecPriv)) { return $ecPriv }

    $keygenCmd = Get-Command "ssh-keygen" -ErrorAction SilentlyContinue
    if (-not $keygenCmd) { return $null }

    New-Item -ItemType Directory -Path $sshDir -Force | Out-Null

    if (Test-Path -LiteralPath $edPriv) {
        $pubLine = (& $keygenCmd.Source -y -f $edPriv 2>$null | Select-Object -First 1)
        if ($pubLine) {
            Write-Utf8NoBom -Path $edPub -Text ($pubLine.Trim() + "`n")
            if (Test-Path -LiteralPath $edPub) { return $edPriv }
        }
        return $null
    }

    Start-Process -FilePath $keygenCmd.Source -ArgumentList "-t ed25519 -N `"`" -f `"$edPriv`" -q" -Wait -NoNewWindow
    if ((Test-Path -LiteralPath $edPub) -and (Test-Path -LiteralPath $edPriv)) { return $edPriv }
    return $null
}

function Get-FreeLocalPort {
    param(
        [int]$StartPort = 8188,
        [int]$EndPort = 8195
    )
    for ($p = $StartPort; $p -le $EndPort; $p++) {
        $listener = $null
        try {
            $listener = [System.Net.Sockets.TcpListener]::new([System.Net.IPAddress]::Loopback, $p)
            $listener.Start()
            $listener.Stop()
            return $p
        }
        catch {
            if ($listener) {
                try { $listener.Stop() } catch {}
            }
        }
    }
    return $StartPort
}

function Stop-LocalTunnelProcess {
    if (Test-Path -LiteralPath $PidFile) {
        $rawPid = (Get-Content -LiteralPath $PidFile -ErrorAction SilentlyContinue | Select-Object -First 1)
        if ($rawPid -match '^\d+$') {
            & taskkill.exe /T /F /PID $rawPid 2>$null | Out-Null
        }
        Remove-Item -LiteralPath $PidFile -Force -ErrorAction SilentlyContinue
    }
    if (Test-Path -LiteralPath $LegacyBat) {
        Remove-Item -LiteralPath $LegacyBat -Force -ErrorAction SilentlyContinue
    }
}

function Test-ComfyReady {
    param(
        [string]$BaseUrl,
        [int]$TimeoutSec = 3
    )
    if (-not $BaseUrl) { return $false }
    try {
        $resp = Invoke-WebRequest -Uri ($BaseUrl.TrimEnd('/') + "/system_stats") -Method Get -TimeoutSec $TimeoutSec -UseBasicParsing -ErrorAction Stop
        return ($resp.StatusCode -eq 200)
    }
    catch {
        return $false
    }
}

function Select-GpuMenu {
    while ($true) {
        Write-Host "Chon GPU tren Google Colab Pro:" -ForegroundColor Cyan
        Write-Host "  [0] TU DONG (Thu G4 -> L4 -> A100, khuyen dung)" -ForegroundColor Green
        Write-Host "  [1] G4   - RTX PRO 6000 96GB VRAM (Nhanh nhat, max chat luong)"
        Write-Host "  [2] A100 - 40/80GB VRAM (Manh, on dinh cao)"
        Write-Host "  [3] L4   - 24GB VRAM (De lay GPU nhat, tiet kiem CU)"
        Write-Host "  [Q] Thoat"
        Write-Host ""
        $choice = (Read-Host "Nhap lua chon [0-3/Q, mac dinh 0]").Trim().ToUpperInvariant()

        switch ($choice) {
            ""  { return @("G4", "L4", "A100") }
            "0" { return @("G4", "L4", "A100") }
            "1" { return @("G4") }
            "2" { return @("A100") }
            "3" { return @("L4") }
            "Q" { return $null }
            default {
                Write-Host "[CANH BAO] Lua chon khong hop le. Vui long nhap 0, 1, 2, 3 hoac Q." -ForegroundColor DarkYellow
                Write-Host ""
            }
        }
    }
}

function Wait-RetryCountdown {
    param([int]$Seconds = 90)
    Write-Host ""
    Write-Host "  Bam [Enter] de thu lai ngay | [M]/[Esc] doi GPU | [Q] thoat." -ForegroundColor Gray
    for ($i = $Seconds; $i -gt 0; $i--) {
        Write-Host -NoNewline ("`r  -> Dang cho thu lai tu dong sau {0,2} giay...   " -f $i) -ForegroundColor DarkYellow
        $endTick = [DateTime]::UtcNow.AddSeconds(1)
        while ([DateTime]::UtcNow -lt $endTick) {
            try {
                if ([System.Console]::KeyAvailable) {
                    $key = [System.Console]::ReadKey($true)
                    if ($key.Key -eq [System.ConsoleKey]::Enter) {
                        Write-Host ""
                        return "RETRY"
                    }
                    if ($key.Key -eq [System.ConsoleKey]::Q) {
                        Write-Host ""
                        return "QUIT"
                    }
                    if ($key.Key -eq [System.ConsoleKey]::M -or $key.Key -eq [System.ConsoleKey]::Escape) {
                        Write-Host ""
                        return "MENU"
                    }
                }
            }
            catch {}
            Start-Sleep -Milliseconds 150
        }
    }
    Write-Host ""
    return "RETRY"
}

function Try-CreateColabSession {
    param(
        [string]$ColabExe,
        [string]$Gpu
    )
    $prevRetries = $env:COLAB_CLI_ASSIGN_RETRIES
    $prevBackoff = $env:COLAB_CLI_RETRY_BACKOFF
    $env:COLAB_CLI_ASSIGN_RETRIES = "0"
    $env:COLAB_CLI_RETRY_BACKOFF  = "2"
    $ok = $false
    try {
        Write-Host ("  -> Dang yeu cau phien '{0}' voi GPU {1}..." -f $SessionName, $Gpu) -ForegroundColor Yellow
        $newOut = (& $ColabExe @ColabGlobalArgs new -s $SessionName --gpu $Gpu 2>&1 | Out-String)
        $code = $LASTEXITCODE
        if ($newOut -and $newOut.Trim()) {
            Write-Host $newOut.TrimEnd()
        }
        if ($code -eq 0) {
            $ok = $true
        }
    }
    finally {
        $env:COLAB_CLI_ASSIGN_RETRIES = $prevRetries
        $env:COLAB_CLI_RETRY_BACKOFF  = $prevBackoff
    }
    return $ok
}

function Invoke-ColabExecWithHeal {
    param(
        [string]$ColabExe,
        [string]$ScriptPath
    )
    $out = (& $ColabExe @ColabGlobalArgs exec -s $SessionName --timeout 0 -f $ScriptPath 2>&1 | Out-String)
    $code = $LASTEXITCODE
    if ($code -ne 0) {
        Write-Host "  -> Kernel Colab mat ket noi, dang thu khoi dong lai kernel..." -ForegroundColor DarkYellow
        & $ColabExe @ColabGlobalArgs restart-kernel -s $SessionName 2>$null | Out-Null
        Start-Sleep -Seconds 2
        $out = (& $ColabExe @ColabGlobalArgs exec -s $SessionName --timeout 0 -f $ScriptPath 2>&1 | Out-String)
        $code = $LASTEXITCODE
    }
    return @{
        ExitCode = $code
        Output   = $out
    }
}

function Start-DirectSshTunnel {
    param(
        [string]$ColabExe,
        [string]$IdentityPriv
    )
    $sshCmd = Get-Command "ssh" -ErrorAction SilentlyContinue
    if (-not $sshCmd) {
        Write-Host "  -> Khong tim thay ssh.exe, chuyen sang kenh du phong..." -ForegroundColor DarkYellow
        return $null
    }

    Stop-LocalTunnelProcess

    $localPort = Get-FreeLocalPort -StartPort $StartPort -EndPort 8195
    $colabArg  = Format-WinArg -Value $ColabExe
    $idArg     = Format-WinArg -Value $IdentityPriv

    if ($ProfileId -eq "acc2") {
        $sessionsArg = Format-WinArg -Value $SessionsCfgPath
        $proxyCmd = "$colabArg --auth=adc --config $sessionsArg ssh --proxy-mode -s $SessionName --identity $idArg"
    }
    else {
        $proxyCmd = "$colabArg ssh --proxy-mode -s $SessionName --identity $idArg"
    }

    $sshCfgText = @"
Host $SshHost
    User root
    ProxyCommand $proxyCmd
    IdentityFile $idArg
    StrictHostKeyChecking no
    UserKnownHostsFile NUL
    BatchMode yes
    ServerAliveInterval 30
    ServerAliveCountMax 6
    ExitOnForwardFailure yes
"@
    $sshCfgText = ($sshCfgText -replace "`r`n", "`n").TrimEnd() + "`n"
    Write-Utf8NoBom -Path $SshCfgPath -Text $sshCfgText

    if (Test-Path -LiteralPath $SshLogFile) {
        Remove-Item -LiteralPath $SshLogFile -Force -ErrorAction SilentlyContinue
    }

    Write-Host ("  -> Dang mo SSH Port Forwarding truc tiep (127.0.0.1:{0} -> Colab:8188)..." -f $localPort) -ForegroundColor Gray
    $sshArgs = "-F `"$SshCfgPath`" -N -o BatchMode=yes -E `"$SshLogFile`" -L ${localPort}:127.0.0.1:8188 $SshHost"
    try {
        $proc = Start-Process -FilePath $sshCmd.Source -ArgumentList $sshArgs -WindowStyle Minimized -PassThru -ErrorAction Stop
    }
    catch {
        Write-Host ("  [CANH BAO] Khong khoi chay duoc ssh.exe: {0}" -f $_.Exception.Message) -ForegroundColor DarkYellow
        return $null
    }

    if (-not $proc) { return $null }
    Write-Utf8NoBom -Path $PidFile -Text ([string]$proc.Id)

    $baseUrl = "http://127.0.0.1:$localPort"
    $deadline = [DateTime]::UtcNow.AddSeconds(20)
    while ([DateTime]::UtcNow -lt $deadline) {
        if ($proc.HasExited) {
            break
        }
        if (Test-ComfyReady -BaseUrl $baseUrl -TimeoutSec 2) {
            Write-Utf8NoBom -Path $LastUrlFile -Text $baseUrl
            return $baseUrl
        }
        Start-Sleep -Seconds 1
    }

    Write-Host "  [CANH BAO] SSH Tunnel chua san sang trong 20 giay." -ForegroundColor DarkYellow
    if (Test-Path -LiteralPath $SshLogFile) {
        $logTail = Get-Content -LiteralPath $SshLogFile -Tail 10 -ErrorAction SilentlyContinue
        if ($logTail) {
            Write-Host "  --- Log SSH cuoi ---" -ForegroundColor DarkGray
            foreach ($line in $logTail) {
                Write-Host ("  " + $line) -ForegroundColor DarkGray
            }
        }
    }
    Stop-LocalTunnelProcess
    return $null
}

function Start-FallbackCloudflareTunnel {
    param([string]$ColabExe)
    Write-Host "  -> Dang mo ket noi du phong Cloudflare Quick Tunnel..." -ForegroundColor Yellow
    $cfScript = Join-Path $ProjectRoot "colab\start_fallback_tunnel.py"
    $res = Invoke-ColabExecWithHeal -ColabExe $ColabExe -ScriptPath $cfScript
    if ($res.Output) {
        Write-Host $res.Output.TrimEnd()
    }
    if ($res.Output -match 'TUNNEL_URL=(https://[^\s]+)') {
        $tunnelUrl = $Matches[1].TrimEnd('/')
        $deadline = [DateTime]::UtcNow.AddSeconds(15)
        while ([DateTime]::UtcNow -lt $deadline) {
            if (Test-ComfyReady -BaseUrl $tunnelUrl -TimeoutSec 3) {
                break
            }
            Start-Sleep -Seconds 1
        }
        Write-Utf8NoBom -Path $LastUrlFile -Text $tunnelUrl
        return $tunnelUrl
    }
    return $null
}

function Connect-ComfyTunnel {
    param(
        [string]$ColabExe,
        [string]$IdentityPriv
    )
    if ($IdentityPriv) {
        $sshUrl = Start-DirectSshTunnel -ColabExe $ColabExe -IdentityPriv $IdentityPriv
        if ($sshUrl) {
            Write-Host ("[OK] Da mo ket noi truc tiep qua SSH Tunnel: {0}" -f $sshUrl) -ForegroundColor Green
            return $sshUrl
        }
    }
    else {
        Write-Host "  -> Chua co SSH key ed25519/ecdsa, dang dung ket noi du phong..." -ForegroundColor DarkYellow
    }

    $cfUrl = Start-FallbackCloudflareTunnel -ColabExe $ColabExe
    if ($cfUrl) {
        Write-Host ("[OK] Da mo ket noi du phong Cloudflare: {0}" -f $cfUrl) -ForegroundColor Green
        return $cfUrl
    }
    return $null
}

function Open-WorkflowUrl {
    param(
        [string]$BaseUrl,
        [string]$Key
    )
    if (-not $BaseUrl) { return }
    $target = ($BaseUrl.TrimEnd('/') + "/#autoload=" + $Key)
    Write-Host ("Dang mo trinh duyet: {0}" -f $target) -ForegroundColor Cyan
    Start-Process $target | Out-Null
}

function Show-ComfyLogs {
    param(
        [string]$BaseUrl,
        [string]$ColabExe
    )
    Write-Host ""
    Write-Host "--- 40 dong log ComfyUI moi nhat ---" -ForegroundColor Cyan
    if ($BaseUrl) {
        try {
            $resp = Invoke-WebRequest -Uri ($BaseUrl.TrimEnd('/') + "/h3_autoload/logs?lines=40") -Method Get -TimeoutSec 8 -UseBasicParsing -ErrorAction Stop
            if ($resp.StatusCode -eq 200) {
                Write-Host $resp.Content
                return
            }
        }
        catch {
            Write-Host "  -> Khong doc duoc log qua HTTP, thu doc qua Colab CLI..." -ForegroundColor DarkYellow
        }
    }

    $logScript = Join-Path $CacheDir "read_logs.py"
    $pyCode = @"
import pathlib
p = pathlib.Path("/content/comfyui.log")
if not p.exists():
    print("Chua co file log (/content/comfyui.log).")
else:
    lines = p.read_text(encoding="utf-8", errors="ignore").splitlines()
    print("\n".join(lines[-40:]))
"@
    Write-Utf8NoBom -Path $logScript -Text $pyCode
    $res = Invoke-ColabExecWithHeal -ColabExe $ColabExe -ScriptPath $logScript
    if ($res.Output) {
        Write-Host $res.Output.TrimEnd()
    }
    else {
        Write-Host "[CANH BAO] Khong lay duoc log tu Colab." -ForegroundColor DarkYellow
    }
}

Write-Host "============================================================" -ForegroundColor Cyan
Write-Host "   COMFYUI + MINIMAX H3 (FL2VA & REF2VA) - GOOGLE COLAB" -ForegroundColor Cyan
Write-Host "============================================================" -ForegroundColor Cyan
Write-Host ""

$colabExe = Resolve-ColabExecutable
if (-not $colabExe) {
    Write-Host "[LOI] Khong tim thay colab.exe. Hay chay Setup-FirstTime.bat truoc." -ForegroundColor Red
    exit 1
}

$acctSelection = Select-AccountProfile
if (-not $acctSelection) {
    Write-Host "Da huy khoi chay." -ForegroundColor Gray
    exit 0
}

$ProfileId    = $acctSelection.Profile
$ForceRelogin = $acctSelection.Relogin

if ($ProfileId -eq "acc2") {
    $CacheDir        = Join-Path $ProjectRoot ".cache\acc2"
    $AdcCredPath     = Join-Path $CacheDir "adc_credentials.json"
    $EmailFile       = Join-Path $CacheDir "account_email.txt"
    $SessionsCfgPath = Join-Path $CacheDir "sessions.json"
    $SessionName     = "comfy-h3-acc2"
    $SshHost         = "colab-h3-acc2"
    $StartPort       = 8189
    $OutputsRelPath  = "outputs\acc2\"
    New-Item -ItemType Directory -Path $CacheDir -Force | Out-Null

    if ($ForceRelogin -or (-not (Test-Path -LiteralPath $AdcCredPath))) {
        $colabPy = Resolve-ColabPython -ColabExe $colabExe
        if (-not $colabPy) {
            Write-Host "[LOI] Khong tim thay Python cua google-colab-cli de dang nhap Tai khoan 2." -ForegroundColor Red
            exit 1
        }
        $loginPy = Join-Path $PSScriptRoot "login_profile.py"
        & $colabPy $loginPy $AdcCredPath $EmailFile
        if ($LASTEXITCODE -ne 0 -or (-not (Test-Path -LiteralPath $AdcCredPath))) {
            Write-Host "[LOI] Dang nhap Tai khoan 2 that bai." -ForegroundColor Red
            exit 1
        }
    }

    $env:GOOGLE_APPLICATION_CREDENTIALS = $AdcCredPath
    $ColabGlobalArgs = @("--auth=adc", "--config", $SessionsCfgPath)
    $savedEmail2 = (Get-Content -LiteralPath $EmailFile -Raw -ErrorAction SilentlyContinue)
    $AccountLabel = if ($savedEmail2 -and $savedEmail2.Trim()) { "Tai khoan 2 ($($savedEmail2.Trim()))" } else { "Tai khoan 2" }
}
else {
    $env:GOOGLE_APPLICATION_CREDENTIALS = $null
    $ColabGlobalArgs = @()
    $CacheDir        = Join-Path $ProjectRoot ".cache"
    $SessionsCfgPath = ""
    $SessionName     = "comfy-h3"
    $SshHost         = "colab-h3"
    $StartPort       = 8188
    $OutputsRelPath  = "outputs\"
    $AccountLabel    = "Tai khoan 1 (Mac dinh)"
    New-Item -ItemType Directory -Path $CacheDir -Force | Out-Null
}

$SshCfgPath  = Join-Path $CacheDir "ssh_config"
$SshLogFile  = Join-Path $CacheDir "ssh_tunnel.log"
$LegacyBat   = Join-Path $CacheDir "run_ssh_tunnel.bat"
$PidFile     = Join-Path $CacheDir "tunnel.pid"
$LastUrlFile = Join-Path $CacheDir "last_url.txt"

try { $Host.UI.RawUI.WindowTitle = "ComfyUI MiniMax H3 - $AccountLabel [:$StartPort]" } catch {}

Write-Host ""
Write-Host ("Dang su dung: {0} | Phien: {1}" -f $AccountLabel, $SessionName) -ForegroundColor Cyan

$identityPriv = Ensure-ColabSshKey

Write-Host ("[1/4] Kiem tra phien Colab '{0}'..." -f $SessionName) -ForegroundColor Yellow
$sessionsOut = (& $ColabExe @ColabGlobalArgs sessions 2>&1 | Out-String)
if ($LASTEXITCODE -ne 0) {
    Write-Host $sessionsOut
    if ($ProfileId -eq "acc2") {
        Write-Host "[LOI] Phien xac thuc Tai khoan 2 loi hoac het han. Hay chay lai va chon [R] de dang nhap lai." -ForegroundColor Red
    }
    else {
        Write-Host "[LOI] Chua dang nhap Google Colab hoac het han xac thuc. Hay chay lai Setup-FirstTime.bat." -ForegroundColor Red
    }
    exit 1
}

$hasActiveSession = ($sessionsOut -match [regex]::Escape($SessionName))
$SelectedGpu = "AUTO"

if ($hasActiveSession) {
    Write-Host ("  -> Phat hien phien '{0}' dang hoat dong tren Colab!" -f $SessionName) -ForegroundColor Green
    $reconn = (Read-Host "Bam [Enter] de ket noi lai ngay, hoac nhap [N] de tat phien cu & chon GPU moi").Trim().ToUpperInvariant()
    if ($reconn -eq "N") {
        Write-Host ("  -> Dang tat phien cu '{0}'..." -f $SessionName) -ForegroundColor Yellow
        Stop-LocalTunnelProcess
        & $ColabExe @ColabGlobalArgs stop -s $SessionName 2>$null | Out-Null
        if ($LASTEXITCODE -ne 0) {
            & $ColabExe @ColabGlobalArgs stop $SessionName 2>$null | Out-Null
        }
        $hasActiveSession = $false
        Write-Host ""
    }
}

if (-not $hasActiveSession) {
    $gpuOrder = Select-GpuMenu
    if (-not $gpuOrder) {
        Write-Host "Da huy khoi chay." -ForegroundColor Gray
        exit 0
    }

    $attempt = 0
    $acquired = $false
    while (-not $acquired) {
        $attempt++
        Write-Host ""
        Write-Host ("--- Lan thu #{0} (Danh sach GPU: {1}) ---" -f $attempt, ($gpuOrder -join " -> ")) -ForegroundColor Cyan
        foreach ($gpu in $gpuOrder) {
            if (Try-CreateColabSession -ColabExe $colabExe -Gpu $gpu) {
                $SelectedGpu = $gpu
                $acquired = $true
                try { [System.Console]::Beep(880, 220) } catch {}
                Write-Host ("[THANH CONG] Da cap phien '{0}' voi GPU {1}!" -f $SessionName, $SelectedGpu) -ForegroundColor Green
                break
            }
            $currSessions = (& $colabExe @ColabGlobalArgs sessions 2>&1 | Out-String)
            if ($currSessions -match [regex]::Escape($SessionName)) {
                & $colabExe @ColabGlobalArgs stop -s $SessionName 2>$null | Out-Null
            }
        }

        if (-not $acquired) {
            Write-Host "[TAM CHUA CO GPU] Colab dang het GPU trong danh sach da chon." -ForegroundColor DarkYellow
            $action = Wait-RetryCountdown -Seconds 90
            if ($action -eq "QUIT") {
                Write-Host "Da thoat theo yeu cau nguoi dung." -ForegroundColor Gray
                exit 0
            }
            if ($action -eq "MENU") {
                Write-Host ""
                $gpuOrder = Select-GpuMenu
                if (-not $gpuOrder) {
                    Write-Host "Da huy khoi chay." -ForegroundColor Gray
                    exit 0
                }
            }
        }
    }
}

Write-Host ""
Write-Host "[2/4] Dang cai dat ComfyUI, tai model MiniMax H3 & nap Workflow..." -ForegroundColor Yellow
Write-Host "  (Neu la phien moi, qua trinh tai ~45GB weights mat khoang 3-6 phut. Vui long cho...)" -ForegroundColor Gray

$templatePy = Join-Path $ProjectRoot "colab\bootstrap_comfy_h3.py"
if (-not (Test-Path -LiteralPath $templatePy)) {
    Write-Host ("[LOI] Khong tim thay file bootstrap: {0}" -f $templatePy) -ForegroundColor Red
    exit 1
}

$rawPy = Get-Content -LiteralPath $templatePy -Raw -Encoding UTF8
$renderedPy = $rawPy.Replace("__SELECTED_GPU__", $SelectedGpu)
$runtimePy = Join-Path $CacheDir "bootstrap_runtime.py"
Write-Utf8NoBom -Path $runtimePy -Text $renderedPy

$bootRes = Invoke-ColabExecWithHeal -ColabExe $colabExe -ScriptPath $runtimePy
if ($bootRes.Output) {
    Write-Host $bootRes.Output.TrimEnd()
}

if ($bootRes.ExitCode -ne 0 -or ($bootRes.Output -notmatch 'COMFYUI_READY')) {
    Write-Host "[LOI] Khoi tao ComfyUI tren Colab that bai. Kiem tra thong bao phia tren." -ForegroundColor Red
    exit 1
}

Write-Host ""
Write-Host ("[3/4] Dang mo ket noi truc tiep toi ComfyUI (Cong {0})..." -f $StartPort) -ForegroundColor Yellow
$BaseUrl = Connect-ComfyTunnel -ColabExe $colabExe -IdentityPriv $identityPriv
if (-not $BaseUrl) {
    Write-Host "[LOI] Khong mo duoc ket noi toi ComfyUI tren Colab (ca SSH va Cloudflare deu that bai)." -ForegroundColor Red
    exit 1
}

Write-Host ""
Write-Host "[4/4] Hoan tat! Dang mo ComfyUI MiniMax H3 v3 Full Pro..." -ForegroundColor Green
Open-WorkflowUrl -BaseUrl $BaseUrl -Key "h3"

while ($true) {
    Write-Host ""
    Write-Host "==================== BANG DIEU KHIEN COMFYUI H3 v3 ====================" -ForegroundColor Cyan
    Write-Host ("  Tai khoan: {0} | Phien: {1}" -f $AccountLabel, $SessionName) -ForegroundColor Yellow
    Write-Host ("  URL: {0}" -f $BaseUrl) -ForegroundColor Green
    Write-Host "  --- Video Workflows ---" -ForegroundColor Gray
    Write-Host "  [O] 01 - T2V Pro (Tao video tu van ban)"
    Write-Host "  [I] 02 - I2V Pro (Tao video tu anh goc FL2VA)"
    Write-Host "  [R] 03 - Ref2VA Character Swap Pro (Thay nhan vat / trang phuc / boi canh)"
    Write-Host "  [U] 04 - 3D Latent Upscale I2V (2-Pass khu da nhua bong dau)"
    Write-Host "  [V] 05 - 3D Latent Upscale Ref2VA (2-Pass Character Swap chi tiet cao)"
    Write-Host "  [F] 06 - Face Refine Post-Process (Sua nat mat khi dung xa)"
    Write-Host "  --- Image Workflows ---" -ForegroundColor Gray
    Write-Host "  [G] 07 - MiniMax H3 Image T2I (Tao anh kem Preview)"
    Write-Host "  [E] 08 - MiniMax H3 Image Edit (Sua anh kem Preview)"
    Write-Host "  --- He Thong ---" -ForegroundColor Gray
    Write-Host ("  [D] Tai toan bo video/anh tu Colab ve may ({0})" -f $OutputsRelPath)
    Write-Host "  [L] Xem 40 dong log moi nhat cua ComfyUI"
    Write-Host "  [T] Ket noi lai SSH / Tunnel"
    Write-Host "  [S] Dong bo outputs & TAT GPU Colab (ngung tinh Compute Units)" -ForegroundColor Yellow
    Write-Host "  [Q] Thoat menu nay (GPU Colab VAN CHAY ngam)"
    Write-Host "=======================================================================" -ForegroundColor Cyan

    $cmdKey = (Read-Host "Chon thao tac").Trim().ToUpperInvariant()
    switch ($cmdKey) {
        "O" { Open-WorkflowUrl -BaseUrl $BaseUrl -Key "h3" }
        "I" { Open-WorkflowUrl -BaseUrl $BaseUrl -Key "h3_i2v" }
        "R" { Open-WorkflowUrl -BaseUrl $BaseUrl -Key "h3_ref2va" }
        "U" { Open-WorkflowUrl -BaseUrl $BaseUrl -Key "h3_3d_i2v" }
        "V" { Open-WorkflowUrl -BaseUrl $BaseUrl -Key "h3_3d_r2v" }
        "F" { Open-WorkflowUrl -BaseUrl $BaseUrl -Key "h3_face" }
        "G" { Open-WorkflowUrl -BaseUrl $BaseUrl -Key "h3_img" }
        "E" { Open-WorkflowUrl -BaseUrl $BaseUrl -Key "h3_img_edit" }
        "D" { & (Join-Path $PSScriptRoot "download_outputs.ps1") -NoPause -BaseUrl $BaseUrl -AccountProfile $ProfileId }
        "L" { Show-ComfyLogs -BaseUrl $BaseUrl -ColabExe $colabExe }
        "T" {
            $newUrl = Connect-ComfyTunnel -ColabExe $colabExe -IdentityPriv $identityPriv
            if ($newUrl) { $BaseUrl = $newUrl }
        }
        "S" {
            & (Join-Path $PSScriptRoot "stop_comfy_h3.ps1") -NoPause -BaseUrl $BaseUrl -AccountProfile $ProfileId
            exit 0
        }
        "Q" {
            Write-Host "Tam biet! Khi nao dung xong nho chay Stop-ComfyH3.bat de tat GPU Colab." -ForegroundColor Yellow
            exit 0
        }
        default {
            Write-Host "[CANH BAO] Phim chon khong hop le." -ForegroundColor DarkYellow
        }
    }
}
