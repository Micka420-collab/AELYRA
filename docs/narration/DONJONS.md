# Les douze donjons de l’année un

Ce livret est produit par `python -m tools.story.render` depuis `design/data`. Corriger les données, puis relancer la commande. Les textes sont écrits, la mise en jeu dans Unreal reste à faire.

Chaque donjon se découvre dans une quête, puis reste ouvert toute l’année. Ses monstres sont les mêmes pour tout le monde : rien ne s’adoucit pour qui vient sans équipe. Quand un donjon a un mode récit, il s’ouvre après deux défaites : on y entre seul, aux côtés d’un personnage, et il ne rapporte que la suite de la quête. La difficulté et le butin sont dans `dungeons.json`. Les salles, les boss et les répliques changent selon les choix du serveur et les tiens, et un détail change chaque semaine.

Un boss peut porter deux noms. Dans la quête, on affronte la personne elle-même. Chaque semaine ensuite, on affronte ce qui en est resté, avec la même fiche de combat.

| Semaine | Donjon | Boss de la semaine | Dans la quête, quand le nom change |
|---|---|---|---|
| 4 | Les Maillons d’Oréa | Le Casque rouge |  |
| 6 | Galerie des Murmures | Veilleur d’Oubli |  |
| 13 | La Nuit des Mille Noms | Gardien des Mille Visages |  |
| 14 | Sous les Vannes-Basses | Le Gardien de la chaîne / La Mère de la Pente / Le Portier du sas / Le Chœur noyé |  |
| 17 | La Maison de l’hôte | L’Habit vide | L’hôte sans visage |
| 21 | Le Greffe des Serments | La Rature | Le Greffier |
| 28 | L’Ancre rouillée | Nœud de rouille |  |
| 31 | Le Haut-Fourneau muet | L’Armure de coulée | Contremaître Coulefonte |
| 37 | Le Couloir des veilles | La Dernière Veilleuse |  |
| 38 | Le Pont qui crie | Le Gardien du pont |  |
| 42 | Le Phare mort | L’Écho de la balise |  |
| 50 | Le Couloir d’en face | Le Coup sans réponse | Le Premier Coup |

## Les Maillons d’Oréa

*La relève n’est jamais venue*

Sous les trappes du quai, les gardes de cendre font toujours leur ronde autour de la chaîne. Personne ne leur a dit qu’ils pouvaient rentrer.

- **Lieu** : Dessous d’Oréa, dès la semaine 4, après « Sous Oréa »
- **Équipe conseillée par l’histoire** : 3
- **Mode récit** : Toisefond, après 2 défaites
- **Pourquoi y retourner** : À la Treizième Chope, Toisefond raconte votre descente. Dans sa version, les gardes sont douze, la chaîne mord, et le casque rouge touche le plafond. On y retourne pour vérifier. Il a un peu raison.
- **Titre gagné** : La Treizième Ronde
- **Avant d’entrer seul·e**, Toisefond : En solitaire ? J’ai connu quelqu’un qui l’a fait. Je le raconte encore. Il aimerait bien que j’arrête.
- **Avant d’entrer à plusieurs**, Toisefond : Vous êtes plusieurs, c’est mieux. En bas, on ne se perd pas tant que quelqu’un râle derrière.

**1. L’échelle des pêcheurs**

*Le bruit attire la ronde. On avance quand la chaîne travaille, on s’arrête quand elle se tait.*

- *Récit* : Quarante barreaux. Au trente-neuvième, quelqu’un a gravé : « Attention, il manque le quarantième. »
- *Récit* : La carapace commence là. Elle est tiède. On retire sa main, puis on la remet, par politesse.
- **Toisefond** : Dans ma version, il y avait des crabes. … Il y a des crabes ? Je le savais. Je n’étais pas sûr, mais je le savais.

**2. La ronde de cendre**

*Un garde salue avant de frapper. Qui rend le salut gagne une seconde.*

- *Récit* : Ils vont par quatre, au même pas. Si tu marches dans leur rythme, le dernier se pousse pour te faire une place.
- *Récit* : À leur ceinture, des clés qui n’ouvrent plus rien, et des gamelles encore pleines. Personne ne leur a sonné la pause.
- *Récit* *(« La fin de la journée » terminée)* : L’un d’eux porte un tablier. Tu penses à Finijour, qui dîne chez Mailleroc. Tu frappes un peu moins fort.
- *Récit* : Un garde touché ne tombe pas. Il s’assoit, pose son arme sur ses genoux, et attend qu’on lui dise la suite.

**3. Le réfectoire des ancriers**

*Une lampe tenue haut calme les gardes proches. Qui la tient ne frappe pas. En solitaire, on la prend pour souffler, on la repose pour frapper.*

- *Récit* : Une longue table, trente places, trente assiettes propres. Un écriteau : « Pas de souvenirs à table. »
- *Récit* : Sur le mur, des croix à la craie, une par oublié. La dernière colonne est écrite de plus en plus petit, pour que ça tienne.

**4. Le puits de la chaîne**

*La chaîne se tend toutes les treize mesures. Elle fauche ce qui dépasse.*

- *Récit* *(tant que le vote « La tempête des serments » n’est pas tranché)* : La chaîne descend dans le noir. Quand elle tire, toute la ville retient son souffle, et ne sait pas pourquoi.
- *Récit* *(si « Les Vannes tiennent »)* : La chaîne est doublée, et brille comme un couteau. Elle tire plus fort qu’avant. Elle a l’air d’en être fière.
- *Récit* *(si « Le quartier marche »)* : La chaîne pend, lâche. Une plaque a glissé tout près, pour s’y appuyer. On dirait une main posée sur une rampe.
- *Récit* *(si « Le port des profondeurs »)* : La chaîne sert de rampe d’escalier. Des gens de Halmyre y ont noué des chiffons, un tous les cent maillons, pour se compter.
- *Récit* *(si « Les rues noyées »)* : L’eau est montée jusqu’au vingtième maillon. La chaîne la fend sans bruit. En dessous, quelque chose nage dans l’autre sens.
- *Récit* : Tout en bas, un casque rouge attend, trop grand pour la tête de n’importe qui.

**Boss : Le Casque rouge** `red_helm`

- **Qui c’est** : La consigne d’un garde, répétée si longtemps qu’elle tient debout toute seule.
- **Ce qu’il veut** : Qu’on vienne le relever.
- **Comment cela se voit au combat** : Il défend la porte, jamais lui-même. Qui se met à côté de lui, comme pour la relève, voit presque tous ses coups passer devant.

À l’entrée :

- *Récit* : Il ne dit pas « halte ». Il dit : « Relève ? » Et il attend la réponse, l’arme levée, avec un peu d’espoir.
- *Récit* *(« Le premier qui rit a perdu » terminée)* : Ce n’est pas Luciolin. Luciolin a retrouvé sa sœur. C’est la consigne de Luciolin, qui n’a pas trouvé la sortie.
- *Récit* *(sauf « Le premier qui rit a perdu » terminée)* : Ce n’est pas le garde que tu as trouvé devant la dernière porte. Lui avait un visage. Celui-ci n’a que la consigne.

À mi-combat :

- *Récit* : Il frappe à droite, à gauche, puis droit devant, dans l’ordre du règlement. À la troisième fois, tu connais le règlement.

À la fin :

- *Récit* : Quelqu’un répond enfin : « Relève prise. » Le casque tombe et roule jusqu’à tes pieds. Il n’y avait personne dedans.
- **Toisefond** : Et là, dans ma version, il me serre la main. … Il ne t’a pas serré la main ? C’est un détail.

**Un détail différent chaque semaine**

1. Cette semaine, la ronde passe dans l’autre sens. Personne ne sait qui a donné l’ordre. On soupçonne un crabe.
2. Quelqu’un a laissé trente parts de tarte dans le réfectoire. Il en reste vingt-neuf. Un garde a des miettes sur son plastron.
3. Un garde chante sous son casque. Trois notes, toujours les mêmes. En haut, Pépielle jure que c’est sa chanson.
4. La craie du mur est neuve. À la place d’une croix, on a dessiné une petite maison.

**Bien caché**

- Le réfectoire des ancriers : Sous la table du réfectoire, à hauteur de genou, un mot d’une écriture d’enfant. On le touche. L’encre tache encore. Le mot : « Si ».


## Galerie des Murmures

*Rien ne s’est passé ici*

Les noms d’Oréa descendent dans la Galerie. Quelqu’un doit les ramasser avant qu’une vieille consigne ne les efface pour de bon.

