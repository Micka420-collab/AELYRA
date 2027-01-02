# Coups d’équipe des quinze boss : gestes et sons

Les règles, durées et forces viennent de `design/data/creature_combat.json`. Les gestes et les sons sont des propositions : garde ce qui sert, change le reste. Deux choses ne bougent pas : **la durée d’annonce** (le coup tombe à la fin, à l’image près) et **la lecture en une seconde** (les quatre formes ont le même dessin au sol et la même famille de son chez tous les boss).

## Les quatre formes

| Forme | Identifiant | Ce que l’équipe doit comprendre |
|---|---|---|
| **Partager** | `share` | Un cercle s’ouvre autour d’une personne. Le coup se divise entre toutes celles qui la rejoignent. Seule, elle prend tout. |
| **Encaisser** | `brunt` | Un coup énorme sur la personne qui retient le boss. Une classe de protection en prend moitié moins, une garde juste l’arrête. Un bouclier du soigneur aide. |
| **Refermer** | `farthest` | La personne la plus loin est touchée, quelle que soit sa place. Sa plaie se referme si sa vie remonte à 90 % en huit secondes. Sinon elle s’ouvre d’un coup. |
| **Briser** | `everyone` avec `ward` | Le boss se couvre d’un rempart et incante sept secondes. Tout le monde frappe. S’il cède, le boss reste ouvert. S’il tient, tout le monde est touché. |

Événements à écouter : `cast` (début du geste), `ability` (le coup part), `ward` et `ward_broken`, `wound` et `sewn`. Contre une personne seule, aucun de ces coups n’existe.

## Veilleur d’Oubli (`forget_watcher`)

| Coup | Forme | Annonce | Phrase ou signe | Geste | Son |
|---|---|---:|---|---|---|
| **Foule sans visage**<br>`ca_watch_crowd` | Partager | 3,4 s | cent masques se tournent vers une seule personne | Les masques des murs pivotent ensemble. Son corps ne bouge pas, sa tête fait un tour complet. | Un froissement de plâtre venu de partout, puis une foule qui inspire. |
| **Visage arraché**<br>`ca_watch_tear` | Refermer | 1,6 s | lance un masque à qui se tient le plus loin | Il s’arrache le visage d’un geste sec et le lance de côté, sans regarder. | Un tissu qui se déchire, à l’envers. Puis un cri étouffé derrière la personne visée. |

## Le Casque rouge (`red_helm`)

| Coup | Forme | Annonce | Phrase ou signe | Geste | Son |
|---|---|---:|---|---|---|
| **Compte à plusieurs mains**<br>`ca_counter_hands` | Partager | 3,4 s | tend quatre bras : « Comptez avec moi » | Quatre bras de fer sortent de l’armure l’un après l’autre et se referment en cercle. | Douze coups de chaîne, chacun un ton plus grave. Au dernier, tout s’arrête une demi-seconde. |

## L’hôte sans visage (`absent_host`)

| Coup | Forme | Annonce | Phrase ou signe | Geste | Son |
|---|---|---:|---|---|---|
| **La part de chacun**<br>`ca_host_cut` | Partager | 3,4 s | pose un plat énorme devant quelqu’un | Il soulève la cloche d’argent d’un plat immense et la pose devant quelqu’un. | Un couvercle qu’on lève. Des couverts, à toutes les places vides. |
| **« Tu pars déjà ? »**<br>`ca_host_leave` | Refermer | 1,6 s | regarde la personne la plus proche de la porte | Il se lève sans que sa chaise recule. Sa tête suit la personne près de la porte. | Une chaise qui grince. Une serrure qui se ferme, deux fois. |

## Le Greffier (`oath_clerk`)

| Coup | Forme | Annonce | Phrase ou signe | Geste | Son |
|---|---|---:|---|---|---|
| **Cachet de cire**<br>`ca_clerk_seal` | Encaisser | 2,4 s | fait couler la cire, puis lève le sceau | La cire coule de sa manche. Il attend qu’elle prenne, puis frappe. | La cire grésille. Le sceau tombe comme une dalle. |
| **Signer à plusieurs**<br>`ca_clerk_sign` | Partager | 3,4 s | tend sa plume : « Il faut tous vos noms. » | Il tend une plume trop lourde pour une seule main. | Une plume qui gratte. Chaque nom ajouté calme la page. |
| **Page sous clé**<br>`ca_clerk_page` | Briser | 7,0 s | s’enferme derrière une page et écrit le dernier mot | Une page grande comme un mur se plie autour de lui. On le voit écrire en ombre. | L’encre bout. Le grattement accélère jusqu’au point final, ou jusqu’à la déchirure. |

## Nœud de rouille (`rust_knot`)

| Coup | Forme | Annonce | Phrase ou signe | Geste | Son |
|---|---|---:|---|---|---|
| **Écharde**<br>`ca_knot_splinter` | Refermer | 1,6 s | une croûte se détache et siffle au loin | Une croûte se tend, blanchit, et part. | Un ressort qui lâche. Une goutte tombe. |
| **Croûte pleine**<br>`ca_knot_scab` | Briser | 7,0 s | se referme tout entier, et la ville retient son souffle | La rouille se referme comme une main. La salle entière se contracte. | Un battement de cœur énorme ralentit. Quand le rempart cède, il repart d’un coup. |

