# Donjons, première victoire et troc

Règles écrites et essayées en Python, moteur de combat porté en C++ et vérifié. **Rien n'est encore branché dans Unreal ni sur le serveur en ligne**, et aucun chiffre ne vient de vraies personnes : ce sont des joueurs artificiels.

## Ce qui existait, ce qui s'ajoute

| Existait déjà | S'ajoute ici |
|---|---|
| Douze donjons, quinze boss, un raid | Quatre coups d'équipe, répartis sur les quinze boss |
| Entrer seul si l'on est très fort | Des portes scellées par le niveau, d'autres ouvertes et mortelles |
| Butin personnel, une fois toutes les vingt heures | La première victoire d'un serveur, gravée pour toujours |
| Un marché avec séquestre et coursiers | Le troc face à face, et un tableau « je donne, je cherche » |
| Un port aux prix fixes | Le cours des objets, et des prix du port qui suivent les gens |

## Les portes

Une porte **scellée** demande son niveau à chaque personne du groupe, mode récit compris. Une porte **ouverte** laisse entrer tout le monde. C'est elle qui tue.

| Donjon | Niveau conseillé | Porte |
|---|---:|---|
| Les Maillons d'Oréa | 4 | Ouverte |
| Galerie des Murmures | 8 | Ouverte |
| Sous les Vannes-Basses | 10 | Scellée, niveau 10 |
| La Maison de l'hôte | 11 | Ouverte |
| Le Greffe des Serments | 13 | Scellée, niveau 13 |
| L'Ancre rouillée | 15 | Ouverte |
| Le Haut-Fourneau muet | 16 | Scellée, niveau 16 |
| Le Couloir des veilles | 18 | Ouverte |
| Le Pont qui crie | 18 | Scellée, niveau 18 |
| Le Phare mort | 18 | Ouverte |
| Le Couloir d'en face | 20 | Scellée, niveau 20 |
| La Nuit des Mille Noms (raid) | 20 | Scellée, niveau 20 |

### Le présage

Devant chaque porte, le jeu lit le groupe tel qu'il est et l'annonce : `Expeditions.omen(personne, donjon)`.

- **L'annonce** : deux phrases écrites pour ce donjon, et une troisième quand le danger atteint 3.
- **Le danger**, de 0 à 4 : praticable, risqué, dangereux, mortel, sans retour. Il compte la taille du groupe, l'écart de niveau, et l'absence d'une personne pour protéger ou pour soigner.
- **Les rôles qui manquent**, qui est prêt, qui a déjà reçu le butin du jour, qui est trop jeune pour la porte.
- **La stèle** : qui a vaincu en premier.

Le présage prévient, il n'interdit rien.

## Les boss se gagnent ensemble

| Coup | Ce qui se passe | La réponse |
|---|---|---|
| **Partager** | Un cercle s'ouvre autour d'une personne | On la rejoint : le coup se divise entre toutes. Seule, elle prend tout |
| **Encaisser** | Un coup énorme sur la personne qui tient le boss | Une classe de protection en prend moitié moins, une garde juste l'arrête |
| **Refermer** | Une plaie sur la personne la plus loin | La soigner à 90 % en huit secondes, sinon la plaie s'ouvre d'un coup |
| **Briser** | Un rempart couvre le boss, qui incante sept secondes | Tout le monde frappe. S'il cède, le boss reste ouvert |

Aucun de ces coups n'existe contre une personne seule : le défi solitaire reste exactement celui d'avant. Une personne à terre compte encore ; sinon il vaudrait mieux perdre quelqu'un. Les gestes et les sons de chaque boss sont dans [leur page](BOSS_GESTES_ET_SONS.md).

### Ensemble, ou chacun pour soi

Même équipe, même adresse (75 %), même équipement : épée, bâton, arc. Boss seul, premier essai, 60 parties par case, donc à une dizaine de points près.

| Boss | Ensemble | Chacun pour soi | Sans protection | Sans soin |
|---|---:|---:|---:|---:|
| Le Casque rouge | 67 % | 80 % | 35 % | 73 % |
| Le Veilleur d'Oubli | 65 % | 25 % | 7 % | 2 % |
| L'hôte sans visage | 55 % | 22 % | 20 % | 0 % |
| Le Gardien de la chaîne | 67 % | 40 % | 3 % | 0 % |
| La Mère de la Pente | 70 % | 13 % | 0 % | 0 % |
| Le Portier du sas | 73 % | 13 % | 0 % | 0 % |
| Le Chœur noyé | 70 % | 38 % | 0 % | 0 % |
| Le Greffier | 50 % | 30 % | 0 % | 5 % |
| Le Nœud de rouille | 80 % | 23 % | 40 % | 0 % |
| Contremaître Coulefonte | 68 % | 20 % | 0 % | 0 % |
| La Dernière Veilleuse | 45 % | 15 % | 0 % | 0 % |
| Le Gardien du pont | 58 % | 18 % | 2 % | 0 % |
| L'Écho de la balise | 65 % | 23 % | 8 % | 5 % |
| Le Premier Coup | 60 % | 10 % | 30 % | 0 % |
| Gardien des Mille Visages (raid) | 38 % | 23 % | 0 % | 0 % |

