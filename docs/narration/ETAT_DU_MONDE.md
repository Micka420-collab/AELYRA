# Format des quêtes et état du monde

## Fichiers

| Fichier | Rôle |
|---|---|
| `design/data/quests.json` | Fiche de chaque quête, format v0.3 inchangé. Le statut `written_not_implemented` signale une quête scénarisée. |
| `design/data/quest_scripts/` | Étapes, dialogues, choix et variantes, un fichier par chapitre. Même identifiant que la fiche. Un champ absent garde sa valeur par défaut, définie dans `tools/story/data.py`. |
| `design/data/chapters.json` | Semaines, niveaux et question de chaque chapitre. |
| `design/data/names.json` | Les disparus, la trace qu'ils ont laissée et la quête qui rend leur nom. |
| `design/data/factions.json` | Convictions, limites et divisions des trois camps. |
| `design/data/server_choices.json` | Les quatre votes de l'année (la tempête, la phrase des lanternes, Cindre, la mémoire) : options, seuils et issues. |
| `design/data/founders.json` | Les cinq héros que l'on joue : leur passé, leur style, leur place dans la ville et leur lien avec Vadrille. |
| `design/data/world_state.json` | Compteurs du serveur que les quêtes font évoluer. |
| `design/data/lexicon.json` | Le mot affiché pour `{titan}` et `{titans}`. |
| `design/data/dungeon_stories.json` | Salles, boss, détails de la semaine et secrets des douze donjons. La difficulté et le butin sont dans `dungeons.json`, sous le même nom. |
| `design/data/missions.json` | Missions du tableau hebdomadaire, avec les règles du tableau en tête de fichier. |
| `design/data/meetings.json` | Rencontres qui remplacent l'imprévu d'une mission déjà vécue. |
| `design/data/ruins.json` | Stèle, cœur et voix des 36 ruines, avec les règles du carnet en tête de fichier. Les lieux et les noms viennent de la carte. |
| `design/data/titans.json` | Les huit cités : ce que l'on en sait, quand on l'apprend, et qui marche selon les votes. Les mots des habitants sont en tête de fichier. |
| `design/data/crossings.json` | Ce qui se dit quand deux villes se croisent, se suivent, ou s'arrêtent devant Oréa. Les horaires et les haltes sont dans la Ronde, avec la carte. |
| `design/data/story_requests.json` | Créatures, montures et apparences que l'histoire attend des autres lots. |

Les lignes v0.3 de `quests.json` gardent leur contenu. Seul leur statut change quand elles reçoivent un script.

## Une étape

`count` donne le nombre d'actions attendues. `when` limite une étape, une réplique ou une option. Les clés sont :

| Clé | Passe quand |
|---|---|
| `voie`, `lean` | le personnage suit l'une de ces voies, ou l'un de ces camps |
| `outcome` | l'une de ces issues a été votée |
| `not_outcome` | aucune de ces issues n'a été votée, y compris tant que le vote est ouvert |
| `undecided` | aucun de ces votes n'est tranché |
| `flag` | le personnage porte l'un de ces marqueurs |
| `not_flag` | il n'en porte aucun |

Toutes les clés d'une condition doivent passer. `undecided` et `not_outcome` servent à ce qui se joue avant comme après un vote : la quête du vote, les donjons et les missions. Une étape dont la condition ne passe pas est sautée.

`lean` est la conviction du moment (`none`, `oathkeepers`, `abyss_heirs`, `unbound`). `scene_moment` demande une ambiance que l'instance règle elle-même : le joueur n'attend jamais la nuit. `risk_notice` marque l'étape qui annonce la perte d'équipement, obligatoire avant toute zone à risque.

Chaque texte a une clé stable, par exemple `q_bell.clue.share_clue.r01`. La fonction `strings` de `tools/story/texts.py` les liste pour la traduction. Ne pas renuméroter une réplique déjà traduite.

## Ce que le moteur de référence garantit

`tools/story/engine.py` est une spécification exécutable, en mémoire. Il n'écrit aucun fichier. Son jumeau en C++, `native/story`, sert au serveur de zone : les deux rejouent `tests/story/traces.json` et doivent répondre la même chose, refus compris.

- Une commande nomme l'étape visée et le compteur qu'elle a sous les yeux. Un message rejoué, en avance ou en retard est refusé, sans double récompense.
- Un combat, une garde ou un donjon demande l'équipe de la quête (`group_min`). Le serveur compte les personnes qu'il a vues sur place ; une demande ne dit jamais combien elles étaient.
- Une option cachée est refusée même si un client l'envoie.
- Un refus ne modifie rien.
- Quand la semaine avance, qu'un vote est tranché, ou que l'on change de voie ou de camp, `refresh` remet chaque quête en cours sur une étape ouverte. Changer de voie au milieu de « Trois mensonges » ramène à la première étape de la nouvelle voie.
- Parmi les quêtes réservées qui s'excluent, la première finie paie. Les autres se jouent ensuite pour leur histoire, et le journal le dit avant de commencer.
- La quête d'un vote clos devient un récit : elle dit ce que la ville a décidé, paie comme les autres, et ne change plus aucun compteur.
- L'or et le nombre d'objets ne dépendent jamais d'un choix.

