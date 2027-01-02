# Interfaces d'AELYRA

Les écrans du jeu, hors HUD d'exploration et choix de la voie : journal, inventaire, demeure, domaines, marché, atelier, banque, montures, guilde, carte et réglages.

## Principe

Un écran est écrit une seule fois, en C++ portable. Il ne dessine rien : il dit « tel widget : tel texte, telle image, visible ou non ». Deux hôtes l'affichent, avec la même mise en page.

| Couche | Où | Rôle |
|---|---|---|
| Logique | `native/interface/*.h, *.cpp` | choix, parcours, textes, demandes ; sans moteur, sans exception ni RTTI |
| Mise en page | `tools/interface/ecrans/*.py` → `design/interface/*.json` | arbre de widgets UMG, en points de maquette (1536 × 864) |
| Unreal | module `AelyraRuntime`, dossier `Interface/` | construit les widgets de la fiche et applique les changements |
| Navigateur | `native/interface/preview/` | page d'essai : le même C++ en WebAssembly |

Règles qui tiennent les performances et la sécurité :

- **Rien ne tourne quand rien ne change.** `View` ne garde que les différences. Pas de Tick, pas de liaison évaluée à chaque image, pas de `ListView`.
- **Nombre de widgets constant.** Une liste est un groupe de cases fixes (`Ligne_00`, `Ligne_01`…) dont seul le contenu change quand on défile.
- **Aucune autorité.** Un écran émet des demandes, le serveur accepte ou refuse avec une raison en français, affichée telle quelle. Le verbe et les arguments sont ceux de `COMMANDS` dans `tools/estate/game.py`.
- **Aucune règle inventée.** Prix, frais, limites et noms arrivent par les données. L'écran peut griser un bouton, jamais décider à la place du serveur.
- Un geste qui coûte ou ne se défait pas demande une confirmation, qui montre le prix exact envoyé dans la demande.

## Écrire un écran

1. **Fiche** : `tools/interface/ecrans/<ecran>.py`, fonction `build()`, avec les pièces de `tools/interface/pieces.py` (`frame`, `grid`, `tabs`, `button`, `detail`, `search`, `purse`, `rail`, `slider`, `toggle`). Puis `python -m tools.interface.fiche`.
2. **Logique** : `native/interface/<ecran>.h/.cpp`, une classe dérivée de `Board` (`pieces.h`), une ligne dans `screens.cpp`. `draw()` récrit tout l'écran sans changer l'état ; `press`, `second`, `key`, `click`, `moved`, `wrote`, `confirmed` reçoivent les gestes. Les données entrent par des fonctions typées, que le jeu appelle ; `feed(quoi, json)` les remplit pour les essais et le navigateur, et refuse sans rien changer ce qu'elle ne comprend pas.
3. **Données d'essai** : `tools/interface/essais/<ecran>.py`, `ECRAN` et `build(lieux, voie)`, tirées de la partie commune `tools/interface/partie.py`, jouée par le serveur de référence.
4. **Page d'essai** : `native/interface/preview/essais/<ecran>.js`. `repondre(jeu, verbe, args)` y joue le serveur, avec les mêmes raisons de refus que `tools/estate`. Ce que plusieurs serveurs partagent (forme des demandes, noms, limite du trésor, limite d'envoi) est dans `preview/serveur.js`. `tests/interface` rejoue les mêmes demandes des deux côtés : une règle changée dans `tools/estate` doit donc changer ici dans la même pull request.
5. **Essais** : `native/interface/tests/<ecran>.cpp`, une ligne dans `tests/main.cpp`, et `tests/interface/test_<ecran>.py`.

### Noms

- Un groupe parcouru au clavier s'appelle `Mot`, ses cases `Mot_00`, `Mot_01`, et leurs parties `Mot_00_Nom`. Le nom du groupe ne contient pas de « _ ».
- Images : `UI/<nom>` (fichier `T_UI_<nom>`), `Icones/<objet>`, `Cartes/<zone>`. États d'un widget : ses `states`, choisis par `view.style`.
- `Avis` : dernière raison du serveur. `Fermer` : croix. `Aide_00`… : rappel des touches. `Dialogue…` : confirmation. Ils sont dans `frame`.