**Le Casque rouge fait exception, et c'est voulu.** Premier donjon, niveau 4 : son seul coup d'équipe est faible, il apprend le geste sans punir. Jouer chacun pour soi y passe encore.

### Le donjon entier

Premier essai, 30 parties par case, chacun avec ses [points de compétence](COMPETENCES.md) posés. Un groupe qui tombe reprend au dernier point de passage.

| Donjon | Seul, au niveau | Seul, très fort | Duo | Trio débutant | Trio | Trio expert |
|---|---:|---:|---:|---:|---:|---:|
| Les Maillons d'Oréa | 10 % | 100 % | 47 % | 37 % | 87 % | 100 % |
| Galerie des Murmures | 0 % | 83 % | 40 % | 7 % | 50 % | 97 % |
| La Maison de l'hôte | 0 % | 77 % | 33 % | 30 % | 80 % | 100 % |
| Sous les Vannes-Basses (quatre versions) | 0 % | 33 à 50 % | 47 à 63 % | 10 à 50 % | 57 à 83 % | 93 à 100 % |
| Le Greffe des Serments | 0 % | 10 % | 83 % | 20 % | 57 % | 93 % |
| L'Ancre rouillée | 7 % | 23 % | 37 % | 53 % | 90 % | 97 % |
| Le Haut-Fourneau muet | 0 % | 7 % | 47 % | 27 % | 70 % | 100 % |
| Le Couloir des veilles | 0 % | 10 % | 23 % | 20 % | 63 % | 77 % |
| Le Pont qui crie | 0 % | 27 % | 43 % | 27 % | 53 % | 93 % |
| Le Phare mort | 0 % | 33 % | 0 % | 3 % | 33 % | 97 % |
| Le Couloir d'en face | 27 % | 60 % | 63 % | 10 % | 70 % | 90 % |

