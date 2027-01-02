# Atelier des créatures

Fabrique les monstres et les boss d'AELYRA à partir de scripts : sculpture, dépliage, peinture, squelette, gestes, niveaux de détail et import dans Unreal 5.9. Premier modèle : le Crabe de quille (`keel_crab`). Fiches d'originalité, budgets et droits : [CREATURES.md](../../docs/production/CREATURES.md).

Les modèles, textures et animations ne sont pas dans ce dépôt public : la commande ci-dessous les refait à l'identique. Aucune carte graphique n'est nécessaire.

## Commandes

Mêmes paquets que l'[atelier des personnages](../personnages/README.md) : Python 3.13 et `tools/personnages/requirements.txt`. Depuis `tools/` :

```sh
python -m creatures.produire --bete keel_crab --age adult --sortie LIVRAISON
```

Environ trois minutes sur quatre cœurs, avec les réglages par défaut (image de 2048 pixels calculée en 4096). Un brouillon : `--taille 512 --sur 1 --rayons 8`. `--etapes peindre`, `exporter` ou `animer` refait une seule partie. Chaque fichier est relu et comparé avant d'être accepté, et un geste qui ne suit plus `design/data/creature_combat.json` n'est pas livré.

| Dans `LIVRAISON/` | Contenu |
|---|---|
| `Communs/` | grain, nacre et mousse : petites images partagées par toutes les bêtes |
| `CrabeDeQuille_Adult/T_*.png` | `BC` couleur et lueur, `N` relief, `ORM` ombre, rugosité, métal, `M` masque des livrées |
| `…/SK_*_LOD0` à `LOD3.fbx` | un maillage par niveau de détail |
| `…/A_*.fbx` | un geste par fichier, 60 images par seconde |
| `…/G_*.json` | points d'accroche, contacts, fenêtres de coupe, élans, lueur, trajectoires : ce que lisent les effets et le jeu |
| `…/rapport.json` | contrôles, budgets, empreintes, et ce qui manque encore |

Dans l'éditeur Unreal, hors partie :

```
py "CHEMIN/unreal/importe_creature.py" "CHEMIN/LIVRAISON"
```

Le script range tout sous `/Game/Aelyra/Creatures`, compare chaque point d'accroche à celui de l'atelier à l'instant du coup, et n'enregistre rien si un contrôle échoue.

## Ajouter une bête

1. Sa forme, ses recettes de pièces et son squelette : `crabe.py` montre le chemin.
2. Ses matières : une fonction par matière, rangée dans `MATIERES` sous le nom « montage_matière ».
3. Ses gestes : un par attaque, du nom de l'attaque dans les règles, le contact à l'instant exact de la règle.
4. Une ligne dans `betes.py`. La production, les contrôles et l'import n'en demandent pas plus.

## Les modules

| Étape | Modules |
|---|---|
| Formes | `sculpture` (volumes fondus), `depliage` (version légère et coutures), `reserve` (rien n'est recalculé deux fois), `montage` |
| Peinture | `cuisson`, `teinte` (livrées), `trames` (relief fin et apparences rares) |
| Mouvement | `mouvement`, `chute`, `arthropode` |
| Règles du jeu | `regles` (lit les tables et refuse un geste faux), `prises` (points d'accroche), `betes` (registre) |
| Fichiers | `produire`, `lointain` (niveaux de détail), `animations`, `unreal/importe_creature` |
| Images et vidéo d'étude | `images`, `decor`, `film` ; chaque image porte « rendu Blender, pas une capture du jeu » |

## Essais

Depuis la racine du dépôt, avec `PYTHONPATH=tools` :

```sh
python -m unittest discover -s tools/creatures/tests
```

| Fichier | Ce qu'il prouve |
|---|---|
| `test_sculpture`, `test_chaine` | formes fermées, dépliage, réserve abîmée refaite, mouvement, chute, montage |
| `test_gestes` | les sept gestes du crabe suivent les règles : durée, contact, portée, aucune patte qui glisse, lueur avant le coup |
| `test_cuisson` | mêmes images que l'atelier des personnages, au bit près ; le masque des livrées suit la peinture |
| `test_production` | toute la chaîne sur une petite bête, et toute matière d'une recette a son peintre |
| `test_lointain`, `test_film` | niveaux de détail ; le film comparé à un vrai calcul de lumière |
| `test_import_creature` | le script d'import sur un faux éditeur ; il reste à lancer dans le vrai |
