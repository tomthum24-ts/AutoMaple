@echo off
chcp 65001 >nul
set "ROOT=%~dp0"
set "EXE=%ROOT%AutoGame\bin\Debug\net8.0-windows\AutoGame.exe"

if not exist "%EXE%" (
    echo [!] Chua co file exe, dang build du an...
    dotnet build "%ROOT%AutoGame\AutoGame.csproj"
)

if exist "%EXE%" (
    echo [OK] Dang khoi dong AutoGame.exe voi quyen Administrator...
    powershell -NoProfile -ExecutionPolicy Bypass -Command "Start-Process -FilePath '%EXE%' -WorkingDirectory '%ROOT%AutoGame\bin\Debug\net8.0-windows' -Verb RunAs"
) else (
    echo [LOI] Khong tim thay AutoGame.exe!
    pause
)
