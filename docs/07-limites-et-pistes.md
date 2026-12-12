# 07 — Limites, ce qui reste à vérifier, et pistes

## 1. À vérifier, dans l'ordre

| # | Test | Pourquoi | Comment |
|---|---|---|---|
| 1 | **Relever les écritures des essais de novembre** | Elles sont peut-être la condition cachée du succès | `raw_exfine_live.py status` (affiche `0x00050088`, `0x000501bc`, `0x003c03b4`) |
| 2 | **Le budget RAW est-il nécessaire ?** | Sans réponse, la recette n'est pas prouvée sur un boîtier vierge | Remettre `0x00050088` à `00000000` (noter l'ancienne valeur), synchroniser, photographier, puis restaurer. Idem `0x000501bc`. Réversible |
| 3 | Une photo en **vue par vue** | Lever le doute sur les 6 paires | Mode vue par vue, un appui, compter les fichiers |
| 4 | **Développer un ARW** | La trame a été décodée par l'utilisateur (`analyses/rapport-raw-utilisateur.md`) ; reste le rendu couleur, sans profil officiel | darktable, RawTherapee : couleurs, balance des blancs |
| 5 | ~~Changer la qualité au menu~~ | **Fait le 9 déc.** : choisir Fine remet le type à `00` (RAW coupé) ([docs/13 §4.4](13-raw-au-menu-natif.md)) | — |
| 6 | ~~Valeur `01`~~ | **Fait le 9 déc.** : RAW seul, confirmé par l'utilisateur | — |
| 6 bis | **Bug « plus de place » en RAW seul** | Le 9 déc., après le passage en RAW seul (`0x01070013 = 01`), le boîtier a annoncé « plus de place » malgré une carte de 64 Go ; le RAW s'enregistrait quand même, et revenir à Fine a réglé l'affichage. **[établi, utilisateur]** Cause probable : en RAW seul il n'y a pas de JPEG pour estimer la taille, et le budget de taille RAW (`0x00050088`) est à `0` (§2). **[inféré]** | Poser le budget RAW à `c6 99 00 00` (valeur de novembre), ou préférer RAW+JPEG |
| 6 ter | **Extra fine (`0x01070014 = 02`)** | Jamais testée sur le boîtier. Effet inconnu. **[non vérifié]** | Relire les budgets EXFINE de la taille utilisée avant tout essai |
| 7 | **Modes** de prise de vue | Auto intelligent, panorama, scènes peuvent refuser le RAW | Un déclenchement par mode |
| 8 | **Rafale** | 21 Mo par vue : tampon, débit de carte | Rafale de 10, temps d'écriture |
| 9 | **HDR auto avec le type `02`** | Le menu peut effacer le RAW, ou la capture peut l'ignorer | [docs/16](16-hdr-et-raw.md) §4 : menu DRO / HDR auto, puis `status`, une vue |

**[avis]** Le test 2 est le plus important pour quiconque voudrait reproduire la recette sur un autre
HX400V.

## 2. Extra fine (« mieux que Fine »)

Avec le RAW disponible, cette piste devient secondaire. Ce qu'on sait :

- Le menu Type02 ne propose pas Extra fine (même cause que le RAW).
- `setValue(2)` écrit qualité `2` ; `Exchg_JpgInfo` la transmet au DSP sans la modifier.
- Les budgets de taille Extra fine (un couple TGT/MAX par taille et ratio, par exemple L 3:2 :
  `0x00050013` / `0x00050012`) valent `0` pour les 20 combinaisons. Ça peut empêcher l'allocation.

Test :

```sh
bk.elf w 1070014 02     # qualité = Extra fine
bk.elf s 0
```

Puis deux photos de la même scène sur pied (Fine, puis Extra fine) et :

```bash
python3 -I tools/analyse_sortie.py fine.JPG extrafine.JPG
```

Tables plus faibles qu'en Fine (Q0 = 367, Q1 = 773, voir [01](01-resultat-et-preuves.md)) : gain réel.
Tables identiques : l'encodeur ignore la qualité 2. Retour : `bk.elf w 1070014 01 ; bk.elf s 0`.

## 3. Faire apparaître RAW dans le menu natif

Non nécessaire (le réglage tient et l'écran affiche « RAW+J »). Une voie réversible a été trouvée et
outillée, **pas encore testée en direct** : remplacer en mémoire la liste gardée par le nœud racine du
menu (deux mots de données) par la liste Type01 (RAW, RAW+JPEG, Fine, Standard). Voir
[docs/13](13-raw-au-menu-natif.md) et `menu-probe` / `menu-raw` / `menu-restore`.

Les autres voies restent écartées :

- **Changer le sélecteur `0x01070316`** (`0x00`, ou `> 0x1e`, donnerait la liste Default). Mais il est
  marqué READ_ONLY et `0x11` sert probablement d'identité de modèle ailleurs dans le firmware. Ne pas
  le toucher sans avoir cartographié tous ses lecteurs.
- **Patcher la mémoire avant la construction des menus** au démarrage : course contre le démarrage
  d'`im.elf`, et un échec peut figer le boîtier. À éviter.

## 4. « Réécrire le logiciel au complet »

**Impossible**, et inutile :

- Les mises à jour sont signées par Sony (RSA-2048), et la signature est vérifiée par le chemin de mise
  à jour ; la clé privée n'est pas disponible (`COMPTE-RENDU-ET-PLAN.md` §6.1). Un rapport plus ancien
  (`HX400V-PIPELINE-RAW.md`, « étape 2 ») envisageait encore de recalculer l'enveloppe FDAT et de
  reflasher, en notant le risque de brick ; cette piste n'a jamais été tentée et le compte rendu du
  20 novembre la classe impossible. Intervenir avant la vérification de signature demanderait une
  faille dans la chaîne de démarrage, jamais analysée dans ce projet.
- Le traitement d'image vit dans des microcodes DSP fermés : on ne pourrait pas le réécrire.
- Le chemin RAW est **déjà là** : il ne manquait qu'un réglage.

Ce qui est réaliste :

| Option | État | Ce que ça apporte |
|---|---|---|
| A. Script depuis un PC (`raw_exfine_live.py raw-on/raw-off/status`) | **Fait** | Suffit, puisque le réglage tient au redémarrage |
| B. Application sur la caméra (cadre OpenMemories, comme Tweak) | À construire | Un interrupteur RAW dans le boîtier, sans PC. **[inféré]** Tweak modifie déjà des réglages du backup pour ses propres fonctions ; partir de ses sources, trouver la classe qui accède au backup, y ajouter `0x01070013` |
| C. Vérifier le même réglage sur d'autres compacts Sony de la même génération | Idée | Le code RAW est probablement commun ; d'autres modèles cachent peut-être la même possibilité **[avis]** |

## 5. Limites connues

- Validé sur **un seul boîtier**, firmware **2.10**.
- Le menu Qualité n'affiche toujours que Fine et Standard.
- Une réinitialisation des réglages remet probablement le JPEG seul (`HAS_RESET_3`).
- L'ARW est la trame Bayer **compressée avec perte** par le pipeline Sony (codes de 11 bits). Pour un
  RAW sans perte, voir [11](11-raw-sans-perte.md).
