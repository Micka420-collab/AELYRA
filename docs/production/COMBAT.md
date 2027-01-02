# Classes et combat, lot 1

Ce lot contient les règles, les données et deux moteurs qui donnent le même résultat : une référence en Python et un portage C++17. **Rien n'est branché ni testé dans Unreal.** Les valeurs sont des départs d'équilibrage, mesurés avec des joueurs artificiels.

## Les cinq classes

Une classe est une école d'arme. Elle se change hors combat et reste indépendante de la voie (Toumandre, Voltebrise, Arpemonde) et de la faction.

| Classe | Arme | Rôle | Jauge |
|---|---|---|---|
| Bretteur des Plis | Épée | Protection, dégâts | Cadence |
| Brise-Strate | Hache | Dégâts, protection | Faille |
| Tisse-Écho | Bâton | Soin, soutien | Résonance |
| Nécromancien des Noms | Cloche | Dégâts, invocations | Noms |
| Archer des Courants | Arc | Dégâts à distance | Souffle |

Chaque classe a huit techniques, apprises du niveau 1 au niveau 10. Les techniques X et L de la voie s'y ajoutent, avec les délais, portées et recharges du prototype du quai.

## Le combat

- **Cible et mouvement.** On vise une cible, on se déplace librement. Incanter ralentit sans immobiliser.
- **Attaques annoncées.** Chaque attaque ennemie dessine sa zone avant de frapper. On esquive (0,35 s d'invulnérabilité), on sort de la zone, ou on interrompt quand c'est possible.
- **Élans.** Une esquive fait quatre mètres et « Pas cousu » cinq, quel que soit l'instant de la demande. Le moteur compte le trajet et non l'heure : une demande arrivée entre deux pas ne perd plus le premier.
- **Bonds.** « Bond de faille » frappe à l'arrivée, là où le corps retombe vraiment, même arrêté par un mur. Sur une cible, on retombe contre elle et jamais dedans. Étourdi ou projeté en l'air, on retombe sans frapper : le coût et la recharge restent dépensés. Dans les données, c'est la clé `lands` de l'effet `leap`.
- **Lignes.** La ligne d'un joueur part de là où il est à la fin du geste, vers le lieu choisi au début : un pas de côté ne fait plus manquer une cible immobile. Celle d'une créature est une marque au sol, qui ne tourne jamais.
- **En l'air.** Le corps en l'air échappe aux coups au sol, et aussi aux sols qui brûlent encore.
- **Échos.** « Offrande d'écho » est refusée, sans rien dépenser, à qui n'a pas d'écho debout (`requires`). Un écho n'éclate pas à travers un mur ou un plancher. Un écho de trop prend la place du plus près de sa fin.
- **Garde parfaite.** Parer au dernier instant annule le coup, ébranle l'attaquant et ouvre la Riposte des Plis.
- **Posture.** Les coups lourds et les interruptions remplissent une barre. Pleine, l'ennemi est ouvert quelques secondes.
- **Accords.** Certaines techniques réagissent à l'état posé par un autre joueur. Jouer à plusieurs apporte plus que l'addition des dégâts.
- **Boss.** Phases, renforts et emballement. Un boss résiste aux contrôles, qui abîment sa posture à la place. S'il abandonne le combat et rentre chez lui, ses renforts repartent avec lui.
- **Étourdissements.** Un second étourdissement ne libère jamais plus tôt que le premier.
- **Entre joueurs.** Interdit par défaut. Le serveur décide à chaque coup, selon la zone et l'accord des coéquipiers : voir [les règles](ELEVAGE_ET_DOMAINES.md#dégâts-entre-coéquipiers).

## Améliorer ses techniques

L'arbre de compétences de chaque classe a sa page : [La Trame](COMPETENCES.md). Ici, il s'agit des rangs des techniques.

Deux points par niveau, cinq rangs par technique, 6 % de puissance par rang. Au rang 3, on choisit une mutation parmi deux, qui change la façon de jouer la technique. Il y a 80 mutations. Les pièces légendaires modifient aussi une technique.

**Ses pièces aussi.** Une arme ou une armure se trempe jusqu'à cinq fois, une ville de titan après l'autre, pour 2 % chaque fois : voir [l'artisanat](ARTISANAT.md#la-trempe).

## Donjon : entrer seul, finir seul si l'on est très fort

Onze donjons s'ouvrent d'un à quatre joueurs et ne sont jamais adoucis pour un joueur seul. Le douzième est un raid de quatre à huit, refusé en dessous de quatre.

Les taux de réussite, seul, à deux, à trois et en raid, sont dans [la page des donjons](DONJONS_ET_TROC.md#le-donjon-entier), avec les portes, la première victoire et les coups d'équipe.

La table `group_scaling` renforce les ennemis avec la taille du groupe, sans rien changer pour une personne seule. Un groupe qui échoue reprend au dernier point de passage.

Ces joueurs ne sont pas des personnes. Les chiffres comparent des réglages ; ils ne prédisent pas une réussite réelle.

**Mode récit.** Après deux défaites dans un donjon, sauf le raid, une personne seule peut le finir avec un personnage de l'histoire. Les ennemis gardent leurs gestes, avec 15 % de leur vie et 7 % de leur force, et l'on recommence autant de fois qu'il le faut. Chaque classe y arrive, même mal équipée : à 30 %, l'archer restait bloqué devant la plupart des boss. Elle reçoit l'histoire et la récompense de quête, jamais le butin rare.

**Butin limité.** Un donjon paie une fois toutes les 20 heures, le raid une fois par semaine. Rejouer reste possible.

**Deux boss qui ne se battent pas à la force.** L'Écho de la balise rend 35 % des dégâts de toute technique répétée : il faut varier. Le Premier Coup ne perd aucun point de vie quand on le frappe, et gagne en puissance. On l'apaise en interrompant son appel, dix fois. C'est le seul boss où l'attention compte plus que l'équipement, d'où sa réussite plus haute au niveau conseillé.

**La Première Garde** (niveau 20) est un combat d'histoire hors donjon, pensé pour quatre. Sur 20 essais : à quatre 100 % en cinq minutes, à trois 100 % en six minutes et demie ; à deux ou seul, personne ne finit en huit minutes.

**Tomber ou céder.** Un boss qui compte dans l'histoire cède au lieu de mourir (`boss_outcome`).

**Des boss qui changent la façon de jouer.** Le Gardien de la chaîne est protégé par huit maillons ; chaque interruption en fait tomber un. Les coups du Chœur noyé reviennent deux fois, comme un écho : il faut bouger encore. Si toute l'équipe cesse de frapper deux secondes et demie, le chant se tait et le chœur s'ouvre.

**Un donjon, quatre versions.** Sous les Vannes-Basses, les salles et le boss suivent l'issue du choix `storm_of_oaths`, la même pour tout le serveur. Avant le vote, la porte reste fermée. Niveau et chances de butin ne changent pas.

## Duels : avant et après

Taux de victoire moyen contre les quatre autres classes, 60 duels par paire, 75 % d'adresse.

| Classe | Avant, niveau 10 / 20 | Après, niveau 10 / 20 |
|---|---:|---:|
| Épée | 92 / 91 % | 50 / 46 % |
| Hache | 63 / 64 % | 50 / 49 % |
| Bâton | 43 / 41 % | 48 / 55 % |
| Cloche | 28 / 29 % | 50 / 51 % |
| Arc | 24 / 24 % | 53 / 49 % |

Ces mesures datent d'avant l'arbre de compétences. Celles d'aujourd'hui, arbres compris, sont dans [La Trame](COMPETENCES.md#léquilibre).

Un duel dure environ une minute, et presque tous finissent. Trois changements : les robots savent garder leurs distances, chaque classe a son réglage entre joueurs (`versus.classes`), et les soins faiblissent dans un combat trop long (`versus.recovery`). Un soin au sol ne soigne plus l'adversaire.

**Les échos du nécromancien ne frappent jamais un autre joueur.** C'est un choix : l'équilibre ci-dessus est mesuré ainsi. S'il change, les duels se remesurent, et les coups d'un écho devront compter comme ceux de son maître.

**Ce qui reste.** Les moyennes sont égales, pas les paires : au niveau 10, la hache bat l'épée neuf fois sur dix, et l'épée bat le bâton et l'arc trois fois sur quatre. Avec des débutants, l'épée gagne encore 67 à 71 % de ses duels. À revoir avec de vraies personnes.

**Réglé de nouveau.** Les taux du tableau datent d'un moteur où chaque élan demandé par un joueur perdait son premier pas. Avec des élans entiers, qui recule s'échappe mieux : l'arc et la cloche montaient à 55 %, le bâton et la hache tombaient à 41 et 43 %. Les nombres de `versus.classes` ont été refaits ensuite, avec les arbres de compétences.

## Âges des créatures sauvages

Quand un camp se remplit, chaque créature tire un âge. Il se lit de loin à sa taille, et se combine à l'apparence rare. Réglages : `creature_combat.json`, clé `ages`.

| Âge | Nom affiché | Tirage | Taille | Niveau | Vie | Force | Butin | Or |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| `young` | Jeune Crabe de quille | 22 % | × 0,6 | − 1 | × 0,45 | × 0,7 | × 0,5 | × 0,6 |
| `adult` | Crabe de quille | 62 % | × 1 | | × 1 | × 1 | × 1 | × 1 |
| `elder` | Crabe de quille de longue date | 15 % | × 1,4 | + 1 | × 1,8 | × 1,15 | × 1,6 | × 1,6 |
| `doyen` | Crabe de quille d'avant les villes | 1 % | × 1,8 | + 2 | × 14 | × 2,6 | × 8 | × 10 |

- Le rayon du corps, la largeur et le rayon des coups au sol suivent la taille. La portée aussi, jusqu'à 6 m : un tir ne va pas plus loin.
- Les plus vieux préparent leurs coups plus lentement : on a le temps de sortir d'une marque plus grande.
- Un boss, et toute créature placée dans un donjon, reste adulte : leur combat est mesuré ainsi.
- Aucun doyen hostile sous le niveau 3. Une créature paisible peut en être un à tout niveau.

Mesure sur les 43 créatures, joueurs artificiels de leur niveau avec leurs arbres conseillés, 20 essais chacun (`python -m tools.combat.balance ages --runs 20`) :

| | Seul | À deux | Durée à deux |
|---|---:|---:|---:|
| Jeune | 100 % | 100 % | 2 s |
| Adulte | 100 % | 100 % | 6 s |
| De longue date | 100 % | 100 % | 10 s |
| D'avant les villes | 47 % | 100 % | 82 s |

La zone C++ (`native/zone/realm.cpp`) tire l'âge en même temps que l'apparence, et s'endormir puis se réveiller ne retire rien au sort : seule une victoire le fait.

- **La nuit.** Jeunes, adultes et anciens y gagnent de la force comme les autres, mais l'âge et la nuit ensemble ne dépassent jamais `fair.power_max` de `night.json`. Une bête d'avant les villes est déjà plus forte que la nuit la plus dure : elle n'y change pas, et ne rapporte pas plus.
- **Les meutes de nuit** sortent adultes : c'est ainsi que leur force est mesurée.
- **L'or.** Une vieille bête en laisse plus, mais la bourse du jour plafonne toujours ce qu'une personne reçoit.

L'hôte lit la taille dans `stats.size` et l'âge dans `Beast::age`. Reste à faire : l'échelle des modèles dans Unreal, et le tirage dans le serveur multijoueur.

## Butin

Tirage personnel, côté serveur, une seule réclamation par ennemi vaincu. Le tirage dépend du secret du serveur et de la rencontre : il est le même si le serveur doit recommencer un règlement, et personne ne peut le connaître d'avance. `tools.combat.check` refuse une chance ou une bourse hors norme, par exemple une faute de frappe. Sur 20 000 victoires simulées, le Veilleur d'Oubli donne une pièce rare dans 45 % des cas, épique dans 13 % et légendaire dans 1 %. Une garantie limite les longues séries sans pièce épique.

## Vérifier

```sh
python -m tools.combat.check        # données et références
python -m tools.combat.traces       # la référence n'a pas changé
python -m unittest discover -s tests/combat -t .
python -m tools.combat.simulate --runs 40
python -m tools.combat.balance duels --runs 432       # la marge d'erreur est écrite sous chaque tableau
python -m tools.combat.balance donjons --runs 30
python -m tools.combat.balance equipe --runs 60       # boss seulement : ensemble, ou chacun pour soi

python -m tools.combat.traces --draw 60 --seed 1 --out au_hasard.json   # combats tirés au hasard, à rejouer en C++

g++ -std=c++17 -O2 -fno-exceptions -fno-rtti -ffp-contract=off native/combat/*.cpp -o trace_test
./trace_test design/data tests/combat/traces.json
```

`tests/combat/traces.json` enregistre dix-neuf combats complets, dont un duel entre coéquipiers, huit boss à règle particulière, un combat avec des pièces trempées et cinq avec des arbres de compétences. Le C++ les rejoue et compare positions, points de vie, jauge et suite aléatoire à chaque seconde. La CI rejoue aussi des combats tirés au hasard, y compris des sorties en plein combat, puis les mêmes avec les détecteurs d'erreurs mémoire. Le C++ refuse de se compiler avec les calculs approchés (`-ffast-math`), qui feraient diverger les deux moteurs. Après un changement de règle voulu, `python -m tools.combat.traces --write` les régénère, puis le C++ doit suivre.

## L'arène dans le navigateur

`python native/arena/build.py arene.html` compile le C++ en WebAssembly et produit une page autonome (demande `pip install ziglang==0.17.1`). Elle sert à essayer les classes, les améliorations, onze donjons et leurs boss, dont les quatre versions des Vannes-Basses, jusqu'au niveau 20. Le raid n'y est pas. Avec `--trame dossier`, le même script écrit aussi la page de [l'arbre de compétences](COMPETENCES.md#essayer). Les dessins sont provisoires et les compagnons sont artificiels.

## Où changer chaque réglage

| Pour changer | Fichier | Clé |
|---|---|---|
| Force d'une classe entre joueurs | `combat.json` | `versus.classes` : dégâts donnés et reçus |
| Dégâts et contrôles entre joueurs | `combat.json` | `versus.damage`, `versus.control` |
| Soins dans un long duel | `combat.json` | `versus.recovery` |
| Difficulté selon la taille du groupe | `combat.json` | `group_scaling` |
| Force des créatures après le niveau 5 | `combat.json` | `answer` : voir [La Trame](COMPETENCES.md#léquilibre) |
| Fioles, remèdes et gardes | `combat.json` | `potion` : voir [fioles et plats](FIOLES_ET_PLATS.md) |
| Trempe des armes et des armures | `equipment.json` | `temper` |
| Un boss précis | `creature_combat.json` | `hp`, `power`, `enrage`, `trait` |
| Une technique | `abilities.json` | `power_pct`, `cooldown_s`, `mutations` |

Après un changement : `python -m tools.combat.check`, puis `python -m tools.combat.balance`, puis les traces. `python -m tools.combat.balance ajuster` propose des valeurs pour `versus.classes`. Aucun code n'est à toucher.

## Points d'accroche pour l'hôte (C++)

| Nom | Rôle |
|---|---|
| `line_of_sight`, `reaches` | Murs, pour les cibles et pour les zones |
| `versus`, `friends` | Qui peut blesser, qui peut soigner |
| `Unit::driven` | L'hôte déplace l'unité ; le moteur garde les règles |
| `Unit::focus` | Cible retenue, pour l'affichage et la recherche de chemin |
| `withdraw(uid)` | Sortie sans mort ni butin, définitive : personne ne peut rappeler quelqu'un qui est parti |
| `release(uid)` | Rend la place d'une unité morte, sans quoi la mémoire grandit |

Vides par défaut, ils ne changent rien aux traces.

## Passage dans Unreal

`native/combat` est une bibliothèque sans dépendance à Unreal, pas un module. Le prototype C++ local d'Astra (`engine/AelyraPrototype`) a été lu : une seule attaque, ni technique ni classe, donc aucune règle en double. Son schéma d'autorité serveur peut servir de point de départ. Ce qui reste à faire :

1. Un composant serveur qui possède un `Combat` par instance, vérifie que la connexion possède l'unité, puis transmet les intentions.
2. La collision et la navigation : ici le sol est plat. `line_of_sight` et `reaches` sont les points d'entrée prévus pour les murs.
3. La réplication des positions, des incantations et des événements vers les clients, qui jouent animations et effets.
4. Une mesure de performance dans une vraie construction serveur.

Ne sont pas faits : sauvegarde des joueurs (exclue par décision du projet), animations et effets.

## Contradictions à trancher

| Sujet | D'un côté | De l'autre | Choix provisoire |
|---|---|---|---|
| Classes | GDD : classes ou builds libres, question ouverte | Micka : classes par arme | Classe liée à l'arme, changeable hors combat |
| Points de vie | Prototype du quai : 10 | Données : 100 | Échelle × 10, mêmes proportions |
| Taille du groupe | `zones.json` et `creatures.json` : Galerie solo et duo | Micka : à plusieurs, sauf joueur très fort | Donjon pensé pour trois, ouvert de un à quatre |
| Hache de départ | `strata_axe` est rare, niveau 5 | Il faut une hache au niveau 1 | Nouvelle `tide_axe` |
| Affinités | Prototype : vent et eau | GDD : ni vent ni eau | Voltebrise utilise l'orage, Arpemonde le givre |
| Fouet et dague | Voltebrise porte un fouet, `sap_dagger` existe | Aucune classe ne les utilise | Reportés à un prochain lot |
