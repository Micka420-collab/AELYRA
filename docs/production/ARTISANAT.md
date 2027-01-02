# Artisanat, trempe des armes et commerce dans les villes

Règles écrites et essayées en Python. La fabrication, le démontage, la trempe et l'ouvrage soigné sont aussi dans le moteur du jeu en C++, qui rend les mêmes réponses. L'écran « Atelier » montre tout cela, et se joue dans la page d'essai des écrans. **Cet écran n'a pas encore été ouvert dans Unreal, et rien n'a été essayé sur le serveur en ligne.** Aucun chiffre ne vient de vraies personnes : ce sont des joueurs artificiels. Une version se joue dans un navigateur, avec les mêmes règles ; la chasse, le port et les autres joueurs y sont inventés.

## Ce qui existait, ce qui s'ajoute

| Existait déjà | S'ajoute ici |
|---|---|
| 118 recettes, quatre métiers, un établi | Cinq recettes de plus, et l'**ouvrage soigné**, qui se joue geste après geste |
| Des armes et des armures tirées des donjons | La **trempe** : cinq améliorations, une par ville de titan |
| Du butin dont on ne fait rien | Le **démontage** : une pièce de trop devient du fil pour une autre |
| Un marché, un troc, un port | Un **comptoir** par ville, des **commandes**, des **enseignes** d'artisans |
| | Cinq **procédés perdus**, à retrouver |

La boucle : vaincre un boss, démonter ce qui ne sert pas, fabriquer ou commander une pièce, aller la faire poser par un maître, dans la ville suivante.

## La trempe

On paie, on donne ses matières, la pièce passe au palier suivant. **Rien ne rate et rien ne casse.**

Chaque trempe ajoute 2 % aux statistiques de la pièce, dix au plus. Une pièce trempée à fond ne dépasse jamais une pièce plus haute d'au moins la même rareté : le butin reste roi.

| | Ville, maître | Pièce demandée | Fils | Battements | Couture |
|---|---|---|---:|---:|---|
| 1. Le bain | Oréa, Faufiline | Bain de marée | 2 | 0 | bleu marée |
| 2. La cire | Ostrelle, Horodatin | Cire de midi | 3 | 0 | or de midi |
| 3. Les nœuds | Vesperine, Tiendebout | Corde qui tient | 5 | 1 | chanvre clair |
| 4. Le coup | Cindre, Enclumine Trempelame | Braise serrée | 8 | 2 | braise |
| 5. Le nœud | Aumelin, Tasselise et Soucoupin | Nœud jumeau | 12 | 3 | nacre |

- **Jusqu'où.** Une pièce commune se trempe deux fois, une peu commune trois, une rare quatre, une épique ou une légendaire cinq.
- **Le prix du maître** : 1, 3, 5, 8 puis 12 or par niveau de la pièce.
- **À deux, moitié prix.** À Aumelin, le maître ne demande que la moitié si une autre personne du groupe est là. Un second personnage du même compte ne compte pas.
- **La couture se voit.** Chaque trempe en pose une. Elle bat autant de fois que la pièce a été trempée, puis se tait : on reconnaît une arme de loin.

**Les battements** se prennent aux boss, un par victoire, avec la même limite que le butin. Le battement demandé dépend du niveau de la pièce : faible jusqu'au niveau 12, sourd jusqu'au 16, grand au-dessus. Ils se vendent entre joueurs, jamais au port.

| Battement | Boss |
|---|---|
| Faible | Archiviste sans visage, Veilleur d'Oubli, Brise-Plaque, Le Casque rouge, L'hôte sans visage, Le Gardien de la chaîne, La Mère de la Pente, Le Portier du sas, Le Chœur noyé |
| Sourd | Le Greffier, Nœud de rouille, Contremaître Coulefonte |
| Grand | L'Écho de la balise, La Dernière Veilleuse, Le Gardien du pont, Le Premier Coup, La Première Garde, Gardien des Mille Visages |

### Démonter

Une pièce défaite rend du fil selon sa rareté : 1, 2, 5, 12 ou 30. Elle rend aussi la moitié des fils de ses trempes. Les pièces données au premier jour ne se démontent pas : tout le monde les reçoit, elles deviendraient une source de fil sans fin.

