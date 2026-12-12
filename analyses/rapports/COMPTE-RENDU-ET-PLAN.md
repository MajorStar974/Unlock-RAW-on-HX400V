# DSC-HX400V — compte rendu complet et plan de ce qui est possible

> **Mise à jour du 6 déc. 2026 : le RAW est obtenu.** Écrire le backup `0x01070013` à `02` fait
> produire `.ARW` + `.JPG` à chaque déclenchement. La ligne « RAW natif : abandonné » ci-dessous est
> donc dépassée. Voir `HX400V-RAW-OBTENU.md`.

Rédigé le 20 nov. 2026 après relecture de tous les rapports de `labo/output/` et de `decomp/`, relance des 26 tests Rust (tous verts) et vérification de l'état du dépôt. La caméra n'était **pas joignable** (ping 100 % de perte, rien en USB) : tout ce qui suit est de l'analyse statique, sauf les essais RAW du 15-17 nov. qui, eux, ont été faits en direct sur le boîtier.

Usage personnel. Ne pas redistribuer firmware, clés ni `Backup.bin`.

Étiquettes de confiance utilisées partout : **[établi]** (adresse, octets ou test cités), **[inféré]** (cohérent mais pas vérifié), **[non prouvé]** (hypothèse), **[avis]** (mon jugement, pas un résultat).

---

## 0. En une page

| Question | Réponse courte |
|---|---|
| Peut-on recréer le firmware de zéro et le flasher ? | **Non.** Les mises à jour sont signées par Sony (RSA-2048), on n'a pas la clé privée et on ne peut pas la déduire. Le noyau, les pilotes et les 72 microcodes DSP ne sont pas recompilables. |
| Peut-on faire tourner notre code sur la caméra ? | **Oui, déjà fait.** Jailbreak par application (OpenMemories: Tweak) : shell root par telnet/adb, lecture **et écriture** de la mémoire des processus en direct. |
| RAW natif ? | **Abandonné, pas réfuté.** Trois essais en direct (octet de gate, tailles RAW écrites, gate forcée en RAM) : toujours des `.JPG`. Aucune voie restante n'est bon marché. |
| JPEG « Extra fine » (meilleur que Fine) ? | **Ni prouvé ni réfuté.** Aucun verrou « en dur » trouvé sur toute la chaîne, mais jamais testé en direct. Un fait nouveau pèse contre : la doc officielle Sony du HX400V ne liste que Fine et Standard (§5.1). |
| Qu'est-ce qui a été construit ? | 15 rapports dans `labo/output/` (+ les passages RAW dans `decomp/`), 4 crates Rust (26 tests), 9 outils, un protocole de test en 9 étapes. |
| Prochaine étape qui débloque tout ? | Une session avec la caméra joignable, **en lecture seule** : voir si Extra fine est grisée ou absente (§7, phase B). |

Gain réaliste de la piste EXFINE, même si tout marche : un JPEG **moins compressé**, pas plus d'information capteur. Ce n'est pas un RAW.

---

## 1. Ce qu'est ce boîtier (architecture)

**[établi]** Un seul SoC Sony (CXD90014, famille BIONZ X) fait tourner **deux systèmes en parallèle** :

| | n15 | n16 |
|---|---|---|
| Système | Linux 3.0.27 | Android 2.4 (Gingerbread) |
| Rôle | Prise de vue, DSP, menus natifs, service USB, mise à jour | Applications, installeur d'apps, pile Wi-Fi « Smart Remote » |
| Process clé | `im.elf` (PID 144, 161 threads) | `com.sony.scalar.*` |
| Libs importantes | `libObj.so` (20 Mio, façade caméra), `libmpr.so`, `libmprctrl.so` (tailles, formats), `CautionConfig.so` (listes de menus), `cmn_view_processDataMgr.so` (logique du menu qualité) | `SmartRemote.apk`, `libcameraseq.so` |

