@echo off
cd /d "%~dp0"

set "PY_CMD="
if exist ".venv\Scripts\python.exe" (
    set "PY_CMD=.venv\Scripts\python.exe"
) else (
    where python >nul 2>nul
    if %errorlevel%==0 (
        set "PY_CMD=python"
    ) else (
        where py >nul 2>nul
        if %errorlevel%==0 (
            set "PY_CMD=py -3"
        )
    )
)

if "%PY_CMD%"=="" (
    echo Python 3.10+ was not found on this computer.
    echo Please install Python from https://www.python.org/downloads/ and try again.
    pause
    exit /b 1
)

if exist ".env" (
    %PY_CMD% database\setup_db.py --if-needed >nul 2>nul
)

set "OPEN_BROWSER=true"
%PY_CMD% run.py
pause
