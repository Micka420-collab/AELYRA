# La Mue : plaques, fil, nœuds et tenues

Ce livret est produit par `python -m tools.evolution.render` depuis `design/data`. Corriger les données, puis relancer la commande. Les règles tournent dans le modèle du serveur, `tools/estate`. Les modèles 3D, les écrans et la mise en jeu dans Unreal restent à faire. Il dévoile tout.

**La Mue.** De loin, on voit ton chemin. De près, on peut le lire. Rien de tout cela ne change une statistique, ne s’achète, ne se tire au sort ni ne s’échange.

## Ce que l’on voit sur quelqu’un

| Signe | Ce qu’il dit | Comment on l’obtient |
|---|---|---|
| Des plaques de mue portées sur le corps. | le niveau | monter de niveau, puis attendre |
| Un fil lumineux dans les coutures, dans les plaques ou autour de l’arme. | les exploits | les donjons, seul ou à plusieurs |
| Une cordelette à nœuds à la ceinture. | l’ancienneté | être là trois jours par marée |
| Un bouton dépareillé en trop. | la première année | gagner une tenue la première année |
| De petites pièces cousues en rang sur la manche gauche. | les villes connues | rendre service dans chaque ville |
| Des pas mouillés derrière quelqu’un, loin de l’eau. | le titre Pleine mer | finir sans aide plus de donjons que tout le monde |
| Un titre sous le nom. | les titres gagnés | quêtes, voyages, savoir-faire, exploits |

La boutique payante ne vend aucun de ces signes, ni rien qui y ressemble. Tomber ne retire rien de ce tableau : seule la tenue portée peut rester sur place.

## Monter de niveau

On monte en faisant ce que l’on n’avait pas encore fait. Répéter rapporte peu, payer ne rapporte rien. Points à réunir en tout pour un niveau : 100 × (niveau − 1)².

| Niveau | Points en tout | Plaque qui s’ouvre |
|---:|---:|---|
| 1 | 0 |  |
| 2 | 100 |  |
| 3 | 400 | Huit encoches |
| 4 | 900 |  |
| 5 | 1 600 |  |
| 6 | 2 500 | Une de chaque côté |
| 7 | 3 600 |  |
| 8 | 4 900 |  |
| 9 | 6 400 |  |
| 10 | 8 100 | Cinq marches |
| 11 | 10 000 |  |
| 12 | 12 100 |  |
| 13 | 14 400 | Encore tiède |
| 14 | 16 900 |  |
| 15 | 19 600 |  |
| 16 | 22 500 | Le contrefort |
| 17 | 25 600 |  |
| 18 | 28 900 | Les toits couchés |
| 19 | 32 400 |  |
| 20 | 36 100 | Deux battants |
| 21 | 40 000 |  |
| 22 | 44 100 | La treizième penche |
| 23 | 48 400 |  |
| 24 | 52 900 | La neuvième |

Le niveau 24 est le plus haut de l’année un. L’expérience de trop ne se garde pas pour la suite.

| Ce que l’on fait | Première fois | Ensuite | Limite |
|---|---:|---:|---|
| Finir une quête principale. | 300 | 0 |  |
| Finir une quête annexe, ou d’exploration. | 75 | 0 |  |
| Finir un donjon à pleine difficulté. La première fois compte double. | 120 | 60 | 3 par jour |
| Finir La Nuit des Mille Noms. La première fois compte double. | 480 | 240 | 1 par jour |
| Finir un donjon en mode récit, une fois, tant qu’on ne l’a jamais fini à pleine difficulté. | 60 | 0 |  |
| Vaincre une créature sauvage. | 1 | 1 | 100 par jour |
| Rendre un service du tableau : trois par semaine, trois différents. | 40 | 40 | 3 par semaine |
| Passer à une fête ou à un événement : une fois par jour et par événement. | 40 | 0 |  |
| Être là quand deux villes se croisent, une fois par rencontre. | 20 | 0 |  |
| Lire une stèle. | 30 | 0 |  |
| Réussir une recette pour la première fois. | 20 | 0 |  |
| Veiller la première naissance d’une espèce. | 30 | 0 |  |
| Suivre une piste jusqu’au bout. | 60 | 0 |  |

Une créature ou un donjon déjà fini ne rapporte plus rien quand on le dépasse de plus de six niveaux. Une première victoire, elle, compte toujours.

L’histoire te porte : finir une quête principale donne au moins le niveau que demandent les suivantes. Personne n’attend devant une porte fermée. Deux quêtes annexes demandent d’être plusieurs et plus haut que l’histoire : on y va quand on s’en sent capable. Ce sont « La Nuit des Mille Noms » et « La Trace sans Nom ».

Ne rapportent jamais rien : or, échange, argent réel, combat entre joueurs, temps de connexion.

## Les neuf plaques

Le niveau ouvre une plaque, le temps la fait pousser : sept jours chacune, une à la fois, que l’on joue ou non. Une tenue passe devant les plaques. Quatre ne se cachent jamais : l’avant-bras droit, qui porte le compte, les tibias, la tête, et la neuvième, sur le cœur.

Trois tailles pendant la pousse : en bourgeon (40 %), à mi-taille (70 %), entière (100 %). Chaque plaque se distingue encore à 20 mètres sur un écran de 1080 lignes, face, dos ou côté.

Après « Huit cases », le mot de chaque Titan s’éclaire dans la phrase de sa plaque. Il reste à les remettre dans l’ordre.

Plaques et tenues se taillent sur les cinq héros que l’on joue : Bretteur des Plis, Brise-Strate, Tisse-Écho, Nécromancien des Noms, Archer des Courants.

### Niveau 3 : Huit encoches

Huit encoches à remplir. Attends les autres : elles viennent à pied.

- **Vient de** : Oréa, dont le mot est « attends » `plate_orea`
- **Place** : Autour de l’avant-bras droit, du poignet au coude. Rien ne la couvre jamais.
- **Forme** : Une écaille d’ambre pâle, longue comme la main, courbée autour du bras. Huit encoches en rang sur le bord extérieur.
- Une encoche pleine par plaque entière : à trois mètres, on peut les compter.
- Le bord du poignet est lisse, la main tourne sans frotter.
- Elle tient par une lanière de sac, celle que tout Oréa garde derrière la porte.
- **Avec la tenue de l’école** : La manche droite s’arrête au-dessus du coude, ou passe dessous, serrée. Les grandes manches du Tisse-Écho sont lacées haut de ce côté.
- **Modèle** : 22 × 11 × 3 cm, 700 triangles, os, cuir, `#d8b36a` et `#f3e2b8`. Surface visible en cm² : face 110, côté 190, dos 110.
- **Écarté** : Le niveau gravé en chiffres : un nombre se lit, il ne se reconnaît pas.
- **Digueval** : Une seule encoche de pleine ? Moi, j’ai commencé avec zéro. … Enfin non. Avec deux bottes gauches.

### Niveau 6 : Une de chaque côté

Deux jambières. L’une marche avec toi, l’autre marche avec elle.

- **Vient de** : Aumelin, dont le mot est « avec toi » `plate_aumelin`
- **Place** : Sur les deux tibias, du cou-de-pied au genou.
- **Forme** : Deux plaques galbées. Le dessin commence sur une jambe et finit sur l’autre : il n’est entier que les pieds joints.
- Elles vont toujours par deux, jamais l’une sans l’autre.
- Le genou reste libre : la plaque s’arrête un doigt en dessous.
- Le dessin est celui d’une porte à deux poignées.
- **Avec la tenue de l’école** : Elles remplacent les protections d’école aux tibias. Un manteau long s’ouvre devant, du genou à l’ourlet.
- **Modèle** : 30 × 11 × 4 cm, 1 000 triangles, os, corde, `#8fa06a` et `#f0c4b4`. Surface visible en cm² : face 420, côté 300, dos 120.
- **Écarté** : Une seule jambière, pour l’asymétrie : à Aumelin, rien ne va tout seul.
- **Soucoupin** : Joins les pieds, pour voir. … Voilà ! Le dessin est entier. Tasselise, viens ! C’est nous, sur ses jambes !

### Niveau 10 : Cinq marches

Cinq marches. La dernière est de trop : nous descendrons quand même.

- **Vient de** : Ostrelle, dont le mot est « nous descendrons » `plate_ostrelle`
- **Place** : Sur l’extérieur de la cuisse gauche, quatre doigts sous la ceinture. Le fourreau passe devant.
- **Forme** : Cinq lames qui se recouvrent, chacune plus courte que celle du dessus, comme un escalier vu de côté.
- Les lames glissent l’une sur l’autre quand le genou se lève.
- Les bords sont droits, à la règle : aucune autre plaque ne l’est.
- La cinquième ne protège rien. On la garde.
- **Avec la tenue de l’école** : Les lames s’arrêtent avant le pli de l’aine : la cuisse monte à l’horizontale sans rien toucher. Le fourreau passe par-dessus, à un doigt.
- **Modèle** : 31 × 17 × 5 cm, 900 triangles, os, cuivre, `#5f7f9c` et `#e9e2cf`. Surface visible en cm² : face 240, côté 420, dos 120.
- **Écarté** : La jupe d’armure complète : elle cachait la ceinture, donc l’ancienneté.
- **Horodatin** : Cinq marches, et la cinquième ne mène nulle part. C’est la plus belle. Vous avez deux minutes ? Moi non plus.

### Niveau 13 : Encore tiède

Noire, mate, tiède. Elle attend de refroidir, à son tour, sans doubler personne.

