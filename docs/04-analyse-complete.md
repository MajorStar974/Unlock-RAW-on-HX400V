# 04 — Analyse complète

Comment le RAW était caché, pourquoi un octet a suffi sur le boîtier de référence, et pourquoi les
essais précédents avaient échoué. Le déroulé pas à pas, du réglage au fichier, est au
[10](10-fonctionnement-et-reproduction.md). Les rapports détaillés d'origine sont dans [`analyses/rapports/`](../analyses/README.md).

---

## 1. Architecture du boîtier

```
┌─────────────────────────── DSC-HX400V (SoC CXD90014, BIONZ X) ───────────────────────────┐
│                                                                                          │
│  n15 : Linux 3.0.27                         n16 : Android (monté sous /android)          │
│  ┌───────────────────────────────┐          ┌──────────────────────────────┐             │
│  │ im.elf (PID 144, ~161 threads)│          │ applications PMCA (Tweak…)   │             │
│  │  ├ libObj.so (20 Mo, modèles, │          │ adb :5555                    │             │
│  │  │  séquences, capture)       │          │ carte : /mnt/sdcard/DCIM     │             │
│  │  ├ CautionConfig.so (menus)   │          └──────────────────────────────┘             │
│  │  ├ cmn_view_processDataMgr.so │                                                       │
│  │  ├ wrapperSettingUtil.so      │          DSP : 72 microcodes opaques (/sabin)         │
│  │  ├ libmprctrl.so (still/JPEG) │          ← le vrai traitement d'image                 │
│  │  ├ libBizFw.so, libosal_*.so  │                                                       │
│  │  └ BackupManager (réglages)   │                                                       │
│  └───────────────────────────────┘                                                       │
│  shell root telnet :23 (Tweak), bk.elf, ulogio.elf                                       │
└──────────────────────────────────────────────────────────────────────────────────────────┘
```

- Les mises à jour sont **signées par Sony (RSA-2048)** : pas de firmware modifié possible. **[établi
  dans les rapports d'origine]**
- Le traitement d'image vit dans des **microcodes DSP opaques**. Côté ARM, on ne voit que des appels
  et des paramètres.
- `libObj.so` contient tout le vocabulaire RAW (séquences, notifications, nommage `.ARW`) **[établi]**.
  C'est très probablement du code de plateforme commun à d'autres modèles Sony **[inféré]**.

## 2. Le backup : le magasin de réglages

Le boîtier stocke ses réglages dans un magasin clé → valeur persistant (« backup »).

| Champ | Signification |
|---|---|
| BKID | identifiant 32 bits = sous-système (16 bits hauts) + numéro (`0x0107` = réglages de prise de vue) |
| taille | 1, 2 ou 4 octets en général |
| attribut | `0x01` = **READ_ONLY** ; `0x60` = indicateurs de réinitialisation `HAS_RESET_3` et `HAS_RESET_4`, sans READ_ONLY (écriture vérifiée sur `0x01070013`) |

Lecture et écriture par `bk.elf r|w|s` (voir [02](02-prerequis-et-connexion.md)). Côté code, la
lecture passe par `BackupManager::Bkup_Read(id, &val)`.

Réglages qui comptent ici :

| BKID | Rôle | Valeur dans l'export de novembre | Attribut |
|---|---|---|---|
| `0x01070013` | **type de fichier** | `00` | `0x60` |
| `0x01070014` | qualité JPEG | `01` (Fine) | `0x60` |
| `0x01070316` | sélecteur de la liste du menu Qualité | `11` | `0x01` READ_ONLY |

## 3. Le menu Qualité : là où le RAW était caché

### 3.1 Le sélecteur de liste [établi]

Le menu Qualité est un nœud du cadre de menus (`CmnViewSettingNode`). Ses entrées viennent de
`CmnViewSettingNodeStlImageQuality::_getSubNode` (`CautionConfig.so`, `0x108c90`) :

```
0x108ca0  ldr  r0, =0x01070316          ; BKID du sélecteur
0x108ca8  blx  Bkup_Read                ; V = backup[0x01070316]
0x108cac  cbnz r0, fin                  ; lecture ratée -> rien
0x108cae  ldrb r3, [r7, 7]              ; r3 = V
0x108cb0  cmp  r3, #0x1e
0x108cb2  bhi  Default                  ; V > 30           -> Default
0x108cb8  movs r2, 1 ; lsls r2, r3     ; r2 = 1 << V
0x108cbc  ldr  r3, =0x61a00002
0x108cbe  and.w r3, r2, r3
0x108cc2  cbnz r3, Type01               ; bit présent      -> Type01
0x108cc4  tst.w r2, #0xf0000
0x108cc8  bne  Type02                   ; bits 16 à 19     -> Type02
0x108cca  b    Default                  ; sinon            -> Default
```

| Liste | Entrées | Adresse (GOT) |
|---|---|---|
| Default | RAW, RAW+JPEG, Extra fine, Fine, Standard | `0x19ea5c` |
| Type01 | sans Extra fine | `0x19d4a8` |
| **Type02** | **Fine, Standard** | `0x197558` |

Les libellés des entrées sont repris de `HX400V-EXFINE-GRISE-OU-ABSENT.md`. Ils ne disent pas dans quel
ordre les entrées apparaissent, ni à quelles valeurs de `setValue` (§3.3) elles correspondent.

Sur le HX400V, `V = 0x11 = 17`, et `1 << 17 = 0x20000` tombe dans `0xf0000` : **liste Type02**. Les
entrées RAW, RAW+JPEG et Extra fine ne sont **jamais construites** : elles ne sont pas grisées, elles
n'existent pas dans ce menu.

### 3.2 Patcher le sélecteur en mémoire ne change pas le menu

Pendant le test, l'instruction `cmp r3,#0x1e` a été remplacée en mémoire par `cmp r3,#0` (donc
`V > 0` → Default). L'octet a été relu modifié (`002b`), **mais le menu n'a pas changé** quand
l'utilisateur l'a rouvert. **[établi]**

