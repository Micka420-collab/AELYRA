# La nuit : des meutes dehors, et des monstres plus durs

Demande de Micka, le 30 décembre 2026 : des monstres qui apparaissent la nuit sur la carte, et plus difficiles à battre.

| | |
|---|---|
| Identifiant | `nuit` : toutes les valeurs sont dans [`design/data/night.json`](../../design/data/night.json) |
| État | Dans le serveur de zone et dans la carte d'Oréa, et visible dans l'aperçu de la carte. Pas encore dans Unreal, et jamais joué par de vraies personnes |
| Provenance | Règles, textes et code écrits pour AELYRA. Aucune ressource de tiers, aucun son, aucun modèle |
| Licence | Tous droits réservés, voir [LICENSE](../../LICENSE) |
| Budget | 0 €. Serveur : 0,2 ms par pas en général, moins de 2 ms au plus, avec 100 joueurs et 145 bêtes de nuit au combat, sur les 50 ms d'un pas |
| Essais | Contrôles `Night validation`, `Zone validation` et `World validation` ; commandes en bas de page |

## Ce qui arrive quand le soleil se couche

Une journée du jeu dure 24 minutes réelles, donc une heure du jeu dure une minute. L'heure se calcule depuis l'horloge du serveur : elle est la même pour tout le monde.

| Heure du jeu | Moment | Ce qui se passe |
|---|---|---|
| 20 h | Crépuscule | Rien ne sort encore : une minute pour rejoindre une route ou un abri |
| 21 h | Première veille | Les premières meutes sortent |
| 23 h | Cœur de la nuit | Le moment le plus dur, quatre minutes |
| 3 h | Dernière veille | La nuit se relâche |
| 5 h | Aube | Les meutes s'éclipsent, sauf celles qui se battent |

Chaque zone dangereuse a son humeur pour la nuit, tirée d'avance par la graine du monde. Elle fixe un nombre de **lunes** : c'est le seul mot à retenir pour savoir ce qu'on risque.

| Humeur | Nuits sur cent | Première veille | Cœur de la nuit | Dernière veille |
|---|---|---|---|---|
| Nuit calme | 30 | une lune | une lune | une lune |
| Nuit ordinaire | 50 | une lune | deux lunes | une lune |
| Nuit de chasse | 20 | deux lunes | trois lunes | deux lunes |

| | Une lune | Deux lunes | Trois lunes |
|---|---|---|---|
| Vie | ×1,5 | ×1,8 | ×2,4 |
| Puissance | ×1,6 | ×1,8 | ×1,9 |
| Attente entre deux attaques | ×0,9 | ×0,8 | ×0,7 |
| Flair | ×1,15 | ×1,3 | ×1,45 |
| Chance de trouver un objet | ×1,3 | ×1,6 | ×2 |
| Meutes dehors | un tiers | deux tiers | toutes |
| Bêtes par meute | 4 | 5 | 6 |

Ces lunes durcissent aussi les bêtes hostiles des camps de la zone. Elles ne changent ni les bêtes paisibles ni les boss. Le Pli des Semences, où l'on débute, n'a jamais trois lunes. Les deux zones de combat entre joueurs sont en chasse toutes les nuits : elles restent les plus dangereuses à toute heure.

## Un risque qu'on voit et qu'on choisit

