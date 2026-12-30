# La boutique d'AELYRA : des apparences, rien d'autre

Une partie payante et facultative : soixante-six apparences que l'on ne trouve pas en jeu. Elle existe comme modèle de serveur en Python, testé. **Elle est fermée : aucune pièce n'est en vente, aucun prestataire de paiement n'est relié, rien n'est branché dans Unreal et rien n'est sauvegardé.** L'état vit en mémoire.

Rien de ce qu'elle vend ne rend plus fort, rien de ce qu'elle vend ne se gagne en jeu, et rien de ce qui se gagne en jeu ne s'y achète. Une pièce achetée peut seulement [se revendre à un autre joueur](#la-revente-entre-joueurs) contre de l'or du jeu, et cet or paie tout ce que l'or paie, équipement compris. C'est le choix du propriétaire du projet, le 30 décembre 2026. Il s'écarte de la ligne du GDD qui refuse l'achat de puissance contre de l'argent réel ; des limites le tiennent, et le GDD n'est pas modifié ici.

Sommaire : [gamme](#la-gamme), [prix](#les-prix), [règles pour les joueurs](#pour-les-joueurs), [revente](#la-revente-entre-joueurs), [commandes](#commandes-du-client), [serveur](#faits-du-serveur), [protections](#protections), [loi](#ce-que-demande-la-loi), [droits](#droits-sur-les-modèles), [ce qui manque](#ce-qui-manque).

## Première collection

Aucune pièce n'est terminée : les soixante-six sont encore à l'état `brief`. Les six épées viennent d'abord, une par atelier. L'atelier 3D (`tools/ateliers/`) écrit leurs formes et leurs matières en code ; la première, Tranchefile, y est en cours. Leurs images, leurs fichiers et leurs mesures seront listés ici une fois chaque épée relue de près.

## La gamme

Six ateliers de dix pièces, plus une [pièce de passage](#les-pièces-de-passage) chacun. Un atelier est un métier, un lieu et une seule façon de faire. Chacun couvre les cinq classes d'armes.

| | Les Relieurs | Les Vanniers de la Vasière | Le Four Bas | L'Herbier de Résine | Les Arpenteurs du Large | Les Cerfs-volistes |
|---|---|---|---|---|---|---|
| Lieu | Hauteurs d'Oréa | Grève des Mues | Dessous d'Oréa | Sentiers d'Ambre | Observatoire d'Oréa | Vesperine |
| Métier | reliure et papier marbré | osier, cordages et verre soufflé | grès et émaux flammés | plantes pressées et résine | instruments de mesure en laiton | bambou, soie peinte et laque |
| Épée | Tranchefile | Garde-Nasse | Première Fournée | Été Pressé | Demi-Brasse | Lucane |
| Hache | Taille-Douce | Casse-Brin | Grand Tesson | Sève Arrêtée | Coup de Sonde | Dynaste |
| Bâton | Grand Marque-Page | Trois Flotteurs | Long-Col | Le Tuteur | Grand Jalon | Grande Sauterelle |
| Cloche | Le Fermoir | Grelot d'Osier | Cloche à Cuire | Campanule | Cloche de Brume | Le Bourdon |
| Arc | Nerfs Tendus | Brin-Vert | Grande Anse | La Vrille | Arc de Méridien | La Demoiselle |
| Tenue | Plein-Cuir | Pêche à Pied | Tablier de Cuisson | Hors Saison | Cent Lieues | Vol d'Essai |
| Monture | Reliure de Voyage | Bât d'Osier | Carreaux de Poêle | Prairie Portée | Chaîne d'Arpentage | Traîne de Papillotes |
| Maison | Fauteuil In-Folio · Table à Rogner | Hamac de Senne · Panier Percé | Poêle de Faïence · Service Dépareillé | Table des Quatre Saisons · Rideau de Fougères | Lunette de Balcon · Globe Provisoire | Plafond de Cerfs-Volants · Paravent |
| Effet | Page Tournée | Ronds dans l'Eau | Retour de Flamme | Herbes Folles | À Vue de Nez | Bon Vent |
| De passage | L'Almanach (maison) | Laisse de Mer (monture) | Petit Feu (cloche) | Perce-Neige (bâton) | Midi Vrai (hache) | Éphémère (tenue) |

L'aspect de chaque pièce, son petit défaut voulu, la palette, les matières et les idées déjà écartées sont dans `design/data/paid_shop.json`.

### Les pièces de passage

Elles se vendent une seule fois, entre deux dates, et ne reviennent jamais à la boutique. Qui en a une la garde, ou la revend à un joueur qui l'a manquée.

- **Vingt-huit jours de vente au moins.** Chacun a le temps d'y réfléchir et de recevoir sa paie du mois.
- **Une phrase, pas un compte à rebours.** « En vente jusqu'au 14 février 2027 inclus. Cette pièce ne reviendra pas à la boutique. » Elle s'affiche à côté du prix, et nulle part ailleurs.
- **Des dates tenues.** Une fois la vente commencée, elles ne bougent plus : ni prolongée, ni avancée, ni rééditée, même si la boutique ferme entre-temps. Le serveur refuse une gamme qui les change.
- **Le dernier jour est entier pour tout le monde.** La vente s'arrête quand il est fini partout sur Terre.
- **Le prix de sa sorte**, comme les autres. Elle se vend seule et ne compte pas dans le prix d'un atelier entier.

Leurs dates sont vides aujourd'hui. Elles se fixent quand la boutique ouvre.

### Cinq signes qui ne s'achètent pas

En croisant quelqu'un, on doit savoir ce qu'il a fait et ce qu'il a acheté. Ces signes sont gardés pour ce qui se gagne :

| Signe | Ce qu'il dit |
|---|---|
| Des plaques de mue portées sur le corps | le niveau |
| Un fil lumineux dans les coutures ou autour de l'arme | les exploits |
| Une cordelette à nœuds à la ceinture | l'ancienneté |
| Un bouton dépareillé en trop | la première année |
| Un titre sous le nom | les titres gagnés |

Le contrôle lit les noms et les descriptions, pas les modèles 3D. Une personne vérifie donc ces cinq signes sur chaque modèle.

### Les étapes d'une pièce

| État | Ce qui est fait |
|---|---|
| `brief` | Le nom, l'aspect et le détail sont écrits. C'est l'état des idées |
| `concept_review` | Le dessin est relu : originalité, marque de l'atelier, signes réservés |
| `mesh_draft` | Un premier modèle existe. La clé `source` dit de quel fichier du dépôt il vient, et `rights_review` où en est la relecture de ses droits. Sans elles, le contrôle échoue |
| `tech_review` | Budget du [pipeline 3D](ASSET_PIPELINE.md), textures et prise en main. Une arme garde la longueur et la silhouette de sa classe |
| `game_test` | Essayée en jeu : un adversaire reconnaît l'arme au premier regard, et rien ne gêne la vue |
| `approved` | Droits relus (`rights_review` à `done`). Vendable le jour où la boutique ouvre |

## Les prix

Ce sont des propositions. L'accord du propriétaire du projet est la première condition d'ouverture.

| Sorte | Prix, TVA comprise | Reste, environ | Ce que la pièce ne fait pas |
|---|---|---|---|
| Apparence d'arme | 4 € | 3,02 € | Portée, vitesse, dégâts et sons ne bougent pas |
| Tenue | 9 € | 7,12 € | Aucune protection. Le visage, les mains et la ceinture restent visibles |
| Habillage de monture | 8 € | 6,30 € | Ni monture, ni vitesse, ni place dans les coffres |
| Objet de maison | 3 € | 2,21 € | Ne range rien, ne produit rien |
| Effet | 3 € | 2,21 € | Ne se joue jamais pendant un combat |
| Atelier entier | 39 € au lieu de 46 € | 31,67 € | Seules les pièces qui manquent sont comptées |

« Reste » retire une TVA de 20 % et les frais d'une carte européenne ordinaire. Il ne compte ni les remboursements, ni les contestations, ni la part d'une plateforme.

**Pourquoi ces prix**

- **Une tenue à 9 €, pour tous les personnages du compte.** Final Fantasy XIV vend une tenue 13,50 €, à repayer pour chaque personnage, et c'est ce que ses joueurs lui reprochent.
- **Un prix par sorte, jamais par pièce.** Aucune n'est « plus rare » qu'une autre. Le fichier n'a même pas de place pour un prix à part.
- **Rien sous 3 €.** Stripe prend 1,5 % et 0,25 € par paiement avec une carte européenne ordinaire. Sur une pièce à 1 €, plus du quart du prix partirait en frais.
- **Des euros entiers.** Ni 3,99 €, ni monnaie de boutique qui cacherait le vrai prix.
- **Un atelier entier coûte 15 % de moins**, arrondi à l'euro inférieur, sur les seules pièces que le joueur n'a pas.

**À savoir avant de décider.** À la pièce, World of Warcraft est bien moins cher : 30 € pour quatre tenues complètes et vingt-deux armes. Une petite équipe ne peut pas suivre cette quantité. Ses joueurs lui reprochent autre chose : des pièces que seul l'argent donne. C'est aussi le principe de notre boutique. D'où l'origine toujours affichée, et les signes réservés à ce qui se gagne.

Sources, lues le 30 décembre 2026 : [World of Warcraft](https://mein-mmo.de/en/wow-sells-100-new-transmog-items-for-30-e-and-the-community-reacts-exactly-as-expected,1526313), [Final Fantasy XIV](https://mein-mmo.de/en/players-are-complaining-about-an-expensive-new-outfit-in-final-fantasy-xiv-while-it-can-be-easily-recreated-for-free,1425916), [Stripe](https://stripe.com/fr/payments/pricing).

## Pour les joueurs

| Sujet | Règle |
|---|---|
| Dépenses | Fermées tant que tu n'as pas choisi ton plafond du mois : 10, 20, 50 ou 100 €. Le baisser agit tout de suite. Le relever attend trois jours |
| Moins de 18 ans, ou âge inconnu | Un parent doit donner son accord. 30 € par mois au plus. Le parent peut fixer moins, ou tout fermer |
| Acheter | En euros, au même prix pour tout le monde. Une pièce s'achète une fois et sert à tous tes personnages |
| Changer d'avis | Quatorze jours, plus cinq de marge, même après avoir porté la pièce. Deux gestes suffisent. L'apparence part aussitôt, l'argent revient sous quatorze jours |
| Racheter une pièce rendue | Possible, en renonçant clairement au délai. Cet achat-là est définitif |
| Porter | Hors combat. Une apparence par classe d'arme, une tenue, un habillage de monture, un effet par moment |
| Voir les autres | L'origine est toujours dite : « Vient de la boutique ». Une option montre tout le monde en apparence de base, effets compris |
| Effets | Qui se bat n'en montre pas et n'en voit pas |
| Perdre | Jamais. Une pièce achetée est liée au compte : elle ne tombe pas à la mort et ne se prend pas dans une zone dangereuse. Si l'arme tombe, l'apparence reste et revient sur la prochaine |
| Revendre | À un autre joueur, contre de l'or du jeu. Ni échange, ni don, ni argent réel |
| Pièce retirée de la vente | Elle reste à ceux qui l'ont |

Ce qui n'existe pas, et que le contrôle refuse : monnaie de boutique, or changé en argent, tirage au sort, compte à rebours, stock limité, promotion, relance, pastille « nouveau ».

## La revente entre joueurs

C'est la seule façon qu'une pièce achetée change de mains, et seul son propriétaire peut le décider. L'or reçu est de l'or ordinaire. Il ne redevient jamais de l'argent.

| Règle | Valeur | Raison |
|---|---|---|
| Avant de revendre | 30 jours, que la pièce vienne de la boutique ou d'un joueur | Le délai pour changer d'avis est passé, et acheter pour revendre aussitôt ne sert à rien |
| Vendre | Un adulte, au niveau 8 ou plus, son compte au Comptoir ouvert | L'argent d'un mineur ne devient jamais de l'or |
| Acheter | Tout le monde dès le niveau 8, avec l'or du Comptoir | Les niveaux et la limite d'envoi sont ceux de la banque du jeu |
| Ventes | 4 sur 30 jours | Une garde-robe se vide lentement |
| Or reçu | 2 000 or sur 30 jours. Une pièce plus chère se vend seule | C'est ce qui borne le pouvoir de l'argent |
| Achats | 8 sur 30 jours | Personne ne vide le marché |
| Premiers prix | Arme : de 90 à 1 500 or. Tenue ou monture : de 200 à 3 000 or. Maison ou effet : de 60 à 900 or | Tant qu'une pièce s'est trop peu vendue |
| Prix habituel | Du tiers au triple du prix du milieu, dès 8 ventes conclues en 30 jours. Les 20 dernières comptent | Un prix absurde ne passe pas |
| Frais | 10 %, détruits | Aucun or n'est créé, et un peu disparaît |
| Protection | 7 jours pendant lesquels tout peut être annulé | Un compte volé se rattrape |

**Ce que cela pèse.** Un joueur gagne environ 300 or par semaine dans notre année simulée, avec des joueurs artificiels. 2 000 or valent donc près de sept semaines de jeu. Quatre armes, soit 16 €, peuvent suffire pour les atteindre. C'est toute l'avance que l'argent peut donner en un mois, et un seul nombre la règle : `gold_max`.

**Une vente, dans l'ordre.**

1. Le vendeur choisit une pièce et un prix. L'écran lui montre ce qu'il recevra, frais retirés.
2. La pièce quitte sa garde-robe pour le marché. Il peut la reprendre tant que personne ne l'a achetée.
3. Un acheteur paie. Le jeu met son or de côté, et il porte la pièce tout de suite.
4. Sept jours plus tard, la pièce est à lui pour de bon, l'or arrive chez le vendeur et les frais sont détruits.

**Personne ne choisit son vendeur.** L'acheteur voit une ligne par pièce et reçoit l'offre la moins chère, puis la plus ancienne. Aucun des deux n'apprend qui est l'autre. Donner de l'or à quelqu'un en passant par une vente demande donc que personne d'autre ne vende moins cher.

**« Ce n'était pas moi. »** Ce geste annule d'un coup les mises en vente, les ventes et les achats encore réversibles. Les pièces et l'or reviennent. La revente du compte se ferme alors 30 jours, et deux fois plus longtemps à chaque nouvel appel : c'est un secours, pas une façon d'emprunter une pièce.

**Un achat remboursé ou contesté.** Tant que la vente est réversible, la pièce est rappelée et l'acheteur retrouve son or. Ensuite elle reste à l'acheteur, qui l'a payée de bonne foi. Le remboursement attend alors une personne, qui lit combien d'or la pièce a rapporté. Si le paiement est contesté auprès de la banque, le vendeur ne peut plus rien vendre et l'or de ses ventes récentes attend lui aussi.

**L'histoire d'un exemplaire.** Tout le monde voit sa date de première vente et le nombre de ses propriétaires, sans aucun nom. L'équipe peut relire la suite des comptes dans le journal.

**Pourquoi pas le marché ordinaire.** Il ne connaît que des objets que l'on porte, que l'on perd à la mort et que l'on pille. Une pièce achetée n'en est pas un. Elle a son propre carnet d'offres, avec la même banque et le même grand livre.

**Ce que ces règles n'empêchent pas.** Une pièce de passage peut valoir plus cher chaque mois, puisque la fourchette suit le prix habituel : c'est voulu. Quelqu'un qui tient la moitié des ventes d'une pièce peut en déplacer le prix ; un compte n'en vend qu'une par mois, il faudrait donc beaucoup de comptes. Et aucun de ces nombres n'a été essayé avec de vrais joueurs.

## Commandes du client

Toutes passent par `Store.do(clé, compte, commande, …)`. Une demande refusée ne change rien et rend une phrase à montrer telle quelle. Le client n'envoie que des identifiants et les textes qu'il a montrés. **Il n'envoie jamais un prix à la boutique**, et le serveur refuse une demande qui en contiendrait un. Entre joueurs, il renvoie le prix en or qu'il a montré : si ce n'est plus le bon, rien ne se passe.

**La clé** s'écrit `jour:suite`, par exemple `20819:7f3a`. Le jour est `heure universelle en secondes // 86400`. Pour renvoyer une demande restée sans réponse, le client garde la même clé : il reçoit le même résultat. Les cinq lectures (`shop.browse`, `shop.owned`, `shop.receipt`, `resale.browse`, `resale.mine`) n'en ont pas besoin.

Les heures rendues sont universelles, par exemple `2027-01-21T00:00:00Z` : l'écran les convertit. Le dernier jour pour changer d'avis est aussi écrit en toutes lettres, et vrai dans tous les fuseaux horaires. Le mois du plafond change lui aussi à minuit, heure universelle.

| Commande | Arguments | Rend | Refus à prévoir à l'écran |
|---|---|---|---|
| `shop.browse` | aucun | pièces (classe, prix écrit, `owned`, `pending`, `worn`, et pour une pièce de passage la phrase `passing`), ensembles, plafonds à choisir, budget du mois, ou une phrase si la boutique est fermée | aucun |
| `shop.cap` | cents, parmi les plafonds proposés, ou 0 | budget, hausse en attente | Choisis un des plafonds proposés · La boutique demande l'accord d'un parent |
| `shop.quote` | pièce ou ensemble | lignes, total écrit, phrases à montrer (`legal`), vendeur, conditions, délai de rétractation, texte du bouton, accords à demander | Choisis d'abord combien tu veux dépenser au plus chaque mois · Tu as déjà cette pièce, ou ta commande est en cours · Cette pièce n'est pas en vente · Il te manque trop peu de pièces de cet atelier |
| `shop.order` | devis, texte du bouton, version des conditions, accords s'ils sont demandés | commande, somme, heure limite | Ce devis a expiré · Les conditions de vente ont changé · Trop de commandes aujourd'hui · Les achats de ce compte sont suspendus |
| `shop.owned` | aucun | apparences, commandes (prix écrit, état, phrase d'état, pièces revendues dans `resold`), bouton de rétractation et dernier jour écrit | aucun |
| `shop.receipt` | commande | reçu complet | Commande inconnue |
| `shop.withdraw` | commande | ce qui part, ce qui est rendu | Le délai pour changer d'avis est passé · Cette commande est déjà close · Une pièce de cette commande est en vente, ou déjà revendue |
| `shop.confirm` | commande | accusé de réception daté | Tu as demandé cette pièce tout de suite, en renonçant à changer d'avis |
| `shop.wear` | pièce | apparences portées | Pas pendant un combat · Cette pièce n'est pas à toi · Cette apparence va à une autre arme que la tienne · Cet objet se pose dans la maison, il ne se porte pas |
| `shop.remove` | pièce | apparences portées | Tu ne portes pas cette pièce |
| `shop.base_looks` | vrai ou faux | le choix enregistré | aucun |
| `resale.browse` | aucun | une offre par pièce : prix écrit, nombre d'offres (`count`), prix habituel (`usual`), date de première vente (`made`), nombre de propriétaires (`hands`). Et l'or du Comptoir (`purse`), les achats qui restent (`left`), ce qui empêche d'acheter (`bar`) | aucun |
| `resale.mine` | aucun | ses pièces avec leur fourchette écrite (`range`) et ce qui empêche de les vendre (`bar`), ses ventes et ses achats avec leur phrase d'état, ses limites en une phrase, et si « Ce n'était pas moi » a quelque chose à annuler (`recover`) | aucun |
| `resale.sell` | pièce, prix en or, somme que l'écran a promise au vendeur | la vente | Vendre est réservé aux adultes · Tu as déjà … sur … jours · Cette pièce se revend à partir du … · Cette pièce est déjà en vente · Pour cette pièce, le prix va de … à … · Avec tes autres ventes, cela ferait plus de … sur … jours · Les frais ont changé · Pas pendant un combat · La revente s'ouvre au niveau … · Ton compte au Comptoir est verrouillé |
| `resale.cancel` | vente | la vente, arrêtée | Cette vente est déjà conclue ou arrêtée |
| `resale.buy` | pièce, prix en or lu à l'écran | l'achat | Tu as déjà cette pièce, ou ta commande est en cours · Personne ne vend cette pièce · Le prix a changé · Il te manque … au Comptoir · Cet achat passe ta limite d'envoi · L'achat n'a pas abouti : rien n'a été payé |
| `resale.recover` | aucun | ce qui a été annulé, et le jour où la revente se rouvre | Aucune vente ni aucun achat récent à annuler |

**L'écran n'a rien à calculer.** Chaque somme arrive en centimes et déjà écrite, par exemple « 4 € TTC ». Un nom de pièce tient en 24 caractères, un texte en 84. L'image d'une pièce porte son identifiant : `shop_headband_sword.png`. Si le prix d'un devis n'est plus celui de la vitrine, c'est celui du devis qui compte : l'écran le montre et redemande un accord.

Un dépassement de plafond dit ce qu'il reste, par exemple « Il te reste 2 € sur le plafond de ce mois ». Quand la boutique est fermée, plafond, devis et commande répondent « La boutique est fermée. » Lire ses achats, se rétracter et porter ses pièces restent possibles. La revente se ferme avec elle ; une vente déjà faite va à son terme, et chacun peut encore reprendre ce qu'il a mis en vente.

**Un achat, dans l'ordre.** Choisir son plafond. Demander un devis, valable dix minutes. Montrer le récapitulatif, le vendeur, les conditions et le bouton « Commande avec obligation de paiement ». Commander. Payer chez le prestataire dans les trente minutes. L'apparence arrive quand le prestataire confirme, pas avant. Le reçu reste disponible dans « Mes achats ».

**Se rétracter, dans l'ordre.** « Mes achats » montre « Renoncer au contrat ici » tant que le délai court. L'écran suivant dit ce qui part et ce qui revient, avec le bouton « Confirmer la rétractation ». Ces deux textes sont ceux que la loi propose : l'interface ne les change pas. Un ensemble se rend en entier.

## Faits du serveur

| Appel | Quand |
|---|---|
| `clock(heure)` | À chaque battement. Il ferme les commandes qui n'ont pas été payées à temps, conclut les ventes entre joueurs dont le délai est passé, et redemande au jeu ce qu'une panne a interrompu |
| `facts(compte, adult, parent, parent_cap)` | À la connexion, et dès que le service des comptes apprend quelque chose. Un âge inconnu compte comme celui d'un mineur |
| `bill(commande)` | Pour ouvrir le paiement chez le prestataire. Le numéro de commande sert de clé : une commande, une seule transaction |
| `notify(heure, signature, corps)` | À chaque message du prestataire. Répondre « reçu » seulement après l'enregistrement |
| `refunds()` | Toutes les heures. Chaque ligne porte une clé (`key`) à donner au prestataire : redemandée, elle ne rembourse pas deux fois. Une ligne dont `review` est rempli attend une personne |
| `reconcile(relevé, début, fin)` | Une fois par jour, avec le relevé du prestataire |
| `to_review()`, `decide(rôle, décision, sujet, motif)` | L'équipe, avec `accept`, `cancel`, `write_off` ou `thaw`. `stuck` y montre les gestes que le jeu n'a pas pu faire. Une commande dont une pièce a été revendue le dit, avec l'or rapporté |
| `resale.history(exemplaire)` | L'équipe, pour relire la suite des propriétaires d'un exemplaire |
| `renew(catalogue)` | À chaque nouvelle version de la gamme |
| `head()` | Une fois par jour, pour copier la tête du journal hors de ce serveur |
| `forget()` | Une fois par jour |

**Paiement.** Le modèle attend neuf états, dont les noms viennent de Steam : `Init`, `Approved`, `Succeeded`, `Failed`, `PartialRefund`, `Refunded`, `Chargedback`, `RefundedSuspectedFraud`, `RefundedFriendlyFraud`. Un adaptateur, à écrire, traduira ceux du prestataire choisi.

### Ce que reçoit le serveur de jeu

`looks(compte)`, et rien d'autre : la liste des apparences possédées, par exemple `["shop_fair_wind", "shop_headband_sword"]`. Ni commande, ni prix, ni carte, ni âge. Il garde cette liste, la redemande à la connexion et la remplace à chaque changement : un achat, un remboursement, mais aussi une mise en vente ou un achat à un joueur. En retour il dit qui est en jeu, avec quelle classe, et s'il se bat : `wardrobe.enter(compte, personnage, classe, en_combat)`. Il montre ensuite ce que rendent `wardrobe.seen(compte qui regarde, personnage)` et `wardrobe.effect(compte qui regarde, personnage, moment)`.

Une boutique en panne n'empêche personne de jouer : la dernière liste reçue suffit.

**La caisse de la revente** (`tools/shop/till.py`) tourne du côté du jeu, à côté de la banque. La boutique ne lui demande que trois gestes : `take` met l'or d'un acheteur de côté, `pay` le verse au vendeur et détruit les frais, `back` le rend. Chaque demande porte une référence qui ne sert qu'une fois. Si le jeu ne répond pas, la demande reste notée et repart au battement suivant ; il répond la même chose et ne paie jamais deux fois. Sans caisse, rien ne se revend.

## Protections

- **Le prix vient du serveur.** Il le calcule au devis et le refait à la commande.
- **Aucune apparence sans commande payée.** Ce que quelqu'un possède se déduit de ses commandes et des ventes conclues. Chaque exemplaire porte le numéro de sa commande : il ne peut être ni copié, ni à deux endroits.
- **Tout ou rien.** Une demande réussit en entier ou ne laisse aucune trace, même si une erreur survient au milieu.
- **Une clé par demande.** Une demande rejouée rend le même résultat sans rien refaire. Trois cents demandes par compte et par jour au plus.
- **Messages signés.** Signature HMAC-SHA256 sur l'heure et le corps, comparée en temps constant, valable cinq minutes, comptée une seule fois. Deux clés peuvent se relayer pendant un changement.
- **Ni retard ni désordre.** Un état ne revient jamais en arrière. Un paiement qui arrive après la fermeture de la commande ne donne rien et se rembourse.
- **Un doute attend une personne.** Montant, monnaie ou commande inexacts : rien n'est donné, rien n'est rendu tout seul.
- **Relevé quotidien.** Il rattrape les messages perdus, puis montre les écarts. Aucun n'est corrigé en silence.
- **Un remboursement ne part qu'une fois**, et ne libère le plafond que lorsque le prestataire l'a confirmé.
- **Paiement contesté auprès de la banque.** Les apparences partent et les achats du compte attendent une décision.
- **Journal scellé.** Chaque ligne contient l'empreinte de la précédente. L'audit refait les comptes à partir du journal.
- **Deux livres séparés.** Les pièces sont dans la boutique, l'or dans le jeu. Aucun or n'est créé, il ne redevient jamais de l'argent, et il n'achète rien à la boutique. Entre joueurs, il passe par une seule porte, bornée.
- **Une revente se tente, elle ne se perd pas.** Décision et geste demandé au jeu sont écrits ensemble. Un essai coupe le programme à chacune des écritures d'une histoire complète, l'une après l'autre : tout finit pareil.
- **Peu de données.** Ni nom, ni carte, ni adresse, ni date de naissance. Une commande garde seulement qui pouvait décider, un adulte ou un parent. Celle d'un autre compte répond comme une commande qui n'existe pas.
- **Décisions signées.** Une personne de l'équipe agit sous un rôle, avec un motif, et le journal les garde.
- **Aucun secret dans le dépôt.** Clés et identité du vendeur sont données au démarrage. Une clé trop courte est refusée.

**Limites.** Le journal prouve une réécriture si sa tête est aussi gardée hors du serveur : quelqu'un qui tient toute la machine peut tout refaire. Le débit des demandes refusées reste à limiter par le serveur réseau. Rien ne remplace un audit de sécurité avant l'ouverture.

## Ce que demande la loi

**Ceci n'est pas un avis juridique.** Ces pages ont été lues le 30 décembre 2026. Légifrance ne s'ouvrait pas depuis notre poste : les articles de loi n'ont pas été relus à la source. Un professionnel doit relire les textes français, les boutons, les accords et les délais avant toute ouverture.

### En vigueur

| Obligation | Dans le modèle | Lu dans |
|---|---|---|
| Prix total, vendeur et conditions montrés avant de payer. Bouton « Commande avec obligation de paiement » | Le devis contient tout. Une commande venue d'un autre bouton est refusée | [Service-public, vente en ligne](https://entreprendre.service-public.gouv.fr/vosdroits/F23455?lang=fr) |
| Quatorze jours pour se rétracter, argent rendu sous quatorze jours | Compté depuis le jour où la pièce est donnée, avec cinq jours de marge | [Service-public, rétractation](https://www.service-public.gouv.fr/particuliers/vosdroits/F10485?lang=fr) |
| Contenu numérique : ce droit ne se perd que par un accord exprès, la reconnaissance de cette perte et une confirmation écrite | Jamais demandé au premier achat. Demandé en deux phrases pour racheter une pièce déjà rendue, et répété sur le reçu | [Accès immédiat au contenu numérique](https://donneespersonnelles.fr/contenu-numerique-acces-immediat) |
| Depuis le 19 juin 2026, se rétracter en ligne en deux gestes, avec un accusé de réception daté | Les deux boutons portent les mots que la loi propose. L'accusé porte la date, la commande et la somme | [UFC-Que Choisir](https://www.quechoisir.org/actualite-achats-en-ligne-les-sites-doivent-desormais-proposer-un-bouton-de-retractation-n177246/), [Hogan Lovells Cadwalader](https://hlc.com/fr/publications/transposition-under-french-law-of-the-eu-mandatory-withdrawal-button-for-online-sales), [fonctionnalité de rétractation](https://donneespersonnelles.fr/fonctionnalite-retractation-en-ligne) |
| Garantie légale de conformité du contenu numérique | Une personne peut annuler et rembourser à tout moment, sans limite de date | [Institut national de la consommation](https://www.inc-conso.fr/sites/default/files/pdf/iv-garantie-conformite-contenus-numeriques-services-numeriques_2.pdf) |
| L'achat inhabituel d'un mineur peut être annulé | Âge inconnu traité comme mineur, accord d'un parent, plafond bas, annulation complète possible | [Institut national de la consommation](https://www.inc-conso.fr/node/8177) |
| Accord d'un parent pour les données personnelles avant 15 ans | La boutique ne demande aucune donnée. L'accord vient du service des comptes, à construire | [CNIL](https://cnil.fr/fr/recommandation-4-rechercher-le-consentement-dun-parent-pour-les-mineurs-de-moins-de-15-ans) |
| Un médiateur de la consommation | Il fait partie de l'identité du vendeur, sans laquelle la boutique ne s'ouvre pas | [Ministère de l'Économie](https://www.economie.gouv.fr/mediation-conso), page que nous n'avons pas pu ouvrir |
| TVA du pays du joueur | Pas calculée : c'est une condition d'ouverture | [Guichet unique](https://www.impots.gouv.fr/professionnel/jutilise-le-guichet-unique-tva-ioss-oss) |
| Régime des jeux à objets monétisables, loi SREN : un hasard, une dépense, et des objets que l'on peut céder contre de l'argent | Hors champ à notre lecture : rien n'est tiré au sort, et une pièce ne se cède que contre de l'or du jeu, qui ne ressort jamais en argent. À faire confirmer, puisque la revente existe | [Bird & Bird](https://cm.twobirds.com/en/insights/2025/france/loi-sren-nouvelle-definition-et-nouveau-regime-pour-les-jeux-a-objets-numeriques-monetisables-jonum), [National Law Review](https://natlawreview.com/article/french-experimental-framework-games-monetisable-digital-objects-so-called-jonum) |
| Monnaies de jeu : principes européens du 21 mars 2025, qui guident les autorités sans être une loi | Aucune monnaie intermédiaire, tout est en euros | [Commission européenne](https://commission.europa.eu/document/8af13e88-6540-436c-b137-9853e7fe866a_en) |

**À faire valider.** Quatre choix sont les nôtres : exiger la renonciation au second achat d'une pièce rendue, l'appliquer à tout un ensemble qui contient cette pièce, demander qu'un ensemble se rende en entier, et laisser à son acheteur une pièce revendue dont l'achat d'origine est ensuite contesté. De plus, les pages lues sur le bouton de rétractation ne parlent pas des achats faits depuis un jeu : nous l'appliquons par prudence.

### En projet : ce ne sont pas encore des lois

| Projet | Ce qu'il prévoit | Dans le modèle |
|---|---|---|
| [Digital Fairness Act](https://eur-lex.europa.eu/legal-content/EN/TXT/?uri=CELEX%3A52026PC1100), proposition du 11 novembre 2026 | Un mineur a moins de 18 ans. Pas de « payer pour gagner » proposé aux mineurs. Hasard payant, monnaies payantes, rareté affichée et relances encadrés | Ni hasard, ni monnaie payante, ni relance. L'argent d'un mineur ne devient jamais de l'or, puisqu'il ne peut pas vendre ; celui d'un adulte le peut, dans les limites de la revente. Une pièce de passage dit sa date de fin en une phrase. Ces deux points sont à relire si le texte est adopté |
| [EU KIDS Act](https://eur-lex.europa.eu/legal-content/EN/TXT/PDF/?uri=CELEX%3A52026PC0681), proposition du 17 septembre 2026 | Jeux en ligne : ni récompense de présence, ni punition d'absence, réglages sûrs dès le départ | La boutique ne récompense, ne punit et ne relance personne. Les dépenses sont fermées au départ |

Ces textes peuvent encore changer. Les relire avant l'ouverture.

### Classement et plateformes

- **PEGI**, critères appliqués depuis le 1er juin 2026 : une offre limitée en temps ou en quantité mène au moins à 12, le hasard payant au moins à 16. Un critère regarde si les dépenses sont fermées par défaut. Les pièces de passage sont des offres limitées en temps : compter sur 12 au moins. La boutique n'a pas de hasard, et ses dépenses sont fermées au départ. Aucun classement n'a été demandé. [Note PEGI](https://better-internet-for-kids.europa.eu/sites/default/files/2026-06/PEGI%20briefing%2025-06.pdf)
- **Steam** : si le jeu y est vendu, les achats en jeu passent par le porte-monnaie Steam. Il n'envoie pas de message signé : le serveur l'interroge, et `reconcile` reçoit ses relevés. Un contenu fait avec une IA et vu par les joueurs se déclare sur la fiche. [Achats en jeu](https://partner.steamgames.com/doc/features/microtransactions), [mise en œuvre](https://partner.steamgames.com/doc/features/microtransactions/implementation), [déclaration IA](https://gamingonlinux.com/2026/01/valve-tweak-steam-ai-disclosure-form-for-developers-to-clarify-its-for-content-consumed-by-players)
- **Unreal Engine** : 5 % des revenus bruts au-delà d'un million de dollars, boutique comprise. Les ventes de l'Epic Games Store en sont dispensées. [Licence](https://www.unrealengine.com/license)

## Droits sur les modèles

- **On ne vend que nos propres pièces**, portées par les corps du projet. Jamais une apparence, un maillage ou une texture Paragon, même modifiés. Ni leur marque, ni leurs noms.
- La [licence Fab](https://www.fab.com/eula) permet de vendre un jeu qui contient ses éléments, pas de revendre un élément seul. Son offre personnelle s'arrête à 100 000 dollars de revenus sur douze mois.
- Chaque modèle dit d'où il vient (`source`). Une personne relit ses droits, et le contrôle refuse une pièce approuvée sans cette relecture.

## État à conserver

Description seulement : aucune sauvegarde n'est écrite, conformément à la décision du projet.

| Donnée | Clé unique | À garder |
|---|---|---|
| Commandes | commande | compte, pièces avec leur nom et leur prix du jour, somme, monnaie, heures, texte du bouton, version des conditions, accords, qui pouvait décider, plafond et dépenses à cet instant, état annoncé, reçu, rendu, dû, motif de clôture, alerte |
| Réglages du compte | compte | plafond, hausse demandée et son heure, achats suspendus, pièces déjà rendues, réouverture de la revente et nombre de secours demandés |
| Exemplaires qui ont changé de mains | commande et pièce | propriétaire, depuis quand, nombre de propriétaires |
| Ventes entre joueurs | vente | exemplaire, vendeur, personnage payé, prix, frais, heures, état, acheteur, personnage qui paie, motif d'arrêt |
| Gestes demandés au jeu | référence | geste, personnage, or. Jusqu'à sa réponse |
| Réponses de la caisse, du côté du jeu | référence | état, personnage qui paie, or qui attend. À garder : c'est ce qui empêche un second paiement |
| Dernières ventes conclues | pièce, vente | heure, prix. Une fenêtre de trente jours |
| Dates annoncées | pièce de passage | premier et dernier jour. Pour toujours |
| Âge et accord d'un parent | compte | à redemander au service des comptes, pas à copier |
| Devis | compte | un seul, dix minutes. Il peut se perdre |
| Messages du prestataire | message | contenu, heure. Soixante jours |
| Paiements sans commande connue | commande annoncée | dernier état, jusqu'à la décision d'une personne |
| Demandes faites | compte, clé | empreinte de la demande, résultat. Trois jours |
| Journal | numéro de ligne | heure, sorte, faits. Ajout seul |
| Empreintes | numéro de ligne | empreinte. La dernière est copiée ailleurs chaque jour |
| Conditions de vente et gammes passées | version | texte entier : un reçu doit pouvoir se relire des années après |
| Garde-robe | personnage, emplacement | pièce portée. Et, par compte, l'option des apparences de base |

Les apparences possédées, le marché affiché et les index par compte se recalculent. Les durées de conservation des commandes sont à fixer avec un professionnel.

**Ordre dans une transaction.** Lire la clé de demande ; verrouiller la ligne du compte, puis celle de la commande ; vérifier ; écrire commande, journal et résultat ensemble ; valider ; répondre seulement après. Un message du prestataire suit le même ordre : deux messages du même achat passent l'un après l'autre.

**Après un arrêt brutal.** Relancer `audit()`, comparer la tête du journal à la copie gardée ailleurs avec `follows()`, puis demander le relevé de la période avant de rouvrir les achats.

## Ce qui est vérifié

```
python -m tools.shop.check
python -m unittest discover -s tests/shop -t .
python -m tests.shop.broken_rules
```

- **Le contrôle** refuse une statistique, un prix à part, une clé inconnue, un mot de rang, de rareté, d'urgence, de hasard, de puissance ou de combat, un signe réservé, un nom déjà pris ou écarté, un nom qui se termine comme celui d'un habitant, et toute pièce citée ailleurs dans `design/` : butin, recette, quête ou marchand.
- **Les tests** comptent des essais écrits du point de vue d'un tricheur, et douze vies de 500 gestes tirés au sort avec messages perdus, doublés, en désordre ou falsifiés. L'audit est vide après chaque geste, et l'argent gardé par le faux prestataire est celui des pièces gardées.
- **Huit autres vies** sont reliées à une vraie partie, avec sa banque : ventes, vols de compte, achats contestés, jeu en panne au moment de payer. Après chaque geste, chaque exemplaire est à un seul endroit et l'or de chacun est exactement celui de ses achats et de ses ventes.
- **Les règles cassées** : le dernier programme retire chaque règle du code, une par une, et vérifie qu'un test s'en aperçoit.
- **Ce document** est relu par un test : noms, prix, commandes et refus sont ceux du code.
- Entre 5 000 et 7 500 achats par seconde sur un seul cœur, signature comprise, en mémoire. Une vraie base de données sera bien plus lente.

## Où changer chaque réglage

Tout est dans `design/data/paid_shop.json`. Hors de ces bornes, le fichier est refusé.

| Réglage | Clé | Bornes |
|---|---|---|
| Prix d'une sorte | `price_cents` | de 3 à 50 €, en euros entiers |
| Prix d'un atelier entier, en pour cent | `bundle_percent` | de 50 à 100 |
| Pièces manquantes pour avoir l'ensemble | `bundle_min_pieces` | de 2 à 10 |
| Plafonds proposés | `cap_choices_cents` | de 1 à 200 €, croissants ; le plus petit suffit pour la pièce la plus chère |
| Attente pour relever son plafond | `cap_raise_delay_h` | de 24 à 720 heures |
| Plafond d'un mineur | `minor_cap_max_cents` | de 1 à 50 €, et moins que le plus haut plafond proposé |
| Durée d'un devis | `quote_min` | de 5 à 60 minutes |
| Temps pour payer | `order_min` | de 10 à 120 minutes |
| Commandes par jour | `orders_per_day_max` | de 1 à 50 |
| Marge après les quatorze jours | `withdrawal_margin_days` | de 4 à 30 jours |
| Délai de remboursement | `refund_max_days` | de 1 à 14 jours |
| Version des conditions de vente | `terms_version` | à changer à chaque modification. Un brouillon interdit d'ouvrir |
| Durée de vente d'une pièce de passage, au moins | `passing_days_min` | de 28 à 365 jours |
| Revente : attente avant de revendre | `resale.hold_days` | de 20 à 180 jours, et plus que le délai pour rendre un achat |
| Revente : temps pour tout annuler | `resale.protect_days` | de 3 à 30 jours |
| Revente : fermeture après « Ce n'était pas moi » | `resale.block_days` | de 7 à 180 jours |
| Revente : frais détruits, en pour cent | `resale.fee_percent` | de 5 à 30 |
| Revente : ventes par période | `resale.sales_max` | de 1 à 10 |
| Revente : or reçu par période | `resale.gold_max` | de 500 à 50 000 or |
| Revente : achats par période | `resale.purchases_max` | de 1 à 30 |
| Revente : période | `resale.window_days` | de 20 à 180 jours, sans dépasser l'attente avant de revendre |
| Revente : ventes pour qu'un prix habituel existe | `resale.usual_sales_min` | de 5 à 50 |
| Revente : dernières ventes comptées | `resale.usual_sales_max` | de 10 à 200 |
| Revente : écart permis autour du prix habituel | `resale.spread` | de 2 à 10 |
| Revente : premiers prix de chaque sorte | `resale.first_prices_gold` | de 10 à 100 000 or |

**Ouvrir** demande tout à la fois : les onze conditions de `before_opening` remplies, `open` à vrai, `status` à `for_sale`, des conditions de vente qui ne sont plus un brouillon, une clé de paiement et l'identité d'un vendeur. Même ouverte, la boutique ne vend que les pièces `approved`.

## Ce qui manque

- **Le lieu de vente**, premier choix à faire : Steam impose son porte-monnaie, un site demande un prestataire. L'adaptateur dépend de cette réponse. Aucun compte marchand n'est créé.
- **L'envoi des reçus et des accusés** par courriel. Le modèle en écrit le contenu ; la loi demande un support que le joueur peut garder.
- **La TVA de chaque pays**, les conditions de vente, et tous les textes dans la langue du joueur.
- **Des comptes qui durent**, l'âge et l'accord d'un parent. Vendre à une partie d'essai n'aurait pas de sens.
- **Les écrans** et le branchement dans Unreal. Poser un objet acheté dans une maison demande un travail du côté des domaines.
- **Une contestation gagnée** : la banque rend l'argent au vendeur, mais le modèle ne sait pas rendre la pièce. Une personne doit régler le cas.
- **Un paiement dans une autre monnaie** est retenu, puis remboursé à la main.
- **L'or déjà versé** pour une pièce dont l'achat est contesté après coup ne se reprend pas tout seul. Le compte est suspendu et une personne décide.
- **Un essai de mort en zone dangereuse** avec une apparence achetée. La règle du butin perdu s'écrit dans une autre partie du projet ; ici, une pièce achetée n'est dans aucun sac, elle n'a donc rien à laisser tomber.
- **Des prix en or essayés avec de vrais joueurs.** Les premières bornes viennent d'une année simulée.
- **Une base de données** avec un index par échéance : l'horloge relit aujourd'hui toutes les commandes.
