# Outils

Tous les scripts Python n'utilisent que la bibliothèque standard (sauf `extract_idso.py` et
`calls_const_args.py`, qui ont besoin de Capstone). Lance-les avec `python3 -I` (mode isolé : rien
n'est chargé depuis le dossier courant, utile quand on manipule des fichiers extraits d'un firmware).

## Sans telnet : par le Wi-Fi du boîtier

### `hx400v_declencheur.py` — déclencheur à distance

Sur le boîtier : MENU → « Commande via smartphone », puis connecte le PC (ou un téléphone Android
avec Termux) au réseau Wi-Fi qu'il crée.

```bash
python3 -I tools/hx400v_declencheur.py
```

Page locale (`http://127.0.0.1:8766/`) : bouton Déclencher avec retardateur, visée en direct, zoom,
série (intervallomètre), dernière photo. En ligne de commande : `photo [--nombre N] [--intervalle S]
[--delai S] [--telecharger DOSSIER]`, `info`, `diagnostic` (chaque étape de la recherche, en lecture
seule). Le boîtier est trouvé automatiquement (SSDP depuis chaque interface, puis essai direct des
adresses habituelles) ; `--camera URL` pour donner l'adresse. Seules des commandes de prise de vue, zoom, visée et lecture
d'état sont envoyées (jamais de formatage, d'extinction ni de réglage). N'utilise pas le jailbreak.
**Pas encore essayé sur le vrai boîtier.** Détails : [docs/15](../docs/15-declencheur-a-distance.md).

## Sur le boîtier (telnet)

### `hx400v_panneau.py` — le panneau de contrôle (le plus simple)

```bash
python3 -I tools/hx400v_panneau.py --host 192.168.0.30
```

Ouvre une page dans ton navigateur (`http://127.0.0.1:8765/`). On y voit l'état des réglages du
boîtier, on coche le type de fichier (JPEG seul, RAW+JPEG, RAW seul), la qualité (Standard, Fine,
Extra fine) et « RAW au menu Qualité », puis un bouton **Patcher** applique le tout. Le bouton
**Annuler le dernier patch** remet le type de fichier et la qualité d'avant le dernier patch (la
dernière sauvegarde) ; **Lire les menus** affiche, en lecture seule, la liste
utilisée par chaque menu et les entrées que le modèle cache ([docs/14](../docs/14-menus-caches.md)).

Il utilise les mêmes fonctions que `raw_exfine_live.py` : valeurs actuelles sauvegardées sur le PC
avant chaque écriture, écriture, synchronisation, relecture ; refus de tout réglage hors de la liste
autorisée. RAW seul (bug « plus de place », RAW+JPEG conseillé à la place), Extra fine (non testée) et
RAW au menu (sans effet visible) affichent un avertissement précis et demandent une case à cocher.
Les entrées cachées des autres menus ne sont **pas** modifiables : elles sont affichées pour
information.

Sécurité : la page n'écoute que sur `127.0.0.1` ; chaque appel exige un jeton tiré au lancement et un
en-tête `Host` local, pour qu'aucun autre site ouvert dans le navigateur ne puisse déclencher une
écriture. Options : `--port` (page, défaut 8765), `--telnet-port`, `--save-dir`,
`--pas-de-navigateur`.

**Pas encore essayé sur le vrai boîtier** : testé contre le faux boîtier (`tests/`), y compris dans un
navigateur.

### `raw_exfine_live.py` — l'outil principal

| Commande | Effet | Écrit ? |
|---|---|---|
| `status` | lit le type de fichier, la qualité, le sélecteur, les écritures d'essais antérieurs (pour les budgets RAW : entier stocké et taille après décalage de 10 bits), et les copies que le menu Qualité écrit | non |
| `raw-on --yes` | type de fichier = `02` (RAW+JPEG) | réglage, persistant |
| `raw-off --yes` | type de fichier = `00` (JPEG seul) | réglage, persistant |
| `restore-saved --yes [--from FICHIER]` | remet les valeurs enregistrées avant la dernière écriture (ou celles du fichier donné) | réglage, persistant |
| `set-raw --yes` | identique à `raw-on` | réglage |
| `set-exfine --yes` | qualité = `02` (Extra fine, non testé) | réglage |
| `bk-restore --yes` | `restore-saved` s'il existe une sauvegarde ; sinon type `00` et qualité `01` (Fine), avec avertissement | réglage |
| `probe` | trouve `im.elf`, lit l'octet du sélecteur en mémoire, lit les réglages | non |
| `patch --yes` / `restore --yes` | patch mémoire du sélecteur de liste (`1e` ↔ `00`) ; aucun effet : `_getSubNode` n'est appelé qu'une fois, par le constructeur ([docs/13](../docs/13-raw-au-menu-natif.md)) | mémoire, effacé au redémarrage |
| `menu-probe` | vérifie le nœud racine du menu Qualité en mémoire (vtable, listes, nombres) et dit s'il est d'origine ou patché | non |
| `menu-raw --yes` | **expérimental** : liste du menu → Type01 (RAW, RAW+JPEG, Fine, Standard) ; deux mots de données ; note avant les réglages dans `menu-*.json`. Le 9 déc. : le patch s'écrit (`menu-probe` le confirme) mais le menu reste inchangé (la vue garde une copie faite au démarrage) | mémoire, effacé au redémarrage |
| `menu-restore --yes` | remet la liste d'origine (Fine, Standard) | mémoire |
| `trace --tag avant/apres` | vidages des logs ulogio avant / après une photo, comparés sur le PC | petits fichiers dans `/tmp` du boîtier (mémoire interne) |
| `menu-scan [--out F]` | lit d'un coup la zone `.bss` de `CautionConfig.so` en mémoire et donne, pour chaque menu, la liste utilisée et les entrées cachées ([docs/14](../docs/14-menus-caches.md)) | non (aucun fichier sur le boîtier) |
| `selftest [--lib CHEMIN]` | vérifie, dans `CautionConfig.so` extrait, la cible du patch et tout ce que `menu-raw` suppose (symboles, relocations des listes, nombres) | non, hors appareil |

