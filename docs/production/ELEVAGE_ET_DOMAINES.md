# Élevage, domaines, guildes et trêves, lot 2

Ce lot contient les règles, les données et un modèle de serveur en Python qui les applique. **Rien n'est branché ni testé dans Unreal, et rien n'est sauvegardé** : l'état vit en mémoire et disparaît à l'arrêt, comme décidé pour le projet. Les valeurs sont des départs d'équilibrage, essayés avec des éleveurs artificiels.

## Les montures

Dofus compte 252 montures d'élevage : 66 dragodindes, 66 muldos et 120 volkornes ([dragodindes](https://dofus.jeuxonline.info/article/13334/dragodindes), [muldos](https://dofus.jeuxonline.info/article/13338/muldos), [volkornes](https://dofus.jeuxonline.info/article/14605/volkornes), hors montures spéciales). AELYRA en propose autant, avec ses propres espèces : **12 espèces × 21 robes = 252 montures**. S'y ajoutent 4 compagnons qu'on ne monte pas (84 robes).

| Espèce | Zone sauvage | Niveau | Ce qui la distingue |
|---|---|---:|---|
| Bête de caravane | Refuge des Nervures | 1 | Le plus de bagages |
| Tortue-Jardin | Sentiers d'Ambre | 2 | Garde les récoltes fraîches |
| Patineur d'Ambre | Sentiers d'Ambre | 2 | Glisse sur l'ambre et l'eau calme |
| Échassier des marées | Quai des Marées | 2 | Court dans l'eau peu profonde |
| Grande Loutre de limon | Quai des Marées | 3 | Nage longtemps |
| Sylvarque | Pli des Semences | 3 | Ne ralentit pas en forêt |
| Grand Lièvre des Plis | Pli des Semences | 3 | Saute deux fois plus haut |
| Grimpe-Roche | Pli des Semences | 4 | Grimpe les parois marquées |
| Bélier des Cendres | Ravin des Cendres | 6 | Ne craint ni cendre ni chaleur |
| Cerf-Carillon | Cité sans Mémoire | 12 | Tinte près des passages secrets |
| Griffon des courants | Crête des Astres | 12 | Plane depuis un point haut |
| Lynx des Astres | Crête des Astres | 15 | Voit la nuit, marche sans bruit |

Les particularités (`perk`) sont des intentions de design. Elles demandent du travail dans Unreal et ne sont pas simulées ici.

### Robes

Chaque espèce a six **souches**. Un animal en porte deux : identiques, sa robe est pure ; différentes, elle est mêlée (« Sable et Brique »). Cela fait 6 pures et 15 mêlées. Quatre souches existent dans la nature. La cinquième s'éveille parfois quand les parents réunissent la première et la troisième (10 % par naissance), la sixième quand ils réunissent la quatrième et la cinquième (5 %). Le Pollen des lignées double ces chances.

### Évolution par objets : la Mue

Au niveau 15, un animal adulte et confiant choisit une voie parmi deux, avec un **Éclat de mue**. Au niveau 35, un **Cœur de mue** achève la même voie. Cela donne 64 formes évoluées, chacune avec son nom, son allure, un bonus de voyage et une particularité. La **Première peau** ramène à la forme de naissance sans perdre le niveau. Si les deux parents ont suivi la même voie, leurs petits y accèdent cinq niveaux plus tôt.

Les Éclats se fabriquent ou tombent sur les monstres ; les Cœurs se fabriquent, et le Brise-Plaque en donne parfois. Les montures portent aussi une selle, des sacoches et un talisman.

### Reproduction