## Contremaître Coulefonte (`furnace_foreman`)

| Coup | Forme | Annonce | Phrase ou signe | Geste | Son |
|---|---|---:|---|---|---|
| **La presse**<br>`ca_foreman_press` | Encaisser | 2,4 s | abaisse le levier : une ombre carrée couvre quelqu’un | Il abaisse un levier. L’ombre carrée de la presse grandit sur une personne. | De la vapeur, trois crans de métal, puis la presse. |
| **Éclat de fonte**<br>`ca_foreman_spark` | Refermer | 1,6 s | un éclat rouge file au fond de la salle | Il crache dans le feu. Un éclat file au fond de la salle. | Un pétillement qui part loin. La brûlure siffle tant qu’elle n’est pas soignée. |
| **Porter le creuset**<br>`ca_foreman_crucible` | Partager | 3,4 s | lâche un creuset plein : « Attrapez ! » | Il lâche la poignée du creuset : « Attrapez ! » | L’équipe de nuit compte jusqu’à trois. Le métal liquide cogne contre la fonte. |

## L’Écho de la balise (`beacon_echo`)

| Coup | Forme | Annonce | Phrase ou signe | Geste | Son |
|---|---|---:|---|---|---|
| **Rétine brûlée**<br>`ca_beacon_burn` | Refermer | 1,6 s | braque la lentille sur la silhouette la plus loin | La lentille pivote d’un cran. Un trait blanc cherche la silhouette la plus loin. | Un cran de phare. Un son si aigu qu’on croit l’inventer. |
| **Lentille close**<br>`ca_beacon_lens` | Briser | 7,0 s | se replie dans le verre : la lumière monte | Il se replie dans le verre. Les ombres de tout le monde se mettent à bouger seules. | Un verre d’eau que l’on fait chanter, de plus en plus fort, jusqu’à se fendre. |

## Le Premier Coup (`first_knock`)

| Coup | Forme | Annonce | Phrase ou signe | Geste | Son |
|---|---|---:|---|---|---|
| **Tenir la porte**<br>`ca_knock_door` | Partager | 3,4 s | une porte s’ouvre derrière quelqu’un | Une porte s’ouvre derrière une personne. Il n’y a rien derrière, et ça tire. | Une poignée qui tourne. L’air de la salle part par la porte. |
| **Dans l’entrebâillement**<br>`ca_knock_gap` | Refermer | 1,6 s | une main passe, là où personne ne regarde | Une main passe par une porte entrouverte, là où personne ne regardait. | Un verrou, tout doucement. Puis trois ongles sur du bois. |

## La Dernière Veilleuse (`last_vigil`)

| Coup | Forme | Annonce | Phrase ou signe | Geste | Son |
|---|---|---:|---|---|---|
| **Quatre cent cinq lances**<br>`ca_vigil_pike` | Encaisser | 2,4 s | toutes les lances de la salle se tournent | Les quatre cent cinq lances des murs pivotent vers la même personne. | Un seul bruit : quatre cent cinq pointes qui s’abaissent en même temps. |
| **La relève**<br>`ca_vigil_relief` | Partager | 3,4 s | « Qui prend ma place ? » Elle tend sa lance à quelqu’un | Elle pose un genou à terre et tend sa lance, à bout de bras. | Un clairon fatigué, trois notes. La quatrième manque. |
| **Lettre jamais lue**<br>`ca_vigil_letter` | Refermer | 1,6 s | jette une lettre à la personne la plus loin | Elle sort une lettre de sa cuirasse, hésite, la jette. | Du papier mouillé. Une voix lit la première ligne et s’arrête. |

## Le Gardien du pont (`bridge_keeper`)

| Coup | Forme | Annonce | Phrase ou signe | Geste | Son |
|---|---|---:|---|---|---|
| **Tenir la planche**<br>`ca_keeper_hold` | Partager | 3,4 s | la planche plie sous quelqu’un | Une planche casse sous quelqu’un. Le Gardien regarde sans aider. | Le bois crie. Plus on est nombreux dessus, moins il crie. |
| **Clou rouillé**<br>`ca_keeper_nail` | Refermer | 1,6 s | lance un clou à la personne la plus loin | Il arrache un clou de la rambarde avec les dents et le lance. | Un clou tiré du vieux bois, long, désagréable. Puis plus rien. |
| **Couper le pont**<br>`ca_keeper_cut` | Briser | 7,0 s | s’abrite derrière les cordes et lève sa hache | Il s’enroule dans les cordes du pont et lève la hache, très lentement. | Les cordes se tendent l’une après l’autre. Le vent tombe. |

## Gardien des Mille Visages (`thousand_faces`)

