# DSC-HX400V — RAW : le chemin de capture, cartographié, et la seule variable jamais testée

> **Testé le 6 déc. 2026 : ça marche.** La Voie 2 (§5, `filetype = 02` dans le backup) a produit des
> `.ARW` ; la Voie 1 (patch du menu) n'a rien changé (liste du menu probablement construite une seule
> fois). L'avis du §6 (« probabilité faible ») est contredit, et sa première affirmation est fausse
> (voir le correctif au §6). Voir `HX400V-RAW-OBTENU.md`.

Rédigé le 5 déc. 2026. Reprise de la piste RAW (déclarée « abandonnée, pas réfutée » dans
`COMPTE-RENDU-ET-PLAN.md` §3), demandée explicitement : **creuser le RAW**. Analyse statique,
caméra déconnectée. Binaire : `libObj.so` (20 Mio, stripped, `.text`/`​.rodata` VA = offset fichier).
Méthode nouvelle de cette passe : un **scanner déterministe de l'idiome Thumb PIC**
`ldr rN,[pc] ; add rN,pc` (script `scan_refs.py`), qui résout les références aux chaînes de
`.rodata` que `rizin aar` et Ghidra ne résolvaient pas sur ce blob. Puis désassemblage Thumb ciblé.

Étiquettes : **[établi]** (adresse/octets/désassemblage cités) · **[inféré]** · **[avis]**.

---

## 0. La thèse de cette passe

