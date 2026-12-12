@echo off
REM Gioi han thay doi bien moi truong trong batch.
setlocal
REM Chuyen ve thu muc du an.
cd /d "%~dp0"
REM Kiem tra Python cua du an.
if not exist ".venv\Scripts\python.exe" (
 echo [ERROR] Project Python environment is missing. Run setup.bat first.
 pause
 exit /b 1
)
REM Kiem tra cau hinh da khoi tao.
if not exist ".local.json" (
 echo [ERROR] Project configuration is missing. Run setup.bat first.
 pause
 exit /b 1
)
REM Chay launcher kiem tra Oracle va web server.
".venv\Scripts\python.exe" launcher.py
REM Neu launcher that bai, hien vi tri startup.log.
if errorlevel 1 (
 echo.
 echo Startup failed. See docs\startup.log.
 pause
 exit /b 1
)
exit /b 0
