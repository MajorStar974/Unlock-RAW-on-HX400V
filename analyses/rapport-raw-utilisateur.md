# Rapport des fichiers RAW Sony ARW

Examen des deux fichiers du dossier `testRaw`, le 6 décembre 2026. Les mesures viennent du contenu des fichiers : en-tête TIFF, EXIF, bande capteur décodée, et comparaison avec le JPEG de la même vue.

## Conclusion

`DSC05217.ARW` et `DSC05218.ARW` sont de vrais RAW Sony. Ce ne sont pas des JPEG renommés.

Chaque fichier contient une trame capteur Bayer 5280×3924, compressée avec l’algorithme Sony ARW (code TIFF 32767), plus deux petits JPEG d’aperçu. Le gros du fichier, 20 718 720 octets, est cette trame. Le JPEG complet de la même photo est un fichier à part, en 5184×3888.

La compression est le RAW Sony avec perte : les valeurs utiles tiennent sur 11 bits (0 à 2047), à raison d’environ un octet par photosite. Le tag annonce 12 bits. Ce n’est pas un RAW 14 bits non compressé.

Les deux vues sont propres : manuel, ISO 80, f/4, flash coupé. `DSC05217` approche le plafond du codage dans les hautes lumières (2,3 % des échantillons à 2000 ou plus). `DSC05218` garde davantage de marge (99e centile à 1650).

## Fichiers

| | DSC05217.ARW | DSC05218.ARW |
| --- | --- | --- |
| Taille | 21 319 808 octets (20,3 Mo) | 21 177 984 octets (20,2 Mo) |
| SHA-256 | `a8d99a2531b3d171c6ecac4f825806177a1711dd427fabca26616590433ab126` | `09358054b3c52aafdd7f3b7c0cf3cdc190faa0311f99651f8a04e324bb9d4abc` |
| Date de prise de vue | 2026-12-06 13:17:36 | 2026-12-06 14:13:31 |
| JPEG associé | `DSC05217.JPG`, 5 992 069 octets | `DSC05218.JPG`, 5 002 972 octets |
| SHA-256 du JPEG | `70bbd95ab936ceadef861d9f0f23bf15ff1a80b35529005609cd69bedb1a9281` | `aef0aa47f16e2c93e431a02a6d137f459d220cccf5f4fe1265656bf3505333b2` |

Le JPEG associé a la même seconde de prise de vue, le même boîtier et les mêmes réglages. C’est la version déjà développée de la même vue, pas une copie du RAW.

## Appareil

| Champ | Valeur |
| --- | --- |
| Marque | SONY |
| Modèle | DSC-HX400V |
| Logiciel | DSC-HX400V v2.10 |
| EXIF | version 2.30 |
| Orientation | normale |

Le HX400V est un bridge à capteur Exmor R 1/2,3", 20,4 millions de pixels utiles, zoom Zeiss 4,3–215 mm. La fiche Sony ne décrit que le JPEG pour les photos. Ces deux fichiers portent pourtant le modèle et le firmware de ce boîtier, et la trame interne est bien un ARW.

## Ce qui prouve que c’est un RAW

Un JPEG commence par les octets `FF D8`. Ces fichiers commencent par `49 49 2A 00`, soit un TIFF little-endian.

La première image du TIFF est un aperçu JPEG. La donnée photo est dans un sous-répertoire (tag `0x014A`) :

| Tag | Valeur | Sens |
| --- | --- | --- |
| Largeur × hauteur | 5280 × 3924 | trame capteur, bord compris |
| Bits par échantillon | 12 | valeur déclarée |
| Compression | 32767 | compression RAW Sony |
| Photométrie | 32803 | matrice de filtres colorés (CFA) |
| Échantillons par pixel | 1 | une mesure par photosite |
| Motif CFA | 2×2, valeurs 0, 1, 1, 2 | Bayer RGGB |
| Taille de la bande | 20 718 720 octets | exactement 5280 × 3924 |

5280 × 3924 = 20 718 720. La bande fait un octet par photosite, ce qui correspond au paquet Sony de 16 pixels dans 16 octets. Elle va jusqu’au dernier octet du fichier : il n’y a pas de remplissage ajouté pour gonfler la taille.

Le décodage de ce paquet restitue une image, pas un flux JPEG. Les 48 colonnes de gauche sont un noir optique stable, moyenne 397,9 sur les deux fichiers. Ce bord noir n’existe pas dans un JPEG. La scène décodée est la même que celle du JPEG voisin.

## Plan du fichier

Les deux ARW ont le même schéma. Seules les positions et les tailles d’aperçu changent.

