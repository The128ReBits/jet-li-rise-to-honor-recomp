"""Rehace paredes, ropa y caras con Qwen-Image 2.1 en ComfyUI: el metodo "UE5 plus" de Las Dos Torres con menos pasos.

  python texturas_qwen.py <texturas/SCES-51971> [--pasos 25] [--solo N] [--nombres F] [--rehacer] [--salida DIR]

ComfyUI tiene que estar abierto (http://127.0.0.1:8188) y la tarjeta libre: Qwen la llena casi entera. Si ComfyUI esta
con otro trabajo, espera su turno antes de cada textura. Se puede parar cuando sea: al volver sigue donde iba.
Cada una: PBRify V3 x4 -> al tamano final -> Qwen la redibuja -> se le devuelve el color del original.
Solo hace los tipos pared, ropa y cara de tipos_texturas.json: letras y dibujos van con mejorar_texturas.py, que no
inventa nada. No deja nada en las carpetas de ComfyUI: entra y sale por su carpeta temporal.
"""
import argparse
import io
import json
import os
import time
import urllib.parse
import urllib.request
import uuid
import zlib

import numpy as np
import torch
import torch.nn.functional as F
from PIL import Image

import mejorar_texturas as mt

URL = "http://127.0.0.1:8188"
FUERZA = 0.35  # cuanto sujeta el LoRA de restaurar la forma original
TOPE_ESPERA = 1500  # segundos: ninguna textura tarda ni la cuarta parte
JUNTA = 64  # puntos (ya en grande) que se pintan de mas en lo que se repite, para fundir un lado con el otro
PIDE = ("Remaster this low-resolution video game texture as a high-end Unreal Engine 5 texture. Keep exactly the same "
        "composition, shapes, positions, proportions and colors, but add rich, realistic micro-detail that fits the "
        "material: %s. Crisp and sharp, photoreal, flat and evenly lit like an albedo map, no new objects, nothing removed or moved. "
        "Every piece of this UV atlas is exactly as the game needs it: do not invent anatomy or features that are not "
        "clearly in the original (no new eye sockets, eyes, ears, mouths, nostrils or holes); keep every shape, "
        "outline, hole and blank or flat area exactly as it is and only add surface detail. It is: ")
# A la gente no se le piden grietas ni desconchones: la piel salia como cuero viejo
DETALLE = {"pared": "fine surface grain, small cracks, chips, scratches, wear, fibers and pores where they belong",
           "gente": "clean, smooth, healthy natural human skin with very fine soft pores, individual hair strands and "
                    "woven cloth fibers where they belong; the skin has no cracks, no scars, no scratches, no dirt, no "
                    "leathery grain and no seams; no stitches are added. The eyes stay exactly as painted in the image"}
TOPE = {"pared": 3.0, "gente": 1.8}  # cuantas veces mas marcado que el original puede quedar el relieve
QUE_ES = {"cara": "part of the head of a person, unwrapped flat",
          "ropa": "part of a character's outfit or body, unwrapped flat",
          "pared": "a surface or prop of a game level"}


def pedir(ruta, datos=None, tipo="application/json", espera=120):
    with urllib.request.urlopen(urllib.request.Request(URL + ruta, datos, {"Content-Type": tipo} if datos else {}),
                                timeout=espera) as r:
        return r.read()


def esperar_turno():
    """Si ComfyUI esta con un trabajo de otro, se espera a que acabe."""
    while any(json.loads(pedir("/queue")).values()):
        time.sleep(3)


def subir(rgb):
    nombre, raya, f = f"jetli_{uuid.uuid4().hex}.png", uuid.uuid4().hex, io.BytesIO()
    Image.fromarray(rgb).save(f, "PNG")
    cuerpo = (f'--{raya}\r\nContent-Disposition: form-data; name="type"\r\n\r\ntemp\r\n--{raya}\r\nContent-Disposition: '
              f'form-data; name="image"; filename="{nombre}"\r\nContent-Type: image/png\r\n\r\n').encode()
    pedir("/upload/image", cuerpo + f.getvalue() + f"\r\n--{raya}--\r\n".encode(), f"multipart/form-data; boundary={raya}")
    return nombre + " [temp]"


