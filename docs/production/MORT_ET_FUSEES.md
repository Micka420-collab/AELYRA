# Tomber, revenir, appeler à l'aide

Règles : `tools/estate/falls.py`, `tools/estate/flares.py`. Réglages : `design/data/falls.json`. Essais : `tests/estate/test_falls.py`.
Tout tourne en Python avec des joueurs artificiels. Les chutes, le baluchon et la déconnexion en plein combat sont aussi dans le serveur de zone en C++ et dans Unreal ([JEU_UNREAL.md](JEU_UNREAL.md)) ; les fusées, les donjons et le serveur multijoueur ne les ont pas encore.

## Tomber

On garde toujours son niveau, ses techniques, son or, et tout ce qui dort au coffre, chez soi, à la guilde ou en vente. Ce que l'on porte reste sur place, noué dans son manteau : **le baluchon**.

| Où l'on tombe | Ce qui se passe |
|---|---|
| Ville, arène | Rien n'est perdu |
| Frontière, avant le niveau 8 | Rien n'est perdu |
| Frontière, dès le niveau 8 | Le baluchon attend 72 h. Son propriétaire seul peut le dénouer |
| Zone de combat entre joueurs, à tout niveau | Le baluchon attend 24 h. Le premier qui le dénoue prend tout |
| Donjon | À la troisième défaite, le donjon rejette le groupe. Le baluchon attend devant la salle, 72 h, pour son propriétaire seul |

**Ne tombe jamais** : ce qui est acheté en argent réel, la tenue de départ, les objets de quête, les reliques liées à une personne, les titres. Une apparence gagnée en jeu tombe si on la porte dans son sac. Une tenue gagnée tombe si on la porte sur soi : elle revient à son propriétaire ou se perd, mais ne va à personne d'autre.

**Reprendre ses affaires.** S'approcher à trois mètres, dénouer pendant huit secondes sans se battre. Dans un donjon, il faut revenir jusqu'à la salle.

**Le Sceau de Renaissance** se brise à la place du reste, une fois, et seulement s'il sauve quelque chose.

### Les cas qui fâchent

| Cas | Réponse |
|---|---|
| Retomber avant d'avoir repris ses affaires | Le premier baluchon reste où il est. Trois au plus ; un quatrième fait perdre le plus ancien |
| Se déconnecter en plein combat | Le personnage reste là jusqu'à vingt secondes de calme |
| Quitter un donjon en plein combat | Compte comme une chute devant cette salle |
| Quitter un donjon entre deux combats | On repart avec tout, même après deux défaites |
| Le serveur annonce deux fois la même mort | Le numéro de la mort ne compte qu'une fois |
| Panne au milieu | Tout revient comme avant : rien n'est doublé, rien n'est perdu |
| Le temps est passé | Le contenu disparaît du monde. Une chose unique revient à son propriétaire |
| Le mode récit | Ne prend jamais rien |

**Choix à confirmer.** La demande disait « tu meurs si tu retournes à 0 ». Garder jusqu'à trois baluchons, et perdre le plus ancien au quatrième, est notre lecture. Pour tout perdre dès la deuxième mort, mettre `open_max` à 1 dans `falls.json`.

Avant chaque zone et chaque porte, `Falls.risk` donne à l'écran ce qui serait perdu, sa valeur, qui pourrait le prendre et pendant combien de temps.

## Appeler à l'aide

Deux fusées se trouvent sur les monstres, jamais chez un marchand.

| Fusée | Où la trouver | Qui la voit | Comment viennent les renforts |
|---|---|---|---|
| **Pousse-étoile** | Créatures hostiles dès le niveau 3, 6 fois sur 1 000 | Toutes les villes et la zone du donjon | À pied |
| **Pousse-soleil** | Dernier boss de chaque donjon, 1 fois sur 20 | Tout le serveur | Sa lumière les pose devant la porte |

