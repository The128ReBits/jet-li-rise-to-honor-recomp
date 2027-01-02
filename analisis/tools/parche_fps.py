"""Mas de 50 fps en el codigo traducido del juego (junta los antiguos parche_hz, parche_pasos y parche_gif).

1. Tiempo. El juego (0x1EE660) mide cada fotograma en refrescos de 50 Hz. Si la consola da 100 refrescos por segundo, cada
   fotograma vale medio refresco: aqui se escalan sus constantes por 50/hz (ps2::vblank_hz(), que lee PS2_VBLANK_HZ). A 50 Hz
   el juego queda exactamente igual.
2. Pasos enteros. Varias partes guardan su cuenta en un entero y le suman el fotograma: con fracciones, el paso se redondea a 0
   y el contador no avanza nunca (el fundido desde negro no se abria), o gastan uno entero cada vez (subtitulos muy cortos).
   Esos sitios reciben un paso entero: 0 casi siempre y 1 cuando se cumple un refresco de 50 Hz. Otros suman 1 en cada
   fotograma sin mirar el tiempo (parpadeo de las luces, estelas, fogonazos de las armas): esos avanzan a 50 por segundo.
3. Espera de la GIF (0x21F5D0). El juego espera cada envio con un bucle que lee dos registros una y otra vez: a 240 refrescos
   por segundo era casi el 20 % del tiempo de su hilo. ps2::gif_wait_turns() se lleva de una vez las vueltas que habria dado y
   las suma al contador, asi que el juego ve lo mismo. PS2_NO_GIF_SKIP=1 lo apaga sin recompilar.

Este archivo no copia nada del codigo del juego: cada linea que cambia se reconoce por su numero y su huella (SHA-256). Si el
codigo traducido no es el esperado, no toca nada. port.sh reescribe el codigo cada vez, por eso recompilar_vu.sh lo llama
despues. Aplicarlo dos veces no cambia nada. Uso: python parche_fps.py <ruta a ps2-native-recomp>
"""
import hashlib
import re
import sys
from pathlib import Path

MARKS = ("rth_vblank_bits", "rth_whole_step", "rth_whole_frames", "gif_wait_turns")
SPACE = "namespace gen {\n\nusing namespace ps2;\n"

CLOCK = '''
// analisis/tools/parche_fps.py: refrescos enteros de 50 Hz cumplidos en este fotograma.
static double rth_step_rest = 0.0, rth_step_scale = 1.0;
static std::uint32_t rth_step_frames = 1u;
static void rth_step_advance(std::uint32_t bits) {
    float ft; std::memcpy(&ft, &bits, 4);
    if (!(ft > 0.0f)) { rth_step_scale = 1.0; rth_step_frames = 1u; return; }
    rth_step_rest += static_cast<double>(ft);
    const double whole = static_cast<double>(static_cast<long long>(rth_step_rest + 1e-3));
    rth_step_rest -= whole;
    rth_step_scale = whole / static_cast<double>(ft);
    rth_step_frames = whole >= 1.0 ? 1u : 0u;
}
// Cambia una cantidad proporcional al fotograma por la que toca a los refrescos enteros cumplidos.
std::uint32_t rth_whole_step(std::uint32_t bits) {
    if (ps2::vblank_hz() == 50.0) return bits;
    float v; std::memcpy(&v, &bits, 4);
    v = static_cast<float>(static_cast<double>(v) * rth_step_scale);
    std::uint32_t b; std::memcpy(&b, &v, 4); return b;
}
// Para lo que cuenta fotogramas sin mirar el tiempo: 1 cuando se cumple un refresco de 50 Hz y 0 en los de en medio.
std::uint32_t rth_whole_frames() { return ps2::vblank_hz() == 50.0 ? 1u : rth_step_frames; }

// PS2_VBLANK_HZ (analisis/tools/parche_fps.py): un refresco vale 50/hz de los fotogramas de 50 Hz del juego.
static std::uint32_t rth_vblank_bits(float of) {
    const float v = of * static_cast<float>(50.0 / ps2::vblank_hz());
    std::uint32_t b; std::memcpy(&b, &v, 4); return b;
}
'''
STEP = ("\n// Paso en refrescos enteros de 50 Hz (analisis/tools/parche_fps.py), definido en unit_003B.cpp.\n"
        "std::uint32_t rth_whole_step(std::uint32_t bits);\nstd::uint32_t rth_whole_frames();\n")
GIF = "namespace ps2 { std::int64_t gif_wait_turns(std::int64_t per_turn, std::int64_t read_back, std::int64_t most); }  // parche_fps.py\n\n"

