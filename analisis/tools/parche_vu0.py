"""Forma rapida de los programas de VU0 (codigo traducido, vu1_00N.cpp). Ver runtime/include/ps2/vu0_fast.hpp.

El juego llama a VU0 decenas de miles de veces por fotograma (cada vertice con huesos es una llamada), y el traductor escribe esos
programas con comprobaciones en cada instruccion y con cada multiplicacion hecha en doble precision. Este parche deja el programa original
como X_exact y escribe al lado X_fast, que hace lo mismo con el procesador en modo "cortar"; si sale un numero que un PC no tiene, esa
instruccion se repite en doble precision. El resultado es el mismo bit a bit (PS2_VU0_VERIFY=1 lo compara con el interprete).

Solo se tocan programas sin bucles, que no escriben en la memoria de VU0 y que no leen flags; cualquier otra cosa se deja como estaba.
recompilar_vu.sh lo llama despues de port.sh. Aplicarlo dos veces no cambia nada. Uso: python parche_vu0.py <ruta a ps2-native-recomp>
"""
import re
import sys
from pathlib import Path

STOP = re.compile(r'if \(steps >= 1000000u\) \{ std::fprintf\([^;]*; return; \} if \(!\(steps & 255u\) && vu::stopped\(\)\) return; \+\+steps; ')
SLOW = re.compile(r'const bool uslow = __builtin_expect\(vu::v4::tops\(ub & (v4u\{[^}]*\})\) != 0u, 0\); if \(uslow\) \{ (?:uv\[\d\] = [^;]*; )+\} ')
STICKY = re.compile(r'if \(__builtin_expect\(uslow \|\| \(r\.status & 0xC0u\) != 0xC0u, 0\)\) \{ const std::uint32_t sm = r\.mac, ss = r\.status; '
                    r'flags\(r, uv, \d+u\); r\.mac = sm; r\.status = \(r\.status & ~0xFu\) \| \(ss & 0xFu\); \} ')
FIXED = re.compile(r'const std::uint32_t ux = fp::(to|from)_fixed\(r\.vf\[(\d+)\]\.s?w\[0\], (\d+)\); const std::uint32_t uy = fp::\1_fixed\(r\.vf\[\2\]\.s?w\[1\], \3\); '
                   r'const std::uint32_t uz = fp::\1_fixed\(r\.vf\[\2\]\.s?w\[2\], \3\); const std::uint32_t uw = fp::\1_fixed\(r\.vf\[\2\]\.s?w\[3\], \3\); ')
STORE = re.compile(r'r\.vf\[(\d+)\]\.w\[0\] = ux; r\.vf\[\1\]\.w\[1\] = uy; r\.vf\[\1\]\.w\[2\] = uz; r\.vf\[\1\]\.w\[3\] = uw; ')
LEAVE = re.compile(r'(fl\.flush_q\(r\); )?r\.tpc = (\d+)u; return;')
# lo unico que puede quedar en la forma rapida
KNOWN = {'if', 'vload', 'vstore', 'vsel', 'vsplat', 'set_vi', 'flags', 'qword', 'memcpy', 'fast', 'static_cast', 'flush_q', 'sync_q', 'begin_q', 'end_q',
         'set_mac', 'mul', 'add', 'sub', 'madd', 'msub', 'odd', 'wide_mul', 'wide_add', 'wide_sub', 'wide_madd', 'wide_msub', 'to_fixed', 'from_fixed', 'div', 'sqrt', 'rsqrt', 'max', 'min', '__attribute__', 'noinline'}


