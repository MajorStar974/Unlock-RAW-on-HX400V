# Étape 1 — propagation de `0x01070013` et mode opératoire

Pas de flash. Pas de clé. Les conclusions déjà verrouillées ne sont pas reprises, sauf le raccord aux adresses demandées.

Balayage BL sur tout `libObj.so` (décodeur vérifié sur le `bl` connu `0x67c9d4` → `0x6789a4`).

---

## 1. Graphe, avec ce qui est prouvé

```
backup 0x01070013
        │
        ├─ lecture inconditionnelle
        │    pvt_ActionSetInitLiro
        │    libObj.so 0x67c968
        │    0x67c9be  ldr = 0x01070013
        │    0x67c9c4  blx 0x199e80          GetEep, pas de cmp
        │    0x67c9d0  str [sp]              argument type
        │    0x67c9d4  bl  0x6789a4          pvt_SetStillFormatCmd
        │
        │    Aucun BL vers 0x67c968 dans libObj.so.
        │    Aucun pointeur 0x67c968 / 0x67c969 dans le fichier.
        │    La chaîne « pvt_ActionSetInitLiro » (0xf030ba) n’a qu’un usage :
        │    le log d’entrée de cette fonction. Elle n’est pas une table de dispatch.
        │
        └─ lecture seulement si la taille demandée vaut 4
             pvt_ActionSetStillFormat
             libObj.so 0x678bcc
             0x678c2c  cmp r3, #4
             0x678c2e  beq 0x678cea
             0x678d08  ldr = 0x01070013
             0x678d0e  blx 0x199e80
             0x678d26  cet octet devient [sp]
             0x678d2a  bl  0x6789a4

pvt_SetStillFormatCmd  libObj.so 0x6789a4
        0x678ac4  mov r1, sb          sb = type reçu
        0x678aca  bl  0x6552a2        traducteur
        0x6552a2  accepte 0, 1 et 2 ; pas de clamp de 2 vers 0
        message 0x957b

libmpr.so 0x6ef23a  octets « .ARW »
        pas un appel direct depuis 0x6552a2
        six sites utilisent ce suffixe (0x327a84, 0x348e26, 0x349e3c,
        0x50f778, 0x6810be, 0x68920a)
```

Appelants directs, fichier entier :

| Fonction | Adresse | Appelée depuis |
|---|---|---|
| `pvt_SetStillFormatCmd` | `0x6789a4` | `0x678d2a` et `0x67c9d4` seulement |
| `pvt_ActionSetStillFormat` | `0x678bcc` | `0x67dca6` seulement |
| `pvt_ActionSetInitLiro` | `0x67c968` | aucun `bl` / `blx` |

`0x67dca6` est un cas d’un aiguillage (`0x67dc80`–`0x67dcbe` : plusieurs `bl` puis `b 0x67de4c`). L’argument `r5` vient de cet aiguillage, pas de `0x01070013`.

Autre lecture du même octet, qui ne va pas à `0x6789a4` :

`0x77de68` lit `0x01070013` via `0x77ce92` → `0x199e7c` et retourne l’octet. Appelé à `0x77f968` et `0x781920`. Là, `cbz r0` distingue 0 et non-nul. Ce n’est pas un passage de la valeur 2 au traducteur, et ce n’est pas un clamp vers 0.

Écriture de la valeur : parmi les six occurrences de la constante `0x01070013` dans `libObj.so`, les usages sont une lecture (`0x678d08`, `0x67c9be`, `0x77de74`) ou le stockage de l’identifiant dans une table (`0x674b86`, `0x67602a`, `0x79b1d4`). Aucun de ces sites n’écrit l’octet `00` par-dessus la valeur.

### Conséquence pour l’étape 1

Confirmé : si `pvt_ActionSetInitLiro` s’exécute, l’octet arrive tel quel à `0x6789a4`, et 2 n’est pas rejeté par `0x6552a2`.

Confirmé : sur le chemin menu `0x67dca6` → `0x678bcc`, l’octet n’est lu que lorsque la taille vaut 4. Une photo dont la taille n’est pas 4 n’envoie pas `0x01070013` au traducteur.

Incertain : `InitLiro` n’a pas d’appelant direct. On ne peut pas affirmer qu’il tourne au boot ou au déclenchement.

