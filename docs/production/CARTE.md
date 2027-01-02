# La carte d'AELYRA : comment elle est faite, comment la vérifier

Oréa, les terres autour d'elle, les quatre Titans qui marchent et leurs villes sont produits par un seul programme en C++17, `native/world`, à partir de tables lisibles, `design/data/world/*.json`, et d'une graine. La même graine donne la même carte partout, au centimètre : g++, clang++ et WebAssembly rendent la même empreinte.

**État.** Le générateur, ses preuves et un aperçu dans le navigateur existent. La carte n'est pas encore dans Unreal, et aucune image par seconde n'a été mesurée dans le jeu. Tout ce qui suit est une proposition non jouée par de vraies personnes.

## Ce qui est posé à la main, ce qui est tiré au sort

| Posé à la main, dans les tables | Tiré par la graine, sous contrôle |
|---|---|
| L'anatomie d'Oréa : échine, côtes, membres, îlots | Le détail du relief, l'érosion, les ruisseaux |
| La tête, le cou, l'épaule et le rebord de la carapace | Les bosses de la peau, les plaques, les veines minérales |
| Les zones, leurs seuils, les lieux, les grandes routes | Le tracé exact des sentiers et leur calendrier |
| La ville haute : monuments, terrasses, rues, quais | Quelle maison va où, sa taille, ses fenêtres |
| Les ruines de l'histoire et leurs signatures | Les pierres qui les entourent |
| Quelles bêtes vivent où, leur niveau | Les troupeaux et leurs gîtes |
| Les plantes et ce qu'elles aiment ; le chêne du Pont coupé | Les forêts |
| L'arche du Pont coupé, dans l'axe du pont | Les autres moitiés d'arches, près du lieu demandé |

Une graine qui rate une preuve est refusée avec le nom de la preuve et l'endroit. La graine du jeu est 813, d'empreinte `baadc1720a60d36d` pour Oréa, `60003a4bed1c714b` pour les chemins de ses meutes de nuit et `50e8c3aabfa3fc93` pour les terres autour. Des essais comparent ces trois nombres : la carte ne change jamais sans qu'on le veuille. Quand on le veut, l'empreinte se change ici et dans `tests/world/test_scene.py` ou `test_night.py`, et les fils qui s'appuient sur la carte sont prévenus. Le jour et la nuit ont chacun la leur : déplacer une meute ne change rien au reste.

## La vue de l'image du README

L'image de référence (« La cité sur la tortue géante ») est devenue un endroit de la carte où l'on peut se tenir.

| | |
|---|---|
| Point de vue | Le Pont coupé, au bout du dallage : x 1280, y −1290, z 107, dans le repère d'Oréa |
| Regard | Lacet 79,25°, vers le haut de 2,9°, champ horizontal de 95° |
| Premier plan | Le pont brisé, le Chêne des seuils et sa branche de 18 m, la mousse pendante |
| À gauche | Juste derrière le chêne, une falaise de 104 m ; au-delà, la vallée s'ouvre sur cinq plaques dressées dans la mer, hautes de 170 à 300 m, avec des pins accrochés à leurs gradins |
| Au centre | La tête d'Oréa : bec, narines, bouche, paupières, veines bleu-vert, cou plissé |
| À droite | Le rebord de la carapace, les trois Halles du Rebord, la Couronne et sa Grande Cloche, neuf terrasses |
| En bas à droite | Les Quais aux Lanternes : trois quais, deux jonques à voiles rouges, trois barques |

