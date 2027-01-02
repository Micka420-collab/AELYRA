# AELYRA — Contrat de données v0.3

## Objectif
Passer d'un GDD narratif à un référentiel exploitable par des agents et des développeurs. Les données de ce lot sont des hypothèses de design, ni des assets finaux ni du gameplay implémenté. Le GDD et les décisions humaines priment. Les identifiants de catalogue v0.2 sont conservés. Une valeur null signifie « à produire/arbitrer », jamais « déjà disponible ».

## Référentiels
| Fichier | Lignes métier | Propriétaire proposé |
|---|---:|---|
| items.json | 263 | économie/inventaire |
| zones.json | 30 | world/level design |
| creatures.json | 79 | faune/IA |
| npcs.json | 65 | narration |
| quests.json | 160 | narration/quest engine |
| recipes.json | 118 | économie/artisanat |
| events.json | 16 | world engine |
| abilities.json | 40 | combat |
| economy.json | 1 | backend/économie |
| quest_scripts/ (un fichier par chapitre) | 160 | narration/quest engine |
| chapters.json | 8 | narration |
| names.json | 13 | narration |
| factions.json | 3 | narration |
| server_choices.json | 4 | world engine |
| world_state.json | 15 | world engine |
| dungeon_stories.json | 12 | narration (combat, difficulté et butin dans dungeons.json) |
| missions.json | 97 | narration (tableau de la semaine, règles en tête du fichier) |
| meetings.json | 54 | narration (rencontres qui remplacent l'imprévu d'une mission déjà faite) |
| ruins.json | 36 | narration (stèles, cœurs et indices ; les lieux sont dans la carte) |
| titans.json | 8 | narration (fiches des huit cités ; trajets et horaires sont dans la Ronde) |
| crossings.json | 10 | narration (scènes quand deux villes se croisent) |
| story_requests.json | 35 | narration vers combat, montures et apparences |
| lexicon.json | 1 | narration/localisation |
| classes.json | 5 (et 3 voies) | combat |
| founders.json | 5 héros (et 3 guides) | narration (textes du choix du personnage) |
| combat.json | 1 | combat |
| equipment.json | 58 | combat/économie |
| creature_combat.json | 61 | combat/IA |
| loot_tables.json | 60 | économie/butin |
| dungeons.json | 12 | combat/level design |
| mounts.json | 16 espèces | élevage |
| breeding.json | 1 | élevage |
| food.json | 1 | élevage/artisanat |
| estate.json | 1 | logement/guildes |
| estate_plots.json | 37 | logement/level design |
| rarities.json | 25 | élevage/événements |
| voice.json | 1 | social/réseau |
| paid_shop.json | 66 (et 6 ateliers) | boutique ([règles](BOUTIQUE.md)) |
| experience.json | 13 gains | progression (la table `lift` est calculée) |
| evolution.json | 9 plaques, 12 exploits, 43 titres | progression/personnages |
| outfits.json | 26 tenues, 55 allures | progression/personnages |

Les modèles 3D référencés ne sont pas déclarés intégrés à Unreal. Les assets sans identifiant nécessitent une fiche art. Les dialogues des quatre arcs sont écrits en français (`quest_scripts/`, `dungeon_stories.json`, `missions.json`) ; leur traduction et leur mise en scène dans Unreal restent à faire. Les tables de butin (`loot_tables.json`) sont des hypothèses de simulation. Aucun taux de drop définitif ni capacité de serveur n'est fixé.

## Règles d'intégration
- IDs ASCII stables, noms affichés traduisibles; ne jamais réutiliser un ID supprimé. Versions de schéma explicites; migrer les sauvegardes avant changement incompatible.
- Importer JSON dans des DataTables/DataAssets ou générer les artefacts UE par un outil versionné. Le serveur lit une version immuable signée/contrôlée au démarrage; les clients n'arbitrent ni combat ni inventaire.
- Valider les références, cycles de quêtes, quantités, types et zones avant publication. Les valeurs économiques et statistiques passent ensuite par playtests; ne pas transformer ces seeds en équilibrage définitif.
- Les objets de quête réémissibles ne permettent pas de dupliquer des récompenses; le Cœur utilise une transaction unique par monde, non une récompense standard. La quête raid reste optionnelle dans l'histoire.
- Les événements de calendrier ne sont pas une simulation complète: leur activation dépend des arcs; si l'arc est retardé, archiver l'événement après activation. Exception : les quatre événements qui portent un vote (`calendar_always`) s'ouvrent et se ferment toujours à leur date, avec les bulletins reçus, car la fin de l'année attend leur issue. Aucun service essentiel fermé. Le calendrier fixe 365 jours, mais l'achèvement des histoires nécessite une vraie machine d'états.
- Pour chaque modification: issue, branche, PR, validation automatique et humaine, relevé de performance si applicable.

## Prototype proposé
Zone refuge + sentiers + pli + galerie. Deux joueurs, trois familles d'armes, coffre, inventaire, risque explicite, trois créatures et premières quêtes. Pas de raid, marché global, année complète ni IA générative en runtime dans le premier build.

## Économie et performance
Simuler acquisition et destruction d'or, acheter/vendre simultanément, tenter une double récompense, crash et reconnexion; vérifier conservation du ledger. Cibles héritées: 900p/30 FPS GTX 1050 Ti, 1080p/60 FPS GTX 1660, tick serveur 20 Hz. Mesures uniquement sur builds réels. Budgets de maillages indicatifs; mémoire/LOD/animation à contrôler. Profil faible sans Lumen/Nanite imposés.

## Répartition agents
Data steward: IDs, intégrité, migrations; gameplay: abilities; world: zones/events; narrative: NPC/quests; economy: items/recipes; art: catalogue et modèles; QA indépendant: validation et scénarios. Ne pas modifier le même fichier binaire simultanément; verrouiller via workflow Git LFS/Anchorpoint vérifié. Code Mode/CLI local et catalogue JSON suffisent au prototype; MCP optionnel si bénéfice démontré.

## Vérification
`python tools/validate_data_v03.py` contrôle les référentiels. `python -m tools.story.check` contrôle les scripts de quêtes et parcourt tous les choix de l'année ([format et état du monde](../narration/ETAT_DU_MONDE.md)). `python -m tools.combat.check` contrôle les classes, techniques, équipements et tables de butin ([combat](COMBAT.md)). Le workflow dédié exécute ce script en PR et push. Une validation structurelle réussie ne valide pas les mécaniques, les performances, les assets ni la sécurité du serveur.
