# DSC-HX400V — EXFINE : preuve ou réfutation, synthèse finale

Répond à la demande explicite : prouver ou réfuter, autant que l'analyse statique le permet, la possibilité d'obtenir un JPEG Extra Fine sur ce boîtier. Consolide et vérifie indépendamment les affirmations de `HX400V-EXFINE.md` (dont la relecture de Grok du 18 nov.) avec du désassemblage et de la décompilation refaits dans cette passe, pas une relecture de confiance.

Caméra déconnectée pendant toute cette passe : analyse statique uniquement, rien écrit, rien testé en direct.

---

## 1. Ce qui est confirmé, vérifié deux fois indépendamment

### 1.1 Le menu : mécanisme de grisage, vérifié par désassemblage brut

`CmnViewProcessDataElementCustomImageQuality::isValueGrayedOut` (`cmn_view_processDataMgr.so`, fichier `0x65e80`) contient une table de branchement (`tbb`) à 5 entrées. Lu en assembleur Thumb brut (le pseudo-code Ghidra masquait la différence entre les cas — voir note méthodologique §4) :

| Valeur menu | Code(s) testé(s), dans l'ordre | Immédiat r2 au moment de l'appel |
|---|---|---|
| 0 (RAW+JPEG) | `0x9d` seul | `movs r2, 0x9d` |
| 1 (RAW) | `0x9e` seul | `movs r2, 0x9e` |
| 2 (**Extra fine**) | `0x9c`, puis si clair `0x9a` | `movs r2, 0x9c` puis `movs r2, 0x9a` |
| 3 (Fine) | `0x9c`, puis si clair `0x99` | `movs r2, 0x9c` puis `movs r2, 0x99` |
| 4 (Standard) | `0x9c`, puis si clair `0x98` | `movs r2, 0x9c` puis `movs r2, 0x98` |

