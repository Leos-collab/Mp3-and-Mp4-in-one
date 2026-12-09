@echo off
title NEXUS // Media Suite (MP3, MP4 & Conversor)
cd /d "%~dp0"
python app.py
if %ERRORLEVEL% NEQ 0 (
    echo.
    echo Ocorreu um erro ao executar o aplicativo.
    pause
)
