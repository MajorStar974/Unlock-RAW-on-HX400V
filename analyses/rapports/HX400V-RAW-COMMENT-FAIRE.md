# DSC-HX400V — comment un RAW pourrait sortir

Piste abandonnée. La suite est Extra fine : `HX400V-EXFINE.md`.

Usage personnel. Ne pas redistribuer le firmware, les clés, ni `Backup.bin`.
Aucun flash n’a été fait. Les essais déjà faits sont des octets de réglages, réversibles.

Décompilateur : Ghidra 12.1.4 (REA) sur `libmprctrl.so`, plus Capstone sur `libObj.so` et `libmpr.so`.
Image analysée : updater officiel v2.10. Réglages lus sur le boîtier en 2.10.

Dossier des preuves : `labo/output/`. Table des tailles JPEG : `BKID-IMAGING-DATSZ.txt`.

---

## 1. Ce que les photos ont déjà tranché

Deux essais réversibles, deux JPEG, zéro `.ARW` / `.SR2` / `.DNG`.

| Essai | Octet | Avant | Après | Photo | Résultat |
|---|---|---|---|---|---|
| Gate « développement RAW » | `0x003c03b4` | `00` | `01` | `DSC05142.JPG` | JPEG 4,9 Mo |
| Taille de charge utile RAW | `0x00050088` et `0x000501bc` | `00 00 00 00` | `c6 99 00 00` = entier 39 366 ; `<< 10` donne 40 310 784 octets, soit 5184×3888 en 16 bits | `DSC05143.JPG` | JPEG 4,9 Mo |

La carte ne contient que des `.JPG` (38 au dernier relevé). Le firmware 2.10 n’a pas été modifié. Les backups d’origine du 15 novembre 2026 restent hors de ce dépôt.

Ces deux octets ne sont pas le choix du déclencheur. Le premier répond « est-ce que je sais développer un RAW ». Le second remplit une table de tailles. Le déclencheur, lui, envoie encore un type de fichier JPEG.

---

## 2. Le choix se fait dans une commande, et RAW y est accepté

Fonction `pvt_ActionSetStillFormat`, `libObj.so` fichier `0x678bcc`.
Elle lit cinq paramètres, puis appelle `pvt_SetStillFormatCmd` (`0x6789a4`).

| Paramètre UI | ID de message | Champ objet | Rôle |
|---|---|---|---|
| taille | `0x14d` | `+0x444` | L / M / S / VGA, ou `4` = « Default Format » |
| ratio | `0x14e` | `+0x44c` | 3:2, 4:3, 16:9, 1:1 |
| qualité | `0x14f` | `+0x448` | Standard / Fine / Extra fine |
| type de fichier | `0x150` | `+0x450` | JPEG / JPEG+RAW / RAW |
| backup | `0x189` | `+0x158` | contrôle backup |

Si la taille demandée vaut **4**, la fonction ignore le menu et relit quatre octets backup, dans cet ordre :

| Rôle | ID backup | Valeur actuelle | Attribut |
|---|---|---|---|
| taille | `0x01070015` | `00` | writable, `0x60` |
| ratio | `0x01070012` | `00` | writable, `0x60` |
| qualité | `0x01070014` | `01` (Fine) | writable, `0x60` |
| **type de fichier** | **`0x01070013`** | **`00`** | writable, `0x60` |

`01` sur la qualité colle au réglage Fine du boîtier. Ce groupe est le réglage still courant, pas un compteur.

Ensuite `pvt_SetStillFormatCmd` traduit chaque valeur. Le traducteur du type de fichier est `libObj.so` `0x6552a2` :

| Valeur entrée | Code interne | Retour | Lecture du log firmware |
|---|---|---|---|
| `0` | `0xbd` | succès | JPG |
| `1` | `0xbe` | succès | JPG+RAW |
| `2` | `0xbf` | succès | RAW |
| autre | — | échec `0` | « Invalid modelval filetype » |