- **Vient de** : Cindre, dont le mot est « à son tour » `plate_cindre`
- **Place** : Sur l’épaule droite, côté arme. Elle s’arrête au milieu du bras.
- **Forme** : Une seule plaque noire et mate, sans un reflet. Des cernes serrés, et une fine ligne de cendre claire dans chaque creux.
- C’est la plus légère : le bras qui frappe ne doit rien sentir.
- Elle boit la lumière. À côté, l’ambre paraît plus clair.
- Un numéro de file, rayé, sous le bord.
- **Avec la tenue de l’école** : La cape s’attache dessous. Bras levé à la verticale, le bord de la plaque reste à deux doigts du cou.
- **Modèle** : 17 × 19 × 7 cm, 600 triangles, os, cendre, `#2e2b2a` et `#b9ada3`. Surface visible en cm² : face 210, côté 260, dos 210.
- **Écarté** : La braise qui rougeoie : la lumière est réservée au fil des exploits.
- **Attentine** : Elle est encore tiède. Vous l’avez eue quand ? … Je ne dis pas que j’étais avant vous. Je pose la question.

### Niveau 16 : Le contrefort

L’épaule lourde, toute en contreforts. Elle sert à tenir. Elle ne dit pas quoi.

- **Vient de** : Vesperine, dont le mot est « tenir » `plate_vesperine`
- **Place** : Sur l’épaule gauche, celle qui ne tient pas l’arme. Elle descend plus bas que la droite.
- **Forme** : Trois arcs qui s’appuient l’un sur l’autre, et reportent le poids vers le dos. Le seul endroit du corps qui paraît lourd.
- Une épaule légère, une épaule lourde : on reconnaît la démarche de Vesperine.
- Jamais plus haute que l’oreille : le visage reste libre de trois quarts.
- Un des arcs est fendu, et il tient.
- **Avec la tenue de l’école** : Les trois arcs s’emboîtent quand le bras monte. Le demi-manteau du Bretteur sort de dessous le dernier.
- **Modèle** : 27 × 24 × 12 cm, 1 400 triangles, os, fer, `#6d6480` et `#c9b27a`. Surface visible en cm² : face 380, côté 460, dos 400.
- **Écarté** : Deux épaulières pareilles : on perdait la boiterie, et c’est elle que l’on reconnaît.
- **Tiendebout** : C’est lourd, hein. On ne s’y fait pas. On s’arrange pour que ça ne se voie pas. … Ça se voit. Tant mieux.

### Niveau 18 : Les toits couchés

Des toits couchés sur ton flanc. Derrière chacune de leurs fenêtres, on dort.

- **Vient de** : Tessane, dont le mot est « chacune » `plate_tessane`
- **Place** : Sur le flanc droit, de l’aisselle à la taille, au-dessus de la ceinture.
- **Forme** : Une plaque qui a poussé couchée : ses cernes sont verticaux. De petits toits en sortent à l’horizontale, vers l’arrière.
- Seule plaque dont les cernes sont debout : la cité, elle, est tombée sur le côté.
- Les toits dépassent dans le dos, à hauteur de coude, et ne touchent jamais le bras.
- Une cheminée pointe vers le bas. L’hiver, elle fume quand même un peu.
- **Avec la tenue de l’école** : L’étoffe du dos est épinglée sous les toits. Coude au corps, il reste un doigt d’air entre eux et le bras.
- **Modèle** : 29 × 16 × 9 cm, 1 300 triangles, os, bois, `#c7b9a0` et `#7d6a58`. Surface visible en cm² : face 90, côté 380, dos 240.
- **Écarté** : La crête au milieu du dos : la hache, le bâton et l’arc y sont déjà.
- **Dorméline** : Ne vous appuyez pas de ce côté, quelqu’un dort. … Je plaisante. … Appuyez-vous doucement, alors.

### Niveau 20 : Deux battants

Un col à deux battants, entrouvert. Quelqu’un tient la porte derrière toi.

- **Vient de** : Iléane, dont le mot est « la porte » `plate_ileane`
- **Place** : Derrière la nuque, posé sur le haut du dos. Il ne dépasse jamais la mâchoire.
- **Forme** : Deux lames hautes, écartées de quatre doigts, comme une porte que l’on n’a pas refermée. De dos, on voit le jour entre les deux.
- Des gonds, huilés. Ils ne servent pas, et ils ne grincent pas.
- De face, on ne voit que deux bords clairs, de chaque côté du cou.
- Le battant droit est un peu plus usé : c’est celui que l’on pousse.
- **Avec la tenue de l’école** : La capuche tombée se range entre les deux battants. Relevée, elle sort devant eux.
- **Modèle** : 23 × 36 × 9 cm, 1 200 triangles, os, cuivre, `#33475c` et `#dfe6e2`. Surface visible en cm² : face 160, côté 220, dos 620.
- **Écarté** : Le grand col fermé, comme un trône : il cachait le visage dès que l’on tournait la tête.
- **La Dernière Veilleuse** : Entrouverte. C’est bien. Fermée, on n’entre pas. Grande ouverte, il y a un courant d’air. J’ai huit cents ans de pratique.

### Niveau 22 : La treizième penche

Douze lames droites. La treizième penche, comme on penche la tête vers une sœur.

- **Vient de** : Halmyre, dont le mot est « sœur » `plate_halmyre`
- **Place** : De la nuque au sommet du front, posée sur les cheveux. Rien devant les yeux ni les oreilles.
- **Forme** : Treize lames fines, en éventail serré, de la couleur d’un toit mouillé. La plus haute fait sept centimètres.
- On peut les compter, et tout le monde le fait.
- La treizième, devant, penche à gauche, du côté du cœur.
- Elle suit la coiffure : les cheveux passent entre les lames.
- **Avec la tenue de l’école** : La capuche est fendue au sommet : les treize lames passent par la fente, comme les cheveux.
- **Modèle** : 12 × 9 × 30 cm, 1 300 triangles, os, coquille, `#4f7d86` et `#e6dfe6`. Surface visible en cm² : face 150, côté 330, dos 240.
- **Écarté** : La couronne : personne ne règne, à Oréa. On fait la queue.
- **Marésonée** : Treize, et il y en a une qui penche. … Ma mère me recoiffait la même mèche, tous les matins. Laisse-la comme ça.

### Niveau 24 : La neuvième

Aucun Titan ne l’a laissée tomber. Elle n’a pas d’encoche. Elle vient de toi.

- **Vient de** : personne d’autre que toi `plate_own`
- **Place** : Sur le cœur, à gauche du buste, par-dessus la tenue.
- **Forme** : Une mue claire et fine, grande comme la paume, presque transparente. Ses cernes sont les lignes de ton pouce.
- Il n’y en a pas deux pareilles au monde : le dessin du pouce est tiré une fois, pour toi.
- De loin, une tache claire au milieu du buste. De près, une empreinte.
- Elle suit la respiration, et rien d’autre ne bouge.
- **Avec la tenue de l’école** : Cousue sur l’étoffe de la poitrine. Le cordon, les sangles et l’écharpe passent à droite.
- **Modèle** : 16 × 14 × 2 cm, 300 triangles, mue, `#efe6d2` et `#d8c9a6`. Surface visible en cm² : face 190, côté 60, dos 0.
- **Écarté** : Une neuvième encoche sur l’avant-bras : les huit autres viennent des Titans, celle-là ne se compte pas avec.
- **Ricochel** : Tu perds ta peau ? Moi, c’est les dents. Il y en a deux que la mer n’a pas rendues.

### Sous les plaques, la tenue de ton école

La coupe et la couleur de chaque école restent les mêmes : on reconnaît un Brise-Strate à trente mètres. Ce sont l’usure, les reprises et la broderie qui changent, trois fois.

- **Tenue neuve**, dès le niveau 1. Tout est droit, propre, un peu raide. Il reste un pli au milieu du dos. La coupe de ton école, sortie du pli : couleur franche, coutures droites, ourlets nets, une marque de repassage dans le dos. Les coudes sont encore clairs. (tête : cheveux attachés d’une ficelle, torse : l’étoffe de l’école, unie, bras : manches entières, jambes : toile, sans genouillère, cape : la découpe de l’école, sans une reprise, arme : manche neuf, sans une marque.)
- **Tenue portée**, dès le niveau 10. Les coudes ont pris ta forme. Quelqu’un a repris un ourlet, sans rien dire. La même, passée aux épaules, avec les coudes doublés de cuir et un ourlet repris d’un autre fil. L’étoffe suit le corps. (tête : mèches libres, une attache de corde, torse : étoffe et cuir, bras : coudes doublés, jambes : genoux renforcés, cape : une ligne de sel dans l’ourlet, et les premières reprises, arme : manche regarni de corde.)
- **Tenue racontée**, dès le niveau 18. Chaque reprise a son histoire. On commence toujours par la mauvaise. La même encore, avec des pièces d’autres vêtements aux endroits usés, et une doublure brodée qui se voit quand on marche. (tête : tresse nouée de fils dépareillés, torse : quatre étoffes différentes, bras : revers brodés, jambes : cuir patiné, cape : doublée, et brodée à l’intérieur, arme : garde polie par la main.)

## Le fil des exploits

Dans les coutures, au poignet de l’arme, et dans les cernes des plaques : il part du bord et gagne le cœur, rang après rang. Le point de couture change à chaque rang : on les distingue même sans les couleurs.

