# Pone el compilador en PATH: el que baja el instalador (ps2-native-recomp/tools/portable) o, si no esta, el de winget
P="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)/ps2-native-recomp/tools/portable"
if [ -f "$P/llvm-mingw/bin/clang++.exe" ]; then
  export PATH="$P/llvm-mingw/bin:$P/cmake/bin:$P/ninja:$P/python:$P/mingit/usr/bin:$P/busybox:$PATH"
elif command -v cygpath > /dev/null; then
  P="$(cygpath -u "$LOCALAPPDATA")/Microsoft/WinGet/Packages"
  for d in "$P"/MartinStorsjo.LLVM-MinGW.UCRT_*/*/bin "$P"/Kitware.CMake_*/*/bin "$P"/Ninja-build.Ninja_* "$P"/Ccache.Ccache_*/*; do [ ! -d "$d" ] || PATH="$d:$PATH"; done
  export PATH
fi
export MSYS_NO_PATHCONV=1
