# La Trame : les compétences

![L'arbre du Bretteur des Plis au niveau 14, treize points cousus. Capture de la page d'essai dans un navigateur, pas une capture du jeu compilé.](images/la-trame.jpg)

Chaque niveau gagné donne un point, que l'on coud dans l'arbre de sa classe. Un point rend le personnage plus fort ou change sa façon de se battre, et **rien ne le reprend, pas même la mort**.

**État : testé avec limitations.** Les règles, les cinq arbres, le serveur de zone, la page d'essai et l'écran du jeu fonctionnent et sont testés ensemble, hors d'Unreal. L'équilibre est mesuré avec des joueurs artificiels, jamais avec de vraies personnes. Dans Unreal, l'écran et son essai sont écrits, mais pas encore compilés.

## Ce que vit le joueur

- **Un point par niveau**, à partir du niveau 2. Au niveau 24, la fin de la première année, cela fait 23 points pour un arbre qui pourrait en recevoir 61 : il faut choisir.
- **Trois branches par classe**, de dix points chacune, et trois coutures qui relient deux branches.
- **Quatre sortes de points.** Le point simple a trois rangs et renforce un nombre. Le motif change une technique ou réagit à ce qui se passe. La couture récompense qui mêle deux branches. Le maître-point termine une branche ; un personnage n'en porte qu'un, et il se voit sur lui.
- **Changer d'avis est gratuit**, hors combat. L'arbre se change d'un coup, en entier. Un donjon commencé et une zone de combat entre joueurs le verrouillent : on y vit avec l'arbre qu'on a choisi.
- **Chaque école garde son arbre.** Prendre une autre arme, puis revenir, rend l'arbre tel qu'on l'avait laissé.
- **Six arbres conseillés par classe**, pour qui ne veut pas choisir point par point.

