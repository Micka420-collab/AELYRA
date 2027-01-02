# Le jeu en C++ dans Unreal

Base de code des déplacements, des combats et des interactions, pour Unreal 5.9. Elle remplace le prototype en Python, qui ne fonctionne que dans l'éditeur. La première tranche va de l'arrivée d'un joueur jusqu'au coffre : se déplacer, combattre avec chacune des cinq classes, parler à une personne, ouvrir une porte et un coffre.

## Qui décide de quoi

| Couche | Dossier | Rôle |
|---|---|---|
| Règles de combat | `native/combat` | Référence, inchangée. Coups, soins, états, postures, tactique des créatures |
| Quêtes et dialogues | `native/story` | Portage du moteur Python `tools/story`, comparé réponse par réponse |
| Zone | `native/zone` | Réunit les deux dans un lieu : corps, camps, objets, butin, bourse, atelier, défaite, demandes des joueurs |
| Unreal | `engine/Aelyra/Plugins/Aelyra` | Positions, murs, chemins, réseau, touches, affichage |

Les trois premières couches ne connaissent pas Unreal. Elles s'essaient en quelques secondes sur n'importe quelle machine, et un serveur pourrait les utiliser sans moteur 3D.

Le serveur décide de tout. Un joueur n'envoie que des intentions : ses pas, « je frappe avec la technique 3 cette cible », « j'ouvre ce coffre ». Vingt fois par seconde, le plugin donne à la zone les positions vues par Unreal, la zone avance d'un pas, puis le plugin recopie l'état vers les joueurs. Aucune valeur de règle n'est écrite dans le plugin : tout vient de `design/data`.

## Ce qui est pris à Unreal, et pourquoi

