# DSC-HX400V v2.10 — architecture et inventaire complet

Document d'entrée. Rassemble ce que toutes les passes précédentes ont établi, et répertorie les ressources locales disponibles pour la suite (reconstruction progressive du fonctionnement interne, vers une documentation assez complète pour servir de base à une réimplémentation).

Les rapports individuels restent la source de vérité pour leur sujet ; celui-ci les indexe et donne la vue d'ensemble. Ne pas dupliquer leur contenu ici — lien + un résumé d'une ligne.

---

## 1. Matériel et double OS

Chip **CXD90014** (BIONZ X). Deux systèmes sur le même SoC :

| | n15 | n16 |
|---|---|---|
| OS | Linux (noyau 3.0.27, CE Linux 8.2.1.1) | Android 2.4 (Gingerbread) |
| Rôle | Prise de vue, DSP, UI native, service USB, updater | Apps, market, installeur USB |
| Rootfs live | `/dev/dnflasha7` | `/dev/dnflasha16` → `/android/system` |
| `/usr` live | `/dev/dnflasha15` (notre `nflasha15.ext2`) | — |
| `/android/data` live | — | `/dev/nflasha17` |
| Process still-rec | **`im.elf`** (confirmé en direct, PID 144, 161 threads) | `com.sony.scalar.*` |
| Accès obtenu | telnet 23 / adb 5555 via OpenMemories: Tweak 0.11, Wi-Fi | même app |

Le process `im.elf` héberge `libObj.so`, `libmpr.so`, `libmprctrl.so`, `CautionConfig.so`, `viewUnified2/3/6/7/8.so` — **pas** `viewUnified4.so`, `viewUnified5.so` (jamais chargés, contrairement à une hypothèse du premier passage).

## 2. Accès obtenus (état au 17-18 nov. 2026)

| Accès | Détail |
|---|---|
| Mode service (`bk r`/`bk w`) | Oui, via PMCA-RE-RELOADED (`pmca-console`) |
| Jailbreak applicatif | OpenMemories: Tweak 0.11 installé, télnet 23 + adb 5555 actifs sur Wi-Fi (IP variable, vérifier avant chaque session — la caméra se déconnecte si l'écran s'éteint) |
| Lecture mémoire live | `/proc/<pid>/mem` lisible **et** inscriptible en root sur ce noyau 3.0.27, sans ptrace préalable (validé par un patch réversible sur `im.elf`, voir `RAW-QUATRIEME-PASSAGE-PATCH-RAM.md`) |
| Logs disque still-rec | `/log/` est **vide** en usage normal — pas de trace passive disponible par ce biais |
| Console système | `/dev/ttycons` existe mais s'est montré peu fiable à travers telnet — à retenter avec un outil plus robuste qu'un script ad hoc |

## 3. Pistes déjà instruites

| Piste | Verdict actuel | Doc |
|---|---|---|
| RAW | Abandonnée. Les essais (gate, tailles) sont restés des JPEG. Plus de suite | [HX400V-RAW-COMMENT-FAIRE.md](HX400V-RAW-COMMENT-FAIRE.md) |
| EXFINE | **Ni prouvé ni réfuté.** Aucun verrou dur trouvé sur tout le chemin (traducteur, `setValue`, drapeau de disponibilité) ; menu grisé par un verrou mou (`isInhOn` code `0x9a`) ; budget de taille à 0. Comparable au RAW en structure, jamais testé en direct | [HX400V-EXFINE-FAISABILITE.md](HX400V-EXFINE-FAISABILITE.md) |
| Blob `sa_camdsp_bayer.bin` | Pas de marqueur Bayer en statique ; nom seul | [HX400V-BLOB-BAYER.md](HX400V-BLOB-BAYER.md) |
| Crypto / auth / FDAT | Clos, non repris | `NOTES-DECOMPILATION.md` |

## 4. Inventaire local complet (reconstitué le 17-18 nov. 2026)

Avant cette passe, seuls des sous-ensembles choisis étaient extraits (`n15-all` : 17 libs ; `n15-extra`, `n15-extra2` : quelques fichiers ciblés). **`n15-full/` est maintenant un miroir complet de la partition `/usr` du firmware 2.10**, reconstitué depuis `nflasha15.ext2` (déjà sur disque, lecture seule, `debugfs`) :