Donc un essai « écrire 02, pas de `.ARW` » ne distingue pas « l’argument est resté 0 » de « le Bayer a été jeté ». L’étape 1 reste utile : l’apparition d’un `.ARW` serait concluante. Son absence ne l’est pas.

---

## 2. Ce que le « writer ARW » montre vraiment

`libmpr.so` `0x6ef23a` est le suffixe `.ARW`. Juste avant, en rodata : `\DCIM\%3ldMSDCF\DSC0%04ld.MPO` puis `\DCIM\%3ldMSDCF\DSC0%04ld.ARW`.

Les six renvois pointent sur `.ARW`, pas sur le début du `sprintf` DCIM. À `0x6810be` le code charge ce suffixe, appelle `0x72d9a`, et si `fp==1` pose un octet à `[r5+0x24]`. C’est un test d’extension, pas la création d’un fichier de prise de vue. Les cinq autres sites ne sont pas isolés comme writer de capture.

`0x78b59a` est dans un bloc d’erreurs de lecture :

`TIFF HEADER`, `APP1 TAGS`, `RAW TAGS`, `Err Required 0th IFD Tag is not`.

C’est un parseur IFD (ouvrir un RAW déjà là), pas la liste des tags écrits à la prise.

| Question | Réponse | Niveau |
|---|---|---|
| Bayer brut, TIFF+CFA, ou structure Sony ? | Le parseur connaît un TIFF avec tags RAW. Le fichier créé à la prise n’est pas montré. | incertain pour l’écriture ; confirmé pour la lecture |
| Tags effectifs, profondeur, ordre des octets | non présents dans ces chaînes | incertain |
| Taille de buffer et origine | non déduite de `0x6ef23a` | incertain |
| Nom `.ARW` prévu dans DCIM | la chaîne de format est là | confirmé |

Un `.ARW` qui apparaîtrait à l’étape 1 prouverait l’écriture. Son contenu resterait à mesurer.

---

## 3. Bayer au déclenchement JPEG

`rawMainCFAPattern` : un seul renvoi utile, `libObj.so` `0xd4f11e`, à côté de `RMSData.bin` (`0xd4f0f8`). C’est une ligne de log de dump. Rien ne la place dans le chemin qui émet `MSGID_SET_STILL_FORMAT_CMD`.

`sa_camdsp_bayer.bin` : le nom n’apparaît dans aucun ELF parcouru (`n15-all`, `n15-extra`). Le fichier est sur la partition `/sabin`. Aucun appel ARM par ce nom n’est prouvé.

`C_RAWDATA_CAP` : `libsencore.so` offset `0x1e60c`, dans une table de commandes d’ajustement. L’entrée voisine `C_DSPDATA_CAP` a le même préfixe `d7 01 03 00 04 04`, puis `4e` pour RAW et `4f` pour DSP. Même table dans `adjstctl.elf`. Ce n’est pas une commande du shell PMCA (`bk`, `pull`). Le paquet à envoyer n’est pas décodé. Pas de mode opératoire minimal fiable sur une caméra de série pour voir le buffer sans écrire un fichier.

Réponse : on ne sait pas si le Bayer est produit pendant une photo JPEG. Le code du chemin JPEG ne loggue pas `rawMainCFAPattern`. Aucun log de prise n’a été capturé. L’absence de `.ARW` après les essais précédents ne mesure pas ce buffer.

---

## 4. Mode opératoire étape 1

Voie recommandée : mémoire de réglages, mode service, déjà utilisée sur ce boîtier pour d’autres octets. L’APK caméra (n16) n’a pas de propriété RAW. Aucun fichier de config de boot ne contient `0x01070013`.

Prérequis : USB Auto, MSC quand l’écran le demande, batterie, les deux `Backup.bin` 2.10 d’origine toujours sur le disque. Ne pas lancer pendant que la carte est montée.

Procédure, à lancer seulement quand on décide l’essai :

