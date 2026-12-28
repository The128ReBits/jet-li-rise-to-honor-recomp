<p align="center"><img src="docs/capturas/portada.jpg" alt="Rise to Honor / Jet Li: Cuestión de Honor - PC port" width="100%"></p>

<p align="center">
<img src="https://img.shields.io/badge/status-pre--alpha-c4331e" alt="status: pre-alpha">
<img src="https://img.shields.io/badge/Windows-10%20%7C%2011-2b6cb0" alt="Windows 10 and 11">
<img src="https://img.shields.io/badge/DirectX-11%20%7C%2012-444" alt="DirectX 11 and 12">
<img src="https://img.shields.io/badge/license-GPL--3.0-3a7d44" alt="GPL-3.0">
</p>

<p align="center"><b><a href="#english">English</a> · <a href="#español">Español</a></b></p>

<p align="center">Made by <b>The128ReBits</b> ·
<a href="https://www.youtube.com/@The128ReBits">YouTube</a> ·
<a href="https://www.moddb.com/members/the128rebits">ModDB</a> ·
<a href="https://ko-fi.com/the128rebits">Ko-fi</a> ·
<a href="https://www.patreon.com/The128ReBits">Patreon</a></p>

## English

A native Windows port of the PS2 game **Rise to Honor** (*Jet Li: Cuestión de Honor* in Spain), made by **static recompilation**: the game's own
code is translated to C++ and compiled for your PC, with a new layer of light and picture effects on top.

> **There is no game here.** No disc image, no translated game code, no textures, no built program. You need your own PAL disc (SCES-51971).
> Unofficial fan project, not connected with Sony or Jet Li.

![Alley: PS2 on the left, PC on the right](docs/capturas/callejon.jpg)
![Restaurant: PS2 on the left, PC on the right](docs/capturas/restaurante.jpg)
![Characters: PS2 on the left, PC on the right](docs/capturas/personajes.jpg)
![Face: PS2 on the left, PC on the right](docs/capturas/cara.jpg)

*Left: the original PS2 picture, 640×512 with nothing on. Right: this port with new lighting and my own HD texture pack, which is not in this repository.*

### Install