Explication, confirmée ensuite en statique **[établi]** : `_getSubNode` n'a qu'un appelant, le
constructeur du nœud racine (`0x108d1c`). La liste choisie est rangée dans le nœud (`[+4]` adresse,
`[+8]` nombre) et réutilisée ensuite ; `_getSubNode` n'est jamais rappelé. Ce patch en cours de
session ne sert donc à rien, et un redémarrage l'efface. Un autre patch, sur ces deux champs de
données, en découle : [docs/13](13-raw-au-menu-natif.md).

### 3.3 Ce que ferait le menu s'il proposait RAW [établi, statique]

`CmnViewProcessDataElementCustomImageQuality::setValue` (`cmn_view_processDataMgr.so`, `0x65f1c`) :

| Valeur (nœud) | Type de fichier | Qualité |
|---|---|---|
| 0 « RAW » | 1 | 1 (Fine) |
| 1 « RAW+JPEG » | 2 | 1 (Fine) |
| 2 « Extra fine » | 0 | 2 |
| 3 « Fine » | 0 | 1 |
| 4 « Standard » | 0 | 0 |

`setValue` écrit des copies dans d'autres BKID du sous-système `0x0107` : si
`WrapperSettingUtil::isMR()` est vrai, `0x10708fd`/`0x1070ab1` (type) et `0x1070832`/`0x1070ab2`
(qualité) ; sinon `0x1070aa9` (type) et `0x1070aaa` (qualité). Il envoie ensuite le couple au modèle
(commande `0xf`, paramètres `0x150` = type, `0x14f` = qualité). Détail :
[docs/13 §2.4 et §4.3](13-raw-au-menu-natif.md).

**Ce que le boîtier a tranché** : le type de fichier `02` affiche « RAW+J » et écrit un ARW à côté
d'un JPEG plein format. **[établi, en direct]** La valeur est portée par chaque nœud (propriétés
`0xf`/`0x10` de sa `PropertyList`) : 0 pour le nœud `…QualityRAW`, 1 pour `…QualityRAW_JPEG`
**[établi, statique]**. `setValue(0)` envoie le type 1, `setValue(1)` envoie le type 2. Le type `2`
est donc RAW+JPEG, et le type `1` serait RAW seul **[non vérifié en direct]**.

Les rapports du 15 et du 18 novembre nomment l'entrée `2` du traducteur « RAW seul » et l'entrée `1`
« JPEG+RAW », sur l'échelle de la chaîne `libmprctrl.so` (`0(JPG)/1(JPG_RAW)/2(RAW)`). Cette échelle
est l'inverse du logger `recMode` de `libObj.so` (`0xb47c74` : 0 = JPG, 1 = RAW seul, 2 = JPG+RAW)
et l'inverse du résultat en direct. Les codes internes `0xbd` / `0xbe` / `0xbf` viennent du
désassemblage ; les noms « RAW seul » collés à l'entrée 2 dans ces rapports ne décrivent pas ce que
le boîtier a fait. Détail : [docs/13 §2.4](13-raw-au-menu-natif.md).

