@echo off
rem Mide el tren que tengas cargado conduciendolo solo: acelera, rueda y frena (ADR 0015).
rem Da traccion. F8 lo para; si mueves la palanca, el tren es tuyo.
rem   Medir_Tren.bat            mide lo que falte
rem   Medir_Tren.bat --vmax 60  sin pasar de 60 mph
chcp 65001 >nul
title Medir tren (V3)
cd /d "%~dp0"
".venv\Scripts\python.exe" -m autopiloto.herramientas.medir_tren %*
pause
