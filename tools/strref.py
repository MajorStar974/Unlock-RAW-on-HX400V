#!/usr/bin/env python3
"""Trouve, dans le .text Thumb d'une lib, les références PIC à des chaînes: idiome GCC
`ldr rN,[pc,#x]` ... `add rN,pc`. usage: strref.py <lib.so> nom=adresse_hex [nom=adresse_hex ...]"""
import struct, subprocess, sys, re

def text_range(path):
    out = subprocess.check_output(['readelf', '-SW', path]).decode()
    for l in out.splitlines():
        m = re.match(r'\s*\[\s*\d+\]\s+\.text\s+\S+\s+([0-9a-f]+)\s+([0-9a-f]+)\s+([0-9a-f]+)', l)
        if m:
            return int(m.group(1), 16), int(m.group(2), 16), int(m.group(3), 16)
    raise SystemExit('pas de section .text dans %s' % path)

def find_refs(path, targets):
    d = open(path, 'rb').read()
    va, off, size = text_range(path)
    delta, end, tg, hits = va - off, off + size, set(targets), []
    for p in range(off, end - 2, 2):
        hw = struct.unpack_from('<H', d, p)[0]
        if (hw & 0xff78) != 0x4478:           # add Rdn, pc
            continue
        rd = ((hw >> 7) & 1) << 3 | (hw & 7)
        A = p + delta
        for back in range(2, 40, 2):
            q = p - back
            if q < off:
                break
            h2 = struct.unpack_from('<H', d, q)[0]
            lit = None
            if rd <= 7 and (h2 & 0xf800) == 0x4800 and ((h2 >> 8) & 7) == rd:
                lit = (((q + delta) + 4) & ~3) + (h2 & 0xff) * 4
            elif h2 == 0xf8df and q + 4 <= end:
                h3 = struct.unpack_from('<H', d, q + 2)[0]
                if (h3 >> 12) == rd:
                    lit = (((q + delta) + 4) & ~3) + (h3 & 0xfff)
            if lit is None:
                continue
            # premier chargement trouvé dans ce registre en remontant : c'est le bon, on s'arrête
            # (les chargements plus anciens ont été écrasés)
            fo = lit - delta
            if 0 <= fo and fo + 4 <= len(d):
                res = (struct.unpack_from('<I', d, fo)[0] + A + 4) & 0xffffffff
                if res in tg:
                    hits.append((A, res, targets[res]))
            break
    return hits

if __name__ == '__main__':
    tg = {}
    for a in sys.argv[2:]:
        n, _, ad = a.partition('=')
        tg[int(ad, 16)] = n
    for A, res, n in find_refs(sys.argv[1], tg):
        print(f'{n} @ {res:#x} <- add pc en {A:#x}')
