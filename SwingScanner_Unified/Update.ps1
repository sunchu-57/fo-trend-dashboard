param([Parameter(Mandatory=$true)][string]$Source)
$ErrorActionPreference='Stop'
$task=Get-ScheduledTask -TaskName 'SwingScanner Unified 5017' -ErrorAction SilentlyContinue
$root=$null
if ($task) { $root=($task.Actions | Select-Object -First 1).WorkingDirectory }
if (!$root) {
    $dirs=@(@("$env:LOCALAPPDATA\MorningTrade\SwingScanner_Unified",'C:\Users\DELL\MorningTrade\SwingScanner_Unified') | Where-Object {Test-Path -LiteralPath "$_\SwingScanner.py"})
    if ($dirs.Count -ne 1) {throw 'Unable to identify one existing Unified installation.'}
    $root=$dirs[0]
}
if (!(Test-Path -LiteralPath "$root\SwingScanner.py") -or (Split-Path $root -Leaf) -ne 'SwingScanner_Unified') {throw 'Unexpected scanner folder. No changes made.'}
if ($Source -eq $root) {throw 'Extract the update into a separate folder first.'}
$items=foreach ($line in Get-Content -LiteralPath "$Source\Release.sha256") {
    $sig,$name=$line -split '  ',2
    if ($name -notmatch '^[A-Za-z0-9_.-]+$' -or (Get-FileHash -LiteralPath "$Source\$name" -Algorithm SHA256).Hash -ne $sig) {throw 'Package verification failed. Extract the complete ZIP.'}
    $name
}
$backup=Join-Path $root ('backup-'+(Get-Date -Format yyyyMMddHHmmss))
New-Item -ItemType Directory -Force -Path $backup | Out-Null
foreach ($name in ($items + 'Release.sha256')) {
    if (Test-Path -LiteralPath "$root\$name") {Copy-Item -LiteralPath "$root\$name" -Destination $backup}
    Copy-Item -LiteralPath "$Source\$name" -Destination $root -Force
}
$lap=Test-Path -LiteralPath "$root\laptop.flag"
& ([scriptblock]::Create((Get-Content -LiteralPath "$root\Setup.ps1" -Raw))) -Root $root -Laptop:$lap
