"""Hace el pack HD entero: todas las texturas del disco, cada una con su receta.

  python renderizar_hd.py <texturas/SCES-51971> [--lista] [--solo-rapidas] [--nombres F] [--solo N] [--rehacer]
                          [--salida DIR] [--pasos-gente 25] [--pasos 25] [--cpu]

Lee disco/ y disco.json (extraer_texturas.py) y recetas_texturas.json: de cada textura, que tipo es, si lleva letras y que
se ve en ella. Escribe replacements/, que es lo que usa el juego, en dos pasadas:
  1. Rapida: todas x4 con la red que mejor le va a su tipo. Al acabar, el pack ya esta completo y se puede jugar.
  2. Qwen: gente, paredes, objetos y plantas se rehacen encima, primero la gente. Letras, fotos, cielos, humos y lo
     que no se distingue se quedan con la rapida, porque Qwen se los inventaria.
Se puede parar cuando sea: al volver sigue donde iba. Abre su propio ComfyUI y lo cierra al acabar; si hay uno abierto, usa
ese cuando este libre y no lo cierra. Con --lista solo ensena la receta de cada una y el tiempo, sin hacer nada.
"""
import argparse
import collections
import json
import os
import subprocess
import sys
import time
import zlib

import numpy as np
from PIL import Image

import mejorar_texturas as mt
import texturas_qwen as tq

COMFY = os.environ.get("COMFY", r"C:\ComfyUI_windows_portable")
MEMORIA = 13000  # MB libres que necesita Qwen en la tarjeta
TANDA = 300  # cada cuantas se reinicia nuestro ComfyUI, por si va acumulando memoria
SEGUNDOS = 3.0, 0.88  # lo que tarda Qwen en la 5070 Ti: fijos + por paso y millon de puntos (sale de 26 medidas)

# tipo: (red rapida, clase de Qwen o None, orden de la pasada de Qwen)
TIPOS = {"cara": ("gtav", "gente", 0), "piel": ("gtav", "gente", 1), "ropa": ("gtav", "gente", 2),
         "pared": ("pbrify", "pared", 3), "objeto": ("pbrify", "objeto", 3), "planta": ("gtav", "planta", 4),
         "letras": ("texturedat2", None, 9), "foto": ("gtav", None, 9), "cielo": ("gtav", None, 9),
         "efecto": ("general", None, 9)}
tq.DETALLE.update({
    "objeto": "clean hard edges, fine brushed metal, paint, rubber, glass, wood and plastic grain, light scratches and "
              "wear where they belong; panels, bolts, slots and handles stay exactly where they are",
    "planta": "natural fibers, veins, bark, fur and fine irregular grain where they belong"})
tq.TOPE.update({"objeto": 2.5, "planta": 2.5})


def leer(ruta):
    with open(ruta, encoding="utf-8") as f:
        return json.load(f)


def receta(ficha, medida):
    """Que se le hace a una textura, a partir de lo que se ve en ella."""
    red, clase, orden = TIPOS[ficha["tipo"]]
    marcas = ficha.get("marcas", "")
    if "t" in marcas:
        red = "texturedat2"  # la que menos estropea las letras
    if "b" in marcas:
        red = "general"
    if "r" in marcas:
        red = "igual"  # ruido puro, como la nieve de la tele: una red lo dejaria liso
    if marcas or max(medida) <= 32:
        clase = None
    veces = 8 if ficha["tipo"] == "cara" and max(medida) <= 256 or max(medida) <= 128 else 4
    return {"red": red, "clase": clase, "veces": veces if clase else 4, "orden": orden}


def cuanto_tarda(medida, r, pasos):
    if not r["clase"]:
        return 0
    fijo, por_paso = SEGUNDOS
    return fijo + por_paso * pasos[r["clase"] == "gente"] * medida[0] * medida[1] * r["veces"] ** 2 / 1e6


