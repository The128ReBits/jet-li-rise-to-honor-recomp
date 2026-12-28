#!/usr/bin/env bash
# Optimizacion guiada por una partida real (PGO): compila un juego que cuenta por donde pasa, lo hace jugar dos escenas y
# deja las cuentas en ps2-native-recomp/build/pgo/partida.profdata. Las compilaciones siguientes las usan solas (CMakeLists.txt).
# Hace falta repetirlo solo si cambia mucho el motor o el codigo traducido: lo que no cuadre se compila sin cuentas, sin fallar.
# Tarda como compilar todo de cero (unos 20 minutos).
here="$(cd "$(dirname "$0")/../.." && pwd -W 2>/dev/null || pwd)"
source "$here/env.sh"
unset MSYS_NO_PATHCONV
P="$here/ps2-native-recomp" G="$here/ps2-native-recomp/games/rth_pal" B="$here/ps2-native-recomp/build/pgo-gen"
set -e
ROOT="$P"; source "$P/scripts/cxx.sh"; clang=$cxx_bin
cmake -S "$P" -B "$B" -G Ninja -DCMAKE_BUILD_TYPE=Release "-DCMAKE_CXX_COMPILER=$clang" "-DCMAKE_CXX_FLAGS=-mavx2 -ffp-contract=off" \
  "-DPS2_GENERATED=$P/generated/rth_pal" -DPS2_GS_PCSX2=ON -DPS2_GS_PCSX2_VULKAN=ON -DPS2_REQUIRE_SDL2=ON -DPS2_PGO=generate -DPS2_LTO=OFF
ninja -C "$B" ps2run.exe
cp "$P"/build/native-rth_pal/*.dll "$B/"
mkdir -p "$P/build/pgo"; rm -f "$P"/build/pgo/*.profraw
for st in "$G"/pruebas/*_f*.state; do
  LLVM_PROFILE_FILE="$P/build/pgo/$(basename "$st" .state).profraw" bash "$here/analisis/tools/bench.sh" "$B/ps2run.exe" "$st" 400
done
"$(dirname "$clang")/llvm-profdata" merge -o "$P/build/pgo/partida.profdata" "$P"/build/pgo/*.profraw
rm -r "$B" "$P"/build/pgo/*.profraw
echo "Listo: pasa Recompilar.cmd para usarlas"
