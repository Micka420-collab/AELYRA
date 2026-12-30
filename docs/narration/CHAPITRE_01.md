# Chapitre un : la Nuit immobile

Ce livret est produit par `python -m tools.story.render` depuis `design/data/quest_scripts.json` et `quests.json`. Corriger les données, puis relancer la commande. Les textes sont écrits, la mise en jeu dans Unreal reste à faire.

## Quêtes principales

### Premiers pas sur Oréa

Tovan t’ouvre le refuge le soir de la fête des marées. Range tes affaires, puis dis-lui d’où tu viens.

- **Donnée par** : Tovan, Refuge des Nervures
- **Conditions** : niveau 1, quête précédente : aucune
- **Récompenses** : 0 or, Gourde de Mue
- **Secours** : Tovan reste au refuge à toute heure et répète la question.
- **En cas d’échec** : Aucun échec possible.

**1. Ouvrir ton coffre au refuge**

- **Tovan** : Te voilà. Pose ton sac. Ce coffre s’ouvre à ta main et à aucune autre.
- **Tovan** : Ce que tu y ranges reste à toi, même quand la route te prend le reste.

**2. Dire à Tovan ce que tu faisais avant Oréa**

- **Tovan** : Ce soir, c’est la fête des marées. Avant la musique, une question que je pose à tous.
- **Tovan** : Qu’est-ce que tu faisais, avant de monter sur le dos d’un Titan ?
- ➤ **« Je dessinais des chemins. »**
  - **Tovan** : Alors regarde bien celui d’ici. Il change de place chaque matin.
- ➤ **« Je réparais ce que les autres jettent. »**
  - **Tovan** : Draven va t’adorer. Il ne te le dira jamais.
- ➤ **« Je veillais pendant que les autres dormaient. »**
  - **Tovan** : Une ville qui marche a toujours besoin de gens éveillés.

### La voile d’Oréa

Une fois l’an, Oréa hisse une voile de lanternes pour remercier le Titan de l’avoir portée. Alva cherche des mains pour la fête.

- **Donnée par** : Alva, Quai des Marées
- **Conditions** : niveau 1, quête précédente : Premiers pas sur Oréa
- **Récompenses** : 15 or, Lanterne de la fête
- **Secours** : La fête se rejoue en chronique au phare pour qui arrive après la première semaine.
- **En cas d’échec** : Aucun échec possible. Une lanterne perdue réapparaît chez son marchand.

**1. Rejoindre Alva au pied du phare**

- **Alva** : Tu arrives au bon moment. La voile doit monter avant la marée, et il me manque des bras.
- **Alva** : Trois lanternes traînent encore chez les marchands. Ils font semblant d’avoir oublié, c’est la tradition.
- **Alva** *(Kwang)* : Un protecteur des Titans qui porte des lanternes. Ton ordre se détend.
- **Alva** *(Yin)* : Tu frissonnes. Il n’y a pourtant pas de vent ce soir.
- **Alva** *(Voyageur)* : Ton manteau a vu des côtes que je ne connais pas. Tu me raconteras.

**2. Réclamer trois lanternes aux marchands** (× 3)

- **Néria** : Une lanterne ? Quelle lanterne ? Ah, celle-ci. Signe là, le registre n’aime pas la fête.
- **Kaël** : Prends la mienne. Une nuit par an, je monte la garde dans le noir, et j’aime ça.
- **Sylve** : La mienne est une graine. Elle s’allume quand on lui parle doucement.

**3. Écrire un nom sur la voile**

- **Alva** : Chacun écrit un nom sur la toile. Le Titan ne lit pas, mais il sent le poids de l’encre.
- **Alva** : Lequel tu lui confies ?
- ➤ **Écrire ton propre nom**
  - **Alva** : Bien. Il saura qui il porte.
- ➤ **Écrire le nom de quelqu’un que tu as perdu**
  - **Alva** : Alors il ne marche plus seulement pour nous.
- ➤ **Laisser un blanc**
  - **Alva** : Un blanc. C’est rare. On verra bien qui vient le remplir.

**4. Regarder la voile monter au-dessus du quai** (Nuit)

- *Récit* : La voile monte. Trois cents lanternes, et sous les pieds, le pas lent que plus personne n’entend.
- *Récit* : Une cloche sonne. Douze coups pour la marée haute. Puis un treizième.
- *Récit* : Le sol cesse de bouger. Les verres se taisent sur les tables. Oréa vient de s’arrêter.
- **Kaël** : Personne ne bouge. Personne ne… Pourquoi personne ne bouge ?
- *Récit* *(Kwang)* : Tu connais ce silence. On te l’a décrit le jour de ton serment, comme une chose impossible.
- *Récit* *(Yin)* : Le vent tombe d’un coup. Dessous, très bas, quelque chose appelle.
- *Récit* *(Voyageur)* : L’aiguille de ta boussole fait un tour complet, puis pointe vers le large.
- **Alva** : Huit cents ans. Il n’a pas manqué un seul pas en huit cents ans.

### Les murmures du quai

D’étranges rumeurs circulent sur le quai d’Oréa : des caisses disparues, des allées désertées la nuit… Le gardien du quai pourrait en savoir plus.

