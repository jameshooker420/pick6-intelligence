@echo off
cd /d "%~dp0"
where py >nul 2>&1 || (echo Install Python from https://www.python.org/downloads/windows/ then retry. & pause & exit /b 1)
if not exist .venv\Scripts\python.exe py -3 -m venv .venv
if errorlevel 1 goto fail
if not exist .ready_v18 (
 .venv\Scripts\python.exe -m pip install -r requirements.txt
 if errorlevel 1 goto fail
 echo ready>.ready_v18
)
.venv\Scripts\python.exe -m streamlit run app.py --server.address 127.0.0.1
pause
exit /b
:fail
echo Setup failed. Check internet and Python installation.
pause