def fast_form(name: str, body: str):
    where = {m.group(1): m.start() for m in re.finditer(r'^L_(\w+):', body, re.M)}
    if any(where[g.group(1)] <= g.start() for g in re.finditer(r'goto L_(\w+)', body)):
        return None, 'tiene un bucle'
    if re.search(r'memcpy\((?!&r\.vf)', body):
        return None, 'escribe en memoria'
    if re.search(r'fl\.(mac|status|clip|status_low|set_clip|force_mac)\(', body):
        return None, 'usa flags'
    b = STOP.sub('', body)
    # ub: aqui, el producto de MADD y MSUB (si se sale de lo que cabe en un float, la suma podria esconderlo)
    b = re.sub(r'vu::v4::(mul|add|sub|madd|msub)\(([^;]*), ub\); ' + SLOW.pattern,
               lambda m: f'vu0f::{m.group(1)}({m.group(2)}, ub); if (vu0f::odd(uv, ub, {m.group(3)})) uv = vu0f::wide_{m.group(1)}({m.group(2)}); ', b)
    b = STICKY.sub('', b)
    b = FIXED.sub(lambda m: f'const v4u uc = vu0f::{m.group(1)}_fixed(vload(r.vf[{m.group(2)}]), {m.group(3)}); ', b)
    b = STORE.sub(lambda m: f'vstore(r.vf[{m.group(1)}], uc); ', b)
    b = re.sub(r'vu::(div|rsqrt)\(r, ([^,;]*), ([^,;]*)\);', r'{ const vu0f::Quotient qq = vu0f::\1(\2, \3, r.status); r.q = qq.q; r.status = qq.status; }', b)
    b = re.sub(r'vu::sqrt\(r, ([^,;]*)\);', r'{ const vu0f::Quotient qq = vu0f::sqrt(\1, r.status); r.q = qq.q; r.status = qq.status; }', b)
    b = re.sub(r'vu::interpret\([^;]*\);\s*return;', 'return false;', b)
    b = b.replace('    std::uint32_t steps = 0;\n', '')
    b = b.replace('    FlagPipe fl;\n    fl.start(r);\n', '    vu0f::QPipe fl;\n')
    b, ways = LEAVE.subn(lambda m: f'{m.group(1) or str()}r.tpc = {m.group(2)}u; goto done;', b)
    if not ways:
        return None, 'no encuentro la salida'
    b = b.replace('(Vu0Regs &r, std::uint8_t *mem) {\n', '(Vu0Regs &out, std::uint8_t *mem) {\n    Vu0Regs r = out;\n', 1)
    b = b.replace(f'void {name}(', f'__attribute__((noinline)) static bool {name}_fast(', 1)
    # lo que se devuelve: solo los registros que el programa escribe
    vf = sorted({int(x) for x in re.findall(r'vstore\(r\.vf\[(\d+)\]', b)} | {int(x) for x in re.findall(r'memcpy\(&r\.vf\[(\d+)\]', b)} |
                {int(x) for x in re.findall(r'r\.vf\[(\d+)\]\.s?w\[\d\] = ', b)})
    vi = sorted({int(x) for x in re.findall(r'set_vi\(r, (\d+),', b)} | {int(x) for x in re.findall(r'r\.vi\[(\d+)\] = ', b)})
    back = ''.join(f'    out.vf[{i}] = r.vf[{i}];\n' for i in vf if i) + ''.join(f'    out.vi[{i}] = r.vi[{i}];\n' for i in vi if i)
    back += '    out.acc = r.acc;\n    out.q = r.q;\n    out.i = r.i;\n    out.mac = r.mac;\n    out.status = r.status;\n    out.tpc = r.tpc;\n    return true;\n'
    end = b.rstrip()
    assert end.endswith('}')
    b = end[:-1] + 'done:\n' + back + '}\n'
    b = re.sub(r'\n    return false;\n    return;\n', '\n    return false;\n', b)
    left = set(re.findall(r'\b([a-z_]\w*)(?:<\d+u>)?\(', b)) - KNOWN - {name + '_fast', '__builtin_expect'}
    if left or 'uslow' in b or re.search(r'\breturn;', b) or re.search(r'fp::(add|sub|mul|madd|msub)\(', b):
        return None, f'algo que no conozco: {sorted(left)}'
    return b, None


def main() -> int:
    root = Path(sys.argv[1] if len(sys.argv) > 1 else '.')
    done = kept = 0
    for path in sorted((root / 'generated' / 'rth_pal').glob('vu1_*.cpp')):
        text = path.read_text(encoding='utf-8')
        if 'vu0_fast.hpp' in text:
            print('parche_vu0: ya aplicado en', path.name)
            continue
        changed = False

        def one(m):
            nonlocal done, kept, changed
            name, body = m.group(1), m.group(0)
            fast, why = fast_form(name, body)
            if not fast:
                kept += 1
                print(f'parche_vu0: {name} se queda igual ({why})')
                return body
            done += 1
            changed = True
            exact = body.replace(f'void {name}(', f'__attribute__((noinline)) static void {name}_exact(', 1)
            return exact + fast + f'void {name}(Vu0Regs &r, std::uint8_t *mem) {{ vu0f::run<{name}_fast, {name}_exact>(r, mem); }}\n'

        text = re.sub(r'^void (vu0_\w+)\(Vu0Regs &r, std::uint8_t \*mem\) \{\n.*?^\}\n', one, text, flags=re.S | re.M)
        if changed:
            text = text.replace('#include "ps2/vu_ops.hpp"\n', '#include "ps2/vu_ops.hpp"\n#include "ps2/vu0_fast.hpp"\n', 1)
            path.write_text(text, encoding='utf-8', newline='\n')
    print(f'parche_vu0: {done} programas con forma rapida, {kept} como estaban')
    return 0


if __name__ == '__main__':
    sys.exit(main())
