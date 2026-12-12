# 05 — Journal du test en direct (6 décembre 2026)

Déroulé dans l'ordre, impasses comprises : elles évitent de refaire les mêmes erreurs.

## 1. Préparation hors appareil

- `raw_exfine_live.py selftest` contre le firmware 2.10 extrait : octets `1e 2b` (`cmp r3,#0x1e`) à
  l'offset `0x108cb0` de `CautionConfig.so`, et `12 f4 70 2f` (`tst.w r2,#0xf0000`) à `0x108cc4`.
  La cible correspond à l'analyse. **[établi]**

## 2. Trouver le boîtier

- Le PC n'avait qu'une interface filaire, sur un autre sous-réseau que le boîtier. L'adresse
  d'exemple `192.168.0.30` : « No route to host ». Balayage du `/24` sur les ports 23 et 5555 : rien.
- Une antenne Wi-Fi a été ajoutée au PC et jointe au même réseau local que le boîtier. Aucun point
  d'accès propre au boîtier (`DIRECT-…`) n'était visible.
- Nouveau balayage : **le boîtier répond sur 23 et 5555** (dans le guide, l'exemple reste
  `192.168.0.30`). Il était client du réseau local ; il n'était probablement pas en ligne lors du
  premier balayage. **[inféré]**

## 3. Lecture seule (`probe`)

```
process 144, CautionConfig.so mappee : [('0x77fe000','0x7977000','0x0'), ...]
octet live @ 0x7906cb0 (dec 126905520) : 1e2b  -> liste Type02 (d'origine : Fine/Standard)
```

- `bk` : « not found ». La commande s'appelle **`bk.elf`** ; l'outil a été corrigé.
- Valeurs relues : type de fichier `00`, qualité `01`, sélecteur `11`. Tout concorde avec l'analyse
  statique. **[établi]**

## 4. Le boîtier s'endort (deux fois)

- Après quelques minutes, plus de telnet ni d'adb. Réveiller le boîtier ne suffisait pas : la session
  réseau était tombée et le boîtier n'avait plus d'entrée ARP.
- Une surveillance en tâche de fond (balayage toutes les 10-12 s) a été lancée. La première a expiré
  au bout de ~8 min. La seconde a vu revenir `192.168.0.30` après que la fonction réseau du boîtier a été
  relancée.
- Leçon : relancer la fonction réseau, couper l'extinction automatique.

## 5. Voie 1 : patch mémoire du sélecteur de liste — échec instructif

```
process 144 ; octet live @ 0x7906cb0 : 1e2b
dd ... of=/proc/144/mem bs=1 seek=126905520 count=1
1+0 records in / 1+0 records out
apres ecriture @ 0x7906cb0 : 002b
```

- L'écriture a pris (relue `002b`), un seul processus mappe la bibliothèque.
- **Le menu Qualité est resté sur Fine/Standard**, même après réouverture.
- Diagnostic : la logique du sélecteur a été relue sur le firmware et elle est bien celle attendue.
  Explication la plus probable : le menu est construit une fois puis gardé (voir
  [04 §3.2](04-analyse-complete.md)). **[inféré]**

## 6. Voie 2 : écrire directement le type de fichier — succès

Avec l'accord explicite de l'utilisateur pour une écriture persistante :

```
bk.elf w 1070013 02 -> id:01070013 size:1 data:02,
bk.elf s 0 -> done
APRES : filetype (0x01070013) -> 02
```

- La recherche de `DCIM` depuis le shell telnet n'a rien trouvé, et le listage de
  `/android/mnt/sdcard` a échoué faute de `head`. **adb** a vu la carte sous
  `/mnt/sdcard/DCIM/100MSDCF`.
- Référence avant la photo : 17 `.JPG`, dernier `DSC05211.JPG`, aucun `.ARW`.
- Un essai de trace des logs (`trace --tag avant`) a échoué : « `tail: not found` », « `wc: not
  found` ». Sans importance pour le résultat.

## 7. Le déclenchement

Après la photo :

```
DSC05212.ARW  DSC05212.JPG   ...   DSC05217.ARW  DSC05217.JPG
```

- `DSC05217.ARW` rapatrié par adb : 21 319 808 octets, en-tête `II*\0`, chaînes `SONY` /
  `DSC-HX400V v2.10`.
- L'écran du boîtier affiche **« RAW+J »**.
- Le type de fichier relu vaut toujours `02` ; le patch mémoire (inerte) est toujours en place.

## 8. Redémarrage

L'utilisateur a redémarré le boîtier et a constaté que **le RAW tient**. **[établi]** La façon de le
vérifier n'a pas été notée. Un second ARW, `DSC05218.ARW` (14:13:31), figure dans l'analyse de
l'utilisateur ; on ne sait pas s'il a été pris avant ou après ce redémarrage.

Un redémarrage recharge `im.elf` depuis la mémoire interne : le patch mémoire a forcément disparu
**[inféré, non relu]**. Si le RAW tient malgré cela, c'est que ce patch n'y était pour rien.

## État du boîtier en fin de session

| Réglage | Valeur |
|---|---|
| `0x01070013` type de fichier | `02` (RAW+JPEG), persistant |
| `0x01070014` qualité | `01` (Fine), inchangé |
| `0x01070316` sélecteur | `11`, inchangé (jamais écrit) |
| Patch mémoire `CautionConfig.so` | effacé par le redémarrage (attendu, non relu) |
| Budgets RAW `0x00050088` / `0x000501bc`, gate `0x003c03b4` | non relus ce jour-là (boîtier hors réseau) ; valeurs des essais de novembre peut-être toujours en place |
| Fichiers temporaires | vidages ulogio dans `/tmp/ulog_avant`, et `/tmp/_rb.bin` / `/tmp/_wb.bin` du patch. `/tmp` est une partition vfat de la **mémoire interne** (`/dev/nflasha10`), pas de la RAM : fichiers inoffensifs mais persistants, à effacer avec `rm -rf /tmp/ulog_* /tmp/_rb.bin /tmp/_wb.bin` |
