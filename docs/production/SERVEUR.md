# Le serveur multijoueur

État : **testé avec limitations**. Tout ce qui est décrit ici tourne, et résiste aux pannes provoquées, avec des **joueurs simulés** et un serveur de zone d'essai **sans Unreal**. Aucun serveur Unreal n'y est encore relié, aucune vraie personne n'y a joué, rien n'est déployé. **Aucun joueur n'est sauvegardé**, comme décidé : arrêter le serveur efface les personnages.

| Pour… | Lire |
|---|---|
| comprendre le partage, les promesses, les mesures et les limites | cette page |
| construire, lancer, essayer, exploiter | [server/README.md](../../server/README.md) |
| relier le jeu et le serveur Unreal, pas à pas | [native/net/README.md](../../native/net/README.md) |

## Qui fait quoi

| Programme | Ce qu'il décide | Écrit en | Où |
|---|---|---|---|
| **Serveur de zone** : demain le serveur dédié d'Unreal. Un processus porte plusieurs lieux | Les corps, les pas, les murs, les coups, les créatures, les salles de donjon, vingt fois par seconde | C++ | règles du fil du jeu en C++ (`native/zone`), lien avec le reste dans `native/net` |
| **Le Royaume** | Qui est relié, où chacun se trouve, les passages d'un serveur à l'autre, les groupes, la discussion, l'heure commune | Rust | `server/crates/realm` (règles, sans réseau), `server/crates/realmd` (réseau, chiffrement, disque) |
| **Le grand livre** | L'or, les objets, la banque, le marché, les guildes, les maisons, l'élevage, l'artisanat, les quêtes payées, le niveau, les tenues, les diamants, les votes, les premières victoires | Python | `server/ledger`, qui fait tourner les règles de `tools/estate` et des autres fils **telles quelles** |
| Comptes, boutique, voix | Hors de ce lot. Leur place est prête, voir plus bas | | |

Le jeu de chaque joueur tient deux connexions : l'une avec le serveur de zone (UDP chiffré d'Unreal), pour tout ce qui bouge ; l'autre avec le Royaume (WebSocket sur TLS), pour tout le reste. Changer de ville ferme la première et en ouvre une autre ; la seconde ne bouge pas : ni la discussion ni un achat en cours ne se perdent.

### Pourquoi ce partage

- **Ce qui se joue à l'image près reste dans Unreal.** Les murs, les pas prédits et la visibilité y sont déjà. Les refaire ailleurs ajouterait un aller-retour à chaque coup et une seconde carte à tenir à jour.
- **Ce qui doit survivre à un serveur de zone en sort.** Un serveur Unreal tombe, se remplit, se met à jour. L'or, les guildes et les groupes ne peuvent pas tomber avec lui.
- **Tout ce qui a de la valeur passe par une seule file.** Un seul programme décide, une demande après l'autre : deux serveurs ne peuvent pas dépenser la même pièce en même temps, et aucun verrou partagé n'est nécessaire. Une vente touche l'objet, l'or, la taxe et la guilde à la fois : séparer le marché de la banque en deux services obligerait à les remettre d'accord après chaque panne. Ce choix a un coût, mesuré : un dixième d'un cœur pour 2 000 joueurs simulés.
- **Le Royaume ne connaît aucune règle du jeu, et le grand livre ne connaît aucune connexion.** Chacun peut redémarrer, être remplacé ou être essayé seul.
- **Rust pour le Royaume**, parce qu'il lit les octets de n'importe qui et tient toutes les connexions à la fois. **Python pour le grand livre**, parce que les règles y existent et sont essayées par leurs auteurs : les réécrire aurait fait deux vérités. Si un jour il ne suffit plus, le contrat des messages permet de le remplacer sans toucher au reste.