**[avis, étayé §2-§4] Les trois essais RAW précédents ont tous visé une pièce en aval ; aucun n'a
jamais fait émettre « type de fichier = RAW » par le chemin de commande normal du boîtier.** C'est la
même erreur de couche que celle corrigée pour EXFINE (`HX400V-EXFINE-GRISE-OU-ABSENT.md`) : on
patchait le grisage d'une entrée qui n'existait pas. Ici, on a forcé la *gate de développement*
(`IsStillRawDevelopmentSupport`, qui concerne la relecture d'un RAW, pas la capture) et rempli la
*table de taille* (`CalcStillData_RAW`), pendant que le déclencheur continuait d'envoyer « JPEG ».

Résultat de la cartographie : **le chemin logiciel RAW est intact de bout en bout — demande,
capture, notification, nommage `.ARW` — et n'est ni un stub ni un refus explicite.** La seule chose
jamais faite reste d'émettre `filetype = 2 (RAW)` par le vrai chemin de commande et de regarder ce
que le still-rec + DSP produisent. Et le verrou qui empêche de l'émettre est **le même** que pour
EXFINE : la liste Qualité Type02 (backup `0x01070316 = 0x11`) ne contient pas d'entrée RAW.

---

## 1. Rappel : RAW est une *entrée du menu Qualité*, pas un menu séparé

Dans le modèle complet (liste Default, cf. `HX400V-EXFINE-GRISE-OU-ABSENT.md`), les cinq entrées du
menu Qualité sont RAW, RAW+JPEG, Extra fine, Fine, Standard. Le HX400V utilise **Type02 = {Fine,
Standard}** → ni RAW ni Extra fine. Il n'existe **pas** de second menu « type de fichier » à
débloquer : la gate RAW de l'UI *est* le sélecteur de liste. La table `setValue`
(`HX400V-EXFINE-FAISABILITE.md` §1.2) le confirme :

| Entrée menu | Type fichier (`0x150`) | Qualité (`0x14f`) |
|---|---|---|
| 0 | 1 (JPEG+RAW) | 1 |
| 1 | 2 (RAW) | 1 |

Sélectionner l'entrée « RAW » (valeur 1) fait écrire **type = 2** au backup `0x0107…` et émettre la
commande modèle `@M00B` — le vrai chemin, jamais exercé jusqu'ici faute d'entrée dans le menu.

---

## 2. Le chemin de capture, du déclencheur au fichier **[établi]**

Adresses `libObj.so`, trouvées par `scan_refs.py` (références PIC aux chaînes de log), puis
désassemblées en Thumb brut (`rizin pd`, sans analyse globale) :

| Étape | Fonction / point | Adresse | Ce qu'on voit |
|---|---|---|---|
| Départ capture | `pvt_ExeStillCaptureStartCmd` | `0x65b8d0` (log `0xefbb1c`) | `push {r4-r7,lr}` ; `r5 = arg2` (mode de capture) ; switch `cbz r5` / `cmp r5,2 ; bne` (3 cas) ; chaque cas forge une commande modèle `0x9836` (sous-id `0x31e`/`0x3fa`/`0x31d`) ; **le mode `r5` est retransmis tel quel** dans la commande finale `0x424`/`0x3100`/`0x750a` (`str r5,[sp,8]`). Pas de décision JPEG/RAW ici : le mode est transmis au still-rec. |
| Notifications still-rec | traceur GetInfo `[M_SCALAR_STLRECPATCH]` (**correctif 6 déc. : c'est `pvt_Debug_TestCmdGetInfo`, vidage de commande de test, prologue `0x640070` — ne se déclenche pas à la capture, cf. `HX400V-TRACE-STILLREC.md`**) | `0x640080` | `tbb [pc,r3]` à **8 cas** ; journalise les champs de chaque réponse still-rec. **`INFO_NOTIFY_RAW_CAPTURE`** (`0x6401f2`, lit champs struct `+0xac`/`+0xb0`) et **`INFO_NOTIFY_JPEG_FILE`** (`0x640228`, `+0xb4`/`+0xb8`) sont **deux types de réponse de première classe, distincts**, avec leurs propres champs. `INFO_RET_SET_RAW_CAPTURE` (`0x6400fe`) existe aussi. |
| Séquence RAW | `SequenceSequenceRawCaptureEvt` | corps ~`0x368exx` (log « Begin seqId » `0x368eea`) | séquence HAPI réelle : logs `Begin seqId` / `Response ticket` / `SeqFin` — pas un stub. Émet `HapiLib::REQ_SEQUENCE_RAW_CAPTURE` (template `SequenceHapiCmdBase<257,4353>`). `convertParameter` gère un paramètre `detectionOff`. |
| Nommage fichier | DCF `.ARW`/MIME `arw`/`sr2`/`srf`, `rawMainCFAPattern` | rodata | présents (cf. `RAW-SECOND-PASSAGE.md`). |

**Conclusion §2 [établi] :** côté ARM (libObj ↔ interface still-rec), la capture RAW est **câblée
entièrement** : un type de notification dédié, une séquence HAPI dédiée qui s'exécute et trace, un
nommage DCF `.ARW`. Rien n'est un `return 0` ni un stub. C'est structurellement **plus favorable que
ce que le RAW avait jamais montré** — exactement comme pour EXFINE, aucun refus « en dur » sur le
chemin.

---

## 3. Ce qui n'est PAS la voie fichier **[établi]**

Le scénario `/scenario/CAMERA_SCN_EXTERNAL_RAW_RECORD.so` manipule `Camera::RAW_EXTERNAL_OUTPUT`
(fonctions `cam_scn_raw_output_on/off`, `cam_scn_raw_device_acquire/release`, message `0xdc0000`).
C'est une **sortie RAW vers un appareil externe** (type flux HDMI/SDI pour enregistreur externe),
**pas** une écriture `.ARW` sur la carte. À ne pas confondre avec la capture RAW→fichier du §2.
Sans valeur pour l'objectif « un fichier RAW sur la carte ».

---

## 4. La piste « commande usine » reste bouchée **[établi]**

`HX400V-TRANSACTIONSTART.md` l'a montré : `C_RAWDATA_CAP` (id 78 de la table des 234 commandes
`C_*/G_*/A_*/S_*` de `libsencore.so`) n'est atteignable que si on trouve la fonction de dispatch de
cette table — **introuvable** (zéro référence directe, même après analyse Ghidra complète ;
`TransactionStart`/`DoExecute` gèrent un espace voisin mais distinct). Piste à plus fort coût, sans
garantie. Non ré-ouverte dans cette passe.

---

## 5. La seule variable jamais testée, et comment la tester

Toutes les pièces en aval ont été testées isolément et ont échoué (gate dev forcée, tailles
remplies). **Ce qui n'a jamais été fait : émettre `filetype = 2` par le chemin de commande, puis
déclencher.** Deux façons :

**Voie 1 — par le menu (fidèle).** Poser le patch liste trouvé pour EXFINE :
`CautionConfig.so` offset `0x108cb0 : 1e → 00` dans `im.elf` (force la liste Default). RAW, RAW+JPEG
**et** Extra fine apparaissent alors au menu Qualité. Sélectionner **RAW** → `setValue(1)` écrit
type = 2 et émet `@M00B` — le vrai chemin. Puis photo.

**Voie 2 — par le backup (direct).** L'octet de type de fichier courant `0x01070013` vaut `0x00`
(JPEG) et est **inscriptible** (attr `0x60`). `bk w 1070013 02 ; bk s 0` met « RAW » sans le menu.
**[inféré]** À confirmer que la capture relit cet octet (le chemin « taille == 4 / Default Format »
le relit, cf. `HX400V-RAW-COMMENT-FAIRE.md` §2 ; le chemin normal passe plutôt par `@M00B`). Voie 1
est plus fidèle ; Voie 2 est un test de repli.

**Lecture du résultat :**
- Un `.ARW` (ou un second fichier, ou `INFO_NOTIFY_RAW_CAPTURE` tracé) ⇒ **RAW prouvé possible**.
- Toujours un `.JPG` seul ⇒ cette fois c'est informatif : filetype = 2 **a** été émis (à vérifier par
  `bk r 1070013` = `02` et par la trace still-rec), donc le refus est **dans le still-rec / DSP**,
  pas dans l'UI ni dans la gate de développement. Ce serait le premier test qui localise le verrou
  *au bon étage*.