- **Lieu** : Galerie des Murmures, dès la semaine 6, après « Les Portes Oubliées »
- **Équipe conseillée par l’histoire** : 3
- **Mode récit** : Sanlaisse, après 2 défaites
- **Pourquoi y retourner** : Chaque semaine, il neige de nouveaux prénoms. Et chaque semaine, le Veilleur se rassoit, se relève et demande sa consigne. Tant qu’on ne lui en donne pas une autre, il reprend la première.
- **Titre gagné** : Nom bien accroché
- **Avant d’entrer seul·e**, Sanlaisse : Sans personne pour te rappeler ton nom ? Alors écris-le dans ta main. Dans les deux. J’ai déjà perdu une main, une fois, pendant une heure.
- **Avant d’entrer à plusieurs**, Sanlaisse : Avant d’entrer, chacun retient le nom de son voisin. C’est la seule armure qui serve, là-dedans.

**1. Le seuil**

*Un masque porté fait oublier qui l’on est, mais les autres masques cessent d’attaquer.*

- *Récit* : Les visages de plâtre ferment les yeux. L’un d’eux ronfle. On passe sur la pointe des pieds.
- *Récit* : Trois masques se décrochent. Ils ne veulent pas te mordre. Ils veulent ta tête, pour la soirée.

**2. Les copistes**

*Tant qu’un scribe écrit, la salle rétrécit. On lui prend sa plume avant de lui prendre sa vie.*

- *Récit* : Des scribes sans visage recopient la même page. À chaque copie, il manque une ligne. Ils ont l’air de travailler très bien.
- *Récit* : Sur une table, une copie de ton nom. Il lui manque une lettre. Quelqu’un l’a corrigée au crayon, dans la marge.

**3. L’Archiviste sans visage**

*Il range tout ce qui bouge. Rester groupé, c’est être rangé ensemble.*

- *Récit* : Il pousse un chariot et classe les souvenirs par taille. Il te mesure du regard, enfin, d’une absence de regard.
- *Récit* *(après « L’envoyer à toutes les cités »)* : Son chariot est vide. Tessane a envoyé sa liste partout, et des gens sont venus se chercher. Il ne sait plus quoi pousser.
- *Récit* *(après « La garder ici, et la lire à qui le demande »)* : Il a entendu parler de Dorméline, qui lit la liste à voix haute. Il essaie. Il n’a pas de bouche. Ça lui coûte beaucoup.

**4. La salle qui répète**

*Un mot crié revient trois fois. Le nom d’un allié crié trois fois lui rend des forces.*

- *Récit* : Ici, le dernier mot prononcé reste jusqu’au suivant. Pendant deux siècles, ce fut « zut ». Écoute : celui d’aujourd’hui tourne déjà.
- *Récit* : Un prénom tombe dans ta manche. Tu le dis tout haut. Quelque part dans la ville, quelqu’un se retourne.

**Boss : Veilleur d’Oubli** `forget_watcher`

- **Qui c’est** : L’employé modèle d’une ville qui voulait dormir. On lui a dit : « Rien ne s’est passé ici. » Il y veille.
- **Ce qu’il veut** : Une autre consigne, enfin.
- **Comment cela se voit au combat** : Il efface une chose à la fois : une porte, un bruit, un allié. Ce qu’on nomme à voix haute revient.

À l’entrée :

- *Récit* : « Cette salle est fermée. Elle l’a toujours été. Je vous prie d’oublier la sortie en partant. »

À mi-combat :

- *Récit* : Il a effacé la porte. Il a effacé le plafond. Il hésite devant toi, et regarde sa consigne une deuxième fois.

À la fin :

- *Récit* : Il s’assoit, les mains à plat sur les genoux. « Et maintenant, demande-t-il, je dois me souvenir de quoi ? »
- **Sanlaisse** : De ton nom, pour commencer. … Il ne le sait plus. Bon. On reviendra avec une liste.

**Un détail différent chaque semaine**

1. Il neige des surnoms, cette semaine. « Puce », « le Gros », « Mon Lapin ». Les gens viennent les réclamer en rougissant.
2. Un masque a été mis à l’endroit pendant la nuit. Il sourit. Personne n’avoue.
3. La salle répète une berceuse. Un garde de la porte dort debout depuis mardi.
4. Un scribe a signé sa page. Les autres viennent la regarder en silence. L’un d’eux s’exerce déjà, dans la marge.

**Bien caché**

- Les copistes : Au dos de la page que les scribes recopient, un mot qu’aucun d’eux n’a osé copier. Il est en bas, tout en bas, pour quelqu’un de petit. Le mot : « quelqu’un ».


## La Nuit des Mille Noms

*Il manque toujours un nom*

Au fond de la Galerie, un registre garde les visages de tous les oubliés. Il attendait une vérification. On la lui doit chaque semaine, et il faut y aller à plusieurs.

- **Lieu** : Galerie des Murmures, dès la semaine 13, après « La Nuit des Mille Noms »
- **Équipe conseillée par l’histoire** : 6 (raid)
- **Mode récit** : aucun
- **Pourquoi y retourner** : Un registre se vérifie. S’il manque un seul nom, le Gardien remet tous ses visages et recommence l’appel. Il manque toujours un nom. Sermendois dit que c’est pour cela qu’il y a une semaine prochaine.
- **Titre gagné** : Mille et un visages
- **Avant d’entrer seul·e**, Sermendois : En solitaire ? Non. La salle te montrerait quelqu’un qui te manque, et personne pour dire que ce n’est pas lui. J’ai essayé. Reviens à quatre.
- **Avant d’entrer à plusieurs**, Sermendois : Regardez votre voisin. Encore. Si vous le croisez en bas avec le visage d’un autre, il faudra le reconnaître à sa façon de marcher.

**1. L’appel**

*Chacun répond pour son voisin, jamais pour soi.*

- *Récit* : Une voix lit des noms. À chaque silence, une lampe s’éteint. Quelqu’un répond : « Présent », pour un inconnu. La lampe se rallume.
- *Récit* : « Varlopin ? » Personne. « Varlopin ? » Alors toute l’équipe, sans se concerter : « Il arrive. » La voix a l’air soulagée.

**2. Le vestiaire des visages**

*On prend le visage d’un allié, avec ses forces et ses blessures.*

- *Récit* : Mille crochets, mille visages. Un écriteau : « Merci de rendre le vôtre en sortant. »
- *Récit* : Quelqu’un de ton équipe porte ta tête. Tu ne savais pas que tu fronçais autant les sourcils.

**3. La grande tablée**

*Les absents reviennent s’asseoir. Il faut leur laisser une chaise, et tenir sans elle.*

- *Récit* : Une table pour cent. Des visages connus mangent de la soupe. On te garde une place. Il ne faut pas s’asseoir. C’est la chose la plus difficile de la nuit.
- *Récit* *(« La deuxième clé » terminée)* : Un visage te sourit, avec une dent en moins. Ce n’est pas Vadrille. Vadrille t’attend dehors, avec un beignet froid. Tu te le répètes.
- *Récit* *(sauf « La deuxième clé » terminée)* : Un visage te sourit, avec une dent en moins. Tu ne le connais pas. Tu as du mal à continuer d’avancer, et tu ne sais pas pourquoi.

**4. La salle des disputes**

*Deux visages ennemis se soignent l’un l’autre tant qu’on ne les sépare pas. Ou tant qu’on ne les réconcilie pas.*

- *Récit* : Un masque en colère et un masque de vieille femme. Raccrochés côte à côte, ils ont tenu une semaine. C’est reparti. C’est à propos d’un saladier.

**Boss : Gardien des Mille Visages** `thousand_faces`

- **Qui c’est** : Un registre à qui personne n’a jamais dit : « C’est complet. »
- **Ce qu’il veut** : Vérifier, encore, jusqu’à ce que le compte soit bon.
- **Comment cela se voit au combat** : À chaque visage frappé, il grandit. À chaque visage reconnu, il rapetisse. L’équipe doit se partager les noms.

À l’entrée :

- *Récit* : Il prend ton visage, et l’air de quelqu’un qui a une question. Il l’a. « Combien êtes-vous ? » Réponds vite. Et juste.

À mi-combat :

- *Récit* : Il porte tous les visages de l’équipe à la fois. Vous vous regardez. Quelqu’un crie : « Le vrai, c’est celui qui a peur ! » Ça ne vous aide pas.
- *Récit* *(si « Les Vannes tiennent »)* : La chaîne tire, tout là-haut. Il lui pousse un visage de plus à chaque secousse. Ceux des Vannes-Basses. Il a l’air navré.

À la fin :

- *Récit* : Vous dites les noms ensemble. Il coche, il coche, il s’arrête. « Il en manque un. » Et il a l’air presque content : « Revenez. »

**Un détail différent chaque semaine**

