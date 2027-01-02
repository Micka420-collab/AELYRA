# Le Titan d'Oréa vu du Pont coupé (version 2)

Modèle original d'AELYRA, sculpté par programme (branche `claude/project-thread-n0m73q`, dossier `tools/titans/oree`). Aucune ressource tierce, aucune photo.
État : chaque FBX relu dans Blender. **Jamais encore ouvert dans Unreal.** `tete.jpg` et `vue-du-pont-coupe.jpg` sont des rendus Blender, pas des captures du jeu.

## Depuis la version 1
Mêmes noms, mêmes matières, même repère : remplacer les fichiers suffit. **Un seul de plus : `SM_Oree_Mousse_4`.** Nombres et empreintes ont changé, `importe_lointain.py` les relit.
- **Regard** : iris deux fois plus large, sourcil lourd qui le couvre, bouche fine et fermée.
- **Corne** : plaques, fissures, éclats, lignes de croissance, bec crochu.
- **Carapace** : rebord en capuche, feuilleté ; dôme prolongé jusqu'à x 545 par-dessus les sillons de la carte.
- **Mousse** : feuilles trois fois plus petites, chapelets de longueurs inégales sous le menton et la gorge, arbustes.
- **Peau** : le réseau régulier est brisé par zones, lisses sur les joues, serrées dans les plis.
- **Trous** : les cinq signalés par la relecture sont fermés. Vu du pont, 0,02 % des pixels tombent encore sur une face de dos. Une doublure sombre, un mètre sous les plis, est dans `Epaule` : garder la matière à **une face**.

## Repère
Celui de la carte, en mètres : x est, y nord, z haut, **mer à z 0**. Tout est déjà à sa place : poser chaque maillage à l'origine, sans rotation ni échelle (Unreal inverse y tout seul).
Les volumes viennent de `/mnt/project-files/monde/pont-coupe/titan/` (empreinte de forme 421dbbb099219ed5). Ces maillages **remplacent** `SM_Oree_Enveloppe` à la vue ; `SM_Oree_Sol`, la ville, l'eau et les collisions restent ceux de la carte.

Mesuré contre `SM_Oree_Sol` (`tools/titans/oree/verifier.py`) : ma peau passe 15 à 18 cm sous le sol ; elle le crève encore à 1,1 % des points, surtout là où la carte empile deux niveaux à moins de 2 m l'un de l'autre. Les sentiers taillés dans un flanc sont dégagés : 0,4 % du sol reste dans la chair (3,4 % avec l'enveloppe de la carte), presque toujours au ras d'une paroi. Les trois chutes ont 16 m libres de chaque côté.
Ajouts à l'enveloppe de la carte, tous hors des rues : la peau plissée sous le rebord, le flanc, et les grandes dalles nues (`Ecus`), qui dépassent son sol de 1 à 3 m.
Entre le rebord et les dalles, des vides restent exprès : ce sont les places des bâtiments de la carte (masque `bati`). Ils ne se voient que si sa ville n'est pas chargée.
`places.json` donne la place des arbres, arbustes, nids et oiseaux : là où un héros passe à moins de 30 m, un vrai arbre du décor peut remplacer le mien.

## Maillages (@TRIANGLES@ triangles, Nanite, sans LOD ni collision)
@TABLE@

Une pièce trop lourde est coupée en tranches `_1`, `_2`… d'ouest en est : même matière, mêmes images.

## Images
`BC` couleur (sRGB) ; `N` relief, **convention DirectX, ne pas retourner le vert**, bleu vide (Unreal le recalcule) ; `ORM` occlusion, rugosité, métal (linéaire) ; `E` sur l'œil seulement : ce qui brille dans l'iris (linéaire, gris).
Elles sont en 4096, sauf `ORM` et `PatteSud` en 2048. Du pont, un pixel couvre 1,5 m : **2048 suffit** (LOD Bias 1, soit @MEMOIRE2K@ Mo au lieu de @MEMOIRE4K@ Mo en mémoire). Garder le 4096 pour les vues du port et du cou.

## Masques, couleur des sommets, à lire tels quels (sans conversion sRGB)
Les mêmes que sur ta tête du quai : **R** exposition (0 dans les creux, 1 sur les arêtes) ; **V** mousse ; **B** lichen turquoise ; **A** corne et carapace.
Trois pièces ont les leurs :
- `Mousse` : **R** clarté du brin, **V** 1, **B** 0 à l'attache et 1 à la pointe (mouillé, et prise au vent), **A** longueur de la mèche (1 = 160 m).
- `Vie` : **R** clarté, **V** 1 sur ce qui bouge au vent, **B** mouillé, **A** 0 à la racine et 1 au bout.
- `Filets` : **R** opacité, **V** décalage de départ, **B** avancée de la chute, **A** largeur (m).

## De tout près : quatre matières qui se répètent
`T_Oree_Pres_{Peau,Corne,Carapace,Mousse}_{D,N}` en 2048, sans couture. `D` : **R** clarté à multiplier (0,5 = neutre), **V** rugosité, **B** hauteur.
Taille au sol : Peau et Corne 4 m, Carapace 6 m, Mousse 3 m. Coordonnées : `TexCoord0 × planche / taille`, avec la largeur de chaque planche en mètres dans `pont-coupe.json` (`metres`).
- poids : Mousse = V ; Corne = A × (1 − V) sur la tête ; Carapace = A × (1 − V) sur Levre et Ecus ; Peau = le reste.
- couleur = BC × D.R × 2 ; rugosité = lerp(ORM.V, D.V, 0,5) ; relief = BlendAngleCorrectedNormals(N, N de près).
- fondu : saturate((80 m − distance) / 50 m). Au-delà, le calcul est inutile.

## Matières conseillées
- `M_AEL_ORE_Peau`, `M_AEL_ORE_Carapace` : images directes, métal 0. Sous l'eau et jusqu'à 3 m au-dessus, rugosité déjà basse dans ORM.
- `M_AEL_ORE_Oeil` : rugosité dans ORM (0,05 sur la cornée), **réflexion du ciel à garder** : c'est elle qui rend l'œil vivant. Émission = BC × E × 0,3 au crépuscule, pas plus. Si la pupille grise sous le ciel, descendre Specular à 0,25 sur la cornée.
- `M_AEL_ORE_Mousse` : deux faces, modèle **Two Sided Foliage**, couleur sous la surface = BC × 0,45, clarté × R. Vent : 1 à 2 m × A × B² sur les longues mèches, 10 secondes par balancement ; rien de plus vif, elle est lourde d'eau.
- `M_AEL_ORE_Vie` : deux faces, clarté × R, vent de 20 cm × V × A².
- `M_AEL_ORE_Eau` : translucide, sans éclairage lourd ; faire défiler v (1 = 8 m de chute, à environ 1,6 par seconde), opacité × R.

## L'air entre la tête et la ville
Du pont, la tête est à 1 000 m, le dôme à 1 500 m. Dans l'image du README, c'est le voile d'air entre les deux qui détache la tête : viser 10 à 15 % de ciel de plus sur le dôme que sur le museau, par le brouillard de hauteur, sans toucher aux matières.

## Import
`importe_lointain.py` (dans ce dossier) relit les empreintes, importe tout avec Nanite et les normales du fichier, compare tailles, places et emplacements de matière au manifeste `pont-coupe.json`, et n'enregistre rien si quelque chose diffère :
`py "C:/chemin/importe_lointain.py" "C:/chemin/oree-pont-coupe"`. Tout arrive sous `/Game/Titans/Oree/PontCoupe`. Écrit d'après la documentation, pas encore essayé dans l'éditeur.
