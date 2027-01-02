# Le Comptoir des Marées : comptes, coffres et envois

La banque d'AELYRA, reliée au marché des villes et aux guildes. Elle existe comme modèle de serveur en Python, testé. **Elle n'est pas branchée dans Unreal et rien n'est sauvegardé** : l'état vit en mémoire. La section « État à conserver » dit ce qu'une future sauvegarde devra garder.

Un guichet dans chaque ville, un seul livre de comptes. Pas d'intérêts, pas de prêt, pas de découvert, pas d'argent réel.

## Pour les joueurs

| Fonction | Règle |
|---|---|
| Compte | Dépôt et retrait dans toutes les villes, gratuits |
| Envoi d'or | Dès le niveau 8. 3 % de frais, 60 or par niveau et par jour, quatre jours pleins par semaine au plus |
| Délai | Une heure. Un jour au-dessus de 500 or, ou vers quelqu'un de nouveau. Tant que l'envoi n'est pas arrivé, on le reprend en entier |
| Verrou | Bloque tout de suite envois, retraits, sorties d'objets et partages, chez soi comme dans la guilde. S'ouvre un jour après la demande : le temps de récupérer un compte volé |
| Coffres personnels | Trois au plus (0, 200, 800 or), de 40 à 240 piles, partagés avec douze personnes, droit par droit |
| Coffres de guilde | Cinq au plus (0, 300, 900, 2 400, 5 000 or), droits par rang. Les ouvrir et les agrandir compte dans la limite du jour du rang, comme bâtir ; un officier dépense 400 or par jour, un compte verrouillé rien |
| Droits | Voir, déposer, prendre. Chacun contient le précédent. Un invité sort vingt piles par jour au plus |
| Trésor de guilde | Au-delà de 500 or par jour, il faut l'accord d'une deuxième personne, dont une au rang sans limite. Toutes les dépenses comptent dans cette limite. Un rang ne signe qu'après trois jours, et la règle tient encore trois jours après le départ de la dernière personne qui pouvait signer |
| Vente très chère | Un prix très au-dessus de la valeur habituelle reste permis. Ce qui dépasse suit les règles d'un envoi : niveau 8, limite du jour, et l'or arrive au compte le lendemain. Un prix que même le plus haut niveau ne pourrait pas payer est refusé avant les frais d'annonce |
| Frais de garde | Par semaine jouée : 1 % au-dessus de 2 000 or, 2 % au-dessus de 5 000, 3 % au-dessus de 15 000. Une absence ne coûte rien |
| Garde de guilde | 1 % au-dessus de 5 000 or, 2 % au-dessus de 20 000, plus 250 or libres par membre. Le trésor d'une guilde de moins de trois comptes compte avec l'or de qui la dirige |

Les frais de garde comptent la bourse, le compte et les envois en route : déplacer son or ne les évite pas.

## Commandes du client

Toutes passent par `Game.do(clé, personnage, commande, …)`. Une demande refusée ne change rien et rend une phrase à montrer telle quelle.

**La clé** s'écrit `jour:suite`, par exemple `12:7f3a`. Le jour est celui du serveur, `int(world.now // 24)`, à donner au client à la connexion et à chaque changement de jour. La suite est unique pour ce personnage. Pour renvoyer une demande restée sans réponse, le client garde la même clé, même après minuit. Une clé sans date est refusée.

| Commande | Arguments | Refus à prévoir à l'écran |
|---|---|---|
| `bank.deposit` | or | Il faut être dans une ville · Or insuffisant |
| `bank.withdraw` | or | Ton compte est verrouillé · Or insuffisant |
| `bank.guard` | vrai ou faux | C'est déjà fait |
| `bank.send` | personnage, or, frais lus à l'écran, motif | Destinataire introuvable · Les frais ont changé · Limite d'envoi atteinte · Trop d'envois en route |
| `bank.cancel` | envoi | Cet envoi est déjà arrivé |
| `coffer.open` | `me` ou `guild`, nom, puis le prix lu à l'écran | Tu as déjà tous tes coffres · Le prix a changé |
| `coffer.put`, `coffer.take` | coffre, objet, quantité | Ce coffre est plein · Tu n'as pas accès à ce coffre · Cet objet est lié · Tu as assez pris aujourd'hui |
| `coffer.share` | coffre, personne ou rang, `look`, `put`, `take` ou rien | Trop de personnes ont accès |
| `coffer.grow` | coffre, puis le prix lu à l'écran | Déjà sa plus grande taille · Le prix a changé |
| `coffer.close` | coffre | Vide d'abord ce coffre |
| `guild.withdraw` | or | Au-delà de la limite, passer par `guild.ask` |
| `guild.ask` | or | Personne d'autre ne peut signer |
| `guild.sign` | demande, montant lu à l'écran | Le montant a changé · Il faut l'accord d'une autre personne |
| `guild.refuse` | demande | Cette demande n'est plus valable |