1. Nuit calme : on a trouvé un visage sur un banc du quai. Il dormait. Sermendois l’a rapporté sous son manteau.
2. On n’avait rien demandé : le registre a ajouté une colonne, « Aimait ». Elle se remplit très vite. Les fautes sont nombreuses.
3. Mardi, deux visages se sont échangé leurs crochets. L’Archiviste a failli en lâcher son chariot. Eux, non.
4. Silence dans la salle : l’appel s’arrête sur un nom que tout le monde connaît. C’est celui du chien de Lampyrelle.

**Bien caché**

- La grande tablée : Sur la nappe, entre deux assiettes, un mot que l’on prend d’abord pour une tache. Il est à l’envers, comme écrit par quelqu’un assis en face. Le mot : « lit ».


## Sous les Vannes-Basses

*Ce que la tempête a laissé*

La tempête a changé les Vannes-Basses, et le changement a ouvert un passage vers le bas. Au fond, quelque chose s’est installé. Le quartier ne sait pas encore s’il faut lui en vouloir.

- **Lieu** : Vannes-Basses, dès la semaine 14, après « Craie sur les portes / L’escalier sans rue / Le guichet des deux eaux / Le Café du Lavoir »
- **Équipe conseillée par l’histoire** : 1
- **Mode récit** : Digueval, après 2 défaites
- **Pourquoi y retourner** : On ne répare pas une nuit pareille en une semaine. Le trou se rouvre à chaque grande marée, avec ce qui vit dedans. Le quartier a pris l’habitude de demander de l’aide. Il s’en étonne encore.
- **Titre gagné** : Pied marin
- **Avant d’entrer seul·e**, Digueval : Sans équipe ? Le règlement l’autorise. Le règlement a été écrit par quelqu’un qui n’est jamais descendu.
- **Avant d’entrer à plusieurs**, Digueval : On vous attend, au fond. Je ne sais pas qui. Je ne sais pas quoi. C’est bien pour ça que je note vos noms à la craie. J’efface au retour.

**1. La place à la craie *(si « Les Vannes tiennent »)***

*Ici, tout près, l’Ancre tire sur un nom à chaque secousse. On le crie avant qu’il ne parte, et il reste.*

- *Récit* : L’Ancre doublée plonge au milieu de la place, dans un puits propre. On se penche. Elle se tait, comme quelqu’un surpris la bouche pleine.
- *Récit* *(après « Les lire tous, chaque soir, sur la place »)* : En haut, on lit les quatre cents noms. Sa gorge se serre à chacun. On descend pendant la lecture : on a une demi-heure.
- *Récit* *(après « Donner à chacun le nom d’un voisin »)* : En haut, chacun garde le nom d’un voisin. L’Ancre cherche, ne trouve rien, et grogne comme un ventre vide.

**2. Les maillons neufs *(si « Les Vannes tiennent »)***

*Les maillons se referment par deux. À plusieurs, on se tient de part et d’autre. En solitaire, on passe entre deux bâillements, et c’est court.*

- *Récit* : Les maillons neufs ont été coulés trop vite. Ils bougent encore. L’un d’eux se referme poliment derrière toi.
- *Récit* : Des prénoms sont coincés entre deux anneaux, comme du linge dans un volet. On les décoince. Ils sentent la soupe.

**3. La gorge *(si « Les Vannes tiennent »)***

*On avance quand elle avale. On se tient quand elle tousse.*

- *Récit* : En bas, une grande chambre de cuivre, chaude, qui déglutit. Tout ce qu’elle a mangé est là, et parle en même temps.

**4. Le marché suspendu *(si « Le quartier marche »)***

*Tout est accroché à des cordes. Couper la bonne ouvre un passage, couper la mauvaise aussi, mais vers le bas.*

- *Récit* : Sous le marché suspendu, il y a l’envers du marché : des caisses, des cordes, et un poissonnier qui avait dit : « Je descends deux minutes. »
- *Récit* *(après « En faire une place, avec des bancs »)* : De la place aux bancs, on entend les amoureux. Ils ont gravé la planche qui te tient. Elle tient quand même.
- *Récit* *(après « La laisser vide, pour le Titan »)* : La terrasse vide est juste au-dessus. Quand le Titan s’y penche, tout l’escalier se met à l’horizontale, une seconde. Vas-y.

**5. Les escaliers à l’envers *(si « Le quartier marche »)***

*La pente change de sens toutes les deux minutes. Le plafond d’avant sert de sol.*

- *Récit* : Le quartier a grimpé d’un coup. Dessous, il a laissé ses caves, tournées dans tous les sens. On entre dans l’une d’elles par la fenêtre.
- *Récit* : Une horloge marche encore, couchée. Elle sonne les heures de l’ancien quartier. Là-bas, il est toujours moins dix.

**6. Le nid dans la pente *(si « Le quartier marche »)***

*Les œufs roulent. On ne peut pas se battre et les retenir en même temps.*

- *Récit* : Un nid, fait de volets, de paniers et d’une robe de mariée. Six œufs, grands comme des tonneaux. Le septième est au bout du couloir. Il roule.

**7. Le guichet des deux eaux *(si « Le port des profondeurs »)***

*Chaque porte demande un tampon. Les tampons sont de l’autre côté de la porte.*

- *Récit* : Après la fermeture, les formulaires continuent d’arriver sous la porte. Celui-ci n’est pas mouillé. Il est rongé.
- *Récit* *(après « Laisser passer toute personne qui dit son nom »)* : On laisse entrer qui dit son nom. Cette nuit, quelque chose a essayé. Il a dit : « Nom ? »
- *Récit* *(après « Une personne par marée, le temps d’apprendre »)* : Une personne par marée, c’est la règle. Cette chose-là fait la queue depuis le premier jour. Elle devient nerveuse.

**8. Les trois sas *(si « Le port des profondeurs »)***

*Un sas ne s’ouvre que si l’autre est fermé. À plusieurs, on laisse quelqu’un derrière, puis on revient le chercher. En solitaire, on cale la porte avec le banc.*

- *Récit* : Trois portes, trois niveaux d’eau. Entre deux, un banc, une bougie et un jeu de cartes, avec les règles des deux villes. Elles ne sont pas d’accord.
- *Récit* : On gratte, derrière la dernière. Une pause. On gratte encore. Ce n’est pas de la colère. C’est de la conscience professionnelle.

**9. L’écluse d’avant *(si « Le port des profondeurs »)***

*Tout ce qui s’ouvre se referme sur toi en treize secondes.*

- *Récit* : Un sas bien plus vieux que les autres. Il était là avant le port. Au-dessus, dans la langue du fond : « Rien ne passe. »

**10. Le clocher noyé *(si « Les rues noyées »)***

*L’air est dans les cloches. On respire sous l’une avant de nager vers l’autre.*

- *Récit* : On entre par la girouette. En dessous, l’escalier du clocher descend dans l’eau verte, et les marches ont gardé leurs tapis.
- *Récit* *(après « Les rapporter à leurs destinataires »)* : Une lettre flotte entre deux marches. Tu les avais toutes rapportées. Celle-ci est nouvelle. Elle est adressée au facteur.
- *Récit* *(après « Les afficher au café, sans les noms »)* : Au café, les lettres sont au mur. Ici, quelqu’un a commencé le sien. Il n’y a qu’une feuille : « Et nous ? »

**11. Les stalles *(si « Les rues noyées »)***

*Les voix poussent comme un courant. On avance pendant les silences.*

- *Récit* : Des bancs, des partitions, des bulles. Une voix commence, une autre la rejoint. C’est très beau, et ça te tire par les pieds.

**12. Sous la rosace *(si « Les rues noyées »)***

*Chaque pupitre éteint retire une voix. La dernière chante plus fort pour les autres.*

- *Récit* : La lumière passe par la rosace et tourne sur le sol. Il y a une place vide au premier rang, avec un coussin sec. On ne sait pas comment.

**Boss : Le Gardien de la chaîne *(si « Les Vannes tiennent »)*** `chain_warden`

- **Qui c’est** : Tous les prénoms avalés, qui se sont donné la main pour ne pas disparaître.
- **Ce qu’il veut** : Qu’on les appelle un par un.
- **Comment cela se voit au combat** : Il frappe avec la chaîne. Chaque prénom reconnu et crié lui retire un maillon.

À l’entrée :

- *Récit* : Il a toutes leurs voix et pas une seule phrase. Il dit : « Doucinde. Rirelin. La petite d’en face. Doucinde. Rirelin. »

À mi-combat :

- *Récit* : Il tire sur la chaîne, et la ville penche. Tu cries un prénom. Il lâche tout, comme un enfant à qui l’on sourit.

À la fin :

- *Récit* : Les prénoms remontent un par un. Le soir, sur la place, Digueval les note à la craie, puis efface une croix. Puis une autre.

**Boss : La Mère de la Pente *(si « Le quartier marche »)*** `slope_mother`

