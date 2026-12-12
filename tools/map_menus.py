#!/usr/bin/env python3
"""Cartographie statique des listes de menu de CautionConfig.so (firmware HX400V v2.10).

usage : python3 -I map_menus.py CHEMIN/CautionConfig.so [SORTIE.json]

Pour chaque famille de menu, le firmware contient une ou plusieurs listes d'entrees
(symboles `cmnViewSettingNodes<Famille><Variante>`, variante = Default, Type01, Type02...),
leur nombre d'entrees (`cmnViewSettingNodesNumOf<Famille><Variante>`, en .data) et, pour
chaque entree, un noeud `cmnViewSettingNode<Famille><Entree>`. Le code (_getSubNode) choisit
UNE variante par modele, d'apres le selecteur 0x01070316. Ce script ne dit PAS laquelle le
HX400V utilise : c'est `raw_exfine_live.py menu-scan` qui le lit sur le boitier.

Sortie (JSON) : sections utiles, et pour chaque famille ses variantes (adresse, nombre,
entrees), plus les entrees qui ne sont pas dans toutes les variantes (« candidates »).
Lecture seule, bibliotheque standard. Le fichier est une donnee non fiable : lectures bornees.
"""
import json, os, re, struct, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from raw_exfine_live import _elf_dyn  # noqa: E402

VARIANT = re.compile(r"cmnViewSettingNodes(?!NumOf)(.+?)(Default|Type\d+)$")


def sections(d):
    shoff, = struct.unpack_from("<I", d, 0x20)
    shentsize, shnum, shstrndx = struct.unpack_from("<HHH", d, 0x2e)
    secs = [struct.unpack_from("<10I", d, shoff + i * shentsize) for i in range(shnum)]
    stroff = secs[shstrndx][4]
    out = {}
    for sh in secs:
        end = d.index(b"\0", stroff + sh[0])
        out[d[stroff + sh[0]:end].decode("latin-1")] = (sh[3], sh[4], sh[5])   # adresse, offset, taille
    return out


def loads(d):
    phoff, = struct.unpack_from("<I", d, 0x1c)
    phentsize, phnum = struct.unpack_from("<HH", d, 0x2a)
    out = []
    for i in range(phnum):
        p_type, p_offset, p_vaddr, _, p_filesz = struct.unpack_from("<5I", d, phoff + i * phentsize)
        if p_type == 1:
            out.append((p_vaddr, p_offset, p_filesz))
    return out


def va_to_off(segs, va):
    for vaddr, off, filesz in segs:
        if vaddr <= va < vaddr + filesz:
            return off + (va - vaddr)
    return None


def entry_name(node, family):
    for pre in ("cmnViewSettingNode" + family, "cmnViewSettingNode"):
        if node.startswith(pre) and len(node) > len(pre):
            return node[len(pre):].lstrip("_")
    return node


def build(path):
    d = open(path, "rb").read()
    syms, rel = _elf_dyn(d)
    segs = loads(d)
    secs = sections(d)
    fams = {}
    for name, (va, size) in syms.items():
        m = VARIANT.match(name)
        if not m:
            continue
        fam, var = m.group(1), m.group(2)
        num = syms.get("cmnViewSettingNodesNumOf%s%s" % (fam, var))
        count = None
        if num:
            off = va_to_off(segs, num[0])
            if off is not None:
                count, = struct.unpack_from("<i", d, off)
        nodes = []
        for k in range(max(size, 4) // 4):
            n = rel.get(va + 4 * k)
            if not n:
                break
            nodes.append(n)
        if count is None or not (0 < count <= len(nodes)):
            count_note = "nombre lu %s, %d entrees relocalisees" % (count, len(nodes))
            count = len(nodes)
        else:
            count_note = None
            nodes = nodes[:count]
        values = []
        for n in nodes:
            pl = syms.get(n.replace("cmnViewSettingNode", "cmnViewSettingPropertyList", 1))
            val = None
            if pl:
                off = va_to_off(segs, pl[0])
                for k in range(pl[1] // 12 if off is not None else 0):
                    key, _, v = struct.unpack_from("<III", d, off + 12 * k)
                    if key == 0xf:
                        val = v
                        break
            values.append(val)
        v = {"adresse": "0x%x" % va, "nombre": count,
             "nombre_adresse": "0x%x" % num[0] if num else None,
             "entrees": [{"nom": entry_name(n, fam), "valeur": val}
                         for n, val in zip(nodes, values)]}
        if count_note:
            v["note"] = count_note
        fams.setdefault(fam, {})[var] = v
    out = {}
    for fam in sorted(fams):
        variants = fams[fam]
        sets = [{e["nom"] for e in v["entrees"]} for v in variants.values()]
        union = set().union(*sets)
        inter = set.intersection(*sets) if sets else set()
        out[fam] = {"variantes": dict(sorted(variants.items())),
                    "candidates": sorted(union - inter)}
    sec = {n: {"adresse": "0x%x" % a, "taille": "0x%x" % s}
           for n, (a, _, s) in secs.items() if n in (".data", ".bss", ".data.rel.ro")}
    return {"source": os.path.basename(path), "firmware": "HX400V v2.10",
            "note": "variantes possibles uniquement ; la variante du HX400V se lit avec menu-scan",
            "sections": sec, "familles": out}


def main():
    if len(sys.argv) < 2:
        print(__doc__)
        raise SystemExit(2)
    try:
        res = build(sys.argv[1])
    except (OSError, struct.error, ValueError, IndexError) as ex:
        raise SystemExit("lecture impossible de %s : %s" % (sys.argv[1], ex))
    fams = res.pop("familles")
    head = json.dumps(res, ensure_ascii=False, separators=(",", ":"))[:-1]
    body = ",\n".join(" %s:%s" % (json.dumps(k), json.dumps(v, ensure_ascii=False, separators=(",", ":")))
                       for k, v in fams.items())
    text = head + ',"familles":{\n' + body + "\n}}"
    res["familles"] = fams
    if len(sys.argv) > 2:
        with open(sys.argv[2], "w", encoding="utf-8") as f:
            f.write(text + "\n")
        multi = sum(1 for f in res["familles"].values() if len(f["variantes"]) > 1)
        cand = sum(1 for f in res["familles"].values() if f["candidates"])
        print("%d familles, %d avec plusieurs variantes, %d avec des entrees candidates -> %s"
              % (len(res["familles"]), multi, cand, sys.argv[2]))
    else:
        print(text)


if __name__ == "__main__":
    main()
