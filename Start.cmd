@echo off
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" goto run
py -3.12 -m venv .venv 2>nul
if exist ".venv\Scripts\python.exe" goto install
if exist "%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe" (
 "%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe" -m venv .venv
) else (
 python -m venv .venv
)
:install
if not exist ".venv\Scripts\python.exe" goto fail
:run
.venv\Scripts\python.exe -m pip install -q -r requirements.txt || goto fail
.venv\Scripts\python.exe -X utf8 server.py
if errorlevel 1 goto fail
exit /b 0
:fail
echo Setup failed. Check Python 3.12, Internet access and port 5000.
pause
exit /b 1