- **Les villes, les maisons, les départs et les grandes routes restent sûrs.** Depuis une grande route, un portail, un seuil ou une halte, aucune meute ne flaire personne, même la nuit la plus dure. Une bête lancée sur quelqu'un renonce avant d'atteindre une zone sûre. Deux preuves de la carte le vérifient (`night_roads`, `night_safe`), et 44 fuites vers un abri, jouées avec le vrai serveur, ont vu les bêtes s'arrêter à 38 m de sa limite ou plus tôt.
- **Une meute n'a qu'un territoire.** Elle poursuit jusqu'à 27 ou 32 m de ses places, selon l'espèce, et toutes ses bêtes s'arrêtent à la même limite. Quand plus personne n'y est depuis 1,2 s, un second cri les rappelle toutes : elles rentrent et se remettent. Tant que quelqu'un y reste, le départ d'un autre ne change rien.
- **On les voit venir.** Une meute se montre dès 110 m et marche au pas, 1,3 m/s, en file, sur un chemin qui ne change pas. Aucune bête n'apparaît à moins de 40 m de quelqu'un.
- **Elles s'appellent.** Celle qui flaire quelqu'un crie ; celles qui sont à moins de 24 m n'arrivent que 1,2 s plus tard.
- **Les attaques s'annoncent comme de jour.** La nuit raccourcit l'attente entre deux attaques, jamais l'annonce d'un coup.
- **Aucun coup d'une meute ne prend plus de la moitié d'une vie pleine.** Le plus gros, la charge du Mâche-Cendres sous trois lunes, prend 48 % d'une vie pleine à la classe la plus fragile, au niveau du lieu. Quelqu'un de déjà ébranlé encaisse un quart de plus : 60 %. Les bêtes des camps ont un âge ; la plus vieille, « d'avant les villes », frappe déjà plus fort que cela de jour, et la nuit n'y ajoute rien.
- **Elles reviennent la nuit d'après.** Une meute vaincue ne repousse pas dans la même nuit, mais aucune ne disparaît pour de bon. Leur départ et leur sens de marche changent chaque nuit.

## Où elles marchent

La carte trace un chemin fermé par meute, de 220 à 520 m, atteignable à pied et suivi par la file entière sans tomber ni buter. Il y en a 53 ; 56 étaient voulus, et trois n'ont pas trouvé de place assez loin des abris.

| Zone | Chemins | Niveaux | Qui marche |
|---|---|---|---|
| Pli des Semences | 6 | 3 à 5 | Acariens de Suture, Follets de braise |
| Galerie des Murmures | 2 | 7 à 8 | Masques errants, Scribes effacés |
| Ravin des Cendres | 5 | 7 à 10 | Mâche-Cendres, Follets de braise |
| Grève des Mues | 19 | 8 à 16 | Mues creuses, Sonneurs noyés |
| Vannes-Basses | 6 | 11 à 20 | Sonneurs noyés, Gardes de cendre |
| Crête des Astres | 6 | 15 à 30 | Raies des Bourrasques |
| Pont coupé | 2 | 18 à 19 | Pontiers restés, Sonneurs noyés |
| Frontière des Sutures, entre joueurs | 3 | 12 à 14 | Rôdeurs des Coutures, Veuves des Sutures |
| Toits de Halmyre, entre joueurs | 4 | 13 à 20 | Murènes des Coupoles, Sonneurs noyés |

La Cité sans Mémoire, la Plaie de Cindre et la Brèche ont déjà leurs meutes dans la table ; elles sortiront quand ces zones auront leur carte. Dans les lieux couverts (`sheltered`), la nuit n'entre pas.

## Ce que ça donne, mesuré

Ces nombres viennent de **joueurs artificiels**, au niveau du lieu et avec l'équipement de ce niveau, qui réussissent trois esquives sur quatre. Ils comparent des réglages entre eux ; ils ne disent pas ce que vivront de vraies personnes.

Sur la vraie carte, avec le vrai serveur et le vrai terrain, en attaquant la bête la plus proche (2 janvier 2027, quatre parties par case) :

| Bêtes attaquées chez elles | Seul | À deux | À trois |
|---|---|---|---|
| De jour, un camp | 97 %, 35 s | 100 %, 22 s | 100 %, 17 s |
| Une lune, 4 bêtes | 99 %, 31 s | 100 %, 19 s | 100 %, 14 s |
| Deux lunes, 5 bêtes | 64 %, 41 s | 100 %, 24 s | 100 %, 17 s |
| Trois lunes, 6 bêtes | 24 %, 64 s | 97 %, 38 s | 100 %, 24 s |

Qui marche sur un sentier sans chercher le combat peut l'éviter en regardant devant soi. Le joueur prudent laisse passer la meute qu'il voit, et repart au plus tard une minute après (douze parties par case) :

