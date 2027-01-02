# Rareté, voix de proximité et économie, lot 3

Modèle de serveur en mémoire, testé en Python. Rien n'est encore branché dans Unreal, et rien n'est sauvegardé.

## La nacre de la treizième marée

Une matière que l'on ne peut obtenir que pendant la première année.

- Treize marées, une tous les 28 jours, du jour 28 au jour 364. Quatre basses eaux de deux heures par marée, réparties sur la journée pour tous les fuseaux horaires.
- Sur les Toits de Halmyre, zone où l'on se bat entre joueurs. Le nombre de perles suit la population : 12, plus une pour dix personnes actives.
- Trois perles par compte et par marée au plus, quel que soit le nombre de personnages. Une perle ramassée reste en danger jusqu'à la rive.
- 35 % des perles sont réservées à la barque : quarante minutes de rame, sans combat, depuis le quai d'Oréa, Halmyre, sa Porte ou ses Toits. Une personne qui ne veut pas se battre peut donc en gagner.
- Les emplacements sont tirés avec un secret du serveur. Le jeu ne les envoie qu'à 25 mètres, ce qui bloque les cartes toutes faites et les logiciels de triche qui lisent la mémoire.
- L'histoire garde ses propres perles, liées à la quête : personne ne perd le scénario pour avoir manqué une marée.

## Apparences et montures uniques

- 25 apparences : trois en nacre, dix sur des boss (1,5 % par victoire, 3 % au raid), huit d'événement, quatre de piste. Aucune ne change les statistiques, aucune ne s'achète en argent réel.
- Les pièces payantes sont à part, dans `paid_shop.json` ([Boutique](BOUTIQUE.md)). Elles ne reprennent jamais une de ces apparences.
- Quatre montures uniques par an : Vieille-Marée, Premier-Bourgeon, Celui-qui-ne-sonne-pas, Demi-Tour. Une piste de sept lieux reste ouverte quatorze jours, et ne passe que par des lieux que l'histoire a déjà ouverts. Toutes les personnes qui la finissent gardent une apparence, et une seule reçoit la monture.
- Le tirage est vérifiable : le serveur affiche l'empreinte de son secret avant la piste, puis le secret après. N'importe qui peut refaire le calcul.
- Quatre montures d'histoire, ordinaires de leur espèce, liées à la personne.

**Limites.** La personne qui administre le serveur connaît le secret avant tout le monde ; pour un tirage qui doit la contraindre aussi, il faut mêler une valeur publique future. Une personne avec plusieurs comptes a plusieurs chances : la règle « une entrée par compte » ne suffit pas à elle seule.

## Voix de proximité

- Coupée par défaut. On l'active, puis on parle en maintenant une touche. Rien n'est enregistré.
- Trois cercles : autour de soi, son groupe, sa guilde. Entre soi, ni distance ni mur, et l'on ne crie pas.
- Ouverte à tous dès 15 ans. Avant, fermée sauf accord d'un parent, qui choisit les cercles. Âge inconnu : fermée.
- Murmure à 4 mètres, voix à 16, cri à 34, hauteur comprise : un étage éloigne autant qu'un pas. Le cri dure cinq secondes, revient toutes les vingt, et n'existe pas dans les lieux sûrs.
- Des adversaires ne s'entendent que si les deux l'ont accepté. Deux personnes sont adversaires dès que l'une est dans une zone de combat entre joueurs et qu'aucun lien ne les protège. Couper et bloquer sont immédiats, et valent pour tous les personnages d'un compte.
- Douze voix au plus à la fois : le groupe, la guilde, puis les plus fortes autour. Quatre places restent toujours aux voix proches.
- Cinq signalements de personnes qui ont réellement entendu et ne sont pas liées entre elles imposent à la personne signalée une heure de silence autour d'elle, puis un regard humain. Son groupe et sa guilde l'entendent toujours. Un compte vaut un signalement, le silence suit le compte, et une nouvelle coupure demande de nouveaux signalements.

**Coût.** `voice.mixes(personnes)` calcule tout le monde en un passage, avec les voisins seulement. À quatre calculs par seconde sur ce conteneur : 5 % d'un cœur pour 1 000 personnes dispersées, 52 % pour 400 personnes au même endroit. Appeler `voice.mix` personne par personne coûte environ deux fois plus dans une foule.

Ces règles décident qui entend qui. [Le relais vocal](VOIX.md) transporte le son et applique les mêmes, comparées cas par cas. Le réglage de la portée demande encore des essais dans le jeu.

## Économie