1. On tire la fusée devant l'entrée. Elle reste au ciel vingt minutes.
2. Les autres lisent le donjon, le danger, les rôles qui manquent, les places, et s'ils auront le butin.
3. Ils répondent. La personne qui appelle choisit qui elle accueille : le groupe se forme.
4. Personne ne vient ? La fusée retombe dans le sac.

**Un appel n'est pas un piège.** Aucune fusée ne part d'une zone de combat entre joueurs, et sa lumière n'en sort personne. Les personnes bloquées ne se voient pas. Chacun lit combien d'expéditions l'appelant a menées avec des renforts, et combien il en a abandonnées pendant qu'ils y étaient encore. Entrer demande toujours l'accord de chacun.

**Aider se voit.** Un titre à 1, 10 et 50 personnes différentes aidées à finir un donjon : La main tendue, Veille-portes, L'étoile des autres. Ni or, ni force.

## Ce que disent les mesures

Joueurs artificiels : ces chiffres comparent des réglages, ils ne prédisent pas de vraies personnes.

**Trois défaites suffisent-elles ?** Part des groupes qui finissent avant d'être rejetés, 24 essais par ligne, au niveau conseillé, chacun avec ses [points de compétence](COMPETENCES.md) posés (`python -m tools.combat.balance donjons --runs 24 --essais 3`).

| Donjon | Seul | Seul très fort | Duo | Trio débutant | Trio | Trio sans soigneur |
|---|---|---|---|---|---|---|
| Les Maillons d’Oréa | 25 % | 100 % | 83 % | 75 % | 100 % | 96 % |
| Galerie des Murmures | 0 % | 100 % | 67 % | 29 % | 88 % | 0 % |
| La Maison de l’hôte | 8 % | 88 % | 62 % | 58 % | 100 % | 0 % |
| Sous les Vannes-Basses (district_saved) | 0 % | 83 % | 79 % | 83 % | 100 % | 0 % |
| Sous les Vannes-Basses (district_moved) | 0 % | 54 % | 83 % | 62 % | 96 % | 0 % |
| Sous les Vannes-Basses (district_deep_port) | 0 % | 62 % | 92 % | 92 % | 96 % | 0 % |
| Sous les Vannes-Basses (district_flooded) | 0 % | 83 % | 96 % | 58 % | 100 % | 0 % |
| Le Greffe des Serments | 0 % | 38 % | 100 % | 54 % | 92 % | 8 % |
| L’Ancre rouillée | 17 % | 29 % | 88 % | 92 % | 100 % | 0 % |
| Le Haut-Fourneau muet | 0 % | 25 % | 83 % | 88 % | 100 % | 0 % |
| Le Couloir des veilles | 0 % | 29 % | 71 % | 29 % | 79 % | 0 % |
| Le Pont qui crie | 0 % | 38 % | 79 % | 46 % | 79 % | 4 % |
| Le Phare mort | 0 % | 46 % | 0 % | 8 % | 88 % | 0 % |
| Le Couloir d’en face | 54 % | 62 % | 92 % | 33 % | 100 % | 0 % |

Le raid, sur 120 parties : 0 % à quatre, 17 % à six débutants, 92 % à six, 100 % à six experts, 78 % à huit.

Seul au niveau conseillé, on perd presque toujours : c'est là que la fusée sert. Un trio ordinaire garde ses affaires au moins trois fois sur quatre. La première victoire d'un donjon reste donc à la portée d'un groupe ordinaire, mais pas d'une personne seule qui insiste.

**Une année d'économie**, trois serveurs de cent personnes, trois graines (`python -m tools.estate.economy 100 365 --chutes 1`). Le nombre de chutes, la part des gens qui vont rechercher leurs affaires et celle des baluchons pris par d'autres sont des suppositions, écrites en haut du fichier.

