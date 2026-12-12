# 08 — Méthodes de rétro-ingénierie

Comment refaire ou prolonger l'analyse. Rien de ce qui suit n'est nécessaire pour activer le RAW.

## 1. Outils

| Outil | Version utilisée | Usage |
|---|---|---|
| rizin | 0.9.1 | désassemblage Thumb ciblé (`pd`), analyse complète sur les petites bibliothèques |
| Ghidra | 12.1.4 | décompilation, en mode headless pour `libObj.so` (`tools/DecAt.java`) |
| readelf, xxd, c++filt | binutils | sections, relocations, symboles, octets bruts, noms C++ |
| Python 3 | bibliothèque standard | tous les scanners de `tools/` |

Le firmware 2.10 doit être extrait par tes soins ; ce dépôt n'en contient aucun octet. Les outils
attendent les bibliothèques n15 dans une arborescence du type
`labo/a-analyser/firmware-hx400v-v210/n15-full/lib/`.

## 2. Adressage

- Les bibliothèques sont des ELF ARM partagés dont le premier segment `LOAD` commence à l'adresse
  virtuelle 0 et à l'offset fichier 0 : **dans le code et `.rodata`, adresse virtuelle = offset
  fichier**.
- Dans les segments de données, ce n'est plus vrai. Pour `libObj.so`, `.data.rel.ro` est à l'offset
  `0x11fe9e0` pour l'adresse `0x12069e0`, soit un décalage de `0x8000`. Toujours passer par
  `readelf -SW` pour convertir.
- Ghidra (`DecAt.java`) charge `libObj.so` à `0x10000` : adresse Ghidra = offset fichier + `0x10000`.

## 3. Désassembler en Thumb avec rizin

```bash
rizin -q -e bin.cache=true \
  -c 'e anal.arch=arm; e asm.bits=16; e anal.in=io.maps; e scr.color=0; s 0x108c90; pd 44' \
  CautionConfig.so
```

- `asm.bits=16` est indispensable : le code est en Thumb-2. Le script `dis_plt.sh` force `asm.bits=32`
  et ne convient qu'aux stubs ARM.
- Sur `libObj.so` (20 Mo), **ne pas lancer `aaa`/`aar`** : trop lent, et l'analyse ne résout pas les
  références PIC. `aaa` sur `libBizFw.so` dépasse aussi 2 minutes. Sur les petites bibliothèques
  (`libosal_ulogio.so`, 31 Ko), `aaa` puis `axt` / `pdf` marchent bien.

## 4. Retrouver qui utilise une chaîne (code PIC)

Le code charge les adresses de chaînes ainsi :

```
ldr  rN, [pc, #imm]     ; littéral L
...
add  rN, pc             ; rN = L + (adresse de ce add + 4)
```

Cible = `L + adresse_add + 4`. `tools/scan_refs.py` et `tools/strref.py` balaient tout `.text` pour
retrouver ces paires et indiquer quelle instruction vise une chaîne donnée. C'est ce qui a permis de
localiser les traceurs et les séquences dans `libObj.so`, là où rizin et Ghidra échouaient.

## 5. Résoudre une fonction importée

Un appel externe passe par un stub ARM :

```
add  ip, pc, #A
add  ip, ip, #B
ldr  pc, [ip, #C]!
```

Case de GOT = `stub + 8 + A + B + C`. `readelf -rW` donne le symbole (`R_ARM_JUMP_SLOT` ou
`R_ARM_GLOB_DAT`) de cette case. `tools/plt.py` le fait ; pour `libObj.so`, la section `.plt` est à
`0x197178`–`0x1a15b0`, juste avant `.text`. Les immédiats ARM sont des rotations : valeur = `imm8`
tournée à droite de `2 × rot`.

Piège : `readelf -SW | awk '$2==".plt"'` rate les sections d'indice inférieur à 10 (`[ 9]` fait deux
champs). Chercher plutôt avec `grep '\.plt'`.

## 6. Retrouver les appelants d'une fonction

Il faut décoder les branchements Thumb-2 de 32 bits :

- `BL` : 2e demi-mot `11x1…` ; `BLX` : `11x0…` (cible alignée sur 4) ; `B.W` : `10x1…`.
- `I1 = NOT(J1 XOR S)`, `I2 = NOT(J2 XOR S)`, décalage =
  `signe(S:I1:I2:imm10:imm11:0)` sur 25 bits ; cible = adresse + 4 + décalage.

