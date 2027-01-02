# Qualité des environnements, des héros et des objets

Relecture indépendante : chaque scène est comparée aux images de référence, sous plusieurs angles, à plusieurs heures et par plusieurs temps. Une image peinte ou un rendu Blender ne prouve rien sur le jeu : la colonne « Preuve » dit toujours d'où vient l'image.

États possibles : Non commencé, En développement, Implémenté mais non testé, Testé avec limitations, Validé, Bloqué.

Dernière mise à jour : 2 janvier 2027.

## Quai d'Oréa

Vu sur 32 captures de l'éditeur Unreal en cours de partie : 16 points de vue fixes du 30 décembre 2026, et 5 vues (aube, jour, pluie, nuit, après la pluie) du 30 décembre 2026 puis du 2 janvier 2027, et 6 vues de l'averse (sec, pluie, après) du 2 janvier. Aucune capture du jeu compilé. **Le quai est en dessous des références sur tous les critères visuels.** Son remplacement a commencé le 2 janvier.

| Critère | État | Observation | Preuve | Écart et correction |
|---|---|---|---|---|
| Éclairage | Testé avec limitations | Le soleil garde la même direction à toute heure (42° de haut). Les zones claires sont blanches, sans chaleur (b* de -1 à +2). La nuit, les lanternes brûlent 6,5 % de l'image. | Captures de l'éditeur, mesures d'image | Références : zones claires dorées (b* de +8 à +18), 0,04 % brûlé la nuit. Une direction et une couleur par moment du jour. Fil : Oréa dans Unreal |
| Pluie | Testé avec limitations | Depuis le 2 janvier, les pavés se mouillent, reflètent le ciel et les lanternes, et restent mouillés après l'averse. Clarté moyenne de la rue 29,8, contre 25,9 dans la référence. Mais le bois du ponton reste sec (clarté 51 avant, 50 après), et le soleil garde des ombres nettes sous la pluie. | Captures de l'éditeur en jeu, avant, pendant et après l'averse, mesures d'image | Même eau sur le bois que sur les pavés, soleil direct presque éteint pendant l'averse. Fils : Oréa dans Unreal, Travail d'Astra |
| Matériaux | En développement | 151 matières sur 196 ne lisent aucune texture : une couleur unie et un bruit gris. Nœuds du bois de 26 × 61 cm, métal en taches. | Relevé des matières dans Unreal, captures de l'éditeur | Valeurs mesurées fournies pour 30 matières. Remplacement des maîtres en cours. Fil : Oréa dans Unreal |
| Géométrie | Testé avec limitations | Objets à facettes visibles à deux mètres (fruits, pots, tonneaux). Auvents en planches rigides. Lanternes sans flamme ni verre. | Captures de l'éditeur | Références : toile qui pend, flamme derrière un verre sale. Fil : Objets et détails de la carte |
| Végétation | Testé avec limitations | Érables de 11 139 triangles, feuilles plates de 25 à 30 cm, d'une seule couleur. Trois sapins empiètent sur l'allée et traversent des érables ou un étal. Lierre et fleurs répétés. | Relevé des maillages et des positions, captures de l'éditeur | Onze arbres neufs livrés, relus en rendus Blender, pas encore dans Unreal. Feuilles d'érable : viser 17 cm environ, comme dans l'image validée ; la taille botanique de 8 à 12 cm, demandée ici avant, fait des pompons à hauteur d'œil. Fils : Oréa dans Unreal, Objets et détails |
| Composition | En développement | Les plans se confondent : clarté 37 devant, 25 au milieu, 34 au fond. Montagnes blanches très découpées, pas de mer, pas de Titan au large. | Captures de l'éditeur, mesures d'image | Cible : 14, 33 et 58, le héros sombre sur un fond clair. Mer, plage, jetée, digue, bateaux et Titan sont modélisés, pas encore importés. Posés ensemble en dessin de contrôle : Titan presque à la bonne taille, digue 3,6 fois trop mince, mer 35 cm trop basse. Nouvelles positions proposées. Fils : Oréa dans Unreal, Titans |
| Animations d'ambiance | Testé avec limitations | Goéland, embruns, braises et poussière existent. La brume ne suit pas la lumière et forme une bande bleue à l'aube. Le goéland laisse une traînée. | Captures de l'éditeur, images fixes | Le mouvement lui-même n'est pas jugé : il faut une vidéo. Fil : Travail d'Astra |
| Performances | Testé avec limitations | 19,7 ms par image au calme, 19,8 sous la pluie, 22,6 en combat contre trois adversaires immobiles (p95 : 21,6, 21,8 et 24,4 ms). 7,4 Go de mémoire graphique sur 8. | Mesure dans l'éditeur, 30 décembre 2026, RTX 3070 Ti, 3041 × 1507 | À refaire après chaque remplacement. Presque plus de place pour de nouvelles textures : le détail doit venir des formes |

