# 10 — Comment fonctionne le patch, et comment le reproduire

Ce document explique **pas à pas** ce qui se passe entre la commande `bk.elf w 1070013 02` et
l'apparition d'un `.ARW` sur la carte, puis donne un **protocole complet** pour refaire l'opération sur
un autre DSC-HX400V. Les preuves et adresses détaillées sont dans [04](04-analyse-complete.md) et
[09](09-index-adresses.md).

Étiquettes : **[établi]** · **[inféré]** · **[non vérifié]** · **[avis]**.

---

## Partie A — Comment ça marche

### A.1 « Patch » est un grand mot : c'est un réglage

Rien n'est modifié dans le code du boîtier. On change **une valeur de réglage** que le boîtier garde
dans son magasin de réglages persistant, le « backup ». C'est le même magasin que celui où il range,
par exemple, la qualité JPEG (`0x01070014`) et la taille d'image (`0x01070015`).

| | |
|---|---|
| Identifiant du réglage | `0x01070013` (sous-système `0x0107` = réglages de prise de vue) |
| Taille | 1 octet |
| Rôle | **type de fichier** à enregistrer |
| Valeurs | `00` = JPEG seul (valeur du boîtier) ; `02` = RAW + JPEG (observé) |
| Attributs | `0x60` : `HAS_RESET_3`, `HAS_RESET_4`, **pas** READ_ONLY → modifiable |

### A.2 Comment le boîtier règle normalement ce type de fichier

Sur un modèle qui propose le RAW, l'utilisateur choisit « RAW » ou « RAW+JPEG » dans le menu Qualité.
Le code du menu (`setValue`, `cmn_view_processDataMgr.so` `0x65f1c`) traduit ce choix en un type de
fichier et une qualité, et les enregistre. **[établi, statique]**

Sur le HX400V, ce chemin n'existe pas, parce que **le menu ne propose pas l'entrée RAW** :

1. À la construction du menu Qualité, `_getSubNode` (`CautionConfig.so` `0x108c90`) lit le réglage
   `0x01070316`. Sur le HX400V, il vaut `0x11` et il est **en lecture seule**.
2. Selon cette valeur, le code choisit l'une de trois listes d'entrées. `0x11` donne la liste
   **Type02 = Fine, Standard**.
3. Les entrées RAW, RAW+JPEG et Extra fine ne sont donc jamais créées.

Personne ne peut sélectionner RAW, et le type de fichier reste à `00`. **[établi, statique]**

### A.3 Ce que fait `bk.elf w 1070013 02`

`bk.elf` est l'outil du boîtier qui lit et écrit le backup (`r` lire, `w` écrire, `l` lister,
`s` synchroniser).

- `bk.elf w 1070013 02` écrit `02` dans le réglage, **à la place du menu**. **[établi]**
- `bk.elf s 0` synchronise le backup pour que la valeur soit conservée. Le réglage tient après un
  redémarrage. **[établi]** (Le rôle exact de l'argument `0` n'a pas été étudié.)

On contourne donc le menu : la valeur qu'il ne sait pas écrire est écrite directement.

### A.4 Du réglage au fichier

**1. Le réglage est lu et transmis au modèle de prise de vue.** Trois fonctions de `libObj.so` lisent
`0x01070013` **[établi, statique]** :

| Lecteur | Adresse | Condition |
|---|---|---|
| `pvt_ActionSetInitLiro` | `0x67c968` | le corps lit l'octet, mais aucune référence du fichier ne pointe vers lui |
| `pvt_ActionSetStillFormat` | `0x678bcc` | seulement si la taille demandée vaut 4 |
| lecteur sans nom | `0x77de68` | distingue seulement zéro / non-zéro |

`InitLiro` et `StillFormat`, quand ils s'exécutent, passent la valeur à `pvt_SetStillFormatCmd`
(`0x6789a4`). Son traducteur (`0x6552a2`) convertit `0 → 0xbd`, `1 → 0xbe`, `2 → 0xbf` ; toute autre
valeur déclenche l'erreur « Invalid modelval filetype ». Le format est ensuite envoyé au modèle
(message `0x957b`). Le boîtier a montré que l'entrée `2` produit du RAW+JPEG ; les rapports de
novembre qui nomment cette entrée « RAW seul » suivent une autre échelle
([04 §3.3](04-analyse-complete.md)).

Le 6 décembre, l'écriture a été suivie directement d'une photo, sans redémarrage, et des ARW sont
sortis : un de ces lecteurs a donc pris en compte la nouvelle valeur pendant la session. **[établi]**
Lequel, ce n'est pas tranché. **[non vérifié]**

