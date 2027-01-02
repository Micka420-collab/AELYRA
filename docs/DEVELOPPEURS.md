# AELYRA, côté atelier

La [page d'accueil](../README.md) parle aux joueurs. Celle-ci parle à ceux qui construisent le jeu.

> [!NOTE]
> AELYRA est un MMORPG fantasy original, en préproduction. Ce dépôt contient ses règles, ses données, ses outils et ses essais. Il ne contient pas encore de jeu à lancer : la carte et les contenus lourds restent sur le poste de développement.

> [!WARNING]
> [`docs/narration`](narration) et `design/data/quest_scripts` racontent toute l'histoire de la première année, y compris la fin.

Où en est le jeu, qui fait quoi et ce qui le prouve : [l'état de production](coordination/README.md).

## Plan du dépôt

| Dossier | Contenu | À lire d'abord |
|---|---|---|
| [`design/data`](../design/data) | Toutes les données du jeu, en JSON : classes, quêtes, objets, montures, villes | [Contrat de données](production/DATA_V03.md) |
| [`design/world_rules.json`](../design/world_rules.json) | Les règles de conception que rien ne doit casser | [Game Design Document](GDD.md) |
| [`native`](../native) | Les règles en C++, sans moteur : combat, histoire, zone, monde, écrans | [Le jeu en C++ dans Unreal](production/JEU_UNREAL.md) |
| [`engine/Aelyra`](../engine/Aelyra) | Le projet Unreal 5.9 et son plugin | [Le jeu en C++ dans Unreal](production/JEU_UNREAL.md) |
| [`tools`](../tools) | Validateurs, générateurs et ateliers 3D | [Interfaces](production/INTERFACES.md), [personnages](../tools/personnages/README.md) |
| [`tests`](../tests) | Les essais, lancés à chaque pull request | [Lancer les essais](#lancer-les-essais) |
| [`assets`](../assets) | Fiches des ressources, licences et crédits, sans les fichiers lourds | [Asset Library](production/ASSET_LIBRARY.md), [catalogue visuel](../assets/README.md) |

## Lancer les essais

Depuis la racine du dépôt, avec Python 3.12. Ceux des écrans et de l'histoire demandent aussi Node, ceux qui compilent demandent g++, et ceux des personnages demandent Python 3.13, à cause de Blender.

| Domaine | Commandes |
|---|---|
| Données | `python tools/validate_design.py`<br>`python tools/validate_data_v03.py` |
| Combat | `python -m tools.combat.check`<br>`python -m unittest discover -s tests/combat -t .` |
| Élevage, domaines, banque | `python -m tools.estate.check`<br>`python -m unittest discover -s tests/estate -t .` |
| Diamants | `python -m tools.diamonds.check`<br>`python -m unittest discover -s tests/diamonds -t .` |
| Histoire | `python -m tools.story.check`<br>`python -m unittest discover -s tests/story -t .` |
| Monde et Ronde | `python -m unittest discover -s tests/world -t .` |
| Zone et plugin | `python -m unittest discover -s tests/zone -t .`<br>`python -m unittest discover -s tests/unreal -t .` |
| Écrans | `python -m tools.interface.fiche --check`<br>`python -m unittest discover -s tests/interface -t .` |
| Ressources | `python tools/asset_library/aelyra_assets.py valider`<br>`python -m unittest discover -s tools/asset_library/tests` |
| Personnages | `python -m pip install --require-hashes -r tools/personnages/requirements.txt`<br>`python -m unittest discover -s tools/personnages/tests` |
| Quai d'Oréa | `PYTHONPATH=tools/orea_01/runtime python -m unittest discover -s tools/orea_01/tests4` |
| Page d'accueil | `python -m tools.readme`<br>`python -m unittest discover -s tests/readme -t .` |
| État de production | `python -m tools.coordination`<br>`python -m unittest discover -s tests/coordination -t .` |

Les commandes exactes de la CI sont dans [`.github/workflows`](../.github/workflows). Chaque série se lance sur `pull_request`, et sur `push` seulement pour `main` : sinon tout est joué deux fois, et chacun attend deux fois plus longtemps.

## Contribuer

1. Lire [les règles des agents](../AGENTS.md) et [la méthode de travail à deux](production/COLLABORATION.md). Elles valent aussi pour les humains.
2. Une mission, une branche, une pull request. Jamais de push forcé sur `main`. Si l'état de la mission change, [sa fiche](coordination/README.md#tenir-sa-fiche) change dans la même pull request.
3. Le dépôt est public : aucun secret, aucune donnée privée, aucun fichier dont la licence interdit la publication, comme ceux de Fab.
4. Git LFS doit être installé avant d'ajouter un fichier Unreal ou Blender.
5. Une ressource n'entre qu'avec sa provenance, sa licence lue à la source et son essai : voir [l'Asset Library](production/ASSET_LIBRARY.md) et [la bible d'identité](production/ORIGINALITE.md).

## Toutes les pages

**Conception.** [Game Design Document](GDD.md), [feuille de route](BACKLOG.md), [préproduction](production/README.md), [premier sprint](production/SPRINT_01.md), [bible d'identité](production/ORIGINALITE.md), [rareté, voix et économie](production/RARETE_VOIX_ECONOMIE.md).

**Règles et moteurs.** [Classes et combat](production/COMBAT.md), [arbre de compétences](production/COMPETENCES.md), [élevage, domaines et guildes](production/ELEVAGE_ET_DOMAINES.md), [banque](production/BANQUE.md), [artisanat et trempe des armes](production/ARTISANAT.md), [données](production/DATA_V03.md), [jeu en C++](production/JEU_UNREAL.md), [interfaces](production/INTERFACES.md).

**Voix.** [Chat vocal de proximité, de groupe et de guilde](production/VOIX.md), [ce qui est gardé et ce qui ne l'est pas](production/VOIX_VIE_PRIVEE.md).

**Monnaies.** [Diamants](production/DIAMANTS.md).

**Images et 3D.** [Personnages et créatures](production/PERSONNAGES.md), [chaîne 3D](production/ASSET_PIPELINE.md), [décors du quai](production/LOT-QUAI-01.md), [feuillages et façades](production/LOT-FEUILLAGES-01.md), [Asset Library](production/ASSET_LIBRARY.md), [import des fichiers binaires](PUBLICATION.md).

**Oréa dans Unreal.** [Le quai](OREA-QUAI.md), [le choix de la voie](OREA-VOIES.md).

**Histoire, sans retour possible.** [L'arc de la première année](narration/ARC_ANNEE_1.md), [les Titans et leurs villes](narration/TITANS.md), [le format des quêtes](narration/ETAT_DU_MONDE.md).

## Premier jalon

Un village, un petit donjon, trois familles d'armes, un coffre, une mort à risque, un choix narratif. Objectifs à mesurer : 900p et 30 images par seconde sur GTX 1050 Ti, 1080p et 60 images par seconde sur GTX 1660.

Choix techniques : Unreal Engine 5, C++ et Blueprints ; serveur proposé en Rust et PostgreSQL ; Git LFS pour les fichiers lourds.

## Statut et droits

Tous droits réservés, voir [LICENSE](../LICENSE). Seuls les scripts qui appellent Blender sont sous GPL, parce que Blender le demande : leur première ligne le dit. Les ressources de tiers gardent leur licence, voir [les crédits](../assets/library/CREDITS.md).

## La page d'accueil

Le [README](../README.md) se joue : on compte cinq personnes sur un quai, l'une d'elles disparaît, et le texte n'en a jamais compté que quatre. GitHub retire les scripts et les styles, alors tout tient dans des images, des liens, des réponses à ouvrir et un commentaire que seule la source montre.

### D'où viennent les images

Chaque fichier de [`docs/readme`](readme) a sa ligne dans [`provenance.json`](readme/provenance.json) : origine, licence, outil et empreinte. Rien n'a été acheté.

| Image | Origine |
|---|---|
| La cité, de jour et de nuit | Tableau fourni par Micka, dont l'outil d'origine reste à préciser. Mouvement, nuit et titre calculés pour cette page, titre en [Cinzel](https://fonts.google.com/specimen/Cinzel) (licence OFL) |
| Le quai | Modélisé et rendu dans Blender pour cette page. Corps issus de [MPFB2](https://github.com/makehumancommunity/mpfb2) (CC0), vêtements, lanternes et ponton originaux, port repris du tableau de nuit |
| L'île qui marche | Les cartes du jeu, créations originales de l'atelier des interfaces, animées pour cette page |
| La Ronde | Dessinée par le code du jeu, [`tools/world/ronde.py`](../tools/world/ronde.py), avec les cartes du jeu et la police [Alegreya](https://fonts.google.com/specimen/Alegreya) (OFL) |
| Les objets et les lanternes | Icônes originales du jeu, produites par `tools/interface/art` |
| Le garde de cendre | Rendu Blender de [l'atelier des personnages](../tools/personnages/README.md) |
| Les deux captures | Éditeur Unreal, le 30 décembre 2026, recadrées et réduites, sans autre retouche. Le cadre ne montre aucun personnage. Les matières de tiers qui s'y voient sont créditées dans [`CREDITS.md`](../assets/library/CREDITS.md) |

Une image d'ambiance n'est jamais présentée comme une capture, et la légende le dit.

### La modifier

- **Un nombre** : il est compté dans `design/data`. La page peut en dire moins que le jeu, jamais plus. Ajouter une recette ou une quête ne bloque donc aucune PR : l'essai le signale, et `python -m tools.readme --corrige` met la page à jour quand on veut. En retirer une oblige à le faire. Deux nombres doivent rester exacts, parce que trop petits ils tromperaient aussi : les régions où l'on peut t'attaquer, et les villes qui marchent.
- **Une citation** : elle est mot pour mot dans les données. `python -m tools.readme` dit laquelle ne l'est plus.
- **Le commentaire caché** : la réponse « Cinq » mène à ses lignes par leur numéro. Ajouter une ligne plus haut décale le lien, et `--corrige` le recale.
- **Une image** : les scripts qui les refont sont dans les fichiers du projet, dossier `readme/atelier`, avec leur mode d'emploi. Puis `python -m tools.readme --corrige` met à jour les empreintes.
- **Le rendu** : GitHub est seul juge. Pousser une branche et ouvrir la page à l'adresse du commit, car l'adresse de la branche peut servir l'ancienne image pendant cinq minutes. Regarder en clair, en sombre et sur un téléphone.

### Les pièges déjà rencontrés

- **Thème choisi à la main.** Quand un lecteur impose le thème clair ou sombre, GitHub réécrit chaque `<source>` qui contient `prefers-color-scheme: dark`, avec l'espace, et perd le reste de la condition. Une condition composée s'écrit donc sans l'espace, `prefers-color-scheme:dark`.
- **Image animée jouée une seule fois.** ffmpeg ignore la longue durée de la dernière image. Elle est écrite après coup dans le fichier : le quai s'arrête dix heures sur ses quatre personnes.
- **Couleurs d'un AVIF.** Le filtre `av1_metadata` de ffmpeg vide la description du flux. ffmpeg relit encore le fichier, un navigateur le refuse. Les couleurs s'écrivent dans le conteneur, et l'essai vérifie que la description est là.
- **Icône dans un tableau.** Sur un téléphone, GitHub réduit une image de tableau jusqu'à 7 pixels pour faire de la place au texte. La case doit porter une largeur, celle de l'image plus 28, ce qu'un tableau Markdown ne sait pas dire : écrire le tableau en HTML.
- **Mouvement réduit.** Un lecteur qui coupe les animations reçoit des images fixes. La page se lit aussi sans aucune image.
