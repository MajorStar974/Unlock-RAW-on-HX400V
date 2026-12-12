# DSC-HX400V v2.10 — état des lieux

Document unique. Les rapports `HX400V-PIPELINE-RAW.md`, `HX400V-ETAPE1-PROPAGATION.md`, `HX400V-CONTRADICTIONS.md`, `HX400V-BLOB-BAYER.md` restent en archive. Celui-ci les remplace pour la lecture.

Crypto (CIC, RSA/SPK, FDAT, XPD, senser) : close, non reprise. Pas de flash. Pas d’écriture de réglage dans cette passe.

VA = offset fichier pour `libObj.so` (`.text` Addr = Off = `0x1a15b0`).

## Ce qui est établi

| Point | Statut | Preuve |
|---|---|---|
| Traducteur de type `0x6552a2` accepte 0, 1, 2 → `0xbd` / `0xbe` / `0xbf` | confirmé | `libObj.so` |
| `0x01070013` = `00` dans le backup 2.10 | confirmé | dump JSON, 1 octet, writable |
| `pvt_ActionSetInitLiro` `0x67c968` lit cet octet et appelle `0x6789a4` | confirmé pour le corps | `0x67c9be`, `0x67c9d4` |
| Cette fonction n’a ni export, ni `BL`, ni littéral `0x67c968`/`0x67c969`, ni `movw #0xc968` / `movt #0x0067` | confirmé | `readelf -Ws` : `NO_DYNSYM_MATCH` ; comptes 0 |
| `0x67dca6` est le seul `bl` vers `0x678bcc` ; il passe `r5`, pas l’immédiat 4 | confirmé | scan BL ; `0x67dca4 mov r1, r5` |
| Le `cmp r3, #4` est à `0x678c2c`, sur le paramètre `0x14d` | confirmé | `0x678c1c movw r2, #0x14d` |
| Six sites `libmpr.so` pointent le suffixe `.ARW` à `0x6ef23a` | confirmé | deux tests (`0x72d9a`), quatre copies de suffixe (`0x72d78`) |
| Aucun de ces six n’est le `sprintf` `\DCIM\%3ldMSDCF\DSC0%04ld.ARW` | confirmé | le pointeur vise le `.` final |
| `sa_camdsp_bayer.bin` : 595332 octets, SHA-256 `c9b9c483f16ba5b12c095cebfb54ae96f831f79c637889db731e99fb6c99ed89`, magic `CAMDSP_B0.00` à `0x14` | confirmé | dump debugfs |
| Même enveloppe que `SAJPGE` / `SAJPGD` / `SA_FRC2` (`0x91130aaa`, magic à `+0x14`) | confirmé | en-têtes |
| Aucun `RGGB`/`BGGR`/`GRBG`/`GBRG`/`demosaic` dans le blob ni dans `nflasha15.ext2` | confirmé | comptes 0 |
| Le mot `bayer` compte 0 dans le blob | confirmé | |
| Carte après les essais : uniquement des `.JPG` | confirmé | 38 fichiers, 0 `.ARW` |

## Ce qui n’est pas établi

| Point | Statut |
|---|---|
| `InitLiro` s’exécute | non prouvé (aucun appelant direct) |
| `0x01070013` est lu au déclenchement | non prouvé ; un getter `0x77de68` a des appelants dans `model/CAMERA` (`HX400V-CONTRADICTIONS.md`) |
| La valeur comparée à 4 à `0x678c2a` vaut 4 sur une photo | non prouvé (runtime) |
| Le blob `/sabin/sa_camdsp_bayer.bin` démosaïque | non prouvé ; l’absence des mots `RGGB` / `demosaic` ne tranche pas un microcode |
| Un `.ARW` de prise est produit par un `sprintf` identifié | non prouvé |
| Tables de quantification Annex K dans `SAJPGE_U0x02` ou `libObj.so` | non trouvées (voir plus bas) |
| Paramètres effectifs du JPEG Fine (DQT, 4:2:0) sur une photo de ce boîtier | non mesurés dans cette passe (caméra absente, JPEG non conservé) |
| Écrire `0x01070014` = `02` change l’encodeur | non prouvé |

## Retiré des rapports précédents

| Affirmation retirée | Pourquoi |
|---|---|
| Pipeline « dormant » | nuancé le 18 nov. 2026 : `InitLiro` n’a pas d’appelant ; le getter `0x77de68` en a, dans `model/CAMERA` |
| `sa_camdsp_bayer.bin` comme moteur Bayer | le nom est l’entrée ext2 `0x319b218` ; le corps n’a aucun marqueur Bayer |
| `CAMDSP_B0.00` comme preuve Bayer | magic de ce blob seulement ; voisins : `SAJPGE_U0x02`, `SAJPGD_U0x01`, `SA_FRC2_0x00` |
| `C_RAWDATA_CAP` comme observable | entrée de table `libsencore.so` `0x1e60c`, pas une commande shell |
| `InitLiro` comme chemin actif | code mort apparent |
| `0x78b59a` comme writer de tags à la prise | bloc d’erreurs de parse IFD |
| Les six renvois `.ARW` comme création du fichier de prise | tests ou copie de suffixe |

