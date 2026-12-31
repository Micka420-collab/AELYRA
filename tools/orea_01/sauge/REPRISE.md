# ORÉA · SAUGE 01 — reprise pour Claude

Prototype modulaire original AELYRA, 31 décembre 2026. Géométrie procédurale Blender, sans pack tiers, crédit IA ou contenu Fab. Droits commerciaux et direction artistique à valider avant production.

## Génération locale
Depuis un dossier de travail vide hors du dépôt, exécuter avec Blender 4.3.2 en donnant le chemin absolu du script de cette branche.

```powershell
blender -b -t 7 --python-exit-code 1 -P "C:\chemin\AELYRA\tools\orea_01\sauge\maison.py"
```

Le script réinitialise la scène Blender du processus. Utiliser uniquement en arrière-plan. Il refuse de remplacer un dossier Sauge_export existant. Ne pas versionner les sorties.

- Maison-Sauge.blend contient les instances partageant leurs données de maillage.
- FBX contient 34 modèles avec pivots locaux. Budget provisoire de la maison assemblée 100 000 triangles. Tester les UV, collisions, LOD et performances dans le moteur avant intégration.
- layout.json contient 79 lignes [modèle, x, y, z, angle Z en radians, groupe]. Origine au seuil, mètres, +Y vers le fond, Z vertical. Pièce de 9,648 × 7,628 m. Conserver les axes relatifs à l’import et vérifier à l’échelle 100 cm/m. Vérifier la première baie et le sens des charnières avant placement en série.
- Maison-Sauge.html est un atelier WebGL local. Choisir la pièce dans la liste. Pas de 10 cm et rotation de 15°. Le plan exporté ajoute deux champs facultatifs, indice de teinte puis masquage. Ce fichier ne doit jamais être accepté tel quel par le serveur. Aucun import de plan en jeu.

## Contrôle
Comparer les vues avec et sans toiture. La rosace de marée doit être ronde, le faîtage horizontal et le seuil libre. Tester la porte et sa poignée ensemble. La poignée reste une pièce autonome lors des translations manuelles. Comparer les finitions ambre et indigo avec la façade à volets patinés et les jardinières.

Prototype de volumes et de couleurs. Le toit et la charpente sont des assemblages fixes en interne. Pas de textures finales, d’IK, de collisions validées, de logique réseau ou de sauvegarde. Aucun changement de carte, de règle immobilière ou de fichier d’une autre mission.