Chaque appel : `blx 0x4d7a0`, résolu par relocation PLT vers `WrapperSettingUtil::isInhOn(ViewBaseProduct*, unsigned int)` — la surcharge à **un seul code explicite** (confirmé : il existe une seconde surcharge à deux codes dans `wrapperSettingUtil.so` à un autre offset, non utilisée ici — à ne pas confondre, erreur que j'ai failli faire dans cette passe avant de revérifier le registre r1/r2 en brut).

`isInhOn` (`wrapperSettingUtil.so`, fichier `0x2f9c`), décompilée :

```c
bool WrapperSettingUtil::isInhOn(ViewBaseProduct *vp, uint code) {
  ParamList::add(in, 0x101, PrmNumber(code));
  ParamList::add(in, 0x102, PrmNumber(200));
  ok = viewManagerIf::getModelInfo("@M096", 1, out, in);
  if (!ok || !(p = PrmNumber::GET(out, 0x103))) return true;  // échec -> inhibé
  return PrmNumber::getNumber(p) == 200;
}
```

**Confirmé, deux fois** : `0x9c` est partagé par les trois qualités JPEG (donc déjà faux sur ce boîtier, puisque Fine et Standard s'affichent) ; `0x9a` est le code propre à Extra fine. Si la requête modèle `"@M096"` répond autre chose que `200` pour le code `0x9a`, l'entrée n'est pas grisée.

### 1.2 `setValue(2)` : chemin réel, pas un stub

`CmnViewProcessDataElementCustomImageQuality::setValue` (`0x65f1c`), décompilée en entier dans cette passe. Table confirmée :

| Valeur menu | Type (`0x150`) | Qualité (`0x14f`) |
|---|---|---|
| 0 | 1 (JPEG+RAW) | 1 (Fine) |
| 1 | 2 (RAW) | 1 (Fine) |
| **2** | **0 (JPEG)** | **2 (Extra fine)** |
| 3 | 0 (JPEG) | 1 (Fine) |
| 4 | 0 (JPEG) | 0 (Standard) |

`setValue(2)` écrit réellement dans le backup : selon `WrapperSettingUtil::isMR()`, soit `0x1070aa9`/`0x1070aaa`, soit `0x10708fd`/`0x1070832`/`0x1070ab1`/`0x1070ab2` — tous dans le sous-système `0x0107`, le même que `0x01070013` déjà documenté dans `HX400V-CONTRADICTIONS.md`. Puis envoie `CmnViewModelIfWrapper::requestModelExecute` vers `"@M00B"` (deux appels, commandes `0xf` et `99`). **Ce n'est pas une variable locale à l'UI : c'est une écriture réelle plus une commande modèle réelle.**

### 1.3 Le traducteur et son appelant (déjà établi, revérifié, inchangé)

`libObj.so` `0x65527c` accepte 0/1/2 sans distinction ; l'appelant `0x678a8a` applique sans condition supplémentaire. Rien de nouveau ici, cité pour la cohérence de la synthèse.

### 1.4 Le budget de taille (déjà établi par trois sources, revérifié une quatrième fois cette passe)

`EXFINE_TGT` (`0x00050013`) et `EXFINE_MAX` (`0x00050012`) valent `0` sur les 20 combinaisons, confirmé sur `Backup-2.json` et `Backup-210.json`. `CalcStillData_JPG` renvoie donc `(0, 0)` pour Extra fine, quelle que soit la taille/le ratio demandés.

---

## 2. Nouveau dans cette passe : le drapeau de disponibilité ne dépend pas de la taille

`MprCtrlStillMgr::CreateStillData` (`libmprctrl.so`, fichier `0x177c4`), redécompilée en entier. Trois boucles de 60 itérations chacune (JPEG, JPEG APSC, RAW), même structure :

```c
CalcStillData_JPG(this, idTgt, idMax, ..., local_2c, &local_30);
(&DAT_0004cc34)[iVar13 * 2] = 1;          // drapeau "format disponible" -- INCONDITIONNEL
puVar3 = operator_new__(8);
*puVar3 = local_2c[0];                     // taille cible, peut être 0
puVar3[1] = local_30;                      // taille max, peut être 0
```

**Confirmé** : le drapeau de disponibilité est écrit à `1` (JPEG) ou `2` (RAW, boucle suivante) **sans jamais tester si les tailles calculées sont nulles**. Les tailles `(0, 0)` sont stockées comme simples données, pas comme condition de blocage à cet endroit précis.

**Ce que ça ne prouve PAS** : que la prise de vue va réussir. La boucle RAW a exactement le même motif (`*(undefined4 *)(&DAT_0004ce14 + iVar15) = 2;`, inconditionnel) — et le RAW, avec cette même signature structurelle, a déjà échoué deux fois en direct sur l'appareil réel (gate forcée en RAM, puis écriture des tailles le 15 novembre : `DSC05143.JPG` est resté un JPEG dans les deux cas). Donc un drapeau "disponible" posé sans condition ne garantit rien : le blocage éventuel, s'il existe, est ailleurs — dans une fonction qui lit `puVar3[0]`/`puVar3[1]` plus tard et qui, elle, pourrait refuser un couple `(0, 0)`. Cette fonction n'a pas été trouvée, ni pour le RAW ni pour EXFINE.

Les consommateurs connus de cette paire de tailles (`MprCtrl::GetStillDataInfo`, `UtilStillSize::GetStillTargetFileSize`/`GetStillTargetSize`) sont importés par `libInfraScalarMpr.so` (pont Android) et `libInfraCacheMgr.so` (cache) — cohérent avec un usage « compteur de vues restantes / estimation taille affichée », pas avec un chemin de capture. Mais ce n'est pas démontré négativement : aucune preuve que ce soit *uniquement* ça non plus.

---

## 3. Verdict

**Ni prouvé, ni réfuté par l'analyse statique.** Tableau récapitulatif, chaque ligne vérifiée au moins deux fois dans cette session (dont au moins une fois par désassemblage brut, pas seulement du pseudo-code) :

| Point de contrôle | Verrou dur trouvé ? | Preuve |
|---|---|---|
| Traducteur qualité (`0x65527c`) | Non — accepte 2 comme 0/1 | désassemblage complet |
| Appelant du traducteur (`pvt_SetStillFormatCmd`) | Non — applique sans condition | désassemblage complet |
| Menu (`isValueGrayedOut` → `isInhOn`) | Un verrou *mou* : réponse modèle `"@M096"` au code `0x9a`, pas un `return 0` figé dans le binaire | désassemblage brut, confirmé 2× |
| `setValue(2)` | Non — écrit réellement type+qualité au backup, envoie une commande modèle | décompilation complète |
| Budget de taille (`CalcStillData_JPG`) | Les deux sorties sont à 0 (pas un verrou en soi, une donnée) | backup réel, 2 firmwares |
| Drapeau de disponibilité (`CreateStillData`) | Non — posé à 1 sans condition | décompilation complète, cette passe |

**Comparaison avec le RAW, pour trancher le "pourquoi pas tenter" :** le RAW avait une fonction dédiée qui répond explicitement « non » (`IsStillRawDevelopmentSupport`, un vrai `return false` lu dans le binaire). **Aucune fonction équivalente n'existe nulle part sur le chemin EXFINE** — chaque point de contrôle examiné *permet* plutôt que *refuse*. C'est structurellement plus favorable que ce que le RAW a jamais montré.

Mais le RAW a aussi montré, deux fois, que l'absence de refus explicite ne suffit pas : quelque chose d'autre, non localisé, a empêché un fichier RAW de sortir malgré un drapeau "disponible" et une gate forcée. Ce même risque existe pour EXFINE, à un endroit tout aussi non localisé.

**Conclusion honnête : la question n'est pas tranchable par analyse statique seule.** Tous les verrous « en dur » qu'on peut chercher ont été cherchés et aucun n'a été trouvé — mais c'est aussi tout ce qu'on peut dire tant que personne n'a pris de photo en Extra fine sur l'appareil réel.

## 4. Note méthodologique (pour la suite)

Le pseudo-code Ghidra d'`isValueGrayedOut` affichait, pour les cas 2/3/4, le même appel `isInhOn(aWStack_14, uVar2)` avec une variable `uVar2` identique en apparence — ce qui masquait que chaque cas charge en réalité une immédiate différente en `r2` juste avant l'appel. Le décompilateur fusionne visuellement des chemins qui, au niveau assembleur, chargent des registres différemment. **Toute conclusion tirée du seul pseudo-code Ghidra sur une fonction à branchement multiple doit être revérifiée en désassemblage brut avant d'être citée comme preuve** — c'est passé proche de l'erreur inverse (confirmer Grok sur de mauvaises bases) dans cette session.

## 5. Ce que la chaîne de requête du menu a montré (passe du 20 nov. 2026)

Suivi de bout en bout de ce qui répond à `isInhOn` — tout en `libObj.so`, désassemblage + décompilation ciblée (import Ghidra sans analyse, désassemblage Thumb forcé fonction par fonction : la seule méthode qui marche sur ce binaire de 20 Mio) :

| Étape | Fonction (fichier `libObj.so`) | Preuve |
|---|---|---|
| Chaîne `"@M096"` → entier | `IdGenerator::Get` `0x43c0a4` : si la chaîne commence par `@M`, les 3 derniers caractères sont lus **en hexadécimal** : `@M096` = `0x096`. Idem `@M00B`, `@M00F`, `@M022`, `@M05A` | décompilation |
| Envoi | `viewManagerIf::getModelInfo` `0x452c4c` → `ViewManager::getModelInfo` `0xa35b20` (relais, `this+0x18`) → `0xa321f8` | désassemblage |
| Recherche du fournisseur | table `std::map` à `this+0x88` du gestionnaire de modèle, clé = id ; le fournisseur trouvé appelle la méthode virtuelle de `*(fournisseur+0x1c)` (slot `0x2c`) | décompilation `0xa31ca6`, `0xa341f8` |
| Qui est le fournisseur de `0x096` | **trouvé** : `ModelInhWrapper` (fabrique `ModelInhWrapperToInstance` `0x578e08`, vtable `0x1242170`, méthode `getModelInfo` `0x579f10` via le slot `+0x48`) — voir §5bis | registre des enregistrements résolus (378 sur 712 appels analysés ; 830 appels à `IdSoTable::add` dans `libObj.so`) : `HX400V-MODEL-REGISTRE.tsv` |

Côté « conditions » : `libObj.so` contient un moteur d'inhibits du modèle (`0xacb968`, ~0x400 octets). Pour chaque « slot » et pour chaque paramètre modifié (`0x2001`, `0x2002`, `0x2003`…), il **pose ou retire un bit d'inhibit selon la valeur** (ex. paramètre `0x2002` == 8 → bit `0x1000`, journalisé `Set / Unset INH_TYPE_V_QUALITY_9` ; paramètre `0x2001` == 4 → bit `0x800`). Le lien exact entre ces bits (types d'inhibit du modèle) et les codes de menu `0x98`-`0x9e` interrogés par `isInhOn` **n'est pas établi** ; ce sont probablement deux couches (types d'inhibit → « causes » → codes affichés, via `CautionConfig` / `ModelCautionConfig`, qui porte une table de 280 « factor ids » par modèle). Conséquence pratique : on ne sait pas encore si l'inhibit `0x9a` est *toujours* vrai sur ce boîtier (verrou statique de configuration) ou seulement dans certains états (dynamique) — le test en direct le dira (étape 2 ci-dessous).

### 5bis. Le modèle d'inhibits : feature × factors (passe du 20 nov. 2026, suite)

`@M096` (type 1) est servi par **`ModelInhWrapper`** : pour un code `c < GetFeatureIdMax` (`0x502` = 1282), il appelle `MWF::InhInfo::GetInhInfo(c, msg, 0)` et répond `0x103 = 200` si le booléen `msg[0x1000]` est vrai (feature inhibée), `100` sinon ; `c` hors plage ⇒ échec de requête (donc « inhibé » côté menu). Décompilé : `0x579f10` (dispatch par type 1/2/3), `0x579038` (type 1).

Les codes du menu (`0x98`-`0x9e`) sont des **identifiants de features d'inhibit** (`DefInh::FeatureId_t`). Une feature est inhibée quand un de ses **factors** (causes) est actif :

| Élément | Où | Fait établi |
|---|---|---|
| Matrice de référence | `libSysDef.so`, `DefInh::sm_refTbl`, VA `0x1b574` (fichier `0x13574`), `0x80f38` octets | 1282 features × 103 mots de 32 bits ; `DefInh::GetRefTblAdr(f, w) = base + 4·(103·f + w)` (`libMWF.so` `0x1ea70`) ; 3296 bits pour 3288 factors (`GetFactorIdMax` = `0xcd8`) |
| Factors actifs | `MWF::InhMgr::ChangeInhFactorStatus(id, on)` (`libMWF.so` `0x1ec8c`) | bit `id % 32` du mot `id / 32` mis à 1 ou 0 |
| Test | `MWF::InhInfo::GetInhTblValue` (`libMWF.so` `0x1e3a8`) | ET mot à mot (actifs, ligne de la feature), bit 0 du mot 0 masqué, OU des résultats : non nul ⇒ inhibée |

Portage Rust vérifié : `firmware-src/hx400v-inh` (lignes `0x98`-`0x9e` générées par `labo/outils/gen_inh_rows.py`, comparées à la lib dans les tests).

**Contenu des lignes (lu dans la table, pas déduit) :**

| Feature | Menu | Factors |
|---|---|---|
| `0x98` | Standard | 45 |
| `0x99` | Fine | 86 |
| `0x9a` | **Extra fine** | **146** |
| `0x9c` | commun aux 3 qualités JPEG | **0** (jamais inhibé par la matrice statique) |
| `0x9d` / `0x9e` | RAW+JPEG / RAW | 224 / 222 |

Structure : **Standard et Fine ont des facteurs disjoints ; Extra fine = Fine ∪ Standard ∪ 15 facteurs supplémentaires** (45 + 86 + 15 = 146). *Rectification :* une première version de cette passe affirmait « Standard ⊂ Fine ⊂ Extra fine », ce qui est faux — un test Rust l'a démenti ; seules les inclusions `Standard ⊂ Extra fine` et `Fine ⊂ Extra fine` sont vraies.

Les 15 facteurs supplémentaires : `1538, 1539, 1671, 1868, 1875, 3034, 3035, 3074…3081`. Chacun est utilisé par 115 à 177 autres features : ce sont des états généraux de l'appareil, **pas** un drapeau « non supporté sur ce modèle » dédié à Extra fine. Facteurs réels vus appelés avec une constante dans le firmware : Wi-Fi `0x69f`, mode avion `0x70f`, alimentation USB `0x7b7`, `0x17` (`libmprctrl.so`) — **aucun** n'appartient à la ligne d'Extra fine.

**Conséquence logique** (sous l'hypothèse que l'état observé est « Fine et Standard sélectionnables ») : la seule cause *statique* possible du grisage d'Extra fine est l'un de ces 15 facteurs actif. Il se trouverait dans `libObj.so` (principal émetteur de `ChangeInhFactorStatus`, appelé par pointeur GOT, non résolu par mes outils) — **non identifié**.

**Mise en garde importante pour le test :** tout ceci décrit la couche « grisé ». Si, dans le menu réel, l'entrée Extra fine est **absente** (pas grisée), le patch d'un octet ne la fera pas apparaître : il faudrait agir sur la couche « liste » (`getCountAll` / `getCountSelectable` / `isItemSelectable` dans `CautionConfig.so`, voir `HX400V-MEDIA-PIPELINE.md`). L'étape 3 du protocole est donc décisive.

**Le menu Fn passe par la même fonction.** `WrapperImageQuality::isInhOn(vbp, enum)` (`wrapperImageQuality.so` `0x1610`), appelée par `cmnFnWrapper.so` (menu Fn) et `viewUnified4.so` (jamais chargé), convertit l'énumération en identifiant de process puis appelle `CmnViewProcessDataMgr::isValueGrayedOut(2, valeur)` — c'est-à-dire la même `isValueGrayedOut` de l'élément ImageQuality. Un seul patch couvre donc menu principal et menu Fn.

## 6. Patch minimal proposé : un seul octet

Plutôt que de forcer `isInhOn` à « faux » pour tous les codes (ce qui dégriserait aussi RAW, RAW+JPEG et toute autre fonction qui l'appelle), on change **l'immédiat du second test du cas Extra fine** :

```
cmn_view_processDataMgr.so, fichier 0x65eca (octets 9a 22 = movs r2,#0x9a)   ->   9c 22 (movs r2,#0x9c)
```

`0x9c` est le test commun aux trois qualités JPEG, exécuté juste avant ; il répond « libre » puisque Fine et Standard s'affichent. Le second test rend donc « libre » aussi, et `isValueGrayedOut(2)` renvoie faux. Rien d'autre ne change : une instruction de 16 bits, un octet, en RAM, effacé au redémarrage. Octets vérifiés dans le fichier local : `9a 22` à `0x65eca`, entre `38 1d 61 68` (`adds r0,r7,#4 ; ldr r1,[r4,#4]`) et `12 e0` (saut `b 0x65ef4` vers l'appel commun) — soit exactement le motif des cas voisins (Fine : `… 99 22`, Standard : `… 98 22`).

Outil : `labo/outils/exfine_live_test.py` (adresses calculées par le script, lecture seule par défaut, chaque écriture exige `--yes`, restauration intégrée, vérification par relecture).

## 7. Protocole de test en direct (ordre à respecter)

0. **Sauvegarde** : `pmca-console backup --save <fichier>` (état d'origine). Rien d'autre à faire avant.
1. Appareil allumé, Wi-Fi joignable, Tweak actif (telnet). Ouvrir une fois le menu *Qualité d'image* pour que les bibliothèques de menu soient chargées.
2. `exfine_live_test.py probe` : trouve le process qui a mappé `cmn_view_processDataMgr.so`, affiche l'adresse live, lit les 2 octets (attendus `9a 22`). Si la bibliothèque n'est mappée nulle part : arrêt, rien n'est écrit — le plan est à revoir.
3. **Observation sans rien changer** : l'entrée Extra fine est-elle **grisée** (visible, non sélectionnable) ou **absente** de la liste ? Grisée ⇒ la couche inhibit est en cause, le patch d'un octet a un sens. **Absente ⇒ le patch d'un octet ne suffira pas** (couche « liste » à traiter d'abord, voir §5bis) ; ne pas patcher avant d'avoir noté ce que l'écran montre.
4. `exfine_live_test.py patch --yes`, rouvrir le menu : Extra fine sélectionnable ? Sélectionner, **ne pas encore photographier**, relire l'écran/les réglages (`setValue(2)` écrit les ID `0x0107…` du backup : relire ces ID avec `bk r` avant/après pour voir lesquels changent — c'est la trace la plus précieuse de tout le test).
5. `exfine_live_test.py budget-read` puis `budget-plan` : relire d'abord un ID connu non nul (`bk r 50014` = FINE_MAX L 3:2 = 9724 = `FC 25 00 00`) pour vérifier le format d'entrée/sortie de `bk` avant d'écrire quoi que ce soit.
6. Une photo **sans** budget rempli (les ID restent à 0) : c'est le test qui répond à « le budget à 0 bloque-t-il vraiment ? ». Résultats possibles : fichier normal (budget non bloquant), échec/erreur à l'écran, ou plantage de `im.elf` (redémarrage de l'appareil = tout est effacé).
7. Si échec à l'étape 6 : `budget-apply --yes` (écrit TGT/MAX de la combinaison visée, valeurs **hypothétiques** = FINE_MAX et 1,25 × FINE_MAX, puis `bk s 0`), photo à nouveau.
8. Comparer le JPEG obtenu à un Fine du même cadrage : taille du fichier **et tables de quantification (DQT)** — un fichier plus gros ne prouve pas à lui seul un autre réglage de l'encodeur. Un outil classique suffit (`exiftool -v3`, ou lecture des marqueurs `FFDB`).
9. Restaurer : `budget-restore --yes` si utilisé, `restore --yes` pour l'octet (ou redémarrer l'appareil), relire pour vérifier.

Critère de lecture, à décider **avant** de tester : EXFINE n'est « prouvé possible » que si la photo donne des DQT différentes de Fine **ou** un fichier nettement différent à cadrage identique, ET que l'étape 4 montre que la qualité `2` est bien écrite. Un fichier identique à Fine (même DQT) signifie que la valeur 2 est acceptée mais ramenée à Fine plus bas dans la chaîne, c'est-à-dire « réfuté sur ce boîtier ».

Rien de cela n'a été fait : l'appareil était déconnecté pendant toute cette passe.