### Gestes

| Geste | Clavier | Manette |
|---|---|---|
| Se déplacer | flèches, ZQSD | croix, stick gauche |
| Valider | Entrée, Espace | A |
| Retour, fermer | Échap | B |
| Onglet précédent, suivant | A, E | LB, RB |
| Page | Page haut, Page bas | LT, RT |
| Action secondaire (`Alt1`, clic droit, appui long) | F | X |
| Chercher (`Alt2`) | R | Y |
| Troisième action (`Alt3`) | Suppr | R3 |

Tout doit pouvoir se faire au clavier seul, à la manette seule, à la souris et au doigt. Le stick droit fait défiler le texte marqué `stick`.

### Surface à explorer

Une carte se glisse et s'agrandit : son widget porte `clip` et `explore` dans la fiche, et l'écran reçoit `explore(widget, x, y, dx, dy, zoom)`, en points, depuis le coin du widget. Molette, glisser, pincement et stick droit y passent tous ; l'écran borne la vue. Juste avant un clic, l'hôte appelle `explore` avec `0, 0, 1` : l'écran sait alors où est le pointeur. `view.size(widget, l, h)` change la taille d'une image, sans toucher à sa place.

### D'un écran à l'autre

`ask("ouvrir_ecran", {"<Ecran>", …})` ouvre un autre écran. Les valeurs qui suivent son nom disent quoi y montrer : la page les pose dans `jeu.vise`, que l'écran ouvert lit une fois et donne à `feed("montrer", …)`.

| Demande | Ce qui s'ouvre |
|---|---|
| `Atelier recette <recette>` | cette recette, même hors de portée |
| `Atelier matiere <objet>` | tout ce que l'on fabrique avec |
| `Atelier objet <objet>` | la trempe de cette pièce |
| `Marche acheter <objet>` | le comptoir si le port en vend, sinon les ventes des autres |
| `Marche vendre <objet>` | cet objet du sac, prêt à mettre en vente |
| `Carte <zone> <quête>` | la carte, là où la quête attend |

Le passage vers l'atelier est le même partout : `to_workshop(objet)` (`pieces.h`) rend le texte du bouton et la demande, ou rien si l'atelier n'a rien à en dire. Dans Unreal, `ouvrir_ecran` n'ouvre encore que le journal, l'inventaire et les réglages, et ne transmet pas ces valeurs.

### Écran posé sur le monde

La demeure se décore dans la vraie salle, sans fenêtre. Trois pièces de `Screen` et de `Board` servent à cela, et restent sans effet ailleurs :

- `scene()` rend en JSON ce que le monde doit montrer : salle, meubles, pièce en main, point de vue. Le jeu lit plutôt les fonctions typées (`Home::sights`, `look`, `camera`). La page d'essai le reçoit seulement quand il change.
- Le jeu rend ce que vise la souris, en mètres depuis le milieu de la salle, x vers la droite et z vers le fond : `Home::aim(x, z, rang)`, `aim_away()`, `lift(rang)`, `release()`.
- `leave()` décide si l'écran peut se fermer, par exemple quand rien n'est validé. `wheel()` reçoit la molette au-dessus du monde.

Tant que la souris ou le doigt tient un meuble, la caméra ne le suit pas : le sol fuirait sous lui.

### Mouvements

Deux gestes suffisent, écrits dans la fiche, jamais dans le C++ de l'écran :

- `widget.enter(after, ms, x, y, scale)` : le widget arrive en fondu, depuis un décalage ou une échelle, à chaque fois qu'il redevient visible. `after` échelonne les arrivées.
- `widget.pulse(ms, low)` : il respire entre une opacité basse et pleine, une seconde au moins par battement.

Un widget animé n'a ni opacité, ni rotation, ni état qui en porte une : le mettre dans un `overlay` qui, lui, est animé. Le calcul est dans `layout.cpp` (`pose`), commun aux deux hôtes. « Mouvements réduits » supprime les deux. Dans Unreal, un minuteur ne tourne que tant que quelque chose bouge. `relire.mjs --vif 1` laisse jouer les entrées ; sans lui, la page est relue immobile.

