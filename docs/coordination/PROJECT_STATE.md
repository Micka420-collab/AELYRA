<!-- Écrite par `python -m tools.coordination --ecrire`. Modifier la fiche d'une mission, dans `missions`, jamais cette page. -->

# Où en est AELYRA

Relevé du 2 janvier 2027 à 07 h 33 UTC. `main` est à `89b714560f7b` : 24 séries de contrôles sur 24 au vert, 2 953 essais.

37 missions : 14 « Testé avec limitations », 10 « Implémenté mais non testé », 13 « En développement ».

## Ce qui est attendu au prochain lancement

Un attendu n'est jamais plus avancé que la mission la plus en retard dont il dépend.

| Attendu | État | Ce qui le retient | La prochaine action |
|---|---|---|---|
| Choisir et personnaliser l'un des cinq personnages | En développement | Les cinq héros de l'Arène | Prouver sur un corps qui marche, court, saute, esquive et attaque que ni la cape ni l'équipement ne le traversent. |
| Arriver sur le quai d'Oréa | En développement | Les scènes animées | Finir les plans de l'arrivée, puis la jouer dans Unreal. |
| Entrer dans des maisons détaillées | Implémenté mais non testé | La Maison Sauge et le logement | Corriger le toit, les ombres et l'usure, puis rejouer la maison entière dans Unreal et déposer le journal. |
| Voir une végétation que le vent fait bouger | En développement | Les objets, les plantes et les détails de la carte | Livrer un premier envoi au fil Unreal, l'érable et la lanterne d'abord. |
| Une lumière photoréaliste | En développement | La lumière, la mer et les matières photoréalistes du quai | Poser la mer, la jetée, la lumière et les matières, puis déposer les captures brutes pour la relecture de l'image. |
| Une ville vivante | En développement | Les habitants et la vie du quai | Ouvrir la pull request, puis mesurer la foule dans Unreal. |
| Le Titan et la ville haute à l'horizon | En développement | Les Titans et leurs villes | Livrer le corps lointain d'Ostrelle au fil Unreal, puis sa ville. |
| Des déplacements fluides | Implémenté mais non testé | Le port vivant : mouvement, sons, météo et habitants | Corriger la pluie et la brume, puis refaire les captures. |
| Des combats impressionnants | Implémenté mais non testé | Les effets, les gestes et les sons d'attaque | Passer l'épée au vermillon et au photoréalisme. |
| Une première scène de l'histoire | En développement | Les scènes animées | Finir les plans de l'arrivée, puis la jouer dans Unreal. |
| Un premier donjon jouable en entier, avec son boss et ses récompenses | En développement | Le premier donjon : Les Maillons d'Oréa | Finir l'entrée et la salle du boss, et passer le contrôle des pièces qui se traversent. |
| Des écrans propres à AELYRA | Implémenté mais non testé | Les écrans du jeu | Afficher les écrans dans Unreal, et déposer le journal de l'essai dans le dépôt. |
| Une physique crédible, où ni cape, ni équipement, ni décor ne se traversent | En développement | Les cinq héros de l'Arène | Prouver sur un corps qui marche, court, saute, esquive et attaque que ni la cape ni l'équipement ne le traversent. |

Ce qui se voit ou s'entend en jeu ne compte comme testé qu'avec un journal du moteur. Les essais joués hors du moteur sont cités quand même. Qui travaille à quoi, et où : [AGENT_REGISTRY.md](AGENT_REGISTRY.md).

## Carte, environnement et photoréalisme