Le prix lu à l'écran est facultatif, aussi pour `estate.buy` et `estate.upgrade`. Un écran doit toujours l'envoyer : deux demandes de suite ne coûtent alors jamais plus que ce qu'il a montré.

Motifs d'envoi : `gift`, `debt`, `loot_share`, `craft_order`, `guild_help`.

Refus ajoutés depuis la première version : « Ton rang est trop récent pour une telle somme », « Une personne qui signait vient de partir : attends trois jours », « Le compte de son propriétaire est verrouillé », « Un prix aussi haut s'ouvre au niveau 8, comme les envois », « Ce qui dépasse la valeur habituelle passe ta limite d'envoi », « Impossible depuis un donjon ».

**Lectures pour l'interface** : `market.held(vente, acheteur)` donne ce qui arrivera comme un envoi, à montrer avant d'acheter ; sans acheteur, c'est ce que voit qui vend. `herd.objects_left(enclos)` compte les objets encore utiles d'un enclos. `bank.statement(personnage)`, `bank.left(personnage)`, `bank.fee(or)`, `bank.custody_due(porteur)`, `bank.locked(personnage)`, `bank.of(porteur)`, `bank.right(personnage, coffre)`, `bank.content(personnage, coffre)`, `bank.ledger(personnage, coffre)`. Le serveur ne rend un relevé qu'à la personne concernée. `bank.signals()` est réservé à l'équipe du jeu.

## Faits du serveur

| Appel | Quand |
|---|---|
| `bank.deliver()` | À chaque battement. Sans envoi arrivé, il ne coûte rien |
| `bank.keep(porteur)` | À la première connexion de la semaine, pour la personne et pour sa guilde |
| `world.seal()` | Toutes les quelques minutes |
| `world.forget(3)`, `world.archive(30)` | Une fois par jour |

## Protections

- **Un seul livre.** Les soldes ne sont écrits nulle part ailleurs. Or créé moins or détruit égale or détenu, et la même égalité vaut pour chaque objet.
- **Tout ou rien.** Une demande réussit en entier ou ne laisse aucune trace.
- **Une clé par demande.** Une demande rejouée rend le même résultat sans rien refaire. Une clé est oubliée après trois jours ; la rejouer est alors refusé. Un client ne peut pas envoyer de clé sans date, qui resterait en mémoire pour toujours. Seul `World.run`, réservé au serveur, en accepte encore.
- **Mémoire bornée.** Un personnage réussit 5 000 demandes par jour au plus (`MAX_REQUESTS` dans `tools/estate/world.py`), et chaque demande retenue laisse une empreinte de 32 octets, quelle que soit sa longueur. Le débit des demandes refusées reste à limiter par le serveur réseau.
- **Prix vu, prix payé.** Frais, prix et montants à signer sont renvoyés par le client et comparés.
- **Journal scellé.** Chaque sceau contient l'empreinte du précédent. Une ligne réécrite se voit, y compris dans une archive.
- **Vol de compte.** Verrou, délai d'un jour vers un inconnu, annulation, limite par jour et par semaine.
- **Hasard du serveur.** `Game(règles, graine, secret, référence)` reçoit un secret tiré par `secrets.token_bytes(32)` au lancement. Il sert à tous les tirages, ne quitte jamais le serveur et ne s'écrit dans aucun journal.
- **Vol de guilde.** Deux personnes pour un gros retrait : deux comptes, pas deux personnages. Une guilde ne se dissout pas avant d'avoir vidé et fermé ses coffres.
- **Vie privée.** Une personne bloquée lit « Destinataire introuvable », comme pour un nom qui n'existe pas.
- **Ventes répétées.** Entre deux mêmes personnes, ce qui est payé au-dessus de la valeur s'additionne sur sept jours. Au-delà de 1 500 or, la suite arrive comme un envoi : même niveau, même limite, même délai. La première vente d'un objet que le port ne cote pas, ou d'un animal, garde son prix ordinaire, pour les deux premiers de la semaine. Une guilde compte avec la personne qui la dirige.
- **La ville reste dehors.** Depuis un donjon, ni banque, ni marché, ni marchand, ni trésor de guilde, même si la porte est en ville.
- **Vente d'or.** Cinq signaux pour l'équipe : beaucoup d'expéditeurs, or venu de jeunes personnages, or qui ne fait que passer, ventes très chères répétées à la même personne, prix qui s'additionnent entre deux personnes. Aucun ne punit seul.

