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
ensena() { if [ -n "$JETLI_TODO" ]; then cat; else grep -E "$1"; fi || true; }
mkdir -p games/rth_pal/vu1 games/rth_pal/vu0
# los que ya se conocen se montan con trozos del ejecutable del disco: sin ellos el juego los interpreta y va a menos de 10 fps
[ -f games/rth_pal/disc/SCES_519.71 ] || python scripts/disc.py extract games/rth_pal/disc.iso games/rth_pal/disc SCES_519.71 > /dev/null
python "$here/analisis/tools/programas_vu.py" montar games/rth_pal "$here/analisis/instalador/recetas_vu.json" || exit 1
echo "Programas VU grabados: $(ls games/rth_pal/vu1 games/rth_pal/vu0 | grep -c '\.bin$')"
if [ -n "$JETLI_TODO" ]; then
  # port.sh guarda la cuenta de ninja en sus registros: se saca de ahi cada 2 s para que la barra del instalador se mueva
  marca="$reg/.empieza"; : > "$marca"
  ( while sleep 2; do
      f=$(ls -t build/*/ninja.log 2> /dev/null | head -1)
      [ -n "$f" ] && [ "$f" -nt "$marca" ] && grep -oE '^\[[0-9]+/[0-9]+\]' "$f" | tail -1
    done ) &
  cuenta=$!
  trap 'kill $cuenta 2> /dev/null' EXIT
fi
bash scripts/port.sh rth_pal games/rth_pal/disc.iso --native-only --no-explore 2>&1 | tee "$reg/port_ultimo.log" | ensena '^==|VU programs|error|Play it|new graphics' || exit 1
# sin los graficos nuevos no hay resolucion alta, ni texturas HD ni efectos: eso no es una instalacion buena
if grep -q 'new graphics could not be built' "$reg/port_ultimo.log"; then
  echo "Los graficos nuevos no han compilado:"; cat build/renderer-native-*/failed.log 2> /dev/null | grep -E 'error|FAILED' | cut -c1-300 | head -n 20; exit 1
fi
# port.sh acaba de reescribir el codigo traducido: se vuelven a meter los parches (mas de 50 fps y calculo vectorial) y se enlaza otra vez
python "$here/analisis/tools/parche_fps.py" . && python "$here/analisis/tools/parche_vu0.py" . || { echo "Parche de fps: fallo"; exit 1; }
if ninja ${PS2_JOBS:+-j$PS2_JOBS} -C build/native-rth_pal ps2run.exe 2>&1 | tee "$reg/compilar_ultimo.log" | ensena .; [ "${PIPESTATUS[0]}" = 0 ]; then
  echo "Parche de fps: listo"
else
  echo "Parche de fps: fallo (mira analisis/registros/compilar_ultimo.log)"; tail -n 20 "$reg/compilar_ultimo.log"; exit 1
fi
