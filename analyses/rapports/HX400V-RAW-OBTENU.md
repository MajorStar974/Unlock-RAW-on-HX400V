# DSC-HX400V — RAW obtenu : résultat, recette, automatisation

Rédigé le 6 déc. 2026, juste après le test en direct. Firmware v2.10, boîtier jailbreaké par
OpenMemories: Tweak. **Ce document remplace les conclusions « RAW abandonné » et « probabilité
faible » des rapports précédents.**

Usage personnel. Ne pas redistribuer firmware, clés ni `Backup.bin`.

Étiquettes : **[établi]** (vu en direct ou adresse/octets cités) · **[inféré]** · **[non vérifié]** · **[avis]**.

---

## 0. Le résultat en une page

| Question | Réponse |
|---|---|
| Le HX400V peut-il écrire un fichier RAW ? | **Oui. [établi]** Le 6 déc. 2026, chaque déclenchement a écrit un `.ARW` **et** un `.JPG`. |
| Comment ? | **Un seul octet de réglage** : backup `0x01070013` (type de fichier) passé de `00` à `02`, puis synchronisé. Aucun patch de code nécessaire. |
| Preuve | `DSC05212` à `DSC05217`, chacun en `.ARW` + `.JPG`. `DSC05217.ARW` = **21 319 808 octets**, en-tête TIFF `II*\0`, chaînes `SONY` et `DSC-HX400V v2.10`. JPEG associé : 5184×3888, 5 992 069 octets. L'écran du boîtier affiche **« RAW+J »**. |
| Où était le verrou ? | **Dans l'interface** : la liste du menu Qualité de ce modèle (Type02 = Fine/Standard) ne propose pas l'entrée RAW. Le chemin de capture, le DSP et l'écriture `.ARW` fonctionnent sur ce capteur 1/2,3". Réserve : ce boîtier avait reçu d'autres écritures en novembre (§4). |
| Réversible ? | Oui : remettre l'octet à `00` (§2). |
| Tient au redémarrage ? | **Oui. [établi]** Constaté par l'utilisateur le 6 déc. 2026 après un redémarrage (la façon de vérifier n'a pas été notée). |
| Format | RAW Sony **compressé avec perte** : trame 5280×3924, compression TIFF 32767, 1 octet par photosite, codes de 11 bits (analyse de l'utilisateur, `rapport-raw.md`). |
| Reste à vérifier | Rôle des écritures d'essais antérieurs (§4), effet d'un changement de qualité au menu, sens de la valeur `01`, rendu couleur au développement (§5). |

**[avis]** L'avis précédent (« probabilité faible ») était faux pour ce boîtier : le chemin RAW est
complet et actif, il n'était simplement pas exposé au menu. L'affirmation « aucun compact 1/2,3" Sony
n'a jamais produit de RAW » était fausse elle aussi : le HX99 (2018, 1/2,3") enregistre le RAW au
format ARW 2.3.

---

## 1. Ce qui s'est passé pendant le test

1. **Lecture seule** (`probe`) : `im.elf` = PID 144, `CautionConfig.so` mappée (texte à `0x77fe000`),
   octet du sélecteur de liste **`1e2b` en direct à `0x7906cb0`**, backups `filetype=00`,
   `qualité=01`, `sélecteur=11`. Tout concordait avec l'analyse statique. **[établi]**
2. **Voie 1 — patch RAM du sélecteur de liste** (`CautionConfig.so` fichier `0x108cb0`,
   `cmp r3,#0x1e` → `cmp r3,#0`) : écrit et relu (`002b`), mais **le menu Qualité n'a pas changé**.
   **[établi]** Explication la plus probable **[inféré]** : la liste du menu est construite une fois
   et gardée ; `_getSubNode` n'est pas rappelé quand on rouvre le menu. Un patch en cours de session
   n'a donc pas fait apparaître RAW dans le menu. Le patch est resté en RAM, inerte ; il disparaît au
   redémarrage.
3. **Voie 2 — écriture directe du type de fichier** : `bk.elf w 1070013 02 ; bk.elf s 0`, relu `02`.
4. Déclenchement → **6 paires `.ARW` + `.JPG`** sur la carte (référence prise avant : 17 `.JPG`,
   aucun `.ARW`). **[établi]**

Observations :
- **`02` donne RAW+JPEG**, pas RAW seul comme la table `setValue` le laissait penser
  (`HX400V-EXFINE-FAISABILITE.md` §1.2 : entrée 0 → type 1 = JPEG+RAW, entrée 1 → type 2 = RAW).
  Soit la table était mal lue, soit ce modèle écrit toujours un JPEG d'accompagnement. `01` n'a pas
  été essayé. **[non vérifié]**
- 6 paires pour une seule photo annoncée : probablement le mode rafale, ou plusieurs appuis.
  **[non vérifié]**
- Tables de quantification du JPEG `DSC05217` (qualité Fine), à garder comme référence pour le futur
  test Extra fine : **Q0 somme 367** (min 1, max 16), **Q1 somme 773** (min 2, max 17).

---

## 2. La recette

### 2.1 À la main (shell telnet sur le boîtier)

```sh
bk.elf r 1070013          # état : 00 = JPEG seul
bk.elf w 1070013 02       # active RAW+JPEG
bk.elf s 0                # synchronise le backup
bk.elf r 1070013          # doit afficher 02
```

Pour revenir au JPEG seul :

```sh
bk.elf w 1070013 00
bk.elf s 0
```

À savoir sur ce boîtier :
- La commande s'appelle **`bk.elf`** (dans `/usr/bin`), pas `bk`. **[établi]**
- La busybox est minimale : `head`, `tail` et `wc` répondent « not found » ; `which` ne trouve pas
  même `bk.elf`. `grep`, `ls`, `dd`, `cat` existent. **[établi]** (`strings` : non vérifié.)

### 2.2 Automatisé depuis le Deck

Depuis `rea/` :

```bash
python3 -I labo/outils/raw_exfine_live.py status --host 192.168.0.30
```

```bash
python3 -I labo/outils/raw_exfine_live.py raw-on --yes --host 192.168.0.30
```

```bash
python3 -I labo/outils/raw_exfine_live.py raw-off --yes --host 192.168.0.30
```

`status` lit les trois réglages, plus les écritures d'essais antérieurs (§4). `raw-on` et `raw-off` affichent l'état avant et après
l'écriture.

Vérifier les fichiers produits, côté Android (adb) :

```bash
adb connect 192.168.0.30:5555
```

```bash
adb -s 192.168.0.30:5555 shell ls /mnt/sdcard/DCIM/100MSDCF/
```

```bash
adb -s 192.168.0.30:5555 pull /mnt/sdcard/DCIM/100MSDCF/DSC05217.ARW .
```

Le transfert adb tourne à environ 0,6 Mo/s (un ARW ≈ 35 s). Pour plusieurs fichiers, lire la carte
directement sur le Deck est plus rapide.

### 2.3 Connexion au boîtier (ce qui a marché le 6 déc.)

- Caméra sur le **réseau local** (dans les exemples : `192.168.0.30`) ; telnet **23** (shell root),
  adb **5555**. **[établi]**
- Le boîtier se met en veille vite et la session réseau (donc telnet/adb) tombe avec lui. Réveiller le
  boîtier ne suffit pas : il faut **relancer sa fonction réseau**. Couper l'extinction automatique
  pendant les essais. **[établi]**
- Côté Deck, la caméra a été trouvée une fois que le Deck avait aussi rejoint ce Wi-Fi (interface
  `wlan0`, antenne ajoutée). Que le Deck en filaire seul suffise n'a pas été vérifié. **[non vérifié]**
- La carte est visible par adb sous `/mnt/sdcard/DCIM` **[établi]**. Depuis le shell telnet, `mount`
  montre un montage FUSE `/android/mnt/sdcard`, mais aucun `DCIM` n'y a été trouvé pendant la session :
  accès depuis telnet non confirmé. **[non vérifié]**

---

## 3. Pourquoi ça marche : la chaîne complète

```
octet backup 0x01070013 (type de fichier, inscriptible, attr 0x60)
  └─ lu par le chemin de capture
       pvt_ExeStillCaptureStartCmd (libObj 0x65b8d0) → still-rec
       → séquence RAW (SequenceSequenceRawCaptureEvt, libObj ~0x368ec4)
       → nommage DCF .ARW
```

- **[établi]** L'octet suffit : posé directement, il produit des ARW.
- **[établi, statique, 15 nov.]** Trois lecteurs de l'octet : `pvt_ActionSetInitLiro` (`0x67c968`,
  sans condition, sans appelant direct), `pvt_ActionSetStillFormat` (`0x678bcc`, si taille = 4), et
  `0x77de68` (zéro / non-zéro). Les deux premiers appellent `pvt_SetStillFormatCmd` (`0x6789a4`), dont
  le traducteur `0x6552a2` accepte `2`. Voir `HX400V-ETAPE1-PROPAGATION.md`. Lequel a joué le 6 déc.
  n'est pas tranché ; l'octet a été pris en compte **sans redémarrage**.
