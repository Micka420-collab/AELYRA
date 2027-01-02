# La maison se souvient : trophées, découvertes et attachement

Exposer ce qu'on a vaincu, montrer ce qu'on a trouvé, et retrouver chez soi la trace de ses amis. Acheter, décorer et déplacer les meubles sont décrits dans [ELEVAGE_ET_DOMAINES.md](ELEVAGE_ET_DOMAINES.md).

Ces règles existent comme modèle de serveur en Python, testé. **Rien n'est branché dans Unreal** : ni écran, ni place visible sur les murs, ni plante sur la façade. **Rien n'est sauvegardé** : l'état vit en mémoire. Les valeurs n'ont jamais été essayées par de vrais joueurs.

Rien ici ne rend plus fort, ne se vend, ne s'achète en euros ni n'expire.

## Pour les joueurs

| Fonction | Règle |
|---|---|
| Souvenirs | Ils viennent de ce qu'on a vraiment fait. Ils ne se vendent pas, ne s'échangent pas et ne se perdent pas à la mort |
| Exposer | Sur le manteau de cheminée, le mur, ou un meuble qui porte quelque chose. Un souvenir ne s'expose qu'une fois par maison |
| Carte des découvertes | Accrochée au mur, elle montre les lieux trouvés et un total par région. Une région jamais touchée n'est pas dite |
| Nom de la maison | De 3 à 24 caractères, effaçable. Deux maisons peuvent porter le même |
| Livre d'or | Un visiteur laisse un signe parmi huit. Un seul par personne, quel que soit son personnage ; trente au plus, le plus ancien s'efface |
| Encoches | Les gens de la maison et leurs amis gravent leur niveau sur la porte : trois par personne, vingt-quatre par maison |
| Façade | La plante grandit le premier soir, puis après 3, 10, 30 et 90 jours. Cinq signatures ou cinq encoches donnent un étage d'avance |
| Journal | Douze souvenirs datés au plus : emménagement, pièces, premier souvenir, première signature, niveaux ronds |

Une absence ne fait jamais reculer la plante. Vendre la maison efface ce qu'elle garde, jamais les souvenirs de la personne.

## Les preuves

Une preuve est un texte `sorte:référence`. Elle se déduit de ce que le serveur a constaté : aucune commande n'en crée.

| Sorte | Famille | Taille | Source |
|---|---|---|---|
| `dungeon` | trophée | petite | `expeditions.cleared`, donc jamais le mode récit |
| `boss` | trophée | grande | victoire attribuée à une guilde, première ou non : tout le groupe présent, notée par `Keepsakes` |
| `unique` | trophée | grande | monture unique que la personne possède **en ce moment** |
| `trail` | découverte | petite | piste d'une monture unique suivie jusqu'au bout, dans `trails.entrants` |
| `family` | découverte | petite | première fois qu'un animal de l'espèce entre chez la personne, notée par `Keepsakes` |
| `zone` | découverte | petite | première entrée dans la zone, notée par `Keepsakes` |

`map:discoveries` n'est pas une preuve : tout le monde peut accrocher sa carte. Elle suit la personne qui l'a accrochée et se met à jour seule.

L'heure n'est connue que pour `boss`, `family` et `zone`. Pour les autres, elle vaut `null` : l'écran n'écrit alors aucune date.

## Places

| Place | Ce qu'elle tient |
|---|---|
| `mantel`, manteau de cheminée | 3 petits |
| `wall`, mur des souvenirs | de 2 (alcôve gratuite) à 16 (bastion de guilde) grands |
| `map` | la carte, et rien d'autre |
| `trophy_plinth` | 1 grand |
| `salt_bookcase` | 4 petits |
| `table_coral` | 2 petits |

Une grande place accepte aussi un petit souvenir. Une petite refuse un grand. La Maison de la Sauge a 3 places sur le manteau, 4 au mur, 1 carte et son chambranle. L'alcôve et le camp de guilde n'ont pas de cheminée. Les places fixes sont toutes dans la première pièce, `main`. Agrandir un domaine de guilde n'en retire jamais, et la vérification des données le garantit.