- **Donnée par** : Soren, Quai des Marées
- **Conditions** : niveau 1, quête précédente : La voile d’Oréa
- **Récompenses** : 50 or, Éclat de jade × 2, Plan du quai
- **Secours** : Soren remet le bon de livraison si les entrepôts sont encombrés par d’autres joueurs.
- **En cas d’échec** : Les trois travées restent fouillables sans limite de temps.

**1. Parler au gardien du quai**

- **Soren** : La cloche a sonné treize coups. Depuis, le guet cherche un nom qu’il n’arrive plus à dire.
- **Soren** : Et des caisses s’en vont la nuit. Pas du vin, pas du sel. De la graisse, de l’étoupe, du fer.
- **Soren** : Qui vole de la graisse ? Va voir les anciens entrepôts. Moi, je ne quitte pas mes vannes.

**2. Fouiller les anciens entrepôts** (× 3, Nuit)

- *Récit* : Première travée. Des traînées de graisse filent vers le sol, pas vers la mer.
- *Récit* : Deuxième travée. Un bon de livraison, signé chaque mois depuis des années. La signature a pâli jusqu’au blanc.
- *Récit* : Troisième travée. Un maillon de rechange, haut comme un enfant. Aucun navire du port n’en porte de cette taille.

**3. Examiner le cachet de cuivre sur le dernier fût** (absent du journal)

- *Récit* : Un phare entre deux vagues. Le même poinçon que le sceau du guet, avec treize traits dessous.

**4. Rapporter le maillon à Soren** (absent du journal)

- **Soren** : Un maillon neuf. Donc une chaîne. Donc quelqu’un qui l’entretient.
- **Soren** : Garde ce plan du quai. J’y ai marqué les trappes que je ne suis pas censé connaître.
- **Soren** : Et parle à Maëlys. Elle compte les cloches, elle aussi.

### Le Treizième Coup

Maëlys a compté treize coups. La cloche du refuge n’en connaît que douze. Quelqu’un d’autre a sonné.

- **Donnée par** : Maëlys, Refuge des Nervures
- **Conditions** : niveau 1, quête précédente : Premiers pas sur Oréa
- **Récompenses** : 20 or, Lanterne des Souvenirs
- **Secours** : Maëlys donne elle-même le témoignage manquant si un habitant est indisponible.
- **En cas d’échec** : La lanterne est réémise par Maëlys si elle est perdue.

**1. Interroger deux habitants sur la nuit de la fête** (× 2)

- **Kaël** : Treize coups, oui. Au treizième j’ai voulu appeler mon binôme. J’avais son manteau à la main, et pas son nom.
- **Néria** : Il manque une ligne à mon registre. Pas arrachée. Pas grattée. Elle n’a jamais été écrite, et je me souviens de l’encre.

**2. Relever la cloche du refuge**

- *Récit* : Le battant est emmailloté pour la fête. Cette cloche n’a pas pu sonner.
- *Récit* : La poussière, au sol, dessine des cercles. Le coup est venu d’en dessous.

**3. Décider quoi faire de l’indice avec Maëlys**

- **Maëlys** : J’écris les noms des gens d’ici depuis vingt ans. Ce matin, treize pages sont blanches.
- **Maëlys** : Des gens ont disparu, et ceux qui les aimaient ne le savent pas. Voilà ce que je crois.
- **Maëlys** : Si on le dit, on affole la ville. Si on le tait, on fait comme ceux qui effacent.
- ➤ **Afficher l’indice sur le quai**
  - **Maëlys** : D’accord. Demain, on nous posera des questions. Tant mieux.
- ➤ **Garder l’indice entre vous**
  - **Maëlys** : D’accord. Mais pas longtemps. Un secret, ça prend vite de la place.

**4. Recevoir la Lanterne des Souvenirs**

- **Maëlys** : Prends-la. Elle n’éclaire pas les murs. Elle éclaire ce qu’on a oublié d’y voir.

### L’enfant de la treizième marée

Un enfant marche entre les racines du quai, trempé, à marée basse. Il parle une langue que personne ne connaît, et il dessine des villes.

- **Donnée par** : Sylve des Hauts-Fonds, Quai des Marées
- **Conditions** : niveau 2, quête précédente : Les murmures du quai, Le Treizième Coup
- **Récompenses** : 25 or, Dessin de Mirel
- **Secours** : Maëlys conserve un double des dessins.
- **En cas d’échec** : Mirel ne peut ni mourir ni se perdre. Il revient sous les érables.

**1. Retrouver Sylve sous les érables**

- **Sylve** : Mes racines ont trouvé un petit. Il n’a pas peur. C’est cela qui m’inquiète.
- **Sylve** : Il est sorti de l’eau. Il n’y a pas d’échelle de ce côté-là.

**2. Suivre les empreintes mouillées** (× 3)

- *Récit* : Les empreintes montent de la mer, s’arrêtent devant une porte, et repartent. Elles ont hésité longtemps.

**3. Écouter l’enfant**