Penser aux **appels terminaux (`b.w`)** : `pvt_Debug_TestCmdGetInfo` n'est atteinte que par un `b.w`,
qu'un balayage limité aux `bl` ne voit pas.

Pour une table `tbb`/`tbh` : cible = adresse de l'instruction + 4 + 2 × entrée.

## 7. Lire une vtable C++ (ABI Itanium, ARM)

```
[offset-to-top][pointeur typeinfo][vfn0][vfn1]...
```

- Dans `.data.rel.ro`, chaque pointeur porte une relocation `R_ARM_RELATIVE` dont la valeur est
  stockée en place : on peut lire les adresses directement.
- typeinfo à héritage simple : `[vptr de __si_class_type_info + 8][nom][typeinfo de la base]`. Le nom
  est mangé : `24ModelScalarStillRecPatch`.
- Numéro de méthode = (adresse de la case − adresse de vfn0) / 4. Exemple :
  `(0x1248dd4 − 0x1248d90) / 4 = 17`.
- Un appel virtuel ressemble à `ldr r3,[r0] ; ldr r3,[r3,#0x44] ; blx r3`. L'offset `0x44` est très
  courant (390 sites dans `libObj.so`) : il ne suffit pas à identifier l'appelant.

## 8. Patch mémoire en direct

1. Trouver le processus qui mappe la bibliothèque : `grep -l CautionConfig.so /proc/[0-9]*/maps`.
2. Lire `/proc/<pid>/maps`, prendre le segment qui contient l'offset fichier ;
   adresse = début + (offset − offset du segment).
3. Lire, vérifier les octets attendus, écrire, relire :
   ```sh
   dd if=/proc/144/mem bs=1 skip=126905520 count=2 of=/tmp/_rb.bin
   dd if=/tmp/_wb.bin of=/proc/144/mem bs=1 seek=126905520 count=1
   ```
   `skip` et `seek` sont en **décimal**.
4. Une écriture dans un segment de code privé déclenche une copie sur écriture : le processus exécute
   la version modifiée. Un redémarrage l'efface.

`tools/raw_exfine_live.py patch/restore` automatise tout cela, avec vérification avant et après.

**Leçon du 6 décembre** : un patch mémoire n'agit que sur du code qui **s'exécute encore**. Le menu
Qualité est construit une seule fois : `_getSubNode` n'a qu'un appelant, le constructeur du nœud
racine. Patcher ce code après coup n'a rien changé. La bonne cible était la **donnée** que ce code
avait produite (la liste gardée dans le nœud) : chercher les appelants (références au stub PLT) avant
de patcher du code ([docs/13](13-raw-au-menu-natif.md)).

## 9. Le backup

- Export hors appareil : fichiers `Backup.json` / `Backup.bin` (champs `id`, `subsystem`, `offset`,
  `size`, `maxSize`, `attr`, `attrNames`, `hex`). Utile pour chercher des réglages sans toucher au
  boîtier.
- Sur le boîtier : `bk.elf r|w|s`.
- Côté code : `BackupManager::Bkup_Read(id, &valeur)` ; dans `libBizFw.so`, `AvbbcBackup::Read1Byte`
  et `Read4Byte`.

## 10. Pièges rencontrés

| Piège | Parade |
|---|---|
| `rizin aar` / `aaa` sur `libObj.so` | désassemblage ciblé + scanners Python |
| Pseudo-code Ghidra qui fusionne des branches | toujours vérifier en désassemblage brut |
| `bk` introuvable | c'est `bk.elf` |
| busybox sans `head`, `tail`, `wc` ; `which` inopérant | filtrer côté PC |
| `/tmp` du boîtier pris pour de la RAM | c'est une partition de la mémoire interne (`/dev/nflasha10`) |
| Boîtier injoignable après une pause | il s'est mis en veille : relancer sa fonction réseau |
| Patch mémoire sans effet visible | vérifier que le code patché est encore exécuté (ici, `_getSubNode` n'est appelé que par un constructeur) ; viser plutôt la donnée qu'il a produite |
| Conclure trop vite « impossible » sur la foi de la gamme commerciale | tester la variable isolée en direct |
| Écarter un essai parce qu'il n'expliquerait pas tout (cas de `0x01070013` le 18 nov.) | s'il est bon marché, réversible et peut répondre « oui », le faire quand même |
| Un rapport de session présenté comme preuve | relire les adresses et octets cités soi-même |
