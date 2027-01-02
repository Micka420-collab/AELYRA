# Ostrelle lointaine et sa ville, arrêtées au large du quai (version 2)

Modèle original d'AELYRA, sculpté et bâti par programme (branche `claude/project-thread-n0m73q` : `tools/titans/corps/lointain.py`, `tools/titans/ville/loin_exporter.py`). Aucune ressource tierce.
État : chaque FBX relu dans Blender, tailles, matières et masques exacts. **Jamais encore ouvert dans Unreal.**

**Version 2** : le corps remplace celui du 2 janvier, 0 h 25. Ventre 70 m plus bas, pattes en piliers couvertes d'écailles, carapace bombée au bord épais, cornes couchées. La ville et la mousse pendante sont nouvelles. Repère, pose, noms et matières du corps n'ont pas changé : réimporter par-dessus suffit.

## Repère
Mètres. Tête vers +x, flanc gauche (celui que le quai voit) vers +y, z vers le haut. Origine sous le milieu du corps, **z 0 = niveau de la mer**. Semelles à −6 m, fond de la patte enfoui jusqu'à −16 m.
Dans Unreal, y change de signe. Un cap de 120° (sud-est) donne un lacet de +30° si x est l'est. Pont de la ville à 404 m, flèche la plus haute à 774 m.

## Maillages
| Fichier | Triangles | Matière | Images |
|---|---|---|---|
| `SM_AEL_OST_Loin_Carapace.fbx` | @Carapace@ | `M_AEL_OST_Carapace` | `T_AEL_OST_Loin_Dos_*` |
| `SM_AEL_OST_Loin_Peau.fbx` | @Peau@ | `M_AEL_OST_Peau` | `T_AEL_OST_Loin_Corps_*` |
| `SM_AEL_OST_Loin_Plaques.fbx` | @Plaques@ | `M_AEL_OST_Peau` | `T_AEL_OST_Loin_Corps_*` |
| `SM_AEL_OST_Loin_Ville_Haute.fbx` | @Ville_Haute@ | `M_AEL_OST_Ville`, `M_AEL_OST_Fenetres` | `T_AEL_Loin_Ville_*` |
| `SM_AEL_OST_Loin_Ville_Basse.fbx` | @Ville_Basse@ | les mêmes | les mêmes |
| `SM_AEL_OST_Loin_Ville_Faubourgs.fbx` | @Ville_Faubourgs@ | les mêmes | les mêmes |
| `SM_AEL_OST_Loin_Mousse.fbx` | @Mousse@ | `M_AEL_OST_Ville` | les mêmes |

Images de 2 048 : `BC` couleur (sRVB), `N` relief (convention DirectX, ne pas retourner le vert), `ORM` occlusion, rugosité, métal (linéaire). La ville a en plus `eclat` (linéaire, gris) : ce qui brille dans une vitre ou un cadran.

## Masques, couleur des sommets, à lire tels quels (sans conversion sRVB)
- **R** : 0 dans les creux, 0,5 au repos, 1 sur les arêtes usées. Sur la ville, il porte l'ombre des ruelles et des arcades.
- **V** : mousse. 1 sur toute la mousse pendante.
- **B** : mer et humidité, de 0 au sec à 1 au ras de l'eau.
- **A** : lumière propre. Fenêtres et cadrans de 0 (éteint) à 1 ; 1 sur la sève d'ambre de la carapace, 0,22 sur les yeux.

## Matières conseillées
- Corps : couleur, relief, ORM directs. Émission = couleur × A × 3 à 6 au crépuscule. Rugosité × 0,5 là où B dépasse 0,5.
- `M_AEL_OST_Ville` : couleur × (0,35 + 1,3 × R). Sans cela la montagne paraît plate.
- `M_AEL_OST_Fenetres` : émission = couleur × `eclat` × A × intensité. De jour 1 à 2, au crépuscule 8 à 15. Un tiers des fenêtres est déjà éteint.
- Mousse : un léger balancement par les sommets suffit, d'autant plus fort que R est grand (R monte de la racine à la pointe).

## Repères pour les effets (`ville.json`, clé `reperes`)
Positions en mètres, même repère : `cadran` (34, avec leur normale et leur rayon, pour une lumière), `fumee` (bouches de cheminée, en prendre une sur six), `lanterne` (44 tours de guet).

## Import
`importe_lointain.py` (dans ce dossier) importe tout avec Nanite et les normales du fichier, compare tailles, places et emplacements de matière aux manifestes `corps.json` et `ville.json`, et n'enregistre rien si quelque chose diffère : `py "C:/chemin/importe_lointain.py" "C:/chemin/ostrelle-lointaine"`. Écrit d'après la documentation, pas encore essayé dans l'éditeur.
Collision : aucune, volontairement. Ombre : à garder, elle dessine les pattes sur l'eau.
