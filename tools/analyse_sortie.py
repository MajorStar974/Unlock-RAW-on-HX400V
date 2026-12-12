#!/usr/bin/env python3
"""Analyse les fichiers ramenes du boitier apres un essai RAW / Extra fine (cote PC).

usage : python3 -I analyse_sortie.py FICHIER [FICHIER2 ...]

  * ARW / TIFF : lit les repertoires TIFF (sans decoder l'image) et dit si le fichier
    contient une trame capteur Bayer (photometrie CFA 32803), avec sa taille, ses bits
    et sa compression : 1 = non compressee, 32767 = RAW Sony compresse (avec perte).
  * JPEG : dimensions et tables de quantification (marqueur FFDB).
  * Deux JPEG : compare les tables. A cadrage identique, tables plus faibles en
    « Extra fine » qu'en « Fine » = gain reel ; tables identiques = aucun gain.

Lecture seule, bibliotheque standard uniquement. Les fichiers sont des donnees non
fiables : toute lecture est bornee et une structure invalide est signalee, pas suivie.
"""
import os, struct, sys

RAW_EXT = (".arw", ".sr2", ".srf")
COMPRESSION = {1: "non compressee", 6: "JPEG (ancien)", 7: "JPEG",
               32767: "RAW Sony compresse (avec perte)"}
PHOTOMETRIC = {1: "niveaux de gris", 2: "RVB", 6: "YCbCr", 32803: "CFA (trame Bayer)"}
TYPE_SIZE = {1: 1, 2: 1, 3: 2, 4: 4, 5: 8, 6: 1, 7: 1, 8: 2, 9: 4, 10: 8, 11: 4, 12: 8, 13: 4}


# --- TIFF / ARW -------------------------------------------------------------------

def tiff_ifds(data, max_ifds=16):
    """Liste de (nom, {tag: valeurs}) pour IFD0, ses suivants et les sous-IFD (tag 0x14A).
    None si ce n'est pas un TIFF."""
    if data[:4] == b"II*\x00":
        e = "<"
    elif data[:4] == b"MM\x00*":
        e = ">"
    else:
        return None

    def u16(o):
        return struct.unpack_from(e + "H", data, o)[0]

    def u32(o):
        return struct.unpack_from(e + "I", data, o)[0]

    def read_ifd(off):
        n = u16(off)
        if n > 500:
            raise ValueError("IFD de %d entrees : structure invalide" % n)
        tags = {}
        for i in range(n):
            p = off + 2 + 12 * i
            tag, typ, cnt = u16(p), u16(p + 2), u32(p + 4)
            size = TYPE_SIZE.get(typ, 1) * cnt
            vo = p + 8 if size <= 4 else u32(p + 8)
            k = min(cnt, 64)
            if typ == 3:
                vals = [u16(vo + 2 * j) for j in range(k)]
            elif typ in (4, 13):
                vals = [u32(vo + 4 * j) for j in range(k)]
            elif typ in (1, 7):
                vals = list(data[vo:vo + k])
            else:
                vals = None
            tags[tag] = vals
        return tags, u32(off + 2 + 12 * n)

    out, seen, todo = [], set(), [("IFD0", u32(4))]
    while todo and len(out) < max_ifds:
        name, off = todo.pop(0)
        if off == 0 or off in seen or off + 2 > len(data):
            continue
        seen.add(off)
        tags, nxt = read_ifd(off)
        out.append((name, tags))
        if name.startswith("IFD") and nxt:
            todo.append(("IFD%d" % (int(name[3:]) + 1), nxt))
        for j, sub in enumerate(tags.get(0x14A) or []):
            todo.append(("%s.sous-IFD%d" % (name, j), sub))
    return out


def describe_tiff(path, data):
    try:
        ifds = tiff_ifds(data)
    except (struct.error, ValueError) as ex:
        print("  TIFF illisible : %s" % ex)
        return "INCONNU"
    if ifds is None:
        return None
    cfa = False
    for name, tags in ifds:
        def first(tag):
            v = tags.get(tag)
            return v[0] if v else None
        w, h, bits, comp, phot = first(0x100), first(0x101), first(0x102), first(0x103), first(0x106)
        strips = sum(tags.get(0x117) or [])
        dims = "%sx%s" % (w, h) if w and h else "(pas de dimensions)"
        print("  %-16s %s  bits=%s  compression=%s (%s)  photometrie=%s (%s)%s" % (
            name, dims, bits if bits is not None else "-", comp, COMPRESSION.get(comp, "?"),
            phot if phot is not None else "-", PHOTOMETRIC.get(phot, "-"),
            ("  donnees=%d octets" % strips) if strips else ""))
        if phot == 32803:
            cfa = True
            if w and h and strips:
                print("  %-16s -> %.2f octet(s) par photosite" % ("", strips / float(w * h)))
            if 0x828E in tags:
                print("  %-16s -> motif CFA %s" % ("", tags[0x828E]))
    ext = os.path.splitext(path)[1].lower()
    if cfa:
        print("  >>> TRAME RAW (CFA) PRESENTE : c'est un vrai RAW.")
        return "RAW"
    print("  >>> TIFF sans trame CFA : ce n'est PAS un RAW%s." %
          (" (malgre l'extension %s)" % ext if ext in RAW_EXT else ""))
    return "TIFF"