1. En-tête TIFF, 8 octets, puis le premier répertoire d’images (19 entrées).
2. EXIF, note constructeur Sony et bloc GPS.
3. Vignette JPEG 160×120.
4. Aperçu JPEG 1440×1080.
5. Sous-répertoire de la trame capteur (27 entrées).
6. Bande capteur, jusqu’à la fin du fichier.

| Élément | DSC05217.ARW | DSC05218.ARW |
| --- | --- | --- |
| Vignette 160×120 | offset 32 086, 9 072 octets | offset 32 086, 6 699 octets |
| Aperçu 1440×1080 | offset 113 826, 486 371 octets | offset 111 266, 347 706 octets |
| Début de la trame | offset 601 088 | offset 459 264 |
| Fin de fichier | 601 088 + 20 718 720 = 21 319 808 | 459 264 + 20 718 720 = 21 177 984 |

L’aperçu intégré fait 1440×1080. Le JPEG à côté fait 5184×3888. Ouvrir l’ARW dans un logiciel qui ne décode pas la trame affiche cet aperçu, beaucoup plus petit que la photo.

## Prise de vue

Les réglages EXIF sont identiques entre l’ARW et son JPEG.

| | DSC05217 | DSC05218 |
| --- | --- | --- |
| Date | 2026-12-06 13:17:36 | 2026-12-06 14:13:31 |
| Mode d’exposition | manuel | manuel |
| Programme | manuel | manuel |
| Vitesse | 1/4 s | 1/13 s |
| Ouverture | f/4,0 | f/4,0 |
| ISO | 80 (indice d’exposition recommandé) | 80 |
| Correction d’exposition | 0 | 0 |
| Focale réelle | 9,27 mm | 19,22 mm |
| Focale équivalente 24×36 | environ 52 mm | environ 107 mm |
| Mesure | pondérée centrale | pondérée centrale |
| Balance des blancs | manuelle | manuelle |
| Source de lumière | autre (255) | autre (255) |
| Flash | non déclenché, forcé coupé | non déclenché, forcé coupé |
| Contraste, saturation, accentuation | normal, normal, normal | normal, normal, normal |
| Type de scène | standard | standard |
| Espace couleur annoncé | sRGB | sRGB |
| Taille EXIF | 5184 × 3888 | 5184 × 3888 |

La focale équivalente n’est pas dans le fichier. Elle est calculée avec le rapport publié par Sony pour ce zoom : 24 mm équivalents pour 4,3 mm réels, soit ×5,58.

L’espace sRGB et les réglages contraste / saturation / accentuation décrivent le rendu que le boîtier applique au JPEG. La trame capteur, elle, n’est ni en sRGB, ni accentuée. « Accentuation : normal » veut dire que le curseur du boîtier est au milieu. Le JPEG reçoit quand même l’accentuation par défaut du HX400V.

## Codage de la trame

Le décodeur utilisé est celui documenté pour l’ARW Sony compressé (`sony_arw2`) : par bloc de 16 pixels, le fichier stocke un minimum, un maximum et des écarts sur 4 bits. Les codes restitués vont de 0 à 2047.

Conséquence pratique :

- il y a plus de paliers que dans un JPEG 8 bits ;
- une partie du micro-détail est déjà écartée par cette compression ;
- la marge pour rattraper des hautes lumières est réelle, et bien plus faible que sur un RAW 14 bits d’hybride.

La zone utile annoncée par l’EXIF est 5184×3888. La trame fait 5280×3924, soit 96 colonnes et 36 lignes de plus. Cet écart correspond au bord du capteur. À gauche, les 48 premières colonnes sont le noir optique, au même niveau sur les deux photos.

Tags privés Sony du sous-répertoire, identiques sur les deux fichiers :

| Tag | Valeur |
| --- | --- |
| `0x7000` | 2 |
| `0x7001` | 1 |
| `0x7010` | 8000, 10400, 12900, 14100 |
| `0x7011` | 4000, 7200, 10050, 12075 |
| `0x7020` | 0 |
| `0x7031` | 257 |
| `0x7034` | 1 |
| `0x7036` | 17 |

`0x7010` et `0x7011` ne bougent pas d’une photo à l’autre : ce sont des constantes du boîtier, pas le contenu de la scène. Leur échelle (plusieurs milliers) n’est pas celle des codes décodés (maximum 2047). Le noir mesuré sur les photosites masqués est environ 398, pas ces valeurs.

Trois tables de shorts changent, elles, entre les deux vues (`0x7032`, `0x7035`, `0x7037`). Ce sont des données de développement propres à chaque déclenchement.

