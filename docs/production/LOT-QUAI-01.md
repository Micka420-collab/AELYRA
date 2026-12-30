# Lot de décors du quai d'Oréa, 01

Préparé le 30 décembre 2026. Direction : l'image du README. Les fichiers lourds restent sur le poste de développement, hors du dépôt.

**État : contrôlé hors du jeu. Rien n'est encore essayé dans Unreal et aucune mesure de cadence n'existe pour ce lot.**

## Textures raccordables

| Nom | Source Poly Haven (CC0) | Taille | Carreau |
|---|---|---|---|
| Planches | weathered_brown_planks | 4K | 1,8 m |
| PlanchesMousse | weathered_brown_planks, moss_wood | 4K | 1,8 m |
| Dalles | rock_tile_floor | 4K | 1,96 m |
| DallesMousse | rock_tile_floor, brown_mud_leaves_01 | 4K | 1,96 m |
| Falaise | marble_cliff_05 | 4K | 20 m |
| TerreMousse | brown_mud_leaves_01 | 2K | 1,3 m |
| Neige | snow_02 | 2K | 2 m |
| EcorceErable | trident_maple_bark | 2K | 1,8 m |
| EcorceResineux | pine_bark | 2K | 2 m |
| Ardoise | grey_roof_tiles_02 | 2K | 1,5 m |
| Toile | rough_linen | 2K | 0,27 m |

Les versions moussues gardent le dessin de la version sèche : le mélange se fait sans décalage.

## Modèles, textures en 2K

| Nom | Source Poly Haven (CC0) | Contenu | Triangles |
|---|---|---|---|
| Tonneau | wooden_barrels_01 | 2 tonneaux, 17 débris séparés | 11 278 au plus |
| Coffre | wooden_crate_01 | 1 | 6 576 |
| Panier | wicker_basket_01 | 1 | 22 276 |
| Lanterne | wooden_lantern_01 | 1, vitre translucide à part | 8 321 |
| Rocher | rock_moss_set_02 | 7 | 9 826 au plus |
| Fougere | fern_02 | 4 | 2 384 au plus |
| Herbe | grass_medium_01 | 8 touffes | 6 422 au plus |
| Gazania | flower_gazania | 5 | 3 004 au plus |
| Pervenche | periwinkle_plant | 5 | 6 000 au plus |
| Rameau | shrub_04 | 4 rameaux de 15 à 22 cm | 5 000 au plus |
| Pousse | shrub_sorrel_01 | 5 | 990 au plus |

Les objets solides ont une collision convexe UCX. Les plantes ont trois niveaux de détail : chaque niveau garde au moins 65 % de la surface de feuillage et 80 % de la hauteur, sinon la préparation s'arrête.

## Refaire et contrôler

Python 3.11 ou supérieur avec Pillow, puis Blender 5.2.

```sh
python tools/asset_library/lot_textures.py preparer tools/asset_library/lots/quai-01.json DOSSIER
python tools/asset_library/lot_textures.py controler tools/asset_library/lots/quai-01.json DOSSIER
python tools/asset_library/lot_modeles.py sources tools/asset_library/lots/quai-01-modeles.json DOSSIER
blender --background --factory-startup --python-exit-code 1 --python tools/asset_library/lot_modeles_blender.py -- tools/asset_library/lots/quai-01-modeles.json DOSSIER
python tools/asset_library/lot_modeles.py manifeste tools/asset_library/lots/quai-01-modeles.json DOSSIER
python tools/asset_library/lot_modeles.py controler tools/asset_library/lots/quai-01-modeles.json DOSSIER
```

`textures.json` et `modeles.json` gardent la provenance, les réglages d'import et l'empreinte SHA-256 de chaque fichier. Le contrôle refuse un fichier absent, modifié ou non déclaré.

Résultats du 30 décembre 2026 sur le poste : 11 textures conformes, 122 maillages conformes.

## Limites

- Les textures du lot et la collision pleine du coffre et du panier sont à juger dans le jeu.
- Les niveaux les plus éloignés de l'herbe et des pousses sont grossiers de près.
- Le relief conseillé des textures est une estimation.
- Il manque encore les cordages, les filets, les bornes d'amarrage et les décalcomanies. Rameaux, lianes, enduit et moellon : [LOT-FEUILLAGES-01.md](LOT-FEUILLAGES-01.md).