| Exploits | Fil | Point | Plaques remplies | Lumière |
|---:|---|---|---:|---|
| 0 | **Fil de lin** `#cbbfa4` | point droit | 0 % | aucune |
| 2 | **Fil de cuivre** `#b8713f` | point de croix | 4 % | aucune |
| 4 | **Fil d’ambre** `#e0a23c` | point de chaînette | 8 % | Un reflet doux, toujours le même, qui n’éclaire rien autour. |
| 7 | **Fil de nacre** `#dcd3e6` | point d’écaille | 14 % | Au repos, une lueur court le long de la couture, de l’épaule au poignet, puis s’éteint. |
| 12 | **Fil d’étoile** `#f4f1e4` | point d’étoile | 20 % | Au repos, la lueur part du poignet, fait le tour des coutures et revient s’éteindre dans la main. |

- Fil de lin : Celui de la première suture. Il tient. On ne lui demande rien d’autre.
- Fil de cuivre : Il accroche la lumière quand tu bouges, et les manches des autres.
- Fil d’ambre : De loin, il brille. De près, il y a quelque chose dedans, et ça bouge.
- Fil de nacre : Il change de couleur selon la personne qui te regarde.
- Fil d’étoile : Il n’a pas de couleur. C’est la nuit, autour, qui en a une.

- **Faufiline** : Du cuivre, sur une couture droite. Qui t’a cousu ça ? … Non, c’est bien. C’est très bien. Je demandais l’adresse, c’est tout.
- **Nordévie** : De l’ambre au poignet. Je pourrais te suivre rien qu’au reflet. … Je ne le fais pas. Je dis que je pourrais.
- **Estocandre** : Mes élèves ont vu ta manche. Ils sont sortis s’entraîner sous la pluie. … Repasse demain. J’ai deux feignants qui dormaient.
- **Pépielle** : Ta couture s’allume toute seule ! … Refais-le. … Refais-le. … Non mais refais-le, j’ai cligné.

En combat, la lumière ne bouge plus. Pendant une scène d’histoire, elle s’éteint. Rien n’est jamais dessiné au sol : le sol appartient aux dangers.

| Exploit | Ce qu’il faut faire | Rareté | Titre |
|---|---|---|---|
| Première descente | Finis un donjon, à pleine difficulté. Avec qui tu veux. | Commun | Baisse la tête |
| Cinq descentes | Finis cinq donjons différents, à pleine difficulté. | Peu commun | Connaît l’escalier |
| Toutes les portes | Finis les onze donjons. La Nuit des Mille Noms se compte à part. | Rare | Passe-partout |
| Sans un genou à terre | Finis trois donjons différents sans une seule défaite, de l’entrée à la sortie. | Rare | Toujours debout |
| Toi et ta lampe | Finis un donjon sans personne avec toi, à pleine difficulté. | Rare | En bonne compagnie |
| Mille et un noms | Finis La Nuit des Mille Noms. Elle se fait à plusieurs, et on compte les présents. | Rare | Un nom de plus |
| Le Greffe, sans aide | Finis Le Greffe des Serments sans personne avec toi. | Épique | Lit les petites lignes |
| Le Fourneau, sans aide | Finis Le Haut-Fourneau muet sans personne avec toi. | Épique | Souffle court |
| Le Couloir, sans aide | Finis Le Couloir des veilles sans personne avec toi. | Épique | Veille sans relève |
| Le Pont, sans aide | Finis Le Pont qui crie sans personne avec toi. | Épique | Crie plus fort |
| Le Phare, sans aide | Finis Le Phare mort sans personne avec toi. | Épique | Rallume-phares |
| Six contre mille | Finis La Nuit des Mille Noms à six, ou à moins. | Légendaire | Le petit nombre |

### Pleine mer

Toutes les quatre semaines, la personne qui a fini sans aide le plus de donjons différents porte « Pleine mer » jusqu’à la marée suivante. À égalité, le plus petit temps total l’emporte, chaque donjon compté à son meilleur temps. Si personne n’en a fini trois, le titre reste libre. La mer attend.

Ses pas restent mouillés derrière elle, et le ciel s’y reflète, même au troisième étage. Ils sèchent en quatre secondes. En ville seulement : dehors, la trace dirait à tout le monde où cette personne se cache.

## L’ancienneté

Un nœud par marée vécue. Il suffit de finir quelque chose trois jours différents dans la marée. Une marée manquée ne se rattrape pas. Le premier nœud est couleur d’ambre pour qui était là pendant la toute première marée du serveur. À la ceinture, devant, à gauche. Aucune tenue ne la couvre.

Ce qui compte comme « finir quelque chose », pour les nœuds et pour les pièces des villes. Fabriquer et donner n’y sont pas : l’or ne fait pas l’ancienneté.

| Nœuds | Nom | |
|---:|---|---|
| 0 | **Pieds secs** | Pas un nœud. Tout le monde a commencé par ne pas savoir où était le port. |
| 1 | **Premier nœud** | Une marée entière. Le nœud est mal fait, et c’est le seul qu’on ne refait jamais. |
| 3 | **Trois marées** | On ne t’explique plus où est la Treizième Chope. On te demande si elle est ouverte. |
| 6 | **Six marées** | Une demi-année. Les mouettes te reconnaissent, et ce n’est pas bon signe. |
| 13 | **L’année entière** | Treize marées, sans en manquer une. On te demande comment c’était, avant. |
| 26 | **Deux fois le tour** | La cordelette fait deux fois le tour. On te raconte tes propres histoires. |

- **Toisefond** : Ton nœud est à l’envers. … Non, ne le défais pas. Le mien l’est aussi. Depuis quarante ans.
- **Renversine** : Trois nœuds ? Alors tu ne regardes plus la carte. « Comme hier », c’est ça ? … Moi aussi. J’ai mal aux pieds, comme hier.
- **Bastingale** : Six nœuds. Sur mon bateau, à six, on choisit son hamac. … Pas celui du fond. Celui du fond, je le garde.
- **Relisène** : Treize nœuds. Quand j’ai un doute sur une date, je n’ouvre plus le registre. Je regarde ta ceinture.
- **Vadrille** : Deux fois le tour. Tu te rends compte ? … Moi non plus. J’ai compté trois fois, je croyais que c’était ma ceinture.

## Les pièces des villes

Une pièce de tissu par ville où tu as rendu service. Deux personnes n’ont presque jamais le même rang. Sur la manche gauche, en partant du poignet, dans l’ordre de ton voyage.

| Ville | Signe | Couleurs | Comment |
|---|---|---|---|
| Oréa | Une lanterne posée par terre. | `#3d466b` `#d9a24a` | finir quelque chose à : Quai des Marées, Refuge des Nervures, Hauteurs d’Oréa |
| Halmyre | Trois ronds, comme trois coups frappés. | `#2c4f57` `#cfd9d2` | finir quelque chose à : Halmyre, Porte de Halmyre, Toits de Halmyre |
| Ostrelle | Un cadran arrêté sur six heures douze. | `#3e5a7a` `#e9e2cf` | finir quelque chose à : Ostrelle |
| Tessane | Une maison couchée sur le côté, la fenêtre allumée. | `#c7b9a0` `#5a4a3a` | finir quelque chose à : Cité sans Mémoire |
| Cindre | Un numéro de file, coin déchiré. | `#5a5350` `#d9733a` | finir quelque chose à : Cindre, Haut-Fourneau muet, Plaie de Cindre |
| Vesperine | Un nœud que l’on ne peut pas défaire. | `#4d4560` `#c9b27a` | finir quelque chose à : Vesperine, Pâtures du Flanc |
| Iléane | Deux gonds, et la mer entre les deux. | `#33475c` `#dfe6e2` | terminer « Huit chaises » |
| Aumelin | Deux poignées de porte, face à face. | `#6f8152` `#f0c4b4` | finir quelque chose à : Aumelin |

## Les titres

Un seul se porte à la fois, sous le nom. On peut aussi n’en montrer aucun.

