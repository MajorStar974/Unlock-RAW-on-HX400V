# `sa_camdsp_bayer.bin` — analyse statique

Extraction locale. Pas d’écriture de `0x01070013`. Pas de flash.

```
debugfs -R 'dump /sabin/sa_camdsp_bayer.bin /tmp/sabin-cmp/sa_camdsp_bayer.bin' nflasha15.ext2
size 595332
sha256 c9b9c483f16ba5b12c095cebfb54ae96f831f79c637889db731e99fb6c99ed89
head aa0a13910400000200040001040001000000000043414d4453505f42302e3030
CAMDSP_B0.00 at offset 0x14 (20)
bayer count inside the blob: 0
```

Le nom du fichier est l’entrée de répertoire ext2 à `0x319b218`. Il n’est pas dans le blob.

## Identité

Même enveloppe que les voisins. Les quatre fichiers commencent par `0x91130aaa`, `0x00000004` au second mot, magic ASCII à `+0x14`, second enregistrement à `+0x20`.

| Fichier | Taille | Mot à +8 | Magic +0x14 | Magic +0x34 |
|---|---|---|---|---|
| `sa_camdsp_bayer.bin` | 595332 | `0x01000400` | `CAMDSP_B0.00` | `CAMDSP_B0.00` |
| `sa_jpeg_enc_1unit.bin` | 22404 | `0x0100e001` | `SAJPGE_U0x02` | `JPGENC_U0x00` |
| `sa_jpeg_dec_1unit.bin` | 11012 | `0x0100e801` | `SAJPGD_U0x01` | `JPGDEC_U0x00` |
| `sa_frc2.bin` | 62084 | `0x01001500` | `SA_FRC2_0x00` | `FRC2____0x00` |

Entropie par blocs de 4 Kio : moyenne 5,60. Blocs > 7,2 : 0. Blocs < 5 : 17 sur 146. Ce n’est pas un flux chiffré ou compressé au sens « entropie ~8 ».

Chaînes ASCII de 6 caractères ou plus : 737. Les plus longues sont des suites de `.` (padding), par exemple 113 octets à `0x1c090`. Les suites qui contiennent des lettres (`MiKjLk:j>i1mVmPn9aTo2` à `0x7d470`, répétée) ne sont pas des noms. Les deux seules chaînes lisibles sont `CAMDSP_B0.00` à `0x14` et `0x34`.

Comptage brut de demi-mots qui ressemblent à un `push` Thumb avec LR : 72. À un `bl` Thumb : 2745. Ce sont des motifs d’octets, pas un flux désassemblé. Aucune séquence n’a été validée comme fonction ARM. Architecture du corps : non prouvée.

## Marqueurs cherchés dans le blob

| Marqueur | Présent | Offset | Contexte | Interprétation |
|---|---|---|---|---|
| `RGGB` `BGGR` `GRBG` `GBRG` | n | — | — | absent |
| LE `0x52474247` `0x42474752` `0x47524247` `0x47425247` | n | — | — | absent |
| `demosaic` `demosaick` `CFA` `cfaPattern` `rawMainCFAPattern` | n | — | — | absent |
| `bayer` / `Bayer` / `BAYER` | n | — | — | absent |
| `0x262800` | o, 1 | `0x13e37` non aligné | `00 34 26 00 00 28 26 00 00 f4 25 00` | chevauchement de champs voisins, pas une taille isolée |
| `0x1f4000` | o, 1 | `0x45987` non aligné | `02 a0 00 04 00 40 1f 00` | idem |
| `0x4b0000` | o, 64 | premier `0x18bfd` | `00 00 49 00 00 00 4a 00 00 00 4b 00` | suite `0x490000`, `0x4a0000`, `0x4b0000`, pas un buffer |
| `0x1440` (5184) | o, 4 | `0x7d196` et trois copies | `00 12 10 00 00 13 18 00 40 14 00 00 00 15 10 00` | mot dans une liste d’opcodes 0x12…0x17. `0x0f30` (3888) : 0 hit. Pas une paire largeur×hauteur |
| `0x3a9800` | n | — | — | absent |
| 40310784 et 30233088 | n | — | — | absents |