Écartés : tout mettre dans Unreal (une panne de zone emporterait la banque, et deux zones devraient se mettre d'accord sur chaque pièce d'or) ; un service par métier, reliés par une file de messages (dix programmes à surveiller, et des ventes à moitié faites à réparer) ; un monde unique découpé entre serveurs sans frontière (il faut modifier le moteur, et rien dans la carte d'AELYRA ne le demande : chaque région a ses portes).

### Un lieu, des couches

`design/data/network.json` dit quelles régions existent et quelles portes les relient. Une région se parcourt sans chargement. Quand elle se remplit (80 personnes, 100 au plus), le Royaume en ouvre une copie, une **couche**, et la referme quand elle se vide. Un groupe se retrouve dans la même couche quand il y reste de la place ; qui revient après une coupure retrouve la sienne. Un donjon est une couche à part, pour huit personnes au plus.

Chaque serveur de zone porte plusieurs de ces lieux. Un serveur qui arrive prend sa part des régions vides, une à la fois, et personne n'est déplacé. Quand deux villes-titans se tendent la main, à l'heure dite par `design/data/world/ronde.json`, le Royaume prépare de la place avant la foule.

## Un joueur entre, voyage, revient

1. Le jeu ouvre la connexion avec le Royaume et montre un **passeport** : quelques octets signés par le service des comptes, valables peu de temps, qui disent quel compte joue et rien d'autre.
2. Il demande la page des personnages, en crée ou en choisit un (`enter`). Le grand livre confirme que ce personnage est bien à ce compte.
3. Le Royaume choisit une couche et prévient son serveur, qui attend cette personne. Le jeu reçoit une adresse, un **ticket** qui ne sert qu'une fois et une clé qui chiffre la connexion avec ce serveur.
4. À une porte, le serveur de zone rend la personne avec son **dossier** (école, voie, position, santé…). Le Royaume ne la confie au serveur suivant qu'une fois le premier corps retiré.
5. Une coupure laisse le corps en jeu dix secondes, trente en plein combat. Qui revient à temps reprend le même corps ; qui revient plus tard en reprend un au même endroit, tant que le Royaume tourne. Tomber puis fermer son jeu ramène au refuge, comme si l'on était resté.

## Les neuf promesses

Chacune est vérifiée par le simulateur de pannes, par les essais de bout en bout, ou par les deux.

1. Un personnage a un seul corps dans tout le monde, à chaque instant, même si un serveur est coupé du Royaume : il retire ses corps avant la fin de son bail.
2. Un dossier n'est jamais remplacé par un plus ancien.
3. Ce qu'un serveur de zone a constaté (créature tombée, quête finie, objet ramassé) compte une fois et une seule, dans l'ordre, quoi qu'il arrive aux connexions.
4. Une demande d'économie n'est dite « faite » ou « refusée » que par le grand livre. Dans le doute, le joueur reçoit « redemande », avec la même clé, et elle ne comptera qu'une fois.
5. Personne ne reste bloqué : quand tout marche de nouveau, chacun entre, sort ou reçoit un refus clair.
6. Un joueur ne peut ni agir pour un autre, ni le gêner au-delà du jeu normal, ni apprendre ce qu'il ne doit pas savoir : qui l'a bloqué, où est quelqu'un, l'or des autres.
7. Un client qui ment, inonde, se tait ou lit lentement ne ralentit personne.
8. Joueurs et services passent par TLS, chacun prouve qui il est, et aucun secret ne voyage en clair ni ne s'écrit dans un journal.
9. Rust, C++ et Python comprennent les mêmes octets. Un message abîmé est refusé, jamais mal lu.

## Ce que le serveur ne croit pas

| Sujet | Qui décide |
|---|---|
| Position, vitesse, portée, dégâts, butin | Le serveur de zone. Le jeu n'envoie que des intentions |
| Or, objets, niveau, récompenses | Le grand livre seul. Un serveur de zone dit ce qui s'est passé, jamais ce que cela rapporte, et seulement pour les personnes qui lui sont confiées |
| Ce qui demande d'être à un endroit précis (ramasser, entrer dans un donjon, dénouer un paquet) | Le Royaume refuse ces demandes à un joueur : seul le serveur de zone les transmet, après avoir vérifié la distance (`attested` dans `network.json`) |
| Une demande rejouée, doublée ou trop vieille | La clé de la demande : même clé, même réponse. Trop vieille, elle est refusée |
| Le rythme | Une réserve par genre de demande, par connexion et par adresse. Un jeu honnête ne l'atteint pas ; insister ferme la connexion |
| Le hasard | Tiré à partir d'un secret du serveur, que rien dans le jeu ne révèle. La nuit et les meutes viennent d'une graine publique : elles sont les mêmes pour tous |
| Le pseudo | Unique même si deux personnes le demandent au même instant, sans sosie visuel, ni nom réservé, ni mot refusé |
| Les outils de l'équipe | Une porte qui n'écoute que la machine elle-même, avec sa propre clé. Chaque décision est écrite dans un journal |

Le serveur note aussi les conduites étranges qu'une zone lui signale, trente jours au plus. Il ne sanctionne personne tout seul : une personne de l'équipe décide.

Côté Unreal, `AGameNetworkManager` sait détecter un client dont le temps va trop vite et lui faire rendre l'avance (`bMovementTimeDiscrepancyDetection`, `bMovementTimeDiscrepancyResolution`, [documentation d'Epic](https://dev.epicgames.com/documentation/en-us/unreal-engine/API/Runtime/Engine/AGameNetworkManager)). À régler et à mesurer quand le serveur dédié existera.

## Quand ça casse

Chaque ligne a son essai : le disque dans ceux du Royaume, toutes les autres avec les vrais programmes réunis, tués, figés ou coupés pour de bon.

| Panne | Ce que voient les joueurs | Ce qui se perd |
|---|---|---|
| Un serveur de zone meurt | Relancé aussitôt, il prouve que le précédent est mort : quelques secondes d'attente. Sinon un peu plus d'une minute, le temps d'en être sûr, puis une place ailleurs | Les derniers pas, et les constats qui n'étaient pas encore partis |
| Un serveur de zone est arrêté proprement | Un passage, comme à une porte | Rien |
| Un serveur de zone est coupé du Royaume | Le jeu continue une minute au plus, le serveur se vide de lui-même, puis chacun est replacé | Rien de plus |
| Le Royaume meurt | Le jeu continue, s'il revient dans la minute. Discussion, portes et achats attendent son retour | Les demandes en route sont renvoyées, sans doublon |
| Le grand livre meurt | La banque et le marché ferment quelques secondes | Tant que rien n'est sauvegardé : l'or, les objets, les guildes, tout repart de zéro. Le niveau et l'apparence reviennent par les fiches que gardent les autres programmes |
| Le courant saute | Retour au choix du personnage | Tout, tant que rien n'est sauvegardé |
| Le disque se remplit ou se fige | Rien : le jeu continue, et l'équipe est prévenue par une mesure | Les lignes de journal qui ne pouvaient plus s'écrire |

## Où se branchera la sauvegarde

Rien n'est écrit aujourd'hui sur un joueur. Voici les trois endroits prévus, et seulement ceux-là :

1. **Le grand livre** est le seul à écrire ce qui a de la valeur. Chaque demande réussie est déjà une ligne datée, avec sa clé : la sauvegarde sera ce journal, écrit **avant** de répondre « fait », et une photo de temps en temps. Les sections « État à conserver » des pages de chaque système disent quoi photographier. Au redémarrage, le livre relit la photo puis le journal ; son numéro de naissance reste alors le même, et le Royaume ne lui redit rien. PostgreSQL est prévu par le GDD.
2. **Le Royaume** garde la dernière copie du dossier de chacun (`Person.dossier`) : l'écrire à chaque départ et toutes les trente secondes suffit, puisqu'il sait déjà préférer la copie la plus récente.
3. **Les comptes** viendront d'un service à part, qui signera les passeports. Aucun mot de passe n'arrivera jamais ici.

## Ce que disent les mesures

**Joueurs simulés**, sur la même machine que le serveur : 4 processeurs virtuels Intel Xeon à 2,30 GHz, 16 Go de mémoire, Linux 6.18, un conteneur de développement. L'hôte de zone est celui des essais, sans Unreal : le coût des corps, des animations et de la réplication d'Unreal **n'est pas dans ces chiffres**, et c'est lui qui prendra presque toute la machine.

<!-- mesures : python3 -m tests.server.load, une minute par scène, programmes optimisés -->
| Scène | Joueurs, serveurs de zone | Demande au grand livre | Passage d'un serveur à l'autre | Royaume | Grand livre | Un pas de zone, 95 sur cent |
|---|---|---|---|---|---|---|
| Combat, ville et voyages | 100, 2 | 0,7 / 1,1 ms | 1,1 / 1,6 ms | 2 % d'un cœur, 12 Mo | 1 %, 32 Mo | 1,6 ms |
| La même, plus grande | 400, 4 | 0,6 / 1,1 ms | 1,0 / 2,2 ms | 6 %, 26 Mo | 4 %, 34 Mo | 2,0 ms |
| La même, encore | 2 000, 8 | 1,1 / 4,6 ms | 2,1 / 9,5 ms | 20 %, 100 Mo | 11 %, 50 Mo | 8,5 ms |
| Tout le monde au même endroit | 100, 1 | 0,7 / 1,1 ms | | 1 %, 12 Mo | 1 %, 32 Mo | 2,0 ms |
| Deux villes se croisent, tout le monde traverse | 400, 4 | 0,8 / 1,2 ms | 1,1 / 2,8 ms | 6 %, 27 Mo | 2 %, 33 Mo | 2,8 ms |
| 1 000 connexions d'un coup | 1 000, 4 | 0,8 / 2,5 ms | 1,5 / 5,3 ms | 15 %, 54 Mo | 6 %, 36 Mo | 5,6 ms |
| Dix clients sur deux cents inondent le serveur | 200, 2 | 0,7 / 1,1 ms | 1,3 / 1,7 ms | 4 %, 17 Mo | 2 %, 33 Mo | 1,9 ms |
| Réseau lent : 100 ms d'aller-retour, 2 % de pertes dans chaque sens | 100, 2 | 123 / 139 ms | 245 / 548 ms | 2 %, 12 Mo | 1 %, 32 Mo | 1,8 ms |

Chaque attente donne la moitié des demandes, puis 95 sur cent. Dans toutes ces scènes : aucune promesse rompue, aucun écart dans les comptes, aucun pas en retard. Le budget d'un pas de zone est de 35 ms à 95 sur cent ; il reste donc presque tout pour Unreal.

Un repère extérieur, pas une mesure à nous : un [essai publié avec Iris](https://bormor.dev/posts/iris-one-hundred-players/), la réplication récente d'Unreal, met 45 à 84 ms par image du serveur pour 100 joueurs sur deux processeurs virtuels. Cent personnes dans un même lieu sera donc l'étape difficile, et Epic [présente encore Iris comme expérimental](https://dev.epicgames.com/documentation/unreal-engine/introduction-to-iris-in-unreal-engine?lang=en-US) pour Unreal 5.9. C'est la première chose à mesurer avec un vrai serveur dédié.

## Les essais

| Essai | Ce qu'il joue |
|---|---|
| Simulateur de pannes (`aelyra-storm`) | Des mondes entiers en accéléré : serveurs, joueurs et grand livre y meurent, se figent, se coupent et reviennent au hasard ; les neuf promesses sont vérifiées à chaque instant. Une graine se rejoue à l'identique |
| Partie entière (`tests/server/test_whole.py`) | Les vrais programmes reliés entre eux : les quinze départs possibles, une quête payée une fois, un donjon à quatre, une chute et son paquet, le croisement de deux villes, dix pannes ou arrêts |
| Grand livre (`tests/server/test_*.py`, `chaos.py`) | Chaque règle branchée, puis des milliers de demandes au hasard, comptes vérifiés |
| Royaume (`cargo test`) | Ses règles, puis ses portes : chiffrement, passeports, débits, disque lent ou plein, fermeture |
| Liens en C++ (`native/net`) | Mémoire surveillée, puis calculs flottants les moins stricts. Les mêmes messages témoins sont lus par les trois langages |
| Installation (`tests/server/install.py`) | Le paquet livré sur un vrai systemd : mise à jour pendant une partie, version abîmée remplacée par l'ancienne, programmes tués net |

Tous passent dans la série GitHub « Server validation ».

## Les places prêtes

- **Voix.** Son relais s'annonce au Royaume comme un service, avec sa propre clé. Le Royaume sait déjà demander à une zone qui est à portée de voix (`listen`, `ears`).
- **Boutique.** Le grand livre ne recevra que la liste des apparences d'un compte, jamais un paiement. Ce qui est acheté appartient au **compte** : supprimer un personnage n'y touche pas, et un essai le vérifie. La caisse (`Till`) et la garde-robe (`Wardrobe`) de la boutique se branchent dans `server/ledger/books.py`, à côté du comptoir des diamants. Tant qu'elle est fermée, rien n'est branché. L'âge d'une personne et l'accord d'un parent restent au service des comptes : ils n'entrent jamais dans un passeport de jeu.
- **Diamants.** Le comptoir est branché, sa vitrine reste fermée. Donner sa parole devant un donjon est fermé aussi (`oaths` dans `network.json`) : il faut d'abord que les serveurs de zone appliquent la « force du lieu ».

## Limites connues

- **Unreal** : rien n'a été essayé avec. Les installations du lanceur d'Epic ne savent pas construire un serveur dédié, il faudra le moteur compilé depuis ses sources.
- **Sans sauvegarde**, le dossier d'une personne absente ne vit que dans la mémoire du Royaume, et dix minutes dans celle de son dernier serveur de zone. Redémarrer le grand livre remet l'économie à zéro, y compris les paquets tombés, les trocs, les commandes, les titres et les diamants.
- Le moteur de zone compte encore ses propres fioles et ses propres fabrications. Relié au grand livre, il ne devra garder que leurs effets. Il n'applique pas encore les bonus d'un plat ni ceux d'une guilde.
- Un serveur de zone dont quelqu'un prendrait le contrôle ne peut mentir que sur les personnes qui lui sont confiées, jusqu'à ce qu'on coupe son lien.
- Signer un livre d'or ou graver une encoche n'exige pas encore d'être devant la porte : au serveur de zone de le vérifier. Une personne bloquée qui se trouve déjà dans une maison n'en est pas mise dehors.
- Les choix d'histoire ne changent pas encore les tenues.
- Un paquet tombé dans une couche n'est montré, dans une autre, qu'à ceux qui y entrent après.
- Supprimer un personnage dont la première victoire attend encore sa confirmation est refusé, trois jours au plus.
- Un jeu fermé net oublie ses demandes sans réponse : la page relue au retour dit ce qui a compté.
- Changer le certificat demande de redémarrer le Royaume. Les parties continuent pendant ce temps.
- Le volume d'une attaque par le réseau se traite avant la machine, chez l'hébergeur.