| Titre | Rareté | Comment | |
|---|---|---|---|
| **Baisse la tête** | Commun | Finis un donjon à pleine difficulté. | Le plafond des donjons est bas. On ne l’apprend qu’une fois. |
| **Écoute la pluie** | Commun | Termine « Un toit avant la pluie ». | Un toit qui tient, trente personnes dessous, et toi qui guettes la goutte. |
| **Compte jusqu’à treize** | Commun | Termine « Le Treizième Coup ». | Tout le monde s’arrête à douze. Pas toi. |
| **Numéro suivant** | Commun | Termine « La file ». | Tu as pris place dans la file de Cindre. Tu n’as pas dit ton numéro. |
| **Fait signe de loin** | Commun | Sois là à cinq rencontres différentes entre deux villes. | Cinq croisements. Tu agites le bras avant tout le monde. |
| **Une brique au mur** | Commun | Fais graver ton nom sur un Grand Travail. | Ton nom est gravé quelque part à Oréa. Pas droit. |
| **Connaît le sol** | Commun | Tombe cinquante fois. Relève-toi autant. | Cinquante chutes. Tu en parles comme d’un ami. |
| **Connaît l’escalier** | Peu commun | Finis cinq donjons différents. | Cinq donjons. On sait désormais quelle marche grince. |
| **Frappe avant d’entrer** | Peu commun | Termine « Les Portes Oubliées ». | Trois portes, trois façons de demander pardon du dérangement. |
| **Rend les bols** | Peu commun | Termine « Rendre les bols ». | Propres. Écuelline les a comptés deux fois. |
| **Place réservée** | Peu commun | Termine « On t’attendait ». | À Tessane, une assiette t’attend. Elle est chaude, et ça t’inquiète un peu. |
| **Parle la vieille langue** | Peu commun | Termine « Huit cases ». | Huit mots, avec l’accent d’une cour de récréation. |
| **Lit les pierres** | Peu commun | Lis dix-huit stèles. | Dix-huit stèles. Tu commences à reconnaître l’écriture. |
| **Rend service** | Peu commun | Rends vingt services différents. | Vingt services. On ne te demande plus si tu as le temps. |
| **Veille-berceau** | Peu commun | Veille les naissances de trois espèces différentes. | Trois espèces, trois nuits blanches, et du foin dans les poches. |
| **Touche-à-tout** | Peu commun | Réussis quinze recettes différentes. | Quinze recettes. Il reste de la colle sur la quinzième. |
| **Rentre en chaussettes** | Peu commun | Perds une tenue pour de bon. Personne ne te le souhaite. | Ta plus belle tenue est restée là-bas. Tête haute, pieds froids : tu es là. |
| **Passe-partout** | Rare | Finis les onze donjons. | Onze portes, et pas une clé. |
| **Toujours debout** | Rare | Finis trois donjons sans une seule défaite. | Trois donjons sans tomber. On te demande où tu ranges tes genouillères. |
| **En bonne compagnie** | Rare | Finis un donjon sans personne avec toi. | Toi, ta lampe, et le bruit de tes propres pas. |
| **Un nom de plus** | Rare | Finis La Nuit des Mille Noms. | Mille noms dans la nuit, et le tien à la suite. |
| **Treize nœuds** | Rare | Vis treize marées. | Une année à Oréa. La cordelette commence à peser. |
| **De la relève** | Rare | Termine « La première garde ». | Une nuit, des gens d’en bas ont dormi parce que tu veillais. |
| **Écrit à temps** | Rare | Va au bout de la voie de Toumandre. | Une lettre à ouvrir avant, pas après. C’est déjà mieux que les précédentes. |
| **Garde le silence** | Rare | Va au bout de la voie de Voltebrise. | Une chanson finie laisse un silence. Tu sais quoi en faire : rien, un moment. |
| **Dernier coin de carte** | Rare | Va au bout de la voie d’Arpemonde. | Il manquait un coin à la première carte. C’est réglé, à ta façon. |
| **Les pieds dans l’eau** | Rare | Donne ta voix la nuit de la tempête. | La nuit des trois cordes. Depuis, tes bottes font un drôle de bruit. |
| **Suit les traces** | Rare | Suis jusqu’au bout la piste d’une monture unique. | Une piste entière, sans la perdre. La bête, elle, te regardait faire. |
| **Barque prête** | Rare | Grée ta barque en entier pour la seconde fête. | Coque, voile, guirlande, proue, nom peint. Il ne manque que la mer. |
| **Lit les petites lignes** | Épique | Finis Le Greffe des Serments sans personne avec toi. | Le Greffe, sans aide. Tu as même lu l’article trois. |
| **Souffle court** | Épique | Finis Le Haut-Fourneau muet sans personne avec toi. | Le Haut-Fourneau, sans aide. À la fin, vous respiriez au même rythme. |
| **Veille sans relève** | Épique | Finis Le Couloir des veilles sans personne avec toi. | Le Couloir des veilles, sans aide. Personne n’est venu te dire d’aller dormir. |
| **Crie plus fort** | Épique | Finis Le Pont qui crie sans personne avec toi. | Le Pont, sans aide. Il a eu le dernier mot, mais de peu. |
| **Rallume-phares** | Épique | Finis Le Phare mort sans personne avec toi. | Le Phare mort, sans aide. Il te doit une lumière. |
| **A tenu la mer** | Épique | Porte « Pleine mer » pendant une marée. | Une marée entière, personne n’est allé plus loin. |
| **Là au premier soir** | Épique | Finis quelque chose trois jours différents pendant la première marée du serveur. | La voile n’était pas encore montée que tu étais déjà sur le quai. |
| **Huit adresses** | Épique | Rends service dans les huit cités. | Tu as rendu service dans les huit cités. On t’écrit partout, Cavalettre se plaint. |
| **Quatre voix** | Épique | Donne ta voix aux quatre grands votes de l’année. | Quatre fois, la ville a choisi. Quatre fois, ta voix était dans le tas. |
| **Le petit nombre** | Légendaire | Finis La Nuit des Mille Noms à six, ou à moins. | Six, contre mille. Vous en parlez encore. Les mille aussi. |
| **Tient à un fil** | Légendaire | Atteins le Fil d’étoile. | Les douze exploits. Tire dessus : rien ne vient. |
| **Bien dans sa peau** | Légendaire | Laisse pousser les neuf plaques jusqu’au bout. | Huit morceaux de Titans, et un de toi. L’ensemble tient très bien. |
| **Pleine mer** | Légendaire | Sur une marée, finis sans aide plus de donjons différents que tout le monde. | Cette marée, personne n’est allé plus loin sans aide. La suivante, on verra. |
| **Ouvre la marche** | Légendaire | Finis un donjon que personne n’avait encore fini sur ce serveur. | La porte était fermée depuis toujours. Tu as poussé. |

## Les quatre petites scènes

Le moment attend le prochain endroit calme. Il ne se perd pas. Chacune se passe d’une touche. Jamais en combat, ni dans un donjon, ni pendant une scène d’histoire.

- **Quand une plaque de Titan est entière** (4 s, vue à 20 m) `moment_plate`. Tu remontes ta manche droite. Une encoche se remplit, du poignet vers le coude. Au loin, un Titan souffle, et la poussière se soulève d’un doigt. *Son : Un craquement sec, comme de la glace dans un verre, puis un souffle très grave, très loin.*
- **Quand la neuvième plaque est entière** (5 s, vue à 20 m) `moment_own`. Tu poses la main sur ton cœur, et quelque chose y reste. C’est clair, c’est fin, à la taille de ta paume. Les lignes, dessus, sont celles de ton pouce. *Son : Rien, d’abord. Puis un battement, un seul. On ne sait pas s’il est à toi ou au Titan.*
- **Quand le fil change de rang** (3 s, vue à 20 m) `moment_thread`. Un fil se tire tout seul le long de ta manche, point après point. Il fait un nœud au poignet, et se coupe net. *Son : Un fil qui passe dans la toile, trois fois, puis le petit bruit des dents qui le coupent.*
- **Quand un nœud se fait** (3 s, vue à 5 m) `moment_knot`. La mer se retire d’un pas. À ta ceinture, la cordelette se noue toute seule, et serre. *Son : Le ressac qui recule, puis une corde que l’on tend.*

## Les tenues

Une tenue se gagne en jeu, reste à la personne qui l’a gagnée, et ne change aucune statistique. Elle garde la trace de ses choix et de ceux du serveur. La tenue que tu portes peut rester sur place si tu tombes. Celles de ton armoire ne risquent rien, et le droit de la porter ne se perd jamais.

Faufiline a gardé tous les patrons. Elle recoud la même, avec un petit point de travers à l’endroit où tu l’as perdue. Tarif : rare, 40 or et 2 jours ; épique, 80 or et 3 jours ; légendaire, 160 or et 5 jours. Un point de travers, d’un fil plus clair, au bord d’un ourlet. Un par tenue recousue, cinq au plus. De près, on compte les fois où une tenue est restée dehors. Personne ne s’en moque.

**Le bouton de trop.** Un petit bouton, cousu là où il ne ferme rien. Personne ne sait qui l’a posé. Après « L’habit de l’an un » : Tardemain en taille toujours un de trop, au cas où il manquerait quelqu’un. Il change de matière selon l’année où la tenue a été gagnée : bois, coquille, cuivre.

### Rien ne traverse rien

Rien ne traverse rien : ni le corps, ni l’arme, ni une autre pièce, ni le décor. Sur une image arrêtée, un millimètre de trop est un défaut, pas un détail.

- Une seule étoffe flotte à la fois. Celle d’une tenue prend la place de la cape de l’école, et garde la couleur de l’école en doublure.
- Sous une pièce rigide, l’étoffe est épinglée : elle ne flotte qu’au-delà du bord de la pièce.
- Une plaque prend la place de la protection d’école qui est au même endroit. Jamais l’une sur l’autre.
- Le cordon va de l’épaule droite à la hanche gauche, et laisse le cœur libre. Son bout, à gauche de la boucle, est la cordelette aux nœuds.
- Du plus près du corps au plus loin : corps, tenue de l’école, cape, plaques, pièces de la tenue, cordon, arme.
- Une étoffe touche corps, arme, sol, murs, meubles, monture : elle glisse dessus, à 6 mm. Une pièce rigide garde 4 mm.
- Un ourlet reste à 15 cm du sol au moins. Ce qui pend balance de 30 degrés au plus.
- À essayer image par image : debout sans bouger, marche, course, course à pleine vitesse, saut, posture basse, sur un banc, en selle, nage, échelle, esquive, coup le plus ample de chaque école, chute. Les cinq héros, aux deux bouts de chaque réglage de la page « Corps » de la création du personnage.

Hauteurs sur le squelette commun, 180 cm debout. Cou, hanche, genou et cheville sont des os, les autres repères sont placés entre eux : cou 153, épaule 148, cœur 132, ceinture 104, hanche 94, mi-cuisse 72, genou 50, mollet 30, cheville 8. Statut : à mesurer dans Unreal.

### Les pièces

**Pan de voile** `sail_coat`. Un manteau sans manches : les bras, la ceinture et l’arme restent libres.