1. `bk r 0x01070013` — noter l’octet (attendu `00`).
2. `bk unlock`
3. `bk w 0x01070013 02`
4. `bk r 0x01070013` — doit afficher `02` avant persistance.
5. `bk lock`
6. `bk s 0`
7. `bk r 0x01070013` — doit rester `02`.
8. Quitter, débrancher, prise de vue (pas le lecteur), une photo.
9. Rebrancher MSC. Relire `0x01070013`. Lister `DCIM/100MSDCF` pour un `DSC*.ARW` à côté du nouveau `.JPG`.

Retour : mêmes commandes avec `00`, puis `bk s 0`. Ou restaurer le `Backup.bin` d’avant tout essai.

Risque : bas pour le firmware (aucun flash). Effet de bord possible : `0x77f968` traite un octet non nul autrement que zéro. Réversible.

Voie de secours : il n’y en a pas de plus sûre. Le shell de mise à jour écrit une partition. On ne s’en sert pas pour cet octet.

### Ce qu’on peut observer, et ce qu’on ne peut pas

| Observable | Moyen actuel | Concluant ? |
|---|---|---|
| Valeur de `0x01070013` avant / après la photo | `bk r` | oui pour « qui réécrit l’octet » |
| Fichier `.ARW` | carte, lecture seule | oui si le fichier apparaît |
| `recMode` à `0xb47c74` | log `MonCtrl` | pas de capture USB prouvée |
| `rawMainCFAPattern` | même log | pas branché sur la prise JPEG |
| Buffer via `C_RAWDATA_CAP` | table d’ajustement `0x044e` | protocole non décodé, ne pas s’en servir comme critère |

Sans le log de l’argument de `0x6789a4`, un échec « JPEG seul » est non concluant. Le dire avant l’essai, pas après.

---

## 5. Arbre

| Observation | Suite |
|---|---|
| Un `.ARW` est sur la carte et s’ouvre | étape 1 suffisante. Pas d’étape 2. |
| Un `.ARW` est là et ne s’ouvre pas | mesurer le fichier (taille, TIFF, CFA). Pas de flash. |
| L’octet revient à `00` et pas de `.ARW` | quelque chose le réécrit. Chercher l’écriture. Le candidat menu est le chemin `0x67dca6`, qui ne passe par cet octet que si la taille vaut 4. Pas de flash tant que l’écrivain n’est pas nommé. |
| L’octet reste `02`, photo JPEG, pas de `.ARW` | non concluant. L’argument de `0x6789a4` n’a pas été vu. Hypothèse forte : la prise est passée par `0x678bcc` avec une taille différente de 4, donc sans lire `0x01070013`. Le patch minimal, plus tard, serait de forcer le type dans ce chemin (`0x678d1e`–`0x678d2a`), pas ailleurs. On ne le prépare qu’après une trace de cet argument. |
| Pas de log CFA et pas de buffer | on ne peut pas conclure que le DSP jette le Bayer. Ces deux observables ne sont pas disponibles. |

On n’abandonne pas le patch firmware sur un simple JPEG après l’écriture de `02`. On ne le lance pas non plus.

---

## 6. Confiance

| Point | Niveau |
|---|---|
| `InitLiro` copie `0x01070013` sans clamp vers `0x6789a4` | confirmé |
| `InitLiro` s’exécute au boot ou à la prise | incertain (aucun appelant) |
| Chemin menu `0x67dca6` lit cet octet seulement si taille == 4 | confirmé |
| `0x6552a2` laisse passer 2 | confirmé (déjà verrouillé, raccordé ici) |
| Un site de ce fichier réécrit l’octet à 0 pendant la prise | non trouvé |
| `0x6ef23a` est le suffixe `.ARW` ; le gabarit DCIM est voisin | confirmé |
| Ce suffixe est le writer de capture, avec tags et profondeur connus | incertain |
| `0x78b59a` parse un TIFF/RAW (erreurs IFD) | confirmé |
| `0x78b59a` écrit ces tags à la prise | non montré |
| `rawMainCFAPattern` loggé à chaque JPEG | non montré ; un seul site de log `0xd4f11e` |
| `sa_camdsp_bayer.bin` appelé en photo | incertain ; nom absent des ELF |
| `C_RAWDATA_CAP` utilisable tel quel pour voir le buffer | non ; entrée de table `libsencore.so` `0x1e60c` seulement |
| Étape 1 concluante si un `.ARW` apparaît | confirmé |
| Étape 1 concluante si la photo reste JPEG | non |
