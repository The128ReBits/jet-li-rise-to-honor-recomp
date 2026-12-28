@echo off
rem Repite la ultima partida jugada (o la que arrastres encima) sin ventana y saca:
rem   video.mp4 con sonido, fotos cada 5 segundos, fotos de los bajones de fps e informe.txt con los fps.
rem Queda en ps2-native-recomp\games\rth_pal\partidas\<nombre de la partida>\
python "%~dp0analisis\tools\ver_partida.py" %*
if exist "%~dp0ps2-native-recomp\games\rth_pal\partidas" explorer "%~dp0ps2-native-recomp\games\rth_pal\partidas"
pause
