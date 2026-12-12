#!/usr/bin/env python3
"""Résout des stubs d'appel externe ARM (add ip,pc,#; add ip,ip,#; ldr pc,[ip,#]!) vers le symbole
importé. Cherche le stub dans la section qui contient l'adresse (en pratique .plt ; libObj.so en a
une, 0x197178-0x1a15b0) ; si aucune section ne la contient, adresse = offset fichier.
usage: plt.py <lib.so> <addr_hex> [<addr_hex> ...]   (adresses = cible d'un blx, ex. 198ff0)"""
import struct, subprocess, sys, re


def sections(path):
    """{nom: (adresse, offset, taille)}"""
    out = subprocess.check_output(['readelf', '-SW', path]).decode()
    secs = {}
    for l in out.splitlines():
        m = re.match(r'\s*\[\s*\d+\]\s+(\S+)\s+\S+\s+([0-9a-f]+)\s+([0-9a-f]+)\s+([0-9a-f]+)', l)
        if m:
            secs[m.group(1)] = (int(m.group(2), 16), int(m.group(3), 16), int(m.group(4), 16))
    return secs


def got_map(path):
    out = subprocess.check_output(['readelf', '-rW', path]).decode()
    m = {}
    for l in out.splitlines():
        p = l.split()
        if len(p) >= 5 and p[2] in ('R_ARM_JUMP_SLOT', 'R_ARM_GLOB_DAT'):
            m[int(p[0], 16)] = p[4]
    return m


def demangle(s):
    try:
        return subprocess.check_output(['c++filt', s]).decode().strip()
    except Exception:
        return s


def imm(i):
    """Immédiat ARM « rotation » : imm8 tourné à droite de 2 x rot."""
    v = i & 0xff
    r = ((i >> 8) & 0xf) * 2
    return ((v >> r) | (v << (32 - r))) & 0xffffffff if r else v


def va_to_off(secs, va):
    """Offset fichier d'une adresse virtuelle, via la section qui la contient ;
    à défaut, adresse = offset (premier segment chargé à 0, cas des .so du HX400V)."""
    for name, (a, o, s) in secs.items():
        if a and a <= va < a + s and name != '.bss':
            return o + (va - a)
    return va


def resolve(path, targets):
    d = open(path, 'rb').read()
    secs, got = sections(path), got_map(path)
    res = {}
    for t in targets:
        off = va_to_off(secs, t)
        if off < 0 or off + 12 > len(d):
            res[t] = 'hors du fichier'
            continue
        i1, i2, i3 = struct.unpack_from('<III', d, off)
        if (i1 & 0xfffff000) != 0xe28fc000 or (i2 & 0xfffff000) != 0xe28cc000 or (i3 & 0xfffff000) != 0xe5bcf000:
            res[t] = 'pas un stub ARM add/add/ldr'
            continue
        g = t + 8 + imm(i1) + imm(i2) + (i3 & 0xfff)
        res[t] = demangle(got.get(g, '?')) + '  [GOT %x]' % g
    return res


if __name__ == '__main__':
    if len(sys.argv) < 3:
        print(__doc__)
        raise SystemExit(2)
    for t, v in resolve(sys.argv[1], [int(x, 16) & ~1 for x in sys.argv[2:]]).items():
        print(hex(t), '->', v)
