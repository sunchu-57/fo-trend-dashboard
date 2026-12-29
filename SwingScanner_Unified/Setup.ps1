param([Parameter(Mandatory=$true)][string]$Root,[switch]$Laptop,[switch]$Updating)
$ErrorActionPreference='Stop'
if ((Get-TimeZone).Id -ne 'India Standard Time') {throw 'Set Windows time zone to India Standard Time before setup.'}
if ($Laptop) { New-Item -ItemType File -Path (Join-Path $Root 'laptop.flag') -Force | Out-Null }
$task='SwingScanner Unified 5017'
$python=Join-Path $Root '.venv\Scripts\python.exe'
$pythonw=Join-Path $Root '.venv\Scripts\pythonw.exe'
if (!(Test-Path $python)) {
    $exe=$null
    $paths=@()
    if (Get-Command py.exe -ErrorAction SilentlyContinue) {
        foreach ($v in @('3.12','3.13','3.11')) {
            try { $candidate= & py.exe "-$v" -c "import sys;print(sys.executable)" 2>$null } catch { continue }
            if ($LASTEXITCODE -eq 0 -and $candidate) { $paths+=$candidate; break }
        }
    }
    foreach ($v in @('312','313','311')) {
        $paths+="$env:LOCALAPPDATA\Programs\Python\Python$v\python.exe"
        $paths+="$env:ProgramFiles\Python$v\python.exe"
    }
    $cmd=Get-Command python.exe -ErrorAction SilentlyContinue
    if ($cmd -and $cmd.Source -notlike '*WindowsApps*') { $paths+=$cmd.Source }
    foreach ($path in $paths) {
        if (Test-Path -LiteralPath $path) {
            & $path -c "import sys;sys.exit(0 if (3,11)<=sys.version_info[:2]<=(3,13) else 1)"
            if ($LASTEXITCODE -eq 0) { $exe=$path; break }
        }
    }
    if (!$exe -and $Laptop -and (Get-Command winget.exe -ErrorAction SilentlyContinue)) {
        & winget.exe install --id Python.Python.3.12 --exact --source winget --scope user
        $exe="$env:LOCALAPPDATA\Programs\Python\Python312\python.exe"
    }
    if (!$exe -or !(Test-Path -LiteralPath $exe)) { throw 'Python 3.11 to 3.13 is required. Install Python and run setup again.' }
    & $exe -m venv "$Root\.venv" 
    if ($LASTEXITCODE) {throw 'Python setup failed'}
}
Push-Location $Root
try {
    & $python -c "import importlib.util,sys;sys.exit(int(any(importlib.util.find_spec(m) is None for m in ['requests','pandas','yfinance','numpy','cryptography'])))"
    if ($LASTEXITCODE) {
        & $python -m pip install -r requirements.txt
        if ($LASTEXITCODE) {throw 'Dependency setup failed'}
    }
    & $python -c "import SwingScanner, schedule_watch"
    if ($LASTEXITCODE) {throw "Scanner import failed"}
    & $python -m unittest test_automation test_nifty test_release
    if ($LASTEXITCODE) {throw 'Scanner checks failed'}
} finally {Pop-Location}
$private=Join-Path $env:LOCALAPPDATA 'SwingScanner'
New-Item $private -ItemType Directory -Force | Out-Null
$file=Join-Path $private 'hook.dpapi'
if (!$Updating -and !(Test-Path "$Root\paired.flag") -and !(Test-Path $file) -and !(Test-Path (Join-Path $Root 'laptop.flag'))) {
    $key=Read-Host 'Paste your Discord webhook here (hidden). Enter alone skips Discord' -AsSecureString
    if ($key.Length -gt 0) {
        if ([Net.NetworkCredential]::new('local',$key).Password -cnotmatch '^https://discord\.com/api/webhooks/\d+/[\w.-]+$') {throw 'Invalid Discord webhook. Check the URL and rerun setup.'}
        ConvertFrom-SecureString $key | Set-Content -LiteralPath $file -Encoding Ascii
    }
    $key.Dispose()
}
$existing=Get-ScheduledTask -TaskName $task -ErrorAction SilentlyContinue
if ($Updating -and $existing -and $existing.State -ne 'Disabled' -and $existing.Actions[0].WorkingDirectory -eq $Root) {
    New-Item -ItemType File -Path "$Root\scheduled.flag" -Force | Out-Null
}
if (!$Updating -or !$existing) {
$user=[Security.Principal.WindowsIdentity]::GetCurrent().Name
$who=New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited
$action=New-ScheduledTaskAction -Execute $pythonw -Argument ('"{0}\schedule_watch.py"' -f $Root) -WorkingDirectory $Root
$week=New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday,Tuesday,Wednesday,Thursday,Friday -At '08:45'
$repeat=New-ScheduledTaskTrigger -Once -At '08:45' -RepetitionInterval (New-TimeSpan -Minutes 5) -RepetitionDuration (New-TimeSpan -Minutes 410)
$week.Repetition=$repeat.Repetition
$login=New-ScheduledTaskTrigger -AtLogOn -User $user
$settings=New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -WakeToRun -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 2)
try {
Register-ScheduledTask -TaskName $task -Principal $who -Trigger @($week,$login) -Action $action -Settings $settings -Force | Out-Null
New-Item -ItemType File -Path "$Root\scheduled.flag" -Force | Out-Null
Get-ScheduledTaskInfo -TaskName $task | Select-Object TaskName,NextRunTime | Format-List
} catch { Write-Warning "Scheduling unavailable. Use the desktop shortcut. $($_.Exception.Message)" }
}
Start-Process wscript.exe -ArgumentList ('"{0}\Start.vbs" shortcuts' -f $Root) -WorkingDirectory $Root
$tag=Get-Date -Format 'yyyyMMdd-HHmmss'
$out=Join-Path $Root "startup-$tag.log"
$errlog=Join-Path $Root "startup-$tag-error.log"
$proc=Start-Process -FilePath $python -ArgumentList '-X utf8 -u SwingScanner.py --install' -WorkingDirectory $Root -WindowStyle Hidden -RedirectStandardOutput $out -RedirectStandardError $errlog -PassThru
Write-Host 'Starting SwingScanner on port 5017. Waiting for the updated service...'
$ok=$false
for($i=0;$i -lt 175;$i++){
    Start-Sleep -Seconds 1
    try {
        $info=Invoke-RestMethod 'http://127.0.0.1:5017/automation' -TimeoutSec 2 -DisableKeepAlive
        if($info.version -eq 'swing-4.9.1' -and $info.started){
            $page=Invoke-WebRequest 'http://127.0.0.1:5017/' -UseBasicParsing -TimeoutSec 4
            if (!$page.Content.Contains('Unified chart sync retry 1')) {throw 'Waiting for current dashboard'}
            Write-Host "Scanner ready. PID $($info.pid). Discord configured = $($info.discord)" -ForegroundColor Green
            $ok=$true
            break
        }
    } catch {}
    if($proc.HasExited){break}
    if($i%20 -eq 19){Write-Host "Waiting for the local service. See $out"}
}
if(!$ok){
    Get-Content -LiteralPath $out,$errlog -Tail 15 -ErrorAction SilentlyContinue
    Get-NetTCPConnection -LocalPort 5017 -State Listen -ErrorAction SilentlyContinue | Select-Object LocalPort,OwningProcess
    throw "Scanner startup not confirmed. Diagnostic files $out and $errlog"
}
