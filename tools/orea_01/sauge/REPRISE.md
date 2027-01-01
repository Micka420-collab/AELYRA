# Oréa • Maison Sauge 05

La pièce mesure 9,648 × 7,628 m. Les 70 maillages forment 150 éléments placés, pour un total de 99 592 triangles dans le plan fourni. Le plafond de 100 000 s’applique à cet assemblage. Les accessoires du décor de présentation sont comptés séparément.

## Placer la maison dans une scène de test

Le Blueprint `/Game/Orea/Astra/Sauge05/BP_MaisonSauge05` est enregistré dans la copie AelyraOrea-Astra. Déposer cet acteur dans une scène de test autorisée. Pour une autre copie, migrer le Blueprint avec ses dépendances et conserver les chemins d’origine. Les 70 maillages, 25 matériaux et trois textures doivent suivre le Blueprint. Le relevé privé empreintes-unreal.json identifie les 99 fichiers du projet de travail. L’archive contient les sources pour les reconstruire. Les .uasset restent sur le PC.

L’origine se situe au centre du seuil. Sur un ponton horizontal, placer l’origine 49 cm au-dessus des planches. La façade regarde vers +Y dans la copie vérifiée. Le plan Blender utilise +Y vers le fond. Le script détecte le changement de signe à l’import et inverse les rotations autour de Z. Les pièces portent une étiquette Sauge, leur index et leur nom. La porte et la poignée sont des composants distincts. Leur liaison interactive reste propre à l’atelier HTML.

L’acteur est un assemblage de présentation sans collisions. Ses dix lumières sont mobiles et sans ombres projetées. Tester leur coût et l’exposition dans la scène cible avant toute duplication à l’échelle du quartier. Aucun niveau n’est enregistré par les scripts.

## Ajouts de la version 05

- L’érable est indépendant du demi-fût. Deux touffes retombantes, des graminées et des marguerites complètent les jardinières. Les anses de lanterne ont deux attaches et les caisses des renforts rivetés.
- Le ponton du rendu reçoit maintenant une couche de vernis irrégulière pour le bois humide. Le relief de la façade varie avec la matière. Les rendus sont calculés dans Blender Cycles.
- Les groupes de lissage sont exportés avec les FBX pour Unreal. Le nombre de triangles est mesuré sans le décor de présentation. Les matériaux fins peuvent avoir un coût supplémentaire à cause des pixels masqués et des couches superposées.


- Deux compositions de jardinières, lierre retombant, plantes grimpantes, lavandes, fougères et églantines. Les feuillages combinent des surfaces courbées et masquées avec des tiges et des brins en volume. Ils restent fins en vue rasante.
- Pots de grès et de terre cuite, panier tressé et récolte, filet de caisse, aussière à trois torons, théière et tasses. Chaque accessoire peut être remplacé. Les pots et leur contenu sont indépendants.
- Dix points lumineux locaux dans le fichier Blender et le GLB. Les curseurs Jour / Soir et Feux modifient uniquement le rendu de l’atelier. L’atelier recalcule les positions à partir des lanternes, bougies et braises visibles, dans la limite de douze sources. Son éclairage est simplifié et sans ombres portées.

## Ouvrir la version livrée

- Dans l’archive privée, ouvrir Sauge_export/Maison-Sauge.blend pour les matériaux Blender et les instances liées.
- Sauge_export/Sauge-05.glb intègre trois textures, les placements, les teintes et deux canaux UV. Cet aperçu emploie des matériaux simplifiés. Blender ajoute le relief procédural. Le script vue.py crée le ciel, le soleil, les éclairages complémentaires et le décor de présentation.
- Dans Sauge_export/Maison-Sauge.html, basculer en vue intérieure et choisir une pièce dans la liste. Les commandes déplacent de 10 cm, tournent de 15°, changent la teinte ou masquent la sélection. Le battant entraîne sa poignée. Les meubles composés restent des pièces libres. Le plan JSON exporté peut comporter trois champs supplémentaires, la teinte, le masquage et l’ouverture de la porte. L’atelier local ne recharge pas le plan et n’écrit aucune sauvegarde de joueur. Ne jamais utiliser un plan client comme autorité serveur.

## Régénérer dans un répertoire vide hors du dépôt

