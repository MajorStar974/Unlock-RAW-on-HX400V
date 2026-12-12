# Rapports d'analyse d'origine

Les 24 fichiers de `rapports/` sont les sorties du projet, écrites au fil des sessions du 15 novembre
au 6 décembre 2026. Ils sont recopiés du projet d'origine, avec ces différences :

- un bandeau de mise à jour daté du 6 décembre a été ajouté en tête de `COMPTE-RENDU-ET-PLAN.md`,
  `HX400V-RAW-CHEMIN-CAPTURE.md` et `HX400V-RUNBOOK-TEST-LIVE.md` ;
- `HX400V-TRACE-STILLREC.md` et `HX400V-RAW-OBTENU.md` ont été écrits puis corrigés le 6 décembre ;
- `LISEZMOI-origine.md` est l'ancien index, renommé.

**Correction du 6 décembre (libellés RAW / RAW+JPEG)** : `HX400V-EXFINE.md` et
`HX400V-EXFINE-FAISABILITE.md` donnent « valeur 0 = RAW+JPEG (inhibit `0x9d`), 1 = RAW (`0x9e`) », et
`HX400V-RAW-OBTENU.md` en tire une contradiction avec le boîtier. C'est l'inverse : 0 = RAW (type de
fichier 1), 1 = RAW+JPEG (type 2), ce qui lève la contradiction. Ces rapports n'ont pas été modifiés ;
voir [docs/13 §2.4](../docs/13-raw-au-menu-natif.md).

