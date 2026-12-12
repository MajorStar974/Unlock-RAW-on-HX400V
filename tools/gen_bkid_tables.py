#!/usr/bin/env python3
"""Génère firmware-src/hx400v-bkid/src/tables.rs depuis libmprctrl.so (v2.10).

Deux tables statiques, lues telles quelles :
  - JPG_RECORDS : 60 enregistrements de 16 octets {id TGT, ptr nom, id MAX, ptr nom}
    (ELF VA 0x3a8e8 = Ghidra DAT_0004a8e8, section .data.rel.ro, fichier 0x328e8)
  - JPG_INDEX   : 120 entrées de 8 octets {aux, indice d'enregistrement}
    (ELF VA 0x2de6c = Ghidra DAT_0003de6c, section .rodata, VA == offset fichier)
usage : gen_bkid_tables.py [libmprctrl.so] [sortie.rs]"""
import struct, sys, os
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))   # rea/ du projet d'origine
lib = sys.argv[1] if len(sys.argv) > 1 else ROOT + '/labo/a-analyser/firmware-hx400v-v210/n15-full/lib/libmprctrl.so'
out = sys.argv[2] if len(sys.argv) > 2 else ROOT + '/firmware-src/hx400v-bkid/src/tables.rs'
if not os.path.exists(lib):
    sys.exit("libmprctrl.so introuvable (%s) : passer son chemin en argument" % lib)
if not os.path.isdir(os.path.dirname(os.path.abspath(out))):
    sys.exit("dossier de sortie absent (%s) : passer un fichier de sortie en 2e argument" % out)
d = open(lib, 'rb').read()
REC, IDX, NREC, NIDX = 0x328e8, 0x2de6c, 60, 120

def cstr(a):
    return d[a:d.find(b'\0', a)].decode('ascii')

lines = ['// Fichier GÉNÉRÉ par labo/outils/gen_bkid_tables.py — ne pas éditer à la main.',
         '// Source : libmprctrl.so DSC-HX400V v2.10 (voir hx400v-bkid/README.md).', '',
         'use crate::JpgRecord;', '',
         'pub static JPG_RECORDS: [JpgRecord; %d] = [' % NREC]
for r in range(NREC):
    ia, pa, ib, pb = struct.unpack_from('<IIII', d, REC + 16 * r)
    lines.append('    JpgRecord { tgt_id: 0x%08x, tgt_name: "%s", max_id: 0x%08x, max_name: "%s" },' % (ia, cstr(pa), ib, cstr(pb)))
lines += ['];', '', '/// (aux, indice d\'enregistrement) ; position = qualité + 3*crop + 6*ratio + 30*taille',
          'pub static JPG_INDEX: [(u32, u8); %d] = [' % NIDX]
for i in range(NIDX):
    aux, rec = struct.unpack_from('<II', d, IDX + 8 * i)
    assert rec < NREC
    lines.append('    (%d, %d),' % (aux, rec))
lines.append('];')
open(out, 'w').write('\n'.join(lines) + '\n')
print('écrit', out, NREC, 'enregistrements,', NIDX, 'entrées d\'index')
