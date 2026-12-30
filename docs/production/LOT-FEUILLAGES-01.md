# Lots de feuillages et de façades, 01

Préparés le 30 décembre 2026 d'après les priorités du fil Unreal et l'image du README. Les fichiers lourds restent sur le poste de développement.

**État : contrôlé hors du jeu. Rien n'est encore essayé dans Unreal et aucune mesure de cadence n'existe pour ces lots.**

## Feuillages

Les feuilles viennent de planches numérisées ambientCG (CC0). L'outil compose quatre brins par espèce dans Blender, en tire une planche 2K, puis construit les maillages en cartes croisées.

| Nom | Source | Maillages | Triangles |
|---|---|---|---|
| ErableRouge | LeafSet027 | 4 rameaux de 65 à 120 cm | 180 au plus |
| Hetre | LeafSet024 | 4 rameaux de 65 à 120 cm | 180 au plus |
| Lierre | LeafSet029 | lianes de 1, 3 et 8 m | 192 au plus |

- Cartes : Couleur avec opacité, Normale DirectX, ORM, Translucidité (pour Subsurface Color du modèle Two Sided Foliage).
- Rameaux : pivot à la base de la tige, tige vers +X, Z vers le haut. Lianes : pivot au point d'accroche, vers le bas.
- Deux niveaux allégés par maillage.
- Normales orientées depuis le centre du rameau : la masse prend la lumière comme un volume.
- Conserver la couverture alpha des mipmaps (0,33), sinon le feuillage s'éclaircit au loin.

## Façades, 2K raccordables

| Nom | Source Poly Haven (CC0) | Carreau |
|---|---|---|
| Enduit | worn_mossy_plasterwall | 1,8 m |
| Moellon | stone_wall_04 | 1,7 m |
| MoellonMousse | stone_wall_04, brown_mud_leaves_01 | 1,7 m, même dessin que Moellon |

## Refaire et contrôler

`BLENDER` désigne `blender --background --factory-startup --python-exit-code 1 --python`, depuis `tools/asset_library`.

```sh
python lot_feuillages.py sources lots/feuillages-01.json DOSSIER
BLENDER lot_feuillages_blender.py -- cuire lots/feuillages-01.json DOSSIER
python lot_feuillages.py finir lots/feuillages-01.json DOSSIER
BLENDER lot_feuillages_blender.py -- rameaux lots/feuillages-01.json DOSSIER
python lot_modeles.py manifeste lots/feuillages-01.json DOSSIER
python lot_modeles.py controler lots/feuillages-01.json DOSSIER
python lot_textures.py preparer lots/facades-01.json DOSSIER_FACADES
python lot_textures.py controler lots/facades-01.json DOSSIER_FACADES
```

Résultats du 30 décembre 2026 sur le poste : 33 maillages conformes, 3 textures conformes. Les archives ambientCG sont épinglées par taille et SHA-256.

## Limites

- Le rouge des érables est une teinte appliquée à des feuilles d'automne vertes, jaunes et rousses.
- L'écorce des tiges est un motif calculé, suffisant à cette épaisseur seulement.
- La mousse pendante demandée n'est pas faite : le lot ne contient que du lierre.
- Les niveaux allégés du lierre n'ont plus de tige.
