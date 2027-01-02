# L'arrivée à Oréa : la voile, les treize coups, et la personne oubliée

Fiche de mise en scène du 2 janvier 2027. Elle sert aux scènes animées, aux habitants du quai, à la musique et à Unreal. Elle suit les quêtes `q_first`, `q_veil_orea` et `q_lantern_echoes` : chaque réplique citée ici est dans les données, mot pour mot, et un essai le vérifie (`tests/story/test_guides.py`).

État : texte écrit, mise en scène non commencée dans Unreal.

La fête des marées tombe **à la fin de l'automne**. Il fait déjà nuit, l'air est doux près des braseros et froid au bout de la jetée. L'hiver commence le lendemain, avec l'arrêt.

## À quoi sert la scène

Faire aimer quelqu'un en dix minutes, puis le faire oublier sans que personne ne le dise. Le joueur doit sentir qu'il manque quelque chose avant de comprendre quoi. Il le comprendra à la semaine 14, sur un banc, devant deux beignets entamés.

## Les règles à ne pas casser

1. **On ne montre jamais une disparition.** Ni fondu, ni poussière, ni lumière. Le regard est ailleurs. Quand il revient, la place est vide.
2. **Treize personnes, pas une de plus.** La liste est close et les joueurs compteront. Sept disparaissent sur le quai. Toute autre place vide serait une erreur.
3. **Personne ne sait qu'il manque quelqu'un.** Ni larmes, ni affiches, ni recherches. On regarde ce que l'on a dans la main, et l'on ne sait plus pourquoi.
4. **La cloche n'a pas sonné.** C'est celle du refuge, et son battant est emmailloté pour la fête. Tout le monde croit l'entendre. Si elle entre dans le cadre, elle ne bouge pas. Les coups viennent d'en dessous.
5. **Sous-titres : « [un coup] »**, jamais « [cloche] ». Sinon le jeu ment au joueur sourd, et donne l'indice aux autres.
6. **Vadrille et le joueur n'ont pas de genre.** Ni dans le texte, ni dans ce qu'on dit d'eux.
7. **Le Titan ne parle pas.** Il marche, puis il ne marche plus.
8. À l'écran, on lit Toumandre, Voltebrise et Arpemonde. Les clés `Kwang`, `Yin` et `Voyageur` restent dans le code.

## Le pas d'Oréa

Un pied se pose toutes les **8 secondes** (horloge de la musique). Avant le treizième coup, tout le quai vit dessus sans y penser : les verres tintent, les lanternes penchent, l'eau des seaux fait un rond, et la foule plie les genoux au même instant. Personne ne le remarque, sauf les deux qui arrivent.

La voile aussi en dépend. Il n'y a presque pas de vent ce soir : **c'est la marche d'Oréa qui gonfle la toile**. Le jour où elle s'arrête, la voile pend.

## Les trois mains tendues

Toumandre, Voltebrise et Arpemonde sont des habitants que l'on rencontre, pas des personnages que l'on joue (décision de Micka du 30 décembre 2026). Le joueur est l'un des cinq héros, et sa voie dit lequel des trois tient sa corde. Tous trois sont au pied du phare ce soir-là : la voile se hisse par trois cordes, en éventail.

| | Silhouette | Geste qui le signe | Sur la corde | Au treizième coup |
|---|---|---|---|---|
| **Toumandre**, l'Ordre de la Foudre | Très grand, épaules en avant comme s'il portait déjà quelqu'un, manches roulées. Sur l'avant-bras droit, la marque en fougère que laisse la foudre | Pose la main à plat sur le sol ou sur un mur, pour sentir le pas | Ne tire pas. Attend qu'Oréa respire, et tire avec elle | Lâche la corde, s'agenouille, main à plat sur les planches. Il compte. Il n'y a plus rien à compter |
| **Voltebrise**, les danseuses du vent | Mince, pieds nus, des rubans cousus aux poignets et aux chevilles pour lire l'air | Un doigt levé, les yeux fermés | Ne retient jamais la toile, elle la suit | Les rubans retombent tous ensemble. Elle écoute le sol |
| **Arpemonde**, les éclaireurs des marées | Long manteau rapiécé, chaque pièce est un bout de vieille carte cirée. Du fusain sur les doigts, une boussole au cou | Fait un grand pas pour mesurer, puis recompte | Un nœud que personne au port ne connaît | Sa boussole fait un tour complet, puis montre le large |