### La quête d'un vote

Le contrôle refuse une quête de vote qui n'a pas cette forme :

1. Le bulletin est une étape de choix, fermée avec le vote : `when` vaut `undecided` et le nom du vote.
2. L'étape suivante, et elle seule, s'ouvre avec les quatre issues. Chacune y a sa réplique : qui arrive trop tard entend ce que la ville a décidé.
3. Le journal (`summary_after`) a une note tant que le vote est ouvert, puis une par issue.
4. L'événement du vote s'ouvre et se ferme toujours à sa date (`calendar_always`). S'il était sauté, la fin de l'année ne s'ouvrirait jamais.

## Les donjons et leurs boss

Un donjon porte le même nom dans l'histoire et dans `dungeons.json`, avec un sous-titre à afficher en dessous (`subtitle`). Un boss a un seul identifiant et une seule fiche de combat, mais parfois deux noms :

- `quest_name` est le nom de la quête, où l'on affronte la personne elle-même. C'est celui de `creatures.json`.
- `name` est le nom de chaque semaine ensuite, où l'on affronte ce qui en est resté.
- Quand `quest_name` est absent, `name` sert toujours. Le contrôle refuse tout autre écart.

La ligne de secours d'une quête de donjon (`fallback`) ne promet que ce que fait le mode récit de `dungeons.json` : le même compagnon, après autant de défaites. Le contrôle compare les deux.

`tell` dit comment le boss se bat. Pour le Casque rouge, le Gardien de la chaîne, le Chœur noyé, l'Écho de la balise et le Premier Coup, le combat joue déjà cette règle. Pour les dix autres, il en reprend les mots et les gestes annoncés, mais pas la règle. Une proposition simple pour chacun, à écrire dans le champ `trait` de `creature_combat.json` et à régler en combat :

| Boss | Ce que le récit annonce | Règle proposée |
|---|---|---|
| `forget_watcher` | Il efface un allié. Ce que l'on nomme revient. | Une personne de l'équipe disparaît aux yeux des autres jusqu'à ce que quelqu'un vienne à trois mètres d'elle. |
| `thousand_faces` | L'équipe doit se partager les noms. | Une interruption ne compte que si elle vient d'une autre personne que la précédente. |
| `slope_mother` | Chaque œuf calé l'apaise. | Des œufs roulent vers le bord. Se placer dessus les arrête, et chaque œuf arrêté réduit sa puissance. |
| `lock_warden` | On ouvre plus de choses qu'il n'a de mains. | Trois leviers et deux mains : tenir les trois en même temps le laisse sans garde. |
| `absent_host` | Il grandit à chaque assiette refusée. | Une assiette partagée à deux ne blesse personne. Une assiette évitée le renforce. |
| `oath_clerk` | Il retire un mot et le geste qui va avec. | Une compétence se verrouille jusqu'à ce que deux personnes utilisent la même en moins d'une seconde. |
| `rust_knot` | Il ne pousse que si personne ne le regarde. | Il se soigne quand aucune personne debout n'est tournée vers lui. |
| `furnace_foreman` | Il refait ses gestes dans l'ordre. | Ses attaques suivent un ordre fixe, toujours le même, au lieu d'être choisies. |
| `last_vigil` | Un pas en avant, un pas en arrière, jamais trois. | Elle ne quitte pas son poste et ne poursuit personne au-delà de deux pas. |
| `bridge_keeper` | Il retire la planche où l'on va poser le pied. | Chaque planche tombée laisse un trou pour le reste du combat. |

Seul, une règle qui demande deux personnes se joue autrement : l'assiette et le mot se rendent avec une esquive réussie, l'allié effacé n'existe pas, et l'interruption compte toujours.

## Le tableau des missions

`tools/story/missions.py` affiche chaque semaine le même tableau pour tout le serveur. Il ne tire rien au hasard : à graine, semaine, issues et tableaux passés identiques, il rend le même résultat.

