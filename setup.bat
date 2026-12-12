@echo off
REM Chuyen ve thu muc chua script.
cd /d "%~dp0"
REM Tao moi truong Python rieng neu chua co.
if not exist .venv\Scripts\python.exe py -3.13 -m venv .venv
if errorlevel 1 exit /b 1
REM Cai cac thu vien du an.
.venv\Scripts\python.exe -m pip install --no-cache-dir -r requirements.txt
if errorlevel 1 exit /b 1
REM Chi provision Oracle khi chua co cau hinh cuc bo.
if not exist .local.json .venv\Scripts\python.exe provision.py
if errorlevel 1 exit /b 1
echo Setup complete. See login.txt.
pause
