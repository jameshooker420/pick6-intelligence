@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (echo Run Start.bat first. & pause & exit /b 1)
schtasks /create /tn "Pick6 Research Daily Refresh" /tr "\"%~dp0Refresh.bat\"" /sc daily /st 07:00 /f
pause