| Dossier | Contenu | Nombre |
|---|---|---|
| `n15-full/lib/` | Toutes les bibliothèques partagées de `/usr/lib` | **166** |
| `n15-full/bin/` | Tous les exécutables et scripts de `/usr/bin` | **51** |
| `n15-full/sabin/` | Tous les microcodes DSP de `/usr/sabin` | **72** |
| `n15-full/scenario/` | Tous les gestionnaires de scénario de `/usr/scenario` | **35** |
| `n15-full/sbin/` | `pump`, `dhcpd`, `mount.fuse` | 3 |
| `n15-full/tool/` | `LeakCheck`, `LeakTracer.so`, `libefence.so` | 3 |

Côté n16 (Android), `n16-carved/` complété :

| Dossier | Contenu | Nombre |
|---|---|---|
| `n16-carved/app/` | Toutes les APK + ODEX de `/app` (dont **ScalarALauncher.apk** — candidat probable pour l'UI réelle des menus photo, à vérifier) | 34 |
| `n16-carved/lib/` | Libs natives liées caméra/scalar (`libcameraseq.so`, `libcameraexservice.so`, `libStillPlayHAL.so`, `libscalar_*`) | 29 |

**Ce qui n'est toujours pas extrait localement** : le contenu de `/data` (nflasha17, état utilisateur vivant, pas dans l'image updater), le reste de `/system` Android (frameworks génériques AOSP, faible intérêt), les fichiers `RMSData.bin` / `RMCFAP.bin` cités en log (jamais localisés, même pas sur la partition `/usr`).

### 4.1 Les 72 blobs DSP (`n15-full/sabin/`), aperçu

Famille largement plus riche que ce qu'on avait vu (`sa_camdsp_bayer.bin`, `sa_jpeg_enc/dec`, `sa_frc2`) : détection de visage (`sa_dfdet`), panorama (`sa_sweep_panorama`), bokeh/3D (`sa_one_shot_3d`, `sa_boks`), réduction de bruit (`sa_bfnr`, `sa_kknr`, `sa_yknr`, `sa_lfnr_*`), vidéo AVC/AAC/AC3 (`sa_avcd_*`, `sa_avce_*`, `sa_aaclc*`, `sa_ac3dec`), tables PSF (`dcv_psf_table_still.bin`, `_movie.bin`), tables Spica/Musashi (`spica_musashi_*`, 20 fichiers — coefficients de filtre tap step1/step2 still et vidéo). Catalogage détaillé : à faire (section 7, tâche D).

### 4.2 Les 35 scénarios (`n15-full/scenario/`), aperçu

Trois familles de préfixe : `AVBB_SCN_*` (audio/vidéo bas niveau : mic, HDMI, panel EVF), `CAMERA_SCN_*` (zoom, exposition électronique, enregistrement film, détection visage, **`EXTERNAL_RAW_RECORD`**), `MPR_SCN_*` (format carte, sauvegarde flash, mode usine, test Wi-Fi). Chacun est un `.so` message-handler chargé à la demande. Catalogage détaillé : à faire (section 7, tâche C).

## 5. Outils REA disponibles pour la suite

Depuis `source env.sh` (voir `labo/UTILISATION.md`) :

- `ghidraRun` / `analyzeHeadless` (Ghidra 12.1.4) — décompilation. **Ne pas lancer une analyse complète sur `libObj.so` (20 Mio) sans `-noanalysis` + script ciblé** : l'analyse complète automatique a échoué deux fois dans cette session (le process `decompile` plante, probablement une limite mémoire du bac à sable). Le mode qui marche : import `-noanalysis`, puis script Ghidra headless ciblé sur une fonction précise (voir les scripts déjà écrits pour `RAW-TROISIEME-PASSAGE.md`).
- `rizin -qc '...'` — désassemblage ciblé sans analyse complète, rapide même sur de gros fichiers (`pd N @ adresse`), bon premier outil pour une fonction isolée.
- `jadx` / `rea inspect-android-package` / `rea decode-android-resources` — APK.
- `readelf -Ws` / `debugfs` — table de symboles, extraction depuis les images `.ext2`.
- Scan Python de motifs `BL`/`BLX` Thumb (voir méthode section 8 de `RAW-TROISIEME-PASSAGE.md`) — pour trouver les appelants d'une fonction sans analyse complète.
- **En direct sur l'appareil** (quand jailbreaké et joignable) : `/proc/<pid>/maps` pour la base de charge, `/proc/<pid>/mem` lecture/écriture pour vérifier ou patcher, méthode complète dans `RAW-QUATRIEME-PASSAGE-PATCH-RAM.md` section 6.

