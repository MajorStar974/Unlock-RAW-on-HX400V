# 13 — RAW dans le menu Qualité d'image du boîtier (expérimental)

Étiquettes : **[établi]** (vu dans le code ou sur le boîtier) · **[inféré]** (déduit, non observé) ·
**[non vérifié]** · **[avis]**.

## En bref

- Le menu Qualité du HX400V ne propose que **Fine** et **Standard**. Le firmware contient pourtant les
  entrées **RAW** et **RAW+JPEG**, et la liste « Type01 » qui les affiche sur d'autres modèles :
  **RAW, RAW+JPEG, Fine, Standard**. **[établi, statique]**
- La liste affichée est choisie **une seule fois**, quand le nœud racine du menu est construit, puis
  gardée dans deux champs de ce nœud : l'adresse de la liste et son nombre d'entrées. **[établi,
  statique]**
- `menu-raw` remplace ces **deux mots de données**, en mémoire, par ceux de la liste Type01. Il ne
  touche ni au code, ni au sélecteur en lecture seule `0x01070316`, ni à aucun réglage du backup.
- C'est **effacé au redémarrage**. `menu-restore` remet la liste d'origine à chaud.
- **Sur le boîtier, le 9 décembre 2026** : `menu-probe` lit le nœud racine exactement comme prévu
  (vptr base + `0x18fa58`, liste Type02 base + `0x1a3fa4`, nombre 2) ; `menu-scan` trouve 232
  familles de menus en mémoire, Qualité en Type02 avec RAW, RAW+JPEG et Extra fine cachés.
  **[établi, en direct]** Les deux premiers `menu-raw` n'ont rien écrit : le `dd` du boîtier
  (BusyBox 1.13.4) refuse `conv=notrunc` (corrigé : écriture octet par octet, forme du 6 déc.).
  Après correction, le menu n'affichait toujours pas RAW ; il reste à savoir, avec `menu-probe`,
  si l'écriture a pris (alors la vue garde une copie, §5) ou non. **[non vérifié]**
- Ce n'est **pas nécessaire** pour avoir le RAW : `raw-on` suffit et tient au redémarrage
  ([docs/03](03-activer-le-raw.md)). Le menu natif sert au confort : changer de format sans PC.

## 1. Rappel : pourquoi le menu n'a pas RAW

`CmnViewSettingNodeStlImageQuality::_getSubNode` (`CautionConfig.so`, `0x108c90`) lit le sélecteur
`0x01070316` (`0x11` sur le HX400V, en lecture seule) et choisit une liste. Avec `0x11` : liste Type02 =
Fine, Standard. Détail en [docs/04 §3.1](04-analyse-complete.md). **[établi, statique]**

Le 6 déc. 2026, on a patché en mémoire la comparaison de `_getSubNode` (« Voie 1 »). L'octet a bien été
modifié, mais **le menu n'a pas changé** ([docs/04 §3.2](04-analyse-complete.md)). **[établi, en direct]**
La suite explique pourquoi et en tire un autre patch.

## 2. Ce que l'analyse a trouvé

### 2.1 La liste est choisie une fois, par le constructeur

`_getSubNode` n'a qu'un appelant : le constructeur principal du nœud
`CmnViewSettingNodeStlImageQuality` (`0x108d1c`), via le stub PLT `0x10160c` (case de GOT `0x195678`).
Le constructeur de copie ne l'appelle pas. **[établi, statique]**

`_getSubNode` range la liste choisie dans le nœud :

| Champ du nœud | Contenu |
|---|---|
| `[+0]` | pointeur de vtable (= vtable `0x18fa50` + 8) |
| `[+4]` | adresse du tableau des entrées (la liste) |
| `[+8]` | nombre d'entrées |

Ensuite, `getSubNode` (`0x104010`) renvoie ces deux champs tels quels. `init` (`0x104070`) l'appelle
par la vtable (`+0xec`) à chaque passage, puis parcourt les entrées ; `initSettingNode` (`0x10383f`)
passe par `init`, et `clone` (vfn `+0xe0`) recopie les entrées. **[établi, statique]**

