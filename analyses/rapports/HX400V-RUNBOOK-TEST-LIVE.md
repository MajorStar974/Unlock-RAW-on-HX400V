# DSC-HX400V — Runbook du test live RAW + EXFINE

> **Déroulé le 6 déc. 2026.** Voie 1 (§3) : le patch prend en RAM mais le menu ne change pas (liste
> probablement construite une seule fois). Voie 2 (§4) : **des `.ARW` sont produits**. La commande backup s'appelle `bk.elf`, pas `bk`.
> Résultat et recette : `HX400V-RAW-OBTENU.md`.

Rédigé le 6 déc. 2026. Mode d'emploi des outils préparés pour quand la caméra sera
rejoignable. Il exécute, pas à pas, la **seule variable jamais testée** identifiée dans
`HX400V-RAW-CHEMIN-CAPTURE.md` §5 et `HX400V-EXFINE-GRISE-OU-ABSENT.md` : faire émettre
`filetype = RAW` (et `qualité = Extra fine`) par le **vrai chemin** du boîtier, puis lire ce
que le still-rec + DSP produisent réellement.

Outils :
- `labo/outils/raw_exfine_live.py` — pose le levier sur le boîtier (telnet). **Le vrai levier**
  est le patch RAM d'un octet dans `CautionConfig.so` qui force la liste Qualité complète ;
  il expose **RAW, RAW+JPEG ET Extra fine** d'un coup.
- `labo/outils/analyse_sortie.py` — côté Deck, tranche le résultat (conteneur RAW ? tables
  DQT Fine vs Extra fine identiques ou non ?).

Toutes les commandes se lancent depuis le dossier `rea/`.

---

## 0. Sécurité — à lire avant de toucher au boîtier

- **Patch RAM = réversible.** Le patch `patch`/`restore` n'écrit qu'en mémoire vive de `im.elf` ;
  un redémarrage efface tout. C'est la voie à privilégier.
- **Écritures backup = PERSISTANTES.** `set-raw`/`set-exfine`/`bk-restore` passent par `bk … ; bk s 0`
  et survivent au redémarrage. **Sauvegarder `Backup.bin` AVANT** (`pmca-console backup --save`),
  et restaurer l'état d'origine (`bk-restore`) après le test.
- **Ne jamais flasher.** MàJ signées RSA-2048 : un flash maison brique le boîtier. Hors sujet ici.
- Le sélecteur `0x01070316` est **READ_ONLY** : on ne l'écrit pas, on contourne par le patch RAM.
- Si `im.elf` plante : le boîtier redémarre, l'état RAM est perdu — **noter le point exact** (quelle
  sélection, quel instant) avant de recommencer.

---

## 1. Vérifier l'outil hors appareil (aucune caméra requise)

```bash
python3 -I labo/outils/raw_exfine_live.py selftest
```

Doit afficher `octets @ 0x108cb0 : 1e2b` + `OK`. Si ce n'est pas `1e2b`, la version de firmware
diffère : **arrêter** et ré-analyser avant tout patch.

---

## 2. Connexion et état initial

Brancher le boîtier (jailbreak OpenMemories: Tweak actif, telnet 23). Régler l'IP si besoin
avec `--host`. Ouvrir **une fois le menu de prise de vue** sur le boîtier pour que le framework
de menus (`CautionConfig.so`) soit chargé, puis :

```bash
python3 -I labo/outils/raw_exfine_live.py probe --host 192.168.0.30
```

Attendu : le process (typiquement `im.elf`), l'octet live `1e2b` (= liste Type02, état d'origine),
et les 3 BKID : `filetype=00`, `qualité=01`, `sélecteur=11`. Si « n'est mappée dans aucun
process », ouvrir/naviguer le menu Qualité puis relancer.

---

## 3. Voie 1 — par le menu (fidèle, recommandée)

L'ordre compte : **le patch doit être posé AVANT que le menu Qualité ne (re)construise sa liste.**

1. Poser le patch (force la liste Default) :
   ```bash
   python3 -I labo/outils/raw_exfine_live.py patch --yes --host 192.168.0.30
   ```
   Attendu : `apres ecriture @ … : 002b` + `OK`.
2. Sur le boîtier : **ouvrir (ou fermer puis rouvrir) le menu Qualité d'image.** Doivent
   apparaître : **RAW, RAW+JPEG, Extra fine**, en plus de Fine/Standard.
   - Si les entrées n'apparaissent pas → la liste était déjà construite : sortir complètement
     du menu, voire changer de mode, puis rouvrir. Re-`probe` pour confirmer que l'octet est bien `002b`.
   - Si une entrée apparaît mais **grisée** → c'est l'autre verrou (grisage) : voir
     `exfine_live_test.py` (`patch --yes`, octet `0x65eca` dans `cmn_view_processDataMgr.so`) en complément.

### 3a. Test RAW
3. Sélectionner **RAW** au menu. **Avant de déclencher**, prendre un vidage de référence des logs
   ulogio (écrit seulement dans `/tmp` du boîtier) :
   ```bash
   python3 -I labo/outils/raw_exfine_live.py trace --tag avant --host 192.168.0.30
   ```
4. Cadrer une scène quelconque, **déclencher**.
5. Aussitôt, relire les backups sans rien changer :
   ```bash
   python3 -I labo/outils/raw_exfine_live.py probe --host 192.168.0.30
   ```
   Noter `filetype` : s'il est passé à `02`, le vrai chemin a bien émis « RAW ».
