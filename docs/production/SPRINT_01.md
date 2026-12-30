# Sprint 01 — AELYRA v0.0.1
But: deux personnes sur réseaux différents se connectent à un village de test, avec un personnage, une créature proxy et une arme originale.
| Mission | Responsable proposé | Critère |
|---|---|---|
| S01-01 versions/outils | A | mêmes versions UE et compilateur sur deux PC |
| S01-02 Git LFS et verrouillage | B | conflit binaire simulé sans perte |
| S01-03 projet UE C++ | A | build client reproductible |
| S01-04 import proxies | B | tailles/pivots/collisions vérifiés |
| S01-05 serveur dédié | A | deux clients distants, aucune exposition DB |
| S01-06 interaction | A | déplacement, une attaque et état répliqué |
| S01-07 scène village | B | chemin sûr, zone de combat clairement distincte |
| S01-08 QA/perf | les deux | mesures packagées et bugs consignés |
Dépendances: 01/02 avant 03/04; 03 avant 05/06; 04 avant 07; 05–07 avant 08. Tester déconnexion/reconnexion, latence, perte réseau et collision. Aucun MMO complet ni économie persistante dans ce sprint. Sortie: un build versionné, une fiche de performance et une revue croisée. Ne pas déclarer le sprint terminé avant ces preuves.