Le modèle **accepte RAW**. La valeur `2` a une branche à part, elle n’est pas rejetée. Les messages « Issued ObjCamera::MSGID_SET_STILL_FORMAT_CMD » et « Quality FileType » sont à `0xf019a5` et `0xf01994`. Les ID de message envoyés au still-rec sont `0x9578` (taille), `0x9579` (ratio), `0x957a` (qualité), `0x957b` (type de fichier).

Le menu `view/STILL_IMAGE_QUALITY` ne propose que la qualité JPEG. Il n’envoie donc jamais `2`. Le traducteur, lui, est prêt.

---

## 3. Ce qui avait été pris pour le RAW, et qui ne l’est pas

### `SetStillFileType` (`libmpr.so` `0x57d798`)

La commande refuse un index > 7 et écrit trois drapeaux. Les tables d’octets, index 0 à 7 :

| Index | `+0x28` main | `+0x29` VGA | `+0x2a` vignette |
|---|---|---|---|
| 0 | 0 | 0 | 0 |
| 1 | 0 | 0 | 1 |
| 2 | 0 | 1 | 0 |
| 3 | 0 | 1 | 1 |
| 4 | 1 | 0 | 0 |
| 5 | 1 | 0 | 1 |
| 6 | 1 | 1 | 0 |
| 7 | 1 | 1 | 1 |

Les logs disent `main`, `VGA`, `thumb`. C’est « quelles images JPEG écrire » (plein format, VGA, vignette), pas JPEG contre RAW. Le message d’erreur est `MPR STILL TYPE [0-7]`.

### `IsStillRawDevelopmentSupport` (`libmprctrl.so` `0x12898`)

```c
GetEepData(0x3c03b4, 1, &b);
return b == 1;
```

Développement d’un RAW déjà pris (lecture), pas le déclencheur. Passé à `01` sur le boîtier : la photo suivante est restée un JPEG.

### `CalcStillData_RAW` (`libmprctrl.so` `0x173f4`)

Appelé au démarrage par `CreateStillData`, sans regarder le menu :

```c
CalcStillData_RAW(this, 0x50088, ...);   /* BKID_IMAGING_DATSZ_RAW */
CalcStillData_RAW(this, 0x501bc, ...);   /* BKID_IMAGING_DATSZ_APSC_RAW */
```

`Exchg_Byte` est `valeur << 10`. Si la charge utile vaut 0, les deux tailles de fichier sortent à 0. On les a mises à 39 366 Kio. `CreateStillData` peut donc calculer un conteneur non nul. Le déclencheur n’a pas changé de format : `DSC05143.JPG` est un JPEG.

`0x501bc` est la variante APS-C. Ce compact n’a pas de capteur APS-C. Le nom est dans le binaire (`BKID_IMAGING_DATSZ_APSC_RAW`, chaîne à `0x261c6`) parce que la bibliothèque est partagée.

### Table `PrintStillBackup`

`MprCtrlStillMgr::PrintStillBackup` (`0x1982c`) parcourt 161 paires d’ID nommées `BKID_IMAGING_DATSZ_*`. Liste complète : `BKID-IMAGING-DATSZ.txt`. Ce sont des tailles JPEG (L/M/S, ratios, Fine, APS-C JPEG, DualRec, GolfShot). Aucun nom RAW dans cette table. Les tailles RAW sont les deux ID lus à part, `0x50088` et `0x501bc`.

Le log de format, dans la même bibliothèque (`0x23a85`) :

```
[Format]:0(JPG)/1(JPG_RAW)/2(RAW)/3(S3)/4(S3_SMV)
[Quality]:0(STD)/1(FINE)/2(EXFINE)
[Size]:0(L)/1(M)/2(S)/3(VGA)
```

Ça correspond aux valeurs que le traducteur de `libObj.so` accepte.

---

## 4. Chaîne réelle, du menu au fichier

