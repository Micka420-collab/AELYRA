<!-- Écrite par `python -m tools.coordination --ecrire`. Modifier la fiche d'une mission, dans `missions`, jamais cette page. -->

# Qui fait quoi

| Rôle commun | Responsable |
|---|---|
| Relit le code et les pull requests, sans jamais relire son propre travail | Relire tout le code d'AELYRA |
| Fusionne ce qui est relu et au vert, et tient cet état de production | Fusionner les PR validées |
| Enregistre seul les cartes Unreal, et partage le temps du poste de développement | Faire évoluer Oréa dans Unreal |
| Compare les captures du jeu aux images de référence avant qu'on les montre | Traquer chaque détail visuel à améliorer |

## Missions

| Mission | Responsable | Travail en cours |
|---|---|---|
| La bibliothèque des ressources et de leurs licences | Constituer l'Asset Library AELYRA |  |
| La carte d'Oréa, des terres et des Titans | Agrandir la carte d'AELYRA |  |
| La Maison Sauge et le logement | Perfectionner la Maison Sauge et le logement |  |
| Les objets, les plantes et les détails de la carte | Dessiner les objets et détails de la carte | [branche](https://github.com/Micka420-collab/AELYRA/tree/claude/project-thread-ovqntp) à `e3e0103ea4d4`, 7 commits d'avance, sans pull request, 463 commits de retard sur main |
| Le port vivant : mouvement, sons, météo et habitants | Reprendre et finir le travail d'Astra |  |
| Le quai d'Oréa dans Unreal | Faire évoluer Oréa dans Unreal |  |
| La lumière, la mer et les matières photoréalistes du quai | Faire évoluer Oréa dans Unreal | sur le poste de développement, copie de travail d'Unreal |
| La comparaison du vrai jeu aux images de référence | Traquer chaque détail visuel à améliorer | ses relevés restent hors du dépôt ; ses conclusions sont dans le rapport de qualité |
| Les Titans et leurs villes | Modeler les titans et leurs villes | [PR 64](https://github.com/Micka420-collab/AELYRA/pull/64) à `04ecc78bef09`, 134 fichiers, contrôles 26 sur 29, 357 commits de retard sur main |
| Choisir, créer et nommer son personnage | Créer les interfaces d'AELYRA | pas encore de code ; le contrat entre écrans, serveur et modèles est convenu |
| L'atelier des personnages et le garde de cendre | Modeler les personnages et créatures |  |
| Les cinq héros de l'Arène | Modeler les personnages et créatures | la suite se prépare dans l'atelier des personnages, pas encore sur GitHub |
| Les classes et les règles du combat | Concevoir combat, élevage et guildes |  |
| Les compétences : la Trame | Créer le système de compétences | [PR 62](https://github.com/Micka420-collab/AELYRA/pull/62) à `97df865dd335`, 102 fichiers, contrôles 35 sur 35, 37 commits de retard sur main |
| Les effets, les gestes et les sons d'attaque | Créer les effets et animations d'attaque |  |
| Les déplacements et les combats en C++ dans Unreal | Programmer mouvements et combats en C++ |  |
| L'évolution visible, les tenues et l'expérience : les règles | Écrire l'histoire et les quêtes d'AELYRA |  |
| Les habitants et la vie du quai | Donner vie aux PNJ et au monde | [branche](https://github.com/Micka420-collab/AELYRA/tree/claude/project-thread-gi132r) à `71a04a229295`, 23 commits d'avance, sans pull request, 297 commits de retard sur main |
| L'histoire, les quêtes et les noms | Écrire l'histoire et les quêtes d'AELYRA |  |
| La musique et les ambiances | Créer la musique et les ambiances | [PR 85](https://github.com/Micka420-collab/AELYRA/pull/85) à `55a9298e1501`, 25 fichiers, contrôles 32 sur 32, 45 commits de retard sur main |
| La relecture de l'histoire et ses détails cachés | Relire et sublimer l'histoire d'AELYRA |  |
| Les scènes animées | Créer les scènes animées du jeu | [branche](https://github.com/Micka420-collab/AELYRA/tree/claude/project-thread-q4ghck) à `87d6b37c03c7`, 17 commits d'avance, sans pull request, 297 commits de retard sur main |
| Les sons du jeu | Télécharger les sons d'AELYRA |  |
| Les animaux, les montures et leur élevage | Créer les animaux et leur élevage | pas encore sur GitHub |
| L'artisanat et l'amélioration des armes | Créer l'artisanat et l'amélioration d'armes |  |
| La boutique d'apparences | Créer la boutique de skins payants |  |
| Les diamants | Créer les diamants pour objets rares |  |
| L'élevage, les domaines, les guildes, la banque et le marché | Concevoir combat, élevage et guildes |  |
| Les monstres et les boss | Modeler les monstres et les boss |  |
| Les monstres de la nuit | Faire apparaître des monstres plus durs la nuit |  |
| Les potions, les plats, les armes et les armures | Dessiner potions, nourriture et objets | la suite se prépare dans l'atelier des objets, pas encore sur GitHub |
| Le premier donjon : Les Maillons d'Oréa | Bâtir les intérieurs des donjons | [branche](https://github.com/Micka420-collab/AELYRA/tree/claude/project-thread-0qk4m7) à `8c525aa125cd`, 20 commits d'avance, sans pull request, 366 commits de retard sur main |
| Les écrans du jeu | Créer les interfaces d'AELYRA |  |
| Les machines du serveur | Constituer l'Asset Library AELYRA |  |
| La page d'accueil du dépôt | Refaire un README incroyable |  |
| Le serveur multijoueur | Construire le serveur multijoueur | [branche](https://github.com/Micka420-collab/AELYRA/tree/claude/project-thread-wdyibi) à `e1645316ca39`, 47 commits d'avance, sans pull request, 45 commits de retard sur main |
| Le chat vocal de proximité | Ajouter le chat vocal de proximité | [PR 48](https://github.com/Micka420-collab/AELYRA/pull/48) à `34e07a389f7b`, 254 fichiers, contrôles 8 sur 39 |

## À qui est chaque dossier

Prévenir la mission avant d'y toucher. `python -m tools.coordination --qui chemin` répond pour un fichier précis.

| Dossier | Mission |
|---|---|
| `.github/workflows/night-validation.yml` | Les monstres de la nuit |
| `README.md` | La page d'accueil du dépôt |
| `assets/library` | La bibliothèque des ressources et de leurs licences |
| `assets/library/orea/astra` | Le port vivant : mouvement, sons, météo et habitants |
| `deploy/asset-library` | Les machines du serveur |
| `deploy/proxmox` | Les machines du serveur |
| `design/audio` | La musique et les ambiances |
| `design/data/crafts.json` | L'artisanat et l'amélioration des armes |
| `design/data/diamonds.json` | Les diamants |
| `design/data/evolution.json` | L'évolution visible, les tenues et l'expérience : les règles |
| `design/data/experience.json` | L'évolution visible, les tenues et l'expérience : les règles |
| `design/data/looks.json` | Les cinq héros de l'Arène |
| `design/data/night.json` | Les monstres de la nuit |
| `design/data/outfits.json` | L'évolution visible, les tenues et l'expérience : les règles |
| `design/data/paid_shop.json` | La boutique d'apparences |
| `design/data/quest_scripts` | L'histoire, les quêtes et les noms |
| `design/data/talents.json` | Les compétences : la Trame |
| `design/data/world` | La carte d'Oréa, des terres et des Titans |
| `design/interface` | Les écrans du jeu |
| `design/objets` | Les potions, les plats, les armes et les armures |
| `design/scenes` | Les scènes animées |
| `design/vfx` | Les effets, les gestes et les sons d'attaque |
| `docs/OREA-ASTRA.md` | Le port vivant : mouvement, sons, météo et habitants |
| `docs/OREA-QUAI.md` | Le quai d'Oréa dans Unreal |
| `docs/OREA-VOIES.md` | Le quai d'Oréa dans Unreal |
| `docs/coordination/QUALITY_REPORT.md` | La comparaison du vrai jeu aux images de référence |
| `docs/narration` | L'histoire, les quêtes et les noms |
| `docs/production/ARTISANAT.md` | L'artisanat et l'amélioration des armes |
| `docs/production/ASSET_LIBRARY.md` | La bibliothèque des ressources et de leurs licences |
| `docs/production/BANQUE.md` | L'élevage, les domaines, les guildes, la banque et le marché |
| `docs/production/BOUTIQUE.md` | La boutique d'apparences |
| `docs/production/CARTE.md` | La carte d'Oréa, des terres et des Titans |
| `docs/production/COMBAT.md` | Les classes et les règles du combat |
| `docs/production/DIAMANTS.md` | Les diamants |
| `docs/production/EFFETS.md` | Les effets, les gestes et les sons d'attaque |
| `docs/production/ELEVAGE_ET_DOMAINES.md` | L'élevage, les domaines, les guildes, la banque et le marché |
| `docs/production/EVOLUTION.md` | L'évolution visible, les tenues et l'expérience : les règles |
| `docs/production/HEROS.md` | Les cinq héros de l'Arène |
| `docs/production/INTERFACES.md` | Les écrans du jeu |
| `docs/production/JEU_UNREAL.md` | Les déplacements et les combats en C++ dans Unreal |
| `docs/production/MAISON_SAUGE_07.md` | La Maison Sauge et le logement |
| `docs/production/MAISON_VIVANTE.md` | La Maison Sauge et le logement |
| `docs/production/MUSIQUE.md` | La musique et les ambiances |
| `docs/production/NUIT.md` | Les monstres de la nuit |
| `docs/production/OBJETS.md` | Les potions, les plats, les armes et les armures |
| `docs/production/PERSONNAGES.md` | L'atelier des personnages et le garde de cendre |
| `docs/production/RARETE_VOIX_ECONOMIE.md` | L'élevage, les domaines, les guildes, la banque et le marché |
| `docs/production/VOIX.md` | Le chat vocal de proximité |
| `docs/readme` | La page d'accueil du dépôt |
| `engine/Aelyra` | Les déplacements et les combats en C++ dans Unreal |
| `logs/orea` | Le quai d'Oréa dans Unreal |
| `logs/orea/MaisonSauge07.json` | La Maison Sauge et le logement |
| `native/arena` | Les classes et les règles du combat |
| `native/audio` | La musique et les ambiances |
| `native/combat` | Les classes et les règles du combat |
| `native/combat/temper.h` | L'artisanat et l'amélioration des armes |
| `native/host` | Le serveur multijoueur |
| `native/interface` | Les écrans du jeu |
| `native/life` | Les habitants et la vie du quai |
| `native/net` | Le serveur multijoueur |
| `native/night` | Les monstres de la nuit |
| `native/story` | L'histoire, les quêtes et les noms |
| `native/titans` | Les Titans et leurs villes |
| `native/vfx` | Les effets, les gestes et les sons d'attaque |
| `native/voice` | Le chat vocal de proximité |
| `native/world` | La carte d'Oréa, des terres et des Titans |
| `native/world/night.cpp` | Les monstres de la nuit |
| `native/zone` | Les déplacements et les combats en C++ dans Unreal |
| `native/zone/craft.cpp` | L'artisanat et l'amélioration des armes |
| `native/zone/craft.h` | L'artisanat et l'amélioration des armes |
| `native/zone/craft_test.cpp` | L'artisanat et l'amélioration des armes |
| `native/zone/wilds.h` | Les monstres de la nuit |
| `native/zone/workshop.cpp` | L'artisanat et l'amélioration des armes |
| `server` | Le serveur multijoueur |
| `tests/audio` | La musique et les ambiances |
| `tests/combat` | Les classes et les règles du combat |
| `tests/combat/test_temper.py` | L'artisanat et l'amélioration des armes |
| `tests/diamonds` | Les diamants |
| `tests/estate` | L'élevage, les domaines, les guildes, la banque et le marché |
| `tests/estate/test_crafts.py` | L'artisanat et l'amélioration des armes |
| `tests/estate/test_etabli.py` | L'artisanat et l'amélioration des armes |
| `tests/estate/test_holders.py` | L'artisanat et l'amélioration des armes |
| `tests/evolution` | L'évolution visible, les tenues et l'expérience : les règles |
| `tests/interface` | Les écrans du jeu |
| `tests/net` | Le serveur multijoueur |
| `tests/night` | Les monstres de la nuit |
| `tests/readme` | La page d'accueil du dépôt |
| `tests/server` | Le serveur multijoueur |
| `tests/shop` | La boutique d'apparences |
| `tests/shop/test_craft.py` | L'artisanat et l'amélioration des armes |
| `tests/story` | L'histoire, les quêtes et les noms |
| `tests/titans` | Les Titans et leurs villes |
| `tests/unreal` | Les déplacements et les combats en C++ dans Unreal |
| `tests/vfx` | Les effets, les gestes et les sons d'attaque |
| `tests/voice` | Le chat vocal de proximité |
| `tests/world` | La carte d'Oréa, des terres et des Titans |
| `tests/world/test_night.py` | Les monstres de la nuit |
| `tests/zone` | Les déplacements et les combats en C++ dans Unreal |
| `tests/zone/ateliers.json` | L'artisanat et l'amélioration des armes |
| `tests/zone/test_ateliers.py` | L'artisanat et l'amélioration des armes |
| `tools/asset_library` | La bibliothèque des ressources et de leurs licences |
| `tools/audio` | La musique et les ambiances |
| `tools/combat` | Les classes et les règles du combat |
| `tools/combat/temper.py` | L'artisanat et l'amélioration des armes |
| `tools/creatures` | Les monstres et les boss |
| `tools/decors` | Les objets, les plantes et les détails de la carte |
| `tools/diamonds` | Les diamants |
| `tools/donjons` | Le premier donjon : Les Maillons d'Oréa |
| `tools/estate` | L'élevage, les domaines, les guildes, la banque et le marché |
| `tools/estate/careful.py` | L'artisanat et l'amélioration des armes |
| `tools/estate/craft_check.py` | L'artisanat et l'amélioration des armes |
| `tools/estate/craft_odds.py` | L'artisanat et l'amélioration des armes |
| `tools/estate/economy_craft.py` | L'artisanat et l'amélioration des armes |
| `tools/estate/etabli` | L'artisanat et l'amélioration des armes |
| `tools/estate/forge.py` | L'artisanat et l'amélioration des armes |
| `tools/estate/lost.py` | L'artisanat et l'amélioration des armes |
| `tools/estate/orders.py` | L'artisanat et l'amélioration des armes |
| `tools/estate/signs.py` | L'artisanat et l'amélioration des armes |
| `tools/estate/stalls.py` | L'artisanat et l'amélioration des armes |
| `tools/evolution` | L'évolution visible, les tenues et l'expérience : les règles |
| `tools/habitants` | Les habitants et la vie du quai |
| `tools/heros` | Les cinq héros de l'Arène |
| `tools/interface` | Les écrans du jeu |
| `tools/life` | Les habitants et la vie du quai |
| `tools/night` | Les monstres de la nuit |
| `tools/objets` | Les potions, les plats, les armes et les armures |
| `tools/orea_01` | Le quai d'Oréa dans Unreal |
| `tools/orea_01/sauge07` | La Maison Sauge et le logement |
| `tools/personnages` | L'atelier des personnages et le garde de cendre |
| `tools/readme` | La page d'accueil du dépôt |
| `tools/scenes` | Les scènes animées |
| `tools/shop` | La boutique d'apparences |
| `tools/sons` | Les sons du jeu |
| `tools/story` | L'histoire, les quêtes et les noms |
| `tools/titans` | Les Titans et leurs villes |
| `tools/unreal` | Les déplacements et les combats en C++ dans Unreal |
| `tools/vfx` | Les effets, les gestes et les sons d'attaque |
| `tools/world` | La carte d'Oréa, des terres et des Titans |
| `tools/zone` | Les déplacements et les combats en C++ dans Unreal |
| `tools/zone/ateliers.py` | L'artisanat et l'amélioration des armes |

## Annoncé, pas encore prouvé

Ce que les responsables disent avoir fait, hors de `main`. Rien ici ne compte comme un résultat.

**La bibliothèque des ressources et de leurs licences** (Constituer l'Asset Library AELYRA)
- La sauvegarde de la machine des ressources a été restaurée et redémarrée dans une copie isolée.

**La Maison Sauge et le logement** (Perfectionner la Maison Sauge et le logement)
- Importée, mesurée et parcourue dans l'éditeur Unreal le 2 janvier 2027, sur sa propre carte : réussi, sauf l'escalier.

**Les objets, les plantes et les détails de la carte** (Dessiner les objets et détails de la carte)
- 63 objets du quai en 105 versions, avec leur export, leurs matières et un script d'import essayé contre un faux éditeur.

**Le port vivant : mouvement, sons, météo et habitants** (Reprendre et finir le travail d'Astra)
- Déplacements, gestes, effets et parcours du quai joués dans l'éditeur le 2 janvier 2027.

**La lumière, la mer et les matières photoréalistes du quai** (Faire évoluer Oréa dans Unreal)
- Soleil bas et doré, vraie mer à marée basse, jetée, Titan au large et matières remplacées : en préparation.

**Les Titans et leurs villes** (Modeler les titans et leurs villes)
- Corps d'Ostrelle : 1 560 m, six pattes, quatre niveaux de détail, posé à l'arrêt face au quai.

**Les compétences : la Trame** (Créer le système de compétences)
- La Trame : 165 compétences et 30 arbres conseillés, branchée dans l'arène, l'inventaire, le serveur de zone et le plugin.

**Les habitants et la vie du quai** (Donner vie aux PNJ et au monde)
- Premier habitant complet et 39 gestes tirés de vrais mouvements ; 36 fiches d'habitants ; sept phases de foule accordées avec la première scène animée.

**L'histoire, les quêtes et les noms** (Écrire l'histoire et les quêtes d'AELYRA)
- Trente-cinq grandes scènes de l'année, de la première voile à la deuxième : ce que l'on voit et ce que l'on entend, réplique par réplique.

**La musique et les ambiances** (Créer la musique et les ambiances)
- 44 musiques et cinq ambiances, dont 33 choisies ou gardées par Micka : l'arrivée à Oréa, le choix des héros, le quai, les Sentiers d'Ambre et le premier donjon.
- Un chef d'orchestre en C++ qui suit la vraie marche des Titans, la nuit, le combat, les gardiens et l'équipe, et un contrôle qui trouve les notes mal entendues.

**Les scènes animées** (Créer les scènes animées du jeu)
- Arrivée à Oréa : 61 rôles, des caméras accrochées aux acteurs, des plans de deux minutes accordés avec la musique et la foule.

**Les animaux, les montures et leur élevage** (Créer les animaux et leur élevage)
- Squelette commun des quadrupèdes et 23 noms inventés.

**Les monstres et les boss** (Modeler les monstres et les boss)
- Une commande produit une bête entière, avec ses gestes, ses deux apparences rares et son import Unreal.

**Le premier donjon : Les Maillons d'Oréa** (Bâtir les intérieurs des donjons)
- 27 pièces, 4 combats, entrée et salle du boss bâties ; parcours prouvé à pied.

**Les écrans du jeu** (Créer les interfaces d'AELYRA)
- Les écrans ont compilé dans Unreal 5.9, sans y être affichés.

**Les machines du serveur** (Constituer l'Asset Library AELYRA)
- Deux machines sur trois sont créées sur le vrai serveur : les ressources et le jeu.

**Le serveur multijoueur** (Construire le serveur multijoueur)
- 12 essais de bout en bout, dont 7 pannes brutales, sans personnage ni objet doublé ou perdu.

**Le chat vocal de proximité** (Ajouter le chat vocal de proximité)
- Relais, chiffrement et écoute essayés de la touche au casque, hors d'Unreal.

## Pull requests sans mission

- [PR 43](https://github.com/Micka420-collab/AELYRA/pull/43)
- [PR 60](https://github.com/Micka420-collab/AELYRA/pull/60)
- [PR 80](https://github.com/Micka420-collab/AELYRA/pull/80)
- [PR 84](https://github.com/Micka420-collab/AELYRA/pull/84)
- [PR 86](https://github.com/Micka420-collab/AELYRA/pull/86)
- [PR 87](https://github.com/Micka420-collab/AELYRA/pull/87)
- [PR 88](https://github.com/Micka420-collab/AELYRA/pull/88)
- [PR 89](https://github.com/Micka420-collab/AELYRA/pull/89)
