#!/usr/bin/env python3
"""Génère firmware-src/hx400v-inh/src/rows.rs : lignes de DefInh::sm_refTbl (libSysDef.so v2.10)
pour les features du menu qualité d'image (0x98..0x9e). Table complète : 1282 features x 103 mots u32,
VA 0x1b574 (.data Addr 0x1b570 / Off 0x13570 -> fichier 0x13574).
usage : gen_inh_rows.py [libSysDef.so] [sortie.rs]"""
import struct, os, sys
ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))   # rea/ du projet d'origine
lib = sys.argv[1] if len(sys.argv) > 1 else ROOT + '/labo/a-analyser/firmware-hx400v-v210/n15-full/lib/libSysDef.so'
out = sys.argv[2] if len(sys.argv) > 2 else ROOT + '/firmware-src/hx400v-inh/src/rows.rs'
if not os.path.exists(lib):
    sys.exit("libSysDef.so introuvable (%s) : passer son chemin en argument" % lib)
if not os.path.isdir(os.path.dirname(os.path.abspath(out))):
    sys.exit("dossier de sortie absent (%s) : passer un fichier de sortie en 2e argument" % out)
d = open(lib, 'rb').read()
BASE, NW, NF = 0x13574, 0x67, 0x502
FEATURES = list(range(0x98, 0x9f))
lines = ['// GÉNÉRÉ par labo/outils/gen_inh_rows.py depuis libSysDef.so (DefInh::sm_refTbl) — ne pas éditer.',
         'pub const WORDS: usize = %d;' % NW, 'pub const FEATURE_ID_MAX: u32 = %d;' % NF,
         'pub static ROWS: [(u32, [u32; %d]); %d] = [' % (NW, len(FEATURES))]
for f in FEATURES:
    row = struct.unpack_from('<%dI' % NW, d, BASE + 4 * NW * f)
    lines.append('    (0x%x, [%s]),' % (f, ', '.join('0x%08x' % w for w in row)))
lines.append('];')
open(out, 'w').write('\n'.join(lines) + '\n')
print('écrit', out, len(FEATURES), 'lignes')
