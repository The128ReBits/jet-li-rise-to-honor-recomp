#!/usr/bin/env python3
"""Los programas de los procesadores graficos (VU0 y VU1) que el juego va montando en marcha, sacados del disco de cada uno.

  programas_vu.py montar  <carpeta del juego> <recetas.json>   crea vu0/*.bin y vu1/*.bin con trozos del ejecutable del disco
  programas_vu.py recetar <carpeta del juego> <recetas.json>   apunta de que trozos salen los que ya hay grabados

En las recetas solo hay posiciones y tamanos ([posicion, bytes], o [-1, bytes] para ceros) y la huella del resultado: nada del juego.
"""
import glob, hashlib, json, os, sys

ELF = 'disc/SCES_519.71'


def partir(b, e):
    trozos, i = [], 0
    while i < len(b):
        n = 0
        while i + n < len(b) and b[i + n] == 0:
            n += 1
        n -= n % 8
        if n >= 8:
            trozos.append([-1, n]); i += n; continue
        mejor, donde = 0, -1
        for ventana in (64, 32, 16, 8):
            p = e.find(b[i:i + ventana])
            while p >= 0:
                n = ventana
                while i + n < len(b) and b[i + n:i + n + 8] == e[p + n:p + n + 8]:
                    n += 8
                if n > mejor:
                    mejor, donde = n, p
                p = e.find(b[i:i + ventana], p + 1)
            if mejor:
                break
        if not mejor:
            return None, i
        mejor = min(mejor, len(b) - i)
        trozos.append([donde, mejor]); i += mejor
    return trozos, i


def main():
    orden, juego, recetas = sys.argv[1:4]
    e = open(os.path.join(juego, ELF), 'rb').read()
    if orden == 'recetar':
        r = {'elf': hashlib.sha256(e).hexdigest(), 'programas': {}}
        for d in ('vu0', 'vu1'):
            for f in sorted(glob.glob(os.path.join(juego, d, '*.bin'))):
                b = open(f, 'rb').read()
                t, i = partir(b, e)
                if t is None:
                    print('sin receta:', d, os.path.basename(f), 'desde el byte', i, b[i:i + 8].hex()); continue
                r['programas'][d + '/' + os.path.basename(f)] = {'sha256': hashlib.sha256(b).hexdigest(), 'trozos': t}
        with open(recetas, 'w', newline='\n') as s:
            json.dump(r, s, separators=(',', ':')); s.write('\n')
        print(len(r['programas']), 'recetas'); return 0
    r = json.load(open(recetas))
    if hashlib.sha256(e).hexdigest() != r['elf']:
        print('el ejecutable del disco no es el de las recetas'); return 1
    hechos = 0
    for nombre, p in r['programas'].items():
        b = b''.join(bytes(n) if o < 0 else e[o:o + n] for o, n in p['trozos'])
        if hashlib.sha256(b).hexdigest() != p['sha256']:
            print('no cuadra:', nombre); return 1
        f = os.path.join(juego, nombre)
        os.makedirs(os.path.dirname(f), exist_ok=True)
        if not os.path.exists(f):
            open(f, 'wb').write(b); hechos += 1
    print(f'programas graficos: {len(r["programas"])}, {hechos} nuevos'); return 0


sys.exit(main())
