@echo off
rem Autopiloto V3 en la pantalla de 1080p: panel entero y consola minimizada.
rem   iniciar_v3.bat          V3 manda el freno (F8 suelta; otra F8, vuelve a mandar)
rem   iniciar_v3.bat mirar    solo mira
set "MODO=%~1"
if "%MODO%"=="" set "MODO=mandar"
start "" conhost.exe powershell.exe -NoExit -NoProfile -ExecutionPolicy Bypass -File "%~dp0herramientas\iniciar_v3.ps1" -Modo %MODO%