**2. L'écran le montre.** Le boîtier affiche « RAW+J » dans l'écran de prise de vue. **[établi]**
Le lecteur `0x77de68` ne distingue que zéro et non-zéro : il peut accompagner un affichage, il ne
sélectionne pas RAW+JPEG parmi les valeurs non nulles. **[inféré]**

**3. Au déclenchement.** `pvt_ExeStillCaptureStartCmd` (`0x65b8d0`) lance la capture et transmet le
mode au still-rec (la partie de prise de vue qui pilote le DSP). Le still-rec et le DSP produisent la
trame RAW et le JPEG. La séquence `SequenceSequenceRawCaptureEvt` gère l'événement de capture RAW.
**[établi pour l'existence de ces pièces ; inféré pour l'enchaînement exact]**

**4. L'écriture.** La carte reçoit `DSC05217.ARW` à côté de `DSC05217.JPG`, dans
`DCIM/100MSDCF`. **[établi]** `libmpr.so` contient en `0x6ef23a` une chaîne qui se termine par
`.ARW`, précédée du motif DCF. Les six sites qui la référencent s'en servent comme suffixe. Le site
qui a nommé les fichiers du 6 décembre n'a pas été isolé. **[inféré]**

**5. Le fichier.** L'ARW est un TIFF qui contient : un aperçu JPEG 160×120 et un 1440×1080, les
métadonnées EXIF et la note Sony, puis la **trame Bayer 5280 × 3924 compressée par Sony** (1 octet par
photosite, codes de 11 bits). **[établi par l'analyse de l'utilisateur]** Détail du format : [11](11-raw-sans-perte.md).

### A.5 Pourquoi le patch mémoire du menu n'a rien donné