- **Mirel** : Toum ilé. Toum ilé, Oréa.
- *Récit* : Il montre le sol, puis pose deux doigts sur ses lèvres. En dessous, quelqu’un dort. Ou fait semblant.
- *Récit* *(Yin)* : Le vent répète ses mots un souffle avant lui.
- *Récit* *(Kwang)* : Tu as déjà vu cette écriture, sur la page que ton maître a refermée trop vite.
- *Récit* *(Voyageur)* : Ta grand-mère comptait les marées avec ces mots-là.

**4. Ramasser les trois dessins de l’enfant** (× 3)

- *Récit* : Une ville à coupoles, sous des lignes ondulées. Il a dessiné des gens aux fenêtres.
- *Récit* : Sept bêtes immenses en cercle. Au milieu, une huitième, couchée.
- *Récit* : Oréa, vue d’en dessous. Une ligne noire la relie au fond.

**5. Ramener l’enfant devant la porte où il a hésité**

- **Hédra** : Bonsoir. Oh, le pauvre, il est gelé. Il est à vous ?
- *Récit* : Au mur, derrière Hédra, une toise d’enfant. Des traits au crayon, huit années, aucun nom.
- **Mirel** : Hédra.
- **Hédra** : C’est drôle. Il a l’accent d’ici quand il dit mon nom.

**6. Choisir à qui confier Mirel**

- **Maëlys** : Il s’appelle Mirel. J’ai retrouvé une étiquette cousue dans sa manche. Hédra coud comme ça.
- **Maëlys** : Trois personnes me demandent déjà de le voir. Aucune n’a tort de vouloir l’aider. C’est bien le problème.
- **Maëlys** : Ce n’est pas un engagement. Juste une première confiance.
- ➤ **Le confier à Idran, qui connaît les vieux serments** *(proche des Gardiens)*
  - **Idran** : Il dormira derrière sept portes. Rien ne viendra le reprendre.
- ➤ **Le confier à Ysmée, qui comprend sa langue** *(proche des Héritiers)*
  - **Ysmée** : « Toum ilé ». Cela veut dire « on frappe ». Laissez-moi l’écouter.
- ➤ **Le confier à Maro, qui ne lui posera aucune question** *(proche des Affranchis)*
  - **Maro** : Tout le monde veut savoir ce qu’il sait. Moi, je vais lui demander s’il a faim.
- ➤ **Le garder au refuge, sans choisir de camp**
  - **Maëlys** : Alors il aura mon lit et toute l’encre qu’il voudra.

### Trois mensonges

Les dessins de Mirel contredisent ce qu’on t’a appris. Chaque voie a sa version de l’histoire. Il est temps de vérifier la tienne.

- **Donnée par** : Maëlys, Refuge des Nervures
- **Conditions** : niveau 2, quête précédente : L’enfant de la treizième marée
- **Récompenses** : 30 or, Fil de Mémoire
- **En plus, Kwang** : Talon de la page coupée
- **En plus, Yin** : Clochette du vent muet
- **En plus, Voyageur** : Carte des ponts
- **Secours** : Maëlys possède une copie des trois preuves. Changer de voie rouvre l’étape de la nouvelle voie.
- **En cas d’échec** : Aucune étape chronométrée.

**1. Comparer les dessins avec Maëlys**

- **Maëlys** : Sept bêtes en cercle, et une huitième. On enseigne sept Titans aux enfants. Jamais huit.
- **Maëlys** : Quelqu’un t’a menti. Pas forcément par méchanceté. Commence par les tiens.

**2. Ouvrir l’armoire scellée de ton ordre** (Kwang)

- *Récit* : Le registre de l’Ordre de la Foudre saute une année. La reliure, elle, ne ment pas : on a retiré un cahier.
- *Récit* : Il en reste le talon. « Oréa s’est arrêtée au-dessus d’eux. Nous l’avons fait repartir. Que nul ne le sache. »
- *Récit* : C’était il y a huit cents ans. Ton ordre n’a pas protégé un Titan. Il lui a mis un mors.

**3. Demander des comptes à Idran** (Kwang)

- **Idran** : J’ai appris cette page par cœur avant de la brûler. C’est ainsi qu’on fait, chez nous.
- **Idran** : On ne t’a pas menti sur ton devoir. On t’a menti sur son prix.

**4. Écouter le vent en haut des mâts** (Yin)

- *Récit* : On t’a appris que le vent porte la voix des morts, et qu’il ne faut pas répondre.
- *Récit* : Ce n’est pas la voix des morts. C’est une seule voix, immense, qui répète la même note depuis des siècles.
- *Récit* : Le Titan appelle. Toutes les danseuses l’ont entendu. Toutes ont reçu l’ordre de se taire.

**5. Répondre au vent avec Sylve** (Yin)

- **Sylve** : Il a cessé d’appeler. Il t’écoute.
- **Sylve** : Mes racines disent qu’il n’est pas malade. Il tire sur quelque chose, et il est fatigué de tirer.

**6. Superposer les cartes de ta famille** (Voyageur)

- *Récit* : Une carte seule montre des ruines. Deux cartes l’une sur l’autre montrent des routes.
- *Récit* : Les cités perdues n’étaient pas seules sur la mer. Des ponts allaient d’un Titan à l’autre.
- *Récit* : Tes ancêtres n’ont pas perdu ces terres. Ils ont coupé les ponts, et gardé les plans.

