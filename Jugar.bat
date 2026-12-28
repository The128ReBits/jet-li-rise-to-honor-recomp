@echo off
setlocal
set RAIZ=%~dp0
rem ==========================================================================================
rem  Jet Li: Cuestion de Honor - Definitive Edition (port nativo, uso personal)
rem ==========================================================================================
rem  Las opciones se cambian con Configurador.exe (las guarda en ajustes.ini). Teclas en el juego: F1 menu,
rem  F3 quitar y poner los efectos, F5 guardar rapido, F8 cargar rapido, F9 informe de un fallo, F11 pantalla completa.
rem  Lo que se escriba detras pasa tal cual (Jugar.bat --load-state newest carga la ultima partida rapida).
if not exist "%RAIZ%ajustes.ini" if exist "%RAIZ%Configurador.exe" start "" /wait "%RAIZ%Configurador.exe" --crear
rem lo que ya venga puesto (GrabarPartida.bat, o "set HZ=60" antes de llamar aqui) manda sobre el archivo
if exist "%RAIZ%ajustes.ini" for /f "usebackq eol=# tokens=1* delims==" %%a in ("%RAIZ%ajustes.ini") do if not defined %%a set "%%a=%%b"
rem "auto" en estas = lo que diga CALIDAD
for %%k in (ESCALA ANISOTROPICO TRILINEAL FXAA NITIDEZ MEZCLA) do call :sinauto %%k
if "%CALIDAD%"=="" set CALIDAD=auto
if "%TEXTURAS%"=="" set TEXTURAS=1
if "%EXTRAER%"=="" set EXTRAER=0
if "%HZ%"=="" set HZ=240
if "%PRIORIDAD%"=="" set PRIORIDAD=1
if "%PANTALLA_COMPLETA%"=="" set PANTALLA_COMPLETA=0
if "%PANORAMICO%"=="" set PANORAMICO=1
if "%COLORES_VIVOS%"=="" set COLORES_VIVOS=0
if "%BRILLO%"=="" set BRILLO=54
if "%CONTRASTE%"=="" set CONTRASTE=50
if "%SATURACION%"=="" set SATURACION=58
if "%GRAFICOS%"=="" set GRAFICOS=auto
if "%TARJETA%"=="" set TARJETA=auto
if "%SONIDO%"=="" set SONIDO=60
if "%IDIOMA%"=="" set IDIOMA=es
if "%REGISTRO%"=="" set REGISTRO=0
if "%FIJO%"=="" set FIJO=0
cd /d "%RAIZ%ps2-native-recomp"
set J=games\rth_pal

rem --- la calidad: lo que no este puesto a mano ---
if /i not "%CALIDAD%"=="auto" goto :elegida
for /f %%c in ('powershell -NoProfile -ExecutionPolicy Bypass -File "%RAIZ%analisis\tools\calidad_auto.ps1"') do set CALIDAD=%%c
if /i "%CALIDAD%"=="auto" set CALIDAD=media
:elegida
if /i "%CALIDAD%"=="ultra" call :calidad 6 16 1 1 50 3
if /i "%CALIDAD%"=="alta"  call :calidad 4 16 1 1 50 2
if /i "%CALIDAD%"=="media" call :calidad 3 8 1 1 40 1
if /i "%CALIDAD%"=="baja"  call :calidad 2 2 1 0 0 1
rem una CALIDAD que no existe: la media (solo rellena lo que siga vacio)
call :calidad 3 8 1 1 40 1

set PS2_GS=pcsx2
set PS2_WINDOW_TITLE=Jet Li: Cuestion de Honor
set PS2_SCALE=%ESCALA%
set PS2_VBLANK_HZ=%HZ%
set PS2_EE_SPEED=
set PS2_VBLANK_FIXED=
if not "%FIJO%"=="1" goto :ritmo
set PS2_VBLANK_FIXED=1
set /a PS2_EE_SPEED=%HZ%*2
:ritmo
set PS2_PRIO=
if "%PRIORIDAD%"=="1" set PS2_PRIO=1,1,1
set PS2_GS_API=
if /i "%GRAFICOS%"=="dx12" set PS2_GS_API=d3d12
if /i "%GRAFICOS%"=="dx11" set PS2_GS_API=d3d11
set PS2_GS_BLEND=%MEZCLA%
set PS2_GS_ADAPTER=
if /i not "%TARJETA%"=="auto" set "PS2_GS_ADAPTER=%TARJETA%"
set PS2_AUDIO_MS=%SONIDO%
rem el juego lee tambien el archivo y aplica al momento los efectos, el color, el volumen...
set "PS2_SETTINGS_FILE=%RAIZ%ajustes.ini"
rem donde guarda el juego su camara: de ahi salen las distancias para la iluminacion y los efectos
set PS2_POST_CAMERA=2F1AD0
set PS2_AUDIO_BLOCK=512
set PS2_TEXTURES=%J%\texturas
set PS2_TEXTURES_LOAD=%TEXTURAS%
set PS2_TEXTURES_DUMP=%EXTRAER%
if not exist %J%\texturas mkdir %J%\texturas

