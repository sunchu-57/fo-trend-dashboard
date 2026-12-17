param([Parameter(Mandatory=$true)][string]$Root)
$ErrorActionPreference='Stop'
if ((Get-TimeZone).Id -ne 'India Standard Time') {throw 'Set Windows time zone to India Standard Time before setup.'}
$task='SwingScanner Unified 5017'
$python=Join-Path $Root '.venv\Scripts\python.exe'
$pythonw=Join-Path $Root '.venv\Scripts\pythonw.exe'
if (!(Test-Path $python)) {
    if (Get-Command py.exe -ErrorAction SilentlyContinue) { & py.exe -3 -m venv "$Root\.venv" }
    else { & python.exe -m venv "$Root\.venv" }
    if ($LASTEXITCODE) {throw 'Python setup failed'}
}
Push-Location $Root
try {
    & $python -c "import importlib.util,sys;sys.exit(int(any(importlib.util.find_spec(m) is None for m in ['requests','pandas','yfinance','numpy'])))"
    if ($LASTEXITCODE) {
        & $python -m pip install -r requirements.txt
        if ($LASTEXITCODE) {throw 'Dependency setup failed'}
    }
    & $python -c "import SwingScanner, schedule_watch"
    if ($LASTEXITCODE) {throw "Scanner import failed"}
    & $python -m unittest test_automation
    if ($LASTEXITCODE) {throw 'Scanner checks failed'}
} finally {Pop-Location}
$private=Join-Path $env:LOCALAPPDATA 'SwingScanner'
New-Item $private -ItemType Directory -Force | Out-Null
$file=Join-Path $private 'hook.dpapi'
if (!(Test-Path $file)) {
    $key=Read-Host 'Paste your Discord webhook here (hidden). Enter alone skips Discord' -AsSecureString
    if ($key.Length -gt 0) {
        if ([Net.NetworkCredential]::new('local',$key).Password -cnotmatch '^https://discord\.com/api/webhooks/\d+/[\w.-]+$') {throw 'Invalid Discord webhook. Check the URL and rerun setup.'}
        ConvertFrom-SecureString $key | Set-Content -LiteralPath $file -Encoding Ascii
    }
    $key.Dispose()
}
$user=[Security.Principal.WindowsIdentity]::GetCurrent().Name
$who=New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited
$action=New-ScheduledTaskAction -Execute $pythonw -Argument ('"{0}\schedule_watch.py"' -f $Root) -WorkingDirectory $Root
$week=New-ScheduledTaskTrigger -Weekly -DaysOfWeek Monday,Tuesday,Wednesday,Thursday,Friday -At '09:00'
$repeat=New-ScheduledTaskTrigger -Once -At '09:00' -RepetitionInterval (New-TimeSpan -Minutes 5) -RepetitionDuration (New-TimeSpan -Minutes 395)
$week.Repetition=$repeat.Repetition
$login=New-ScheduledTaskTrigger -AtLogOn -User $user
$settings=New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -WakeToRun -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 2)
Register-ScheduledTask -TaskName $task -Principal $who -Trigger @($week,$login) -Action $action -Settings $settings -Force | Out-Null
New-Item -ItemType File -Path "$Root\scheduled.flag" -Force | Out-Null
Get-ScheduledTaskInfo -TaskName $task | Select-Object TaskName,NextRunTime | Format-List
Start-Process wscript.exe -ArgumentList ('"{0}\Start.vbs" install' -f $Root) -WorkingDirectory $Root
Write-Host 'Starting SwingScanner. Checking the updated service...'
$ok=$false
for($i=0;$i -lt 45;$i++){
    Start-Sleep -Seconds 1
    try {
        $info=Invoke-RestMethod 'http://127.0.0.1:5017/automation' -TimeoutSec 2
        if($info.version -eq 'quiet-2'){
            Write-Host "Scanner ready. Discord configured = $($info.discord)" -ForegroundColor Green
            $ok=$true
            break
        }
    } catch {}
}
if(!$ok){throw "Startup not confirmed. Check $Root\startup.log"}