Conséquence : patcher `_getSubNode` après le démarrage ne sert à rien, puisqu'il n'est plus rappelé.
C'est ce que montre l'essai de la Voie 1. En revanche, changer les champs `[+4]` et `[+8]` du nœud
devrait être vu par la prochaine construction de la vue du menu. **[inféré : à confirmer en direct]**

### 2.2 L'objet en mémoire est bien celui de `CautionConfig.so`

| Vérification | Résultat |
|---|---|
| Symbole `cmnViewSettingNodeRootStlImageQuality` | `.bss` de `CautionConfig.so`, `0x1c9f54`, 40 octets, exporté |
| Références dans `CautionConfig.so` | une case de GOT (`R_ARM_GLOB_DAT`, `0x19ef08`) et un pointeur en `.data` (`0x1a8320`) |
| Autres références | `libObj.so` (14 pointeurs `R_ARM_ABS32`), `viewUnified4.so`, `viewUnified7.so` |
| Copie de l'objet ailleurs (`R_ARM_COPY`) | aucune ; aucun exécutable ne référence le symbole |

**[établi, statique]** Toutes les références visent donc le même objet, à l'adresse de chargement de
`CautionConfig.so` + `0x1c9f54`. C'est cette adresse que l'outil calcule.

Dans `libObj.so`, les 14 pointeurs sont dans des tableaux de racines de menu, voisins de ceux de
Taille d'image, Format, Panorama, etc. : ce sont des pages de menu. Elles désignent le même objet.
**[établi pour le contenu des tableaux ; « pages de menu » est inféré de leurs voisins]**

### 2.3 Les trois listes

| Liste (symbole `cmnViewSettingNodesStlImageQuality…`) | Adresse | Nombre (`…NumOf…`) | Entrées |
|---|---|---|---|
| `Default` | `0x1a3f7c` | `0x1a3718` = 5 | RAW, RAW+JPEG, Extra fine, Fine, Standard |
| `Type01` | `0x1a3f94` | `0x1a0c74` = 4 | RAW, RAW+JPEG, Fine, Standard |
| `Type02` (HX400V) | `0x1a3fa4` | `0x1a0c78` = 2 | Fine, Standard |

Entrées lues dans les relocations `R_ARM_ABS32` (le fichier contient des zéros à ces adresses ; le
chargeur les remplit) : nœuds `…QualityRAW` `0x1b088c`, `…RAW_JPEG` `0x1a9f04`, `…ExtraFine`
`0x1c7838`, `…Fine` `0x1bab7c`, `…Standard` `0x1b6ea4`. **[établi, statique]**

### 2.4 Chaque entrée porte sa propre valeur

Chaque nœud a une `cmnViewSettingPropertyList…` en `.rodata`. Les propriétés `0xf` et `0x10` y valent :

| Nœud | Valeur | Inhibits testés (`isValueGrayedOut`) | Ce que `setValue` envoie (type de fichier, qualité) |
|---|---|---|---|
| RAW | 0 | `0x9d` | (1, 1) |
| RAW+JPEG | 1 | `0x9e` | (2, 1) |
| Extra fine | 2 | `0x9c`, puis `0x9a` | (0, 2) |
| Fine | 3 | `0x9c`, puis `0x99` | (0, 1) |
| Standard | 4 | `0x9c`, puis `0x98` | (0, 0) |

La chaîne qui relie la valeur au réglage, lue dans le code **[établi, statique]** :

1. `WrapperImageQuality::setImageQuality` (`wrapperImageQuality.so`, `0x165a`) demande d'abord
   `isInhOn`. Si l'entrée est inhibée, elle s'arrête sans rien écrire.
2. Sinon, `convertValueToProcessValueId` (`0x15de`) convertit l'énumération (1 à 5) en valeur 0 à 4 et
   appelle `CmnViewProcessDataMgr::setValue(2, valeur)` (vfn `+0x38`). Celle-ci prend l'élément 2
   (`getElement` → fabrique n° 43 → `CmnViewProcessDataElementCustomImageQuality::getInstance()`) et
   appelle sa vfn `+0x44`, qui est son `setValue`.
