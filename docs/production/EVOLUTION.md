# Évolution visible, tenues et expérience

Modèle de serveur en mémoire, testé en Python. Rien n'est encore branché dans Unreal, et rien n'est sauvegardé.

Micka demande que l'on reconnaisse au premier regard la personne qui vient d'arriver, celle qui joue depuis le début et celle qui est devenue très forte, et que chacun puisse changer de tenue. Ce lot écrit les règles, les tables et le serveur. Le détail de chaque plaque et de chaque tenue est dans le [livret de la garde-robe](../narration/GARDE_ROBE.md).

## Où en est chaque partie

| Partie | État |
|---|---|
| Règles, tables et contrôle des tables | Testé avec limitations : joueurs artificiels, jamais de vraies personnes |
| Serveur en mémoire : points, plaques, nœuds, exploits, titres, tenues, perte et couture | Testé avec limitations : rien n'est gardé quand il s'arrête |
| Modèles 3D des neuf plaques et des treize pièces | Non commencé |
| Écrans Tenues, Évolution, Titres, Vu par les autres | Non commencé |
| Gains de points dans la zone C++ et dans Unreal | Non commencé |

## Ce que l'on voit sur quelqu'un

Chaque signe dit une seule chose, et aucun ne s'achète.

| Signe | Ce qu'il dit | Comment il se gagne |
|---|---|---|
| Neuf plaques de mue | le niveau | une par palier, de 3 à 24 ; sept jours pour pousser, une à la fois |
| La tenue de l'école | le chemin | neuve au niveau 1, portée au 10, racontée au 18 : même coupe, même couleur, d'autres matières |
| Le fil des exploits | la force | 12 exploits, cinq rangs ; deux rangs bougent, et seulement au repos |
| La cordelette à nœuds | l'ancienneté | un nœud par marée de 28 jours, si l'on finit quelque chose trois jours différents |
| Le bouton de trop | la première année | une tenue de la première année, et la quête qui raconte ce bouton |
| Les pièces des villes | les voyages | une par ville où l'on a rendu service |
| Les pas mouillés | le titre « Pleine mer » | le plus de donjons différents finis sans aide sur une marée ; en ville seulement |
| Les titres | un fait précis | 43 titres |

Le niveau, le rang et la plaque portée se voient toujours. Le titre, l'ancienneté et la guilde peuvent se cacher.

La force et l'ancienneté restent séparées : une personne arrivée au jour 200 peut devenir aussi forte que les autres, et n'aura jamais leurs nœuds. Une marée manquée ne se rattrape pas.

## L'expérience

- Il faut 100 × (niveau − 1)² points en tout. Le niveau 24 est le plus haut de la première année.
- On gagne des points en faisant ce que l'on n'avait pas encore fait. Ce qui se répète a une limite par jour ou par semaine.
- L'or, l'échange, l'argent réel, le combat entre joueurs et le temps de connexion ne donnent aucun point. Rien n'en retire, pas même une chute.
- L'histoire porte la personne : finir une quête principale donne au moins le niveau que demandent les suivantes. Personne n'attend devant une porte fermée.
- Une créature, ou un donjon déjà fini, ne rapporte plus rien six niveaux plus haut. Une première victoire compte toujours.

| Ce que l'on fait | Première fois | Ensuite | Limite |
|---|---:|---:|---|
| Quête principale | 300 | | |
| Quête annexe ou d'exploration | 75 | | |
| Donjon à pleine difficulté | 120 | 60 | 3 par jour |
| La Nuit des Mille Noms | 480 | 240 | 1 par jour |
| Donjon en mode récit | 60 | | avant la première vraie victoire |
| Créature sauvage | 1 | 1 | 100 par jour |
| Service du tableau | 40 | 40 | 3 par semaine, tous différents |
| Fête ou événement | 40 | | une fois par jour et par événement |
| Croisement de deux villes | 20 | | |
| Stèle | 30 | | |
| Nouvelle recette | 20 | | |
| Première naissance d'une espèce | 30 | | |
| Piste suivie jusqu'au bout | 60 | | |

### Une année simulée

`python -m tools.evolution.simulate 5` joue une année entière avec des personnes artificielles, par le vrai serveur. Le chiffre est le niveau, et entre parenthèses le nombre de plaques entières.

| Qui | Sem. 4 | Sem. 13 | Sem. 26 | Sem. 39 | Sem. 52 | Exploits | Fil | Nœuds | Villes | Tenues | Titres | Quêtes | Niveau 24 |
|---|---:|---:|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---:|
| Flâneuse | 6 (1) | 11 (3) | 14 (4) | 18 (6) | 20 (7) | 3 | cuivre | 13 | 8 | 15 | 23 | 125 | |
| Régulière | 8 (2) | 13 (3) | 17 (5) | 20 (6) | 22 (8) | 4 | ambre | 13 | 8 | 20 | 24 | 125 | |
| Passionnée | 9 (2) | 15 (4) | 20 (7) | 24 (9) | 24 (9) | 5 | ambre | 13 | 8 | 22 | 26 | 125 | jour 253 |
| Passionnée et très forte | 9 (2) | 15 (4) | 20 (7) | 24 (9) | 24 (9) | 12 | étoile | 13 | 8 | 23 | 35 | 125 | jour 260 |
| Régulière, arrivée au jour 200 | | | | 19 (6) | 22 (8) | 4 | ambre | 6 | 8 | 10 | 20 | 125 | |
| Histoire seulement | 5 (1) | 10 (2) | 14 (4) | 18 (6) | 20 (7) | 0 | lin | 9 | 5 | 6 | 8 | 44 | |
| Robot de chasse | 6 (1) | 10 (3) | 14 (4) | 17 (5) | 20 (6) | 0 | lin | 0 | 0 | 0 | 0 | 0 | |