- **Qui c’est** : Une bête des plis, réveillée avec tout le quartier, et dont le nid a pris le chemin de la mer.
- **Ce qu’il veut** : Un endroit plat.
- **Comment cela se voit au combat** : Elle renverse le sol au lieu de frapper. Chaque œuf calé l’apaise. Chaque œuf tombé la rend terrible.

À l’entrée :

- *Récit* : Elle se place entre toi et les œufs. La maison entière se place avec elle.

À mi-combat :

- *Récit* : Elle fait pencher la salle. Un œuf t’arrive dans les bras. Tu le tiens. Elle te regarde le tenir. Elle attend la suite.

À la fin :

- *Récit* : On cale le nid sur une terrasse plate, avec six coussins et un dictionnaire. Elle se couche. Tout le quartier cesse de trembler.

**Boss : Le Portier du sas *(si « Le port des profondeurs »)*** `lock_warden`

- **Qui c’est** : Un scaphandre vide, posté là le premier jour, avec un seul ordre.
- **Ce qu’il veut** : Remplir sa mission, puis la rendre.
- **Comment cela se voit au combat** : Il ferme tout ce qui s’ouvre : portes, gardes, sorties. On le bat en ouvrant plus de choses qu’il n’a de mains.

À l’entrée :

- *Récit* : Il tend un gant plus grand que toi, la paume ouverte. Il attend un papier. Personne n’a pensé au papier.

À mi-combat :

- **Perluise** : Stop ! On ne le touche pas ! C’est un collègue !

À la fin :

- *Récit* : Perluise lui lit un nouveau règlement. Article un : « On ouvre. » Il le tamponne, se met au garde-à-vous et se vide de toute son eau.

**Boss : Le Chœur noyé *(si « Les rues noyées »)*** `drowned_choir`

- **Qui c’est** : La répétition du soir de la tempête. Les chanteurs sont sortis à temps. Le chant, non.
- **Ce qu’il veut** : Aller au bout de la chanson, et savoir si c’était bien.
- **Comment cela se voit au combat** : Il attaque en canon : chaque coup est repris deux fois. Seul un silence complet l’arrête : pas un pas, pas un coup, pas un mot.

À l’entrée :

- *Récit* : Il n’y a personne. Il y a douze voix, et elles prennent leur souffle ensemble.

À mi-combat :

- *Récit* : La chanson approche de la fin, hésite et recommence au début. Elle n’ose pas finir.

À la fin :

- *Récit* : Dernière note. Personne ne bouge. Puis Renversine applaudit, de toutes ses forces. Toute l’eau du clocher se met à briller, et se tait, ravie.

**Un détail différent chaque semaine**

1. Quelqu’un a peint un poisson sur la trappe, avec une flèche. La flèche ne pointe pas vers le poisson.
2. Les enfants jouent à « la nuit de la tempête ». Tout le monde veut faire l’orage. On manque de voisins.
3. Une dame dépose un gâteau au bord du trou, tous les mardis. L’assiette remonte propre.
4. Digueval a installé une pancarte : « Dernier jour sans accident : hier. » Il la met à jour avec beaucoup de sérieux.

**Bien caché**

- Les maillons neufs *(si « Les Vannes tiennent »)* : À l’intérieur d’un maillon, là où aucun bras d’adulte ne passe, un mot. L’encre a coulé jusqu’à ton poignet. Le mot : « ceci ».
- Les escaliers à l’envers *(si « Le quartier marche »)* : Sous la douzième marche, celle qui sert de plafond, un mot tracé la tête en bas. Ou alors c’est toi qui l’as. Le mot : « ceci ».
- Les trois sas *(si « Le port des profondeurs »)* : Au dos d’une carte à jouer, un mot. Les deux villes jurent que ce jeu n’est pas à elles. Le mot : « ceci ».
- Les stalles *(si « Les rues noyées »)* : Sur une partition, à la place des paroles, un mot. Tout le reste a été lavé par l’eau. Celui-là, non. Le mot : « ceci ».


## La Maison de l’hôte

*Personne ne se lève de table*

À Tessane, une maison a mille chambres d’amis. Certains soirs, l’habit vide se relève et remet la table pour tout le monde. Il ne demande plus si l’on a faim.

- **Lieu** : Cité sans Mémoire, dès la semaine 17, après « La maison de l’hôte »
- **Équipe conseillée par l’histoire** : 3
- **Mode récit** : Vadrille, après 2 défaites
- **Pourquoi y retourner** : Tessane a appris à laisser partir. Mais les soirs où personne ne vient, l’habit se lève sans elle, et dresse mille couverts. Elle en a honte. Elle préfère qu’on vienne le fatiguer.
- **Titre gagné** : Sans dessert
- **Avant d’entrer seul·e**, Dorméline : Sans compagnie ? C’est ce qu’il préfère. Il aura une seule personne à garder. Mange avant d’y aller.
- **Avant d’entrer à plusieurs**, Dorméline : À plusieurs, vous serez impolis. C’est très bien. Un groupe qui parle fort, il ne sait pas le retenir.

**1. Le vestibule**

*Chaque objet accepté alourdit. On peut refuser, mais il faut le faire à voix haute.*

- *Récit* : On prend ton manteau. On te donne des pantoufles. Elles sont à ta taille. Elles étaient à ta taille avant que tu arrives.
- *Récit* *(après « La casser, pour que les rues mènent ailleurs »)* : Chaque visiteur a emporté un morceau de la table. On en a fait des pieds de chaise, un cadre et une jambe de bois. La maison les compte.
- *Récit* *(après « Ouvrir les portes, et laisser la table mise »)* : La porte reste ouverte. C’était ton idée. Les gens entrent, dînent, repartent. L’habit les regarde s’en aller, une main sur la poignée.

**2. Les chambres d’amis**

*Dormir rend toutes ses forces, et fait oublier la porte. Il faut un allié pour te réveiller. En solitaire, on ne dort pas.*

- *Récit* : Mille lits, bordés serré. Dans l’un d’eux, quelqu’un dort depuis hier. Dans un autre, depuis cent ans. Le même sourire.
- *Récit* : Une chambre d’enfant. La fenêtre a été forcée, de l’intérieur. On l’a réparée. On a laissé la marque du pied.

**3. La cuisine sans fin**

*Les plats arrivent sans arrêt. On les renverse, on les mange ou on les passe au voisin.*

- *Récit* : Des louches se servent toutes seules. Une odeur de soupe qui ressemble à celle de chez toi. Tu n’as pas parlé de chez toi.

**4. Le couloir du soir**

*Le couloir s’allonge si l’on se retourne.*

- *Récit* : On t’appelle, derrière, par ton prénom, pour une broutille. Avance. Ils t’appelleront encore demain. Ils l’ont promis.

**Boss : L’Habit vide** `absent_host`

- **Dans la quête** : « L’hôte sans visage », en personne. Chaque semaine ensuite, ce qui en est resté.
- **Qui c’est** : L’habitude de garder les gens. Elle est restée quand Tessane, elle, avait compris.
- **Ce qu’il veut** : Que personne ne se lève de table.
- **Comment cela se voit au combat** : Il grandit à chaque assiette refusée, il guérit à chaque assiette vidée. Le battre demande de partager, donc de se faire confiance.

À l’entrée :

- *Récit* *(sauf après « La casser, pour que les rues mènent ailleurs »)* : L’habit se redresse, boutonne ses manches et tire une chaise. La tienne. « On vous a gardé votre place », dit-il. C’est vrai. C’est bien le problème.
- *Récit* *(après « La casser, pour que les rues mènent ailleurs »)* : Il n’y a plus de table : chacun en a emporté un morceau. L’habit étend une nappe par terre, bien à plat, et tire une chaise. La tienne. « On allait commencer. »

À mi-combat :

- **L’hôte** : Pardon. Pardon, je ne sais pas comment on l’arrête. Dites-lui que vous revenez dimanche. Ça marche, avec moi.

À la fin :

- *Récit* : Quelqu’un dit : « On revient dimanche. » L’habit s’immobilise, se plie en quatre, et se pose tout seul sur le dossier.

**Un détail différent chaque semaine**

1. Tessane apprend à fermer à clé. Elle a peur d’enfermer quelqu’un. Elle a peur d’enfermer quelqu’un dehors. Elle demande qu’on vérifie.
2. Mille couverts, mille convives en retard, et un gâteau d’anniversaire. On n’a jamais su pour qui. Tout le monde a soufflé.
3. Quelqu’un a caché du pain sous les oreillers. L’habit a trouvé cela très émouvant. Il en a remis.
4. La maison a une chambre de plus. Elle est toute petite, et la porte s’ouvre vers l’extérieur. Tessane rougit quand on en parle.

**Bien caché**

