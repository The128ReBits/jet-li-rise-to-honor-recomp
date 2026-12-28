# Jet Li: Rise to Honor / Cuestión de Honor: PC port (source only)

Work in progress. Native PC port of the PS2 game (PAL, SCES-51971) by static recompilation.

**There is no game here.** No disc image, no translated game code, no textures, no built program. You need your own disc.
This is an unofficial fan project, not connected with the owners of the game.

## What it adds

- Frame rates over 50 fps, high internal resolution, DirectX 11 and 12.
- Light and picture effects: ambient occlusion, wet floor reflections, glow, soft shadows, fog, rim light, relief and gloss, skin, ACES tones.
- A configurator with a live before/after preview taken from the game itself.
- Tools to dump the textures and make an HD pack from your own copy.
- Recording and replaying of button presses.

Instructions are in Spanish in [LEEME.md](LEEME.md); how the recompiler is used is in [ps2-native-recomp/README.md](ps2-native-recomp/README.md).

## What is missing

Three patch scripts (`parche_hz.py`, `parche_pasos.py`, `parche_gif.py`) are left out because they quote lines of the translated game code.
Without them the game builds without the over-50-fps timing changes, so leave `HZ` at 50. A build from a clean copy of this repository has not been tested.

## Credits and license

GPL-3.0, see [LICENSE](LICENSE) and [ps2-native-recomp/NOTICE.txt](ps2-native-recomp/NOTICE.txt).

- `ps2-native-recomp/` is a modified copy (December 2026) of [exoteric33/ps2-native-recomp](https://github.com/exoteric33/ps2-native-recomp), commit 265be95.
- Its graphics part comes from [PCSX2](https://github.com/PCSX2/pcsx2); the changes are listed in `ps2-native-recomp/pcsx2-gs/CHANGES.txt`.
