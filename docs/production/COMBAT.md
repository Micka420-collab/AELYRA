# Classes et combat, lot 1

Ce lot contient les règles, les données et deux moteurs qui donnent le même résultat : une référence en Python et un portage C++17. **Rien n'est branché ni testé dans Unreal.** Les valeurs sont des départs d'équilibrage, mesurés avec des joueurs artificiels.

## Les cinq classes

Une classe est une école d'arme. Elle se change hors combat et reste indépendante de la voie (Kwang, Yin, Voyageur) et de la faction.

| Classe | Arme | Rôle | Jauge |
|---|---|---|---|
| Bretteur des Plis | Épée | Protection, dégâts | Cadence |
| Brise-Strate | Hache | Dégâts, protection | Faille |
| Tisse-Écho | Bâton | Soin, soutien | Résonance |
| Nécromancien des Noms | Cloche | Dégâts, invocations | Noms |
| Archer des Courants | Arc | Dégâts à distance | Souffle |

Chaque classe a huit techniques, apprises du niveau 1 au niveau 10. Les techniques X et L de la voie s'y ajoutent, avec les délais, portées et recharges du prototype du quai.

## Le combat

- **Cible et mouvement.** On vise une cible, on se déplace librement. Incanter ralentit sans immobiliser.
- **Attaques annoncées.** Chaque attaque ennemie dessine sa zone avant de frapper. On esquive (0,35 s d'invulnérabilité), on sort de la zone, ou on interrompt quand c'est possible.
- **Garde parfaite.** Parer au dernier instant annule le coup, ébranle l'attaquant et ouvre la Riposte des Plis.
- **Posture.** Les coups lourds et les interruptions remplissent une barre. Pleine, l'ennemi est ouvert quelques secondes.
- **Accords.** Certaines techniques réagissent à l'état posé par un autre joueur. Jouer à plusieurs apporte plus que l'addition des dégâts.
- **Boss.** Phases, renforts et emballement. Un boss résiste aux contrôles, qui abîment sa posture à la place.
- **Entre joueurs.** Interdit par défaut. Le serveur décide à chaque coup, selon la zone et l'accord des coéquipiers : voir [les règles](ELEVAGE_ET_DOMAINES.md#dégâts-entre-coéquipiers).

## Améliorer ses techniques

Deux points par niveau, cinq rangs par technique, 6 % de puissance par rang. Au rang 3, on choisit une mutation parmi deux, qui change la façon de jouer la technique. Il y a 80 mutations. Les pièces légendaires modifient aussi une technique.

## Donjon : entrer seul, finir seul si l'on est très fort

La Galerie des Murmures accepte d'un à quatre joueurs et n'est jamais adoucie pour un joueur seul. Taux de réussite sur 40 essais par case ; l'adresse est la part des attaques annoncées que le joueur artificiel lit à temps.

| Groupe | Adresse 50 % | 75 % | 95 % |
|---|---:|---:|---:|
| Seul, niveau 8 rare | 0 % | 0 % | 2 % |
| Seul, niveau 10 épique | 2 % | 25 % | 60 % |
| Seul, niveau 12 légendaire | 25 % | 57 % | 95 % |
| Duo épée et bâton, niveau 8 rare | 82 % | 100 % | 100 % |
| Trio épée, bâton, arc, niveau 8 rare | 98 % | 100 % | 100 % |
| Trio sans soigneur, niveau 8 rare | 15 % | 85 % | 100 % |
| Trio peu équipé, niveau 6 | 0 % | 70 % | 100 % |
| Quatuor, niveau 8 rare | 95 % | 100 % | 100 % |

Ces joueurs ne sont pas des personnes. Les chiffres comparent des réglages ; ils ne prédisent pas une réussite réelle.

**Déséquilibre connu.** Seul au niveau 12, avec 75 % d'adresse, la hache réussit toujours et l'arc jamais (8 essais par classe). Une partie peut venir du pilotage artificiel. À vérifier avec de vraies personnes avant de toucher aux valeurs.

## Butin

Tirage personnel, côté serveur, une seule réclamation par ennemi vaincu. Sur 20 000 victoires simulées, le Veilleur d'Oubli donne une pièce rare dans 45 % des cas, épique dans 13 % et légendaire dans 1 %. Une garantie limite les longues séries sans pièce épique.

## Vérifier

```sh
python -m tools.combat.check        # données et références
python -m tools.combat.traces       # la référence n'a pas changé
python -m unittest discover -s tests/combat -t .
python -m tools.combat.simulate --runs 40

g++ -std=c++17 -O2 -fno-exceptions -fno-rtti -ffp-contract=off native/combat/*.cpp -o trace_test
./trace_test design/data tests/combat/traces.json
```

`tests/combat/traces.json` enregistre quatre combats complets, dont un duel entre coéquipiers. Le C++ les rejoue et compare positions, points de vie, jauge et suite aléatoire à chaque seconde. Après un changement de règle voulu, `python -m tools.combat.traces --write` les régénère, puis le C++ doit suivre.

## L'arène dans le navigateur

`python native/arena/build.py arene.html` compile le C++ en WebAssembly et produit une page autonome (demande `pip install ziglang==0.17.1`). Elle sert à essayer les classes, les améliorations et la Galerie. Les dessins sont provisoires et les compagnons sont artificiels.

## Passage dans Unreal

`native/combat` est une bibliothèque sans dépendance à Unreal, pas un module. Le prototype C++ local d'Astra (`engine/AelyraPrototype`) a été lu : une seule attaque, ni technique ni classe, donc aucune règle en double. Son schéma d'autorité serveur peut servir de point de départ. Ce qui reste à faire :

1. Un composant serveur qui possède un `Combat` par instance, vérifie que la connexion possède l'unité, puis transmet les intentions.
2. La collision et la navigation : ici le sol est plat. `line_of_sight` est le point d'entrée prévu pour la ligne de vue.
3. La réplication des positions, des incantations et des événements vers les clients, qui jouent animations et effets.
4. Une mesure de performance dans une vraie construction serveur.

Ne sont pas faits : points de reprise du donjon (présents dans les données seulement), sauvegarde des joueurs (exclue par décision du projet), animations et effets.

## Contradictions à trancher

| Sujet | D'un côté | De l'autre | Choix provisoire |
|---|---|---|---|
| Classes | GDD : classes ou builds libres, question ouverte | Micka : classes par arme | Classe liée à l'arme, changeable hors combat |
| Points de vie | Prototype du quai : 10 | Données : 100 | Échelle × 10, mêmes proportions |
| Taille du groupe | `zones.json` et `creatures.json` : Galerie solo et duo | Micka : à plusieurs, sauf joueur très fort | Donjon pensé pour trois, ouvert de un à quatre |
| Hache de départ | `strata_axe` est rare, niveau 5 | Il faut une hache au niveau 1 | Nouvelle `tide_axe` |
| Affinités | Prototype : vent et eau | GDD : ni vent ni eau | Yin utilise l'orage, le Voyageur le givre |
| Fouet et dague | Yin porte un fouet, `sap_dagger` existe | Aucune classe ne les utilise | Reportés à un prochain lot |