class Comfy:
    """El ComfyUI que hace los Qwen: el que haya abierto o uno nuestro."""

    def __init__(self, registro):
        self.registro, self.nuestro, self.hechas = registro, None, 0

    @staticmethod
    def cola():
        """Cuantos trabajos tiene, o None si no esta abierto."""
        try:
            return sum(map(len, json.loads(tq.pedir("/queue", espera=10)).values()))
        except (OSError, ValueError):
            return None

    @staticmethod
    def libre():
        try:
            return int(subprocess.run(["nvidia-smi", "--query-gpu=memory.free", "--format=csv,noheader,nounits"],
                                      capture_output=True, text=True, timeout=30).stdout.split()[0])
        except (OSError, ValueError, IndexError, subprocess.SubprocessError):
            return MEMORIA

    @classmethod
    def esperar_sitio(cls, megas):
        dicho = 0
        while cls.libre() < megas:
            if time.time() - dicho > 600:
                print(time.strftime("%H:%M ") + "La tarjeta esta ocupada (un juego, otro render): espero.", flush=True)
                dicho = time.time()
            time.sleep(10)

    def abrir(self):
        dicho = quieto = 0
        while True:
            cola = self.cola()
            if cola is not None:
                if self.nuestro:
                    return
                quieto = quieto + 1 if cola == 0 else 0
                if quieto >= 12:  # un minuto entero sin trabajos: no lo esta usando otro proyecto
                    print("Uso el ComfyUI que ya esta abierto.", flush=True)
                    return
                aviso = "Hay un ComfyUI abierto: espero a que lleve un minuto libre."
            elif self.libre() < MEMORIA:
                aviso = "La tarjeta esta ocupada con otra cosa (un juego, otro render): espero a que se libere."
            else:
                return self.arrancar()
            if time.time() - dicho > 600:
                print(time.strftime("%H:%M ") + aviso, flush=True)
                dicho = time.time()
            time.sleep(5)

    def arrancar(self):
        print("Abriendo ComfyUI...", flush=True)
        with open(self.registro, "ab") as f:
            self.nuestro = subprocess.Popen(
                [os.path.join(COMFY, "python_embeded", "python.exe"), "-s", os.path.join("ComfyUI", "main.py"),
                 "--windows-standalone-build", "--listen", "127.0.0.1", "--port", "8188", "--disable-auto-launch"],
                cwd=COMFY, stdout=f, stderr=subprocess.STDOUT,
                creationflags=subprocess.ABOVE_NORMAL_PRIORITY_CLASS)
        self.hechas = 0
        for _ in range(200):
            if self.cola() is not None:
                return
            if self.nuestro.poll() is not None:
                break
            time.sleep(2)
        self.cerrar()
        raise SystemExit(f"ComfyUI no arranca. Mira {self.registro}")

    def cerrar(self):
        if self.nuestro and self.nuestro.poll() is None:
            self.nuestro.terminate()
            try:
                self.nuestro.wait(60)
            except subprocess.TimeoutExpired:
                self.nuestro.kill()
        self.nuestro = None

    def preparar(self):
        """Antes de cada textura: que siga vivo, y que no acumule memoria."""
        if self.nuestro and (self.hechas >= TANDA or self.nuestro.poll() is not None):
            self.cerrar()
        if self.cola() is None:
            self.cerrar()
            self.abrir()
        tq.esperar_turno()
        self.hechas += 1


