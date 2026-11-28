@echo off
rem Start Kikinagashi: opens the web page in your browser. Close this window to stop.
chcp 65001 >nul
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo The .venv folder is missing. See README.md, "First-time setup".
  pause
  exit /b 1
)
call ".venv\Scripts\activate.bat"
python -X utf8 -m kikinagashi --web
pause
