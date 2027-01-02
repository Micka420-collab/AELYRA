# Pages, demandes et faits

Écrit par `python3 -m server.calls` depuis le code du grand livre : ne pas modifier à la main. Une ligne sans phrase dit tout dans son nom. Un argument facultatif s'omet, il ne se donne jamais vide.

## Ce qu'un joueur demande à lire

`ClientLink::ask(page, arguments)`. La réponse revient dans `Answer`.

| Page | Arguments | Ce qu'elle montre |
|---|---|---|
| `me` | rien | Bourse, sac et ce qui change au fil du jour |
| `bank` | rien | Compte, envois en route, coffres à soi, de sa guilde et partagés |
| `voice` | rien | Mes réglages de voix, qui je n'entends plus, et l'heure où ma propre voix revient si elle a été coupée |
| `coffer` | vid : texte |  |
| `market` | kind : texte ; page : entier, facultatif | Ventes d'un objet, ou d'une famille d'animaux (« family:nom »), de la moins chère à la plus chère |
| `market.mine` | rien |  |
| `port` | rien | Ce que vend le marchand de cette ville, à l'unité, et ce qu'il reprend du sac |
| `price` | item_id : texte ; qty : entier | Le prix exact d'une quantité : celui que l'écran montre et que la commande redonne |
| `barter` | rien |  |
| `swaps` | page : entier, facultatif ; item_id : texte, facultatif | Le tableau de troc, le plus récent d'abord ; avec un objet, ce qui le donne ou le cherche |
| `falls` | zone_id : texte | Ce que tomber dans cette zone coûterait, et les baluchons qui attendent déjà |
| `sky` | rien |  |
| `door` | dungeon_id : texte | Tout ce que montre l'entrée d'un donjon avant d'y entrer : annonce, exigences, danger pour ce groupe-ci, et la stèle |
| `guild` | rien |  |
| `hall` | gid : texte | Salle des victoires d'une guilde : elle est faite pour être visitée |
| `animals` | page : entier, facultatif | Animaux à soi et de sa guilde |
| `estates` | rien |  |
| `house` | eid : texte ; room : texte | Une pièce telle qu'elle est meublée |
| `town` | rien | Chantier du mois, port de la fête et votes : les mêmes pour tout le monde, sans montant par personne |
| `trail` | uid : texte ; page : entier, facultatif | Une piste et son tirage, avec la liste de ceux qui l'ont finie : de quoi refaire le tirage chez soi |
| `trades` | rien | Son enseigne, l'ouvrage en cours, et ce que ses mains peuvent encore faire aujourd'hui |
| `sign` | other : personne | L'enseigne de quelqu'un : elle est faite pour être lue |
| `signs` | rien | Les enseignes pendues au comptoir de cette ville |
| `work` | recipe_id : texte | Avant de commencer un ouvrage soigné : ce qu'il demande, et le nombre de gestes qu'on aura ici |
| `forge` | item_id : texte | La trempe suivante de cette pièce, avec tout ce qu'elle demande, et ce qu'on tirerait à la démonter |
| `stalls` | rien | Trocs et demandes du jour, au comptoir de cette ville et de celle qu'elle croise |
| `lost` | rien | Procédés perdus : ce que l'on a trouvé, ses derniers essais, et ce que les maîtres pourront enseigner |
| `orders` | trade : texte ou rien, facultatif ; page : entier, facultatif | Les commandes des autres, toutes ou celles d'un métier |
| `orders.mine` | rien | Ses propres commandes, et ce qui attend déjà au comptoir |
| `growth` | rien | Où en est cette personne : points, plaques, exploits, titres |
| `wardrobe` | rien |  |
| `person` | other : personne | Ce que tout le monde voit de quelqu'un, et que les zones montrent déjà |
| `moments` | played : entier, facultatif ; played : entier, facultatif ; played : entier, facultatif | Petites scènes à jouer au prochain endroit calme |
| `front` | eid : texte | Ce qu'un passant voit d'une façade |
| `home` | eid : texte | Une maison telle que la voit qui a le droit d'y entrer |
| `keepsakes` | rien | Tout ce que cette personne peut exposer |
| `purse` | rien | Diamants gagnés, achetés, et ceux qui sèchent encore |
| `showcase` | rien |  |
| `words` | rien | Paroles tenues et à tenir |
| `oath` | dungeon_id : texte | Devant un donjon : ce que ce groupe-ci peut promettre |
| `watching` | rien | Pendant l'expédition : chaque partie de la parole, tenue jusqu'ici ou rompue |
| `heroes` | rien |  |
| `hero.name` | text : texte libre |  |