6. Second vidage, comparé au premier :
   ```bash
   python3 -I labo/outils/raw_exfine_live.py trace --tag apres --host 192.168.0.30
   ```
   N'affiche que les **lignes nouvelles** contenant RAW/STLREC/JPEG/erreur. Un message d'erreur
   apparu au déclenchement **nomme l'étage qui refuse**. Un diff vide ne prouve rien de plus.
   Les lignes `INFO_NOTIFY_RAW_CAPTURE` n'apparaîtront **pas** d'elles-mêmes : c'est un vidage de
   commande de test (`HX400V-TRACE-STILLREC.md` §3, §6). Si `strings` ou `grep -f` manquent dans la
   busybox du boîtier, récupérer `/tmp/ulog_avant` et `/tmp/ulog_apres` et comparer sur le Deck.

### 3b. Test EXFINE (deux photos de la MÊME scène)
5. Sur un sujet fixe/trépied : une photo en **Fine**, une en **Extra fine** (changer juste
   l'entrée de menu entre les deux, sans bouger le cadrage).

### 3c. Remettre l'état d'origine
6. ```bash
   python3 -I labo/outils/raw_exfine_live.py restore --yes --host 192.168.0.30
   ```
   (ou simplement redémarrer le boîtier — le patch RAM s'efface).

---

## 4. Voie 2 — par le backup (repli, sans menu)

Si le menu ne réagit pas au patch, forcer directement l'octet (PERSISTANT — sauvegarde Backup.bin d'abord) :

```bash
python3 -I labo/outils/raw_exfine_live.py set-raw --yes     --host 192.168.0.30   # filetype=02 (RAW)
# ... déclencher une photo ...
python3 -I labo/outils/raw_exfine_live.py set-exfine --yes  --host 192.168.0.30   # qualité=02 (Extra fine)
# ... déclencher une photo ...
python3 -I labo/outils/raw_exfine_live.py bk-restore --yes  --host 192.168.0.30   # remet 00 / 01
```

**[inféré]** À confirmer que la capture relit ces octets (le chemin normal passe plutôt par `@M00B` ;
la Voie 1 est plus fidèle). La Voie 2 reste un test de repli utile pour localiser le verrou.

---

## 5. Récupérer les fichiers et trancher

Sortir la carte SD et la lire sur le Deck (le plus simple), ou les tirer par telnet. Puis :

```bash
# RAW : pointer le(s) fichier(s) issus du déclenchement RAW
python3 -I labo/outils/analyse_sortie.py /chemin/DSC0001.ARW
python3 -I labo/outils/analyse_sortie.py /chemin/DSC0001.JPG

# EXFINE : les DEUX photos même scène (Fine d'abord, Extra fine ensuite)
python3 -I labo/outils/analyse_sortie.py /chemin/fine.JPG /chemin/extrafine.JPG
```

### Arbre de décision

**RAW :**
| Observé | Conclusion |
|---|---|
| Un `.ARW` (ou 2e fichier, magic `II*\0`) | **RAW PROUVÉ possible.** Objectif atteint. |
| `.JPG` seul, `filetype=02`, diff `trace` montre une **erreur** (still-rec / RAW / écriture) | RAW émis **et** refusé avec un message : le texte de l'erreur **localise l'étage** (still-rec, DSP, écriture fichier). |
| `.JPG` seul, `filetype=02`, diff `trace` **vide** | RAW émis, refus **silencieux** → verrou en aval de l'UI (still-rec/DSP), sans plus de précision. Prochain levier : le vidage `pvt_Debug_TestCmdGetInfo` (`HX400V-TRACE-STILLREC.md` §6). |
| Un `.JPG` seul **ET** `filetype` toujours `00` | la sélection n'a pas pris : revoir l'ordre patch→menu, ou tenter Voie 2. |
| `im.elf` plante / boîtier fige | noter le point exact ; redémarrer ; réessayer une seule étape à la fois. |

**EXFINE :** `analyse_sortie.py` compare les tables DQT des deux JPEG (à cadrage identique) :
| Observé | Conclusion |
|---|---|
| **Tables DQT différentes** (somme Extra fine < Fine) | **EXFINE est un gain réel** : l'encodeur honore la qualité 2. Objectif « mieux que Fine » atteint. |
| **Tables DQT identiques** | Extra fine == Fine : l'encodeur ignore la qualité 2 (verrou DSP). Pas de gain par cette voie. |

---

## 6. Journal à remplir (coller le résultat ici)

```
Date / heure        :
Firmware (selftest) :  1e2b OK ? ___
probe initial       :  filetype=__ qualité=__ sélecteur=__
Voie testée         :  1 (patch RAM)  /  2 (backup)
Entrées menu vues   :  RAW? RAW+JPEG? ExtraFine?  (grisées? ___)
Déclenchement RAW   :  fichiers produits = ___     probe après: filetype=__
Déclenchement EXFINE:  fichiers (Fine/ExtraFine) = ___
analyse_sortie RAW  :  <coller>
analyse_sortie DQT  :  <coller>
État restauré       :  restore / bk-restore fait ?  ___
Incidents           :
```

---

## 7. Attentes honnêtes **[avis]**

~~Aucun compact/bridge Sony 1/2,3" n'a jamais livré de RAW-fichier~~ (faux : le HX99 de 2018,
en 1/2,3", enregistre le RAW ; correctif du 6 déc.) ; le code RAW est probablement commun à d'autres
modèles. Probabilité qu'un `.ARW` sorte : **faible**. Mais pour la première fois le test
attaque la bonne variable, et il est **bon marché et réversible** (patch RAM d'un octet).
Quel que soit le résultat, il est informatif : soit le RAW sort, soit on apprend que le verrou
est dans le DSP — ce qu'aucun essai précédent n'avait pu établir. Pour EXFINE, la comparaison DQT
donne un verdict binaire et définitif en une paire de photos.