| | Sans chute | Ordinaire | Trois fois plus |
|---|---|---|---|
| Chutes par personne | 0 | 46 | 137 |
| Baluchons repris par leur propriétaire (%) | – | 79 | 80 |
| Armes et armures disparues par personne | 0 | 18 | 52 |
| Or créé qui ressort (%) | 93 | 93 | 93 |
| Bourse d’une régulière | 1420 | 1468 | 1571 |
| Bourse d’une passionnée | 1010 | 907 | 798 |
| Ventes | 4153 | 4133 | 3874 |
| Trocs | 819 | 1009 | 1094 |
| Légendaires dans les sacs | 333 | 223 | 205 |
| Chantiers finis sur douze | 9 | 8 | 7 |

Perdre son équipement ne vide pas les bourses. Il rend rares les plus beaux objets et fait vivre le troc. Les chantiers de la ville avancent un peu moins vite.

## Ce que le serveur appelle

| Fait | Appel |
|---|---|
| Mort hors donjon, sans secours | `Falls.fallen(numéro, personne, endroit)` rend le lieu du réveil. Un numéro est oublié au bout de 24 h : rejoué plus tard, il compterait comme une nouvelle mort |
| Défaite dans un donjon | `Expeditions.settle`, comme avant : il rejette le groupe à la troisième |
| Déconnexion | `Game.absent(personne)` rend les heures pendant lesquelles le personnage reste là |
| Chaque heure | `Game.hourly()` : stèles, trocs, baluchons, fusées |
| Le personnage bouge ou reçoit un coup | `Falls.stirred(personne)`, `Truces.struck(...)` |
| Distance | poser `falls.near = f(personne, endroit, mètres)`. Sans elle, personne n'est jamais assez près |
| Donjon fini, créature vaincue | poser `expeditions.ended(expédition)` et `hunt.beaten(personne, créature)` : une fois chacun, dans la même opération que la récompense |
| Chutes et fioles d'un donjon | `run.fallen` et `run.drunk`, par personne, depuis l'entrée. Un serveur de zone les donne à `settle` dans `tally` ; s'il l'oublie une seule fois, les deux valent `None`. Qui est parti pendant le combat peut y figurer ou non |
| Serveur de zone perdu en plein combat | `Expeditions.broken(expédition, combat)` : chacun retrouve sa ceinture, sans usure ni défaite, et la rencontre se rejoue |
| Se battre avec d'autres statistiques | poser `expeditions.temper(expédition, statistiques)` ; un serveur de zone l'appelle lui-même avant de créer le combat |
| Jurer un serment à la porte | poser `expeditions.oaths(donjon)`, qui rend ceux qu'on peut jurer. Chacun nomme le sien dans `dungeon.ready`, la personne qui entre dans `dungeon.enter`, et tous doivent dire le même ; `omen` montre qui a juré quoi, et `run.oath` le garde |
| Tenues gagnées | poser `falls.outfits` : `worn`, `fall`, `recover`, `lose` |

Commandes d'un client : `fall.reach`, `fall.untie`, `flare.fire`, `flare.answer`, `flare.hush`, `flare.welcome`, `flare.come`, `flare.douse`, `dungeon.unready`. Lectures : `Falls.risk`, `Falls.of`, `Flares.sky`, `Flares.thanks`.

Effets : leurs noms sont dans `falls.json` (`fx`). Ils ne sont pas encore dessinés.

Rien n'est sauvegardé d'un lancement du serveur à l'autre, comme décidé pour tout le projet : un redémarrage efface aussi les baluchons.

## Où changer chaque réglage

| Pour changer | Clé de `falls.json` |
|---|---|
| Niveau, durée, qui peut prendre | `fall.zones` |
| Défaites permises dans un donjon | `fall.dungeon_breaths` |
| Temps pour dénouer, calme, déconnexion | `fall.untie_s`, `calm_s`, `linger_s` |
| Durée et attente des fusées | `flare.minutes`, `every_min`, `come_every_min` |
| Chance de trouver une fusée | `loot_tables.json`, tirage `flare` |
