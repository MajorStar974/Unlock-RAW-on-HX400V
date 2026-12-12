# 11 — RAW sans perte : où est la perte, ce que montre le firmware, ce qu'on peut faire

Étiquettes : **[établi]** · **[inféré]** · **[non vérifié]** · **[avis]** · **[externe]** (source hors
de ce projet, citée en fin de document).

## 0. En bref

- L'ARW du HX400V est au format **compressé avec perte** de Sony : trame Bayer 5280 × 3924, compression
  TIFF 32767, **1 octet par photosite**, codes de **11 bits**. **[établi par l'analyse de
  l'utilisateur, `analyses/rapport-raw-utilisateur.md`]**
- Ce format est décrit comme « 11+7 » : une courbe non linéaire vers 11 bits, puis un codage par écarts
  de 7 bits. Les deux étapes perdent de l'information. **[externe]**
- Dans le firmware 2.10, **aucun réglage de compression RAW n'a été trouvé** (ni « non compressé », ni
  « sans perte »). Les paramètres de compression sont **rapportés** par la partie still-rec/DSP ; aucun
  endroit où le code ARM les choisirait n'a été trouvé. **[établi pour ce qui a été cherché, §2]**
- Seconde passe (6 déc. 2026) : les cinq paramètres de la commande de capture RAW sont trois booléens
  et deux octets, sans nom ; l'IFD RAW est construit à partir d'informations fournies par le
  développement. Toujours aucun réglage de compression. **[établi pour ce qui a été cherché, §2.3]**
- Sony n'a ajouté le RAW non compressé qu'**en 2015**, sur les hybrides α7S II et α7R II, après la
  plateforme du HX400V (2014). **[externe]**
- Conclusion **[avis]** : un vrai RAW sans perte n'est pas accessible avec ce qu'on sait. On peut en
  revanche ne rien perdre de plus, et compenser en partie (§4).

## 1. Où est la perte dans l'ARW compressé

