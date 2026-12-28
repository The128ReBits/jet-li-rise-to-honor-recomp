# Herramientas instaladas con winget (sesiones abiertas antes de instalarlas no las ven en PATH)
P="$(cygpath -u "$LOCALAPPDATA")/Microsoft/WinGet/Packages"
export PATH="$P/MartinStorsjo.LLVM-MinGW.UCRT_Microsoft.Winget.Source_8wekyb3d8bbwe/llvm-mingw-20261215-ucrt-x86_64/bin:$P/Kitware.CMake_Microsoft.Winget.Source_8wekyb3d8bbwe/cmake-4.4.4-windows-x86_64/bin:$P/Ninja-build.Ninja_Microsoft.Winget.Source_8wekyb3d8bbwe:$P/Ccache.Ccache_Microsoft.Winget.Source_8wekyb3d8bbwe/ccache-4.14.4-windows-x86_64:$PATH"
export MSYS_NO_PATHCONV=1