### Écran posé sur le jeu

Une annonce passe au-dessus du jeu sans prendre la main. `fiche.overlay_screen` fait une fiche sans décor, sans fermeture ni souris, marquée `floats` : l'hôte l'affiche sous les fenêtres et ne lui donne jamais les gestes.

### Accessibilité

- Une couleur ne porte jamais seule une information : signe, forme ou mot en plus.
- Aucun texte sous 14 points de maquette ; texte courant à 17.
- Un texte long passe à la ligne ou finit par « … », et reste lisible en entier quelque part.
- Taille du texte : 100, 115 ou 130 %. Un texte de plus de 16 points grandit comme un texte de 16, pour que les titres ne débordent pas. Essayer un écran neuf aux trois tailles.

### Atelier

L'écran lit les recettes, les gestes et les trempes avec `CraftBook` (`native/zone/craft.h`), le code du serveur de zone : il se compile avec `native/zone/craft.cpp`. `native/interface/crafts.h` n'y ajoute que ce qu'il faut savoir avant de demander : la raison d'un refus, le rang encore possible, le prix de la prochaine trempe. `tests/interface/test_atelier.py` joue les mêmes demandes au serveur de référence et à la page d'essai, et garde des mondes témoins que l'essai natif compare à l'écran.

Les fiches ne sont pas écrites à la main. `tools/interface/catalogue.py` tire de `design/data` ce que fait un objet (`text`), où le trouver (`origin`), la recette qui en fabrique (`made`) et ce que l'on fabrique avec (`serves`) ; `about(catalogue, objet)` met ces phrases en ordre. Une règle nouvelle que personne ne décrit fait échouer `tests/interface/test_catalogue.py`.

Les cinq coutures de la trempe sont celles que la matière brode sur les armes : mêmes points, mêmes couleurs. `tests/interface/test_coutures.py` compare les deux dessins.

### Réglages

`design/interface/tables/reglages.json` décrit chaque réglage et chaque action une seule fois : clé, nom, aide, valeurs, départ, dépendance, variable Unreal. `python -m tools.interface.reglages` la vérifie. Ce sont des préférences de l'appareil, aucune demande ne va au serveur. L'hôte reçoit `regler clé valeur` (appliquer et garder), `essayer clé valeur` (appliquer sans garder), `capturer clavier|manette|""` (écouter la prochaine touche), puis redonne toujours les valeurs en vigueur : l'écran n'affiche que cela. Pendant un essai (`trying()`), l'hôte continue d'appeler `clock()`, et rend lui-même l'ancien affichage si l'écran disparaît.

## Dans Unreal

**État : compilé dans Unreal 5.9, jamais encore affiché à l'écran.** `UAelyraEcrans` (sous-système du joueur local) ouvre et ferme les écrans ; `UAelyraEcran` construit la fiche en widgets UMG et applique les changements. Le jeu fournit aujourd'hui les données du journal et de l'inventaire ; Réglages n'attend rien du serveur ; les autres écrans attendent que leurs commandes existent sur le serveur C++.