Options : `--host ADRESSE` (défaut `192.168.0.30`), `--save-dir DOSSIER` (défaut
`sauvegardes-hx400v`).

Garde-fous :
- les écritures refusent de s'exécuter sans `--yes` ;
- avant chaque écriture de réglage, les valeurs actuelles sont enregistrées sur le PC
  (`sauvegardes-hx400v/bk-AAAAMMJJ-HHMMSS.json`) ; si une lecture échoue, **rien n'est écrit** ;
- après l'écriture, chaque valeur est relue et comparée ;
- l'outil n'écrit que `0x01070013` et `0x01070014`, et refuse tout autre identifiant (notamment le
  sélecteur `0x01070316`) ;
- le patch mémoire vérifie les deux octets de l'instruction avant d'écrire, puis les relit.

Retour arrière : [docs/12](../docs/12-retour-arriere-et-securite.md).

### `exfine_live_test.py` — piste secondaire Extra fine

Patch mémoire du **grisage** d'Extra fine (`cmn_view_processDataMgr.so` `0x65eca`, `9a` → `9c`) et
écriture des budgets de taille Extra fine. Inutile seul : sur le HX400V, l'entrée Extra fine n'existe
pas dans le menu (liste Type02). Prévu pour être lancé depuis le dossier `rea/` du projet d'origine
(il lit le firmware extrait et un export `Backup-210.json`). Partage le code telnet de
`raw_exfine_live.py`.

## Sur le PC

### `analyse_sortie.py`

```bash
python3 -I tools/analyse_sortie.py DSC05217.ARW
```

```bash
python3 -I tools/analyse_sortie.py fine.JPG extrafine.JPG
```

- ARW / TIFF : lit les répertoires TIFF, sans décoder l'image. Indique pour chaque répertoire les
  dimensions, les bits, la **compression** (`1` = non compressée, `32767` = RAW Sony compressé avec
  perte), la photométrie (`32803` = trame Bayer CFA), la taille des données et le nombre d'octets par
  photosite. Conclut « vrai RAW » seulement si une trame CFA est présente.
- JPEG : dimensions, marqueurs, tables de quantification.
- Deux JPEG : compare les tables (test « Extra fine plus fine que Fine ? »).

## Tests

```bash
python3 -I tests/test_fakecam.py
```

