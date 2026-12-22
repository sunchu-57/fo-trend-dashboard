@echo off
setlocal
cd /d "%~dp0"
powershell.exe -NoProfile -Command "$ErrorActionPreference='Stop'; $root=Join-Path $env:LOCALAPPDATA 'MorningTrade\SwingScanner_Unified'; New-Item -ItemType Directory -Force -Path $root | Out-Null; foreach($line in Get-Content -LiteralPath '.\Release.sha256'){ $hash,$name=$line -split '  ',2; if($name -notmatch '^[A-Za-z0-9_. -]+$' -or (Get-FileHash -LiteralPath $name -Algorithm SHA256).Hash -ne $hash){throw 'Incomplete package. Extract all files first.'}; if((Get-Location).Path -ne $root){Copy-Item -LiteralPath $name -Destination $root -Force} }; Copy-Item -LiteralPath '.\Release.sha256' -Destination $root -Force -ErrorAction SilentlyContinue; & ([scriptblock]::Create((Get-Content -LiteralPath (Join-Path $root 'Setup.ps1') -Raw))) -Root $root -Laptop"
if errorlevel 1 pause
