# Le Titan d'Oréa vu du Pont coupé

Sculpture par programme : la tête, la gorge, le cou, l'épaule nord, la patte sud, le rebord de la carapace, quatre grandes dalles nues, les yeux, la mousse, et ce qui vit dessus. Aucune ressource tierce.

`tete.py` part des scripts du fil « Faire évoluer Oréa dans Unreal » (`primordial-essai-B.py`, `primordial.py`), qui ont posé l'anatomie de la tête du quai ; le cou, la gorge, le relevé des plis, la sculpture fine, les matières et tout le corps sont de ce fil-ci.

## Refaire tout (environ dix minutes sur quatre cœurs, 6 Go de mémoire)

Il faut Python 3.13 avec `bpy==5.2.6`, numpy, scipy, numba, scikit-image, pillow, meshoptimizer et xatlas, et les volumes de la carte (`AELYRA_CARTE_TITAN`, par défaut `/mnt/project-files/monde/pont-coupe/titan`). Le travail va dans `build/titans/oree` (`AELYRA_OREE` pour un autre dossier).

```
export NUMBA_NUM_THREADS=4 AELYRA_FILS=4        # la même valeur pour les deux
python -m tools.titans.oree.construire          # ébauche : elle sert à découper le corps autour du cou
python -m tools.titans.oree.construire fin      # la tête et le cou en pleine finesse
python -m tools.titans.oree.cuire               # leurs deux planches 4K
python -m tools.titans.oree.oeil
python -m tools.titans.oree.corps fin           # épaule, lèvre, patte
python -m tools.titans.oree.corps ecus fin      # les quatre dalles nues
python -m tools.titans.oree.habiller alleger
python -m tools.titans.oree.habiller Epaule Levre PatteSud Ecus
python -m tools.titans.oree.ajuster             # écarte la peau des chutes, dégage les sentiers, épouse le sol de la carte
python -m tools.titans.oree.mousse
python -m tools.titans.oree.vie                 # arbres, balanes, nids, oiseaux, filets d'eau
python -m tools.titans.oree.de_pres             # les quatre matières vues de tout près
python -m tools.titans.oree.verifier            # 20 cm sous les pieds, 14 m autour des chutes
python -m tools.titans.oree.livrer DOSSIER      # FBX, images, manifeste et notice pour Unreal
python -m tools.titans.oree.leger DOSSIER       # la version de 145 000 triangles pour la scène d'arrivée, paupière mobile
python -m tools.titans.oree.rendre SORTIE large 16 cote …   # image de contrôle : un rendu Blender, pas une capture du jeu
```

## Ce que la carte fixe, et qu'on ne change pas seul

- L'axe du cou, les volumes de l'épaule, de la patte et de la paupière, la ligne du rebord, les quatre dalles : `cou.json` et `champ-de-distance.npz`.
- Là où l'on marche, la peau reste à moins de 20 cm du sol de la carte.
- 14 m libres de chaque côté des trois départs de cascade.

Deux volumes ajoutés ici, où personne ne marche : le flanc dans l'ombre sous le rebord, et la peau plissée qui le relie à la carapace (`socle.FLANC`, `socle.sous_levre`).

## Pièges

- `ajuster` part des pièces telles que `habiller` les laisse. Le lancer deux fois de suite creuse deux fois.
- `mousse` et `vie` lisent le corps déjà ajusté : les relancer après `ajuster`, sinon des touffes flottent.
- Numba garde les fonctions d'un module en cache sans suivre celles qu'elles appellent dans un autre : après un changement dans `tete.py`, effacer les `__pycache__`.
- Deux triangles sur les mêmes trois points : les importateurs FBX en jettent un, au hasard. `livrer.sans_doubles` les retire avant l'écriture ; relire chaque FBX (`tools/titans/unreal/relire_lointain.py`).