Cette vue est une promesse écrite dans `orea.json`, clé `vistas` : l'œil, le regard, le champ, et ce qu'on doit y voir (`sees` : l'œil du Titan, la Couronne, deux cascades, le port). La preuve `vistas_open` lance un rayon vers chacun et refuse la carte si quelque chose s'est mis devant. `keep_fine` désigne les rectangles de sol à garder fins de loin depuis ce belvédère. L'arche `arch_bridge` s'ouvre à la tête du pont : en sortant, le joueur découvre cette vue d'un coup.

Trente-cinq couleurs ont été mesurées dans l'image. Elles serviront à la lumière et aux matières ; l'image elle-même n'est pas dans ce dossier.

## La ville haute

`upper_city.json` décrit cinq quartiers : la Couronne, les Terrasses du Large, les Halles du Rebord, les Quais aux Lanternes et le Pont coupé. Un point s'écrit `[x, y]`, ou `["rim", s, d]` : à `s` mètres le long du rebord de la carapace, `d` mètres vers l'intérieur.

| Clé | Sens |
|---|---|
| `styles` | Le mélange de maisons d'un quartier et leurs tailles |
| `pieces` | Un monument : module, place, orientation, taille |
| `terraces` | Des paliers taillés dans la carapace : profondeur, hauteur, escalier entre deux niveaux (`stair_s`), sortie vers la route (`access_s`), rangs de maisons |
| `streets` | Des maisons le long d'un chemin déjà tracé |
| `flights`, `bridges` | Une volée de marches ou une passerelle entre deux points |
| `trees`, `reserve`, `lanes` | Un arbre choisi, une place à garder vide, un passage à prouver. L'altitude d'un point de `lanes` est un nombre, ou `"ground"` : celle du sol |

Une clé inconnue, un chemin mal écrit, une espèce absente, un intervalle à l'envers ou un nombre démesuré sont refusés avec leur nom : une faute de frappe n'efface plus une rue. C'est vrai des onze tables de la carte (`orea`, `upper_city`, `population`, `finds`, `names`, `flora`, `biomes`, `mannequins`, `ronde`, `cities`, `land`), à tous les niveaux : deux essais mettent 1e300 à la place de chaque sorte de nombre, puis une clé de trop dans chaque sorte d'objet. La section `map` de `night.json`, qui règle les chemins des meutes, est tenue aux mêmes refus. Ce qui est bien écrit mais ne donne rien (une rue sans maison, un quai qui n'en rejoint pas un autre) est refusé par la preuve `upper_city_whole`.

Quinze modules de bâti (`kit_city.cpp`) ont chacun deux niveaux de détail. Près des yeux, toute la ville haute compterait 2,4 millions de triangles ; de loin, 0,29 million. Une scène n'affiche le détail proche qu'autour du joueur.

## La peau du Titan et les deux nappes

Une grille ne porte qu'une altitude par point : elle ne sait pas dessiner une tête au-dessus de la mer. La carte livre donc trois choses qui s'emboîtent.

| Pièce | Ce que c'est |
|---|---|
| La nappe du dessous | Le terrain ordinaire, sous la tête, le cou, l'épaule et le rebord. Elle se dessine en entier. Partout où le Titan ne surplombe pas, c'est le sol où l'on marche, cailloux compris : il n'y en a qu'un |
| La peau | Une maille fermée (121 000 sommets, 241 000 facettes au pas de 4 m) : tête, cou, épaule, lèvre de la carapace. Les rues, places et ruisseaux y sont creusés avant de la tisser, 35 cm sous le sol qui les recouvre |
| La nappe du dessus | Le sol où l'on marche sur le Titan : rues, terrasses, herbe des bords. Elle se rompt au bord d'un surplomb, et plonge sous la peau là où personne ne passe, pour que leur rencontre soit une ligne douce |

On marche toujours à l'altitude `World::height`, jamais sur la peau : `tests/world` vérifie qu'aucune rue du Titan ne manque de sol et que la peau n'y fait pas de bosse. L'eau suit la même règle. Un ruisseau qui passe sous l'épaule coule sur la nappe du dessous au lieu de trancher le Titan, et chaque cascade suit une vraie courbe de chute (`falls[].path`), jusqu'au sol, à la mer ou à l'épaule.

Sa forme s'écrit à la main dans `orea.json`, en mètres. Le moteur refuse une ligne trop courte ou un nombre démesuré, avec le nom de la clé :

| Clé | Une ligne se lit |
|---|---|
| `bust.head` | Une coupe de la tête : recul depuis le bout du bec, dessus, dessous, demi-largeur, hauteur de l'endroit le plus large. Tout est multiplié par `scale`, puis tourné de `yaw_deg` et `pitch_deg` autour de `nose` |
| `bust.eye`, `bust.nostril` | `[recul, côté, haut, rayon]` et `[recul, côté, haut]`, dans la même tête |
| `bust.mouth` | La fente du bec : une suite de `[recul, haut]`, du bec vers la commissure, quatre points au moins |
| `bust.neck` | Une coupe du cou : `[x, y, axe, demi-largeur, dessus, dessous]`, de la tête vers la carapace |
| `bust.limbs` | L'épaule et la patte : des points `[x, y, z, rayon]` |
| `rim.line` | Un point de la lèvre de la carapace : `[x, y, altitude, avancée au-dessus du vide, longueur de la côte derrière elle]` |
| `rim.swell` | Une grande écaille bombée, derrière la tête : `[rang de la côte, hauteur du bombement]`, de 0 à 40 m |

Sur la tête et le cou, le sol d'une ruine reste de la peau : la mousse n'y tient que par plaques, et un essai le vérifie.

## Ce que `--out` écrit

| Fichier | Contenu |
|---|---|
| `world.json` | Zones, lieux, chemins, arches, ruines, bêtes, meutes de nuit et leurs chemins, cascades, yeux du Titan, belvédères, donjons |
| `height_low.r16`, `surface_low.rgba8x2` | **À importer comme paysage** : la nappe du dessous et ses huit matières |
| `SM_titan_skin.glb` | La peau. Couleur : corne, minéral, mousse, plis. Second jeu de coordonnées : ombre propre, et 1 là où l'on marche |
| `SM_titan_ground.glb` | Le sol posé sur la peau, au pas de 2 m. Matières dans la couleur et les deux jeux de coordonnées |
| `beards.csv` | Les mousses pendantes : place en centimètres, lacet, longueur, largeur |
| `height.r16`, `surface.rgba8x2` | Le sol où l'on marche, en une seule nappe : pour le serveur et les calculs, pas pour l'image |
| `hung.r8`, `zones.r8`, `walk.r8` | Où la nappe du dessus passe au-dessus du vide, à quelle zone est chaque point, où l'on marche |
| `plants.csv`, `litter.rgba8`, `budgets.json`, `ronde.json`, `cities.json`, `land.json` | Forêts, feuilles mortes, comptes de triangles, Titans en marche, leurs villes, terres autour |

## Les preuves

`aelyra-world` refuse la carte si une seule échoue. Les plus utiles à connaître :

| Preuve | Ce qu'elle mesure |
|---|---|
| `paths_walked` | Un corps de 42 cm de rayon suit chaque route, rue, escalier et quai **dans les deux sens** : pas de marche de plus de 62 cm, pas de chute de plus de 1,3 m, pas de mur |
| `places_reachable`, `finds_reachable` | Tout s'atteint à pied depuis un abri |
| `pvp_closed`, `pvp_gates` | À pied, on n'entre dans une zone entre joueurs que par un seuil. **À pied seulement** : une monture qui nage ou plane peut passer ailleurs, donc le serveur doit demander l'accord sur toute la frontière |
| `weekly_paths` | Pendant 52 semaines, un sentier qui se ferme n'isole aucun lieu |
| `streams_run` | Chaque ruisseau descend jusqu'à la mer, un gouffre ou un autre ruisseau, sans creuser de tranchée de plus de 8 m (14 m pour ceux qui percent la lèvre) |
| `upper_city_whole` | Chaque rue de la ville haute a ses maisons, chaque quai rejoint le suivant, chaque arbre choisi est planté |
| `vistas_open` | De chaque belvédère, on voit ce qu'il promet |
| `arches` | Chaque portail s'atteint à pied, ses deux pieds au sol, dans la bonne zone, loin des seuils de combat |
| `dungeons_finishable` | Chaque donjon se termine, et la salle du gardien laisse à l'arène tout son rayon une fois les murs posés (86 cm de chaque côté) : 9 cases de 4 m jusqu'à 17 m de rayon, 11 jusqu'à 20 m |
| `night_everywhere` | Chaque zone dangereuse a ses meutes de nuit |
| `night_roads`, `night_safe` | Depuis une grande route, un portail, un seuil ou une halte, aucune meute ne flaire personne, même la nuit la plus dure ; une bête lancée sur quelqu'un renonce avant d'atteindre une zone sûre |
| `night_walked`, `night_apart` | La file entière suit son chemin dans les deux sens sans tomber, buter ni se marcher dessus ; une meute ne se mêle ni à une autre ni aux bêtes du jour |
| `night_pvp` | À toute heure, les zones entre joueurs restent les plus dangereuses |
| `ronde_*` | Les quatre Titans bouclent leur tour à l'heure sans jamais se toucher. `ronde_real_width` compte les terrasses, les toits et les pontons (`reach_m`, `broad_m` et `tip_m` dans `ronde.json`) : 33 m restent libres au plus serré |
| `skin_smooth` | La peau livrée au moteur ne garde aucun pli. Mesurée avec `--out` seulement, parce que la tisser prend trois secondes ; un seul pli, et rien n'est livré |

## Vérifier

```sh
python -m tools.world.build tables /tmp/tables.json
python -m tools.world.build native /tmp/aelyra-world
/tmp/aelyra-world /tmp/tables.json --seed 813            # toutes les preuves
/tmp/aelyra-world /tmp/tables.json --seed 813 --out DOSSIER   # la carte pour un moteur de jeu
python -m unittest discover -s tests/world -t .          # tables fausses refusées, peau fermée, rues portées, eau qui descend
python -m tools.world.build native /tmp/world-san --sanitize --bounds /tmp/api_bounds   # sous contrôle mémoire
/tmp/api_bounds /tmp/tables.json                         # la porte du navigateur, avec des demandes absurdes
python -m tools.world.draw_order                         # un seul tirage au sort par instruction
python -m tools.world.headers                            # chaque fichier C++ inclut les en-têtes dont il se sert
/tmp/aelyra-world /tmp/tables.json --tables              # lit et contrôle toutes les tables sans rien construire
python -m tools.world.build preview DOSSIER --three three-0.180.0.tgz
```

## Limites connues

- Sur les graines essayées (813, 7, 42, 1000, 2024), seule 813 passe : la ville haute est dessinée pour son relief. Le générateur refuse les autres au lieu de livrer une carte cassée.
- Aucune mesure sur GTX 1050 Ti ni GTX 1660. Les nombres de triangles sont des comptes, pas des images par seconde.
- `budgets.json` compte les bâtiments, plantes et bêtes autour du joueur : 382 000 triangles au pire en « élevé ». L'image entière en demande plus. Face à la ville haute, l'aperçu en dessine 1,9 million : 0,37 pour le sol, 0,29 pour la peau et ses mousses, 0,47 pour les bâtiments proches et lointains, 0,07 pour la forêt, et le reste pour refaire la scène dans les ombres.
- La peau, le sol du Titan et la nappe du dessous n'ont pas encore été importés dans Unreal. Un paysage Unreal est une nappe : il ne peut pas surplomber, d'où les deux modèles à poser dessus.
- Le relief garde quelques creux sans issue, jusqu'à 40 m de profondeur vers (−668, 320), à combler dans un prochain envoi.
- Un personnage ne peut pas encore monter dans la Grande Cloche.

## Contradictions à trancher par Micka

| Sujet | Texte actuel | Ce que montre l'image ou la carte |
|---|---|---|
| Couleurs d'Oréa | ORIGINALITE.md : « textile indigo désaturé » | Bannières, voiles et érables rouges, toits d'ardoise bleue |
| Architecture | ORIGINALITE.md : « Anatomie avant architecture », pas de château générique | Tours fines et clochers sur la carapace. La carte garde les nervures, les plaques et les gradins de la carapace comme sol de la ville |
| Vol | GDD : « Le vol complet est limité » | Les « reviens-vite » traversent d'un Titan à l'autre |
