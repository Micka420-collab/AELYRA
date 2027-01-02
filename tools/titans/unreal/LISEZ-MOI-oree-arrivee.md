# Le Titan d'Oréa pour la scène d'arrivée (version 2, légère)

Modèle original d'AELYRA, tiré du Titan du Pont coupé par programme (branche `claude/project-thread-n0m73q`, `tools/titans/oree/leger.py`). Aucune ressource tierce.
État : chaque FBX relu dans Blender et vu dans les caméras de la scène. **Jamais encore ouvert dans Unreal.** `vue-0-48.jpg` et `paupiere.jpg` sont des rendus Blender, pas des captures du jeu.
Version 2 : la tête refaite du Pont coupé (iris, sourcil, bec, mousse en chapelets). **Mêmes noms, même pivot, même axe, mêmes angles** : aucune clé d'animation à reprendre, remplacer les fichiers suffit.

## Repère
Celui du quai, en mètres : x est, y nord, z haut, planches à 78, **mer à 71,2**. Tout se pose à l'origine, sans rotation ni échelle (Unreal inverse y tout seul), sauf la paupière.
Tête à taille réelle, centre (−1447 ; 111 ; 250), museau au cap 236°.

## Maillages (145 237 triangles)
| Fichier | Triangles | Matière | Images |
|---|---|---|---|
| `SM_Oree_Arrivee_Tete` | 45 721 | `M_AEL_ORE_Peau` | `T_Oree_Arrivee_Tete_*` |
| `SM_Oree_Arrivee_Cou` | 21 876 | `M_AEL_ORE_Peau` | `T_Oree_Arrivee_Cou_*` |
| `SM_Oree_Arrivee_Yeux` | 5 000 | `M_AEL_ORE_Oeil` | `T_Oree_Arrivee_Oeil_*` |
| `SM_Oree_Arrivee_Paupiere` | 2 640 | `M_AEL_ORE_Peau` | `T_Oree_Arrivee_Paupiere_*` |
| `SM_Oree_Arrivee_MousseMenton` | 22 000 | `M_AEL_ORE_Mousse` | `T_Oree_Arrivee_Mousse_*` |
| `SM_Oree_Arrivee_MousseNuque` | 14 000 | `M_AEL_ORE_Mousse` | `T_Oree_Arrivee_Mousse_*` |
| `SM_Oree_Arrivee_Bord` | 34 000 | `M_AEL_ORE_Carapace` | `T_Oree_Arrivee_Bord_*` |

Sept pièces au lieu de cinq : le cou et la mousse de la nuque sont à part, pour ne charger que ce qu'un plan montre.
`Bord` est la carapace sous le quai, de x −297 à −21 ; c'est de ses joints que l'eau tombe quand Oréa pose le pied : onze points dans `arrivee.json` (`eau_qui_tombe`).

## La paupière
Son pivot est le centre de l'œil : la placer en (−1422,899 ; 36,362 ; 293,99) m. Elle monte du bas vers le haut. Ouverte 0°, fermée 38,1°.
Son bord suit l'ouverture sculptée : fermée, plus un pixel d'œil ne se voit depuis le quai ; ouverte, elle disparaît sous la peau sans la crever.
Dans Unreal, y est inversé, donc l'axe et l'angle aussi : `Rotator from Axis and Angle`, axe (−0,73171 ; 0,68162 ; 0), angle **−38,1 × fermeture**.
L'œil ne bouge pas. Pour un réveil lourd : 38° en 1,2 s, arrêt 0,3 s à mi-course, et un dernier frisson de 2°.

## Images et masques
`BC` couleur (sRGB) ; `N` relief, **DirectX, ne pas retourner le vert** ; `ORM` occlusion, rugosité, métal (linéaire) ; `E` ce qui brille dans l'iris. En 2048, l'œil et la paupière plus petits.
Couleur des sommets, à lire telle quelle : **R** exposition, **V** mousse, **B** lichen, **A** corne. Sur les deux mousses : **R** clarté, **B** 0 à l'attache et 1 à la pointe, **A** longueur de la mèche.
Les matières sont celles du Pont coupé (`../oree-pont-coupe/LISEZ-MOI.md`) : mousse à deux faces, réflexion du ciel à garder sur l'œil.

## Import
`py "C:/chemin/importe_lointain.py" "C:/chemin/oree-arrivee"` : relit les empreintes, importe, compare tailles et places au manifeste `arrivee.json`, n'enregistre rien si quelque chose diffère. Écrit d'après la documentation, pas encore essayé dans l'éditeur.