3. `CmnViewProcessDataElementCustomImageQuality::setValue` (`cmn_view_processDataMgr.so`, `0x65f1c`),
   dans l'ordre : table de saut sur 0 à 4 (tableau ci-dessus) ; `requestModelExecute("@M00B", 0x7c)`
   sans paramètre ; copies dans le backup (§4.3) ; `requestModelExecute` vers `@M05A`, `@M022` ou
   `@M00F` selon le mode, commande `0xf`, paramètres `0x150` = type de fichier et `0x14f` = qualité ;
   enfin `requestModelExecute("@M00B", 0x63)` avec `0x2e3` = 2.

Deux maillons restent déduits **[inféré]** : que la vue du menu passe par `setImageQuality`, et que
l'entier reçu soit la valeur du nœud (propriétés `0xf`/`0x10`). Tout est cohérent avec ce que le
boîtier a montré (`02` = « RAW+J »).

Les noms des symboles et les propriétés `0xf` lues dans le firmware donnent la valeur 0 au nœud RAW
et la valeur 1 au nœud RAW+JPEG. **[établi, statique]** `setValue` envoie alors le type 1 pour RAW et
le type 2 pour RAW+JPEG. Cela s'accorde avec le boîtier : le type de fichier `02` donne « RAW+J » et
un JPEG plein format à côté de l'ARW. **[établi, en direct]** Le type `01` (RAW seul, si le nœud RAW
dit vrai) reste **non testé**.

Deux journaux du firmware numérotent 1 et 2 à l'envers l'un de l'autre. Le logger `recMode` de
`libObj.so` (`0xb47c74`) dit 1 = RAW seul et 2 = JPG+RAW, comme le résultat en direct et comme les
nœuds du menu. La chaîne de `libmprctrl.so` (`0(JPG)/1(JPG_RAW)/2(RAW)`) fait l'inverse. Les rapports
du 15 et du 18 novembre ont nommé l'entrée 2 du traducteur `0x6552a2` « RAW seul » en suivant cette
seconde chaîne. Les codes `0xbd`, `0xbe` et `0xbf` restent ceux du désassemblage ; ce nom-là ne
décrit pas la photo obtenue avec `02`.

La valeur dépend du nœud, pas de sa position dans la liste. C'est aussi ce qui fait marcher le menu
d'origine : Fine est en première position dans Type02, mais vaut 3.

### 2.5 Pourquoi Type01 et pas Default

- Type01 est la liste que Sony utilise, avec ce même code, pour les modèles qui ont le RAW et pas
  Extra fine. **[inféré du code de sélection]**
- Elle n'affiche pas Extra fine, entrée qui n'a jamais été testée sur ce boîtier
  ([docs/07 §2](07-limites-et-pistes.md)).
- Les valeurs ne dépendent pas de la position (§2.4) : Fine reste Fine, Standard reste Standard.

## 3. Le patch

Deux mots de 4 octets dans le nœud racine, à l'adresse de chargement de `CautionConfig.so` + :

| Adresse | Avant (Type02) | Après (Type01) |
|---|---|---|
| `+0x1c9f58` (`[+4]`, liste) | base + `0x1a3fa4` | base + `0x1a3f94` |
| `+0x1c9f5c` (`[+8]`, nombre) | 2 | 4 |

Garde-fous de l'outil (`tools/raw_exfine_live.py`), tous testés sur le faux boîtier :

- **Bonne bibliothèque** : l'adresse de chargement est lue dans `/proc/<pid>/maps`, sur le nom de
  fichier exact (une autre bibliothèque dont le nom finit pareil est ignorée).
- **Tout est relu avant d'écrire** : pointeur de vtable, les six entrées des listes Type01 et Type02,
  leurs nombres (4, 2), et l'état actuel du nœud. Au moindre écart : arrêt, **rien n'est écrit**.
- **Ordre d'écriture** : jamais « liste à 2 entrées + nombre 4 » en mémoire, même entre les deux
  écritures (`menu-raw` écrit la liste puis le nombre, `menu-restore` le nombre puis la liste).
  L'état intermédiaire est « Type01, 2 entrées », sans danger.
