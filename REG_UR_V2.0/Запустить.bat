@echo off
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
    python app\server.py
) else (
    py -3 app\server.py
)
if errorlevel 1 pause