def qwen(rgb, que, veces, pasos, semilla):  # que: el texto entero
    def nodo(tipo, **entradas):
        return {"class_type": tipo, "inputs": entradas}
    grafo = {
        "1": nodo("UNETLoader", unet_name="qwen_image_2.1_int8_convrot.safetensors", weight_dtype="default"),
        "2": nodo("LoraLoaderModelOnly", model=["1", 0], lora_name="qwen-image-2.1-restore.safetensors", strength_model=FUERZA),
        "3": nodo("QwenImage21Cache", model=["2", 0], device="auto", dtype="default"),
        "4": nodo("CLIPLoader", clip_name="qwen3vl_8b_int8_convrot.safetensors", type="qwen_image", device="default"),
        "5": nodo("VAELoader", vae_name="qwen_image_2.1_vae_bf16.safetensors"),
        "6": nodo("LoadImage", image=subir(rgb)),
        "12": nodo("UpscaleModelLoader", model_name="4x-PBRify_RPLKSRd_V3.pth"),
        "13": nodo("ImageUpscaleWithModel", upscale_model=["12", 0], image=["6", 0]),
        "14": nodo("ImageScale", image=["13", 0], upscale_method="lanczos", width=rgb.shape[1] * veces,
                   height=rgb.shape[0] * veces, crop="disabled"),
        "7": nodo("TextEncodeQwenImage21", clip=["4", 0], prompt=que, negative_prompt="", vae=["5", 0],
                  resolution=0, **{"images.image_1": ["14", 0]}),
        "8": nodo("KSampler", model=["3", 0], seed=semilla, steps=pasos, cfg=1.0, sampler_name="euler", scheduler="simple",
                  positive=["7", 0], negative=["7", 1], latent_image=["7", 2], denoise=1.0),
        "9": nodo("VAEDecode", samples=["8", 0], vae=["5", 0]),
        "10": nodo("SplitImageWithAlpha", image=["9", 0]),
        "11": nodo("PreviewImage", images=["10", 0])}
    cual = json.loads(pedir("/prompt", json.dumps({"prompt": grafo}).encode()))["prompt_id"]
    inicio = visto = time.time()
    while True:
        try:
            hecho = json.loads(pedir("/history/" + cual)).get(cual)
            visto = time.time()
        except (OSError, ValueError):  # mientras carga el modelo tarda en contestar
            hecho = None
        if not hecho and (time.time() - visto > 300 or time.time() - inicio > TOPE_ESPERA):
            raise RuntimeError("ComfyUI no contesta o se ha quedado parado con esta textura")
        if hecho:
            if hecho["status"].get("status_str") == "error":
                raise RuntimeError(json.dumps(hecho["status"]["messages"])[-1500:])
            im = hecho["outputs"]["11"]["images"][0]
            datos = pedir("/view?" + urllib.parse.urlencode({k: im[k] for k in ("filename", "subfolder", "type")}))
            return np.asarray(Image.open(io.BytesIO(datos)).convert("RGB"))
        time.sleep(0.5)


