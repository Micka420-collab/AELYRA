# Chapitre 6 : La Fièvre des Cendres

Ce livret est produit par `python -m tools.story.render` depuis `design/data`. Corriger les données, puis relancer la commande. Les textes sont écrits, la mise en jeu dans Unreal reste à faire.

Le Titan de Cindre est malade d’une promesse qu’on lui a plantée dans la chair. La ville vit de sa fièvre.

**Semaines 27 à 34, niveaux 14 à 17.** La question du chapitre : Qui paie quand on soigne ?

## Quêtes principales

### La ville qui tousse

Cindre travaille, Cindre tousse, Cindre dit que tout va bien. Quand le Titan a une quinte, toute la ville retient sa vaisselle d’une main, sans cesser de parler.

- **Donnée par** : Brune Fauvel, Cindre, dès la semaine 27
- **Conditions** : niveau 14, quête précédente : Un Titan tousse
- **Récompenses** : 68 or, Antidote des Cendres
- **Secours** : Brune refait la visite, en marchant plus vite.
- **En cas d’échec** : Aucun échec possible. Une averse de braises se laisse passer sous un porche.

**1. Visiter Cindre avec Brune Fauvel**

- **Brune** : Voilà les forges. Voilà l’hôpital. Voilà les forges de l’hôpital. Ici, on naît avec de la fièvre. On appelle ça la vigueur.
- **Brune** *(après « Les remèdes et les lits »)* : Vos lits sont montés. Personne n’ose s’y allonger. Ils croient que c’est réservé aux malades.
- **Brune** *(après « Les outils et les cordes »)* : Vos outils sont arrivés. Mes forgerons les ont examinés, critiqués, insultés. Puis ils les ont tous empruntés.
- **Brune** *(après « Les danseuses et leurs flûtes »)* : Vos danseuses sont montées sur les cheminées. Elles disent que ça sonne creux, en dessous. Depuis, je n’ai pas dormi.

**2. Marcher dans les rues de Cindre** (× 3)

- *Récit* : Des enfants attrapent la cendre sur la langue et comparent les goûts. « Aujourd’hui, c’est du pain brûlé. »
- *Récit* : Une noce passe. La robe est noire, d’un très beau noir. Ici, le blanc, c’est ce qu’on met pour se plaindre.
- *Récit* : Une quinte, sous les pavés. D’un même geste, toute la rue retient sa vaisselle. Personne n’interrompt sa phrase.

**3. Abriter le marché pendant la quinte suivante** (× 2)

- *Récit* : Une cheminée penche. Dix personnes la retiennent, une main chacune, et finissent leurs courses de l’autre.
- *Récit* : Une averse de braises. On sort les parapluies de tôle. Il y en a un de trop. On te le tend, sans rien dire.

**4. Retrouver Séla au dispensaire**

- *Récit* : Une aide de treize ans range les flacons par ordre de mauvais goût. « Mon prénom ? Pas la peine. Les gens l’oublient. »
- **Séla** : Elle connaît chaque malade, son lit, son chien. Elle n’écrit rien. Elle dit qu’elle se rappelle tout. Ça n’a pas l’air de l’amuser.

**5. Dire à Brune ce que tu as vu**

- **Brune** : Alors ? Franchement. Ici, personne n’ose. Moi non plus. Qu’est-ce que tu as vu ?
- ➤ **« Une ville malade. »**
  - **Brune** : Malade. Voilà. … C’est affreux, un mot exact. Ça entre comme un clou.
- ➤ **« Une ville qui fait semblant. »**
  - **Brune** : On est très forts. Trois cents ans d’entraînement. Tu verrais ma tête quand on me demande si ça va.
- ➤ **« Une ville qui retient ses cheminées à dix. »**
  - **Brune** : … On ne nous l’avait jamais compté comme ça. D’habitude, on compte les cheminées.

### Idem

Au milieu de la ville, il y a un puits de cendre que l’on contourne sans en parler. Au fond, une Ancre a rouillé dans la chair du Titan. Elle y est depuis trois cents ans.

- **Donnée par** : Brune Fauvel, Plaie de Cindre, dès la semaine 28
- **Conditions** : niveau 15, quête précédente : La ville qui tousse
- **Récompenses** : 70 or, Fil de Mémoire
- **Secours** : Brune descend avec toi si la descente échoue deux fois.
- **En cas d’échec** : Une chute ramène au bord du puits. Le nœud ne repousse pas en une nuit.

**1. Descendre dans le puits avec Brune** (risque annoncé)

- **Brune** : Chez vous, l’Ancre était un secret. Chez nous, on l’a votée. Tout le monde a levé la main. Il y a même eu un banquet.

**2. Lire le mur des tours de garde**

- *Récit* : Un nom par jour : « Fauvel. Grièche. Aubin. » Chacun sa journée, pour graisser l’Ancre et soigner la plaie.
- *Récit* : Le dernier nom a deux cent quatre-vingt-dix ans. En dessous, quelqu’un a écrit « idem ». Tous les jours. Jusqu’à hier.
- **Brune** : Hier, c’est moi. C’est moi qui l’écris, « idem ». Ma mère l’écrivait avant moi. On ne descend plus. On signe.

**3. Passer entre les gardes de cendre** (× 2)

- *Récit* : Ils sont douze. Ils liment une rouille qui repousse derrière la lime. Ils ne t’en veulent pas. Tu es sur leur chemin.
- *Récit* : Sur le mur, un reçu : « Prêtés par Oréa, douze gardes de cendre, contre du charbon. À rendre. » Personne n’est venu les reprendre.

**4. Affronter le Nœud de rouille** (donjon `dg_rusted_anchor`)

- *Récit* : La rouille a poussé autour de l’Ancre comme une croûte. Elle bouge. Elle protège ce qui la blesse.
- *Récit* : Chaque coup de trop fait trembler la ville. On apprend à frapper entre deux respirations du Titan.
- *Récit* : Le nœud cède. Dessous, la plaie est rouge, propre, immense. Elle n’a jamais eu le temps de guérir.

**5. Décider quoi faire des gardes qui liment encore**

- **Brune** : Ils continuent. Ils n’ont pas vu que c’était fini. Moi non plus, je crois. Qu’est-ce qu’on fait ?
- ➤ **Leur retirer les limes des mains, une par une**
  - **Brune** : Doucement. … Regarde ses doigts. Il lime l’air. Quelqu’un lui a dit de limer, et personne ne lui a dit d’arrêter.
- ➤ **Prendre leur place, un quart d’heure chacun**
  - *Récit* : Brune prend la première lime. Avant, elle va au mur et elle barre « idem ». Elle écrit son nom en entier. Cela lui prend longtemps.

### Trois doses

Séla a un remède. Un vrai. Elle a de quoi préparer trois doses, et une ville entière qui tousse. Elle voudrait que ce ne soit pas à elle de choisir.

- **Donnée par** : Séla, Cindre, dès la semaine 30
- **Conditions** : niveau 15, quête précédente : Idem
- **Récompenses** : 70 or, Antidote des Cendres × 2
- **Secours** : Séla refait trois doses par semaine. Tout le monde finit par être soigné.
- **En cas d’échec** : Aucun échec possible. Une dose donnée n’est jamais perdue.

**1. Rejoindre Séla au dispensaire**