1. Download `Instalar-Rise-to-Honor-PC.exe` from [Releases](https://github.com/The128ReBits/jet-li-rise-to-honor-recomp/releases) and open it.
2. Choose the ISO of your own European PAL disc (SCES-51971) and a folder.
3. Wait: the game is translated and compiled on your PC. It downloads about 300 MB of tools.

You need 64-bit Windows 10 or 11, a processor with AVX2 and 4 GB free to install (it ends up using about 1.3 GB, plus the ISO if that is on another drive). No administrator rights; to uninstall, delete the folder.
The program is not signed, so Windows may warn about it. If you prefer plain scripts, download the zip instead, unpack it and open `INSTALAR.bat`.

### What it adds

| | |
|---|---|
| **Picture** | High internal resolution (4K and up), 16:9 without stretching, 16x anisotropic filtering, edge smoothing, sharpening |
| **Speed** | Up to 240 fps instead of 50, with the game still running at its right speed |
| **Light** | Ambient occlusion, soft shadows, wet floor reflections, glow, light shafts, fog, rim light, relief and gloss, skin |
| **Film** | ACES tones, depth of field, grain, vignette, and ready-made looks |
| **Settings** | A configurator with everything in one place; most changes apply while you play |
| **Textures** | Tools to dump the textures of your copy and build your own HD pack |
| **Extras** | Quick save (F5) and load (F8), recording and replaying of button presses, DirectX 11 or 12 |

### Ready-made looks

![Hong Kong, fog, noir and comic looks](docs/capturas/aspectos.jpg)

### Configurator

![Configurator](docs/capturas/configurador.jpg)

### Status

Pre-alpha. It plays, but it has not been tested from start to end, and only on one PC (Ryzen 7 5700X3D, RTX 5070 Ti).
There, with everything drawn at about 4K, one scene gives 229 fps without effects and 212 with the *Remaster* look.
The configurator and the detailed instructions ([LEEME.md](LEEME.md)) are in Spanish only for now.

Found a bug? Open an [issue](https://github.com/The128ReBits/jet-li-rise-to-honor-recomp/issues).

## Español

Port nativo para Windows del juego de PS2 **Jet Li: Cuestión de Honor** (*Rise to Honor*), hecho con **recompilación estática**: el código del propio
juego se traduce a C++ y se compila para tu PC, y encima lleva una capa nueva de iluminación y efectos.

> **Aquí no está el juego.** Ni la imagen del disco, ni código traducido, ni texturas, ni el programa ya hecho. Necesitas tu propio disco PAL (SCES-51971).
> Proyecto de fans no oficial, sin relación con Sony ni con Jet Li.

*En las comparativas, a la izquierda la imagen original de PS2, a 640×512 y sin nada puesto; a la derecha, el port con la iluminación nueva y mi pack de texturas HD, que no va en este repositorio.*

### Instalar

1. Descarga `Instalar-Rise-to-Honor-PC.exe` de [Releases](https://github.com/The128ReBits/jet-li-rise-to-honor-recomp/releases) y ábrelo.
2. Elige la ISO de tu propio disco PAL europeo (SCES-51971) y una carpeta.
3. Espera: el juego se traduce y se compila en tu PC. Descarga unos 300 MB de herramientas.

Hace falta Windows 10 u 11 de 64 bits, un procesador con AVX2 y 4 GB libres para instalar (al final ocupa 1,3 GB, más la ISO si está en otra unidad). Sin permisos de administrador; para desinstalarlo, borra la carpeta.
El programa no va firmado y Windows puede avisar. Si prefieres scripts a la vista, descarga el zip, descomprímelo y abre `INSTALAR.bat`.

### Qué añade

| | |
|---|---|
| **Imagen** | Resolución interna alta (4K y más), 16:9 sin estirar, anisotrópico x16, suavizado de bordes y nitidez |
| **Velocidad** | Hasta 240 fps en vez de 50, con el juego a su velocidad correcta |
| **Luz** | Oclusión ambiental, sombras suaves, reflejos en suelo mojado, resplandor, rayos de luz, niebla, luz de contorno, relieve y brillo, piel |
| **Cine** | Tonos ACES, fondo desenfocado, grano, viñeta y aspectos ya preparados |
| **Ajustes** | Un configurador con todo en un sitio; casi todo cambia al momento mientras juegas |
| **Texturas** | Herramientas para sacar las texturas de tu copia y hacerte tu pack HD |
| **Extras** | Guardado rápido (F5) y carga (F8), grabar y repetir partidas, DirectX 11 o 12 |

### Estado

Pre-alpha. Se juega, pero no está probado de principio a fin y solo en un PC (Ryzen 7 5700X3D, RTX 5070 Ti).
Ahí, dibujando a unos 4K, una escena da 229 fps sin efectos y 212 con el aspecto *Remaster*. Instrucciones completas en [LEEME.md](LEEME.md).

¿Algún fallo? Cuéntalo en [Issues](https://github.com/The128ReBits/jet-li-rise-to-honor-recomp/issues).

## Build it yourself / Compilarlo a mano

How the recompiler is used is in [ps2-native-recomp/README.md](ps2-native-recomp/README.md); the game's steps are in [LEEME.md](LEEME.md).
`INSTALAR.bat` does every step; `Recompilar.cmd` builds again after a change or after playing.

*`INSTALAR.bat` hace todos los pasos; `Recompilar.cmd` vuelve a compilar tras un cambio o después de jugar.*

## Credits and license / Créditos y licencia

GPL-3.0, see [LICENSE](LICENSE) and [ps2-native-recomp/NOTICE.txt](ps2-native-recomp/NOTICE.txt).

- `ps2-native-recomp/` is a modified copy (December 2026) of [exoteric33/ps2-native-recomp](https://github.com/exoteric33/ps2-native-recomp), commit 265be95, by Samir Nuri.
- Its graphics part comes from [PCSX2](https://github.com/PCSX2/pcsx2); the changes are listed in `ps2-native-recomp/pcsx2-gs/CHANGES.txt`.