| Sur un sentier | Croise une meute | Arrive, seul | Arrive, à deux | Attente moyenne |
|---|---|---|---|---|
| De jour | 0 % | 100 % | 100 % | |
| Nuit calme, sans regarder | 17 % | 99 % | 100 % | |
| Nuit calme, en regardant | 8 % | 100 % | 100 % | 18 s |
| Nuit ordinaire, sans regarder | 18 % | 97 % | 100 % | |
| Nuit ordinaire, en regardant | 5 % | 98 % | 100 % | 19 s |
| Nuit de chasse, sans regarder | 20 % | 93 % | 100 % | |
| Nuit de chasse, en regardant | 7 % | 97 % | 100 % | 20 s |
| Zone entre joueurs, de jour | 0 % | 67 % | 82 % | |
| Zone entre joueurs, la nuit, sans regarder | 31 % | 49 % | 82 % | |
| Zone entre joueurs, la nuit, en regardant | 15 % | 57 % | 82 % | 16 s |

On peut aussi s'enfuir. Le groupe se bat, puis court tout droit sans plus frapper. Voici combien de fois il s'en sort au complet, selon ce qu'il reste de vie au plus blessé quand il part (quatre parties par case) :

| Départ en courant | Deux lunes, seul | Deux lunes, à deux | Trois lunes, seul | Trois lunes, à deux |
|---|---|---|---|---|
| Au premier cri | 100 % | 100 % | 99 % | 99 % |
| À 70 % de vie | 95 % | 90 % | 95 % | 89 % |
| À 50 % de vie | 94 % | 87 % | 93 % | 85 % |
| À 30 % de vie | 85 % | 92 %, sur 13 départs | 74 % | 75 % |

Dans les zones de combat entre joueurs, ce sont les camps qui arrêtent les marcheurs, de jour comme de nuit : un marcheur sur trois en réveille un. Elles étaient déjà dures avant cette page.

Le serveur, avec 100 personnes et 145 bêtes dans la Grève des Mues sous trois lunes, jusqu'à 19 groupes au combat en même temps : 0,22 ms par pas en général, 0,73 ms au pire centième, 1,17 ms au plus. Mesuré sur une machine de calcul, pas sur le serveur du jeu.

## Le butin

Une bête de nuit laisse plus souvent un objet : sa chance est multipliée par ses lunes, sans jamais dépasser celle des bêtes les plus vieilles (×8). L'or d'une bête ne change pas. Les limites de chasse par jour non plus, et elles comptent ensemble les bêtes du jour et de la nuit : passer ses nuits à chasser ne les contourne pas.

## La voir dans l'aperçu de la carte

L'aperçu, qui s'ouvre dans un navigateur, joue les nuits avec le moteur de la carte : mêmes meutes, aux mêmes endroits, aux mêmes heures que dans le serveur. **Ce n'est pas le jeu.** Les bêtes y sont des formes simples, sans son, et elles ne frappent pas.

![À gauche, une meute du Ravin des Cendres a senti le visiteur et l'entoure, les yeux orange sous deux lunes. À droite, la carte de nuit et les chemins des meutes. Captures de l'aperçu dans un navigateur, ni Unreal ni le jeu.](images/nuit-apercu.jpg)

- **Elles sortent, marchent et se voient de loin.** Une meute sort de terre une bête après l'autre, puis suit son chemin en file. Ses yeux brillent de la couleur de ses lunes : jaune, orange ou rouge.
- **L'écran dit le danger.** Chaque veille s'annonce. Sous le nom du lieu, on lit la veille en cours et une, deux ou trois lunes ; dans une zone sûre, « à l'abri ».
- **Elles sentent, appellent et renoncent.** Une meute qui sent le visiteur le suit et l'entoure. Ses feintes s'annoncent par les yeux. Quand il sort de son territoire, elles rentrent toutes à leur chemin.
- **« Approcher une meute »**, dans le panneau du ciel ou sur la carte, mène à un endroit d'où on la voit venir sans être senti. Les 53 chemins en ont un.
- **La carte montre les chemins**, et la couleur de leur danger à l'heure choisie.

`python -m tools.world.build preview DOSSIER --three three-0.180.0.tgz --night` construit la même page, ouverte à la tombée de la nuit devant une meute.

## Comment c'est fait

