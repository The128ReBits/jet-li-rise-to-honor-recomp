#!/usr/bin/env bash
# Traduce y compila el juego, con los programas de las unidades vectoriales que se hayan grabado jugando (games/rth_pal/vu1 y vu0).
# JETLI_TODO=1 (el instalador) ensena todo lo que dice la compilacion.
set -o pipefail
here="$(cd "$(dirname "$0")/../.." && pwd)"
source "$here/env.sh"
unset MSYS_NO_PATHCONV
reg="$here/analisis/registros"
mkdir -p "$reg"
cd "$here/ps2-native-recomp" || exit 1
filtro='^==|VU programs|error|Play it'
[ -z "$JETLI_TODO" ] || filtro=''
mkdir -p games/rth_pal/vu1 games/rth_pal/vu0
echo "Programas VU grabados: $(ls games/rth_pal/vu1 games/rth_pal/vu0 | grep -c '\.bin$')"
bash scripts/port.sh rth_pal games/rth_pal/disc.iso --native-only --no-explore 2>&1 | tee "$reg/port_ultimo.log" | grep -E "$filtro" || exit 1
# port.sh acaba de reescribir el codigo traducido: se vuelven a meter los parches (mas de 50 fps y calculo vectorial) y se enlaza otra vez
python "$here/analisis/tools/parche_fps.py" . && python "$here/analisis/tools/parche_vu0.py" . || { echo "Parche de fps: fallo"; exit 1; }
if ninja ${PS2_JOBS:+-j$PS2_JOBS} -C build/native-rth_pal ps2run.exe 2>&1 | tee "$reg/compilar_ultimo.log" | grep -E "${filtro:-.}"; [ "${PIPESTATUS[0]}" = 0 ]; then
  echo "Parche de fps: listo"
else
  echo "Parche de fps: fallo (mira analisis/registros/compilar_ultimo.log)"; tail -n 20 "$reg/compilar_ultimo.log"; exit 1
fi