**Limites.** La durée de chaque activité est supposée : 35 minutes pour une quête principale, 20 pour une annexe, 25 pour un donjon, 60 pour le raid, 12 pour un service, 45 créatures à l'heure. Les chances de finir un donjon sans aide viennent des simulations de combat. Le robot de chasse atteint le niveau 20 en un an, sans une seule tenue ni un seul nœud : le plafond de 100 créatures par jour le ralentit, il ne remplace pas une détection.

Les niveaux demandés par 30 quêtes des chapitres sept et huit ont baissé, pour que l'histoire seule suffise à finir l'année.

## Les tenues

- 26 tenues et 55 allures : 14 rares, 8 épiques, 4 légendaires. Elles viennent de l'histoire, des votes, des donjons, des fêtes, des voyages et des savoir-faire.
- Aucune ne change une statistique, ne s'échange, ne se tire au sort ni ne s'achète. Sept ne se gagnent que la première année.
- Une tenue de vote montre ce que la personne a choisi et ce que le serveur a décidé.
- On change de tenue partout hors combat, après dix secondes de calme. Au moins cinq plaques restent visibles avec n'importe quelle tenue.
- **À la mort**, la tenue portée reste sur place, comme le veut Micka pour ce qui se gagne en jeu. Qui la retrouve la reprend entière. Sinon, Faufiline la recoud : 40, 80 ou 160 pièces d'or, et deux, trois ou cinq jours. Elle garde alors un point de travers. Une perte définitive aurait poussé les plus forts à laisser leurs plus belles tenues au coffre, donc à ne plus rien montrer.

## Rien ne traverse rien

Micka demande qu'une cape ne traverse jamais les jambes et que rien ne traverse le personnage. Les tables portent donc des règles de contact, lues avant la modélisation.

- Une seule étoffe flotte à la fois : celle d'une tenue prend la place de la cape de l'école. Sous une pièce rigide, l'étoffe est épinglée.
- Chaque étoffe dit où passent les jambes, ce qu'elle fait sur un banc et en selle, et comment l'arme se porte par-dessus. Chaque pièce qui pend a un angle au plus.
- Chaque plaque dit comment elle vit avec la capuche, la cape et les manches des cinq écoles.
- Le contrôle compare la longueur de chaque étoffe aux repères du squelette commun. Il a déjà trouvé deux erreurs : une cape annoncée aux mollets qui s'arrêtait aux genoux, et une demi-cape qui descendait sur la cordelette.
- Treize gestes sont à essayer image par image, sur les cinq héros, aux deux bouts de chaque réglage du corps. Cet essai reste à faire : il demande les modèles.

## Le serveur

| Fichier | Rôle |
|---|---|
| `tools/evolution/rules.py` | calculs purs : niveau, pousse, rang |
| `tools/estate/evolution.py` | points, plaques, nœuds, exploits, titres, titre « Pleine mer », ce que voient les autres |
| `tools/estate/outfits.py` | armoire, allures, couture, tenue laissée sur place |
| `tools/evolution/check.py` | contrôle des tables : `python -m tools.evolution.check` |
| `tools/evolution/render.py` | livret et table `lift` : `python -m tools.evolution.render` |
| `tools/evolution/simulate.py` | année simulée |

Le reste du serveur annonce un fait : une quête finie, un donjon, une créature vaincue, une chute, une stèle, une fête. `tests/evolution` vérifie ces branchements. `Evolution.fact` inscrit le fait une seule fois, puis en tire les points, les exploits, les pièces et les tenues. Le client n'envoie que huit demandes, et aucune ne dit ce qu'il a fait : `outfit.wear`, `outfit.remove`, `outfit.open`, `outfit.sew`, `outfit.mend`, `outfit.tier`, `title.wear` et `look.show`. Le prix de la couture est répété dans la demande : s'il a changé entre-temps, elle est refusée.

Le dessin de la neuvième plaque est tiré une fois par personne, par le serveur.

« Ouvre la marche » ne se donne pas à la fin du donjon : c'est la stèle qui l'accorde, une fois sèche, trois jours plus tard ([`firsts.py`](../../tools/estate/firsts.py)). Une victoire annulée entre-temps ne laisse donc aucun titre, l'équipe qui hérite de la place le reçoit, et deux équipes arrivées ensemble l'ont toutes les deux.

## Ce qui reste à brancher

- **Zone C++.** `native/zone/growth.h` lit `experience.json` : créatures, quêtes et premières recettes y font monter le niveau, comme ici. Donjons, stèles, fêtes et services attendent leur appel, `Realm::learn`. Les plaques, les tenues et les titres n'y sont pas encore.
- **Écrans et scènes.** Quatre pages et quatre petites scènes sont décrites, aucune n'est à l'écran.
- **Mesures dans Unreal.** Triangles, distance de lecture, tissu simulé : les nombres des tables sont des cibles.

## Où changer chaque réglage

| Pour changer | Table |
|---|---|
| La vitesse de montée | `square`, puis les points de `gains`, dans `experience.json` |
| Le dernier niveau de l'année | `cap_level` dans `experience.json` |
| Le niveau demandé par une quête | `min_level` dans `quests.json`, puis `python -m tools.evolution.render` |
| Le temps de pousse d'une plaque | `grow_days` dans `evolution.json` |
| Les exploits de chaque rang | `feats` dans `ranks`, dans `evolution.json` |
| Les jours demandés par nœud | `days_needed` dans `knots`, dans `evolution.json` |
| Le prix et la durée de la couture | `mend` dans `outfits.json` |
| Les règles de contact | `contact` dans `outfits.json` |
