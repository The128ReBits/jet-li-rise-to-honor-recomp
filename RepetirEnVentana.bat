@echo off
rem Repite en la ventana del juego la ultima partida grabada con GrabarPartida.bat (o el .inputs que arrastres encima),
rem con los graficos del configurador. Los botones los pone la grabacion: no toques nada. Al acabar se cierra sola.
rem VerPartida.cmd hace lo mismo sin ventana y saca video, fotos e informe.
python "%~dp0analisis\tools\ver_partida.py" --ventana %*
if errorlevel 1 pause
