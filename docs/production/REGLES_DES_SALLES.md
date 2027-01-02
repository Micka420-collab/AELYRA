# Règles des salles

Écrites et essayées en Python, portées en C++, comparées trace à trace. **Rien n'est encore branché dans Unreal ni sur le serveur en ligne**, et les chiffres viennent de joueurs artificiels.

Dans les douze donjons, chaque salle demande une chose, une seule, que son texte annonce déjà. Les boss gardent en plus [leurs propres gestes](DONJONS_ET_TROC.md).

## Le premier donjon : Les Maillons d'Oréa

Il enseigne. Les deux premières s'apprennent sans danger, les deux dernières se jouent ensemble. Personne n'est obligé de les lire : on peut aussi passer en force, et cela coûte.

| Salle | Combat | Ce qu'elle demande |
|---|---|---|
| L'échelle des pêcheurs | Quatre gardes de cendre | Se tenir immobile quand le lieu se tait |
| La ronde de cendre | Deux sonneurs, un garde | Rendre son salut au garde |
| Le réfectoire des ancriers | Quatre chaînes rampantes | Tenir la lampe pendant que les autres frappent |
| Le puits de la chaîne | Le Casque rouge | S'écarter de la chaîne, l'y attirer, lui répondre « relève » |

### Ses quatre règles

**Le silence.** Le lieu fait du bruit cinq secondes, puis se tait trois secondes. Qui fait plus de trois mètres pendant un silence est entendu, et un garde de plus arrive par la porte du fond. Un seul par silence, deux par combat, et il ne donne aucun butin. Les huit premiers dixièmes ne comptent pas, être projeté non plus. Frapper sur place ne s'entend pas.

**Le salut.** Un garde porte la main au front avant de frapper. Le saluer dans la demi-seconde retient son coup une seconde, une fois par coup. Le Casque rouge demande « Relève ? » en levant son arme : qui le salue debout à son côté, ni devant ni derrière, lui fait abandonner ce geste. Le salut part à huit mètres au plus et se recharge en trois secondes. Saluer quelqu'un d'autre ne fait rien, c'est seulement poli.

**La lampe.** Elle attend sur une desserte. Qui la porte peut soigner et protéger, jamais frapper. À huit mètres autour d'elle, les bêtes frappent deux fois moins fort, et celles que personne n'a touchées depuis deux secondes et demie s'arrêtent. Elle brûle trente secondes en tout, seulement quand on la tient. Un étourdissement ou une chute la fait tomber sur place, et une autre personne peut la reprendre. Un boss n'y est pas sensible.

**La chaîne.** Elle traverse la salle et se tend toutes les treize secondes, annoncée deux secondes et demie avant. Elle prend un quart de la vie des personnes et des bêtes qui dépassent, un peu plus à plusieurs. Une esquive au bon moment passe à travers. Elle ne blesse pas le Casque rouge : elle l'ébranle. L'attirer dessus rapproche donc le moment où il s'ouvre.

## Les onze autres