**7. Faire vérifier le huitième port par Brisequille** (Voyageur)

- **Brisequille** : Ton huitième port tombe pile sous ma sonde. Là où j’accroche toujours.
- **Brisequille** : Je croyais à un rocher. Un rocher avec des marches, donc.

**8. Croiser ta découverte avec les deux autres voies**

- **Maëlys** : Assieds-toi. Deux autres sont venus avant toi, avec la même tête.
- **Maëlys** *(Yin ou Voyageur)* : À l’Ordre de la Foudre, on a découpé une page. Oréa s’était déjà arrêtée, il y a huit cents ans.
- **Maëlys** *(Kwang ou Voyageur)* : Les danseuses du vent entendent le Titan appeler. On leur a appris à ne pas en parler.
- **Maëlys** *(Kwang ou Yin)* : Les éclaireurs ont des cartes où les cités se touchent. Il y en a huit.
- **Maëlys** : Une page coupée, un appel caché, un pont effacé. Trois mensonges qui cachent la même chose.
- **Idran** *(proche des Gardiens)* : Tu m’as confié l’enfant. Je te dois donc ceci : il existe un passage sous la ville.
- **Ysmée** *(proche des Héritiers)* : Mirel m’a dit un mot nouveau ce matin. « Chaîne ». Et il a montré le sol.
- **Maro** *(proche des Affranchis)* : J’ai travaillé en dessous. Neuf ans. Viens, je te dis tout, mais pas ici.
- **Maëlys** *(sans camp)* : Mirel a dessiné une trappe. Elle ressemble à celles du plan de Soren.

### Sous Oréa

Sous les trappes du quai, il y a la carapace. Et dans la carapace, quelque chose qu’on a planté.

- **Donnée par** : Brisequille, Dessous d’Oréa
- **Conditions** : niveau 3, quête précédente : Trois mensonges
- **Récompenses** : 40 or, Relevé de l’Ancre
- **Secours** : Version en solitaire toujours ouverte. Après trois chutes, Brisequille descend avec toi et ouvre la porte.
- **En cas d’échec** : Une chute ramène au quai. La progression de l’étape est gardée, le matériel porté suit la règle des zones de frontière.

**1. Préparer la descente avec Brisequille** (risque annoncé)

- **Brisequille** : Écoute bien. En bas, ce n’est plus la ville. Si tu tombes, tu perds ce que tu portes.
- **Brisequille** : Range au coffre ce que tu veux garder. Je t’attends, la mer n’est pas pressée.
- **Brisequille** : Il y a du monde, dessous. Des gardes de cendre. Ils ne parlent plus, mais ils saluent encore.

**2. Ouvrir la porte des serments avec la clé d’Idran** (proche des Gardiens)

- **Idran** : La clé tourne à l’envers. Nous voulions que personne n’ouvre par habitude.

**3. Lire l’inscription avec Ysmée** (proche des Héritiers)

- **Ysmée** : « Que celui qui marche au-dessus se souvienne de celui qui porte en dessous. » Personne ne s’est souvenu.

**4. Suivre Maro par la galerie des ancriers** (proche des Affranchis)

- **Maro** : Quarante marches, un palier, quarante marches. Mes genoux s’en souviennent mieux que moi.

**5. Trouver le passage à la sonde** (sans camp)

- **Brisequille** : Laisse filer la corde. Quand elle vibre au lieu de cogner, c’est creux.

**6. Franchir la ronde des gardes de cendre** (× 3)

- *Récit* : Ils avancent en silence. À leur ceinture, des clés, des gamelles, des vies entières.
- *Récit* : Le dernier s’écarte devant toi et porte la main au front. Puis il oublie pourquoi, et lève son arme.

**7. Faire face à Estran, le casque rouge**

- **Estran** : Relève… de la garde. Qui est… de relève ?
- *Récit* : Il barre la dernière porte. Il ne la défend pas contre toi. Il attend qu’on vienne le remplacer.
- ➤ **Le combattre pour passer**
  - *Récit* : Il tombe à genoux, vivant. Sous la cendre, un visage étonné d’avoir mal.
- ➤ **Prendre la relève, comme il le demande**
  - **Estran** : Relève… acceptée. J’ai… froid. Depuis combien de temps ?
- ➤ **L’appeler par son nom, gravé chez Alva** *(après « Treize noms »)*
  - **Estran** : Evrard. Oui. Evrard. J’avais une sœur, au phare.

**8. Découvrir ce qui est planté dans la carapace**

- *Récit* : Une aiguille de cuivre, haute comme le phare, enfoncée entre deux plaques vivantes.
- *Récit* : Une chaîne en part et descend dans le noir. Chaque maillon est propre. Chaque maillon est graissé.
- *Récit* : Personne n’a brisé la marche d’Oréa. Quelqu’un tient la bride. Et ce quelqu’un vit en haut.
- *Récit* : Quand tu approches, un souvenir te manque un instant. Tu ne sauras jamais lequel.

**9. Relever la marque gravée sur l’Ancre**

- *Récit* : Un sceau récent, sur un cuivre vieux de huit siècles. Celui de la chancellerie d’Oréa.

**10. Remonter au quai**

