# 03 — Activer (et désactiver) le RAW

## Avant tout : noter l'état et sauvegarder

La recette ne change **qu'un seul octet** du backup, et sa valeur d'origine est connue (`00`).
Restaurer est donc trivial. Prends quand même ces deux précautions :

1. **Note l'état actuel** :
   ```sh
   bk.elf r 1070013     # type de fichier (00 = JPEG seul)
   bk.elf r 1070014     # qualité JPEG (01 = Fine)
   bk.elf r 1070316     # sélecteur de liste du menu (11 sur le HX400V, ne pas toucher)
   ```
2. **Sauvegarde le backup complet** avec ton outil habituel (les sessions de novembre utilisaient le
   mode service de pmca-console). Sur le boîtier de référence, l'export `Backup-210.json` du projet
   montre les budgets RAW et la gate encore à `0`, soit très probablement l'état d'avant les essais
   de novembre. **[inféré]**

## Recette manuelle (telnet)

```sh
telnet 192.168.0.30
```

Puis, dans le shell root du boîtier :

```sh
bk.elf r 1070013          # doit afficher 00
bk.elf w 1070013 02       # type de fichier = RAW+JPEG
bk.elf s 0                # synchronise le backup (rend l'écriture persistante)
bk.elf r 1070013          # doit afficher 02
```

Sortie attendue de l'écriture : `id:01070013 size:1 data:02,` puis `done` pour la synchronisation.

Prends une photo : l'écran affiche « RAW+J » et la carte reçoit un `.ARW` et un `.JPG`.

## Retour au JPEG seul

```sh
bk.elf w 1070013 00
bk.elf s 0
```

## Version automatisée (depuis le PC)

Le script `tools/raw_exfine_live.py` se connecte par telnet et fait les mêmes commandes, en affichant
l'état avant et après.

Lire l'état (aucune écriture) :

```bash
python3 -I tools/raw_exfine_live.py status --host 192.168.0.30
```

Activer le RAW :

```bash
python3 -I tools/raw_exfine_live.py raw-on --yes --host 192.168.0.30
```

Revenir au JPEG seul :

```bash
python3 -I tools/raw_exfine_live.py raw-off --yes --host 192.168.0.30
```

Sans `--yes`, les commandes d'écriture refusent de s'exécuter. Avant chaque écriture, l'outil
enregistre les valeurs actuelles dans `sauvegardes-hx400v/` sur le PC (et n'écrit rien s'il ne peut
pas les lire) ; après, il relit et vérifie. `restore-saved --yes` remet les valeurs d'avant (voir
[12](12-retour-arriere-et-securite.md)). `status` affiche aussi les valeurs
écrites lors d'essais antérieurs sur le boîtier de référence (budgets RAW `0x00050088` /
`0x000501bc`, gate `0x003c03b4`), pour garder la trace de l'état complet.

Exemple de sortie du 6 déc. 2026 (commande `set-raw`, qui fait exactement la même chose que
`raw-on`) :

```
AVANT :
  filetype (0x01070013) : bk.elf r 1070013 -> id:01070013 size:1 data: 00,
  qualite  (0x01070014) : bk.elf r 1070014 -> id:01070014 size:1 data: 01,
  selecteur (0x01070316) : bk.elf r 1070316 -> id:01070316 size:1 data: 11,
bk.elf w 1070013 02 -> id:01070013 size:1 data:02,
bk.elf s 0 -> done
APRES :
  filetype (0x01070013) : bk.elf r 1070013 -> id:01070013 size:1 data: 02,
  ...
```

## Vérifier le résultat

1. Prendre **une** photo en mode vue par vue.
2. Lister la carte par adb :
   ```bash
   adb -s 192.168.0.30:5555 shell ls /mnt/sdcard/DCIM/100MSDCF/
   ```
   Un `DSCxxxxx.ARW` doit apparaître à côté du `DSCxxxxx.JPG`.
3. Rapatrier et contrôler :
   ```bash
   adb -s 192.168.0.30:5555 pull /mnt/sdcard/DCIM/100MSDCF/DSC05217.ARW .
   ```
   ```bash
   python3 -I tools/analyse_sortie.py DSC05217.ARW
   ```
   Le script reconnaît le conteneur RAW (extension et en-tête TIFF `II*\0`).
4. Ouvrir l'ARW dans darktable ou RawTherapee pour contrôler l'image. Attention : un visionneur qui
   ne sait pas décoder l'ARW affiche seulement l'aperçu intégré de 1440×1080 (voir
   `analyses/rapport-raw-utilisateur.md`).

Le détail du mécanisme et un protocole pour un autre boîtier sont dans
[10](10-fonctionnement-et-reproduction.md).

## Ce qui peut désactiver le RAW sans prévenir

- **Changer la qualité dans le menu** (Fine ↔ Standard) réécrit très probablement le type de fichier
  à `00`. Relancer `raw-on` ensuite. **[inféré, non testé]**
- **Réinitialiser les réglages** du boîtier : les attributs `HAS_RESET_3` et `HAS_RESET_4` de
  `0x01070013` laissent penser qu'il revient alors à `00`. **[inféré]**
- Le redémarrage, lui, **ne le désactive pas**. **[établi]**

## Valeurs connues du type de fichier

| Valeur | Effet |
|---|---|
| `00` | JPEG seul (réglage d'usine) **[établi]** |
| `02` | **RAW + JPEG**, affiché « RAW+J » **[établi]** |
| `01` | **RAW seul** **[établi, 9 déc. 2026 : essai de l'utilisateur]**, comme le prévoyait l'analyse statique ([docs/13 §2.4](13-raw-au-menu-natif.md)). ⚠️ En RAW seul, le boîtier peut annoncer « plus de place » même sur une grande carte (budget de taille RAW à `0`) ; le RAW s'enregistre, revenir à Fine efface le message. RAW+JPEG évite ce bug. **[établi]** |
