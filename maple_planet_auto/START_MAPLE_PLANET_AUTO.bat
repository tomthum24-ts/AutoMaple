@echo off
title MAPLE PLANET AUTO
cd /d "%~dp0"

echo =========================================================
echo   MAPLE PLANET AUTO - KHOI DONG HE THONG
echo =========================================================

taskkill /f /im python.exe /im pythonw.exe >nul 2>nul
ping 127.0.0.1 -n 2 >nul

set "PY=C:\Program Files\Python312\python.exe"
set "PYW=C:\Program Files\Python312\pythonw.exe"
if not exist "%PY%" (
    set "PY=python"
    set "PYW=pythonw"
)

echo [1/2] Dang khoi dong Server AI...
start /min "MAPLE_PLANET_SERVER" "%PY%" maple_planet_server.py

echo [2/2] Dang doi Server khoi dong...
ping 127.0.0.1 -n 3 >nul

explorer "http://127.0.0.1:8668"

echo =========================================================
echo   [OK] DA KHOI DONG XONG!
echo   Phim F1 = BAT / TAT AUTO (Chay / Dung)
echo   Phim F2 = DUNG KHAN CAP
echo =========================================================
pause