| Mission | État | Preuves dans main |
|---|---|---|
| La bibliothèque des ressources et de leurs licences | Testé avec limitations | [140 essais au vert](https://github.com/Micka420-collab/AELYRA/actions/runs/53265662565)<br>« 11 textures conformes, 122 maillages conformes » ([LOT-QUAI-01.md](../../docs/production/LOT-QUAI-01.md)) |
| La carte d'Oréa, des terres et des Titans | Implémenté mais non testé | [42 essais au vert](https://github.com/Micka420-collab/AELYRA/actions/runs/53265662578)<br>« g++, clang++ et WebAssembly rendent la même empreinte » ([CARTE.md](../../docs/production/CARTE.md)) |
| La Maison Sauge et le logement | Implémenté mais non testé | [10 essais au vert](https://github.com/Micka420-collab/AELYRA/actions/runs/53263266958)<br>« Elle n'est pas encore posée sur le quai ni essayée dans un jeu compilé » ([MAISON_SAUGE_07.md](../../docs/production/MAISON_SAUGE_07.md)) |
| Les objets, les plantes et les détails de la carte | En développement |  |
| Le port vivant : mouvement, sons, météo et habitants | Implémenté mais non testé | [479 essais au vert](https://github.com/Micka420-collab/AELYRA/actions/runs/53263266910) |
| Le quai d'Oréa dans Unreal | Testé avec limitations | [43 contrôles dans l'éditeur Unreal](../../logs/orea/Quai-Maree.json), le 30 décembre 2026<br>[479 essais au vert](https://github.com/Micka420-collab/AELYRA/actions/runs/53263266910)<br>« 1 526 × 862 sur RTX 3070 Ti. Avant, 59,50 et 59,64 images/s. Après, 57,81, 58,07 et 57,74 images/s » ([OREA-QUAI.md](../../docs/OREA-QUAI.md)) |
| La lumière, la mer et les matières photoréalistes du quai | En développement |  |
| La comparaison du vrai jeu aux images de référence | En développement |  |
| Les Titans et leurs villes | En développement |  |

## Les cinq personnages

| Mission | État | Preuves dans main |
|---|---|---|
| Choisir, créer et nommer son personnage | En développement |  |
| L'atelier des personnages et le garde de cendre | Implémenté mais non testé | [335 essais au vert](https://github.com/Micka420-collab/AELYRA/actions/runs/53256560856) |
| Les cinq héros de l'Arène | En développement | [335 essais au vert](https://github.com/Micka420-collab/AELYRA/actions/runs/53256560856)<br>« sans point d'étoffe dans le corps au repos » ([HEROS.md](../../docs/production/HEROS.md)) |

## Animations, déplacements et combats

| Mission | État | Preuves dans main |
|---|---|---|
| Les classes et les règles du combat | Testé avec limitations | [220 essais au vert](https://github.com/Micka420-collab/AELYRA/actions/runs/53265662581)<br>« une référence en Python et un portage C++17 » ([COMBAT.md](../../docs/production/COMBAT.md)) |
| Les compétences : la Trame | Testé avec limitations | [220 essais au vert](https://github.com/Micka420-collab/AELYRA/actions/runs/53265662581)<br>[43 essais au vert](https://github.com/Micka420-collab/AELYRA/actions/runs/53265662577)<br>« Les règles, les cinq arbres, le serveur de zone et la page d'essai fonctionnent et sont testés ensemble. » ([COMPETENCES.md](../../docs/production/COMPETENCES.md)) |
| Les effets, les gestes et les sons d'attaque | Implémenté mais non testé | [16 essais au vert](https://github.com/Micka420-collab/AELYRA/actions/runs/53265662618) |
| Les déplacements et les combats en C++ dans Unreal | Testé avec limitations | [43 essais au vert](https://github.com/Micka420-collab/AELYRA/actions/runs/53265662577)<br>« 100 joueurs et 300 créatures demandent 0,8 ms par pas en médiane » ([JEU_UNREAL.md](../../docs/production/JEU_UNREAL.md))<br>[18 contrôles dans l'éditeur Unreal](../../logs/orea/Plugin-Aelyra.json), le 2 janvier 2027 |

## Histoire, scènes animées et monde vivant

| Mission | État | Preuves dans main |
|---|---|---|
| L'évolution visible, les tenues et l'expérience : les règles | Testé avec limitations | [99 essais au vert](https://github.com/Micka420-collab/AELYRA/actions/runs/53265662556)<br>« Modèle de serveur en mémoire, testé en Python » ([EVOLUTION.md](../../docs/production/EVOLUTION.md)) |
| Les habitants et la vie du quai | En développement |  |
| L'histoire, les quêtes et les noms | Testé avec limitations | [101 essais au vert](https://github.com/Micka420-collab/AELYRA/actions/runs/53265662583)<br>[contrôle au vert](https://github.com/Micka420-collab/AELYRA/actions/runs/53265662572) |
| La musique et les ambiances | Implémenté mais non testé | [94 essais au vert](https://github.com/Micka420-collab/AELYRA/actions/runs/53265662551) |
| La relecture de l'histoire et ses détails cachés | Testé avec limitations | [101 essais au vert](https://github.com/Micka420-collab/AELYRA/actions/runs/53265662583)<br>[PR 83](https://github.com/Micka420-collab/AELYRA/pull/83), relue par « Écrire l'histoire et les quêtes d'AELYRA » |
| Les scènes animées | En développement |  |
| Les sons du jeu | Implémenté mais non testé | [65 essais au vert](https://github.com/Micka420-collab/AELYRA/actions/runs/53249849084) |

## Donjons, monstres, objets et économie

| Mission | État | Preuves dans main |
|---|---|---|
| Les animaux, les montures et leur élevage | En développement |  |
| L'artisanat et l'amélioration des armes | Testé avec limitations | [598 essais au vert](https://github.com/Micka420-collab/AELYRA/actions/runs/53265662570)<br>[220 essais au vert](https://github.com/Micka420-collab/AELYRA/actions/runs/53265662581)<br>[43 essais au vert](https://github.com/Micka420-collab/AELYRA/actions/runs/53265662577)<br>« compare chaque réponse, chaque refus et l'état complet après chaque pas » ([ARTISANAT.md](../../docs/production/ARTISANAT.md)) |
| La boutique d'apparences | Testé avec limitations | [271 essais au vert](https://github.com/Micka420-collab/AELYRA/actions/runs/53265662647) |
| Les diamants | Testé avec limitations | [167 essais au vert](https://github.com/Micka420-collab/AELYRA/actions/runs/53265662563)<br>« la vitrine est fermée, aucun des quatorze objets n'est modélisé, et aucun paiement n'existe » ([DIAMANTS.md](../../docs/production/DIAMANTS.md)) |
| L'élevage, les domaines, les guildes, la banque et le marché | Testé avec limitations | [598 essais au vert](https://github.com/Micka420-collab/AELYRA/actions/runs/53265662570)<br>« 24 000 demandes au hasard » ([BANQUE.md](../../docs/production/BANQUE.md)) |
| Les monstres et les boss | Implémenté mais non testé | [335 essais au vert](https://github.com/Micka420-collab/AELYRA/actions/runs/53256560856) |
| Les monstres de la nuit | Implémenté mais non testé | [43 essais au vert](https://github.com/Micka420-collab/AELYRA/actions/runs/53265662577)<br>[42 essais au vert](https://github.com/Micka420-collab/AELYRA/actions/runs/53265662578)<br>« 227 km en deux nuits, aucune bête à plus de 2,2 m de sa place » ([NUIT.md](../../docs/production/NUIT.md))<br>[PR 51](https://github.com/Micka420-collab/AELYRA/pull/51), relue par « Relire tout le code d'AELYRA » |
| Les potions, les plats, les armes et les armures | En développement | [22 essais au vert](https://github.com/Micka420-collab/AELYRA/actions/runs/53246540999)<br>« cela fait 95 objets différents » ([OBJETS.md](../../docs/production/OBJETS.md)) |
| Le premier donjon : Les Maillons d'Oréa | En développement |  |

## Multijoueur, infrastructure et optimisation

| Mission | État | Preuves dans main |
|---|---|---|
| Les écrans du jeu | Implémenté mais non testé | [92 essais au vert](https://github.com/Micka420-collab/AELYRA/actions/runs/53265662607)<br>« Le jeu fournit aujourd'hui les données du journal et de l'inventaire » ([INTERFACES.md](../../docs/production/INTERFACES.md)) |
| Les machines du serveur | Testé avec limitations | [46 essais au vert](https://github.com/Micka420-collab/AELYRA/actions/runs/53265662566) |
| La page d'accueil du dépôt | Testé avec limitations | [36 essais au vert](https://github.com/Micka420-collab/AELYRA/actions/runs/53265662585)<br>[PR 40](https://github.com/Micka420-collab/AELYRA/pull/40), relue par « Relire tout le code d'AELYRA » |
| Le serveur multijoueur | En développement |  |
| Le chat vocal de proximité | En développement |  |
