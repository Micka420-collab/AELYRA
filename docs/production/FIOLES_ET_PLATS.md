# Fioles, remèdes, gardes et plats

Ce qui se boit et se mange, avec ses règles. Les nombres viennent de `design/data/combat.json` (`potion`) et de `design/data/food.json`. **Rien n'est branché ni testé dans Unreal**, et les mesures viennent de joueurs artificiels.

## La ceinture

Avant un combat, une personne choisit une fiole et un remède. S'y ajoutent une garde et un repas actifs.

- **Choisir, pas empiler.** La fiole choisie remplace l'Infusion de Sève gratuite, elle ne s'y ajoute pas. Un combat n'en permet qu'une, avec 45 s de recharge.
- **Rien n'est bu pour rien.** Une fiole qui n'aurait aucun effet est refusée et reste à la ceinture.
- **Le rare ne donne pas la victoire entre joueurs.** Là où l'on se bat entre joueurs, seule l'Infusion marche. Gardes et autres fioles y dorment.
- **Ce qui n'est pas bu revient**, victoire ou défaite. Partir en plein combat perd ce qu'on portait.

| Fiole | Effet |
|---|---|
| Infusion de Sève | Rend 30 % de la vitalité. Gratuite en donjon |
| Baume des Nervures | Rend 36 % en 12 s |
| Fiole à deux goulots | 25 % pour soi et pour l'équipier blessé le plus proche, à 6 m ; seul, 15 % |
| Élixir de Grande Marée | Double la prochaine technique, pendant 15 s |
| Élixir de Courant vif | 15 % plus rapide, gestes et course, pendant 15 s |
| Élixir de Carapace | Bouclier de 25 % pendant 15 s |
| Larme d'Oréa | Rend 60 % et retire tous les maux. Une par personne et par jour. Vient de quatre boss, dans 2 % des cas |
| La Dose de Soignerude | Relève un équipier à 40 %, à 3 m. Une par donjon et par groupe |

| Remède | Retire |
|---|---|
| Antidote des Cendres | putréfaction, brûlure |
| Poudre de Suture | saignement, fracture |
| Gouttes de Dégel | ralentissement, entrave |
| Eau muette | affaiblissement, vulnérabilité |

Aucun remède ne retire un étourdissement.

**Gardes.** Six gardes, une par affinité : 8 % de dégâts en moins de cette affinité pendant 20 minutes. Une seule à la fois.

**La Dose de Soignerude** se reçoit, elle ne s'achète pas : une par semaine après son chapitre, une seule à la fois dans le sac.

**Sur la route.** Les Gouttes-lampes et l'Encre de piste durent dix minutes. Le Sable du retour ramène au dernier refuge traversé, en dix secondes sans bouger ni prendre de coup, une fois par heure. Il ne marche ni en donjon, ni là où l'on se bat entre joueurs.

## Les plats

Vingt-quatre plats, un seul actif. Aucun nouveau plat ne dépasse le meilleur ancien, et le total d'un plat reste sous 9 %. Certains demandent de la compagnie : l'Assiette de plus rend le goût du dernier plat partagé, le Gâteau à deux poignées se pose à deux, et la Soupe de la file ou les Deux tartines se partagent selon leurs portions. Le Bouillon de lampes éclaire autour de soi.

## Où trouver les ingrédients

- **Au port** : farine de Nervurier, navet de Lauze, oignon des Vannes, champignon siffleur, sardine du quai, ruban d'algue, baies d'ambre, lait de caravane, œuf de grimpeur. Catégorie `ingredient` dans `items.json`.
- **Sur les créatures** : les pétales de fleur-lampe viennent de la Cosse cracheuse, le miel de carillon du Fouisseur de Strates, qui déterre les ruches. Trois chances sur dix, un ou deux à la fois. Le port n'en vend pas.
- **Chaque recette est possible.** `python -m tools.estate.check` part de ce que l'on trouve vraiment (port, créatures, récompenses, animaux), avance de recette en recette, et refuse celles qui restent bloquées. Un prix de référence ne compte pas comme une source.

**Niveau.** Une fiole, une garde, un objet de route ou un plat demande le niveau écrit sur sa fiche. Un plat partagé le demande à qui le sert, pas à ses invités.

## Ce que cela change dans les donjons

Réussite moyenne, premier essai, onze donjons, le raid à part. Le reste du réglage n'a pas bougé.

| Ceinture | Seul, très fort | Duo | Trio débutant | Trio sans soigneur | Raid à six |
|---|---:|---:|---:|---:|---:|
| Infusion seule | 41 % | 92 % | 68 % | 35 % | 49 % |
| Garde à 15 % (refusée) | 47 % | 98 % | 75 % | 51 % | 80 % |
| Garde à 8 % (retenue) | 42 % | 96 % | 77 % | 44 % | 60 % |

Les fioles qui remplacent l'Infusion donnent à peu près la même réussite qu'elle : on choisit une façon de jouer, pas une victoire. La Dose de Soignerude aide surtout un trio sans soigneur, qui passe à 52 %.

Une année simulée avec 100 personnes artificielles et les nouvelles recettes : 93 % de l'or créé ressort, dix chantiers sur douze finissent, aucun écart dans le grand livre. Ces personnes cuisinent et fabriquent, mais **ne boivent pas encore** leurs fioles : la demande réelle reste à mesurer.

## Pour brancher le jeu

| Où | Appel |
|---|---|
| Client | `belt.pick` (`flask` ou `remedy`, objet ou rien), `belt.use` (garde, lampe, encre, sable), `belt.arrive` |
| Combat, Python et C++ | `add_player(…, flask, remedy)`, puis `potion(uid)` pour la fiole, `potion(uid, objet, cible)` pour le remède ou la dose |
| Donjon joué sur un serveur de zone | `begin` rend `belts` ; `settle` attend `drunk`, `{personnage: [objets bus]}`, même vide |
| Hors donjon | `belt.carried(personnage)` avant le combat, `belt.drank(personnage, objet)` à chaque fiole bue, l'Infusion comprise |
| Statistiques | `Game.prepare(personnage, statistiques)` ajoute repas et garde, une fois, à l'entrée du combat |
| Déplacement | `belt.stirred(personnage)` dès que le personnage bouge |
| Histoire | `belt.offer(personnage, chapitre)` quand Soignerude donne sa dose |