- **Séla** : Fil de mémoire, sel de cendre, une goutte d’eau de Halmyre. La fièvre recule. J’ai trois doses. Regarde la file, moi, je n’y arrive plus.
- **Séla** *(après « Prendre leur place, un quart d’heure chacun »)* : Ceux qui ont pris leur tour au fond toussent moins que les autres. Je ne me l’explique pas. Je l’écris quand même.
- **Séla** *(après « Leur retirer les limes des mains, une par une »)* : Les gardes à qui tu as retiré les limes dorment. Pour la première fois. L’un d’eux ronfle. C’est un très beau bruit.

**2. Passer entre les lits** (× 3)

- *Récit* : Un garde de cendre, assis très droit. Sur sa fiche, à la place du nom : « Merci de patienter. »
- *Récit* : Un jeune forgeron, fiévreux depuis toujours. Il croit que tout le monde voit les murs trembler un peu.
- *Récit* : La paroi du fond. Quelqu’un y a étalé une couverture. C’est le flanc du Titan, le plus grand malade de la salle.

**3. Donner la première dose**

- **Séla** : Les deux autres iront au reste de la file, je m’en charge. Mais la première, c’est celle qu’on regarde. À qui ?
- ➤ **Au garde de cendre**
  - *Récit* : Il cligne des yeux. Il regarde ses mains, longtemps. « J’avais une sœur », dit-il. C’est tout. C’est énorme.
- ➤ **Au jeune forgeron**
  - *Récit* : Il s’assied, il regarde le mur. « C’est droit », dit-il. Il regarde l’autre mur. « C’était droit, tout ce temps ? »
- ➤ **Au Titan**
  - *Récit* : Une goutte, contre la paroi. Et, pour la première fois depuis un mois, tout le dispensaire entend le silence entre deux toux.

**4. Veiller jusqu’au matin** (Nuit)

- *Récit* : Vers quatre heures, la fièvre revient. Moins haute. Mais elle revient, chez tout le monde à la fois.
- **Séla** : Évidemment. Je soigne la brûlure, et la main est toujours sur le poêle. Il faut trouver qui tient le poêle.

### Zéro sac

Cindre a les meilleures forges des huit cités, et n’achète plus un sac de charbon depuis vingt ans. Séla a refait le calcul trois fois. La chaleur vient du Titan.

- **Donnée par** : Brune Fauvel, Haut-Fourneau muet, dès la semaine 31
- **Conditions** : niveau 16, quête précédente : Trois doses
- **Récompenses** : 72 or, Fragment de Strate × 2
- **Secours** : Brune garde l’entrée du Haut-Fourneau. On y revient quand on veut.
- **En cas d’échec** : Une chute ramène à la grille. Les tuyaux fermés le restent.

**1. Relire les comptes du charbon**

- **Brune** : Il y a vingt ans, mon père est rentré en disant : « On a trouvé une économie. » Ce soir-là, on a mangé de la viande.
- **Brune** : Zéro sac. Zéro sac. Zéro sac. Et personne n’a demandé avec quoi on chauffait. Moi, j’ai signé « idem ».

**2. Entrer dans le Haut-Fourneau muet** (risque annoncé)

- *Récit* : Pas un bruit. C’est pour cela qu’on l’appelle muet. De grands tuyaux s’enfoncent dans la peau du Titan, là où elle est la plus chaude.

**3. Écouter le contremaître Grièche**

- **Contremaître** : Cinq mille familles se chauffent avec ça. Quand le feu s’éteint, vous savez qui ils viennent voir ? Pas le Titan. Moi.
- **Contremaître** : Plus il a de fièvre, plus on travaille. Alors non, je n’ai pas hâte qu’il guérisse. Voilà. Je l’ai dit. Ça vous avance ?

**4. Arrêter la machine à fièvre** (donjon `dg_mute_furnace`)

- *Récit* : Grièche ne fuit pas. Grièche enfile l’armure de coulée et descend dans la fosse, parce que c’est son poste.
- *Récit* : La machine refuse de s’éteindre. En vingt ans, elle a appris à avoir faim. Elle tire sur ses tuyaux, et le Titan crie.
- *Récit* : Dernier tuyau. Le feu baisse. Dans l’armure, quelqu’un tousse, tout petit, et demande si les autres sont sortis.

**5. Décider du sort de Grièche**

- **Brune** : Vingt ans à soigner un feu qui rendait tout le monde malade. Ses propres enfants toussent plus fort que les miens. Qu’est-ce qu’on en fait ?
- ➤ **Tout dire sur la place, avec les comptes**
  - **Contremaître** : Je lirai moi-même. Avec les chiffres de l’hiver, si vous permettez. Qu’on sache aussi combien de nuits ils ont eu chaud.
- ➤ **Lui confier l’extinction, cheminée par cheminée**
  - **Contremaître** : Éteindre sans que personne n’ait froid ? Il faudrait dix semaines, et quelqu’un qui connaisse chaque maison. … Ah. Je vois.

### Chacun son tour

Le Haut-Fourneau est éteint, et la fièvre monte encore. L’Ancre de Cindre doit sortir, ou être refaite, ou être lavée. Toute la ville descend dans la plaie. Cela n’était pas arrivé depuis trois cents ans.

- **Donnée par** : Brune Fauvel, Plaie de Cindre, dès la semaine 34
- **Conditions** : niveau 17, quête précédente : Zéro sac
- **Récompenses** : 76 or, Lime du mur des tours
- **Secours** : La nuit se rejoue ensuite en chronique, sans nouveau vote.
- **En cas d’échec** : Une chute ramène au bord du puits. Le vote reste ouvert.

**1. Descendre avec toute la ville** (risque annoncé)

- **Brune** *(après « Une ville malade. »)* : Tu m’avais dit : « Une ville malade. » C’est entré comme un clou. Alors j’ai fait comme avec les clous : j’ai accroché quelque chose dessus.
- **Brune** *(après « Une ville qui fait semblant. »)* : Tu m’avais dit qu’on faisait semblant. Regarde-les. Cinq mille personnes, et pas un sourire. C’est la plus belle chose que j’aie vue.
- **Brune** *(après « Une ville qui retient ses cheminées à dix. »)* : Tu m’avais dit qu’on retenait les cheminées à dix. Ce soir, on est cinq mille. On va voir ce qu’on peut retenir.

**2. Écrire ton nom sur le mur des tours** (× 2)

- *Récit* : Une file de cinq mille personnes, un bout de craie. Chacun écrit son nom sous le dernier « idem ». Personne ne part avant la fin.
- *Récit* *(après « Tout dire sur la place, avec les comptes »)* : Grièche attend à l’écart. On lui tend la craie. C’est la voisine qui avait crié le plus fort, sur la place.
- *Récit* *(après « Lui confier l’extinction, cheminée par cheminée »)* : Grièche passe en dernier, la liste des maisons sous le bras. « Plus que trois cheminées », répète-t-il à tout le monde.

**3. Entendre les trois propositions** (× 3)

- **Maro** : On la retire. D’un coup, avec tout le monde au bout du câble. Ça lui fera mal une fois. Après, plus jamais.
- **Idran** : On la refait. Légère, propre, avec mille volontaires qui savent. Sans rien pour tenir, la Fracture passe. Avec ça, personne n’est mangé.
- **Ysmée** : On lave la plaie avec l’eau de Halmyre. C’est lent, et la moitié des forges sera noyée. Mais ce sera la première fois qu’en bas ils soignent quelqu’un.
- **Séla** *(après « Au garde de cendre »)* : Le garde que tu as soigné est là. Il a retrouvé sa sœur. Elle tient la deuxième corde.
- **Séla** *(après « Au jeune forgeron »)* : Le jeune forgeron que tu as soigné est là. Il annonce à tout le monde que les murs sont droits.
- **Séla** *(après « Au Titan »)* : Depuis ta goutte sur la paroi, le Titan tourne la tête quand tu parles. Un tout petit peu. Regarde.

