@echo off
title Adaptive Systolic Array - Web Lab Interface
cd /d "%~dp0"

echo ======================================================================
echo   STARTING ADAPTIVE SYSTOLIC ARRAY LOCAL WEB LAB
echo ======================================================================
echo.
echo Starting local web server at: http://localhost:8080/
echo Launching your default web browser...
echo.
echo NOTE: Keep this window open while using the web lab.
echo ======================================================================
echo.

powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0serve.ps1" -Port 8080

if errorlevel 1 (
    echo.
    echo If the server could not start automatically, you can open:
    echo file:///%~dp0index.html
    echo.
)
pause
