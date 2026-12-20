@echo off
rem Prueba V3 en la ruta: este programa acelera y V3 frena (ADR 0016). Al acabar, lo comprobado y lo pendiente.
rem Da traccion. F8 lo para; si mueves la palanca, el tren es tuyo. Las puertas son tuyas.
rem   Probar_Tren.bat                 en el juego (pregunta los km)
rem   Probar_Tren.bat --vmax 60       sin pasar de 60 mph
rem   Probar_Tren.bat --ver m3a_mnr   solo la lista, sin juego
chcp 65001 >nul
title Probar tren (V3)
cd /d "%~dp0"
".venv\Scripts\python.exe" -m autopiloto.herramientas.probar_tren %*
pause