## Artefacts

### Crypto

Close. Non repris.

### Suffixe `.ARW` — `libmpr.so` `0x6ef23a`

À `0x6ef210` : `CF\DSC0%04ld.MPO` puis `\DCIM\%3ldMSDCF\DSC0%04ld.ARW`. `0x6ef23a` est le `.ARW` final.

| Instruction | Fonction | Rôle |
|---|---|---|
| `0x327a84` | `0x327a1c` | extension puis chemin `DCIM` |
| `0x348e26` | `0x348b24` | extension puis `dfs::Move dstPath` |
| `0x349e3c` | `0x349df0` | copie du suffixe |
| `0x50f778` | `0x50f710` | extension puis chemin `DCIM` |
| `0x6810be` | `0x680e64` | `bl 0x72d9a` puis `cmp` |
| `0x68920a` | `0x688ddc` | `bl 0x72d9a` puis `cmp` |

### `pvt_ActionSetInitLiro` `0x67c968`

Corps confirmé. Appelants : 0. Statut : code mort apparent.

### `0x01070013` / `0x678c2c`

Lu sans clamp dans `InitLiro` (aucun `BL` direct), et dans `pvt_ActionSetStillFormat` seulement si `r3==4`. Le seul `BL` vers cette fonction (`0x67dca6`) ne passe pas 4. Un troisième corps, `0x77de68`, renvoie l’octet et a des appelants dans `model/CAMERA`. Contenu runtime de `0x14d` : non prouvé. Une photo après écriture ne nomme pas le lecteur.

### `sa_camdsp_bayer.bin`

| | |
|---|---|
| Taille | 595332 |
| SHA-256 | `c9b9c483f16ba5b12c095cebfb54ae96f831f79c637889db731e99fb6c99ed89` |
| Magic | `CAMDSP_B0.00` à `0x14` |
| Entropie moyenne | 5,60 (pas un flux à entropie 8) |
| Marqueurs Bayer | absents |
| Famille d’en-tête | identique aux blobs JPEG et FRC (`0x91130aaa`) |

### `nflasha15.ext2` (154075136 octets)

`RGGB` `BGGR` `GRBG` `GBRG` `demosaic` : 0. `rawMainCFAPattern` : 5. `.ARW` : 2. `sa_camdsp_bayer.bin` : 1.

## JPEG encodeur

Blobs déjà extraits de `/sabin/` :

| Fichier | Taille | SHA-256 |
|---|---|---|
| `sa_jpeg_enc_1unit.bin` | 22404 | `be63812a7367b6e9492bf8cbbe50f2a32b02f97774d710e05ef60b27ff0cc8dd` |
| `sa_jpeg_dec_1unit.bin` | 11012 | `9268d022c1e4bbfb230b7bb4ab58e5f00610fd940c5bc177e975608af98c976f` |

Magic encodeur : `SAJPGE_U0x02` à `+0x14`, second magic `JPGENC_U0x00` à `+0x34`. Décodeur : `SAJPGD_U0x01`, `JPGDEC_U0x00`.

Recherche des 8 premiers coefficients Annex K luminance (`16,11,10,16,24,40,51,61`), chrominance (`17,18,24,47,99,…`) et zigzag (`16,11,12,14,12,10,16,14`) : **NONE** dans les deux blobs, dans `libObj.so` et dans `libmprctrl.so`.

Chaînes `4:4:4`, `4:2:2`, `4:2:0` : non trouvées dans ce passage sur ces fichiers.

Qualité nommée dans `libmprctrl.so` `0x23a85` :

```
[Quality]:0(STD)/1(FINE)/2(EXFINE)
```

Même triplet dans les logs `libObj.so` : `JPG_QUALITY_STD`, `JPG_QUALITY_FINE`, `JPG_QUALITY_EXFINE`. Le traducteur `0x65527c` a des branches pour 0, 1 et 2.

Backup `0x01070014` = `01` (1 octet, writable, attr `0x60`), même groupe que `0x01070013`. Ça coïncide avec l’indice 1 = FINE du log. Ce n’est pas une table de quantification.

`viewUnified4.so` `0x175fcf` : `view/STILL_IMAGE_QUALITY`. Les mots `FINE` / `STD` / `EXFINE` ne sont pas dans `viewUnified4.so` ni `viewUnified7.so`. Les APK `ScalarA*.apk` n’ont pas d’entrée qualité photo (les hits « fine » sont des phrases d’interface sans rapport).