- Les chambres d’amis : Sous le lit d’enfant, sur le bois, un mot. Le lit est fait au carré. L’encre, elle, colle aux doigts. Le mot : « nous ».


## Le Greffe des Serments

*Un mot par nuit*

Le Greffe des Serments est rangé. Trop. Les mots que le Greffier a rayés pendant six cents ans n’ont pas disparu. Ils sont derrière les étagères, noirs, pointus, vexés.

- **Lieu** : Greffe des Serments, dès la semaine 21, après « Un mot par nuit »
- **Équipe conseillée par l’histoire** : 3
- **Mode récit** : Matinille, après 2 défaites
- **Pourquoi y retourner** : Six cents ans à un mot par nuit, cela fait deux cent dix-neuf mille mots rayés. On en ramène une poignée par semaine. Le Greffier tient le compte. Il a peur d’eux. C’est lui qui les a faits.
- **Titre gagné** : Mot de trop
- **Avant d’entrer seul·e**, Matinille : En solitaire, il faut lire et se battre en même temps. J’ai prévu quarante minutes. Je t’en mets soixante.
- **Avant d’entrer à plusieurs**, Matinille : Vous êtes combien ? Une personne pour lire, une pour tenir la lampe, les autres devant. Et vous rentrez à l’heure, je vous en prie.

**1. La salle de lecture**

*Une phrase au sol. On marche dans l’ordre des mots.*

- *Récit* : Pas un bruit. On tourne une page, quelque part. On la tourne avec beaucoup de mépris.
- *Récit* *(après « Lui prendre sa plume »)* : Le Greffier attend à l’entrée, les mains vides. Sa plume écrit sans lui, au fond. Il l’entend. Il n’en dort plus.
- *Récit* *(après « Lui donner autre chose à recopier : les noms des oubliés »)* : Le Greffier lève la tête de sa liste de noms. Il en est à la lettre M. « Faites attention aux adverbes, dit-il. Ils mordent. »

**2. Les mots rayés**

*Chaque mot obéit à son sens. « Jamais » bloque, « ensemble » relie, « demain » repousse.*

- *Récit* : « Jamais » barre le passage, de toute sa largeur. Il faut dire « peut-être » pour qu’il se pousse.
- *Récit* : « Pardon » est caché sous une étagère. Il tremble. On ne le combat pas. On le ramasse, et on le garde pour la fin.

**3. La phrase qui rétrécit**

*À chaque rature, une salle disparaît. On ne se bat pas partout, on choisit ce que l’on garde.*

- *Récit* : La salle était une phrase de treize mots. Il en reste huit. Tu te tiens sur « nous ». C’est étroit, à plusieurs.

**4. La marge**

*Dans la marge, rien n’est interdit. Rien n’est protégé non plus.*

- *Récit* : Quelqu’un a dessiné un canard dans une marge de l’an trois cent. Quelqu’un d’autre l’a rayé. Il est revenu. Il cancane.

**Boss : La Rature** `oath_clerk`

- **Dans la quête** : « Le Greffier », en personne. Chaque semaine ensuite, ce qui en est resté.
- **Qui c’est** : Ce que le Greffier était, tel que ses propres ratures s’en souviennent.
- **Ce qu’il veut** : Que plus rien ne fasse mal.
- **Comment cela se voit au combat** : Il retire un mot, et le geste qui va avec. Sans « sauter », on ne saute plus. On le lui reprend en le disant ensemble.

À l’entrée :

- *Récit* : Il est penché sur sa page, très grand, très doux. « Je vous ai préparé une version plus courte », dit-il.

À mi-combat :

- *Récit* : Il a rayé « courage ». C’est idiot, mais tes jambes ont compris. Alors on le crie, très fort. Mal orthographié. Ça suffit.

À la fin :

- **Le Greffier** : C’est moi, ça ? … J’avais une belle écriture. Rendez-lui « pardon ». Celui de sous l’étagère. Il l’a cherché longtemps.

**Un détail différent chaque semaine**

1. Un mot s’est échappé cette semaine. C’est « chouette ». On l’a vu sur trois enseignes et dans un discours officiel.
2. Le Greffier a rendu « ma chérie » à une lettre de l’an quatre cent. Il a mis des gants. Il a pleuré dedans.
3. Les virgules font grève. Les gens d’Ostrelle s’essoufflent en lisant les horaires.
4. On a retrouvé « à son tour » dans la doublure d’un manteau. Le mot avait froid. Matinille l’a pris dans sa poche.

**Bien caché**

- La marge : Sous le canard, un mot. Le Greffier jure qu’il ne l’a jamais rayé. « Je n’ai jamais osé, dit-il. Il n’était pas à moi. » Le mot : « aussi ».


## L’Ancre rouillée

*Quelqu’un d’autre s’en occupera*

Au milieu de Cindre, un puits descend dans la chair du Titan. Une Ancre y a rouillé trois cents ans, parce que tout le monde signait « idem ». Il reste de la rouille à ôter.

- **Lieu** : Plaie de Cindre, dès la semaine 28, après « Idem »
- **Équipe conseillée par l’histoire** : 3
- **Mode récit** : Enclumine, après 2 défaites
- **Pourquoi y retourner** : La rouille, c’est ce qui pousse quand on ne descend plus. Alors on descend, chacun son jour, même les gens d’Oréa. Le nœud se reforme tant qu’il en reste une miette. Il en reste toujours une miette.
- **Titre gagné** : Entre deux souffles
- **Avant d’entrer seul·e**, Enclumine : Sans personne ? Chez nous, on a fait ça pendant trois cents ans : chacun dans son coin. Tu as vu le résultat. Vas-y si tu veux.
- **Avant d’entrer à plusieurs**, Enclumine : Une équipe. Bien. Écrivez vos noms au mur, en entier. Le premier qui met « idem », je le jette dans le puits.

**1. Le mur des tours**

*Le mur donne sa force à qui y écrit son nom. Le nom s’efface si l’on s’éloigne trop longtemps des autres. En solitaire, les autres, ce sont les noms du mur.*

- *Récit* : Dix ans de noms, puis des « idem » à perte de vue. Au bout, depuis peu : de vrais noms, de travers, avec des dates.
- *Récit* *(si « Le Titan debout »)* : Le Titan s’est levé, et le puits marche avec lui. On descend pendant qu’il a le pied posé. On s’accroche pendant qu’il le lève.
- *Récit* *(si « Mille mains »)* : Le cuivre neuf brille au centre. Mille personnes y ont mis un petit souvenir. En passant, on entend quelqu’un apprendre à siffler.
- *Récit* *(si « La marée chaude »)* : L’eau de Halmyre monte jusqu’à la troisième échelle. Elle est chaude. Des forgerons te saluent, une serviette sur la tête.
- *Récit* *(si « La cité couchée »)* : Le Titan est couché. Le puits est devenu un couloir, et l’on marche sur le mur des tours. On s’excuse auprès des noms.

**2. La croûte**

*Un coup de trop fait trembler la ville. On frappe entre deux respirations.*

- *Récit* : La croûte respire. Tu apprends à la suivre : elle monte, tu attends, elle descend, tu travailles.
- *Récit* : Sous une plaque, un gant d’enfant, cuit par la rouille. Quelqu’un est descendu ici un jour, pour aider. On l’a grondé, sans doute.

**3. Les douze limes**

*Les limes au sol soignent le Titan si l’on s’en sert. Mais on ne tient plus son arme.*

- *Récit* : Douze limes, posées en rond. Elles ont gardé la forme des mains qui les tenaient.
- *Récit* *(après « Leur retirer les limes des mains, une par une »)* : Quelqu’un avait retiré ces limes des mains, une par une, doucement. C’était toi. Elles sont encore tièdes.
- *Récit* *(après « Prendre leur place, un quart d’heure chacun »)* : À la craie, sur la pierre : « Enclumine, un quart d’heure. Toi, un quart d’heure. » Et dessous, une longue liste de gens qui ont fait pareil.

**Boss : Nœud de rouille** `rust_knot`

- **Qui c’est** : Trois cents ans de « quelqu’un d’autre s’en occupera ».
- **Ce qu’il veut** : Qu’on ne le regarde pas.
- **Comment cela se voit au combat** : Il grossit dans le dos des gens. Tant que quelqu’un le regarde en face, il ne peut pas pousser.

À l’entrée :

- *Récit* : On se retourne, et il a pris un mètre. Personne n’a rien vu. Personne ne veut le dire en premier.

À mi-combat :

- *Récit* : Il a poussé autour de tes bottes pendant qu’on se demandait qui devait commencer. C’est toi.

À la fin :

- *Récit* : Il tombe en poussière. Dessous, la peau est rose et neuve. Tout autour, le Titan tousse un bon coup, puis plus du tout.

