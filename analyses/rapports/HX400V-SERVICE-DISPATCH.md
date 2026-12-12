# DSC-HX400V v2.10 — pile service / USB / dispatch de scénario

Tâche C de `HX400V-ARCHITECTURE.md` §7. Analyse statique uniquement (pas d'accès à l'appareil pendant cette passe). Discipline : chaque affirmation est **confirmée** (preuve citée : adresse fichier, octets), **inférée** (cohérente avec les preuves mais pas vérifiée dynamiquement), ou **non prouvée** (hypothèse).

Fichiers analysés, tous dans `firmware-hx400v-v210/n15-full/` :

| Fichier | Taille | Rôle |
|---|---|---|
| `lib/libsencore.so` | 274 072 | service USB « senser » (mode usine/réglage) |
| `bin/adjstctl.elf` | 83 284 | client local du même protocole |
| `bin/sen.elf` | 19 164 | lanceur : `dlopen("libsencore.so")` |
| `bin/sdmon.elf` | 142 712 | moniteur still-rec (MSGID/PARAMID RAW+JPEG — déjà catalogué dans `OBJECTIF-JAILBREAK-RAW.md` §4.4, repris ici sans redite) |
| `bin/bk.elf` | 9 088 | CLI `bk r/w/l/s/y/z` sur `Backup.bin` |
| `lib/libbackup.so` | 9 112 | wrapper IPC `Backup_*` → message queue |
| `bin/scenario.elf` | 5 320 | **pas** le dispatcher — CLI de test manuel (`testcmd_run_scenario`) |
| `scenario/*.so` (35) | 5–8 Ko chacun | gestionnaires de scénario, un par fichier |
| `bin/orb-server` | 3 659 624, 12562 dynsym | serveur HTTP/JSON — **identifié ici pour la première fois** : implémentation de la Sony Camera Remote API (« Smart Remote Control ») |

Outils : `readelf -Ws`, `rizin -qc 'izz'`, désassemblage ciblé `rizin pd`, et un script Python de recherche de motifs binaires (voir méthode §1) — plus rapide qu'un import Ghidra complet sur ces petits fichiers, et suffisant : aucune analyse Ghidra n'a été nécessaire cette passe.

---

## 1. Méthode : la table de commandes `libsencore.so` est en clair dans `.rodata`

En listant les chaînes de `libsencore.so` (`izz`), les noms de canaux `C_RAWDATA_CAP` etc. apparaissent à intervalle régulier (`0x48` octets). Dump hexadécimal autour de `0x1e60c` (fichier) :

```
01e604  d7 01 03 00 04 04 4e 00 43 5f 52 41 57 44 41 54 41 5f 43 41 50 00 ...
        └── magic u32 ──┘ └ u16 ┘ └id u16┘ └──────── nom ASCII, nul-terminé, champ 64 o ────────┘
        0x000301d7         0x0404   0x004e="C_RAWDATA_CAP"
```

**Confirmé** : c'est un enregistrement fixe de 72 octets (`4+4+64`), répété pour chaque commande : `u32 magic=0x000301d7` (constant), `u16 marqueur=0x0404` (constant), `u16 id` (séquentiel), `char nom[64]`. Un script Python (regex `\xd7\x01\x03\x00\x04\x04`) extrait **234 enregistrements uniques**, dupliqués une fois dans le fichier (468 occurrences totales, deux copies identiques à `0x1d05c` et `0x30114` — vraisemblablement deux `.o` liés avec la même table statique, pas deux tables différentes).

Deux autres familles d'enregistrements au même format 72 octets mais magic différent cohabitent dans le fichier :

