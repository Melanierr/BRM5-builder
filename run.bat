@echo off
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" main.py
) else if exist ".venv\bin\python.exe" (
  ".venv\bin\python.exe" main.py
) else (
  python main.py
)
if errorlevel 1 (
  echo.
  echo The app stopped with an error. Copy the traceback above for troubleshooting.
  pause
)
