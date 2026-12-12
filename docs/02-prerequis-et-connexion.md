# 02 — Prérequis et connexion au boîtier

## Le boîtier

| | |
|---|---|
| Modèle | Sony DSC-HX400V (bridge, capteur 1/2,3" de 20 Mpx) |
| SoC | Sony CXD90014 (famille BIONZ X) |
| Firmware testé | **2.10** uniquement |
| Logiciel | deux ensembles sur le même SoC : **n15** (Linux, noyau 3.0.27, prise de vue, processus `im.elf`) et **n16** (Android Gingerbread, donc la branche **2.3** ; le rapport d'architecture écrit « 2.4 », numéro qui n'a pas existé, non revérifié sur le boîtier), monté sous `/android` et visible depuis le shell telnet |

## Le jailbreak (prérequis)

Le boîtier doit déjà être ouvert par **OpenMemories: Tweak** (version 0.11 sur le boîtier de
référence). L'app s'ouvre dans la liste des applications du boîtier. Onglet **Developer** :

1. **Enable Wi-Fi.** Le boîtier rejoint le Wi-Fi du routeur. C'est ce Wi-Fi qui lui attribue une
   adresse. Sans cette case, les outils n'ont rien à joindre.
2. **Enable Telnet.** Tweak ouvre un shell root sur le **port 23**. Les outils de ce dépôt
   (`panneau.sh`, `raw_exfine_live.py`) passent par là : `bk.elf` tourne dans ce shell, côté n15,
   là où tourne `im.elf`.
3. **Enable ADB.** Tweak ouvre **adb sur le port 5555**, côté Android. Il sert à voir la carte
   (`/mnt/sdcard/DCIM/100MSDCF/`). Le RAW lui-même s'active par le telnet, pas par adb.

Allonge le délai d'extinction automatique du boîtier : la veille coupe le Wi-Fi, donc le telnet
et l'adb avec lui.

Ce dépôt ne décrit pas l'installation de Tweak : elle se fait avec les outils du projet OpenMemories
(installation d'application PMCA sur le boîtier). **[inféré : non refait pendant cette session]**

## Réseau : l'adresse n'est pas fixe

`192.168.0.30` dans les commandes est **un exemple**. C'est l'adresse qu'un routeur a donnée au
boîtier le 6 décembre 2026. La tienne dépend du réseau : un autre routeur, un autre jour, une autre
adresse. Le boîtier ne choisit pas `192.168.0.30`. Le Wi-Fi la lui fournit quand la case Wi-Fi de
Tweak est cochée et qu'il est connecté au même réseau que le PC.

Pour la trouver : la liste des clients du routeur, ou le balayage plus bas. Puis remplace
`192.168.0.30` dans chaque commande.

Ce qui a marché le 6 décembre :

- Boîtier et PC sur le même Wi-Fi. Telnet 23 et adb 5555 répondaient sur l'adresse attribuée.
- Le PC a trouvé le boîtier une fois connecté lui aussi à ce Wi-Fi (une antenne Wi-Fi a été ajoutée
  pendant la session). Qu'une connexion filaire seule au même routeur suffise n'a pas été vérifié.
  **[non vérifié]**
- Les sessions de novembre lisaient et écrivaient le backup avec le **mode service de pmca-console**
  (`bk r` / `bk w`), d'après `HX400V-ARCHITECTURE.md` §2. Le 6 décembre, tout est passé par le shell
  telnet et `bk.elf`.

Trouver le boîtier sur le réseau (balayage du port telnet sur un `/24`) :

```bash
python3 -I -c "
import socket,concurrent.futures as cf
def chk(ip):
    try: socket.create_connection((ip,23),timeout=1).close(); return ip
    except Exception: return None
with cf.ThreadPoolExecutor(200) as ex:
    print([r for r in ex.map(chk,['192.168.0.%d'%i for i in range(1,255)]) if r])
"
```

Adapte `192.168.0.` à ton réseau.

## Particularités qui font perdre du temps

### La veille coupe tout

Le boîtier se met en veille vite. **La session réseau tombe avec lui**, et telnet/adb deviennent
injoignables (« No route to host »). Réveiller le boîtier (demi-pression) **ne suffit pas** : il faut
**relancer sa fonction réseau**, celle par laquelle Tweak expose telnet. Pendant les essais, couper
l'**extinction automatique** dans le menu. **[établi]**

### La busybox est minimale

Dans le shell telnet, `head`, `tail` et `wc` répondent « not found » ; `which` ne trouve rien, pas
même `bk.elf` qui est pourtant dans `/usr/bin`. **[établi]** La présence de `strings` n'a pas été
vérifiée. `grep`, `ls`, `cat`, `dd` et `mount` fonctionnent. Faire le tri côté PC.

Le 9 décembre : c'est **BusyBox 1.13.4** (2012), 92 fonctions. Pas d'`od`, d'`hexdump`, de `base64`,
d'`awk`, de `tr` ni de `printf`. Certaines fonctions existent sans être liées : `busybox wc`,
`busybox cmp`, `busybox sort`. Son `dd` ne connaît pas `conv=`. Les outils lisent la mémoire avec
`busybox cmp -l - /dev/zero` (position et valeur octale de chaque octet non nul). **[établi]**

### La commande backup s'appelle `bk.elf`

Pas `bk`. Elle est dans `/usr/bin` (dans le `PATH`) :

```
usage: bk command [command-option-and-arguments]
r   read backup data
w   write backup data
l   list backup data
s   sync backup data
```

Exemple de lecture :

```
/ # bk.elf r 1070013
id:01070013 size:1 data:
00,
```

L'identifiant s'écrit sans `0x` ni zéros de tête (`1070013` pour `0x01070013`) ; la forme
`0x01070013` est acceptée aussi. **[établi]**

### Accéder à la carte mémoire

- **Par adb** : `/mnt/sdcard/DCIM/100MSDCF/`. C'est ce qui a servi pendant la session. **[établi]**
- **Depuis le shell telnet** : `mount` montre un montage FUSE `FuFsys on /android/mnt/sdcard`. Mais
  `find /android -maxdepth 4 -iname DCIM` n'a rien trouvé, et le listage du dossier a échoué faute
  de `head`. L'accès à la carte depuis telnet n'est donc **pas confirmé**. **[non vérifié]**
- La carte n'apparaît pas comme périphérique bloc monté (`/dev/mmc…`) dans `mount`.

```bash
adb connect 192.168.0.30:5555
```

```bash
adb -s 192.168.0.30:5555 shell ls /mnt/sdcard/DCIM/100MSDCF/
```

Le transfert par adb tourne à environ **0,6 Mo/s** (un ARW de 21 Mo ≈ 35 s). Pour plusieurs
fichiers, lire la carte directement sur le PC est plus rapide.

### Deux interfaces sur le même sous-réseau

Si le PC a une interface filaire et une interface Wi-Fi sur le même `/24`, le noyau peut choisir la
mauvaise pour joindre le boîtier (entrée ARP « INCOMPLETE » sur l'interface filaire). Pendant la
session, le vrai problème s'est avéré être le boîtier hors réseau (veille), mais garder ce piège en
tête. **[établi pour le symptôme, inféré pour la cause]**

## Ce que le PC doit avoir

- Python 3 (les scripts n'utilisent que la bibliothèque standard).
- `adb` pour lire la carte.
- Pour l'analyse statique seulement : rizin, Ghidra, readelf, et ton propre firmware extrait (voir
  [08](08-methodes-de-retro-ingenierie.md)).
