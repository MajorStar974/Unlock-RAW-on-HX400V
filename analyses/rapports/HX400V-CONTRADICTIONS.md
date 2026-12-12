# Contradictions A / B / C et les six renvois `.ARW`

Pas de flash. Pas d’écriture de `0x01070013`. Les phrases « dormant » et « faisable » ne sont pas reprises.

VA = offset fichier pour `libObj.so` (`.text` Addr = Off = `0x1a15b0`) et pour les sites cités de `libmpr.so` (les adresses désassemblées tombent sur les octets lus).

---

## A — `sa_camdsp_bayer.bin`

Les deux rapports parlaient de choses différentes. Les deux phrases brutes sont vraies, et aucune ne prouve un appel DSP.

| Point | Rapport 1 | Rapport 2 | Statut | Preuve |
|---|---|---|---|---|
| Nom du fichier | présenté comme preuve DSP Bayer | « le nom n’est dans aucun ELF » | corrigé | ELF `n15-all` : 40 fichiers, 0 hit `sa_camdsp_bayer`. Le nom est une entrée de répertoire ext2 |
| En-tête `CAMDSP_B0.00` | lié au Bayer | non repris | corrigé | présent seulement dans ce blob, offset `0x14`. Les JPEG voisins ont d’autres magics. Le mot `bayer` est absent du blob (compte 0) |

Sortie :

```
NEEDLE b'sa_camdsp_bayer.bin'
  HIT nflasha15.ext2 off=0x319b218 ctx=...sa_camdsp_bayer.bin...sa_frc2.bin
  (aucun hit ELF)

debugfs stat /sabin/sa_camdsp_bayer.bin
  Inode 39642  Mode 0444  Size 595332

/tmp/sa_camdsp_bayer.bin
  head_hex aa0a13910400000200040001040001000000000043414d4453505f42302e3030
  CAMDSP_B0.00 at 20
  bayer count 0

sa_jpeg_enc_1unit.bin  head=SAJPGE_U0x02
sa_jpeg_dec_1unit.bin  head=SAJPGD_U0x01
sa_frc2.bin            head=SA_FRC2_0x00
```

Le rapport 1 a pris le nom de fichier plus ce magic pour une preuve d’exécution Bayer. Le nom vient du répertoire `/sabin` de `nflasha15.ext2`, pas d’un ELF. `CAMDSP_B0.00` est le magic de ce fichier-là, pas une chaîne « Bayer », et pas le magic des encodeurs JPEG du même dossier. Aucun ELF parcouru ne cite `sa_camdsp_bayer`. Appel pendant une photo : non prouvé.

`rawMainCFAPattern` est une autre chaîne, dans `libObj.so`, pas dans ce blob. Elle ne rattache pas le fichier.

---

## B — `pvt_ActionSetInitLiro` `0x67c968`

| Point | Rapport 1 | Rapport 2 | Statut | Preuve |
|---|---|---|---|---|
| La fonction lit `0x01070013` et appelle `0x6789a4` | (pas dans le rapport pipeline) | oui, sans appelant | confirmé pour le corps ; corrigé pour « chemin actif » | désassemblage ci-dessous |
| Export dynsym | — | — | non exportée | `readelf -Ws` : `NO_DYNSYM_MATCH` |
| Pointeur 32 bits / BL | — | aucun BL | confirmé : aucun littéral, aucun BL, aucun `movw`/`movt` des moitiés | compte 0 |

```
0x67c968  push {r4, r5, r6, r7, lr}
0x67c976  add r1, pc          ; chaîne pvt_ActionSetInitLiro (fichier 0xf030ba, une occurrence)
0x67c9be  ldr r0, [pc, #0x88] ; mot 0x01070013
0x67c9c4  blx 0x199e80
0x67c9d0  str r3, [sp]
0x67c9d4  bl  0x6789a4

section .text  addr=off=0x1a15b0  size=0xc087e4  contient 0x67c968
literal 0x67c968 count=0
literal 0x67c969 count=0
BL vers 0x67c968 count=0
movw #0xc968 count=0
movt #0x0067 count=0
```

Pas de pointeur dans `.data`, `.data.rel.ro`, `.rodata`, `.got` : le mot `0x67c968` / `0x67c969` est absent du fichier entier, donc de ces sections. Code mort apparent pour un appel direct, une vtable ou une GOT. Une adresse calculée autrement qu’en `movw`/`movt` de ces moitiés n’a pas été modélisée : non prouvé qu’un tel calcul existe. Aucun site ne l’invoque.

---

## C — `0x67dca6` et la taille 4

| Point | Rapport 2 | Statut | Preuve |
|---|---|---|---|
| Seul `bl` vers `0x678bcc` est `0x67dca6` | oui | confirmé | scan BL du fichier : un seul site |
| Ce site passe la taille 4 | sous-entendu comme voie menu | corrigé | il passe `r5`, pas l’immédiat 4 |
| `0x01070013` est lu seulement si une valeur vaut 4 | oui, à l’intérieur de `0x678bcc` | confirmé pour ce `cmp` seulement ; un autre getter lit l’octet sans ce test (étape 1) | `0x678c2c`, getter `0x77de68` |