- **[établi]** Le menu ne propose pas RAW parce que `CmnViewSettingNodeStlImageQuality::_getSubNode`
  (`CautionConfig.so` `0x108c90`) lit le backup `0x01070316 = 0x11` et choisit la liste **Type02**
  (Fine, Standard) :
  `V > 0x1e → Default` ; `(1<<V) & 0x61a00002 → Type01` ; `(1<<V) & 0xf0000 → Type02` ; sinon Default.
  Listes (GOT) : Default `0x19ea5c` (RAW, RAW+JPEG, Extra fine, Fine, Standard), Type01 `0x19d4a8`,
  Type02 `0x197558`.

---

## 4. Pièges et limites connus

- **Le menu Qualité n'affiche toujours pas RAW** (liste Type02). L'affichage « RAW+J »
  apparaît quand même dans l'écran de prise de vue. **[établi]**
- **Changer la qualité dans le menu** (Fine ↔ Standard) réécrit très probablement le type de fichier à
  `00` : RAW se désactive et il faut relancer `raw-on`. **[inféré, non testé]**
- **Réinitialisation des réglages** : les attributs `HAS_RESET_3` et `HAS_RESET_4` de `0x01070013`
  laissent penser qu'une remise à zéro des réglages remettra `00`. **[inféré]**
