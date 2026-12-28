@echo off
rem Pide la ISO de tu disco PAL (SCES-51971), baja las herramientas y compila el juego en esta carpeta.
rem Asks for the ISO of your PAL disc (SCES-51971), downloads the tools and builds the game in this folder.
powershell -NoProfile -ExecutionPolicy Bypass -STA -File "%~dp0analisis\instalador\instalar.ps1" %*
echo.
pause
