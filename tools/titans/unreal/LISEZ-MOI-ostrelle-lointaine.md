# Ostrelle lointaine et sa ville, au large du quai (version 3.2)

Modèle original d'AELYRA, sculpté et bâti par programme (branche `claude/project-thread-n0m73q` : `tools/titans/corps/lointain.py`, `tools/titans/ville/loin_exporter.py`). Aucune ressource tierce.
État : chaque FBX relu dans Blender, tailles, matières et masques exacts. **Jamais encore ouvert dans Unreal.**

**Version 3.2** : la ville seule change. Les montants des arches, cousus à l'envers, sont remis à l'endroit ; les murs qui ressortaient sous la carapace s'arrêtent à sa peau ; tout ce qu'un œil placé au ras de l'eau voyait par l'envers a reçu un dos (0,03 % au lieu de 3 à 5 %). Mêmes noms, même repère, mêmes images : réimporter les trois `Ville_*` par-dessus suffit.

**Version 3.1** : la longue corne s'arrête 58 m avant les toits, orteils arrondis au ras de l'eau, dôme en grandes plaques, galeries éclairées sous les arches, un grand érable au bout de chaque terrasse. Mêmes noms, même repère, mêmes matières : réimporter par-dessus la version 3.

**Version 3**, d'après la comparaison du fil des détails avec l'image validée :
- la ville couvre près de mille mètres, de l'encolure à la croupe, en terrasses ; elle est redessinée à l'échelle que l'œil distingue du quai (rien sous 4 m) et compte six fois moins de triangles ;
- six grandes horloges tournées vers le quai, que rien ne coupe, **sans aiguilles peintes** : la matière les trace à l'heure du jeu (voir plus bas) ;
- murs à arcades par-dessus le bord, entre les pattes ; grandes plaques inégales au bord de la carapace, écailles de trois tailles sur les pattes ;
- une seconde pose, **en plein pas** (`_Pas`), plus proche de l'image. Les textures, les noms, le repère et les matières ne changent pas : réimporter par-dessus suffit.

**Choisir la pose** : Carapace et Ville servent aux deux. Arrêt : `Peau`, `Plaques`, `Mousse`. Plein pas : `Peau_Pas`, `Plaques_Pas`, `Mousse_Pas`. Ne jamais poser les deux à la fois. Pour une image fixe du quai, je conseille le plein pas.

## Repère
Mètres. Tête vers +x, flanc gauche (celui que le quai voit) vers +y, z vers le haut. Origine sous le milieu du corps, **z 0 = niveau de la mer**. Semelles à −6 m, fond de la patte enfoui jusqu'à −16 m.
Dans Unreal, y change de signe. Un cap de 120° (sud-est) donne un lacet de +30° si x est l'est. Pont de la ville à 404 m, pointe la plus haute à @SOMMET@ m.

## Maillages
| Fichier | Triangles | Matière | Images |
|---|---|---|---|
| `SM_AEL_OST_Loin_Carapace.fbx` | @Carapace@ | `M_AEL_OST_Carapace` | `T_AEL_OST_Loin_Dos_*` |
| `SM_AEL_OST_Loin_Peau.fbx` | @Peau@ | `M_AEL_OST_Peau` | `T_AEL_OST_Loin_Corps_*` |
| `SM_AEL_OST_Loin_Plaques.fbx` | @Plaques@ | `M_AEL_OST_Peau` | `T_AEL_OST_Loin_Corps_*` |
| `SM_AEL_OST_Loin_Peau_Pas.fbx`, `_Plaques_Pas.fbx` | @Peau_Pas@, @Plaques_Pas@ | `M_AEL_OST_Peau` | `T_AEL_OST_Loin_Corps_*` |
| `SM_AEL_OST_Loin_Ville_Haute.fbx` | @Ville_Haute@ | `M_AEL_OST_Ville`, `M_AEL_OST_Fenetres` | `T_AEL_Loin_Ville_*` |
| `SM_AEL_OST_Loin_Ville_Basse.fbx` | @Ville_Basse@ | les mêmes | les mêmes |
| `SM_AEL_OST_Loin_Ville_Faubourgs.fbx` | @Ville_Faubourgs@ | les mêmes | les mêmes |
| `SM_AEL_OST_Loin_Mousse.fbx`, `_Mousse_Pas.fbx` | @Mousse@ chacun | `M_AEL_OST_Ville` | les mêmes |

Images de 2 048 : `BC` couleur (sRGB), `N` relief (convention DirectX, ne pas retourner le vert), `ORM` occlusion, rugosité, métal (linéaire). La ville a en plus `eclat` (linéaire, gris) : ce qui brille dans une vitre ou un cadran.

## Masques, couleur des sommets, à lire tels quels (sans conversion sRGB)
- **R** : 0 dans les creux, 0,5 au repos, 1 sur les arêtes usées. Sur la ville, il porte l'ombre des ruelles et des arcades.
- **V** : mousse. 1 sur toute la mousse pendante.
- **B** : mer et humidité, de 0 au sec à 1 au ras de l'eau.
- **A** : lumière propre. Fenêtres et cadrans de 0 (éteint) à 1 ; 1 sur la sève d'ambre de la carapace, 0,22 sur les yeux.

## Matières conseillées
- Corps : couleur, relief, ORM directs. Émission = couleur × A × 3 à 6 au crépuscule. Rugosité × 0,5 là où B dépasse 0,5.
- `M_AEL_OST_Ville` : couleur × (0,35 + 1,3 × R). Sans cela la montagne paraît plate.
- `M_AEL_OST_Fenetres` : émission = couleur × `eclat` × A × intensité. De jour 1 à 2, au crépuscule 8 à 15. Un tiers des fenêtres est déjà éteint.
- Vitres éteintes : elles ont leur case dans la planche, sombre et froide, sur `M_AEL_OST_Ville` ; rien à faire.
- **Aiguilles** : dans `M_AEL_OST_Fenetres`, un nœud Custom (sortie Float 1, entrées `UV` = TexCoord 0 et `Heure` de 0 à 24) avec le texte de `aiguilles.hlsl`. Couleur = lerp(couleur, (0,012 ; 0,009 ; 0,007), aiguille) ; émission = émission × (1 − aiguille). Il rend 0 partout hors des cadrans. Brancher `Heure` sur l'heure du jeu (Material Parameter Collection) ; à défaut, 8,33. Comparé en C++ aux aiguilles peintes de la planche à six heures différentes ; pas encore essayé dans Unreal.
- Mousse : un léger balancement par les sommets suffit, d'autant plus fort que R est grand (R monte de la racine à la pointe).

## Repères pour les effets (`ville.json`, clé `reperes`)
Positions en mètres, même repère : `cadran` (@CADRANS@, avec leur normale et leur rayon, pour une lumière) et `fumee` (16 bouches de cheminée bien réparties).

## Import
`importe_lointain.py` (dans ce dossier) importe tout avec Nanite et les normales du fichier, compare tailles, places et emplacements de matière aux manifestes `corps.json`, `corps_pas.json` et `ville.json`, et n'enregistre rien si quelque chose diffère : `py "C:/chemin/importe_lointain.py" "C:/chemin/ostrelle-lointaine"`. Écrit d'après la documentation, pas encore essayé dans l'éditeur.
Collision : aucune, volontairement. Ombre : à garder, elle dessine les pattes sur l'eau.