Autour : 72 **microcodes DSP** (`/sabin`, enveloppe commune `0x91130aaa`, jeu d'instructions non documenté) qui font réellement le traitement d'image (encodeur JPEG, réduction de bruit, visages…), et 35 **scénarios** (`/scenario`, un `.so` par action de haut niveau).

**La carte mémoire de réglages, `Backup.bin`.** Le boîtier garde ses paramètres dans un magasin clé→valeur : chaque entrée a un identifiant `BKID_*` de 32 bits (ex. `0x00050014`). Lisible/écrivable en mode service (`bk r`, `bk w`, `bk s 0`). Beaucoup de décisions du firmware viennent de là : tailles de fichier cibles, drapeaux de fonctions.

**Pourquoi un jailbreak suffit à tout tester** : sur ce noyau, `/proc/<pid>/mem` est inscriptible en root sans autre précaution. On peut donc modifier une instruction d'un programme *en cours d'exécution*, sans toucher à la NAND. Un redémarrage efface tout. C'est la méthode de tous les essais en direct.

---

## 2. Comment une photo devient un fichier (chaîne simplifiée)

```
Menu « Qualité » (écran ou menu Fn)
   │  la valeur choisie (0..4) est convertie en deux paramètres :
   │      type de fichier (0x150) + qualité (0x14f)
   ▼
CmnViewProcessDataElementCustomImageQuality::setValue      (cmn_view_processDataMgr.so)
   │  écrit dans Backup (famille 0x0107xxxx) + envoie une commande modèle « @M00B »
   ▼
pvt_SetStillFormatCmd  → traducteur de qualité 0/1/2 → STD/FINE/EXFINE    (libObj.so)
   ▼
still-rec (im.elf) ──► DSP : encodeur JPEG (sa_jpeg_enc_1unit.bin) ──► fichier .JPG sur la carte
   ▲
   └── en parallèle : libmprctrl calcule des « budgets » de taille de fichier
       (CalcStillData_JPG, lit les BKID_IMAGING_DATSZ_*) : sert au compteur de vues
       et, peut-être, à l'allocation du tampon de capture
```

Valeurs du menu (**[établi]**, `setValue` décompilée en entier) :

| Menu | Type | Qualité | Nom |
|---|---|---|---|
| 0 | JPEG+RAW | Fine | RAW+JPEG |
| 1 | RAW | Fine | RAW |
| **2** | **JPEG** | **Extra fine** | **Extra fine** |
| 3 | JPEG | Fine | Fine |
| 4 | JPEG | Standard | Standard |

Le firmware **prévoit** donc l'Extra fine partout : log `[Quality]:0(STD)/1(FINE)/2(EXFINE)` (13 occurrences), table de 20 combinaisons de budgets avec une ligne EXFINE pour chaque, valeur de menu dédiée. C'est du code commun à plusieurs modèles Sony ; ça ne dit pas que ce modèle l'active.

---

## 3. Piste RAW — ce qui a été fait, et pourquoi on s'arrête

**Essais en direct sur le boîtier (15-17 nov.), tous négatifs [établi] :**

| Essai | Effet attendu | Résultat |
|---|---|---|
| Octet backup de la gate « développement RAW » `0x003c03b4` : `00` → `01` | débloquer le RAW | `DSC05142.JPG`, JPEG 4,9 Mo |
| Tailles de charge utile RAW (`0x50088`, `0x501bc`) écrites à l'entier 39 366 (`c6 99 00 00` ; `<< 10` → 40 310 784 octets) | un conteneur RAW non nul | `DSC05143.JPG`, JPEG |
| `IsStillRawDevelopmentSupport` forcée à « vrai » **en RAM** (`movs r0,#1 ; bx lr`, 4 octets) | contourner même une relecture du backup | `DSC05182` à `DSC05187` : que des JPEG, `im.elf` stable |

**Ce que ça dit** : le *développement* RAW (relecture) et le *budget* de taille ne sont pas le déclencheur. Le déclencheur envoie toujours « type JPEG ». Le traducteur de type de fichier accepte pourtant `2` (le 6 décembre, cette valeur a donné du RAW+JPEG, pas du RAW seul : le libellé « RAW » de ce paragraphe suivait la chaîne de `libmprctrl.so`) et le firmware sait nommer `.ARW` (6 renvois au suffixe dans `libmpr.so`) : le **code existe en partie**, mais aucun chemin n'a été trouvé qui l'active.

**Ce qui a été éliminé ou retiré** (voir §10) : le blob `sa_camdsp_bayer.bin` n'a aucun marqueur Bayer ; `pvt_ActionSetInitLiro` n'a aucun appelant direct ; `C_RAWDATA_CAP` est une entrée de table, pas une commande utilisable ; la table de 234 commandes usine n'est référencée par aucun code trouvé.

**Verdict honnête : abandonnée par décision, pas par preuve d'impossibilité [avis].** Ce qui la rouvrirait : trouver le vrai dispatch des commandes usine `C_*` (`libsencore.so`, voir `HX400V-TRANSACTIONSTART.md` §5 pour les 3 pistes), ou décoder la classe `ExecCmd_IMG_RawDevelop`, ou intercepter le tampon avant l'encodeur. Chacune est un gros chantier sans garantie, et le matériel est un compact 1/2,3" qui ne propose pas de RAW officiellement.

---

## 4. Piste EXFINE — l'état exact des preuves

### 4.1 Les six points de contrôle examinés

| # | Point | Verrou « en dur » ? | Preuve |
|---|---|---|---|
| 1 | Traducteur de qualité (`libObj.so` `0x65527c`) | **Non** : 0, 1, 2 traités à l'identique | désassemblage complet |
| 2 | Appelant du traducteur (`0x678a8a`) | **Non** : applique sans condition | désassemblage |
| 3 | `setValue(2)` (`0x65f1c`) | **Non** : écrit réellement type+qualité, envoie `@M00B` | décompilation complète |
| 4 | `CreateStillData` : drapeau « format disponible » | **Non** : posé à 1 sans tester les tailles | décompilation |
| 5 | Menu : `isValueGrayedOut` → `isInhOn(0x9a)` | **Verrou mou** : dépend de la réponse du modèle `@M096` | désassemblage brut, vérifié 2× |
| 6 | Budget de taille (`BKID_..._EXFINE_TGT/MAX`) | **Donnée vide** : 0 sur les 20 combinaisons | backups 2.00 et 2.10 |

Contraste avec le RAW : le RAW avait une fonction qui dit explicitement « non ». Pour EXFINE, **aucune fonction équivalente** n'existe. Mais le RAW a aussi montré que « aucun refus explicite » ne garantit rien.

### 4.2 Le mécanisme d'inhibit, résolu de bout en bout (nouveau cette semaine)

Le menu demande « cette entrée est-elle inhibée ? » en posant la question `@M096` avec un code (`0x98` à `0x9e`). La réponse est calculée par une **matrice** :

```
isInhOn(code) → @M096 → ModelInhWrapper (libObj.so) → MWF::InhInfo → DefInh::sm_refTbl (libSysDef.so)
```

- La matrice a **1282 « features »** (fonctions de l'appareil) × **103 mots de 32 bits** (3288 « factors », c'est-à-dire des causes possibles d'inhibition : Wi-Fi actif, mode avion, USB branché, mode de prise de vue…).
- Une feature est inhibée **dès qu'un seul de ses factors est actif** (ET bit à bit puis OU).

Ce que contiennent les lignes qualité **[établi, lu dans le fichier, comparé par test Rust]** :

| Feature | Menu | Nombre de factors |
|---|---|---|
| `0x98` | Standard | 45 |
| `0x99` | Fine | 86 |
| `0x9a` | **Extra fine** | **146** = Fine ∪ Standard ∪ **15 factors propres** |
| `0x9c` | commun aux 3 JPEG | **0** (jamais inhibé par la matrice) |
| `0x9d` / `0x9e` | RAW+JPEG / RAW | 224 / 222 |

Conséquence logique : si Fine et Standard sont sélectionnables, **la seule cause de grisage statique possible d'Extra fine est l'un de ces 15 factors** (`1538, 1539, 1671, 1868, 1875, 3034, 3035, 3074-3081`). Wi-Fi, avion et USB n'en font pas partie. **Lequel est actif sur ce boîtier : inconnu.** Ils sont utilisés par 115 à 177 autres features chacun : ce sont des états généraux, pas un drapeau « Extra fine non supporté ».

### 4.3 Le patch minimal et son sens

Un seul octet en RAM, `cmn_view_processDataMgr.so` fichier `0x65eca` : `9a 22` → `9c 22` (`movs r2,#0x9a` → `#0x9c`). Le second test du cas Extra fine interroge alors le code commun `0x9c` (libre) au lieu de `0x9a`. Ne dégrise que Extra fine (pas RAW), couvre menu principal **et** menu Fn, s'efface au redémarrage. Outil : `labo/outils/exfine_live_test.py`.

**Limite essentielle : ce patch n'agit que sur le grisage.** Voir §5.1.

---

## 5. Les trois grandes inconnues, en clair

### 5.1 « Grisée » ou « absente » ? (la plus importante)

La doc officielle du HX400V ne propose que **Fine** (par défaut) et **Standard** ([Sony Help Guide HX400/HX400V](https://helpguide.sony.net/gbmig/45306861/v1/en/contents/TP0000518339.html) ; les pages d'autres modèles Sony citent « Extra fine », pas celle-ci).

**[avis]** Ça rend plausible que l'entrée soit **absente de la liste**, pas simplement grisée. Dans ce cas :
- `isValueGrayedOut(2)` n'est peut-être jamais appelée pour Extra fine, et le patch d'un octet **ne changerait rien visible** ;
- la décision serait prise une couche plus haut : `CautionConfig.so` (nombre d'entrées de la liste : `getCountAll` / `getCountSelectable` / `isItemSelectable`) et `ModelCautionConfig.so` (table de 280 factors **par modèle**) ;
- `HX400V-ARCHITECTURE.md` §6 note déjà un objet `cmnViewSettingNodeRootStlImageQuality` (40 octets, `CautionConfig.so`, `.bss` `0x1c9f54`) dont le « nombre d'entrées » vaut peut-être 2 au lieu de 3. **Jamais lu en direct.**

Le test qui tranche coûte une minute et ne touche à rien : regarder l'écran (étape 3 du protocole), puis lire ces 40 octets.

### 5.2 Le budget à 0 bloque-t-il la prise ?

`EXFINE_TGT` et `EXFINE_MAX` valent 0 partout. `CalcStillData_JPG` renvoie alors `(0, 0)`. Le drapeau « disponible » est posé quand même (§4.1 #4), donc ce n'est pas un refus à cet endroit. **Mais** le RAW avait exactement le même profil (drapeau inconditionnel, tailles nulles) et n'a jamais produit de fichier : un consommateur ultérieur non localisé pourrait refuser `(0, 0)`. Un seul test en direct répond : une photo en Extra fine avec les budgets à 0.

Si ça échoue, hypothèse de repli (de ma part, **pas une valeur Sony**) : `TGT` = `FINE_MAX`, `MAX` = 1,25 × `FINE_MAX` (ex. L 3:2 : 9724 → 12155 Kio), écrits avec `bk w` puis `bk s 0` (**écriture persistante**, sauvegarde obligatoire avant).

### 5.3 L'encodeur honore-t-il la qualité 2 ?

Même si le menu, la commande et le budget passent, c'est le **microcode DSP** `sa_jpeg_enc_1unit.bin` (22 404 octets, opaque) qui quantifie. Les tables de quantification standard (Annex K) ne sont pas dans ce blob ni dans `libObj`/`libmprctrl` : elles sont construites ailleurs, **non localisées**. Il est possible que la valeur 2 soit acceptée partout puis ramenée à Fine par l'encodeur. Seule une photo le dit : comparer les **tables DQT** (marqueur `FFDB`) à celles d'un Fine du même cadrage.

Critère à fixer **avant** de tester : EXFINE est « prouvé possible » si la photo a des DQT différentes de Fine **ou** un fichier nettement plus gros à cadrage identique, ET si `bk r` montre que la qualité 2 a bien été écrite. Fichier identique à Fine = « réfuté sur ce boîtier ».

---

## 6. Ce qui est possible, ce qui ne l'est pas

### 6.1 Impossible (raisons, pas opinions)

| Idée | Pourquoi non |
|---|---|
| Flasher un firmware recréé de zéro | Signature RSA-2048 vérifiée par le chemin de mise à jour. Clé privée absente et non déductible. Une fausse signature n'existe pas sans cette clé. |
| Tout recompiler en Rust | Le noyau Linux, les pilotes capteur/ISP et les 72 microcodes DSP sont des binaires Sony opaques, pas du code applicatif. Un userspace parfait tournerait quand même sous leur noyau. |
| « Remplacer le firmware en RAM au démarrage » | Le jailbreak actuel s'exécute **après** le démarrage, en userspace. Intervenir avant la vérification de signature exigerait une faille dans la chaîne de boot (ROM/loader). Elle **n'a pas été analysée** dans ce projet (la crypto est close) : ni démontrée possible, ni démontrée impossible, mais aucun indice qu'elle existe. |

### 6.2 Possible et déjà fait

- Exécuter du code root sur la caméra, lire/écrire la mémoire de `im.elf` en direct, lire/écrire `Backup.bin`.
- Cartographier le firmware : 15 rapports, ~240 Ko de documentation dans `labo/output/`, registre de 378 modèles (`HX400V-MODEL-REGISTRE.tsv`), table complète des budgets JPEG, matrice d'inhibits.

### 6.3 Possible, à faire (par ordre de rapport valeur/coût)

| Action | Coût | Ce qu'on apprend |
|---|---|---|
| Regarder le menu Qualité sans rien changer | 1 min, risque nul | grisée ou absente (§5.1) |
| Lire les 40 octets de `cmnViewSettingNodeRoot…` | 5 min, lecture | si la liste compte 2 ou 3 entrées |
| Chercher statiquement qui construit la liste (`CautionConfig.so`, `ModelCautionConfig.so`) | quelques heures, sans caméra | où est vraiment la décision |
| Patch RAM d'un octet + photo + DQT | 30 min, réversible au redémarrage | réponses à §5.2 et §5.3 |
| Écrire les budgets (`bk w`) | persistant, sauvegarde d'abord | seulement si la photo échoue à budget 0 |
| Interroger l'API Wi-Fi (`orb-server` côté n15, `SmartRemote` côté n16) pour les qualités supportées | à explorer | ce que le modèle **annonce** (`getSupportedStillQuality`) ; **[non prouvé]** que la méthode existe sur ce modèle ; jamais testé |
| Post-traitement externe (TIFF 16 bits sans ré-encoder, pas de seconde compression) | faible | pas de bits en plus, mais pas de perte ajoutée |

---

## 7. Plan en phases, avec arbre de décision

### Phase A — sans caméra (faisable maintenant)

1. **A1 — qui construit la liste Qualité ?** `CautionConfig.so` / `ModelCautionConfig.so` : `getCountAll`, `getCountSelectable`, `isItemSelectable`, nœuds `StlImageQualityRAW_JPEG`/`ExtraFine`/`Fine`/`Standard`. *But : prédire « absent » vs « grisé » sans caméra.* Priorité 1 vu §5.1.
2. **A2 — où est le tableau des factors actifs ?** Dans `libMWF.so` (état de `MWF::InhMgr`). *But : pouvoir le lire en direct d'un coup et en déduire lequel des 146 factors de la ligne `0x9a` est actif*, au lieu de remonter les 830 appelants de `ChangeInhFactorStatus`.
3. **A3 — consommateur de `(0, 0)`** : qui lit les tailles stockées par `CreateStillData` (§5.2).
4. **A4 — Rust** : un crate pour la logique de liste/menu (A1) ; un crate pour le format `Backup.bin` ; un petit outil **embarqué** qui remplacerait le script Python+telnet (lire/appliquer/restaurer le patch, dumper les factors) (la chaîne de compilation vers la caméra, `armv7-unknown-linux-musleabi` avec `rust-lld`, fonctionne déjà ; l'outil lui-même n'existe pas encore).

### Phase B — caméra joignable, **lecture seule**

1. Joindre la caméra (IP à revérifier, elle se déconnecte quand l'écran s'éteint), `pmca-console backup --save` en sauvegarde d'abord.
2. Ouvrir le menu Qualité : **noter** Extra fine grisée / absente / présente. Photographier l'écran.
3. `exfine_live_test.py selftest` puis `probe` (lit l'octet live, n'écrit rien).
4. `bk r 50014` (FINE_MAX L 3:2, attendu 9724 = `FC 25 00 00`) pour valider le format de `bk` avant toute écriture.
5. Lire les 40 octets de la liste Qualité, et (si A2 fait) le tableau des factors actifs.

### Phase C — écriture **RAM** réversible (seulement selon l'arbre)

| Constat en phase B | Suite |
|---|---|
| Extra fine **déjà visible et sélectionnable** | Photo directement ; sauter le patch. Aller en phase D si échec. |
| **Grisée** | `patch --yes`, rouvrir le menu, sélectionner, **ne pas photographier**, relire les ID `0x0107…` avec `bk r` avant/après (trace la plus précieuse), puis une photo à budget 0. |
| **Absente** | **Ne pas patcher l'octet** (inutile). Retour phase A1 : patch de la liste (nombre d'entrées / `isItemSelectable`) plutôt que du grisage. |

Puis : comparer taille et DQT à un Fine du même cadrage (`exiftool -v3`).

### Phase D — écriture persistante (dernier recours)

`budget-apply --yes` (valeurs hypothétiques, §5.2), `bk s 0`, photo. `budget-restore --yes` ensuite. Sauvegarde de `Backup.bin` obligatoire avant, restauration vérifiée après.

### Phase E — verdict

| Résultat | Conclusion à écrire |
|---|---|
| DQT ≠ Fine ou fichier nettement plus gros, qualité 2 écrite | **EXFINE prouvé possible** ; documenter les modifications minimales ; envisager de les rendre durables (outil embarqué qui réapplique au démarrage de `im.elf`). |
| Fichier identique à Fine | **Réfuté sur ce boîtier** (l'encodeur ramène à Fine). |
| Échec/refus à l'étape budget 0, puis réussite à budget rempli | Prouvé avec 2 conditions ; documenter les valeurs minimales. |
| Plantage de `im.elf` | Redémarrage = tout effacé ; noter à quel point exact, ça localise le verrou. |

**[avis] Mon estimation, qualitative** : improbable que *un seul octet* suffise (§5.1). Plausible qu'il faille 2 à 3 modifications RAM (liste + budget). Réellement incertain que l'encodeur change quoi que ce soit (§5.3). Le gain, si ça marche, est modeste (fichier moins compressé).

---

## 8. Risques et garde-fous

| Action | Risque | Garde-fou |
|---|---|---|
| Lecture de `/proc/<pid>/mem`, `bk r` | Nul | — |
| Écriture RAM d'un octet | Plantage de `im.elf` → redémarrage | Réversible ; toujours tester d'abord par écriture « no-op », vérifier par relecture ; restaurer avant de clore la session |
| `bk w` / `bk s 0` | **Persistant** ; valeur incohérente possible | Sauvegarde `pmca-console backup --save` avant ; valeurs d'origine notées (0) ; `budget-restore` |
| Flash (`--reflash`) | **Brick** | Jamais fait, jamais proposé |
| Publication | Clés et firmware Sony = ne pas diffuser | `cles-pmca-*`, binaires du firmware exclus du dépôt distant |

---

## 9. Ce qui est construit

**Rapports** (`labo/output/`) : architecture, état des lieux, contradictions, RAW (comment faire / pipeline / bayer), EXFINE (historique + faisabilité), `libObj` (catalogue), média/pipeline, service/dispatch, `TransactionStart`, 72 blobs DSP, côté Android, registre des modèles, liste des 161 ID `BKID_IMAGING_DATSZ`.

**Code Rust** (`firmware-src/`, 26 tests verts, build ARM OK) :

| Crate | Reconstruit | Tests |
|---|---|---|
| `hx400v-stillfmt` | traducteur de qualité, `Exchg_Byte`, calcul de taille JPG/RAW | 6 |
| `hx400v-bkid` | 60 enregistrements de budget + index de 120 entrées (générés depuis le binaire), recherche de ligne de `GetStillDataInfo` | 6 |
| `hx400v-menu` | `setValue`, `isValueGrayedOut`, `isInhOn`, patch d'un octet modélisé | 7 |
| `hx400v-inh` | matrice feature × factors (vraie lib embarquée dans les tests), `ChangeInhFactorStatus`, `ModelInhWrapper` | 7 |

Ces crates sont des **spécifications exécutables** : elles encodent ce qu'on a prouvé et le comparent aux octets réels de la lib. Elles ne changent rien à la caméra par elles-mêmes ; leur valeur est de servir de référence pour comparer avec le comportement réel en direct, puis de base à un outil embarqué.

**Outils** (`labo/outils/`) : Ghidra ciblé (`DecAt.java`), résolution des stubs PLT, références PIC, scan d'appels Thumb, émulation Capstone pour les arguments constants, générateurs de tables Rust, `exfine_live_test.py`.

---

## 10. Erreurs commises et corrigées (pour savoir quoi croire)

| Affirmation retirée ou corrigée | Cause |
|---|---|
| Noms TGT/MAX d'EXFINE inversés | Table lue au pas de 8 octets au lieu de 16, depuis `0x3297c` au lieu de `0x328e8` (décalage de 4 octets mod 16). Corrigé et testé. |
| « Standard ⊂ Fine ⊂ Extra fine » | Faux : Standard et Fine sont **disjoints**. Un test Rust l'a démenti. |
| Pipeline RAW « dormant » | Nuancé : `InitLiro` n'a pas d'appelant direct, mais un getter de l'octet en a. |
| `sa_camdsp_bayer.bin` = moteur Bayer | Seul le nom (entrée ext2) et un magic propre au fichier. Aucun marqueur Bayer. |
| `C_RAWDATA_CAP` comme observable | Entrée de table de `libsencore.so`, pas une commande. |
| `TransactionStart` = dispatch des 234 commandes | Faux : c'est l'arbre de menu d'ajustement usine. |
| Pseudo-code Ghidra d'`isValueGrayedOut` | Fusionnait visuellement des immédiats différents ; refait en assembleur brut. **Règle retenue : toute fonction à branchement multiple se vérifie en désassemblage brut.** |

---

## 11. Glossaire

| Terme | Sens |
|---|---|
| **n15 / n16** | Les deux systèmes du boîtier : Linux (prise de vue) et Android (apps) |
| **`im.elf`** | Le processus de prise de vue et d'interface native sur n15 |
| **BKID** | Identifiant d'une entrée de `Backup.bin` (réglages persistants) |
| **TGT / MAX** | Taille de fichier *cible* / *maximale* d'un format, en Kio |
| **Inhibit / feature / factor** | Une *feature* est une fonction qu'on peut interdire ; un *factor* est une cause d'interdiction ; la matrice dit quels factors interdisent quelle feature |
| **`@M096`** | Requête vers le fournisseur de modèle n° `0x096` (`ModelInhWrapper`) : « cette feature est-elle inhibée ? » |
| **Grisé / absent** | Entrée visible mais non sélectionnable / entrée qui n'est pas dans la liste du tout |
| **DQT** | Tables de quantification d'un JPEG : elles *définissent* le niveau de compression réel |
| **Thumb-2** | Jeu d'instructions ARM 16/32 bits des libs analysées |
| **PLT / GOT** | Mécanique d'appel de fonctions importées dans un ELF ; explique pourquoi certains appelants ne se voient pas en statique |
| **`/proc/<pid>/mem`** | Fichier donnant accès à la mémoire d'un processus ; ici lisible et inscriptible en root |
| **Tweak** | OpenMemories: Tweak 0.11, app installée par PMCA-RE-RELOADED, qui ouvre telnet (23) et adb (5555) |

---

## 12. Où lire quoi

| Pour comprendre… | Lire |
|---|---|
| Le matériel et les accès | `HX400V-ARCHITECTURE.md` |
| Tout sur EXFINE, verdict et protocole | `HX400V-EXFINE-FAISABILITE.md` (§7 = protocole) |
| L'historique EXFINE et la table des budgets | `HX400V-EXFINE.md`, `BKID-IMAGING-DATSZ.txt` |
| Pourquoi le RAW est abandonné | `HX400V-RAW-COMMENT-FAIRE.md`, `decomp/RAW-QUATRIEME-PASSAGE-PATCH-RAM.md` |
| Les points établis / non établis du RAW | `HX400V-ETAT-DES-LIEUX.md`, `HX400V-CONTRADICTIONS.md` |
| Les menus et la liste de qualité | `HX400V-MEDIA-PIPELINE.md` §1 et §4 |
| Le côté Android et l'API Wi-Fi | `HX400V-ANDROID-CAMERA.md`, `HX400V-SERVICE-DISPATCH.md` §6 |
| Les 72 microcodes DSP | `HX400V-DSP-BLOBS.md` |
| Les 378 modèles enregistrés | `HX400V-MODEL-REGISTRE.tsv` |
| Les outils | `labo/outils/LISEZMOI.md` |
| Le code Rust | `firmware-src/README.md` et le README de chaque crate |
