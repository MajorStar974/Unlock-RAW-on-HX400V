# 12 — Revenir en arrière, et ce que vaut la sécurité de la méthode

## En bref

- La recette change **un seul réglage** (`0x01070013`). Rien n'est flashé, aucun code n'est modifié
  dans la mémoire interne, aucun fichier existant de la carte n'est touché.
- **Revenir en arrière** : une commande (`raw-off`), ou la restauration exacte des valeurs d'avant
  (`restore-saved`), enregistrées automatiquement par l'outil avant chaque écriture.
- **Sécurité** : la méthode n'est pas « sûre à 100 % », parce que personne ne peut le garantir pour
  une modification non prévue par Sony sur un boîtier jailbreaké. Elle est en revanche **réversible**
  et ses risques connus sont **faibles et évitables**. Le détail est au §3.

---

## 1. Ce que la recette modifie, et ce qu'elle ne touche pas

| Modifié | Pas touché |
|---|---|
| Réglage `0x01070013` (type de fichier) : `00` → `02` | Le firmware et ses partitions (rien n'est flashé) |
| Sur le PC : un fichier de sauvegarde `sauvegardes-hx400v/bk-….json` | Le code du boîtier (le patch mémoire de la Voie 1 est une autre opération, inutile pour le RAW) |
| | Les autres réglages (l'outil refuse d'écrire autre chose que `0x01070013` et `0x01070014`) |
| | Les photos déjà sur la carte (seules de nouvelles photos s'ajoutent) |
| | Le jailbreak (Tweak) |

## 2. Revenir en arrière

### Niveau 1 — Repasser en JPEG seul (le plus simple)

```bash
python3 -I tools/raw_exfine_live.py raw-off --yes --host 192.168.0.30
```

Ou à la main, dans le shell telnet du boîtier :

```sh
bk.elf w 1070013 00
bk.elf s 0
bk.elf r 1070013     # doit afficher 00
```

### Niveau 2 — Remettre exactement les valeurs d'avant

Avant **chaque** écriture (`raw-on`, `raw-off`, `set-exfine`…), l'outil relit les valeurs actuelles et
les enregistre sur le PC, dans `sauvegardes-hx400v/bk-AAAAMMJJ-HHMMSS.json`. **S'il ne peut pas les
lire, il n'écrit rien.** Après l'écriture, il relit et vérifie.

Remettre les valeurs de la dernière sauvegarde :

```bash
python3 -I tools/raw_exfine_live.py restore-saved --yes --host 192.168.0.30
```

Remettre celles d'une sauvegarde précise :

```bash
python3 -I tools/raw_exfine_live.py restore-saved --yes --from sauvegardes-hx400v/bk-20261206-131500.json --host 192.168.0.30
```

Sans `--yes`, la commande affiche ce qu'elle ferait sans rien écrire.

Exemple de sauvegarde :

```json
{
 "date": "2026-12-06 13:15:00",
 "host": "192.168.0.30",
 "valeurs": {"0x01070013": "00", "0x01070014": "01"}
}
```

### Niveau 3 — Réinitialiser les réglages du boîtier

Le menu du boîtier propose une réinitialisation des réglages. Les attributs `HAS_RESET_3` et
`HAS_RESET_4` de `0x01070013` laissent penser qu'elle remet le type de fichier à `00`. **[inféré, non
testé]** Inconvénient : elle remet aussi tes autres préférences à zéro.

### Niveau 4 — Restaurer le backup complet

Si tu as sauvegardé le backup complet avant de commencer (voir [03](03-activer-le-raw.md)), tu peux le
restaurer avec le même outil. La procédure dépend de cet outil ; elle n'est pas décrite ici.

### Le patch mémoire (Voie 1), si tu l'as essayé

Il disparaît au **redémarrage** du boîtier. `patch`/`restore` permettent aussi de le défaire à chaud.

### Le RAW au menu (`menu-raw`), si tu l'as essayé

Le patch du menu ([docs/13](13-raw-au-menu-natif.md)) est en mémoire seulement : il disparaît au
**redémarrage**, et `menu-restore --yes` le défait à chaud (menus fermés). Ce qui reste, c'est ce que
tu as choisi dans le menu : pour revenir, choisis **Fine** dans Qualité d'image. Le code du menu
réécrit alors ses copies (`0x010708fd`, `0x01070832`, `0x01070ab1`, `0x01070ab2`, ou `0x01070aa9`,
`0x01070aaa`) et envoie « JPEG, Fine » au modèle ; que le type de fichier `0x01070013` revienne bien à
`00` n'est pas vérifié, `status` le dira (sinon `raw-off --yes`). `restore-saved` ne couvre pas ces
copies ; `menu-raw` les a notées avant l'essai dans `sauvegardes-hx400v/menu-*.json`.

### Les fichiers temporaires sur le boîtier

`/tmp` du boîtier est une partition de la mémoire interne, pas de la RAM. Les outils effacent leurs
fichiers `_rb.bin` / `_wb.bin` ; les vidages de `trace` restent jusqu'à ce que tu les effaces :

```sh
rm -rf /tmp/ulog_*
rm -f /tmp/_rb.bin /tmp/_wb.bin
```

### Vérifier le retour

1. `python3 -I tools/raw_exfine_live.py status --host 192.168.0.30` : type de fichier `00`.
2. Une photo : seul un `.JPG` doit apparaître, et l'écran ne doit plus afficher « RAW+J ».

### Ce que le retour arrière ne défait pas

- Les ARW déjà enregistrés restent sur la carte (ce sont des photos normales, à supprimer si tu veux).
- Le jailbreak reste installé.

### État des tests du retour arrière

| Test | Résultat |
|---|---|
| Écriture `02`, relecture, tenue au redémarrage, sur le vrai boîtier | **fait, réussi** (6 déc. 2026) |
| `raw-off` et `restore-saved` sur un faux boîtier (`tests/test_fakecam.py`) | **fait, réussi** (12 vérifications) |
| `raw-off` / `restore-saved` sur le **vrai** boîtier | **pas encore fait** : le boîtier de référence est resté en RAW |

La commande de retour est la même `bk.elf w` que celle qui a servi à écrire `02`, avec l'ancienne
valeur. **[avis]** Il n'y a pas de raison qu'elle échoue, mais ce n'est pas encore vérifié en direct.

---

## 3. Pourquoi ce n'est pas « sûr à 100 % », et ce qu'on peut dire à la place

Écrire « 100 % sûr » serait inexact : c'est une modification non prévue par Sony, sur un boîtier
jailbreaké, validée sur un seul appareil. Ce qu'on peut affirmer, preuves à l'appui :

- **Rien n'est flashé** ; le firmware n'est pas modifié. **[établi]**
- On utilise **l'outil du boîtier lui-même** (`bk.elf`), dans le magasin de réglages que le menu
  utilise aussi. **[établi]**
- Le réglage est **inscriptible par conception** (pas de drapeau READ_ONLY) et sa valeur d'origine est
  connue (`00`). **[établi]**
- L'outil vérifie avant et après chaque écriture et sauvegarde les valeurs d'avant. **[établi, testé
  hors appareil]**

### Risques restants et garde-fous

| Risque | Garde-fou |
|---|---|
| Écrire un autre réglage par erreur de frappe (à la main) | Utiliser l'outil : il n'écrit que `0x01070013` et `0x01070014`, refuse le reste et relit la valeur. À la main, relire avant `bk.elf s 0`. |
| Écrire le sélecteur `0x01070316` (lecture seule, rôle probable ailleurs) | Interdit ; l'outil refuse. |
| Coupure d'alimentation pendant `bk.elf s 0` | Batterie chargée ; sauvegarde complète du backup avant de commencer. Conséquence d'une coupure : **inconnue**. |
| Comportement inattendu dans un mode non testé (panorama, scènes, rafale longue) | Revenir au JPEG (niveau 1) si un mode se comporte mal. |
| Modifier les budgets RAW ou la gate (protocole [10](10-fonctionnement-et-reproduction.md) §B.7) | Seulement si nécessaire ; noter les valeurs avant ; syntaxe des valeurs de 4 octets à vérifier. |
| Patch mémoire (Voie 1) : peut faire planter `im.elf` | Inutile pour le RAW : ne pas l'utiliser. En cas de plantage, le boîtier redémarre et le patch disparaît. |
| Commandes dangereuses : `ulogio.elf telnet/crash/mb/mw/ml/mf/mu/uipc`, `testcmd.elf` devinés, flash | Ne jamais les utiliser ([06](06-logs-trace-et-testcmd.md)). |
| Le jailbreak lui-même | Hors du périmètre de ce dépôt. |

**[avis]** À notre connaissance, rien dans cette recette ne peut rendre le boîtier inutilisable : elle ne
touche ni au firmware ni au démarrage. Le pire cas réaliste est un réglage qui se comporte mal, qu'on
remet à sa valeur précédente.

## 4. Check-list

**Avant**
- [ ] Batterie chargée, extinction automatique coupée.
- [ ] Sauvegarde complète du backup faite.
- [ ] `status` relevé (et gardé).

**Activer**
- [ ] `raw-on --yes` : « OK » et sauvegarde créée dans `sauvegardes-hx400v/`.
- [ ] Une photo : `.ARW` + `.JPG`.

**Revenir**
- [ ] `raw-off --yes` (ou `restore-saved --yes`).
- [ ] `status` : `00`.
- [ ] Une photo : `.JPG` seul.