### Ce qui appartient aux murs

La cheminée, le poêle et l'escalier de la Maison de la Sauge occupent leur place. Une pièce de `estate.json` les liste dans `fixed`, un volume par ligne : `[nom avec son article, x, z, largeur, profondeur]`, en mètres, dans le repère des meubles. Ils ne se vendent pas, ne se déplacent pas et ne comptent pas dans la limite de meubles.

- `estate.furnish` refuse tout ce qui les recouvre, tapis compris : « Table de corail touche la cheminée ».
- Ils comptent pour le passage depuis la porte, comme des meubles.
- `tools.estate.check` refuse un volume mal écrit, hors de la pièce, devant la porte, ou qui empêcherait d'entrer dans la pièce vide.
- L'écran reçoit les mêmes lignes dans `fixes`, 16 au plus par pièce, et applique la même règle avant d'envoyer la demande.

Les autres maisons n'en ont pas encore : on ajoutera leurs volumes quand leurs murs seront bâtis.

### Quand les meubles bougent

`carry(avant, après, lignes)` est une fonction pure de `tools/estate/keepsakes.py`. L'écran devra la reproduire telle quelle pour montrer le résultat avant la réponse du serveur. `tests/estate/carry_cases.json` donne 53 cas avec leur réponse : les essais du serveur les lisent, ceux de l'écran peuvent lire les mêmes.

1. Un meuble retrouvé exactement en place (même objet, même position, même angle) garde ce qu'il porte, même s'il ne porte rien.
2. Les meubles restants se traitent type par type, dans l'ordre des deux aménagements. Le premier reprend la charge du premier ancien non retrouvé, le deuxième celle du deuxième, et ainsi de suite. Un ancien vide compte : décaler deux socles ne fait pas changer un trophée de socle.
3. S'il reste moins de meubles que d'anciens de ce type, on retire d'abord de la liste les anciens vides, à partir du premier, autant qu'il en faut. Si cela ne suffit pas, les derniers anciens chargés n'ont plus de support.
4. Ce qui n'a plus de support est rangé. L'ordre des lignes ne change pas et la réponse de `estate.furnish` non plus.

La comparaison se fait sur l'aménagement **normalisé par le serveur**, pas sur ce que le client a envoyé. Une position est arrondie au millième. Un angle devient `round(angle % 360, 3) % 360`, avec un reste toujours positif : renvoyer l'angle lu au serveur redonne le même, et le meuble compte comme immobile.

## Commandes du client

Toutes passent par `Game.do(clé, personnage, commande, …)`. Une demande refusée ne change rien et rend une phrase à montrer telle quelle.

| Commande | Arguments | Droit | Refus à prévoir à l'écran |
|---|---|---|---|
| `home.show` | domaine, pièce, lignes | `decorate` | Rien ne peut être posé à cet endroit · Deux souvenirs à la même place · Ce souvenir n'est pas à toi · Ce souvenir est déjà exposé dans la maison · Ce souvenir ne tient pas ici |
| `home.name` | domaine, nom ou `null` | `build` | Nom invalide |
| `home.sign` | domaine, signe | visiteur | C'est chez toi : laisse cette page à tes visiteurs · Un autre de tes personnages a déjà signé ici · Cette porte est fermée |
| `home.notch` | domaine | la maison et ses amis | Cette porte est fermée · Ici, seuls les gens de la maison et leurs amis gravent leur niveau · Ton niveau est déjà gravé ici · Il n'y a plus de place sur le montant |
| `home.erase` | domaine, personnage | `build`, ou soi-même | Il n'y a rien à effacer ici |

`home.show` remplace **tout** ce que la pièce expose. Une ligne est `[place, rang, preuve]`. La place est le nom d'une place fixe, ou le rang du meuble dans l'aménagement de la pièce. Les deux rangs partent de zéro.

```json
[["wall", 0, "boss:forget_watcher"], ["mantel", 0, "zone:amber_paths"], ["map", 0, "map:discoveries"], [2, 1, "dungeon:…"]]
```

