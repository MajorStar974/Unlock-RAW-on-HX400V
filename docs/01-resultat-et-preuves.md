# 01 — Résultat et preuves

## Le résultat

Le 6 décembre 2026, sur un Sony DSC-HX400V en firmware 2.10 jailbreaké par OpenMemories: Tweak :

| | |
|---|---|
| Réglage modifié | backup `0x01070013` (type de fichier) : `00` → `02`, puis `bk.elf s 0` |
| Effet | chaque déclenchement écrit **un `.ARW` et un `.JPG`** |
| Affichage du boîtier | **« RAW+J »** dans l'écran de prise de vue |
| Après redémarrage | **le réglage tient**, constaté par l'utilisateur **[établi]** (la façon de le vérifier n'a pas été notée) |
| Code modifié | **aucun** (le patch mémoire essayé en premier n'a servi à rien, voir [05](05-journal-du-test-live.md)) |
| Firmware flashé | **non** |

## Les fichiers produits

Référence prise juste avant le déclenchement (par adb, dossier `/mnt/sdcard/DCIM/100MSDCF/`) :
17 fichiers, tous `.JPG`, le plus récent `DSC05211.JPG`, **aucun `.ARW`**.

Après le déclenchement :

```
DSC05212.ARW  DSC05212.JPG
DSC05213.ARW  DSC05213.JPG
DSC05214.ARW  DSC05214.JPG
DSC05215.ARW  DSC05215.JPG
DSC05216.ARW  DSC05216.JPG
DSC05217.ARW  DSC05217.JPG
```

Six paires pour une photo annoncée : probablement le mode rafale, ou plusieurs appuis. **[non vérifié]**

## Vérification de `DSC05217.ARW` [établi]

| Contrôle | Résultat |
|---|---|
| Taille | **21 319 808 octets** |
| 16 premiers octets | `49 49 2a 00 08 00 00 00 13 00 fe 00 04 00 01 00` → en-tête **TIFF petit-boutiste** (`II*\0`), premier IFD à l'offset 8, 19 entrées, la première étant le tag `0xFE` (NewSubfileType), comme dans les ARW Sony |
| Chaînes trouvées dans le fichier | `SONY`, `DSC-HX400V`, `DSC-HX400V v2.10` |
| Conteneur RAW reconnu par `tools/analyse_sortie.py` | oui |

### Analyse détaillée du fichier (rapport de l'utilisateur)

L'utilisateur a ensuite analysé `DSC05217.ARW` et un second ARW, `DSC05218.ARW` (pris à 14:13:31),
en lisant directement les répertoires TIFF et en décodant la trame. Rapport complet :
[`analyses/rapport-raw-utilisateur.md`](../analyses/rapport-raw-utilisateur.md). Points clés
**[établi par ce rapport]** :

| | |
|---|---|
| Structure | TIFF ; 1er répertoire de 19 entrées (aperçu JPEG) ; trame dans un sous-répertoire (tag `0x014A`) de 27 entrées |
| Trame | **5280 × 3924** photosites (bords compris ; zone utile EXIF 5184 × 3888) |
| Compression | code TIFF **32767** = RAW Sony compressé |
| Bits par échantillon (déclarés) | 12 |
| Filtre couleur | Bayer **RGGB** (motif CFA 2×2 : 0, 1, 1, 2) |
| Taille de la trame | **20 718 720 octets = exactement 5280 × 3924**, soit **1 octet par photosite** ; elle va jusqu'au dernier octet du fichier |
| Décodage | la trame décodée (algorithme public `sony_arw2`) donne une image cohérente avec le JPEG voisin ; 48 colonnes de noir optique à gauche, moyenne 397,9 |
| Codes décodés | 0 à 2047 (**11 bits**) ; ~1500 à 1700 valeurs distinctes |
| Aperçus intégrés | vignette 160×120 et aperçu JPEG 1440×1080 |

Conséquence : c'est le **RAW compressé avec perte** de Sony, pas un RAW non compressé. Voir
[11](11-raw-sans-perte.md).

Une précision sur ce rapport : il décrit le format comme « un minimum, un maximum et des écarts sur
4 bits ». Dans l'algorithme public `sony_arw2` (dcraw, LibRaw), chaque bloc de 128 bits code 16
photosites de même couleur avec un maximum et un minimum sur 11 bits, **deux index de 4 bits** (position
du maximum et du minimum) et **14 écarts de 7 bits**. Détail au [11](11-raw-sans-perte.md).

## Le JPEG associé (`DSC05217.JPG`)

| | |
|---|---|
| Taille | 5 992 069 octets |
| Dimensions | 5184 × 3888 |
| Marqueurs | `E1 E2 DB C4 C0 DA` |
| Table de quantification Q0 (luminance) | somme **367**, min 1, max 16 |
| Table Q1 (chrominance) | somme **773**, min 2, max 17 |

Ces tables (qualité Fine) servent de **référence** pour le futur test « Extra fine » : si une photo en
Extra fine a des tables à somme plus faible, l'encodeur honore vraiment la qualité supérieure.

Table Q0 relevée :

```
  1   1   1   1   1   1   2   2
  2   2   2   2   2   2   2   5
  3   2   2   3   5   6   5   3
  3   3   5   6   8   6   5   3
  3   5   6   8   8   7   6   5
  6   7   8   9   7   6   6   7
  9   9   8   8   8   9  10   9
  9  10  11  11  11  14  14  16
```

## Ce que ça prouve, et ce que ça ne prouve pas

**Prouvé :**
- Le firmware 2.10 du HX400V contient un chemin RAW **complet et fonctionnel** : capture, traitement,
  écriture d'un ARW signé `DSC-HX400V v2.10`.
- Le blocage était **dans l'interface** : la liste du menu Qualité de ce modèle ne propose pas RAW.
- Le réglage persiste au redémarrage.

**Pas prouvé :**
- Le rendu couleur au développement : le HX400V n'a pas de profil RAW officiel dans les logiciels
  de développement (darktable, RawTherapee, Lightroom).
- Que la recette d'un octet suffise **seule** sur un boîtier jamais modifié : le boîtier de référence
  avait reçu d'autres écritures lors d'essais antérieurs (budgets RAW `0x00050088` / `0x000501bc`,
  gate `0x003c03b4`), dont on ignore si elles étaient encore en place et si elles comptent.
- Le comportement dans tous les modes de prise de vue.

**[avis]** Les rapports d'analyse antérieurs jugeaient le RAW « abandonné » puis « peu probable ».
Le rapport du 5 décembre ajoutait qu'« aucun compact Sony 1/2,3" n'a jamais livré de RAW » : **c'est
faux**. Le Cyber-shot HX99 (2018), lui aussi à capteur 1/2,3", enregistre officiellement le RAW au
format ARW 2.3 (fiche Sony, revue Imaging Resource). Ce qui est vrai : le HX400V, sorti en 2014, n'a
jamais été vendu avec le RAW.