L'or entre par les quêtes, la chasse, les donjons et le marchand. Il sort par les achats ordinaires, l'usure, les annonces, les domaines et les Grands Travaux.

- **Chasse** : une bourse d'or par jour (8, plus 1 par niveau), puis seulement des matières. Après 400 ennemis, les matières se raréfient aussi.
- **Usure** : l'équipement s'use en donjon, à chaque chute et à la chasse (48 secondes par ennemi vaincu, ou la durée réelle si le serveur la donne). Il se répare. Trop usé, il ferme les donjons, jamais le reste du jeu.
- **Grands Travaux** : un chantier par mois change un lieu. Un compte donne au plus un dixième, un cinquième sur un petit serveur. Les noms sont gravés par ordre alphabétique, sans montant ni classement.

### Une année simulée

`python -m tools.estate.economy 100 365` joue une année avec des personnes artificielles. Toutes les opérations passent par le vrai grand livre. Trois graines pour 100 personnes.

| 100 personnes | Avant | Après |
|---|---:|---:|
| Or sorti pour 1 or créé | 0,76 à 0,78 | 0,92 |
| Épargne médiane au jour 360 | 2 860 à 3 540 | 617 à 844 |
| Personne régulière, fin d'année | 4 926 à 5 209 | 1 434 à 1 566 |
| Personne passionnée, fin d'année | 3 525 à 4 001 | 1 064 à 1 085 |
| Robot le plus riche, face à la personne la plus riche | environ 5,7 fois plus | 0,75 à 0,81 fois |
| Robots ordinaires, fin d'année | environ 34 000 | 4 |
| Première maison, jour médian | 22 à 23 | 22 à 23 |
| Maisons possédées par 97 personnes | une au plus par personne | 168 à 180 |
| Chantiers finis sur 12 | 5 à 6 | 9 à 10 |
| Nacre trouvée sur prévue | 208 à 211 / 217 à 219 | 206 à 212 / 217 à 219 |
| Erreurs du grand livre | 0 | 0 |

**D'où vient la différence.** Une fatigue de chasse et de marchand au-delà de cinq jours par semaine, une réputation qui se perd sans quête ni donjon, une usure qui coupe les gains des machines, des maisons dans les cinq villes, la barque de la seconde fête, les coffres et les [frais de garde](BANQUE.md).

**Petits serveurs.** Avec 20 personnes, 2 à 10 chantiers sur 12 aboutissent selon la graine, et 7 avec 50 personnes. Sous 30 personnes actives, chacune peut donner jusqu'à un cinquième au lieu d'un dixième. Une personne seule n'en finit aucun, et tout le reste marche.

**Ce qui reste à surveiller.**

- Une personne qui ne dépense jamais rien finit l'année avec 15 000 or. Les frais de garde la freinent sans la punir.
- Un robot déguisé en vraie personne, qui joue, fait des quêtes et respecte les pauses, finit avec environ 12 000 or. Les plafonds ralentissent ; ils ne remplacent pas une détection.
- Les matières ordinaires baissent encore avec l'offre.
- Les deux premiers chantiers de l'année n'aboutissent pas : les personnes simulées gardent tout tant qu'elles ont moins de 300 or.

Les heures de jeu et les envies sont inventées. Ces chiffres comparent des réglages ; ils ne prédisent pas un vrai marché.

### Où changer chaque réglage

Tout est dans `design/data/economy.json`, sauf indication.

| Pour changer | Clé |
|---|---|
| Or de la chasse | `wild` |
| Or du marchand | `supply` |
| Coût de l'usure | `repair` |
| Réputation au port | `neighbour` |
| Fatigue de cueillette, de vente | `gather`, `market_fatigue` |
| Prix du coursier | `courier` |
| Taille des chantiers, mois par mois | `works.goal_per_active_gold`, `projects[].goal_mult` |
| Barque de fin d'année | `feast` |
| Comptes, envois, coffres, frais de garde | `bank` |
| Prix et nombre de maisons | `estate.json` : `houses`, `extra_house_mult`, `own_max` |

## Fichiers et commandes

| Fichier | Contenu |
|---|---|
| `design/data/rarities.json` | nacre, apparences, montures uniques et d'histoire |
| `design/data/voice.json` | règles de la voix |
| `design/data/economy.json` | chasse, usure, marchand, Grands Travaux |
| `tools/estate/rarity.py`, `expedition.py`, `voice.py`, `workshop.py`, `hunt.py`, `works.py` | modèle de serveur |
| `tools/estate/economy.py` | simulation d'une année |

```
python -m tools.estate.check
python -m unittest discover -s tests/estate -t .
python -m tools.estate.economy 100 365
```