- **Place** : Posé sur les épaules, ouvert devant, tombe jusqu’aux genoux.
- Il est coupé dans le biais d’une voile : ses coutures tournent autour du corps au lieu de descendre.
- Douze boutonnières et treize boutons, le treizième cousu à l’intérieur.
- Une ligne de sel dans l’ourlet, plus haute d’un côté.
- **Contact** : étoffe qui flotte, de l’épaule au genou, l’ourlet à 48 cm du sol. Prend la place de la cape de l’école.
- **Jambes** : Ouvert devant, fendu derrière de l’ourlet à la ceinture : chaque jambe a son pan.
- **Banc et selle** : Les deux pans tombent de chaque côté du siège ou de la selle.
- **Bras et arme** : L’arme du dos se porte par-dessus : entre les omoplates, l’étoffe ne flotte pas.
- **Modèle** : 100 × 52 × 10 cm, 2 500 triangles au plus, toile, bois, porté
- **D’après** : La voile de la première fête, au-dessus du Quai des Marées.
- **Écarté** : Le long manteau noir à col haut : on l’a vu partout, et le col cachait le visage de trois quarts.

**Cape de relève** `watch_cape`. Une cape pour deux personnes, portée par une seule : la place vide se voit.

- **Place** : Tenue au col, elle tombe jusqu’aux mollets.
- Elle est trop grande d’une personne : le côté droit glisse de dix centimètres sous l’épaule.
- Quatre bandes de vingt centimètres, de l’ourlet jusqu’au milieu du dos, unies ou imprimées.
- Une fente à hauteur de coude, pour passer la main à qui marche à côté.
- **Contact** : étoffe qui flotte, du cou au mollet, l’ourlet à 33 cm du sol. Prend la place de la cape de l’école.
- **Jambes** : Elle reste derrière les hanches. La jambe qui recule la pousse, et l’ourlet lesté retombe derrière le mollet.
- **Banc et selle** : Elle passe du côté gauche, et se pose à plat sur le banc ou sur la croupe.
- **Bras et arme** : L’arme du dos se porte par-dessus. La main sort par la fente, jamais à travers l’étoffe.
- **Modèle** : 120 × 70 × 12 cm, 2 200 triangles au plus, laine, porté
- **D’après** : Le manteau trop grand de Seuillan, qui était celui de son binôme.
- **Écarté** : La cape courte à capuche : la capuche cachait le visage, et la cape ressemblait à toutes les autres.

**Demi-cape** `half_cape`. Un drap de fête sur une seule épaule, pour montrer un motif sans gêner un geste.

- **Place** : Nouée sur l’épaule gauche, elle s’arrête au-dessus de la ceinture.
- Elle ne tient que par un nœud de quai : ni agrafe, ni bijou.
- Une bande de dix-huit centimètres, unie, ou imprimée de ce que le serveur a décidé.
- Un ourlet coupé net, jamais effiloché.
- **Contact** : étoffe qui flotte, de l’épaule à la ceinture, l’ourlet à 108 cm du sol. Prend la place de la cape de l’école.
- **Jambes** : Elle s’arrête au-dessus de la ceinture : elle ne rencontre jamais une jambe, et laisse voir la cordelette.
- **Banc et selle** : Sur un banc comme en selle, rien ne change.
- **Bras et arme** : Le bras gauche la soulève par en dessous. Elle glisse vers le dos, elle ne se coince pas sous l’aisselle.
- **Modèle** : 40 × 38 × 8 cm, 1 400 triangles au plus, toile, corde, porté
- **D’après** : Les draps pendus aux balcons du quai, les soirs où la ville décide.
- **Écarté** : La cape ronde de cérémonie : elle passait devant l’arme à chaque coup.

**Écharpe pour deux** `long_scarf`. La pièce la plus simple, et la première que l’on gagne.

- **Place** : Autour du cou, jamais plus haut que le menton. Un pan devant, un pan dans le dos.
- Elle est deux fois trop longue : on l’a tricotée pour deux cous.
- Une maille ratée à mi-longueur, toujours au même endroit.
- Un seul tour de cou, puis les deux pans pendent sans se croiser.
- **Contact** : étoffe qui flotte, du cou à mi-cuisse, l’ourlet à 68 cm du sol. Cousue à la cape de l’école, qui reste.
- **Jambes** : Le pan de devant tombe à droite et se glisse sous la ceinture : il ne descend pas sur les cuisses.
- **Banc et selle** : Le pan du dos est cousu à la cape en trois points : il la suit partout, il ne flotte pas à part.
- **Bras et arme** : L’arme du dos se porte par-dessus le pan et la cape.
- **Modèle** : 85 × 16 × 6 cm, 1 600 triangles au plus, laine, porté
- **D’après** : L’écharpe que Vadrille et le personnage ont partagée tout un hiver.
- **Écarté** : Le foulard remonté sur le nez : il cachait le visage.

**Lanterne d’épaule** `shoulder_lantern`. Une petite lumière pour la personne qui marche derrière.

- **Place** : Pendue à un crochet, en arrière de l’épaule droite, sous la ligne des oreilles.
- La flamme penche vers l’arrière, comme quand on marche, même à l’arrêt.
- L’anse est usée par une main, alors que plus personne ne la tient.
- Le verre est plus court que la cage : on voit la flamme en entier.
- **Contact** : balance de 15 degrés au plus. Elle balance d’avant en arrière, jamais vers la joue. À la nage et en esquive, l’anse se bloque.
- **Modèle** : 18 × 10 × 12 cm, 1 200 triangles au plus, cuivre, verre, porté, éclaire
- **D’après** : Les lanternes à nom du Quai des Marées.
- **Écarté** : La sphère de lumière qui flotte : rien ne vole sans raison, à Oréa.

**Épaulière de mue** `molt_plate`. Un morceau de peau de Titan, tombé tout seul : on ne l’a pris à personne.

- **Place** : Sur l’épaule gauche, elle suit le bras sans le bloquer.
- Des cernes de croissance, comme sur une coquille : on peut compter les années.
- Le bord est cassé, jamais taillé en pointe.
- Une seule sangle de cuir, recousue.
- **Contact** : ne bouge pas seule. Elle suit l’épaule. Bras levé, son bord cassé reste à deux doigts du cou.
- **Modèle** : 17 × 19 × 7 cm, 900 triangles au plus, os, cuir, abîmé
- **D’après** : Les plaques que les Titans laissent sur la Grève des Mues.
- **Écarté** : L’épaulière à pointes : une silhouette de méchant, et une épaule trop large.

**Tuiles de nacre** `pearl_tiles`. Un petit toit pour une personne, avec quelqu’un à la maison.

- **Place** : Autour du col et sur les deux épaules. La fenêtre est dans le dos, sous la nuque.
- Treize tuiles posées comme sur un toit, la plus petite près du cou.
- Une fenêtre à deux carreaux, allumée, que seule voit la personne qui suit.
- Des crochets de cuivre devenus verts : l’eau est passée par là.
- **Contact** : ne bouge pas seule. Les tuiles glissent l’une sur l’autre quand l’épaule monte. La capuche tombée se range dessous.
- **Modèle** : 24 × 50 × 9 cm, 1 500 triangles au plus, coquille, cuivre, porté, éclaire
- **D’après** : Les toits de Halmyre, sortis de l’eau.
- **Écarté** : La cuirasse entière en nacre : elle brillait plus que les effets de combat.

**Plaquette** `name_tag`. Un signe gravé, lisible de près : à une table, dans une file.

- **Place** : En haut du buste, à droite, sous la clavicule.
- Un seul signe, jamais un mot à lire.
- Un trou percé à la main, un peu trop près du bord.
- Une ficelle de paquet, nouée deux fois.
- **Contact** : balance de 10 degrés au plus. Elle bascule à peine, puis se repose à plat sur l’étoffe. Le cordon passe dessous.
- **Modèle** : 5 × 3,5 × 1 cm, 150 triangles au plus, cuivre, corde, porté
- **D’après** : La plaque de porte que Cavalettre apporte avec une adresse.
- **Écarté** : La médaille à ruban : ici, personne n’est décoré.

**Sac tout prêt** `ready_bag`. Un sac que l’on peut prendre en courant.

- **Place** : Contre la hanche droite, vers l’arrière.
- Il se ferme par un nœud que l’on défait d’une main.
- Une bougie et le bout d’une chaussette dépassent.
- Il est plus usé au dos qu’au rabat : il a attendu longtemps contre une porte.
- **Contact** : balance de 12 degrés au plus. Il rebondit contre la hanche, vers l’arrière. En selle, il passe derrière la cuisse.
- **Modèle** : 24 × 20 × 11 cm, 1 200 triangles au plus, toile, corde, abîmé
- **D’après** : Le sac que l’on garde derrière la porte, à Oréa.
- **Écarté** : La besace à fioles : c’est l’alchimiste de n’importe quel jeu.

**Brassard de fonte** `ember_bracer`. Un morceau de ville chaude, porté au bras qui ne tient pas l’arme.

- **Place** : Autour de l’avant-bras gauche, entre le coude et le poignet.
- Il est fait d’un bout de cheminée : sa courbe est celle du tuyau.
- Une fente laisse voir une braise presque éteinte.
- La cendre s’est prise dans la fonte, en vagues.
- **Contact** : ne bouge pas seule. Il s’arrête à deux doigts du poignet et du coude : le bras se plie en entier.
- **Modèle** : 20 × 11 × 3 cm, 900 triangles au plus, fer, cendre, porté, éclaire
- **D’après** : Les cheminées de Cindre.
- **Écarté** : Le gantelet entier : la main doit se voir, c’est elle qui raconte le coup.

