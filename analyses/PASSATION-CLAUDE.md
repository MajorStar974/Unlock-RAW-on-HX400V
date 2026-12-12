# Passation — HDR + RAW, et déclencheur Wi-Fi

Fichier pour une **autre analyse**, sans la conversation qui l'a produit.
Date : 7 décembre 2026. Branche git : `relecture-corrections`.
Le récit déjà rédigé est [docs/16](../docs/16-hdr-et-raw.md). Ce fichier ajoute le détail
du désassemblage, l'état laissé sur le boîtier, et les questions ouvertes.

Étiquettes : **[établi]** vu sur le boîtier ou dans les octets · **[inféré]** · **[non vérifié]** · **[avis]**.

Ne pas committer de firmware, de `Backup.bin`, ni de `.so` extrait. Ne pas écrire
`0x01070316` (sélecteur de menu, lecture seule). `tools/raw_exfine_live.py` refuse tout
identifiant autre que `0x01070013` et `0x01070014` : l'écriture HDR a été faite avec
`bk.elf` directement.

## 1. Boîtier, au moment des essais

| | |
|---|---|
| Modèle | Sony DSC-HX400V, firmware 2.10, jailbreak OpenMemories (telnet root) |
| Réseau vu | boîtier sur le réseau local. L'adresse change : la relire avant chaque commande |
| Telnet | port 23, shell `#`, `bk.elf` dans `/usr/bin` |
| adb | port **5555** (`/proc/net/tcp` : `00000000:15B3`), pas 23 |
| RAW | `0x01070013 = 02` (RAW+JPEG), relu après l'écriture HDR |
| Qualité JPEG | `0x01070014 = 00` (Standard) au moment où le RAW a été remis, plus tôt le même soir |
| Budgets RAW | `0x00050088` et `0x000501bc` à `00000000`, gate `0x003c03b4` à `00` |
| HDR écrit | `0x01070775` : `01` → `05`, puis `bk.elf s 0`, relu `05` |

L'adresse IP change. La revérifier avant toute commande. Le boîtier s'endort et coupe le réseau.

Aucune photo n'a été prise après l'écriture HDR. On ne sait pas si l'écran affiche « HDR auto »,
ni si un `.ARW` sort encore. **[non vérifié]**

## 2. Ce que le menu contient déjà

Carte statique : `tools/data/menus-hx400v-v210.json`, famille `DRO_Auto_HDR`, une seule liste.

| Nœud | Propriété `0xf` |
|---|---|
| Off | 0 |
| DRangeOptimizer | 1 |
| AutoHDR | 7 |

`tools/map_menus.py` ne retient que la clé `0xf`. Les entrées de la liste `AutoHDR`
(auto, 1,0 à 6,0 EV) sont à `null` : leur valeur est ailleurs. **[établi pour l'absence de `0xf`]**

Autres noms, à ne pas confondre : scène `BackLightHDR` (valeur 11), effet `painterlyHDR`,
entraînement `DROadvBracket`, filtre Android `HDR_DEVELOP` dans `libcameraseq.so`.

## 3. `wrapperDroHdr.so` — lu sur le boîtier, pas dans le dépôt

Fichier : `/usr/lib/wrapperDroHdr.so`, 9 064 octets, ELF32 ARM. Copié le temps de
l'analyse, non conservé dans git. Pour le refaire : le boîtier n'a ni `od`, ni `base64`,
ni `strings`. `busybox ftpput` vers un FTP passif a fonctionné.

**Désassembler en Thumb.** `objdump -d` sans `--triple=thumbv7-none-eabi` lit ces octets
comme de l'ARM et invente des instructions. Les symboles utiles (adresses paires) :

| Symbole | Adresse |
|---|---|
| `convertValueToProcessValueId` | `0x15b4` |
| `isInhOn` | `0x1614` |
| `setDroHdr` | `0x1724` |
| `convertProcessValueIdToValue` | `0x1772` |
| `getDroHdr` | `0x17d0` |
| pool de littéraux | `0x1920` |

Imports : `WrapperSettingUtil::readBackup` (deux signatures), `isDualRecFeature`,
`CmnViewProcessDataMgr::getInstance`. Pas d'écriture backup dans cette bibliothèque.

### 3.1 `setDroHdr` n'écrit pas le backup

Il appelle `isInhOn`, puis `convertValueToProcessValueId`, puis la méthode virtuelle
`+0x38` de l'élément de modèle **`0x18`** (`movs r1, #0x18`). C'est le même genre d'appel
que `setValue` de la qualité d'image, qui, lui, vit dans `cmn_view_processDataMgr.so`.
**[établi]**

`convertValueToProcessValueId` fait `subs r1, #1` puis `tbb`. L'énumération 7 (nœud
Auto HDR) donne l'identifiant de processus **5**. L'énumération 1 donne **0**.
**[établi pour ces deux cas]** Le tableau `tbb` complet mérite d'être relu : certains
indices tombent sur le retour d'échec.

`convertProcessValueIdToValue` : l'identifiant de processus 5 redevient l'énumération **7**.
**[établi]**

### 3.2 `getDroHdr` lit trois endroits selon son 4e argument

| Argument | Lecture |
|---|---|
| 0 | élément de modèle `0x18` (valeur vive) |
| 2 | backup, choisi par `isDualRecFeature` |
| 9 | un autre couple de backups |

Pool `0x1920`, mots petit-boutistes :

