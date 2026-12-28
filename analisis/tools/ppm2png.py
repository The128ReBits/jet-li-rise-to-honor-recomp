"""Convierte capturas PPM (P6) a PNG sin dependencias. Uso: ppm2png.py <carpeta_o_fichero>... <salida_dir>"""
import os, sys, struct, zlib
def read_ppm(p):
    d = open(p, 'rb').read()
    parts, i = [], 0
    while len(parts) < 4:
        while d[i:i+1].isspace(): i += 1
        if d[i:i+1] == b'#':
            while d[i:i+1] not in (b'\n', b''): i += 1
            continue
        j = i
        while not d[j:j+1].isspace(): j += 1
        parts.append(d[i:j]); i = j
    i += 1
    w, h = int(parts[1]), int(parts[2])
    return w, h, d[i:i+w*h*3]
def write_png(p, w, h, rgb):
    raw = b''.join(b'\0' + rgb[y*w*3:(y+1)*w*3] for y in range(h))
    def chunk(t, b): return struct.pack('>I', len(b)) + t + b + struct.pack('>I', zlib.crc32(t + b))
    open(p, 'wb').write(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', w, h, 8, 2, 0, 0, 0)) + chunk(b'IDAT', zlib.compress(raw, 6)) + chunk(b'IEND', b''))
out = sys.argv[-1]; os.makedirs(out, exist_ok=True)
files = []
for a in sys.argv[1:-1]:
    files += [os.path.join(a, f) for f in sorted(os.listdir(a)) if f.endswith('.ppm')] if os.path.isdir(a) else [a]
for f in files:
    w, h, rgb = read_ppm(f)
    write_png(os.path.join(out, os.path.basename(f)[:-4] + '.png'), w, h, rgb)
    print(f, w, h)
