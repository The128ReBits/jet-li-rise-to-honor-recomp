#!/usr/bin/env bash
# Rebuilds the renderer and the runtime after a change in pcsx2-gs or runtime, then links the game again. The game's code is not translated again.
here="$(cd "$(dirname "$0")/../.." && pwd)"
source "$here/env.sh"
cd "$here/ps2-native-recomp" || exit 1
log="$here/analisis/registros/compilar_rapido.log"
for d in build/renderer-native-* build/runtime-native-*; do
  lib=libps2runtime.a; [[ $d == *renderer* ]] && lib=libps2pcsx2gs.a
  ninja -C "$d" $lib > "$log" 2>&1 || { grep -E "error|FAILED|undefined" "$log" | head -40; exit 1; }
done
rm -f build/native-rth_pal/ps2run.exe
ninja -C build/native-rth_pal ps2run.exe > "$log" 2>&1 || { grep -E "error|FAILED|undefined" "$log" | head -40; exit 1; }
echo "Compilado"