class Pack:
    def __init__(self, pide):
        self.disco = leer(os.path.join(pide.carpeta, "disco.json"))
        self.fichas = leer(os.path.join(mt.AQUI, "recetas_texturas.json"))
        self.origen = os.path.join(pide.carpeta, "disco")
        self.destino = pide.salida or os.path.join(pide.carpeta, "replacements")
        self.lista = os.path.abspath(self.destino) + "_qwen.txt"
        self.recetas = {n: receta(f, self.medida(n)) for n, f in self.fichas.items()}
        self.copias, self.menores = collections.defaultdict(list), collections.defaultdict(list)
        for n, d in self.disco.items():
            dueno = d.get("igual_que", n)
            self.copias[dueno] += [x for x in [n, *d.get("alias", [])] if x != dueno]
        for n, f in self.fichas.items():
            if "de" in f:
                self.menores[f["de"]].append(n)

    def medida(self, n):
        return self.disco[n]["w"], self.disco[n]["h"]

    def ruta(self, n):
        return os.path.join(self.destino, n + ".png")

    def abrir(self, n):
        return np.asarray(Image.open(os.path.join(self.origen, n + ".png")).convert("RGBA"))

    def guardar(self, n, rgba):
        """La textura, sus otros nombres y las copias mas pequenas que el juego usa de lejos."""
        mt.guardar(rgba, self.ruta(n))
        self.repartir(n)
        for menor in self.menores[n]:
            ancho = rgba.shape[1] * self.medida(menor)[0] // self.medida(n)[0]
            alto = rgba.shape[0] * self.medida(menor)[1] // self.medida(n)[1]
            mt.guardar(np.asarray(Image.fromarray(rgba).resize((ancho, alto), Image.BOX)), self.ruta(menor))
            self.repartir(menor)

    def repartir(self, n):
        for otro in self.copias[n]:
            if os.path.exists(self.ruta(otro)):
                os.remove(self.ruta(otro))
            os.link(self.ruta(n), self.ruta(otro))  # el mismo fichero con otro nombre: no ocupa mas

    def rapida(self, nombres, aparato, rehacer):
        faltan = [n for n in nombres if rehacer or not os.path.exists(self.ruta(n))]
        for n in nombres:  # de lo que ya estaba hecho, lo que falte por repartir
            if n not in faltan:
                if not all(os.path.exists(self.ruta(o)) for o in self.copias[n]):
                    self.repartir(n)
                if not all(os.path.exists(self.ruta(m)) for m in self.menores[n]):
                    self.guardar(n, np.asarray(Image.open(self.ruta(n)).convert("RGBA")))
        faltan.sort(key=lambda n: self.recetas[n]["red"])
        print(f"Pasada rapida: {len(faltan)} texturas, con {aparato}", flush=True)
        if faltan and aparato == "cuda":
            Comfy.esperar_sitio(5000)
        red, cargada, inicio = None, None, time.time()
        for i, n in enumerate(faltan, 1):
            if self.recetas[n]["red"] != cargada:
                cargada = self.recetas[n]["red"]
                red = mt.cargar(cargada, aparato) if cargada != "igual" else None
            self.guardar(n, mt.agrandar(red, aparato, self.abrir(n)) if red else self.abrir(n).repeat(4, 0).repeat(4, 1))
            if i % 100 == 0 or i == len(faltan):
                queda = (time.time() - inicio) / i * (len(faltan) - i) / 60
                print(f"  {i}/{len(faltan)}  quedan {queda:.0f} min", flush=True)

    def qwen(self, nombres, pasos, rehacer):
        hechas = set()
        if os.path.exists(self.lista) and not rehacer:
            with open(self.lista, encoding="utf-8") as f:
                hechas = {x.removesuffix(".png") for x in f.read().split()}
        faltan = [n for n in nombres if self.recetas[n]["clase"] and n not in hechas]
        # la gente primero; de lo demas, lo que sale en mas niveles
        faltan.sort(key=lambda n: (self.recetas[n]["orden"], -len(self.disco[n]["niveles"]), n))
        previsto = [cuanto_tarda(self.medida(n), self.recetas[n], pasos) for n in faltan]
        print(f"Pasada de Qwen: {len(faltan)} texturas, unas {sum(previsto) / 3600:.1f} h. "
              "Puedes cerrar cuando quieras: al volver sigue donde iba.", flush=True)
        if not faltan:
            return
        comfy = Comfy(os.path.join(mt.AQUI, "..", "registros", "comfyui_hd.txt"))
        real = teorico = fallos = seguidos = saltadas = 0
        try:
            for i, n in enumerate(faltan):
                if self.veces_atascada(n) >= 2:
                    saltadas += 1
                    print(f"  SALTO {n}: se ha atascado dos veces, se queda con la rapida", flush=True)
                    continue
                r, ficha = self.recetas[n], self.fichas[n]
                comfy.preparar()
                t = time.time()
                with open(self.lista + ".ahora", "w", encoding="utf-8") as f:
                    f.write(n)  # si se cuelga, vigilar_render.py apunta cual era
                try:
                    sale = tq.rehacer(self.abrir(n), r["clase"], ficha["que"], r["veces"],
                                      pasos[r["clase"] == "gente"], zlib.crc32(n.encode()))
                except (OSError, RuntimeError) as e:
                    fallos, seguidos = fallos + 1, seguidos + 1
                    print(f"  FALLO en {n}: {str(e)[:300]}", flush=True)
                    self.apuntar_atasco(n)
                    comfy.cerrar()  # el nuestro, si lo hay: se abre otro limpio para la siguiente
                    if seguidos == 5:
                        os.remove(self.lista + ".atascos")  # no es culpa de las texturas: que no se las salte
                        raise SystemExit("Cinco fallos seguidos: paro. Vuelve a abrirlo y sigue donde iba.") from e
                    continue
                seguidos = 0
                self.guardar(n, sale)
                with open(self.lista, "a", encoding="utf-8") as f:
                    f.write(n + ".png\n")
                if i:  # la primera carga el modelo y no cuenta
                    real, teorico = real + time.time() - t, teorico + previsto[i]
                queda = sum(previsto[i + 1:]) * (real / teorico if teorico else 1) / 3600
                print(f"  {i + 1}/{len(faltan)}  {ficha['tipo']}  {sale.shape[1]}x{sale.shape[0]}  {time.time() - t:.0f} s"
                      f"  quedan {queda:.1f} h  {ficha['que'][:60]}", flush=True)
        finally:
            comfy.cerrar()
        if fallos:
            raise SystemExit(f"Han fallado {fallos}: al volver a abrirlo se repiten.")
        print(f"Qwen terminado{f', y {saltadas} se quedan con la rapida' if saltadas else ''}.", flush=True)

    def veces_atascada(self, n):
        if not os.path.exists(self.lista + ".atascos"):
            return 0
        with open(self.lista + ".atascos", encoding="utf-8") as f:
            return f.read().split().count(n)

    def apuntar_atasco(self, n):
        with open(self.lista + ".atascos", "a", encoding="utf-8") as f:
            f.write(n + "\n")

    def ensenar(self, nombres, pasos, ruta):
        with open(ruta, "w", encoding="utf-8-sig") as f:
            f.write("textura\ttipo\tmarcas\tred rapida\tqwen\taumento\tsegundos\tdescripcion\n")
            for n in nombres:
                r, x = self.recetas[n], self.fichas[n]
                f.write("\t".join([n, x["tipo"], x.get("marcas", ""), r["red"], r["clase"] or "no", f"x{r['veces']}",
                                   f"{cuanto_tarda(self.medida(n), r, pasos):.0f}", x["que"]]) + "\n")
        cuenta = collections.Counter((self.fichas[n]["tipo"], bool(self.recetas[n]["clase"])) for n in nombres)
        for tipo in TIPOS:
            suyas = [n for n in nombres if self.fichas[n]["tipo"] == tipo]
            horas = sum(cuanto_tarda(self.medida(n), self.recetas[n], pasos) for n in suyas) / 3600
            print(f"{tipo:8} {cuenta[tipo, False]:5} rapidas  {cuenta[tipo, True]:5} con Qwen  {horas:5.1f} h")
        print(f"Recetas en {ruta}")


