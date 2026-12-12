# DSC-HX400V — pipeline média / UI de réglages (`libmpr`, `libInfraScalarMpr`, `CautionConfig`, `cmnview*`)

Tâche B de `HX400V-ARCHITECTURE.md` §7. Usage personnel, analyse statique uniquement (pas d'accès à l'appareil pendant cette passe — réseau coupé). Pas d'écriture de backup, pas de flash.

Outils : `readelf -Ws` / `readelf -rW` (table de symboles + relocations avec noms complets, non tronqués — `readelf -Ws` seul tronque les symboles C++ longs avec `[...]`), `rizin` désassemblage ciblé (`e asm.arch=arm; e asm.bits=16; pd N @ adresse`, bit Thumb retiré de l'adresse). Pas de décompilation Ghidra complète dans cette passe (budget temps) : tout ce qui suit est lu en désassemblage ARM/Thumb brut, avec adresses et octets cités.

Binaires analysés, tous dans `labo/a-analyser/firmware-hx400v-v210/n15-full/lib/` :

| Fichier | Taille | `.text` Addr=Off ? | `.bss` Addr−Off |
|---|---|---|---|
| `libmpr.so` | 9 385 160 | oui (`0x503a8`=`0x503a8`) | — (bss à `0x8faf68`, pas testé le décalage, pas utile ici) |
| `libInfraScalarMpr.so` | 216 668 | oui (`0x165b0`=`0x165b0`) | — |
| `CautionConfig.so` | 1 706 380 | oui pour `.text` (`0x102760`=`0x102760`) | **`0x8000`** à partir de `.data.rel.ro` (voir §1) |
| `libmprctrl.so` | 221 700 | oui (déjà connu, `RAW-SECOND-PASSAGE.md`) | — |

---

## 1. `CautionConfig.so` — le framework générique `CmnViewSettingNode`

### 1.1 Ce que confirme la table de symboles

`CautionConfig.so` contient **206 objets globaux `cmnViewSettingNodeRoot<Nom>`**, tous `OBJECT` de **40 octets**, tous en section `.bss` (index de section 22 dans `readelf -Ws`) :

```
readelf -Ws CautionConfig.so | grep -c cmnViewSettingNodeRoot
206
```

Exemples (adresse VA, taille, nom) : `cmnViewSettingNodeRootStlImageQuality` (`0x1c9f54`), `cmnViewSettingNodeRootStillImageSize` (`0x1ca51c`), `cmnViewSettingNodeRootFlashMode` (`0x1cad40`), `cmnViewSettingNodeRootDriveMode` (`0x1c8fb4`), `cmnViewSettingNodeRootWhiteBalance` (`0x1cad18`), `cmnViewSettingNodeRootISOSensitivity` (`0x1c9b44`), etc. — **confirmé** : même taille (40 octets), même section, pour les 206 réglages, sans exception observée. C'est un seul système générique commun à tout le menu, pas une structure spécifique à la qualité JPEG.

**206 instances, mais seulement 73 classes C++ distinctes** (`_ZTI<N>CmnViewSettingNode<Nom>` uniques comptées dans `.rel.dyn`) : plusieurs réglages partagent la même classe leaf (probablement les réglages « énumération générique à N choix fixes » utilisent une classe commune, alors que les réglages avec logique propre — qualité JPEG, taille d'image, etc. — ont chacun leur classe).

### 1.2 La classe de base `CmnViewSettingNode` — vtable entièrement cataloguée

En cherchant les relocations `R_ARM_ABS32` pointant dans la zone de la vtable de `CmnViewSettingNodeStlImageQuality` (`_ZTV33CmnViewSettingNodeStlImageQuality`, VA `0x18fa50`), on obtient la table complète des méthodes virtuelles de la classe de base `CmnViewSettingNode` (**confirmé**, `readelf -rW CautionConfig.so`, noms démanglés complets dans la sortie de relocation) :

| Offset vtable (depuis le pointeur d'objet, conforme Itanium ABI — le vptr stocké dans l'objet pointe directement sur le 1er slot de fonction, pas sur `offset-to-top`) | Méthode |
|---|---|
| `+0x00` / `+0x04` | destructeurs `D1Ev` / `D0Ev` |
| `+0x08` | `initSettingNode(CmnViewSettingNode**, int)` |
| `+0x0c` | `getCountSelectable(int&)` |
| `+0x10` | `getCountAll(int&)` |
| `+0x14`…`+0x54` | `getRootItem`, `getSuperItem`, `getSubItemByIndex`, `getSubItemBySRNum`, `getSelectedItem`, `getIndex/SRNumSelectedItem`, `getId/Index/SRNumBy{Index,SRNum,Id}` (familles complètes), `getState[ByIndex/BySRNum]`, `getLayerDepth` |
| `+0x58`…`+0x84` | `get{Int,Bool,Char,Resid}Property[ByIndex/BySRNum]` — table de propriétés par ID entier |
| `+0x88`…`+0xb0` | `isItemSelectable[ByIndex/BySRNum]`, `isItemSelected[...]`, `isItemGrayout[...]`, `hasSubItem[...]` |
| `+0xb4`…`+0xdc` | `setItemSelected[...]`, `setItemGrayout[...]`, `setItemDisable[...]`, `updateSettingNode` |
| `+0xe0` | **`clone()`** — overridé par `CmnViewSettingNodeStlImageQuality` (seule méthode non destructrice overridée pour cette classe, voir §1.4) |
| `+0xe4` / `+0xe8` | `userBeforeInit()` / `userAfterInit()` — points d'extension template-method, génériques pour `StlImageQuality` |
| `+0xec` | `getSubNode(CmnViewSettingNode***, int&)` — générique pour `StlImageQuality` |
| `+0xf0`…`+0xfc` | `setItemUnselected`, `init(CmnViewSettingNode**, int, int)`, `setHeadItemSelected`, `updateSRNum` |

**Confirmé** par désassemblage direct (`rizin pd`, Thumb) :

- `getCountAll(int& out)` (`0x103874`) : `*out = this->vtable[0xec](…)` — délègue intégralement à `getSubNode`, sans filtre.
- `getCountSelectable(int& out)` (`0x10388e`) : appelle `getSubNode` pour obtenir `(tableau_sous_items, nb_total)`, puis boucle `for i in 0..nb_total`, appelle `sous_item[i]->vtable[0x88]()` (= `isItemSelectable()` du sous-item) et **n'incrémente le compteur de sortie que si elle retourne vrai**. Code exact :

```
0x1038aa  ldr   r3, [r7]            ; tableau de pointeurs sous-items
0x1038ac  ldr.w r0, [r3, r5, lsl 2] ; sous_item[i]
0x1038b0  ldr   r3, [r0]            ; sous_item[i]->vtable
0x1038b2  ldr.w r3, [r3, 0x88]      ; vtable+0x88 = isItemSelectable()
0x1038b6  blx   r3
0x1038b8  cbz   r0, 0x1038c0        ; si faux -> ne pas compter
0x1038ba  ldr   r3, [r4]            ; r4 = &out
0x1038bc  adds  r3, 1
0x1038be  str   r3, [r4]            ; out++
0x1038c0  adds  r5, 1               ; i++
0x1038c2  ldr   r3, [r7, 4]         ; nb_total
0x1038c6  blt   0x1038aa            ; boucle
```

- `CmnViewSettingNode::isItemSelectable()` (sans argument, `0x103c3c`) : `return (this->champ_offset_0x24 != 0)`. **Lecture directe d'un champ de données de l'objet, pas de logique métier codée en dur.**
- `CmnViewSettingNode::getSubNode(...)` (`0x104010`) : `if (this->champ_0x04 != 0 && this->champ_0x08 > 0) { *arrayOut = champ_0x04; *countOut = champ_0x08; return 1; } return 0;` — confirme `+0x04` = pointeur vers le tableau des sous-nœuds, `+0x08` = compte total.
- `CmnViewSettingNode::setItemUnselected()` (`0x10403e`) relit aussi `champ_0x24` comme un **état à 7 valeurs** (`cmp r3,6; bhi …; tbb [pc,r3]` — table de saut sur 0..6), donc `+0x24` est un champ « état » (enum 0..6), pas un simple booléen ; `isItemSelectable()` le traite comme booléen en testant juste `!=0`.

### 1.3 Layout déduit du nœud générique de 40 octets

| Offset | Champ (déduit) | Niveau de preuve |
|---|---|---|
| `0x00` | pointeur de vtable | **confirmé** (dispatch virtuel observé dans tous les appels) |
| `0x04` | pointeur vers tableau de sous-nœuds (`CmnViewSettingNode**`) | **confirmé** (`getSubNode`, lecture directe) |
| `0x08` | nombre total de sous-nœuds (int) | **confirmé** (`getSubNode`, condition `> 0`) |
| `0x0c`–`0x20` (9 mots) | champs non élucidés dans cette passe — candidats : pointeur parent (`getSuperItem`), id courant, SRNum, index, flags de layer (`getLayerDepth`) | **non prouvé** |
| `0x24` (dernier mot, octets 36-39) | état de l'item (enum 0..6) ; `isItemSelectable()` du générique le lit comme « sélectionnable si != 0 » | **confirmé** (désassemblage direct, deux fonctions différentes le lisent avec la même signification) |

**Conséquence directe pour la qualité JPEG :** `getCountAll()` retourne le total brut stocké dans le nœud racine (`cmnViewSettingNodeRootStlImageQuality`, champ `+0x08`), alors que `getCountSelectable()` ne compte que les sous-nœuds dont `+0x24 != 0`. **Si le firmware construit 3 sous-nœuds (STD/FINE/EXFINE) mais initialise l'état du sous-nœud EXFINE à 0 pendant que STD et FINE ont un état non nul, `getCountAll()` renverrait 3 et `getCountSelectable()` renverrait 2 — exactement l'écart observé dans le menu.** C'est une explication mécanique complète et cohérente avec tout le désassemblage ci-dessus, mais **elle reste inférée** : cette passe n'a pas lu les 3 valeurs d'état réelles (elles sont sur le tas, allouées à l'exécution par `clone()`, voir §1.4 — pas dans le fichier, pas accessibles en statique).

### 1.4 `CmnViewSettingNodeStlImageQuality::clone()` — override spécifique, pas assez décompilé

`clone()` (VA `0x108c6c`) est la **seule méthode non-destructeur overridée** par la classe `StlImageQuality` (toutes les autres — `getSubNode`, `userBeforeInit/After`, `init`, etc. — utilisent l'implémentation générique de `CmnViewSettingNode`, confirmé par relocation : leur slot de vtable pointe vers la même adresse que pour les autres classes de réglage, ex. `FlashMode`, `DriveMode`). `clone()` appelle `operator new(0x28)` (0x28 = 40 octets = taille d'un nœud, confirmé) puis un constructeur à `0x101e14`.

**Désassemblage tenté mais non concluant** : la fonction suivante (`_getSubNode` à `0x108c90`, 0x5e octets) et le constructeur `CmnViewSettingNodeStlImageQuality::CmnViewSettingNodeStlImageQuality(CmnViewSettingNode**, int, CmnViewSettingProperties const*)` (`0x108d1c`) utilisent de multiples accès PC-relatifs via pool littéral (`ldr rX,[pool]; add rX,pc`) que `rizin` sans analyse complète (`aa`) n'a pas résolus en adresses absolues lisibles — le désassemblage brut affiche des valeurs de pool comme si c'était du code. Résoudre ça correctement demande soit une analyse Ghidra ciblée (le décompilateur Ghidra plante sur les gros binaires dans ce bac à sable, mais `CautionConfig.so` est petit — 1,7 Mio — contrairement à `libObj.so`, 20 Mio : à retenter, import complet + `analyzeHeadless`, devrait réussir). **Non prouvé à ce stade** : le détail de comment `clone()`/le constructeur fixent l'état (`+0x24`) de chaque sous-nœud STD/FINE/EXFINE.

### 1.5 Signature confirmée : le nom de la classe `CmnViewSettingProperties`

Le constructeur prend un 3ᵉ paramètre `CmnViewSettingProperties const*` — une table de propriétés externe (probablement statique, une par type de réglage, décrivant le nombre d'items, leurs IDs de ressource, etc., consommée par `get{Int,Bool,Char,Resid}Property`). Pas localisée nommément dans cette passe (pas de symbole `CmnViewSettingProperties` exporté — probablement une struct interne sans RTTI, pas un objet avec vtable).

### 1.6 Lecture live de `cmnViewSettingNodeRootStlImageQuality` au prochain accès

**Inchangé par rapport à `HX400V-ARCHITECTURE.md` §6, confirmé ici avec le détail des sections** : `CautionConfig.so`, section `.bss` : `Addr=0x1a8428`, `Off=0x1a0428` (décalage fixe `0x8000`, le même pour `.data.rel.ro` (`Addr 0x181020`/`Off 0x179020`), `.dynamic`, `.data` — un seul segment `PT_LOAD` à partir de là). Symbole `cmnViewSettingNodeRootStlImageQuality` : VA `0x1c9f54`, 40 octets.

```
adresse_live = base_charge(CautionConfig.so dans im.elf) + 0x1c9f54
```

**Important, nouveau par rapport à l'architecture doc** : lire ces 40 octets donnera `{vtable_ptr, ptr_vers_tableau_enfants (tas), nb_total_enfants, ...}` — **pas directement les 3 états STD/FINE/EXFINE**. Ceux-ci vivent dans 3 objets de 40 octets séparés, alloués sur le tas par `clone()` à l'initialisation, référencés par le pointeur à l'offset `+0x04` du nœud racine. Pour voir le verrou (si l'hypothèse §1.3 est juste), la procédure complète en live serait :

1. Lire 8 octets à `base + 0x1c9f54 + 0x04` (pointeur tableau) et `+0x08` (compte, attendu : 3).
2. Lire ce pointeur (tas, adresse dynamique — pas de calcul possible à l'avance) pour obtenir 3 pointeurs d'enfants (8+ octets selon alignement, à vérifier : le tableau pourrait être `CmnViewSettingNode**`, donc 3×4 octets de pointeurs).
3. Pour chacun des 3 pointeurs enfants, lire 40 octets, champ `+0x24` (dernier mot) : état STD, FINE, EXFINE respectivement (ordre d'indexation à confirmer — probablement l'ordre de construction = ordre de l'énumération 0/1/2 vu dans le traducteur `0x65527c` de `HX400V-EXFINE.md`).

**Rien de tout cela n'est testable sans l'appareil.** Prochaine session jailbreakée : refaire ces 3 lectures et confirmer ou infirmer l'hypothèse `getCountSelectable` du §1.3.

---

## 2. `libmpr.so` — catalogue DCF / still / qualité

Taille 9,4 Mio, `.text` Addr=Off (pas de décalage fichier↔VA à appliquer). Table de symboles riche (noms C++ complets, démanglés automatiquement par `readelf -Ws`) ; rien d'anonyme comme dans `libObj.so`.

### 2.1 `MprIfMcmd::SetStillFileType(long, char**)` — VA `0x57d798` (240 octets)

Déjà repéré en Capstone seul dans `RAW-SECOND-PASSAGE.md` §7. Cette passe confirme la structure en désassemblage Thumb direct (`rizin`, pas de `aa` complète — les adresses PC-relatives de pool littéral vers les chaînes de log et les tables de données n'ont **pas** été résolues numériquement dans cette passe, voir limite ci-dessous) :

```c
// reconstruction du flot de contrôle, confirmée instruction par instruction
if (r0 <= 1) { log("..."); return 1; }                  // argument de commande <= 1 : accepté sans conversion
idx = conv(r1[4]);                                        // bl 0x246f10 : conversion de l'argument brut vers un index
if (idx <= 7) {
    flag1 = table_A[idx];   // ldrb, table "A" (adresse PC-relative non résolue)
    flag2 = table_B[idx];   // ldrb, table "B" (adresse PC-relative non résolue)
    flag3 = global_struct_octet_C;  // lecture indirecte via pointeur global (GOT), pas indexée par idx
    global_struct->champ[+0x28] = flag3;
    global_struct->champ[+0x29] = flag1;
    global_struct->champ[+0x2a] = flag2;
} else {
    log("...");   // chaîne différente si idx > 7
}
log( global_struct->champ[+0x28] ? strA : strB );   // bl 0x597384 (log), choix de chaîne selon flag
if (global_struct->champ[+0x29]) log(strC); else log(strD);   // bl 0x51f398
if (global_struct->champ[+0x2a]) log(strE); else log(strF);   // bl 0x51f398
bl 0x51f274;   // appel final inconditionnel (notification / application ?)
return 1;
```

**Confirmé** : la structure « 8 entrées (`0..7`), deux tables parallèles indexées, trois octets de sortie écrits à `+0x28/+0x29/+0x2a` d'une structure globale » — correspond exactement à ce que `RAW-SECOND-PASSAGE.md` §7 décrivait en Capstone seul (« huit modes still (0..7), trois flags »), maintenant vu directement en Thumb avec les adresses des trois écritures confirmées (`strb.w r1,[r5,0x29]`, `strb.w r2,[r5,0x2a]`, `strb r3,[r5,0x28]`).

**Non résolu dans cette passe** (nécessite soit une analyse Ghidra complète — faisable, le fichier est gros mais pas autant que `libObj.so` — soit un calcul manuel adresse-par-adresse des `ldr+add pc`, risqué à la main sans outil, non tenté pour éviter de citer une adresse fausse) :

- Le contenu exact des deux tables de 8 octets (`table_A`, `table_B`).
- Les 6 chaînes de log conditionnelles (très probablement des noms de mode : `JPG`/`JPG_RAW`/`RAW`/`S3`/`S3_SMV` et des variantes, cf. le message `[Format]:0(JPG)/1(JPG_RAW)/2(RAW)/3(S3)/4(S3_SMV)` déjà trouvé dans `libmprctrl.so`, `RAW-SECOND-PASSAGE.md` §5 — seulement 5 formats nommés là, donc les 8 entrées de `SetStillFileType` couvrent probablement plus que le format seul, peut-être croisé avec un deuxième axe).
- L'adresse réelle de la fonction de conversion `0x246f10` et des fonctions de log `0x597384` / `0x51f398` / `0x51f274` (non nommées, pas de symbole à ces adresses dans la table).

### 2.2 Autres fonctions `*StillFileType*` / DCF cataloguées

| Fonction | VA | Rôle (signature C++, inféré) |
|---|---|---|
| `MprIf::GetDcfFileInfo(unsigned long, MPR::EntryCondition, MPR::EntryId, MPR::StillFileType, unsigned long)` | `0x21d8fd` | lecture d'infos fichier DCF filtrée par type de fichier still |
| `MprIf::GetDcfContentExtent[Count](..., StillFileType, ...)` | `0x21d555` / `0x21d4d5` | taille/étendue d'un contenu DCF selon son type |
| `MprIf::GetSkippedEntryIdInFileType(...)` | `0x21e971` | navigation playback en sautant les entrées d'un type donné |
| `MprIf::GetAviContentSpecificInfo(..., StillFileType, ...)` | `0x21f64d` | infos spécifiques AVI (vidéo), paramétrées par type de fichier still (partagé still/movie) |
| `MprIfMcmd::SetStillFileType(long, char**)` | `0x57d799` | voir §2.1 — commande MCMD qui applique un type de fichier still (JPEG/RAW/S3/…) |

Toutes ces fonctions **existent et sont correctement liées** (symboles `FUNC GLOBAL DEFAULT`, pas `UND`) — confirmé par `readelf -Ws`.

### 2.3 `PlayStillSingle` — famille complète

| Fonction | VA | Signature complète |
|---|---|---|
| `MprIf::PlayStillSingle(unsigned long, MPR::EntryId, unsigned long, MprIf::PlayStillCtrl*, MPR::BufferArea*, bool, MPR::RawDevelopInfo*)` | `0x2202e9` | 112 octets, interface haut niveau |
| `FeaCore::PlayStillSingle(unsigned long, pub_EntryId::EntryId, unsigned long, MprIf::PlayStillCtrl*, MPR::BufferArea*, bool, MPR::RawDevelopInfo*)` | `0x3fd525` | 408 octets, déjà cité dans `RAW-SECOND-PASSAGE.md` |
| `FeaIf::PlayStillSingle(unsigned long, MPR::EntryId, unsigned long, MprIf::PlayStillCtrl*, MPR::BufferArea*, bool, MPR::RawDevelopInfo*)` | `0x1d25e9` | 380 octets |
| `MprIf::PlayStillSingleByAddress(unsigned long, MprIf::StillDecodeCtrlByAddress*, MPR::RotateDegree, MPR::StillColorSpace, MPR::StillColorSpace)` | `0x2202a5` | variante « par adresse mémoire » (playback direct depuis un buffer, pas depuis un fichier DCF) |
| `MprIf::CancelPlayStillSingle()` | `0x21afc5` | annulation |
| `MprIfMcmd::PlayStillSingle(long, char**)` | `0x58d459` | commande MCMD correspondante |
| `MprIfLog::PlayStillSingle(MprIf::PlayStillSingleCtrl*)` | `0x57b2d1` | journalisation |

**Rôle inféré (signature seule, cohérent partout) :** décode/affiche une image still unique depuis une entrée DCF ou une adresse mémoire directe, avec un paramètre optionnel `RawDevelopInfo*` qui active le **développement RAW→affichable au moment de la lecture** (pas à la capture) — c'est la fonction visée par le nom « development » de `IsStillRawDevelopmentSupport` dans `RAW-SECOND-PASSAGE.md` §4 : la gate contrôle ce chemin de lecture, pas (nécessairement) la capture.

### 2.4 `EncodeStill` — famille complète

| Fonction | VA | Signature |
|---|---|---|
| `MprIf::EncodeStill(MPR::RegionInfo*, MPR::T_LTM*, MPR::StillMetaAreaInfo*, MPR::JpgInfo*)` | `0x21ac3f` | encodage depuis une région + métadonnées |
| `MprIf::EncodeStill(MprIf::EncodeStillParam*)` | `0x21ac21` | variante paramétrée par struct unique |
| `FeaIf::EncodeStill(MprIf::EncodeStillParam*)` | `0x1d34dd` | 180 octets |
| `MprIfLog::EncodeStill(MPR::RegionInfo*, MPR::T_LTM*, MPR::StillMetaAreaInfo*, MPR::JpgInfo*)` | `0x57b3ed` | 320 octets, journalisation |
| `MprIfMcmd::EncodeStillOnMemory(long, char**)` | `0x57cb8d` | 276 octets — variante « sur mémoire » (pas vers fichier) |
| `MprIfMcmd::SetEncodeStillOnMemorySetSrc/SetDst(long, char**)` | `0x57b589` / `0x57b641` | configuration source/destination pour l'encodage en mémoire |

**Rôle inféré :** encode un buffer d'image (YC/Bayer déjà traité) en JPEG final avec métadonnées (EXIF via `JpgInfo`), soit vers fichier DCF, soit « on memory » (vers un buffer, utile pour preview/debug sans écrire sur la carte). Le paramètre `JpgInfo*` (type échangé par `MprCnv::Exchg_JpgInfo`, voir §3) est le point de jonction avec le pipeline qualité STD/FINE/EXFINE de `HX400V-EXFINE.md`.

---

## 3. `libInfraScalarMpr.so` — `Exchg_*`, catalogue complet

897 symboles `FUNC`. La classe `MprCnv` (convertisseur `DefStruct::X ↔ MPR::X`) est présente **à l'identique dans `libInfraScalarMpr.so` ET dans `libmprctrl.so`** (même liste de signatures, adresses différentes — confirmé par `readelf -Ws` sur les deux fichiers : même mangling, même tailles d'octets pour chaque paire de fonctions). C'est une bibliothèque statique de conversion liée dans les deux `.so`, pas un doublon accidentel ni une erreur de l'architecture précédente.

### 3.1 `Exchg_DcfFileType` — les deux sens

| Fonction | VA (`libInfraScalarMpr.so`) | VA (`libmprctrl.so`) |
|---|---|---|
| `MprCnv::Exchg_DcfFileType(DefStruct::DcfFileType*, MPR::StillFileType*)` | `0x275ff` | `0x1da53` |
| `MprCnv::Exchg_DcfFileType(MPR::StillFileType*, DefStruct::DcfFileType*)` | `0x275db` | `0x1da2e` |

Déjà décompilées dans `RAW-SECOND-PASSAGE.md` §7 (mapping 1↔0, 2↔1, 4↔2, flags `1`/`2`/`4` côté `Def`). Confirmé ici : les adresses `libmprctrl.so` citées dans le document précédent (`0x1da2e`/`0x1da52`) correspondent exactement aux symboles `MprCnv::Exchg_DcfFileType` retrouvés par nom dans cette passe — pas de contradiction, juste la confirmation par la table de symboles complète (le document précédent avait trouvé les adresses sans nom de symbole lisible).

### 3.2 `Exchg_RawInfo`

| Fonction | VA (`libInfraScalarMpr.so`) | VA (`libmprctrl.so`) |
|---|---|---|
| `MprCnv::Exchg_RawInfo(MPR::RawInfo*, DefStruct::RawInfo const*)` | `0x2780b` (64 octets) | `0x1dc5f` (64 octets) |

Signature confirmée par démanglage complet (`RAW-SECOND-PASSAGE.md` ne donnait que l'adresse et la taille, pas la signature typée). `MPR::RawInfo` / `DefStruct::RawInfo` sont bien deux types distincts échangés à la frontière MPR↔Def, comme documenté.

### 3.3 Autres `Exchg_*` pertinents pour le still

| Fonction | Rôle inféré |
|---|---|
| `Exchg_JpgInfo` (2 sens) | conversion des métadonnées JPEG (EXIF, qualité) entre les deux représentations — point de jonction avec `EncodeStill(..., JpgInfo*)` §2.4 |
| `Exchg_ContentType` (2 sens) | type de contenu générique (still/movie/…) |
| `Exchg_CamInfo` / `Exchg_ExtCamInfo` | métadonnées caméra (réglages exposition, etc.) embarquées dans le fichier |
| `Exchg_DevelopSrcInfo` | **nom explicite « Develop »** — info source pour un développement (RAW→JPEG ?), à rapprocher de `RawDevelopInfo*` de `PlayStillSingle` (§2.3). Non creusé plus loin dans cette passe. |
| `Exchg_GpsInfo` / `Exchg_GpsBasicInfo` / `Exchg_GPSDateStamp` / `Exchg_GPSTimeStamp` | métadonnées GPS EXIF |
| `Exchg_ExifSrcInfo` | info source EXIF générique |
| `Exchg_MpoInfo` | métadonnées MPO (format 3D/multi-image Sony) |
| `Exchg_HighlightMovie*` (4 fonctions) | métadonnées du mode « Highlight Movie » (résumé auto), hors sujet still |

Rien de nouveau trouvé ici qui contredise ou prouve une gate qualité JPEG — ces fonctions sont des convertisseurs de structure purs (type A → type B, champ à champ), pas des points de décision.

---

## 4. `cmnviewViewModel.so`, `cmn_view_processDataMgr.so`, `CmnViewIroiroConDataMgr.so` — **correction** : ce n'est pas le même système que `CautionConfig.so`

**Correction par rapport à une première hypothèse de cette passe** : contrairement à ce qu'on pouvait attendre du nom partagé « cmnView », ces trois fichiers **ne référencent pas** les symboles `CmnViewSettingNode*` / `cmnViewSettingNodeRoot*` de `CautionConfig.so` (vérifié : `readelf -Ws <fichier> | grep CmnViewSettingNode` → aucun résultat dans les trois fichiers, aucun symbole `UND` de ce nom). C'est un **système `cmnView` différent et parallèle**, sans lien statique direct démontré avec le framework générique de nœuds du §1.

### 4.1 `cmn_view_processDataMgr.so` — le vrai point d'entrée pour la qualité JPEG (590 Kio)

Ce fichier contient une classe **par réglage menu**, nommée `CmnViewProcessDataElementCustom<Nom>`, dérivant d'une base commune `CmnViewProcessDataElementNormal` / `CmnViewProcessDataElementCustomBase`. C'est une interface beaucoup plus directement exploitable que `CautionConfig.so` pour la question EXFINE : **confirmé**, la classe existe et expose, entre autres :

| Méthode | VA | Taille | Rôle |
|---|---|---|---|
| `CmnViewProcessDataElementCustomImageQuality::getValue(int&)` | `0x6623d` | 376 o | valeur courante du réglage |
| `::setValue(int)` | `0x65f1d` | 588 o | applique une nouvelle valeur |
| `::isGrayedOut()` | `0x66229` | 20 o | grise **tout le contrôle** (menu entier inaccessible) |
| `::isGrayedOutWithReason(CUSTOMELEMENT_IMAGEQUALITY_REASON&)` | `0x6618c` | 156 o | idem + motif |
| **`::isValueGrayedOut(int)`** | `0x65e80` | 154 o | **grise une valeur spécifique de l'énumération — candidat direct pour « EXFINE grisé/absent »** |
| `::isDisable()` | `0x65e63` | 8 o | désactive le contrôle entier |
| `::getProcessId(int&)` | `0x65e55` | 14 o | identifiant de traitement associé |
| `::execProcWithCondition(int)` | `0x65e6d` | 20 o | exécute une action conditionnelle |
| `CmnViewProcessDataElementCustomBase::isImageQualityRAW()` | `0x56809` | 200 o | teste si le réglage qualité courant est RAW |
| `CmnViewProcessDataElementCustomBase::isImageQualityRAW_JPEG()` | `0x568d1` | 200 o | teste RAW+JPEG |

La présence de `isImageQualityRAW()` / `isImageQualityRAW_JPEG()` dans la classe de base indique que **l'énumération de qualité gérée ici va au-delà de STD/FINE/EXFINE** : elle couvre vraisemblablement aussi les combinaisons RAW et RAW+JPEG vues dans `RAW-SECOND-PASSAGE.md` §5 (`[Format]:0(JPG)/1(JPG_RAW)/2(RAW)/3(S3)/4(S3_SMV)`), **ce qui fait de cette classe un point de jonction entre la piste RAW et la piste EXFINE**, pas vu jusqu'ici dans les documents précédents.

### 4.2 `isValueGrayedOut(int)`, désassemblé — structure confirmée, mapping non résolu

Désassemblage Thumb direct (`rizin`, VA `0x65e80`, 154 octets) :

```c
bool CmnViewProcessDataElementCustomImageQuality::isValueGrayedOut(int value) {
    tmp = <appel virtuel this->vtable[?]>();   // init locale, 0x65e8c
    if (value > 4) goto fin_faux;               // cmp r5,4 ; bhi -> faux (valeurs 0..4 seulement)
    switch (value) {                             // tbb [pc, r5] — table de saut Thumb, 5 cas (0..4)
        case 0: facteur = 0x9d; break;
        case 1: facteur = 0x9e; break;
        case 2: facteur = 0x9c; break;            // <- si l'énumération est 0=STD/1=FINE/2=EXFINE, c'est ce cas
        case 3: facteur = 0x9a; break;
        case 4: facteur = 0x99; break;
        // + un chemin additionnel testant aussi 0x9c, 0x98 selon le cas
    }
    résultat = <appel via 0x4d7a0>(this, this->champ_0x04, facteur);
    if (résultat != 0) return vrai;   // grisé
    ... (jusqu'à 3 facteurs testés en cascade pour certains cas) ...
    return <appel final via 0x4c80c>(this, this->champ_0x04);
}
```

**Confirmé par désassemblage** : la fonction prend bien un paramètre entier `value` (0 à 4), une table de saut à 5 cas, et teste pour chaque valeur un ou plusieurs « facteurs » numériques (`0x98`, `0x99`, `0x9a`, `0x9c`, `0x9d`, `0x9e` — identifiants probables de conditions d'état caméra, pas des BKID) via un appel à une fonction locale non nommée (`0x4d7a0`, pas de symbole — static/local, pas dans la table des symboles globaux). **C'est exactement le type de fonction qui, appelée avec `value=2` (si 2=EXFINE), pourrait répondre « grisé » indépendamment des deux autres valeurs** — mais cette passe n'a **pas** résolu :

- l'ordre réel de l'énumération (0/1/2/3/4 = STD/FINE/EXFINE/RAW/RAW_JPEG est une supposition cohérente avec `isImageQualityRAW[_JPEG]`, mais pas démontrée) ;
- ce que fait réellement `0x4d7a0` avec le « facteur » numérique (il faudrait le décompiler — petite fonction, pas de symbole, Ghidra nécessaire pour un nommage fiable) ;
- qui appelle `isValueGrayedOut` et avec quelles valeurs au moment de construire le menu (ce fichier ne contient pas la boucle d'itération — elle est probablement dans `cmnviewViewModel.so`, `viewUnified*.so`, ou directement dans le contrôleur de menu générique, non localisée dans cette passe).

**Niveau de preuve : inféré, pas confirmé.** La fonction existe, sa structure est cohérente avec l'hypothèse « grisage par valeur », mais le lien explicite avec EXFINE=2 n'a pas été établi — c'est une piste plus prometteuse que celle du §1 (`CautionConfig.so`), à creuser en priorité à la prochaine session.

### 4.3 `isGrayedOutWithReason`, désassemblé — grise le contrôle entier, pas une valeur

Pour ne pas confondre : `isGrayedOutWithReason(CUSTOMELEMENT_IMAGEQUALITY_REASON&)` (`0x6618c`) est différente de `isValueGrayedOut`. Elle enchaîne des appels à plusieurs petites fonctions locales (`0x4bf0c`, `0x4c918`, `0x4bd34`, aucune nommée) qui testent chacune une condition globale (probablement : mode panorama actif, mode film actif, etc. — motifs similaires à d'autres classes `CmnViewProcessDataElementCustom*` du même fichier qui ont le même genre de méthode), et renvoie vrai/faux pour **griser tout le contrôle qualité** (pas une valeur individuelle). Ce n'est donc **pas** le bon candidat pour « pourquoi seulement 2 choix dans la liste » — ce travail revient probablement à `isValueGrayedOut` (§4.2) ou à la boucle d'itération de l'appelant, non localisée.

### 4.4 `cmnviewViewModel.so` (11,6 Kio) et `CmnViewIroiroConDataMgr.so` (10,6 Kio)

Catalogués par `readelf -Ws`, pas de lien trouvé avec la qualité JPEG :

- `cmnviewViewModel.so` : classe `CmnViewViewMode` — gestion du **mode de vue** (still/movie/playback, `ModeToSetInitParam`, `ModeToSetViewParam`, `GetViewModeFromBackup`, `isCameraDualSlot`) — un niveau au-dessus des réglages individuels, pas spécifique à la qualité.
- `CmnViewIroiroConDataMgr.so` : classe `CmnViewIroiroConDataMgr` (« iroiro » = « divers » en japonais) — gestion de catégories de contrôle « manuel/auto » avec table de valeurs F-number (ouverture) : `setupFNumberTable`, `getValueFromFNumber`, `setAuto`/`setManual`, `getCameraRangeFNumber`. **Sans rapport avec la qualité JPEG** — concerne le diaphragme (f-number), pas la qualité d'image. Mal nommé pour cette tâche, à exclure des pistes qualité.

**Non fait dans cette passe, à faire ensuite :**

- Décompiler proprement `0x4d7a0` (le facteur → booléen) avec Ghidra ciblé sur `cmn_view_processDataMgr.so` (590 Kio, taille raisonnable pour une analyse complète dans ce bac à sable).
- Trouver l'appelant de `isValueGrayedOut` sur l'instance `ImageQuality` — probablement dans un des fichiers `viewUnified*.so` (UI native, process `im.elf`) non couverts par cette tâche B, ou dans un fichier `cmn_view_*` supplémentaire non encore identifié dans `n15-full/lib/`.
- Vérifier si l'énumération de valeurs de `CmnViewProcessDataElementCustomImageQuality` est bien 0=STD/1=FINE/2=EXFINE/3=RAW/4=RAW_JPEG en décompilant `getValue`/`setValue` (588 et 376 octets, devraient contenir une table de conversion explicite liant valeur UI ↔ valeur modèle/backup).

---

## 5. Pour aller plus loin

Deux pistes distinctes et non reliées entre elles ont été trouvées pour « pourquoi le menu ne montre que 2 choix » — l'une dans `CautionConfig.so` (§1), l'autre dans `cmn_view_processDataMgr.so` (§4). Elles ne s'excluent pas forcément (il peut y avoir plusieurs filtres en cascade), mais la seconde est **plus directement exploitable** (une fonction `isValueGrayedOut(int)` qui prend la valeur en paramètre, pas un mécanisme générique à plusieurs niveaux d'indirection sur le tas).

**Priorité proposée pour la prochaine session :**

1. **Décompiler `0x4d7a0` et `0x4c80c` dans `cmn_view_processDataMgr.so`** (§4.2) — petites fonctions locales sans symbole, candidates pour la traduction « facteur numérique → booléen grisé ». Ghidra ciblé, fichier de 590 Kio (devrait passer l'analyse complète dans ce bac à sable, contrairement à `libObj.so`).
2. **Décompiler `getValue`/`setValue` de `CmnViewProcessDataElementCustomImageQuality`** (§4.1, 376 et 588 octets) pour obtenir la table de conversion valeur-UI ↔ valeur-modèle, et confirmer l'ordre de l'énumération (0=STD/1=FINE/2=EXFINE/3=RAW/4=RAW_JPEG est une hypothèse cohérente avec `isImageQualityRAW[_JPEG]`, pas démontrée).
3. **Trouver l'appelant de `isValueGrayedOut` sur l'instance qualité** — pas localisé dans les fichiers de cette tâche B ; probablement dans un `viewUnified*.so` (UI native) non couvert ici, ou dans un fichier `cmn_view_*` supplémentaire du dossier `n15-full/lib/` à inventorier.
4. **En parallèle, confirmer ou infirmer l'hypothèse du §1.3** (`CautionConfig.so`, état `+0x24` forcé à 0 pour l'enfant EXFINE) — nécessite une analyse Ghidra complète sur `CautionConfig.so` (1,7 Mio) ou une lecture mémoire live suivant la procédure du §1.6 dès que l'appareil est accessible. Si les deux pistes se confirment, il faudra établir laquelle des deux (ou les deux en série) est réellement consultée par l'UI qui construit la liste de menu.
5. **Décompiler `clone()` et le constructeur de `CmnViewSettingNodeStlImageQuality`** (§1.4) si la piste `CautionConfig.so` reste pertinente après le point 4.
6. **Résoudre les tables de `SetStillFileType`** (§2.1, `libmpr.so`) — script Ghidra ciblé sur la seule fonction, comme déjà fait pour `CalcStillData_RAW` dans `RAW-TROISIEME-PASSAGE.md`, pas besoin d'analyser tout le fichier (9,4 Mio).
7. Si l'une des deux pistes se confirme en live, la question suivante serait : **le facteur/l'état qui grise EXFINE est-il lui-même dérivé d'un ID backup lisible/scriptable** (comme pour le RAW, `0x3c03b4`), ou bien **codé en dur** (donc un vrai verrou de code, pas de configuration) ? Pas de réponse possible sans les décompilations des points 1-2.
