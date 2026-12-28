@echo off
rem Mete en el ejecutable los programas VU nuevos que se han grabado jugando (para que vaya fluido en zonas nuevas).
set "B=%~dp0ps2-native-recomp\tools\portable\mingit\usr\bin\bash.exe"
if not exist "%B%" set "B=C:\Program Files\Git\bin\bash.exe"
"%B%" "%~dp0analisis\tools\recompilar_vu.sh"
pause