Les modèles du prototype ne servent qu'aux essais techniques.

## Le déroulé

Le joueur garde la main partout, sauf aux temps 8 à 11, où la caméra le guide environ 70 secondes.

### 1. Le refuge (quête « Premiers pas sur Oréa », 1 à 2 minutes)

Gîtelain tend deux clés, coupées dans le même morceau de métal. Le joueur prend la sienne.

- Gîtelain : Vous voilà. Deux lits, deux clés, un seul règlement : on ne court pas sur les passerelles.
- Vadrille, à Gîtelain : Garde la mienne, tu veux ? Je perds tout.
- Vadrille : Deux jours de marche pour une fête. Si les beignets sont mauvais, je te renie.
- Gîtelain : Ce coffre s'ouvre à ta main et à aucune autre. Ce que tu y ranges reste à toi, même quand la route te prend le reste.
- Gîtelain : Ce soir, c'est la fête des marées. Avant la musique, une question que je pose à tous.
- Gîtelain : Qu'est-ce que tu faisais, avant de monter sur le dos d'un Titan ?

Trois réponses : tu dessinais des chemins, tu réparais ce que les autres jettent, ou tu veillais pendant que les autres dormaient. À chacune, Vadrille glisse un souvenir. C'est la première preuve que vous vous connaissez depuis toujours.

*Pourquoi la clé :* le lendemain, Gîtelain l'aura encore dans la main, et croira à une erreur.

### 2. La porte s'ouvre (10 secondes)

La musique était un murmure derrière le bois. La porte l'ouvre d'un coup, avec la lumière. Vadrille passe devant et **marche à reculons pour continuer à te parler**. C'est son geste. Il faut qu'il soit drôle, et qu'on s'y habitue.

### 3. Les beignets (30 secondes)

À l'étal du boulanger, sous une petite lanterne.

- Vadrille : Deux. Celui de gauche est pour toi. C'est le moins beau, autant te le dire.
- *Récit* : Une bouchée dans le tien. Une bouchée dans l'autre. Vadrille mâche très lentement, les yeux au ciel.
- Vadrille : Mauvais. Je l'avais dit. Je te renie après la voile.

Puis le papier se referme sur les deux beignets, entamés d'une bouchée chacun. Vadrille le garde. La lanterne de l'étal a tout entendu.

*Pourquoi :* semaine 14, le papier, les deux bouchées, et tes mains qui prennent celui de gauche. Semaine 52, après la deuxième voile, la promesse est tenue : « je te renie ».

### 4. La traversée du quai (2 à 4 minutes, libre)

Vadrille te tire par la **manche gauche** quand la foule se serre. Deux fois. On entend en passant les phrases que les lanternes garderont (tableau plus bas). Les enfants courent dans les jambes, une lanterne tombe à l'eau, quelqu'un la repêche avec une gaffe.

### 5. Lampyrelle, au pied du phare

- Lampyrelle : Tu arrives au bon moment. La voile doit monter avant la marée, et il me manque des bras.
- Vadrille : J'ai écrit à quelqu'un d'ici, pour qu'on nous fasse visiter. Tu vas voir, tu vas m'adorer.

Lampyrelle montre alors l'un des trois, selon la voie :

- Lampyrelle, voie de la foudre : Toumandre te cherche. À la première corde, là. Il la tient comme si elle allait se sauver.
- Lampyrelle, voie du vent : Voltebrise te cherche. Suis les seuls rubans qui bougent. Il n'y a pourtant pas de vent ce soir.
- Lampyrelle, voie des marées : Arpemonde te cherche. Il a demandé son chemin à trois personnes, et à un mât.

### 6. Trois lanternes