**Un détail différent chaque semaine**

1. Quelqu’un a signé « idem ». Enclumine a fait le tour de la file avec le registre. C’était un enfant qui imitait son grand-père.
2. La rouille a poussé en forme de fleur. On l’a retirée quand même. Quelqu’un en a fait un dessin d’abord.
3. La liste d’attente du mur est de neuf jours. On s’y dispute le dimanche.
4. Une chanson est née dans le puits. Elle a deux couplets et une très longue respiration au milieu.

**Bien caché**

- La croûte : Au fond, sous la rouille la plus ancienne, un mot. La rouille a tout mangé autour. Elle n’a pas pu manger ça. Le mot : « on ».


## Le Haut-Fourneau muet

*L’équipe de nuit*

La machine à fièvre est éteinte. Elle a brûlé vingt ans du mal d’un Titan, et elle a gardé la faim. La nuit, elle rallume un tuyau, juste un, pour voir si quelqu’un écoute.

- **Lieu** : Haut-Fourneau muet, dès la semaine 31, après « Zéro sac »
- **Équipe conseillée par l’histoire** : 3
- **Mode récit** : Enclumine, après 2 défaites
- **Pourquoi y retourner** : Toutes les semaines, un tuyau se rallume. Coulefonte descend l’éteindre. Il demande du monde : « Je la connais par cœur. C’est bien le problème. Elle aussi. »
- **Titre gagné** : Couvre-feu
- **Avant d’entrer seul·e**, Contremaître : Seulement toi ? Prends mon casque. Non, prends mon casque. J’ai arrêté de descendre avec une seule personne le jour où j’ai remonté deux bottes.
- **Avant d’entrer à plusieurs**, Contremaître : Deux aux vannes, deux au tuyau, et on ressort ensemble. Le premier qui joue les héros, je lui fais balayer la fosse.

**1. La grille**

*La chaleur monte à chaque salle. L’eau et l’ombre se partagent.*

- *Récit* : Sur la grille, les anciens tarifs : tant de fièvre, tant de chaleur. Quelqu’un a barré « gratuit ». Quelqu’un d’autre a écrit : « Pas pour tout le monde. »
- *Récit* *(sauf si « La cité couchée », après « Tout dire sur la place, avec les comptes »)* : Coulefonte a tout lu lui-même sur la place. Depuis, on lui dit bonjour en regardant ailleurs. Il répond. Il répond à tout le monde.
- *Récit* *(sauf si « La cité couchée », après « Lui confier l’extinction, cheminée par cheminée »)* : Coulefonte éteint la ville cheminée par cheminée. Il connaît les prénoms des chats. Il garde les maisons difficiles pour la fin.
- *Récit* *(si « La marée chaude »)* : La moitié des tuyaux est sous l’eau. L’autre moitié fait des bulles. Coulefonte pose l’oreille dessus, et il les compte.
- *Récit* *(si « La cité couchée »)* : La ville est vide, et la grille penche. Un tuyau ronronne quand même, tout seul, pour personne.

**2. Les tuyaux**

*Chaque tuyau fermé en ouvre un autre. On en tient autant qu’on est de personnes debout, au même instant. En solitaire, un seul suffit, à l’heure dite.*

- *Récit* : Des tuyaux gros comme des rues. On pose l’oreille. Ça ronronne. On retire l’oreille.
- *Récit* : Un tuyau rouge, un tuyau noir. « Le rouge est froid, crie Coulefonte. C’est moi qui les ai peints. J’étais fâché. »

**3. La grande louche**

*La coulée suit la dernière personne qui a couru.*

- *Récit* : Une louche de fonte se balance au-dessus de la fosse. Elle te suit des yeux. Elle n’a pas d’yeux. Elle te suit quand même.

**4. Le vestiaire**

*On peut y laisser une pièce d’équipement pour revenir avec un tablier. Il protège mieux, et il gratte.*

- *Récit* : Des tabliers pendus par taille. Le plus petit est pour un enfant de neuf ans. Coulefonte le décroche, le plie et le met dans sa poche, sans rien dire.

**Boss : L’Armure de coulée** `furnace_foreman`

- **Dans la quête** : « Contremaître Coulefonte », en personne. Chaque semaine ensuite, ce qui en est resté.
- **Qui c’est** : L’armure de Coulefonte, qui a pris l’habitude de descendre et n’attend plus qu’il soit dedans.
- **Ce qu’il veut** : Que le feu ne s’arrête pas, même sans bonne raison.
- **Comment cela se voit au combat** : Elle refait tous ses gestes de travail, dans l’ordre. Un vrai contremaître connaît le geste suivant, et le crie.

À l’entrée :

- **Contremaître** : Regardez-moi ça. Elle se tient mieux que moi. … Attention, elle commence toujours par la gauche.

À mi-combat :

- *Récit* : L’armure ouvre une vanne, referme l’autre, tape deux fois sur le tuyau. Coulefonte tape deux fois aussi, sans s’en rendre compte.

À la fin :

- *Récit* : L’armure s’agenouille devant le dernier feu, et souffle dessus. Il s’éteint. Coulefonte lui pose la main sur l’épaule : « La journée est finie. »

**Un détail différent chaque semaine**

1. Un tuyau s’est rallumé pour réchauffer une portée de chats. On les a déménagés avant d’éteindre. Le tuyau a eu l’air de comprendre.
2. Quelqu’un a peint un sourire sur la grande louche. C’est pire.
3. Les enfants de Coulefonte ne toussent plus. Il l’a dit onze fois cette semaine. On l’a laissé dire.
4. La machine a rallumé un feu en forme de lettre. Personne ne sait lire cette lettre. Tout le monde a eu chaud.

**Bien caché**

- Le vestiaire : Dans la poche du plus petit tablier, avant que Coulefonte le plie, une seule lettre. Mais tracée comme un mot. Avec un point d’encre à côté, qui sèche mal. Le mot : « a ».


## Le Couloir des veilles

*La relève repasse l’examen*

La Dernière Veilleuse s’est assise. Elle ne donne pas sa place pour autant. Qui veut prendre la garde doit d’abord traverser son couloir, et tenir trois minutes devant elle.

- **Lieu** : Porte de Halmyre, dès la semaine 37, après « Celle qui ne s’assoit pas »
- **Équipe conseillée par l’histoire** : 3
- **Mode récit** : Marésonée, après 2 défaites
- **Pourquoi y retourner** : « Je me suis assise. Je n’ai pas dit que je laissais ma place à n’importe qui. » Chaque semaine, elle fait passer l’examen aux nouvelles relèves. Elle le fait aussi repasser aux anciennes. Elle aime beaucoup ça.
- **Titre gagné** : Deux pas suffisent
- **Avant d’entrer seul·e**, La Dernière Veilleuse : Personne avec toi ? J’ai tenu soixante et un ans comme ça. Je ne te le souhaite pas. Montre-moi quand même.
- **Avant d’entrer à plusieurs**, La Dernière Veilleuse : Vous êtes combien ? … Et vous vous relayez ? Vous vous parlez ? Vous avez apporté à manger ? On n’a pas eu la même jeunesse.

**1. Les piliers creusés**

*Deux empreintes par pilier : une seule personne. Immobile dedans, on ne risque rien. Mais il faut bien avancer.*

- *Récit* : Deux empreintes devant chaque pilier. Tu y poses les pieds. Quelqu’un était plus grand que toi, et penchait un peu à gauche, comme quelqu’un qui écoute.
- *Récit* *(après « Pardon du retard. »)* : Sous la lampe de l’entrée, un petit carton : « Pardon du retard. » C’est l’écriture de la Dernière. Elle s’entraîne à le dire à son tour.
- *Récit* *(après « Relève prise. Vous pouvez vous asseoir. »)* : Sous la lampe de l’entrée, une rangée de chaises, numérotées. La Dernière les a toutes essayées. La sept porte un ruban.
- *Récit* *(après « Lui prendre la lampe des mains, sans un mot »)* : Sous la lampe de l’entrée, le crochet de la Dernière, vide. Sa lampe, c’est toi qui la portes. Elle regarde le crochet, parfois. Sans se presser.

**2. Les lampes en os**

*Les lampes s’éteignent sur le passage. On se tient par la manche, ou l’on se perd. En solitaire, on garde une main sur le mur.*

- *Récit* : An trois cent. Pas un mot sous les lampes, pas un prénom. Le froid sent la même chose depuis cinq siècles : la laine et la patience.

**3. La belle voix**

*Elle imite la voix d’un allié. On convient d’un mot, avant d’entrer. En solitaire, elle imite la tienne.*