Le premier essai visait le menu : remplacer en mémoire `cmp r3,#0x1e` par `cmp r3,#0` dans
`_getSubNode`, pour qu'il choisisse la liste complète. L'octet a bien été modifié, mais le menu est
resté sur Fine/Standard. **[établi]** La liste est choisie une seule fois, par le constructeur du
nœud racine, seul appelant de `_getSubNode`, et gardée dans ce nœud. **[établi, statique, vérifié
après l'essai]** Une autre voie, sur ces données, est décrite en [docs/13](13-raw-au-menu-natif.md).

La différence avec la méthode qui marche :

| | Patch mémoire du menu | Écriture du réglage |
|---|---|---|
| Ce qu'on change | une instruction du code qui **construit** le menu | la **valeur** que lit la prise de vue |
| Quand ça agit | seulement si ce code s'exécute de nouveau | à la lecture suivante du réglage |
| Persistance | perdu au redémarrage | conservé |
| Résultat | rien de visible | ARW produits |

### A.6 Ce qu'on ne sait pas encore

- Si les **écritures faites en novembre** sur le boîtier de référence (budgets RAW, gate) sont
  nécessaires. Sans réponse, la recette n'est pas prouvée seule sur un boîtier vierge.
- Ce que fait la valeur `01`.
- Si changer la qualité au menu remet le type de fichier à `00`.

---

## Partie B — Reproduire sur un autre HX400V

### B.1 Prérequis

| Élément | Comment vérifier |
|---|---|
| Un DSC-HX400V en **firmware 2.10** | menu du boîtier, rubrique version du logiciel |
| OpenMemories: Tweak installé, **telnet activé** | `telnet <adresse>` ouvre un shell `#` |
| Le PC et le boîtier sur le même réseau | voir [02](02-prerequis-et-connexion.md) |
| `adb` sur le PC (facultatif, pour lire la carte) | `adb connect <adresse>:5555` |
| Extinction automatique coupée | sinon la session réseau tombe à chaque pause |

Sur un autre firmware, les adresses de code ne servent à rien, mais la recette ne s'appuie que sur
des identifiants de réglage. Elle peut donc marcher ; commence par vérifier les valeurs de l'étape B.3.
**[non vérifié]**

### B.2 Sauvegarder

1. Sauvegarde le backup complet avec ton outil habituel.
2. Note les valeurs de B.3 : c'est ce qu'il faudra remettre en cas de doute.

### B.3 Relever l'état de départ

Dans le shell telnet :

```sh
bk.elf r 1070013     # type de fichier : attendu 00
bk.elf r 1070014     # qualité : 01 = Fine
bk.elf r 1070316     # sélecteur de liste : attendu 11 sur un HX400V (NE PAS ÉCRIRE)
bk.elf r 50088       # budget RAW
bk.elf r 501bc       # budget RAW APS-C
bk.elf r 3c03b4      # gate « développement RAW »
```

Ou, depuis le PC : `python3 -I tools/raw_exfine_live.py status --host <adresse>`.

Sur un boîtier jamais modifié, les trois dernières valeurs devraient être à zéro, comme dans l'export
du boîtier de référence d'avant novembre. **[inféré]**

**Si `1070316` ne vaut pas `11`**, ou si `1070013` ne vaut pas `00`, arrête-toi : le boîtier n'est pas
dans l'état analysé.

### B.4 Écrire le réglage

```sh
bk.elf w 1070013 02
bk.elf s 0
bk.elf r 1070013     # doit afficher 02
```

Sortie attendue : `id:01070013 size:1 data:02,` puis `done`.

### B.5 Tester

1. Mode **vue par vue**, mode P ou M.
2. Vérifier que l'écran affiche « RAW+J ».
3. **Une** photo.
4. Lister la carte :
   ```bash
   adb -s <adresse>:5555 shell ls /mnt/sdcard/DCIM/100MSDCF/
   ```
   ou lire la carte sur le PC.
5. Contrôler le fichier :
   ```bash
   python3 -I tools/analyse_sortie.py DSCxxxxx.ARW
   ```
   Un ARW correct fait environ 21 Mo et commence par `49 49 2A 00`.

### B.6 Lire le résultat

| Observé | Conclusion | Suite |
|---|---|---|
| `.ARW` + `.JPG`, budgets et gate **à zéro** | **la recette d'un octet suffit seule** | c'est le résultat le plus utile : le documenter |
| `.ARW` + `.JPG`, budgets ou gate **non nuls** | même situation que le boîtier de référence | remettre un budget à zéro et refaire une photo pour savoir s'il compte |
| `.JPG` seul, type de fichier relu à `02` | le réglage est posé mais pas appliqué | essayer B.7 |
| `.JPG` seul, type de fichier revenu à `00` | quelque chose a réécrit le réglage (menu, réinitialisation) | refaire B.4 sans toucher au menu |
| Le boîtier plante ou redémarre | — | il redémarre seul ; remettre `00` (B.8) |

### B.7 Si seul un JPEG sort

Hypothèse à tester, **dans cet ordre** **[non vérifié]** :

1. **Faire relire le réglage** : quitter et rentrer en mode prise de vue, ou redémarrer le boîtier.
   Le réglage tient au redémarrage ; un des lecteurs tourne peut-être à l'entrée en prise de vue.
2. **Poser le budget RAW** comme sur le boîtier de référence. Les quatre octets relus en novembre
   étaient `c6 99 00 00`, soit l'entier **39 366** en petit-boutiste. `Exchg_Byte` le décale de
   10 bits, et 39 366 × 1024 = 40 310 784 octets (5184 × 3888 × 2). Écrire l'entier 40 310 784
   (`00 18 67 02`, ou `02671800` si la commande prend un entier) poserait une autre valeur.
   La syntaxe exacte de `bk.elf w` pour 4 octets n'a pas été vérifiée : écris, puis **relis** avec
   `bk.elf r 50088` et contrôle que les quatre octets sont `c6 99 00 00` avant de synchroniser
   (`bk.elf s 0`). `status` affiche l'entier et la taille après décalage.
3. En dernier, la gate `0x003c03b4` = `01`. D'après l'analyse, elle concerne la relecture des RAW,
   pas la capture : peu probable qu'elle serve.

Note chaque essai (valeurs, résultat) : c'est ce qui permettra de dire ce qui est vraiment nécessaire.

### B.8 Revenir en arrière

```sh
bk.elf w 1070013 00
bk.elf s 0
```

Avec l'outil : `raw-off --yes`, ou `restore-saved --yes` pour remettre exactement les valeurs
enregistrées avant l'écriture. Si tu as modifié un budget ou la gate, remets la valeur relevée en B.3,
puis `bk.elf s 0`. En dernier recours, restaure la sauvegarde de B.2. Détail :
[12](12-retour-arriere-et-securite.md).

### B.9 À ne pas faire

- **Ne pas écrire `0x01070316`** (le sélecteur) : il est en lecture seule, et sa valeur sert
  probablement ailleurs.
- **Ne pas utiliser** `ulogio.elf telnet`, `crash`, `mb/mw/ml/mf/mu`, `uipc` (voir [06](06-logs-trace-et-testcmd.md)).
- **Ne pas envoyer de commandes `testcmd.elf` devinées.**
- Rien de cette recette ne demande de flasher un firmware.

### B.10 Ce qu'il est utile de rapporter

| Information | Exemple |
|---|---|
| Firmware | 2.10 |
| Valeurs de B.3 avant écriture | `00`, `01`, `11`, `00000000`, `00000000`, `00` |
| Écran après écriture | « RAW+J » oui / non |
| Fichiers produits | `.ARW` + `.JPG` / `.JPG` seul |
| Taille de l'ARW | ~21 Mo |
| Étapes de B.7 nécessaires | aucune / laquelle |
