# Rareté, voix de proximité et économie, lot 3

Modèle de serveur en mémoire, testé en Python. Rien n'est encore branché dans Unreal, et rien n'est sauvegardé.

## La nacre de la treizième marée

Une matière que l'on ne peut obtenir que pendant la première année.

- Treize marées, une tous les 28 jours, du jour 28 au jour 364. Quatre basses eaux de deux heures par marée, réparties sur la journée pour tous les fuseaux horaires.
- Sur les Toits de Halmyre, zone où l'on se bat entre joueurs. Le nombre de perles suit la population : 12, plus une pour dix personnes actives.
- Trois perles par personne et par marée au plus. Une perle ramassée reste en danger jusqu'à la rive.
- 35 % des perles sont réservées à la barque : quarante minutes de rame, sans combat. Une personne qui ne veut pas se battre peut donc en gagner.
- Les emplacements sont tirés avec un secret du serveur. Le jeu ne les envoie qu'à 25 mètres, ce qui bloque les cartes toutes faites et les logiciels de triche qui lisent la mémoire.
- L'histoire garde ses propres perles, liées à la quête : personne ne perd le scénario pour avoir manqué une marée.

## Apparences et montures uniques

- 25 apparences : trois en nacre, dix sur des boss (1,5 % par victoire, 3 % au raid), huit d'événement, quatre de piste. Aucune ne change les statistiques, aucune ne s'achète en argent réel.
- Quatre montures uniques par an : Vieille-Marée, Premier-Bourgeon, Celui-qui-ne-sonne-pas, Demi-Tour. Une piste de sept lieux reste ouverte quatorze jours. Toutes les personnes qui la finissent gardent une apparence, et une seule reçoit la monture.
- Le tirage est vérifiable : le serveur affiche l'empreinte de son secret avant la piste, puis le secret après. N'importe qui peut refaire le calcul.
- Quatre montures d'histoire, ordinaires de leur espèce, liées à la personne.

**Limites.** La personne qui administre le serveur connaît le secret avant tout le monde ; pour un tirage qui doit la contraindre aussi, il faut mêler une valeur publique future. Une personne avec plusieurs comptes a plusieurs chances : la règle « une entrée par compte » ne suffit pas à elle seule.

## Voix de proximité

- Coupée par défaut. On l'active, puis on parle en maintenant une touche. Rien n'est enregistré.
- Murmure à 4 mètres, voix à 16, cri à 34. Le cri dure cinq secondes, revient toutes les vingt, et n'existe pas dans les lieux sûrs.
- Des adversaires ne s'entendent que si les deux l'ont accepté. Couper et bloquer sont immédiats.
- Douze voix au plus à la fois, les plus proches d'abord.
- Cinq signalements de personnes qui ont réellement entendu et ne sont pas liées entre elles imposent une heure de silence, puis un regard humain.

Ce lot décide qui entend qui. Le transport du son reste à choisir, et le réglage de la portée demande des essais dans le jeu.

## Économie

L'or entre par les quêtes, la chasse, les donjons et le marchand. Il sort par les achats ordinaires, l'usure, les annonces, les domaines et les Grands Travaux.

- **Chasse** : une bourse d'or par jour (8, plus 1 par niveau), puis seulement des matières. Après 400 ennemis, les matières se raréfient aussi.
- **Usure** : l'équipement se répare. Trop usé, il ferme les donjons, jamais le reste du jeu.
- **Grands Travaux** : un chantier par mois change un lieu. Une personne donne au plus un dixième. Les noms sont gravés par ordre alphabétique, sans montant ni classement.

### Une année simulée

`python -m tools.estate.economy 100 365` joue une année avec des personnes artificielles. Toutes les opérations passent par le vrai grand livre.

| | 1 personne | 20 | 100 |
|---|---:|---:|---:|
| Or sorti pour 1 or créé | 0,97 | 0,78 | 0,78 à 0,80 |
| Première maison, jour médian | 27 | 22 | 22 à 23 |
| Écart de richesse (Gini) | sans objet | 0,50 | 0,43 à 0,45 |
| Nacre trouvée sur prévue | 0 / 156 | 124 / 167 | 208 à 211 / 217 à 219 |
| Chantiers finis sur 12 | 0 | 3 | 5 à 6 |
| Erreurs du grand livre | 0 | 0 | 0 |

Trois graines pour 100 personnes, une seule pour 1 et 20. Un serveur vide tourne sans erreur.

**Ce que la simulation a fait changer.** Au premier essai, un robot connecté vingt heures gagnait 546 or par jour et seulement la moitié de l'or ressortait. Il gagne maintenant 50 or par jour de chasse et de marchand, contre 47 pour une personne passionnée et 31 pour une personne régulière.

**Ce qui reste à régler.**

- L'or s'accumule encore : un cinquième de l'or créé ne ressort pas, et l'épargne médiane monte nettement après le jour 300. Il manque une dépense de fin d'année.
- Les matières ordinaires finissent au prix plancher du marchand : l'offre dépasse la demande.
- Un robot garde ce qu'il gagne et devient le plus riche du serveur en un an, environ huit fois l'épargne d'une personne régulière. Les plafonds ralentissent, ils ne remplacent pas une détection.
- La moitié des chantiers seulement aboutit.

Les heures de jeu et les envies sont inventées. Ces chiffres comparent des réglages ; ils ne prédisent pas un vrai marché.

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