**4. Prendre un des trois câbles**

- **Brune** : Trois câbles. Chacun prend le sien, et l’on tire tous ensemble. Le plus lourd l’emporte. C’est comme ça qu’on vote, chez nous.
- ➤ **Le câble noir : arracher l’Ancre**
  - **Maro** : Doucement, hein. Doucement, mais tous ensemble. … Excuse-nous, ma grande.
- ➤ **Le câble de cuivre : la refaire, avec des volontaires**
  - **Idran** : Mille noms, deux mille yeux ouverts. Je commence. Apportez-moi une plume, et quelqu’un qui retienne ce que je donne.
- ➤ **Le câble bleu : laver la plaie avec la marée**
  - **Ysmée** : Huit cents ans qu’elles gardent cette eau tiède, en bas. Elles se demandaient pour qui.
- ➤ **Aucun. Rester près de sa tête, et lui tenir compagnie**
  - **Séla** : On n’y pense jamais, à ça. Quelqu’un qui reste là, pendant. Je le note dans mes recettes.

**5. Attendre avec elle** (Nuit)

- *Récit* : Cindre prend une inspiration, la plus longue de sa vie. Cinq mille personnes retiennent la leur.
- *Récit* : Puis elle souffle. Et, pour la première fois, la cendre qui retombe est froide.

## Quêtes secondaires

### Le Refuge des Cendres

À chaque tour, Cindre s’appuie contre notre jetée, et sa cendre tombe aussi sur nos toits. Au refuge, on tousse en mesure. Séla a une recette, et pas assez de mains.

- **Donnée par** : Séla, Refuge des Nervures, dès la semaine 27
- **Conditions** : niveau 10, quête précédente : Le Premier Pas
- **Récompenses** : 40 or, Antidote des Cendres
- **Secours** : Séla prépare les doses manquantes. Les remèdes sont gratuits, toujours.
- **En cas d’échec** : Aucun échec possible. Une dose renversée se refait.

**1. Rejoindre Séla au-dessus de ses marmites**

- **Séla** : Sève d’ambre, sel de cendre, et un peu de miel pour que ça passe. Sans le miel, c’est juste. Avec le miel, c’est humain.

**2. Préparer trois marmites** (× 3)

- *Récit* : La première a un goût de clou. Tovan en redemande. On ne demandera plus son avis à Tovan.
- *Récit* : La deuxième mousse jusqu’au plafond. « C’est normal », dit Séla. Elle recule quand même.
- *Récit* : La troisième sent le pain chaud. Deux malades se lèvent rien que pour la regarder.

**3. Porter les remèdes de porte en porte** (× 3)

- *Récit* : Un vieux monsieur refuse sa dose. Il veut qu’on la donne à quelqu’un de malade. Il tousse entre chaque mot.
- *Récit* : Une mère en prend une pour son fils, une pour elle et une pour la poupée. La poupée va nettement mieux.
- *Récit* : Derrière la dernière porte, un garde de cendre est assis à table. La famille l’a fait entrer. « Il avait l’air d’avoir froid. »

**4. Donner la dernière dose au garde**

- *Récit* : Il boit. Il repose le bol. Il essaie de dire quelque chose. C’est long. C’est « merci ».
- **Séla** : Un mot. Il a dit un mot. Donc on peut les ramener. … Ne me parle pas pendant une heure, je vais réfléchir très fort.

### Mille volontaires, une échelle

Depuis que la phrase a été lue, on fait la queue sur le quai pour descendre à Halmyre. Mille personnes, une échelle, et personne pour dire par où commencer.

- **Donnée par** : Kaël, Quai des Marées, dès la semaine 28
- **Réservée** : si « Tout le monde sait »
- **Conditions** : niveau 14, quête précédente : Ce que la ville en a fait
- **Récompenses** : 42 or, Fibre de Nervure, Sève ambrée
- **Secours** : Kaël tient la file jour et nuit. On peut le rejoindre à toute heure.
- **En cas d’échec** : Aucun échec possible. L’échelle est solide, on l’a essayée sur Brisequille.

**1. Remonter la file avec Kaël**

- **Kaël** : Mille onze. J’ai compté deux fois. Il y a un cordonnier, un orchestre, et une dame de quatre-vingt-trois ans avec un piolet.
- **Kaël** : Mon métier, c’est d’empêcher les gens d’entrer. Là, ils veulent tous sortir. Par le fond. Je n’ai pas de consigne pour ça.

**2. Organiser un premier entraînement** (× 3)

- *Récit* : Retenir son souffle. L’orchestre gagne haut la main. Surtout la trompette.
- *Récit* : Descendre l’échelle dans le noir, sans parler. Au milieu, quelqu’un se met à pleurer. Une main, en dessous, lui tient la cheville.
- *Récit* : Attendre une heure, debout, sans nouvelles. C’est le plus dur. À la fin, plus personne ne plaisante. Tout le monde a compris.

**3. Aller voir les familles qui ne dorment plus** (× 2, Crépuscule)

- *Récit* : Trois familles campent dans la cour. Elles refusent de dormir au-dessus de gens qu’on a abandonnés. « On leur marcherait dessus. »
- *Récit* : Alors on veille ensemble. Fantin sert à boire, Mahaut à manger. Vers minuit, un petit demande : « Et eux, ils mangent quoi ? »

**4. Décider qui descendra en premier**

- **Kaël** : Il faut un premier groupe. Vingt places. Si je tire au sort, on me jette à l’eau. Si je choisis, aussi. Aide-moi.
- ➤ **« Les plus âgés. Ils savent attendre. »**
  - **Kaël** : La dame au piolet va me casser les côtes en m’embrassant. D’accord. Les anciens d’abord.
- ➤ **« Par deux. Personne ne descend sans quelqu’un. »**
  - **Kaël** : Par deux. … Évidemment, par deux. On se relaie pour avoir peur. C’est comme ça qu’on tient une garde.

### Le secret le mieux gardé d’Oréa

Dix témoins connaissent la phrase. Chacun a le droit de la confier à une personne, une seule. Maëlys a fait un schéma. C’était lundi.

- **Donnée par** : Maëlys, Refuge des Nervures, dès la semaine 28
- **Réservée** : si « Le tiroir fermé »
- **Conditions** : niveau 14, quête précédente : Ce que la ville en a fait
- **Récompenses** : 42 or, Fibre de Nervure, Sève ambrée
- **Secours** : Le secret court toujours. On peut le rattraper n’importe quel jour.
- **En cas d’échec** : Aucun échec possible.

**1. Recevoir les consignes de Maëlys**

- **Maëlys** : Dix témoins, dix confidents. Vingt personnes en tout. C’est une fuite contrôlée. J’ai mis des flèches de couleur.

**2. Suivre le secret pendant quatre jours** (× 4)

- *Récit* : Lundi. Tiberon l’a dit à sa sœur. Elle ne l’a répété à personne, sauf au boulanger, parce qu’il avait l’air triste.
- *Récit* : Mardi. Toute la rue des Voiliers parle très fort de la pluie. Il fait grand soleil.
- *Récit* : Mercredi. Un enfant demande pourquoi les gens pleurent en achetant du pain. On lui répond que ce sont les oignons.
- *Récit* : Jeudi. Néria ouvre un registre intitulé « Rien de particulier ». Il contient déjà deux cents volontaires.

