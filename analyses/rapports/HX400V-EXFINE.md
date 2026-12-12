# DSC-HX400V — la piste EXFINE (JPEG), analyse

Usage personnel. Pas d'écriture de backup, pas de flash. Lecture statique Ghidra + lecture des `Backup-2.json` (2.00) et `Backup-210.json` (2.10, maj officielle déjà faite).

Binaire : `libmprctrl.so` (même fichier que `RAW-TROISIEME-PASSAGE.md`), fonction `MprCtrlStillMgr::CalcStillData_JPG` (Ghidra `0x26d48`, appelée par `CreateStillData`, même structure que pour le RAW).

---

## 1. Ce qui existe dans le firmware

Les chaînes `[Quality]:0(STD)/1(FINE)/2(EXFINE)` apparaissent **13 fois**, dans tous les modes (STILL, PANORAMA, MOVIE, Trim, RedEye, Focus, Paint, PbCap). EXFINE n'est pas un vestige isolé : c'est un troisième niveau systématiquement prévu partout où STD/FINE existent.

Plus fort : `PrintStillBackup` (`0x1982c`) a une première boucle de 120 entrées, soit 20 combinaisons taille × ratio × les six champs `STD|FINE|EXFINE` × `TGT|MAX`. Le pas est de 16 octets : identifiant, nom, identifiant, nom. Cette table est `BKID-IMAGING-DATSZ.txt`. EXFINE y a sa ligne `TGT` et sa ligne `MAX` pour chaque combinaison, au même rang que STD et FINE. Le RAW, lui, n'a que les deux identifiants `0x50088` et `0x501bc`, lus à part.

## 2. Ce que `CalcStillData_JPG` en fait

```c
*param_6 = 0; *param_7 = 0;
if (local_2c[0] != 0) {        // local_2c[0] = valeur backup de l'ID "TGT"
    *param_6 = ...;             // sortie A : calculée seulement si TGT != 0
}
if (local_30 != 0) {           // local_30 = valeur backup de l'ID "MAX"
    *param_7 = ...;             // sortie B : calculée seulement si MAX != 0
}
```

Deux coupures indépendantes, une par ID. Contrairement au RAW (un seul `raw`, donc une seule coupure qui annule les deux sorties à la fois), ici TGT et MAX peuvent être coupés **séparément**.

## 3. Valeurs lues (Backup-210.json, même lecture sur Backup-2.json)

Relecture du 18 nov. 2026 : les noms viennent des enregistrements de `PrintStillBackup`, pas d'un décalage d'une colonne. Une première rédaction de ce paragraphe avait inversé TGT et MAX, et décrit un `EXFINE_MAX` rempli. Ce n'est pas le backup.

Sur les 20 combinaisons de la première boucle :

| Champ | Résultat |
|---|---|
| `STD_TGT` et `STD_MAX` | tous deux non nuls sur 13 combinaisons, tous deux à 0 sur les 7 autres |
| `FINE_TGT` et `FINE_MAX` | même partage 13 / 7 |
| `EXFINE_TGT` et `EXFINE_MAX` | **0 pour les 20/20** |

Les 7 zéros de STD et de FINE sont les combinaisons déjà vides pour les deux qualités. EXFINE est vide aussi sur les 13 combinaisons où STD et FINE sont remplis.

Exemple L 3:2, backup 2.10 :

| ID | Nom | Valeur |
|---|---|---|
| `0x00050017` | `JPG_L_3_2_STD_TGT` | 4979 |
| `0x00050016` | `JPG_L_3_2_STD_MAX` | 7966 |
| `0x00050015` | `JPG_L_3_2_FINE_TGT` | 7607 |
| `0x00050014` | `JPG_L_3_2_FINE_MAX` | 9724 (`fc 25 00 00`) |
| `0x00050013` | `JPG_L_3_2_EXFINE_TGT` | 0 |
| `0x00050012` | `JPG_L_3_2_EXFINE_MAX` | 0 |

Le 9724 est `FINE_MAX` du L, recopié sur plusieurs ratios. `FINE_TGT` du L 3:2 vaut 7607. `0x00050012` est `EXFINE_MAX`, pas `EXFINE_TGT`.

