@echo off
REM ============================================================
REM  AutoPost Studio - Smart launcher (Windows)
REM  - installs only what's missing (fast on repeat runs)
REM  - waits for the server to be READY before opening browser
REM ============================================================
setlocal enabledelayedexpansion
cd /d "%~dp0"
title AutoPost Studio Launcher

where python >nul 2>nul
if errorlevel 1 (
    echo [ERROR] Python nahi mila. https://www.python.org/downloads/ se
    echo Python 3.11+ install karein aur pehli screen par
    echo "Add Python to PATH" ZAROOR tick karein.
    pause & exit /b 1
)
where node >nul 2>nul
if errorlevel 1 (
    echo [ERROR] Node.js nahi mila. https://nodejs.org se LTS install karein.
    pause & exit /b 1
)

echo [1/5] Environment file...
python scripts\setup_env.py
if errorlevel 1 ( pause & exit /b 1 )

echo [2/5] Backend setup...
if not exist backend\venv (
    echo   venv bana rahe hain - pehli baar...
    python -m venv backend\venv
)
REM Marker file: agar dependencies pehle install ho chuki hain to skip
if not exist backend\venv\.deps_ok (
    echo   Backend packages install ho rahe hain - pehli baar 1-3 minute...
    call backend\venv\Scripts\pip install -q -r backend\requirements.txt
    if errorlevel 1 (
        echo [ERROR] Backend install fail. Internet check karein.
        pause & exit /b 1
    )
    echo ok > backend\venv\.deps_ok
) else (
    echo   Backend packages pehle se ready - skip.
)

echo [3/5] Backend server start...
start "AutoPost Backend - band mat karein" cmd /k "cd /d "%~dp0backend" && venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8000"

echo [4/5] Dashboard setup...
cd frontend
if not exist node_modules (
    echo   Dashboard packages install ho rahe hain - pehli baar 2-3 minute...
    call npm install --silent
    if errorlevel 1 (
        echo [ERROR] npm install fail. Internet check karein.
        pause & exit /b 1
    )
) else (
    echo   Dashboard packages pehle se ready - skip.
)
if not exist .env copy .env.example .env >nul

echo [5/5] Dashboard start ho raha hai...
start "AutoPost Dashboard - band mat karein" cmd /k "cd /d "%~dp0frontend" && npm run dev"

echo.
echo   Server tayyar hone ka intezar... (browser khud khulega)
REM Poll the dashboard port; open browser only once it responds.
set /a tries=0
:waitloop
set /a tries+=1
powershell -NoProfile -Command "try{(New-Object Net.Sockets.TcpClient).Connect('127.0.0.1',5173);exit 0}catch{exit 1}" >nul 2>nul
if not errorlevel 1 goto ready
if !tries! geq 60 (
    echo   Server abhi tak tayyar nahi. Windows dekhein ya thori der baad
    echo   khud http://localhost:5173 kholein.
    goto done
)
timeout /t 2 /nobreak >nul
goto waitloop

:ready
echo   Ready! Browser khul raha hai.
start "" http://localhost:5173

:done
echo.
echo   Do windows khuli rahengi (Backend + Dashboard) - band mat karein.
echo   Is launcher window ko band kar sakte hain.
echo.
pause
