@echo off
cd /d "%~dp0"
if exist ".venv\Scripts\pythonw.exe" (
  start "" ".venv\Scripts\pythonw.exe" main.py
  exit /b
)
if exist ".venv\bin\pythonw.exe" (
  start "" ".venv\bin\pythonw.exe" main.py
  exit /b
)
where pythonw.exe >nul 2>nul
if not errorlevel 1 (
  start "" pythonw.exe main.py
  exit /b
)
where pyw.exe >nul 2>nul
if not errorlevel 1 (
  start "" pyw.exe -3 main.py
  exit /b
)
echo Could not find pythonw.exe or pyw.exe. Install Python for Windows, then launch with pyw -3 main.py.
pause