Lance un faux boîtier local (`tests/fakecam.py` : serveur telnet qui replie l'écho des lignes comme le
vrai, faux `bk.elf`, faux `/proc/<pid>/maps` et `/proc/<pid>/mem`, faux `/tmp` ; il n'exécute aucun code
du firmware) et vérifie, en 52 contrôles : lecture de la
sortie malgré l'écho replié, refus sans `--yes`, sauvegarde, écriture et vérification, `restore-saved`
(y compris une qualité d'origine Standard), arrêt si une lecture échoue, refus d'écrire le sélecteur ;
pour le menu : bibliothèque leurre ignorée, `menu-probe` en lecture seule, `menu-raw` / `menu-restore`
(écriture, relecture, ordre des deux mots sans état dangereux, relevé avant essai, aucun réglage
écrit), arrêt sans écriture si la vtable ou une liste ne correspond pas ; `menu-scan` (listes trouvées,
nœud leurre ignoré, mémoire inchangée, aucun fichier écrit) ; le panneau (jeton, `Host`, refus des
valeurs non testées sans confirmation, patch, restauration, lecture des menus, refus avant toute
écriture si le menu est illisible, erreur inattendue signalée). Ne demande aucune caméra et ne laisse aucun
fichier.

Le déclencheur a ses propres tests, contre un faux boîtier Wi-Fi (`tests/fakeremote.py`, 48
contrôles : recherche, essai direct des adresses, proxy du système ignoré, commandes refusées,
prise longue, adresses étrangères, visée, série, page, diagnostic en lecture seule) :

```bash
python3 -I tests/test_declencheur.py
```

Pour essayer le panneau à la main sans boîtier :

```bash
python3 -I tests/fakecam.py --port 2323
```

```bash
python3 -I tools/hx400v_panneau.py --host 127.0.0.1 --telnet-port 2323
```

Et le déclencheur :

```bash
python3 -I tests/fakeremote.py --port 8099
```

```bash
python3 -I tools/hx400v_declencheur.py --camera http://127.0.0.1:8099/sony/camera
```

## Analyse statique (nécessite ton firmware extrait)

| Outil | Usage |
|---|---|
| `scan_refs.py` | `scan_refs.py lib.so NOM=adresse_hex …` : références PIC Thumb (`ldr rN,[pc]` puis `add rN,pc` à moins de 64 octets, et paires `movw`/`movt`). Sans cible : chaînes RAW de `libObj.so` |
| `strref.py` | `strref.py lib.so NOM=adresse_hex …` : même idée, en remontant depuis chaque `add rN,pc` jusqu'au chargement le plus proche du registre |
| `plt.py` | `plt.py lib.so 198ff0 …` : résout un stub d'appel externe vers le symbole importé |
| `dis_plt.sh` | `dis_plt.sh lib.so 0xADRESSE N [16\|32]` : désassemblage rizin avec les noms des fonctions importées. Thumb (16) par défaut |
| `calls_const_args.py` | appels à un symbole importé et constantes passées dans `r0`..`r3` |
| `DecAt.java` | script Ghidra headless : désassemble en Thumb et décompile une fonction à un offset donné (adresse Ghidra = offset + `0x10000` pour `libObj.so`) |
| `extract_idso.py` | registre des modèles (`IdSoTable::add`) par émulation Thumb (Capstone) |
| `map_menus.py` | `map_menus.py CautionConfig.so [SORTIE.json]` : carte statique de toutes les listes de menu (variantes, nombres, entrées et leur valeur). Produit `tools/data/menus-hx400v-v210.json`, utilisé par `menu-scan` et le panneau |
| `gen_bkid_tables.py`, `gen_inh_rows.py` | génèrent des tables Rust (identifiants de budgets, inhibitions) pour des crates du projet d'origine, absentes de ce dépôt ; chemins à passer en arguments |

## Corrections du 6 décembre 2026

| Outil | Problème | Correction |
|---|---|---|
| `raw_exfine_live.py` | La sortie des commandes était mal découpée quand le terminal du boîtier repliait l'écho d'une longue ligne (vu pendant la session : écho mêlé à la sortie de `dd`, commande `trace` cassée) | Marqueurs de début et de fin imprimés par le shell ; testé avec un écho replié |
| | `bk-restore` remettait toujours la qualité Fine, quelle que soit la qualité d'origine | Sauvegarde automatique avant écriture et `restore-saved` ; `bk-restore` l'utilise |
| | Aucune vérification après une écriture de réglage | Relecture et comparaison ; arrêt sans écrire si la lecture préalable échoue |
| | Lecture des octets mémoire par `cat` via telnet, pas fiable pour certains octets | Lecture par `od` quand il existe, sinon `cat` ; la vérification avant écriture refuse un résultat incohérent |
| | Le segment mémoire était choisi sans regarder les permissions | Le segment exécutable est préféré |
| | `trace` dépendait de `which`, `tail`, `wc`, absents ou inopérants sur le boîtier | Comparaison faite sur le PC ; `strings` facultatif |
| | L'aide annonçait que le patch du menu fait apparaître RAW (faux d'après le test) et citait une commande de sauvegarde non vérifiée | Aide réécrite |
| | Boîtier injoignable : trace Python brute | Message explicatif (veille, fonction réseau, adresse) |
| `analyse_sortie.py` | Un fichier nommé `.arw`, ou n'importe quel TIFF, était déclaré « RAW » sans vérification | Conclusion fondée sur la présence d'une trame CFA ; structure TIFF affichée |
| `exfine_live_test.py` | Même problème de découpage telnet ; seul un octet de l'instruction vérifié ; plantage si l'adresse n'est pas trouvée ou si un fichier manque | Code telnet partagé ; deux octets vérifiés ; messages d'erreur |
| `scan_refs.py` | Adresses de `.text` et cibles écrites en dur pour `libObj.so` ; chargements jamais oubliés (faux positifs possibles) | `.text` lue par `readelf`, cibles en arguments, fenêtre de 64 octets |
| `dis_plt.sh` | Désassemblait le code Thumb en mode ARM 32 bits | Thumb par défaut, mode en option |
| `strref.py` | Pouvait associer un `add rN,pc` à un chargement plus ancien que le plus proche | Arrêt au chargement le plus proche |
| `calls_const_args.py`, `extract_idso.py`, `gen_*.py` | Sortie silencieuse ou plantage sur des entrées absentes, chemins par défaut faux hors du projet d'origine | Messages d'erreur explicites, chemins en arguments |

`plt.py` n'avait **pas** de bogue : une première vérification erronée avait fait croire que
`libObj.so` n'avait pas de section `.plt`, alors qu'elle en a une (`0x197178`). L'outil a seulement
reçu un message d'usage et un repli pour les adresses hors section.
