# DSC-HX400V — Trace still-rec : où vont vraiment les logs (vérification + correctif)

Rédigé le 6 déc. 2026, **réécrit le même jour** après vérification de `sen.elf` et de la chaîne de
log complète. Question posée : `/log/ulogio_tlog.txt` est-il écrit en direct, donc lisible pendant
le test live RAW (`HX400V-RUNBOOK-TEST-LIVE.md`) ? Analyse statique, caméra déconnectée.

Étiquettes : **[établi]** (adresses/octets/désassemblage cités) · **[inféré]** · **[avis]**.

---

## 0. Verdict

1. **`/log/ulogio_tlog.txt` n'est PAS un journal en direct.** [établi] `sen.elf`/`libsencore.so`
   (moteur d'ajustement usine) ne fait que le **supprimer**. Le fichier est un **vidage à la demande**
   des zones de log mémoire, produit par `ulogio.elf alog` (option `-t` = tlog). Les logs vivants sont
   dans des **tampons circulaires en RAM, par sous-système**.
2. **Correctif de la version précédente de ce rapport.** Le traceur `libObj 0x640070` n'est **pas**
   déclenché à chaque capture. C'est `pvt_Debug_TestCmdGetInfo`, un **vidage de débogage appelé par une
   commande de test**. Il interroge le still-rec et affiche sa dernière notification mise en cache.
   Le « verrou contourné par `r0=1` » reste exact, mais il ne joue que quand cette commande est lancée.
3. **Le log normal de la séquence RAW est muet par construction.** [établi]
   `SequenceSequenceRawCaptureEvt Begin/SeqFin err:…` passe par `BizPrintf` avec l'ID de module `0x150`,
   absent de la liste blanche de `BizPrintf` : jamais imprimé, quels que soient les réglages.
4. **Ce qui reste utilisable en live** : un **vidage ulogio avant/après** la photo (`alog` + `lsnap`),
   comparé, comme filet générique ; et, levier précis à cartographier, déclencher
   `pvt_Debug_TestCmdGetInfo` par `testcmd.elf` puis vider ulogio.

---

## 1. `sen.elf` / `libsencore.so` : ils effacent les logs, ils ne les écrivent pas **[établi]**

- `sen.elf` (19 Ko) est un chargeur : il `dlopen` `libsencore.so` et lit `/var/.sen/.smode`.
- Dans `libsencore.so` (VA == offset), chaque chemin est **immédiatement suivi** de son message d'échec
  de suppression :
  `/log/ulogio_klog.txt` puis `failed to delete ulogio_klog.txt`, `/log/ulogio_tlog.txt` puis
  `failed to delete ulogio_tlog.txt`, `/log/escapelog.bin` puis `failed to delete …`.
- Références de code (`strref.py`) : `0x16292` (klog), `0x162aa` (tlog), `0x162c2` (escapelog), toutes
  dans le cas `0xff` d'une commande d'ajustement (voisine de `sens_adjCmd_exit`).
- Aucun autre binaire userland ne nomme `ulogio_tlog` (recherche sur tout `labo/`, images flash comprises :
  seules les copies de `libsencore.so` le contiennent).

---

## 2. Le vrai système de log : ulogio **[établi]**

| Pièce | Rôle | Preuve |
|---|---|---|
| Boîte aux lettres `0x008f0139` | file OSAL du démon ulogio | littéral à `libObj 0xa34dac` (passé à `osal_valloc_msg_wait`/`osal_snd_msg`) ; même constante dans `libosal_ulogio.so` (`0x7330`, `0x7348`) |
| `libosal_ulogio.so` | démon : reçoit (`osal_rcv_msg_tmo`), filtre (`ulogio_filter_*` par sous-système/composante/niveau), route vers des terminaux, a un serveur telnet | imports `socket/bind/listen/accept`, `grantpt/ptsname/setsid/vfork/execl` |
| `ulogio.elf` (`n15-full/bin`) | CLI de contrôle (`ulogio` = lien 0 octet) | aide complète dans `.rodata` (§2.1) |
| `appdbglv.sh` | script Sony de réglage des niveaux | `APPSYSTEM_NO=131` (= `0x83`), composantes `1 view, 2 model, 3 vmng…` |

Les enregistrements de `testmode_debugPrint` portent **sous-système `0x83` = 131 (APPSYSTEM)**,
**composante 2 = `model`**, **niveau 1**. Les niveaux de la CLI sont dans l'ordre
`ERROR|WARNING|DEBUG|INFO` : niveau 1 = ERROR [inféré, cohérent avec la règle « `r0==1` toujours
imprimé » et le filtre par défaut `filter on 0 error`].

### 2.1 Commandes `ulogio.elf` (aide extraite)

**Sûres pour le test** (lecture, ou écriture dans `/tmp` seulement) :
- `alog [-p PATH] [-b f] [-d f] [-k f] [-t f]` : sauvegarde toutes les zones de log dans des fichiers.
  **C'est elle qui produit `/log/ulogio_*.txt`** quand `PATH=/log`. Toujours passer `-p /tmp/…`.
- `lsnap <SubSystemID> <fichier>` : instantané d'un sous-système.
- `lstart <SubSystemID> <fichier>` / `lstop <SubSystemID>` : capture séquentielle.
- `filter info`, `tlist`, `logaddr`, `help`.

**À NE PAS utiliser** : `telnet up/down` (persistant, redémarrage requis, entrerait en conflit avec
le telnet de Tweak sur le port 23 : `ulogio_telnetd_init` fait `bind` sur `htons(23)` =
`0x1700`), `crash` (déclenche le gestionnaire d'exception), `mb/mw/ml/mf/mu` (écriture mémoire via
`/dev/mem`), `uipc`, `filter abort`, `efree`. `filter on/off/clear` modifie le filtrage ; il est
peut-être sauvegardé (`ulogio_filter_save_setting_f`). Remise par défaut selon `appdbglv.sh -d` :
`filter clear` puis `filter on 0 error`.

---

## 3. Le traceur `0x640070` est un vidage de commande de test **[établi]**

- Prologue réel à `0x640070` (`push {r4-r7,lr}`), et non `0x640080`.
- Il appelle un GetInfo (`r1=0xe00`) qui rend le **type de la dernière notification** dans `[r7+0xc]`,
  puis affiche des champs **mis en cache dans l'objet** (`r4+0xa0` … `r4+0x104`).
- L'argument `%s()` de toutes ses lignes est la chaîne `0xef4f00` = **`pvt_Debug_TestCmdGetInfo`**.
- Aucun `bl`/`blx`, aucun pointeur en données, aucune référence PIC vers `0x640070/71`.
  **Seul accès** : la tranche `0x640b6a` (`push; pop; b.w 0x640070`), l'un des cas du répartiteur
  **`0x640b76`** (`cmp r1,0x10; tbh [pc,r1,lsl 1]` : sous-commande de test 0…16).
- Conséquence : `INFO_NOTIFY_RAW_CAPTURE` / `INFO_NOTIFY_JPEG_FILE` (chaînes `0xef5164` / `0xef51dd`)
  ne sortent **que si l'on lance cette commande de test**. Elles sortent alors au niveau ERROR dans
  ulogio (sous-système 131), donc capturables par `lsnap 131`.

---

## 4. Le log normal de la séquence RAW : muet par construction **[établi]**

- Sites dans `libObj` : `[ObjScalar]SequenceSequenceRawCaptureEvt Begin seqId` (`0x368ef4`), `SetParam`
  (`0x368e0e`), `Response ticket` (`0x368ea2`), `SeqFin seqId err:0x%x` (`0x368d88`), plus
  `SequenceSequenceRawCaptureCmd::convertParameter`, `SequenceAppGetRawParseInfoCmd…`.
- Appel : `OBJAVBBCBASECLASS::BizPrintf(0x150, 1, 4, 'C', fmt, …)` (`libBizFw`), précédé d'une garde
  `libObj 0x1a1b08` qui renvoie la variable importée `avbizPrintLevel` (log seulement si `> 0`).
- `BizPrintf` sort par `printf`/`puts` (stdout du process). Il teste `masque & bit` où le bit dépend
  de l'**ID de module** : liste blanche `0x29, 0x2a, 0x2b, 0x2d, 0x35, 0x53, 0x54, 0x55, 0x63, 0x17a`
  (ou table de niveau pour `0x55`). **Tout autre ID, dont `0x150`, donne `r3 = 0`**, donc rien n'est
  jamais imprimé.
- Pour mémoire, les gardes viennent du backup via `envDebugPrintInit()` :
  `0x01480010` → `avbizPrintLevel` (`Read1Byte`, actuellement `00`), `0x01480011` → masque
  (`Read4Byte`, actuellement `00000000`). **Inutile d'y toucher** pour le RAW : l'ID `0x150` reste
  filtré. Les ouvrir ne ferait que déverser les autres modules sur stdout.

---

## 5. Méthode live retenue

`raw_exfine_live.py trace --tag avant` **avant** la photo, puis `trace --tag apres` **après**.
Chaque appel :
1. `ulogio.elf alog -p /tmp/ulog_<tag>` (toutes les zones) et `ulogio.elf lsnap 131 …/app131.bin` ;
2. extrait le texte (`strings`) dans `/tmp/ulog_<tag>.txt` ;
3. pour `apres` : n'affiche que les **lignes nouvelles** (absentes d'`avant`) qui contiennent
   RAW/ARW/STLREC/JPEG/err.