# Lo que se mete antes de una linea
SCALE = "    { float k; std::memcpy(&k, &c.r[3].w[0], 4); c.r[3].sd[0] = static_cast<std::int32_t>(rth_vblank_bits(k)); }\n"
ADVANCE = "    rth_step_advance(ld32((c.r[28].w[0] - 32236u)));\n"
# Una vuelta de la espera son 15 ciclos y la lectura de GIF_STAT llega 5 antes del final; el juego se rinde a las 300.000 vueltas
TURNS = ("{\n        { const std::int64_t most = 299999 - static_cast<std::int64_t>(c.r[3].sw[0]); if (most > 0) { const std::int64_t n = "
         "ps2::gif_wait_turns(15, 5, most); if (n > 0) set32(c.r[3], c.r[3].w[0] + static_cast<std::uint32_t>(n)); } }\n        ")


def one(line):    # la constante "1 fotograma"
    return re.subn(r"(static_cast<std::int32_t>\()0x[0-9A-F]+u\)", r"\1rth_vblank_bits(1.0f))", line)


def load(line):   # el valor que se lee
    return re.subn(r"= (.+);\n", r"= rth_whole_step(\1);\n", line)


def factor(line):  # el ultimo factor de un producto
    return re.subn(r", ([^,]+)\);\n", r", rth_whole_step(\1));\n", line)


def count(line):   # el 1 que se suma en cada fotograma
    return re.subn(r"\+ 1u\);", "+ rth_whole_frames());", line)


def frames(line):  # lo que se suma en cada fotograma, el ultimo termino de una suma
    return re.subn(r", ([^,]+)\);\n", r", rth_whole_frames() ? \1 : 0u);\n", line)


def turns(line):
    return re.subn(r"(if \(t\) )\{ ", lambda m: m.group(1) + TURNS, line, count=1)


def before(text):
    return lambda line: (text + line, 1)


# unidad -> [(linea del archivo recien traducido, huella, cambio)]
EDITS = {
    "003B": [(3358, "394aedd347a6019f", one), (3382, "4a376af5628d4086", before(SCALE)), (3391, "ad93e3e888349d79", one), (3406, "6dd142059e336943", before(ADVANCE))],
    "0013": [(1692, "cb2461fddf3a6d5e", load)],
    "0015": [(1015, "fbd04e2c2ea6c490", load)],
    "002D": [(3689, "b9d11255d569a651", load)],
    "0032": [(2668, "0cb151b827efca7a", load)],
    "0033": [(3930, "fbd04e2c2ea6c490", load), (3987, "fbd04e2c2ea6c490", load)],
    "0062": [(2919, "442d871c3ea0b2bb", frames)],
    "0069": [(3817, "dfef58d736f15786", factor), (3925, "dfef58d736f15786", factor), (4308, "5cbc39a95345498a", count), (4344, "b8b7753ccbed5a96", count)],
    "006A": [(3150, "b436771f276d9a2b", load)],
    "006D": [(3745, "b8b7753ccbed5a96", count)],
    "0047": [(4060, "3e8cf27fee646034", turns)],
}


def mark(line: str) -> str:
    return hashlib.sha256(line.strip().encode()).hexdigest()[:16]


def main() -> int:
    root = Path(sys.argv[1] if len(sys.argv) > 1 else ".") / "generated" / "rth_pal"
    texts, problems, done = {}, [], 0
    for unit, edits in EDITS.items():
        text = (root / f"unit_{unit}.cpp").read_text(encoding="utf-8")
        if any(m in text for m in MARKS):
            done += 1
            continue
        lines = text.splitlines(keepends=True)
        for number, digest, change in reversed(edits):
            if number > len(lines) or mark(lines[number - 1]) != digest:
                problems.append(f"{unit}: linea {number}")
                continue
            lines[number - 1], n = change(lines[number - 1])
            if n != 1:
                problems.append(f"{unit}: linea {number}, cambio {n} veces")
        text = "".join(lines)
        if text.count(SPACE) != 1:
            problems.append(f"{unit}: cabecera")
        if unit == "003B":
            text = '#include "ps2/system.hpp"\n#include <cstring>\n' + text.replace(SPACE, SPACE + CLOCK, 1)
        elif unit == "0047":
            text = text.replace(SPACE, GIF + SPACE, 1)
        else:
            text = text.replace(SPACE, SPACE + STEP, 1)
        texts[unit] = text
    if problems:
        print("parche_fps: el codigo traducido no es el esperado; no se aplica y mas de 50 fps no ira bien:", *problems, sep="\n  ")
        return 1
    for unit, text in texts.items():
        (root / f"unit_{unit}.cpp").write_text(text, encoding="utf-8", newline="\n")
    print(f"parche_fps: aplicado en {len(texts)} archivos, {done} ya lo tenian")
    return 0


if __name__ == "__main__":
    sys.exit(main())