## Maison Sauge

Vue pour la première fois dans Unreal le 2 janvier 2027, puis revue trois fois le même matin, la dernière sur quatorze vues de l'éditeur, dans une carte d'essai sans Titan ni garde-corps. Aucune capture du jeu compilé. **La forme et la lumière s'approchent de l'image de référence** : sur la façade seule, écart moyen de 16 puis 12 en une heure, le seuil de passage étant 10. L'éditeur rend ces captures à 73 % de leur taille puis les agrandit : les traits fins y perdent leur netteté.

| Critère | État | Observation | Preuve | Écart et correction |
|---|---|---|---|---|
| Éclairage | Testé avec limitations | Rosace, vitres, porte et poutres à la clarté de la référence ; écart moyen de la vue entière passé de 27 à 18. Ciel gris, sans soleil bas ni doré (78 de clarté au lieu de 90). Autour des lanternes, l'enduit est crème au lieu de doré. | Quatorze captures de l'éditeur du 2 janvier, mesures d'image | Soleil bas à gauche, halo doré, puis la nuit et la pluie. Fil : Maison Sauge |
| Matériaux | Testé avec limitations | Porte, marches, poutres et verres proches de la référence. Le pont mouillé renvoie les lanternes, encore deux fois trop faiblement (22 de clarté au lieu de 47). Volets trop clairs (45 au lieu de 31). Sur la hotte, la suie en mouchetures ressemble à de la feuille d'or. | Captures de l'éditeur, planche avant et après | Reflets plus francs, peinture plus sombre, suie en dégradé. Fil : Maison Sauge |
| Micro-détails et usure | Testé avec limitations | Contraste au pixel, référence et capture ramenées à la même taille rendue : porte 0,18 et 0,24, ardoises 0,26 et 0,30, marches 0,21 et 0,23. Le bois et la pierre ont donc assez de grain. Les chiffres publiés avant ici comparaient des tailles différentes et annonçaient à tort un manque. L'enduit reste un peu lisse. | Captures de l'éditeur, mesures d'image | Fissures et reprises d'enduit, puis captures à pleine définition. Fil : Maison Sauge |
| Géométrie | Testé avec limitations | Toit en rangs d'ardoises épaisses, rosace, étage et meubles en place. Consoles du toit pleines, aucun jour visible entre les ardoises. Cheminée en rangs égaux et propres, au lieu de grosses pierres moussues. | Captures de l'éditeur sous quatorze angles | Pierres de 25 à 45 cm, mousse, fumée. Fil : Maison Sauge |
| Végétation | Testé avec limitations | Rosier, lierre et lavande proches de la référence en clarté. Érable posé : feuilles plates, sans nervures, deux fois trop grandes à l'écran. | Captures de l'éditeur, mesures d'image | Feuilles nervurées, courbées et plus petites. Fils : Maison Sauge, Objets et détails |
| Composition | Testé avec limitations | Même point de vue que la référence. Le Titan, la bitte et le garde-corps manquent. | Captures de l'éditeur | À juger une fois la maison posée sur le quai. Fil : Oréa dans Unreal |
| Collisions | En développement | Porte, escalier et étage en cours d'essai avec le héros. | Aucune preuve relue | Fil : Maison Sauge |
| Animations d'ambiance | Implémenté mais non testé | Feux et bougies présents. | Images fixes | Il faut une vidéo |
| Performances | En développement | 142 modèles, 123 matières, 3,2 millions de triangles. | Comptage à l'import | Cadence à mesurer une fois la maison posée sur le quai |