Référence : l'algorithme public de décodage `sony_arw2` (dcraw, LibRaw), et les valeurs lues dans les
fichiers du HX400V. **[externe pour l'algorithme ; établi pour les valeurs]**

### 1.1 Étape 1 : la courbe (compression des hautes lumières)

Chaque code stocké tient sur 11 bits (0 à 2047). Le décodeur le fait passer par une courbe définie par
le tag Sony `0x7010`. Dans les ARW du HX400V, ce tag vaut **8000, 10400, 12900, 14100**, identique sur
les deux fichiers analysés.

Dans le décodeur public (dcraw, repris par LibRaw et RawSpeed), ces valeurs sont décalées de 2 bits
(`>> 2`, soit une division entière par 4 : 2000, 2600, 3225, 3525) et masquées sur 12 bits. Elles
placent quatre coudes sur un index de 0 à 4095. Le décodeur indexe ce tableau par **2 × code**. La
pente, par pas d'index, double à chaque coude : 1, 2, 4, 8, puis 16. Un code occupe deux pas
d'index, donc la valeur linéaire avance de **2, 4, 8, 16, puis 32** par code. La précision relative
ci-dessous compare ces pas à celui du premier segment :

| Codes (environ) | Pente par pas d'index | Avance linéaire par code | Précision relative |
|---|---|---|---|
| 0 à 1000 | 1 | 2 | pleine |
| 1000 à 1300 | 2 | 4 | divisée par 2 |
| 1300 à 1612 | 4 | 8 | divisée par 4 |
| 1612 à 1762 | 8 | 16 | divisée par 8 |
| 1762 à 2047 | 16 | 32 | divisée par 16 |

Le tag voisin `0x7011` (4000, 7200, 10050, 12075 sur les deux fichiers) n'entre pas dans cette
courbe : LibRaw 0.20 et 0.21 ne lisent que `0x7010` pour la construire.

Les coudes et les pas viennent de cet algorithme appliqué au tag. **[établi pour le décodeur public
et pour les quatre entiers du tag ; inféré pour ce que le microcode du boîtier fait avant d'écrire
les codes]** Sur `DSC05217`, la médiane des codes
est **1062** et le 99e centile **2021** (rapport de l'utilisateur) : plus de la moitié des échantillons
est déjà au-delà du premier coude, et les hautes lumières sont dans la zone la plus grossière.

Le noir optique mesuré est autour du code **398** : la plage utile avant le premier coude va donc
d'environ 398 à 1000.

### 1.2 Étape 2 : le codage par blocs

La trame est découpée en blocs de **128 bits = 16 photosites de même couleur** pris sur une ligne, un
sur deux :

| Champ | Bits |
|---|---|
| Valeur maximale | 11 |
| Valeur minimale | 11 |
| Position du maximum | 4 |
| Position du minimum | 4 |
| 14 écarts (un par photosite restant) | 14 × 7 = 98 |
| **Total** | **128** |

Chaque écart est stocké sur 7 bits, après un décalage de `sh` bits. `sh` est le plus petit entier (0 à
4) tel que `max − min < 128 << sh`. Dans `sony_arw2_load_raw` (LibRaw 0.20 et 0.21), le maximum et le
minimum restent sur 11 bits : c'est à partir d'eux que le décodeur retrouve `sh`. Seuls les 14 écarts
sont décalés.

- Si l'amplitude du bloc est inférieure à 128 codes, `sh = 0` : **aucune perte** à cette étape.
- Sinon, les `sh` bits de poids faible des écarts sont perdus : jusqu'à **4 bits** dans un bloc très
  contrasté (amplitude de 1024 codes ou plus). Les photosites qui portent le maximum et le minimum
  du bloc gardent leurs 11 bits.

La perte se concentre donc sur les **bords contrastés** (contour sombre/clair dans un groupe de
16 photosites) et sur les **hautes lumières** (étape 1). Les zones uniformes et sombres sont peu ou
pas touchées. **[inféré, découle de l'algorithme]**

### 1.3 Ce qu'aurait donné un RAW non compressé

Pour cette trame, un stockage sur 2 octets par photosite ferait **5280 × 3924 × 2 = 41 437 440 octets**
(~41 Mo), contre 20 718 720 octets aujourd'hui. Le budget RAW écrit en novembre stocke l'entier
39 366 (`c6 99 00 00` en petit-boutiste). Après le décalage de 10 bits fait par `Exchg_Byte`, cela
fait 40 310 784 octets, soit 5184 × 3888 × 2 : un stockage de ce type sur la zone utile, pas sur la
trame complète. L'ARW obtenu est resté compressé. **[établi pour les chiffres]** Voir
[04](04-analyse-complete.md).

## 2. Ce que montre le firmware

### 2.1 Aucun réglage de compression visible

Balayage des chaînes de toutes les bibliothèques n15 (`uncomp`, `lossless`, `compMode`, `rawcomp`,
`craw`, `rawtype`, `RAW_FILE`, `rawBit`, `12bit`, `14bit`…). Rien qui ressemble à un choix
« compressé / non compressé ». Les seules occurrences utiles sont celles du §2.2. **[établi]**

### 2.2 Les paramètres de compression sont rapportés, pas choisis

`libObj.so` journalise une structure `m_rawparseCmp` avec, entre autres :

```
compMode, rndBit, dithOn, dithRstmod
th0..th3, p0..p3
decompMode, expBit, ddithOn, ddithRstmod
dth0..dth3, dp0..dp3
```

Ces champs décrivent l'encodage d'une trame RAW : un mode, un arrondi, un tramage, et quatre seuils et
quatre points, cohérents avec une courbe à quatre coudes **[inféré]**.

Ils viennent de `STM::rawparseImageInstance` (`libStm.so`, `0x4234`), qui construit un message
(`0x2005` / `0x5017`, 0x58 octets), l'envoie par la couche « dataflow » vers l'identifiant `0x50435`,
puis attend la réponse (`ReceiveASync`). **[établi]** La recopie de la réponse dans la structure de
retour n'a pas été lue en détail. **[inféré]** Autrement dit, le code ARM **interroge** la partie
still-rec/DSP sur la façon dont une trame a été encodée ; rien n'indique qu'il lui dise comment
l'encoder.

### 2.3 La commande de capture RAW ne porte pas de choix de compression identifié

`SequenceSequenceRawCaptureCmd::convertParameter` (`libObj.so`, vers `0x368c8c`) remplit la commande de
capture RAW à partir de paramètres du modèle, lus par identifiant :

| Champ de la commande | Paramètre | Type MWF | Rôle connu |
|---|---|---|---|
| 0 | lu plus haut dans la fonction, non identifié | — | drapeau : s'il est nul, le reste n'est pas rempli |
| 3 | `0x207d` | booléen | `detectionOff` (seul champ journalisé) |
| 1 | `0x201d` | booléen | inconnu |
| 2 | `0x201e` | booléen | inconnu |
| 4 | `0x2067` | octet non signé | inconnu |
| 5 | `0x2068` | octet non signé | inconnu |

Les quatre derniers viennent d'une table en `.rodata` à `0xe57f30`. **[établi pour les identifiants]**
Une version précédente de ce document lisait la première colonne de cette table comme une taille
(« 4 octets » pour `0x2067`/`0x2068`). C'est en fait le **type de paramètre MWF** : 1 = booléen,
4 = octet non signé. **[établi]** Preuve : `ModelScalarStillRecPatchToInstance` (`libObj.so`,
`0x64130e` à `0x641394`) crée ces paramètres avec `MWF::ParamStd_Template<bool,(Type)1>` pour `0x201d`,
`0x201e`, `0x207d`, et `MWF::ParamStd_Template<unsigned char,(Type)4>` pour `0x2067`, `0x2068`, puis les
ajoute par `MWF::ObjMsg::AddParam`. Les valeurs viennent des octets `[+5]` à `[+9]` d'une structure
reçue, seulement si son octet `[+4]` est non nul. **[établi]**

Ce sont donc trois drapeaux et deux petits entiers. Aucun n'est nommé dans les chaînes du firmware ;
rien ne dit qu'un d'eux règle la compression. **[non vérifié]**

### 2.3 bis Le format de l'IFD RAW est fourni par l'amont

Dans `libmpr.so`, les chaînes de journal nomment `dcf_Exif::MakeRawMainIfds(PubStillCom::DevelopSrcInfoArea*,
PubStillCom::BufferArea*)`, `GetRawMainIfdTag()`, `SetRawMainStreamArea()` et l'analyse « APP1 RawMain
IFD ». **[établi : chaînes]** Leur signature indique que l'IFD RAW (où figure le tag de compression
32767) est construit à partir d'une zone d'informations fournie par le développement
(`DevelopSrcInfoArea`), pas d'un réglage. Le code de ces fonctions n'a pas été lu en détail.
**[inféré]**

### 2.4 Le DSP

Le traitement d'image et, très probablement, la compression RAW se font dans les microcodes DSP chargés
depuis `/sabin`. Aucun de ces microcodes n'a de nom évoquant une compression RAW. Ils sont opaques et
font partie du firmware signé. **[inféré]**

## 3. Le contexte Sony

- **Septembre 2015** : Sony annonce le RAW 14 bits **non compressé**, au choix, pour l'α7S II, et
  l'ajoute ensuite à l'α7R II par une mise à jour (octobre 2015). **[externe]**
- Le format compressé existant y est décrit comme « 11+7 » (11 bits non linéaires + écarts de 7 bits),
  avec perte. **[externe]**
- Le HX400V date de 2014. Le Cyber-shot HX99 (2018, capteur 1/2,3") propose le RAW au format ARW 2.3 ;
  on ne sait pas ici s'il est compressé. **[externe]**

**[avis]** Un compact de 2014 n'a probablement pas de chemin « non compressé » dans ses microcodes DSP.
Rien dans le firmware ne permet de le prouver ou de l'exclure.

## 4. Ce qu'on peut faire

### A. Ne rien perdre de plus (recommandé)

- Garder l'ARW d'origine tel quel.
- Le développer avec un logiciel qui décode correctement l'ARW compressé (darktable, RawTherapee). Un
  visionneur qui ne sait pas le faire montre l'aperçu 1440 × 1080 intégré.
- Si tu convertis en DNG ou en TIFF 16 bits, choisis une compression **sans perte**. Ça n'ajoute aucune
  perte, mais ne rend pas ce que la compression Sony a déjà retiré.

### B. Adapter la prise de vue

- La perte est surtout dans les hautes lumières et les bords contrastés (§1).
- **[avis]** Sur un capteur 1/2,3" à ISO 80, le bruit photonique dans les hautes lumières est
  généralement du même ordre que le pas de la courbe : c'est le principe de ce type de courbe. La perte
  pratique est donc souvent modeste. Elle se voit surtout quand on pousse fortement le développement,
  ou sur des contours très nets.

### C. Empiler plusieurs vues

Sur pied, sujet immobile : prendre plusieurs RAW identiques, les décoder, puis les **moyenner** (logiciel
d'empilement qui lit les RAW, ou script). Le bruit diminue, et les erreurs d'arrondi, qui changent d'une
vue à l'autre avec le bruit, se moyennent : la précision effective dépasse celle d'une seule vue.
**[avis]** Ce n'est pas un RAW sans perte, mais c'est le moyen le plus sûr de gagner en précision avec
ce boîtier.

### D. Piste de recherche (coûteuse, incertaine)

1. Identifier le sens des paramètres `0x201d`, `0x201e` (booléens), `0x2067`, `0x2068` (octets) :
   tables de noms `PARAMID_*` de `libObj.so`, sites qui remplissent la structure source. Les types
   sont connus (§2.3), pas leur rôle.
2. Trouver, côté still-rec, ce qui fixe `compMode`.
3. Seulement si un de ces paramètres règle la compression : un essai en direct, en mémoire, réversible
   par redémarrage, en surveillant la taille et le tag de compression de l'ARW produit.

**[avis]** Chance de succès faible : la décision est très probablement dans le microcode DSP. Risque :
plantage d'`im.elf` (le boîtier redémarre). À ne tenter qu'en connaissant le sens des paramètres.

### E. Hors de portée

- Modifier les microcodes DSP : ils sont dans le firmware signé, les changer revient à reflasher.
- Récupérer après coup ce que la compression a retiré : l'information n'est plus dans le fichier.

## Sources externes

- Sony, annonce du RAW 14 bits non compressé (15 sept. 2015) :
  <https://sony.mediaroom.com/2015-09-15-Sony-Announces-Addition-of-Uncompressed-14-Bit-RAW-Still-Image-Capture-for-New-a-Cameras>
- Diglloyd, α7R II et format non compressé (oct. 2015) :
  <https://diglloyd.com/blog/2015/20151019_0858-SonyA7R_II-UncompressedRaw.html>
- Discussion du format « 11+7 » :
  <https://www.fredmiranda.com/forum/topic/1387215/>
- Sony, fiche technique du HX99 (RAW, ARW 2.3) :
  <https://www.sony-asia.com/electronics/cyber-shot-compact-cameras/dsc-hx99/specifications>
- Imaging Resource, test du HX99 (RAW nouveau sur la série) :
  <https://www.imaging-resource.com/cameras/sony-hx99-review/>
- Algorithme `sony_arw2` : code source public de dcraw et de LibRaw.