**Limites.** Le sceau prouve une réécriture si l'empreinte est aussi gardée hors du serveur : quelqu'un qui tient toute la machine peut tout refaire. Les signaux n'ont jamais vu de vraie fraude. Rien ne remplace un audit de sécurité avant l'ouverture.

## État à conserver

Description seulement : aucune sauvegarde n'est écrite, conformément à la décision du projet.

| Donnée | Clé unique | À garder |
|---|---|---|
| Soldes d'or | porteur | or, jamais négatif |
| Objets | porteur, objet | quantité, jamais négative |
| Or créé, or détruit | une ligne | deux compteurs |
| Objets créés | objet | créés depuis toujours, créés moins détruits |
| Journal | numéro de ligne | heure, sorte, source, cible, quantité, raison. Ajout seul |
| Sceaux | numéro de ligne | empreinte |
| Demandes faites | personnage, clé | empreinte de la demande, résultat, jour |
| Jour le plus ancien accepté | une ligne | jour |
| Envois en route | envoi | expéditeur, destinataire, or, frais, motif, départ, arrivée |
| Envois du jour et de la semaine | personnage | jour, or, semaine, or |
| Rangs de guilde | personnage | rang, depuis quand |
| Destinataires connus | personnage, destinataire | rien d'autre |
| Arrivées récentes | personnage, heure | expéditeur, or. Sept jours |
| Ventes entre deux personnes | compte qui paie, compte qui vend | heure, objet, or au-dessus de la valeur, vendeur. Sept jours |
| Verrous | personnage | fermé, ou heure d'ouverture |
| Semaine de garde | porteur | dernière semaine comptée |
| Coffres | coffre | propriétaire, nom, taille |
| Droits de coffre | coffre, personne ou rang | droit |
| Sorties du jour | coffre, personne | jour, piles |
| Demandes de guilde | demande | auteur, or, fin de validité |
| Dernier numéro donné | une ligne | compteur, jamais réutilisé |

Les porteurs sont `c:` personnage, `b:c:` compte, `g:` guilde, `v:` coffre, `e:` domaine, `s:` vente et `t:` envoi. `bank.routes`, `bank.clock` et `market.listed` sont des index : ils se recalculent au démarrage.

**Ordre dans une transaction.** Lire la clé de demande ; verrouiller les porteurs touchés, toujours dans l'ordre alphabétique pour éviter les blocages croisés ; vérifier ; écrire soldes, lignes du journal et résultat de la demande ensemble ; valider ; répondre au client seulement après.

**Après un arrêt brutal.** Relancer `audit()` avant d'ouvrir le serveur. Un client qui n'a pas reçu de réponse renvoie la même clé.

## Ce qui est vérifié

- Un monde peuplé joue quatre jours de marée et 24 000 demandes au hasard : les 86 commandes réussissent toutes au moins une fois, et chaque demande est suivie d'une vérification du grand livre.
- Les tests de banque, dont 6 000 demandes au hasard avec doublons et montants absurdes : aucun or ni objet créé ou perdu.
- Une année simulée avec 100 personnes artificielles et des centaines d'envois, sans erreur du grand livre : voir [les mesures](RARETE_VOIX_ECONOMIE.md#une-année-simulée).
- Environ 90 000 envois par seconde sur un seul cœur avec 2 000 personnages, en mémoire. Une vraie base de données sera bien plus lente.

## Où changer chaque réglage

Tout est dans `design/data/economy.json`, section `bank` : `transfer`, `guard`, `custody`, `coffers`, `guild_two_keys`, `watch`. Les ventes très chères sont dans `market_hold`. `python -m tools.estate.check` refuse une valeur dangereuse, par exemple un envoi moins cher qu'une vente.