Les fichiers Matieres.png, Botanique.png et Rivage.png sont fournis dans l’archive privée uniquement. Placer les trois PNG à côté de maison.py. Sans ces planches, le générateur utilise des matériaux et des feuilles de repli. La création du GLB nécessite les trois planches. Ne pas publier les sorties binaires.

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
blender -b Maison-Sauge.blend -t 8 --python-exit-code 1 -P "$kit\vue.py" -- 112 1536 Facade
blender -b Maison-Sauge.blend -t 8 --python-exit-code 1 -P "$kit\vue.py" -- 104 1040 Jardin
blender -b Maison-Sauge.blend -t 8 --python-exit-code 1 -P "$kit\vue.py" -- 88 1040 Quai
```

Le rendu remplace les PNG portant le nom des vues choisies. Pour un essai rapide, utiliser 8 640 Facade. Les valeurs sont le nombre maximal d’échantillons, la largeur en pixels et les vues.

## Construire les ressources dans Unreal 5.9

Les scripts Unreal vérifient le nom du projet de travail AelyraOrea-Astra et utilisent uniquement ses dossiers Astra. Sur cette machine les fichiers sont déjà importés. La procédure ci-dessous sert à la reconstruction dans une copie propre avec les extensions Python et Editor Scripting déjà actives. Attendre un créneau libre avant de lancer Unreal. Laisser les processus des autres agents intacts.

1. Copier le répertoire FBX et les JSON issus du même export dans Saved/Sauge-05/Kit avec les trois PNG de matières. Copier les quatre scripts dont le nom commence par unreal_ dans Saved/Sauge-05. Les noms et les empreintes des fichiers sont contrôlés par le script d’import.
2. Exécuter unreal_sauge.py en commandlet Python, puis unreal_matieres.py avec le rendu actif. Les chemins cibles sont /Game/Orea/Astra/Sauge05 et /Game/Orea/Astra/Mat/Sauge05. Exécuter unreal_controle.py dans un autre processus pour relire les ressources depuis le disque. Exécuter unreal_assemblage.py deux fois, pour la construction puis la vérification à froid. Il vérifie un Blueprint déjà présent sans le remplacer. Chaque commande ci-dessous suppose que $projet et $editeur sont les chemins absolus du .uproject et de UnrealEditor-Cmd.exe.

```powershell
$racine = Join-Path (Split-Path $projet) "Saved\Sauge-05"
foreach ($nom in @("unreal_sauge", "unreal_matieres", "unreal_controle", "unreal_assemblage", "unreal_assemblage")) {
  $mode = if ($nom -eq "unreal_matieres") { @("-AllowCommandletRendering","-RenderOffscreen") } else { @("-NullRHI") }
  & $editeur $projet -run=pythonscript "-script=$racine\$nom.py" @mode -unattended -NoSound -NoP4 -ModelContextProtocolPort=8001
  if ($LASTEXITCODE -ne 0) { throw $nom }
}
```

Les imports existants sont conservés. Les matériaux du kit sont affectés aux emplacements du même nom sur ses propres maillages. Le processus ne modifie aucun niveau. Lire verification.json, matieres.json, relecture.json, canaux.json et assemblage.json dans Saved/Sauge-05. Le script de relecture vérifie les références des matériaux, le mode masqué et le rendu double face des deux matériaux de feuillage, les emplacements et les nombres de triangles. La compilation des variantes de shaders doit encore être validée en jeu.

## Repères pour une intégration manuelle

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

5. Pour les matériaux Botanique et Rivage, utiliser respectivement Botanique.png et Rivage.png en sRGB sur le canal 1. Activer le rendu double face et le mode Masked. Brancher le canal alpha sur Opacity Mask et régler le seuil à 0,38. Vérifier les silhouettes à distance et le coût de la transparence sur le matériel cible.
6. Les dix sources de lumieres.json donnent la position en mètres, la couleur linéaire et le rayon en mètres. Recréer ces points dans le repère du plan en convertissant les distances en centimètres. La puissance Blender et les intensités artistiques KHR_lights_punctual du GLB nécessitent un réglage d’exposition dans le moteur. Éviter les doublons en choisissant une seule source de données. Le fichier de lumières correspond au placement initial. Si une lampe est déplacée, réattacher la lumière à son support.
7. Le verre, les sources lumineuses, le métal et les végétaux ont des matériaux distincts. Recréer le relief, les reflets, les variations de rugosité et la transparence dans Unreal. Comparer les résultats au seuil et en vue rasante avant de valider.

## Provenance et contrôles

Géométrie originale générée pour AELYRA. Trois planches privées de 1 254 × 1 254 pixels générées pour AELYRA. Matieres et Botanique datent du 31 décembre 2026. Rivage date du 1er janvier 2027.

| Fichier | SHA-256 |
| --- | --- |
| Matieres.png | 2c1b2984dc732ae4c75761d7603094ba884fbdc310a579b05c827ae17a294a2d |
| Botanique.png | 8af96e6542798793a4cde182b74b79588cd07e8186c08c62beadb6ec59ce04a1 |
| Rivage.png | 2926f2d779e653703dcc6834eb098fe4f686d473f86e222a3c845af0861a2508 |

Chaque quadrant mesure environ 627 pixels de côté. Les propriétés optiques sont simulées dans Blender. Leur validation et celle des droits commerciaux restent à faire avant production. Aucun modèle de jeu tiers incorporé.

Le contrôle FBX vérifie la largeur de la dalle, le pivot de la porte, l’origine du conduit, le nombre et l’aire des triangles ainsi que les deux canaux UV. Aucun recouvrement détecté sur le canal 0 des 70 maillages Blender, avec une tolérance de 1e-7 unité UV. Le test Node vérifie la position et le masquage des sources lumineuses, les tableaux, le déplacement de la poignée, la rotation, l’ouverture, la fermeture, le masquage et l’annulation sans afficher WebGL. Le GLB a été réimporté dans une scène vide.

Le quai, les amarres, les voiles, le relief distant, l’eau, le grand érable en bord de cadre et les éclairages complémentaires sont générés uniquement pour les rendus de vue.py. Les flammes sont statiques. Les collisions, les LOD, la navigation, le rendu complet dans un navigateur et les performances en jeu restent à vérifier. Aucune carte ni règle de jeu modifiée.

## Recette du 1er janvier 2027

Dans la copie Astra, le premier import des FBX a signalé 70 avertissements de lissage. Les fichiers ont été régénérés avec les groupes de lissage par face et réimportés. La première création de matériaux avec NullRHI a échoué. Le passage avec rendu hors écran a réussi. Le contrôle final dans un nouveau processus Unreal 5.9 a relu 70 modèles, 197 affectations et 99 592 triangles. Il a retrouvé le Blueprint, ses 150 composants de maillage et ses dix lumières. Les coordonnées du canal 1 ont été contrôlées sur Lierre et Retombee. Le journal de cette dernière exécution compte zéro erreur et zéro avertissement. Les images livrées sont des rendus Blender. L’exposition et les mouvements du joueur dans le niveau n’ont pas été testés.