**3. Choisir à qui tu le confies**

- **Maëlys** : Et toi ? Tu as droit à une personne. D’après mes flèches, il reste une seule fuite qui n’a pas fui : la tienne.
- ➤ **À Hédra, qui fait sauter les enfants dessus**
  - **Hédra** : Je le sais depuis mardi. Vingt-huit élèves sont venus me le confier, un par un, en me faisant jurer. J’ai juré vingt-huit fois.
- ➤ **À Orven, qui a l’habitude de porter tout seul**
  - **Orven** : Vous me le dites parce que je sais me taire ? … Non. Parce que je ne devrais plus. Merci. Asseyez-vous donc.

**4. Retrouver Maëlys, qui a décidé de tout dire** (Crépuscule)

- *Récit* : Elle monte sur un tonneau. Trois cents personnes prennent un air surpris. Personne ne joue bien.
- **Maëlys** : Vous le savez tous. … Depuis mardi ? Formidable. J’avais fait des flèches de couleur, moi.

### Doit-on ranger ?

Halmyre a reçu les lanternes. Depuis, elles remontent une par une, avec des questions écrites au dos. Oréa, qui a tout appris par ses pêcheurs, a aussi des questions. Moins polies.

- **Donnée par** : Ysmée, Quai des Marées, dès la semaine 28
- **Réservée** : si « La réponse envoyée »
- **Conditions** : niveau 14, quête précédente : Ce que la ville en a fait
- **Récompenses** : 42 or, Fibre de Nervure, Sève ambrée
- **Secours** : Les lanternes remontent à chaque marée. Il en reste toujours une à lire.
- **En cas d’échec** : Aucun échec possible. Une lanterne éteinte se lit encore au toucher.

**1. Repêcher les lanternes avec Ysmée**

- **Ysmée** : Ils ne dorment plus, en bas. Ils écrivent. Huit cents ans de questions en retard. Et le port ne me dit plus bonjour.

**2. Lire le dos des lanternes** (× 3)

- *Récit* : « Combien de marches ? Ma mère a de mauvais genoux, et elle veut être en haut de l’escalier quand vous arriverez. »
- *Récit* : « Y a-t-il encore des chevaux ? » Une autre main a ajouté : « Ne l’écoutez pas. » Puis, plus petit : « Y en a-t-il ? »
- *Récit* : « Doit-on ranger ? »

**3. Affronter l’assemblée du port** (× 2)

- **Brisequille** : J’ai vu couler nos lanternes, et c’est un gars de Lauze qui m’a appris que c’était une lettre. Une lettre ! Et moi, je pêchais dedans !
- **Soren** : Vous avez prévenu ceux d’en bas avant ceux d’en haut. J’aurais voulu qu’on me fasse confiance. C’est tout. C’est bête, mais c’est tout.

**4. Décider par quoi commencer**

- **Ysmée** : Trois cents questions d’en bas, autant d’en haut. J’ai deux mains, et une langue de trop. Par où on commence ?
- ➤ **Lire les questions d’en bas devant tout le port**
  - *Récit* : « Doit-on ranger ? » Soren enlève sa casquette. Brisequille cherche un crayon. « Pour les chevaux, je m’en occupe. »
- ➤ **Répondre au port, jusqu’à la dernière question**
  - **Ysmée** : À trois heures du matin, il en restait une : « Et vous, Ysmée, ça va ? » Celle-là, je ne l’avais pas préparée.

### Chacun son amour

Trois fausses versions de la promesse se vendent au marché. Des gens ont juré dessus, la main sur le cœur. Il faut les retrouver avant qu’ils ne tiennent parole.

- **Donnée par** : Néria, Quai des Marées, dès la semaine 28
- **Réservée** : si « La phrase volée »
- **Conditions** : niveau 14, quête précédente : Ce que la ville en a fait
- **Récompenses** : 42 or, Fibre de Nervure, Sève ambrée
- **Secours** : Néria garde un exemplaire de chaque version, sous clé, avec une grimace.
- **En cas d’échec** : Aucun échec possible.

**1. Étudier les trois versions avec Néria**

- **Néria** : Dans la première, il manque la fin. Dans la deuxième, le début. Dans la troisième, il manque tout, mais ça rime. C’est celle qui se vend.

**2. Retrouver ceux qui ont juré** (× 3)

- *Récit* : « Attends, sueur. » Douze dockers ont juré de transpirer ensemble. Ils portent des caisses d’un bout du quai à l’autre, ravis.
- *Récit* : « Nous descendrons, chacun son amour. » Quatre couples dans une barque, une corde, aucun plan. On les ramène. Ils se marient mercredi.
- *Récit* : « Tenir la morte avec toi. » Chaque soir, neuf inconnus s’assoient chez une vieille dame qui s’éteint, et lui tiennent la main.

**3. Pousser la porte de la vieille dame** (Crépuscule)

- *Récit* : « Ils se sont trompés de phrase, je le sais bien. Ne leur dites pas tout de suite. C’est la première fois que j’ai du monde le jeudi. »

**4. Décider quoi afficher**

- **Néria** : J’ai la bonne phrase. Recopiée, relue, tamponnée. Je l’affiche demain. Et les neuf, là-bas, je les range où ?
- ➤ **Afficher la bonne, et laisser vivre la fausse**
  - **Néria** : Deux colonnes. « Ce qui a été promis. » « Ce qui a été tenu. » … Elles n’ont pas besoin d’être égales. C’est nouveau, pour moi.
- ➤ **Leur dire la vérité, à elle et aux neuf**
  - *Récit* : Les neuf écoutent, gênés. Puis l’un d’eux se tourne vers elle : « Jeudi, alors ? » Elle regarde le plafond. « Jeudi. »

### La fin de la journée

Parmi les gardes prêtés par Oréa, l’un tient sa lime le coude levé. Maro a travaillé neuf ans à côté de ce coude.

- **Donnée par** : Maro, Plaie de Cindre, dès la semaine 29
- **Conditions** : niveau 15, quête précédente : Idem
- **Récompenses** : 42 or, Sel des Cendres, Lanterne nommée
- **Secours** : Maro reste au fond du puits. Il ne remontera pas sans lui.
- **En cas d’échec** : Une chute ramène au bord du puits. Odrel reprend sa lime, et l’on recommence.

**1. Rejoindre Maro au fond du puits** (risque annoncé)

- **Maro** : Regarde son coude. Personne ne lime comme ça. Il se l’est cassé en tombant d’un érable. Je connais l’histoire par cœur. Pas le nom.

**2. Retourner chercher ce qu’il a laissé sous Oréa** (× 2)

- *Récit* : Un banc, deux creux dans le bois. L’un est à la taille de Maro. L’autre est plus large. Il devait prendre toute la place.
- *Récit* : Une vieille rame, qui servait de levier, polie par une seule main. Au bout, cinq lettres au couteau : « Odrel ».

**3. Lui rendre un souvenir** (× 3, risque annoncé)