### 3.4 Le grisage (piste Extra fine, secondaire)

`isValueGrayedOut` (`cmn_view_processDataMgr.so`, `0x65e80`) teste un code d'inhibition par entrée via
`WrapperSettingUtil::isInhOn` (requête modèle `@M096`) : `0x9d` pour RAW, `0x9e` pour RAW+JPEG,
`0x9c` puis `0x9a` pour Extra fine. Ces codes ne jouent que si l'entrée existe dans la liste, ce qui
n'est pas le cas sur la liste Type02.

## 4. La chaîne de capture

Deux temps distincts : **le réglage du format**, puis, à chaque déclenchement, **la capture**.

```
1) RÉGLAGE DU FORMAT
backup 0x01070013 (type de fichier)
  ├─ pvt_ActionSetInitLiro        libObj.so 0x67c968  lit l'octet et appelle 0x6789a4 ;
  │                               aucune référence vers cette fonction dans le fichier
  ├─ pvt_ActionSetStillFormat     libObj.so 0x678bcc  le lit seulement si la taille demandée vaut 4
  └─ lecteur 0x77de68             (appelé de 0x77f968, 0x781920) : teste seulement 0 / non nul
          ▼  (InitLiro et StillFormat, s'ils s'exécutent)
pvt_SetStillFormatCmd            libObj.so 0x6789a4
  └─ traducteur de type          libObj.so 0x6552a2 : 0 → 0xbd, 1 → 0xbe, 2 → 0xbf ;
                                 autre valeur → « Invalid modelval filetype » (0xf0193b)
     └─ message modèle 0x957b    le format de prise de vue est transmis au modèle

2) À CHAQUE DÉCLENCHEMENT
pvt_ExeStillCaptureStartCmd      libObj.so 0x65b8d0 : transmet le mode de capture au still-rec
          ▼
still-rec + DSP                  microcodes opaques ; notifications distinctes
                                 INFO_NOTIFY_RAW_CAPTURE / INFO_NOTIFY_JPEG_FILE
          ▼
SequenceSequenceRawCaptureEvt    libObj.so 0x368ef4 Begin (séquence REQ_SEQUENCE_RAW_CAPTURE)
          ▼
nommage                          libmpr.so : la chaîne en 0x6ef23a se termine par .ARW
```

Le lien exact entre le message `0x957b` et le choix fait par le still-rec au déclenchement n'a pas été
tracé : le résultat montre seulement que le format réglé est bien appliqué. **[inféré]**

La chaîne en `0x6ef23a` contient le motif DCF et se termine par `.ARW`. Les six références localisées
s'en servent comme suffixe `.ARW`, pas comme `sprintf` du chemin complet
(`HX400V-CONTRADICTIONS.md`). Les fichiers obtenus s'appellent bien `DSC0xxxx.ARW` dans
`DCIM/100MSDCF`. **[établi pour les noms sur la carte ; inféré pour le site de code]**

Les lecteurs et le traducteur ont été cartographiés dès le 15 novembre
(`analyses/rapports/HX400V-ETAPE1-PROPAGATION.md`, `HX400V-CONTRADICTIONS.md`).

- **[établi]** Poser l'octet suffit à faire sortir des ARW, **sans redémarrage** : l'écriture a été
  suivie directement de la photo.
- **[non vérifié]** Lequel des lecteurs a transmis la valeur `2`. Le balayage du fichier ne trouve
  aucune référence à `pvt_ActionSetInitLiro` : pas de `BL`, pas de littéraux `0x67c968` /
  `0x67c969`, pas de paire `movw`/`movt`, y compris dans les sections où une vtable rangerait
  l'adresse (`HX400V-CONTRADICTIONS.md`). Un appel calculé autrement n'est pas montré. Le lecteur
  `0x77de68` ne distingue que zéro et non-zéro : il peut accompagner un affichage, il ne choisit pas
  RAW+JPEG plutôt que RAW seul. Le résultat du 6 décembre (ARW, JPEG plein format, écran « RAW+J »)
  demande un lecteur qui transmet la valeur `2`.
- Le JPEG associé suit son chemin habituel : `Exchg_JpgInfo` (`libmprctrl.so`, `0x1db7c`) recopie les
  paramètres JPEG (dont la qualité) d'une structure à l'autre sans les modifier **[établi pour la
  copie]** ; la suite, jusqu'à l'encodeur, n'est pas visible côté ARM.

