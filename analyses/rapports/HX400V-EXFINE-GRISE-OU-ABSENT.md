# DSC-HX400V — Extra fine : « grisé » ou « absent » ? Tranché **statiquement**

Rédigé le 5 déc. 2026. Répond à la question n°1 du `COMPTE-RENDU-ET-PLAN.md` §5.1 et de
`HX400V-EXFINE-FAISABILITE.md` §5bis, qui disait : « le test qui tranche demande la caméra ».
**Il ne la demande plus : la réponse est dans le binaire + le backup, et elle est décisive.**

Caméra déconnectée. Analyse statique uniquement : `CautionConfig.so`
(`rea/labo/a-analyser/firmware-hx400v-v210/n15-full/lib/`) + valeur de backup lue dans les dumps v2.10.
Outils : `readelf -Ws/-rW`, `rizin 0.9.1` (désassemblage **avec** analyse `af`, qui résout les
chargements PC-relatifs que la passe `HX400V-MEDIA-PIPELINE.md` §1.4 n'avait pas résolus), `xxd`.

Étiquettes : **[établi]** (octets/adresses/relocations cités) · **[inféré]** · **[avis]**.

---

## 0. Réponse en une ligne

**[établi] Sur le HX400V, l'entrée « Extra fine » est ABSENTE de la liste Qualité, pas grisée.**
Le menu est construit à partir de la variante **Type02 = {Fine, Standard}** (2 entrées), choisie par
un octet de backup **`0x01070316 = 0x11` (READ_ONLY)**. Conséquence immédiate : **le patch d'un octet
sur `isValueGrayedOut` (`cmn_view_processDataMgr.so` `0x65eca`, proposé en §6 de la faisabilité) ne
peut rien faire apparaître** — il agit sur la couche « grisage » d'une entrée qui n'est jamais
construite. Le bon levier est une couche au-dessus : le sélecteur de liste de `CautionConfig.so`.

Ceci confirme et **explique mécaniquement** le fait relevé en §5.1 : la doc Sony du HX400V ne liste
que Fine et Standard. Ce n'est pas un bridage « doux » ; c'est une table de configuration par modèle.

---

## 1. Le mécanisme, de bout en bout

### 1.1 Trois listes Qualité coexistent dans le binaire **[établi]**

`readelf -Ws CautionConfig.so` : les cinq nœuds-feuilles existent tous comme objets globaux de
40 octets (section `.bss`), **y compris Extra fine** :

| Nœud | VA |
|---|---|
| `cmnViewSettingNodeStlImageQualityRAW` | `0x1b088c` |
| `cmnViewSettingNodeStlImageQualityRAW_JPEG` | `0x1a9f04` |
| `cmnViewSettingNodeStlImageQualityExtraFine` | `0x1c7838` |
| `cmnViewSettingNodeStlImageQualityFine` | `0x1bab7c` |
| `cmnViewSettingNodeStlImageQualityStandard` | `0x1b6ea4` |
| `cmnViewSettingNodeRootStlImageQuality` (racine) | `0x1c9f54` |

Et **trois** tableaux de pointeurs vers ces nœuds (`.data`), avec leurs compteurs, reconstruits par
les relocations `R_ARM_ABS32` (`readelf -rW`) et les entiers lus en brut (`xxd`, off = VA − `0x8000`) :

| Variante | Tableau VA | Compteur | Contenu (ordre des pointeurs) |
|---|---|---|---|
| **Default** | `0x1a3f7c` | `0x1a3718` = **5** | RAW, RAW+JPEG, **Extra fine**, Fine, Standard |
| **Type01** | `0x1a3f94` | `0x1a0c74` = **4** | RAW, RAW+JPEG, Fine, Standard (**pas d'Extra fine**) |
| **Type02** | `0x1a3fa4` | `0x1a0c78` = **2** | **Fine, Standard** (ni RAW ni Extra fine) |

### 1.2 Le sélecteur : `CmnViewSettingNodeStlImageQuality::_getSubNode` **[établi]**

VA `0x108c91` (symbole `_ZN33CmnViewSettingNodeStlImageQuality11_getSubNodeEv`). Cette fonction
**remplit** la racine (`this+0x04` = tableau d'enfants, `this+0x08` = compte) — c'est elle qui décide
quelle liste le menu affiche. Désassemblée en entier (Thumb, analyse rizin, base GOT résolue
`r4 = 0x195668`, les 3 offsets `0x93f4 / 0x7e40 / 0x1ef4` tombent **exactement** sur les slots GOT
Default `0x19ea5c` / Type01 `0x19d4a8` / Type02 `0x197558` — concordance exacte avec `readelf -rW`) :

```c
uint8_t V;                                   // lu dans le backup
if (BackupManager::Bkup_Read(0x01070316, &V) != 0) return;   // échec -> racine non remplie
if (V > 0x1e)                      pick = Default;            // 0x108cb0 cmp r3,#0x1e ; bhi
else if ((1u << V) & 0x61a00002)   pick = Type01;             // 0x108cbc..c2
else if ((1u << V) & 0x000f0000)   pick = Type02;             // 0x108cc4 tst.w r2,#0xf0000 ; bne
else                               pick = Default;            // 0x108ce0
root->children = pick.array;  root->count = *pick.count;
```

Octets vérifiés dans le fichier : `0x108cb0` = `1e 2b` (`cmp r3,#0x1e`) `15 d8` (`bhi`) ;
`0x108cc4` = `12 f4 70 2f` (`tst.w r2,#0x000f0000`). Getter confirmé par la relocation du
slot PLT `0x195834` → `R_ARM_JUMP_SLOT _ZN13BackupManager9Bkup_ReadEiPv`
(`BackupManager::Bkup_Read(int, void*)`).

Tables de valeurs de V (bits des masques) :

| Décision | Condition sur V | Valeurs de V concernées |
|---|---|---|
| Type01 (4, sans ExtraFine) | bit dans `0x61a00002` | 1, 21, 23, 24, 29, 30 |
| **Type02 (2 : Fine, Standard)** | bit dans `0x000f0000` | **16, 17, 18, 19** |
| Default (5, avec ExtraFine) | tout le reste, ou V > 30 | 0, 2–15, 20, 22, 25–28, > 30 |

### 1.3 La valeur réelle sur ce boîtier **[établi]**

`0x01070316` dans les dumps v2.10 (`backup/firmware-2026-11-15-v210-a/Backup.json` et les 3 autres,
octet relu dans `Backup.bin` à l'offset `0x9432a`) :

```
id 0x01070316  subsystem 0x0107  size 1  attr 0x01 (READ_ONLY)  hex "11"
```

**V = 0x11 = 17.** `17 > 30` : non. `(1<<17)=0x20000` ∈ `0x61a00002` : non. `0x20000` ∈ `0x000f0000` :
**oui** ⇒ **Type02** ⇒ liste = {Fine, Standard}, `getCountAll = getCountSelectable = 2`.

**Extra fine n'est jamais insérée dans l'arbre du menu.** Ni grisée, ni sélectionnable : absente.

### 1.4 Recoupement **[établi]**

Type02 ne contient **ni RAW ni Extra fine** — ce qui colle au menu réel du HX400V (JPEG seul, pas
d'option RAW au menu, pas d'Extra fine). **[avis]** Les trois profils sont cohérents avec la gamme Sony :
Default = boîtier haut de gamme (RAW + ExtraFine), Type01 = RAW sans ExtraFine, Type02 = compact
JPEG. V=17 → Type02 est le profil attendu d'un bridge 1/2,3".

---

## 2. Ce que ça change pour le plan EXFINE

### 2.1 Ce qui tombe

- **[établi]** Le patch `9a 22 → 9c 22` à `cmn_view_processDataMgr.so` `0x65eca` (faisabilité §6)
  **n'affichera rien** sur ce boîtier : `isValueGrayedOut(2)` concerne le grisage d'une entrée qui
  n'est pas dans la liste. L'arbre de décision de phase B (« grisée ⇒ patch d'un octet ») est à
  corriger : le cas réel est **« absente »**, branche qui renvoyait déjà en phase A1.
- La question « grisé vs absent » (§5.1), estimée « 1 min avec la caméra », est **tranchée sans
  caméra** et dans l'autre sens que l'espoir d'un patch trivial.

### 2.2 Les nouveaux leviers (deux, indépendants)

**Levier A — forcer la liste Default (RAM, réversible).** Faire que, pour V=17, `_getSubNode`
tombe sur Default. Patch d'un octet dans `CautionConfig.so` mappé dans `im.elf` :

```
0x108cb0 : 1e -> 00   (cmp r3,#0x1e  ->  cmp r3,#0x00)
```

Alors `bhi 0x108ce0` est pris pour tout V>0 (17>0) ⇒ Default ⇒ Extra fine (et aussi RAW/RAW+JPEG,
qu'on ignore) apparaissent. **[avis]** Contraintes à vérifier en direct : (1) le patch doit être posé
**avant** que le nœud racine Qualité soit construit/mis en cache (sinon forcer une reconstruction en
rouvrant le menu / `updateSettingNode`) ; (2) une fois Extra fine présente, elle peut encore être
**grisée** par `isInhOn(0x9a)` — c'est **là** que le patch `0x65eca` de la faisabilité retrouve son
sens, en **second** patch. Ordre correct : liste (CautionConfig) **puis** grisage
(processDataMgr) **puis** capture.

**Levier B — écrire directement la qualité (contourne le menu).** L'octet de réglage courant
`0x01070014` (qualité still) vaut `0x01` (Fine) et est **inscriptible** (attr `0x60`), contrairement
au sélecteur de liste. Écrire `0x02` (Extra fine) via `bk w 1070014 02` puis `bk s 0` met la qualité
à 2 **sans toucher au menu**. **[inféré]** À confirmer en direct : que le chemin de capture relit
bien cet octet (le menu, lui, passe par `setValue(2)` + commande modèle `@M00B`, cf. faisabilité §1.2 —
un simple `bk w` pourrait ne pas se propager sans réinitialisation). Réversible : réécrire `01`.

### 2.3 Ce qui reste strictement non tranché (et qui demande la caméra)

- **§5.3 — l'encodeur honore-t-il la qualité 2 ?** Inchangé. Quel que soit le levier, la valeur 2
  arrive au traducteur `libObj.so` `0x65527c` (qui accepte 0/1/2 à l'identique) puis au microcode DSP
  `sa_jpeg_enc_1unit.bin` (opaque). Le seul juge reste la comparaison **DQT** (`FFDB`) d'une photo
  Extra fine vs Fine au même cadrage. **Piste statique non encore faite** : localiser où la valeur
  qualité (0/1/2) choisit une table de quantification — candidat `MprCnv::Exchg_JpgInfo` /
  construction de `JpgInfo` dans `libmprctrl.so` (cf. `HX400V-MEDIA-PIPELINE.md` §2.4). Si une table
  indexée par qualité a une entrée EXFINE distincte de FINE ⇒ preuve statique que 2 fait autre chose ;
  si l'entrée EXFINE == FINE ⇒ preuve statique que 2 est ramené à Fine. **C'est le prochain travail
  statique à valeur maximale.**
- **§5.2 — budget à 0 bloquant ?** Inchangé (les deux sorties de `CalcStillData_JPG` pour EXFINE
  restent à 0). Ne se teste qu'en direct.

---

## 3. Protocole live corrigé (remplace l'arbre « grisé/absent » de la faisabilité §7)

0. Sauvegarde `pmca-console backup --save`.
1. Caméra joignable, Tweak/telnet actif. Ouvrir une fois le menu Qualité (charge les libs).
2. **Observation** : le menu montre Fine + Standard, **pas** Extra fine (prédiction de ce rapport).
   Photographier l'écran pour archive.
3. **Levier A** : poser le patch `0x108cb0 : 1e→00` dans `CautionConfig.so` de `im.elf`
   (trouver la base de charge, ajouter `0x108cb0`), rouvrir le menu Qualité (forcer reconstruction).
   Extra fine (et RAW/RAW+JPEG) doivent apparaître.
4. Si Extra fine apparaît mais **grisée** : poser aussi le patch `0x65eca : 9a→9c` (processDataMgr).
5. Sélectionner Extra fine ; relire `bk r 1070014` (doit passer à `02`) avant toute photo.
6. Photo. Comparer **taille ET DQT** à un Fine du même cadrage (`exiftool -v3`, marqueur `FFDB`).
7. Variante/contre-épreuve — **Levier B** seul : sans patch, `bk w 1070014 02 ; bk s 0`, photo,
   comparer DQT. (Dit si la qualité se propage par le backup sans passer par le menu.)
8. Restaurer : patchs effacés au redémarrage ; `bk w 1070014 01 ; bk s 0` ; vérifier par relecture.

Critère de verdict (à fixer avant) : EXFINE « prouvé possible » si DQT ≠ Fine **ou** fichier nettement
différent à cadrage identique, **et** `bk r 1070014` = `02`. DQT identiques à Fine = « réfuté sur ce
boîtier » (valeur 2 acceptée puis ramenée à Fine par l'encodeur).

---

## 4. Adresses pour reprendre

| Quoi | Fichier | Adresse |
|---|---|---|
| Sélecteur de liste `_getSubNode` | `CautionConfig.so` | `0x108c91` (fonction), test V `0x108cb0`/`0x108cc4` |
| Nœuds leaf (RAW/RAW+JPEG/ExtraFine/Fine/Standard) | `CautionConfig.so` `.bss` | `0x1b088c` / `0x1a9f04` / `0x1c7838` / `0x1bab7c` / `0x1b6ea4` |
| Tableaux Default/Type01/Type02 | `CautionConfig.so` `.data` | `0x1a3f7c` (5) / `0x1a3f94` (4) / `0x1a3fa4` (2) |
| Slots GOT des tableaux | — | Default `0x19ea5c` · Type01 `0x19d4a8` · Type02 `0x197558` |
| Getter | PLT `0x101b48` → GOT `0x195834` | `BackupManager::Bkup_Read(int, void*)` |
| Octet sélecteur (READ_ONLY) | backup | `0x01070316` = `0x11` (17) @ `Backup.bin` off `0x9432a` |
| Octet qualité (inscriptible) | backup | `0x01070014` = `0x01` (Fine), attr `0x60` @ off `0x93c16` |

Voir aussi : `HX400V-EXFINE-FAISABILITE.md` (chaîne menu, DQT, protocole d'origine),
`HX400V-MEDIA-PIPELINE.md` §1 (framework `CmnViewSettingNode`, layout du nœud de 40 octets).
