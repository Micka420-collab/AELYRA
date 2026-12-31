# Oréa • Maison Sauge 03

La pièce mesure 9,648 × 7,628 m. Les 57 maillages forment 131 éléments placés, pour un total de 95 340 triangles dans le plan fourni. Le plafond de 100 000 s’applique à cet assemblage. Les accessoires du décor de présentation sont comptés séparément.

## Ouvrir la version livrée

- Dans l’archive privée, ouvrir Sauge_export/Maison-Sauge.blend pour les matériaux Blender et les instances liées.
- Sauge_export/Sauge-03.glb intègre la texture, les placements, les teintes et deux canaux UV. Cet aperçu emploie des matériaux simplifiés. Le relief procédural, les éclairages de la scène et le décor de présentation se trouvent dans le flux Blender.
- Dans Sauge_export/Maison-Sauge.html, basculer en vue intérieure et choisir une pièce dans la liste. Les commandes déplacent de 10 cm, tournent de 15°, changent la teinte ou masquent la sélection. Le battant entraîne sa poignée. Les meubles composés restent des pièces libres. Le plan JSON exporté peut comporter trois champs supplémentaires, la teinte, le masquage et l’ouverture de la porte. L’atelier local ne recharge pas le plan et n’écrit aucune sauvegarde de joueur. Ne jamais utiliser un plan client comme autorité serveur.

## Régénérer dans un répertoire vide hors du dépôt

Le fichier Matieres.png est fourni dans l’archive privée uniquement. Pour retrouver les matières, placer cette planche à côté de maison.py. Sans elle, le générateur fournit un modèle avec les matériaux de repli. La création du GLB nécessite la planche. Ne pas publier les sorties binaires.

Lancer chaque commande dans un processus distinct. La génération réinitialise la scène du processus et refuse de remplacer un dossier Sauge_export existant. Les scripts ont été testés sur Blender 4.3.2 et Node 24.

```powershell
$kit = "C:\chemin\vers\les\scripts"
blender -b -t 8 --python-exit-code 1 -P "$kit\maison.py"
Set-Location Sauge_export
blender -b -t 4 --python-exit-code 1 -P "$kit\controle.py"
blender -b Maison-Sauge.blend -t 2 --python-exit-code 1 -P "$kit\inventaire.py"
blender -b Maison-Sauge.blend -t 2 --python-exit-code 1 -P "$kit\controle_uv.py"
node "$kit\controle_atelier.cjs"
blender -b Maison-Sauge.blend -t 2 --python-exit-code 1 -P "$kit\apercu.py"
blender -b -t 2 --python-exit-code 1 -P "$kit\controle_glb.py"
blender -b Maison-Sauge.blend -t 8 --python-exit-code 1 -P "$kit\vue.py" -- 126 1540 Facade
blender -b Maison-Sauge.blend -t 8 --python-exit-code 1 -P "$kit\vue.py" -- 96 980 Seuil Salle
```

Le rendu remplace les PNG portant le nom des vues choisies. Pour un essai rapide, utiliser 8 640 Facade. Les valeurs sont le nombre maximal d’échantillons, la largeur en pixels et les vues.

## Intégration dans la copie Unreal

1. Vérifier les unités sur SM_Sauge_Dalle. Sa largeur est de 999,8 cm, débords compris. Le seuil sert d’origine au plan, +Y va vers le fond et Z est vertical. Convertir les axes avec le même repère pour les modules et leurs transformations.
2. Chaque ligne de layout.json est de la forme [modèle, x, y, z, angle Z en radians, groupe]. Les positions sont en mètres. Utiliser les pivots locaux des FBX et réutiliser le même maillage pour toutes les occurrences. Le nom de fichier commence par SM_Sauge_. Voir triangles.json et inventaire.json pour les dimensions, matériaux, tailles et empreintes.
3. Préserver les deux canaux UV. Le canal 0, Surface, est le dépliage unique. Le canal 1, Matiere, sert à la planche et comporte volontairement des recouvrements entre pièces. Ne pas réécrire ce canal lors de la génération des UV d’éclairage.
4. Importer la planche de couleur en sRGB. Pour les emplacements ci-dessous, échantillonner le canal 1 sans diviser de nouveau les coordonnées. Le placement dans chaque quadrant est déjà encodé. Multiplier la couleur par la teinte linéaire du matériau. Les coefficients sont dans la fonction surface de maison.py.

| Zone de la planche | Emplacements |
| --- | --- |
| Haut gauche, bois | Charpente, Cedre, Chene, Noyer, Patine |
| Haut droite, crépi | Enduit |
| Bas gauche, ardoise | Ardoise, Nuit, Canard |
| Bas droite, pierre | Calcaire, Granit |

5. Le verre, les sources lumineuses, le métal et les végétaux ont des matériaux distincts. Recréer le relief, les reflets, les variations de rugosité et la transparence dans Unreal. Comparer les résultats au seuil et en vue rasante avant de valider.

## Provenance et contrôles

Géométrie originale générée pour AELYRA. La planche privée de 1 254 × 1 254 pixels est une image générée le 31 décembre 2026 pour cet essai. Son empreinte SHA-256 est 2c1b2984dc732ae4c75761d7603094ba884fbdc310a579b05c827ae17a294a2d. Chaque quadrant mesure environ 627 pixels de côté. Les propriétés physiques sont simulées dans Blender et restent à valider avant production, tout comme les droits commerciaux. Aucun modèle de jeu tiers incorporé.

Le contrôle FBX vérifie la largeur de la dalle, le pivot de la porte, l’origine du conduit, le nombre et l’aire des triangles ainsi que les deux canaux UV. Aucun recouvrement détecté sur le canal 0 des 57 maillages Blender, avec une tolérance de 1e-7 unité UV. Le test Node vérifie les tableaux, le déplacement de la poignée, la rotation, l’ouverture, la fermeture, le masquage et l’annulation sans afficher WebGL. Le GLB a été réimporté dans une scène vide.

Le quai, les amarres, les voiles, le relief distant, l’eau, l’érable et les lumières sont générés uniquement pour les rendus de vue.py. Les flammes sont statiques. Les collisions, les LOD, la navigation, le rendu complet dans un navigateur et les performances en jeu restent à vérifier. Aucune carte ni règle de jeu modifiée.
