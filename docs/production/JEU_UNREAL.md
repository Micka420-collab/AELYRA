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

Le serveur place lui-même la caméra de chaque joueur : un client ne peut pas se faire envoyer ce qui se passe ailleurs sur la carte.

## Où brancher les animations, les effets et les écrans

- **Animations** : dériver le Blueprint d'animation de `UAelyraAnimInstance` (vitesse, course, chute, élan, garde, technique en cours).
- **Effets et sons** : remplir un `UAelyraPresentation`, une table « fait » → montage, effet, son. `damage.fire` se cherche avant `damage`. Rien n'est joué si la table est vide.
- **Posture** : `Poise` va de 0 à 100 ; à 100, la créature s'ouvre jusqu'à `OpenUntil`, et `IsOpen()` le dit à tous. L'écran d'essai la montre sous la vie de la cible, en or quand elle est ouverte.
- **Zones de danger** : `UAelyraCombatComponent.Casting` donne la technique en préparation, son début, sa fin, sa direction et l'endroit où elle tombera ; `Grounds` donne les sols qui agissent encore, y compris à un joueur arrivé après.
- **Créatures** : une classe par créature dans Paramètres du projet > Jeu > AELYRA.
- **Objets d'une carte** : poser `UAelyraInteractableComponent` sur un acteur dont la case Replicates est cochée, ou lister le lieu dans `design/data/places.json`.
- **Écrans** : `UAelyraProfileComponent` (sac, or, quêtes, dialogue) et `UAelyraCombatComponent` (vie, endurance, recharges). L'écran d'essai `AAelyraHUD` est fait pour être remplacé.

## Touches

ZQSD pour marcher, Espace pour sauter, Maj pour courir, A pour esquiver, E pour agir, Tab pour changer de cible, clic gauche et 1 à 8 pour les techniques, X et L pour celles de la voie, W pour la fiole de la ceinture. J ouvre le journal et I l'inventaire. La rangée des chiffres répond sur un clavier français comme sur un clavier anglais.

X et L répondent dès le niveau 1. Une technique d'aide ne vise jamais une créature : elle va au joueur choisi ou, à défaut, à celui que l'on regarde ; sans personne, ou si un mur ou un étage les sépare, elle est pour soi. Un joueur à terre ne compte que pour la technique qui relève, et il passe alors avant les autres. À l'inverse, choisir un joueur pour le soigner n'empêche pas de frapper : le coup va à la créature devant soi.

## Ceinture

Un personnage porte une fiole et un remède, et boit chacun une fois par combat ; la ceinture se regarnit quand le combat est fini depuis quelques secondes. Le serveur décide de tout : ce qui est porté, ce qui reste, le délai de vingt-quatre heures des fioles les plus rares. L'écran lit `UAelyraCombatComponent.Belt` : la fiole, le remède, ce qu'il en reste dans le sac, s'ils sont encore à boire, la fin de leur recharge, et la garde en cours avec sa fin. Changer de fiole ou de remède passe par la demande `belt` ; boire une garde, hors combat, par la demande `drink`. Les règles sont celles de [FIOLES_ET_PLATS.md](FIOLES_ET_PLATS.md).

## Essayer

Hors d'Unreal, depuis la racine du dépôt :

```
python -m unittest discover -s tests/zone -t .
python -m unittest discover -s tests/story -t .
```

`.github/workflows/zone-validation.yml` lance en plus `realm_test` (la tranche entière avec les cinq classes), `guard_test` (triche, quêtes, bourse, données abîmées), `rules_test` (une règle, un essai), `promises_test` (ce que la zone promet à chaque joueur : gains versés une fois, potions, corps, sol, nouvelles, données incohérentes), `belt_test` (fioles, remèdes et gardes), `craft_test` (fabrication, démontage, trempe et ouvrage soigné), avec g++, Clang et les détecteurs d'erreurs de mémoire. La mesure de charge ne tourne qu'avec g++.

Dans Unreal 5.9 : ouvrir `engine/Aelyra/Aelyra.uproject` (compilateur : Visual Studio 2022). Sans carte, le serveur pose un sol d'essai, deux personnes, un établi, une porte, un coffre et trois crabes. Les essais automatiques s'appellent `Aelyra.*` dans la fenêtre Session Frontend ; ceux du réseau font tourner un serveur et deux joueurs, avec du retard, des paquets perdus et des images qui sautent.

Pour un autre projet : `python -m tools.unreal.pack_plugin <dossier du projet>` copie le plugin avec ses règles et ses données. L'outil refuse d'écraser une copie modifiée sur place. Si la copie est coupée en route, par un disque plein ou un fichier que tient Unreal, la même commande la reprend. Le plugin porte son propre `.gitattributes` : sans lui, Git pourrait changer les fins de ligne et l'outil croirait la copie modifiée.

## Limites

- **Rien n'est enregistré sur disque.** Arrêter le serveur efface les personnages, comme décidé tant que le jeu n'est pas plus complet.
- Aucune animation, aucun effet, aucun son : seulement les points où les brancher. Aucun contenu Fab, Paragon ou Epic n'est dans le dépôt.
- Le niveau ne monte pas encore dans la zone. Les points de chaque activité sont dans `design/data/experience.json` et le modèle de serveur les compte déjà (voir [EVOLUTION.md](EVOLUTION.md)) ; il reste à les lire ici.
- Les touches sont écrites dans le code : aucun écran ne permet encore de les changer. La manette ne sert que dans les menus ; on ne peut ni marcher ni se battre avec elle.
- Pas encore de groupes, de duels, de montures, d'usure ni de ramassage dans la zone. La fatigue de chasse et la bourse y sont.
- Le remède n'a pas encore de touche : sa ligne manque dans la table des réglages. Il se boit par `DrinkRemedy()`.
- De la ceinture, il manque les objets de route, le retour au refuge, les repas, et la règle qui n'accepte que l'Infusion entre joueurs.
- L'atelier n'a pas encore d'écran. Ses demandes (`craft.make`, `forge.undo`, `forge.temper`, `work.start`, `work.play`, `work.finish`) passent par `UAelyraProfileComponent::Request`, et leur effet se lit dans `Trades`, `Work` et `WorksLeft`. Les règles sont celles d'[ARTISANAT.md](ARTISANAT.md).
- Un joueur qui quitte en plein combat disparaît aussitôt.
- Une même personne n'a qu'un corps : sa dernière connexion remplace la précédente. Cela suppose un service en ligne qui vérifie les identités ; sans lui, un client modifié peut se faire passer pour un autre. Celui qui tient la partie sur sa propre machine garde son personnage : une seconde connexion avec son identité est refusée.
- Un joueur coupé retrouve son nom et sa place, même si la partie est pleine.
- Un nom de joueur s'écrit en lettres latines, accentuées ou non, avec chiffres, espace, apostrophe et trait d'union, 20 caractères au plus. Les autres alphabets sont retirés tant qu'aucun contrôle ne distingue leurs lettres jumelles.
- Les installations d'Unreal venues du lanceur Epic ne savent pas construire de serveur dédié. Il faudra le moteur compilé depuis ses sources.
- La charge est mesurée hors d'Unreal : 100 joueurs et 300 créatures demandent 0,8 ms par pas en médiane sur une machine de développement. Le coût du réseau et des corps dans Unreal reste à mesurer.
