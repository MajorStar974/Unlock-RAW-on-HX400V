# 16 — HDR et RAW

Étiquettes : **[établi]** · **[inféré]** · **[non vérifié]** · **[avis]**.

Reprise du 7 décembre 2026, après la remise en RAW+JPEG (`0x01070013 = 02`) sur le boîtier.
Le firmware n'est pas dans ce dépôt. Le 7 décembre, `wrapperDroHdr.so` a été lu sur le boîtier
(9 064 octets, non conservés ici) et l'octet HDR a été écrit.

## 0. En bref

- Le menu que le HX400V appelle DRO / HDR auto est la famille `DRO_Auto_HDR`. Ses valeurs, lues
  dans la propriété `0xf` de chaque nœud : **arrêt `0`**, **optimiseur de plage `1`**, **HDR auto `7`**.
  **[établi, statique]**
- Le cran d'exposition du HDR auto (auto, 1,0 à 6,0 EV) est une autre liste, `AutoHDR`. La carte
  n'a pas de propriété `0xf` pour ces entrées : le nombre d'IL n'est pas dans le même champ.
  **[établi pour l'absence de `0xf` ; le lieu de la valeur est non vérifié]**
- Le réglage persistant lu par `WrapperDroHdr::getDroHdr` (mode 2, hors dual-rec) est
  `0x01070775`, un octet. La valeur `05` est celle qui ressort comme l'énumération 7, le nœud
  **Auto HDR**. **[établi : désassemblage de `wrapperDroHdr.so` sorti du boîtier le 7 déc.]**
- Le 7 décembre, sur le boîtier en RAW+JPEG, cet octet est passé de `01` à `05`, puis synchronisé.
  `0x01070013` est resté `02`. L'écran n'a pas été relu ensuite. **[établi pour l'écriture]**
- Le HDR auto de Sony assemble plusieurs vues en un JPEG. Le RAW débloqué ici est une seule trame.
  Rien dans le firmware déjà lu ne fabrique un ARW fusionné. **[inféré]**

## 1. Trois « HDR » différents

| Nom dans le firmware | Ce que c'est | Valeur connue |
|---|---|---|
| `DRO_Auto_HDR` | le menu DRO / HDR auto de la prise de vue | Off `0`, D-Range Optimizer `1`, Auto HDR `7` |
| `AutoHDR` | le sous-choix d'écart (auto, 1,0 à 6,0 EV) | propriété `0xf` absente de la carte |
| `SceneSelection` / `BackLightHDR` | une scène « contre-jour HDR », pas le menu ci-dessus | `11` dans Default et Type07 |
| `painterlyHDR` | un effet d'image (faible / normal / fort) | propriété `0xf` absente |
| `DROadvBracket` | un mode d'entraînement, entrées `DROHigh` / `DROLow` | propriété `0xf` absente |

**[établi, statique]** pour les noms et les valeurs citées. La carte ne retient que la propriété
`0xf` (`tools/map_menus.py`). Une entrée à `null` peut porter sa valeur sous une autre clé.

Le HX400V n'utilise pas forcément la liste Default de chaque famille. `menu-scan` le dirait sur le
boîtier. Pour `DRO_Auto_HDR` il n'y a qu'une liste, donc pas de variante cachée. **[établi, statique]**

## 2. Où le traitement vit

- **DRO, une vue.** Le microcode `sa_bdro2_bdex.bin` (magic `SA_BDRO20x01`,
  `HX400V-DSP-BLOBS.md`) porte le nom du DRO. C'est un traitement d'une image, du même ordre qu'une
  courbe sur le JPEG. Il ne dit pas qu'il tourne quand on écrit un ARW. **[établi pour le fichier ;
  inféré pour le rôle]**
- **HDR auto, plusieurs vues.** Le menu va jusqu'à 6 EV d'écart. Sur les compacts Sony de cette
  génération, ce mode prend plusieurs expositions et n'en garde qu'un JPEG fusionné. **[inféré]**
  Le chemin RAW déjà observé (`02` → un `.ARW` et un `.JPG` de même numéro) est une seule prise.
- **Effet Android.** `libcameraseq.so` contient `HDR_DEVELOP`, à côté de `ART_EFFECT_DEVELOP` et
  `RAWIMG_ADDITION_NR_DEVELOP`, sur le DSP Diadem, plus l'événement `CAMERASEQ_EVENT_RAW_CAPTURE`
  (`HX400V-ANDROID-CAMERA.md`). Ce rapport classe cette bibliothèque dans les filtres d'applications,
  pas dans le menu de prise de vue n15. `HDR_DEVELOP` n'est donc pas le réglage `DRO_Auto_HDR`.
  **[établi pour les chaînes ; inféré pour la séparation des deux HDR]**

## 3. Ce que ça implique pour le RAW déjà activé

Le choix Fine dans le menu Qualité réécrit le type de fichier à `0` (`docs/13` §4.4). Le `setValue`
de `DRO_Auto_HDR` n'a pas été décompilé : on ne sait pas s'il fait la même chose. **[non vérifié]**

Deux issues possibles, à départager par une photo :

| Fichiers après une vue en HDR auto, type de fichier relu à `02` | Lecture |
|---|---|
| un `.ARW` et un `.JPG` | le RAW est resté ; l'ARW est une seule trame, le JPEG peut être la fusion |
| un `.JPG` seul, type relu à `00` | le menu a effacé le RAW, comme Qualité |
| un `.JPG` seul, type relu à `02` | la capture HDR ignore le type de fichier |
| plusieurs `.ARW` | le boîtier a gardé les vues séparées : non prédit par ce qu'on a lu |

**[avis]** L'optimiseur de plage (`1`) a plus de chances de cohabiter avec un ARW : il ne demande
qu'une vue. Le HDR auto (`7`) remplace le JPEG par une fusion. Dans les deux cas, l'ARW, s'il sort,
reste la trame du capteur, pas un fichier HDR.

## 4. Écriture du 7 décembre

`WrapperDroHdr::setDroHdr` ne touche pas le backup : il envoie la valeur au modèle (élément `0x18`).
`getDroHdr`, quand on lui demande la copie persistante hors dual-rec, lit `0x01070775`.

| Octet `0x01070775` | Énumération relue | Nœud du menu |
|---|---|---|
| `05` | 7 | Auto HDR |
| `01` (valeur d'avant) | 3 | un cran d'optimiseur, pas « arrêt » |

Commande faite, puis `bk.elf s 0` : `01` → `05`. Relecture : `05`, et `0x01070013` toujours `02`.
Le menu à l'écran n'a pas été contrôlé : il garde peut-être l'ancienne valeur jusqu'à une réouverture
ou un redémarrage.

Retour : `bk.elf w 1070775 01` puis `bk.elf s 0`.

## 5. Déclencheur Wi-Fi, le même soir

`WebApiLauncher.sh` lance `orb-server -p 10000`. Le processus a démarré (pid 2925) sur le réseau
local, mais `/proc/net/tcp` n'a jamais montré le port 10000. Les seules écoutes étaient telnet
23 et adb 5555. L'interface `http://…:10000/sony/camera` (citée par `index.html` du boîtier) a
refusé la connexion. Le processus a été arrêté. Le mode « Commande via smartphone », qui crée le
réseau propre du boîtier, n'a pas été ouvert : c'est lui qui est censé publier ce port.