Raid, 120 parties par case : 54 % à six, 45 % à huit, 90 % à six experts, 12 % à six débutants, 0 % à quatre. Avant les boss d'équipe, un trio ordinaire gagnait 80 à 100 % du temps, coordonné ou non. Avec trois essais, et sans aucun point posé : voir [l'équilibre de la Trame](COMPETENCES.md#léquilibre).

## La première victoire

La première équipe d'un serveur à finir un donjon grave ses noms sur la stèle devant sa porte. Tout le serveur l'apprend aussitôt.

- **Qui est premier.** L'heure du dernier coup compte, pas celle où le message arrive. Deux équipes à moins de dix secondes sont premières toutes les deux.
- **La gravure sèche trois jours.** Les noms paraissent tout de suite, marqués « à confirmer ». Ensuite ils ne bougent plus, et le butin est remis. Entre-temps, une personne chargée du serveur peut annuler une victoire, avec une raison ; l'équipe suivante hérite de la place.
- **Le butin.** Une relique mythique propre à ce donjon, et une des meilleures pièces que son boss peut déjà donner, pour sa classe. La relique se montre et se troque ; elle n'a aucune statistique. Les premiers reçoivent donc de la chance et de la gloire, jamais une force que les autres ne pourraient pas avoir.
- **Pour qui.** Il faut avoir été là jusqu'au bout et avoir au plus deux niveaux de moins que conseillé. Une personne reçoit une seule part, et trois butins de ce genre au plus. Son nom, lui, se grave toujours.
- **Seul.** La première personne à finir le donjon seule est nommée à part. Le mode récit ne grave rien.
- **Les suivants** voient les noms, la durée du combat, et combien d'équipes sont venues après.

| Donjon | Relique | Ce qu'elle montre |
|---|---|---|
| Les Maillons d’Oréa | Sifflet de la treizième ronde | Un sifflet noir de suie. Quand on marche, douze pas répondent, un peu derrière. |
| Galerie des Murmures | Masque au vrai visage | Un masque de plâtre qui ne montre jamais que la personne qui le porte, telle qu’elle est. |
| Sous les Vannes-Basses | Clef des quatre eaux | Une clef de vanne mouillée depuis toujours. Quatre gouttes tournent autour sans tomber. |
| La Maison de l’hôte | Couvert de l’invité | Une fourchette d’argent qui fume, comme si l’on venait de servir. |
| Le Greffe des Serments | Plume qui ne raye plus | Une plume brisée en deux et recousue. Derrière elle, l’encre s’écrit toute seule dans l’air. |
| L’Ancre rouillée | Clou du premier souffle | Un clou rouge, chaud, qui bat une fois toutes les huit secondes. Comme un Titan. |
| Le Haut-Fourneau muet | Braise de la dernière équipe | Une braise dans une cage de fonte. Elle rougit quand un compagnon approche. |
| Le Couloir des veilles | La quatre cent sixième lance | Une pointe de lance pâle, montée en broche. La nuit, elle regarde la mer. |
| Le Pont qui crie | La planche intacte | Une planche sans une marque, portée dans le dos. Un filet de brouillard en tombe sans arrêt. |
| Le Phare mort | Éclat qui dit vrai | Un morceau de lentille. Ce qu’il éclaire projette deux ombres, dont une ne ment pas. |
| Le Couloir d’en face | Le heurtoir d’en face | Un heurtoir sans porte. Il frappe tout seul, trois fois, quand on arrive quelque part. |
| La Nuit des Mille Noms | Le clou aux mille noms | Un clou de cloche couvert de noms gravés. On y lit toujours celui de la personne qui regarde. |

## Le troc

**Face à face**, dans la même ville. On invite, on pose ses objets, on accepte. Ce qui est posé quitte vraiment son propriétaire. Toute offre qui change fait tomber les deux accords, et l'accord porte sur la version exacte que l'on a sous les yeux. Partir, changer de zone, entrer dans un donjon ou se taire dix minutes rend tout à chacun.

**Au tableau**, « je donne ceci, je cherche cela ». La marchandise est mise de côté. Quelqu'un d'une autre ville paie un coursier. Sans réponse, tout revient après quatorze jours.

- Seul ce qui se vend se troque. Les animaux passent par le marché.
- Chaque personne paie 3 % de la valeur de référence de ce qu'elle reçoit. L'écran montre ces frais avant l'accord.
- Un seul côté met de l'or. Cet or suit les règles du marché : au-dessus de la valeur habituelle, toute la somme arrive le lendemain, et ce qui dépasse compte dans la même limite entre deux personnes. L'écran montre cette somme avant l'accord.
- Donner sans rien demander reste permis.

## Une économie qui suit les gens

**Le cours** (`Market.course`). Le prix médian vraiment payé en trente jours, et sa tendance sur sept. Il faut cinq paires de personnes différentes et trois vendeurs, sinon le tableau ne dit rien. Un troc qui mêle or et objet du même côté ne compte pas : son or n'est qu'une partie du prix.

**Le port.** Plus on lui achète une chose, plus il la vend cher, 25 % de plus au maximum. Plus on lui en apporte, moins il la paie, 30 % de moins au maximum. Il oublie en une semaine. Une personne seule n'y change presque rien : c'est la foule qui décide.

**Sur une année simulée**, cinq serveurs de cent personnes : 92 à 93 % de l'or créé ressort, comme avant ; l'épargne médiane finit entre 680 et 950 or ; huit à onze chantiers de la ville sur douze sont finis, contre dix ou onze avant ; environ huit cents trocs ; aucun écart dans le livre.

## Ce que le serveur appelle

| Fait | Appel |
|---|---|
| Fin d'un combat de donjon | `Expeditions.settle` : la stèle s'écrit toute seule |
| Chaque heure | `Firsts.dry()`, `Barter.sweep()` |
| Annonce à tous | nouvelles lignes de `Firsts.news` : `dungeon.first`, puis `dungeon.engraved` |
| Annulation par une personne chargée du serveur | `Firsts.annul(donjon, expédition, raison)` |
| Déconnexion | `Barter.crossed(personne)` |

Commandes d'un client : `barter.invite`, `accept`, `offer`, `agree`, `leave`, `post`, `take`, `cancel`. `market.shop` et `market.buyback` acceptent le prix lu à l'écran. Rien n'est sauvegardé d'un lancement du serveur à l'autre, comme décidé pour tout le projet : la stèle non plus, pour l'instant.

## Où changer chaque réglage

| Pour changer | Fichier | Clé |
|---|---|---|
| Porte, annonce, relique | `dungeons.json` | `door`, `herald`, `first` |
| Égalité, séchage, limites | `dungeons.json` | `first_rules` |
| Un coup d'équipe | `creature_combat.json` | attaques qui portent `team_min` |
| Troc, cours, prix du port | `economy.json` | `barter`, `course`, `port_swing` |

## Vérifier

```sh
python -m tools.combat.check && python -m tools.estate.check
python -m unittest tests.combat.test_team tests.estate.test_firsts tests.estate.test_barter
python -m tools.combat.balance equipe --runs 60     # ensemble, ou chacun pour soi
python -m tools.estate.economy 100 365
```

## Ce qui reste à voir avec de vraies personnes

- Avec les points de compétence, le raid est peut-être devenu trop facile : 88 % à six en trois essais, contre 73 % avant eux.
- Le Phare mort et Le Couloir des veilles ne se passent presque jamais à deux.
- Les joueurs artificiels se rejoignent sans se parler : de vrais groupes feront mieux avec la voix, ou moins bien sans.
