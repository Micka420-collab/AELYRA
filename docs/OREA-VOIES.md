# Oréa · Le choix de la voie

> Depuis le 30 décembre 2026, Toumandre, Voltebrise et Arpemonde sont des habitants que l'on suit, plus des personnages que l'on joue : le joueur est l'un des cinq héros, et sa voie dit lequel des trois tient sa corde. L'écran décrit ici et ses modèles servent aux essais techniques, le temps de la transition. L'histoire des trois est dans [ARC_ANNEE_1.md](narration/ARC_ANNEE_1.md).

Test du 30 décembre 2026 dans AelyraOrea, Unreal Editor 5.9, carte `/Game/Orea/L_Quai`. Le parcours du [quai](OREA-QUAI.md) commence désormais par le choix du personnage.

## Prendre en main un personnage

Cliquer sur une voie, utiliser les flèches ou les touches 1 à 3. Q et D font pivoter le modèle, la molette règle le zoom. Cliquer sur le bouton doré ou appuyer sur Entrée pour jouer. K rouvre le choix sur le quai, une fois au sol. V change de vue. Hors du menu, les touches 1 à 3 retrouvent leur fonction d’équipement.

| Voie | Déplacement | X | L contre un garde de cendre |
|---|---|---|---|
| Toumandre · Voie de la foudre | Vitesse de base | Second souffle, +30 % des PV maximaux, 14 s | Tonnerre, 3 dégâts à 4 m, 7 s |
| Voltebrise · Voie du vent | +15 % | Pas du vent, bond avant, 6 s | Lame de vent, 2 dégâts à 8 m, 4 s |
| Arpemonde · Voie des marées | +5 % | Marée haute, bond vertical, 8 s | Déferlante, 2 dégâts à 5 m, 5 s |

Les distances indiquées sont des portées maximales. La frappe choisit le rival visible le plus proche dans un cône frontal. Une tentative sans cible ne consomme pas la recharge. Les deux délais suivent les touches en cas de changement de voie. Le service local valide les voies et les délais. La simulation Unreal garde la responsabilité des cibles, des PV et des mouvements. Les parties ordinaires restent en mémoire.

Le jeu n’attend jamais le service local. Il dépose une commande et applique la réponse à une image suivante. Un service muet pendant deux secondes, ou arrêté, est remplacé par un nouveau qui reprend le dernier état confirmé, la voie et les recharges. La commande en cours est rendue comme perdue, et le joueur peut la refaire.

## Intégration dans le projet existant

Ce lot contient le code Python et les tests. La carte et les ressources binaires restent sur le poste de développement. Le lancement dépend de Play In Editor, avec le plug-in Python d’Unreal. Le portage vers un jeu compilé avec serveur dédié reste à faire.

1. Conserver les dossiers de contenu du projet et les packs Paragon Kwang et Yin fournis. Les chemins des apparences et des repos figurent dans `tools/orea_01/editor/avatars.py`. Les séquences d’action figurent dans `runtime/orea_choix.py`.
2. Pour reconstruire les acteurs sur la carte déjà équipée, ajouter `tools/orea_01/editor` au chemin Python de l’éditeur. Hors jeu, ouvrir L_Quai, lancer `import avatars` puis `avatars.setup()`, inspecter les trois acteurs et sauvegarder le niveau. Ce montage est déjà enregistré sur le poste de développement.
3. Les sources de `tools/orea_01/runtime` correspondent à `Content/Python`. Au démarrage, `init_unreal.py` installe le contrôleur. Sur une carte dépourvue des trois avatars, le menu reste désactivé.
4. Le contrôleur d’Arpemonde conserve la capsule et les attaques de base. Les apparences Paragon suivent le corps en troisième personne avec leurs séquences de repos, course, saut et frappe. La vue subjective utilise l’arsenal du quai. Arpemonde porte l’armure d’acier et le bandeau violet de l’écran de référence. Il partage le squelette et les séquences du pack Kwang, et l’arme équipée dans l’arsenal est attachée à l’os `weapon_r`. À l’écran des voies, les trois héros attendent ensemble, le choisi au centre. Les deux gardes de la banque portent une tenue à eux et s’effacent pendant le choix.

## Contrôles reproductibles

Depuis la racine du dépôt sous PowerShell, exécuter les tests de logique.

```powershell
$env:PYTHONPATH = (Resolve-Path tools/orea_01/runtime).Path
python -m unittest discover -s tools/orea_01/tests4
```

Dans l’éditeur hors jeu, exécuter `tools/orea_01/editor/essai_maree.py`. L’essai utilise une session en mémoire puis termine le jeu et écrit `Saved/Automation/Quai-Maree.json`. Résultats du passage local, 79 tests Python et 43 contrôles Unreal réussis. Le parcours couvre la traversée des trois voies, la conservation de la santé et des délais, les collisions, les dialogues, l’achat, la décoration et la banque.

Essais complémentaires en session séparée par voie, avec commandes d’entrée Unreal. Le soin a fait passer Toumandre de 6 à 9 PV. Le bond de Voltebrise a parcouru environ 4 m et Arpemonde a gagné 3,26 m en hauteur. Sur Duel_01, les PV sont passés de 5 à 2 avec Toumandre et de 5 à 3 avec les deux autres voies. La sélection à la souris, la rotation, le zoom et la vue subjective ont été exercés avec Voltebrise.

Deux courtes séquences de déplacement, saut et enchaînement dans la vue 1526 × 862 ont donné 60,82 images/s pour Toumandre sur 212 intervalles et 49,89 pour Voltebrise sur 175 intervalles. Cadence mesurée par le rappel de l’éditeur, profil Origine, environ 3,5 secondes par essai. La charge GPU et le débit en multijoueur restent à mesurer.

## Placette et façades

Les scripts `rive.py` et `parvis.py` ciblent les dépendances locales. Trois maisons et la banque reçoivent des matériaux dérivés de [pierre](https://polyhaven.com/a/rustic_stone_wall_02), [chaux](https://polyhaven.com/a/clay_plaster) et [planches](https://polyhaven.com/a/weathered_brown_planks). Les originaux et leurs reçus restent dans le cache d’import. Le mobilier utilise les variantes High des trois premiers packs. Le quatrième fournit six éléments extraits avec Blender par `modules_jardin.py`. La maison complète de ce pack ne fait pas partie de la scène. L’appel `parvis.audit()` contrôle les quatre niveaux de détail des dix pièces et vérifie le plafond de 2 000 triangles par pièce au dernier niveau.

* [Historic Medieval Farm Chest Wood L 01](https://www.fab.com/listings/d488ede6-0fde-415a-b7ae-372a2afc59ad)
* [Historic Medieval Farm Basket Twig 01](https://www.fab.com/listings/b20d9eac-bfcc-46e5-872d-9af61de59761)
* [Historic Medieval Farm Table Wood S](https://www.fab.com/listings/2b2ce9d8-fa62-41ae-8535-8692dc93cd26)
* [Village House with Garden and Stone Well](https://www.fab.com/listings/2df04eeb-a6f1-4b3b-bc2d-e04a0d3a5023)
