# Oréa • Maison Sauge 04

La pièce mesure 9,648 × 7,628 m. Les 67 maillages forment 146 éléments placés, pour un total de 98 508 triangles dans le plan fourni. Le plafond de 100 000 s’applique à cet assemblage. Les accessoires du décor de présentation sont comptés séparément.

## Ajouts de la version 04

- Deux compositions de jardinières, lierre retombant, plantes grimpantes, lavandes, fougères et églantines. Les feuillages combinent des surfaces courbées et masquées avec des tiges et des brins en volume. Ils restent fins en vue rasante.
- Pots de grès et de terre cuite, panier tressé et récolte, filet de caisse, aussière à trois torons, théière et tasses. Chaque accessoire peut être remplacé. Les pots et leur contenu sont indépendants.
- Dix points lumineux locaux dans le fichier Blender et le GLB. Les curseurs Jour / Soir et Feux modifient uniquement le rendu de l’atelier. L’atelier recalcule les positions à partir des lanternes, bougies et braises visibles, dans la limite de douze sources. Son éclairage est simplifié et sans ombres portées.

## Ouvrir la version livrée

- Dans l’archive privée, ouvrir Sauge_export/Maison-Sauge.blend pour les matériaux Blender et les instances liées.
- Sauge_export/Sauge-04.glb intègre deux textures, les placements, les teintes et deux canaux UV. Cet aperçu emploie des matériaux simplifiés. Le relief procédural, le ciel, le soleil et les éclairages de présentation et le décor de présentation se trouvent dans le flux Blender.
- Dans Sauge_export/Maison-Sauge.html, basculer en vue intérieure et choisir une pièce dans la liste. Les commandes déplacent de 10 cm, tournent de 15°, changent la teinte ou masquent la sélection. Le battant entraîne sa poignée. Les meubles composés restent des pièces libres. Le plan JSON exporté peut comporter trois champs supplémentaires, la teinte, le masquage et l’ouverture de la porte. L’atelier local ne recharge pas le plan et n’écrit aucune sauvegarde de joueur. Ne jamais utiliser un plan client comme autorité serveur.

## Régénérer dans un répertoire vide hors du dépôt

Les fichiers Matieres.png et Botanique.png sont fournis dans l’archive privée uniquement. Placer les deux à côté de maison.py. Sans ces planches, le générateur utilise des matériaux et des feuilles de repli. La création du GLB nécessite les deux planches. Ne pas publier les sorties binaires.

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
blender -b Maison-Sauge.blend -t 8 --python-exit-code 1 -P "$kit\vue.py" -- 128 1560 Facade
blender -b Maison-Sauge.blend -t 8 --python-exit-code 1 -P "$kit\vue.py" -- 112 1120 Jardin
blender -b Maison-Sauge.blend -t 8 --python-exit-code 1 -P "$kit\vue.py" -- 96 980 Salle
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

5. Pour Botanique, utiliser Botanique.png en sRGB sur le canal 1. Activer le rendu double face et le mode Masked. Brancher le canal alpha sur Opacity Mask et régler le seuil à 0,38. Vérifier les silhouettes à distance et le coût de la transparence sur le matériel cible.
6. Les dix sources de lumieres.json donnent la position en mètres, la couleur linéaire et le rayon en mètres. Recréer ces points dans le repère du plan en convertissant les distances en centimètres. La puissance Blender et les intensités artistiques KHR_lights_punctual du GLB nécessitent un réglage d’exposition dans le moteur. Éviter les doublons en choisissant une seule source de données. Le fichier de lumières correspond au placement initial. Si une lampe est déplacée, réattacher la lumière à son support.
7. Le verre, les sources lumineuses, le métal et les végétaux ont des matériaux distincts. Recréer le relief, les reflets, les variations de rugosité et la transparence dans Unreal. Comparer les résultats au seuil et en vue rasante avant de valider.

## Provenance et contrôles

Géométrie originale générée pour AELYRA. Deux planches privées de 1 254 × 1 254 pixels générées le 31 décembre 2026 pour cet essai.

| Fichier | SHA-256 |
| --- | --- |
| Matieres.png | 2c1b2984dc732ae4c75761d7603094ba884fbdc310a579b05c827ae17a294a2d |
| Botanique.png | 8af96e6542798793a4cde182b74b79588cd07e8186c08c62beadb6ec59ce04a1 |

Chaque quadrant mesure environ 627 pixels de côté. Les propriétés physiques sont simulées dans Blender et restent à valider avant production, tout comme les droits commerciaux. Aucun modèle de jeu tiers incorporé.

Le contrôle FBX vérifie la largeur de la dalle, le pivot de la porte, l’origine du conduit, le nombre et l’aire des triangles ainsi que les deux canaux UV. Aucun recouvrement détecté sur le canal 0 des 67 maillages Blender, avec une tolérance de 1e-7 unité UV. Le test Node vérifie la position et le masquage des sources lumineuses, les tableaux, le déplacement de la poignée, la rotation, l’ouverture, la fermeture, le masquage et l’annulation sans afficher WebGL. Le GLB a été réimporté dans une scène vide.

Le quai, les amarres, les voiles, le relief distant, l’eau, l’érable et les éclairages complémentaires sont générés uniquement pour les rendus de vue.py. Les flammes sont statiques. Les collisions, les LOD, la navigation, le rendu complet dans un navigateur et les performances en jeu restent à vérifier. Aucune carte ni règle de jeu modifiée.