## Les cinq pièces

| Pièce (2 par fournée) | Métier | Matières | Or |
|---|---|---|---:|
| Bain de marée | Alchimie 1 | 4 Eau de source, 2 Sel des Cendres, 2 Ruban d'algue | 3 |
| Cire de midi | Cuisine 2 | 3 Miel de carillon, 2 Sève ambrée, 1 Pétales de fleur-lampe | 4 |
| Corde qui tient | Bois 3 | 10 Fibre de Nervure, 3 Touffe de caravane, 2 Duvet de griffon | 6 |
| Braise serrée | Forge 4 | 4 Braise de garde, 2 Verre de fourneau, 6 Fragment de Strate, 1 Éclat d'Écho | 12 |
| Nœud jumeau | Bois 5 | 4 Cordes, 2 Bains, 2 Cires, 2 Braises | 36 |

Chaque métier en fait une. Personne n'a besoin des quatre : on vend la sienne et on achète les autres.

## L'ouvrage soigné

L'établi ordinaire ne change pas : il fait vite. L'ouvrage soigné prend une dizaine de gestes. On voit l'humeur de la matière et celle d'après, puis on choisit.

| Humeur | Forme | Soin | Fréquence |
|---|---:|---:|---:|
| calme | 2 | 2 | 4 sur 10 |
| souple | 4 | 1 | 2 sur 10 |
| claire | 1 | 4 | 2 sur 10 |
| têtue | 1 | 1 | 2 sur 10 |

- **Façonner** donne de la forme, **Soigner** donne du soin, **Laisser reposer** assure que l'humeur d'après sera souple ou claire. Le même geste deux fois de suite perd un point.
- **Une signature par métier**, une fois par ouvrage. Forge, *Le coup juste* : cinq de forme. Bois, *Suivre le fil* : forme et soin de l'humeur à la fois, plus un de forme. Alchimie, *La goutte de trop* : trois de forme et deux de soin. Cuisine, *Goûter* : les deux humeurs qui viennent deviennent bonnes, sans perdre de geste.
- **Huit gestes** au départ, douze au plus : un de plus au niveau de métier 3, un au niveau 5, un dans la ville du métier, un avec son propre établi.
- **Il ne rate jamais.** Au pire, on obtient l'objet ordinaire. Huit ouvrages par jour et par compte, dix fournées au plus dans chacun.

| Rang | Il faut | On reçoit en plus |
|---|---|---|
| ordinaire | moins que le reste | rien |
| soigné | assez de forme, 7 de soin | 10 % des matières |
| signé | assez de forme, 12 de soin | 18 % des matières |
| chef-d'œuvre | assez de forme, 17 de soin | 25 % des matières ; une arme ou une armure sort **déjà trempée une fois** |

« Assez de forme » veut dire 10, 12, 13, 15 ou 16 selon le niveau de la recette.

**Chances de chef-d'œuvre en jouant sans jamais se tromper**, calculées en parcourant tous les ouvrages possibles, pas en les tirant au sort :

| Recette | Juste le niveau demandé | Douze gestes |
|---|---:|---:|
| niveau 1 | 1 à 2 % | 56 à 76 % |
| niveau 2 | moins de 1 % | 51 à 67 % |
| niveau 3 | 2 à 3 % | 48 à 62 % |
| niveau 4 | 1 % au plus | 36 à 43 % |
| niveau 5 | 2 % | 28 à 33 % |

L'écart entre les deux colonnes, c'est le métier : le niveau, la bonne ville, son propre établi.

**Où travailler.** Oréa est la ville de l'alchimie, Ostrelle de la cuisine, Vesperine du bois, Cindre de la forge. À Aumelin, n'importe quel métier y gagne, à condition de venir à deux.

## Les comptoirs des villes

| Ville | Qui tient le comptoir |
|---|---|
| Oréa | Renversine |
| Ostrelle | Matinille Aubepile |
| Vesperine | Façadine |
| Cindre | Attentine |
| Aumelin | Soucoupin |

