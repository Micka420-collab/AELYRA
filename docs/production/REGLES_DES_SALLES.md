# Règles des salles : Les Maillons d'Oréa

Écrites et essayées en Python, portées en C++, comparées trace à trace. **Rien n'est encore branché dans Unreal ni sur le serveur en ligne**, et les chiffres viennent de joueurs artificiels.

Dans ce premier donjon, chaque salle demande une chose, une seule, que son texte annonce déjà. Les deux premières s'apprennent sans danger, les deux dernières se jouent ensemble. Personne n'est obligé de les lire : on peut aussi passer en force, et cela coûte.

| Salle | Combat | Ce qu'elle demande |
|---|---|---|
| L'échelle des pêcheurs | Quatre gardes de cendre | Se tenir immobile quand le lieu se tait |
| La ronde de cendre | Deux sonneurs, un garde | Rendre son salut au garde |
| Le réfectoire des ancriers | Quatre chaînes rampantes | Tenir la lampe pendant que les autres frappent |
| Le puits de la chaîne | Le Casque rouge | S'écarter de la chaîne, l'y attirer, lui répondre « relève » |

## Les quatre règles

**Le silence.** Le lieu fait du bruit cinq secondes, puis se tait trois secondes. Qui fait plus de trois mètres pendant un silence est entendu, et un garde de plus arrive par la porte du fond. Un seul par silence, deux par combat, et il ne donne aucun butin. Les huit premiers dixièmes ne comptent pas, être projeté non plus. Frapper sur place ne s'entend pas.

**Le salut.** Un garde porte la main au front avant de frapper. Le saluer dans la demi-seconde retient son coup une seconde, une fois par coup. Le Casque rouge demande « Relève ? » en levant son arme : qui le salue debout à son côté, ni devant ni derrière, lui fait abandonner ce geste. Le salut part à huit mètres au plus et se recharge en trois secondes. Saluer quelqu'un d'autre ne fait rien, c'est seulement poli.

**La lampe.** Elle attend sur une desserte. Qui la porte peut soigner et protéger, jamais frapper. À huit mètres autour d'elle, les bêtes frappent deux fois moins fort, et celles que personne n'a touchées depuis deux secondes et demie s'arrêtent. Elle brûle trente secondes en tout, seulement quand on la tient. Un étourdissement ou une chute la fait tomber sur place, et une autre personne peut la reprendre. Un boss n'y est pas sensible.

**La chaîne.** Elle traverse la salle et se tend toutes les treize secondes, annoncée deux secondes et demie avant. Elle prend un quart de la vie des personnes et des bêtes qui dépassent, un peu plus à plusieurs. Une esquive au bon moment passe à travers. Elle ne blesse pas le Casque rouge : elle l'ébranle. L'attirer dessus rapproche donc le moment où il s'ouvre.

## Ce que disent les mesures

Le donjon entier, au niveau conseillé, 30 parties par case au premier essai, 48 avec trois essais :

| | Seul | Seul, très fort | Duo | Trio débutant | Trio |
|---|---:|---:|---:|---:|---:|
| Premier essai, avant les règles | 3 % | 100 % | 23 % | 30 % | 77 % |
| Premier essai, avec les règles | 13 % | 97 % | 90 % | 57 % | 100 % |
| Trois essais, avant | 17 % | 100 % | 60 % | 77 % | 100 % |
| Trois essais, avec | 29 % | 100 % | 100 % | 85 % | 100 % |

Les joueurs artificiels connaissent la règle dès qu'ils la remarquent, et une débutante la remarque moins souvent. Le gain vient surtout du salut au Casque rouge : avant, son « Relève ? » ne s'arrêtait qu'avec une technique qui interrompt. Sa puissance est passée de 13 à 14, et deux salles ont une créature de plus. Entrer seul au niveau conseillé reste un pari ; c'est le but.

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
| `salute` | `uid` de la créature, `by`, `answer` : `held`, `relieved` ou `none` | `uid`, `by`, `id` |

Un coup de chaîne est aussi un fait `damage` ordinaire, de source 0 et de voie `room`. `Combat::room()` donne à l'affichage l'état du lieu : où est la lampe, qui la tient, si la chaîne est annoncée.

Repère des positions : le centre du cercle est à zéro, `x` s'éloigne de l'entrée, `y` va vers la droite. Les mesures viennent des plans du donjon : la lampe est à (12,4 ; 11,26), la chaîne dans l'axe de −31°.

## Changer un réglage

`python -m tools.combat.check` refuse une règle injuste : annonce trop courte, renfort hors de la salle, lampe hors d'atteinte, chaîne qui prendrait plus de quatre dixièmes de la vie. Ensuite : `python -m tools.combat.traces --write`, puis `python -m tools.combat.balance donjons --runs 48 --essais 3 --only dg_underways`.