- **Fichiers livrés**, copiés par `pack_plugin.py` depuis `design/interface` : fiches, `tables/`, `catalogue.json`, `images.json` et `polices/`. La construction s'arrête si l'un des trois derniers manque.
- **Catalogue et images** : `python -m tools.interface.images --kit DOSSIER --images DOSSIER` écrit `catalogue.json` (noms et textes tirés de `design/data`) et `images.json` (taille, débord, étirement, nom de texture). `--verifier` échoue si une image demandée manque, si une image ne sert plus ou si le catalogue n'est plus à jour. À relancer après tout changement de `design/data`.
- **Textures** : `tools/interface/unreal/importer.py`, à lancer dans l'éditeur, importe les PNG dans `/Game/Aelyra/Interface` en BC7, groupe UI, sans streaming. Une image déjà importée et inchangée est sautée. C'est un outil de l'éditeur : rien n'y passe en Python dans le jeu.
- **Polices** : Alegreya (SIL Open Font License, `design/interface/polices/OFL-Alegreya.txt`), en quatre graisses. L'espace fine insécable U+202F, présente dans nos nombres et nos textes, manque à la version d'origine : `tools/interface/polices.py` l'ajoute.
- **Demandes** : l'hôte dit à l'écran, par `verbs()`, ce que le serveur sait faire. Une autre demande n'est pas envoyée, et l'écran répond « Pas encore possible dans cette version du jeu ». Un écran peut aussi cacher ce qui en dépend avec `can(verbe)`.
- **Réglages** : `UAelyraReglages` (sous-système du joueur local) lit la table, applique à Unreal et garde les choix dans `GameUserSettings.ini`, section `Aelyra.Reglages`. Il n'écrit qu'à la fermeture de l'écran ou du jeu, et seulement ce qui vient d'être réglé ; il relit ces lignes à chaque ouverture, car deux joueurs locaux les partagent. Une ligne abîmée rend la valeur de départ. Les règles sont dans `native/interface/host/preferences`, comparées à `reglages.py` par `host_test.cpp`. L'écran s'ouvre par Échap, Menu ou P (P seule dans l'éditeur, où Échap arrête l'essai), et par `Open("Reglages")` depuis un Blueprint.
- **Niveaux d'image** : `engine/Aelyra/Config/DefaultScalability.ini` tient ce que promettent les textes de la table (herbe clairsemée, ombre simple…), là où les niveaux d'Epic feraient autre chose. Aucune valeur n'est mesurée. `pack_plugin.py` ne le copie pas : un autre projet doit le reprendre dans son propre dossier `Config`.
- **Rendre un réglage actif** : dans `AelyraReglages.cpp`, l'appliquer et le passer de `Later` à `Applied`. Tant qu'il est dans `Later`, il se voit fermé, avec sa raison. Le reste du jeu lit une valeur avec `GetValue` ou `IsOn`, et s'abonne à `OnApplied`.
- **Touches** : le jeu déclare chaque geste avec la touche de départ de la table ; `UAelyraReglages` le reconnaît à cette touche, puis récrit le contexte avec celle que la personne a choisie. Un nouveau geste devient donc réglable sans autre code : `AAelyraPlayerController` confie son contexte aux réglages dès qu'il l'a rempli. Les signes de la rangée des chiffres d'un AZERTY (`touches.azerty`) valent le chiffre : les deux dispositions marchent ensemble. Un texte qui nomme une touche la demande à `GetKeyLabel("interagir", bPad)`, comme le fait `AelyraHUD` avec l'appareil qui a servi en dernier (`UsesPad`) : écrite en dur, elle serait fausse au premier changement.
- **Noms** : `FName` oublie la casse dans un jeu empaqueté. Les identifiants passent par `AelyraNative::ToStd` et `Spelled`, jamais par `ToString()`.

## Vérifier

```
python -m tools.interface.fiche --check
python -m tools.interface.donnees /tmp/donnees
g++ -std=c++17 -Wall -Wextra -Werror -fno-exceptions -fno-rtti -O1 -Inative $(ls native/interface/*.cpp | grep -v web_api) native/interface/tests/*.cpp native/zone/craft.cpp -o /tmp/interface_test
/tmp/interface_test design/interface /tmp/donnees
python -m unittest discover -s tests/interface -t .
```

Le test natif refuse tout texte, image ou état qui vise un widget absent de la fiche ou un style inconnu, vérifie qu'un second rafraîchissement ne change rien, et joue des milliers de gestes au hasard sur chaque écran.

La CI (`interface-validation.yml`) fait la même chose sur trois voies, une fois de plus avec les contrôles de mémoire, et compare ce que `native/interface/host` tire de l'état du jeu aux règles de référence.

La page d'essai demande les images, qui ne sont pas dans le dépôt :

```
pip install ziglang==0.17.1 pillow fonttools brotli
python -m tools.interface.essai SORTIE --kit DOSSIER_DU_KIT --images DOSSIER_DES_IMAGES
```

**La page d'essai n'est pas le jeu.** Elle montre la mise en page, les textes, les gestes et la logique. Les couleurs, le lissage du texte et le coût d'affichage se mesurent dans Unreal.
