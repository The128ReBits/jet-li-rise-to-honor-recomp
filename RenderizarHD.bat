@echo off
setlocal
chcp 65001 >nul
title Jet Li - Texturas HD
rem Hace el pack de texturas HD entero (analisis\tools\renderizar_hd.py). Solo para uso propio: son dibujos del juego.
rem vigilar_render.py lo vuelve a lanzar si se cuelga; lo que va haciendo se ve en analisis\registros\render_hd.log
rem   RenderizarHD.bat --lista          solo ensena la receta de cada textura y el tiempo, sin renderizar
rem   RenderizarHD.bat --solo-rapidas   solo la primera pasada, sin Qwen
set T=%~dp0ps2-native-recomp\games\rth_pal\texturas\SCES-51971
if not exist "%T%\disco.json" (
  echo Primero saco las texturas del disco...
  python "%~dp0analisis\tools\extraer_texturas.py"
)
if not exist "%T%\disco.json" (
  echo No se han podido sacar las texturas.
  pause
  exit /b 1
)
echo ==============================================================
echo   TEXTURAS HD DE JET LI
echo   1. Pasada rapida de todas. Al acabar ya puedes jugar con ellas.
echo   2. Qwen rehace la gente primero, y luego el resto.
echo   Puedes cerrar la ventana cuando quieras: al volver, sigue.
echo   No abras a la vez otro render ni un juego en 4K.
echo ==============================================================
python "%~dp0analisis\tools\vigilar_render.py" "%T%" %*
pause