- **Brisequille** : Tu as la tête de quelqu’un qui a vu le fond. Assieds-toi. Dis-moi ton nom, pour vérifier.
- **Brisequille** *(après « L’appeler par son nom, gravé chez Alva »)* : Le casque rouge t’a suivi jusqu’à l’échelle. Il regarde le phare comme on regarde une maison.

### La Nuit immobile

La ville entière est sur le quai. Tu as la preuve qu’Oréa est tenue en laisse depuis chez elle. Reste à dire ce que tu en penses.

- **Donnée par** : Maëlys, Quai des Marées
- **Conditions** : niveau 3, quête précédente : Sous Oréa
- **Récompenses** : 60 or, Éclat de jade
- **En plus, après « On garde la chaîne tant qu’on ne sait pas. »** : Bannière du Serment
- **En plus, après « On frappe. Il faut ouvrir. »** : Bannière des Abysses
- **En plus, après « On ne tient personne en laisse. Ni eux, ni lui. »** : Bannière des Affranchis
- **En plus, après « Je n’en sais pas assez pour choisir. »** : Bannière sans marque
- **Secours** : La veillée se rejoue en chronique. Le choix reste modifiable jusqu’au chapitre trois.
- **En cas d’échec** : Aucun échec possible.

**1. Retrouver Maëlys devant la foule** (Nuit)

- **Maëlys** : Ils sont tous venus. Même ceux qui ne savent pas qui leur manque.
- **Maëlys** *(après « Afficher l’indice sur le quai »)* : Depuis notre affiche, ils posent de vraies questions. Tu vas voir, c’est plus dur que des cris.
- **Maëlys** *(après « Garder l’indice entre vous »)* : On ne leur a rien dit pour les cloches. Commence par là. On leur doit ça.

**2. Montrer le relevé de l’Ancre au chancelier Orven**

- **Orven** : Oui. C’est mon sceau. J’aurais préféré que tu le trouves dans dix ans.
- **Orven** : Je ne vous demande pas de me croire. Je vous demande une chose : ne touchez pas à cette chaîne ce soir.
- **Orven** : Vous sauriez ce qu’il y a au bout, vous la tiendriez avec moi.
- **Maëlys** : Il a peur. Pas de nous. Retiens ça.

**3. Écouter les trois convictions** (× 3)

- **Idran** : Nos anciens ont enfermé quelque chose et ont payé cher pour cela. Avant d’ouvrir, je veux savoir quoi.
- **Ysmée** : Il y a des gens au bout de cette chaîne. Un enfant en revient et nous dit : on frappe. On répond quoi ?
- **Maro** : Vous parlez de ceux du dessous et de ceux du dessus. Et lui ? Lui qu’on a cloué ? Personne ne lui demande ?

**4. Dire ta conviction devant Oréa**

- **Maëlys** : À toi. Rien de ce que tu diras n’est gravé. Mais ils s’en souviendront.
- **Idran** *(proche des Gardiens)* : Tu m’as confié Mirel. Je ne te demande pas de finir ce que tu as commencé. Je te demande d’y penser.
- **Ysmée** *(proche des Héritiers)* : Mirel est là, au premier rang. Il a mis ses chaussures tout seul.
- **Maro** *(proche des Affranchis)* : Quoi que tu dises, je t’offre un verre après.
- ➤ **« On garde la chaîne tant qu’on ne sait pas. »** *(proche des Gardiens)*
  - **Idran** : Alors viens apprendre avec nous. Et si nos anciens ont eu tort, tu seras là pour l’écrire.
- ➤ **« On frappe. Il faut ouvrir. »** *(proche des Héritiers)*
  - **Ysmée** : Toum ilé. Cela veut aussi dire « j’arrive ».
- ➤ **« On ne tient personne en laisse. Ni eux, ni lui. »** *(proche des Affranchis)*
  - **Maro** : Voilà. Neuf ans que j’attendais que quelqu’un le dise à voix haute.
- ➤ **« Je n’en sais pas assez pour choisir. »** *(sans camp)*
  - **Maëlys** : C’est une réponse. Peut-être la plus honnête de la soirée.

**5. Regarder la voile une dernière fois** (Nuit)

- *Récit* *(après « Écrire ton propre nom »)* : Ton nom est toujours sur la voile. Il y manque une lettre.
- *Récit* *(après « Écrire le nom de quelqu’un que tu as perdu »)* : Le nom que tu avais confié à la voile brille plus fort que les autres. Quelqu’un, en bas, l’a lu.
- *Récit* *(après « Laisser un blanc »)* : Le blanc que tu avais laissé n’est plus blanc. Une main y a écrit, à l’envers, comme depuis l’autre côté de la toile.
- **Alva** : Compte avec moi. Un. Deux. Trois.
- *Récit* : Treize coups, sous vos pieds. Ce n’était pas une cloche. Ce n’en a jamais été une.
- **Mirel** : Ils demandent si on est encore là.

## Quêtes secondaires

### Un thé pour le capitaine

Orsane Vell, capitaine du Passe-Houle, n’a pas dormi depuis l’arrêt. Elle réclame un thé que personne au port ne sait préparer.

