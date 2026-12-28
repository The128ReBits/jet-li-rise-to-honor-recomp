#!/usr/bin/env bash
# Mide la velocidad del juego sin ventana, desde un estado guardado, con los mismos hilos que al jugar.
#   bash analisis/tools/bench.sh [ps2run.exe] [estado] [fotogramas] [VAR=valor ...]
# Sin nada: el juego normal, el callejon (games/rth_pal/pruebas/callejon_f4500.state) y 900 fotogramas.
# Saca los fps y los ms de CPU por fotograma del hilo del juego, que es el que manda; la primera cifra (arranque) no cuenta.
here="$(cd "$(dirname "$0")/../.." && pwd -W 2>/dev/null || pwd)"
G="$here/ps2-native-recomp/games/rth_pal"
# el nombre del estado acaba en _f<fotograma>, para saber donde parar
exe=${1:-$here/ps2-native-recomp/build/native-rth_pal/ps2run.exe} st=${2:-$G/pruebas/callejon_f4500.state} n=${3:-900}
shift $(( $# < 3 ? $# : 3 ))
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
end=${st##*_f}; end=$(( ${end%.state} + n ))
cd "$G" || exit 1
env PS2_GS=pcsx2 PS2_THREADS=1 PS2_VBLANK_HZ=240 PS2_VBLANK_FIXED=1 PS2_EE_SPEED=480 PS2_WAIT_STATS=1 "$@" "$exe" disc/SCES_519.71 --disc disc.iso \
  --game-dir . --language es --memcard "$(cygpath -m "$tmp")/tarjeta.ps2" --load-state "$st" --frames "$end" > "$tmp/log" 2>&1 < /dev/null || { tail -5 "$tmp/log"; exit 1; }
awk '/\[wait-stats\] f[0-9]+/ { if (k++) { f += $3; m++ } } /emulation thread: .* of its own CPU/ { if (j++) { for (i = 1; i <= NF; i++) if ($i == "thread:") c += $(i + 1) } }
  END { if (m) printf "%.0f fps, %.2f ms de CPU por fotograma en el hilo del juego (%d medidas)\n", f / m, c / m, m; else print "demasiado corto para medir" }' "$tmp/log"