- **Chaque matin**, trois trocs et une demande, tirés avec le secret du serveur : on voit ceux d'aujourd'hui, personne ne connaît ceux de demain.
- **Jamais d'or.** Un comptoir échange des matières contre des matières, et reçoit toujours au moins un cinquième de plus que ce qu'il donne.
- **Quatre trocs par jour** et par compte, toutes villes comprises. Une demande peut être rendue trois fois.
- **L'estime** monte quand on répond aux demandes, ville par ville.

| Estime | Rang | Ce que cela change dans cette ville |
|---:|---|---|
| 40 | Connu au comptoir | Deux trocs de plus par jour |
| 160 | Attendu | Le maître demande un dixième de moins |
| 400 | De la maison | La pièce de la ville est offerte, une fois par semaine |

## Les commandes

Il y en a deux sortes. On **demande un objet**, à un prix. Ou l'on **confie ses matières** à quelqu'un du métier, pour un salaire.

- L'or et les matières sont mis de côté dès la commande. Qui livre est payé à coup sûr, qui commande ne perd rien si personne ne vient.
- L'ouvrage attend au comptoir de la ville : rien ne tombe tout seul dans un sac que l'on peut perdre.
- Cinq commandes ouvertes par compte, sept jours chacune. Une seule personne peut en remplir une partie, une autre le reste.
- **Une commande peut porter un nom.** Cette personne a deux jours d'avance sur les autres.
- Mêmes frais que le marché : 1 or d'annonce, 3 % de la vente, 20 % à partir de la trente et unième vente de la semaine, 4 or de coursier depuis une autre ville.

**Une commande ne sert pas à passer de l'or à quelqu'un.** Le prix ne dépasse pas la valeur habituelle, une façon ne coûte jamais plus que l'objet, et ce qui est payé au-dessus de la valeur (pour une façon, tout le salaire) compte dans la même limite que le marché : 1 500 or par semaine entre deux personnes.

**L'or de style ne paie rien de tout cela.** Ce que rapporte la revente d'une apparence achetée dans la [boutique](BOUTIQUE.md) reste dans son propre coffre : ni fabrication, ni trempe, ni commande, ni coursier, ni procédé.

## L'enseigne

La réputation d'un artisan se compte en **personnes différentes servies, une seule fois chacune**. Livrer cent fois un complice n'apprend rien à personne. Revendre non plus : il faut savoir faire ce que l'on livre, et le livrer à quelqu'un qui a au moins le niveau 8.

| Personnes | Rang | Ce que cela donne |
|---:|---|---|
| 5 | Une enseigne | Le nom pend au comptoir de la ville de la dernière livraison |
| 25 | Une adresse | Un ouvrage soigné de plus par jour |
| 70 | On vient de loin | Les coursiers ne comptent plus le chemin |

L'enseigne dit les métiers, les chefs-d'œuvre et les premières fois. Elle ne dit jamais que deux personnages sont à la même personne.

## Les procédés perdus

Un par pièce. Quatre matières sur huit, dans le bon ordre : 1 680 possibilités. Chaque essai consomme une matière de chaque et répond combien sont à leur place, et combien se sont trompées de place. Trois essais par jour, à partir du niveau de métier 3.

La réponse se calcule avec le secret du serveur. Elle n'est écrite dans aucune donnée, et change d'un monde à l'autre : aucun guide trouvé sur Internet ne la donnera.

Qui retrouve un procédé fait une pièce de plus par fournée. Le premier nom reste gravé. Trente jours plus tard, le maître l'enseigne, de 80 à 240 or.

## Ce que cela change

**Les combats**, avec chaque pièce trempée autant que sa rareté le permet. 24 parties par case, trois essais par donjon, donc à une vingtaine de points près pour une case, et de quelques points pour une moyenne.

| | Sans trempe | Trempé à fond |
|---|---:|---:|
| Duels, moyenne de chaque classe | 46 à 55 % | 43 à 56 % |
| Seul, au niveau conseillé | 6 % | 9 % |
| Duo | 75 % | 93 % |
| Trio débutant | 43 % | 62 % |
| Trio | 91 % | 98 % |
| Raid à six | 62 % | 92 % |

