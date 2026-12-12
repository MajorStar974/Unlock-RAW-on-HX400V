#!/usr/bin/env python3
"""Retrouve, dans le code Thumb d'une bibliothèque ARM, les références PIC vers des adresses
(typiquement des chaînes de .rodata). Idiomes reconnus :
  - `ldr rN,[pc,#imm]` (T1 ou T2) puis `add rN,pc` dans les 64 octets qui suivent ;
  - paire `movw` / `movt` adjacente sur le même registre.

usage : scan_refs.py lib.so [NOM=adresse_hex ...]
  sans cible : cibles par défaut (chaînes RAW de libObj.so v2.10).
  les adresses de chaînes s'obtiennent avec `strings -t x lib.so`.

Lecture seule ; le fichier est une donnée non fiable (accès bornés).
"""
import re, struct, subprocess, sys

WINDOW = 64        # distance maximale entre le ldr et le add pc
DEFAULT_TARGETS = {
    0xefbb1c: "pvt_ExeStillCaptureStartCmd",
    0xef51dd: "INFO_NOTIFY_JPEG_FILE",
    0xef5164: "INFO_NOTIFY_RAW_CAPTURE",
    0xef4fba: "INFO_RET_SET_RAW_CAPTURE",
    0xe57ec3: "RawCaptureCmd::convertParameter",
    0xe58041: "RawCaptureEvt Begin",
    0xe4fd24: "REQ_SEQUENCE_RAW_CAPTURE(name)",
}


def text_section(path):
    out = subprocess.check_output(["readelf", "-SW", path]).decode()
    for l in out.splitlines():
        m = re.match(r"\s*\[\s*\d+\]\s+\.text\s+\S+\s+([0-9a-f]+)\s+([0-9a-f]+)\s+([0-9a-f]+)", l)
        if m:
            return int(m.group(1), 16), int(m.group(2), 16), int(m.group(3), 16)
    raise SystemExit("pas de section .text dans %s" % path)


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        raise SystemExit(2)
    path = sys.argv[1]
    targets = {}
    for a in sys.argv[2:]:
        name, _, addr = a.partition("=")
        targets[int(addr, 16)] = name
    targets = targets or DEFAULT_TARGETS

    data = open(path, "rb").read()
    tva, toff, tsize = text_section(path)
    delta = tva - toff                       # adresse virtuelle - offset fichier
    tend = tva + tsize

    def u16(va):
        return struct.unpack_from("<H", data, va - delta)[0]

    def u32(va):
        o = va - delta
        return struct.unpack_from("<I", data, o)[0] if 0 <= o <= len(data) - 4 else None

    hits = {t: [] for t in targets}
    recent = {}                              # registre -> (adresse du ldr, littéral)
    va = tva
    while va < tend - 2:
        hw = u16(va)
        if (hw & 0xF800) == 0x4800:          # T1 : ldr rT, [pc, #imm8*4]
            pool = ((va + 4) & ~3) + (hw & 0xFF) * 4
            lit = u32(pool)
            if lit is not None:
                recent[(hw >> 8) & 7] = (va, lit)
            va += 2
            continue
        if (hw & 0xFF7F) == 0xF85F and va + 4 <= tend:   # T2 : ldr.w rT, [pc, #+/-imm12]
            hw2 = u16(va + 2)
            imm12 = hw2 & 0xFFF
            pool = ((va + 4) & ~3) + (imm12 if hw & 0x80 else -imm12)
            lit = u32(pool)
            if lit is not None:
                recent[(hw2 >> 12) & 0xF] = (va, lit)
            va += 4
            continue
        if (hw & 0xFF78) == 0x4478:          # add rDN, pc
            rdn = ((hw >> 7) & 1) << 3 | (hw & 7)
            if rdn in recent:
                ldr_va, lit = recent.pop(rdn)
                if va - ldr_va <= WINDOW:
                    res = (va + 4 + lit) & 0xFFFFFFFF
                    if res in hits:
                        hits[res].append((va, ldr_va))
            va += 2
            continue
        if (hw & 0xFBF0) == 0xF240 and va + 8 <= tend:   # movw rd, #imm16 (+ movt adjacent)
            hw2, hw3, hw4 = u16(va + 2), u16(va + 4), u16(va + 6)
            lo = ((hw & 0xF) << 12) | (((hw >> 10) & 1) << 11) | (((hw2 >> 12) & 7) << 8) | (hw2 & 0xFF)
            if (hw3 & 0xFBF0) == 0xF2C0 and ((hw4 >> 8) & 0xF) == ((hw2 >> 8) & 0xF):
                hi = ((hw3 & 0xF) << 12) | (((hw3 >> 10) & 1) << 11) | (((hw4 >> 12) & 7) << 8) | (hw4 & 0xFF)
                res = (hi << 16) | lo
                if res in hits:
                    hits[res].append((va, -1))
            va += 2
            continue
        va += 2

    for t, name in targets.items():
        hs = hits[t]
        print("\n=== %s  (0x%x) : %d référence(s) ===" % (name, t, len(hs)))
        for site, ldr in hs[:12]:
            print("    add pc @0x%x  (ldr @0x%x)" % (site, ldr) if ldr >= 0 else "    movw/movt @0x%x" % site)


if __name__ == "__main__":
    main()