| Coup | Forme | Annonce | Phrase ou signe | Geste | Son |
|---|---|---:|---|---|---|
| **Le visage du roi**<br>`ca_thousand_king` | Encaisser | 2,4 s | un seul visage grandit, et sourit | Mille masques s’écartent. Un seul reste, grandit, et sourit à la personne qui tient. | Une salle du trône vide. Une couronne posée sur du marbre. |
| **« Lequel est vrai ? »**<br>`ca_thousand_you` | Partager | 3,4 s | tous les visages prennent le tien | Tous les masques prennent le visage de la même personne. | Sa propre voix, dite par mille bouches, jamais tout à fait ensemble. |
| **Point qui lâche**<br>`ca_thousand_stitch` | Refermer | 1,6 s | arrache un fil à la personne la plus loin | Il tire un fil de sa poitrine. Il est relié à la personne la plus loin. | Un fil qu’on tend. Un point qui lâche, puis un autre. |
| **Mille masques clos**<br>`ca_thousand_veil` | Briser | 7,0 s | les masques se ferment autour de lui | Les masques se ferment en sphère autour de lui, tournés vers l’intérieur. | Mille voix baissent jusqu’au murmure. Briser la sphère rend le silence, enfin. |

## Le Gardien de la chaîne (`chain_warden`)

| Coup | Forme | Annonce | Phrase ou signe | Geste | Son |
|---|---|---:|---|---|---|
| **Coup d’ancre**<br>`ca_warden_anchor` | Encaisser | 2,4 s | enroule toute la chaîne autour de son bras | Il tire la chaîne à deux mains, recule d’un pas, et l’ancre passe au-dessus de la salle. | Le frein de la chaîne hurle. Un silence. Le coup est plus grave que tout le reste du combat. |
| **Maillon crochu**<br>`ca_warden_hook` | Refermer | 1,6 s | un crochet part vers la personne la plus loin | Un maillon s’ouvre comme une mâchoire et part au ras du sol. | Un claquement, puis un sifflement qui passe d’une oreille à l’autre. |
| **Tirer ensemble**<br>`ca_warden_haul` | Partager | 3,4 s | jette un maillon ouvert aux pieds de quelqu’un | Il jette le maillon et tire. La personne visée glisse, les autres peuvent s’accrocher à elle. | La chaîne se tend note par note, comme une corde de contrebasse. |

## La Mère de la Pente (`slope_mother`)

| Coup | Forme | Annonce | Phrase ou signe | Geste | Son |
|---|---|---:|---|---|---|
| **Tout son poids**<br>`ca_slope_crush` | Encaisser | 2,4 s | se dresse et cache la lumière | Elle se dresse sur l’arrière et bouche la lumière de la salle. | Les cailloux roulent d’abord. Le choc arrive avec un temps de retard, dans le sol. |
| **Éclat de coquille**<br>`ca_slope_shard` | Refermer | 1,6 s | une coquille vole vers la personne la plus loin | Une plaque de son dos se soulève et part en tournant. | De la vaisselle qui casse, au ralenti. |
| **La pente s’en va**<br>`ca_slope_slide` | Partager | 3,4 s | la terre se fend sous une seule personne | Elle retire son appui : le sol se fend en étoile sous une personne. | Un craquement qui court sous les pieds, de plus en plus proche. |

## Le Portier du sas (`lock_warden`)

| Coup | Forme | Annonce | Phrase ou signe | Geste | Son |
|---|---|---:|---|---|---|
| **Tampon de refus**<br>`ca_lock_stamp` | Encaisser | 2,4 s | lève son tampon à deux mains | Il lève le tampon à deux mains, vérifie la page, l’abat. | Un tampon de bureau, grand comme une porte. L’écho répète : refusé. |
| **Avis d’expulsion**<br>`ca_lock_notice` | Refermer | 1,6 s | agrafe un avis à la personne la plus loin | Il agrafe une feuille dans le vide. Elle apparaît sur la personne la plus loin. | Trois coups d’agrafeuse, secs, tout près de l’oreille. |
| **La file avance**<br>`ca_lock_queue` | Partager | 3,4 s | « Restez groupés. » | Il déroule une corde au sol, sans se presser. | Une sonnette d’accueil. Des semelles qui avancent d’un pas, toutes ensemble. |

## Le Chœur noyé (`drowned_choir`)

| Coup | Forme | Annonce | Phrase ou signe | Geste | Son |
|---|---|---:|---|---|---|
| **Le soliste**<br>`ca_choir_solo` | Encaisser | 2,4 s | toutes les bouches se ferment, sauf une | Toutes les bouches se ferment. Une seule s’ouvre, trop grand. | Le chœur coupe net. Une voix seule monte, juste, magnifique, et finit en cri. |
| **La note de trop**<br>`ca_choir_sharp` | Refermer | 1,6 s | une voix aiguë vise la personne la plus loin | Une tête se penche et pointe la personne la plus loin du doigt. | Un diapason frappé, puis une corde qui casse. |
| **À l’unisson**<br>`ca_choir_unison` | Partager | 3,4 s | donne la note à une seule personne | Le chœur se tourne vers une personne et attend qu’elle donne la note. | Un accord à quatre voix. Chaque personne qui rejoint le cercle le rend plus juste. |
