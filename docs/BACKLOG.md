# Feuille de route

Une région jouable très aboutie vaut mieux que dix inachevées : le quai d'Oréa d'abord, puis la vue du Pont coupé et le premier donjon. L'état de chaque chantier, avec ses preuves, est dans [l'état de production](coordination/PROJECT_STATE.md).

## L'ordre des priorités

Fixé par le porteur du projet le 1er janvier 2027.

1. Carte, environnement et photoréalisme.
2. Les cinq personnages.
3. Animations, déplacements et combats.
4. Histoire, scènes animées et monde vivant.
5. Donjons, monstres, objets et économie.
6. Multijoueur, infrastructure et optimisation. Les écrans avancent avec elle.

Deux chantiers de priorités différentes avancent en même temps quand ils ne touchent pas aux mêmes fichiers.

## Les tickets de la préproduction

P0 = prototype ; P1 = vertical slice ; P2 = production/alpha. Les états sont [ceux de la production](coordination/README.md#les-six-états). Aucun ticket n'est « Validé » au 2 janvier 2027.

| ID | Priorité | Sujet | Critère d'acceptation | Dépendances | État | Écart au critère |
|---|---|---|---|---|---|---|
| AEL-001 | P0 | Initialiser dépôt et conventions | visibilité choisie, main protégée, CI données | aucune | Testé avec limitations | La protection de `main` n'est pas activée |
| AEL-002 | P0 | Spike moteurs UE/Godot | même scène sur PC cible, mesures CPU/GPU/RAM | 001 | Non commencé | Le jeu est sur Unreal 5.9 sans cette comparaison |
| AEL-003 | P0 | Prototype déplacement et caméra | clavier/souris remappables, caméra stable | 002 | Implémenté mais non testé | Touches écrites dans le code, pas encore modifiables |
| AEL-004 | P0 | Combat autoritaire | serveur valide coups, portée et cadence | 003 | Testé avec limitations | Essayé hors d'Unreal, sans serveur dédié |
| AEL-005 | P0 | Inventaire et coffre | propriété unique, reprise après crash | 001 | Testé avec limitations | Rien n'est enregistré sur disque, par décision : la reprise attend |
| AEL-006 | P0 | Mort et sceau | conservation coffre et niveau ; consommation unique | 004,005 | En développement | Dans la PR 42 |
| AEL-007 | P0 | Zones protégées | pas de dégâts PvP en zone sûre, risque annoncé | 004,006 | Testé avec limitations | Essayé dans le modèle Python, pas encore dans le jeu en C++ |
| AEL-008 | P0 | Benchmark scène dense | p95 frame time et mémoire mesurés sur deux PC | 002,004 | En développement | Un seul PC mesuré, et dans l'éditeur |
| AEL-009 | P1 | Graphe de quête | états et récompenses idempotents, reprise | 005 | Testé avec limitations | La reprise après une panne attend la sauvegarde |
| AEL-010 | P1 | Maison instanciée | achat en or, coffre, invitation | 005 | Testé avec limitations | Modèle en mémoire ; dans Unreal, l'achat passe par le prototype |
| AEL-011 | P1 | Économie | transaction concurrente, solde non négatif, pas de duplication | 005 | Testé avec limitations | Modèle en mémoire, pas encore sur le serveur |
| AEL-012 | P1 | Titan mobile | repères locaux stables, transition testée | 002,003 | En développement | La ronde est calculée ; marcher sur un Titan qui avance n'est pas essayé |
| AEL-013 | P1 | Donjon et compagnons | seul/coop, boss exigeant, sauvegarde | 004,009 | En développement | Règles des douze donjons essayées ; aucun ne se joue dans Unreal |
| AEL-014 | P1 | Événements 365 jours | simulation sans blocage 0/1/20/100 joueurs | 009 | Testé avec limitations | Simulé avec des joueurs artificiels |
| AEL-015 | P1 | Chat et modération | mute, blocage, permissions, vocal opt-in | 001 | En développement | La voix est dans la PR 48 ; aucun chat écrit |
| AEL-016 | P1 | Bestiaire 3D | 3 modèles, LODs, animation et budgets mesurés | 002 | En développement | Deux modèles dans `main`, jamais mesurés dans Unreal |
| AEL-017 | P2 | Marché et Cœur d'Oréa | échange atomique, unicité selon règle, domaine transférable | 010,011 | En développement | L'objet unique n'est encore que dans les données |
| AEL-018 | P2 | Météo, faune, alchimie | événements bornés, services essentiels maintenus | 014 | En développement | Météo du quai dans l'éditeur, recettes essayées ; la faune manque |
| AEL-019 | P2 | Année narrative | 4 arcs écrits, assets et tests complets avant lancement | 009,014 | En développement | Textes écrits et règles essayées ; lieux, modèles et sons manquent |
| AEL-020 | P2 | Charge/ops | soak, restore, rollback, modération et coûts CCU | 004,011,014 | En développement | Les machines sont dans la PR 41 ; ni charge ni restauration mesurées |