## Ce qu'un joueur demande à faire

`ClientLink::act(demande, arguments)`. La réponse revient dans `Done`, une seule fois. Une demande marquée « par le serveur de zone » se refuse à un joueur : le serveur de zone la transmet par le fait `do`, après avoir vérifié la distance.

| Demande | Arguments | Ce qu'elle fait |
|---|---|---|
| `hero.create` | text : texte libre ; school : texte libre ; voie : texte libre ; look : texte libre |  |
| `hero.delete` | who : texte libre ; text : texte libre |  |
| `animal.tame` | family_id : texte ; lure : texte | Une tentative d'apprivoisement |
| `animal.name` | aid : texte ; name : texte |  |
| `animal.care` | aid : texte |  |
| `animal.feed` | aid : texte ; item_id : texte |  |
| `animal.collect` | aid : texte | Récolte sans blesser : laine, plumes, plaques tombées |
| `animal.move` | aid : texte ; pid : texte ou rien | Déplace un animal vers un enclos, ou vers l'écurie si `pid` est None |
| `animal.evolve` | aid : texte ; branch : texte | La Mue : premier palier au choix, second dans la même voie |
| `animal.revert` | aid : texte |  |
| `animal.equip` | aid : texte ; item_id : texte |  |
| `animal.unequip` | aid : texte ; slot : texte |  |
| `animal.breed` | mother_id : texte ; father_id : texte ; pollen : vrai ou faux, facultatif ; stud_price : entier ou rien, facultatif | Accouple deux animaux du même enclos, ou paie la saillie d'un mâle proposé |
| `animal.birth` | mother_id : texte | Accueille les petits |
| `animal.stud` | aid : texte ; price : entier ou rien | Propose un mâle aux éleveurs du serveur, ou le retire si `price` est None |
| `animal.release` | aid : texte | Rend l'animal à la nature |
| `pen.object` | pid : texte ; item_id : texte |  |
| `estate.buy` | plot_id : texte ; seen : entier ou rien, facultatif |  |
| `estate.upgrade` | eid : texte ; seen : entier ou rien, facultatif | Agrandit sur place : meubles, animaux et victoires restent là |
| `estate.room` | eid : texte ; room_id : texte |  |
| `estate.sell` | eid : texte | Rend le terrain contre une part du prix |
| `estate.style` | eid : texte ; room_id : texte ; part : texte ; style_id : texte |  |
| `estate.furnish` | eid : texte ; room_id : texte ; layout : liste | Remplace tout l'aménagement d'une pièce |
| `estate.access` | eid : texte ; access : texte |  |
| `estate.friend` | eid : texte ; who : texte ; on : vrai ou faux |  |
| `home.show` | eid : texte ; room_id : texte ; rows : liste | Remplace tout ce qu'une pièce expose, ligne par ligne : [place, rang, preuve] |
| `home.name` | eid : texte ; name : texte ou rien | Nom de la maison, ou None pour l'effacer |
| `home.sign` | eid : texte ; sign : texte | Livre d'or : un signe par personne, choisi dans une liste |
| `home.erase` | eid : texte ; who : texte | Retire tout ce qui nomme quelqu'un : signature, encoches, lignes du journal et souvenirs prêtés |
| `home.notch` | eid : texte | Grave son niveau dans le montant de la porte |
| `guild.create` | name : texte |  |
| `guild.invite` | who : texte |  |
| `guild.accept` | gid : texte |  |
| `guild.leave` | rien |  |
| `guild.kick` | who : texte |  |
| `guild.promote` | who : texte ; rank_id : texte |  |
| `guild.disband` | rien | Le dernier membre dissout la guilde et reprend ce qui reste au coffre |
| `guild.deposit_gold` | gold : entier |  |
| `guild.deposit_item` | item_id : texte ; qty : entier |  |
| `guild.withdraw` | gold : entier |  |
| `guild.take` | item_id : texte ; qty : entier | Sort un objet du coffre de guilde : réservé à ceux qui bâtissent |
| `guild.exhibit` | bosses : liste | Choisit les victoires exposées, dans l'ordre des socles du quartier général |
| `guild.ask` | gold : entier | Demande un gros retrait |
| `guild.sign` | rid : texte ; gold : entier | Approuve la demande de quelqu'un d'autre, au montant lu à l'écran |
| `guild.refuse` | rid : texte |  |
| `bank.deposit` | gold : entier |  |
| `bank.withdraw` | gold : entier |  |
| `bank.guard` | on : vrai ou faux | Verrou de compte : immédiat à la pose, un jour d'attente à l'ouverture |
| `bank.send` | target : texte ; gold : entier ; fee : entier ; motive : texte | Envoie de l'or d'un compte à un autre |
| `bank.cancel` | sid : texte | Reprend un envoi pas encore arrivé, frais compris |
| `coffer.open` | owner : texte ; name : texte ; seen : entier ou rien, facultatif | Ouvre un coffre, pour soi (« me ») ou pour sa guilde (« guild ») |
| `coffer.put` | vid : texte ; item_id : texte ; qty : entier |  |
| `coffer.take` | vid : texte ; item_id : texte ; qty : entier |  |
| `coffer.share` | vid : texte ; who : texte ; right : texte ou rien | Donne ou retire un droit : à une personne pour son coffre, à un rang pour celui de la guilde |
| `coffer.grow` | vid : texte ; seen : entier ou rien, facultatif |  |
| `coffer.close` | vid : texte |  |
| `truce.damage` | scope : texte ; on : vrai ou faux | Autorise (True) ou refuse (False) les dégâts avec son équipe ou sa guilde |
| `meal.eat` | item_id : texte | **Par le serveur de zone.** Mange |
| `belt.pick` | slot : texte ; item_id : texte ou rien | Choisit la fiole ou le remède du prochain combat |
| `belt.use` | item_id : texte | **Par le serveur de zone.** Boit une garde ou un objet de route |
| `belt.arrive` | rien | **Par le serveur de zone.** Finit le retour |
| `market.sell_item` | item_id : texte ; qty : entier ; price : entier |  |
| `market.sell_animal` | aid : texte ; price : entier | Met un animal en vente |
| `market.cancel` | lid : texte |  |
| `market.buy` | lid : texte ; price : entier ; courier : entier, facultatif | Achète au prix que le joueur a vu, coursier compris ; s'il a changé, rien ne se passe |
| `market.buyback` | item_id : texte ; qty : entier ; seen : entier ou rien, facultatif | Vente à un marchand du port, à prix bas : un filet, pas un métier |
| `market.shop` | item_id : texte ; qty : entier ; seen : entier ou rien, facultatif | Achète l'ordinaire au marchand du port |
| `barter.invite` | target : texte |  |
| `barter.accept` | who : texte |  |
| `barter.offer` | goods : liste ; gold : entier | Pose toute son offre : elle remplace la précédente, et les deux accords tombent |
| `barter.agree` | version : entier | Accepte exactement ce que l'écran montre |
| `barter.leave` | rien | Quitte la table |
| `barter.refuse` | who : texte | Dit non à une invitation |
| `barter.withdraw` | rien | Reprend son accord |
| `barter.post` | item_id : texte ; qty : entier ; want : texte ; want_qty : entier | « Je donne ceci, je cherche cela. » La marchandise et les frais sont mis de côté |
| `barter.take` | lid : texte ; courier : entier, facultatif | Donne ce qui est cherché, reçoit ce qui est offert |
| `barter.cancel` | lid : texte |  |
| `craft.make` | recipe_id : texte ; count : entier |  |
| `animal.dress` | aid : texte ; skin_id : texte | Met une apparence |
| `animal.undress` | aid : texte |  |
| `dungeon.ready` | dungeon_id : texte ; oath : texte, facultatif | Accepte d'entrer avec son groupe actuel, sous ce serment ou sans serment |
| `dungeon.unready` | rien | Retire son accord |
| `dungeon.enter` | dungeon_id : texte ; story : vrai ou faux ; oath : texte, facultatif | **Par le serveur de zone.**  |
| `dungeon.leave` | rien |  |
| `fall.reach` | bid : texte | **Par le serveur de zone.** Commence à dénouer |
| `fall.untie` | bid : texte | **Par le serveur de zone.** Prend tout le baluchon d'un bloc |
| `flare.fire` | item_id : texte ; dungeon_id : texte |  |
| `flare.welcome` | who : texte | Accepte un renfort : il rejoint le groupe, et la fusée est brûlée pour de bon |
| `flare.douse` | rien | Éteint sa fusée |
| `flare.answer` | qid : texte |  |
| `flare.hush` | rien | Retire sa réponse |
| `flare.come` | rien | **Par le serveur de zone.** Rejoint la porte par la lumière d'un Pousse-soleil |
| `forge.temper` | item_id : texte ; fee : entier | Passe une pièce du sac au palier suivant, au prix que le joueur a vu |
| `forge.undo` | item_id : texte ; count : entier |  |
| `work.start` | recipe_id : texte ; count : entier |  |
| `work.play` | act : texte | Un geste |
| `work.finish` | rien | Pose l'ouvrage tel qu'il est |
| `stall.swap` | offer_id : texte ; times : entier | Troque, ou répond à la demande du jour |
| `stall.gift` | city : texte | La pièce de la ville, offerte une fois par semaine à qui est de la maison |
| `lost.try` | process_id : texte ; order : liste | Un essai consomme une pièce de chaque matière, bonne ou mauvaise |
| `lost.learn` | process_id : texte ; fee : entier | Apprend le procédé auprès du maître, trente jours après la première découverte |
| `order.seek` | item_id : texte ; qty : entier ; price : entier ; to : texte ou rien, facultatif | Demande `qty` pièces à `price` chacune |
| `order.make` | recipe_id : texte ; count : entier ; reward : entier ; to : texte ou rien, facultatif | Confie ses matières : `reward` paie chaque fournée, le coût d'atelier est mis de côté en plus |
| `order.fill` | oid : texte ; qty : entier ; price : entier ; courier : entier, facultatif | Livre tout ou partie d'une commande, au prix que le joueur a vu |
| `order.take` | oid : texte ; courier : entier, facultatif | Prend ce qui est livré |
| `order.cancel` | oid : texte ; courier : entier, facultatif | Referme une commande avant la fin et reprend tout ce qui attend au comptoir |
| `tide.reach` | token : texte | **Par le serveur de zone.** Commence à décrocher une nacre |
| `tide.gather` | rien | **Par le serveur de zone.**  |
| `tide.row` | rien | **Par le serveur de zone.**  |
| `tide.haul` | rien | **Par le serveur de zone.**  |
| `works.give` | work_id : texte ; gold : entier | Donne au chantier du mois |
| `gear.repair` | rien |  |
| `feast.fit` | part_id : texte | Pose la pièce suivante |
| `feast.light` | qty : entier |  |
| `trail.claim` | uid : texte | **Par le serveur de zone.** La personne choisie accueille la monture quand elle a de la place |
| `voice.set` | on : vrai ou faux ; foes : vrai ou faux | Ouvre ma voix ou la ferme ; avec `foes`, mes adversaires m'entendent aussi, et moi eux, s'ils l'ont choisi également |
| `voice.mute` | who : texte ; on : vrai ou faux | Je ne l'entends plus |
| `voice.block` | who : texte ; on : vrai ou faux | Ni l'un ni l'autre ne s'entend plus |
| `voice.talk` | mode : texte ; channel : texte, facultatif | Commence à parler, autour de soi, à son groupe ou à sa guilde |
| `voice.hush` | rien | Je me tais : la touche est relâchée |
| `voice.report` | who : texte | Signale une voix entendue |
| `outfit.wear` | outfit : texte ; look : texte |  |
| `outfit.remove` | rien |  |
| `outfit.open` | outfit : texte | Regarder une tenue dans son armoire : elle n'est plus nouvelle |
| `outfit.sew` | outfit : texte ; gold : entier | Fait coudre une tenue contre ses matières et de l'or |
| `outfit.mend` | outfit : texte ; gold : entier | Fait recoudre une tenue perdue |
| `outfit.tier` | plate_id : texte | Montre ses plaques jusqu'à celle-ci |
| `title.wear` | title_id : texte ou rien |  |
| `look.show` | field : texte ; on : vrai ou faux | Cache ou montre un titre, une ancienneté, une guilde |
| `gem.buy` | object_id : texte ; price : entier ; bought : entier ; final : vrai ou faux, facultatif | Achète au prix lu à l'écran |
| `gem.return` | object_id : texte | Rend un objet pendant quatorze jours : chaque diamant revient d'où il venait |

