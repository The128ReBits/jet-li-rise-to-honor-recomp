"""Lanza renderizar_hd.py y lo mantiene en marcha: si se cae o se queda parado, lo cierra y lo vuelve a abrir.

  python vigilar_render.py <texturas/SCES-51971> [lo mismo que renderizar_hd.py]

Solo cierra lo que ha abierto el mismo (el render y su ComfyUI), nunca un ComfyUI de otro proyecto. Para pararlo: Ctrl+C,
o crear un fichero PARAR.txt al lado de disco.json. El diario queda en analisis/registros/render_hd.log.
"""
import ctypes
import os
import socket
import subprocess
import sys
import time
from ctypes import wintypes

AQUI = os.path.dirname(os.path.abspath(__file__))
DIARIO = os.path.join(AQUI, "..", "registros", "render_hd.log")
# el render casi no gasta procesador, pero si otro programa lo llena, la grafica se queda esperando trabajo
PRIORIDAD = subprocess.ABOVE_NORMAL_PRIORITY_CLASS
QUIETO = 40 * 60  # segundos sin escribir nada: ni la textura mas grande ni los avisos de espera tardan tanto


def di(texto):
    linea = time.strftime("%d/%m %H:%M ") + "[vigilante] " + texto
    print(linea, flush=True)
    with open(DIARIO, "a", encoding="utf-8") as f:
        f.write(linea + "\n")


class Grupo:
    """Un "job" de Windows: lo que se mete en el y todo lo que eso abra se cierra a la vez, y tambien si se cierra el vigilante."""

    def __init__(self, hijo):
        class Limites(ctypes.Structure):  # JOBOBJECT_EXTENDED_LIMIT_INFORMATION
            _fields_ = [("tiempos", ctypes.c_int64 * 2), ("marcas", wintypes.DWORD), ("minimo", ctypes.c_size_t),
                        ("maximo", ctypes.c_size_t), ("procesos", wintypes.DWORD), ("nucleos", ctypes.c_size_t),
                        ("prioridad", wintypes.DWORD), ("turno", wintypes.DWORD), ("lecturas", ctypes.c_uint64 * 6),
                        ("memoria", ctypes.c_size_t * 4)]
        self.k = ctypes.WinDLL("kernel32", use_last_error=True)
        self.k.CreateJobObjectW.restype = wintypes.HANDLE
        self.k.CreateJobObjectW.argtypes = [ctypes.c_void_p, wintypes.LPCWSTR]
        self.k.SetInformationJobObject.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
        self.k.AssignProcessToJobObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
        self.k.TerminateJobObject.argtypes = [wintypes.HANDLE, wintypes.UINT]
        self.k.CloseHandle.argtypes = [wintypes.HANDLE]
        self.job = self.k.CreateJobObjectW(None, None)
        limites = Limites(marcas=0x2000)  # KILL_ON_JOB_CLOSE
        if not self.k.SetInformationJobObject(self.job, 9, ctypes.byref(limites), ctypes.sizeof(limites)) or \
                not self.k.AssignProcessToJobObject(self.job, int(hijo._handle)):
            hijo.kill()
            raise ctypes.WinError(ctypes.get_last_error())

    def cerrar(self):
        self.k.TerminateJobObject(self.job, 1)
        self.k.CloseHandle(self.job)


def ensenar(desde):
    """Pone en la ventana lo nuevo del diario."""
    with open(DIARIO, "rb") as f:
        f.seek(desde)
        nuevo = f.read()
    for linea in nuevo.decode("utf-8", "replace").splitlines():
        if linea.strip() and "meshgrid" not in linea and "[vigilante]" not in linea:
            print(linea, flush=True)


def main():
    sys.stdout.reconfigure(errors="replace")
    k = ctypes.WinDLL("kernel32")
    k.GetStdHandle.restype = wintypes.HANDLE
    k.SetConsoleMode.argtypes = [wintypes.HANDLE, wintypes.DWORD]
    k.SetConsoleMode(k.GetStdHandle(-10), 0x81)  # que un clic en la ventana no la deje congelada
    cerrojo = socket.socket()
    try:
        cerrojo.bind(("127.0.0.1", 47319))  # uno solo a la vez
    except OSError:
        print("El render ya esta en marcha en otra ventana.")
        return 1
    carpeta = sys.argv[1]
    pausa = float(os.environ.get("QUIETO", QUIETO))
    parar, ahora = os.path.join(carpeta, "PARAR.txt"), os.path.join(carpeta, "replacements_qwen.txt.ahora")
    if os.path.exists(parar):
        os.remove(parar)
    caidas = 0
    while True:
        if os.path.exists(ahora):
            os.remove(ahora)
        inicio = time.time()
        with open(DIARIO, "ab") as f:
            hijo = subprocess.Popen([sys.executable, "-u", os.path.join(AQUI, "renderizar_hd.py"), *sys.argv[1:]],
                                    stdout=f, stderr=subprocess.STDOUT, creationflags=PRIORIDAD)
        grupo = Grupo(hijo)
        di("render en marcha")
        ultimo, tamano, motivo = time.time(), os.path.getsize(DIARIO), None
        try:
            while hijo.poll() is None:
                time.sleep(5)
                if os.path.getsize(DIARIO) != tamano:
                    ensenar(tamano)
                    ultimo, tamano = time.time(), os.path.getsize(DIARIO)
                if os.path.exists(parar):
                    motivo = "PARAR"
                elif time.time() - ultimo > pausa:
                    motivo = "se habia quedado parado"
                if motivo:
                    break
        except KeyboardInterrupt:
            motivo = "PARAR"
        grupo.cerrar()
        hijo.wait()
        if motivo == "PARAR":
            di("parado a peticion; al volver a abrirlo sigue donde iba")
            return 0
        if hijo.returncode == 0 and not motivo:
            di("TERMINADO")
            return 0
        if motivo and os.path.exists(ahora):
            with open(ahora, encoding="utf-8") as f, \
                    open(ahora.removesuffix(".ahora") + ".atascos", "a", encoding="utf-8") as g:
                g.write(f.read() + "\n")
        caidas = 1 if time.time() - inicio > 3600 else caidas + 1
        espera = min(30 * 2 ** (caidas - 1), 900)
        di(f"RELANZO en {espera} s: {motivo or f'se ha cerrado solo ({hijo.returncode})'}")
        time.sleep(espera)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        pass
