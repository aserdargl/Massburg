@echo off
setlocal
cd /d "%~dp0"

if not exist "env\Scripts\python.exe" (
    echo Virtual environment not found. Creating env...
    py -3 -m venv env
    if errorlevel 1 exit /b 1
)

"env\Scripts\python.exe" -c "import PyQt6" >nul 2>nul
if errorlevel 1 (
    echo Installing required packages...
    "env\Scripts\python.exe" -m pip install -r requirements.txt
    if errorlevel 1 exit /b 1
)

"env\Scripts\python.exe" main.py