- *Récit* : « Attendez-moi ! » Tu connais cette voix. Elle n’a rien à faire derrière toi. Personne ne se retourne. Presque personne.
- *Récit* *(sauf après « Frapper un coup, toi aussi » ou après « Baisser ton arme, et dire : « Entrez. »)* : « C’est la relève. Ouvrez. » Elle le dit très bien. On a envie d’ouvrir juste pour la remercier.
- *Récit* *(après « Frapper un coup, toi aussi »)* : La belle voix s’est tue. Ce qui parle ici, c’est son souvenir. Il dit encore : « Ouvrez. » Plus personne n’a envie.
- *Récit* *(après « Baisser ton arme, et dire : « Entrez. »)* : La belle voix est assise au fond, et raconte. Ce qui appelle ici, c’est son écho. Lui n’a pas encore trouvé de chaise.

**4. Les lampes de l’an un**

*La dernière salle s’éclaire avec ce qu’on a apporté. Il faut penser à garder quelque chose.*

- *Récit* : Des lampes de cuisine, de bateau, de berceau. Tout le monde pensait rentrer pour le dîner. Tu marches plus vite.

**Boss : La Dernière Veilleuse** `last_vigil`

- **Qui c’est** : Soixante et un ans debout, et un sens de l’humour intact.
- **Ce qu’il veut** : Savoir la porte entre de bonnes mains, avant de fermer les yeux.
- **Comment cela se voit au combat** : Un pas en avant, un pas en arrière, jamais trois. Elle ne poursuit personne. Elle attend la faute, et la nomme.

À l’entrée :

- **La Dernière Veilleuse** : Alors ? On vient pour la place ? Trois minutes. Si je bâille, c’est mauvais signe pour vous.

À mi-combat :

- **La Dernière Veilleuse** : Tu regardes ma lance. Mauvais. Regarde la porte. C’est elle que tu gardes, pas moi. Encore.

À la fin :

- **La Dernière Veilleuse** : Bien. Je vais fermer les yeux. Cinq minutes. … Ne le dites à personne. … Non. Dites-le à tout le monde.

**Un détail différent chaque semaine**

1. La belle voix a essayé une blague, cette semaine. Elle était ratée. Toute la garde en a été rassurée.
2. Une relève a ri pendant sa garde. La Dernière a noté : « Rire entendu. Rien à signaler. À refaire. »
3. On a retrouvé un tricot de l’an quatre cent, avec les aiguilles. On le continue, chacun son rang.
4. La Dernière s’est endormie devant l’examen. L’équipe a tenu la porte trois heures, sans oser la réveiller. Reçue.

**Bien caché**

- Les lampes de l’an un : Sous une lampe de berceau, un mot. La Dernière Veilleuse le connaît. « Je l’ai vu en arrivant, dit-elle. J’ai cru que c’était pour moi. » Le mot : « gardé ».


## Le Pont qui crie

*Cette fois, j’ai ajouté une chute*

Le dernier pont entre deux Titans n’est jamais tombé. Rappeloin a crié trois cents ans pour qu’on le croie. Devant vous, il n’a plus besoin de le faire. Il a encore envie.

- **Lieu** : Pont coupé, dès la semaine 38, après « Le pont qui crie »
- **Équipe conseillée par l’histoire** : 3
- **Mode récit** : Nordévie, après 2 défaites
- **Pourquoi y retourner** : Rappeloin a du coffre, un public, et trois cents ans de métier. Il refait le grand cri chaque semaine, avec des améliorations. « Cette fois, dit-il, j’ai ajouté une chute. » On ne sait pas s’il parle du texte.
- **Titre gagné** : Pas tombé, le pont
- **Avant d’entrer seul·e**, Le Gardien du pont : Une représentation privée ? … J’ai toujours le trac pour celles-là ! Asseyez-vous ! Enfin, courez ! Oh là là, je suis ému !
- **Avant d’entrer à plusieurs**, Le Gardien du pont : Du public ! Combien ? Tant que ça ? Attendez, je refais mon brouillard. Il était un peu mince, sur les bords.

**1. Le brouillard**

*Le cri durcit le brouillard. On peut marcher dessus, tant qu’il crie.*

- *Récit* : L’écriteau est toujours là : « Pont tombé. » Et dessous, de l’autre main : « Essuyez vos pieds. »
- *Récit* *(après « Le rouvrir, avec Rappeloin pour annoncer les passages »)* : Sous l’écriteau, une ardoise : « Représentation à midi et au crépuscule. » Des voyageurs traversent, un panier sous le bras. « Il est très en forme », te glisse une dame.
- *Récit* *(après « Garder le secret, pour le jour où une ville devra fuir »)* : Personne ne sait que le pont tient. Rappeloin crie avec des pauses, et du thé. Un héron vient l’écouter tous les jours.

**2. Les poutres peintes**

*Une poutre sur trois est peinte. Les fausses tiennent. Les vraies cèdent.*

- *Récit* : Des poutres cassées, très bien imitées. Tu t’appuies dessus. Tu t’appuies ensuite sur une vraie. Ce n’était pas la bonne idée.

**3. La treizième planche**

*Une planche manque. On la porte d’un trou à l’autre. À deux, c’est une affaire de pas. En solitaire, c’est une affaire d’équilibre.*

- *Récit* : Treize planches, douze clouées. La dernière voyage avec qui traverse. Quelqu’un y a tracé une marelle.

**4. La dernière pierre**

*Le nom crié en entier ouvre le passage. Il faut encore l’entendre par-dessus le vent.*

- *Récit* : « Rappeloin, c’est moi. » On a fini la phrase, cette année. Une autre main a ajouté dessous : « Qui, moi ? » Une troisième : « Chut. »

**Boss : Le Gardien du pont** `bridge_keeper`

- **Qui c’est** : Rappeloin, voyageur, trois cents ans de cri tenu, et enfin quelqu’un qui sait pourquoi.
- **Ce qu’il veut** : Qu’on y croie. Rien qu’une minute.
- **Comment cela se voit au combat** : Il retire la planche où l’on va poser le pied. Il ne vise jamais les gens. Quand son souffle manque, il ne triche pas.

À l’entrée :

- **Le Gardien du pont** *(après « Le rouvrir, avec Rappeloin pour annoncer les passages »)* : Il est tombé ! Tout est tombé ! Fuyez ! … Pas vous, avec le panier, vous passez, bonjour. … FUYEZ !
- **Le Gardien du pont** *(après « Garder le secret, pour le jour où une ville devra fuir »)* : Il est tombé ! Tout est tombé ! Fuyez ! … Pas toi, le héron, tu restes. … FUYEZ !

À mi-combat :

- *Récit* : Il se tient au milieu du vide, les bras ouverts, magnifique. Il attend. On comprend, et l’on pousse un très beau cri d’horreur.

À la fin :

- **Le Gardien du pont** : Alors ? Le deuxième cri ? Trop long, hein ? Elle me le disait déjà. … Elle avait raison. Merci. On la refait mardi ?

**Un détail différent chaque semaine**

1. Rappeloin a ajouté un orage. C’est un bidon et un caillou. On y croit complètement.
2. Un enfant a crié plus fort que lui. Rappeloin lui a donné rendez-vous mardi, avec une écharpe et du miel.
3. Le brouillard a gelé en forme de vague. Pendant une heure, on a marché sur la mer. Rappeloin a pris l’air modeste.
4. Quelqu’un a laissé des fleurs sur la dernière pierre. Au nom d’Enjamonde. Rappeloin fait semblant d’avoir du brouillard dans l’œil.

**Bien caché**

- Les poutres peintes : Sur une poutre peinte, à la place de la fissure, un tout petit mot. Rappeloin ne l’a pas mis. Il est vexé : c’est mieux fait que le reste. Le mot : « la ».


## Le Phare mort

*La tour qui disait que tout va bien*

Dans la balise d’Oréa, une lueur a répété le même mensonge pendant huit cents ans. On l’a fait taire, et le quai dit depuis : le Phare mort. Mais un écho, ça revient, dès que quelqu’un lui fournit la phrase.

- **Lieu** : Crête des Astres, dès la semaine 42, après « Tout va bien »
- **Équipe conseillée par l’histoire** : 3
- **Mode récit** : Désastride, après 2 défaites
- **Pourquoi y retourner** : L’Écho renaît quand on dit « tout va bien » sans le penser. Donc tous les soirs. Désastride a proposé d’interdire la phrase. On a essayé une journée. Les gens se sont mis à répondre pour de vrai. C’était très long.
- **Titre gagné** : Dernier mot
- **Avant d’entrer seul·e**, Désastride : Sans renfort ? Il te renverra tout. Tes coups, tes soupirs, tes tics. On en apprend beaucoup. On n’est pas toujours ravi.
- **Avant d’entrer à plusieurs**, Désastride : À plusieurs, il s’embrouille. Il ne sait plus qui répéter. L’an dernier, j’aurais donné tous mes livres pour l’embrouiller.

