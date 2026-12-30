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

Une graine qui rate une preuve est refusée avec le nom de la preuve et l'endroit. La graine du jeu est 813.

## La vue de l'image du README

L'image de référence (« La cité sur la tortue géante ») est devenue un endroit de la carte où l'on peut se tenir.

| | |
|---|---|
| Point de vue | Le Pont coupé, au bout du dallage : x 1280, y −1290, z 107, dans le repère d'Oréa |
| Regard | Lacet 79,25°, vers le haut de 2,9°, champ horizontal de 95° |
| Premier plan | Le pont brisé, le Chêne des seuils et sa branche de 18 m, la mousse pendante |
| À gauche | Cinq plaques dressées dans la mer, hautes de 170 à 300 m, avec des pins accrochés à leurs gradins |
| Au centre | La tête d'Oréa : bec, narines, bouche, paupières, veines bleu-vert, cou plissé |
| À droite | Le rebord de la carapace, les trois Halles du Rebord, la Couronne et sa Grande Cloche, neuf terrasses |
| En bas à droite | Les Quais aux Lanternes : trois quais, deux jonques à voiles rouges, trois barques |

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
| `trees`, `reserve`, `lanes` | Un arbre choisi, une place à garder vide, un passage à prouver |

Quinze modules de bâti (`kit_city.cpp`) ont chacun deux niveaux de détail. Près des yeux, toute la ville haute compterait 2,4 millions de triangles ; de loin, 0,29 million. Une scène n'affiche le détail proche qu'autour du joueur.

## Les preuves

`aelyra-world` refuse la carte si une seule échoue. Les plus utiles à connaître :

| Preuve | Ce qu'elle mesure |
|---|---|
| `paths_walked` | Un corps de 42 cm de rayon suit chaque route, rue, escalier et quai **dans les deux sens** : pas de marche de plus de 62 cm, pas de chute de plus de 1,3 m, pas de mur |
| `places_reachable`, `finds_reachable` | Tout s'atteint à pied depuis un abri |
| `pvp_closed`, `pvp_gates` | À pied, on n'entre dans une zone entre joueurs que par un seuil. **À pied seulement** : une monture qui nage ou plane peut passer ailleurs, donc le serveur doit demander l'accord sur toute la frontière |
| `weekly_paths` | Pendant 52 semaines, un sentier qui se ferme n'isole aucun lieu |
| `dungeons_finishable` | Chaque donjon se termine |
| `ronde_*` | Les quatre Titans bouclent leur tour à l'heure sans jamais se toucher |

## Vérifier

```sh
python -m tools.world.build tables /tmp/tables.json
python -m tools.world.build native /tmp/aelyra-world
/tmp/aelyra-world /tmp/tables.json --seed 813            # toutes les preuves
/tmp/aelyra-world /tmp/tables.json --seed 813 --out DOSSIER   # la carte pour un moteur de jeu
python -m unittest discover -s tests/world -t .          # les tables fausses sont refusées
python -m tools.world.draw_order                         # un seul tirage au sort par instruction
python -m tools.world.build preview DOSSIER --three three-0.180.0.tgz
```

## Limites connues

- Les autres graines ne passent pas toutes : la ville haute est dessinée pour le relief de 813. Le générateur les refuse au lieu de livrer une carte cassée.
- Aucune mesure sur GTX 1050 Ti ni GTX 1660. Les nombres de triangles sont des comptes, pas des images par seconde.
- Dans Unreal, un paysage est une nappe : il ne peut pas surplomber. La tête, le cou et le rebord seront un modèle posé sur la nappe du dessous.
- Un personnage ne peut pas encore monter dans la Grande Cloche.

## Contradictions à trancher par Micka

| Sujet | Texte actuel | Ce que montre l'image ou la carte |
|---|---|---|
| Couleurs d'Oréa | ORIGINALITE.md : « textile indigo désaturé » | Bannières, voiles et érables rouges, toits d'ardoise bleue |
| Architecture | ORIGINALITE.md : « Anatomie avant architecture », pas de château générique | Tours fines et clochers sur la carapace. La carte garde les nervures, les plaques et les gradins de la carapace comme sol de la ville |
| Vol | GDD : « Le vol complet est limité » | Les « reviens-vite » traversent d'un Titan à l'autre |