# --- JPEG -------------------------------------------------------------------------

def parse_jpeg(data):
    """-> (dims, {Tq: [64 valeurs]}, [marqueurs vus]) ou None si pas un JPEG."""
    if data[:2] != b"\xff\xd8":
        return None
    i, tables, dims, seen = 2, {}, None, []
    n = len(data)
    while i < n - 3:
        if data[i] != 0xff:
            i += 1
            continue
        m = data[i + 1]
        if m in (0xff, 0x00):
            i += 1
            continue
        if m == 0xd9:
            break
        if m == 0xda:
            seen.append("DA(SOS)")
            break
        if 0xd0 <= m <= 0xd7 or m == 0x01:
            i += 2
            continue
        seg_len = int.from_bytes(data[i + 2:i + 4], "big")
        if seg_len < 2:
            break                         # segment invalide : on s'arrete
        seg = data[i + 4:i + 2 + seg_len]
        seen.append("%02X" % m)
        if m == 0xdb:
            p = 0
            while p < len(seg):
                pq, tq = seg[p] >> 4, seg[p] & 0xf
                p += 1
                cnt = 64 * (2 if pq else 1)
                raw = seg[p:p + cnt]
                p += cnt
                tables[tq] = ([int.from_bytes(raw[k:k + 2], "big") for k in range(0, len(raw), 2)]
                              if pq else list(raw))
        elif m in (0xc0, 0xc1, 0xc2, 0xc3) and len(seg) >= 5:
            dims = (int.from_bytes(seg[3:5], "big"), int.from_bytes(seg[1:3], "big"))
        i += 2 + seg_len
    return dims, tables, seen


def show_table(vals, label):
    print("    table Q%s (somme=%d  moy=%.1f  min=%d  max=%d) :" % (
        label, sum(vals), sum(vals) / len(vals), min(vals), max(vals)))
    for r in range(0, 64, 8):
        print("      " + " ".join("%3d" % v for v in vals[r:r + 8]))


# --- Programme ----------------------------------------------------------------------

def analyse_one(path):
    print("=" * 72)
    print("FICHIER : %s  (%d octets)" % (path, os.path.getsize(path)))
    data = open(path, "rb").read()
    kind = describe_tiff(path, data)
    if kind is not None:
        return kind, None, None
    j = parse_jpeg(data)
    if j is None:
        ext = os.path.splitext(path)[1].lower()
        print("  ni TIFF/ARW ni JPEG (16 premiers octets : %s)%s" % (
            data[:16].hex(), " — extension %s trompeuse" % ext if ext in RAW_EXT else ""))
        return "INCONNU", None, None
    dims, tables, seen = j
    print("  JPEG. dimensions : %s   marqueurs : %s" % ("%dx%d" % dims if dims else "?", " ".join(seen)))
    for tq in sorted(tables):
        show_table(tables[tq], tq)
    return "JPEG", tables, dims


def main():
    args = sys.argv[1:]
    if not args:
        print(__doc__)
        raise SystemExit(2)
    results = [analyse_one(p) for p in args]
    print("=" * 72)
    if any(k == "RAW" for k, _, _ in results):
        print("VERDICT : au moins un fichier contient une trame RAW.")
    jpegs = [(p, t, d) for p, (k, t, d) in zip(args, results) if k == "JPEG" and t]
    if len(jpegs) >= 2:
        (p0, t0, d0), (p1, t1, d1) = jpegs[0], jpegs[1]
        print("COMPARAISON DES TABLES (1er = cense Fine, 2e = cense Extra fine) :")
        print("  %s  /  %s" % (os.path.basename(p0), os.path.basename(p1)))
        if d0 != d1:
            print("  ATTENTION : dimensions differentes (%s / %s), comparaison peu fiable." % (d0, d1))
        if t0 == t1:
            print("  >>> TABLES IDENTIQUES : la qualite superieure n'est pas appliquee. Aucun gain.")
        else:
            print("  >>> TABLES DIFFERENTES :")
            for tq in sorted(set(t0) | set(t1)):
                a, b = t0.get(tq), t1.get(tq)
                if a != b:
                    print("     Q%s : somme 1er=%s  somme 2e=%s  (plus bas = plus fin)" % (
                        tq, sum(a) if a else None, sum(b) if b else None))
    elif len(jpegs) == 1 and not any(k == "RAW" for k, _, _ in results):
        print("Un seul JPEG. Pour comparer Fine et Extra fine, donne deux photos de la MEME scene.")


if __name__ == "__main__":
    main()
