@echo off
title Claude Limit Closer
cd /d "%~dp0"

set PYCMD=
where py >nul 2>&1
if not errorlevel 1 set PYCMD=py
if not defined PYCMD (
    where python >nul 2>&1
    if not errorlevel 1 set PYCMD=python
)
if not defined PYCMD (
    echo Python was not found. Install Python from python.org, then run this file again.
    pause
    exit /b 1
)

%PYCMD% launcher.py
echo.
echo Finished. You can close this window.
pause
