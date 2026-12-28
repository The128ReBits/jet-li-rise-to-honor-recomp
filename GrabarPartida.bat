@echo off
setlocal
rem ==========================================================================================
rem  GRABAR PARTIDA (como las "peliculas" TAS de Dolphin)
rem ==========================================================================================
rem  Juega normal: se apunta cada boton que pulsas en cada fotograma, en
rem    ps2-native-recomp\games\rth_pal\grabaciones\partida_<fecha>.inputs  (estas no se borran nunca)
rem  Despues VerPartida.cmd (o arrastrando el .inputs encima) la repite EXACTA, sin ventana, y saca
rem  video con sonido, fotos e informe. RepetirEnVentana.bat la repite en la ventana del juego, para verla en directo.
rem  Si el juego se cerro o fallo, la repeticion llega justo hasta ahi.
rem
rem  Para que la repeticion salga identica:
rem   - El ritmo es FIJO (HZ de abajo, 120 por defecto). Si el PC no llega en algun trozo, va un pelin lento, nada mas.
rem   - Empieza desde el encendido de la consola (no cargues partida rapida con F8: la grabacion se para ahi).
rem     Guardar en la tarjeta del juego o con F5 si se puede. F1 panoramico si/no tambien se graba.
rem   - No cambies el programa entre grabar y repetir (si lo recompilo, puede dejar de salir igual).
rem  Todas las mejoras graficas del configurador valen igual (no cambian lo que pasa en el juego).
rem ------------------------------------------------------------------------------------------
if "%HZ%"=="" set HZ=120
set FIJO=1
set GRABAR=1
call "%~dp0Jugar.bat" %*
endlocal