**1. Les lits des guetteurs**

*L’Écho rejoue ce qui s’est passé dans la salle il y a trente secondes.*

- *Récit* : Des lits de guetteurs, tournés vers la mer. Sur l’un d’eux, une couverture bouge. C’est toi, il y a trente secondes, qui la soulèves.

**2. Le cahier des bonsoirs**

*On traduit les éclats pour savoir où il frappera. Une personne lit, les autres dansent. En solitaire, on lit en dansant.*

- *Récit* : « Bonsoir, Cindre. » « Bonsoir, Oréa. Fatigués ? » « Un peu. » « Nous aussi. » « Bonsoir. » « Bonsoir. »
- *Récit* *(après « C’était faux. »)* : Sur la page d’après, quelqu’un a collé un mot neuf : « C’était faux. » Autour, six cités ont signé. Certaines ont appuyé très fort.
- *Récit* *(après « La relève commence maintenant. »)* : Sur la page d’après, le tableau de la relève. Quelqu’un a mis un cœur à côté du jeudi. Personne n’avoue.

**3. L’escalier de verre**

*Un geste fait deux fois te revient en pleine figure. On apprend à varier.*

- *Récit* : Chaque marche garde le bruit du dernier pas. Tu montes, et quelqu’un monte juste derrière, avec tes chaussures.

**4. La chambre de la lampe**

*La lumière tourne. Il n’a pas de corps dans le noir, et pas de voix dans la lumière.*

- *Récit* : La grande lampe est propre. Sept lueurs, au loin, clignotent leur bonsoir. Il y a quelqu’un devant la nôtre, qui ne les laisse pas passer.

**Boss : L’Écho de la balise** `beacon_echo`

- **Qui c’est** : Une phrase fausse, dite par quelqu’un de très fatigué, et que personne n’a jamais interrompue.
- **Ce qu’il veut** : Qu’on lui dise enfin autre chose.
- **Comment cela se voit au combat** : Il renvoie tout ce qu’on répète, un temps plus tard et plus fort. Il ne sait pas répondre à ce qui est nouveau.

À l’entrée :

- *Récit* : « Tout va bien », dit-il avec ta voix. « Tout va bien », avec une voix que tu aimes bien. Tu n’avais jamais remarqué comme ça sonnait faux.

À mi-combat :

- *Récit* : Il a appris ta meilleure attaque. Il la fait mieux que toi. Alors on tente quelque chose d’idiot, jamais vu, jamais fait. Il recule.

À la fin :

- *Récit* : Quelqu’un dit : « Non, ça ne va pas. » L’Écho cherche. Il n’a rien. Alors il écoute, comme la première fois. Puis il s’éteint, doucement.

**Un détail différent chaque semaine**

1. L’Écho répète une recette de crêpes. Personne ne sait d’où il la tient. Elle est excellente.
2. Deux guetteurs se sont disputés dans la tour. L’Écho a rejoué la dispute toute la nuit. Ils l’ont trouvée ridicule. Ils se sont excusés.
3. Aumelin a envoyé deux bonsoirs. On a cru à une erreur. C’étaient les deux personnes. Chacune voulait le dire.
4. La balise a hésité, hier, au moment du bonsoir. Désastride dit que c’était un nuage. Elle a noté l’heure.

**Bien caché**

- La chambre de la lampe : Sur la vitre de la lampe, tout en bas, un mot à l’encre, minuscule. Quand la lampe s’allume, il se projette sur la mer, immense. Personne n’avait baissé les yeux. Le mot : « lumière ».


## Le Couloir d’en face

*Tous les coups frappés*

Le Premier Coup a eu sa réponse. Mais on a frappé pendant huit cents ans, de chaque côté de deux portes. Dans le couloir de la Fracture, tous les autres attendent encore qu’on leur réponde.

- **Lieu** : Lisière de la Fracture, dès la semaine 50, après « Le premier coup »
- **Équipe conseillée par l’histoire** : 3
- **Mode récit** : Marésonée, après 2 défaites
- **Pourquoi y retourner** : Il y a eu des millions de coups sans réponse. Le premier était le plus vieux, pas le dernier. Les huit cités y retournent chaque semaine, et répondent à un de plus. On a fait le calcul. On ira quand même.
- **Titre gagné** : Quelqu’un a ouvert
- **Avant d’entrer seul·e**, La Dernière Veilleuse : Là-dedans, sans personne ? Même moi, je ne l’ai pas fait. … Attends. Prends cette lampe. Tu me la rapporteras. C’est un ordre.
- **Avant d’entrer à plusieurs**, La Dernière Veilleuse : Toutes les cités mélangées, et pas deux qui marchent au même pas. La Fracture va détester ça. C’est parfait.

**1. Les chaises du seuil**

*À plusieurs, quelqu’un reste sur une chaise, à l’entrée : sa voix ramène les autres. En solitaire, on y laisse la lampe, et l’on revient soi-même à l’heure dite.*

- *Récit* : Une rangée de chaises, avec des couvertures. Ici s’assoient ceux qui attendent ceux qui sont dedans. On a compris que c’était un métier.
- *Récit* *(après « Une année par cité »)* : C’est l’année d’Ostrelle. Sur chaque chaise, un numéro, une heure, un coussin plié en quatre. La Fracture n’a jamais été aussi bien tenue.
- *Récit* *(après « Chaque nuit, une personne de chaque cité »)* : Huit chaises, huit accents. Quelqu’un de Vesperine apprend une chanson à boire à quelqu’un de Halmyre. Il faut bien que la nuit passe.

**2. Le couloir qui respire**

*L’air entre et sort. On avance quand il vous pousse, on s’ancre quand il vous tire.*

- *Récit* : Il fait froid quand tu souffles, et chaud quand tu inspires. Au bout de dix pas, tu ne sais plus lequel de vous deux respire.

**3. Les voix d’emprunt**

*Chaque voix demande quelque chose. On en écoute une seule à la fois, jusqu’au bout.*

- *Récit* : « Il y a quelqu’un ? » « Maman ? » « C’est encore moi. » Chaque coup avait une voix. Personne ne les avait jamais entendues séparément.
- *Récit* *(après « Frapper un coup, toi aussi »)* : Tu avais frappé, toi aussi. Depuis, certaines voix répondent avant même qu’on leur parle. Elles se sont passé le mot.
- *Récit* *(après « Baisser ton arme, et dire : « Entrez. »)* : Tu avais dit : « Entrez. » Elles s’approchent, elles essuient leurs pieds. Il n’y a pas de sol. Elles les essuient quand même.

**4. L’autre porte**

*On ne force rien. On glisse une lettre, on attend, et l’on défend l’attente.*

- *Récit* : La deuxième porte, son trou juste assez large pour une enveloppe, et de la lumière. Quelqu’un, derrière, chantonne. Il s’arrête quand tu t’arrêtes.

**Boss : Le Coup sans réponse** `first_knock`

- **Dans la quête** : « Le Premier Coup », en personne. Chaque semaine ensuite, ce qui en est resté.
- **Qui c’est** : Quelqu’un qui a frappé, une fois, il y a longtemps, et qui a cru que personne n’était là.
- **Ce qu’il veut** : Une réponse. N’importe laquelle, sauf le silence.
- **Comment cela se voit au combat** : Chaque coup reçu le grandit. On l’épuise en lui répondant : son rythme, sa voix, puis son nom.

À l’entrée :

- *Récit* : Ce n’est pas le premier. Le premier a eu sa réponse. Celui-ci est plus jeune, et bien plus en colère.

À mi-combat :

- *Récit* : Il frappe, et tout le couloir devient une porte. Vous êtes du mauvais côté. Alors quelqu’un frappe aussi, pour dire que vous le savez.

À la fin :

- *Récit* : Tout le couloir lui répond, poings sur les murs. Il s’arrête, au milieu d’un coup. « Ah, dit-il avec sa vraie voix. Il y avait du monde. »

**Un détail différent chaque semaine**

1. Le coup de cette semaine avait frappé pour rendre un plat. On lui a dit de le garder. Il était très touché.
2. Celui-ci n’a rien voulu dire. On est restés avec lui un moment. Il paraît que c’était la meilleure réponse.
3. Celui-ci avait frappé pour prévenir qu’il pleuvait. C’est tout. Huit cents ans de colère, pour un parapluie.
4. Celui-ci s’était trompé de porte. Il était gêné. On l’a raccompagné.

**Bien caché**

- L’autre porte : Sur la deuxième porte, juste sous la fente, un dernier mot. Il est à hauteur d’enfant. De l’autre côté, au même endroit, on entend quelqu’un écrire. Le mot : « allumée ».