```
0x67daee  mov r5, r0          ; retour de bl 0x447db2
0x67daf2  bl  0x447d7a
0x67daf6  cmp r0, #0x2a
...
0x67db1c  cmp r0, #0xf
0x67db1e  bne 0x67de4c
0x67db22  b   0x67dca2
0x67dca2  mov r0, r4
0x67dca4  mov r1, r5          ; pas un immédiat
0x67dca6  bl  0x678bcc

0x678c1c  movw r2, #0x14d     ; id de paramètre taille
0x678c2a  ldr  r3, [r7, #0x24]
0x678c2c  cmp  r3, #4
0x678c2e  beq  0x678cea        ; là seulement, lecture de 0x01070013
```

`0x67dca6` est pris quand le retour de `0x447d7a` vaut `0x0f`. La taille comparée à 4 est lue plus tard depuis le paramètre `0x14d` / le champ objet `+0x444` (`0x65280c`), ou reste 0 si cette lecture est sautée (`cbz` vers `0x678c2a` avec la case mise à 0 en `0x678bd4`). Rien à `0x67dca6` ne place 4 dans ce registre.

Noircir : il n’est pas prouvé que `0x01070013` atteint `0x6789a4` par `0x67dca6`. Il n’est pas non plus prouvé que la valeur comparée ne vaut jamais 4 : ce serait un état runtime du paramètre `0x14d`, absent des octets de l’appel.

---

## Six renvois du suffixe à `0x6ef23a`

Octets en `libmpr.so` :

```
0x6ef210  CF\DSC0%04ld.MPO \0 \DCIM\%3ldMSDCF\DSC0%04ld.ARW \0
```

`0x6ef23a` est le `.ARW` final de cette chaîne de format (les six `add pc` résolvent une C-string dont le premier caractère est `.`). Ce n’est pas un pointeur sur le `\` du `sprintf` numéroté. Les six sites s’en servent comme suffixe `.ARW\0`.

| Instruction | Fonction | Rôle | Preuve |
|---|---|---|---|
| `0x327a84` | `0x327a1c` | construction : `r8==1` → `.JPG`, `==2` → `.MPO`, sinon `.ARW`, puis `bl 0x72d78`, puis chaîne `DCIM` et `bl 0x2e2a28` | choix d’extension puis chemin |
| `0x348e26` | `0x348b24` | construction : `sb==3` → `.JPG`, `==4` → `.ARW`, sinon `.MPO`, `bl 0x72d78`, log `dfs::Move dstPath ` | chemin de destination d’un move |
| `0x349e3c` | `0x349df0` | construction : `r4==0` → `.JPG`, `==2` → `.ARW`, `==1` → `.MPO`, `bl 0x72d78` | copie du suffixe, pas un `cmp` du résultat |
| `0x50f778` | `0x50f710` | construction : même schéma que `0x327a1c` (`r8`, puis `DCIM`, `bl 0x2e2a28`) | choix d’extension puis chemin |
| `0x6810be` | `0x680e64` | test : `bl 0x72d9a` puis `cmp r0, #0` | comparaison |
| `0x68920a` | `0x688ddc` | test : `bl 0x72d9a` puis `cmp r0, #0` | comparaison |

Aucun des six ne charge le début `\DCIM\%3ldMSDCF\DSC0%04ld.ARW`. Aucun n’est, sur ces instructions, le `sprintf` du nom numéroté de prise. Deux construisent un chemin DCIM avec le suffixe (rôle b, pas isolé comme « création au déclenchement »). Un construit une destination de move. Un copie le suffixe. Deux testent.

---

## Étape 1

`bk w 0x01070013 02` écrit un octet lu à plusieurs endroits. Relecture du 18 nov. 2026 : la phrase « seul `InitLiro` et le cas taille = 4 » est incomplète.

| Site | Ce qu’il fait | Appelants directs |
|---|---|---|
| `0x67c9be` dans `pvt_ActionSetInitLiro` `0x67c968` | charge l’identifiant puis `blx 0x199e80`, puis appelle `0x6789a4` | aucun `BL` |
| `0x678d08` dans `pvt_ActionSetStillFormat` `0x678bcc` | même lecture, seulement si `r3 == 4` à `0x678c2c` | un `BL`, `0x67dca6`, qui passe `r5` et non l’immédiat 4 |
| `0x77de68` | getter : met l’identifiant dans `r1`, appelle `0x77ce92` (relais vers le même stub `0x199e80`), renvoie l’octet par `ldrsb` | `0x77f968`, `0x781920` |

`0x77f948` (qui contient `0x77f968`) a quatre appelants, dont `0x783c3a`. `0x781900` a un appelant, `0x784d26`. Au site `0x783c46`, la chaîne résolue est `model/CAMERA` (`0xf0aba5`). Dans `0x77f948`, le getter n’est pas inconditionnel : il suit une lecture de `0x01070111` (`0x77de40`) et un `blx 0x19db84`.

Le littéral `0x01070013` apparaît aussi en `0x674b86`, `0x67602a` et `0x79b1d4`, où il est recopié dans une structure. Ces trois sites ne sont pas la lecture de l’octet au déclenchement.

Réponse : **non prouvé** qu’une prise lit cet octet et l’envoie comme type de fichier. Un lecteur du modèle caméra existe. Un JPEG ou un `.ARW` après l’écriture ne nomme pas lequel des trois corps a tourné.

Point à instrumenter d’abord, sur une prise réelle : la valeur de `r3` à `0x678c2a`, la valeur passée en argument type à `0x6789a4` (`sb` à `0x678ac4`), et le retour de `0x77de68`. Cette trace n’existe pas dans les artefacts.