| Fichier | Rôle |
|---|---|
| `design/data/night.json` | Heures, humeurs, lunes, composition des meutes, et la section `map` : combien de chemins, de quelle longueur |
| `native/night/night.h`, `tools/night/rules.py` | Les mêmes règles en C++ et en Python ; 792 réponses comparées, 57 tables abîmées refusées |
| `native/world/night.cpp` | Trace les chemins dans la carte, et prouve qu'ils sont sûrs, praticables et à l'écart les uns des autres |
| `native/zone/realm.cpp` | Le serveur : sortie, marche, flair, appel, poursuite, rappel, retour, butin, départ à l'aube |
| `native/zone/wilds.h` | Donne au serveur les camps et les meutes d'une carte, tout ou rien |
| `native/life/clock.h` | L'heure du ciel, commune avec les habitants et la carte |
| `native/world/preview/night.js` | Les meutes dans l'aperçu : sortie, marche, yeux, flair, appel, retour |
| `native/world/preview/watch.js` | Ce que l'aperçu calcule seul, sans image : l'heure, les sens, l'endroit d'où regarder |

Trois choses rendent la nuit solide. Le serveur décide seul : un client n'envoie jamais où est une meute ni ce qu'elle vaut. Tout se calcule depuis l'heure et la graine : deux serveurs, la carte et l'aperçu trouvent la même meute au même endroit, sans se parler. Et un serveur plein ne fait pas naître plus de bêtes : une meute dort tant que personne n'est à moins de 110 m.

Pour changer la dureté d'une nuit, il suffit de changer `night.json`, puis de relancer les deux bancs ci-dessous. Une puissance au-dessus de `fair.power_max` est refusée à la lecture, et un essai calcule le plus gros coup possible dans chaque zone : au-delà de la moitié d'une vie, il échoue.

## Vérifier

```sh
python -m unittest discover -s tests/night -t .   # le plus gros coup possible, l'annonce des attaques, chaque zone dangereuse a sa nuit
python -m tools.night.traces                      # mêmes réponses en Python qu'en C++
python -m tools.night.orea                        # des nuits entières sur la vraie carte : une demi-minute, plus la compilation
python -m tools.night.orea --sanitize             # la même chose sous contrôle mémoire : quelques minutes
python -m tools.night.orea mesure 4               # les combats et le serveur de cette page : une minute
python -m tools.night.orea sentiers 12            # les sentiers : une minute et demie
python -m tools.night.orea fuites 4               # s'enfuir, selon le moment où l'on part
python -m tools.night.lab                         # le banc rapide, sans carte
python -m tools.night.lab --coups                 # le plus gros coup possible, zone par zone
python -m unittest tests.world.test_night         # les chemins, relus par un second programme, puis l'essai suivant
node tests/world/watch.mjs                        # ce que l'aperçu calcule seul
```

`tools.night.orea` joue les nuits les plus peuplées jusqu'à ce que chaque meute ait marché au moins une fois : 227 km en deux nuits, aucune bête à plus de 2,2 m de sa place, et aucun des 84 passants des grandes routes, des portes et des haltes n'est touché. Il vérifie aussi que qui part en courant au premier cri s'en sort, seul et sous trois lunes, au moins neuf fois sur dix.

## Limites connues

- Rien ne se voit encore dans Unreal : ni meute en marche, ni cri, ni annonce de la nuit. Le greffon n'a pas été recompilé avec ces règles.
- Dans l'aperçu, les meutes n'attaquent pas : il montre où elles vont et comment on les voit, pas la dureté d'un combat.
- Aucune vraie personne n'a joué une nuit. La dureté, la durée et le nombre de meutes sont des propositions.
- Les mesures viennent de robots sans arbre de compétences. Elles sont à refaire quand celui-ci sera dans `main` : il renforce les joueurs et les bêtes.
- La marée n'est jouée par aucun serveur. Presque tout le sol des Toits de Halmyre est couvert à marée haute : leurs meutes marcheront dans l'eau tant qu'elles ne sauront pas partir avec la mer.
- Les sentiers, eux, ne sont pas à l'abri : 32 % de leur longueur passe à portée de flair d'une meute dans le Pli des Semences, 4 à 17 % ailleurs, rien au Pont coupé. C'est voulu sur un sentier, jamais sur une grande route.
- Le boss errant (`roam_plate_breaker`) reste sur place : il n'a pas encore de chemin.
- Deux combats sur cent, presque tous contre des camps de jour, n'ont pas fini en quatre minutes : la bête était de l'autre côté d'un mur, et le joueur artificiel ne sait pas en faire le tour. Ils ne sont pas comptés.
- Aucun son : le cri d'appel, le cri de rappel et l'annonce de la nuit attendent les leurs.