Aucun marqueur Bayer dans le blob.

## Ailleurs dans `nflasha15.ext2` (154075136 octets)

| Marqueur | Nombre |
|---|---|
| `RGGB` `BGGR` `GRBG` `GBRG` `demosaic` `demosaick` `cfaPattern` | 0 |
| `CFA` | 21, premier `0x159f018` |
| `rawMainCFAPattern` | 5, premier `0x66be0cd` |
| `.ARW` | 2, premier `0x7e0223a` |
| `sa_camdsp_bayer.bin` | 1 |

Les hits `CFA` / `rawMainCFAPattern` / `.ARW` sont les chaînes déjà cataloguées dans les ELF, pas un second blob avec une table de démosaïquage. Pas de retour vers une branche « blob Bayer » sur un autre fichier de `/sabin` : ces motifs n’y ont pas été trouvés comme patterns CFA.

## Verdict statique

**DSP de la même famille d’enveloppe que les blobs JPEG et FRC, sans marqueur Bayer dans le contenu.** Le seul lien avec Bayer est le nom de fichier dans `/sabin`.

Ce n’est pas « blob Bayer réel » : il manque et un pattern CFA, et une table de démosaïquage, et une taille de trame 5184×3888.

Ce n’est pas « non tranchable parce que compressé ou chiffré » : entropie moyenne 5,60, magic en clair.

Le corps n’est pas un ARM identifié. Ça n’ajoute pas de marqueur Bayer : les chaînes et les constantes cherchées sont lisibles et absentes.

## Arbre

Branche retenue : B. Les branches A et C ne s’appliquent pas à ce blob.

| Action | Prouverait | Difficulté | Risque | Réversible | Prérequis |
|---|---|---|---|---|---|
| Ne rien faire | Que ce blob ne sert pas de base à un essai | faible | aucun | oui | le présent relevé |
| Relire `r3` à `0x678c2a` et l’argument de `0x6789a4` pendant une photo | Si le type JPEG vient du paramètre `0x14d` sur une prise réelle | élevée | faible si lecture seule ; brick si on écrit le code pour tracer | selon la méthode | un log ou un crochet à ces adresses, pas dans les artefacts |
| Écrire `0x01070013` = `02` | Rien de rattaché à un appelant prouvé | faible | faible pour le firmware, réglage réversible | oui | ne pas le prendre pour une preuve |
| Chercher un chargeur de ce blob par nom dans les ELF | Déjà fait : 0 hit | fait | aucun | — | — |
| Patch firmware qui suppose que ce blob est le moteur Bayer | Pas de cible dans le blob | irréaliste comme suite de ce fichier | brick total si on flashait quand même | non | une preuve qui n’est pas dans ce blob |

Pas d’étape d’écriture de `0x01070013`. Le point à instrumenter avant tout essai sur l’octet reste la valeur comparée à 4 à `0x678c2a` et l’argument type à `0x6789a4`. Ce blob ne les éclaire pas.

## Confiance

| Point | Statut |
|---|---|
| Fichier 595332 octets, SHA-256 ci-dessus, magic à `0x14` | confirmé |
| Même famille d’en-tête que JPEG enc/dec et FRC | confirmé |
| Aucun marqueur Bayer listé dans le blob | confirmé |
| Les entiers 5184 / `0x4b0000` / `0x262800` sont des tailles de trame | non ; contextes ci-dessus |
| Le blob est exécuté en photo | non prouvé |
| Le nom dans `/sabin` désigne un démosaïquage | non prouvé |
| Patterns `RGGB` et `demosaic` absents de tout `nflasha15.ext2` | confirmé |
| `rawMainCFAPattern` présent dans l’image ext2 | confirmé, chaîne déjà connue, pas une table dans ce blob |
