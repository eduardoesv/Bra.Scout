@echo off
title BraScout — Scouting & Analytics
cd /d "%~dp0"
echo Iniciando BraScout em http://127.0.0.1:8050 ...
start "" http://127.0.0.1:8050
.\venv\Scripts\python.exe app.py
pause