- **Donnée par** : Orsane Vell, Quai des Marées
- **Conditions** : niveau 1, quête précédente : La voile d’Oréa
- **Récompenses** : 18 or, Bouillon d’Ambre, Seconde tasse du Passe-Houle
- **Secours** : Séla fournit tous les ingrédients si le port est encombré.
- **En cas d’échec** : Le thé raté se refait sans coût.

**1. Parler à la capitaine du Passe-Houle**

- **Orsane** : Un thé. Fort, avec de la sève et de la rosée d’érable. On me l’a toujours fait ainsi.
- **Orsane** : Qui ça, « on » ? Eh bien… moi, sans doute. Je vis seule à bord.

**2. Réunir la rosée, la sève et les feuilles** (× 3)

- **Sylve** : La rosée, la voici. Elle en prenait deux mesures. Toujours deux.
- **Séla** : De la sève et des feuilles de veille. Dis-lui que c’est offert. Elle a mauvaise mine.
- **Néria** : Le Passe-Houle ? Deux couchettes déclarées. Deux rations par jour.

**3. Préparer le thé dans la cabine**

- *Récit* : Deux tasses pendent au-dessus du réchaud. L’une est ébréchée du côté gauche, usée par une lèvre qui n’est pas celle d’Orsane.

**4. Servir le thé**

- **Orsane** : Tu en as versé deux. C’est drôle, j’allais te le demander.
- **Orsane** : Pourquoi j’allais te le demander ?
- ➤ **Lui dire que quelqu’un manque à bord**
  - **Orsane** : Alors je vais laisser sa tasse dehors. On finit toujours par rentrer pour une tasse.
- ➤ **Poser la deuxième tasse sans rien expliquer**
  - **Orsane** : Non, ne dis rien. Laisse-la là. Je crois que je sais.

### Le collectionneur de cartes

Tiberon Lasc achète les vieilles cartes au poids. Il lui en manque trois pour finir son mur, et il ne dit pas pourquoi elles ne s’emboîtent pas.

- **Donnée par** : Tiberon Lasc, Quai des Marées
- **Conditions** : niveau 1, quête précédente : La voile d’Oréa
- **Récompenses** : 20 or, Fragment de Strate, Lampe de Graine
- **Secours** : Néria garde une copie des trois feuilles.
- **En cas d’échec** : Les feuilles perdues reviennent chez leur gardien.

**1. Rencontrer le collectionneur de cartes**

- **Tiberon** : Ne touchez à rien. Regardez, mais avec les mains dans le dos.
- **Tiberon** : Trois feuilles, une par gardien distrait. Le sondeur, le registre, et une girouette là-haut.
- **Tiberon** *(Voyageur)* : Un manteau de voyageur ! Dites-moi que vous n’avez pas plié les vôtres.

**2. Retrouver trois feuilles de carte** (× 3)

- **Brisequille** : Ça ? J’y emballe mes plombs. Prends, elle sent le poisson.
- **Néria** : Pièce saisie à un passeur. Je la prête. Prêter, ça veut dire que ça revient.
- *Récit* : La troisième est clouée sous la girouette, face contre le bois. On l’a cachée du ciel.

**3. Assembler les feuilles sur le mur**

- **Tiberon** : Elles ne vont pas bord à bord. Elles vont l’une sur l’autre. Vingt ans que je me trompe de sens.
- *Récit* : Par transparence, huit villes. Entre elles, des ponts.

**4. Décider où ira la carte complète**

- **Tiberon** : Elle est magnifique. Elle est dangereuse. Elle irait très bien au-dessus de ma cheminée.
- ➤ **La laisser au mur de Tiberon**
  - **Tiberon** : Je la montrerai. À ceux qui demandent gentiment.
- ➤ **La remettre à Nyra, pour qu’elle serve**
  - **Nyra** : Un pont, même effacé, ça laisse des appuis. Je sais où chercher.

### Un toit avant la pluie

L’arrêt a fendu les maisons des Vannes-Basses. La pluie arrive, et trente personnes dorment sous des bâches.

- **Donnée par** : Tovan, Refuge des Nervures
- **Conditions** : niveau 1, quête précédente : La voile d’Oréa
- **Récompenses** : 18 or, Pain de Nervure, Manteau des Plis
- **Secours** : Tovan escorte lui-même les familles après deux échecs.
- **En cas d’échec** : Aucune famille ne peut être blessée. Une escorte interrompue reprend au dernier abri.

**1. Demander à Tovan ce qu’il faut**

- **Tovan** : Neuf familles. J’ai des clés, j’ai des listes, je n’ai pas de bras.

**2. Inspecter trois maisons fendues** (× 3)

- *Récit* : La première tient. Une poutre a glissé, rien de grave.
- *Récit* : La deuxième penche vers l’eau. On y a laissé une soupe sur le feu.
- *Récit* : La troisième n’a plus de sol. Dessous, la carapace. Elle est tiède.

**3. Accompagner les familles jusqu’au refuge**

- **Hédra** : Je prends les petits. J’ai l’habitude, je leur fais la classe. Je n’en ai pas à moi.
- *Récit* : Hédra compte les enfants. Elle en compte toujours un de trop, et recommence.

**4. Choisir comment les loger**

