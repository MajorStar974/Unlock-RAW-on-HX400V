# DSC-HX400V v2.10 — `libObj.so` : catalogue par namespace, tables de messages, séquenceur still-rec

Tâche A de `HX400V-ARCHITECTURE.md` §7. Analyse statique uniquement (appareil déconnecté pendant cette passe). Méthode : `readelf -Ws` + `c++filt` pour la table de symboles, `strings -a -t x` (couverture complète, voir §0) pour les chaînes, `rizin -qc 'pd N @ adresse'` (sans `aa`) pour le désassemblage ponctuel, un script Python ad hoc pour résoudre un stub PLT et une référence RTTI.

Binaire : `firmware-hx400v-v210/n15-full/lib/libObj.so` (extrait localement, hors de ce dépôt)
SHA-256 : `90feea72d151065a758107b1b2031e7d26468463f505e6d51a1e241361d95231`
20 201 472 octets, ELF32 ARM EABI5, stripped, `.dynsym` = 4431 entrées (2428 définies dans ce fichier, Ndx ≠ UND ; 2002 importées, Ndx = UND). VA = offset fichier pour les sections de ce binaire (même convention que `libmprctrl.so`, vérifiée sur `.rodata` : Addr `0xda9da0` = Off `0xda9da0`).

Discipline de preuve : **confirmé** = adresse/octets/offset cité et vérifié dans cette passe ; **inféré** = cohérent avec le nom du symbole ou la structure du code, pas vérifié par exécution ; **non prouvé** = hypothèse ouverte.

---

## 0. Note de méthode — un piège rencontré

`rizin -qc 'izz'` sur ce fichier (même avec `bin.maxstrbuf` relevé à 32 Mio) a continué à sauter deux intervalles de recherche (`0x11fd69c` et `0xc087e4` octets) avec l'avertissement `search interval size exceeds max region size` — une limite interne différente de `bin.maxstrbuf`, pas identifiée précisément dans le temps disponible. **`izz` seul est donc incomplet sur ce fichier.** La table de chaînes utilisée dans tout ce document vient de `strings -a -t x -n 6 libObj.so` (couverture confirmée : balayage linéaire du fichier entier, pas de notion de section), 103 231 lignes, offsets en hexadécimal colonne 1. `pd` isolé sur une fonction (sans `aa`) fonctionne mais est lent sur ce fichier : ~35-40 s par appel (le temps de parsing initial du binaire de 20 Mio, pas l'analyse elle-même). Un appel `pd 60` sur une zone a été tué par le bac à sable (OOM) ; `pd 20` sur la même zone a fonctionné. Rester sous ~25 instructions par appel.

---

## 1. Namespaces / préfixes C++ — vue d'ensemble

442 namespaces C++ distincts détectés par démanglage (préfixe avant le premier `::`) sur les 2428 symboles **définis** dans ce fichier. 645 symboles définis n'ont pas de `::` (fonctions C ou mangling sans namespace — familles `Check_*`, `GRM_*`, `Obj<Module>_*`, `infra*`, etc.).

**Constat central, confirmé par le croisement défini/UND** : la quasi-totalité de la logique métier caméra citée dans `OBJECTIF-JAILBREAK-RAW.md` et `RAW-SECOND-PASSAGE.md` (`MprCtrl::*`, `MprIf::*`, `MprCtrlStillMgr::*`, `SequenceManager::*`, `AVBIZ::*`, `MWF::*`) est **importée (UND)** dans `libObj.so`, pas définie ici :