| Donjon | Salle | Ce qu'elle demande |
|---|---|---|
| **Galerie des Murmures** | Le seuil | Porter la lampe pendant que les autres frappent |
|  | Les copistes | Frapper qui écrit : tant qu'il écrit, la salle rétrécit |
|  | L’Archiviste sans visage | Se tenir à plus de 6 m des autres |
|  | La salle qui répète | Saluer la personne nommée |
| **Sous les Vannes-Basses, les maillons neufs** | La place à la craie | Saluer la personne nommée |
|  | Les maillons neufs | Tenir deux places à la même heure |
|  | La gorge | S'ancrer dans le courant, qui s'inverse |
| **Sous les Vannes-Basses, le quartier déplacé** | Le marché suspendu | Gagner un abri : 2 ouverts, 2 personnes chacun |
|  | Les escaliers à l’envers | S'ancrer dans le courant, qui s'inverse |
|  | Le nid dans la pente | Tenir trois places à la même heure |
| **Sous les Vannes-Basses, le port profond** | Le guichet des deux eaux | Tenir deux places à la même heure |
|  | Les trois sas | Tenir deux places à la même heure |
|  | L’écluse d’avant | Frapper qui écrit : tant qu'il écrit, la salle rétrécit |
| **Sous les Vannes-Basses, le quartier noyé** | Le clocher noyé | Gagner un abri : 2 ouverts, 2 personnes chacun |
|  | Les stalles | S'ancrer dans le courant |
|  | Sous la rosace | Ne plus marcher pendant les silences |
| **La Maison de l’hôte** | Le vestibule | Refuser soi-même quand son nom est dit |
|  | Les trois chambres | Réveiller la personne nommée en la saluant |
|  | La cuisine sans feu | Gagner un abri : 2 ouverts, 2 personnes chacun |
| **Le Greffe des Serments** | La porte qui veut tout | Gagner un abri : 2 ouverts, 2 personnes chacun |
|  | Les trois copies | Tour à tour, se rejoindre puis s'écarter, à 5 m |
|  | La marge | Frapper qui écrit : tant qu'il écrit, la salle rétrécit |
| **L’Ancre rouillée** | Le puits | Se tenir à 4 m de quelqu'un |
|  | Le mur des tours | Se tenir à 4 m de quelqu'un |
|  | La croûte | Retenir ses coups pendant que le lieu respire |
| **Le Haut-Fourneau muet** | La grille | Gagner un abri : 2 ouverts, 2 personnes chacun |
|  | Les tuyaux | Tenir trois places à la même heure |
|  | La salle des moules | Choisir où mener la coulée : elle suit la dernière personne qui a couru |
| **Le Couloir des veilles** | Les lits faits | Gagner un abri : 4 ouverts, une personne chacun |
|  | Le couloir des veilles | Se tenir à 4 m de quelqu'un |
|  | La belle voix | Saluer la personne nommée |
| **Le Pont qui crie** | Le brouillard | Ne plus marcher pendant les silences |
|  | Le chantier qui défait | Gagner un abri : 2 ouverts, 2 personnes chacun |
|  | Une planche sur deux | Tenir deux places à la même heure |
| **Le Phare mort** | La rampe | Ne plus être où l'on se tenait cinq secondes plus tôt |
|  | Le nid du vent | S'écarter de ce qui traverse la salle, y attirer les bêtes |
|  | L’escalier sans lampe | Ne pas lancer quatre fois la même technique d'affilée |
| **Le Couloir d’en face** | Les battants sans maison | Tenir la porte à l'heure dite |
|  | Ceux qui se retiennent | S'ancrer dans le courant, qui s'inverse |
|  | Huit seuils | Refuser soi-même quand son nom est dit |
| **La Nuit des Mille Noms** | Les masques sans clou | Saluer la personne nommée |
|  | La haie de visages | Tour à tour, se rejoindre puis s'écarter, à 4 m |

### Cinq rendez-vous

Annoncés de deux secondes et demie à cinq secondes avant leur heure, puis tenus. Manquer un rendez-vous coûte un cinquième à un quart de la vie, un peu plus à plusieurs. Une esquive au bon moment passe à travers.

- **Les abris** s'ouvrent à tour de rôle. Chacun ne protège que les personnes les plus proches de son cœur, dans la limite de ses places. Il y en a toujours assez pour un groupe complet.
- **Se rejoindre ou s'écarter.** Entré seul, on n'est jamais appelé. Rester près d'une personne tombée compte.
- **Les places à tenir** : autant que de personnes debout, jamais plus que la salle n'en a. Tenues toutes ensemble, les bêtes chancellent ; une seule vide, et tout le monde est touché.
- **Les noms.** Le lieu appelle quelqu'un, qui parfois s'endort. Une autre personne le salue, et il reprend un peu de vie. Ailleurs, il faut répondre soi-même. Personne n'est nommé s'il ne reste personne pour répondre.
- **Le souvenir** frappe là où les gens se tenaient, et le montre avant.

### Cinq règles qui durent

- **Le courant** pousse les personnes et les bêtes, jamais un boss. Qui ne marche pas s'ancre et ne glisse presque plus. En aval, le mur fait mal.
- **La salle qui rétrécit.** Une créature écrit, et les murs avancent. Frappée, elle s'interrompt trois secondes. Tombée, la salle se rouvre.
- **Le lieu qui respire.** Deux coups par personne pendant une respiration de quatre secondes. Au-delà, une secousse touche tout le monde, une seule fois.
- **La coulée** brûle aussi les bêtes : bien menée, elle gagne une partie du combat.
- **Le refrain.** La même technique quatre fois de suite revient en partie sur qui l'a lancée. Deux secondes sans frapper, ou une autre technique, et tout s'oublie.

### Des salles plus longues

Sans boss, une salle durait le plus souvent six à treize secondes à trois : sa règle n'avait pas le temps de jouer. Les créatures ordinaires y ont maintenant deux fois et demie leur vie (`hp_mult` d'une rencontre, de 2 à 5 selon la salle). Un trio y passe le plus souvent quinze à trente secondes, et rencontre la règle deux ou trois fois. Le butin ne change pas, puisque le nombre de créatures ne change pas.

## Ce que disent les mesures

**Les Maillons d'Oréa** en entier, au niveau conseillé, 30 parties par case au premier essai, 48 avec trois essais :

| | Seul | Seul, très fort | Duo | Trio débutant | Trio |
|---|---:|---:|---:|---:|---:|
| Premier essai, avant les règles | 3 % | 100 % | 23 % | 30 % | 77 % |
| Premier essai, avec les règles | 13 % | 97 % | 90 % | 57 % | 100 % |
| Trois essais, avant | 17 % | 100 % | 60 % | 77 % | 100 % |
| Trois essais, avec | 29 % | 100 % | 100 % | 85 % | 100 % |

