# 15 — Déclencheur à distance, sans telnet, n'importe où

Étiquettes : **[établi]** · **[inféré]** · **[non vérifié]** · **[avis]**.

## En bref

- Le HX400V a une **télécommande Wi-Fi officielle**, « Commande via smartphone ». Le boîtier crée
  **son propre réseau Wi-Fi** : pas besoin de box, ça marche en pleine nature. **[établi : les
  applications et l'interface sont dans le firmware, §1]**
- **Pas de Bluetooth** sur ce boîtier : dans le firmware, le mot n'apparaît que dans les textes
  génériques d'Android (`SettingsProvider`) et dans une option de l'outil de test de la puce Wi-Fi
  (`athtestcmd`) ; aucune pile Bluetooth (ni BlueZ, ni HCI). **[établi pour ce qui a été cherché]**
- `tools/hx400v_declencheur.py` se sert de cette interface depuis un PC, un Steam Deck ou un
  téléphone Android (avec Termux) : une page avec un gros bouton, le zoom, la visée en direct, un
  retardateur et un intervallomètre ; ou la ligne de commande.
- Il **n'utilise pas le jailbreak** : il parle à l'interface officielle de Sony, comme l'appli.
- **Jamais encore utilisé dans le bon mode sur le vrai boîtier.** Testé contre un faux boîtier
  (48 contrôles) et dans un navigateur. L'essai du 7 décembre n'a pas ouvert « Commande via
  smartphone » : il a lancé le serveur à la main, sur le réseau local, sans succès (§5).
  Si la recherche échoue : `diagnostic` (§3) montre chaque étape.

## 1. Ce que contient le firmware 2.10

| Élément | Où | Rôle |
|---|---|---|
| `SmartRemote.apk` | `n16`, applications | l'application « Commande via smartphone » |
| `ScalarAHotspot.apk` | `n16`, applications | le boîtier en point d'accès Wi-Fi |
| `ScalarWebAPIDdService.apk` | `n16`, applications | publie la description du boîtier (`X_ScalarWebAPI_ActionList_URL`…) |
| `urn:schemas-sony-com:service:ScalarWebAPI:1`, `/DmsRmtDesc.xml` | `libNetCommon.so` | identifiant de recherche (SSDP) et description |
| `orb-server -f /usr/share/network/remotecontrol -p 10000` | `/bin/WebApiLauncher.sh` | le serveur de l'interface, **port 10000** |
| table des commandes de `orb-server` | `/bin/orb-server` | `startRecMode`, `stopRecMode`, `actTakePicture`, `awaitTakePicture`, `actZoom`, `startLiveview`, `stopLiveview`, `setSelfTimer`, `setShootMode`, `setPostviewImageSize`, `startMovieRec`, `stopMovieRec`, `getEvent`… |
| `actTakePicture`, `actFormatStorage`, `actShutdown`… | `libInfraWebApi.so` | implémentation (liste plus large que celle d'`orb-server`) |

**[établi, statique]** : chaînes relevées dans les fichiers. Le port de l'interface, **10000**, est
dans le script de lancement ; l'adresse IP du boîtier sur son propre Wi-Fi n'est pas écrite dans le
firmware : l'outil la lit dans la description que publie le boîtier, ou l'essaie (§3).

## 2. Utiliser le déclencheur

1. Sur le boîtier : MENU → « Commande via smartphone ». Il affiche le nom de son réseau Wi-Fi et
   son mot de passe.
2. Connecte le PC, le Steam Deck ou le téléphone à ce réseau.
3. Lance :

```bash
python3 -I tools/hx400v_declencheur.py
```

La page s'ouvre (`http://127.0.0.1:8766/`) :

- **Déclencher**, avec un retardateur (2, 5 ou 10 s, compté sur l'appareil qui pilote) ;
- **Visée** en direct, zoom **−** / **+** ;
- **Série** : N photos toutes les S secondes, avec un bouton Arrêter ;
- **Dernière photo** : la copie réduite envoyée par le boîtier.

En ligne de commande :

```bash
python3 -I tools/hx400v_declencheur.py photo
```

```bash
python3 -I tools/hx400v_declencheur.py photo --nombre 20 --intervalle 10 --telecharger copies
```

```bash
python3 -I tools/hx400v_declencheur.py info
```

Si le boîtier n'est pas trouvé, en lecture seule (rien n'est déclenché) :

```bash
python3 -I tools/hx400v_declencheur.py diagnostic
```

La photo est enregistrée **sur la carte** par le boîtier, avec ses réglages. L'outil ne reçoit
qu'une copie réduite (« postview »).

**Sur un téléphone** : Android avec Termux (paquet `python`), en copiant le dossier `tools/`. Sur un
iPhone, pas de Python simple : utiliser l'appli Sony. **[avis, non essayé]**

## 3. Comment ça marche

1. **Recherche** : l'outil envoie une requête SSDP (`ST: urn:schemas-sony-com:service:ScalarWebAPI:1`)
   depuis **chaque** interface réseau de la machine, lit l'adresse de la description (`LOCATION`),
   puis y trouve l'adresse du service `camera`. Sans réponse, il essaie lui-même la passerelle, le
   `.1` du réseau de chaque interface, puis `192.168.122.1` et `10.0.0.1` : la description sur le
   port `64321` (habituel chez Sony, **non vérifié**), puis l'interface sur `10000` (**établi**,
   script de lancement) et `8080` (autres modèles). On peut aussi donner l'adresse :
   `--camera URL`. Chaque échec est noté et affiché si le boîtier n'est pas trouvé.
   Jusqu'au 7 décembre, l'adresse de secours utilisait le port 8080 : faux pour le HX400V.
   Les requêtes HTTP ignorent les proxys du système (`http_proxy`), qui empêcheraient d'atteindre le
   boîtier.
2. **Commandes** : requêtes JSON (`{"method": …, "params": […], "id": n, "version": "1.0"}`).
   L'outil demande la liste des commandes disponibles, passe le boîtier en mode prise de vue
   (`startRecMode`) si besoin, et en mode photo (`setShootMode`) s'il était en vidéo.
3. **Déclenchement** : `actTakePicture` renvoie l'adresse de la copie réduite. Si le boîtier répond
   « prise longue » (code `40403`), l'outil attend avec `awaitTakePicture`.
4. **Visée** : `startLiveview` donne l'adresse d'un flux ; chaque paquet a un en-tête commun de
   8 octets (`0xFF`, type), un en-tête de 128 octets (code `24 35 68 79`, taille, bourrage), puis
   une image JPEG. La page reçoit ces images à la suite. `stopLiveview` quand la page se ferme.

Les étapes 2 à 4 suivent le format public de l'interface de Sony, et les noms des commandes ont été
relevés dans `orb-server` (§1). **[établi pour les noms ; le reste n'a pas encore été essayé sur le
boîtier]**

## 4. Garde-fous

- **Liste fermée de commandes** : prise de vue, zoom, visée, mode, lecture d'état. Tout le reste est
  refusé par l'outil avant d'être envoyé : jamais `actFormatStorage` (formatage de la carte),
  `actShutdown`, `setCurrentTime` ni aucun réglage d'image.
- **Adresses vérifiées** : l'interface trouvée doit être sur une adresse IPv4 privée et sur la même
  machine que sa description ; les adresses d'images et de visée doivent être sur le boîtier.
- **Tailles bornées** : réponses (1 Mio), images (4 Mio), description (64 Kio). Pas d'analyseur
  XML : la description est lue par expressions régulières.
- **Page locale** : comme le panneau, elle n'écoute que sur `127.0.0.1`, exige un jeton tiré au
  lancement et un en-tête `Host` local.

## 5. L'essai du 7 décembre (fait par un autre agent)

D'après `analyses/PASSATION-CLAUDE.md` : boîtier sur le réseau local, telnet ouvert. Le
script `WebApiLauncher.sh` a été rejoué deux fois à la main. `orb-server` restait vivant, mais
sans port en écoute (`/proc/net/tcp` : seulement 23 et 5555). Connexion refusée sur le port 10000,
aucune réponse à la recherche SSDP. **[établi par cet essai]**

Ce qui n'a pas été fait : ouvrir **MENU → « Commande via smartphone »** sur le boîtier. C'est ce mode
qui crée le réseau du boîtier, et très probablement lui qui met le serveur en écoute. **[inféré]**
Il coupe le réseau local, donc la session telnet : il faut l'essayer sans telnet.

## 6. À vérifier sur le boîtier

| Question | Pourquoi |
|---|---|
| La recherche trouve-t-elle le boîtier ? Sinon, quelle adresse ? | Les adresses de secours sont celles d'autres modèles Sony ; `diagnostic` le dira |
| Une photo déclenchée à distance est-elle en RAW+JPEG sur la carte ? | Le mode « Commande via smartphone » a son propre écran ; il peut imposer ses réglages |
| Visée et zoom | Commandes présentes dans `orb-server`, jamais essayées |
| Autonomie | Le Wi-Fi consomme ; prévoir une batterie de rechange pour une longue série |

## 7. Un bouton Bluetooth (idée, pas fait)

Le boîtier n'a pas de Bluetooth, mais un petit relais peut faire le lien : un bouton Bluetooth
parle à une carte ESP32, qui est connectée au Wi-Fi du boîtier et envoie les mêmes requêtes que
l'outil (`startRecMode`, puis `actTakePicture`). **[avis]**

## 8. Télécommande filaire

Le boîtier a une prise multi/micro-USB. Les télécommandes filaires de Sony (type RM-VPR1) utilisent
ce genre de prise, mais la compatibilité du HX400V n'est pas vérifiée ici. **[non vérifié]**
