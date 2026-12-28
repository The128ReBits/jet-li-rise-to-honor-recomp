"""Hace versiones 4 veces mas grandes de las texturas volcadas del juego.

  python mejorar_texturas.py <texturas/SCES-51971> [--modelo auto|general|x4plus|pbrify|texturedat2|gtav] [--solo N] [--cpu] [--rehacer]

Lee dumps/*.png y escribe replacements/<mismo nombre>.png: el juego las usa con PS2_TEXTURES. Lo que ya exista en
replacements no se toca (asi se pueden retocar a mano), salvo con --rehacer. Todo es para uso propio: son dibujos del juego.
Con --modelo auto (lo normal) cada textura va con la red que mejor le sienta segun su tipo (tipos_texturas.json); las que
no estan en la lista van con gtav, que es la que menos inventa. Paredes, ropa y caras se rehacen encima
con texturas_qwen.py, que necesita ComfyUI; letras y dibujos se quedan con esto.
Modelos (analisis/modelos): Real-ESRGAN, https://github.com/xinntao/Real-ESRGAN , y de openmodeldb.info:
4x-PBRify-UpscalerV4 (CC0), 4x-TextureDAT2-otf y 4x-Textures-GTAV-rgt-s (CC-BY-4.0, Philip Hofmann).
"""
import argparse
import json
import os
import sys
import time

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F
from PIL import Image

AQUI = os.path.dirname(os.path.abspath(__file__))
MODELOS = os.path.join(AQUI, "..", "modelos")
GRANO = 0.45  # cuanto grano del original se conserva (0 = liso, 1 = todo)
CON_SPANDREL = {"pbrify": "4x-PBRify_UpscalerV4.safetensors", "texturedat2": "4xTextureDAT2_otf.safetensors",
                "gtav": "4xTextures_GTAV_rgt-s.safetensors"}
RED_DE_TIPO = {"pared": "pbrify", "letras": "texturedat2", "ropa": "gtav", "cara": "gtav", "suave": "general"}
BORDE = 16  # puntos de alrededor que ve la red para que los bordes salgan bien


class General(nn.Module):
    """La red pequena (realesr-general-x4v3)."""

    def __init__(self):
        super().__init__()
        capas = [nn.Conv2d(3, 64, 3, 1, 1), nn.PReLU(64)]
        for _ in range(32):
            capas += [nn.Conv2d(64, 64, 3, 1, 1), nn.PReLU(64)]
        self.body = nn.ModuleList(capas + [nn.Conv2d(64, 48, 3, 1, 1)])

    def forward(self, x):
        y = x
        for capa in self.body:
            y = capa(y)
        return F.pixel_shuffle(y, 4) + F.interpolate(x, scale_factor=4, mode="nearest")


class Denso(nn.Module):
    def __init__(self):
        super().__init__()
        for i in range(5):
            setattr(self, f"conv{i + 1}", nn.Conv2d(64 + 32 * i, 64 if i == 4 else 32, 3, 1, 1))

    def forward(self, x):
        vistos = [x]
        for i in range(4):
            vistos.append(F.leaky_relu(getattr(self, f"conv{i + 1}")(torch.cat(vistos, 1)), 0.2))
        return x + 0.2 * self.conv5(torch.cat(vistos, 1))


class Bloque(nn.Module):
    def __init__(self):
        super().__init__()
        self.rdb1, self.rdb2, self.rdb3 = Denso(), Denso(), Denso()

    def forward(self, x):
        return x + 0.2 * self.rdb3(self.rdb2(self.rdb1(x)))


class X4Plus(nn.Module):
    """La red grande (RealESRGAN_x4plus)."""

    def __init__(self):
        super().__init__()
        self.conv_first = nn.Conv2d(3, 64, 3, 1, 1)
        self.body = nn.Sequential(*[Bloque() for _ in range(23)])
        for nombre in ("conv_body", "conv_up1", "conv_up2", "conv_hr"):
            setattr(self, nombre, nn.Conv2d(64, 64, 3, 1, 1))
        self.conv_last = nn.Conv2d(64, 3, 3, 1, 1)

    def forward(self, x):
        y = self.conv_first(x)
        y = y + self.conv_body(self.body(y))
        for subir in (self.conv_up1, self.conv_up2):
            y = F.leaky_relu(subir(F.interpolate(y, scale_factor=2, mode="nearest")), 0.2)
        return self.conv_last(F.leaky_relu(self.conv_hr(y), 0.2))