## 6. `cmnViewSettingNodeRootStlImageQuality` — ce qu'on sait avant d'aller plus loin

Trouvé le 17 nov. : défini dans `CautionConfig.so` (1,7 Mio), symbole `OBJECT` de 40 octets, section `.bss` (pas de valeur statique dans le fichier — rempli par un constructeur au chargement, même idiome que les tables `DAT_xxx = DAT_yyy` vues dans `CreateStillData`).

Adresse fichier du symbole : section `.bss` commence à VA `0x1a8428` (off fichier `0x1a0428`), symbole à VA `0x1c9f54`. Pour lire la valeur réelle en direct : `adresse_live = base_charge(CautionConfig.so) + 0x1c9f54` (pas de décalage par rapport au fichier car VA n'égale pas l'offset fichier pour ce binaire — vérifier le décalage `Addr − Off` de chaque section avant de calculer, contrairement à `libObj.so`/`libmprctrl.so` où VA = offset fichier).

**Pas encore fait** : lire ces 40 octets en direct (coupure réseau pendant la manip). Prochaine session avec l'appareil joignable : relire `/proc/<pid_im.elf>/maps` pour la base de `CautionConfig.so`, puis les 40 octets à `base + 0x1c9f54`. Si c'est bien `{ptr vers tableau de valeurs, nombre d'entrées, ...}`, le nombre d'entrées est probablement le verrou (2 au lieu de 3) — à confirmer avant tout patch.

## 7. Prochaines tâches de cartographie (lancées en parallèle, voir rapports dédiés)

| Tâche | Portée | Rapport |
|---|---|---|
| A | `libObj.so` — catalogue par namespace/sous-système, tables MSGID/PARAMID, séquenceur still-rec | `HX400V-LIBOBJ-CATALOGUE.md` |
| B | `libmpr.so` / `libmprctrl.so` / `libInfraScalarMpr.so` / `CautionConfig.so` / `cmnview*.so` / `cmn_*.so` — pipeline DCF/taille/qualité, framework de nœuds de réglage | `HX400V-MEDIA-PIPELINE.md` |
| C | `libsencore.so` / `adjstctl.elf` / `sen.elf` / `bk.elf` / `libbackup.so` / `sdmon.elf` / `scenario.elf` / `orb-server` + les 35 `.so` de `/scenario` — service USB, BKID/backup, dispatch de scénario | `HX400V-SERVICE-DISPATCH.md` |
| D | Les 72 blobs `/sabin` — identification par en-tête/taille/entropie, à l'image de `HX400V-BLOB-BAYER.md` | `HX400V-DSP-BLOBS.md` |
| E | Côté Android : APK `ScalarALauncher.apk` + consorts, `libcameraseq.so`, `libcameraexservice.so`, `libStillPlayHAL.so` — où vit vraiment l'UI de prise de vue, pont Android ↔ n15 | `HX400V-ANDROID-CAMERA.md` |

Chaque rapport suit la discipline déjà en usage dans ce projet : une affirmation est *confirmée* (preuve statique citée : adresse, octets, hash), *inférée* (cohérente mais pas vérifiée), ou *non prouvée* (hypothèse à tester) — jamais présentée comme acquise sans l'étiquette qui convient. Objectif final : assez de détail (structures de données, tables de constantes, graphes d'appel, formats de message) pour qu'une réimplémentation ou une émulation partielle devienne possible sans deviner.