- **Relecture après écriture** ; en cas d'écart, l'outil dit de lancer `menu-restore` ou de redémarrer.
- **Relevé avant essai** : `menu-raw` note sur le PC (`sauvegardes-hx400v/menu-*.json`) le type de
  fichier, la qualité et les copies du menu (§4.3), pour comparer après.
- **Hors appareil** : `selftest` vérifie, dans le `CautionConfig.so` extrait du firmware, les
  symboles, les relocations des listes et les nombres. Un fichier différent est refusé.

Ce que le patch ne fait pas : il n'écrit dans aucun réglage du backup, ne modifie pas de code, ne
touche pas au sélecteur `0x01070316`. Seul ton choix dans le menu, ensuite, écrira des réglages, par le
chemin normal de Sony (§2.4).

## 4. Mode opératoire (test en direct)

Le panneau de contrôle (`tools/hx400v_panneau.py`, case « Proposer RAW et RAW+JPEG dans le menu »)
fait la même chose que les commandes ci-dessous, avec les mêmes vérifications.

### 4.1 Préparer

```bash
python3 -I tools/raw_exfine_live.py selftest --lib CHEMIN/CautionConfig.so
```

```bash
python3 -I tools/raw_exfine_live.py status --host 192.168.0.30
```

Note les valeurs affichées. Sur le boîtier : écran de prise de vue, **aucun menu ouvert**.

```bash
python3 -I tools/raw_exfine_live.py menu-probe --host 192.168.0.30
```

Attendu : `etat : origine (Fine, Standard)`. Tout autre message : ne pas continuer.

### 4.2 Essayer

```bash
python3 -I tools/raw_exfine_live.py menu-raw --yes --host 192.168.0.30
```

Puis, sur le boîtier : MENU → Qualité d'image. Si rien n'a changé, change de mode à la molette et
rouvre le menu.

| Ce que tu vois | Ce que ça veut dire | Suite |
|---|---|---|
| RAW et RAW+JPEG proposés, choisissables | Le patch marche | Choisis **RAW+JPEG** (valeur `02`, déjà testée), photographie, puis `status` |
| RAW et RAW+JPEG grisés | L'inhibit `0x9d` / `0x9e` est actif sur ce modèle | Rien n'est écrit tant qu'on ne peut pas les choisir. Retour (§4.4) |
| Toujours Fine, Standard | Sans doute une copie de la liste faite avant le patch (§5) | Retour (§4.4) |
| Boîtier figé ou redémarré | Cas non prévu | Le patch disparaît au redémarrage ; `status` pour voir les réglages |

« RAW » seul (type `01`) n'a jamais été essayé. Fais-le en dernier, une fois RAW+JPEG validé, et
contrôle les fichiers produits.

### 4.3 Ce que le choix au menu écrit

`setValue` écrit des copies dans le backup, puis envoie le couple au modèle (§2.4) :

| Si `WrapperSettingUtil::isMR()` | Type de fichier | Qualité |
|---|---|---|
| vrai | `0x010708fd` et `0x01070ab1` | `0x01070832` et `0x01070ab2` |
| faux | `0x01070aa9` | `0x01070aaa` |

**[établi, statique]** Ce que sont ces copies, et comment le modèle écrit ensuite `0x01070013` et
`0x01070014`, n'est pas établi. **[non vérifié]**

`status` les affiche. Compare avec le relevé `menu-*.json` fait avant l'essai.

### 4.4 Revenir

1. Choisis **Fine** dans Qualité d'image. `setValue(3)` réécrit les copies et envoie (type 0,
   qualité 1) au modèle, par le même chemin que le choix de RAW. **[établi, statique]** Que cela remette
   bien `0x01070013` à `00` n'est pas vérifié : `status` le dira, et sinon `raw-off --yes`. Le menu
   d'origine propose aussi Fine : cette étape marche aussi après un redémarrage. **[inféré]**
2. Ferme les menus.
3. Remets la liste d'origine :

```bash
python3 -I tools/raw_exfine_live.py menu-restore --yes --host 192.168.0.30
```