## Pont coupé

Rien n'est encore visible dans Unreal. La composition de référence, la caméra, le soleil et la place du Titan sont calculés par le générateur de la carte. Le premier plan et la tête du Titan existent en rendus Blender.

| Critère | État | Observation | Preuve | Écart et correction |
|---|---|---|---|---|
| Composition | En développement | Caméra, soleil et Titan placés par le calcul. Le chêne, le bout du pont, la pierre moussue et l'érable tombent à la même place que dans la référence. | Calcul, rendu Blender du premier plan seul | À comparer dès la première capture. Fils : Agrandir la carte, Oréa dans Unreal |
| Premier plan | En développement | Troisième version : dalles mouillées, feuilles nervurées et recourbées, mousse en coussins, souche au bois nu. Sous le passage, sept petites pierres ne reposent sur rien. Frange de mousse trop longue, mur dont chaque rang dépasse. | Rendus Blender, contrôle des appuis sur les modèles | Appuyer ou retirer les sept pierres, raccourcir la frange, aligner les rangs. Fil : Agrandir la carte |
| Tête du Titan | En développement | Version 2 : œil à sa taille sous une arcade lourde, plis, écailles et croûte turquoise de la référence. Bouche en ruban noir de largeur égale, passage brusque du bec lisse à la peau plissée, mousse du menton en cils réguliers. | Rendus Blender, planche face à la référence | Lèvre du haut en surplomb, plaques qui se divisent en écailles, rideaux de mousse continus. Fil : Titans et leurs villes |
| Éclairage, animations, performances | Non commencé | | | Fils : Agrandir la carte, Oréa dans Unreal |

## Armes des cinq héros

Vues de tout près dans des rendus Blender des fichiers du 2 janvier 2027. Aucune n'a encore été vue dans Unreal, ni dans la main d'un héros.

| Critère | État | Observation | Preuve | Écart et correction |
|---|---|---|---|---|
| Géométrie | En développement | Modèles refaits : 25 496 à 40 424 triangles. Aucun trou vu du dehors, dessous compris, et plus de facette gênante à 50 cm. Reste le talon de l'épée : sur 5 cm, le contour dépasse la sculpture de 4 mm au plus et la texture s'y remplit au hasard. | Rendus Blender recto et verso à l'échelle de 50 cm, contrôle par rayons, 104 taches relevées | Resserrer ce contour, rentrer ou effilocher les bouts de lien. Fil : Objets des joueurs |
| Matériaux | En développement | À 50 cm, le contraste au pixel passe de 0,11 à 0,19 sur la hache et de 0,09 à 0,20 sur la cloche. Il reste à 0,12 sur la lame de l'épée, dont la texture est à sa limite. Le laiton est sombre et le vert-de-gris tient dans les creux. Le manche de la hache change de ton sur trois lignes droites. | Mêmes vues avant et après, rendus Blender, mesures d'image | Grain partagé d'acier affûté dans la matière Unreal ; fondre les trois lignes. Fil : Objets des joueurs |
| Usure | En développement | Une poignée par héros, usée d'un côté par la paume et de l'autre par les doigts. Brèches, affûtage et trous tirés par les agrafes. Dans la cloche, le battant a laissé ses deux frappes. | Rendus Blender, lumière neutre et rasante | Noirceur de la gouttière de l'épée égale du talon à la pointe : la varier selon l'usage. Fil : Objets des joueurs |
| Prise en main | Non commencé | Aucune arme vue dans une main. | Aucune | Fil : Personnages |
