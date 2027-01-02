# Atelier des objets

Dessine les objets que les joueurs portent, consomment ou utilisent, à partir de scripts : une sculpture très détaillée, son icône, puis un modèle léger avec ses textures, prêt pour Unreal. La charte, les budgets et les droits sont dans [OBJETS.md](../../docs/production/OBJETS.md).

Aucun modèle ni aucune image produite n'est dans ce dépôt public.

## Ce qu'il faut

Python 3.13 et les paquets de `requirements.txt` : `pip install --require-hashes -r requirements.txt`. Le module Blender pèse 430 Mo. Aucune carte graphique n'est nécessaire ; quatre cœurs suffisent.

## Commandes

Depuis la racine du dépôt :

```sh
python -m tools.objets.images liste
python -m tools.objets.images icones  --ids iron_suture,rib_bread --taille 512 --sortie icones
python -m tools.objets.images modeles --ids iron_suture --sortie modeles
```

Une icône demande de 20 à 60 secondes, un modèle une à deux minutes. `--part 0/3` ne traite qu'un objet sur trois, pour lancer trois fenêtres.

`modeles` écrit un dossier par objet :

| Fichier | Contenu |
|---|---|
| `SM_Objet_<id>.fbx` | Le modèle, en centimètres, Z en haut, avant vers +X. Chaque pièce qui bouge a son propre fichier |
| `T_Objet_<id>_BC.png` | Couleur (sRGB) ; l'alpha porte la lumière : émission = couleur × alpha² × 2 |
| `T_Objet_<id>_ORM.png` | Occlusion, rugosité, métal (linéaire) |
| `T_Objet_<id>_N.png` | Relief, sens DirectX |
| `T_Objet_<id>_Couture.png` | Armes seulement : où passe la couture des trempes (linéaire) |
| `<id>.json` | Taille, centre, triangles, repères de l'arme, mouvement des pièces, empreintes des fichiers |

Une arme a son origine au centre de la prise, +Z vers la pointe et +X vers le tranchant. Un objet posé a son origine au sol.

Dans `<id>.json`, chaque pièce qui bouge porte son `mouvement` : un `centre`, un `axe`, une durée `tour_s` en secondes et un `genre`. Les mêmes points sont donnés pour Unreal (`centre_unreal`, `axe_unreal`), où le même angle fait le même geste.

| `genre` | Ce que fait la pièce |
|---|---|
| `tourne` | Un tour complet autour de l'axe |
| `balance` | Pend et oscille autour de l'axe, entre `angle_min` et `angle_max` en degrés. Au-delà, elle traverserait l'objet |
| `flotte` | Monte et descend doucement, sans tourner |
| `bat` | S'écarte puis revient, comme un cœur |
| `flamme`, `suit`, `frappe` | Vacille ; suit l'anneau ; frappe une fois par tour |
| `corde` | Corde d'arc : tous les points avancent ensemble, sauf les deux bouts |

## Ajouter un objet

Une fonction dans le module de sa famille, sous l'identifiant des données du jeu :

```python
@recette("heal_draught", 11.0, az=24, el=14)
def heal_draught(o):
    """Ce que l'objet raconte."""
    o.ajoute("fiole", maillage, ("verre_soin", M.verre, dict(teinte=(0.9, 0.96, 0.9))), vif=40)
```

La même fonction sert à la sculpture (`F.fin()` vrai) et au modèle léger. Les pièces gardent leur nom d'un niveau à l'autre, sauf les détails réservés à la sculpture : ils sont cuits dans la pièce la plus proche. Une pièce faite pour flotter le dit avec `flotte=True` ; toutes les autres doivent toucher quelque chose.

## Essais

```sh
python -m unittest discover -t . -s tools/objets/tests
```

Deux minutes sur un cœur. Ils ne font aucune image et ne disent rien du rendu dans Unreal.

## Les modules

| Étape | Modules de `atelier` |
|---|---|
| Formes | `formes` (surfaces, tubes, cordes), `plaque` (tôles et lames), `sculpte` (volumes), `tissu`, `motifs`, `bruits` |
| Matières | `noeuds` (petit langage), `matieres`, `vivres`, `dessin` (encre et papier) |
| Image | `scene`, `icone`, `planche`, `apercu` (revoit un modèle livré) |
| Modèle | `atlas` (dépliage), `cuisson`, `couture`, `controle`, `export` |

Les recettes sont dans `recettes`, une famille par fichier.
