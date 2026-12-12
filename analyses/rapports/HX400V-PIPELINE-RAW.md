# DSC-HX400V v2.10 — pipeline image / RAW

Usage personnel. Pas de clés, pas de firmware redistribué. Pas de flash dans cette phase.
La crypto (CIC, RSA/SPK, FDAT, XPD, senser) n’est pas reprise.

Preuves nouvelles de cette passe : enums `SRM_*`, gabarit de nom `.ARW`, absence de RAW dans n16, traducteur de type déjà connu rappelé seulement là où il raccorde le pipeline.

---

## Synthèse

Le pipeline RAW est **partiel et dormant**. Il n’est pas absent.

| Couche | État | Preuve |
|---|---|---|
| Android / PMCA (n16) | absent | aucun `RAW`/`ARW`/`DNG` dans les APK ScalarA (les hits `CFA` sont des faux positifs `CFAusf`) |
| Menu still | JPEG seulement | `view/STILL_IMAGE_QUALITY`, pas d’item RAW |
| Commande de format | RAW **accepté** par le code | `libObj.so` `0x6552a2` : 0, 1 et 2 réussissent |
| Réglage vivant du type | forcé à JPEG | backup `0x01070013` = `00` |
| Modes still internes | JPG, RAW seul, JPG+RAW, MPO | logs `SRM_ONLY_JPG` / `SRM_ONLY_RAW` / `SRM_JPG_RAW` / `SRM_JPG_MPOBV` |
| Nom de fichier | gabarit `.ARW` à côté de `.MPO` | `libmpr.so` vers `0x6ef23a` |
| Conteneur TIFF/RAW tags | présent | `libmpr.so` `0x78b59a` `TIFF HEADER`, `RAW TAGS` |
| Taille RAW | table calculée, charge utile était 0 | `0x50088` / `0x501bc` ; essai non nul déjà fait, photo restée JPEG |
| DSP Bayer | binaire présent | `/sabin/sa_camdsp_bayer.bin`, en-tête `CAMDSP_B0.00` |
| Buffer Bayer observé au déclenchement | non | aucune capture RAW sur la carte |

Limite **actuelle : logicielle**. Le menu et l’octet `0x01070013` envoient le type 0. Le traducteur ne rejette pas le type 2.

Limite **matérielle : non tranchée**. Le DSP et le gabarit ARW existent. Rien ne prouve qu’un déclenchement sur ce capteur 1/2.3" conserve une trame Bayer complète. Aucune chaîne `12bit`, `14bit`, `DNG` ou `demosaic` dans `libObj.so`, `libmpr.so`, `libmprctrl.so`.

Deux numérotations coexistent. Ne pas les mélanger.

| Espace |  JPEG | JPEG+RAW | RAW seul |
|---|---|---|---|
| Entrée de `pvt_SetStillFormatCmd` (`0x6552a2`) | 0 → code `0xbd` | 1 → `0xbe` | 2 → `0xbf` |
| Log `FileFormat (1 : JPG / …)` chaîne `0xfa5da9` | 1 | 2 | 3 |
| Champ `recMode` loggé à `0xb47c74` | 0 `SRM_ONLY_JPG` | 2 `SRM_JPG_RAW` | 1 `SRM_ONLY_RAW` |

Le log `recMode` est un afficheur (`cmp` puis chaîne). Ce n’est pas le test qui interdit RAW.

---

## Tableau

