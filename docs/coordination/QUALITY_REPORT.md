# Qualité des environnements

Relecture indépendante : chaque scène est comparée aux images de référence, sous plusieurs angles, à plusieurs heures et par plusieurs temps. Une image peinte ou un rendu Blender ne prouve rien sur le jeu : la colonne « Preuve » dit toujours d'où vient l'image.

États possibles : Non commencé, En développement, Implémenté mais non testé, Testé avec limitations, Validé, Bloqué.

Dernière mise à jour : 2 janvier 2027.

## Quai d'Oréa

Vu sur 26 captures de l'éditeur Unreal en cours de partie : 16 points de vue fixes du 30 décembre 2026, et 5 vues (aube, jour, pluie, nuit, après la pluie) du 30 décembre 2026 puis du 2 janvier 2027. Aucune capture du jeu compilé. **Le quai est en dessous des références sur tous les critères visuels.** Son remplacement a commencé le 2 janvier.

| Critère | État | Observation | Preuve | Écart et correction |
|---|---|---|---|---|
| Éclairage | Testé avec limitations | Le soleil garde la même direction à toute heure (42° de haut). Les zones claires sont blanches, sans chaleur (b* de -1 à +2). La nuit, les lanternes brûlent 6,5 % de l'image. | Captures de l'éditeur, mesures d'image | Références : zones claires dorées (b* de +8 à +18), 0,04 % brûlé la nuit. Une direction et une couleur par moment du jour. Fil : Oréa dans Unreal |
| Pluie | Testé avec limitations | Meilleure vue du quai : clarté moyenne 29,5, contre 25,9 dans la référence. Mais des taches de soleil restent au sol, les traits de pluie sont opaques et larges de 6 à 8 pixels, et le sol est déjà sec après l'averse. | Captures de l'éditeur | Ni flaques, ni ronds dans l'eau. Fils : Oréa dans Unreal, Travail d'Astra |
| Matériaux | En développement | 151 matières sur 196 ne lisent aucune texture : une couleur unie et un bruit gris. Nœuds du bois de 26 × 61 cm, métal en taches. | Relevé des matières dans Unreal, captures de l'éditeur | Valeurs mesurées fournies pour 30 matières. Remplacement des maîtres en cours. Fil : Oréa dans Unreal |
| Géométrie | Testé avec limitations | Objets à facettes visibles à deux mètres (fruits, pots, tonneaux). Auvents en planches rigides. Lanternes sans flamme ni verre. | Captures de l'éditeur | Références : toile qui pend, flamme derrière un verre sale. Fil : Objets et détails de la carte |
| Végétation | Testé avec limitations | Érables de 11 139 triangles, feuilles plates de 25 à 30 cm, d'une seule couleur. Trois sapins empiètent sur l'allée et traversent des érables ou un étal. Lierre et fleurs répétés. | Relevé des maillages et des positions, captures de l'éditeur | Une vraie feuille mesure 8 à 12 cm et laisse passer la lumière. Fils : Oréa dans Unreal, Objets et détails |
| Composition | En développement | Les plans se confondent : clarté 37 devant, 25 au milieu, 34 au fond. Montagnes blanches très découpées, pas de mer, pas de Titan au large. | Captures de l'éditeur, mesures d'image | Cible : 14, 33 et 58, le héros sombre sur un fond clair. Mer, jetée et Titan prévus cette nuit. Fil : Oréa dans Unreal |
| Animations d'ambiance | Testé avec limitations | Goéland, embruns, braises et poussière existent. La brume ne suit pas la lumière et forme une bande bleue à l'aube. Le goéland laisse une traînée. | Captures de l'éditeur, images fixes | Le mouvement lui-même n'est pas jugé : il faut une vidéo. Fil : Travail d'Astra |
| Performances | Testé avec limitations | 19,7 ms par image au calme, 19,8 sous la pluie, 22,6 en combat contre trois adversaires immobiles (p95 : 21,6, 21,8 et 24,4 ms). 7,4 Go de mémoire graphique sur 8. | Mesure dans l'éditeur, 30 décembre 2026, RTX 3070 Ti, 3041 × 1507 | À refaire après chaque remplacement. Presque plus de place pour de nouvelles textures : le détail doit venir des formes |

## Pont coupé

Rien n'est encore visible dans Unreal. La composition de référence, la caméra, le soleil et la place du Titan sont calculés par le générateur de la carte.

| Critère | État | Observation | Preuve | Écart et correction |
|---|---|---|---|---|
| Composition | En développement | Caméra, soleil et Titan placés par le calcul. | Calcul, aucune image du moteur | À comparer dès la première capture. Fils : Agrandir la carte, Oréa dans Unreal |
| Éclairage, matériaux, géométrie, végétation, animations, performances | Non commencé | | | Fils : Agrandir la carte, Titans et leurs villes, Oréa dans Unreal |