- **Tovan** : La grande salle, tous ensemble, et tant pis pour la fête. Ou chez l’habitant, une famille par toit.
- ➤ **Ouvrir la grande salle**
  - **Tovan** : Bon. Alors on décroche les guirlandes et on déroule les paillasses.
- ➤ **Les loger chez l’habitant**
  - **Tovan** : Je frappe aux portes. Tu serais surpris de voir lesquelles s’ouvrent.

### La caravane qui cherchait Oréa

Une caravane avait rendez-vous avec Oréa trois jours plus loin. Oréa n’y sera pas. Il faut aller la chercher.

- **Donnée par** : Nyra, Sentiers d’Ambre
- **Conditions** : niveau 2, quête précédente : Les murmures du quai
- **Récompenses** : 24 or, Ration des Veilleurs, Eau de source
- **Secours** : Un guide d’Ostrelle termine le trajet si le joueur se déconnecte.
- **En cas d’échec** : Les chariots ne se perdent pas. Un arrêt forcé reprend au dernier feu.

**1. Rejoindre Nyra sur les Sentiers d’Ambre**

- **Nyra** : Deux cités qui marchent se croisent à l’heure près. Les caravanes vivent de cette heure-là.
- **Nyra** : Celle d’Ostrelle attend au mauvais endroit. Ils doivent croire qu’on les a oubliés. Par les temps qui courent…

**2. Rallumer deux feux de route** (× 2, Brume)

- *Récit* : Le premier feu prend. Au loin, un autre répond, prudent.
- *Récit* : Le deuxième feu prend. Des cloches de bêtes, dans la brume.

**3. Choisir la route du retour**

- **Nyra** : La crête est courte, et le vent y pousse fort. Le vallon est long, mais les bêtes le connaissent.
- ➤ **Prendre la crête**
  - **Nyra** : Alors on attache tout, y compris les cuisiniers.
- ➤ **Prendre le vallon**
  - **Nyra** : Alors on chante. C’est long, le vallon.

**4. Escorter la caravane jusqu’à Oréa**

- *Récit* *(après « Prendre la crête »)* : Sur la crête, une bête refuse d’avancer. Elle regarde la mer. Des toits en sortent.
- *Récit* *(après « Prendre le vallon »)* : Dans le vallon, les chanteurs perdent le même couplet, tous ensemble, au même endroit.
- **Nyra** : Ostrelle marche encore, elle. Mais ses gens disent qu’elle ralentit.

### Treize noms

Alva a retrouvé son nom sur un sceau. Douze autres noms manquent à Oréa. Certains sont encore gravés quelque part.

- **Donnée par** : Alva, Quai des Marées
- **Conditions** : niveau 2, quête précédente : Le Treizième Coup
- **Récompenses** : 22 or, Fil de Mémoire
- **Secours** : Maëlys note les noms trouvés et les relit sur demande.
- **En cas d’échec** : Les inscriptions ne disparaissent jamais avant d’être lues.

**1. Écouter Alva au phare**

- **Alva** : Un matin, on m’a appelée et je ne me suis pas retournée. C’est tout. C’est comme ça que ça commence.
- **Alva** : Le mien était dans le cuivre. Les autres doivent bien être quelque part. On grave toujours quelque chose.

**2. Relever trois noms effacés** (× 3)

- *Récit* : Sous un banc, au couteau : « Lisane et moi ». Le « moi » a disparu.
- *Récit* : Au dos d’une rame : Odrel. Le bois est poli là où une main tenait.
- *Récit* : Au pied du phare, à hauteur d’enfant : « Alva + Evrard, guetteurs ».

**3. Lire le troisième nom à Alva**

- **Alva** : Evrard. Non. Je n’ai pas de frère.
- **Alva** : … Il avait un casque rouge. Trop grand. Il disait qu’il grandirait dedans.

**4. Choisir comment garder les noms**

- **Alva** : On peut les graver tous au phare, ce soir. Ou aller voir les familles, une par une, et demander.
- ➤ **Les graver au phare, à la vue de tous**
  - **Alva** : Alors le phare portera plus que du feu.
- ➤ **Demander d’abord aux familles**
  - **Alva** : Certaines diront non. On respectera. Mais on aura demandé.

### Le Sylvarque blessé

Un Sylvarque s’est couché au bord du Pli des Semences. Depuis l’arrêt, les bêtes tournent en rond.

- **Donnée par** : Elyon, Pli des Semences
- **Conditions** : niveau 2, quête précédente : Premiers pas sur Oréa
- **Récompenses** : 18 or, Sève ambrée
- **Secours** : Elyon fournit la fibre et la sève.
- **En cas d’échec** : Attaquer la bête la fait fuir. Elle revient après un repos.

**1. Rejoindre Elyon au bord du pli** (risque annoncé)

- **Elyon** : Au-delà de ce piquet, si tu tombes, tu perds ce que tu portes. Prends l’utile, laisse le reste au coffre.
- **Elyon** : Il est blessé au flanc. Range ton arme, il lit les épaules.

**2. Observer le Sylvarque sans l’approcher**

- *Récit* : Il se lève, fait un cercle, se recouche. Toujours le même cercle. Il attend que le sol reparte.