- **Redémarrage** : **le réglage tient**, constaté par l'utilisateur le 6 déc. 2026. **[établi]** Le
  patch RAM, lui, disparaît forcément (`im.elf` est rechargé), sans conséquence. **[inféré]**
- **État préalable du boîtier de référence** : lors d'essais antérieurs (15-17 nov. 2026), ce boîtier a
  reçu d'autres écritures : budgets RAW `0x00050088` et `0x000501bc` = octets `c6 99 00 00`
  (entier 39 366 ; après `<< 10`, 40 310 784 octets) et gate `0x003c03b4` passée de `00` à `01`. On ne sait pas si elles étaient encore
  en place le 6 déc., ni si elles sont nécessaires. Sur un HX400V qui n'a jamais été modifié, la
  recette d'un octet n'est donc **pas prouvée seule**. `status` affiche désormais ces trois valeurs.
  **[non vérifié]**
- **Débit** : un ARW pèse environ 21 Mo ; la carte se remplit plus vite et la rafale sera plus lente.
- **Modes** : certains modes (auto intelligent, panorama, scènes) peuvent refuser ou ignorer RAW.
  **[non vérifié]**
- **Trace ulogio** (`trace --tag`) : non fonctionnelle sur cette busybox (`tail` et `wc` absents). Les vidages sont bien créés dans `/tmp/ulog_*` du boîtier, mais l'extraction et la
  comparaison doivent se faire ailleurs. Elle n'est plus nécessaire pour le RAW.

---

## 5. Ce qu'il reste à vérifier (dans l'ordre)

1. ~~Redémarrer la caméra~~ : **fait le 6 déc., le réglage tient.** Prochaine étape : lancer `status`
   pour relever les écritures d'essais antérieurs (budgets RAW, gate). Pour savoir si un budget est
   nécessaire, le remettre à `00000000`, reprendre une photo, puis le remettre (réversible).
2. **Une photo en vue par vue** : on doit obtenir une seule paire (lever le doute sur les 6 paires).
3. ~~Ouvrir un ARW~~ : **fait par l'utilisateur** (`rapport-raw.md`) : trame décodée cohérente avec le
   JPEG, noir optique stable. Reste le rendu couleur au développement (pas de profil officiel).
4. **Changer la qualité au menu**, puis `status` : voir si `filetype` retombe à `00`.
5. **Essayer `01`** (`bk.elf w 1070013 01 ; bk.elf s 0`) : RAW seul, peut-être.
6. **Extra fine** : `bk.elf w 1070014 02 ; bk.elf s 0`, deux photos de la même scène (Fine puis Extra
   fine), puis `analyse_sortie.py fine.JPG extrafine.JPG`. Référence Fine : Q0 = 367, Q1 = 773 (§1).
   Avec le RAW disponible, cette piste devient secondaire.

---

## 6. « Réécrire le logiciel au complet » : ce qui est possible

**Impossible [établi, `COMPTE-RENDU-ET-PLAN.md` §0]** : recompiler et flasher un firmware modifié.
Les mises à jour sont signées par Sony (RSA-2048) ; le traitement d'image vit dans 72 microcodes DSP
opaques (`/sabin`). Et c'est **inutile** : le chemin RAW est déjà dans le firmware, il ne manquait
qu'un réglage.

Ce qui est réaliste, du plus simple au plus confortable :

