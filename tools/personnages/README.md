# Atelier des personnages

Fabrique des personnages importables dans Unreal à partir de scripts : forme, dépliage, peinture, poids du squelette et niveaux de détail. Premier modèle : le garde de cendre (`ash_guard`). La fiche d'originalité, les droits et le choix de la voie sont dans [PERSONNAGES.md](../../docs/production/PERSONNAGES.md).

Aucun modèle, aucune texture et aucun squelette ne sont dans ce dépôt public. Les FBX produits contiennent le squelette de Manny, qui appartient à Epic : ils restent dans le dossier privé du projet.

## Ce qu'il faut

| Élément | Où le trouver |
|---|---|
| Python 3.13 et les paquets de `requirements.txt` | `pip install --require-hashes -r requirements.txt` ; le module Blender pèse 430 Mo |
| Corps humain libre de droits (CC0) | dossier `anny/data/mpfb2` du paquet PyPI `anny` 0.6.2, sans l'installer : `pip download anny==0.6.2 --no-deps`, puis ouvrir l'archive |
| Relevé du squelette | JSON tiré de l'éditeur Unreal, privé. Clés : `maillage`, et `os`, une liste de `nom`, `parent`, `global` (`loc` en centimètres, `quat_xyzw`, `scale` à 1) |

Aucune carte graphique n'est nécessaire.

## Commandes

Depuis `tools/` :

```sh
python -m personnages.produire --base CHEMIN/mpfb2 --squelette SK_GardeCendre.json --sortie SORTIE --cache CACHE
python -m personnages.images --modele SORTIE --squelette SK_GardeCendre.json --scene trio --sortie trio.jpg
```

`produire` écrit les textures, un FBX par niveau de détail et `rapport.json` : mesures, repères de l'arme et empreintes. Un brouillon (`--taille 256 --sur 1 --rayons 8`) prend moins de deux minutes sur quatre cœurs. `images` inscrit « rendu Blender, pas une capture du jeu » dans chaque image.

Dans l'éditeur Unreal, hors partie :

```
py "CHEMIN/unreal/importe_garde.py" "CHEMIN/SORTIE"
```

Le script vérifie les empreintes, crée tout sous `/Game/Orea/Personnages/Gardes`, contrôle le résultat, puis enregistre. Si un contrôle échoue, il n'enregistre rien. Il demande le squelette de `/Game/Orea/Acteurs/SK_GardeCendre`.

## Essais

Depuis la racine du dépôt :

```sh
python -m unittest discover -s tools/personnages/tests
```

| Fichier | Ce qu'il prouve | Dépendances |
|---|---|---|
| `test_import_unreal.py` | Le script d'import, sur un faux éditeur limité aux noms documentés par Epic | aucune |
| `test_outils.py` | Contours, étoffe, poids, poses, niveaux de détail, rangement des îlots, empreintes | numpy, scipy, numba, OpenCV, meshoptimizer |
| `test_fbx.py` | Un FBX écrit puis relu rend le même modèle ; un os décalé de 0,1 mm ou tourné de 0,1° est refusé | bpy |

Les essais utilisent un squelette inventé, jamais celui d'Epic.

## Les modules

| Étape | Modules |
|---|---|
| Corps et squelette | `base_humaine`, `corps`, `squelette` |
| Formes | `maillage`, `surfaces`, `pieces`, `organiques`, `reliefs`, `drape`, `etoffes`, `bruits` |
| Le garde | `garde`, `garde_armure`, `garde_casque`, `garde_corps`, `garde_etoffes`, `garde_objets` |
| Peinture | `matieres`, `cuisson`, `rangement`, `rayons` |
| Mouvement et fichiers | `poids`, `poses`, `niveaux`, `assemblage`, `fichier`, `empreintes` |
| Commandes | `produire`, `images`, `rendu`, `apercu` (aperçu en deux secondes, sans Blender), `unreal/importe_garde.py` |

Repère de travail : centimètres, Z en haut, personnage tourné vers −Y. Unreal inverse seulement Y.