- Plantage de `im.elf` ⇒ redémarrage, tout effacé ; noter le point exact.

---

## 6. Le plafond matériel, honnêtement **[avis]**

- ~~Aucun compact/bridge Sony 1/2,3" (série HX comprise) n'a jamais livré de RAW-fichier.~~
  **Faux (correctif du 6 déc. 2026)** : le Cyber-shot HX99 (2018, capteur 1/2,3") enregistre le RAW au
  format ARW 2.3. Le HX400V, lui, n'a jamais été vendu avec le RAW. Le code RAW
  est du code de plateforme **partagé** avec les RX/α ; sa présence ne prouve pas que le still-rec +
  la config DSP de *ce* capteur savent produire un `.ARW`.
- Même si l'on interceptait le tampon avant l'encodeur (piste jamais faite), on obtiendrait du **YC
  déjà débayerisé** (sorti du DSP), pas du Bayer brut : ce ne serait pas un vrai RAW. Le Bayer vit
  dans le pipeline DSP, possiblement jamais exposé à la mémoire accessible par l'ARM.
- **[avis]** Probabilité qu'un `.ARW` sorte : faible. Mais pour la première fois la **variable
  décisive est isolée** (émettre filetype = 2 par le vrai chemin), et son test est bon marché et
  réversible (Voie 1, patch RAM d'un octet). Ça vaut le test avant de clore définitivement la piste.

---

## 7. Adresses pour reprendre

| Quoi | Fichier | Adresse |
|---|---|---|
| `pvt_ExeStillCaptureStartCmd` (départ capture, switch mode `r5`) | `libObj.so` | `0x65b8d0` |
| Traceur GetInfo still-rec (`tbb` 8 cas) | `libObj.so` | `0x640080` ; RAW notify `0x6401f2`, JPEG file `0x640228`, SET_RAW ret `0x6400fe` |
| Séquence RAW (`SequenceSequenceRawCaptureEvt`, logs Begin/SeqFin) | `libObj.so` | ~`0x368exx` (log `0x368eea`) |
| Patch liste (expose RAW au menu) | `CautionConfig.so` dans `im.elf` | `0x108cb0 : 1e → 00` |
| Octet type de fichier (inscriptible) | backup | `0x01070013` = `0x00`, attr `0x60`, off `0x93c14` |
| Sélecteur de liste (READ_ONLY) | backup | `0x01070316` = `0x11` |
| Gate développement (déjà testée, hors capture) | `libmprctrl.so` | `0x12898` ; EEPROM `0x003c03b4` = `00` |

Scanner de références PIC : `labo/outils/scan_refs.py` (idiome `ldr rN,[pc] ; add rN,pc`, VA = offset
pour `libObj.so`). Outil réutilisable pour tout le reste de `libObj.so` : passer le `.so` en argument,
éditer la liste `targets` avec les VA de chaînes (`strings -t x`) à localiser.