| Option | État | Ce que ça donne |
|---|---|---|
| **A. Script depuis le Deck** | **Fait** | `raw_exfine_live.py raw-on / raw-off / status` par telnet. Suffit si le réglage tient au redémarrage. |
| **B. Application sur la caméra** (cadre OpenMemories, comme Tweak) | À construire | Un interrupteur « RAW » dans le boîtier, sans PC : l'app écrit `0x01070013` à la demande. **[inféré]** Tweak modifie déjà des réglages du backup pour ses propres fonctions ; il faut vérifier dans ses sources la classe qui y accède et y ajouter ce réglage. |
| **C. Faire apparaître RAW dans le menu natif** | Non recommandé | Le sélecteur `0x01070316` est marqué READ_ONLY et vaut `0x11`, valeur qui sert sans doute d'identité de modèle ailleurs. Le forcer (`0x00` ou `> 0x1e` donnerait la liste complète) pourrait avoir d'autres effets ; ne pas le faire sans avoir cartographié tous ses lecteurs. Le patch RAM avant la construction du menu au démarrage est une course, à éviter. |

**[avis]** Le réglage tient au redémarrage : l'option A suffit amplement ; l'option B n'apporte que le
confort de basculer sans PC.

---

## 7. Index de tout ce qui a été trouvé

### Réglages (backup)

| BKID | Rôle | Valeur relevée (export de novembre) | Attribut |
|---|---|---|---|
| `0x01070013` | type de fichier | `00` (JPEG) ; **`02` → RAW+JPEG** | `0x60` (`HAS_RESET_3`, `HAS_RESET_4`), inscriptible |
| `0x01070014` | qualité JPEG | `01` (Fine) ; `02` = Extra fine (non testé) | `0x60` (`HAS_RESET_3`, `HAS_RESET_4`), inscriptible |
| `0x01070316` | sélecteur de liste du menu Qualité | `11` (→ Type02) | `0x01` READ_ONLY |
| `0x01480010` / `0x01480011` | niveau / masque de `BizPrintf` | `00` / `00000000` | `0x00` |

### Code

| Quoi | Fichier | Adresse |
|---|---|---|
| Sélecteur de liste `_getSubNode` | `CautionConfig.so` | `0x108c90` ; `cmp` à `0x108cb0` ; lecture backup `0x101b48` |
| Grisage Extra fine (piste secondaire) | `cmn_view_processDataMgr.so` | `0x65eca` |
| Départ de capture `pvt_ExeStillCaptureStartCmd` | `libObj.so` | `0x65b8d0` |
| Séquence RAW (`SequenceSequenceRawCaptureEvt`) | `libObj.so` | `~0x368ec4` |
| Vidage de test `pvt_Debug_TestCmdGetInfo` | `libObj.so` | `0x640070` ; répartiteur `0x640b76` = vfn n°17 de `ModelScalarStillRecPatch` (modèle `0xf0`), sous-commande 15 |
| `testmode_debugPrint` | `libObj.so` | `0xa34e08` |
| Copie des paramètres JPEG `Exchg_JpgInfo` | `libmprctrl.so` | `0x1db7c` |
| `BizPrintf` (liste blanche d'ID) | `libBizFw.so` | `0x3e7bc` |

### En direct (6 déc. 2026)

| Quoi | Valeur |
|---|---|
| Processus de prise de vue | `im.elf`, PID 144 |
| `CautionConfig.so` (texte) | mappé à `0x77fe000` ; octet du sélecteur à `0x7906cb0` |
| Adresse du boîtier | `192.168.0.30`, telnet 23, adb 5555 |
| DCIM | `/mnt/sdcard/DCIM/100MSDCF/` (par adb) |
| Commandes | `bk.elf`, `ulogio.elf` dans `/usr/bin` |

### Outils (`labo/outils/`)

| Outil | Usage |
|---|---|
| `raw_exfine_live.py` | `selftest`, `probe`, `status`, `raw-on`, `raw-off`, `patch`/`restore` (RAM), `set-exfine`, `bk-restore`, `trace` |
| `analyse_sortie.py` | Détecte un conteneur RAW et compare les tables DQT de deux JPEG |
| `scan_refs.py`, `strref.py`, `plt.py`, `dis_plt.sh` | Analyse statique des `.so` (références PIC, stubs PLT) |

### Rapports liés

`HX400V-RAW-CHEMIN-CAPTURE.md` (chemin de capture), `HX400V-EXFINE-GRISE-OU-ABSENT.md` (sélecteur de
liste), `HX400V-TRACE-STILLREC.md` (logs et commande de test), `HX400V-RUNBOOK-TEST-LIVE.md`
(protocole), `COMPTE-RENDU-ET-PLAN.md` (vue d'ensemble, antérieure à ce résultat).
