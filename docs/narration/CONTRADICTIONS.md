# Contradictions à trancher

`AGENTS.md` demande une décision humaine pour toute contradiction avec le GDD. Le choix provisoire est celui qu'utilisent les textes de l'année entière. Aucun document existant n'a été modifié pour le faire passer, sauf le tableau de `DATA_V03.md` qui compte les lignes.

## À décider en premier

| # | Sujet | D'un côté | De l'autre | Choix provisoire | Pour changer |
|---|---|---|---|---|---|
| 1 | Nom des créatures | GDD, données et prototype : Titans | Récit de Micka : Primordiaux | « Titan » dans la bouche des habitants, « Primordial » dans les vieux textes | Deux valeurs dans `lexicon.json` pour les dialogues |
| 2 | Récompense des Murmures du quai | Image du journal : 500 or | Départ à 35 ou 40 or, quêtes de 10 à 80 or, maisons de 135 à 300 or | 50 or, avec les deux éclats et le plan de l'image. À 500 or, une seule quête paie n'importe quelle maison | `reward_gold` dans `quests.json` |
| 3 | Noms des trois héros | Le prototype reprend les noms et les modèles des packs Paragon | `ORIGINALITE.md` demande des personnages propres à AELYRA | Toumandre, Voltebrise et Arpemonde, et un nom inventé pour chaque habitant : voir [NOMS.md](NOMS.md) | Tranché par Micka le 30 décembre 2026, en deux temps : des noms inventés, puis « c'est des PNJ, pas des persos de joueurs ». On joue l'un des cinq héros de l'Arène, et l'on suit l'un des trois. Les identifiants `Kwang`, `Yin` et `Voyageur` ne changent pas |
| 4 | Première année | GDD : quatre livres (Dernier Pas, Cité sans Mémoire, Fièvre, Étoiles Mortes) | Récit : une année sur Oréa et la mémoire | Les quatre livres restent, avec Halmyre et la mémoire comme fil commun. Les livres III et IV, que le GDD laissait à écrire, le sont | `ARC_ANNEE_1.md`, puis les chapitres |

## Récit

| # | Sujet | D'un côté | De l'autre | Choix provisoire |
|---|---|---|---|---|
| 5 | Pourquoi Oréa s'arrête | GDD : Scellérac l'arrête pour épargner une vallée | Récit : quelqu'un l'enchaîne depuis la ville | Les deux. L'Ancre a huit cents ans, Scellérac l'a serrée. Le chapitre un montre son sceau, le chapitre deux son motif |
| 6 | « Première fois en huit cents ans » | Récit : un arrêt inédit | La formule suppose un arrêt plus ancien | L'arrêt ancien a eu lieu, et l'ordre de Toumandre l'a effacé |
| 7 | Âge de la Fracture | Récit : des millénaires | Récit : huit cents ans de marche. GDD : des millénaires de marche | Huit cents ans est la version officielle. Une date plus ancienne reste possible pour la Fracture |
| 8 | Géographie | GDD : les Titans parcourent un continent | Récit et prototype : océans, port et marées sur le dos d'un Titan | Oréa longe la côte et entre dans l'eau |
| 9 | Disparus | GDD : leurs proches les oublient | Récit : ils disparaissent, un enfant revient | Les deux. Ricochel revient, sa mère ne le reconnaît pas |
| 10 | Nombre de Titans | GDD et bible : sept | Le récit évoque une civilisation enfermée | Sept connus, un huitième caché. Il sort de l'eau à la fin du Livre I et regarde le ciel : c'est le titan inconnu du GDD |
| 11 | Oréa repart | GDD : migration à la fin du Livre I | Le choix du serveur peut renforcer l'ancrage | Tranché par Micka le 30 décembre 2026 : quatre autres Titans marchent sur la carte, en plus d'Oréa. Oréa reste donc arrêtée. Elle fait un seul pas, au lendemain de la tempête, et contourne le village de Lauze |
| 12 | Conséquences durables | GDD : aucun contenu rendu inaccessible | Récit : une cité peut tomber, un quartier être noyé | Conséquences visibles et réparables, scènes passées rejouables en chronique. Cindre peut se coucher, sans victime |
| 24 | Silhouette dans les étoiles | GDD : le titan inconnu regarde une silhouette dans les étoiles | Les étoiles mortes sont les balises des huit cités | Halmyre fixe un endroit vide entre deux étoiles. Au chapitre huit, on y rallume la balise d'Oréa, éteinte exprès |
| 25 | Contenu exclusif | GDD : les choix ne rendent aucun contenu inaccessible | 48 quêtes dépendent d'une voie, d'une conviction ou d'un vote, et un personnage en joue treize | Aucune n'est principale, et toutes paient pareil. Les autres se rejouent en chronique, à prévoir dans le moteur |
| 26 | Quatre Titans, ou huit | Demande de Micka : quatre Titans énormes se promènent sur la carte, avec une ville sûre sur le dos | GDD et récit : sept cités connues, et Halmyre | Tranché par Micka le 30 décembre 2026 : quatre marchent, en plus d'Oréa. Ce sont Ostrelle, Cindre, Vesperine et Aumelin. Tessane est couchée, Halmyre sous l'eau, Iléane au large. Aucune cité n'est retirée de l'histoire |
| 27 | Oréa, après l'année un | Oréa reste arrêtée toute l'année, à un pas près | À la seconde fête des marées, elle lève le pied, hésite, puis le pose | Question laissée ouverte pour l'année deux : repart-elle ? Aucune donnée n'en dépend |