**Vérification indépendante (18 nov. 2026, après relecture de Grok) :** la correction ci-dessus a été recontrôlée par un chemin séparé avant d'être acceptée, pas prise telle quelle. `BKID-IMAGING-DATSZ.txt` — déjà dans le dépôt depuis une passe antérieure, extrait directement de `PrintStillBackup`, jamais modifié depuis — donne les mêmes six ID que la correction de Grok (`0x50012`…`0x50017`), en un bloc contigu. L'ancienne table (celle qui donnait `EXFINE_MAX = 0x5001d`) casse cette contiguïté sur le dernier champ, seule anomalie du genre sur les 20 combinaisons — signature d'un décalage dans le pairage nom/ID de cette ancienne lecture, pas une divergence réelle entre deux tables. **Cause racine établie le 20 nov. 2026** : c'est la *même* table (`.data.rel.ro`, fichier `0x328e8`, 60 enregistrements de 16 octets `{id TGT, nom, id MAX, nom}`) ; l'ancienne lecture, au pas de 8 octets, démarrait en `0x3297c`, soit `0x94 ≡ 4 (mod 16)` après le début réel, donc associait chaque nom à l'ID de l'enregistrement suivant. Confirmé de bout en bout par la table d'index de `GetStillDataInfo` (`qualité + 3·crop + 6·ratio + 30·taille` → enregistrement), qui envoie la qualité `2` sur la ligne EXFINE — voir `firmware-src/hx400v-bkid`. Relecture de `Backup-210.json` avec les ID corrigés : `EXFINE_TGT = 0x50013` → **0 (vide)**, `EXFINE_MAX = 0x50012` → **0 (vide)**. Les deux champs sont bien vides, confirmé par une troisième source indépendante.

## 4. Lecture

Aucune fonction `IsExfineSupported` ni chaîne `QualitySupport` dans `libmprctrl.so`. Le traducteur de `libObj.so` accepte l'index 2 (§6). Le budget de taille, lui, est vide des deux côtés : `CalcStillData_JPG` laisse la sortie A à 0 si le champ TGT vaut 0, et la sortie B à 0 si le champ MAX vaut 0. Pour EXFINE, les deux entrées sont à 0, donc les deux sorties restent à 0. C'est le même genre de court-circuit que le payload RAW à 0, sur les deux champs à la fois.

Quelle sortie sert à l'enregistrement, et laquelle au compteur de vues, n'est toujours pas vu dans `CreateStillData`. Les deux champs étant nuls, cette distinction ne rend pas le budget EXFINE utilisable.

**Ce que ce passage ne montre pas encore :**

- Si une sortie à 0 empêche l'enregistrement EXFINE, ou seulement un affichage.
- Qui affiche l'entrée. `setValue(2)` envoie déjà qualité 2 et type JPEG (§10). Le masque est l'inhibit `0x9a`.
- Écrire un seul des deux identifiants laisse l'autre à 0. Pour que les deux sorties puissent devenir non nulles, il faut remplir `EXFINE_TGT` et `EXFINE_MAX`. Sur le L 3:2, ce sont `0x00050013` et `0x00050012`. Pas testé, pas écrit.

## 5. Comparaison avec l'ancien dossier ETAT-DES-LIEUX (JPEG quality, 0x0107xxxx)

L'investigation précédente (`HX400V-ETAT-DES-LIEUX.md`) cherchait la qualité côté `libObj.so`, identifiants `0x01070013` / `0x01070014`. `pvt_ActionSetInitLiro` (`0x67c968`) n'a pas d'appelant direct. Ce n'est pas tout le groupe `0x0107` : le getter `0x77de68` lit `0x01070013` et a des appelants dans `model/CAMERA` (`HX400V-CONTRADICTIONS.md`, étape 1). La table `BKID_IMAGING_DATSZ_JPG_*` est le sous-système `0x0005`. Aucun lien statique n'a été montré entre elle et `0x01070013` / `0x01070014`.

## 6. Le traducteur `0x65527c` (`libObj.so`), désassemblé