| Fichier | Offset / symbole | Type | Description | Pertinence RAW | Confiance |
|---|---|---|---|---|---|
| `n16-carved/app/ScalarA*.apk` | — | chaîne | pas de RAW/ARW/DNG | UI Android sans RAW | confirmé |
| `n15-all/lib/viewUnified4.so` | `0x175fcf` `view/STILL_IMAGE_QUALITY` | chaîne | menu qualité JPEG | le menu ne propose pas RAW | confirmé |
| `n15-all/lib/libObj.so` | `0x678bcc` `pvt_ActionSetStillFormat` | fonction | lit taille `0x14d`, ratio `0x14e`, qualité `0x14f`, type `0x150` | point d’entrée du format | confirmé |
| `libObj.so` | `0x678cea` | code | si taille == 4, relit les backup `0x01070015/12/14/13` | le type par défaut vient du backup | confirmé |
| `libObj.so` | `0x6789a4` `pvt_SetStillFormatCmd` | fonction | traduit puis émet `MSGID_SET_STILL_FORMAT_CMD` | envoi du type au still-rec | confirmé |
| `libObj.so` | `0x6552a2` | fonction | `cmp #1` / `cmp #2` ; sinon échec si ≠ 0 | 0, 1 et 2 valides ; 3+ rejetés | confirmé |
| `libObj.so` | `0x6552b0` / `0x6552b4` / `0x6552bc` | code | codes internes `0xbd` / `0xbe` / `0xbf` | RAW = entrée 2 | confirmé |
| `libObj.so` | `0xf0193b` | chaîne | `Invalid modelval filetype` | seulement si le traducteur retourne 0 | confirmé |
| backup 2.10 | `0x01070013` | config | `00`, 1 octet, writable, attr `0x60` | type de fichier vivant = JPEG | confirmé |
| backup 2.10 | `0x01070014` | config | `01` | qualité Fine, même groupe | confirmé |
| `libObj.so` | `0xb47c7a` / `0xb47c86` / `0xb47c92` | code+chaîne | `r3==0` JPG, `==1` RAW seul, `==2` JPG+RAW | le mode RAW est un cas du logger | confirmé |
| `libObj.so` | `0xfdaa27`…`0xfdaacb` | chaîne | `SRM_ONLY_JPG`, `SRM_ONLY_RAW`, `SRM_JPG_RAW`, `SRM_JPG_MPOBV` | énumération still partagée | confirmé |
| `libObj.so` | `0xfa5da9` | chaîne | FileFormat 1 JPG … 3 RAW … 6 3D | second espace de numéros | confirmé |
| `libObj.so` | `0xf6fad7` | chaîne | `DCF_FILE_TYPE_RAW` | type DCF listé | confirmé |
| `n15-extra/lib/libmpr.so` | `0x6ef23a` | chaîne | `\DCIM\%3ldMSDCF\DSC0%04ld.ARW` après le gabarit `.MPO` | le nom de fichier ARW est codé | confirmé |
| `libmpr.so` | `0x78b59a` | chaîne | `TIFF HEADER`, `RAW TAGS`, IFD | writer TIFF des tags RAW | confirmé |
| `libmpr.so` | `0x57d798` `SetStillFileType` | fonction | index 0..7 = main / VGA / vignette | pas le choix RAW | confirmé |
| `n15-extra/lib/libmprctrl.so` | `0x173f4` `CalcStillData_RAW` | fonction | taille conteneur ; payload 0 ⇒ taille 0 | budget, pas le déclencheur | confirmé |
| `libmprctrl.so` | `0x12898` | fonction | `GetEepData(0x3c03b4)==1` | développement / lecture, pas la prise | confirmé |
| `libmprctrl.so` | `0x23a85` | chaîne | Format 0 JPG / 1 JPG_RAW / 2 RAW | même échelle que le traducteur | confirmé |
| `n15-all/lib/libObj.so` | `0xfd8ccd` `rawMainCFAPattern` | chaîne | log du motif CFA | Bayer prévu dans les logs Mcmd | confirmé |
| `nflasha15` `/sabin/sa_camdsp_bayer.bin` | en-tête | binaire DSP | `CAMDSP_B0.00`, 595332 octets | microcode Bayer livré | confirmé |
| `n15-all/lib/libsencore.so` | `C_RAWDATA_CAP` | chaîne | canal usine | dump service, pas un fichier DCIM | confirmé |
| `n15-extra/scenario/CAMERA_SCN_EXTERNAL_RAW_RECORD.so` | `0x7ec` | fonction | message vers `0xdc0000` | sortie RAW externe, pas un ARW | confirmé |
| `libObj.so` / `libmpr.so` / `libmprctrl.so` | — | chaîne | pas de `12bit`, `14bit`, `DNG`, `demosaic` | profondeur et DNG non nommés | confirmé |
| capteur 5184×3888 | backup `0x000502bd` | config | raster still de ce boîtier | géométrie compatible avec un RAW 20 Mpx | confirmé |
| trame Bayer au déclenchement | — | runtime | pas de fichier RAW après les essais de taille et de gate | le buffer réel n’a pas été vu | incertain |