- **Maro** : Je lui ai dit son nom. Rien. Je lui ai raconté l’érable. Le coude a tremblé. Et puis la lime est repartie.
- **Maro** : J’ai chanté la chanson des graisseurs, avec les paroles qu’on ne chante pas devant les chefs. Son dos s’est redressé. La lime est repartie.
- **Maro** : Je lui ai demandé pardon. Le dernier soir, j’avais mal au dos, je l’ai laissé finir tout seul. … La lime est repartie.
- **Séla** : Il ne dort pas, Maro. Il travaille. Il attend quelque chose pour s’arrêter. Vous, le soir, qu’est-ce qui vous arrêtait ?

**4. Finir la journée d’Odrel**

- *Récit* : Maro ouvre la bouche, la referme, et part en courant chercher une cloche.
- **Maro** : Personne ne lui a dit que c’était l’heure. Tout ce temps. Il attend la cloche, cet idiot. Comment on fait ?
- ➤ **Sonner la fin de la journée**
  - *Récit* : Un coup. La lime s’arrête, puis tombe. Il s’essuie les mains sur un tablier qui n’existe plus. « Ah, quand même », dit-il.
- ➤ **Prendre une lime, finir avec lui, puis sonner**
  - *Récit* : Vous limez à trois. À la cloche, il regarde le travail, hoche la tête et te tape sur l’épaule. Sa main est chaude.

**5. Écouter la première question d’Odrel**

- **Odrel** : Il est quelle heure ?
- **Maro** : Tard. … Il est tard, Odrel. Je t’ai gardé de la soupe. Elle a un peu refroidi.

### Le prix à voix haute

Idran veut prouver qu’une Ancre peut tenir sans voler personne. Il lui faut des volontaires. Et, cette fois, on leur dira le prix avant, à voix haute.

- **Donnée par** : Idran, Cindre, dès la semaine 30
- **Réservée** : proche des Gardiens
- **Conditions** : niveau 15, quête précédente : Idem
- **Récompenses** : 42 or, Fragment de Strate, Sel des Cendres
- **Secours** : La table d’Idran reste dressée devant le puits.
- **En cas d’échec** : Aucun échec possible. Une signature se retire sans question.

**1. Retrouver Idran devant une table vide**

- **Idran** : Une table, une plume, une affiche. Trois jours. Personne. J’ai relu mon affiche. J’avais mis le prix tout en bas, en petit.
- **Idran** *(après « Une chanson que tu sais par cœur »)* : Tu avais donné une chanson. Quelqu’un, derrière toi, l’avait retenue. Il me l’a apprise. Je te la rends quand tu veux.
- **Idran** *(après « Une peur d’enfant »)* : Tu avais donné une peur. Depuis, tu descends dans les caves sans lumière. Il faudra penser à la reprendre, elle te servait.
- **Idran** *(après « Rien. Retirer ta main. »)* : Tu avais retiré ta main, sous Oréa. Je le raconte à chaque volontaire : on a le droit. J’aurais pu l’oublier.

**2. Réécrire l’affiche**

- *Récit* : En haut, en gros : « Vous perdrez un souvenir. Vous choisirez lequel. Quelqu’un vous le racontera. » En bas, en petit : « Merci. »

**3. Recevoir les volontaires** (× 3)

- *Récit* : Un boulanger veut donner le jour où il a raté son concours. On lui explique qu’il ne peut pas donner que les mauvais. Il réfléchit. Il reste.
- *Récit* : Une jeune fille veut donner un nom. Idran ferme le cahier, très doucement, et lui prépare un café.
- *Récit* : Un couple. Elle donne leur rencontre cette année, lui l’an prochain. « Comme ça, il y en aura toujours un pour la raconter à l’autre. »

**4. Fixer la règle du registre**

- **Idran** : Il faut une règle, une seule, que personne ne puisse gratter la nuit. Laquelle ?
- ➤ **« Le prix se dit à voix haute, devant quelqu’un. »**
  - **Idran** : Devant quelqu’un. Un secret ne survit pas à deux paires d’oreilles. Je vais la graver, et je vais la lire en gravant.
- ➤ **« Personne ne donne sans un gardien qui retient. »**
  - **Idran** : L’un donne, l’autre garde. … Quelqu’un me l’a dit ce matin. C’était moi, paraît-il. On me le redit tous les jours.

### Beaucoup de haut

Trois guérisseuses de Halmyre remontent pour aider Séla. Elles n’ont jamais vu le jour. Ysmée a prévu des chapeaux, des lunettes fumées, et une chaise, au cas où.

- **Donnée par** : Ysmée, Quai des Marées, dès la semaine 30
- **Réservée** : proche des Héritiers
- **Conditions** : niveau 15, quête précédente : Idem
- **Récompenses** : 42 or, Fragment de Strate, Sel des Cendres
- **Secours** : Les guérisseuses connaissent le chemin, maintenant. Elles t’attendent à Cindre.
- **En cas d’échec** : Aucun échec possible. On s’assoit autant de fois qu’il faut.

**1. Attendre la cloche de plongée avec Ysmée**

- **Ysmée** : Ne leur parle pas du ciel. N’en fais pas une histoire. C’est juste… du haut. Beaucoup de haut.
- **Ysmée** *(après « Nous ne le savons pas encore. »)* : Tu leur avais gravé : « Nous ne le savons pas encore. » Il paraît que c’est la première lettre honnête en huit siècles.
- **Ysmée** *(après « Rien ce soir. Aller d’abord compter les volontaires. »)* : Tu m’avais envoyée compter les volontaires. On en est à quatre-vingt-douze. Et en voilà trois d’en bas.

**2. Les accompagner sur le quai** (× 2)

- *Récit* : La première regarde ses pieds. La deuxième regarde les tiens. La troisième lève la tête, et s’assoit par terre, d’un coup.
- *Récit* : « C’est ouvert », dit-elle. « C’est ouvert, et ça ne coule pas. »

**3. Soigner avec l’eau du fond** (× 3)

- *Récit* : L’eau de Halmyre est tiède. Sur la plaie, elle ne brûle pas. Le Titan de Cindre ferme une paupière grande comme une place.
- *Récit* : Un forgeron méfiant trempe un doigt. Puis la main. Puis il demande s’il y a de la place pour le dos.
- *Récit* : La troisième guérisseuse travaille dehors, sur le toit. Elle dit que c’est pour la lumière. Personne ne la contredit.

**4. Répondre à la troisième guérisseuse**

- **Ysmée** : Elle ne veut pas redescendre. Elle me l’a dit dans notre langue, tout bas, pour que personne n’entende. Elle a honte. Je lui réponds quoi ?
- ➤ **« Qu’elle reste. Quelqu’un descendra prendre son tour. »**
  - **Ysmée** : Son tour. … Ce n’est que ça, une relève. Une dame qui regarde un nuage, et quelqu’un qui prend sa place.
- ➤ **« Qu’elle dessine le ciel pour celles d’en bas. »**
  - **Ysmée** : Elle dessine des nuages depuis une heure. Aucun n’est ressemblant, dit-elle. C’est la première personne que j’entends s’en plaindre.

### La plus grande pince du monde

Pour ouvrir une Ancre, il faut une pince. Maro a dessiné la sienne sur le mur d’une forge. Elle fait quarante pas de long. Brune a regardé, et elle a demandé pourquoi il l’avait faite si petite.

- **Donnée par** : Maro, Cindre, dès la semaine 30
- **Réservée** : proche des Affranchis
- **Conditions** : niveau 15, quête précédente : Idem
- **Récompenses** : 42 or, Fragment de Strate, Sel des Cendres
- **Secours** : La forge ne ferme pas. On reprend la pièce où on l’a laissée.
- **En cas d’échec** : Une pièce ratée retourne à la fonte. Personne ne la regarde de travers.