Les joueurs artificiels connaissent la règle dès qu'ils la remarquent, et une débutante la remarque moins souvent. Le gain vient surtout du salut au Casque rouge : avant, son « Relève ? » ne s'arrêtait qu'avec une technique qui interrompt. Sa puissance est passée de 13 à 14, et deux salles ont une créature de plus. Entrer seul au niveau conseillé reste un pari ; c'est le but.

**Les onze autres**, 20 parties par case avec trois essais : les chances de finir n'ont pas bougé d'un point, avec ou sans les règles, d'une personne seule à un trio. Tous les échecs des duos et des trios ont lieu devant un boss : aucune salle ordinaire ne les a arrêtés. Les règles changent la façon de traverser, pas qui peut passer. À trois, une salle coûte en moyenne 0 à 13 % de la vie, contre 0 à 3 % sans règle.

Deux limites. Un joueur artificiel réagit dès qu'il a compris, et ne se trompe jamais de côté. Et seule une vraie partie dira si une règle amuse ou agace.

## Pour le serveur, les écrans et les décors

La règle est dans `design/data/dungeons.json`, clé `rule` d'une rencontre ; le salut dans `creature_combat.json`, clé `salute` d'une attaque, et ses limites dans `combat.json`. `Expeditions.begin` pose la règle, ou la rend avec le reste quand le combat se joue sur un serveur de zone. En C++ : `read_room`, puis `Combat::set_room` avant le premier pas.

Le joueur ne demande que deux choses de plus : `salute(cible)` et `carry(oui ou non)`. Le moteur décide de tout le reste et l'annonce :

| Fait | Contenu en Python | Champs en C++ |
|---|---|---|
| `loud`, `hush` | `duration`, en secondes | `amount` |
| `heard` | `uid`, qui s'est fait entendre | `uid` |
| `lamp` | `uid`, `state` : `taken`, `dropped` ou `out`, `left` | `uid`, `id`, `amount` |
| `chain` | `angle` en degrés, `width`, `at` : l'heure du coup | `amount` : angle, `absorbed` : heure |
| `sweep` | `angle`, `targets` | `amount` : angle, `absorbed` : nombre de touchés |
| `salute` | `uid` de qui est salué, `by`, `answer` : `held`, `relieved`, `answered` ou `none` | `uid`, `by`, `id` |
| `haven`, `posts`, `replay` | `spots`, `at` | `amount` : nombre de places, `absorbed` : heure ; les places dans `room()->marks` |
| `gather` | `mode` : `near` ou `apart`, `at` | `amount` : 1 pour `near`, `absorbed` : heure |
| `named` | `uid`, `at` | `uid`, `absorbed` : heure |
| `struck` | `targets` : le rendez-vous a eu lieu, et touche ces personnes | `amount` : combien |
| `kept` | les places ont été tenues | |
| `flow`, `slack` | `angle`, `duration` | `amount` : durée, `absorbed` : angle |
| `wall` | `state` : `closing`, `held` ou `open`, `radius` | `id`, `amount` |
| `breath`, `calm` | `duration`, `most` : coups permis | `amount`, `absorbed` |
| `quake` | trop de coups : la secousse | |
| `chase` | `uid`, que la coulée suit maintenant | `uid` ; sa place dans `room()->x`, `y` |
| `refrain` | `uid`, `ability` | `uid`, `id` |

Un coup du lieu est aussi un fait `damage` ordinaire, de source 0 et de voie `room`. `Combat::room()` donne à l'affichage l'état du lieu : où est la lampe, qui la tient, si la chaîne est annoncée, ce qu'il reste de la salle.

Un serveur qui déplace lui-même les personnes (`driven`) leur applique le courant (`flowing`, `angle`, `rule.speed`, `rule.brace`) et les murs (`radius`) : le moteur ne les bouge plus. Il donne alors le rayon de la salle à `set_room`, sinon ces deux règles ne se posent pas et `set_room` rend faux.

Repère des positions : le centre du cercle est à zéro, `x` s'éloigne de l'entrée, `y` va vers la droite. Au premier donjon, les mesures viennent des plans : la lampe est à (12,4 ; 11,26), la chaîne dans l'axe de −31°. Dans les onze autres, abris, places, axes et sources sont **provisoires** : ils se règlent sur les décors quand ceux-ci existent.

## Changer un réglage

`python -m tools.combat.check` refuse une règle injuste : annonce trop courte, place qu'on n'atteint pas en marchant, abris trop peu nombreux, courant qu'on ne remonte pas, renfort hors de la salle, lampe hors d'atteinte, coup du lieu qui prendrait plus de quatre dixièmes de la vie. Ensuite : `python -m tools.combat.traces --write`, puis `python -m tools.combat.balance donjons --runs 48 --essais 3 --only dg_underways`, ou un autre donjon.
