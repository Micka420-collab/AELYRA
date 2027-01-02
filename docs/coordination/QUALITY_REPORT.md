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
| Végétation | Testé avec limitations | Érables de 11 139 triangles, feuilles plates de 25 à 30 cm, d'une seule couleur. Trois sapins empiètent sur l'allée et traversent des érables ou un étal. Lierre et fleurs répétés. | Relevé des maillages et des positions, captures de l'éditeur | Une vraie feuille mesure 8 à 12 cm et laisse passer la lumière. Fils : Oréa dans Unreal, Objets et détails |
| Composition | En développement | Les plans se confondent : clarté 37 devant, 25 au milieu, 34 au fond. Montagnes blanches très découpées, pas de mer, pas de Titan au large. | Captures de l'éditeur, mesures d'image | Cible : 14, 33 et 58, le héros sombre sur un fond clair. Mer, plage, jetée, digue, bateaux et Titan sont modélisés, pas encore importés. Posés ensemble en dessin de contrôle : Titan presque à la bonne taille, digue 3,6 fois trop mince, mer 35 cm trop basse. Nouvelles positions proposées. Fils : Oréa dans Unreal, Titans |
| Animations d'ambiance | Testé avec limitations | Goéland, embruns, braises et poussière existent. La brume ne suit pas la lumière et forme une bande bleue à l'aube. Le goéland laisse une traînée. | Captures de l'éditeur, images fixes | Le mouvement lui-même n'est pas jugé : il faut une vidéo. Fil : Travail d'Astra |
| Performances | Testé avec limitations | 19,7 ms par image au calme, 19,8 sous la pluie, 22,6 en combat contre trois adversaires immobiles (p95 : 21,6, 21,8 et 24,4 ms). 7,4 Go de mémoire graphique sur 8. | Mesure dans l'éditeur, 30 décembre 2026, RTX 3070 Ti, 3041 × 1507 | À refaire après chaque remplacement. Presque plus de place pour de nouvelles textures : le détail doit venir des formes |

## Maison Sauge

Vue pour la première fois dans Unreal le 2 janvier 2027 : six vues de l'éditeur et deux prises en cours de partie, au crépuscule, dans une carte d'essai sans Titan, sans érable et sans garde-corps. Aucune capture du jeu compilé. **La forme est celle de l'image de référence, la lumière ne l'est pas encore** : écart moyen de 22 sur les 22 zones de la maison, le seuil de passage étant 10.

| Critère | État | Observation | Preuve | Écart et correction |
|---|---|---|---|---|
| Éclairage | Testé avec limitations | Ombres bouchées : ardoises à 6 de clarté au lieu de 28, socle à 14 au lieu de 37, pour un ciel juste (90 et 90). Aucune teinte froide, contre 11 % de la référence. | Captures de l'éditeur en jeu, mesures d'image | Il manque environ cinq fois la lumière du ciel. À refaire à l'aube. Fil : Maison Sauge |
| Matériaux | Testé avec limitations | Enduit, volets écaillés et portes crédibles à trois mètres. Pont sans reflet de lanterne : 12 de clarté au lieu de 47. | Captures de l'éditeur en jeu | Flaques et rugosité basse sur un quart des planches. Fil : Maison Sauge |
| Micro-détails et usure | En développement | De près, les matières manquent de grain : contraste de 0,07 à 0,16 diaphragme au pixel, contre 0,30 à 0,45 dans la référence. L'usure existe, mais elle est floue, car portée par les sommets. Étoffes sans trame visible. | Captures de l'éditeur, rendus Blender de douze pièces, mesures d'image | Micro-relief partagé par matière, rayures, éclats, coulures et poussière placés par leur cause. Fil : Maison Sauge |
| Géométrie | Testé avec limitations | Toit en rangs d'ardoises épaisses, rosace, cheminée et meubles en place. Le jour passe entre des ardoises et autour du conduit ; la mer se voit entre le mur et le pont. Les consoles sculptées du toit sont creuses : leurs faces sont cousues à l'envers, seules les volutes se voient. | Captures de l'éditeur, contrôle par rayons sur le modèle | Feuille opaque sous le toit, plafond fermé contre la pierre, socle descendu de 15 cm, consoles à retourner. Fil : Maison Sauge |
| Végétation | Testé avec limitations | Rosier, lierre, lavande et pots présents. Les bacs sont éclairés de l'intérieur par une bougie, 54 de clarté au lieu de 28. | Captures de l'éditeur en jeu | Arrêter la bougie au carreau, assombrir le lierre. Fil : Maison Sauge |
| Composition | Testé avec limitations | Même point de vue que la référence. Le Titan, l'érable, la bitte et le garde-corps manquent. | Captures de l'éditeur en jeu | À juger une fois la maison posée sur le quai. Fil : Oréa dans Unreal |
| Collisions | En développement | Porte, escalier et étage en cours d'essai avec le héros. | Aucune preuve relue | Fil : Maison Sauge |
| Animations d'ambiance | Implémenté mais non testé | Feux et bougies présents. | Images fixes | Il faut une vidéo |
| Performances | En développement | 142 modèles, 123 matières, 3,2 millions de triangles. | Comptage à l'import | Cadence à mesurer une fois la maison posée sur le quai |

