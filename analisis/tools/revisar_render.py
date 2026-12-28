"""Compara cada textura HD con la original y hace tablas para mirarlas de golpe.

  python revisar_render.py <texturas/SCES-51971> <carpeta de las tablas> [--qwen] [--peores] [--por 64] [--tablas N]

La medida: se encoge la HD al tamano de la original y se mira cuanto cambia el color (0 = igual; se ignora lo transparente).
En las tablas, cada pareja es original | HD, con su numero debajo; los nombres salen en tabla_NN.txt.
"""
import argparse
import json
import os
from concurrent.futures import ThreadPoolExecutor

import numpy as np
from PIL import Image, ImageDraw


def medir(par):
    n, a, b = par
    try:
        with Image.open(a) as ia, Image.open(b) as ib:
            o, h = ia.convert("RGBA"), ib.convert("RGBA")
    except (OSError, SyntaxError):  # a medio escribir
        return None
    raro = h.width % o.width or h.height % o.height or h.width // o.width != h.height // o.height
    h = h.resize(o.size, Image.BOX)
    o, h = np.asarray(o, np.float32), np.asarray(h, np.float32)
    peso = np.minimum(o[..., 3:], 128) / 128
    d = np.abs(o[..., :3] - h[..., :3]) * peso
    total = max(float(peso.sum()) * 3, 1)
    tono = float(np.abs(((o - h)[..., :3] * peso).sum((0, 1)) * 3 / total).max())
    return n, float(d.sum()) / total, tono, float(np.abs(o[..., 3] - h[..., 3]).mean()), bool(raro)


def casilla(ruta, lado):
    im = Image.open(ruta).convert("RGBA")
    im.putalpha(im.getchannel("A").point(lambda v: min(v * 2, 255)))  # en la PS2, 128 es opaco
    e = min(lado / im.width, lado / im.height)
    im = im.resize((max(1, round(im.width * e)), max(1, round(im.height * e))), Image.LANCZOS if e < 1 else Image.NEAREST)
    fondo = Image.new("RGBA", (lado, lado), (70, 70, 90, 255))
    fondo.alpha_composite(im, ((lado - im.width) // 2, (lado - im.height) // 2))
    return fondo.convert("RGB")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("carpeta")
    p.add_argument("salida")
    p.add_argument("--qwen", action="store_true", help="solo las que ya ha hecho Qwen")
    p.add_argument("--peores", action="store_true", help="primero las que mas cambian; si no, repartidas")
    p.add_argument("--por", type=int, default=64)
    p.add_argument("--tablas", type=int, default=2)
    p.add_argument("--desde", type=int, default=0, help="salta las N primeras tablas")
    p.add_argument("--nombres", help="fichero con los nombres que se quieren ver")
    o = p.parse_args()
    hd = os.path.join(o.carpeta, "replacements")
    nombres = [f[:-4] for f in os.listdir(hd) if f.endswith(".png")]
    for f in ([os.path.join(o.carpeta, "replacements_qwen.txt")] if o.qwen else []) + ([o.nombres] if o.nombres else []):
        with open(f, encoding="utf-8") as g:
            quiero = {x.removesuffix(".png") for x in g.read().split()}
        nombres = [n for n in nombres if n in quiero]
    pares = [(n, os.path.join(o.carpeta, "disco", n + ".png"), os.path.join(hd, n + ".png")) for n in nombres]
    pares = [q for q in pares if os.path.exists(q[1])]
    with ThreadPoolExecutor(4) as grupo:
        medidas = [m for m in grupo.map(medir, pares) if m]
    os.makedirs(o.salida, exist_ok=True)
    with open(os.path.join(o.salida, "medidas.json"), "w", encoding="utf-8") as f:
        json.dump(medidas, f)
    v = np.array([m[1:4] for m in medidas])
    print(len(medidas), "medidas; cambio mediana/95/99/max", *np.round(np.percentile(v[:, 0], [50, 95, 99, 100]), 1),
          "| tono 99/max", *np.round(np.percentile(v[:, 1], [99, 100]), 1), "| alfa max", round(v[:, 2].max(), 1),
          "| tamano raro", sum(m[4] for m in medidas))
    cuantas = o.por * o.tablas
    if o.peores:
        medidas.sort(key=lambda m: -m[1])
        medidas = medidas[o.desde * o.por:][:cuantas]
    else:
        medidas.sort()
        medidas = medidas[::max(1, len(medidas) // cuantas)][:cuantas]
    lado, ancho = (112, 8) if o.por <= 64 else (84, 10)
    for t in range(0, len(medidas), o.por):
        trozo = medidas[t:t + o.por]
        filas = -(-len(trozo) // ancho)
        hoja = Image.new("RGB", (ancho * (2 * lado + 8), filas * (lado + 14)), (20, 20, 20))
        lapiz = ImageDraw.Draw(hoja)
        for i, m in enumerate(trozo):
            x, y = i % ancho * (2 * lado + 8), i // ancho * (lado + 14)
            hoja.paste(casilla(os.path.join(o.carpeta, "disco", m[0] + ".png"), lado), (x, y))
            hoja.paste(casilla(os.path.join(hd, m[0] + ".png"), lado), (x + lado, y))
            lapiz.text((x + 2, y + lado + 1), f"{i} ({m[1]:.0f})", fill=(230, 230, 230))
        ruta = os.path.join(o.salida, f"tabla_{t // o.por + o.desde:02d}")
        hoja.save(ruta + ".png")
        with open(ruta + ".txt", "w", encoding="utf-8") as f:
            f.writelines(f"{i} {m[0]} {m[1]:.1f}\n" for i, m in enumerate(trozo))
        print(ruta + ".png", hoja.size)


if __name__ == "__main__":
    main()