**Relecture** (docs mises à jour, rapports d'origine laissés tels quels) :

- `c6 99 00 00` est l'entier **39 366** en petit-boutiste, pas 40 310 784. `Exchg_Byte` décale de
  10 bits (`HX400V-RAW-COMMENT-FAIRE.md`), et 39 366 × 1024 = 40 310 784 = 5184 × 3888 × 2. Écrire
  40 310 784 dans le backup poserait une autre valeur. Voir [docs/04](../docs/04-analyse-complete.md)
  et [docs/10](../docs/10-fonctionnement-et-reproduction.md).
- `HX400V-PIPELINE-RAW.md` et `HX400V-RAW-COMMENT-FAIRE.md` nomment l'entrée 2 du traducteur
  « RAW seul ». Le 6 décembre, `02` a produit du RAW+JPEG. Cette entrée suit le logger `recMode` de
  `libObj.so` (2 = JPG+RAW), pas la chaîne `libmprctrl.so` (2 = RAW). Voir
  [docs/04 §3.3](../docs/04-analyse-complete.md).
- `pvt_ActionSetInitLiro` n'a aucune référence dans `libObj.so` (`HX400V-CONTRADICTIONS.md`). Une
  vtable qui l'appellerait contiendrait son adresse.
- `HX400V-ARCHITECTURE.md` écrit « Android 2.4 (Gingerbread) ». Gingerbread est la branche 2.3 ;
  il n'y a pas eu d'Android 2.4. Non revérifié sur le boîtier
  ([docs/02](../docs/02-prerequis-et-connexion.md)).

`rapport-raw-utilisateur.md` (à côté de ce fichier) est l'analyse des fichiers ARW faite par
l'utilisateur, recopiée sans modification. Voir la note sur le format des blocs dans
[docs/01](../docs/01-resultat-et-preuves.md). **Plusieurs conclusions anciennes sont dépassées** : la colonne « statut » le
signale. En cas de doute, la documentation de [`docs/`](../docs/) fait foi.

Les notes de cryptographie et de décompilation brute du projet d'origine (`decomp/`) ne sont **pas**
incluses.

## Par ordre chronologique

| Date | Rapport | Sujet | Statut |
|---|---|---|---|
| 15 nov. | `HX400V-PIPELINE-RAW.md` | Pipeline image et RAW ; propose déjà d'écrire `0x01070013 = 02` (« étape 1 ») | Bonne intuition ; son « étape 2 » (reflash FDAT) est à écarter |
| 15 nov. | `HX400V-ETAPE1-PROPAGATION.md` | Qui lit `0x01070013` : `pvt_ActionSetInitLiro`, `pvt_ActionSetStillFormat`, le traducteur `0x6552a2` | **Toujours valable**, explique pourquoi l'octet suffit |
| 15 nov. | `HX400V-BLOB-BAYER.md` | Le blob DSP `sa_camdsp_bayer.bin` | Nuancé : le compte rendu du 20 nov. note que ce blob n'a aucun marqueur Bayer (voir `HX400V-CONTRADICTIONS.md`) |
| 15 nov. | `BKID-IMAGING-DATSZ.txt` | 161 identifiants de budgets de taille JPEG | Référence |
| 18 nov. | `HX400V-CONTRADICTIONS.md` | Contradictions entre rapports, six renvois `.ARW`, lecteurs de `0x01070013` | Référence |
| 18 nov. | `HX400V-RAW-COMMENT-FAIRE.md` | Comment un RAW pourrait sortir ; **retire** l'essai `0x01070013 = 02` comme « non concluant » | Dépassé sur ce point : c'était l'essai qui marche |
| 18 nov. | `HX400V-ETAT-DES-LIEUX.md` | État des lieux, empreintes des blobs DSP | Référence |
| 18 nov. | `HX400V-DSP-BLOBS.md` | Les 72 microcodes DSP de `/sabin` | Référence |
| 18 nov. | `HX400V-LIBOBJ-CATALOGUE.md` | `libObj.so` par espace de noms, tables de messages, séquenceur still-rec | Référence |
| 18 nov. | `HX400V-MEDIA-PIPELINE.md` | Pipeline média et cadre des menus de réglages | Référence |
| 18 nov. | `HX400V-ANDROID-CAMERA.md` | Côté Android : où vit le menu Qualité | Référence |
| 18 nov. | `HX400V-SERVICE-DISPATCH.md` | Pile service / USB / scénarios | Référence |
| 18 nov. | `HX400V-TRANSACTIONSTART.md` | `TransactionStart` décompilé ; table des commandes usine introuvable | Référence |
| 19 nov. | `HX400V-ARCHITECTURE.md` | Architecture et inventaire du firmware 2.10 | Référence |
| 20 nov. | `COMPTE-RENDU-ET-PLAN.md` | Compte rendu complet ; RAW « abandonné par décision » | Dépassé pour le RAW (bandeau ajouté le 6 déc.) |
| 20 nov. | `HX400V-EXFINE.md` | Piste Extra fine | Référence |
| 20 nov. | `HX400V-EXFINE-FAISABILITE.md` | Extra fine : grisage, `setValue`, budgets | Référence ; le patch de grisage seul ne suffit pas |
| 20 nov. | `HX400V-MODEL-REGISTRE.tsv` | Registre des 378 modèles (identifiant, bibliothèque, fabrique) | Référence |
| 5 déc. | `HX400V-EXFINE-GRISE-OU-ABSENT.md` | Extra fine absente du menu (liste Type02), pas grisée | **Toujours valable** ; même cause que le RAW |
| 5 déc. | `HX400V-RAW-CHEMIN-CAPTURE.md` | Chemin de capture RAW ; isole le type de fichier comme seule variable non testée | Valable ; son « probabilité faible » est contredit, et son affirmation « aucun compact 1/2,3" Sony n'a jamais fait de RAW » est fausse (HX99, 2018) |
| 6 déc. | `HX400V-TRACE-STILLREC.md` | Logs, ulogio, `BizPrintf`, commande de test | Valable |
| 6 déc. | `HX400V-RUNBOOK-TEST-LIVE.md` | Protocole du test en direct | Déroulé ; Voie 1 sans effet, Voie 2 réussie |
| 6 déc. | `HX400V-RAW-OBTENU.md` | **Résultat** | **Fait foi**, avec `docs/` |

## Remarques

- Les rapports citent des chemins de l'arborescence d'origine (`labo/a-analyser/…`, `/home/…`) ; ils ne
  sont pas présents dans ce dépôt.
- Les empreintes SHA-256 et les courts extraits d'en-tête de blobs servent à identifier les fichiers
  du firmware ; ils ne permettent pas de les reconstituer.