Le Phare mort à deux est le plus sensible : 4 % sans trempe, 10, 12, 46, 65, puis 85 % à cinq.

**Une année simulée**, quatre serveurs de cent personnes :

| | Sans artisanat | Avec |
|---|---:|---:|
| Or créé qui ressort | 92,4 à 93,5 % | 91,8 à 92,3 % |
| Chantiers de la ville finis, sur 12 | 8 à 10 | 10 ou 11 |
| Ventes entre joueurs | 3 770 à 4 464 | 13 035 à 15 617 |

La cinquième trempe y est atteinte, mais reste rare. Aucun écart dans le livre.

## Ce que le serveur appelle

Une commande d'un client passe par `Game.do(clé, personnage, commande, …)` :

`forge.temper`, `forge.undo`, `work.start`, `work.play`, `work.finish`, `stall.swap`, `stall.gift`, `lost.try`, `lost.learn`, `order.seek`, `order.make`, `order.fill`, `order.take`, `order.cancel`.

| Fait | Appel |
|---|---|
| Montrer la trempe suivante avant de payer | `forge.step(personnage, objet)` |
| Montrer l'ouvrage en cours | `careful.view(personnage)` |
| Comptoir du jour | `stalls.today(ville)` |
| Tableau des commandes, et les siennes | `orders.board(personnage, métier, page)`, `orders.ours(personnage)` |
| Enseignes d'une ville, enseigne d'une personne | `signs.board(ville)`, `signs.card(personnage)` |
| Carnet d'essais | `lost.notes`, sans jamais montrer `lost._answer` |
| Statistiques d'une pièce trempée, Python et C++ | `temper.split`, puis la pièce de base et sa trempe (`tools/combat/temper.py`, `native/combat/temper.h`) |

Une pièce trempée est un objet à part entière, `tide_axe_t3`, fabriqué au chargement à partir de la pièce de base. Il a son nom et son prix, et partage l'image de la pièce de base.

Rien n'est sauvegardé d'un lancement du serveur à l'autre, comme décidé pour tout le projet.

## Dans le moteur du jeu

`native/zone`, le moteur en C++ que le jeu utilise dans Unreal, sait fabriquer, défaire, tremper et mener un ouvrage soigné. Les comptoirs, les commandes, les enseignes et les procédés perdus n'y sont pas encore. Ses demandes portent les mêmes noms qu'au serveur de référence, pour qu'un seul écran parle aux deux.

| Demande | Devant qui | Ce qu'elle porte |
|---|---|---|
| `craft.make` | un établi | recette, fournées |
| `forge.undo` | un établi | pièce du sac, combien |
| `forge.temper` | la personne qui fait cette trempe | pièce, prix annoncé, et `worn` si on la porte |
| `work.start` | un établi | recette, fournées |
| `work.play` | un établi | `shape`, `polish`, `rest` ou `sign` |
| `work.finish` | un établi | rien |

- **Il faut être là** : à portée, debout, et pas en plein combat. Un établi est un objet posé du genre `bench`, qui sert à tous les métiers.
- **Une pièce portée se trempe sans l'enlever.** Elle reste en main, et le personnage est refait aussitôt avec sa nouvelle force.
- **Tout ou rien.** Ce qui est pris, payé et rendu par une demande passe en un seul échange. Les matières d'un ouvrage attendent sur la table, à part du sac, et elles y restent si l'on part.
- **Les mêmes réponses qu'en Python**, pour 2 314 demandes bonnes ou mauvaises, avec l'état complet après chacune (`tests/zone/ateliers.json`).
- **Ce que la zone ne sait pas encore** ne rend jamais l'atelier moins cher : elle n'a ni groupes, ni estime, ni meubles. On y paie donc la trempe plein tarif, et son propre établi n'y donne pas son geste de plus.

Le premier lieu du jeu a un établi au refuge, et Faufiline sur le quai, de l'autre côté de la porte.

## L'écran

