@echo off
REM Chuyen ve thu muc du an.
cd /d "%~dp0"
REM Goi script thuc nghiem Oracle cuc bo.
.venv\Scripts\python.exe demo.py
REM Giu cua so de doc ket qua.
pause
