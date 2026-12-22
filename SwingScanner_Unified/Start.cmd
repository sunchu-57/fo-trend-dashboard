@echo off
cd /d "%~dp0"
if exist .venv\Scripts\python.exe goto install
where py >nul 2>&1
if errorlevel 1 (python -m venv .venv) else (py -3 -m venv .venv)
if errorlevel 1 goto problem
:install
.venv\Scripts\python.exe -c "import SwingScanner" >nul 2>&1
if not errorlevel 1 goto run
.venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 goto problem
:run
.venv\Scripts\python.exe -u SwingScanner.py %1
if not errorlevel 1 exit /b 0
:problem
echo Check Python 3.11-3.13, Internet and port 5017.
exit /b 1