1. **Apprivoiser** avec un appât, trois essais par jour. L'animal n'est jamais blessé.
2. **Soigner** : appétit, repos, confiance, éveil. La mangeoire, l'abri, le parcours et le carillon de l'enclos aident.
3. **Accoupler** une femelle et un mâle adultes de niveau 5, dans le même enclos, ou payer la **saillie** d'un mâle proposé par un autre joueur. Les petits reviennent au propriétaire de la mère.
4. **Attendre** la gestation (36 à 96 h selon l'espèce), puis la croissance.

Chaque aptitude (allure, souffle, portage, sang-froid) a deux allèles de 1 à 10. Le petit en reçoit un de chaque parent, avec 6 % de chances de mutation par allèle. Les proches parents ne s'accouplent pas, et un lien plus lointain réduit un peu les aptitudes. Les **empreintes** sont propres à AELYRA : un souvenir vécu avec son maître (cinq tempêtes traversées, dix sommets) marque l'animal et peut passer à ses petits.

Un animal sans place attend au relais. Il faut lui en faire une avant de s'en occuper, d'en apprivoiser ou d'en acheter un autre. Quand quelqu'un quitte une guilde, ses animaux quittent aussi les enclos de la guilde.

Aucun animal ne meurt et aucun ne se perd par absence. Mal nourri, il grandit seulement moins vite. Aucune monture ne donne d'avantage en combat et aucune ne se vend en argent réel.

### Une année simulée

`python -m tools.estate.simulate 5 365` : un éleveur artificiel par partie, trois passages par jour, un grand enclos, **or, nourriture, appâts et pollen presque illimités**.

| Espèce | Robes obtenues sur 21 | Cinquième souche | Sixième souche | Or par jour, produits revendus au marchand |
|---|---:|---:|---:|---:|
| Grand Lièvre des Plis | 20 | jour 13 | jour 53 | 5,9 |
| Bête de caravane | 19 | jour 24 | jour 74 | 3,9 |
| Sylvarque | 19 | jour 21 | jour 143 | 4,9 |
| Lynx des Astres | 19 | jour 31 | jour 138 | 4,1 |

Compléter une espèce demande donc environ un an à un joueur seul et très assidu ; les douze demandent d'échanger. Un vrai joueur, limité par ses ressources, ira plus lentement.

## Domaines

- **Alcôve** gratuite pour chaque personnage, puis des maisons à acheter, une par ville au plus, et jusqu'à deux enclos. Les trois premières gardent les prix du prototype du quai (135, 195 et 275 or). La deuxième maison coûte deux fois son prix, puis quatre, huit et douze.
- **Guilde** : maison commune, trois enclos au plus, et un **quartier général** en trois tailles (campement, hall, bastion).
- **Modifier sa maison** : pièces à ajouter, murs et sols au choix, meubles placés librement. Un aménagement est accepté en entier ou refusé avec la raison : mur dépassé, meubles qui se touchent, porte bloquée, passage trop étroit pour entrer.
- **Visites** : privé, amis, guilde ou public. Un blocage ferme la porte dans les deux sens, sans le dire.
- **Salle des victoires** : une victoire revient à une guilde si elle formait plus de la moitié du groupe. On y lit le groupe de la première fois, le nombre de victoires et le meilleur temps. Vendre le quartier général n'efface rien.
- Terrains instanciés : ils ne manquent jamais. Aucun loyer, aucune saisie, la moitié du prix rendue à la vente. Les meubles reviennent au sac, et avec eux les objets d'enclos qui n'ont jamais servi.

## Villes sur les titans

Oréa reste arrêtée. Quatre autres titans marchent, chacun avec sa ville sûre, ouverte dès le niveau 1 : Ostrelle, Cindre, Vesperine et Aumelin.

- Chaque ville marcheuse a deux styles de maison, une maison de guilde, un quartier général et deux enclos : 37 terrains en tout, tous instanciés. Une maison avance avec sa ville. Personne ne la perd.
- **Un seul tableau de vente** pour les cinq villes. Ce qui est posé ailleurs arrive par coursier : 4 or pour un objet, 25 pour un animal, payés par l'acheteur, qui voit le prix avant.
- Chaque ville vend trois objets ordinaires 10 % moins cher.
- **Quand deux titans se croisent**, leurs marchés se touchent et le coursier est gratuit. L'horaire vient de la carte (`tools/world/ronde.py`, dans la PR 8) ; le serveur appelle `cities.meet(ville, ville, heure_de_fin)`.
- On vend, achète et bâtit seulement dans une ville.

La marche des titans, les rues et les modèles des maisons relèvent de la carte et d'Unreal. Les huit maisons ajoutées n'ont pas encore de modèle 3D.

## Nourriture des joueurs

Un seul repas actif, bonus de 8 % au plus, hors combat. Ne pas manger n'enlève rien. Le Banquet de la veille nourrit aussi jusqu'à trois équipiers proches qui n'ont pas déjà mangé. Les vingt-quatre plats, les fioles et les remèdes sont dans [leur page](FIOLES_ET_PLATS.md).

## Dégâts entre coéquipiers

- Jamais de dégâts entre joueurs dans une zone `safe` ou `frontier_pve`.
- Dans une zone `opt_in_pvp` ou `arena`, l'entrée demande une confirmation et protège 15 secondes, sauf si on attaque. Cette protection revient au plus toutes les cinq minutes, et jamais juste après un combat.
- Un coup met les deux personnes en combat : celle qui frappe et celle qui reçoit. Le serveur appelle `truces.watch(événements, noms)` ou `truces.struck(qui, cible)`.
- Deux équipiers, ou deux membres d'une guilde, ne se blessent que si **chacun** l'a activé. S'ils partagent les deux liens, les deux réglages comptent.
- Activer prend 10 secondes hors combat. Se protéger à nouveau est immédiat.
- Quitter un groupe ou une guilde laisse 60 secondes de trêve, pour empêcher la trahison surprise.

Le moteur de combat pose la question à chaque coup (`fight.versus`). Entre joueurs, les dégâts sont réduits à 55 % et les contrôles à 50 %. La règle est identique dans le portage C++ et vérifiée par une trace.

## Marché

Objets et animaux se vendent entre joueurs : 1 or d'annonce, 3 % de frais, un cinquième au-delà de trente ventes par semaine. Ce qui est en vente quitte vraiment le vendeur, et le temps s'arrête pour l'animal. L'acheteur confirme le prix qu'il a vu. Un marchand reprend les matières au quart du prix indicatif, au plus, avec un plafond quotidien de 10 or et 0,5 par niveau. Il vend l'ordinaire au prix de référence.

## Protection contre la triche

- Une seule porte d'entrée, `Game.do`, avec une liste fermée de commandes et des arguments vérifiés. Récompenses, voyages, victoires, niveaux et zones n'ont pas de commande : le serveur les constate.
- **Donjon à plusieurs.** Chaque personne du groupe se dit prête (`dungeon.ready`, valable cinq minutes). Quitter la zone, c'est quitter le donjon ; partir en plein combat compte comme une défaite pour l'équipement.
- **Noms de guilde.** Un seul alphabet par nom, et deux noms qui se ressemblent à l'œil sont le même nom.
- Chaque action réussit en entier ou ne laisse aucune trace, y compris dans le tirage au sort. Rejouer la même demande rend le même résultat : impossible de doubler un achat ou de retirer une portée au sort.
- Un objet lié ne passe ni par le marché ni par le coffre de guilde. Un membre ne peut ni vendre, ni emporter, ni relâcher un animal de guilde.
- Les tests jouent 6 000 demandes au hasard avec trois joueurs et comparent l'or et les objets au journal.

## Fichiers et commandes

| Fichier | Contenu |
|---|---|
| `design/data/mounts.json` | espèces, souches, évolutions, équipement |
| `design/data/breeding.json` | jauges, reproduction, empreintes, objets d'enclos |
| `design/data/estate.json`, `estate_plots.json` | domaines, guildes, trêves, terrains |
| `design/data/food.json` | repas et nourriture |
| `tools/estate/` | modèle de serveur, vérification, simulation |
| `tools/estate/page/` | Livre des lignées, page interactive construite depuis les données |

```
python -m tools.estate.check
python -m unittest discover -s tests/estate -t .
python -m tools.estate.simulate 5 365
python tools/estate/page/build.py livre.html
```

## Limites connues

- Modèle de référence en mémoire, à porter vers le vrai serveur. Aucun modèle 3D, aucune animation, aucune interface.
- La vitesse d'escalade, de nage et de vol plané reste à définir avec la carte et dans Unreal.
- Le fondateur d'une guilde abandonnée garde son titre ; une succession automatique reste à décider.
- Banque, coffres et envois : [BANQUE.md](BANQUE.md).
- Artisanat, trempe des armes, comptoirs des villes et commandes : [ARTISANAT.md](ARTISANAT.md).
- Trophées exposés, livre d'or, encoches et façade : [MAISON_VIVANTE.md](MAISON_VIVANTE.md).
- Montures uniques, apparences, nacre, voix et économie : [RARETE_VOIX_ECONOMIE.md](RARETE_VOIX_ECONOMIE.md).