def igualar(grande, original, veces, tope):
    """El color y las luces grandes, los del original; el detalle fino, el nuevo, sin pasarse de `tope` veces el suyo."""
    def suave(x, lado=9):
        return F.avg_pool2d(F.pad(x, (lado // 2,) * 4, mode="replicate"), lado, stride=1)

    def a_grande(x):
        return F.interpolate(x, scale_factor=veces, mode="bicubic", align_corners=False)
    g, o = (torch.from_numpy(x.astype(np.float32)).permute(2, 0, 1)[None] / 255 for x in (grande, original))
    chica = F.avg_pool2d(g, veces)

    def relieve(x):
        return suave((x - suave(x)).square().mean(1, keepdim=True), 13).sqrt()
    cuanto = (tope * (relieve(o) + 0.004) / (relieve(chica) + 1e-4)).clamp(max=1)
    g = a_grande(suave(o)) + (g - a_grande(suave(chica))) * a_grande(cuanto).clamp(0, 1)
    if tope == TOPE["gente"]:  # lo negro sigue negro: por los huecos de los ojos asoman los ojos del juego
        g = torch.minimum(g, a_grande(F.max_pool2d(o, 3, stride=1, padding=1)) + 0.06)
    return (g[0].permute(1, 2, 0).clamp(0, 1) * 255).round().to(torch.uint8).numpy()


def cuantas_veces(rgba, tipo):
    return 8 if tipo == "cara" or max(rgba.shape[:2]) <= 128 else 4


def rehacer(rgba, tipo, que, veces, pasos, semilla):
    clase = tipo if tipo in DETALLE else "gente"
    rgb = mt.rellenar(rgba[..., :3], rgba[..., 3])
    repite = [mt.se_repite(rgba[..., :3], eje) for eje in (0, 1)]
    entra, sobra = rgb, JUNTA // veces
    for eje in (0, 1):  # Qwen solo trabaja en multiplos de 32
        mas = [(0, 0)] * 3
        mas[eje] = (0, sobra if repite[eje] and rgb.shape[eje] >= 2 * sobra else -rgb.shape[eje] % (32 // veces))
        entra = np.pad(entra, mas, mode="wrap" if mas[eje][1] == sobra else "edge")
    sale = qwen(entra, PIDE % DETALLE[clase] + que + ".", veces, pasos, semilla).astype(np.float32)
    if sale.shape != (entra.shape[0] * veces, entra.shape[1] * veces, 3):
        raise RuntimeError(f"Qwen ha devuelto {sale.shape}")
    for eje in (0, 1):  # lo pintado de mas es otra vez el principio: se funde con el, y la junta no se ve
        lado = np.moveaxis(sale, eje, 0)
        n = rgb.shape[eje] * veces
        if entra.shape[eje] - rgb.shape[eje] == sobra:
            peso = np.linspace(1, 0, JUNTA + 1, dtype=np.float32)[:JUNTA, None, None]
            lado[:JUNTA] = lado[n:n + JUNTA] * peso + lado[:JUNTA] * (1 - peso)
        sale = np.moveaxis(lado[:n], 0, eje)
    return np.dstack([igualar(sale, rgb, veces, TOPE[clase]), mt.alfa_grande(rgba[..., 3], repite, veces)])


def main():
    leer = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    leer.add_argument("carpeta")
    leer.add_argument("--pasos", type=int, default=25)
    leer.add_argument("--solo", type=int, default=0)
    leer.add_argument("--nombres", default=None, help="fichero con los nombres que se quieren, uno por linea")
    leer.add_argument("--rehacer", action="store_true", help="tambien las que ya estan hechas")
    leer.add_argument("--salida", default=None)
    pide = leer.parse_args()
    destino = pide.salida or os.path.join(pide.carpeta, "replacements")
    os.makedirs(destino, exist_ok=True)
    lista = os.path.join(destino, "..", os.path.basename(os.path.abspath(destino)) + "_qwen.txt")
    hechas = set()
    if os.path.exists(lista) and not pide.rehacer:
        with open(lista, encoding="utf-8") as f:
            hechas = set(f.read().split())
    with open(os.path.join(mt.AQUI, "tipos_texturas.json"), encoding="utf-8") as f:
        datos = json.load(f)
    orden = list(QUE_ES)  # la gente primero
    faltan = sorted((n for n, t in datos["tipos"].items() if t in QUE_ES and n not in hechas),
                    key=lambda n: orden.index(datos["tipos"][n]))
    if pide.nombres:
        with open(pide.nombres, encoding="utf-8") as f:
            pedidas = f.read().split()
        faltan = [n for n in pedidas if n in faltan]
    faltan = faltan[:pide.solo or None]
    print(f"{len(faltan)} por hacer, {pide.pasos} pasos", flush=True)
    inicio = time.time()
    for i, nombre in enumerate(faltan, 1):
        tipo = datos["tipos"][nombre]
        rgba = np.asarray(Image.open(os.path.join(pide.carpeta, "dumps", nombre)).convert("RGBA"))
        if min(rgba.shape[:2]) < 16 or (rgba[..., :3] == rgba[0, 0, :3]).all():
            continue  # degradados y colores lisos: no hay nada que mejorar
        esperar_turno()
        t = time.time()
        sale = rehacer(rgba, tipo, datos["caras"].get(nombre, QUE_ES[tipo]), cuantas_veces(rgba, tipo),
                       pide.pasos, zlib.crc32(nombre.encode()))
        mt.guardar(sale, os.path.join(destino, nombre))
        with open(lista, "a", encoding="utf-8") as f:
            f.write(nombre + "\n")
        print(f"{i}/{len(faltan)}  {tipo}  {sale.shape[1]}x{sale.shape[0]}  {time.time() - t:.0f} s  "
              f"(quedan {(time.time() - inicio) / i * (len(faltan) - i) / 60:.0f} min)  {nombre}", flush=True)
    print(f"Listo: {(time.time() - inicio) / 60:.0f} min")


if __name__ == "__main__":
    main()
