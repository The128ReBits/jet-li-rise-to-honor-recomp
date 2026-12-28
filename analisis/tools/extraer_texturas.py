"""Saca TODAS las texturas del disco de Rise to Honour (PAL) sin jugar ni renderizar nada.

    python -u analisis/tools/extraer_texturas.py                 las saca todas
    python -u analisis/tools/extraer_texturas.py --contar        solo cuenta, no escribe
    python -u analisis/tools/extraer_texturas.py --comprobar     ademas compara con dumps/

Cada PNG lleva el nombre que el cargador de texturas del juego busca, asi que una version
mejorada con el mismo nombre dentro de replacements/ se carga sola. Las imagenes van a
texturas/SCES-51971/disco y el indice (niveles, tamanos, nombres alternativos) a disco.json.

Como estan guardadas: los ficheros del disco llevan secciones con una cabecera de 0x40 bytes
(materiales, texturas y paletas: tres numeros, dos veces), los materiales (0x250 cada uno),
las paletas (0x30), las texturas (0x120) y los paquetes que el juego manda tal cual al chip
grafico. Aqui se imita esa subida a la memoria del GS y se lee como la leeria la textura.
Los cielos van aparte: cabecera de 0x30 bytes, indices sin desplegar y la paleta detras.
"""
import argparse, collections, glob, itertools, json, os, struct, sys
import numpy as np
import xxhash
from PIL import Image

RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
TEXTURAS = os.path.join(RAIZ, "ps2-native-recomp", "games", "rth_pal", "texturas", "SCES-51971")
CT32, T8, T4, T8H = 0x00, 0x13, 0x14, 0x1B
PAQUETE = bytes.fromhex("02000010000000000000000000000000" "01000000000000100e00000000000000")
CIELO = bytes.fromhex("01000100000000001400000024000000")
SIN_TEXTURAS = (".PSS", ".VAG", ".STR", ".SFD", ".PAC", ".IRX", ".IMG", ".SKX", ".CTL", ".BNK", ".VPK")


# --- disco ---------------------------------------------------------------------------------