## Ce qu'un serveur de zone constate

`ZoneLink::fact(personne, fait, arguments)`. La réponse revient dans l'ordre `Noted`.

| Fait | Arguments | Ce qu'il fait |
|---|---|---|
| `sheet` | class_id : texte ; level : entier ; voie : texte, facultatif | École et voie en main, présentées à chaque arrivée et à chaque changement : la zone n'en laisse changer que hors combat |
| `zone` | zone_id : texte ; confirmed : vrai ou faux | Entrée dans une zone |
| `struck` | gave : vrai ou faux | Un coup donné, ou reçu, met cette personne en combat |
| `slain` | creature_id : texte ; instance : texte ; variant : texte, facultatif ; age : texte, facultatif ; seconds : nombre, facultatif | Une créature vaincue paie une fois chaque personne qui l'a combattue |
| `gather` | item_id : texte ; qty : entier |  |
| `fell` | spot : point `[x, y, hauteur]` | Morte hors d'un donjon, et personne ne l'a relevée à temps |
| `quest` | quest_id : texte ; variant : entier, facultatif ; picks : liste de textes, facultatif |  |
| `mission` | mission_id : texte ; size : entier |  |
| `vote` | choice_id : texte ; option : texte |  |
| `ruin` | ruin_id : texte | A lu la stèle d'une ruine, sur place |
| `prepare` | choice_id : texte |  |
| `trail` | uid : texte ; zone_id : texte |  |
| `event` | event_id : texte |  |
| `ride` | aid : texte ; hours : nombre |  |
| `lived` | aid : texte ; deed : texte ; count : entier |  |
| `defeat` | winner : personne, facultatif | Défaite sur les toits de Halmyre : une nacre change de bourse |
| `victory` | encounter : texte ; boss : texte ; members : liste de personnes ; seconds : nombre |  |
| `do` | command : texte ; args : liste de valeurs ; near : liste de personnes, facultatif ; spot : point `[x, y, hauteur]`, facultatif | Commande d'un joueur qui dépend d'un lieu : la zone l'a vu au bon endroit, avec qui, et la transmet |
| `belt` | rien | À demander quand un combat commence : ce que cette personne porte vraiment ici, et ses effets du moment |
| `drank` | item_id : texte |  |
| `stirred` | rien | A bougé pendant que son sablier coulait, ou que ses mains dénouaient un baluchon : tout s'arrête |
| `offer` | chapter : entier | Soignerude donne sa dose de la semaine |
| `fight` | rid : texte | Le combat suivant : ce que la zone doit créer |
| `settle` | rid : texte ; fight_id : texte ; won : vrai ou faux ; seconds : nombre ; present : liste de personnes ; drunk : ce que chacun a bu, facultatif ; tally : coups donnés et reçus par chacun, facultatif | L'issue d'un combat |

## Ce que le grand livre annonce de lui-même

L'événement `News` du jeu. Le nom du genre est dans `what`, le contenu dans `value`.

| Genre | Ce qui vient d'arriver |
|---|---|
| `hero` | ce que les autres voient d'elle a changé |
| `level` | elle monte de niveau |
| `outfit` | une tenue ou un titre vient de s'ouvrir |
| `barter` | sa table de troc a changé, ou s'est fermée |
| `swap` | une de ses annonces de troc a trouvé preneur, ou a expiré |
| `sold` | une de ses ventes est partie |
| `order` | une commande lui est adressée, ou la sienne avance |
| `flare` | sa fusée a changé ; vide quand elle est éteinte |
| `welcome` | sa réponse à une fusée est acceptée |
| `sky` | À tout le monde : une fusée s'allume ou s'éteint |
| `first` | À tout le monde : un donjon vient d'être fini pour la première fois |
| `engraved` | À tout le monde : un nom de plus sur une stèle d'artisan |