- Lampyrelle : Avant la corde, il me manque trois lanternes. Trois têtes en l'air les gardent, et font semblant d'avoir oublié. C'est la tradition.
- Perluise : Une lanterne ? Quelle lanterne ? Ah, celle-ci. Signe là, le registre n'aime pas la fête.
- Seuillan : Prends la mienne. Une nuit par an, je monte la garde dans le noir, et j'aime ça.
- Racinore : La mienne est une graine. Elle s'allume quand on lui parle doucement.
- Vadrille, devant la graine : Je prends celle-là. Elle a une tête à tomber dans l'eau.

Perluise est à la table du registre. Derrière elle, sur un tabouret aux pieds sciés, Indélébelle corrige une ligne et suce un bâton de réglisse. Seuillan est au poste du seuil. À sa droite, Fournaubin retire son manteau pour aller tirer sur la corde, et le lui met dans les bras.

### 7. La corde, puis le nom

La corde, avec celui des trois que tu suis. C'est là que le mot prend son sens : à partir de ce soir, quelqu'un tient ta corde.

- Toumandre : Mets ta main là, sous la mienne. On ne tire pas. On attend qu'Oréa respire, et on tire avec elle.
- Toumandre : Tant que tu vis ici, c'est moi qui tiens ta corde. Si tu tombes, tu tombes sur moi. Je suis large.
- Voltebrise : Ne retiens rien. Quand la toile part, pars avec elle. C'est tout ce qu'on m'a appris. Le reste, on m'a appris à le taire.
- Voltebrise : Ta corde, c'est moi qui la tiens. Tant que tu ne la sens pas, c'est que je la tiens bien.
- Arpemonde : Ce nœud est de ma famille. Personne ne sait plus d'où il vient. Il tient. C'est déjà une preuve.
- Arpemonde : À partir de ce soir, je tiens ta corde. Si tu te perds, tire. J'arriverai. Peut-être pas par le bon côté.

La scène revient à la semaine 52, mains inversées : c'est toi qui tiens.

Le nom, à l'encre, sur la toile encore couchée :

- Lampyrelle : Chacun écrit un nom sur la toile. Le Titan ne lit pas, mais il sent le poids de l'encre.
- Vadrille : Moi, j'écris le mien en énorme. Qu'il le voie, le Titan.
- Vadrille : Et demain, on part. Tu as promis. Ça, je ne l'écris pas : il ne me croirait pas.
- Lampyrelle : Et toi, lequel tu lui confies ?

Le joueur écrit son nom, celui de quelqu'un qu'il a perdu, ou laisse un blanc. L'année s'en souviendra.

*Pourquoi :* semaine 25, dans la malle, une carte, huit épingles, et ton écriture : « Départ : le lendemain de la fête des marées. » Trois ans que tu repoussais.

### 8. La voile monte (30 secondes, caméra guidée)

La caméra part des trois cordes, en éventail. Chaque joueur voit les trois, et pas seulement la sienne : c'est ici que l'on fait connaissance avec les deux autres.

- *Récit* : Trois cordes, trois têtes. Toumandre serre la sienne à deux mains. Voltebrise ne dit pas un mot. Arpemonde fait un nœud que personne ne connaît.

Puis elle remonte avec la toile, qui se lève en trois tractions, sur trois pas d'Oréa. Trois cents lanternes. On voit passer le nom de Vadrille, immense, et à côté ce que tu as écrit : ton nom, celui de quelqu'un que tu as perdu, ou rien. La musique est à son plus haut, la foule frappe du pied avec le Titan.

- *Récit* : La voile monte. Trois cents lanternes, et sous les pieds, le pas lent que plus personne n'entend.

Une main entre dans le cadre, à gauche, et pose la lanterne-graine dans ta main gauche.

- Vadrille : Tiens-moi ça. Deux secondes.

**Ce sont ses derniers mots.** Vadrille monte sur la rambarde pour mieux voir son nom, le papier des beignets dans une main, ta manche gauche dans l'autre, et se penche au-dessus de l'eau. C'est ton bras qui retient Vadrille. On ne cadre plus son visage. On entend encore son rire, à gauche.

### 9. Douze coups (environ 24 secondes)

Réguliers. Les enfants comptent tout haut, puis tout le quai. Au douzième, les verres se lèvent, tout le monde crie. La caméra est sur la voile, puis sur les verres : à chaque coup, le rond dans le vin part du **centre**, comme si l'on frappait sous la table.