**1. Étudier le dessin de Maro**

- **Maro** : Une pince, ça ne tire pas. Ça demande à la chose si elle veut bien lâcher. Avec insistance.
- **Maro** *(après « Les ouvrir tous, ce soir »)* : Sous Oréa, tu avais ouvert tous les colliers d’un coup. Il n’a renversé personne. J’y pense tous les soirs avant de dormir.
- **Maro** *(après « En garder deux, le temps que les maisons soient vides »)* : Sous Oréa, tu avais laissé deux colliers, le temps que les gens sortent. Ici aussi, il faudra du temps. Autant le savoir d’avance.
- **Maro** *(après « S’arrêter, et lui laisser le temps de sentir ses jambes »)* : Sous Oréa, tu lui avais laissé une minute pour sentir ses jambes. Celui-ci, ça fait trois cents ans qu’il attend la sienne.

**2. Forger la pince** (× 3)

- *Récit* : Premier bras. Trente forgerons, un seul rythme. Personne ne compte. On écoute le Titan respirer, et l’on frappe entre deux souffles.
- *Récit* : Deuxième bras. Il manque une main de métal. La grand-mère de Brune jette sa bague dans la fonte, puis son chaudron.
- *Récit* : L’axe. Il doit tourner sans grincer. Maro y met sa dernière graisse, celle de l’Ancre d’Oréa. « Pour une fois, elle servira à ouvrir. »

**3. Essayer la pince**

- *Récit* : Quarante pas de fer s’ouvrent, puis se referment. Le bruit est tout petit, comme une boîte à couture.
- **Brune** : C’est ce qu’on a fait de plus beau depuis trois cents ans. Ça ne sert qu’une fois. C’est peut-être pour ça.

**4. Signer l’outil**

- **Maro** : Un outil, ça se signe. Qu’est-ce qu’on met ?
- ➤ **Les noms des trente forgerons**
  - **Maro** : Trente noms, plus une bague, plus un chaudron. Ça fait trente-deux. On ne va quand même pas oublier le chaudron.
- ➤ **Un seul mot : « Doucement »**
  - **Maro** : « Doucement. » Sur une pince de quarante pas. … C’est exactement ça. Je n’aurais pas osé.

### En retard, mais attendus

Les gardes de cendre n’ont plus de nom. Maëlys refuse d’écrire « garde numéro sept ». Elle veut une ligne vraie sur chacun. Une seule suffit.

- **Donnée par** : Maëlys, Cindre, dès la semaine 30
- **Réservée** : sans camp
- **Conditions** : niveau 15, quête précédente : Idem
- **Récompenses** : 42 or, Fragment de Strate, Sel des Cendres
- **Secours** : Le cahier reste au dispensaire. Tout le monde peut y ajouter une ligne.
- **En cas d’échec** : Aucun échec possible.

**1. Ouvrir un cahier avec Maëlys**

- **Maëlys** : Une ligne par personne. Pas ce qu’ils ont fait. Ce qu’ils étaient.
- **Maëlys** *(après « La caisse des archives »)* : Dans la caisse que tu as sauvée, il y avait les registres d’embauche des ancriers. Fanal, lui, m’a pardonné. Je crois.
- **Maëlys** *(après « Le chien »)* : On avait choisi le chien plutôt que les registres. Eh bien, Fanal vient d’en reconnaître deux, à l’odeur. Aucun registre ne fait ça.
- **Maëlys** *(après « Les deux, et céder ta propre place »)* : On était parties à pied, toi et moi, pour sauver la caisse et le chien. Aujourd’hui, les deux servent. J’ai encore l’ampoule.

**2. Chercher une ligne vraie pour chacun** (× 4)

- *Récit* : Le premier essuie ses pieds avant d’entrer, même dans un puits. « Élevé par quelqu’un de sévère, et de gentil. »
- *Récit* : La deuxième coupe son pain en deux et pose la moitié à côté d’elle. « Ne mangeait jamais seule. »
- *Récit* : Le troisième a un caillou dans la poche. Il le touche quand il a peur. On n’écrit rien. On lui en donne un deuxième.
- *Récit* : Le quatrième fredonne. La salle se tait. Au fond, une forgeronne finit le couplet, et se lève.

**3. Donner un titre au cahier**

- **Maëlys** : Trente lignes, et pas de titre. « Registre des victimes », je refuse. Aide-moi.
- ➤ **« Présents »**
  - **Maëlys** : Comme à l’école. On fait l’appel, et l’on répond pour ceux qui n’y arrivent pas encore. … Oui. « Présents. »
- ➤ **« En retard, mais attendus »**
  - **Maëlys** : C’est un peu long, pour une couverture. Tant pis. J’écrirai petit, et ils prendront leur temps.

### Personne n’éteint personne

Dans le Haut-Fourneau éteint, quelque chose remue encore. C’est un agneau des cendres, né dans la fonte. Il a trop chaud, il a peur, et il met le feu à tout ce qu’il aime.

- **Donnée par** : Brune Fauvel, Haut-Fourneau muet, dès la semaine 31
- **Conditions** : niveau 16, quête précédente : Zéro sac
- **Récompenses** : 42 or, Sel des Cendres, récompense spéciale : Braisille `mount_cinder_ram_first`
- **Secours** : Brune garde l’agneau dans la fosse, avec de l’eau et beaucoup de patience.
- **En cas d’échec** : L’agneau ne peut pas être perdu. Une brûlure se soigne au dispensaire.

**1. Voir ce qui remue dans la fosse** (risque annoncé)

- **Brune** : On dirait un agneau. Enfin, une idée d’agneau. Il a mangé mon tablier. On m’a proposé de l’éteindre. J’ai dit : « Personne n’éteint personne. »

**2. L’approcher sans se brûler** (× 3)

- *Récit* : Un seau d’eau. Il recule dans un nuage de vapeur, vexé. On ne recommencera pas.
- *Récit* : Une couverture. Elle brûle. Il a l’air désolé. Du bout du nez, il pousse les cendres vers toi.
- *Récit* : Rien dans les mains. Tu t’assois. Il s’assoit aussi, à dix pas. Puis à neuf.

**3. Courir avec lui vers le froid** (× 2)

- *Récit* : Il file vers les hauts de la ville, là où la cendre tombe comme de la neige. À chaque foulée, il refroidit. À chaque foulée, il rit.
- *Récit* : En haut, il y a du vent. Sa laine passe du blanc au rouge, puis à l’or. Il pose la tête sur ton épaule. Ton manteau fume un peu.

**4. Choisir où il dormira**

- **Brune** : Je l’appelle Braisille. Il te suit partout, on ne le changera pas. Reste à savoir où il dort, et ce qu’il brûle.
- ➤ **À la forge, entre deux voyages**
  - **Brune** : Un feu qui ne rend personne malade, et qui vient quand on l’appelle. J’en connais un que ça va faire pleurer. Il s’appelle Grièche.
- ➤ **À la belle étoile, près de toi**
  - **Brune** : Alors emporte un seau. Pas pour lui. Pour tout le reste.

### À qui me remplacera

Le Greffe a rendu à l’Ordre de la Foudre une lettre de huit cents ans, jamais ouverte. Sur l’enveloppe, de la main de la fondatrice : « À qui me remplacera. »