| Namespace | Défini dans `libObj.so` | Importé (UND) | Bibliothèque porteuse probable |
|---|---|---|---|
| `MprCtrl::` | 0 | 58 | `libmprctrl.so` (confirmé pour `IsStillRawDevelopmentSupport` dans `RAW-SECOND-PASSAGE.md`) |
| `MprIf::` | 0 | 309 | `libmpr.so` |
| `MprCtrlStillMgr::` | 0 | import indirect (thunk `CalcStillData_RAW` vu dans `libmprctrl.so`) | `libmprctrl.so` |
| `AVBIZ::` | 0 | 146 | bibliothèque AVBB non identifiée dans cette passe |
| `MWF::` | 0 | 280 | framework de message (`ObjMsg`), bibliothèque porteuse non identifiée ici |
| `MprCnv::` | 7 | 0 | **défini ici** — conversions DCF ↔ interne (cf. `RAW-SECOND-PASSAGE.md` §7, mais ce rapport l'y plaçait dans `libmprctrl.so` : à vérifier, il existe peut-être dans les deux bibliothèques sous forme de classes différentes de même nom, ou la localisation précédente était approximative — **non tranché dans cette passe**) |
| `BackupManager::` | 8 | 0 | défini ici — gestion backup haut niveau, au-dessus de `BackupLib::GetEepData` (UND, 1 ref) |

**`libObj.so` n'est donc pas le moteur du pipeline still-rec/RAW.** C'est confirmé ici pour un troisième binaire (après `libObj.so` lui-même dans `RAW-SECOND-PASSAGE.md` §2, et `libmprctrl.so` validé comme porteur réel) : la logique de calcul (`CalcStillData_RAW`), la gate (`IsStillRawDevelopmentSupport`) et l'orchestration de lecture (`PlayStillSingle`) sont toutes des symboles `UND` ici — `libObj.so` les *appelle*, il ne les *implémente* pas.

### 1.1 Ce que `libObj.so` contient réellement : moteur d'interface et objets de façade caméra

Regroupements agrégés (plusieurs centaines de petites classes UI, comptées par préfixe de nom) :

| Groupe | Fonctions définies | Rôle inféré |
|---|---|---|
| `PAS_*` (ex. `PAS_Index`, `PAS_GridListCalendar`, `PAS_BarCtrlDial`, `PAS_MenuSelectBelt*`) | 350 | Widgets d'écran (Parts/Panel AS?) : listes, roues de réglage, cases, jauges — la couche menu/HUD |
| `Cmn*` (ex. `CmnViewFocusMagnificationCoordinateMgr`, `CmnViewMenuData`, `CmnFnWrapper`, `CmnRecUtil`) | 254 | Utilitaires transverses UI/réglages, partagés entre vues |
| `Wrapper*` (ex. `WrapperSettingUtil`, `WrapperExposureCompensation`, `WrapperShutterSpeed`, `WrapperAperture`, `WrapperIso`, `WrapperFlashCompensation`) | 198 | Façades de réglage exposées à l'UI, un wrapper par paramètre photo |
| `ux::*` (ex. `ux::wgtsys::Widget`, `ux::gfxeng::Sprite`, `ux::wgtlay::LayoutGroup`) | 188 | Moteur de widgets/layout bas niveau (le framework UI lui-même, Sony "UX") |
| `LG_master_*` / `LG_trgtbl` (ex. `LG_master_camera`, `LG_master_network`, `LG_master_browser`, `LG_master_other`) | 134 | Layouts d'écran complets ("Layout Group master"), un par contexte applicatif (camera, network, browser…) |
| `Check_*` (sans namespace, ex. `Check_ACT_IconPanorama`, `Check_ACT_IconAutoFraming`) | 113 | Prédicats d'activation d'icônes UI (grisage/affichage conditionnel d'une icône de mode) |
| `ViewBase`, `ViewBaseProduct`, `View` | 46+59+15 = 120 | Classes de base des écrans/vues |
| `CmnViewIroiroConDataMgr`, `CmnViewFocus`, `CmnViewMgrAfAdj`, `CmnViewMgrSetSave`, etc. | ~90 (comptés dans Cmn* ci-dessus) | Gestion d'état de vue spécifique (focus, AF, sauvegarde de réglages) |

### 1.2 Les objets de façade `Obj<Module>_*` — la vraie porte d'entrée caméra de ce fichier

Motif C (pas de namespace C++, juste un préfixe) répété pour chaque sous-système : `_Create`, `_Destroy`, `_Init`, `_Exit`, `_RegisterCommand`, `_UnregisterCommand` (6 fonctions par module, parfois moins pour les modules plus petits) :

| Module | Fonctions exportées confirmées | Rôle inféré |
|---|---|---|
| `ObjCamera` / `ObjCameraAgent` | `ObjCamera_Create` (`0x00beb25d`), `ObjCamera_Destroy` (`0x00beb289`), `ObjCameraAgent_Create` (`0x00d03a99`), `ObjCameraAgent_Destroy` (`0x00d03abd`) | Façade principale de la caméra — **confirmé** porteur de 347 gestionnaires `MSGID_*` distincts (§3.3), dont tous les messages still-rec/RAW cités dans `OBJECTIF-JAILBREAK-RAW.md` |
| `ObjStillRecorder` | `_Create` `0x00b53015`, `_Init` `0x00b52ff9`, `_Exit` `0x00b53009`, `_Destroy` `0x00b5303b`, `_RegisterCommand` `0x00b53049`, `_UnregisterCommand` `0x00b53055` | Objet still-rec dédié — désassemblé en détail §4 |
| `ObjMovieRecorder` | `_Create` `0x00ade4dd`, `_Init` `0x00ade511`, `_Exit` `0x00ade521`, `_Destroy` `0x00ade503`, `_RegisterCommand` `0x00ade52d`, `_UnregisterCommand` `0x00ade539` | Équivalent vidéo d'`ObjStillRecorder` |
| `ObjPlayer` | 6 fonctions (non toutes relevées individuellement) | Lecture/playback — porteur de 123 gestionnaires `MSGID_*` (§3.3) |
| `ObjMedia` | idem | Montage/démontage carte, détection de media |
| `ObjFaceRecorder` | idem | Détection/priorité visage |
| `ObjRenderer` | idem | Rendu écran (25 `MSGID_*`) |
| `ObjCntMgr` | idem | Gestion de contenu (taille still, suppression auto) |
| `ObjDubbing`, `ObjConverter`, `ObjSalvage`, `ObjImporter`, `ObjEditor`, `ObjNetMediaServer`, `ObjNetExternalStreaming`, `ObjMic`, `ObjAudioProcessor`, `ObjScalar`, `ObjMixer`, `ObjNetUploader`, `ObjNetBackupServer`, `ObjSystemSound`, `ObjEffect`, `ObjDisplay`, `ObjRemote` | 2 à 6 chacun | Modules secondaires (doublage, conversion, sauvetage de fichiers, import/export, streaming réseau, micro, mixeur, upload, sauvegarde réseau, son système, effets, affichage externe, télécommande) — non examinés en détail dans cette passe |

Interprétation structurelle (**inférée**, cohérente avec le désassemblage §4) : `libObj.so` instancie, pour chaque grande fonction caméra, un objet C++ avec vtable (confirmé : `ObjStillRecorder_Create` pose un pointeur de vtable dans l'objet neuf, §4.2), qui s'enregistre comme gestionnaire de commandes auprès d'un répartiteur de messages (`SequenceManager::RegistExecCmdFactory`, `IExecCmdFactory::GetAndExecCommand` — tous deux `UND`, donc le répartiteur lui-même vit ailleurs). Chaque objet traduit les messages `MSGID_*` reçus en appels vers `MprIf::`/`MprCtrl::` (importés), qui font le vrai travail dans `libmpr.so`/`libmprctrl.so`.

---

## 2. Tables de messages — `MSGID_*` / `PARAMID_*` / `APICD_*` / `BKID_*` / `SDEVENT_*`

Extraction complète par motif regex sur les chaînes du fichier entier (`strings -a -t x -n 6`), dédoublonnée : **5214 identifiants uniques**. Détail par préfixe :

| Préfixe | Occurrences uniques |
|---|---|
| `PARAMID_*` | 3024 |
| `MSGID_*` | 1895 |
| `BKID_*` | 203 |
| `APICD_*` | 92 |
| `SDEVENT_*` | **0** |

**`SDEVENT_*` n'existe pas comme chaîne dans `libObj.so`.** Confirme et précise `OBJECTIF-JAILBREAK-RAW.md` §4.4 : ces identifiants (`SDEVENT_INFO_SCALAR_STILLREC_PATCH_*`) sont propres à `sdmon.elf`, pas recopiés dans `libObj.so`. Le pont entre les deux passe par les messages `INFO_NOTIFY_RAW_CAPTURE` / `INFO_NOTIFY_JPEG_FILE` (confirmés présents ici, voir §4.4).

### 2.1 Répartition par sous-système (regroupement par mot-clé, non exclusif — un identifiant peut matcher plusieurs catégories)

| Sous-système | Identifiants groupés |
|---|---|
| Exposition / couleur (`EXPOSURE`, `COLOR`, `ISO`, `WB_`, `SHUTTER`, `APERTURE`, `FLASH`, `EXIF`) | 468 |
| Objectif / AF / zoom (`LENS`, `FOCUS`, `AF_`, `ZOOM`) | 451 |
| Vidéo (`MOVIE`, `VIDEO`, `AVC`, `MOVREC`) | 213 |
| **Still / RAW** (`STILL`, `RAW`, `CAMERASEQ`, `BAYER`, `CFA`, `ARW`, `SR2`, `SRF`, `DEVELOP`) | **185** (détail §2.2) |
| Lecture (`PB_`, `PLAY`, `PLAYBACK`, `SLIDESHOW`, `THUMB`) | 177 |
| UI / menu / icône (`TOUCH`, `MENU`, `ICON`, `WIDGET`, `LAYOUT`, `UI_`) | 99 |
| Media / carte / DCF (`MEDIA`, `DCF`, `CARD`, `MEMORYSTICK`) | 95 |
| GPS / compas (`GPS`, `COMPASS`, `GEO_`, `ALTIMETER`) | 83 |
| HDMI / CEC / affichage externe (`HDMI`, `CEC`, `EVF`, `PANEL`) | 64 |
| Service / usine / sauvetage (`REPAIR`, `SLVG`, `ADJ_`, `FACTORY`, `TESTMODE`) | 47 |
| Alimentation / horloge / système (`POWER`, `CLOCK`, `BACKUP`, `SELFCHECK`, `SYS_`) | 38 |
| Eye-Fi / griffe flash / SIRCS / Time-code (`EYEFI`, `HOTSHOE`, `SIRCS`, `TP_`) | 32 |
| Audio / micro (`MIC`, `AUDIO`, `SPEAKER`) | 29 |
| USB (`USB`, `MTP`, `PTP`) | 18 |
| Réseau / Wi-Fi (`NET`, `WIFI`, `BT_`, `UPLOAD`, `DLNA`, `FTP`) | 3 (le gros du réseau n'a pas de MSGID dans ce fichier — cohérent avec `ObjNet*` qui semble piloté depuis ailleurs) |
| Non classé (reste) | 3398 — en très grande majorité des `PARAMID_` très spécifiques (un paramètre matériel par identifiant : modèle d'objectif, courbe gamma, table de calibrage...), pas de valeur à les énumérer un par un ici |

Note de rigueur : ce regroupement est fait par correspondance de sous-chaîne, donc approximatif aux marges (par exemple un `PARAMID_LENS_ZOOM_*` compte dans les deux catégories objectif et zoom). Il sert à orienter une lecture ciblée, pas de classification définitive.

### 2.2 Détail complet du sous-système Still/RAW (185 identifiants, avec offset fichier)

Tri alphabétique. Offset = colonne `strings -t x` (= offset fichier = VA pour ce binaire).

**BKID\_** (10) :

| Offset | Identifiant |
|---|---|
| `0x105da19` | `BKID_APP_MENU_MOVIE_OUTPUT_FORMAT_FRAMERATE_RAW` |
| `0x105d9ce` | `BKID_APP_MENU_MOVIE_OUTPUT_FORMAT_SIZE_RAW` |
| `0xdf996a` | `BKID_RENDERER_EE_STILL_LATENCY` |
| `0xdfa2f4` à `0xdfa38b` | 10 variantes `BKID_RENDERER_L_PRM_DELIVER_MODE_STILL_PLAY_*` (BIG_IMAGE, GROUPING, MAIN, MOVIE_THUMBNAIL, MULTI_LAYOUT, PANORAMA, SINGLE, SLIDESHOW, STILL_SCREENNAIL, STILL_THUMBNAIL, TYPE_3D_VIEWING(+PANORAMA), TYPE_SMV_(SINGLE/MULTI)) | 
| `0xdf9a8e` | `BKID_RENDERER_L_PRM_OPEN_MODE_EE_STILL` |

Ces `BKID_*` still sont tous préfixés `RENDERER`/`APP` : paramètres d'affichage de la lecture still (mode de rendu, format de sortie vidéo RAW du *menu*), pas le payload RAW capteur (`BKID_IMAGING_DATSZ_RAW` confirmé dans `libmprctrl.so`, pas ici — cohérent avec §1).

**MSGID\_** (78, sélection — liste complète dans le fichier de travail de cette passe) :

| Offset | Identifiant | Remarque |
|---|---|---|
| `0xefbb38` | `MSGID_STILL_CAPTURE_START_CMD` | gestionnaire confirmé = `ObjCamera::` (§3.3) |
| `0xefbbb4` | `MSGID_STILL_CAPTURE_STOP_CMD` | idem |
| `0xefbf52` | `MSGID_RAW_CONT_CAP_CANCEL_CMD` | idem — capture RAW en rafale, commande d'annulation |
| `0x100b28a` | `MSGID_RAW_CONT_CAP_CANCEL_CMP` | complétion de la précédente |
| `0xf01955` | `MSGID_SET_STILL_FORMAT_CMD` | gestionnaire confirmé = `ObjCamera::` (log d'erreur retrouvé littéralement, §3.2) |
| `0x100b540` | `MSGID_SET_STILL_FORMAT_CMP` | complétion |
| `0xecf146` / `0xecf1bf` | `MSGID_STILL_LOCK_CMD` / `MSGID_STILL_UNLOCK_CMD` | `ObjCamera::` |
| `0xfd6ee1` / `0x107e77d` / `0xfd7c46` / `0xfa37f8` / `0xfd7092` | `MSGID_WRITE_STILL_CALL` / `_CMD` / `_CMP` / `_COMP` / `_EVT` | écriture fichier still |
| `0xfc9e92` / `0xfc9eb9` / `0xfa382b` | `MSGID_PLAY_STILL_SINGLE_CMD` / `_CMP` / `_COMP` | lecture still unique — fait écho à `MprIf::PlayStillSingle(...)` (UND, §1) |
| `0xf9d993` | `MSGID_DEVELOP_CAPTURE_ID` | lien direct avec le "développement" RAW évoqué dans `RAW-SECOND-PASSAGE.md` §4 |
| `0xf01320` / `0xefff82` | `MSGID_SET_STILL_DATE_STAMP_MODE_CMD` / `_CMP` | — |
| `0xf0162a` / `0x100bba4` | `MSGID_SET_STILL_COLOR_SPACE_CMD` / `_CMP` | — |

Liste complète (185 lignes, incluant les 97 `PARAMID_STILL_*`/`PARAMID_DATA_STILL_*`/`PARAMID_RAW_*`/`PARAMID_MOVIE_RAW_*`/`PARAMID_MPR_RAW_INFO` non reproduites ligne à ligne ici pour la lisibilité) : fichier de travail `still-raw-ids.txt` généré pendant cette passe (185 lignes, triées, avec offset) — non versionné, à régénérer si besoin avec :
```
strings -a -t x -n 6 libObj.so | grep -E 'MSGID_|PARAMID_|APICD_|BKID_|SDEVENT_' \
  | grep -E 'STILL|RAW|CAMERASEQ|BAYER|CFA|\bARW\b|SR2|SRF|DEVELOP'
```
Entrées notables parmi les `PARAMID_` non listées ci-dessus : `PARAMID_RAW_OUTPUT_MODE` (`0x100a0a2`) / `_SET` (`0x100a0d1`) / `_ACT` (`0x100a108`) — triplet lecture/écriture/valeur-active typique de ce firmware (déjà vu pour `PARAMID_STILL_ASPECT` etc.) ; `PARAMID_MOVIE_RAW_SIZE` (`0x100a0ba`) et `PARAMID_MOVIE_SIZE_RAW` (`0x102b107`) — **deux identifiants distincts, à ne pas confondre**, l'un pour la taille vidéo au format RAW, l'autre nommé à l'envers (prudence : nom seul, rôle exact non vérifié) ; `PARAMID_MPR_RAW_INFO` (`0x105f904`) et `PARAMID_RAW_FILE_IMAGE_INFO` (`0x105fa55`) — candidats pour porter la géométrie/l'info fichier RAW côté MPR.

### 2.3 `APICD_*` (92 — aperçu, non still-spécifique)

Tous rattachés à un sous-système de gestion de contenu/liste ("handle" de contenu, ex. `APICD_CONTENTLIST_CREATE_HNDL`, `APICD_BEGIN_GET_HNDL_ITEM_INFO_LIST_IN_BURSTSHOT_GRP`). Rôle inféré : API interne de la base de contenu (galerie), pas le pipeline de capture. Aucun `APICD_*RAW*` ni `APICD_*STILL*` trouvé par cette passe — **non prouvé qu'il n'en existe aucun**, seulement qu'aucun ne matche les mots-clés testés.

---

## 3. Le séquenceur still-rec dans `libObj.so`

### 3.1 Ce qui est confirmé par désassemblage

**`ObjStillRecorder_Create`** — fichier VA `0x00b53015` (Thumb, `.text` Ndx 10), 38 octets.

```
0xb53015  (unaligned, Thumb)
0xb53016  mov.w  r0, 0x148        ; taille = 328 octets
0xb5301a  add    r7, sp, 0
0xb5301c  mov    r5, r1           ; r5 = 2e argument (out-pointer)
0xb5301e  blx    0x198294         ; PLT -> operator new(unsigned)  [confirmé, voir ci-dessous]
0xb53022  mov    r4, r0           ; r4 = objet alloué
0xb53024  bl     0xb4e760         ; constructeur de l'objet
0xb53028  movs   r3, 0
0xb5302a  mov    r0, r4
0xb5302c  str    r3, [r5]
0xb5302e  pop    {r4, r5, r7, pc}
```

Résolution du stub PLT à `0x198294` — **confirmée par calcul**, pas par hypothèse de nommage : trois instructions ARM (`add ip, pc, 0x1100000` ; `add ip, ip, 0x1a000` ; `ldr pc, [ip, 0x240]!`), adresse cible = `0x19829c + 0x1100000 + 0x1a000 + 0x240 = 0x12b24dc`. `readelf -r libObj.so` donne une relocation `R_ARM_JUMP_SLOT` à exactement `0x012b24dc` vers le symbole `_Znwj` (`operator new(unsigned)`). Les deux adresses coïncident au mot près : la fonction alloue bien 328 octets via `operator new`, puis appelle un constructeur à `0xb4e760` qui pose un pointeur de vtable dans l'objet (vu par désassemblage partiel de `0xb4e760`, motif `ldr/add pc-relatif puis str [r4]`, caractéristique du placement de vtable GCC/Itanium) — **confirmé : `ObjStillRecorder` est un vrai objet C++ polymorphe**, pas une structure C.

**`ObjStillRecorder_Destroy`** (`0x00b5303b`, 14 octets) : test de nullité, puis appel du destructeur **virtuel** via `[[r0]+4]` (deuxième emplacement de la vtable — motif Itanium standard pour le destructeur complet D1) :
```
0xb5303a  push {r7, lr}
0xb5303c  add  r7, sp, 0
0xb5303e  cbz  r0, 0xb53046
0xb53040  ldr  r3, [r0]      ; r3 = vtable
0xb53042  ldr  r3, [r3, 4]   ; r3 = vtable[1] = destructeur complet
0xb53044  blx  r3
0xb53046  pop  {r7, pc}
```

**`ObjStillRecorder_Init`** (`0x00b52ff9`, 16 octets) : deux `bl` vers `0xb442a4` et `0xb391bc`, puis `movs r0,0 ; pop`. **`ObjStillRecorder_Exit`** (`0x00b53008`→`0x00b53012`) : un seul `bl` vers `0xb4441c`. **`ObjStillRecorder_RegisterCommand`** (`0x00b53049`) : `bl 0xb44528`. **`ObjStillRecorder_UnregisterCommand`** (`0x00b53054`) : `bl 0xb44564`.

Vérification croisée (confirmée) : le même désassemblage sur `ObjMovieRecorder_Init` (`0x00ade511`) donne `bl 0xad3574 ; bl 0xac0114` — des cibles **différentes** de celles d'`ObjStillRecorder_Init`. **Correction d'une hypothèse de travail de cette passe** : ces thunks ne sont pas un code partagé unique entre tous les modules `Obj*` ; chaque module a son propre jeu de fonctions d'init/exit/register, structurellement identiques (même squelette de thunk à 1-2 appels) mais à des adresses et donc probablement des implémentations distinctes. Reste **non prouvé** : si ces fonctions-cibles (`0xb442a4`, `0xb391bc`, `0xb4441c`, `0xb44528`, `0xb44564`, et leurs équivalents pour chaque module) partagent un même modèle générique instancié par template C++, ou sont des copies de code indépendantes — la décompilation de deux d'entre elles tranicherait, non faite dans cette passe.

**Le gestionnaire des messages still/RAW est `ObjCamera`, pas `ObjStillRecorder`** — confirmé par une chaîne de log littérale trouvée dans `.rodata` :

| Offset | Chaîne exacte |
|---|---|
| `0xefbb38` | `Failed ObjCamera::MSGID_STILL_CAPTURE_START_CMD (err)` |
| `0xefbbb4` | `Failed ObjCamera::MSGID_STILL_CAPTURE_STOP_CMD (err)` |
| `0xefbf52` | `Failed ObjCamera::MSGID_RAW_CONT_CAP_CANCEL_CMD (err)` |
| `0xf01955` | `Failed ObjCamera::MSGID_SET_STILL_FORMAT_CMD (err)` |
| `0xecf146` / `0xecf1bf` | `Failed ObjCamera::MSGID_STILL_LOCK_CMD (err)` / `MSGID_STILL_UNLOCK_CMD` |
| `0xf0188c` | `Failed ObjCntMgr::MSGID_STILL_SIZE_CMD (err)` |
| `0xf03002` | `Failed ObjCntMgr::MSGID_SET_STILL_AUTO_DELETE_MODE_CMD (err)` |

Comptage sur l'ensemble du fichier des chaînes de la forme `Obj<Module>::MSGID_*` (347 citations `ObjCamera`, 123 `ObjPlayer`, 25 `ObjRenderer`, 25 `ObjCameraAgent`, 13 `ObjMedia`, 13 `ObjFaceRecorder`, 7 `ObjPin`, 5 `ObjCntMgr`, quelques variantes de casse/coquille comme `ObjbjCamera`/`ObjCAMERA` qui semblent être des erreurs de frappe Sony dans le code source, pas des classes distinctes — **inféré**, pas vérifié par désassemblage du site d'appel) : **`ObjCamera` concentre 186 identifiants `MSGID_*` uniques** (347 citations comptant les variantes CMD/CMP/COMP/EVT du même identifiant), ce qui en fait, de très loin, le plus gros répartiteur de messages du fichier. `ObjStillRecorder` (vu en détail ci-dessus) semble un objet de cycle de vie (alloué/libéré, enregistré/désenregistré auprès du répartiteur), tandis qu'`ObjCamera` concentre le traitement effectif des commandes still/RAW. **Non prouvé dans cette passe** : la relation exacte entre les deux objets (composition, agrégation, ou juste deux façades indépendantes du même module C++) — nécessiterait de décompiler le constructeur d'`ObjCamera` (`0x00beb25d`, 44 octets, pas encore fait).

### 3.2 La classe `ExecCmd_IMG_RawDevelop`, confirmée par RTTI

Chaîne `22ExecCmd_IMG_RawDevelop` (le `22` est le préfixe de longueur Itanium, pas un nombre de registre) trouvée à l'offset fichier `0xe5aa2c`, référencée **une seule fois** dans tout le binaire, à l'offset `0x122baac`, par une recherche exhaustive du pointeur 4 octets (`struct.pack('<I', 0xe5aa2c)`) — confirmé par script Python ad hoc, pas par Ghidra (l'analyse complète plante sur ce fichier, cf. `HX400V-ARCHITECTURE.md` §5). Cette unique référence est cohérente avec une structure RTTI `__si_class_type_info` (nom de classe + type de base) : **confirmé que la classe `ExecCmd_IMG_RawDevelop` existe, est compilée localement dans `libObj.so`, et n'est référencée qu'à un seul endroit du fichier** (donc probablement une seule instance de ses informations de type, pas une classe largement utilisée).

Tentative de remonter la structure RTTI complète (vtable, classe de base) : les octets autour de `0x122baac` ne correspondent pas de façon limpide au layout `__si_class_type_info` standard avec les informations disponibles dans cette passe (valeurs `0x370a59`, `0x8`, `0x123eab8` autour du pointeur de nom, sans relocation `R_ARM_ABS32` nommée dessus contrairement aux structures voisines qui pointent vers `_ZTVN10__cxxabiv1...`) — **non tranché**, resterait à faire avec Ghidra en mode ciblé sur cette seule zone de données (import `-noanalysis`, puis `applyDataType` manuel sur l'adresse, sans lancer l'auto-analyse complète).

Chaînes de log associées, confirmées (toutes dans `.rodata`, classe `InfDecoder`) :

| Offset | Chaîne |
|---|---|
| `0xe5a344` | `[InfDecoder]ExecCmd_IMG_RawDevelop Prm Err. error : 0x%x` |
| `0xe5a37d` | `[InfDecoder]ExecCmd_IMAGING_RawDevelop Err. cmnMid : 0x%x` |
| `0xe5a3b7` | `[InfDecoder][RAW_DEVELOP_PARAM]-----START-----` |
| `0xe5a551` | `[InfDecoder][RAW_DEVELOP_PARAM]-----END-----` |

Cohérent avec `OBJECTIF-JAILBREAK-RAW.md` §4.4 (`ExecCmd_IMG_RawDevelop` cité comme développeur RAW→JPEG en lecture) et avec le fait que `MprIf::PlayStillSingle(..., RawDevelopInfo*)` est `UND` ici : la classe de commande qui *reçoit* la demande de développement est locale à `libObj.so`, mais elle délègue le travail réel à `libmpr.so` via l'interface importée.

### 3.3 Le gabarit HAPI, confirmé par RTTI

Chaîne RTTI à l'offset `0xe4fd24` :
```
N9OBJSCALAR19SequenceHapiCmdBaseILt257ELt4353EN7HapiLib24REQ_SEQUENCE_RAW_CAPTUREENS1_25COMP_SEQUENCE_RAW_CAPTUREEEE
```
Démanglage (lu manuellement, nom de template Itanium) : `OBJSCALAR::SequenceHapiCmdBase<257, 4353, HapiLib::REQ_SEQUENCE_RAW_CAPTURE, HapiLib::COMP_SEQUENCE_RAW_CAPTURE>`. **Confirme littéralement** l'affirmation d'`OBJECTIF-JAILBREAK-RAW.md` §4.4 : la commande HAPI de capture RAW est bien portée par les constantes 257 (requête) et 4353 (complétion), instanciées dans un gabarit C++ du namespace `OBJSCALAR`. Ni `HapiLib::REQ_SEQUENCE_RAW_CAPTURE` ni `OBJSCALAR::SequenceHapiCmdBase` n'apparaissent dans `.dynsym` (ni défini ni UND) — cette classe est **locale et stripped**, seule la chaîne RTTI (nécessaire à `dynamic_cast`/`typeid`) en laisse une trace exploitable statiquement.

### 3.4 Ce qui reste non prouvé

- Le chemin exact entre la réception de `MSGID_STILL_CAPTURE_START_CMD` par `ObjCamera` et l'appel à `MprIf::PlayStillSingle` / `MprCtrlStillMgr::CreateStillData` (tous deux dans `libmpr.so`/`libmprctrl.so`) : la chaîne d'appel traverse une frontière de bibliothèque (PLT), pas tracée instruction par instruction dans cette passe.
- Si `rawMainCFAPattern` (chaîne confirmée à trois offsets : `0xfd8cbf`, `0xfd973f`, `0x106128c`, cf. `OBJECTIF-JAILBREAK-RAW.md` §4.5) est lue par une fonction d'`ObjCamera` ou par un module non examiné ici.
- Le contenu précis des 2002 symboles `UND` restants non classés par namespace dans ce rapport (seuls les namespaces cités en §1 ont été comptés explicitement).
- La relation entre `ExecCmd_IMG_RawDevelop` (classe de commande, probablement instanciée au moment du traitement d'un message) et `MSGID_DEVELOP_CAPTURE_ID` (`0xf9d993`) ou `ExecCmd_IMAGING_RawDevelop` (chaîne de log voisine à `0xe5a37d`, nom légèrement différent — **deux classes distinctes ou simple variation de log pour la même classe ? non tranché**).

---

## 4. Pour aller plus loin — fonctions prioritaires pour la prochaine passe Ghidra ciblée

Toutes les adresses sont des offsets fichier = VA (vérifié §0). Méthode suggérée pour chacune : `analyzeHeadless <projet> <nom> -import libObj.so -noanalysis` puis script Ghidra ciblé (une seule fonction, pas d'auto-analyse complète), ou `rizin -qc 'pd 20 @ adresse'` en plusieurs appels de moins de 25 instructions pour rester sous la limite mémoire observée dans cette passe.

| # | Fonction / zone | Adresse fichier | Pourquoi prioritaire |
|---|---|---|---|
| 1 | Constructeur `ObjCamera` | `0x00beb25d` (début), corps probablement à l'adresse appelée en interne — à identifier | Confirmer la relation `ObjCamera` ↔ `ObjStillRecorder`/`ObjCameraAgent`, et trouver où les 186 `MSGID_*` sont enregistrés (table de dispatch probable) |
| 2 | `0xb4e760` | constructeur d'`ObjStillRecorder` | Vu seulement en partie (20 instructions) ; la suite doit révéler les champs de l'objet (328 octets) et d'éventuels pointeurs vers des tables de commande |
| 3 | Site d'appel de `MSGID_SET_STILL_FORMAT_CMD` dans `ObjCamera` | à localiser via xref sur la chaîne `0xf01955` ou sur l'identifiant numérique du message (pas encore recherché) | C'est la fonction qui traite le changement de `FILE_TYPE` (JPEG/RAW/S3), directement liée à la question ouverte de `RAW-TROISIEME-PASSAGE.md` |
| 4 | `0x122baa8`-`0x122bac8` (zone RTTI autour d'`ExecCmd_IMG_RawDevelop`) | région de données, pas une fonction | Résoudre le layout RTTI complet (classe de base, vtable) avec Ghidra pour confirmer la hiérarchie de `ExecCmd_IMG_RawDevelop` |
| 5 | `ObjStillRecorder_Init` cibles `0xb442a4` et `0xb391bc` | — | Comprendre ce que fait l'initialisation (enregistrement auprès d'un `SequenceManager` ? allocation de buffers ?) |
| 6 | `ObjCameraAgent_Create` | `0x00d03a99` (36 octets) | Deuxième façade caméra, 25 citations `MSGID_*` propres — rôle vs `ObjCamera` non clarifié |
| 7 | Site(s) référençant `rawMainCFAPattern` | chaînes à `0xfd8cbf`, `0xfd973f`, `0x106128c` | Seule piste restante côté motif CFA dans ce fichier ; établir si c'est un simple relais de log ou un point de calcul |
| 8 | `MSGID_DEVELOP_CAPTURE_ID` site d'usage | chaîne à `0xf9d993` | Clarifier le lien avec `ExecCmd_IMG_RawDevelop`/`ExecCmd_IMAGING_RawDevelop` |
| 9 | `MSGID_RAW_CONT_CAP_CANCEL_CMD`/`_CMP` sites d'usage | `0xefbf52` / `0x100b28a` | Capture RAW en rafale : chemin distinct de la capture simple, jamais examiné |
| 10 | `PARAMID_RAW_OUTPUT_MODE` / `_SET` / `_ACT` sites d'usage | `0x100a0a2` / `0x100a0d1` / `0x100a108` | Triplet lecture/écriture/valeur-active — pattern déjà vu pour d'autres `PARAMID_*`, à vérifier s'il contrôle un vrai mode de sortie RAW |
| 11 | `PARAMID_MPR_RAW_INFO` / `PARAMID_RAW_FILE_IMAGE_INFO` sites d'usage | `0x105f904` / `0x105fa55` | Candidats pour porter la géométrie RAW côté MPR, jamais vérifiés |
| 12 | `ObjPlayer` constructeur et table de dispatch | adresse à retrouver (6 fonctions `ObjPlayer_*`, non toutes relevées dans cette passe) | 123 `MSGID_*` propres, dont probablement le pendant lecture de `PlayStillSingle` |
| 13 | Vérifier si `MprCnv::` (7 fonctions définies ici, §1) est le même code que celui documenté dans `libmprctrl.so` par `RAW-SECOND-PASSAGE.md`, ou une classe différente du même nom | adresses des 7 symboles `MprCnv::*` dans `libObj.so`, non relevées individuellement dans cette passe | Évite une confusion entre deux bibliothèques si le nom est trompeur |

---

## 5. Fichiers de travail (non versionnés, scratchpad de session)

Tous dans `/tmp/claude-1000/-home-deck-Documents-Projet-perso-rea/51759302-a980-4458-9de5-4f9a1ffd3d5c/scratchpad/` — à régénérer si besoin, commandes données en §0 et §2.2 :
`libObj-symbols.txt` (sortie brute `readelf -Ws`), `defined_demangled.txt`/`undefined_demangled.txt` (symboles démanglés, séparés défini/UND), `libObj-strings-all.txt` (sortie `strings -a -t x -n 6`, 103 231 lignes), `protocol-unique.txt` (5214 identifiants `MSGID_`/`PARAMID_`/`APICD_`/`BKID_`/`SDEVENT_` uniques avec premier offset), `still-raw-ids.txt` (sous-ensemble still/RAW, 185 lignes).