## Systèmes

| # | Sujet | D'un côté | De l'autre | Choix provisoire |
|---|---|---|---|---|
| 13 | Héros, voie et origine | GDD et `q_first` : explorateur, artisan ou garde | Prototype et images : trois héros. Arène : cinq classes | Trois choix distincts. Le héros donne l'arme et le passé (`founders.json`), la voie dit qui tient la corde et change des étapes, l'origine colore un dialogue |
| 14 | Le mot « voie » | L'objectif de `q_first` disait « choisir une voie » pour l'origine | Le prototype l'employait pour le personnage | Réglé le 2 janvier 2027. « Voie » ne désigne plus que l'élément, foudre, vent ou marées. L'écran demande « Qui tiendra ta corde ? », et l'objectif de `q_first` est réécrit |
| 15 | Choix de tout le serveur | GDD : rien d'essentiel ne dépend du nombre de joueurs | Récit : tout le serveur doit participer | Objectif proportionnel aux présents et issue prévue pour un serveur vide |
| 16 | Date du Treizième Coup | `e_03` le place aux jours 63 à 69 | Il ouvre l'histoire au chapitre un | `q_bell` est jouable dès le début, `e_03` devient sa rediffusion |
| 17 | Lanternes | `e_06` : nuit des lanternes, jour 153 | Récit : lanternes à la fête des marées, jour 1 | Deux fêtes différentes |
| 18 | Fin d'événement | Les événements v0.3 rétablissent toujours la région | La tempête laisse une trace | `e_14` porte la valeur `server_choice_outcome`, à prévoir dans le moteur |
| 19 | Or de départ | `economy.json` : 40 | Prototype et images : 35 | Aucun des deux modifié |
| 20 | Deux « Cœurs » | GDD : Cœur d'Oréa, relique unique | Prototype : Cœur du quai, butin de départ | Aucun lien entre les deux. Renommer le second éviterait la confusion |
| 21 | Arme de Voltebrise | Prototype : fouet | Image de la voie : lame | Les dialogues ne nomment pas son arme |
| 22 | Gardien du quai | Image du journal : « le gardien du quai » | Prototype : Digueval, veilleur des écluses | Digueval tient les deux rôles |
| 23 | Gardes de cendre | Prototype : ennemis à vaincre, dont un au casque rouge | Rien n'explique leur origine | Anciens ancriers vidés de leurs souvenirs. Le Casque rouge est Luciolin, le frère de Lampyrelle |
| 28 | Achat de puissance contre argent réel | GDD : « Pas de pay-to-win », « Pas d’achat de puissance contre argent réel » | Demande de Micka : une boutique payante, dont les objets se revendent entre joueurs en monnaie du jeu | Tranché par Micka le 2 janvier 2027 : l'or de ces reventes n'achète que de l'apparence et du décor, l'équipement se gagne en jouant. Les diamants se gagnent en jouant ou s'achètent en euros, et leur vitrine ne contient elle aussi que de l'apparence et du décor. La phrase du GDD reste donc vraie. Détail dans `docs/production/BOUTIQUE.md`, avec le lot de la boutique. Aucun signe de niveau, d'ancienneté ou d'exploit n'est à vendre |
| 29 | Niveau maximal | GDD : « Les niveaux 1–60 sont une hypothèse, à valider par playtest ». `combat.json` : 60 | Aucun contenu de la première année ne dépasse le niveau 22 | 24 pour l'année un, dans `experience.json`. Les niveaux 25 à 60 restent libres pour les années suivantes |
| 30 | Tenue perdue à la mort | Demande de Micka : une apparence gagnée en jeu se perd à la mort, jamais une apparence achetée | Une perte définitive pousserait les plus forts à laisser leurs plus belles tenues au coffre | La tenue portée reste sur place. Qui la retrouve la reprend, sinon Faufiline la recoud contre de l'or et quelques jours. Celles de l'armoire ne risquent rien |
