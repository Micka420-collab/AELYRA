<!-- Écrite par `python -m tools.coordination --ecrire`. Modifier la fiche d'une mission, dans `missions`, jamais cette page. -->

# Où en est AELYRA

Relevé du 2 janvier 2027 à 03 h 10 UTC. `main` est à `783a07eef5f0` : 18 séries de contrôles sur 18 au vert, 2 135 essais.

36 missions : 9 « Testé avec limitations », 9 « Implémenté mais non testé », 18 « En développement ».

## Ce qui est attendu au prochain lancement

Un attendu n'est jamais plus avancé que la mission la plus en retard dont il dépend.

| Attendu | État | Ce qui le retient | La prochaine action |
|---|---|---|---|
| Choisir et personnaliser l'un des cinq personnages | En développement | Les cinq héros de l'Arène | Modeler le Bretteur des Plis : tête et visage, corps, cheveux, tenue en pièces, Lame de Suture. |
| Arriver sur le quai d'Oréa | En développement | Les scènes animées | Finir les plans de l'arrivée, puis la jouer dans Unreal. |
| Entrer dans des maisons détaillées | En développement | La Maison Sauge et le logement | Faire relire la PR 57. |
| Voir une végétation que le vent fait bouger | En développement | Les objets, les plantes et les détails de la carte | Livrer un premier envoi au fil Unreal, l'érable et la lanterne d'abord. |
| Une lumière photoréaliste | En développement | La lumière, la mer et les matières photoréalistes du quai | Poser la mer, la jetée, la lumière et les matières, puis déposer les captures brutes pour la relecture de l'image. |
| Une ville vivante | En développement | Les habitants et la vie du quai | Ouvrir la pull request, puis mesurer la foule dans Unreal. |
| Le Titan et la ville haute à l'horizon | En développement | Les Titans et leurs villes | Livrer le corps lointain d'Ostrelle au fil Unreal, puis sa ville. |
| Des déplacements fluides | Implémenté mais non testé | Les déplacements et les combats en C++ dans Unreal | Déposer dans le dépôt le journal des essais joués dans Unreal. |
| Des combats impressionnants | Implémenté mais non testé | Les effets, les gestes et les sons d'attaque | Passer l'épée au vermillon et au photoréalisme. |
| Une première scène de l'histoire | En développement | Les scènes animées | Finir les plans de l'arrivée, puis la jouer dans Unreal. |
| Un premier donjon jouable en entier, avec son boss et ses récompenses | En développement | Le premier donjon : Les Maillons d'Oréa | Finir l'entrée et la salle du boss, et passer le contrôle des pièces qui se traversent. |
| Des écrans propres à AELYRA | Implémenté mais non testé | Les écrans du jeu | Afficher les écrans dans Unreal, et déposer le journal de l'essai dans le dépôt. |
| Une physique crédible, où ni cape, ni équipement, ni décor ne se traversent | En développement | Les cinq héros de l'Arène | Modeler le Bretteur des Plis : tête et visage, corps, cheveux, tenue en pièces, Lame de Suture. |

Ce qui se voit ou s'entend en jeu ne compte comme testé qu'avec un journal du moteur. Les essais joués hors du moteur sont cités quand même. Qui travaille à quoi, et où : [AGENT_REGISTRY.md](AGENT_REGISTRY.md).

## Carte, environnement et photoréalisme