`home.notch` rend le niveau gravé. À la quatrième encoche, la dernière se remplace : les deux plus anciennes restent.

`home.erase` retire d'un coup tout ce qui nomme la personne : signature, encoches, lignes du journal et souvenirs prêtés. Chacun peut effacer son propre nom, même si la porte s'est refermée.

Signes du livre d'or : `spare_cup`, `lit_lamp`, `held_hand`, `sage_sprig`, `amber_drop`, `packed_bag`, `slow_step`, `quay_knot`. Noms et phrases sont dans les données. Aucun texte libre, donc rien à modérer.

## Lectures pour l'écran

| Appel | Rend | À qui l'envoyer |
|---|---|---|
| `keepsakes.proofs(personnage)` | preuves à exposer, toujours dans le même ordre | à cette personne seulement |
| `keepsakes.facts(personnage)` | les mêmes, avec l'heure ou `null` | à cette personne seulement |
| `keepsakes.label(preuve)` | nom, sorte, taille | à tous |
| `keepsakes.showcase(visiteur, domaine)` | tout ce que voit ce visiteur, ou un refus | à ce visiteur |
| `keepsakes.growth(domaine)` | étage de la façade, de 0 à 4 | à qui passe devant |
| `keepsakes.journal(domaine)` | souvenirs, du plus ancien au plus récent | aux gens de la maison seulement |

`growth` et `journal` ne vérifient pas qui demande : c'est au serveur réseau de respecter la dernière colonne. `showcase` le fait seul, et vaut mieux dans tous les autres cas.

`showcase` rend :

| Champ | Contenu |
|---|---|
| `id`, `offer`, `name`, `owner`, `guild` | domaine, modèle, nom choisi ou `null`, porteur, nom de la guilde ou `null` |
| `growth` | étage de la façade |
| `rooms` | pièce → lignes `place`, `rank`, `proof`, `by`, `at`, `name`, `kind`, `size` |
| `map` | `zones` et `regions` (`id`, `name`, `found`, `total`), ou `null` si la carte n'est pas accrochée |
| `book` | lignes `who`, `sign`, `at` |
| `notches` | lignes `who`, `level`, `at` |
| `journal` | lignes `kind`, `at`, `who`, `ref`, ou `null` pour un visiteur |

Les heures sont celles du jeu (`world.now`). `by` est la personne qui prête le souvenir dans un domaine de guilde. Ni or, ni sac, ni souvenir resté rangé n'y figure.

## Domaines de guilde

- Les preuves `boss` sont les victoires de la guilde. Toute personne qui a `decorate` peut les accrocher.
- Tout le reste est **prêté** par la personne qui l'accroche, à son nom. Si une autre personne range la pièce, le prêt garde son nom.
- Partir, être exclu ou dissoudre la guilde décroche ce qu'on avait prêté, et la ligne du journal qui en parlait. Signature et encoches restent ; la personne peut toujours les effacer.
- Chaque participant garde la preuve de ses victoires, même s'il part ou si la guilde se dissout.
- Tous les membres sont chez eux : ils gravent leur niveau, mais ne signent pas le livre d'or.

## Protections

- **Une seule réponse à la porte.** Pour lire, signer ou graver, maison inconnue, maison privée, enclos et blocage reçoivent « Cette porte est fermée ». Rien ne dit pourquoi.
- **Un blocage ferme la porte, dans les deux sens.** La règle est dans `Estates.can_enter`, et vaut donc aussi pour l'entrée dans la maison, même publique ou ouverte aux amis. Une personne bloquée ne peut plus suivre la carte, le livre d'or ni les encoches. Pour une guilde, le blocage compte avec chaque membre qui a le droit `build`. Un membre de la guilde reste chez lui, même bloqué.
- **Un signe par compte.** Les personnages d'un même compte ne signent qu'une fois par maison, et pas chez eux. Le deuxième est refusé au lieu de remplacer le premier : un remplacement montrerait à tous qu'ils sont la même personne.
- **Refus bon marché.** `home.show` vérifie la forme et la place de chaque ligne avant de lire la moindre preuve, et les preuves d'une personne se lisent sans parcourir les guildes.
- **Tout ou rien.** Une demande refusée ne laisse aucune trace.
- **Mémoire bornée.** Chaque liste d'une maison a un maximum dans les données. Par personne, les premières fois sont bornées par le nombre de zones, d'espèces et de chefs.
- **Noms.** Seuls des noms de personnages sont gardés, et seules les personnes qui peuvent entrer les lisent.