| Question | Réponse | Statut |
|---|---|---|
| Tables DQT effectives du Fine actuel | non lues sur un JPEG de cette carte dans cette passe | non prouvé |
| Tables Annex K dans le blob encodeur | absentes aux motifs cherchés | confirmé pour ces motifs |
| Trois niveaux STD / FINE / EXFINE dans le log still | oui | confirmé |
| Le menu du HX400V affiche EXFINE | texte absent des `.so` de vue et des APK | non prouvé |
| Écrire `0x01070014` = `02` change le fichier | le traducteur qualité accepte 2 ; le budget EXFINE `TGT` et `MAX` est à 0 sur les 20 combinaisons (`HX400V-EXFINE.md`) | non prouvé |

`sdmon.elf` nomme des messages, sans ID backup associé dans cette passe : `MSG_PARAM_ID_CAMERA_PARAMETER_JPEG_QUALITY` (`0xa6f9`), `DRO_MODE`, `DRO_LEVEL`, `HDR_MODE`, `CONTRAST`, `SATURATION`, `SHARPNESS`. Ce sont des noms de messages. Pas une commande `bk` ni une plage.

Réglages dont l’écriture service est déjà démontrée sur ce boîtier : la forme `bk r` / `bk w` / `bk s 0`. Ça a été fait pour d’autres ID. L’effet photo de `0x01070014` = `02` n’est pas démontré. Hors action ici.

## Autres flux

| Flux | Verdict | Preuve |
|---|---|---|
| MPO | nom de fichier dans le firmware ; aucun `.MPO` sur la carte (38 `.JPG`, 0 autre extension au dernier relevé). Pas d’échantillon, pas de second JPEG mesuré. Piste non exploitable avec les artefacts présents | `libmpr.so` près de `0x6ef210` ; liste DCIM |
| Rafale | pas de conteneur distinct identifié | non prouvé |
| Vidéo | symboles AVCHD / XAVC (`GetMediaTransferRateXAVC`, `BKID_MPR_SYS_AVCHD_REC_SUPPORT`, `BKID_MPR_SYS_XAVC_REC_SUPPORT`). Pas de mode intra-only ni d’export d’image fixe trouvé. Pas un substitut de photo | chaînes ci-dessus |
| Preview plein format / autre canal que `C_RAWDATA_CAP` | non trouvé dans cette passe. `C_RAWDATA_CAP` reste l’entrée de table déjà écartée | — |

## Post-traitement externe

Le fichier le plus propre attesté sur la carte est le JPEG tel quel (`DSC05143.JPG`, 4910938 octets, en-tête `ffd8 ffe1` Exif). Rien dans cette passe ne montre un flux moins compressé.

Pipeline hors firmware, sans ré-encodage JPEG :

1. Copier le `.JPG` sans le réenregistrer depuis un logiciel qui recompresserait.
2. Travailler en TIFF ou PNG 16 bits. La conversion n’ajoute pas d’information ; elle évite une seconde quantification si on réexporte.
3. Conserver l’Exif à part (`exiftool -TagsFromFile`) avant un outil qui le jette.
4. Déblocage et deringing : réglage léger. Un réglage fort invente des détails. Ce n’est pas réversible vers un Bayer.
5. Ne pas ré-exporter en JPEG si le but est de garder le fichier le moins abîmé. Le master reste le JPEG d’origine plus, si besoin, un TIFF 16 bits de travail.

Gain : pas de bits capteur en plus. Gain réel : ne pas ajouter une compression.

## Synthèse gain / risque

| Piste | Fichier | Gain vs JPEG Fine actuel | Difficulté | Risque | Réversible |
|---|---|---|---|---|---|
| Ne rien faire | JPEG actuel | nul | faible | aucun | oui |
| Copier le JPEG et travailler en 16 bits sans ré-encoder | JPEG + TIFF de travail | pas de bits en plus ; pas de perte ajoutée | faible | aucun | oui |
| MPO, rafale, vidéo, preview | — | non montré | — | — | — |
| Forcer EXFINE (`0x01070014` = 2, ou les budgets `0x0005`) | les deux champs EXFINE `TGT` et `MAX` sont à 0 (`HX400V-EXFINE.md`) | non prouvé | un seul octet laisse l’autre sortie à 0 | faible si on revient aux octets d’origine | oui, mais non interprétable |
| Patch firmware | — | hors périmètre | — | brick | non |

## Confiance des points nouveaux

| Point | Statut |
|---|---|
| SHA-256 et taille des blobs JPEG | confirmé |
| Annex K absent des motifs cherchés dans l’encodeur, le décodeur, `libObj.so`, `libmprctrl.so` | confirmé |
| Log qualité `0 STD / 1 FINE / 2 EXFINE` à `0x23a85` | confirmé |
| `0x01070014` = `01` | confirmé |
| Menu ou APK expose EXFINE | non prouvé |
| DQT réel du Fine de ce boîtier | non mesuré ici |
| MPO moins compressé | non prouvé ; pas de fichier |
| Vidéo exploitable en photo | non prouvé ; codecs nommés seulement |
| Post-traitement 16 bits sans ré-encodage | méthode externe, pas un fait firmware |
