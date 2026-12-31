# Oréa • Maison Sauge 02

La priorité visuelle est la vue depuis le ponton à hauteur de joueur. Sur la silhouette de la maison, vérifier la rosace, la marquise et les ardoises décalées. Au seuil, vérifier les ombres des consoles, la finition des ferrures, la végétation et la lecture du médaillon de porte. À l'intérieur, vérifier le retour de lumière sur les solives et le foyer.

Ce kit original AELYRA, créé par géométrie procédurale le 31 décembre 2026, comporte 52 modèles et 116 instances. Aucun fichier de jeu tiers, crédit de génération ou plugin requis. Validation artistique et droits commerciaux à revoir avant production. Les références illustrées restent séparées des rendus de contrôle.

## Reproduire sur une copie de travail

Utiliser un dossier vide hors du dépôt et les scripts de cette branche. Blender 4.3.2 et Node 24 ont servi pour les essais. Lancer chaque commande dans un processus distinct, jamais dans une session de travail ouverte. La génération réinitialise la scène. Les sorties restent locales.

```powershell
$kit = "C:\chemin\AELYRA\tools\orea_01\sauge"
blender -b -t 8 --python-exit-code 1 -P "$kit\maison.py"
Set-Location Sauge_export
blender -b -t 8 --python-exit-code 1 -P "$kit\controle.py"
blender -b Maison-Sauge.blend -t 4 --python-exit-code 1 -P "$kit\inventaire.py"
blender -b Maison-Sauge.blend -t 1 --python-exit-code 1 -P "$kit\controle_uv.py"
node "$kit\controle_atelier.cjs"
blender -b Maison-Sauge.blend -t 8 --python-exit-code 1 -P "$kit\vue.py" -- 112 1210 Facade Salle Seuil
```

Le générateur refuse de remplacer un dossier Sauge_export. Choisir un nouveau répertoire parent pour relancer. Le script de rendu remplace les PNG portant le nom des vues choisies. Pour un aperçu rapide, utiliser les arguments 8 640 Facade. Les valeurs sont le nombre maximal d'échantillons, la largeur en pixels et les vues.

## Intégration par Claude

- Les FBX utilisent les pivots locaux. La pièce mesure 9,648 × 7,628 m. Origine au seuil, axe +Y vers le fond, Z vertical, en mètres. Contrôler la conversion des axes et des centimètres avec la dalle avant de placer le reste.
- layout.json contient [modèle, x, y, z, angle Z en radians, groupe]. Le modèle correspond à SM_Sauge_ suivi du nom. Les instances partagent le même maillage. Triangles par modèle dans triangles.json. L'inventaire local donne aussi les bornes, zones, tailles, matériaux et empreintes des exports.
- Les matériaux procéduraux de Maison-Sauge.blend requièrent une cuisson des textures ou une reconstruction dans Unreal. Les FBX conservent les emplacements de matériaux. Le quai, l'eau, les cordages, le décor lointain, l'érable et les lumières sont une scène de présentation ajoutée par vue.py. Ils sont exclus du budget de la maison.
- Dans Maison-Sauge.html, ouvrir la vue intérieure, choisir un élément, déplacer par pas de 10 cm, tourner de 15°, teinter ou masquer. Le battant unique entraîne sa poignée. Les meubles composés restent des pièces libres. Le plan exporté peut comporter trois champs supplémentaires, teinte, masquage et ouverture de la porte. L'atelier local ne recharge pas le plan et n'écrit aucune sauvegarde de joueur. Ne jamais utiliser un plan client comme autorité serveur.

## Contrôles et limites

Le générateur de cette version produit 93 948 triangles assemblés, sous le budget local de 100 000. Le test réimporte les 52 FBX, contrôle le nombre de triangles, leurs surfaces, les coordonnées finies, les UV dans leur domaine et non aplatis, le pivot de porte, la largeur de dalle et l'alignement du conduit. Le contrôle des recouvrements sur les 52 maillages Blender utilise les axes séparateurs avec une tolérance de 1e-7 unité UV. Aucun recouvrement détecté. Le test Node couvre les transformations du battant et de la poignée, le masquage et l'annulation, sans afficher WebGL.

Les biseaux de la jardinière et du tapis ont été réduits après détection de triangles dégénérés ou d'UV aplatis. La toiture a été allégée en conservant les rangées décalées. Deux finitions de façade peuvent être comparées par teinte dans l'atelier. Le feu est une géométrie statique. La cheminée peut être masquée par le faîtage selon le point de vue. Les fenêtres sont émissives.

À vérifier avant intégration dans le jeu : UV après import moteur, finitions et usure, collisions et dégagements, LOD, matériaux, exécution WebGL complète, éclairage, coût réel dans Unreal et raccord au système de logement. Aucun changement de carte, de règle immobilière ou de réseau.
