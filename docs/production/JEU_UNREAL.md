# Le jeu en C++ dans Unreal

Base de code des déplacements, des combats et des interactions, pour Unreal 5.9. Elle remplace le prototype en Python, qui ne fonctionne que dans l'éditeur. La première tranche va de l'arrivée d'un joueur jusqu'au coffre : se déplacer, combattre avec chacune des cinq classes, parler à une personne, ouvrir une porte et un coffre.

## Qui décide de quoi

| Couche | Dossier | Rôle |
|---|---|---|
| Règles de combat | `native/combat` | Référence, inchangée. Coups, soins, états, postures, tactique des créatures |
| Quêtes et dialogues | `native/story` | Portage du moteur Python `tools/story`, comparé réponse par réponse |
| Zone | `native/zone` | Réunit les deux dans un lieu : corps, camps, objets, butin, bourse, défaite, demandes des joueurs |
| Unreal | `engine/Aelyra/Plugins/Aelyra` | Positions, murs, chemins, réseau, touches, affichage |

Les trois premières couches ne connaissent pas Unreal. Elles s'essaient en quelques secondes sur n'importe quelle machine, et un serveur pourrait les utiliser sans moteur 3D.

Le serveur décide de tout. Un joueur n'envoie que des intentions : ses pas, « je frappe avec la technique 3 cette cible », « j'ouvre ce coffre ». Vingt fois par seconde, le plugin donne à la zone les positions vues par Unreal, la zone avance d'un pas, puis le plugin recopie l'état vers les joueurs. Aucune valeur de règle n'est écrite dans le plugin : tout vient de `design/data`.

## Ce qui est pris à Unreal, et pourquoi

| Système | Choix | Raison |
|---|---|---|
| [Character Movement](https://dev.epicgames.com/documentation/en-us/unreal-engine/understanding-networked-movement-in-the-character-movement-component-for-unreal-engine) | Retenu | Prédiction, correction et rejeu des pas sont éprouvés. La course, l'esquive et les élans y sont ajoutés comme des pas enregistrés, pour partir sans attendre le serveur |
| [Mover](https://dev.epicgames.com/documentation/en-us/unreal-engine/comparing-mover-and-character-movement-component-in-unreal-engine) | Écarté pour l'instant | Successeur annoncé, encore expérimental en 5.9 |
| Gameplay Ability System | Écarté pour les règles | Il faudrait réécrire recharges, états et dégâts une seconde fois, alors que `native/combat` fait référence et que l'équilibrage se mesure avec. Deux sources finiraient par diverger |
| Navigation et évitement | Retenus | Les créatures choisissent leur proie dans les règles, Unreal trouve le chemin |
| StateTree | Plus tard | Utile pour la journée des habitants. La tactique des créatures est déjà dans les règles |
| Motion Matching | Côté animation | Ne change rien aux règles. `UAelyraAnimInstance` donne les valeurs dont il a besoin |
| Enhanced Input | Retenu | Touches réglables, sans fichier de contenu à créer |

## Où brancher les animations, les effets et les écrans

- **Animations** : dériver le Blueprint d'animation de `UAelyraAnimInstance` (vitesse, course, chute, élan, garde, technique en cours).
- **Effets et sons** : remplir un `UAelyraPresentation`, une table « fait » → montage, effet, son. `damage.fire` se cherche avant `damage`. Rien n'est joué si la table est vide.
- **Zones de danger** : `UAelyraCombatComponent.Casting` donne la technique en préparation, son début, sa fin, sa direction et l'endroit où elle tombera ; `Grounds` donne les sols qui agissent encore, y compris à un joueur arrivé après.
- **Créatures** : une classe par créature dans Paramètres du projet > Jeu > AELYRA.
- **Objets d'une carte** : poser `UAelyraInteractableComponent` sur n'importe quel acteur, ou lister le lieu dans `design/data/places.json`.
- **Écrans** : `UAelyraProfileComponent` (sac, or, quêtes, dialogue) et `UAelyraCombatComponent` (vie, endurance, recharges). L'écran d'essai `AAelyraHUD` est fait pour être remplacé.

## Touches

ZQSD pour marcher, Espace pour sauter, Maj pour courir, A pour esquiver, E pour agir, Tab pour changer de cible, clic gauche et 1 à 8 pour les techniques, X et L pour celles de la voie, W pour la potion.

## Essayer

Hors d'Unreal, depuis la racine du dépôt :

```
python -m unittest discover -s tests/zone -t .
python -m unittest discover -s tests/story -t .
```

`.github/workflows/zone-validation.yml` lance en plus `realm_test` (la tranche entière avec les cinq classes), `guard_test` (triche, quêtes, bourse, données abîmées) et la mesure de charge, avec g++, Clang et les détecteurs d'erreurs de mémoire.

Dans Unreal 5.9 : ouvrir `engine/Aelyra/Aelyra.uproject` (compilateur : Visual Studio 2022). Sans carte, le serveur pose un sol d'essai, une personne, une porte, un coffre et trois crabes. Les essais automatiques s'appellent `Aelyra.*` dans la fenêtre Session Frontend ; ceux du réseau font tourner un serveur et deux joueurs, avec du retard et des paquets perdus.

Pour un autre projet : `python -m tools.unreal.pack_plugin <dossier du projet>` copie le plugin avec ses règles et ses données. L'outil refuse d'écraser une copie modifiée sur place.

## Limites

- **Rien n'est enregistré sur disque.** Arrêter le serveur efface les personnages, comme décidé tant que le jeu n'est pas plus complet.
- Aucune animation, aucun effet, aucun son : seulement les points où les brancher. Aucun contenu Fab, Paragon ou Epic n'est dans le dépôt.
- Les données ne disent pas combien d'expérience rapporte un combat ou une quête. Le niveau ne monte donc pas tout seul.
- Pas encore de groupes, de duels, de montures, d'usure ni de ramassage dans la zone. La fatigue de chasse et la bourse y sont.
- Un joueur qui quitte en plein combat disparaît aussitôt.
- Les installations d'Unreal venues du lanceur Epic ne savent pas construire de serveur dédié. Il faudra le moteur compilé depuis ses sources.
- La charge est mesurée hors d'Unreal : 100 joueurs et 300 créatures demandent 0,8 ms par pas en médiane sur une machine de développement. Le coût du réseau et des corps dans Unreal reste à mesurer.