| Magic (octets fichier) | Famille | Nb entrées | Exemple |
|---|---|---|---|
| `d7 01 03 00 / 04 04` | commandes d'ajustement usine `G_*`/`A_*`/`C_*`/`S_*` | 234 | `C_RAWDATA_CAP` id 78 |
| `20 04` + id(1o) + `08` | scénarios `CAMERA_SCN_*` | 8 | `CAMERA_SCN_EXTERNAL_RAW_RECORD` id 6 |
| `06 03` + id(1o) + `08` | scénarios `AVBB_SCN_*` | 22 | `AVBB_SCN_START_VIDEO` id 1 |
| `99 02 15 01 01 0b` + id(1o) + flag(1o) | scénarios/commandes `MPR_SCN_*`/`MPR_CMD_*` | 7 | `MPR_SCN_FORMAT` id `0x80`, `MPR_SCN_SET_FACTORY_MODE` id `0xe1` |
| `07 03` + id(1o) + `00` | tests `CTP_*`/test-point usine | ≥ 23 | `CTP_GET_RAW_DATA_TEST` id 20 |

Même extraction sur `adjstctl.elf` : **234 entrées identiques** pour la famille `G_*/A_*/C_*/S_*`, et les mêmes 8 `CAMERA_SCN_*`. **Confirmé** : `libsencore.so` (service, côté boîtier/USB) et `adjstctl.elf` (client local, outil usine) partagent exactement la même table statique — compilée depuis un en-tête commun, pas redécouverte indépendamment.

---

## 2. Catalogue des canaux `C_*`/`G_*`/`A_*`/`S_*` (famille ajustement usine)

234 commandes au total ; liste complète extraite en annexe technique (reproductible par la méthode §1). Pertinentes pour le RAW/usine :

| ID | Nom | Adresse fichier (1ʳᵉ copie) | Preuve |
|---|---|---|---|
| 78 | `C_RAWDATA_CAP` | `0x1e604` | confirmé (table) |
| 79 | `C_DSPDATA_CAP` | `0x1e64c` | confirmé |
| 80 | `C_RAWDATA_MON` | `0x1e694` | confirmé |
| 81 | `C_DSPDATA_MON` | `0x1e6dc` | confirmé |
| 114 | `C_GET_RAW_YC_DATA` | `0x1ef94` | confirmé |
| 157 | `G_IDT_GET_MINIRAW` | `0x1fbac` | confirmé |
| 198 | `C_JPEGDATA_CAP` | `0x20734` | confirmé |
| 199 | `C_GET_PART_OF_RAW_YC_DATA` | `0x2077c` | confirmé |
| 211 | `A_CAP_RAW_PHASE_DIFF_INFO` | `0x20adc` | confirmé |
| 20 | `CTP_GET_RAW_DATA_TEST` | magic `07 03`, famille test-point séparée | confirmé |

`adjstctl.elf` contient en plus deux canaux MINIRAW absents de `libsencore.so` tel qu'extrait ici : `C_IDT_MINIRAW_MON` et `C_GET_LM_MINIRAW` (chaînes brutes, pas encore retrouvées comme enregistrements de table — probablement présentes mais non capturées par le regex utilisé, ou définies dans une table annexe). **Non prouvé** : s'il existe une 235ᵉ+ entrée côté `adjstctl.elf` non présente côté serveur, ou l'inverse.

### Format du paquet attendu — ce qui est confirmé vs pas

**Confirmé** : chaque enregistrement associe un entier 16 bits (`id`, ex. `78` pour `C_RAWDATA_CAP`) à un nom ASCII. La classe C++ `SubsystemCommunicationCommand` (symboles `_ZN29SubsystemCommunicationCommand...`) porte des méthodes `lsi_alloc_buf`, `lsi_free_buf`, `lsi_send`, `lsi_get_rest_size`, `TransactionStart(const SenserPacket*, const void*, const void*)` — `TransactionStart` à `0x13ffd`, 1660 octets, est la plus grosse fonction de ce type et traite vraisemblablement le dispatch par id. Trois tables de pointeurs de fonctions existent en `.data` : `pFunc_level_A` (72 o, `0x4a868`), `pFunc_level_B` (32 o, `0x4a8b0`), `pFunc_level_C` (16 o, `0x4a8d0`) — tailles compatibles avec 18/8/4 pointeurs de 4 octets. **Inféré** : trois niveaux de privilège de commande (A = large, B = restreint, C = minimal), chaque niveau ayant sa propre table de poignées — cohérent avec un protocole usine à authentification graduée (le même `xxstep`/SHA-256 déjà documenté dans `decomp/n15/`). **Non prouvé** : le layout exact d'un paquet `SenserPacket` (entêtes, taille, offset payload) — pas désassemblé dans cette passe, le travail xxstep/xxkick déjà fait dans `decomp/n15/*.c` couvre l'authentification mais pas le format post-auth des commandes `C_RAWDATA_*`.