### 10. Le treizième

Il arrive un peu trop tard, en plein milieu du cri de joie, plus lourd, plus bas.

- **0 s** : le sol ne bouge plus. La foule a passé sa vie à compenser ce pas : elle trébuche, tout entière, dans le même sens, puis se fige, chacun avec son retard. La musique s'arrête. Le violon est coupé au milieu de sa note.
- **0 à 1 s** : les verres se taisent. La voile se vide et pend.
- **1 à 6 s** : les lanternes continuent de se balancer, de moins en moins. Ce sont les dernières choses qui marchent encore.
- **6 à 10 s** : plus rien. L'eau contre les pilotis. Quatre secondes entières sans un mot. C'est le premier silence d'Oréa en huit cents ans.

- *Récit* : Une cloche sonne. Douze coups pour la marée haute. Puis un treizième. *(pendant les coups)*
- *Récit* : Le sol cesse de bouger. Les verres se taisent sur les tables. Oréa vient de s'arrêter.
- Seuillan, un manteau dans les bras, tourné vers sa droite : Personne ne bouge. Personne ne… Pourquoi personne ne bouge ?

### 11. Tes mains

Ton bras retenait un poids. Au treizième coup, il remonte tout seul, d'un rien. Ton corps s'en aperçoit avant toi. La caméra descend le long de la voile, puis de ton bras gauche. Le tissu de la manche garde, une seconde, **le pli de quatre doigts**. Il se défroisse. À droite, la lanterne de Perluise. À gauche, la graine, qui se referme et s'éteint : plus personne ne lui parle.

- *Récit* : Tu as une lanterne dans chaque main. Tu ne sais plus pour qui était la deuxième.

Rien d'autre. Pas de musique, pas de nom, pas de gros plan sur la place vide. Le joueur tournera la tête tout seul.

### 12. Celui des trois que tu suis

- Toumandre, à genoux : On m'a décrit ce silence le jour de mon serment. Comme une chose impossible.
- Voltebrise : Tais-toi. Écoute. … En dessous. Quelqu'un appelle.
- Arpemonde, sa boussole tournée vers le large : Il n'y a rien, par là. Ma famille a toujours beaucoup insisté là-dessus.
- Lampyrelle : Huit cents ans. Il n'a pas manqué un seul pas en huit cents ans.

Puis le joueur reprend la main. S'il ouvre son journal, la page a changé : « Tu as aidé Lampyrelle à hisser la voile de lanternes. Puis Oréa s'est arrêtée. **Personne ne t'accompagnait.** »

## Les sept places vides

| Qui | Avant le treizième coup | Après | La réponse |
|---|---|---|---|
| **Vadrille** | À ta gauche, ta manche dans la main | La lanterne-graine dans ta main gauche | Semaines 14 et 16 |
| **Tardemain**, charpentier, toujours en retard | **C'est le violoniste.** Entre deux airs, il crie à Faufiline de lui garder une place | Deux vides pour un seul homme : un tabouret avec un violon posé dessus, et la place près de l'eau, à côté de Faufiline, qui tient deux casse-croûte | Semaine 20 |
| **Fournaubin**, garde | À la droite de Seuillan, puis sur la corde de Toumandre, sans son manteau | Le manteau dans les bras de Seuillan. Sur la corde, un écart trop grand entre deux mains | Semaine 5 |
| **Versatout**, patron de la Treizième Chope | Au comptoir de fête, il refuse l'argent de tout le monde | Renversine, un plateau plein. Trois clients tendent une pièce, et ne savent plus à qui | Semaine 6 |
| **Indélébelle**, registre du port | Sur le tabouret du fond, derrière Perluise | Le tabouret vide, une plume qui roule encore. Perluise regarde une ligne qu'elle se rappelle avoir vu écrire | Semaine 10 |
| **Écuelline**, cantinière | Elle sert la soupe, côté Vannes-Basses | Une louche debout dans une marmite. Six personnes font la queue, le bol tendu, devant personne. Puis elles s'en vont, un peu gênées | Semaine 11 |
| **Contrelise**, seconde du Passe-Houle | À bord, amarré. Elle contredit Bastingale, le thé à la main | Deux tasses sur la lisse. Celle de gauche fume encore | Semaines 1 et 16 |

