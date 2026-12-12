# `SubsystemCommunicationCommand::TransactionStart` — décompilé, et correction

Répond à la tâche « pour aller plus loin » n°1 d'`HX400V-SERVICE-DISPATCH.md` : décompiler `TransactionStart` pour obtenir le format du paquet `C_RAWDATA_CAP`. **Résultat négatif, mais informatif : ce n'est pas la bonne fonction.**

Fichier : `labo/a-analyser/firmware-hx400v-v210/n15-full/lib/libsencore.so`. Analyse Ghidra complète (import sans `-noanalysis`, 7 s, réussie — contrairement à `libObj.so`). Base image Ghidra : `0x10000` + offset fichier (confirmé par deux copies de la fonction, `0x1e9ac` et `0x23ffc`/fichier `0x13ffc`, écart `0x10000` exact).

## 1. Ce que `TransactionStart` fait réellement

Deux mécanismes distincts, aucun ne correspondant à la table des 234 commandes `C_*/G_*/A_*/S_*` :

### a) Arbre de menu d'ajustement usine

Une table statique (fichier `0x199d0`, pas d'adresse de symbole — `DAT_000299d0` en Ghidra), enregistrements de 72 octets `{id:i16, flags:u16, nom ASCII}` — même stride que la table des 234 commandes, mais **contenu différent** : `APP_DISP`, `TEST`, `CLOSE`, `AFAD`, `APPFN`, `PANEL`, `LINE`, `IMGD`… — un menu hiérarchique (codes `0x101`, `0x102`, `0x201`…), pas les commandes `C_RAWDATA_*`.

**Confirmé par désassemblage** : recherche de l'ID reçu (`sVar5`, dérivé du paquet) dans cette table ; si trouvé, vérifie un masque de flags contre le niveau d'authentification courant (`adjCodeLevel`, variable globale, valeurs 1/2/3) :
- niveau 2 → le bit `0x8000` du flag doit être posé ;
- niveau 1 → au moins un bit de `0xe000` doit être posé ;
- niveau 3 → bypass du masque de flags (boucle de secours qui ignore le champ flags).

C'est le système à 3 niveaux de privilège déjà pressenti (`pFunc_level_A/B/C`) — **confirmé dans son mécanisme** (comparaison de bits), mais appliqué à cet arbre de menu, pas à la table des 234 commandes.

Si l'ID matché, le code cherche l'entrée correspondante dans une **seconde table parallèle** (fichier `0x19a14`, même ordre/index que la première) qui donne un `uint` — l'ID de message OSAL interne (`osal_valloc_msg_wait`/`osal_snd_sync_msg`). C'est le mécanisme de traduction "commande lisible → message interne", mais pour CET arbre, pas pour `C_RAWDATA_CAP`.

### b) Commandes « LSI » bas niveau

Une seconde zone de la fonction (atteinte quand l'ID n'est dans aucune des deux recherches ci-dessus) traite un petit jeu de codes fixes :
- `0x1a` = `SELECT_LSI` (choix de puce, stocké dans `DAT_0005aae8`) ;
- `0xf` = réglage d'un indicateur (`DAT_0005ac04`/`DAT_0005ac00`) ;
- `0xfe`/`0xff` = lecture/écriture d'un petit tampon mémoire diagnostique (`memcpy` vers/depuis `0x5aaf4 + offset`, bornes vérifiées `<0x100`).

Rien de tout ça n'est `C_RAWDATA_CAP` (id 78 dans la table des 234 commandes, documentée dans `HX400V-SERVICE-DISPATCH.md`).

## 2. La table des 234 commandes n'est référencée par aucun code trouvé

Recherche de toutes les références croisées vers l'adresse de cette table (fichier `0x1e604`, confirmée par scan de chaînes dans le passage précédent) : **zéro référence directe trouvée** dans `libsencore.so`, même après une analyse Ghidra complète.

Deux lectures possibles, aucune confirmée :
- La table est lue par un accès calculé (base + index × 72 où la base vient d'un registre/GOT que l'analyse statique n'a pas résolu) — fréquent pour une table de dispatch générique, pas forcément suspect.
- Elle est lue par une fonction qu'on n'a pas encore identifiée dans ce binaire, ou par un autre binaire qui l'importe (improbable pour une table `.rodata` locale, mais pas exclu si elle est exposée via un export non vu).

## 3. Correction par rapport à `HX400V-SERVICE-DISPATCH.md`

La proposition « décompiler `TransactionStart` pour obtenir le format du paquet `C_RAWDATA_CAP` » **ne tenait pas** — cette fonction gère un espace de commandes voisin mais distinct. La vraie fonction de dispatch pour les 234 commandes `C_*/G_*/A_*/S_*` reste **non localisée**.

## 4. Conséquence sur la faisabilité du chemin RAW usine

Avant ce passage : « il manque une étape (décompiler `TransactionStart`) avant de pouvoir forger un paquet ». Après ce passage : **il manque une étape de plus, et sa taille n'est pas connue** — retrouver la vraie fonction de dispatch, qui n'a pas de référence directe trouvable par les méthodes utilisées jusqu'ici. Ce n'est pas la preuve que le chemin est mort ; c'est la preuve qu'il est plus caché qu'estimé.

## 5. Pour aller plus loin, si on continue cette piste

1. Chercher dans `adjstctl.elf` (l'outil client local, qui partage la même table) une fonction qui, elle, référence explicitement la table à son adresse propre — le client a probablement besoin de la parcourir pour construire son interface, donc une référence directe y est plus probable que côté serveur.
2. Désassembler `SubsystemCommunicationCommand::DoExecute` (`0x13d1d`, 736 octets, 4 copies dans le binaire — pas encore décompilé dans ce passage malgré la tentative, voir note technique ci-dessous) : nom plausible pour la fonction qui suit `TransactionStart` dans le flux d'exécution d'une commande.
3. Chercher un registre global de type `vtable`/tableau de pointeurs de fonctions indexé par ID de commande (pas une table de données passive) — le mécanisme de `TransactionStart` (recherche linéaire + table parallèle d'ID de message) pourrait ne s'appliquer qu'à l'arbre de menu, avec un mécanisme totalement différent (ex. une vraie table de pointeurs, pas une recherche linéaire) pour les 234 commandes `C_*`.

### Note technique

Correction : `DoExecute` a bien été décompilé (736 octets, pas d'échec). Elle gère la phase de récupération de la réponse après l'envoi initial par `TransactionStart` (lecture du message OSAL de retour, construction d'un `MemoryData` enveloppant le buffer de réponse) — un continuateur du même flux, pas une table de dispatch séparée. Elle ne référence pas non plus la table des 234 commandes.