Fichier `n15-all/lib/libObj.so`, désassemblage rizin direct (pas de `aa`, lecture brute à l'adresse donnée par `ETAT-DES-LIEUX.md`) :

```
0x65527c  cmp   r1, #1
0x65527e  push  {r7, lr}
0x655280  add   r7, sp, #0
0x655282  beq   0x65528e        ; r1 == 1
0x655284  cmp   r1, #2
0x655286  beq   0x655296        ; r1 == 2
0x655288  cbnz  r1, 0x65529e    ; r1 hors {0,1,2}
0x65528a  movs  r3, #0xba       ; r1 == 0
0x65528c  b     0x655298
0x65528e  movs  r3, #0xbb       ; r1 == 1
0x655290  mov   r0, r1          ; r0 = 1
0x655292  str   r3, [r2]
0x655294  pop   {r7, pc}
0x655296  movs  r3, #0xbc       ; r1 == 2
0x655298  str   r3, [r2]
0x65529a  movs  r0, #1
0x65529c  pop   {r7, pc}
0x65529e  movs  r0, #0
0x6552a0  pop   {r7, pc}
```

`r1 ∈ {0,1,2}` écrit `0xba` / `0xbb` / `0xbc` et revient avec `r0 = 1`. Le cas 1 s'arrête à `0x655294` : il ne tombe pas sur `0xbc`. Aucune lecture de backup dans cette fonction. L'index 2 y est accepté au même titre que 0 et 1.

Les libellés STD / FINE / EXFINE sont ceux du journal `[Quality]:0(STD)/1(FINE)/2(EXFINE)`. Cette fonction n'écrit que les trois constantes.

`IsStillRawDevelopmentSupport` refuse selon un octet backup. Ce traducteur ne le fait pas. Le refus éventuel d'EXFINE est dans le budget à zéro du §4, pas dans ce `cmp`.

## 7. Conclusion combinée (§3 + §6)

Le traducteur `0x65527c` accepte 2. `CalcStillData_JPG` reçoit ensuite un couple EXFINE dont les deux identifiants backup valent 0, donc ses deux sorties restent à 0. Une rédaction précédente concluait qu'il n'y avait pas de verrou et que seul un compteur d'affichage était vide. Cette lecture s'appuyait sur un `EXFINE_MAX` rempli, qui n'est pas dans le backup.

Le menu qui n'affiche pas EXFINE est un fait d'interface séparé (`CautionConfig.so`, §4). Il ne remplace pas le budget nul.

## 8. L'appelant de `0x65527c`, trouvé

Recherche par scan brut des encodages Thumb `BL` (pas besoin d'une analyse Ghidra complète sur les 20 Mio, qui a échoué deux fois dans cette session — le décompilateur Ghidra plante sur ce binaire précis, « Decompiler executable may not be compatible », vraisemblablement une limite mémoire du bac à sable, pas un problème du binaire). **Un seul appelant** dans tout `libObj.so` : `0x678a8a`.

```
0x678a82  mov    r0, r4
0x678a84  mov    r1, r8        ; r8 = la valeur de qualité à appliquer
0x678a86  add.w  r2, r7, 0x3c  ; &sortie
0x678a8a  bl     0x65527c      ; traducteur STD/FINE/EXFINE
0x678a8e  cbnz   r0, 0x678aa0  ; succès -> branche d'application
0x678a90  ldr    r1, [...]     ; échec -> chaîne "Invalid modelval quality"
...
0x678aa0  add.w  r0, r7, 0xc
0x678aa4  ldr    r1, [r7, 0x3c]
0x678aa6  blx    0x19c270      ; applique la valeur traduite
0x678ab2  add.w  r2, r7, 0xc
0x678ab6  blx    0x19daa8      ; notifie / stocke
```

C'est la fonction qui traite réellement `PARAMID_DATA_STILL_FORMAT_QUALITY` à l'exécution (confirmé par la chaîne d'erreur elle-même : `"Invalid modelval quality"`, lue à l'adresse calculée depuis le literal pool). Elle traduit la valeur reçue, et **si la traduction réussit (ce qui est le cas pour 0/1/2 de façon strictement identique, §6), elle applique la valeur sans autre condition.** Le message d'erreur ne sort que pour une valeur hors de `{0,1,2}` — jamais spécifiquement pour `2`.

Le même squelette est répété quatre fois dans `pvt_SetStillFormatCmd` : taille `0x65522a` puis message `0x9578` (`0x678a0a`), ratio `0x655252` puis `0x9579` (`0x678a4a`), qualité `0x65527c` puis `0x957a` (`0x678a8a`), type `0x6552a2` puis `0x957b` (`0x678aca`).

À ce niveau, `pvt_SetStillFormatCmd` applique une qualité 2 si `r8` vaut 2. `setValue(2)` dans le menu est précisément cet envoi : type de fichier 0 (`0x150`) et qualité 2 (`0x14f`). Le budget `CalcStillData_JPG` reste à 0 tant que les deux identifiants EXFINE sont nuls. Le menu, lui, ne propose pas la valeur 2 tant que l'inhibit `0x9a` répond oui (§10).

## 9. Prochaine étape

La piste RAW est abandonnée. Il reste deux conditions indépendantes pour Extra fine :

1. Lever l'inhibit `0x9a` (`WrapperSettingUtil::isInhOn`). `0x9c` est le même test pour Standard, Fine et Extra fine. Standard et Fine sont au menu, donc `0x9c` est déjà faux sur ce boîtier. Le test qui reste est `0x9a`. En cas d'échec de la requête, `isInhOn` renvoie inhibé.
2. Remplir les deux budgets de la combinaison visée. Sur le L 3:2 : `0x00050013` (`EXFINE_TGT`) et `0x00050012` (`EXFINE_MAX`). Le 9724 de référence est `FINE_MAX` (`0x00050014`). `FINE_TGT` du L 3:2 vaut 7607. Un seul des deux à non-zéro laisse l'autre sortie de `CalcStillData_JPG` à 0.

Ces budgets sont des tailles de fichier. Ils ne sont pas une table de quantification. Après une photo en qualité 2, comparer les DQT du JPEG à celles d'un Fine du même cadrage.

## 10. L'énumération du menu, lue dans le code

Fichiers : `n15-full/lib/cmn_view_processDataMgr.so`, `wrapperImageQuality.so`, `wrapperSettingUtil.so`. La valeur du menu n'est pas 0 = Standard, 1 = Fine, 2 = Extra fine.

`CmnViewProcessDataElementCustomImageQuality::setValue` (`0x65f1c`) accepte 0 à 4 et écrit deux paramètres. `0x150` est le type de fichier, `0x14f` est la qualité. Les mêmes couples ressortent de `WrapperImageQuality::_getImageQualityByModelValue` (`0x15b0`), qui les range dans l'énumération interne 1 à 5. `CautionConfig.so` nomme les nœuds `StlImageQualityRAW_JPEG`, `ExtraFine`, `Fine`, `Standard`.

| Valeur menu | Type `0x150` | Qualité `0x14f` | Nom |
|---|---|---|---|
| 0 | 1 (JPEG+RAW) | 1 (Fine) | RAW+JPEG |
| 1 | 2 (RAW) | 1 (Fine) | RAW |
| 2 | 0 (JPEG) | 2 (Extra fine) | Extra fine |
| 3 | 0 (JPEG) | 1 (Fine) | Fine |
| 4 | 0 (JPEG) | 0 (Standard) | Standard |

`getValue` (`0x6623c`) relit les paramètres `0x158` et `0x157` et reconstruit la même table. Ce ne sont pas les identifiants écrits par `setValue`. Les nombres coïncident. Le stockage commun n'est pas démontré.

`isValueGrayedOut` (`0x65e80`) appelle `WrapperSettingUtil::isInhOn(ViewBaseProduct*, unsigned)` (`wrapperSettingUtil.so` `0x2f9c`). Le retour vrai grise l'entrée. La requête envoie l'identifiant en paramètre `0x101`, avec `0x102 = 0xc8`, et considère l'entrée inhibée si la réponse vaut `0xc8` ou si la requête échoue.

| Valeur menu | Inhibits testés |
|---|---|
| 0 RAW+JPEG | `0x9d` |
| 1 RAW | `0x9e` |
| 2 Extra fine | `0x9c`, puis `0x9a` |
| 3 Fine | `0x9c`, puis `0x99` |
| 4 Standard | `0x9c`, puis `0x98` |

`0x9c` couvre les trois JPEG. Il ne peut pas être le masque d'Extra fine seul, puisque Fine et Standard s'affichent. Le masque propre à Extra fine est `0x9a`. Les deux entrées RAW ont leurs inhibits `0x9d` et `0x9e`. Elles ne font pas partie de cette piste.