**Étui de voyage** `map_case`. De quoi garder au sec une carte, une lettre ou un souvenir.

- **Place** : En travers du bas du dos, juste au-dessus de la ceinture.
- Il s’arrête à la largeur des hanches : de face, on ne le voit pas.
- Son bouchon de cuivre vient d’un autre étui.
- Le cuir est clair au milieu, là où la main le cherche.
- **Contact** : ne bouge pas seule. Il plaque la cape à la taille : l’étoffe passe dessous et retombe de chaque côté. En selle, il reste au-dessus du dossier.
- **Modèle** : 9 × 38 × 9 cm, 800 triangles au plus, cuir, cuivre, porté
- **D’après** : Les étuis à cartes de Nordévie, sur les Sentiers d’Ambre.
- **Écarté** : Le tube vertical dans le dos : on le prenait pour un carquois.

**Masque retourné** `turned_mask`. Un masque que l’on a enlevé, et que l’on ne remettra pas.

- **Place** : Sur l’épaule droite, l’intérieur tourné vers le monde.
- On voit l’intérieur : les traces d’outil, et le front noirci.
- En creux, la forme d’un vrai visage qui sourit.
- Le nœud du cordon est derrière : quelqu’un d’autre l’a fait.
- **Contact** : ne bouge pas seule. Il est noué en deux points : il suit l’épaule, il ne claque pas.
- **Modèle** : 19 × 15 × 8 cm, 900 triangles au plus, bois, corde, abîmé
- **D’après** : Les masques de la Galerie des Murmures.
- **Écarté** : Le masque sur le visage : il cachait la seule chose que l’on doit toujours voir.

**Trousseau** `keepsake_ring`. Un souvenir par donjon fini sans équipe, et de la place pour les suivants.

- **Place** : Sur le côté de la hanche droite.
- Un anneau de vanne, bien trop grand pour des clés.
- Chaque souvenir pend à une ficelle de longueur différente, donc rien ne se cogne.
- Les places vides restent visibles : on voit aussi ce qui manque.
- **Contact** : balance de 20 degrés au plus. L’anneau balance, les souvenirs aussi, de moins en moins loin. Une pièce de cuir les sépare de la cuisse.
- **Modèle** : 22 × 14 × 7 cm, 1 500 triangles au plus, fer, corde, porté
- **D’après** : Les anneaux de manœuvre des Vannes-Basses.
- **Écarté** : Les crânes et les trophées : ici, on rapporte un souvenir, pas un morceau de quelqu’un.

### Les tenues, une par une

#### Histoire

**Un air de là-haut** `outfit_address`, rare. Une écharpe aux couleurs de ta rue, et une plaquette pour qu’on sache où te rapporter.

- **Se gagne** : finir « Une adresse qui marche », dès la semaine 6
- **Dans l’armoire, avant** : Choisis où tu poses ta lampe. Cavalettre a une lettre pour toi, et nulle part où la porter.
- **Pièces** : écharpe pour deux, plaquette
- *Ostrelle, à l’heure* : `#3e5a7a` et `#e9e2cf`, signe : un cadran arrêté sur six heures douze, après « À Ostrelle, où tout arrive à l’heure »
- *Cindre, bien au chaud* : `#5a5350` et `#d9733a`, signe : un numéro de file, coin déchiré, après « À Cindre, où l’on n’a jamais froid »
- *Vesperine, bien tenue* : `#4d4560` et `#c9b27a`, signe : un nœud que l’on ne peut pas défaire, après « À Vesperine, où quelqu’un tient les murs »
- *Aumelin, par deux* : `#6f8152` et `#f0c4b4`, signe : deux poignées de porte, face à face, après « À Aumelin, où l’on répond à travers les murs »
- *Oréa, sans bouger* : `#3d466b` et `#d9a24a`, signe : une lanterne posée par terre, après « Sur Oréa, qui ne marche plus »
- **Cavalettre** : Ta plaquette dit où tu habites. C’est bien. Moi, il me faudrait la même, mais qui dise où habitent les maisons.

**Taillée pour deux** `outfit_first_watch`, épique. Consigne deux : on reste à deux. Alors elle est trop grande d’une personne.

- **Se gagne** : finir « La première garde », dès la semaine 39
- **Dans l’armoire, avant** : Une nuit, des gens d’en haut tiendront la porte. Il faudra rester jusqu’au matin.
- **Pièces** : cape de relève, épaulière de mue
- *Devant la porte* : `#434a58` et `#d9b26a`, après « Devant la porte »
- *Sur le quai* : `#5b6f7a` et `#efe6d2`, après « Sur le quai, à ne laisser aucune place vide »
- **Seuillan** : Elle est trop grande. Le vent entre d’un côté et ressort de l’autre. … Garde-la comme ça. La place, elle sert.

**Pour qui viendra après** `outfit_answer`, épique. Un étui, une lampe, et ta réponse gravée sur cuivre. Les suivants n’auront pas à deviner.

- **Se gagne** : finir « À ouvrir avant » ou « La chanson entière » ou « Ici, quelqu’un », dès la semaine 43
- **Dans l’armoire, avant** : Reste jusqu’au bout avec qui tient ta corde.
- **Pièces** : étui de voyage, lanterne d’épaule, plaquette
- *Sans permission* : `#6b4a35` et `#dcae62`, lumière `#ffd9a0`, signe : une enveloppe, le rabat ouvert, après « Si tu sais faire mieux, n’attends pas notre permission. »
- *Il reste de la soupe* : `#8a5a3c` et `#efe0c4`, lumière `#ffcf8f`, signe : une enveloppe, le rabat ouvert, après « On a fait de notre mieux. Il reste de la soupe. »
- *Le repos* : `#3f4a5e` et `#b9c9dc`, lumière `#e6ecf2`, signe : une ligne droite, avec un blanc au milieu, après « Le repos. »
- *Sans nom* : `#565b61` et `#dfe4e6`, lumière `#f2efe6`, signe : une ligne droite, avec un blanc au milieu, après « Ne pas lui donner de nom, et le garder encore un peu »
- *Sous le nom d’Enjamonde* : `#56664a` et `#e6d3a3`, lumière `#ffe0a0`, signe : une carte dont un coin est vide, après « Écrire « Enjamonde », et vos deux noms dessous »
- *Le coin vide* : `#7a6a4f` et `#f1ead8`, lumière `#ffe9c4`, signe : une carte dont un coin est vide, après « Laisser le coin vide, pour qui ira voir »
- **Estocandre** *(après « Si tu sais faire mieux, n’attends pas notre permission. » ou après « On a fait de notre mieux. Il reste de la soupe. »)* : J’ai refermé l’étui moi-même. J’ai mis le temps. J’ai dit que je cherchais le bouchon. Je relisais.
- **Taisebrise** *(après « Le repos. » ou après « Ne pas lui donner de nom, et le garder encore un peu »)* : Un silence gravé sur du cuivre. J’ai cherché mes lunettes dix minutes avant de comprendre.
- **Cartemond** *(après « Écrire « Enjamonde », et vos deux noms dessous » ou après « Laisser le coin vide, pour qui ira voir »)* : Vous portez une carte, et vous n’en parlez à personne. J’ai fait cela toute ma vie. Vous, au moins, vous sortez.

**Ce que j’ai fini par croire** `outfit_belief`, épique. On porte ça sur une seule épaule. L’autre reste libre, au cas où tu changerais d’avis.

- **Se gagne** : finir « Sept clés par terre » ou « Le mot qui manque » ou « Le dernier maillon » ou « La dernière page », dès la semaine 45
- **Dans l’armoire, avant** : Va jusqu’à la dernière question de ton camp. Ou de ton absence de camp.
- **Pièces** : demi-cape, plaquette
- *Le tour* : `#44506f` et `#e3c27a`, signe : une clé, l’anneau plus gros que les dents, après « Le tour. Que personne n’en soit privé, ni dispensé. »
- *Les questions* : `#5d6480` et `#f0e6d0`, signe : une clé, l’anneau plus gros que les dents, après « Les questions. Le mur d’abord, les réponses après. »
- *Merci, comme sœur* : `#2c4f57` et `#cfd9d2`, signe : trois ronds, comme trois coups frappés, après « Le même que pour dire sœur. »
- *Merci, comme attends* : `#3b6470` et `#f2d9a0`, signe : trois ronds, comme trois coups frappés, après « Le même que pour dire attends. »
- *La cloche de six heures* : `#8a4f38` et `#e8c88a`, signe : un maillon ouvert, après « Une cloche, pour sonner la fin de la journée »
- *Le banc d’en face* : `#6f5f4c` et `#dfe0c8`, signe : un maillon ouvert, après « Un banc, sur les hauteurs, face à sa tête »
- *La page écrite* : `#4b4a48` et `#f0ead9`, signe : une plume, la pointe en l’air, après « L’écrire toi-même »
- *La page blanche* : `#ded6c3` et `#5a5750`, signe : une plume, la pointe en l’air, après « La laisser blanche »
- **Renversine** : Tu portes ça sur une épaule. C’est comme ça qu’on porte les plateaux. On finit par pencher, mais on arrive partout.

**Manteau de l’année un** `outfit_year_one_coat`, légendaire. Taillé dans la voile de la première fête. Treize boutons pour douze trous : ne demande pas à Tardemain.

