# Monstres et boss : modèles 3D

État : le **Crabe de quille** est modelé, peint, animé et exporté avec quatre niveaux de détail. **Il n'a pas encore été vu dans Unreal.** Les images sont des rendus Blender. **Le Casque rouge**, boss du premier donjon, est en cours. L'outil et son mode d'emploi sont dans [tools/creatures](../../tools/creatures/README.md).

![Le Crabe de quille au repos, puis grande pince levée. Rendu Blender, pas une capture du jeu.](images/crabe-de-quille.jpg)

Toutes les formes et toutes les textures sont calculées par les scripts de ce dépôt, écrits avec l'aide de Claude. Ni image générée, ni texture scannée, ni modèle tiers, ni squelette d'Epic. Budget d'achat : 0 €.

## Le Crabe de quille, mesuré

| | Livré | Règle |
|---|---:|---|
| LOD0 | 17 672 triangles | 18 000 dans `creatures.json` |
| LOD1, LOD2, LOD3 | 7 951, 3 002, 883 | 5 000 à 12 000 puis 1 000 à 3 000 dans le GDD ; le dernier pour les foules |
| Os | 42, quatre par sommet au plus | |
| Matière | une seule | |
| Textures, fichiers livrés | quatre images de **2048 px** (`BC`, `N`, `ORM`, `M`) | |
| Textures, en jeu | **1024 px** : l'import plafonne à la règle | 1 024 dans `creatures.json` |
| Gestes | attente, marche, course, touché, mort, deux attaques | une animation par attaque |

Le 2048 reste à portée de réglage pour les gros plans et les profils « ultra » et « cinématique ». La mémoire et le temps par image restent à mesurer en jeu.

**Portée.** La pince arrive à 1,01 m du centre de la bête alors que la règle frappe jusqu'à 2 m. Le geste demande donc un élan : le jeu avance la bête vers sa cible, 95 cm au plus, pendant les 15 centièmes qui précèdent le coup, toutes pattes décollées. Un essai refuse désormais un geste dont la portée visible ne rejoint pas la règle.

## Fiche d'originalité : Crabe de quille

**Fonction.** Première bête du quai d'Oréa (`orea_quay`, niveau 1). Elle racle les coques et les racines immergées. Le joueur doit comprendre de loin où est la grande pince, et la voir s'ouvrir avant le coup.

**Trois traits propres à Aelyra.**

1. *Une barque renversée.* La carapace est une coque à clin, quille en l'air, avec sa ligne de flottaison, ses tolets et le tableau de poupe d'un bateau perdu.
2. *Un outil pour chaque membre.* Le doigt de la grande pince est une herminette de charpentier, et les deux pattes arrière sont des avirons qu'il porte levés.
3. *Réparé par le Titan.* Une voie d'eau au flanc est refermée par la sève d'Oréa, seule lueur de la bête. Un anneau rompu, à demi effacé, reste peint sur la poupe.

**Deux pistes essayées.** Coque dans le sens de la marche, quille face au joueur : retenue, l'étrave et la quille donnent une silhouette qu'on reconnaît de face comme de dos. Coque en travers, comme un crabe qui marche de côté : écartée, elle cachait les pinces et ressemblait à un crabe ordinaire.

![Les deux pistes, en volumes seuls : en haut la coque dans le sens de la marche, en bas la coque en travers.](images/crabe-deux-pistes.jpg)

**Sources et droits.** Aucune œuvre n'a servi de modèle. Une revue humaine de ressemblance reste à faire.

## Ce qui est vérifié

- Une commande refait le modèle complet et relit chaque fichier : géométrie, normales, textures, os, et chaque geste os par os.
- Les sept gestes suivent `creature_combat.json` : durée, instant du contact, portée, rayon, vitesse de course. Aucune patte ne glisse, aucune pièce ne se détache de son os.
- La matière a la même formule dans nos rendus et dans Unreal : un essai rejoue le texte du nuanceur et compare.
- Le script d'import passe 37 essais sur un faux éditeur, dont un qui lit les vrais fichiers.

## Ce qui manque

- L'import réel, des captures en jeu, la mémoire et le temps par image mesurés.
- Les autres âges du crabe (jeune, ancien, doyen), ses couleurs, et la relecture de détail déjà reçue : ventre, seconde pince, nœud de la poupe.
- Les autres monstres et boss.