Aucun filtre n'est modifié. **Correctif du 6 déc.** : `/tmp` du boîtier n'est **pas** de la RAM mais
une partition vfat de la mémoire interne (`/dev/nflasha10`, relevé par `mount`) ; les vidages sont de
petits fichiers à effacer après usage (`rm -rf /tmp/ulog_*`). En pratique, `trace` ne fonctionne pas
sur ce boîtier : `tail` et `wc` sont absents de la busybox. **[avis]** C'est un filet générique : si le
refus du RAW est journalisé quelque part au niveau ERROR (still-rec, DSP, écriture), il apparaîtra
dans le diff et localisera le verrou. S'il n'est journalisé nulle part, le diff sera vide, et la preuve
primaire reste le fichier sur la carte + `bk r 1070013`.

---

## 6. Le levier `pvt_Debug_TestCmdGetInfo` : ce qui est établi, et le mur

Déclencher `pvt_Debug_TestCmdGetInfo` afficherait la **dernière notification still-rec en cache**
(`INFO_NOTIFY_RAW_CAPTURE` contre `INFO_NOTIFY_JPEG_FILE` + `imageType`). Cartographie de cette passe :

**[établi] La cible est entièrement identifiée côté modèle :**
- Le répartiteur `0x640b76` est **la vfn n°17** (offset vtable `0x44`) de la classe
  **`ModelScalarStillRecPatch`** (typeinfo `0xef5321`, vtable primaire méthodes à partir de VA
  `0x1248d90`, slot n°17 = `0x1248dd4` = `0x640b77`). **Modèle id = `0xf0` (240)** (registre :
  fabrique `ModelScalarStillRecPatchToInstance`).