## Pont coupé

Rien n'est encore visible dans Unreal. La composition de référence, la caméra, le soleil et la place du Titan sont calculés par le générateur de la carte. Le premier plan et la tête du Titan existent en rendus Blender.

| Critère | État | Observation | Preuve | Écart et correction |
|---|---|---|---|---|
| Composition | En développement | Caméra, soleil et Titan placés par le calcul. Au premier plan, le chêne, le bout du pont et l'érable tombent à la même place que dans la référence. | Calcul, rendu Blender du premier plan seul | Il manque la pierre moussue devant le pont. À comparer dès la première capture. Fils : Agrandir la carte, Oréa dans Unreal |
| Premier plan | En développement | Dalles fendues, mouillées et polies par les pas, crédibles à un mètre. Feuilles mortes en papier plié, souche cachée sous une mousse trop longue, fissures de largeur égale. | Rendus Blender à un et deux mètres | Feuilles à plat et nervurées, mousse en coussins, bois nu visible. Fil : Agrandir la carte |
| Tête du Titan | En développement | Plis, écailles et croûte turquoise reconnaissables, à la couleur de la référence. Œil deux fois trop petit, museau trop lisse (0,08 de contraste au pixel contre 0,21), bord de carapace en muret. | Rendus Blender, mesures d'image | Œil plus grand sous une arcade lourde, museau en plaques de corne, mousse plus fine pour rendre l'échelle. Fil : Titans et leurs villes |
| Éclairage, animations, performances | Non commencé | | | Fils : Agrandir la carte, Oréa dans Unreal |

## Armes des cinq héros

Vues de tout près dans des rendus Blender des fichiers du 2 janvier 2027. Aucune n'a encore été vue dans Unreal, ni dans la main d'un héros.

| Critère | État | Observation | Preuve | Écart et correction |
|---|---|---|---|---|
| Géométrie | En développement | 3 262 à 7 068 triangles par arme. Facettes visibles sur la garde de l'épée, la tête du bâton et le bout de l'arc. Le disque du bas est cousu à l'envers sur les cinq : il serait troué dans le moteur. | Rendus Blender, contrôle par rayons | Environ 40 000 triangles proposés, avec Nanite ; modèles à refaire avec le correctif déjà écrit. Fil : Objets des joueurs |
| Matériaux | En développement | 26 à 38 pixels de texture par centimètre, assez pour l'écran de référence. Mais 0,11 à 0,19 de contraste au pixel sur le métal et le bois, un laiton neuf et des strates trop graphiques sur la hache. | Rendus Blender, mesures d'image | C'est le dessin qui manque, pas la résolution. Fil : Objets des joueurs |
| Usure | En développement | Épée, hache, bâton et arc ont la même poignée, sans trace de main. La cloche est la plus aboutie : noms gravés, vert-de-gris, fissure arrêtée par un trou. | Rendus Blender | Une poignée par héros, sombre et lustrée sous la paume ; affûtage et brèches près du fil. Fil : Objets des joueurs |
| Prise en main | Non commencé | Aucune arme vue dans une main. | Aucune | Fil : Personnages |