## Niveaux mesurés après décodage

Statistiques sur une ligne sur quatre, en sautant les 30 derniers pixels de chaque ligne (fenêtre du décodeur). Cela fait 5 163 984 échantillons par fichier. Les codes vont de 0 à 2047.

| | DSC05217.ARW | DSC05218.ARW |
| --- | --- | --- |
| Minimum | 358 | 336 |
| 1er centile | 404 | 400 |
| Médiane | 1062 | 1037 |
| 99e centile | 2021 | 1650 |
| Maximum | 2035 | 2021 |
| Valeurs distinctes | 1678 | 1517 |
| Part ≥ 2000 | 2,28 % | 0,0001 % |
| Part ≥ 2040 | 0 | 0 |
| Moyenne des 48 colonnes de gauche | 397,9 | 397,9 |

Lecture :

- le noir optique est le même sur les deux fichiers, autour de 398 ;
- aucun des deux n’est collé au plafond 2047 ;
- `DSC05217` a une part visible de hautes lumières près du maximum du codage (le 99e centile est à 2021) ;
- `DSC05218` s’arrête plus tôt (99e centile à 1650) et garde de la marge ;
- le nombre de valeurs distinctes, 1500 à 1700 sur 2048 codes possibles, montre la quantification du RAW compressé.

## Note constructeur et GPS

La note Sony fait 30 692 octets dans l’ARW. Dans le JPEG, les mêmes 30 692 octets sont précédés de l’en-tête `SONY DSC`. Entre l’ARW et son JPEG, 51 octets de cette note diffèrent. Le reste est commun.

Le bloc GPS est présent, sans position :

| Tag | Valeur |
| --- | --- |
| Version GPS | 2.3.0.0 |
| Statut | `V` (mesure invalide) |
| Datum | WGS-84 |
| Différentiel | 0 |
| Latitude, longitude, altitude | absentes |

Le HX400V a un GPS. Sur ces deux vues, il n’a pas enregistré de coordonnées.

## Lecture sur macOS

Le système reconnaît le type `com.sony.arw-raw-image`. Il ne décode pas l’image : `sips` répond « Cannot extract image », et Spotlight ne donne ni largeur ni hauteur.

Un aperçu macOS de ces ARW, quand il s’affiche, vient du JPEG intégré 1440×1080. À côté du JPEG 5184×3888, il paraît plus mou. Ce n’est pas la netteté de la trame capteur.

Pour développer la trame, il faut un outil qui connaît la compression ARW Sony : darktable, RawTherapee ou Lightroom. Le HX400V n’a pas de profil RAW officiel. Les couleurs peuvent demander un réglage manuel.

## ARW et JPEG, sur ces deux vues

| | ARW | JPEG |
| --- | --- | --- |
| Rôle | mesure du capteur, avant dématriçage | photo déjà développée par le boîtier |
| Taille d’image utile | 5184×3888 après retrait du bord | 5184×3888 |
| Profondeur utile | codes 11 bits compressés avec perte | 8 bits par composante |
| Balance des blancs | modifiable au développement | déjà appliquée (réglage manuel du boîtier) |
| Accentuation | aucune dans la trame | accentuation par défaut du HX400V |
| Poids | environ 20 Mo | 5,0 à 5,7 Mo |
| Ouverture directe sur macOS | non | oui |

Le JPEG paraît plus net parce que le boîtier l’a déjà accentué, et parce qu’un visionneur qui ne décode pas l’ARW montre le petit aperçu. La trame n’ajoute ni pixels utiles ni piqué toute seule.

Ce que l’ARW garde en plus, ici :

- changer la balance des blancs sans réencoder un JPEG ;
- bouger ombres et hautes lumières avec plus de paliers ;
- choisir soi-même l’accentuation et le lissage ;
- réexporter sans recompresser le JPEG à chaque essai.

Limites propres à ces fichiers : capteur 1/2,3", RAW Sony déjà compressé avec perte, vues bien exposées à ISO 80. Le gain est un négatif de secours, pas une photo plus détaillée que le JPEG du boîtier. Il est un peu plus utile sur `DSC05217`, dont les hautes lumières sont proches du plafond, que sur `DSC05218`.

## Méthode

Lecture directe des répertoires TIFF et EXIF, sans ExifTool. Décodage de la bande avec l’algorithme public `sony_arw2` (blocs de 16 pixels, minimum, maximum, écarts de 4 bits). Les niveaux viennent d’une ligne sur quatre. Les empreintes SHA-256 portent sur le fichier entier. La focale équivalente est calculée à partir de la fiche Sony du HX400V, car le tag 35 mm est absent.