![Les quatre onglets de l'écran « Atelier » : la fiche d'une recette et ses matières, l'humeur d'un ouvrage en cours, une lame trempée chez Tiendebout, et un procédé perdu avec son carnet d'essais.](images/atelier.jpg)

_Captures de la page d'essai de l'interface, dans un navigateur : ce n'est pas le jeu._

L'écran « Atelier » a quatre onglets : fabriquer, ouvrage soigné, tremper, procédés. Il annonce tout avant le clic : le prix, ce qui manque et où le trouver, ce que le prochain geste peut encore donner, ce qu'une trempe changera. Un refus porte les mêmes mots qu'au serveur, parce que l'écran lit le même livre de règles (`native/zone/craft.cpp`).

- On y arrive depuis le sac et depuis le marché, sur la bonne recette ou sur ce que l'on fabrique avec une matière. De là, une matière brute ouvre le marché, recherche déjà faite.
- Une pièce qui vient d'être posée dit ce qui a manqué pour le rang d'après.
- Les procédés perdus ont leur carnet : les essais passés, et les matières que l'on veut écarter.
- Il se joue au clavier seul, à la manette, à la souris et au doigt, jusqu'au plus grand texte.

Comment il est fait et comment l'essayer : [INTERFACES.md](INTERFACES.md), « Atelier ». Dans Unreal, il lui reste à recevoir l'état du joueur et à s'ouvrir devant un établi.

## Où changer chaque réglage

| Pour changer | Fichier | Clé |
|---|---|---|
| Gain par trempe, trempes par rareté, prix du maître | `equipment.json` | `temper` |
| Villes, maîtres, fils, battements | `crafts.json` | `temper` |
| Fil rendu par une pièce | `crafts.json` | `undo` |
| Ouvrage soigné : humeurs, gestes, rangs, villes | `crafts.json` | `work` |
| Trocs, demandes, estime | `crafts.json` | `stalls` |
| Commandes | `crafts.json` | `orders` ; frais et limites dans `economy.json` |
| Enseignes | `crafts.json` | `signs` |
| Procédés | `crafts.json` | `lost` |
| Quel boss donne quel battement | `loot_tables.json` | premier tirage de sa table |

## Vérifier

```sh
python -m tools.estate.check                        # aucun tour d'achat, de recette, de troc ou de démontage ne crée d'or
python -m tools.estate.craft_odds 1                 # chances exactes de l'ouvrage soigné, pour les recettes de niveau 1
python -m unittest tests.estate.test_crafts tests.estate.test_etabli
python -m tools.zone.ateliers                       # les demandes et réponses que le moteur en C++ doit rendre aussi ; --write après un changement voulu
python -m unittest tests.zone.test_ateliers         # chaque recette, chaque trempe, chaque refus et chaque réglage y sont joués
python -m unittest tests.shop.test_craft            # l'établi et la boutique dans la même partie : aucun or ne passe de l'un à l'autre
python -m tools.combat.balance duels --trempes 5    # ou donjons : tout le monde a trempé ses pièces
python -m tools.estate.economy 100 365              # une année de cent personnes, artisans compris
python -m tools.estate.etabli.build DOSSIER         # construit la version jouable (fonttools et brotli en plus)
```

`test_etabli` envoie les mêmes demandes au hasard au serveur Python et aux règles de la version jouable, et compare chaque réponse, chaque refus et l'état complet après chaque pas. Le moteur en C++ a ses propres essais, `native/zone/craft_test.cpp`, lancés par `.github/workflows/zone-validation.yml` avec trois compilations différentes.

## Ce qui reste à voir avec de vraies personnes

- À deux, un équipement trempé à fond rend les donjons nettement plus faciles. Si c'est trop, la clé est `per_tier`.
- L'arbre de compétences arrive par un autre lot : ses effets et ceux de la trempe n'ont pas encore été mesurés ensemble.
- Un objet fabriqué ne porte pas le nom de son auteur : les objets sont comptés, pas suivis un par un. C'est l'enseigne qui porte la réputation.
- Les joueurs artificiels jouent l'ouvrage soigné sans se lasser. Huit par jour est peut-être trop, ou trop peu.
- Un artisan simulé finit l'année deux à trois fois plus riche que les autres métiers, parce qu'il vend plus.