| Système | Choix | Raison |
|---|---|---|
| [Character Movement](https://dev.epicgames.com/documentation/en-us/unreal-engine/understanding-networked-movement-in-the-character-movement-component-for-unreal-engine) | Retenu | Prédiction, correction et rejeu des pas sont éprouvés. La course, l'esquive et les élans y sont ajoutés comme des pas enregistrés, pour partir sans attendre le serveur |
| [Mover](https://dev.epicgames.com/documentation/en-us/unreal-engine/comparing-mover-and-character-movement-component-in-unreal-engine) | Écarté pour l'instant | Successeur annoncé, encore expérimental en 5.9 |
| Gameplay Ability System | Écarté pour les règles | Il faudrait réécrire recharges, états et dégâts une seconde fois, alors que `native/combat` fait référence et que l'équilibrage se mesure avec. Deux sources finiraient par diverger |
| Navigation et évitement | Retenus | Les créatures choisissent leur proie dans les règles, Unreal trouve le chemin |
| StateTree | Plus tard | Utile pour la journée des habitants. La tactique des créatures est déjà dans les règles |
| Motion Matching | Côté animation | Ne change rien aux règles. `UAelyraAnimInstance` donne les valeurs dont il a besoin |
| Enhanced Input | Retenu | Les touches se déclarent en C++, sans fichier de contenu à créer, et chaque action garde son nom le jour où un écran permettra de les changer |

## Déplacement prédit

Le personnage bouge chez son joueur sans attendre, et le serveur refait chacun de ses pas. Les deux doivent utiliser la même allure au même pas, sinon le joueur est ramené en arrière.

- **Ce que le joueur décide** (course, esquive) voyage dans ses pas. Tous les pas d'une esquive la portent avec son numéro : si le premier paquet se perd, le suivant la fait partir. Le serveur la juge une seule fois ; s'il refuse, il le dit et le joueur l'efface.
- **Ce que les règles décident** (ralenti d'une incantation, entrave, projection, charge) part du serveur sous forme d'ordre numéroté. Le joueur l'applique au début d'un pas, et ce pas en porte le numéro. Le serveur l'applique donc au même pas que lui, sans recul visible malgré le retard du réseau.
- **Contre la triche** : un joueur qui ne répond pas à un ordre a 0,35 seconde, puis le serveur l'applique seul. Une allure inventée chez le client ne change rien chez le serveur. Au-delà de 0,35 seconde d'aller-retour, un ordre peut donc provoquer un petit recul.
- **Les ordres gardent leur écart.** Un ralentissement de 0,3 seconde dure 0,3 seconde des deux côtés, même si le début et la fin arrivent ensemble. Un client modifié ne peut rogner qu'environ 0,1 seconde, la marge laissée aux joueurs dont les images sautent. Un ralentissement plus court que cela peut donc lui échapper.
- **Une projection va au bout.** Une esquive demandée en plein vol est refusée, et un client qui n'envoie plus aucun pas est projeté comme les autres. L'esquive qui la suit dans le même pas ne la raccourcit pas non plus, quel que soit l'âge que le client lui donne.
- **Une image de plus de 125 millisecondes** est recalée une fois par Unreal, qui compte alors moins de temps chez le joueur que chez le serveur : 22 cm mesurés pour une image de 300 millisecondes, au pas ralenti.
- **Contre une horloge accélérée**, Unreal a un contrôle en deux réglages, éteints par défaut : `bMovementTimeDiscrepancyDetection` voit l'écart, `bMovementTimeDiscrepancyResolution` le corrige. Il faut les deux. Le projet du dépôt les allume dans `Config/DefaultGame.ini` ; un autre projet doit reprendre cette partie. Le plugin et l'outil de copie préviennent si elle manque.

- **Une technique part sans attendre.** Le corps de celui qui appuie commence son geste tout de suite ; le serveur juge, et s'il refuse, le geste s'arrête et l'écran dit pourquoi. Aucun dégât, aucun coût et aucune recharge ne se décident chez le joueur.
- **Une touche pressée un peu trop tôt compte.** Elle est gardée le temps écrit dans `realm.json`, puis rejouée une seule fois. Un saut demandé juste après avoir quitté un bord part encore, et un saut demandé juste avant de toucher le sol part à l'arrivée.

Le serveur place lui-même la caméra de chaque joueur : un client ne peut pas se faire envoyer ce qui se passe ailleurs sur la carte.

## Où brancher les animations, les effets et les écrans

- **Animations** : `UAelyraAnimInstance` fait bouger le corps toute seule, ou termine un Blueprint d'animation qui en dérive (voir « Le corps »). Elle dit aussi ce qui se passe : vitesse, course, chute, élan, garde, geste montré et sa seconde, pied qui porte.
- **Effets et sons** : remplir un `UAelyraPresentation`, une table « fait » → montage, effet, son. `damage.fire` se cherche avant `damage`. Rien n'est joué si la table est vide.
- **Posture** : `Poise` va de 0 à 100 ; à 100, la créature s'ouvre jusqu'à `OpenUntil`, et `IsOpen()` le dit à tous. L'écran d'essai la montre sous la vie de la cible, en or quand elle est ouverte.
- **Zones de danger** : `UAelyraCombatComponent.Casting` donne la technique en préparation, son début, sa fin, sa direction et l'endroit où elle tombera ; `Grounds` donne les sols qui agissent encore, y compris à un joueur arrivé après.
- **Créatures** : une classe par créature dans Paramètres du projet > Jeu > AELYRA, ou, sans Blueprint, une ressource `UAelyraBeast` dans `Beasts` (voir « Les bêtes »).
- **Objets d'une carte** : poser `UAelyraInteractableComponent` sur un acteur dont la case Replicates est cochée, ou lister le lieu dans `design/data/places.json`.
- **Écrans** : `UAelyraProfileComponent` (sac, or, quêtes, dialogue) et `UAelyraCombatComponent` (vie, endurance, recharges). L'écran d'essai `AAelyraHUD` est fait pour être remplacé.
- **L'heure et le lieu** : `AAelyraGameState::Get(this)` donne `ServerUtc()`, l'heure du serveur en secondes, à lire à chaque image pour le ciel, la nuit, les habitants ou la musique. Elle vaut zéro tant qu'elle n'est pas arrivée, et la zone lit la même. `ToWorld` et `FromWorld` passent d'une carte d'Unreal aux mètres du monde d'Oréa, et `ZoneAt` dit dans quelle zone on est. Chaque carte se déclare dans Paramètres du projet > Jeu > AELYRA : `Maps=(("L_Quai", (Origin=(X=…,Y=…,Z=…),Yaw=…,Zone="orea_quay")))`. Un projet qui a sa propre partie doit lui donner `AAelyraGameState`, ou une classe qui en dérive.

## Entrer en jeu

Un personnage a un **héros** et une **école**. Le héros (`blade`, `axe`, `staff`, `necromancer`, `bow`) est son corps, choisi une seule fois ; l'école suit l'arme portée et change en jeu, hors combat. Le modèle suit le héros, l'arme suit l'école.

- **Choisir** : avec `bChoose=True` dans `DefaultGame.ini`, section `[/Script/AelyraRuntime.AelyraGameMode]`, ou quand l'écran d'accueil ouvre le monde avec `?Choose`, un joueur n'a pas de corps tant que `UAelyraProfileComponent::bChoosing` est vrai. L'écran d'accueil appelle `Enter(héros, voie, nom, apparence)` et reçoit la réponse par `OnReply`, verbe `enter`, avec une phrase à montrer et un code. Sans ce réglage, tous entrent avec la fiche d'essai. Hors d'un jeu livré, `?Class=` dans l'adresse passe le choix.
- **Le nom** est mis au propre (espaces, apostrophe, première majuscule) ou refusé : trop court, trop long, signes, déjà porté dans l'histoire, pris ou trop proche d'un autre. Le serveur ne change jamais un nom en silence.
- **Revenir** : un personnage que la zone connaît déjà revient tel qu'il était, quoi qu'on demande.
- **Se montrer** : `AAelyraCharacter::Guise` réunit héros, école et apparence chez tous ceux qui voient le personnage. `OnLook` sonne une fois par changement, les trois ensemble. Tant que la table des apparences n'est pas dans le dépôt, seule l'apparence d'origine est acceptée.
- **Attendre ne montre rien** : sans corps, un joueur ne peut ni se dire ailleurs, ni regarder par les yeux d'un autre.
- **Changer de zone** : `Realm::depart` retire un personnage déjà sorti, avec sa fiche, ses quêtes, son sac, son coffre, son or et ses recharges ; `Realm::settle` l'installe dans l'autre zone. Il n'existe jamais en double, et un refus le laisse entier entre les mains de l'hôte.

## Le corps

Le squelette est celui du mannequin d'Unreal, 89 os ; les héros d'AELYRA auront le même. Le calcul est en C++ sans moteur, essayé hors d'Unreal, puis posé sur les os par `UAelyraAnimInstance`.

- **Les gestes** viennent des fiches de `design/vfx/gestes` et `design/vfx/postures`, celles que l'outil `tools/vfx/gestes.py` écrit et dessine. `native/gesture` les relit et donne la même pose que l'outil : l'essai `tests/vfx/test_gestes_natifs.py` compare les deux. Le moment du coup est toujours celui des données de combat ; la préparation s'étire ou se resserre pour tomber juste.
- **Un seul corps** (`gesture/performer.h`) réunit repos, garde, marche, course, gestes, esquive, saut, chute, coup reçu et mort, sans coupure de l'un à l'autre. Un geste interrompu se fond dans la suite.
- **Les appuis** (`native/body`) : un pied posé ne glisse pas, suit la pente et monte les marches ; le bassin descend quand il le faut. Chaque pied cherche le sol par de courts rayons, jusqu'à 35 mètres de la caméra (`FeetRange`).
- **Le poids** : le corps penche en freinant et en tournant, plie à l'atterrissage, recule sous un coup selon sa force et son sens. Cela ne se voit que sur le corps : la position, les touches et les dégâts n'en dépendent jamais.
- **Rien ne traverse le corps** : les poignets s'écartent des jambes, du buste et de la tête, puis la main tourne pour que l'arme passe à côté. Il reste moins de 3 cm d'arme et de 1 cm de bras, mesurés sur toutes les techniques, à l'arrêt et en marchant.
- **Les avant-bras** : une main ne se tord pas de plus de 85 degrés au bout du bras. Au-delà, le coude tourne autour de la ligne de l'épaule au poignet, ou la main si elle ne tient rien, et il s'arrête avant le corps et avant l'arme. Ni le poignet ni l'arme ne bougent. Il reste 5 à 6 images sur 100 au-delà de 100 degrés en marchant et en frappant, 15 à terre.
- **La mort** : après `FallAfter`, le corps tombe sous la physique d'Unreal, chez chaque joueur seulement ; il se relève en un fondu. La place du personnage pour le serveur ne change pas. Certains modèles ont un volume sur l'os posé au sol, à demi enfoui : il suit sans rien toucher, sinon il lancerait le corps en l'air.
- **Le modèle** de chaque héros et **l'arme** de chaque école se choisissent dans Paramètres du projet > Jeu > AELYRA, `Models` et `Weapons`, sans Blueprint : `Models=(("blade", "/Game/….…"),("axe", "/Game/….…"))`. Ils se chargent sans arrêter l'image. L'arme suit l'os `WeaponBone`, Z vers la pointe et X vers le tranchant ; quand le corps tombe, elle reste dans la main. Un jeu empaqueté ne prend que ce que la cuisson connaît : ajouter leurs dossiers à `DirectoriesToAlwaysCook`.

Le joueur n'attend jamais le corps : le calcul regarde ce que le jeu a décidé et le montre.

## Les bêtes

Un homme se bat avec des gestes calculés ; une bête a son squelette et ses animations à elle. Une ressource `UAelyraBeast` les réunit, et `Beasts=(("keel_crab", "/Game/….…"))` la donne à la créature, dans Paramètres du projet > Jeu > AELYRA. `AAelyraBody::Become` fait de même depuis un Blueprint.

| Champ | Contenu |
|---|---|
| `Mesh` | le maillage, X devant, Y à droite, Z en haut, l'origine au sol |
| `Idle`, `Walk`, `Run`, `WalkSpeed`, `RunSpeed` | sur place ; les vitesses, en cm/s, sont celles où la marche et la course ont été faites |
| `Paws`, `Tilt` | de son milieu à ses pattes, devant et de côté (zéro : le rayon de sa capsule) ; part de la pente que prend son corps, 1 pour ce qui a plusieurs pattes, près de 0 pour ce qui se tient debout |
| `Hit` | sursaut, ajouté par-dessus le reste, additif ou non |
| `Death` | la dernière image se garde ; sans elle, le corps tombe selon son poids |
| `Attacks` | par attaque (`ca_…`) : l'animation, et la seconde où elle touche. Zéro : la préparation écrite dans `creature_combat.json` |
| `Parts` | maillages à part, par exemple une chaîne lancée : le maillage, la courbe de la bête qui le montre au-dessus de 0,5, et son animation par attaque |

- **Le coup touche quand la règle frappe.** La préparation se joue plus vite ou plus lentement selon ce que le serveur annonce, sans rien couper, et l'horloge du réseau qui tremble ne fait jamais revenir le geste en arrière.
- **Un geste brisé ne va pas jusqu'au coup** : il s'arrête où il en est et s'efface en moins d'un cinquième de seconde.
- **Les pattes ne glissent pas**, de 2 cm/s à une course plus vive que l'animation. Sous la moitié de sa marche, la bête raccourcit ses pas ; quand elle pivote sur place, elle marche.
- **Son corps suit le sol** : sur une pente, ses quatre coins restent à moins de deux millimètres du sol, même en courant ou en tournant ; dans un escalier, elle monte comme sur une rampe ; au bord du quai, elle reste droite. Cela coûte quatre rayons par bête, et rien au-delà d'une cinquantaine de mètres de l'œil.
- **Une attaque qui avance** reste sur place dans l'animation : la distance vient d'un effet `dash` de `creature_combat.json`, que le serveur applique pour tous dans le quart de seconde qui suit le coup.
- **Un maillage à part est une image**, sans collision : il suit la racine de la bête et joue la même seconde qu'elle.

Le calcul est dans `native/gesture/beast.cpp`, sans moteur ; `UAelyraBeastAnim` lit et mêle les animations hors du fil de jeu. Aucun Blueprint d'animation n'est nécessaire.

## Touches

ZQSD pour marcher, Espace pour sauter, Maj pour courir, A pour esquiver, E pour agir, Tab pour changer de cible, clic gauche et 1 à 8 pour les techniques, X et L pour celles de la voie, W pour la fiole de la ceinture. V passe la vue de l'épaule aux yeux du personnage, H masque l'interface, J ouvre le journal et I l'inventaire. F est le second geste d'un lieu : tout reprendre dans un coffre ouvert, suivre la quête d'une personne ou ne plus la suivre. La rangée des chiffres répond sur un clavier français comme sur un clavier anglais.

Près d'un mur, d'un pilier, d'une caisse ou sous un plafond, les mains et l'arme restent devant (`Performer::brace` et `shelter`, dans `native/gesture/performer.cpp`). Face au mur, la main recule d'abord ; de biais, l'arme se couche le long de lui ; dos au mur, elle se dresse ou traîne du côté de la main au lieu de passer par le corps. Un buste qui se penche trop recule, les pieds où ils étaient. Un escalier n'est pas un mur : au-dessus, il recule. Cela ne change que ce qu'on voit : les coups restent ceux du serveur. L'arme qui racle dit où et à quelle vitesse (`Show::rub`), pour les étincelles et le bruit. Mesuré dans sept décors serrés (`walls_test`), au pire endroit donc : l'arme entre de plus de 2 cm dans un mur sur 1,7 % des images d'un coup au lieu de 26 %, les mains sur 1,1 % au lieu de 10,5 %. Dans un plafond bas ou coincé dans un angle, un grand coup mord encore. Passé vingt mètres (`WallRange`), ou en terrain découvert, aucun rayon ne part.

La tête suit celui que son joueur désigne, ou que vise son dernier geste (`Performer::face`) : on voit ainsi à qui une créature en veut avant que son coup parte. La nuque s'arrête à 75 degrés et renonce passé l'épaule. Dans les techniques, les yeux sont sur la cible 82 % du temps, contre 1 % sans cela. Une scène ou un dialogue impose un regard par `UAelyraAnimInstance::Attention`.

La caméra (`native/camera/rig.{h,cpp}`, branchée par `UAelyraCameraArm`) répond à l'image même quand on tourne le regard, et n'adoucit que ce qui vient du sol : une marche ou une bosse la fait monter en douceur, jamais de plus de 45 cm de retard. Un mur la ramène aussitôt devant lui, et elle recule ensuite sans sauter. Un pilier fin qui passe derrière soi ne la fait pas bouger, ni un autre joueur, ni un corps à terre. Devant une créature géante elle prend du recul, et la course ouvre un peu la vue. « Réduire les mouvements » retire la traîne et l'ouverture. Elle ne se calcule que pour son propre joueur : ni le serveur ni les corps des autres ne la paient. Les effets la secouent par `UAelyraCameraArm::Shake`, à redonner à chaque image ; une secousse ne l'envoie jamais dans un mur. L'essai `rig_test` la promène dans 400 mondes tirés au hasard, et `Aelyra.Camera` dans Unreal.

À la manette, le manche gauche dose l'allure et le droit tourne la caméra, à la même vitesse à toute cadence. Les boutons viennent de la table des réglages, `design/interface/tables/reglages.json`, et chacun peut les changer en jeu : le code n'en écrit aucun. Une pression lance la course ; lâcher le manche l'arrête. Au clavier, la personne choisit de tenir la touche ou de la basculer.

Pendant une conversation ou devant un coffre ouvert, les touches des techniques 1 à 8 donnent les réponses dans l'ordre. L'écran d'essai montre la touche de l'appareil qui a servi en dernier. Le repos des manches, la vitesse et la finesse de la caméra se règlent dans `DefaultGame.ini`, section `[/Script/AelyraRuntime.AelyraPlayerController]` : `PadDeadZone`, `PadYaw`, `PadPitch`, `PadCurve`.

X et L répondent dès le niveau 1. Une technique d'aide ne vise jamais une créature : elle va au joueur choisi ou, à défaut, à celui que l'on regarde ; sans personne, ou si un mur ou un étage les sépare, elle est pour soi. Un joueur à terre ne compte que pour la technique qui relève, et il passe alors avant les autres. À l'inverse, choisir un joueur pour le soigner n'empêche pas de frapper : le coup va à la créature devant soi.

## Ceinture

Un personnage porte une fiole et un remède, et boit chacun une fois par combat ; la ceinture se regarnit quand le combat est fini depuis quelques secondes. Le serveur décide de tout : ce qui est porté, ce qui reste, le délai de vingt-quatre heures des fioles les plus rares. L'écran lit `UAelyraCombatComponent.Belt` : la fiole, le remède, ce qu'il en reste dans le sac, s'ils sont encore à boire, la fin de leur recharge, et la garde en cours avec sa fin. Changer de fiole ou de remède passe par la demande `belt` ; boire une garde, hors combat, par la demande `drink`. Les règles sont celles de [FIOLES_ET_PLATS.md](FIOLES_ET_PLATS.md).

## L'arbre de compétences

Les règles sont celles de [COMPETENCES.md](COMPETENCES.md) ; le plugin n'en recopie aucune. L'écran lit `UAelyraProfileComponent` : `Trees`, l'arbre de chaque école, un chiffre par point, et `Talents(école)`, celui d'une école, de celle en main si l'on n'en dit aucune ; `FreeTalents()`, les points gagnés et pas encore posés ; `RefuseTalents(arbre)`, la phrase que dirait le serveur, vide s'il accepterait. La demande est `Request("weave", {école, arbre entier})`. L'inventaire, la barre des techniques et l'endurance affichée comptent l'arbre comme le serveur, par `Built()`, la fiche complète du personnage. L'écran de l'arbre, `Competences`, s'ouvre par C, ou par LT et croix droite ; [INTERFACES.md](INTERFACES.md) le décrit. L'écran d'essai rappelle les points à coudre.

## Tomber, et partir

Loin des villes, qui tombe et se réveille au refuge laisse sur place ce qu'il portait, noué dans son manteau. Les règles sont celles de [MORT_ET_FUSEES.md](MORT_ET_FUSEES.md), et `native/zone/falls.cpp` donne les mêmes résultats que la référence en Python. Rien ne tombe tant qu'un compagnon peut encore relever la personne.

L'écran lit `UAelyraProfileComponent` : `Risk`, ce que l'on perdrait à l'endroit où l'on est ; `Bundles`, les baluchons que l'on a le droit de dénouer, les siens où qu'ils soient et ceux des autres à moins de 80 m ; `KnotUntil`, l'heure où cède le nœud que l'on défait. La touche pour agir commence à dénouer ; bouger, frapper ou recevoir un coup lâche le nœud, et le jeu dit pourquoi. Chaque baluchon n'existe que sur l'écran de qui peut le prendre. Il est fait de volumes simples : un Blueprint enfant de `AAelyraBundleProp`, choisi dans les réglages (`Bundle`), y met son modèle et ses effets. Les faits `bundle`, `seal`, `untie`, `loosen` et `untied` arrivent comme les autres par `OnCue`.

Couper sa connexion en plein combat n'ouvre pas de sortie. Le corps reste là sans personne, garde son poids, montre « (absent) » après son nom, et ne s'en va qu'après vingt secondes de calme. S'il tombe avant, son baluchon reste. La personne qui revient à temps reprend ce corps, où il est et aussi blessé (`AAelyraGameMode::SpawnDefaultPawnFor`).

## Essayer

Hors d'Unreal, depuis la racine du dépôt :

```
python -m unittest discover -s tests/zone -t .
python -m unittest discover -s tests/story -t .
```

`.github/workflows/zone-validation.yml` lance en plus `realm_test` (la tranche entière avec les cinq classes), `guard_test` (triche, quêtes, bourse, données abîmées), `rules_test` (une règle, un essai), `promises_test` (ce que la zone promet à chaque joueur : gains versés une fois, potions, corps, sol, nouvelles, données incohérentes), `belt_test` (fioles, remèdes et gardes), `craft_test` (fabrication, démontage, trempe et ouvrage soigné), `falls_test` (tomber, dénouer, partir en plein combat), `body_test`, `gesture_test`, `performer_test` (pieds, pentes, escaliers, gestes, ce qui traverse le corps) et `walls_test` (mains et arme près des murs), `beast_test` (chaque attaque de chaque créature, pressée, ralentie, brisée ; pattes posées), `aim_test` et `beats_test` (visée, suite des gestes), `techniques_test` (les quarante techniques, à chaque rang et avec chaque mutation, mesurées contre les données ; les quinze départs ; la touche pressée en avance ; les gestes), avec g++, Clang et les détecteurs d'erreurs de mémoire. La mesure de charge ne tourne qu'avec g++.

Dans Unreal 5.9 : ouvrir `engine/Aelyra/Aelyra.uproject` (compilateur : Visual Studio 2022). Sans carte, le serveur pose un sol d'essai, deux personnes, un établi, une porte, un coffre et trois crabes. Les essais automatiques s'appellent `Aelyra.*` dans la fenêtre Session Frontend ; ceux du réseau font tourner un serveur et deux joueurs, avec du retard, des paquets perdus et des images qui sautent. `Aelyra.Terrain` monte et descend pentes et escaliers, saute et esquive ; `Aelyra.Baluchon` tombe, revient et dénoue ; `Aelyra.Trame` coud neuf points, compare la règle, l'écran et la barre de vie, puis reprend tout ; `Aelyra.Competences` ouvre l'écran de l'arbre au clavier et à la manette, y coud des points à la souris et se fait refuser une fois ; `Aelyra.Bete` laisse un monstre animé attaquer, puis le fait tomber ; `Aelyra.Reseau.Coupure` coupe une connexion en plein combat, puis revient ; `Aelyra.Reseau.Entrer` choisit un héros, essaie tous les refus et change d'école ; `Aelyra.Corps` joue chaque technique sur le mannequin du tutoriel d'Unreal et compare les os au calcul. `Aelyra.Departs` prend les quinze départs, cinq écoles et trois voies, et demande leurs dix techniques par les touches : debout, en tournant autour de la cible, en sautant, sur une pente de 18 degrés et au sortir d'une esquive ; `Aelyra.Charge` mesure ce que coûtent trente joueurs qui marchent et se battent. Le sol d'essai a deux pentes, un escalier et un bloc.

`python -m tools.unreal.journal <rapport> logs/orea/Plugin-Aelyra.json --commit <commit>` tire du rapport d'Unreal (`-ReportExportPath`) le journal que lit l'état de production : chaque essai, son résultat et ses mesures, sans aucun chemin de la machine. Il ne dit « Réussi » que si tous les essais ont tourné jusqu'au bout sans une erreur.

Pour un autre projet : `python -m tools.unreal.pack_plugin <dossier du projet>` copie le plugin avec ses règles et ses données. L'outil refuse d'écraser une copie modifiée sur place. Si la copie est coupée en route, par un disque plein ou un fichier que tient Unreal, la même commande la reprend. Le plugin porte son propre `.gitattributes` : sans lui, Git pourrait changer les fins de ligne et l'outil croirait la copie modifiée.

Pour jouer avec ce plugin dans un projet qui a déjà ses cartes : `python -m tools.unreal.attach <dossier du projet> --place <lieu> --model blade=/Game/…` copie le plugin, l'active et écrit les seuls réglages dont il a besoin, sans toucher à aucune carte. Chaque réglage changé est noté avec sa valeur d'avant ; `--remove` les rend tous, sauf ceux que quelqu'un a changés depuis. L'outil refuse de partir si un éditeur Unreal est ouvert.

Pour voir et mesurer le jeu sur une vraie carte sans tenir la manette : `python -m tools.unreal.essai <dossier du projet> --moteur <dossier d'Unreal> --carte /Game/…/L_Quai` ouvre le jeu, école par école, et le laisse jouer seul. Le personnage marche, court, saute, esquive et livre trois duels par les mêmes portes qu'un joueur, sans aucun droit de plus. Un passage mesure, un autre prend les images, car chaque prise arrête le jeu un instant. Tout s'écrit dans `Saved/Aelyra/essai/<école>` : durées d'image, duels, techniques montrées, glissement du pied posé, et les lieux où la carte n'offre ni sol ni navigation à ses créatures. Dans une partie déjà ouverte, la commande est `aelyra.essai images`. Elle n'existe pas dans une version publiée.

## Limites

- **Rien n'est enregistré sur disque.** Arrêter le serveur efface les personnages, comme décidé tant que le jeu n'est pas plus complet.
- Aucun effet et aucun son : seulement les points où les brancher. Les corps des cinq héros, leurs armes et leurs capes ne sont pas dans le plugin. Aucun contenu Fab, Paragon ou Epic n'est dans le dépôt.
- Le niveau monte avec les créatures, les quêtes et les premières recettes, selon `design/data/experience.json`, et `tests/zone` rejoue les mêmes vies qu'en Python. Les donjons, les stèles, les fêtes et les services attendent leur appel : `Realm::learn(personne, gain, quoi, niveau vaincu)`.
- Depuis un rempart, on peut frapper à distance des créatures en contrebas ; elles ne renoncent qu'après dix secondes sans pouvoir ni bouger ni frapper, puis rentrent chez elles. C'est voulu, mais personne n'y a encore joué.
- À la manette, les réponses d'une conversation demandent deux boutons à la fois, ceux des techniques. Un écran de dialogue les simplifiera.
- Pas encore de groupes, de duels, de montures, d'usure ni de ramassage dans la zone. La fatigue de chasse et la bourse y sont.
- Le remède n'a pas encore de touche : sa ligne manque dans la table des réglages. Il se boit par `DrinkRemedy()`.
- De la ceinture, il manque les objets de route, le retour au refuge, les repas, et la règle qui n'accepte que l'Infusion entre joueurs.
- L'atelier n'a pas encore d'écran. Ses demandes (`craft.make`, `forge.undo`, `forge.temper`, `work.start`, `work.play`, `work.finish`) passent par `UAelyraProfileComponent::Request`, et leur effet se lit dans `Trades`, `Work` et `WorksLeft`. Les règles sont celles d'[ARTISANAT.md](ARTISANAT.md).
- Un baluchon ignore encore l'usure des objets et les tenues gagnées, et chaque zone compte les siens à part. Les trois défaites d'un donjon ne sont pas encore dans la zone.
- Une même personne n'a qu'un corps : sa dernière connexion remplace la précédente. Cela suppose un service en ligne qui vérifie les identités ; sans lui, un client modifié peut se faire passer pour un autre. Celui qui tient la partie sur sa propre machine garde son personnage : une seconde connexion avec son identité est refusée.
- Un joueur coupé retrouve son nom et sa place, même si la partie est pleine. Revenu par l'écran d'accueil après vingt secondes de calme, il repart du refuge.
- Un nom de joueur s'écrit en lettres latines, accentuées ou non, avec chiffres, espace, apostrophe et trait d'union, 20 caractères au plus. Les autres alphabets sont retirés tant qu'aucun contrôle ne distingue leurs lettres jumelles.
- Les installations d'Unreal venues du lanceur Epic ne savent pas construire de serveur dédié. Il faudra le moteur compilé depuis ses sources.
- Sur des marches de 20 cm à 30 images par seconde, le bout d'un pied peut entrer de 13 cm dans le nez d'une marche pendant une image. Dans des suites de gestes jouées au hasard, l'arme peut entrer de 12 cm dans le corps le temps d'une image, de 2 cm une fois sur deux.
- La charge est mesurée hors d'Unreal : 100 joueurs et 300 créatures demandent 0,8 ms par pas en médiane sur une machine de développement. Le coût du réseau et des corps dans Unreal reste à mesurer.