À ne pas confondre avec les **points de technique**, deux par niveau, qui montent les rangs des huit techniques et ouvrent leurs mutations : ils ne changent pas. Voir [Classes et combat](COMBAT.md#améliorer-ses-techniques).

| Étage | Niveau | Points déjà posés dans la branche | Ce qu'on y trouve |
|---:|---:|---:|---|
| 1 | 2 | 0 | Deux points simples |
| 2 | 6 | 3 | Un motif, un point simple |
| 3 | 10 | 6 | Un motif, un point simple |
| 4 | 13 | 9 | Un motif, un point simple |
| 5 | 16 | 12 | Un motif |
| 6 | 20 | 16 | Le maître-point |
| Couture | 13 | 5 dans chacune de ses deux branches | Un pouvoir qui mêle les deux |

## Les cinq arbres

| Classe | Branche, et son rôle | Maître-point | Ce qui se voit sur le personnage |
|---|---|---|---|
| Bretteur des Plis | L’Écaille, protection | Le Rempart vivant | Des écailles de nacre se ferment sur l'avant-bras qui garde |
| | Le Tranchant, dégâts | Le Quatorzième Point | Un point rouge reste suspendu à la pointe de la lame |
| | La Feinte, soutien | La Danse des Plis | Un pan d'étoffe claire suit chaque pas avec un temps de retard |
| Brise-Strate | La Gangue, protection | La Montagne | Une croûte de pierre couvre les épaules |
| | La Brèche, dégâts | Le Grand Éclat | Des fissures claires courent le long du fer |
| | L'Éboulis, soutien | Le Pas du Titan | Des gravats se soulèvent à chaque pas |
| Tisse-Écho | La Sève, soin | L'Arbre aux souvenirs | De jeunes pousses s'enroulent autour du bâton |
| | Le Voile, soutien | Le Grand Voile | Une brume basse tient aux épaules |
| | L'Écho, dégâts | La Note pure | L'air tremble autour du bâton, comme au-dessus d'un feu |
| Nécromancien des Noms | Les Rappelés, dégâts | Le Nom jusqu'au bout | Une écriture pâle court sur les mains |
| | L'Encre, dégâts | Le Treizième Trait | Treize traits d'encre sur l'avant-bras, qui pâlissent un à un |
| | Le Glas, soutien | Le Dernier Office | Une petite cloche muette pend à la ceinture |
| Archer des Courants | Le Trait, dégâts | L'Œil ouvert | Une lueur d'ambre dans l'œil qui vise |
| | La Volée, dégâts | La Saison des plis | Des plumes d'étoffe tournent autour du carquois |
| | Le Courant, soutien | Le Grand Courant | Des rubans de vent suivent les bras |

Les 165 points, leurs textes et leurs effets sont dans `design/data/talents.json`. Le texte d'un point est écrit par `tools.combat.trame` à partir de ses effets : il ne peut pas promettre autre chose que ce que le combat fait.

## Rien ne se perd

Les points ne sont ni des objets ni de l'or. Ils se recomptent à partir du niveau (`niveau − 1`), et le GDD garde le niveau à la mort : il n'existe donc rien à faire tomber.

| Ce qui arrive | Ce qui reste | Essai |
|---|---|---|
| Tomber, même en perdant tout ce qu'on porte | Niveau, arbre de chaque école, place de chaque point | `native/zone/trame_test.cpp`, sur les quinze départs possibles (classe et voie) ; `tests/estate/test_falls.py`, dix chutes en zone sauvage et entre joueurs |
| Quitter le jeu en plein combat, revenir, tomber encore | Tout, plus les recharges en cours : partir n'efface pas un délai | `trame_test.cpp`, parties au hasard : sur 66, 1 492 chutes et 3 212 départs, aucun point perdu |
| Passer d'une zone du monde à une autre | L'arbre de chaque école, le niveau, et le temps d'attente qu'il restait à un point : l'heure d'une zone n'est pas celle de sa voisine | `trame_test.cpp`, chapitre « arbre en voyage », puis 33 parties au hasard sur trois zones : 26 324 passages, 2 371 chutes |
| Gagner un niveau en jouant | L'arbre posé reste, la fiche suit, et le nouveau point se coud dès la fin du combat ; ni une mort ni une autre arme ne le reprennent | `trame_test.cpp`, chapitre « niveau gagné en jouant », puis 1 122 niveaux gagnés dans les mêmes parties |
| Boire une fiole, prendre une garde, tremper son arme | Chaque règle garde son compte : l'arbre ne rend pas une recharge, la garde s'éteint sans toucher à l'arbre, l'arme trempée garde son gain | `trame_test.cpp`, chapitres « arbre et ceinture » et « arbre, garde et coup reçu », puis les mêmes parties : 2 110 fioles, 989 gardes, 2 252 armes trempées, 158 meutes de nuit |
| Changer d'école d'arme | L'arbre de l'ancienne école attend | `trame_test.cpp` |
| Un arbre dessiné autrement par une mise à jour | Les points reviennent au joueur, libres, au lieu de changer de sens | `Trame.restore`, `tests/combat/test_talents.py` : règle écrite en Python, à porter avec les sauvegardes |

Les sauvegardes définitives restent éteintes, par décision du projet : tout vit dans la mémoire du serveur tant qu'il tourne.

## Rien ne se triche

Le client n'envoie qu'une chose : la classe et l'arbre entier, écrit en chiffres, un rang par point (`weave blade 33103…`). Le serveur relit tout à chaque fois, et une demande refusée ne change rien.

| Tentative | Réponse |
|---|---|
| Plus de points que le niveau n'en donne | « Points insuffisants » |
| Un point dont l'étage est fermé | « Ce point s'ouvre au niveau N », « Il faut d'abord N points dans cette branche » |
| Un rang de trop, deux maîtres-points | « Rang trop haut », « Un seul maître-point à la fois » |
| Texte trop long, lettres, signes, chiffres d'un autre alphabet | « Patron illisible » |
| L'arbre d'une autre classe | « Cet arbre est celui d'une autre école » |
| Changer en combat, à terre, ou dans un lieu verrouillé | « Impossible en combat », « Tu es à terre », « La Trame ne se recoud pas ici » |
| Changer d'arbre pour garder un bouclier, une jauge ou des échos | Ce que l'ancien arbre avait posé s'en va avec lui |
| Changer d'arbre pour remettre une recharge à zéro | Les recharges restent |

Aucun point ne s'achète, ni en or ni en euros, et aucun point ne dépend de la chance.

## L'équilibre

**Des plafonds.** Les gains liés à une situation (un bouclier, une jauge pleine, une cible qui saigne) s'additionnent jusqu'à une limite : 30 % de dégâts infligés, 25 % de dégâts subis en moins, 30 % de soins. Entre joueurs, la moitié de ces gains compte. Un point réveillé n'en réveille jamais un autre, et chacun a son délai.

**Le monde répond.** Après le niveau 5, chaque niveau d'une créature lui donne 1,5 % de vie et 0,9 % de puissance en plus (`answer` dans `combat.json`), pour que le jeu garde sa difficulté quand les arbres se remplissent. Le mode récit s'est allégé d'autant (`story_mode` dans `dungeons.json`) : il reste à la portée d'une personne seule, mal équipée et sans aucun point.

**Duels**, 432 par paire, 75 % d'adresse, arbres conseillés. Victoires moyennes contre les quatre autres classes, à 2 ou 3 points près, sur des duels qui n'ont pas servi au réglage :

| Classe | Niveau 10 | Niveau 20 | Niveau 10, tout trempé à fond | Niveau 20, tout trempé à fond |
|---|---:|---:|---:|---:|
| Épée | 51 % | 49 % | 51 % | 49 % |
| Hache | 55 % | 47 % | 55 % | 47 % |
| Bâton | 47 % | 51 % | 48 % | 53 % |
| Cloche | 51 % | 49 % | 51 % | 48 % |
| Arc | 46 % | 54 % | 45 % | 53 % |

Les moyennes se tiennent, pas les paires : la hache bat l'épée plus de huit fois sur dix, et l'épée bat le bâton et l'arc sept fois sur dix. Un premier réglage, jugé sur 48 duels par paire, annonçait un écart plus petit que le vrai : l'outil en tire maintenant de nouveaux à chaque essai, échange l'adresse des deux joueurs et écrit sa marge d'erreur.

Ce que vaut chaque chose, à classe et adresse égales, pièces épiques, niveau 20 :

| L'un | L'autre | Le premier gagne |
|---|---|---:|
| A posé ses points | N'en a posé aucun | 80 % |
| A tout trempé à fond, avec son arbre | N'a rien trempé, avec son arbre | 63 % |
| A posé ses points, sans rien tremper | A tout trempé à fond, sans aucun point | 70 % |
| A posé ses points et tout trempé | Ni point, ni trempe | 88 % |

**Donjons**, moyenne des onze donjons, chaque version des Vannes-Basses comptée à part, trois essais. 24 parties par donjon et 120 pour le raid, donc à 5 points près pour une moyenne et à 9 pour le raid. La colonne « Avant la Trame » vient du moteur d'avant les règles corrigées du combat : elle donne un ordre de grandeur.

| Groupe | Avant la Trame | Avec les points | Sans poser aucun point | Avec les points, tout trempé à fond |
|---|---:|---:|---:|---:|
| Seul, au niveau conseillé | 6 % | 7 % | 3 % | 12 % |
| Seul, très fort | 53 % | 60 % | 33 % | 72 % |
| Duo | 75 % | 77 % | 48 % | 86 % |
| Trio débutant | 43 % | 58 % | 20 % | 78 % |
| Trio | 91 % | 94 % | 70 % | 99 % |
| Trio expert | 100 % | 100 % | 96 % | 100 % |
| Trio sans soigneur | 8 % | 8 % | 7 % | 10 % |
| Quatuor débutant | 35 % | 41 % | 17 % | 64 % |
| Quatuor | 91 % | 89 % | 62 % | 96 % |
| Raid à quatre | 0 % | 0 % | 0 % | 1 % |
| Raid à six débutants | 6 % | 17 % | 0 % | 47 % |
| Raid à six | 73 % | 92 % | 12 % | 98 % |
| Raid à huit | 74 % | 78 % | 8 % | 95 % |

Le tableau par donjon est dans [Donjons et troc](DONJONS_ET_TROC.md#le-donjon-entier).

**Avec des pièces trempées.** La [trempe](ARTISANAT.md#la-trempe) s'applique d'abord, sur chaque pièce ; l'arbre ensuite, sur la fiche finie. Ensemble, ils facilitent nettement le jeu à deux, celui des débutants et le raid, où l'équipement trempé à fond ne laisse presque plus d'échec. Dans une année simulée, la cinquième trempe reste rare : c'est la force de la fin, et le raid se réglera avec elle.

**La nuit.** Une meute de nuit, au niveau de chaque lieu, 75 % d'adresse, 15 combats dans chacune des douze zones :

| Contre une meute | Avant la Trame | Avec les points | Sans poser aucun point |
|---|---:|---:|---:|
| Seul, une lune | 95 % | 98 % | 92 % |
| Seul, deux lunes | 54 % | 66 % | 44 % |
| Seul, trois lunes | 13 % | 19 % | 10 % |
| À deux, trois lunes | 92 % | 95 % | 92 % |
| À trois, trois lunes | 100 % | 100 % | 100 % |

Aucun coup d'une bête ne prend plus de la moitié d'une vie, avec ou sans arbre.

Ces joueurs ne sont pas des personnes : tous ces chiffres comparent des réglages, ils ne prédisent pas une réussite réelle.

## Essayer

```sh
python native/arena/build.py --trame dossier        # dossier/index.html : l'arbre ; dossier/arene.html : l'arène
```

La page coud, reprend et vérifie chaque point avec le vrai moteur de combat, compilé en WebAssembly. Plus bas, un même combat se joue sans puis avec l'arbre, et l'arbre passe dans l'arène. L'option `--icones dossier` y met des images d'armes ; sans elle, la page prend celles de l'accueil du dépôt.

## Vérifier

```sh
python -m tools.combat.trame                        # arbres, règles et textes
python -m tools.combat.check                        # le reste des données de combat
python -m unittest tests.combat.test_talents tests.combat.test_page
node native/arena/essai_trame.mjs dossier           # la page : souris, clavier, doigt, trois tailles d'écran (Playwright)
python -m tools.combat.traces --draw 150 --seed 77 --out au_hasard.json     # puis rejoués par le C++ : voir COMBAT.md
python -m tools.combat.balance duels --runs 432 --graine 40320 [--trempes 5]
python -m tools.combat.balance donjons --runs 24 --essais 3 [--sans-arbre] [--trempes 5]
python -m tools.combat.balance donjons --runs 120 --essais 3 --only dg_thousand_names     # le raid
python -m tools.night.lab [--sans-arbre]             # les meutes de nuit
```

`tests/combat/traces.json` contient cinq combats avec des arbres et 400 arbres tirés au hasard, permis ou refusés. Python et C++ doivent donner la même réponse, et le même refus. Le serveur de zone a ses propres essais dans `native/zone/trame_test.cpp`.

## Où changer chaque réglage

| Pour changer | Fichier | Clé |
|---|---|---|
| Points par niveau, niveaux et points des étages | `talents.json` | `rules.points_per_level`, `strata`, `seam` |
| Plafonds, part entre joueurs | `talents.json` | `rules.caps`, `versus_share` |
| Ce que fait un point | `talents.json` | `effects` du point, puis `python -m tools.combat.trame --write` pour réécrire son texte |
| Arbres conseillés | `talents.json` | `patterns` |
| Force des créatures face aux arbres | `combat.json` | `answer` |
| Force d'une classe entre joueurs | `combat.json` | `versus.classes` |

**L'ordre des points est un format.** Un arbre s'écrit dans l'ordre du fichier : on ajoute un point à la fin, on n'en déplace ni n'en retire jamais. Un changement qui donne un autre sens à un arbre déjà cousu augmente la `version` de l'arbre ; les points reviennent alors au joueur.

Après un changement : `tools.combat.trame`, `tools.combat.balance`, puis `tools.combat.traces --write`. Si un essai dit alors qu'un point ne s'éveille plus dans les combats enregistrés, `tools.combat.traces --seek` propose d'autres graines. Aucun code n'est à toucher.

## Pour un écran, un effet ou un serveur

| Besoin | Où |
|---|---|
| L'écran du jeu | `Loom`, touche C, ou LT et croix droite : voir [INTERFACES.md](INTERFACES.md) |
| Changer l'arbre | Ordre `weave` du serveur de zone : classe, arbre entier. Vide : reprend tous les points |
| Arbre de chaque école | `Record::talents`, classe vers patron, relu quand `revision` change |
| Points gagnés | `Trame::points(niveau)` ; posés : somme des chiffres du patron |
| Savoir pourquoi un point est fermé | `Trame::check` rend la phrase à montrer |
| Un point qui s'éveille en combat | Événement `stitch` : `uid` du joueur, identifiant du point |
| Le signe visible d'un maître-point | `mark` du point, dans `talents.json` |
| Verrouiller les arbres d'un lieu | `Realm::sealed`, posé par l'hôte quand un donjon commence ou qu'une zone ouvre le combat entre joueurs |

## Limites connues

- Mesuré avec des joueurs artificiels. Trois écarts demandent de vraies personnes : la hache bat l'épée plus de huit fois sur dix avec ou sans arbre ; l'arbre du soigneur aide un trio plus que les autres ; six débutants finissent le raid plus souvent qu'avant.
- Une personne qui ne pose aucun point finit encore les donjons en trio, mais le raid lui devient très dur. L'écran des compétences montre les points libres ; l'inventaire et le journal ne les rappellent pas encore.
- Dans Unreal, l'écran et son essai `Aelyra.Competences` ne sont pas encore compilés.
- Les quinze signes des maîtres-points ne se voient pas encore sur le personnage.
- Les étages des niveaux 30, 45 et 60 ne sont pas dessinés.