### Les budgets de taille

`CalcStillData_RAW` (`libmprctrl.so`, `0x173f4`) lit deux budgets de taille, `BKID_IMAGING_DATSZ_RAW`
(`0x00050088`) et `BKID_IMAGING_DATSZ_APSC_RAW` (`0x000501bc`). Ils valent `0` dans l'export de
novembre. Lors d'un essai du 15-17 novembre, les quatre octets écrits étaient `c6 99 00 00`. En
petit-boutiste, c'est l'entier **39 366**. Dans cette fonction, `Exchg_Byte` décale la valeur de
10 bits (`HX400V-RAW-COMMENT-FAIRE.md`) : 39 366 × 1024 = **40 310 784** octets, soit
5184 × 3888 × 2. Les quatre octets ne sont pas eux-mêmes cette taille : 40 310 784 s'écrit
`00 18 67 02`. **On ne sait pas si ces budgets étaient encore en place le 6 décembre, ni s'ils sont
nécessaires.** L'ARW obtenu fait 21,3 Mo, environ la moitié de la taille après décalage.

Le même mécanisme existe pour Extra fine, avec un couple TGT/MAX par taille et ratio (par exemple
L 3:2 : `0x00050013` / `0x00050012`), tous à `0` (`HX400V-EXFINE-FAISABILITE.md` §1.4).

## 5. Pourquoi les essais précédents avaient échoué

| Essai (15-17 nov.) | Ce qu'il visait | Pourquoi ça ne pouvait pas suffire |
|---|---|---|
| Gate `0x003c03b4` : `00` → `01` (`GetEepData`, `libmprctrl.so` `0x12898`) | « développement RAW » | Concerne la **relecture/développement** d'un RAW, pas la capture |
| Budgets RAW `0x00050088` / `0x000501bc` écrits | taille du conteneur RAW | Pièce en aval : le déclencheur demandait toujours du JPEG |
| `IsStillRawDevelopmentSupport` forcé en RAM | autorisation RAW | Même chose : la demande restait « JPEG » |

Aucun n'avait fait émettre **type de fichier = RAW**.

L'histoire de cette variable est instructive :

| Date | Rapport | Ce qui s'est passé |
|---|---|---|
| 15 nov. | `HX400V-PIPELINE-RAW.md` | « Étape 1 : écrire `0x01070013` = `02`, une photo, chercher `.ARW` » est **proposée** |
| 18 nov. | `HX400V-RAW-COMMENT-FAIRE.md` §5 | la proposition est **retirée** : un résultat ne dirait pas lequel des trois lecteurs a joué, donc « pas un essai concluant » |
| 15-17 nov. | `COMPTE-RENDU-ET-PLAN.md` | les trois essais réellement faits visent la gate, les budgets et une vérification forcée en RAM : tous JPEG |
| 20 nov. | `COMPTE-RENDU-ET-PLAN.md` | RAW « abandonné par décision, pas par preuve d'impossibilité » |
| 5 déc. | `HX400V-RAW-CHEMIN-CAPTURE.md` | le type de fichier est réisolé comme la seule variable jamais testée |
| 6 déc. | ce dépôt | l'étape retirée est exécutée : **des ARW sortent** (sous réserve des écritures de novembre) |

**[avis]** L'objection du 18 novembre était juste pour **localiser** un éventuel blocage, mais pas pour
savoir **si** le RAW pouvait sortir. Un essai bon marché et réversible qui peut répondre « oui » vaut
d'être fait même s'il ne peut pas tout expliquer.

Le 6 décembre lui-même, la première voie (patch mémoire du sélecteur de liste) a échoué pour la raison
du §3.2. La seconde (écriture directe de l'octet) a marché.

## 6. Ce que ça dit du matériel

**[établi]** Le capteur 1/2,3" de ce boîtier, son still-rec et son DSP savent produire un ARW
(21,3 Mo, trame 5280 × 3924, 1 octet par photosite, compressé avec perte : voir
[11](11-raw-sans-perte.md)).

**[avis]** La limite tenait au menu, pas au matériel, sous réserve des écritures de novembre. Sony a
d'ailleurs vendu plus tard un compact 1/2,3" avec RAW (HX99, 2018, ARW 2.3). Les autres compacts de la
génération du HX400V pourraient cacher la même possibilité ; rien n'a été testé ailleurs.
