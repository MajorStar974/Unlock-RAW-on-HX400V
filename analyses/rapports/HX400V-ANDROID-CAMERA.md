# DSC-HX400V — côté Android (n16) : où vit vraiment le menu Qualité d'image ?

Analyse statique uniquement (pas d'accès au boîtier). Périmètre : `labo/a-analyser/firmware-hx400v-v210/n16-carved/{app,lib}/`.
Méthode : `jadx` (APK + dex extraits d'ODEX), `readelf -Ws` / `strings` sur les `.so`.

Niveau de preuve explicite partout : **confirmé** (lu directement dans le code/les chaînes), **inféré** (déduction raisonnable à partir de noms/structure), **non prouvé** (hypothèse restant à vérifier).

---

## 0. Remarque méthodologique : les APK système sont odexées

Les `.apk` de `n16-carved/app/` sont au format Android 2.3 (Gingerbread, `minSdkVersion="10"`, confirmé dans le manifeste de `ScalarALauncher.apk`) : leur `classes.dex` interne ne contient quasiment aucun code (ex. `ScalarALauncher.apk` ne décompile qu'une classe `R.java` de ressources). **Le vrai bytecode est dans le `.odex` associé**, au format `dey\n100\0` (optimized dex pré-ART), avec un dex `dex\n035\0` embarqué à l'offset `0x28`, sa propre longueur donnée par le champ `file_size` du header dex standard (offset `0x28+0x20`).

Extraction utilisée pour ce rapport (confirmé, reproductible) :
```python
off = 0x28
file_size = struct.unpack_from('<I', data, off+32)[0]
dex = data[off:off+file_size]
```
Le dex extrait reste un **ODEX** : il contient des opcodes « quick » (`execute-inline`, `iget-quick`, etc.) que `jadx` ne sait pas tous décoder — beaucoup de méthodes ressortent en erreur (`UNKNOWN(0x10F8)` etc.), mais les **champs, constantes, signatures de méthodes, noms de classes et commentaires de chaînes restent lisibles**, ce qui suffit pour répondre à la question posée ici.

---

## 1. Réponse à la question centrale

**Il existe deux systèmes de « qualité d'image » distincts et non confondus dans ce firmware, et aucun des deux ne construit le menu physique du boîtier dans du code qu'on ait pu lire côté n16 :**

### 1.1 Le menu physique STD/FINE/EXFINE (écran arrière, molette/joystick) — toujours non localisé, probablement n15

**Non prouvé par ce passage.** Aucune chaîne `EXFINE`, `STILLFORMAT`, `PARAMID_DATA_STILL_FORMAT_QUALITY` ou `MSGID_SET_STILL_FORMAT_CMD` n'apparaît dans un seul fichier de `n16-carved/` (`grep -rla` exhaustif sur `app/` et `lib/`, zéro résultat). Les seules occurrences de « quality » utiles trouvées côté n16 appartiennent à deux sous-systèmes sans rapport avec le menu Still REC du boîtier (détail en 1.2 et 1.3). `ScalarALauncher.apk` — présenté dans `HX400V-ARCHITECTURE.md` comme « candidat probable pour l'UI réelle des menus photo » — s'avère en réalité être le **launcher/grille d'applications de l'écran d'accueil** (`package com.sony.scalar.dlsys.scalaralauncher`, activité catégorie `android.intent.category.HOME`, label `STRID_FUNC_DOWNLOADAPP_TITLE` = « Download Applications »). Ce n'est pas l'UI de prise de vue : c'est l'équivalent du launcher Android qui affiche les icônes des « Apps » PlayMemories installées sur l'appareil.
Conclusion : la question ouverte posée par `HX400V-EXFINE.md` §9.1 (« dans `viewUnified4.so`/`viewUnified7.so`, trouver la construction de la liste ») **reste entièrement ouverte côté n15** — ce passage n'apporte aucune preuve nouvelle dans cette direction, mais élimine `ScalarALauncher.apk` comme piste côté n16.

### 1.2 Un système de qualité JPEG parallèle, lui bien localisé : la pile Smart Remote / Camera Remote API (n16, confirmé)

`SmartRemote.apk`/`.odex` contient une implémentation complète, documentée et lisible, d'un contrôleur de qualité d'image — mais **pour le contrôle à distance via Wi-Fi (Camera Remote API / WebAPI de Sony), pas pour le menu local du boîtier.**

Fichier : `com/sony/imaging/app/base/shooting/camera/PictureQualityController.java` (classe commune, visiblement partagée entre plusieurs modèles Sony — c'est le framework « imaging app base » générique, pas du code spécifique HX400V).

Constantes trouvées (confirmé, lues directement dans le dex) :
```java
public static final String PICTURE_QUALITY_EXTRAFINE = "jpegextrafine";
public static final String PICTURE_QUALITY_FINE      = "jpegfine";
public static final String PICTURE_QUALITY_STANDARD  = "jpegstandard";
public static final String PICTURE_QUALITY_RAW       = "raw";
public static final String PICTURE_QUALITY_RAWJPEG   = "rawjpeg";

public static final int QUALITY_EXFINE    = 95;
public static final int QUALITY_FINE      = 50;
public static final int QUALITY_STANDARD  = 25;
public static final int QUALITY_INVALID   = -1;
```
Et dans `com/sony/imaging/app/base/shooting/camera/parameters/Keys.java` :
```java
public static final String KEY_SUPPORTED_JPEG_QUALITIES = "jpeg-quality-values";
```

**Lecture :** EXFINE/FINE/STANDARD sont ici traduits en pourcentages de compression JPEG standard Android (95/50/25) et posés via la clé **générique AOSP** `jpeg-quality-values` / `KEY_JPEG_QUALITY` de `android.hardware.Camera.Parameters`. Cette clé est confirmée présente dans `libcamera.so` et `libcamera_client.so` :
```
_ZN7android16CameraParameters16KEY_JPEG_QUALITYE
_ZN7android16CameraParameters26KEY_JPEG_THUMBNAIL_QUALITYE
jpeg-quality
jpeg-quality-values
jpeg-thumbnail-quality
```
`PictureQualityController.getSupportedValue()` retourne une liste (`mSupportedPictureQualities`) remplie par `createSupportedValueArray(Pair<Camera.Parameters, CameraEx.ParametersModifier>)` — méthode dont le corps n'a pas pu être décompilé (opcodes odex non supportés par jadx), mais dont la signature et la présence de `KEY_SUPPORTED_JPEG_QUALITIES` indiquent (**inféré, forte confiance**) qu'elle lit la valeur `jpeg-quality-values` retournée par le HAL caméra et construit la liste de qualités **dynamiquement à partir de ce que le HAL annonce comme supporté**, plutôt qu'une liste figée à 2 ou 3 entrées en dur côté UI.

Il existe également `com.sony.imaging.app.srctrl.shooting.camera.SRCtrlPictureQualityController extends PictureQualityController`, avec une méthode `setMounted(boolean)` — cohérent avec un contrôleur qui ne s'active que lorsque l'app tourne **sur le boîtier lui-même** en tant que serveur Smart Remote (par opposition au client qui tournerait sur le smartphone compagnon). C'est une pièce du runtime Camera Remote API côté caméra, probablement ce qui sert `ScalarWebAPIDdService.apk`.

**Widgets associés trouvés** (confirmé, présents mais partiellement décompilés) :
- `com.sony.imaging.app.base.shooting.widget.StillImageQualityIcon` — icône d'indicateur de qualité active à l'écran, lit `CameraSetting.getInstance()`.
- `com.sony.imaging.app.base.playback.widget.StillQuality` — widget de lecture/affichage en playback.
- `com.sony.scalar.webapi.service.camera.v1_0.stillquality.StillQuality` / `.stillformat.StillFormat` — classes de l'API WebAPI exposées aux clients distants (callbacks `GetAvailableStillQualityCallback`, `GetSupportedStillQualityCallback`, `SetStillQualityCallback`, etc.).

Chaînes de guides d'erreur confirmant qu'EXTRA_FINE est un cas géré explicitement dans ce framework :
```
CAUTION_GRP_ID_STILL_IMAGE_QUALITY_EXTRA_FINE_INVALID_GUIDE
CAUTION_GRP_ID_STILL_IMAGE_QUALITY_FINE_INVALID_GUIDE
CAUTION_GRP_ID_STILL_IMAGE_QUALITY_STANDARD_INVALID_GUIDE
CAUTION_GRP_ID_STILL_IMAGE_QUALITY_RAW_INVALID_GUIDE
CAUTION_GRP_ID_STILL_IMAGE_QUALITY_RAW_JPEG_INVALID_GUIDE
```

**Ce que ça prouve, et ce que ça ne prouve pas :**
- Prouve : EXFINE est un niveau de qualité **de première classe** dans le framework applicatif Sony (`imaging.app.base`), pas un vestige mort — cohérent avec le constat déjà fait côté n15 (table `BKID_IMAGING_DATSZ_JPG_*_EXFINE_*` complète, traducteur `0x65527c` qui accepte 0/1/2 sans distinction). C'est un deuxième indice indépendant, côté Android cette fois, qu'EXFINE n'est pas censé être bloqué par construction.
- Ne prouve pas : que ce code tourne réellement et expose EXFINE sur ce modèle (HX400V) — c'est du code partagé entre plusieurs caméras Sony de cette génération (Alpha/Cyber-shot Wi-Fi), et la liste réelle retournée dépend de `jpeg-quality-values` tel qu'annoncé par le HAL caméra sur CE boîtier, valeur qu'on n'a pas pu lire statiquement (dépend de l'exécution).
- Ne prouve pas que ce chemin (Camera Remote API / `android.hardware.Camera.Parameters`) soit le même chemin que celui utilisé par le menu physique du boîtier. Ce sont deux surfaces de paramétrage distinctes :

| | Chemin n15 natif (menu physique, déjà documenté) | Chemin n16 Android (Smart Remote / WebAPI) |
|---|---|---|
| Valeurs | `PARAMID_DATA_STILL_FORMAT_QUALITY` = 0/1/2 (STD/FINE/EXFINE) | `jpeg-quality-values` = 25/50/95 (%) |
| Protocole | `MSGID_SET_STILL_FORMAT_CMD`, traducteur `0x65527c` dans `libObj.so` | `android.hardware.Camera.Parameters` (API AOSP standard) |
| Déclenché par | OSD/menu local (`viewUnified*.so`, non localisé) | App Smart Remote tournant sur le boîtier, pilotée à distance en Wi-Fi |

Comment (et si) ces deux chemins convergent vers le même moteur de capture (`libmprctrl.so::CalcStillData_JPG`) **reste une question ouverte** — voir section 4.

### 1.3 Un troisième système, non lié à la Quality menu : le pipeline de filtres/effets DSP (`libcameraseq.so`)

Détaillé en §2. Ce n'est pas une piste pour le menu Qualité ; mentionné car son champ lexical (« Develop », « RAW_CAPTURE ») pouvait laisser croire à un lien.

---

## 2. Rôle confirmé/inféré de chaque bibliothèque analysée

| Fichier | Rôle | Niveau de preuve |
|---|---|---|
| `app/ScalarALauncher.apk` | Launcher/grille d'applications de l'écran d'accueil Android (catégorie `HOME`), **pas** l'UI de prise de vue | Confirmé (manifeste + ressources) |
| `app/ScalarAAppManager.apk` | Gestion des apps installées (suppression, tri, infos compte) — nom de package/strings cohérents (`STRID_APPMANAGER_*`) | Inféré |
| `app/ScalarAInstaller.apk`, `ScalarAUsbDlApp.apk` | Installation d'apps téléchargées / téléchargement via USB (PlayMemories Camera Apps) | Inféré (noms + strings `STRID_INSTALLER_*`, `STRID_USBDLAPP_*`) |
| `app/ScalarAMarket.apk` | Client du market d'applications Sony (PlayMemories Camera Apps store) | Inféré (strings `STRID_MARKET_*`) |
| `app/ScalarAHotspot.apk` | Fonction point d'accès Wi-Fi du boîtier | Inféré (strings `STRID_FUNC_HOTSPOT_*`) |
| `app/ScalarADisclaimer.apk` | Écran de présentation/disclaimer du service d'apps | Inféré (strings `STRID_DISCLAIMER_*`) |
| `app/ScalarASoftKeyboard.apk` | Clavier virtuel Android (saisie SSID/mot de passe, recherche) | Inféré |
| `app/ScalarWebAPIDdService.apk` | Service démon de la Camera Remote API/WebAPI (probable point d'entrée serveur) — **aucune chaîne exploitable trouvée** dans l'APK/ODEX carvé (vide pour `quality`/`stillformat`), la logique métier vit probablement dans un jar framework non carvé | Inféré (nom), contenu non exploitable |
| `app/SmartRemote.apk` | App « Smart Remote » tournant sur le boîtier, expose/consomme la Camera Remote API — contient le framework `com.sony.imaging.app.base.*` complet avec `PictureQualityController`, `PictureSizeController`, `ExposureModeController`, `ISOSensitivityController`, etc. | **Confirmé** (classes lues directement, voir §1.2) |
| `lib/libcameraseq.so` | « Camera Sequence » — HAL côté Android pour une chaîne de **filtres/effets DSP** (`ART_EFFECT_DEVELOP`, `HDR_DEVELOP`, `RICHTONE_MONOCHROME_DEVELOP`, `RAWIMG_ADDITION_NR_DEVELOP`, panorama `SCALE`/`CROP`/`ROTATE`) pilotée par un DSP « Diadem » (`scalar::DSPDiademSA`, `scalar::ImageFilterDiadem`), avec pont IPC vers un **« ScalarDaemon »** via `SDComMsg`/`SDComIPC`. Gère aussi un événement `CAMERASEQ_EVENT_RAW_CAPTURE`. | Confirmé (symboles + chaînes) |
| `lib/libcameraexservice.so`, `libcameraservice.so` | Services caméra Android standard (gestion de connexion/exclusivité, `CameraService`/`CameraExService` — architecture AOSP classique étendue) | Confirmé (symboles de classe + messages `connect`/`busy`) |
| `lib/libcameraex_client.so`, `libcamera_client.so` | Clients IPC vers le service caméra (binder), couche AOSP standard (`android::CameraParameters`) | Confirmé |
| `lib/libcameraex_jni.so` | Extensions JNI du binding `android.hardware.Camera` : balance des blancs personnalisée (`startCustomWhiteBalanceCapture`), drapeaux `bStillMainSizeValid`/`bSceneCaptureTypeValid`/`bVideoQuality` | Confirmé (symboles) — pas de lien direct trouvé avec STD/FINE/EXFINE |
| `lib/libcamera.so` | `android.hardware.Camera` HAL/parameters, générique AOSP + extensions Sony (`CameraExParameters::COLOR_MODE_STANDARD` etc.), porte la clé `jpeg-quality-values` utilisée par `PictureQualityController` (§1.2) | Confirmé |
| `lib/libStillPlayHAL.so`, `libStillPlayJNI.so` | Pipeline de **lecture/affichage** des photos (decode JPEG, rendu, détection de visages, lecture de métadonnées EXIF/GPS via structures `ResStillPlayCamInfo`/`ResStillPlayExtCamInfo`/`ResStillPlayGpsInfo` récupérées par IPC `SDComMsg`) — playback, pas capture | Confirmé (symboles + strings `encodeImage()… quality:%d` = ré-encodage pour affichage, pas réglage de prise de vue) |
| `lib/libscalar_settings.so` / `_jni.so` | Réglages généraux de l'appareil exposés à l'UI Android (verrouillage touches, mode d'affichage, grille, rotation auto, format de date, HDMI, numérotation vignettes, etc. — `ScalarSettingsIf::get*`) via IPC `ScalarDaemon`. **Aucun accesseur lié à la qualité d'image still.** | Confirmé (liste exhaustive des symboles `getXxx`) |
| `lib/libscalar_property.so` / `_jni.so` | Bridge générique de propriétés clé/valeur vers `ScalarDaemon` (`get_scalar_property`/`free_scalar_property`), + `getFirmwareVersion()` | Confirmé |
| `lib/libscalar_caution.so`, `libscalar_indicator.so`, `libscalar_sysstatus.so`, `libscalar_system_manager.so` | Autres façades `ScalarDaemon` (messages d'avertissement, indicateurs d'état système) — non examinées en détail (hors scope qualité) | Non examiné en détail |
| `lib/libdiadem_mediaplayer.so`, `libavindex.so` | Lecture média / indexation (vidéos), référencent aussi `ScalarDaemon` | Non examiné en détail |

---

## 3. Ponts explicites trouvés entre code Android et symboles n15 connus

**Recherche directe des symboles déjà identifiés côté n15** (`PlayStillSingle`, `RawDevelopInfo`, `MSGID_SET_STILL_FORMAT_CMD`, `PARAMID_DATA_STILL_FORMAT_QUALITY`) dans tout `n16-carved/` : **zéro occurrence** (`grep -rla` exhaustif). Aucun pont nommé explicitement de cette façon n'existe côté Android pour ces symboles précis.

**Ce qui existe en revanche, c'est un mécanisme générique de pont, utilisé par (quasiment) toutes les libs Android liées à la caméra** : un protocole IPC maison, visible dans `libcameraseq.so`, `libscalar_settings.so`, `libscalar_property.so`, `libStillPlayHAL.so`, `libscalar_system_manager.so`, `libscalar_caution.so`, `libavindex.so`, `libdiadem_mediaplayer.so` et `libcamera.so` :

- Classe `SDComIPC` / `SDComHelper` / `SDComMsgUtil`, messages typés `SDComMsg` avec des paramètres (`SDComMsgIntParam`, `SDComMsgStringParam`, `SDComMsgBinaryParam`, `SDComMsgIntArrayParam`).
- Un identifiant de message `ScalarDaemonMsg::MESSAGE_ID` (enum non résolue ici — pas de table de correspondance texte trouvée).
- Un démon destinataire nommé **« ScalarDaemon »**, confirmé par les messages de log (`"Failed to connect to scalar daemon"`, `"Error! ScalarDaemon returns error"`).

**Lecture (inféré, confiance moyenne) :** `ScalarDaemon` est très probablement le point de jonction central entre l'écosystème Android (n16) et le cœur de l'appareil (n15/firmware RTOS) — toutes les requêtes « réglages », « propriétés », « séquence caméra », « métadonnées de lecture » y passent par ce protocole `SDComMsg`. C'est l'équivalent fonctionnel, côté n16, du bus de messages `MSGID_*`/`PARAMID_*` déjà identifié côté n15 — mais on n'a **pas pu établir si c'est le même bus (juste proxifié) ou un bus parallèle traduit par un pont non identifié**. Aucun `MESSAGE_ID` texte nommé « STILL_FORMAT » ou « QUALITY » n'a été trouvé dans les chaînes des libs examinées ; les `MESSAGE_ID` sont des valeurs numériques d'enum, invisibles dans les `strings`.

**Pont conceptuel (pas nominal) trouvé pour le RAW/lecture :** `libStillPlayHAL.so` manipule des structures `DefSDCom::ResStillPlayCamInfo` / `ResStillPlayExtCamInfo` / `ResStillPlayGpsInfo` récupérées depuis le firmware via `SDComIPC` pour construire les métadonnées EXIF affichées en lecture — conceptuellement analogue au `RawDevelopInfo` vu côté n15 (une structure qui porte les métadonnées de développement/capture d'une image), mais **nommée différemment et pas démontrée comme étant la même structure**. À vérifier si l'intérêt est de creuser ce point.

**Pont confirmé mais hors-sujet qualité :** `PictureQualityController` (§1.2) passe par `android.hardware.Camera.Parameters`/`CameraEx.ParametersModifier`, donc par `libcamera_client.so` → `libcameraexservice.so`/`libcameraservice.so` (binder) → HAL caméra. Ce chemin HAL doit, à un moment, atteindre le moteur n15 réel (puisque le capteur et le pipeline JPEG sont pilotés par n15) — mais **la jonction HAL-vers-n15 n'est pas dans `n16-carved/`** (elle est probablement dans un module HAL natif non carvé, ou directement dans le binder vers un service qui relaie ensuite en `SDComMsg`/`ScalarDaemon`). Non prouvé plus avant dans ce passage.

---

## 4. Pour aller plus loin

1. **Résoudre `ScalarDaemonMsg::MESSAGE_ID`** : trouver où tourne le binaire « ScalarDaemon » lui-même (probablement côté n15, dans `n15-full/bin/` — à vérifier, hors scope de ce passage limité à n16) et chercher une table de noms de messages ou un header partagé. C'est la seule façon de confirmer si `MSGID_SET_STILL_FORMAT_CMD` (n15) et un `MESSAGE_ID` du bus `SDComMsg` (n16) sont le même identifiant vu des deux côtés.
2. **Décompiler proprement les ODEX** plutôt que de se fier à `jadx` sur le dex quick : utiliser `baksmali`/`smali` avec désodexage (`deodex`) si l'outillage REA le permet, pour récupérer le corps de `PictureQualityController.createSupportedValueArray()` et `setValue()` — actuellement illisibles (opcodes `UNKNOWN(0x10F7/0x10F8/0x20F8)` = `execute-inline`/`invoke-virtual-quick` non supportés par ce jadx). Cela confirmerait si la liste de qualités Smart Remote est bien dynamique (lue depuis `jpeg-quality-values`) ou partiellement figée.
3. **Vérifier `jpeg-quality-values` à l'exécution** (sur le boîtier jailbreaké, hors scope « statique seulement » de ce passage) : si l'appareil annonce `25,50,95` dans ce paramètre caméra Android, la voie Smart Remote/WebAPI pourrait être un **chemin alternatif pour déclencher EXFINE sans toucher à l'UI locale ni à `viewUnified*.so`** — potentiellement plus simple que le menu local (cf. piste déjà envisagée côté n15 : « contourner l'UI plutôt que la patcher »). C'est un angle nouveau par rapport à `HX400V-EXFINE.md` §9.2, qui n'envisageait que `MSGID_SET_STILL_FORMAT_CMD` directement.
4. **Chercher le vrai binaire de `ScalarDaemon`** et, si trouvé, retracer son relais vers n15 (socket, `/dev/mem`, framebuffer partagé — `libcameraseq.so` référence déjà `/dev/mem` et du mapping mémoire, cohérent avec un partage mémoire physique entre les deux OS plutôt qu'un vrai réseau).
5. **Continuer la piste `viewUnified4.so`/`viewUnified7.so` côté n15** — ce passage n'apporte rien de neuf dans cette direction mais ne l'infirme pas non plus ; elle reste la piste la plus probable pour le menu physique du boîtier, puisque tout le code Android examiné ici dessert soit l'écosystème d'apps (launcher/market/installer), soit le contrôle distant Wi-Fi (Smart Remote), jamais l'OSD de prise de vue local.
6. **`ApplicationsProvider.apk`, `AvindexProvider.apk`, `SettingsProvider.apk`** n'ont pas été examinés (hors périmètre explicitement listé par la tâche) — à vérifier rapidement s'ils exposent des réglages caméra via un `ContentProvider` queryable, ce qui serait une autre piste de pont.
