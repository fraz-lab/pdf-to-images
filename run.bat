@echo off
cd /d "%~dp0"
if not exist "venv\Scripts\python.exe" (
  echo Creating virtual environment...
  python -m venv venv
  if errorlevel 1 (
    echo Python not found. Install from https://www.python.org/downloads/
  pause
    exit /b 1
  )
)
call venv\Scripts\activate.bat
pip install -r requirements.txt -q
echo.
echo Starting server at http://127.0.0.1:8000
echo Press Ctrl+C to stop.
python app.py
pause
