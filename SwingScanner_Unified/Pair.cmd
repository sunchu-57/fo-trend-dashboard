@echo off
setlocal
cd /d "%~dp0"
powershell.exe -NoProfile -Command "$ErrorActionPreference='Stop'; & ([scriptblock]::Create((Get-Content -LiteralPath '.\Pair.ps1' -Raw))) -Source (Get-Location).Path"
pause
