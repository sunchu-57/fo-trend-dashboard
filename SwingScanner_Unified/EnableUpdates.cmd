@echo off
setlocal
cd /d "%~dp0"
powershell.exe -NoProfile -Command "$ErrorActionPreference='Stop'; & ([scriptblock]::Create((Get-Content -LiteralPath '.\EnableUpdates.ps1' -Raw))) -Source (Get-Location).Path"
if errorlevel 1 pause