Les six autres ne sont pas sur le quai. Vantaume est à l'écluse : il entend treize coups et part fermer la grande porte. Finijour et Luciolin sont en bas, à la chaîne. Rémanelle monte un dîner à son père, Scellérac, dont la chaise est vide à la table d'honneur. Ricochel arrivera par la mer. Lampyrelle, elle, reste : elle n'a perdu que son nom, et le lendemain, quand on l'appelle, elle ne se retourne pas.

## Ce que les lanternes ont retenu

Cinq lanternes répètent la dernière phrase entendue. Il faut donc que ces phrases soient **dites pendant la fête**, chacune près de la sienne.

| Lanterne | Dite par | Où |
|---|---|---|
| « … garde-moi une place près de l'eau, j'arrive… » | Tardemain, violon sous le bras | Devant les musiciens |
| « … non, c'est moi qui offre, tu paieras l'an prochain… » | Versatout | Comptoir de la Treizième Chope |
| « … dis, il est où, papa ? Quel papa ? » | Pépielle, neuf ans, juste avant le coup. Une voisine, juste après | Au début de la rangée de lampes qui va vers l'écluse |
| « … relève de la garde. Qui est de relève ? » | Le sergent avant, Seuillan après | Poste du seuil |
| Un rire, puis « Mauvais. Je l'avais dit. Je te renie après la voile. » | Vadrille, la bouche pleine | Étal des beignets |

## Les jours suivants

- **Les lanternes restent allumées**, et parlent si l'on s'approche. Personne n'ose les décrocher.
- **La voile reste hissée** jusqu'à la semaine 4, parce qu'on vient y relire les noms. Elle pend. À côté de ce que le joueur a écrit, des lettres énormes ont pâli jour après jour : il n'en reste que la place. Lampyrelle la lui montrera à la semaine 16.
- On se cogne : tout le monde a le mal de terre. Les tableaux pendent droit. La nuit, c'est le silence qui réveille, et l'on sort sur le pas de sa porte.
- **Seuillan garde seul**, dans un manteau trop grand, toujours à gauche. Il ne comble jamais la place de droite. Ne doublez pas ce poste.
- Faufiline chasse qui s'assoit près d'elle, puis s'excuse. À midi et demi, elle donne un casse-croûte aux mouettes sans savoir pourquoi.
- Bastingale ne dort plus. À la Chope, la tournée est « déjà payée ». Le violon a fini pendu à un clou : on le prête à tout le monde.
- Des traînées de graisse vont vers le sol, pas vers la mer. Des caisses s'en vont la nuit.
- Treize coups reviennent toutes les nuits. Les gens accélèrent un peu.

À éviter : pleurs, avis de recherche, prières devant une place vide, gardes en armes partout. La peur d'Oréa est polie.

## Un an plus tard

La scène se rejoue à la semaine 52, et chaque chose y répond. Même refuge, deux clés. Vadrille : « cette fois, tu me tiens par la manche ». Douze coups, puis plus rien : tout le monde a lâché son verre pour tenir la main d'à côté. Et le treizième, c'est tout le quai qui le frappe, du pied. Gardez donc les mêmes cadres, les mêmes places et le même air : ils serviront deux fois.

Deux sons posés dès l'écran de choix du héros reviennent, eux aussi. Aucun texte ni aucun écran ne doit les expliquer.

| Son | Première fois | Retour |
|---|---|---|
| Le rire du puits, prise `haltes/rire_02` du catalogue des sons | Écran de choix du héros | La même prise, quand la lanterne-graine s'ouvre (« La deuxième clé », semaine 16) |
| Une fausse note, sifflée une fois dans le blanc du Serment : le fa dièse d'Halmyre, que le monde a oublié | Écran de choix du héros, avant que l'orchestre ne joue quoi que ce soit dans ce blanc | Semaine 52, aux derniers beignets : le même sifflet, puis la même note tenue très grave sous le quai, puis le pas d'Oréa et toutes les tasses |