Ou redémarre le boîtier : le patch est effacé.

4. `status`, et compare avec le relevé.

`raw-off --yes` remet le type de fichier à `00`, mais pas les copies du §4.3 : préfère l'étape 1.

**Même hors de ce patch** : choisir Fine dans le menu d'origine remet le type de fichier à `00` et
coupe le RAW. Le 9 décembre, la sauvegarde suivante montrait `0x01070013 = 00`, `0x01070014 = 01`, et
les copies `0x01070aa9 = 00` (type) et `0x01070aaa = 01` (qualité) : la branche « non isMR » prévue
au §4.3. **[établi, en direct]**

## 5. Si le menu ne change pas

Explication possible : la vue du menu construite au démarrage garde ses propres copies des entrées,
faites par `clone`, et ne relit pas le nœud racine. **[inféré]** Il faudrait alors poser le patch
avant la première construction de la vue. Ce serait une course contre le démarrage d'`im.elf`, et un
échec peut figer le boîtier ([docs/07 §3](07-limites-et-pistes.md)). Pas tenté.

## 6. Risques

- **Mémoire seulement** : un redémarrage efface le patch. Rien n'est flashé.
- **Ce qui persiste** : uniquement ce que tu choisis ensuite dans le menu, écrit par le code de Sony.
- **Écriture dans la mémoire d'un process en marche** : les deux écritures ne sont pas atomiques. Les
  champs sont lus par `getSubNode`, notamment quand `init` (re)construit l'arbre du menu **[établi]** ;
  on ne sait pas s'ils sont lus à d'autres moments **[non vérifié]**. D'où la consigne « aucun menu
  ouvert », et l'ordre d'écriture qui ne laisse jamais d'état dangereux (§3). Le risque restant est
  faible, mais pas nul. **[avis]**
- **Valeur RAW seul (`01`)** : jamais testée.
- **Extra fine** : non proposée par ce patch.
- Ce n'est **pas « sûr à 100 % »**, pour les mêmes raisons que le reste de la méthode
  ([docs/12 §3](12-retour-arriere-et-securite.md)).

## 7. Adresses

| Quoi | Où |
|---|---|
| Nœud racine `cmnViewSettingNodeRootStlImageQuality` | `CautionConfig.so` `.bss` `0x1c9f54` (40 octets) |
| Vtable `CmnViewSettingNodeStlImageQuality` | `0x18fa50` (vptr = `+8`) |
| Listes Default / Type01 / Type02 | `0x1a3f7c` / `0x1a3f94` / `0x1a3fa4` |
| Nombres Default / Type01 / Type02 | `0x1a3718` / `0x1a0c74` / `0x1a0c78` (5 / 4 / 2) |
| Nœuds RAW / RAW+JPEG / Extra fine / Fine / Standard | `0x1b088c` / `0x1a9f04` / `0x1c7838` / `0x1bab7c` / `0x1b6ea4` |
| PropertyList RAW / RAW+JPEG / Extra fine / Fine / Standard | `0x15b094` / `0x14d8f4` / `0x164c90` / `0x15dec0` / `0x1627a8` |
| `_getSubNode` ; seul appelant (constructeur) | `0x108c90` ; `0x108d1c` (stub `0x10160c`) |
| `getSubNode` / `init` / `initSettingNode` | `0x104010` / `0x104070` / `0x10383f` |
| `WrapperImageQuality::setImageQuality` / `convertValueToProcessValueId` / `_getImageQualityByModelValue` | `wrapperImageQuality.so` `0x165a` / `0x15de` / `0x15b0` |
| `CustomImageQuality::setValue` | `cmn_view_processDataMgr.so` `0x65f1c` |
| `CmnFnWrapper::ConvertstillImageQualityEnumToMenuID` (énum 1-5 → `0x49`, `0x4a`, aucun, `0x4b`, `0x4c`) | `cmnFnWrapper.so` `0x5e78` |

Adresses des `.so` = adresses virtuelles ; pour le segment de données de `CautionConfig.so`, offset
fichier = adresse − `0x8000`.
