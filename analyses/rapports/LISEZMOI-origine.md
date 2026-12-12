# Sorties REA — DSC-HX400V

| Fichier | Contenu |
|---|---|
| `HX400V-RAW-OBTENU.md` | **RÉSULTAT (6 déc. 2026) : RAW obtenu.** Recette d'un octet (`bk.elf w 1070013 02`), automatisation, limites, ce qui reste à vérifier, index de tout ce qui a été trouvé |
| `COMPTE-RENDU-ET-PLAN.md` | **À lire en premier.** Compte rendu complet (architecture, RAW, EXFINE, ce qui est possible ou non, glossaire) et plan en phases avec arbre de décision |
| `HX400V-EXFINE-FAISABILITE.md` | **Synthèse finale.** Verdict : ni prouvé ni réfuté par l'analyse statique ; patch minimal d'un octet (§6) et protocole de test live en 9 étapes (§7), outil dans `labo/outils/exfine_live_test.py` |
| `HX400V-EXFINE.md` | Détail historique de la piste : menu valeur 2 = JPEG Extra fine, inhibit `0x9a`, budgets `TGT` et `MAX` à 0 |
| `BKID-IMAGING-DATSZ.txt` | 161 ID de tailles JPEG nommés dans `PrintStillBackup` |

La piste RAW a **abouti le 6 déc. 2026** (voir `HX400V-RAW-OBTENU.md`). `HX400V-RAW-COMMENT-FAIRE.md` et les passages `decomp/RAW-*.md` restent en archive.

Les notes crypto et le premier passage RAW restent dans `a-analyser/firmware-hx400v-v210/decomp/`.
