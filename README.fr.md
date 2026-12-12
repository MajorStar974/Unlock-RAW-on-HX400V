# Débloquer le RAW sur le Sony DSC-HX400V

[🇬🇧 English](README.md) · **🇫🇷 Français**

[![ko-fi](https://ko-fi.com/img/githubbutton_sm.svg)](https://ko-fi.com/A8T12BZJHN)

> Le Sony **DSC-HX400V** est officiellement un bridge qui n'écrit que du JPEG. En réalité, toute la
> chaîne de capture RAW est présente dans son firmware — le menu Qualité ne la propose simplement
> jamais. Sur un boîtier déjà jailbreaké avec **OpenMemories: Tweak**, écrire **un seul réglage du
> backup** lui fait produire un **vrai fichier `.ARW`** de Sony. Pas de flash du firmware, pas de
> patch de code, entièrement réversible.

---

## Preuve

<!--
  Ajoute tes photos : dépose les fichiers dans docs/images/ avec ces noms.
  Voir docs/images/README.md. En attendant, ces liens s'affichent « image introuvable ».
-->

| | |
|---|---|
| ![Écran du boîtier affichant RAW+J](docs/images/raw-j-screen.jpg) | ![Aperçu JPEG contenu dans l'ARW](docs/images/DSC05296.jpg) |
| L'écran du boîtier affiche **RAW+J** | Aperçu contenu dans [DSC05296.ARW](docs/images/DSC05296.ARW) (20 Mo). GitHub n'affiche pas le fichier RAW lui-même. |

---

## En bref

Sur un HX400V jailbreaké (shell root par telnet), un seul réglage du backup commande le type de
fichier :

```sh
bk.elf w 1070013 02     # 02 -> RAW + JPEG   (01 -> RAW seul, 00 -> JPEG seul)
bk.elf s 0              # synchronise le backup
```

- L'écran affiche **RAW+J**, et des `.ARW` apparaissent sur la carte à côté des JPEG.
- **Ça tient au redémarrage.**
- Entièrement réversible : `bk.elf w 1070013 00 ; bk.elf s 0`.

La chaîne de capture RAW (still-rec, DSP, nommage `.ARW`) est complète dans le firmware — très
probablement du code de plateforme commun à d'autres modèles Sony. Le menu Qualité de ce modèle, qui
ne propose que Fine et Standard, n'offre simplement aucun moyen de la sélectionner.

Ce dépôt ajoute un **panneau de contrôle dans le navigateur** et des outils en ligne de commande pour
ne pas taper les commandes à la main, plus toute l'analyse de rétro-ingénierie.

---

## État

Confirmé sur un vrai HX400V (firmware 2.10) les 6 et 9 décembre 2026.

| Fonction | État |
|---|---|
| **RAW + JPEG** (`0x01070013 = 02`) | ✅ Fonctionne. `.ARW` + `.JPG`, écran « RAW+J », tient au redémarrage. |
| **RAW seul** (`0x01070013 = 01`) | ✅ Enregistre un `.ARW` seul. ⚠️ Bug : le boîtier peut annoncer **« plus de place »** même sur une grande carte (il n'estime pas la taille d'un fichier RAW seul — son budget de taille RAW est à zéro). Le RAW s'enregistre quand même ; pour effacer le message, choisis **Fine** dans le menu. **RAW+JPEG évite ce bug.** |
| **Réversible** | ✅ Retour à `00` = JPEG seul. Retour arrière testé sur le vrai boîtier. |
| **Rien d'autre à faire** | ✅ Le 9 déc., le RAW est sorti avec les budgets de taille RAW à zéro : l'octet suffit. *(Un seul boîtier.)* |
| **Panneau de contrôle** | ✅ Lire l'état, cocher une case, cliquer **Patcher**. Marche sur le vrai boîtier. |
| **Lire tous les menus cachés** (`menu-scan`) | ✅ Lecture seule. Donne, menu par menu, les entrées que ce modèle cache. |
| **RAW dans le menu Qualité natif** (`menu-raw`) | ⚠️ Le patch mémoire s'écrit correctement et `menu-probe` le confirme, mais le menu à l'écran affiche toujours Fine/Standard : la vue garde une copie de la liste faite au démarrage. Aucun effet visible pour l'instant. Expérimental. |
| **Extra fine** (`0x01070014 = 02`) | ❓ Jamais testée sur le boîtier. |
| **Déclencheur à distance Wi-Fi** | ⚠️ Outil fait ; utilise l'API Wi-Fi « Smart Remote » officielle (port 10000). Pas encore utilisé avec succès dans le mode « Commande via smartphone ». |
| **RAW sans perte** | ❌ L'ARW est au format compressé avec perte de Sony. Aucun chemin sans perte trouvé dans le firmware ([docs/11](docs/11-raw-sans-perte.md)). |

## Participer

Le RAW+JPEG marche. Deux suites seraient vraiment utiles, et de l'aide est bienvenue.

**Extra fine (XFine).** Le firmware connaît une qualité JPEG au-dessus de Fine : `0x01070014 = 02`. Elle n'a jamais été essayée sur un boîtier, et le menu Qualité ne la montre pas. Piste : [docs/13](docs/13-raw-au-menu-natif.md) et [analyses/rapports/HX400V-EXFINE.md](analyses/rapports/HX400V-EXFINE.md).

**RAW pur, sans perte.** Le fichier obtenu est le RAW Sony compressé avec perte (11 bits, un octet par photosite). Aucun réglage « non compressé » ni « sans perte » n'a été trouvé dans le firmware 2.10. Ce qui a été cherché, et ce qui reste ouvert : [docs/11](docs/11-raw-sans-perte.md).

Un autre HX400V, un autre firmware, ou un compact Sony de la même génération, c'est déjà une donnée. Ouvre une [issue](https://github.com/MajorStar974/Unlock-RAW-on-HX400V/issues) ou une pull request. La licence est la GNU GPL v3 : ce que tu ajoutes reste libre.

---

## Démarrage rapide

**Prérequis :** un HX400V jailbreaké avec OpenMemories: Tweak. Dans l'app, onglet Developer,
coche **Wi-Fi**, **Telnet** (port 23, c'est lui que les outils utilisent) et **ADB** (port 5555,
pour voir les fichiers sur la carte). Connecte le boîtier au même Wi-Fi que le PC : le routeur
lui donne alors une adresse. `192.168.0.30` dans les exemples est celle d'un réseau précis. La
tienne dépend de ta configuration, et elle change. Voir
[docs/02](docs/02-prerequis-et-connexion.md). **Sauvegarde ton backup complet d'abord**
([docs/03](docs/03-activer-le-raw.md)).

**Le plus simple — le panneau de contrôle** (une page dans ton navigateur : état du boîtier, coche ce
que tu veux, clique Patcher) :

```bash
./panneau.sh 192.168.0.30
```

Puis ouvre `http://127.0.0.1:8765/` s'il ne s'ouvre pas tout seul. Remplace `192.168.0.30` par
l'adresse que le Wi-Fi a donnée à ton boîtier.

**En ligne de commande :**

```bash
python3 -I tools/raw_exfine_live.py status  --host 192.168.0.30     # lire l'état actuel
python3 -I tools/raw_exfine_live.py raw-on  --yes --host 192.168.0.30   # RAW + JPEG
python3 -I tools/raw_exfine_live.py raw-off --yes --host 192.168.0.30   # retour JPEG seul
```

Chaque écriture enregistre d'abord les valeurs actuelles dans `sauvegardes-hx400v/` sur le PC ; si
elle ne peut pas les lire, elle n'écrit rien.

**Déclencheur à distance Wi-Fi** (sans telnet, marche n'importe où) : sur le boîtier, MENU →
« Commande via smartphone », rejoins le Wi-Fi affiché, puis `./declencheur.sh`
([docs/15](docs/15-declencheur-a-distance.md)).

---

## Retour en arrière, et sécurité

- **Retour au JPEG seul :** `raw-off --yes`, ou à la main `bk.elf w 1070013 00 ; bk.elf s 0`.
- **Retour exact aux valeurs d'avant :** l'outil les enregistre avant chaque écriture ;
  `restore-saved --yes` les remet.
- **Ce qui change :** un seul réglage du backup. Rien n'est flashé, ni le firmware ni le code ne sont
  modifiés.
- **Ce n'est pas « sûr à 100 % » :** personne ne peut le garantir pour une modification non prévue
  par Sony sur un boîtier jailbreaké, validée sur un seul appareil. Les risques connus sont faibles
  et chacun a un garde-fou ([docs/12](docs/12-retour-arriere-et-securite.md)).
- Le patch du menu natif (`menu-raw`) ne vit qu'en RAM : un redémarrage l'efface.

---

## Comment ça marche (en bref)

Quand tu mets le type de fichier à `02`, la chaîne de capture écrit un ARW — cette valeur n'est
**pas** filtrée par le menu. Si le menu du HX400V ne *propose* pas le RAW, c'est à cause d'un autre
verrou, propre au modèle : le menu Qualité lit un sélecteur de modèle (`0x01070316 = 0x11` sur ce
boîtier) et choisit une liste d'entrées sans les lignes RAW. Écrire le type de fichier directement
contourne complètement le menu. Chaîne complète, adresses et désassemblage :
[docs/04](docs/04-analyse-complete.md) et [docs/10](docs/10-fonctionnement-et-reproduction.md).

---

## Documentation

L'analyse de rétro-ingénierie détaillée est dans `docs/` :

| # | Document |
|---|---|
| 01 | [Résultat et preuves](docs/01-resultat-et-preuves.md) |
| 02 | [Prérequis et connexion](docs/02-prerequis-et-connexion.md) |
| 03 | [Activer le RAW](docs/03-activer-le-raw.md) |
| 04 | [Analyse complète](docs/04-analyse-complete.md) |
| 05 | [Journal du test en direct](docs/05-journal-du-test-live.md) |
| 06 | [Logs, trace et commandes de test](docs/06-logs-trace-et-testcmd.md) |
| 07 | [Limites et pistes](docs/07-limites-et-pistes.md) |
| 08 | [Méthodes de rétro-ingénierie](docs/08-methodes-de-retro-ingenierie.md) |
| 09 | [Index des adresses](docs/09-index-adresses.md) |
| 10 | [Fonctionnement et reproduction](docs/10-fonctionnement-et-reproduction.md) |
| 11 | [RAW sans perte](docs/11-raw-sans-perte.md) |
| 12 | [Retour arrière et sécurité](docs/12-retour-arriere-et-securite.md) |
| 13 | [RAW dans le menu natif](docs/13-raw-au-menu-natif.md) |
| 14 | [Menus cachés](docs/14-menus-caches.md) |
| 15 | [Déclencheur à distance](docs/15-declencheur-a-distance.md) |
| 16 | [HDR et RAW](docs/16-hdr-et-raw.md) |

Aussi : [tools/README](tools/README.md) (les scripts), [analyses/README](analyses/README.md) (les
rapports d'analyse d'origine), `tests/` (tests hors ligne contre un faux boîtier).

---

## Ce qui n'est **pas** dans ce dépôt (volontairement)

- **Aucun firmware Sony**, aucune bibliothèque extraite (`.so`, `.elf`), aucune clé.
- **Aucun `Backup.bin`** ni export du backup : il contient des données propres à chaque boîtier.
- **Aucune photo** en dehors des images de preuve que tu ajoutes dans `docs/images/`.

Les adresses et valeurs citées proviennent de l'analyse du firmware 2.10. Pour refaire l'analyse
statique, il faut extraire ton propre firmware (les outils indiquent où ils l'attendent).

---

## Avertissement

Usage personnel, à tes risques. Le jailbreak et l'écriture de réglages internes ne sont pas supportés
par Sony. La recette ne **flashe rien** et n'écrit **aucun code** : elle change un réglage réversible.
Elle a été validée sur **un seul boîtier**, et seulement sur le firmware **2.10**. Sur un HX400V
jamais modifié, elle n'est pas encore prouvée seule (voir [docs/07](docs/07-limites-et-pistes.md)).

**Étiquettes de confiance** utilisées dans la doc : **[établi]** (vu en direct, ou adresse/octets
vérifiés), **[inféré]** (cohérent mais pas vérifié), **[non vérifié]** (hypothèse à tester),
**[avis]** (jugement).

## Licence

Copyright (C) 2026 Major. [GNU GPL v3](LICENSE), ou toute version ultérieure. Tu peux
utiliser, partager et modifier ce code et cette documentation. Si tu distribues une version
modifiée, tu gardes la même licence et tu fournis le code source. Sans garantie. Elle couvre le
code et la documentation de ce dépôt, pas le matériel Sony (qui n'y figure pas).