def main():
    leer_orden = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    leer_orden.add_argument("carpeta")
    leer_orden.add_argument("--lista", action="store_true", help="solo escribe recetas.tsv y calcula el tiempo")
    leer_orden.add_argument("--solo-rapidas", action="store_true")
    leer_orden.add_argument("--nombres", help="fichero con los nombres que se quieren, uno por linea")
    leer_orden.add_argument("--solo", type=int, default=0, help="como mucho N con Qwen")
    leer_orden.add_argument("--rehacer", action="store_true", help="tambien las que ya estan hechas")
    leer_orden.add_argument("--salida")
    leer_orden.add_argument("--pasos-gente", type=int, default=25)
    leer_orden.add_argument("--pasos", type=int, default=25, help="los de todo lo demas")
    leer_orden.add_argument("--cpu", action="store_true")
    pide = leer_orden.parse_args()
    pack = Pack(pide)
    pasos = pide.pasos, pide.pasos_gente
    nombres = [n for n, f in pack.fichas.items() if "de" not in f]
    if pide.nombres:
        with open(pide.nombres, encoding="utf-8") as f:
            pedidas = {x.removesuffix(".png") for x in f.read().split()}
        nombres = [n for n in nombres if n in pedidas]
    if pide.lista:
        pack.ensenar(nombres, pasos, os.path.join(pide.carpeta, "recetas.tsv"))
        return
    os.makedirs(pack.destino, exist_ok=True)
    pack.rapida(nombres, "cpu" if pide.cpu or not mt.torch.cuda.is_available() else "cuda", pide.rehacer)
    if not pide.solo_rapidas:
        mt.torch.cuda.empty_cache()
        orden = sorted((n for n in nombres if pack.recetas[n]["clase"]), key=lambda n: pack.recetas[n]["orden"])
        pack.qwen(orden[:pide.solo or None], pasos, pide.rehacer)
    print("Listo: el juego las usa solo la proxima vez que lo abras.")


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\nParado. Al volver a abrirlo sigue donde iba.")