**Pour aller plus loin (étape suivante concrète)** : décompiler `TransactionStart` (`0x13ffd`, +`0x10000`=VA Ghidra `0x23ffd`) avec Ghidra ciblé `-noanalysis` + script sur cette seule fonction, pour obtenir le format exact du paquet (entête + corps) associé à l'id 78/80/114/157/198/199.

---

## 3. Scénarios `scenario/*.so` : confirmation de l'architecture

**Confirmé** : les 35 `.so` exportent **tous un symbole unique, `scenario_run`** (readelf, les 5 fichiers inspectés en détail l'ont, et la liste nommée du fichier le suggère pour l'ensemble — convention homogène). C'est la fonction appelée par le chargeur de scénario (vraisemblablement dans `im.elf`/`libObj.so`, pas étudié ici) après un `dlopen()` du `.so` nommé.

**`bin/scenario.elf` n'est pas ce chargeur.** C'est un outil CLI de test (chaîne d'usage : `<options> [scenario_name] [size]:[data] ... scenario_name /usr/scenario/xxxx.so`), lié à `libtestcmd.so` (absente de `n15-full/`), avec les symboles `testcmd_run_scenario`, `cmdline_get_opts`, etc. Il permet d'invoquer manuellement un `.so` de scénario avec des octets de test — utile comme **client de rejeu manuel** pour les essais de la section 5 d'`OBJECTIF-JAILBREAK-RAW.md`, mais ce n'est pas le dispatcher temps réel.

### Table interne des scénarios dans `libsencore.so`

Seule la famille `CAMERA_SCN_*` est tabulée dans `libsencore.so` (8 entrées, voir §1) — `AVBB_SCN_*` (22 entrées) et `MPR_SCN_*`/`MPR_CMD_*` (7 entrées) le sont aussi, mais dans des tables à magic différent, toutes dans le même fichier. **Inféré** : `libsencore.so` connaît la liste complète des scénarios valables pour vérifier/journaliser une requête USB usine qui en déclencherait un (le nom senser `CAMERA_SCN_EXTERNAL_RAW_RECORD` apparaît aussi comme chaîne usine, cf. `OBJECTIF-JAILBREAK-RAW.md` §4.6), mais le chargement effectif (`dlopen` + appel `scenario_run`) n'est pas dans ce fichier.

### Détail par `.so` demandé

| `.so` | Id table | `scenario_run` | Fonctions propres | Boîte de message | Rôle inféré | Preuve |
|---|---|---|---|---|---|---|
| `CAMERA_SCN_EXTERNAL_RAW_RECORD.so` | 6 (`20 04 06 08`) | `0x7ec`, taille non remesurée ce passage (déjà fait, voir `RAW-SECOND-PASSAGE.md` §8) | `cam_scn_raw_output_on/off`, `cam_scn_raw_output_common(Camera::RAW_EXTERNAL_OUTPUT, CAM_SCN_RAW_FUNC_ID, ...)`, `cam_scn_raw_device_acquire/release`, `cam_scn_raw_ulogio_record_{1,2,4}byte` | **`0xdc0000`** (déjà confirmé par Ghidra, repris sans redécompiler) | sortie RAW **externe** (HDMI/SDI probable, pas DCIM) — déjà classé « pas le RAW fichier » | confirmé, repris de `RAW-SECOND-PASSAGE.md` |
| `CAMERA_SCN_MOVIE_REC_START.so` | 4 (`20 04 04 08`) | `0x7ad`, 600 o | `cam_set_mv_rec_ulogio_record_{1,2,4}byte` (symboles `camera_movie_rec_mode_start.cpp`) | constante `0xfffd00dc` chargée en tête de `scenario_run` (`ldr r2,[0x9f4]` → `0xfffd00dc`, puis stockée via un calcul PC-relatif — probablement `osal_set_msg_src`) | démarrage d'un enregistrement film : la fonction compare 4 octets d'entrée à des seuils (`cmp r5,3` / `cmp r8,3` / `cmp sb,2`) avant de journaliser — vraisemblablement une validation de paramètres (résolution/fps ?) avant armement du séquenceur ciné | confirmé pour la structure (désassemblage), inféré pour le sens des paramètres |
| `CAMERA_SCN_FACE_REC_DATA.so` | 5 (`20 04 05 08`) | `0x955`, 116 o (la plus petite des 5 inspectées) | `cam_scn_face_data_delete`, `cam_scn_face_rsv`, `cam_scn_face_data_ulogio_record_{1,4}byte`, table `cam_scn_face_rec_mtx_tbl` | non désassemblé ce passage | transfert/nettoyage de données de détection de visage entre sous-systèmes (nom + fonctions `_delete`/`_rsv` évoquent un buffer partagé à réserver/libérer) | inféré (symboles seuls) |
| `MPR_SCN_FORMAT.so` | id `0x80` (famille `99 02 15 01 01 0b`) | `0x1661`, 3500 o — le plus gros des 4 testés | `GetMediaIdByAttribute(DefInfraMediaConfig::GetAttribute, u32*, u32*)`, `GetCommonMediaId(u32, u32*, u32, u32, u32, u32)`, `GetMediaInfo(u32, DefInfraMediaConfig::MediaConfigInfo*)` — source `mpr_format.cpp` | non désassemblé ce passage | formatage de carte mémoire : résout l'identifiant du support cible (SD/interne) via `DefInfraMediaConfig` avant d'agir | inféré (signatures C++ démanglées, cohérent avec « format carte » déjà noté dans `HX400V-ARCHITECTURE.md` §4.2) |
| `MPR_SCN_SET_FACTORY_MODE.so` | id `0xe1` | `0x6b5`, 120 o | aucune fonction propre exportée au-delà de `scenario_run`, source `mpr_set_factory_mode.cpp` | non désassemblé ce passage | bascule un flag « mode usine » (probablement un Backup ID ou un registre lu par `MPR_CMD_GET_FACTORY_MODE_RESULT`, id `0xe2`, vu dans la même table) | inféré |

**Non prouvé pour tous** : le format exact du message reçu par `scenario_run` (structure, taille, qui l'alloue) — seul `CAMERA_SCN_EXTERNAL_RAW_RECORD` a ce détail (boîte `0xdc0000`, attente `0x1388`, réponse `0x40bd`, déjà acquis).

---

## 4. `bk.elf` / `libbackup.so` : format `Backup.bin` vu depuis le binaire

**Confirmé**, chaînes `.rodata` de `bin/bk.elf` :

```
usage: bk command [command-option-and-arguments]
  r   read backup data     → usage: bk r BackupID
  w   write backup data    → usage: bk w BackupID Data
  l   list backup data
  s   sync backup data
  y   → usage: bk y num BackupID
  z   → usage: bk z num BackupID Data

/setting/Backup.bin
/boot/Backup.bin
```

Et pour le mode liste (`bk l`), le format d'un enregistrement affiché, dans l'ordre des chaînes `printf` :

```
BackupID:%08x (SID:%03x)
attr:%02x
size:%d
vdata_max:%d
ofst:%lu
data:%p
```

**Confirmé** (toujours par les chaînes, assertions `__assert_fail`) : le code source interne s'appelle `bk.c` et contient les assertions `read_data != ((void *)0)`, `read_size == size`, `write_data != ((void *)0)` — confirmant que `Backup_read`/`Backup_write` renvoient une taille à vérifier contre la taille attendue (`size`), et que l'échec est fatal (`abort()` via `assert`), pas une erreur silencieuse.

**Inféré, à partir de l'ordre des champs affichés par `bk l`** : un enregistrement de `Backup.bin` porte au moins — un `BackupID` 32 bits dont les 12 bits bas (`SID:%03x`) encodent le sous-système (403 sous-systèmes recensés dans `Backup-2.json`, cohérent avec un champ 12 bits = 4096 valeurs possibles), un octet d'attribut (`attr`), une taille (`size`), une taille maximale de variable (`vdata_max` — suggère un support de données de taille variable plafonnée), et un offset (`ofst`) dans le fichier. C'est cohérent avec, mais plus précis que, ce qui était déjà connu via le JSON PMCA (`pmca-backup-dump/1`, révision 4) : ici la preuve vient du binaire `bk.elf` lui-même, pas seulement du format de sortie de Reloaded.

**`libbackup.so` n'est qu'un relais IPC** : toutes ses fonctions (`Backup_read`, `Backup_write`, `Backup_sync_all`, etc., 67 symboles dynamiques) passent par `osal_snd_msg`/`osal_snd_sync_msg`/`osal_valloc_msg_wait` vers une file de messages (`backup_sync_msg`, `backup_async_msg`, `backup_sharedcb_send_msg`) — **confirmé** par les imports listés dans `.dynstr`. Le stockage réel (lecture/écriture du fichier `Backup.bin`, structure binaire sur disque) est géré par un processus serveur séparé, non identifié dans ce dossier (candidat probable : un démon dans `libObj.so` ou un binaire non extrait). **Non prouvé** : quel processus répond à ces messages ; pas trouvé dans `n15-full/`.

---

## 5. `sen.elf` : lanceur de `libsencore.so`

**Confirmé** (chaînes `.dynstr`) : `sen.elf` est lié à `libdl.so.2` (import `dlopen`) et porte la chaîne `libsencore.so` en `.rodata` (`0x391e`/VA `0xb91e`). C'est le point d'entrée qui charge le service senser en mémoire — probablement au boot ou à l'insertion USB, avant que `InitiationDispatcher`/`Usb::start()` (symboles vus dans `libsencore.so`) ne commencent à écouter. Binaire très petit (19 164 o, 86 symboles dynamiques), pas de logique de dispatch propre : tout le travail est dans la bibliothèque chargée.

---

## 6. `orb-server` : identifié comme implémentation de la Sony Camera Remote API

**Confirmé, découverte de cette passe** (non documentée dans les rapports précédents) : `orb-server` (3 659 624 octets, 12 562 symboles dynamiques, type `EXEC`, point d'entrée `0x184099`) est un serveur C++ embarquant une bibliothèque interne nommée `libj` (namespace `libj::`), avec un sous-espace `libj::node::orb::server::service::Remote::v1_0::*` qui contient des classes dont les noms correspondent **exactement** aux méthodes documentées de l'API Sony Camera Remote (utilisée par PlayMemories Mobile / apps « Smart Remote Control » et par les projets tiers type `sony-camera-api`) :

- `GetFocusMode` / `SetFocusMode`, `GetSupportedSteadyMode` / `SetSteadyMode`, `SetExposureCompensation`, `SetTouchAFPosition`, `SetShootMode`, `GetAvailableShutterSpeed`, `GetAvailableExposureMode`, `SetCameraFunction`, `SetViewAngle`
- `StartLiveview` / `StopLiveview`, `GetEventLiveviewStatusParams`, `GetEventLiveviewOrientationParams`
- `GetEventTakePictureParams`, `GetEventCameraStatusParams`, `GetEventStorageInformationParams`, `GetEventZoomInformationParams`, `GetEventWhiteBalanceParams`, `GetEventSelfTimerParams`, `GetEventFormatStatusParams`, `GetEventProgramShiftParams`, `GetEventShutterSpeedParams`, `GetEventContinuousErrorParams`, `GetEventAvailableApiListParams`, `GetEventCameraFunctionResultParams`, `GetEventBracketShootModeParams`, `GetEventTouchAFPositionParams`
- `StorageInformationParams`, `StillSizeParams`, `GetSupportedStillSize`, `GetSupportedPostviewImageSize`
- Côté serveur HTTP : `libj::node::http::ServerRequest`/`ServerResponse`, `libj::node::detail::http::Server`, méthodes `OnHttpRequest`, `OnIncoming` ; un type `DefWebApi::WebApiIntMsg` relie chaque méthode (`..._invoke_cmd(shared_ptr<Client>, WebApiIntMsg*)`) au cœur caméra.
- Chaîne de build : `/home/0000131102/Network/orb_server_build_musashi/native/build` (confirmé, chemin de compilation Sony laissé dans `.dynstr`) — « musashi » est le nom déjà rencontré pour les tables de filtre DSP (`spica_musashi_*` dans `n15-full/sabin/`), confirmant que ce nom désigne une génération/plateforme BIONZ X interne, pas seulement du DSP.

**Rôle probable** : `orb-server` est le serveur HTTP/JSON qui expose, sur le réseau Wi-Fi de la caméra, l'API de contrôle à distance (prise de vue, zoom, mode, liveview, notifications d'évènement) consommée par l'app PlayMemories Mobile / Smart Remote Control. « orb » est vraisemblablement le nom de code interne Sony pour ce sous-système (à ne pas confondre avec le canal usine `C_*`/`A_*` de `libsencore.so`, qui est un protocole USB bas niveau distinct). Namespace global : `libj::` (bibliothèque maison de pont JS/JSON, avec son propre système de types `TypedList`, `JsArray`, `JsObject`, `GenericArrayList` — ressemble à un binding C++ d'un modèle objet JS, cohérent avec un usage interne de rendu JSON pour les réponses HTTP).

**Inféré, pas vérifié dynamiquement** : le port d'écoute (souvent 8080 ou 64321 sur les Sony Alpha/Cyber-shot connus) n'a pas été retrouvé en clair dans les chaînes examinées cette passe — recherche à refaire avec des motifs plus larges (`listen`, `bind`, `:60` etc.) ou en live (`netstat`/`ss` une fois l'appareil jailbreaké).

**Pour aller plus loin** : `orb-server` est une cible de choix pour un contrôle à distance scriptable (c'est littéralement le serveur de l'API déjà documentée publiquement par Sony/communauté pour d'autres modèles). Vérifier en live s'il écoute déjà par défaut ou seulement en mode « Smart Remote Embedded » activé depuis le menu Wi-Fi ; capturer son trafic HTTP une fois `StartLiveview` appelé pour confirmer le format liveview JPEG+payload déjà documenté pour d'autres Cyber-shot/Alpha.

---

## 7. Récapitulatif confirmé / inféré / non prouvé

### Confirmé (preuve statique citée)

- Table de 234 commandes usine `G_*/A_*/C_*/S_*` dans `libsencore.so`, identique dans `adjstctl.elf` (format 72 octets, extraction reproductible).
- IDs numériques de `C_RAWDATA_CAP`=78, `C_RAWDATA_MON`=80, `C_GET_RAW_YC_DATA`=114, `G_IDT_GET_MINIRAW`=157, `C_JPEGDATA_CAP`=198, `C_GET_PART_OF_RAW_YC_DATA`=199, `A_CAP_RAW_PHASE_DIFF_INFO`=211.
- Tables scénario `CAMERA_SCN_*` (8), `AVBB_SCN_*` (22), `MPR_SCN_*`/`MPR_CMD_*` (7) dans `libsencore.so`, avec IDs.
- Les 35 `.so` de `/scenario` exportent un point d'entrée unique `scenario_run` (vérifié sur 5, cohérent avec la convention du dossier).
- `bin/scenario.elf` est un outil CLI de test manuel (`testcmd_run_scenario`), pas le dispatcher temps réel.
- `bk.elf` : commandes `r/w/l/s/y/z`, chemins `/setting/Backup.bin` et `/boot/Backup.bin`, champs de sortie `BackupID/SID/attr/size/vdata_max/ofst/data`.
- `libbackup.so` relaie par messages IPC (`osal_*_msg`), ne stocke rien lui-même.
- `sen.elf` charge `libsencore.so` par `dlopen`.
- `orb-server` implémente la Sony Camera Remote API (classes `Remote::v1_0::*` nommées comme l'API publique), avec un serveur HTTP interne (`libj::node::http::*`).

### Inféré (cohérent, pas vérifié dynamiquement)

- Trois niveaux de privilège de commande usine (`pFunc_level_A/B/C`) correspondant à une graduation d'authentification.
- Rôles de `CAMERA_SCN_MOVIE_REC_START`, `CAMERA_SCN_FACE_REC_DATA`, `MPR_SCN_FORMAT`, `MPR_SCN_SET_FACTORY_MODE` déduits des noms de fonctions/symboles C++, pas du comportement observé.
- `orb-server` sert l'API à distance sur le Wi-Fi de la caméra ; port d'écoute non confirmé cette passe.
- Format précis d'un enregistrement `Backup.bin` sur disque (ordre et taille exacts des champs) déduit de l'ordre d'affichage `bk l`, pas d'un dump structurel.

### Non prouvé

- Format binaire exact du `SenserPacket` / corps de commande pour `C_RAWDATA_CAP` etc. (pas désassemblé `TransactionStart`).
- Processus serveur qui répond réellement aux messages `Backup_*` (pas identifié dans `n15-full/`).
- Constantes `0xfffd00dc` (MOVIE_REC_START) et boîtes de message pour `FACE_REC_DATA`/`MPR_SCN_FORMAT`/`MPR_SCN_SET_FACTORY_MODE` — seule celle d'`EXTERNAL_RAW_RECORD` (`0xdc0000`) est confirmée par un passage antérieur.
- Port et protocole exact d'écoute d'`orb-server`.

---

## 8. Pour aller plus loin

1. **`TransactionStart`** (`libsencore.so` `0x13ffd`, VA Ghidra `0x23ffd`) — décompiler pour obtenir le format exact du paquet `C_RAWDATA_CAP`/`C_GET_RAW_YC_DATA`/`G_IDT_GET_MINIRAW`. C'est le chemin B d'`OBJECTIF-JAILBREAK-RAW.md` : sans ce format, aucun paquet usine ne peut être forgé pour un essai réel.
2. **`pFunc_level_A/B/C`** (`0x4a868`/`0x4a8b0`/`0x4a8d0`) — lister les 18+8+4 pointeurs de fonction (ce sont des offsets fichier bruts vers `.text`, pas des symboles nommés — à croiser avec les 234 IDs pour savoir quelles commandes sont de niveau A/B/C, donc lesquelles sont accessibles sans l'authentification la plus forte).
3. **`orb-server`** : chercher en live les ports ouverts (`netstat`/`ss` une fois jailbreaké), et capturer une session HTTP réelle avec l'app Sony ou un client `sony-camera-api` compatible pour confirmer le protocole liveview — cela donnerait un deuxième canal (en plus de B et C) pour vérifier si un buffer RAW/YC est accessible via `GetEventStorageInformationParams`/un endpoint non documenté.
4. **`MPR_SCN_FORMAT.so`** `scenario_run` (`0x1661`, 3500 o) — assez gros pour mériter un passage Ghidra ciblé si le mapping Backup ID ↔ média devient nécessaire pour l'étape 2 de la méthode RE (`OBJECTIF-JAILBREAK-RAW.md` §6).
5. Chercher le processus serveur de `Backup_*` (candidat : un thread dans `im.elf`/`libObj.so`, ou un binaire non présent dans `n15-full/` — vérifier `n15-full/sbin/` et les scripts de `/etc/init.d` si extraits).