rem imagen base: el juego dibuja por campos; "bob" + desplazamientos reales = nitido y sin temblor
set FIX=deinterlace=4,PCRTCOffsets=1,anisotropy=%ANISOTROPICO%,trilinearFiltering=%TRILINEAL%,fxaa=%FXAA%
if not "%NITIDEZ%"=="0" set FIX=%FIX%,cas=1,casSharpness=%NITIDEZ%
if "%COLORES_VIVOS%"=="1" set FIX=%FIX%,shadeBoost=1,brightness=%BRILLO%,contrast=%CONTRASTE%,saturation=%SATURACION%
set PS2_GS_FIXES=%FIX%

set EXTRA=--widescreen-patches %J%\panoramico.txt
if "%PANORAMICO%"=="1" set EXTRA=--widescreen %EXTRA%
if "%PANTALLA_COMPLETA%"=="1" set EXTRA=%EXTRA% --fullscreen

rem --- registros: se guardan los de las 10 ultimas partidas ---
for /f %%t in ('powershell -NoProfile -Command "$d='%J%\logs'; New-Item -ItemType Directory -Force $d | Out-Null; foreach ($k in 'frames_*.txt','config_*.txt') { Get-ChildItem $d -Filter $k | Sort-Object Name -Descending | Select-Object -Skip 9 | Remove-Item }; Get-Date -Format yyyy-MM-dd_HH-mm-ss"') do set STAMP=%%t
set PS2_FRAME_LOG=%J%\logs\frames_%STAMP%.txt
set PS2_HITCH_LOG=40
if not "%REGISTRO%"=="1" goto :sinregistro
set PS2_PRESENT_LOG=1
set PS2_EE_LIVE_VERBOSE=1
set PS2_VBLANK_LOG=1
set PS2_QUEUE_STATS=1
set PS2_WAIT_STATS=1
:sinregistro
rem GRABAR=1 (GrabarPartida.bat): los botones van a grabaciones\partida_<fecha>.inputs, que no se borran nunca
if not "%GRABAR%"=="1" goto :singrabar
if not exist %J%\grabaciones mkdir %J%\grabaciones
set EXTRA=%EXTRA% --record %J%\grabaciones\partida_%STAMP%.inputs
:singrabar

> %J%\logs\config_%STAMP%.txt (
  echo partida %STAMP%
  echo CALIDAD=%CALIDAD% TEXTURAS=%TEXTURAS% EXTRAER=%EXTRAER% HZ=%HZ% FIJO=%FIJO% PRIORIDAD=%PRIORIDAD% GRAFICOS=%GRAFICOS% GRABAR=%GRABAR% ESCALA=%ESCALA% PANORAMICO=%PANORAMICO% ANISOTROPICO=%ANISOTROPICO% TRILINEAL=%TRILINEAL%
  echo FXAA=%FXAA% NITIDEZ=%NITIDEZ% MEZCLA=%MEZCLA% COLORES_VIVOS=%COLORES_VIVOS% SONIDO=%SONIDO% IDIOMA=%IDIOMA% REGISTRO=%REGISTRO%
  if exist "%RAIZ%ajustes.ini" type "%RAIZ%ajustes.ini"
  echo PS2_GS_FIXES=%PS2_GS_FIXES%
  echo argumentos: %EXTRA% %*
)
echo Jet Li: Cuestion de Honor  -  calidad %CALIDAD%, texturas HD=%TEXTURAS%, hasta %HZ% fps, escala x%ESCALA%
build\native-rth_pal\ps2run.exe --disc %J%\disc.iso --window --game-dir %J% --memcard %J%\rth_pal.ps2 --language %IDIOMA% %EXTRA% %*
set CODE=%ERRORLEVEL%
if "%CODE%"=="0" goto :eof
echo.
echo El juego se ha cerrado con un error (codigo %CODE%). Los registros estan en:
echo   %CD%\%J%\logs
pause
goto :eof

:calidad
if "%ESCALA%"=="" set ESCALA=%1
if "%ANISOTROPICO%"=="" set ANISOTROPICO=%2
if "%TRILINEAL%"=="" set TRILINEAL=%3
if "%FXAA%"=="" set FXAA=%4
if "%NITIDEZ%"=="" set NITIDEZ=%5
if "%MEZCLA%"=="" set MEZCLA=%6
goto :eof

:sinauto
call set VALOR=%%%1%%
if /i "%VALOR%"=="auto" set %1=
goto :eof