- La graine appartient au serveur. Un client ne la reçoit jamais, et elle n'entre jamais dans le dépôt : elle permettrait de prévoir toute l'année. Elle fait au moins 16 octets et se tire avec `secrets.token_hex(32)`.
- Le serveur garde les tableaux déjà affichés. Ajouter une mission en cours d'année ne change donc aucune semaine passée.
- Un vote peut vider une ville : l'issue le dit dans `server_choices.json`, champ `empties`, avec la liste des zones. Le tableau n'y affiche alors que les missions et les rencontres écrites pour une ville vide (lieu `deserted`). Le contrôle refuse une mission, une quête, un événement ou un donjon qui s'y jouerait ensuite sans le savoir. Une quête plus ancienne, jouée en chronique, n'est pas concernée.
- Une mission ne change ni un compteur du monde, ni un marqueur, ni un vote. L'or et les objets ne dépendent pas de la réponse donnée.

### Prendre, avancer, rendre

`tools/story/desk.py` est le comptoir du serveur. Il garde la semaine, les tableaux, les missions en cours et ce que chaque personne a rendu. Une demande de joueur ne fournit rien de tout cela : elle dit quelle mission, et le serveur dit qui il a vu.

| Commande | Ce qu'elle fait |
|---|---|
| `open(world)` | Affiche le tableau de la semaine, et referme les missions qu'un vote a rendues impossibles. À appeler dès le premier jour, puis quand la semaine avance et quand un vote est tranché. Avant la semaine 2, le tableau est vide. |
| `start(mission, équipe, états)` | Retient la semaine, la scène et l'équipe. Chaque personne remplit les conditions, toutes sont différentes, et personne n'a déjà cette mission en cours. |
| `advance(mission, présents, compteur)` | Compte une action vue par le serveur. Une mission à deux ou à quatre se fait ensemble : il faut ce nombre de personnes sur place. |
| `leave(mission, personne)` | Quitte l'équipe. Si elle devient trop petite avant la fin, la mission s'arrête ; une mission accomplie reste à rendre par les autres. |
| `finish(mission, réponses, états)` | Rend une mission accomplie, une seule fois, avec la réponse de chaque personne de l'équipe. |

- Une équipe compte quatre personnes au plus (`group_max`).
- Une mission commencée avant la fin de la semaine se rend ensuite, avec la semaine et la scène de son départ. Elle prend une des trois places payées de la semaine où on la rend.
- Qui a déjà rendu une mission cette semaine peut revenir aider quelqu'un qui ne l'a pas faite. L'aide n'est ni payée ni notée une deuxième fois.
- Le comptoir décide et l'économie paie : `tools/estate/missions.py` verse l'or et les objets, avec le même plafond par semaine.
- Ce comptoir existe en Python seulement. Le serveur de zone ne connaît pas encore les missions.

## Le carnet des ruines

`tools/story/ruins.py` rend ce qu'un personnage lit dans une ruine, selon sa voie, et remplit son carnet de quarante jours. Les ruines se lisent dans n'importe quel ordre et ne verrouillent aucune quête. Cinq pages manquent toujours : elles sont dans une étape de « Le sac derrière la porte ».

## Quand deux villes se croisent

`tools/story/titans.py` choisit la scène d'une passerelle. Il ne tire rien au hasard et ne garde rien en mémoire : on lui donne la semaine, les votes déjà clos et ce que chaque personne présente a déjà entendu.

- Il rend, dans l'ordre, la première scène qu'au moins une personne présente n'a pas entendue. S'il n'en reste pas, il ne rend rien, et le jeu se tait.
- Une scène est la même pour toute la passerelle. Elle ne dépend donc jamais d'une voie, d'une conviction ou d'un choix personnel.
- Une scène se ferme dès qu'une autre a changé ce que l'on y voit : la chaussure seule disparaît quand quelqu'un l'a mise. Qui arrive tard entend la suite, et ne fait jamais revenir en arrière le reste de la passerelle.
- Sur une même piste, les deux villes ne se rencontrent jamais : `at` dit laquelle des deux se tient à la halte.
- La fiche d'un Titan se remplit avec les quêtes. Une fiche dont personne n'a parlé n'est pas affichée, pour ne pas révéler qu'elle existe.
- Une marche peut réécrire une partie de la fiche tant qu'elle dure : ce que l'on voit de loin, le pas, la coutume, le marché, les maisons, la barque. La fiche ne dit donc jamais le contraire de ce que montre la carte.

Quand la table de la Ronde est présente, le contrôle compare les deux : mêmes villes en marche, mêmes zones, mêmes arrêts, et les paires qui ne se voient jamais sur la même piste.

## Lire l'année dans un navigateur

`python -m tools.story.page` construit le lecteur dans `build/lecteur`. C'est un outil de relecture, pas le jeu : on choisit un héros, puis la personne qui tient la corde, on joue les quêtes, on vote, on lit les ruines et l'on écoute les croisements, sans combat ni Unreal. On peut avancer d'un coup jusqu'à un chapitre, revenir en arrière et répondre autrement.