```
Menu view/STILL_IMAGE_QUALITY          qualité JPEG seulement
        │
        ▼
pvt_ActionSetStillFormat               libObj.so 0x678bcc
        │  taille, ratio, qualité, type
        │  si taille == 4 : lit 0x01070015 / 12 / 14 / 13
        ▼
pvt_SetStillFormatCmd                  0x6789a4
        │  traducteur type 0x6552a2 : 0, 1 et 2 sont valides
        │  message 0x957b = type de fichier
        ▼
still-rec / HAPI
        ├─ REQ_SEQUENCE_RAW_CAPTURE    présent (mangling HapiLib)
        ├─ INFO_NOTIFY_RAW_CAPTURE     ticket
        └─ INFO_NOTIFY_JPEG_FILE       adresses physiques, chemin pris aujourd’hui
        ▼
DCF : noms rodata JPEG, puis MPO, puis RAW (`0xf6faae`)
flags 1 / 2 / 4 : ordre non nommé dans les 36 octets de `Exchg_DcfFileType`
MIME arw, sr2, srf
```

`Invalid modelval filetype` (`0xf0193b`) n’est émis que si la valeur n’est pas 0, 1 ou 2. Envoyer 2 au traducteur `0x6552a2` ne tombe pas dans cette erreur. Ça ne dit pas que le déclencheur envoie 2.

---

## 5. Écriture de `0x01070013`

Une version précédente de ce paragraphe proposait d’écrire `02` puis de conclure sur la carte. Ce n’est pas un essai concluant.

`02` est la valeur que le traducteur `0x6552a2` mappe vers `0xbf`. L’octet est writable. Trois corps le lisent (`HX400V-CONTRADICTIONS.md`, étape 1) :

- `InitLiro` `0x67c968`, sans `BL` direct ;
- `pvt_ActionSetStillFormat` `0x678bcc`, seulement si une valeur vaut 4, et son seul `BL` (`0x67dca6`) ne place pas cet immédiat ;
- le getter `0x77de68`, appelé depuis `model/CAMERA`.

Un JPEG ou un `.ARW` après l’écriture ne nomme pas lequel a tourné. Le retour reste de réécrire `00`, ou de restaurer `Backup.bin` d’origine. On ne flash pas pour cet essai. Le `.dat` officiel 2.10 reste le seul filet de réécriture, et seulement si le boîtier accepte encore une mise à jour.

---

## 6. Adresses pour reprendre

| Quoi | Fichier | Adresse fichier |
|---|---|---|
| `pvt_ActionSetStillFormat` | `n15-all/lib/libObj.so` | `0x678bcc` |
| `pvt_SetStillFormatCmd` | `libObj.so` | `0x6789a4` |
| traducteur type 0/1/2 | `libObj.so` | `0x6552a2` |
| `CreateStillData` | `n15-extra/lib/libmprctrl.so` | `0x177c4` |
| `CalcStillData_RAW` | `libmprctrl.so` | `0x173f4` |
| `IsStillRawDevelopmentSupport` | `libmprctrl.so` | `0x12898` |
| `PrintStillBackup` | `libmprctrl.so` | `0x1982c` |
| `SetStillFileType` (main/VGA/thumb) | `n15-extra/lib/libmpr.so` | `0x57d798` |
| notify RAW still-rec | `libObj.so` | xref `0x6401f2` |
| type DCF RAW | `libObj.so` | chaîne `0xf6fad7` |

Ghidra sur `libmprctrl.so`, base image `0x10000` : `CreateStillData` = `0x277c4`, `PrintStillBackup` = `0x2982c`, `PrintStillData` = `0x28828`.

Evidence : `CreateStillData` `ev_beaa54e2bb0454d7da523dab181c66d06e0a85dd28ce22270e405a5ec0db0384`, `PrintStillBackup` `ev_96065bdf417fdf3c6102ac905fb39569628f95f23bf39a346080f4706e630a48`, `CalcStillData_RAW` `ev_d72abe486828d7088f0a354f232602a088abed15298a26a120c98b157a40390f`.