- **Donnée par** : Ondrée, Refuge des Nervures, dès la semaine 32
- **Réservée** : Kwang
- **Conditions** : niveau 16, quête précédente : Idem
- **Récompenses** : 44 or, Fil de Mémoire
- **Secours** : Changer de voie met la quête en pause sans la perdre.
- **En cas d’échec** : Aucun échec possible.

**1. Retrouver Ondrée et la lettre**

- **Ondrée** : Elle est de celle qui a planté l’Ancre. J’ai son portrait au-dessus de mon lit. Je n’ai pas osé l’ouvrir. Toi, ouvre.
- **Ondrée** *(après « Lui prendre sa plume »)* : Depuis qu’on lui a pris sa plume, le Greffier range. Il a trouvé ça derrière une étagère. Il s’excuse pour le retard.
- **Ondrée** *(après « Lui donner autre chose à recopier : les noms des oubliés »)* : En recopiant les noms, le Greffier est tombé sur le sien, à elle. Et sur ça, glissé dessous.
- **Ondrée** *(après « Protéger. » Et que ce soit enfin vrai. »)* : Au mur, on lit toujours « protéger ». On a commencé à le faire. Depuis, le mur a l’air moins haut.
- **Ondrée** *(après « Les deux mots, l’un sous l’autre »)* : Au mur, il y a les deux mots. Les élèves demandent pourquoi, tous les jours. Je n’ai plus de voix, et je n’ai jamais si bien enseigné.
- **Ondrée** *(après « Rien. Un mur nu, où chacun écrira le sien. »)* : Le mur est couvert. Quarante serments. L’un dit : « Je ferai de mon mieux, sauf le mardi. » C’est le plus honnête.

**2. Lire la lettre** (× 3)

- *Récit* : « Elle s’est arrêtée au-dessus de sa sœur. J’ai attendu quarante jours avec elle. J’avais deux mille personnes sur son dos, et plus de pain. »
- *Récit* : « J’ai planté la chaîne de mes mains. Elle m’a regardée faire. Elle ne s’est pas défendue. Elle aurait pu. »
- *Récit* : « Je n’ai pas su faire autrement. Toi qui me lis, si tu sais, retire-la. Si tu ne sais pas encore, ne mens pas. »

**3. Répondre à la fondatrice**

- **Ondrée** : Huit cents ans que l’Ordre défend ce qu’elle a fait. Et elle nous demandait de le défaire. Il reste de la place, en bas de la page.
- ➤ **« Relève prise. »**
  - **Ondrée** : C’est la formule, à la fin d’une garde. … Repos, madame. Je décroche votre portrait. Je le mets à la cuisine, avec nous.
- ➤ **« Nous aussi, nous aurions attendu quarante jours. »**
  - **Ondrée** : Pas de reproche, pas d’excuse. Quelqu’un qui a eu faim avec elle. Je crois que c’est tout ce qu’elle voulait.

### Deux voix dans le vent

À chaque tour, Cindre s’arrête devant Oréa, et les deux Titans se parlent. Alizée n’entend qu’une rumeur. Toi, tu entends deux voix. L’une souffre. L’autre cherche ses mots.

- **Donnée par** : Alizée, Cindre, dès la semaine 32
- **Réservée** : Yin
- **Conditions** : niveau 16, quête précédente : Idem
- **Récompenses** : 44 or, Fil de Mémoire
- **Secours** : Changer de voie met la quête en pause sans la perdre.
- **En cas d’échec** : Une chute ramène au pied de la cheminée, sans perte.

**1. Monter sur la plus haute cheminée avec Alizée** (Crépuscule)

- **Alizée** : De là, on entend les deux. J’ai soixante-seize ans, et j’ai grimpé pour ça. Ne me demande pas comment je redescends.
- **Alizée** *(après « Il rêve d’une colline où il s’est assis une fois. »)* : Tu leur avais parlé d’une colline. Elles la dansent encore. Hier soir, Cindre a regardé. Elle a arrêté de tousser, une minute.
- **Alizée** *(après « Il est fatigué, et content qu’on lui demande. »)* : « Fatigué, et content qu’on lui demande. » Celle-ci est fatiguée aussi. Mais personne ne lui demande rien.
- **Alizée** *(après « Ne rien dire, et leur apprendre à écouter »)* : Tu leur as appris à se taire pour entendre. Ce soir, elles sont vingt sur les toits, et pas une ne parle. Écoute.

**2. Écouter les deux Titans** (× 3, Nuit)

- *Récit* : Cindre ne crie pas. Elle compte. Un tour, encore un tour, encore un tour. Comme on monte un escalier avec un sac sur chaque épaule.
- *Récit* : Oréa répond sans mots. Avec une odeur : du pain, de la pluie, un quai le matin. Elle lui raconte sa ville.
- *Récit* : Puis un blanc, très long. Toutes les deux écoutent dans la même direction. Vers le bas. Vers la troisième.

**3. Danser entre les deux** (Nuit)

- *Récit* : Un pied sur Cindre, l’autre dans le vide, du côté d’Oréa. Tu ne traduis pas. Tu passes de l’une à l’autre ce qu’on te donne.

**4. Dire à la ville ce que tu as entendu**

- **Brune** : Toute la ville est aux fenêtres. On t’a vue danser. Alors ? Elle nous en veut ?
- ➤ **« Non. Elle est fatiguée de compter. »**
  - **Brune** : Fatiguée de compter. … Moi aussi. Je ne savais pas que c’était de famille.
- ➤ **« Non. On lui raconte une histoire pour qu’elle dorme. »**
  - **Brune** : Alors racontez-lui qu’ici on retient les cheminées à dix. Elle ne le sait peut-être pas.

### Le rideau d’Ysoline

Dans une maison de Cindre, un vieux plan sert de rideau. Tiberon l’a reconnu à l’odeur. C’est l’ordre de démolir le dernier pont entre deux Titans. Il porte la signature de ta famille.

- **Donnée par** : Tiberon Lasc, Cindre, dès la semaine 32
- **Réservée** : Voyageur
- **Conditions** : niveau 16, quête précédente : Idem
- **Récompenses** : 44 or, Fil de Mémoire
- **Secours** : Changer de voie met la quête en pause sans la perdre.
- **En cas d’échec** : Aucun échec possible.

**1. Décrocher le rideau avec Tiberon**

- **Tiberon** : Tenez le bas. Ne respirez pas dessus. La dame de la maison nous le prête, à condition qu’on lui recouse un ourlet.
- **Tiberon** *(après « Elle ne l’a pas coupé. »)* : Vous aviez écrit : « Elle ne l’a pas coupé. » C’était de l’audace. Voici peut-être une preuve.
- **Tiberon** *(après « Où es-tu allée, ensuite ? »)* : Vous lui aviez demandé où elle était allée. Je crois qu’elle vous répond. Avec un rideau. J’aime beaucoup cette femme.
- **Tiberon** *(après « Rien. Aller d’abord voir le pont. »)* : Vous aviez laissé la page blanche, pour aller voir d’abord. Réjouissez-vous : nous avons une adresse.

**2. Lire le plan à la lumière de la fenêtre** (× 3)

- *Récit* : De face, l’ordre de démolir. À contre-jour, un autre dessin apparaît : comment faire croire qu’un pont est tombé.
- *Récit* : Des poutres peintes couleur brouillard. Deux sacs de farine, pour la poussière. Et une note : « Faire crier Josué, il a du coffre. »
- *Récit* : Dans l’ourlet, une adresse : « Entre Oréa et Ostrelle, là où le brouillard ne se lève pas. J’y serai. » Datée du lendemain.