- `0x640b76` fait `cmp r1,0x10 ; tbh [pc,r1,lsl 1]` : `r1` = **sous-commande 0…16**. La table (base
  `0x640b84`) envoie la **sous-commande 15** vers la tranche `0x640c16 → b.w 0x640b6a → 0x640070`
  (`pvt_Debug_TestCmdGetInfo`). **Donc : modèle `0xf0`, vfn#17, sous-commande `15`.**
- `testcmd.elf [--sync] <osal_id> <data…>` envoie un message OSAL (`testcmd_sndmsg → osal_snd_msg`).
  Le **1er mot (u32) du payload** sert de sous-id de routage (`testcmd_sndmsg` `0x1099` : lit
  `data[0..3]` en little-endian et le passe aux primitives OSAL). `osal_id` = `<octet sous-système><mot
  commande>` : l'exemple connu `appdbglv.sh -q` vise l'APPSYSTEM (`0x83`) avec
  `testcmd.elf --sync 0x83014b str"other" 0x1700200C str"str" 0x17002009 <nom>`. Le sous-système
  **MODÈLE** est `0x87` (135, `MODELSUBSYS_NO`).

**[non résolu — le mur] Ce qui manque pour une commande exacte :**
1. le **mot de commande** de l'`osal_id` du sous-système modèle (`0x87????`) qui route un testcmd vers
   la vfn#17 d'un modèle donné ;