- **Se gagne** : finir « L’habit de l’an un », dès la semaine 51
- **Dans l’armoire, avant** : Faufiline ne jette rien, surtout pas une voile qui a tout vu.
- **Pièces** : pan de voile, lanterne d’épaule
- *Les noms dehors* : `#e4d9bf` et `#3d466b`, lumière `#ffd9a0`, motif : un rond de cire, des plis de voile, et des noms de toutes les écritures, après « Les noms dehors »
- *Les noms dedans* : `#cfc2a4` et `#6e4436`, lumière `#ffd9a0`, motif : un rond de cire, des plis de voile, et des noms de toutes les écritures, après « Les noms dedans »
- **Pépielle** *(après « Les noms dehors »)* : J’ai lu tout ton dos. Il y a mon nom, avec une faute. C’est moi qui l’ai faite. Laisse-la.
- **Ricochel** *(après « Les noms dedans »)* : Ça chuchote, quand tu marches. C’est les noms. Ils doivent être serrés, là-dedans.

#### Votes

**Trois cordes, une nuit** `outfit_storm_night`, rare. Toute la ville était là, trempée, et toi aussi. L’ourlet n’a jamais complètement séché.

- **Se gagne** : donner sa voix au vote « La tempête des serments », dès la semaine 11, la première année seulement
- **Dans l’armoire, avant** : Sois là quand la ville choisira. Elle ne le fera qu’une fois, et sous la pluie.
- **Pièces** : demi-cape, sac tout prêt
- *Portes à la craie* : `#4a5a66` et `#efe9dc`, motif : des portes en rang, une croix de craie sur chacune, un prénom dessous, si « Les Vannes tiennent »
- *Escaliers sans rue* : `#6d6557` et `#e7d9b8`, motif : des escaliers qui montent sans rue au bout, et un banc sur la dernière marche, si « Le quartier marche »
- *Cinq doigts trop longs* : `#2f4552` et `#c98f86`, motif : des tampons ronds, et des mains mouillées aux cinq doigts trop longs, si « Le port des profondeurs »
- *Ligne d’eau* : `#3b5f6b` et `#d9c9a6`, motif : une ligne d’eau, des toits qui dépassent, une tasse posée sur une cheminée, si « Les rues noyées »
- **Digueval** : Tu étais là, cette nuit-là. J’ai compté les têtes au matin. … Elle goutte encore, ta cape. Moi, ce sont les bottes.

**La lanterne du milieu** `outfit_lantern_night`, rare. Chacun posait sa lanterne devant une porte. Tu as repris la tienne en partant.

- **Se gagne** : donner sa voix au vote « La phrase entière », dès la semaine 21, la première année seulement
- **Dans l’armoire, avant** : Viens manger des châtaignes avec tout Oréa, et donne ta voix.
- **Pièces** : demi-cape, lanterne d’épaule
- *Huit allumées* : `#3a4160` et `#e2b567`, lumière `#ffd48a`, motif : huit lanternes allumées, à la même hauteur, si « Tout le monde sait »
- *Cire et tiroirs* : `#5b3a3a` et `#d8b08c`, lumière `#f2b98a`, motif : des tiroirs fermés et des ronds de cire. Un seul tiroir dépasse, si « Le tiroir fermé »
- *Elles descendent* : `#27404f` et `#a9c4c9`, lumière `#d6e8e0`, motif : des lanternes qui descendent, un point d’interrogation au dos, si « La réponse envoyée »
- *Trois feuillets* : `#6a6258` et `#efe6d2`, lumière `#ffe2b0`, motif : trois feuillets déchirés, dont les bords ne vont pas ensemble, si « La phrase volée »
- **Lampyrelle** : Quelqu’un a repris la mienne par erreur, ce soir-là. Je la reconnaîtrais entre mille. … Garde-la. Elle éclaire mieux chez toi.

**Cinq mille noms à la craie** `outfit_cindre_line`, rare. Cinq mille personnes ont retenu leur souffle avec elle. Le tien a laissé un peu de buée sur la fonte.

- **Se gagne** : donner sa voix au vote « La plaie de Cindre », dès la semaine 33, la première année seulement
- **Dans l’armoire, avant** : Prends ta place dans la file de Cindre, le jour où toute la ville descend.
- **Pièces** : demi-cape, brassard de fonte
- *Des pas dans l’eau* : `#4c6a72` et `#d8d2c0`, lumière `#e8965a`, motif : de grands pas pleins d’eau, et un pas sur huit qui manque, si « Le Titan debout »
- *Mille petites mains* : `#6b4b3f` et `#d79a5e`, lumière `#e8965a`, motif : des mains de cuivre, serrées comme une foule. Une seule n’est pas remplie, si « Mille mains »
- *La marée chaude* : `#4a7267` et `#e8d9b5`, lumière `#e8965a`, motif : des vagues, de la vapeur, et des bulles prises dans du verre, si « La marée chaude »
- *La ville qui penche* : `#57514d` et `#c9a58a`, lumière `#c98a66`, motif : des cheminées qui penchent, et un lit aux pieds de quatre hauteurs, si « La cité couchée »
- **Attentine** : J’étais la première, sur les cinq mille. Ce n’est écrit nulle part sur votre cape. Je vous le signale, c’est tout.

**Un souvenir, un petit** `outfit_memory_night`, rare. Tu en as laissé un devant une porte. L’étui est là pour le prochain.

- **Se gagne** : donner sa voix au vote « Ce dont AELYRA se souviendra », dès la semaine 47, la première année seulement
- **Dans l’armoire, avant** : Reviens donner ta voix quand on ne pourra plus marcher sans écraser un souvenir.
- **Pièces** : demi-cape, étui de voyage
- *Boîtes sur l’étagère* : `#5a4a3a` et `#d6bf94`, motif : des boîtes sur des étagères, une main posée à plat sur la porte, si « La maison des noms »
- *Notes dans la marge* : `#e2d8c2` et `#5a3f3a`, motif : des lignes barrées, et des réponses à l’envers dans la marge, si « La dette rendue »
- *Mille cahiers* : `#4b5d4a` et `#e6cf9c`, motif : des cahiers de toutes les tailles. Un seul porte une moustache, si « Mille cahiers »
- **Relisène** : J’ai marché sur un souvenir, cette nuit-là. Un tout petit. J’ai demandé pardon. Quelqu’un m’a répondu.

**Quatre nuits debout** `outfit_four_nights`, légendaire. Quatre fois la ville a choisi, et quatre fois tu étais là. La cape raconte tout dans l’ordre.

- **Se gagne** : donner sa voix à 4 votes, dès la semaine 11, la première année seulement
- **Dans l’armoire, avant** : Réponds aux quatre grands votes de l’année. Aucun ne se rattrape.
- **Pièces** : cape de relève, lanterne d’épaule, brassard de fonte
- *Quatre bandes* : `#2f3348` et `#d9c08a`, lumière `#ffd9a0`, les quatre motifs des votes, dans l’ordre
- **Perluise** : Quatre bandes. Je les ai recomptées : quatre. J’ai une pièce pleine de registres, et rien n’y tombe aussi juste.

#### Donjons

**Personne derrière** `outfit_alone`, épique. Trois fois, personne derrière toi. Tu as rapporté un objet de chaque fois, pour qu’on te croie.

- **Se gagne** : finir 3 donjons différents sans personne avec soi, dès la semaine 6
- **Dans l’armoire, avant** : Finis des donjons sans équipe, à pleine difficulté. Personne ne t’en voudra d’essayer.
- **Pièces** : trousseau, épaulière de mue
- *Preuves à l’appui* : `#8a7458` et `#3f352c`
- **Estocandre** : Trois fois, sans personne. Je ne te félicite pas. Demain, j’aurai six élèves qui voudront faire pareil, et deux mains pour les recoudre.

**Sans aucun motif** `outfit_alone_all`, légendaire. Onze donjons, et personne derrière toi. La cape ne porte aucun motif. On te demandera, et tu raconteras.

- **Se gagne** : finir 11 donjons différents sans personne avec soi, dès la semaine 14
- **Dans l’armoire, avant** : Finis les onze donjons, sans personne. On ne te le demande pas.
- **Pièces** : cape de relève, trousseau, épaulière de mue
- *Tout uni* : `#2a2d33` et `#a39c8c`
- **Mailleroc** : Onze. Et personne pour te tenir la lampe. La prochaine fois, tu frappes chez moi. Même si je dors. Surtout si je dors.

**Un visage dans la foule** `outfit_thousand`, épique. Le masque se porte à l’envers : c’est l’intérieur qui garde la forme d’un vrai visage.

- **Se gagne** : finir « La Nuit des Mille Noms » à pleine difficulté, dès la semaine 13
- **Dans l’armoire, avant** : La Nuit des Mille Noms se finit à plusieurs. Regarde bien qui est à côté de toi.
- **Pièces** : demi-cape, masque retourné
- *À l’envers* : `#5e5468` et `#e5d6c3`
- **Sermendois** : Tu le portes à l’envers. … Oui. C’est dans ce sens-là qu’on les reconnaît.

**Si quelqu’un lit ceci** `outfit_twelve`, épique. Douze descentes, une lumière à l’épaule. De l’autre côté, quelqu’un comptait tes pas.

- **Se gagne** : finir 12 donjons différents à pleine difficulté, dès la semaine 50
- **Dans l’armoire, avant** : Finis les douze donjons à pleine difficulté. Quelqu’un t’entend marcher.
- **Pièces** : écharpe pour deux, lanterne d’épaule
- *Quelqu’un veille* : `#7a3f3a` et `#f0dcc0`, lumière `#ffd9a0`
- **Ricochel** : Ta lampe, ils la voient peut-être, en face. Dans le doute, marche plus fort.