**3. Interroger la maîtresse de maison**

- *Récit* : « Une voyageuse l’a donné à mon aïeule. Elle a dit : si quelqu’un de ma famille passe, qu’on lui montre la fenêtre. On attendait. »

**4. Décider quoi faire du plan**

- **Tiberon** : Il vaut une fortune, une réputation, et la moitié de mon mur. Je dis cela sans insister. J’insiste un peu.
- ➤ **En faire huit copies, une par cité**
  - **Tiberon** : Huit cités sauront qu’il reste un pont. Vos ancêtres se retournent. Ysoline, elle, doit enfin s’asseoir.
- ➤ **Le garder, jusqu’à ce qu’on ait vu le pont**
  - **Tiberon** : Encore un secret. … Mais avec une date de fin. C’est ce qui manquait à tous les autres, une date de fin.

### Quatre cent douze et une

Au dispensaire de Cindre, l’aide aux flacons n’oublie rien. Quand un malade lui demande de sourire, elle répond qu’elle a déjà refusé à sept ans, et qu’elle ne va pas commencer maintenant.

- **Donnée par** : Séla, Cindre, dès la semaine 33
- **Conditions** : niveau 16, quête précédente : La deuxième chambre, L’audience du quai, Zéro sac
- **Récompenses** : 44 or, Fil de Mémoire, Lanterne nommée
- **Secours** : Séla veille sur elle. La conversation peut attendre un autre soir.
- **En cas d’échec** : Aucun échec possible.

**1. Écouter Séla parler de son aide**

- **Séla** : Elle dit que les souvenirs se rangent comme des flacons. Elle ne dort pas. Elle a treize ans, et je l’ai entendue refuser un dessert.

**2. Regarder le coin où elle dort**

- *Récit* : Un lit au carré. Un caillou peint, pour tenir les livres. Au mur, un trait de crayon, tout seul, à la date de son arrivée.

**3. S’asseoir à côté d’elle**

- **Aldine** : Tu connais ma chambre. Ça se voit. Tu as regardé le caillou.
- **Aldine** : Je lui apportais son dîner. J’étais dans l’escalier quand il a serré le premier cran. Il a levé la tête, et il m’a demandé qui j’étais.
- **Aldine** : Gentiment. C’est ça, le pire. Il m’a donné son dessert. Et il a noté dans son registre : « Aucun effet. »

**4. Lui demander pourquoi elle est venue ici**

- **Aldine** : À Tessane, on te donne une chaise et on t’aime tout de suite. Je ne voulais pas qu’on m’aime tout de suite. Je voulais servir à quelque chose.
- **Aldine** : Les autres ont oublié d’où ils venaient. Pas moi. L’Ancre a dû se tromper. Je me rappelle tout le monde, et personne ne se rappelle moi.

**5. Décider avec elle**

- **Aldine** : J’ai refait son calcul. Quatre cent douze, contre une. À sa place, je crois que j’aurais serré aussi. Et je ne lui pardonne pas quand même.
- ➤ **« Viens le lui dire toi-même. »**
  - **Aldine** : Et s’il me donne encore son dessert ? … D’accord. Mais sur le quai, avec du monde. Et c’est moi qui parle en premier.
- ➤ **« Écris-lui, sans signer. »**
  - **Aldine** : Une lettre. Avec la faute qu’il me corrigeait toujours. S’il la corrige encore, je saurai.

**6. Attendre Orven au pied du phare** (Crépuscule)

- *Récit* *(après « Viens le lui dire toi-même. »)* : Elle marche droit sur lui. Il la regarde longtemps. « Vous avez l’air têtue », dit-il. « Tu disais toujours ça », répond-elle.
- *Récit* *(après « Écris-lui, sans signer. »)* : Il lit la lettre debout, sous la lanterne. Au milieu, il sort son crayon et corrige un accord, sans y penser. Puis il regarde son crayon.
- **Orven** *(après « Lui montrer le portrait »)* : Le portrait que vous m’aviez montré est sous ma lampe. J’ai racheté de l’encre, pour le deuxième encrier. Je ne savais pas pour qui.
- **Orven** *(après « Garder le portrait à l’abri, le temps de la retrouver »)* : Hier, Néria a posé un cadre sur mon bureau. « Objet trouvé », a-t-elle dit. Et elle est sortie en se mouchant.
- **Orven** *(après « Qu’il rende les clés. »)* : Parmi mes clés, il y en avait une toute petite. On me l’a rendue. Elle ouvre un journal d’enfant. Je ne l’ai pas lu. J’attends la permission.
- **Orven** *(après « Qu’il aille vivre à Lauze, sous l’ombre. »)* : À Lauze, on me demande si j’ai des enfants. Je réponds non, et j’ai mal aux mains. Tous les jours. Aux mains.
- **Orven** *(après « Qu’il reste, sous surveillance. Il connaît la chaîne. »)* : On me surveille nuit et jour. Personne ne m’a dit que je parlais à une porte fermée, tous les soirs, en passant.
- *Récit* : « Aldine », dit-il enfin, comme on pose le pied sur une marche qu’on croyait absente. En haut du phare, une lanterne s’allume.

## Exploration

### Sous la cendre, du vert

Sur une terrasse de Cindre que personne n’a balayée depuis trente ans, Draven a posé le pied et senti quelque chose de mou. Il a gratté. C’était vert.

- **Donnée par** : Draven, Cindre, dès la semaine 29
- **Conditions** : niveau 14, quête précédente : La ville qui tousse
- **Récompenses** : 38 or, Graine des Courants, Fibre de Nervure
- **Secours** : Draven a planté un piquet. On retrouve la terrasse à toute heure.
- **En cas d’échec** : Aucun échec possible. On avance à genoux, et tout va bien.

**1. Rejoindre Draven sur la terrasse**

- **Draven** : Pose ta main là. Doucement. Tu sens ? La cendre est chaude, et en dessous, ça pousse vers toi.

**2. Dégager la cendre à la main** (× 3)

- *Récit* : Un premier brin, plié en deux sous le poids. Il se redresse en une minute, comme quelqu’un qu’on réveille.
- *Récit* : Un rang. Puis un autre, bien droit. Cela n’a pas poussé tout seul. Quelqu’un sème.
- *Récit* : Une petite cuillère, plantée au bout du rang. Le manche est usé par trente ans de matins.

**3. Attendre la personne à la cuillère** (Aube)

- *Récit* : À l’aube, une vieille forgeronne arrive en pantoufles. Elle te voit. Elle met un doigt sur sa bouche, et te tend une graine.
- *Récit* : « Ils balaient tout, dit-elle. Ils croient que c’est sale. C’est la meilleure terre des huit cités. Il fallait juste la laisser tranquille. »

**4. Décider du sort du jardin**

- **Draven** : Si on le montre, toute la ville viendra. Avec des bottes. Si on se tait, elle continuera seule, avec sa cuillère. Alors ?
- ➤ **Offrir une cuillère à chaque enfant de la rue**
  - **Draven** : Quarante cuillères. Aucune botte. … Elle fait semblant d’être furieuse. Elle leur a déjà donné des rangs.
- ➤ **Revenir semer avec elle, sans rien dire**
  - **Draven** : Elle a compté tes graines, et elle a hoché la tête. Je crois que tu viens d’avoir un emploi.