## Ce qu'Unreal devra faire

Rien de ceci n'existe encore.

1. Poser dans chaque modèle de maison des points d'accroche nommés d'après la place et le rang, par exemple `wall_0`. Les données disent combien, pas où.
2. Donner un objet visible à chaque preuve. Aucun modèle n'est fourni. Un cadre et un socle communs suffisent pour commencer.
3. Choisir le lierre et la sauge de la façade selon `growth`, cinq étages.
4. Reproduire `carry` en C++ et comparer les deux versions sur les mêmes cas, comme pour le combat.
5. Ne jamais décider côté client ce qui est à soi : le serveur refuse, l'écran montre la phrase.

## État à conserver

Description seulement : aucune sauvegarde n'est écrite, conformément à la décision du projet.

| Donnée | Clé unique | À garder |
|---|---|---|
| Premières fois | personnage, preuve | heure |
| Maison | domaine | nom, heure d'emménagement |
| Souvenirs exposés | domaine, pièce, place, rang | preuve, qui la prête, heure |
| Livre d'or | domaine, personnage | signe, heure, dans l'ordre |
| Premières fois de la maison | domaine, sorte (`shown`, `signed`) | rien d'autre : ni nom, ni heure |
| Encoches | domaine, personnage, niveau | heure, dans l'ordre |
| Journal | domaine, rang | sorte, heure, personnage, référence |

Étage de la façade, carte et autres preuves se recalculent.

## Limites connues

- Les places des maisons sans modèle 3D sont des propositions, à revoir avec chaque modèle.
- Une ligne effacée du journal n'est pas remplacée : si la première signature disparaît, aucune autre ne devient la première.
- Quand un meuble est retiré et que les autres bougent dans la même demande, le serveur ne peut pas savoir lequel est parti : il suit l'ordre de la liste.
- Un blocage vise un personnage, comme pour la voix et la banque. Un autre personnage du même compte peut encore entrer dans une maison ouverte.
- Un blocage n'empêche que d'entrer : faire sortir une personne déjà à l'intérieur reste à écrire dans le serveur réseau.
- Les encoches se comptent par personnage, pas par compte : chacun a son niveau, et le propriétaire choisit ses amis.
- Le débit des demandes refusées reste à limiter par le serveur réseau, comme pour toutes les commandes ([BANQUE.md](BANQUE.md)).
- Une monture unique qui s'en va emporte sa preuve. Si elle est déjà au mur, elle y reste jusqu'à ce qu'on la retire.
- L'étage d'avance peut se perdre si l'on efface des signatures ou des encoches. Le temps et l'absence, eux, ne font jamais reculer.
- Le serveur ne vérifie pas que la personne est devant la porte quand elle signe ou grave.
- Une preuve exposée peut révéler à un visiteur le nom d'un lieu qu'il n'a pas trouvé.
- Un nom de maison blessant ne peut pas encore être signalé par un joueur.
- Un départ de guilde parcourt tous les domaines. C'est sans effet en mémoire ; une vraie base voudra un index.

## Fichiers et vérification

| Fichier | Contenu |
|---|---|
| `design/data/keepsakes.json` | sortes, places, régions, signes, seuils |
| `tools/estate/keepsakes.py` | règles et lectures |
| `tools/estate/check.py` | `keepsake_problems` : toute place cite un meuble ou une maison qui existe, chaque zone a une région |
| `tests/estate/test_keepsakes.py` | règles, refus, tout ou rien, meubles déplacés, demandes au hasard |

```
python -m tools.estate.check
python -m unittest tests.estate.test_keepsakes
```