| Adresse | Identifiant | Rôle vu dans `getDroHdr` | Taille lue par `bk.elf` le 7 déc. | Contenu lu |
|---|---|---|---|---|
| `0x1920` | `0x010707f6` | mode 2, si dual-rec | 4 | `00,01,01,00` |
| `0x1924` | `0x01070775` | mode 2, sinon | 1 | `01`, puis écrit `05` |
| `0x1928` | `0x01070507` | mode 9, si dual-rec | 4 | `00,01,00,00` |
| `0x192c` | `0x01070773` | mode 9, sinon | 1 | `0D` |

Seuls `0x01070775` a été modifié. Les trois autres sont intacts.

En mode 2, l'octet relu est étendu par `sxtb` puis traduit :

| Octet | Énumération écrite |
|---|---|
| 1 | 3 |
| 2 | 4 |
| 3 | 5 |
| 4 | 6 |
| 5 | 7 |
| 6 | 8 |

L'octet `05` est donc celui qui ressort comme l'énumération 7, le nœud Auto HDR.
L'octet `01` d'avant ressort comme 3, pas comme « arrêt » (0) ni comme l'optimiseur du menu (1).
**[établi pour la table ; le cran 3 n'a pas de nom de nœud dans la carte à trois entrées]**

En mode 9, `0x01070773 = 0x0D` tombe dans la branche qui écrit l'énumération `0x10`.
Ce n'est pas le choix HDR auto / DRO / arrêt. **[établi pour le branchement ; le sens de `0x10` est non vérifié]**

## 4. Écriture faite

```sh
bk.elf r 1070775     # 01
bk.elf r 1070013     # 02
bk.elf w 1070775 05
bk.elf s 0           # done
bk.elf r 1070775     # 05
bk.elf r 1070013     # 02
```

Retour : `bk.elf w 1070775 01` puis `bk.elf s 0`.

Limite : `setDroHdr` met à jour l'élément `0x18` en mémoire, pas cet octet. On a écrit la
copie que `getDroHdr` lit en mode 2. On n'a pas prouvé que la prise de vue, ni l'écran,
relisent `0x01070775` sans redémarrage. **[non vérifié]**

`cmn_view_processDataMgr.so` fait 590 000 octets sur le boîtier (`/usr/lib/`). Il n'a pas
été désassemblé. C'est lui qui doit dire quel octet l'élément `0x18` écrit vraiment, et
s'il remet aussi le type de fichier à `00`, comme le fait le menu Qualité.

## 5. Déclencheur Wi-Fi — deux essais, aucun déclenchement

Outil : `tools/hx400v_declencheur.py`. Doc : [docs/15](../docs/15-declencheur-a-distance.md).
Il n'a encore jamais pris de photo sur ce boîtier.

`/usr/bin/WebApiLauncher.sh` fait :

```sh
busybox killall orb-server
LD_LIBRARY_PATH=/usr/glib orb-server -f /usr/share/network/remotecontrol -p 10000 -D -1 &
```

`/usr/share/network/remotecontrol/index.html` publie :

```text
http://<hôte>:10000/sony/camera
http://<hôte>:10000/sony/guide
http://<hôte>:10000/sony/accessControl
```

Lancé deux fois depuis le shell telnet (pids 2925 puis 2956). Le processus restait
vivant, état `S`, sans socket d'écoute. `/proc/net/tcp` ne montrait que :

| Port | Hex | Service |
|---|---|---|
| 23 | `0017` | telnet |
| 5555 | `15B3` | adb |

`http://<adresse-du-boîtier>:10000/sony/camera` : connexion refusée. SSDP
`urn:schemas-sony-com:service:ScalarWebAPI:1` : aucune réponse.
`192.168.122.1` (adresse de repli de l'outil, réseau propre typique de Sony) : injoignable.
Le second essai a été fait alors que l'utilisateur disait être passé en prise de vue :
même résultat. Les deux processus ont été arrêtés (`busybox killall orb-server`).

**[établi]** Lancer `orb-server` sur le réseau local n'ouvre pas le port 10000.
**[inféré]** Le mode du menu « Commande via smartphone », qui crée le réseau du boîtier,
est ce qui publie ce port. Ce mode n'a pas été ouvert : il coupe le réseau local,
donc le telnet en cours.

L'outil n'envoie que `startRecMode`, `actTakePicture`, `awaitTakePicture`, `actZoom`,
`startLiveview`, `stopLiveview`, `getEvent`, `getShootMode`, `setShootMode`. Il ne règle
ni le HDR ni le RAW.

## 6. Suite proposée, dans cet ordre

1. Sur le boîtier, lire l'écran **DRO / HDR auto**. S'il ne dit pas HDR auto, rouvrir le
   menu ou redémarrer, puis relire `bk.elf r 1070775` et `bk.elf r 1070013`.
2. **Une** photo en vue par vue. Compter les fichiers. Relire les deux octets après.
   Grille déjà dans [docs/16 §3](../docs/16-hdr-et-raw.md).
3. Désassembler l'élément `0x18` de `cmn_view_processDataMgr.so` (Thumb). Chercher s'il
   écrit `0x01070775`, un autre identifiant, et s'il force le type de fichier à 0.
   Trouver les appelants de `getDroHdr` : qui passe 0, 2 ou 9.
4. Déclencheur : menu **Commande via smartphone**, l'ordinateur sur le Wi-Fi affiché, puis
   `python3 -I tools/hx400v_declencheur.py info`, puis **une** `photo`. Vérifier sur la
   carte si cette vue est RAW+JPEG. Le mode distant a peut-être ses propres réglages.

Les budgets RAW étaient à zéro au moment où `02` a été reposé et où l'écran a montré le
retour du RAW. Une photo de cette session n'a pas été comptée : ça ne prouve pas encore
qu'un `.ARW` sort avec ces budgets à zéro. **[non vérifié]**