2. l'**encodage du payload** qui sélectionne le modèle `0xf0` **et** la sous-commande `15` (les ids
   `0x170020xx` de l'exemple montrent un schéma structuré non décodé).

C'est **le même mur** que la table des 234 commandes de `C_RAWDATA_CAP` (`HX400V-TRANSACTIONSTART.md`) :
le routage testcmd→modèle n'est pas reconstituable de façon fiable sur l'extraction partielle.

**[avis] Pourquoi je ne devine pas la ligne `testcmd.elf`.** Un mauvais `osal_id`/payload n'est pas
inoffensif : `testcmd` et `ulogio uipc` écrivent dans une file arbitraire, et d'autres testcmds
écrivent en mémoire (`mb/mw/ml`) ou changent des réglages. Émettre une commande « au hasard » vers
`im.elf` peut le planter ou modifier un état. Donc, en l'état, **je ne fournis pas** d'invocation
`testcmd` : il faudrait d'abord confirmer l'`osal_id`+payload exacts (statiquement en cassant ce
routage, ou en observant en live un testcmd modèle émis par le boîtier lui-même).

**Conséquence pratique : ce levier reste optionnel.** La méthode `trace --tag avant/apres` (diff des
logs ulogio, §5) localise déjà le verrou si un refus est journalisé au niveau ERROR, sans ce risque.
Le dump testcmd n'ajouterait que le **type de notification en cache**, et seulement une fois le
routage confirmé.

---

## 7. Adresses

| Quoi | Fichier | Adresse / valeur |
|---|---|---|
| Effacement des logs (cas `0xff`) | `libsencore.so` | `0x16292` / `0x162aa` / `0x162c2` |
| Boîte aux lettres ulogio | `libObj.so` / `libosal_ulogio.so` | `0x008f0139` (`0xa34dac` / `0x7330`) |
| `testmode_debugPrint` / `testmode_changeDebugPrint` | `libObj.so` | `0xa34e08` / `0xa34df8` ; flag `.bss 0x138cc10` |
| Traceur `pvt_Debug_TestCmdGetInfo` | `libObj.so` | `0x640070` ; tranche `0x640b6a` ; répartiteur `0x640b76` (`cmp r1,0x10;tbh`), table `0x640b84`, **sous-commande 15** |
| Modèle `ModelScalarStillRecPatch` id `0xf0` | `libObj.so` | vtable méthodes dès VA `0x1248d90`, **vfn#17** = `0x1248dd4`→`0x640b77` ; typeinfo `0xef5321` ; fabrique `ModelScalarStillRecPatchToInstance 0x640cd1` |
| Encodeur de message testcmd (payload[0]=sous-id) | `libtestcmd.so` | `testcmd_sndmsg 0x1099` |
| Sous-systèmes (appdbglv) | — | APP `0x83`=131, MODÈLE `0x87`=135, VUE `0x88`=136 |
| Garde `avbizPrintLevel` | `libObj.so` | `0x1a1b08` (GOT `0x12b7764`) |
| `BizPrintf` (liste blanche d'ID) | `libBizFw.so` | `0x3e7bc` ; table niveaux `0x45284` ; masque `.bss 0x5294c` |
| `avbizPrintLevel` | `libBizFw.so` | `.data 0x527bc` |
| `envDebugPrintInit` | `libBizFw.so` | `0x3e750` |
| Backup niveau / masque BizPrintf | backup | `0x01480010` = `00` ; `0x01480011` = `00000000` |
| Serveur telnet ulogio (ne pas activer) | `libosal_ulogio.so` | `ulogio_telnetd_init 0x4194`, port `htons(23)` |