- La page n'appelle aucun service, apporte ses polices et ne garde rien quand on la ferme. Elle affiche les textes comme du texte, jamais comme du code.
- Ses règles sont celles du moteur de référence, portées en JavaScript. Un essai joue 24 années au hasard des deux côtés et compare chaque réplique, chaque tableau de missions, chaque fiche et chaque croisement.
- Un autre essai joue une année entière par voie en cliquant sur les vrais boutons. Il s'arrête au premier écran sans titre, au premier bouton vide et à la première donnée brute.
- Les espaces devant « ? », « ! », « : », « ; » et à l'intérieur des guillemets sont ordinaires dans les données et insécables à l'affichage. L'interface du jeu devra faire de même.
- Elle contient toute l'année. Ne la partager qu'avec qui peut lire la fin.

## Protéger l'histoire

Un texte livré avec le jeu finit par être lu. Le serveur envoie donc les répliques d'une étape quand elle s'ouvre, la stèle d'une ruine quand on la lit, et l'issue d'un vote quand il est clos. Les quêtes des semaines à venir ne quittent pas le serveur. Ce dépôt contient toute l'année : tant qu'il est public, la fin l'est aussi.

## État du monde nécessaire, à ne pas sauvegarder maintenant

La sauvegarde persistante attend que le jeu soit assez complet. Voici ce qu'elle devra contenir.

**Par personnage** : voie, conviction, marqueurs de choix, quêtes finies, étape en cours avec son compteur, clés de récompense déjà versées, missions rendues avec la semaine du départ, celle du retour, la scène et la réponse, ruines lues, scènes de croisement entendues.

**Par serveur** : les compteurs de `world_state.json`, les bulletins de chaque choix et le nombre de comptes actifs à l'ouverture, l'issue retenue et sa date, l'avancement des réparations, l'arc en cours, la graine du tableau, les tableaux déjà affichés, et les missions en cours avec leur semaine, leur scène, leur équipe et leur compteur.

**Règles à respecter le jour venu**

1. Un personnage alimente un compteur une seule fois par quête, avec la même clé que sa récompense.
2. La récompense et la contribution au monde sont validées dans la même transaction.
3. Un compte a un seul bulletin : le dernier déposé avant la clôture compte. La clôture est unique et rejouable après une panne avec le même résultat.
4. L'issue d'un choix est un fait historique. On ajoute des réparations, on ne réécrit pas l'issue.
5. Un arrivant tardif joue les scènes passées en chronique, sans modifier le monde.

En attendant, une session de prototype peut garder l'état en mémoire et montrer l'une des quatre issues sur demande.

## Choix du serveur

`resolve_choice` reçoit un bulletin par compte (son option ou aucune, et ses points de préparation) et `expected`, le nombre de comptes actifs.

1. Personne n'a rien préparé : issue de serveur vide.
2. On attend un quart des comptes actifs (`turnout_percent`), au moins un, et 3 points de chacun. Chaque préparation est plafonnée à 5. Sous 60 % de cet objectif : issue de ville mal préparée.
3. Sinon, l'option la plus votée l'emporte, une voix par compte.
4. Égalité ou abstention générale : issue d'égalité. Qui s'abstient prépare la ville comme les autres, et laisse les autres trancher.

Ce que le serveur doit lui donner :

- **Un bulletin par compte**, jamais par personnage. Les personnages d'un même compte partagent leur bulletin : le dernier déposé avant la clôture compte, et leurs points s'ajoutent sous le même plafond. Un compte s'écrit en minuscules, chiffres, tirets et soulignés, et d'une seule façon.
- **Les points.** Arriver à l'étape du vote en vaut un. Chaque quête ou mission finie pendant l'événement en vaut un de plus.
- **Les comptes actifs**, relevés une seule fois, à l'ouverture du vote : ceux qui ont fini une quête ou une mission dans les sept jours précédents.

L'objectif vient des comptes actifs et non des bulletins. Une personne de plus ne rend donc jamais la ville moins prête, même si elle vient seulement voter, et un compte qui n'a rien préparé ne change rien. Un petit serveur peut réussir, et quelques personnes ne décident pas pour une grande ville. Ces nombres sont des hypothèses à régler en test avec de vrais joueurs.

## Vérifier

```
python -m tools.story.check
python -m tools.story.render --check
python -m unittest discover -s tests/story -t .
```

Les essais du lecteur demandent Node.js. Sans lui, ils sont sautés.

Le premier contrôle joue toutes les voies et tous les choix, avec chaque quête annexe faite ou non, puis affiche une année de tableaux pour chaque histoire de serveur qui les change. Il échoue si une étape, une réplique, une option, une mission ou une rencontre ne peut jamais apparaître. Il ne juge ni le rythme, ni l'équilibrage, ni l'intégration dans Unreal.
