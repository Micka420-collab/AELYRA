# Backlog de préproduction

| ID | Priorité | Sujet | Critère d'acceptation | Dépendances |
|---|---|---|---|---|
| AEL-001 | P0 | Initialiser dépôt et conventions | visibilité choisie, main protégée, CI données | aucune |
| AEL-002 | P0 | Spike moteurs UE/Godot | même scène sur PC cible, mesures CPU/GPU/RAM | 001 |
| AEL-003 | P0 | Prototype déplacement et caméra | clavier/souris remappables, caméra stable | 002 |
| AEL-004 | P0 | Combat autoritaire | serveur valide coups, portée et cadence | 003 |
| AEL-005 | P0 | Inventaire et coffre | propriété unique, reprise après crash | 001 |
| AEL-006 | P0 | Mort et sceau | conservation coffre et niveau ; consommation unique | 004,005 |
| AEL-007 | P0 | Zones protégées | pas de dégâts PvP en zone sûre, risque annoncé | 004,006 |
| AEL-008 | P0 | Benchmark scène dense | p95 frame time et mémoire mesurés sur deux PC | 002,004 |
| AEL-009 | P1 | Graphe de quête | états et récompenses idempotents, reprise | 005 |
| AEL-010 | P1 | Maison instanciée | achat en or, coffre, invitation | 005 |
| AEL-011 | P1 | Économie | transaction concurrente, solde non négatif, pas de duplication | 005 |
| AEL-012 | P1 | Titan mobile | repères locaux stables, transition testée | 002,003 |
| AEL-013 | P1 | Donjon et compagnons | seul/coop, boss exigeant, sauvegarde | 004,009 |
| AEL-014 | P1 | Événements 365 jours | simulation sans blocage 0/1/20/100 joueurs | 009 |
| AEL-015 | P1 | Chat et modération | mute, blocage, permissions, vocal opt-in | 001 |
| AEL-016 | P1 | Bestiaire 3D | 3 modèles, LODs, animation et budgets mesurés | 002 |
| AEL-017 | P2 | Marché et Cœur d'Oréa | échange atomique, unicité selon règle, domaine transférable | 010,011 |
| AEL-018 | P2 | Météo, faune, alchimie | événements bornés, services essentiels maintenus | 014 |
| AEL-019 | P2 | Année narrative | 4 arcs écrits, assets et tests complets avant lancement | 009,014 |
| AEL-020 | P2 | Charge/ops | soak, restore, rollback, modération et coûts CCU | 004,011,014 |

P0 = prototype ; P1 = vertical slice ; P2 = production/alpha. Aucun ticket n'est déclaré réalisé à ce stade.
