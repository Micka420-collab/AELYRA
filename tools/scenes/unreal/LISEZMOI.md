# Monter une scène dans l'éditeur

Ce paquet contient une scène entière, prête à devenir une séquence d'Unreal 5.9 : corps, gestes, voile, cordes, objets, lampes, caméras et sons. Un seul script la monte. Il a passé ses essais sur un faux éditeur ; `etat.json` dit ce qui a tourné dans le vrai.

## Avant

- Pour la sonde seule (étapes 1 et 2), une archive suffit : `<scène>-sonde.zip`. Pour la scène entière, ouvrir toutes les archives numérotées au même endroit.
- Le chemin du dossier n'a ni espace ni accent.
- Un seul éditeur ouvert, hors partie, la carte du quai chargée.

## Dans l'ordre

1. `py "<dossier>/construire_scene.py" "<dossier>" sonde` : environ trois minutes. Vérifie que l'éditeur sait faire tout ce que le script lui demandera, mesure le sol sous chaque personnage, monte deux gestes et deux caméras.
2. Lire `Saved/Scenes/<scène>-sonde.json`. Il faut `"termine": true` et une liste `erreurs` vide. `mesures.sol` donne, pour chaque place, l'écart avec les planches en centimètres et ce qui se trouve dessous.
3. `py "<dossier>/construire_scene.py" "<dossier>" tout` : environ vingt minutes la première fois. Relancé, il ne refait que ce qui a changé.
4. `py "<dossier>/capturer_scene.py" "<dossier>"` : environ quatre minutes. Photographie la scène depuis ses caméras et mesure le temps d'une image à chaque plan. Résultat dans `Saved/Scenes/`.

## Ce que le script touche

- Il crée et enregistre des assets sous `/Game/Aelyra/Scenes/<scène>/`, et seulement là.
- Il n'enregistre aucune carte. Acteurs, lampes et caméras n'existent que dans la séquence.
- Il s'arrête à la première erreur et l'écrit dans son bilan. Un asset du même nom et d'une autre classe n'est jamais remplacé.
- Pour tout retirer : supprimer le dossier `/Game/Aelyra/Scenes/<scène>/`.

## Ce qui n'est pas définitif

Les corps, leurs vêtements et les objets sont des remplaçants, tirés de données CC0. Ils servent à juger les places, les gestes et le rythme. Un vrai corps au squelette de Manny prend leur place par une nouvelle cuisson, sans retoucher un geste.
Les sons à citer sont dans `CREDITS.md`.