---

## Où le firmware choisit JPEG

Chemin normal, `pvt_ActionSetStillFormat` :

1. Il lit le type dans le paramètre `0x150` (ou, si la taille demandée vaut 4, dans `0x01070013`).
2. Aujourd’hui cette valeur est `0`.
3. `0x6552a2` la traduit en `0xbd` et retourne succès. Ce n’est pas un rejet.
4. Le message part avec le type JPEG. Le logger `recMode` peut afficher `SRM_ONLY_JPG` quand le champ vaut 0.

Le JPEG n’est donc pas un `return` qui aurait retiré RAW. C’est la valeur d’entrée qui vaut 0.

Extrait commenté du traducteur (`libObj.so`) :

```
0x6552a2  cmp   r1, #1
0x6552a8  beq   cas_1          ; 1 → 0xbe, succès
0x6552aa  cmp   r1, #2
0x6552ac  beq   cas_2          ; 2 → 0xbf, succès
0x6552ae  cbnz  r1, rejet      ; 3 et plus → return 0
0x6552b0  movs  r3, #0xbd      ; 0 → JPEG
0x6552bc  movs  r3, #0xbf      ; RAW
0x6552c0  movs  r0, #1
0x6552c4  movs  r0, #0         ; invalide
```

Extrait du logger de mode (`0xb47c74`) : `r3==0` imprime `SRM_ONLY_JPG`, `r3==1` imprime `SRM_ONLY_RAW`, `r3==2` imprime `SRM_JPG_RAW`.

---

## Faisabilité d’un patch personnel

Faisable comme essai logiciel. Pas encore comme firmware flashé.

### Étape 1 — réglage, réversible

Écrire `0x01070013` = `02`, persister, une photo, chercher `DSC*.ARW` sur la carte.

Validation : le traducteur traite 2 comme RAW. L’octet est dans le même groupe que la qualité Fine (`0x01070014` = `01`). Retour : réécrire `00`, ou restaurer le `Backup.bin` d’origine 2.10.

Risque : bas. Si le menu réinjecte 0 à chaque photo, le fichier reste un JPEG et le boîtier ne change pas de firmware.

`0x50088` est déjà non nul sur le boîtier (essai précédent). Le re-mettre à zéro n’est pas nécessaire pour cet essai. Le remettre à zéro après coup évite un budget RAW fantôme.

### Étape 2 — seulement si l’étape 1 reste en JPEG

Patch de `pvt_ActionSetStillFormat` : forcer l’argument type à 2 avant l’appel `0x6789a4`. Recalculer le FDAT avec la clé déjà validée. Flasher. Filet : le `.dat` officiel 2.10, si l’USB de mise à jour répond encore.

Risque : brick si l’image est incohérente ou si le still-rec alloue un buffer que ce capteur ne remplit pas. Pas de retour officiel vers 2.00.

Validation avant flash : désassembler le patch (un `mov` sur le registre du type), comparer le reste de `nflasha15` à l’image d’origine, vérifier le checksum FDAT, ne pas toucher à la signature des puces plus récentes (ce boîtier est un CXD90014, pas une puce signée CXD90045).

### Étape 3 — si un ARW sort mais ne s’ouvre pas

Le gabarit et les tags TIFF sont là. La profondeur (12, 14 ou 16 bits) et le CFA réel (`rawMainCFAPattern`, `RMCFAP.bin`) ne sont pas mesurés. Piste : canal usine `C_RAWDATA_CAP` pour voir le buffer, puis DNG externe. Ce n’est pas un fichier boîtier.

### Si l’étape 2 plante ou n’écrit rien

Le patch firmware n’est plus le bon outil. Le code partagé sait nommer un ARW, mais le ISP de ce compact peut jeter le Bayer avant le writer. Aucune preuve runtime du contraire. Alternative : rester en JPEG, ou dumper un buffer usine sans prétendre que c’est un ARW Sony.
