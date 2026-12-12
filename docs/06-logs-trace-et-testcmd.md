# 06 — Logs, trace et commandes de test

Ce qui a été cartographié pour savoir **ce que le still-rec fait réellement** pendant une capture. Ce
n'est plus nécessaire pour activer le RAW, mais c'est la base pour comprendre un futur refus (une autre
valeur, un autre mode). Détail : `analyses/rapports/HX400V-TRACE-STILLREC.md`.

## 1. Le système de log : ulogio [établi]

| Pièce | Rôle |
|---|---|
| Boîte aux lettres OSAL `0x008f0139` | file du démon de log ; littéral à `libObj.so` `0xa34dac`, même constante dans `libosal_ulogio.so` |
| `libosal_ulogio.so` | démon : reçoit les enregistrements, filtre par sous-système / composante / niveau, route vers des terminaux, sauvegarde dans des fichiers |
| `/usr/bin/ulogio.elf` | interface en ligne de commande (dans l'extraction, `ulogio` sans extension est un fichier de 0 octet, probablement un lien perdu) |
| `appdbglv.sh` | script Sony de réglage des niveaux ; sous-systèmes APP `131` (`0x83`), MODÈLE `135` (`0x87`), VUE `136` (`0x88`) |

Les logs vivants sont dans des **tampons en mémoire, par sous-système**. `/log/ulogio_tlog.txt` n'est
**pas** un journal en direct : c'est un vidage produit à la demande par `ulogio.elf alog`. La
bibliothèque d'ajustement usine (`libsencore.so`, chargée par `sen.elf`) ne fait que supprimer ces
fichiers.

### Commandes `ulogio.elf` (aide extraite du binaire)

Sans danger : `alog [-p CHEMIN] [-b f] [-d f] [-k f] [-t f]` (vide toutes les zones dans des fichiers),
`lsnap <sous-système> <fichier>`, `lstart` / `lstop`, `filter info`, `tlist`, `logaddr`, `help`.

**À ne pas utiliser** : `telnet up/down` (réglage persistant, redémarrage requis ; le serveur ulogio
écouterait sur le port 23, le même que le telnet de Tweak : `htons(23)` relevé dans
`ulogio_telnetd_init` **[inféré]**), `crash` (déclenche le gestionnaire
d'exception), `mb/mw/ml/mf/mu` (écriture en mémoire physique), `uipc`, `filter abort`, `efree`.

## 2. Deux canaux de log dans `libObj.so`

### `testmode_debugPrint` (`0xa34e08`) → ulogio

```
si (g_flag != 0  ou  r0 == 1  ou  r0 == -1) : formate puis envoie à ulogio
```

- `g_flag` : octet en `.bss` (`0x138cc10`), basculé par `testmode_changeDebugPrint` (`0xa34df8`).
- Les appels avec `r0 == 1` sortent toujours **[établi]** ; `1` correspond très probablement au niveau
  ERROR de ulogio **[inféré]**.
- Enregistrement : sous-système `0x83` (APP), composante 2 (`model`), niveau 1, envoyé par
  `osal_snd_msg` à la boîte `0x8f0139`.

### `BizPrintf` (`libBizFw.so` `0x3e7bc`) → stdout du processus

- Gardé par `avbizPrintLevel` (backup `0x01480010`, `00` sur ce boîtier) et un masque (backup
  `0x01480011`, `00000000`), lus une fois par `envDebugPrintInit`.
- N'imprime que pour une **liste blanche d'identifiants de module** : `0x29, 0x2a, 0x2b, 0x2d, 0x35,
  0x53, 0x54, 0x55, 0x63, 0x17a`.
- Les lignes de la séquence RAW (`[ObjScalar]SequenceSequenceRawCaptureEvt Begin seqId…`, `SeqFin …
  err:0x%x`) utilisent l'identifiant `0x150`, **hors liste** : elles ne s'impriment jamais, quels que
  soient les réglages.

## 3. Le vidage de diagnostic du still-rec

`pvt_Debug_TestCmdGetInfo` (`libObj.so` `0x640070`) interroge le still-rec (GetInfo `0xe00`) et affiche
la **dernière notification en cache**, par exemple :

```
[M_SCALAR_STLRECPATCH] pvt_Debug_TestCmdGetInfo() GetInfo: INFO_NOTIFY_RAW_CAPTURE
[M_SCALAR_STLRECPATCH] pvt_Debug_TestCmdGetInfo()  out: result=0x%x ticket=0x%08x
[M_SCALAR_STLRECPATCH] pvt_Debug_TestCmdGetInfo() GetInfo: INFO_NOTIFY_JPEG_FILE
[M_SCALAR_STLRECPATCH] pvt_Debug_TestCmdGetInfo()  out: imageType=0x%x imageSize=(%d,%d) fileSize=%d
```

Elle ne se déclenche **pas** à la capture : c'est une **commande de test**.

| Maillon | Valeur |
|---|---|
| Classe | `ModelScalarStillRecPatch`, **modèle `0xf0`** (240) |
| Répartiteur | `0x640b76`, **méthode virtuelle n°17** (offset vtable `0x44`) ; `cmp r1,0x10 ; tbh` |
| Sous-commande | **15** → `0x640c16` → `0x640b6a` → `0x640070` |
| Envoi d'un testcmd | `testcmd.elf [--sync] <osal_id> <données…>` (chiffre = 4 octets, chaîne = 128 octets) ; `libtestcmd.so` `testcmd_sndmsg` `0x1099` |
| Exemple connu (APP) | `testcmd.elf --sync 0x83014b other 0x1700200C str 0x17002009 <nom>` (dans `appdbglv.sh`) |

**Non résolu** : le mot de commande de l'`osal_id` du sous-système modèle (`0x87????`) et l'encodage
des données qui sélectionnent le modèle `0xf0` et la sous-commande 15. Un `osal_id` ou des données
erronés envoient un message à une file arbitraire de `im.elf` ; certaines commandes de test écrivent
en mémoire. **Ne pas deviner cette commande.**

## 4. En pratique sur ce boîtier

- La commande `trace` de l'outil (vidage ulogio avant/après) **ne fonctionne pas** ici : `tail` et `wc`
  sont absents de la busybox. Les vidages sont créés dans `/tmp/ulog_*`. `/tmp` est une
  partition de la mémoire interne, pas de la RAM : ces fichiers persistent jusqu'à leur suppression.
- Pour un futur diagnostic, récupérer les vidages et les comparer sur le PC.