def cargar(cual, aparato):
    if cual in CON_SPANDREL:
        from spandrel import ModelLoader  # pip install spandrel
        # estas redes solo van en float32: con float16 dan basura
        return ModelLoader(device="cpu").load_from_file(os.path.join(MODELOS, CON_SPANDREL[cual])).model.eval().to(aparato)
    red, fichero = {"general": (General, "realesr-general-x4v3.pth"), "x4plus": (X4Plus, "RealESRGAN_x4plus.pth")}[cual]
    pesos = torch.load(os.path.join(MODELOS, fichero), map_location="cpu", weights_only=True)
    red = red()
    red.load_state_dict(pesos.get("params_ema", pesos.get("params")), strict=True)
    return red.eval().to(aparato, torch.float16 if aparato == "cuda" else torch.float32)


def se_repite(rgb, eje):
    """Si un lado sigue en el contrario (paredes, suelos): entonces hay que mirar al otro lado, o se veria la junta."""
    lado = np.moveaxis(rgb.astype(np.float32), eje, 0)
    salto = np.abs(lado[0] - lado[-1]).mean()
    dentro = np.abs(np.diff(lado, axis=0)).mean()
    return salto <= 1.5 * dentro + 1.0


def rodear(imagen, repite):
    for eje in (0, 1):
        ancho = [(0, 0)] * imagen.ndim
        ancho[eje] = (BORDE, BORDE)
        imagen = np.pad(imagen, ancho, mode="wrap" if repite[eje] else "edge")
    return imagen


def alfa_grande(alfa, repite, veces=4):
    """El recorte y la transparencia: suaves, sin inventar nada y sin salir de los valores que tenia."""
    if alfa.min() == alfa.max():
        return np.full((alfa.shape[0] * veces, alfa.shape[1] * veces), alfa.flat[0], np.uint8)
    ancha = Image.fromarray(rodear(alfa, repite).astype(np.float32))
    grande = np.asarray(ancha.resize((ancha.width * veces, ancha.height * veces), Image.BICUBIC))
    m = BORDE * veces
    return np.clip(np.rint(grande[m:-m, m:-m]), alfa.min(), alfa.max()).astype(np.uint8)


def rellenar(rgb, alfa):
    """Lo invisible suele ser negro y ensucia los bordes del recorte: se tapa con el color visible de al lado."""
    visto = alfa > 0
    if visto.all() or not visto.any():
        return rgb
    lleno, hecho = rgb.astype(np.float32), visto.copy()
    for _ in range(12):
        c, p = lleno * hecho[..., None], hecho.astype(np.float32)
        suma, cuantos = np.zeros_like(c), np.zeros_like(p)
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            suma += np.roll(c, (dy, dx), (0, 1))
            cuantos += np.roll(p, (dy, dx), (0, 1))
        nuevo = ~hecho & (cuantos > 0)
        lleno[nuevo] = suma[nuevo] / cuantos[nuevo][:, None]
        hecho |= nuevo
    lleno[~hecho] = rgb[~hecho]
    return np.clip(np.rint(lleno), 0, 255).astype(np.uint8)


def recuperar(grande, original):
    """La red alisa los dibujos finos (un trenzado, el grano del cemento) y cambia algo el color. Se compara con el
    original: el color se le devuelve entero y el grano solo en parte. Las dos en 0..1, 1x3xHxW y con el borde puesto."""
    falta = original - F.avg_pool2d(grande, 4)
    color = F.avg_pool2d(F.pad(falta, (4, 4, 4, 4), mode="replicate"), 9, stride=1)
    return grande + F.interpolate(color + GRANO * (falta - color), scale_factor=4, mode="bicubic", align_corners=False)