**3. Apporter de la fibre et de la sève** (× 2)

- *Récit* : Il renifle la sève. Il renifle ta main. Il choisit la sève.
- *Récit* : La fibre tient. Sous la peau, la nervure bat plus lentement que son cœur. Au rythme d’Oréa.

**4. Décider de la suite avec Elyon**

- **Elyon** : Il peut repartir. Ou rester quelques jours, qu’on comprenne ce que l’arrêt fait aux bêtes.
- ➤ **Le laisser repartir**
  - **Elyon** : Regarde. Il ne tourne plus.
- ➤ **L’observer quelques jours**
  - **Elyon** : Pas d’enclos, pas de corde. S’il veut partir, il part.

### Ce qu’on dira aux enfants

Hédra fait la classe aux enfants du refuge. Demain, ils demanderont ce qui s’est passé. Elle veut savoir quoi répondre.

- **Donnée par** : Hédra, Refuge des Nervures
- **Conditions** : niveau 3, quête précédente : La Nuit immobile
- **Récompenses** : 25 or, Lampe de Graine
- **Secours** : La classe reprend chaque jour au refuge.
- **En cas d’échec** : Aucun échec possible.

**1. Aider Hédra à préparer la leçon**

- **Hédra** : J’ai appris à lire à la moitié du port. Je n’ai jamais su mentir au tableau.
- **Hédra** : Il y a un nouveau, au fond. Mirel. Il écrit déjà son nom. Avec mon écriture.

**2. Écouter trois questions d’enfants** (× 3)

- *Récit* : « Est-ce qu’il a mal, le Titan ? »
- *Récit* : « Et si on oublie quelqu’un, est-ce qu’il le sait ? »
- **Mirel** : « Quand est-ce que maman me reconnaît ? »

**3. Choisir ce qu’on transmettra**

- **Hédra** : Ce qu’on dit à cet âge, on le croit longtemps. Alors ?
- ➤ **Tout leur dire, même la chaîne**
  - **Hédra** : Alors j’écrirai « chaîne » au tableau, et on cherchera ensemble ce que ça veut dire.
- ➤ **Leur dire qu’on cherche, et qu’on n’abandonne personne**
  - **Hédra** : Ce n’est pas un mensonge. C’est une promesse. C’est plus lourd.
- ➤ **Leur laisser la question**
  - **Hédra** : Alors demain, c’est eux qui font la leçon.

**4. Rester jusqu’à la fin de la classe**

- *Récit* : Les enfants sortent. Hédra range les chaises. Elle en garde une, et la rapproche de la sienne.
- **Hédra** : Je ne sais pas qui tu es, mon grand. Mais tu peux rester jusqu’à ce que je sache.

## Exploration

### Les hauteurs d’Oréa

Du haut de la ville, on voit le pas du Titan. Ou plutôt, on le voyait. Monte, et regarde ce que la mer a laissé.

- **Donnée par** : Alva, Hauteurs d’Oréa
- **Conditions** : niveau 1, quête précédente : La voile d’Oréa
- **Récompenses** : 15 or, Graine des Courants
- **Secours** : Un chemin abrité mène aux trois points sans saut difficile.
- **En cas d’échec** : Une chute ramène au dernier palier, sans perte.

**1. Atteindre trois points hauts** (× 3)

- *Récit* : La galerie du phare. D’ici, le sillage d’Oréa s’arrête net, comme une phrase coupée.
- *Récit* : La grande plaque de mue. Des oiseaux tournent au large, au-dessus de rien.
- *Récit* : L’arche des mâts. Ce n’est pas rien. Ce sont des toits.

**2. Observer les ruines sorties de l’eau** (Aube)

- *Récit* : Coupoles, escaliers, une place ronde. Les algues ont poussé partout, sauf sur le seuil des portes.
- *Récit* : On les a ouvertes récemment.

### Échos des lanternes

Les lanternes de la fête sont restées allumées. Si l’on s’approche, elles parlent. Elles répètent la dernière chose qu’elles ont entendue.

- **Donnée par** : Alva, Quai des Marées
- **Conditions** : niveau 1, quête précédente : La voile d’Oréa
- **Récompenses** : 15 or, Lanterne de la fête
- **Secours** : Les cinq lanternes restent audibles de jour, plus faiblement.
- **En cas d’échec** : Aucun échec possible.

**1. Écouter cinq lanternes** (× 5, Nuit)

- *Récit* : « … garde-moi une place près de l’eau, j’arrive… »
- *Récit* : « … non, c’est moi qui offre, tu paieras l’an prochain… »
- *Récit* : « … dis, il est où, papa ? Quel papa ? »
- *Récit* : « … relève de la garde. Qui est de relève ? »
- *Récit* : La cinquième se tait. Puis, tout bas, elle répète ta propre respiration.

**2. Décider du sort des échos**

- **Alva** : Une lanterne qu’on éteint rend ce qu’elle a pris. Une lanterne qu’on garde continue de le dire.
- ➤ **Éteindre les lanternes**
  - **Alva** : Voilà. Ces mots-là sont rentrés chez eux.
- ➤ **Les laisser allumées**
  - **Alva** : Alors le quai ne dormira pas tout à fait. Ça me va.
