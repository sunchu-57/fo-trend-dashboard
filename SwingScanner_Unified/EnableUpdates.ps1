param([string]$Source)
$ErrorActionPreference='Stop'
$root=Join-Path $env:LOCALAPPDATA 'MorningTrade\SwingScanner_Unified'
$task=Get-ScheduledTask -TaskName 'SwingScanner Unified 5017' -ErrorAction SilentlyContinue
if($task -and $task.Actions[0].WorkingDirectory){$root=$task.Actions[0].WorkingDirectory}
if (!(Test-Path -LiteralPath "$root\SwingScanner.py")) {throw 'Existing Unified installation required.'}
& ([scriptblock]::Create((Get-Content -LiteralPath "$Source\Update.ps1" -Raw))) -Source $Source -Destination $root
$action=New-ScheduledTaskAction -Execute "$root\.venv\Scripts\pythonw.exe" -Argument ('"{0}\auto_update.py"' -f $root) -WorkingDirectory $root
$user=[Security.Principal.WindowsIdentity]::GetCurrent().Name
$who=New-ScheduledTaskPrincipal -UserId $user -LogonType Interactive -RunLevel Limited
$triggers=@((New-ScheduledTaskTrigger -Daily -At '07:30'),(New-ScheduledTaskTrigger -Daily -At '17:30'),(New-ScheduledTaskTrigger -AtLogOn -User $user))
$settings=New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -MultipleInstances IgnoreNew -ExecutionTimeLimit (New-TimeSpan -Minutes 20)
Register-ScheduledTask -TaskName 'SwingScanner Updates 5017' -Action $action -Trigger $triggers -Settings $settings -Principal $who -Force | Out-Null
Write-Host 'Automatic updates enabled.' -ForegroundColor Green