#### Fêtes

**Treize, j’ai compté** `outfit_thirteen`, rare. Douze traits bien droits, et un treizième qui penche. Tout le monde a compté pareil.

- **Se gagne** : passer 3 jours à « Le Treizième Coup », dès la semaine 8
- **Dans l’armoire, avant** : Viens trois soirs écouter la cloche, la semaine où personne n’est d’accord sur l’heure.
- **Pièces** : lanterne d’épaule, plaquette
- *Douze plus un* : `#7d6338` et `#f0e3c2`, lumière `#ffdf9a`, signe : douze traits droits, et un treizième qui penche
- **Ardoiselle** : Treize traits. Tu vois ? Je ne suis pas folle. … Enfin, ça ne prouve rien. Mais c’est joli.

**Prêté, jamais rendu** `outfit_archives`, rare. L’étui vient des archives. Le masque aussi. Personne n’a rien réclamé, et c’est bien le problème.

- **Se gagne** : passer 3 jours à « Les archives ouvertes », dès la semaine 12
- **Dans l’armoire, avant** : Passe trois jours dans les archives de Tessane, quand elles laissent la porte ouverte.
- **Pièces** : étui de voyage, masque retourné
- *Prêt de longue durée* : `#6f5f4a` et `#dccfb4`
- **Dorméline** : Cet étui a une fiche. Dessus, j’ai écrit : « rendu ». C’est plus simple pour tout le monde. Surtout pour l’étui.

**Peau neuve** `outfit_new_skin`, rare. Le Titan change de peau une fois l’an. Il en laisse assez pour tout le monde.

- **Se gagne** : passer 3 jours à « Mue des passages », dès la semaine 17
- **Dans l’armoire, avant** : Passe trois jours sur les Sentiers d’Ambre, pendant qu’ils changent de peau.
- **Pièces** : écharpe pour deux, épaulière de mue
- *Ambre tendre* : `#b9833a` et `#f3e2b8`
- **Nordévie** : Tu as gardé un morceau du chemin. Fais voir. … C’est celui que j’ai mis six mois à dessiner. Il est très bien sur toi.

**Trois points de suture** `outfit_suture`, rare. L’épaulière est recousue au gros fil. Soignerude dit que c’est la plus solide, maintenant.

- **Se gagne** : passer 3 jours à « Camp de suture », dès la semaine 30
- **Dans l’armoire, avant** : Donne un coup de main au camp de suture, trois jours, à la suite ou non.
- **Pièces** : épaulière de mue, sac tout prêt
- *Au gros fil* : `#a39c8b` et `#5b2f2a`
- **Soignerude** : Ne la ménage pas. Ce qui a été recousu tient mieux que le reste. Je ne parle pas que de l’épaulière.

**La seconde fête** `outfit_second_feast`, rare. Une lanterne allumée à la seconde fête. La première s’était arrêtée au milieu.

- **Se gagne** : passer 3 jours à « La seconde fête des marées », dès la semaine 51, la première année seulement
- **Dans l’armoire, avant** : Reste trois soirs sur le quai, quand la voile remontera.
- **Pièces** : lanterne d’épaule, épaulière de mue
- *Jusqu’au bout* : `#e0d4ba` et `#4a5480`, lumière `#ffd9a0`
- **Vadrille** : On a la même lanterne. La mienne a un beignet dedans. C’est pour plus tard.

#### Voyages

**Un escargot entier** `outfit_snail`, épique. Elles signaient chacune d’une moitié d’escargot. Sur ta plaquette, il est entier.

- **Se gagne** : lire 36 stèles, dès la semaine 2
- **Dans l’armoire, avant** : Lis toutes les stèles. Elles ont l’air signées par un escargot.
- **Pièces** : étui de voyage, épaulière de mue, plaquette
- *Les deux moitiés* : `#b39a74` et `#4a3b2c`, signe : un escargot entier, coquille des deux côtés
- **Cartemond** : Huit cents ans avant moi, quelqu’un signait ses relevés. D’un escargot. J’ai mis un aigle, moi. Je me sens ridicule.

**Toujours dans le coin** `outfit_around`, épique. Quarante services rendus, et des poches pleines de remerciements. Il y a surtout des noix.

- **Se gagne** : rendre 40 missions différentes, dès la semaine 2
- **Dans l’armoire, avant** : Rends quarante services différents. Le tableau change chaque semaine, les gens aussi.
- **Pièces** : écharpe pour deux, sac tout prêt
- *Poches pleines* : `#5f7350` et `#e8d8a8`
- **Missivelle** : Quarante ? J’ai fait ça quarante ans. On me donnait des chaussettes. Toi, des noix. Le métier se perd.

**Sur la passerelle** `outfit_gangway`, rare. Dix rencontres, et tu étais au milieu. Les deux villes te saluent, chacune de son côté.

- **Se gagne** : être là à 10 rencontres différentes, dès la semaine 2
- **Dans l’armoire, avant** : Sois là quand deux villes se croisent. Il y a dix façons de se dire bonjour.
- **Pièces** : écharpe pour deux, étui de voyage
- *Entre deux villes* : `#4a6076` et `#e0a86b`
- **Matinille** : Ostrelle repart dans deux minutes, et tu fais encore signe à l’autre. C’est comme ça qu’on rate les deux.

#### Savoir-faire

**Des poils partout** `outfit_births`, rare. Des poils, des plumes, des écailles, et une lampe pour les nuits de naissance.

- **Se gagne** : veiller la naissance de 6 espèces différentes, dès la semaine 8
- **Dans l’armoire, avant** : Veille les naissances de six espèces différentes. Prévois du café.
- **Pièces** : sac tout prêt, lanterne d’épaule
- *Nuit blanche* : `#c2a785` et `#4f3c2b`, lumière `#ffe0a8`
- **Crinolande** : Tu as une plume dans les cheveux et du foin dans la poche. Non, laisse. Ça veut dire que tout le monde va bien, là-bas.

**Les mains dans tout** `outfit_crafts`, rare. Un brassard brûlé à la forge, taché à la cuisine, et recollé à la menuiserie.

- **Se gagne** : réussir 30 recettes différentes, dès la semaine 2
- **Dans l’armoire, avant** : Réussis trente recettes différentes, dans les métiers que tu veux.
- **Pièces** : brassard de fonte, sac tout prêt
- *Taches d’origine* : `#4a4541` et `#c79a68`, lumière `#e8965a`
- **Enclumine** : Ça, c’est de la colle. Ça, c’est de la soupe. Et ça, c’est mon poinçon. Tu me le rends quand tu veux. Aujourd’hui, par exemple.

**Ton nom au mur** `outfit_wall`, rare. Six chantiers portent ton nom, sans dire combien tu as donné. Toi non plus.

- **Se gagne** : faire graver son nom sur 6 chantiers, dès la semaine 2, la première année seulement
- **Dans l’armoire, avant** : Fais graver ton nom sur six Grands Travaux. Le montant reste entre toi et le mur.
- **Pièces** : brassard de fonte, plaquette
- *Sans montant* : `#d7cdb8` et `#4c5a55`, lumière `#e0a878`, signe : trois briques, un nom sur celle du milieu
- **Posaterre** : Six murs avec ton nom. J’en ai monté un septième, à Lauze. Il penche. Personne n’a encore voulu signer.

**Une fenêtre allumée** `outfit_lit_window`, légendaire. Des tuiles de nacre sur les épaules et, dans le dos, une fenêtre allumée. C’est pour la personne qui te suit.

- **Se gagne** : à faire coudre par Faufiline : Nacre de la treizième marée × 13, Fil de Mémoire × 3, Fibre de Nervure × 12 et 200 or, après « La treizième marée », dès la semaine 24
- **Dans l’armoire, avant** : Faufiline sait coudre la nacre. Il en faut beaucoup, et la mer n’en donnera pas toujours.
- **Pièces** : tuiles de nacre, plaquette
- *Côté rue* : `#e6dfe6` et `#7f9aab`, lumière `#ffe2a0`, signe : une fenêtre à deux carreaux
- **Faufiline** : Ne te retourne pas, je vérifie la fenêtre. … Elle tient. Marche devant. On te suivra, tu verras.

### Les souvenirs du trousseau

Un par donjon fini sans personne avec soi.

- Les Maillons d’Oréa : **un rivet rouge**. Un rivet de maillon, peint en rouge, tête aplatie.
- Galerie des Murmures : **un sourcil de masque**. Un sourcil de bois, levé, comme pour dire « ah bon ? ».
- Sous les Vannes-Basses : **une clé de vanne**. Une clé à quatre pans. Elle n’ouvre plus rien.
- La Maison de l’hôte : **un coin de nappe**. Un triangle de toile raide, avec une tache ronde de verre.
- Le Greffe des Serments : **une plume qui raye**. Une plume dont la pointe a trop servi, d’un seul côté.
- L’Ancre rouillée : **une fleur de rouille**. Cinq écailles de rouille, tombées ensemble.
- Le Haut-Fourneau muet : **une goutte de fonte**. Une goutte noire et lisse, encore tiède.
- Le Couloir des veilles : **une mèche de lampe**. Une mèche tressée. Soixante et un ans de service.
- Le Pont qui crie : **un clou de planche**. Un clou tordu deux fois, et remis droit deux fois.
- Le Phare mort : **un éclat de verre**. Un éclat de lentille. La lumière y arrive en retard.
- Le Couloir d’en face : **un petit crochet vide**. Un crochet de cuivre, posé à hauteur d’enfant.