| Mission | État | Preuves dans main |
|---|---|---|
| La bibliothèque des ressources et de leurs licences | Testé avec limitations | [139 essais au vert](https://github.com/Micka420-collab/AELYRA/actions/runs/53239572491)<br>« 11 textures conformes, 122 maillages conformes » ([LOT-QUAI-01.md](../../docs/production/LOT-QUAI-01.md)) |
| La carte d'Oréa, des terres et des Titans | Implémenté mais non testé | [30 essais au vert](https://github.com/Micka420-collab/AELYRA/actions/runs/53239572495)<br>« g++, clang++ et WebAssembly rendent la même empreinte » ([CARTE.md](../../docs/production/CARTE.md)) |
| La Maison Sauge et le logement | En développement |  |
| Les objets, les plantes et les détails de la carte | En développement |  |
| Le port vivant : mouvement, sons, météo et habitants | Implémenté mais non testé | [468 essais au vert](https://github.com/Micka420-collab/AELYRA/actions/runs/53234338276) |
| Le quai d'Oréa dans Unreal | Testé avec limitations | [43 contrôles dans l'éditeur Unreal](../../logs/orea/Quai-Maree.json), le 30 décembre 2026<br>[468 essais au vert](https://github.com/Micka420-collab/AELYRA/actions/runs/53234338276)<br>« 1 526 × 862 sur RTX 3070 Ti. Avant, 59,50 et 59,64 images/s. Après, 57,81, 58,07 et 57,74 images/s » ([OREA-QUAI.md](../../docs/OREA-QUAI.md)) |
| La lumière, la mer et les matières photoréalistes du quai | En développement |  |
| La comparaison du vrai jeu aux images de référence | En développement |  |
| Les Titans et leurs villes | En développement |  |

## Les cinq personnages

| Mission | État | Preuves dans main |
|---|---|---|
| Choisir, créer et nommer son personnage | En développement |  |
| L'atelier des personnages et le garde de cendre | Implémenté mais non testé | [274 essais au vert](https://github.com/Micka420-collab/AELYRA/actions/runs/53231032663) |
| Les cinq héros de l'Arène | En développement |  |

## Animations, déplacements et combats

| Mission | État | Preuves dans main |
|---|---|---|
| Les classes et les règles du combat | Testé avec limitations | [105 essais au vert](https://github.com/Micka420-collab/AELYRA/actions/runs/53239572602)<br>« une référence en Python et un portage C++17 » ([COMBAT.md](../../docs/production/COMBAT.md)) |
| Les compétences : la Trame | En développement |  |
| Les effets, les gestes et les sons d'attaque | Implémenté mais non testé | [14 essais au vert](https://github.com/Micka420-collab/AELYRA/actions/runs/53236665755) |
| Les déplacements et les combats en C++ dans Unreal | Implémenté mais non testé | [23 essais au vert](https://github.com/Micka420-collab/AELYRA/actions/runs/53239572497)<br>« 100 joueurs et 300 créatures demandent 0,8 ms par pas en médiane » ([JEU_UNREAL.md](../../docs/production/JEU_UNREAL.md)) |

## Histoire, scènes animées et monde vivant

| Mission | État | Preuves dans main |
|---|---|---|
| Les habitants et la vie du quai | En développement |  |
| L'histoire, les quêtes et les noms | Testé avec limitations | [85 essais au vert](https://github.com/Micka420-collab/AELYRA/actions/runs/53239572579)<br>[contrôle au vert](https://github.com/Micka420-collab/AELYRA/actions/runs/53239572529) |
| La musique et les ambiances | Implémenté mais non testé | [65 essais au vert](https://github.com/Micka420-collab/AELYRA/actions/runs/53239572494) |
| La relecture de l'histoire et ses détails cachés | En développement |  |
| Les scènes animées | En développement |  |
| Les sons du jeu | Implémenté mais non testé | [28 essais au vert](https://github.com/Micka420-collab/AELYRA/actions/runs/53239454231) |

## Donjons, monstres, objets et économie

| Mission | État | Preuves dans main |
|---|---|---|
| Les animaux, les montures et leur élevage | En développement |  |
| L'artisanat et l'amélioration des armes | En développement |  |
| La boutique d'apparences | Testé avec limitations | [268 essais au vert](https://github.com/Micka420-collab/AELYRA/actions/runs/53239572493) |
| Les diamants | En développement |  |
| L'élevage, les domaines, les guildes, la banque et le marché | Testé avec limitations | [450 essais au vert](https://github.com/Micka420-collab/AELYRA/actions/runs/53239572515)<br>« 24 000 demandes au hasard » ([BANQUE.md](../../docs/production/BANQUE.md)) |
| Les monstres et les boss | Implémenté mais non testé | [274 essais au vert](https://github.com/Micka420-collab/AELYRA/actions/runs/53231032663) |
| Les monstres de la nuit | Testé avec limitations | [23 essais au vert](https://github.com/Micka420-collab/AELYRA/actions/runs/53239572497) |
| Les potions, les plats, les armes et les armures | En développement |  |
| Le premier donjon : Les Maillons d'Oréa | En développement |  |

## Multijoueur, infrastructure et optimisation

| Mission | État | Preuves dans main |
|---|---|---|
| Les écrans du jeu | Implémenté mais non testé | [74 essais au vert](https://github.com/Micka420-collab/AELYRA/actions/runs/53239572535)<br>« Le jeu fournit aujourd'hui les données du journal et de l'inventaire » ([INTERFACES.md](../../docs/production/INTERFACES.md)) |
| Les machines du serveur | Testé avec limitations | [42 essais au vert](https://github.com/Micka420-collab/AELYRA/actions/runs/53239572484) |
| La page d'accueil du dépôt | Testé avec limitations | [36 essais au vert](https://github.com/Micka420-collab/AELYRA/actions/runs/53239572489)<br>[PR 40](https://github.com/Micka420-collab/AELYRA/pull/40), relue par « Relire tout le code d'AELYRA » |
| Le serveur multijoueur | En développement |  |
| Le chat vocal de proximité | En développement |  |