@torch.inference_mode()
def agrandar(red, aparato, rgba):
    rgb, alfa = rgba[..., :3], rgba[..., 3]
    repite = [se_repite(rgb, 0), se_repite(rgb, 1)]
    tipo = next(red.parameters()).dtype
    entra = torch.from_numpy(rodear(rellenar(rgb, alfa), repite).copy()).to(aparato, tipo).permute(2, 0, 1)[None] / 255
    alto, ancho = rgb.shape[:2]
    sale = torch.empty((3, alto * 4, ancho * 4), dtype=torch.uint8)
    TROZO = 128  # la tarjeta puede estar ocupada con otra cosa: de trozo en trozo cabe siempre
    for y in range(0, alto, TROZO):
        for x in range(0, ancho, TROZO):
            h, w = min(TROZO, alto - y), min(TROZO, ancho - x)
            original = entra[..., y:y + h + 2 * BORDE, x:x + w + 2 * BORDE]
            trozo = recuperar(red(original).float(), original.float())
            trozo = trozo[0, :, BORDE * 4:(BORDE + h) * 4, BORDE * 4:(BORDE + w) * 4]
            sale[:, y * 4:(y + h) * 4, x * 4:(x + w) * 4] = (trozo.clamp(0, 1) * 255).round().to(torch.uint8).cpu()
    return np.dstack([sale.permute(1, 2, 0).numpy(), alfa_grande(alfa, repite)])


def guardar(rgba, ruta):
    Image.fromarray(rgba).save(ruta + ".tmp", "PNG", compress_level=4)
    os.replace(ruta + ".tmp", ruta)


def main():
    leer = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    leer.add_argument("carpeta")
    leer.add_argument("--modelo", choices=("auto", "general", "x4plus", *CON_SPANDREL), default="auto",
                      help="auto elige la red por tipo de textura; una concreta la usa para todas")
    leer.add_argument("--solo", type=int, default=0, help="solo las N primeras")
    leer.add_argument("--cpu", action="store_true")
    leer.add_argument("--rehacer", action="store_true")
    leer.add_argument("--salida", default=None)
    leer.add_argument("--tipos", default=None, help="solo estos tipos, separados por comas: letras,suave")
    pide = leer.parse_args()

    origen = os.path.join(pide.carpeta, "dumps")
    destino = pide.salida or os.path.join(pide.carpeta, "replacements")
    os.makedirs(destino, exist_ok=True)
    nombres = sorted(n for n in os.listdir(origen) if n.endswith(".png") and "-mip" not in n)
    with open(os.path.join(AQUI, "tipos_texturas.json"), encoding="utf-8") as f:
        tipos = json.load(f)["tipos"]
    if pide.tipos:
        nombres = [n for n in nombres if tipos.get(n) in pide.tipos.split(",")]
    faltan = [n for n in nombres if pide.rehacer or not os.path.exists(os.path.join(destino, n))]
    if pide.solo:
        faltan = faltan[:pide.solo]
    aparato = "cpu" if pide.cpu or not torch.cuda.is_available() else "cuda"
    print(f"{len(nombres)} texturas, {len(faltan)} por hacer, con {aparato}")
    cual = {n: RED_DE_TIPO[tipos[n]] if n in tipos else "gtav" for n in faltan} if pide.modelo == "auto" else dict.fromkeys(faltan, pide.modelo)
    faltan.sort(key=lambda n: cual[n])  # todas las de una red seguidas, para tener solo una cargada
    red, cargada, inicio, saltadas = None, None, time.time(), 0
    for i, nombre in enumerate(faltan, 1):
        rgba = np.asarray(Image.open(os.path.join(origen, nombre)).convert("RGBA"))
        lisa = min(rgba.shape[:2]) < 16 or (rgba[..., :3] == rgba[0, 0, :3]).all()  # degradados y colores lisos: no hay nada que mejorar
        if lisa or min(rgba.shape[:2]) >= 1024:  # las de 1024x1024 son copias de la pantalla, no texturas
            saltadas += 1
            continue
        if cual[nombre] != cargada:
            cargada = cual[nombre]
            red = cargar(cargada, aparato)
        guardar(agrandar(red, aparato, rgba), os.path.join(destino, nombre))
        if i % 100 == 0:
            print(f"{i}/{len(faltan)}  {time.time() - inicio:.0f} s", flush=True)
    print(f"Listo: {len(faltan) - saltadas} hechas, {saltadas} sin nada que mejorar, {time.time() - inicio:.0f} s")


if __name__ == "__main__":
    sys.exit(main())
