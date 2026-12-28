#!/usr/bin/env bash
# Compiles the vector unit programs that playing in a window recorded into games/rth_pal/vu1 and vu0, and rebuilds the game.
here="$(cd "$(dirname "$0")/../.." && pwd)"
source "$here/env.sh"
unset MSYS_NO_PATHCONV
mkdir -p "$here/analisis/registros"
cd "$here/ps2-native-recomp" || exit 1
echo "Programas VU grabados: $(ls games/rth_pal/vu1 games/rth_pal/vu0 | grep -c '\.bin$')"
bash scripts/port.sh rth_pal games/rth_pal/disc.iso --native-only --no-explore 2>&1 | tee "$here/analisis/registros/port_ultimo.log" | grep -E '^==|VU programs|error|Play it'
# Mas de 50 fps (HZ en Ajustes.bat): port.sh acaba de reescribir el codigo traducido; se vuelve a meter el parche del tiempo y se enlaza otra vez
{ [ ! -f "$here/analisis/tools/parche_hz.py" ] || python "$here/analisis/tools/parche_hz.py" .; } && { [ ! -f "$here/analisis/tools/parche_pasos.py" ] || python "$here/analisis/tools/parche_pasos.py" .; } && { [ ! -f "$here/analisis/tools/parche_gif.py" ] || python "$here/analisis/tools/parche_gif.py" .; } && python "$here/analisis/tools/parche_vu0.py" . && ninja -C build/native-rth_pal ps2run.exe > "$here/analisis/registros/compilar_ultimo.log" 2>&1 && echo "Parche de fps: listo" || { echo "Parche de fps: fallo (mira analisis/registros/compilar_ultimo.log)"; tail -n 20 "$here/analisis/registros/compilar_ultimo.log"; }
