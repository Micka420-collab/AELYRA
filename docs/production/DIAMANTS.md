# Donner sa parole, gagner un diamant

![Deux diamants sur la table du lapidaire. À gauche, celui qu'une parole a fait naître, avec son fil d'or roux. À droite, celui qui s'achète, clair et vide. Rendu Blender.](images/diamants.jpg)

*Rendu Blender, pas une capture du jeu.*

Règles : `tools/diamonds`. Données : `design/data/diamonds.json`. Essais : `tests/diamonds`.

**État : testé avec limitations.** Tout tourne en Python, dans les vraies règles du donjon, avec des joueurs artificiels. Rien n'est encore dans Unreal ni dans le serveur multijoueur. **Rien n'est en vente** : la vitrine est fermée, aucun des quatorze objets n'est modélisé, et aucun paiement n'existe.

## L'idée

> Une parole tenue durcit. On appelle ça un diamant.

À côté de l'or, AELYRA a une seconde monnaie pour les objets rares. On ne la ramasse pas et elle ne tombe pas d'un monstre : on la gagne en **promettant** quelque chose devant un donjon, puis en le faisant.

1. Devant une porte que l'on a déjà passée une fois, le groupe choisit une parole : « Personne ne tombe, pas même une fois ». Chacun la donne, et tous donnent la même.
2. Le serveur regarde. Il compte les défaites, les chutes, les fioles bues et le temps de combat.
3. Le donjon est fini et la parole tenue : chaque personne reçoit ses diamants, qui sèchent trois jours. La parole est rompue : rien n'est perdu, sauf la parole du jour.
4. À l'établi lapidaire de Vesperine, les diamants paient des objets rares, pour toujours.

Un diamant gagné garde la gravure de son exploit, « Tous debout · La Maison de l'hôte ». L'objet qu'il paie aussi.

## Ce qui rend une parole difficile, sans être injuste

| Règle | Pourquoi |
|---|---|
| Une parole par jour, trois gardées en réserve | Elle a du poids, et un robot ne peut pas essayer jusqu'à ce que cela passe. Qui ne joue que le week-end en a d'avance |
| On se bat avec **la force du lieu** | Un équipement légendaire, un plat ou de l'or n'aident pas. Restent les techniques que l'on a apprises, autant de points de compétence qu'une personne du lieu, et la façon de jouer |
| On a déjà fini ce donjon une fois | Personne ne promet ce qu'il ne connaît pas |
| Une parole tenue ne paie qu'une fois par donjon | Refaire le même exploit cent fois ne rapporte rien : il faut en tenter un autre |
| On ne vient pas plus nombreux que prévu : trois au plus, six pour La Nuit des Mille Noms | À quatre, des joueurs ordinaires tenaient « D'un seul souffle » 83 fois sur 100 au Couloir d'en face, contre 33 à trois (trente donjons joués). Venir moins nombreux reste permis |
| On entre ensemble, on finit ensemble | Une place laissée en route rompt la parole |
| La moitié du groupe au moins a quelque chose à y gagner | Une équipe d'experts ne peut pas porter des acheteurs à la chaîne |
| Sortir avant le premier combat rend la parole | Se tromper de porte ne coûte rien. Après, c'est trop tard |
| Une panne du serveur rend la parole | Si le serveur ne sait pas ce qui s'est passé, ce n'est la faute de personne |
| Les paroles des semaines passées restent | Qui n'était pas là n'a rien manqué |

## Les quinze paroles

Sept se donnent toujours. Les huit autres arrivent au fil des semaines : une nouvelle parole à une porte chaque semaine, pendant un an, et elle reste ensuite.

<!-- diamants:paroles, tiré de design/data/diamonds.json par python -m tools.diamonds.pages --corrige -->
| Parole | Ce que l'on promet | Proposée | Portes | Diamants | Tenue par de très bons joueurs | Par des joueurs ordinaires |
| --- | --- | --- | --- | --- | --- | --- |
| **D’un seul souffle** | Aucun combat perdu, de la porte au dernier coup. | Toujours | 12 | 2 | 63 à 92 % | 18 à 52 % |
| **Tous debout** | Personne ne tombe, pas même une fois. | Toujours | 12 | 2 à 4 | 32 à 70 % | 2 à 28 % |
| **Fioles fermées** | Personne ne boit une seule fiole. | Toujours | 8 | 1 à 2 | 92 à 100 % | 47 à 68 % |
| **Une place vide** | Une personne de moins que prévu, du début à la fin. | Toujours | 6 | 1 à 2 | 93 à 100 % | 33 à 67 % |
| **Avant la relève** | Tous les combats en moins de N minutes. La marche ne compte pas. | Toujours | 12 | 2 à 4 | 37 à 87 % | 2 à 35 % |
| **En solitaire** | Une seule personne, du début à la fin. | Toujours | 2 | 2 à 6 | 12 à 50 % | 0 à 42 % |
| **Parole d’honneur** | Personne ne tombe, personne ne boit, et tous les combats en moins de N minutes. | Toujours | 12 | 3 à 6 | 18 à 65 % | 0 à 8 % |
| **À jeun** | Aucun combat perdu, et personne ne boit de fiole. | Une semaine | 7 | 2 | 58 à 88 % | 18 à 35 % |
| **Sans se retourner** | Une personne de moins que prévu, et aucun combat perdu. | Une semaine | 7 | 2 à 3 | 42 à 82 % | 15 à 42 % |
| **Coude à coude** | Une personne de moins que prévu, et personne ne tombe. | Une semaine | 7 | 2 à 4 | 32 à 85 % | 5 à 43 % |
| **Au pas de course** | Personne ne tombe, et tous les combats en moins de N minutes. | Une semaine | 7 | 2 à 6 | 23 à 65 % | 2 à 23 % |
| **La gorge sèche** | Une personne de moins que prévu, et personne ne boit de fiole. | Une semaine | 6 | 1 à 2 | 85 à 100 % | 43 à 65 % |
| **Le thé attendra** | Personne ne boit de fiole, et tous les combats en moins de N minutes. | Une semaine | 6 | 2 à 4 | 25 à 83 % | 5 à 23 % |
| **Les absents ont tort** | Une personne de moins que prévu, et tous les combats en moins de N minutes. | Une semaine | 6 | 2 à 4 | 20 à 58 % | 7 à 23 % |
| **Contre toute attente** | Une personne de moins que prévu, personne ne tombe, et personne ne boit de fiole. | Une semaine | 6 | 2 à 6 | 20 à 77 % | 2 à 37 % |
<!-- fin:paroles -->

« Portes » compte les donjons qui la proposent. Le temps N change d'une porte à l'autre : il est dans le tableau suivant.

## Les douze portes

<!-- diamants:portes -->
| Donjon | Niveau | Groupe | Force laissée | Temps, au complet | Temps, à un de moins | Diamants, toujours | Diamants, au fil de l'année |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Les Maillons d’Oréa | 4 | 3 | 75 % | 2 min 20 | 3 min 10 | 14 | 12 |
| Galerie des Murmures | 8 | 3 | 85 % | 4 min 20 | 6 min | 15 | 8 |
| Sous les Vannes-Basses | 10 | 3 | 95 % | 3 min 30 | 5 min | 9 | 10 |
| La Maison de l’hôte | 11 | 3 | 93 % | 3 min 10 | 4 min 50 | 24 | 17 |
| Le Greffe des Serments | 13 | 3 | 93 % | 3 min 20 | 4 min 50 | 12 | 14 |
| L’Ancre rouillée | 15 | 3 | 83 % | 5 min 10 | 7 min 40 | 14 | 10 |
| Le Haut-Fourneau muet | 16 | 3 | 98 % | 3 min 50 | 5 min 30 | 12 | 9 |
| Le Pont qui crie | 18 | 3 | 100 % | 4 min | 5 min 50 | 17 | 11 |
| Le Phare mort | 18 | 3 | 97 % | 5 min 50 | 11 min 40 | 14 | 10 |
| Le Couloir des veilles | 18 | 3 | 100 % | 4 min | 5 min 50 | 17 | 15 |
| Le Couloir d’en face | 20 | 3 | 100 % | 2 min 30 | 2 min 50 | 16 | 14 |
| La Nuit des Mille Noms | 20 | 6 | 100 % | 4 min 20 | 5 min 20 | 18 | 17 |
| **Total** |  |  |  |  |  | **182** | **147** |
<!-- fin:portes -->

« Force laissée » : la part de la force d'une personne du niveau conseillé, équipée simplement, que la parole laisse à chacun. Elle est réglée porte par porte pour que « D'un seul souffle » réussisse à peu près six fois sur dix, à mi-chemin entre très bons joueurs et joueurs ordinaires.

Personne n'écrit ce que paie une parole : cela se déduit de sa difficulté mesurée.

<!-- diamants:paliers -->
| Réussite moyenne mesurée | Diamants par personne |
| --- | --- |
| 85 % et plus | Rien : la parole n'est pas proposée |
| 70 à 84 % | 1 |
| 40 à 69 % | 2 |
| 28 à 39 % | 3 |
| 15 à 27 % | 4 |
| 5 à 14 % | 6 |
| Moins de 5 % | Rien : la parole n'est pas proposée |
<!-- fin:paliers -->

## La vitrine

Quatorze objets. Aucun ne rend plus fort, plus rapide ou plus riche, aucun ne se tire au sort, aucun n'a de date de fin : le fichier de données n'a pas de place pour l'écrire, et toute clé inconnue est refusée. Un prix peut baisser, jamais monter : cette promesse-là, seule la relecture la tient.

<!-- diamants:objets -->
| Objet | Où | Diamants | En euros | Ce que l'on lit dans la vitrine |
| --- | --- | --- | --- | --- |
| **Cape des paroles tenues** | Sur soi | 30 | 30 € | Un point brodé par parole tenue. Achetée sans en tenir une seule, elle reste nue. |
| **Vitrail des paroles** | Chez soi | 24 | 24 € | Un carreau par parole tenue. Le matin, il les raconte sur le mur d’en face. |
| **Titan d’étagère** | Chez soi | 20 | 20 € | Il marche sur ton étagère au pas du vrai. S’il se couche, va voir dehors. |
| **Nuage de compagnie** | Avec soi | 15 | 15 € | Il te suit, arrose les fleurs au passage, et boude quand tu montes en selle. |
| **Miroir du premier jour** | Chez soi | 14 | 14 € | Tu t’y vois comme à ton arrivée : mêmes habits, même sac, même air perdu. |
| **Chapeau déjà habité** | Sur soi | 12 | 12 € | Un oiseau y niche. Il aime la pluie, la musique, et très peu la course. |
| **La Vitre d’hier** | Chez soi | 12 | 12 € | Derrière elle, il fait toujours le temps d’hier. Et hier, tu étais là aussi. |
| **Étui qui se souvient** | Sur soi | 10 | 10 € | Il grave tout seul la silhouette du dernier boss que tu as vaincu. |
| **Carnet qui dessine seul** | Avec soi | 10 | 10 € | Il croque les lieux que tu découvres. Il rate toutes les mains. |
| **Marée en bouteille** | Chez soi | 8 | 8 € | Elle monte et descend avec la vraie. Surtout, ne l’ouvre pas. |
| **Une voix du Serment** | Chez soi | 8 | 8 € | Boîte à musique d’une seule voix, celle de ta classe. À cinq, c’est l’orchestre. |
| **La Bouilloire bavarde** | Chez soi | 6 | 6 € | Elle siffle un air pour chaque invité, et s’en souvient la fois d’après. |
| **La Plante des visites** | Chez soi | 6 | 6 € | Une feuille par personne qui passe ta porte. Elle ne compte jamais deux fois. |
| **La Chaise de plus** | Chez soi | 5 | 5 € | Il y en a toujours une de plus que d’invités. Personne ne sait d’où elle sort. |
<!-- fin:objets -->

- **Mérité ou Acheté.** Payé seulement avec des diamants gagnés, un objet est « Mérité » et porte les gravures des paroles qui l'ont payé. Un seul diamant acheté, et il est « Acheté », sans gravure. La gravure ne se vend pas.
- **Lié au compte.** Il ne se perd pas à la mort, ne se donne pas, ne se troque pas, ne se démonte pas et ne se revend nulle part, pas même contre l'or de style de la boutique. Un essai le présente à chaque commande du jeu qui prend un nom : aucune n'en veut, aucune ne rend d'or. Un diamant acheté ne devient donc jamais de l'équipement.
- **Sept signes restent à ceux qui jouent.** Plaques de mue, fil lumineux, cordelette à nœuds, bouton dépareillé, pièces sur la manche, pas mouillés et titres : aucun objet de la vitrine ne les porte, et un contrôle le vérifie.
- **Quatorze jours pour changer d'avis.** L'objet rendu, chaque diamant revient d'où il venait. Une fois par objet : le reprendre est définitif.
- **Rien n'est réservé aux acheteurs.** Le jeu donne de quoi tout obtenir sans payer un centime, et un contrôle le vérifie.

## En euros, plus tard

Décision du 30 décembre 2026 : les diamants s'obtiennent **en jouant et en euros**. Les règles sont prêtes, la vente est fermée.

- **Un diamant vaut 1 €.** C'est un réglage. On achète le nombre exact dont on a besoin, dès un diamant : pas de lot, pas de reste.
- Le prix en euros s'affiche à côté du prix en diamants, même pour qui les a gagnés.
- La vente passera par la boutique de la PR 33 : adultes seulement, dans le plafond de dépense du mois. Rien ici ne touche à un paiement.
- Diamants gagnés et achetés sont rangés à part. Le remboursement ne concerne que les achetés, jamais les gagnés.
- À 1 € l'unité, les frais de carte d'un très petit achat prennent à peu près un quart du prix. À revoir avant d'ouvrir.

## Ce que l'on a essayé pour tricher

| Essai | Réponse |
|---|---|
| Répéter la demande, ou en envoyer deux en même temps | La même clé rend la même réponse, une fois |
| Changer le prix, le nombre ou la part achetée dans la demande | Le serveur relit le prix, et refuse s'il a changé à l'écran |
| Demander des diamants | Aucune commande n'existe pour cela. Un bon vient de la boutique, un exploit vient du donjon |
| Entrer avec deux personnages du même compte | Une personne ne compte qu'une fois |
| Tenir la même parole avec deux personnages en même temps | Le compte est payé une fois, vérifié au moment de payer |
| Changer de zone en plein combat pour reprendre sa parole | Le combat a commencé : la parole est perdue |
| Venir à quatre pour que ce soit plus facile | Refusé à l'entrée, et l'écran le dit avant |
| Arme légendaire, plat, garde | La force du lieu se compte sur une liste fermée. Un effet inventé demain ne passera pas non plus |
| Payer, dépenser, puis contester le paiement | Les objets payés avec ce bon reviennent, les diamants gagnés sont rendus |
| Robot qui joue vingt heures par jour | Il va plus vite le premier mois, mais en un an il ne gagne pas plus qu'une personne très forte, et ses diamants ne sortent pas de son compte |

Une personne qui tient trop souvent parole, ou qui la tient surtout pour les autres, est **signalée à une personne**. Aucun programme ne punit : un groupe d'amis très fort ressemble à un robot. Une décision se conteste, et la reprise se défait.

Limite connue : vendre son compte entier, ou jouer à la place de quelqu'un, ne se voit pas d'ici.

## Ce que disent les mesures

Joueurs artificiels : ces chiffres comparent des réglages, ils ne prédisent pas de vraies personnes.

**Une année.** Quarante équipes de trois jouent un an dans les vraies règles, graine 3 (`python -m tools.diamonds.year 40 365`). Seules la chance de réussir, mesurée plus haut, les heures de jeu et les envies sont supposées. Diamants gagnés, au milieu de chaque groupe :

<!-- diamants:annee -->
| Joueur simulé | Joue | Jour 30 | Jour 91 | Jour 182 | Jour 365 | Premier objet | Objets en un an | Paroles données | Tenues |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| **Flâneuse** | 0,7 h, 55 jours sur 100 | 0 | 5 | 12 | 30 | jour 167 | 2 | 69 | 13 |
| **Régulière** | 1,5 h, 80 jours sur 100 | 6 | 22 | 48 | 107 | jour 51 | 7 | 191 | 53 |
| **Passionnée** | 3,2 h, 97 jours sur 100 | 16 | 74 | 150 | 260 | jour 24 | 14 | 330 | 106 |
| **Experte** | 3,2 h, 97 jours sur 100 | 35 | 107 | 200 | 290 | jour 11 | 14 | 242 | 118 |
| **Machine** | 20 h, 100 jours sur 100 | 81 | 178 | 222 | 286 | jour 6 | 14 | 162 | 103 |
<!-- fin:annee -->

- Un joueur régulier a son premier objet rare vers la septième semaine, sept en un an. C'est dur, et cela arrive.
- Il tient environ une parole sur quatre. Les meilleurs, une sur deux.
- Les plus forts ont toute la vitrine en six mois. **Il faudra donc ajouter des objets et des paroles chaque année.** Ouvrir un nouveau donjon ajoute aussi des paroles.

**Et qui vient d'arriver au niveau de la porte ?** Réussite de « D'un seul souffle », joueurs ordinaires puis très bons joueurs, vingt donjons par case (`python -m tools.diamonds.measure --runs 20 --conseille`, le 2 janvier 2027).

| Donjon | Vétérans ramenés à la force du lieu | Groupe au niveau et à l'équipement conseillés |
|---|---|---|
| Les Maillons d’Oréa | 43 % puis 90 % | 5 % puis 30 % |
| Galerie des Murmures | 18 % puis 63 % | 15 % puis 75 % |
| Sous les Vannes-Basses | 52 % puis 83 % | 26 % puis 78 % |
| La Maison de l’hôte | 43 % puis 78 % | 55 % puis 60 % |
| Le Greffe des Serments | 42 % puis 80 % | 30 % puis 80 % |
| L’Ancre rouillée | 35 % puis 85 % | 40 % puis 85 % |
| Le Haut-Fourneau muet | 48 % puis 87 % | 45 % puis 75 % |
| Le Pont qui crie | 33 % puis 77 % | 20 % puis 80 % |
| Le Phare mort | 25 % puis 85 % | 25 % puis 75 % |
| Le Couloir des veilles | 23 % puis 70 % | 25 % puis 50 % |
| Le Couloir d’en face | 32 % puis 75 % | 35 % puis 80 % |
| La Nuit des Mille Noms | 23 % puis 92 % | 20 % puis 80 % |

La force du lieu fait son travail : ancien ou nouveau, on a presque les mêmes chances. Seule la toute première porte est nettement plus dure au niveau 4, où l'on n'a encore que six points de technique. On peut y revenir plus tard, la parole attend.

Les points de compétence comptent, parce qu'ils s'apprennent et ne s'achètent pas. Mais au niveau 24 on en a vingt-trois, et au niveau 8 sept : sous une parole, chacun garde autant de points qu'une personne du lieu, et les étages les plus hauts de son arbre dorment. S'ils comptaient tous, des joueurs ordinaires de niveau 24 tiendraient « D'un seul souffle » 68 fois sur cent à la Galerie des Murmures au lieu de 18, et 85 fois au lieu de 30 dans La Maison de l’hôte (40 donjons par case, mesuré le 2 janvier 2027 avec les arbres de compétences).

## Ce que le serveur appelle

`Desk(game)` se pose par-dessus un `Game` : il ajoute ses règles à l'entrée et à la fin d'un donjon, sans rien changer à ce que le jeu faisait déjà.

| Fait | Appel |
|---|---|
| Donner sa parole | Les demandes du donjon : `dungeon.ready(donjon, parole)` pour chacun, puis `dungeon.enter(donjon, False, parole)` |
| Combat joué par un serveur de zone | `Expeditions.begin` lui rend `sheets`, chaque fiche déjà ramenée à la force du lieu, et `oath`, la parole donnée. Il crée chacun avec sa fiche, puis rend `oath` à `settle` avec la durée, les chutes et les fioles. Un serveur qui ignore la parole est refusé : jamais un diamant gagné à pleine force par oubli |
| Chaque heure | `desk.hourly()` range les expéditions abandonnées |
| Commande payée, remboursée ou contestée | `desk.purse` : `credit`, `left`, `held`, `recall`, `void`, avec le numéro de commande. Un bon rejoué ne change rien |
| Triche établie par une personne | `desk.vows.annul(exploit, raison)`, et `restore` si elle est contestée |
| Regard d'une personne | `desk.vows.watch()` |
| Contrôle des comptes | `desk.audit()`, vide si tout est juste |

Commandes d'un client : `gem.buy(objet, prix lu, diamants achetés, définitif)` et `gem.return(objet)`. Lectures : `bourse`, `window`, `words`, `door`, `watching`. Les durées sont des secondes restantes, avec l'instant du serveur.

Deux détails pour qui joue sous une parole : les remèdes et les gardes de la ceinture restent permis, et seules les paroles qui le disent interdisent les fioles. Rien n'est sauvegardé d'un lancement du serveur à l'autre, comme décidé pour tout le projet.

## Où changer chaque réglage

| Pour changer | Où |
|---|---|
| Le prix d'un diamant, le séchage, la réserve de paroles | `rules` dans `diamonds.json`, entre des bornes |
| Ce que paie la difficulté | `bands`, puis `python -m tools.diamonds.measure --semaines` refait le calendrier |
| Le prix d'un objet | `price` de sa fiche |
| Un objet réservé aux diamants gagnés | `earned_only` de sa fiche |
| Ouvrir la vitrine | `open` et `status`, et au moins un objet `approved` |
| Une règle qui protège les joueurs | `RULES_THAT_PROTECT` dans `catalog.py` : elle se voit à la relecture |

**Quand un donjon ou une classe change, ses mesures ne valent plus.** C'est le cas aujourd'hui : les chiffres de cette page datent d'avant les arbres de compétences, entrés dans `main` le 2 janvier 2027 avec des créatures plus fortes au-delà du niveau 5. Le prochain lot de combat donne une règle à chaque salle et allonge les salles sans boss. On remesurera une seule fois, quand il y sera aussi. Un témoin le dit en dix secondes, et la CI l'affiche sans bloquer personne :

```
python -m tools.diamonds.measure --temoins
python -m tools.diamonds.measure --runs 60 --write --only dg_breach     # quatre minutes par donjon
python -m tools.diamonds.pages --corrige                                # remet les tableaux de cette page à jour
```

## Le droit, lu à la source le 30 décembre 2026

Ce n'est pas un avis juridique. À faire relire par une personne dont c'est le métier avant toute vente.

| Ce qui est demandé | D'où cela vient | Ce que fait AELYRA |
|---|---|---|
| Prix en argent réel affiché pour la monnaie **et pour chaque objet** | [Principes des autorités européennes, 21 mars 2025](https://commission.europa.eu/document/download/8af13e88-6540-436c-b137-9853e7fe866a_en) | Les euros sont à côté des diamants, partout |
| Pas de lots qui laissent un reste, nombre exact au choix | Les mêmes | Dès un diamant, au nombre près |
| Quatorze jours pour se rétracter, monnaie non dépensée remboursable | Les mêmes | Le reste d'un bon se rend, et un objet rendu rend ses diamants |
| Pas de valeur qui change, pas d'objet retiré sans recours | Les mêmes | Un prix ne monte pas, rien n'expire, toute reprise se conteste |
| Monnaie coupée par défaut pour les mineurs, pas d'avantage payant, pas de hasard payant | [Proposition de règlement du 11 novembre 2026](https://www.lewissilkin.com/insights/2026/11/12/come-on-now-play-fair-what-the-digital-fairness-act-means-for-video-games-102o9e6), pas encore adoptée | Adultes seulement, aucune force, aucun tirage |
| Étiquette d'âge selon l'urgence, le hasard et les pertes d'absence | [PEGI, depuis le 1er juin 2026](https://www.osborneclarke.com/insights/games-loot-boxes-get-16-plus-age-rating-europe-under-pegi-overhaul) | Ni offre limitée, ni hasard, ni perte pour qui s'absente. Des défis de la semaine demandent au moins PEGI 7 |

Une monnaie qui ne s'obtient **qu'en jouant** échappe aux principes de 2025. C'est l'achat en euros qui y fait entrer les diamants.

## Fabriquer les quatorze objets

Tous sont des créations originales, à l'état `brief` : un texte, trois traits, deux pistes écartées, et aucun modèle. Aucun n'a de ressource tierce. La licence de chaque matière sera lue à la source au moment du modèle, et un objet ne passe pas `approved` sans elle. Budget d'achat : 0 €.

| | Budget de départ | Essai avant d'approuver |
|---|---|---|
| Sur soi | Cape : 6 000 triangles et 24 os simulés au plus. Chapeau, étui : 3 000. Une texture 2K | À pied, en selle, assis, en combat, avec les cinq armes : rien ne traverse ni les jambes, ni l'arme, ni la monture |
| Avec soi | 2 000 triangles, une texture 1K, un seul effet à l'écran par personne | Cinquante personnes au même endroit, puis tout s'efface au premier combat |
| Chez soi | 2 000 triangles, une texture 1K. Vitre et miroir : une seule petite capture à la fois, et seulement de près | Une pièce pleine, à quatre, sur le profil faible |

Ces budgets suivent [la chaîne 3D](ASSET_PIPELINE.md). Ils ne sont pas mesurés.

Le diamant lui-même est taillé plan par plan par `tools/diamonds/art/diamant.py` : sept côtés inégaux, une marche interrompue, une pointe décentrée, une face laissée brute. Gagné, il garde au cœur un anneau d'ambre ouvert ; acheté, il est vide. Aucune taille de joaillerie connue n'est copiée.