def ficheros(f):
    """(ruta, sector, tamano) de cada fichero de la ISO."""
    def carpeta(lba, tam, ruta):
        f.seek(lba * 2048)
        d, i = f.read(tam), 0
        while i < len(d):
            n = d[i]
            if n == 0:
                i = (i // 2048 + 1) * 2048
                continue
            e = d[i:i + n]
            l, s = struct.unpack_from("<I", e, 2)[0], struct.unpack_from("<I", e, 10)[0]
            nombre = e[33:33 + e[32]]
            if nombre not in (b"\0", b"\1"):
                p = ruta + "/" + nombre.decode("latin1").split(";")[0]
                if e[25] & 2:
                    yield from carpeta(l, s, p)
                else:
                    yield p, l, s
            i += n
    f.seek(16 * 2048)
    v = f.read(2048)
    yield from carpeta(struct.unpack_from("<I", v, 158)[0], struct.unpack_from("<I", v, 166)[0], "")


def secciones(d):
    """(inicio, materiales, texturas, paletas) de cada seccion de texturas; solo las que cuadran enteras."""
    paquetes, o = set(), 0
    while (o := d.find(PAQUETE, o)) >= 0:
        paquetes.add(o)
        o += 32
    if not paquetes:
        return
    a = np.frombuffer(d, "<u4", len(d) // 4)
    w = [a[k:len(a) - 16 + k] for k in range(8)]
    ok = (w[0] == 0) & (w[1] == 0) & (w[3] > 0)
    for k in range(2, 8):
        ok &= w[k] < 4096
    for i in np.nonzero(ok)[0]:
        b = int(i) * 4
        nm, nt, np_ = (int(a[i + k]) for k in (2, 3, 4))
        pal = b + 0x40 + 0x250 * nm
        tex = pal + 0x30 * np_
        if tex + 0x120 * nt not in paquetes:
            continue
        if all(b + struct.unpack_from("<I", d, pal + 0x30 * k + 0x24)[0] in paquetes for k in range(np_)) and \
           all(b + struct.unpack_from("<I", d, tex + 0x120 * k + 0x30)[0] in paquetes for k in range(nt)):
            yield b, nm, nt, np_


# --- memoria del GS ------------------------------------------------------------------------

def _tablas():
    b32 = np.array([[0, 1, 4, 5, 16, 17, 20, 21], [2, 3, 6, 7, 18, 19, 22, 23],
                    [8, 9, 12, 13, 24, 25, 28, 29], [10, 11, 14, 15, 26, 27, 30, 31]])
    b4 = np.array([[0, 2, 8, 10], [1, 3, 9, 11], [4, 6, 12, 14], [5, 7, 13, 15],
                   [16, 18, 24, 26], [17, 19, 25, 27], [20, 22, 28, 30], [21, 23, 29, 31]])
    c32 = np.array([[(y // 2) * 16 + (y % 2) * 2 + (x // 2) * 4 + x % 2 for x in range(8)] for y in range(8)])
    c8, c4 = np.zeros((16, 16), int), np.zeros((16, 32), int)
    for y in range(16):
        col, r = divmod(y, 4)
        giro = (r >= 2) ^ (col & 1)          # las columnas alternan las dos mitades
        for x in range(16):
            q = (x % 8) ^ (4 if giro else 0)
            c8[y, x] = col * 64 + (q // 2) * 16 + (q % 2) * 4 + (x // 8) * 2 + (r % 2) * 8 + r // 2
        for x in range(32):
            q = (x % 8) ^ (4 if giro else 0)
            c4[y, x] = col * 128 + (q // 2) * 32 + (q % 2) * 8 + (x // 8) * 2 + (r % 2) * 16 + r // 2
    return b32, b4, c32, c8, c4


B32, B4, C32, C8, C4 = _tablas()
# formato: (ancho y alto de pagina, ancho y alto de bloque, tabla de bloques, tabla de columnas, unidades por bloque)
FORMA = {CT32: (64, 32, 8, 8, B32, C32, 64), T8: (128, 64, 16, 16, B32, C8, 256), T4: (128, 128, 32, 16, B4, C4, 512)}
_mapas = {}


def mapa(psm, bw, w, h):
    """Donde cae cada pixel en la memoria: palabra (CT32), byte (T8) o medio byte (T4)."""
    clave = psm, bw, w, h
    if clave not in _mapas:
        pw, ph, aw, ah, bloques, columnas, n = FORMA[psm]
        paginas = bw if psm == CT32 else max(bw // 2, 1)
        y, x = np.mgrid[0:h, 0:w]
        bloque = ((y // ph) * paginas + x // pw) * 32 + bloques[(y % ph) // ah, (x % pw) // aw]
        _mapas[clave] = bloque * n + columnas[y % ah, x % aw]
    return _mapas[clave]


def subida(d, q):
    """Pixeles de un paquete: (formato, ancho de buffer en 64 px, imagen)."""
    dst = struct.unpack_from("<I", d, q + 0x24)[0]
    w, h = struct.unpack_from("<II", d, q + 0x70)
    psm, bw = dst >> 24 & 63, max(dst >> 16 & 63, 1)
    return psm, bw, np.frombuffer(d, "<u4" if psm == CT32 else "u1", w * h, q + 0xA0).reshape(h, w)


def nivel(d, q, psm, tbw, w, h):
    """(bytes que se resumen en el nombre, indices o colores h x w, si toda la memoria leida estaba subida)."""
    spsm, sbw, img = subida(d, q)
    if psm == T8H or (spsm == T8 and psm == T8 and (w < 16 or h < 16)):
        if img.shape != (h, w):
            return None
        return img.tobytes(), img, True
    if spsm not in (CT32, T8):
        return None
    forma = FORMA[psm]
    ow, oh = -(-w // forma[2]) * forma[2], -(-h // forma[3]) * forma[3]
    leer = mapa(psm, tbw, ow, oh)
    escribir = mapa(spsm, sbw, img.shape[1], img.shape[0])
    porpal = {CT32: 1, T8: 4, T4: 8}
    palabras = max(int(leer.max()) // porpal[psm], int(escribir.max()) // porpal[spsm]) + 1
    palabras = -(-palabras // 64) * 64
    mem, hay = np.zeros(palabras, "<u4"), np.zeros(palabras * (1 if spsm == CT32 else 4), bool)
    (mem if spsm == CT32 else mem.view("u1"))[escribir] = img
    hay[escribir] = True
    if spsm != CT32:
        hay = hay.reshape(-1, 4).all(1)
    if psm == CT32:
        pix = mem[leer]
    elif psm == T8:
        pix = mem.view("u1")[leer]
    else:
        pix = mem.view("u1")[leer >> 1] >> ((leer & 1) * 4) & 15
    entera = bool(hay[leer // porpal[psm]].all())
    if w < forma[2] or h < forma[3]:         # mas pequena que un bloque: se resume ya desplegada
        return pix[:h, :w].tobytes(), pix[:h, :w], entera
    bl = leer[::forma[3], ::forma[2]].ravel() // forma[6]
    return mem.reshape(-1, 64)[bl].tobytes(), pix[:h, :w], entera


_i = np.arange(256)
CSM1 = (_i & ~0x18) | ((_i & 8) << 1) | ((_i & 16) >> 1)


def paleta(d, q):
    _, _, img = subida(d, q)
    v = img.ravel()
    return v[CSM1] if v.size == 256 else v


def color(pix, pal):
    v = pix if pal is None else pal[pix]
    return np.ascontiguousarray(v).astype("<u4").view("u1").reshape(pix.shape[0], pix.shape[1], 4)


# --- texturas ------------------------------------------------------------------------------

def resumen(*trozos):
    return xxhash.xxh3_64_intdigest(b"".join(trozos))


def nombre(tex, pal, psm, w, h):
    bits = psm | (w - 1).bit_length() << 6 | (h - 1).bit_length() << 10
    return f"{tex:x}-{pal:x}-{bits:08x}" if pal is not None else f"{tex:x}-{bits:08x}"


def texturas(d):
    """Cada textura de los datos: dict con nombre, alias (mipmaps), imagen perezosa y avisos."""
    for b, nm, nt, np_ in secciones(d):
        pals = {}
        for k in range(np_):
            r = struct.unpack_from("<12I", d, b + 0x40 + 0x250 * nm + 0x30 * k)
            pals[r[1]] = paleta(d, b + r[9])
        base = b + 0x40 + 0x250 * nm + 0x30 * np_
        for k in range(nt):
            r = struct.unpack_from("<72I", d, base + 0x120 * k)
            niveles, w, h, psm = r[3], r[4], r[5], r[6]
            pal = None if r[7] == 0xFFFFFFFF else pals.get(r[7])
            if psm not in (CT32, T8, T4, T8H) or (pal is None) != (psm == CT32):
                yield {"error": f"seccion {b:#x} textura {k}: formato {psm:#x}, paleta {r[7]:#x}"}
                continue
            hp = None if pal is None else resumen(pal[:16 if psm == T4 else 256].tobytes())
            pw, ph = 1 << (w - 1).bit_length(), 1 << (h - 1).bit_length()
            cadena = []
            for n in range(niveles):
                x = nivel(d, b + r[12 + 8 * n], psm, r[11 + 8 * n], max(pw >> n, 1), max(ph >> n, 1))
                if x is None:
                    break
                cadena.append(x)
            if not cadena:
                yield {"error": f"seccion {b:#x} textura {k}: {w}x{h} formato {psm:#x} con otra subida"}
                continue
            # El nombre junta los mipmaps que se usan: desde el nivel que toca hasta el ultimo.
            sumas = [nombre(resumen(*(c[0] for c in cadena[n:])), hp, psm, max(pw >> n, 1), max(ph >> n, 1))
                     for n in range(len(cadena))]
            if len(cadena) > 1:
                sumas.append(nombre(resumen(cadena[0][0]), hp, psm, pw, ph))
            yield {"nombre": sumas[0], "alias": sumas[1:], "w": w, "h": h, "psm": psm, "niveles": niveles,
                   "segura": len(cadena) == niveles and (w, h) == (pw, ph) and all(c[2] for c in cadena),
                   "pix": cadena[0][1][:h, :w], "pal": pal}


def cielos(d):
    """Los fondos de cielo, en el mismo formato de salida que texturas()."""
    o = -1
    while (o := d.find(CIELO, o + 1)) >= 0:
        w, h, psm = struct.unpack_from("<HHI", d, o + 16)
        if psm != T8 or w not in (256, 512, 1024) or h not in (64, 128, 256, 512):
            yield {"error": f"cielo {o:#x}: {w}x{h} formato {psm:#x}"}
            continue
        img = np.frombuffer(d, "u1", w * h, o + 0x30).reshape(h, w)
        pal = np.frombuffer(d, "<u4", 256, o + 0x30 + w * h)[CSM1]
        leer = mapa(T8, w // 64, w, h)
        mem = np.zeros(int(leer.max()) + 1, "u1")
        mem[leer] = img
        datos = mem.reshape(-1, 256)[leer[::16, ::16].ravel() // 256].tobytes()
        yield {"nombre": nombre(resumen(datos), resumen(pal.tobytes()), T8, w, h), "alias": [], "w": w, "h": h,
               "psm": T8, "niveles": 1, "segura": True, "pix": img, "pal": pal}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("iso", nargs="?", help="la ISO PAL (por defecto, la de ISOS/)")
    ap.add_argument("--salida", default=os.path.join(TEXTURAS, "disco"))
    ap.add_argument("--contar", action="store_true", help="no escribe nada")
    ap.add_argument("--comprobar", action="store_true", help="compara con las sacadas jugando (dumps/)")
    a = ap.parse_args()
    iso = a.iso or next(iter(glob.glob(os.path.join(RAIZ, "ISOS", "**", "Rise to Honour.iso"), recursive=True)), None)
    if not iso:
        sys.exit("No encuentro la ISO PAL en ISOS/; pasala como argumento.")
    if not a.contar:
        os.makedirs(a.salida, exist_ok=True)

    todas, donde, iguales, errores = {}, collections.defaultdict(set), {}, []
    dumps = os.path.join(TEXTURAS, "dumps")
    faltan = {n[:-4] for n in os.listdir(dumps)} if a.comprobar else set()
    total_dumps, difer = len(faltan), []
    with open(iso, "rb") as f:
        for ruta, lba, tam in list(ficheros(f)):
            if ruta.upper().endswith(SIN_TEXTURAS) or tam < 4096:
                continue
            f.seek(lba * 2048)
            d = f.read(tam)
            nivel_ = os.path.basename(ruta)
            usos = nuevas = 0
            for t in itertools.chain(texturas(d), cielos(d)):
                if "error" in t:
                    errores.append(f"{nivel_}: {t['error']}")
                    continue
                usos += 1
                n = t["nombre"]
                donde[n].add(nivel_)
                for m in [n] + t["alias"]:
                    if m in faltan:
                        faltan.discard(m)
                        x = np.asarray(Image.open(os.path.join(dumps, m + ".png")).convert("RGBA"))
                        y = color(t["pix"], t["pal"])
                        if x.shape == y.shape and not np.array_equal(x, y):
                            difer.append(m)
                if n in todas:
                    continue
                nuevas += 1
                img = color(t["pix"], t["pal"])
                original = iguales.setdefault((img.shape, img.tobytes()), n)
                todas[n] = {"w": t["w"], "h": t["h"], "psm": t["psm"], "segura": t["segura"]}
                if t["alias"]:
                    todas[n]["alias"] = t["alias"]
                if original != n:
                    todas[n]["igual_que"] = original
                if not a.contar:
                    destino = os.path.join(a.salida, n + ".png")
                    if not os.path.exists(destino):
                        Image.fromarray(img, "RGBA").save(destino)
            if usos:
                print(f"{nivel_:14} {usos:5} texturas, {nuevas:5} que no estaban en los anteriores", flush=True)

    print(f"\nTotal: {len(todas)} texturas distintas ({len(iguales)} imagenes distintas), "
          f"{sum(not t['segura'] for t in todas.values())} con el nombre sin asegurar")
    for e in errores:
        print("  sin sacar:", e)
    if a.comprobar:
        print(f"Comprobacion: {total_dumps - len(faltan)} de {total_dumps} dumps salen con el mismo nombre; "
              f"{len(difer)} con la imagen distinta")
        for n in sorted(faltan, key=lambda n: n[-8:]):
            print("  no sale:", n)
    if not a.contar:
        for n, t in todas.items():
            t["niveles"] = sorted(donde[n])
        with open(os.path.join(os.path.dirname(a.salida), "disco.json"), "w", encoding="utf-8") as g:
            json.dump(todas, g, indent=0)


if __name__ == "__main__":
    main()
