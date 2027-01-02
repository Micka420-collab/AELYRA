<!-- Écrite par `python -m tools.coordination --ecrire`. Modifier la fiche d'une mission, dans `missions`, jamais cette page. -->

# Limites et défauts connus

Une limite ne quitte cette page que corrigée, avec sa preuve.

## Carte, environnement et photoréalisme

**La bibliothèque des ressources et de leurs licences** (Constituer l'Asset Library AELYRA)
- Rien n'est publié : le serveur est prêt, la bibliothèque y est encore vide.
- Les lots du quai, de feuillages et de façades n'ont pas encore été essayés dans Unreal.
- Les essais qui demandent Blender sont sautés sur GitHub.

**La carte d'Oréa, des terres et des Titans** (Agrandir la carte d'AELYRA)
- Pas encore importée dans Unreal, et aucune image par seconde n'y est mesurée.
- Seule la graine 813 passe toutes les preuves : les autres sont refusées.
- Il reste des creux dans le relief, jusqu'à 40 m.

**La Maison Sauge et le logement** (Perfectionner la Maison Sauge et le logement)
- La rampe arrêtait le héros au palier : l'escalier est refait, pas encore rejoué dans Unreal.
- Vu dans Unreal et pas encore corrigé : du jour passe par le toit, les ombres sont trop noires et les lanternes trop jaunes.
- Environ 3 millions de triangles, prévus pour Nanite ; aucune version allégée.
- Aucun écran n'est branché sur les souvenirs de la maison.

**Le port vivant : mouvement, sons, météo et habitants** (Reprendre et finir le travail d'Astra)
- Joué dans l'éditeur le 2 janvier 2027, mais aucun journal d'Unreal n'est dans le dépôt.
- Un pied glisse encore de 4,9 cm au pire appui ; marches, pentes, esquives et attaques en déplacement ne sont pas mesurées.
- Après la pluie, le sol reprend trop vite son aspect sec, et la brume est trop blanche.
- Personne n'a encore écouté les sons.

**Le quai d'Oréa dans Unreal** (Faire évoluer Oréa dans Unreal)
- Se joue dans l'éditeur Unreal seulement : aucun exécutable n'a été produit.
- La carte et les contenus lourds sont sur le poste de développement, pas dans le dépôt.
- Le combat y tourne encore sur le prototype en Python, pas sur le jeu en C++.
- L'essai automatique déplace le héros d'un point à l'autre : la marche continue n'est pas couverte.

**La lumière, la mer et les matières photoréalistes du quai** (Faire évoluer Oréa dans Unreal)
- Le quai actuel reste loin des références photoréalistes : voir le rapport de qualité.

## Les cinq personnages

**L'atelier des personnages et le garde de cendre** (Modeler les personnages et créatures)
- Jamais vu dans Unreal : les images existantes sont des rendus Blender.
- Le visage est un masque et le tabard suit les os, sans étoffe simulée.
- La boucle de cheville dépasse du bord de la jambière ; les mains, le bord du casque, les cordages et le dos de la cuirasse restent à corriger.

**Les cinq héros de l'Arène** (Modeler les personnages et créatures)
- Aucun modèle n'est terminé, et aucun n'est dans Unreal.
- Le Bretteur est habillé et essayé à l'arrêt, dans Blender seulement.
- Les quatre autres héros ne sont pas commencés.

## Animations, déplacements et combats

**Les classes et les règles du combat** (Concevoir combat, élevage et guildes)
- Équilibre mesuré avec des joueurs artificiels, jamais avec de vraies personnes.
- En duel, la hache bat encore l'épée neuf fois sur dix.

**Les compétences : la Trame** (Créer le système de compétences)
- Équilibre mesuré avec des joueurs artificiels, jamais avec de vraies personnes.
- Le code du plugin n'est pas encore compilé dans Unreal avec les arbres.
- L'arbre se compose dans une page d'essai : il n'a pas encore d'écran dans le jeu, et les quinze signes des maîtres-points n'y sont pas dessinés.
- Rien n'est enregistré sur disque, comme décidé : les points tiennent tant que le serveur tourne.

**Les effets, les gestes et les sons d'attaque** (Créer les effets et animations d'attaque)
- Jamais vus dans Unreal, ni mesurés sur une vraie carte graphique.
- Sept techniques ont leurs effets, trois d'épée et quatre de hache ; les autres n'ont que leurs gestes.
- L'épée est encore rose, alors que Micka a choisi le vermillon.
- Les sons ont été mesurés, jamais écoutés par une personne.

**Les déplacements et les combats en C++ dans Unreal** (Programmer mouvements et combats en C++)
- Les 46 gestes sont calculés et joués sur un vrai squelette d'Unreal, mais sur le mannequin d'essai du moteur : aucun des cinq héros n'y est encore.
- Aucun effet, aucun son et aucune cape ne sont branchés.
- Près d'un mur, une arme longue y entre encore sur 2 images sur 100 pendant un coup, contre 21 sans la règle.
- L'outil qui branche le module dans la copie du jeu est prêt, mais n'a pas encore été joué sur le quai : les essais tournent sur un sol d'essai.
- Rien n'est enregistré sur disque, comme décidé.

## Histoire, scènes animées et monde vivant

**L'évolution visible, les tenues et l'expérience : les règles** (Écrire l'histoire et les quêtes d'AELYRA)
- Aucune plaque, aucun fil et aucune tenue n'est modélisé, et rien n'est dans Unreal.
- Le niveau ne monte pas encore dans le serveur de zone en C++.
- Une année simulée avec des joueurs artificiels, jamais avec de vraies personnes.

**L'histoire, les quêtes et les noms** (Écrire l'histoire et les quêtes d'AELYRA)
- L'année est jouée par des joueurs artificiels et par la page de lecture, pas encore par de vraies personnes.
- Des corrections demandées par la relecture du code sont écrites et essayées, mais pas encore dans main.
- Le quai d'Unreal joue encore ses propres dialogues de prototype, pas ces quêtes.

**La musique et les ambiances** (Créer la musique et les ambiances)
- Rien ne joue encore dans Unreal : le chef d'orchestre est écrit et essayé hors du jeu, il manque son branchement.
- Deux zones et un donjon sur douze ont leur musique complète.
- Seize signaux courts n'ont pas été écoutés, et le choix du héros, le combat en forêt et le Casque rouge ont changé depuis leur écoute.

**La relecture de l'histoire et ses détails cachés** (Relire et sublimer l'histoire d'AELYRA)
- Les corrections se rejouent par identifiants : elles devront l'être sur main après chaque pull request de l'histoire qui n'est pas encore entrée.
- L'accueil du scénario a été estimé avec cinq lecteurs simulés, pas avec de vrais joueurs.
- Les Vannes-Basses ont quatre gardiens dans l'histoire et un seul dans la table de combat, jusqu'à la prochaine pull request du combat.

**Les sons du jeu** (Télécharger les sons d'AELYRA)
- Personne n'a encore écouté ces sons, et ils ne sont pas branchés dans Unreal.
- Les fichiers audio vivent hors du dépôt : ici entrent les outils, les recettes, les licences et l'origine de chaque son.

## Donjons, monstres, objets et économie

**L'artisanat et l'amélioration des armes** (Créer l'artisanat et l'amélioration d'armes)
- Dans le moteur C++ du jeu, on fabrique, on démonte, on trempe et on soigne un ouvrage ; personne ne l'a encore compilé ni essayé dans Unreal, et aucun écran du jeu ne le montre.
- Dans ce moteur, le ramassage n'existe pas encore : les matières n'y viennent que du butin, et les commandes, les comptoirs et les procédés perdus n'y sont pas.
- À deux, un équipement trempé à fond fait passer la réussite des donjons de 75 à 93 %.
- La trempe et l'arbre de compétences n'ont pas encore été mesurés ensemble.
- Équilibre et économie mesurés avec des joueurs artificiels, jamais avec de vraies personnes.
- Un objet fabriqué ne porte pas le nom de son auteur.

**La boutique d'apparences** (Créer la boutique de skins payants)
- Modèle en Python, en mémoire : rien n'est branché au jeu, à un vrai paiement ni à une sauvegarde.
- Les prix en euros et les bornes en or sont des propositions, tirées d'une année simulée avec des personnes artificielles.
- La boutique est fermée : onze conditions restent à remplir avant de l'ouvrir.

**Les diamants** (Créer les diamants pour objets rares)
- Rien n'est dans Unreal ni dans le serveur multijoueur.
- Aucun des quatorze objets n'est modélisé, et rien n'est en vente.
- Difficulté et gains mesurés avec des joueurs artificiels, jamais avec de vraies personnes.

**L'élevage, les domaines, les guildes, la banque et le marché** (Concevoir combat, élevage et guildes)
- Modèle en mémoire, en Python : rien n'est branché dans Unreal ni sauvegardé.
- Économie simulée avec des personnes artificielles.

**Les monstres et les boss** (Modeler les monstres et les boss)
- Jamais vus dans Unreal : les images existantes sont des rendus Blender.

**Les monstres de la nuit** (Faire apparaître des monstres plus durs la nuit)
- Rien ne se voit encore dans Unreal : ni meute en marche, ni cri, ni annonce de la nuit.
- Dureté réglée avec des joueurs artificiels, jamais avec de vraies personnes.
- Mesures à refaire quand l'arbre de compétences sera dans main.
- Aucun serveur ne joue la marée : les meutes des Toits de Halmyre ne la fuient pas.

**Les potions, les plats, les armes et les armures** (Dessiner potions, nourriture et objets)
- Jamais vus dans Unreal : les images existantes sont des rendus Blender, et le script d'import reste à écrire.
- 95 des 161 objets ont un défaut connu, compté et nommé dans les essais.
- Seules les armes des cinq héros sont finies ; quatre ont encore des creux trop propres dans leurs textures.

## Multijoueur, infrastructure et optimisation

**Les écrans du jeu** (Créer les interfaces d'AELYRA)
- Aucun écran n'a encore été affiché dans Unreal.
- Seuls le journal et l'inventaire reçoivent les données du jeu.
- Aucune vraie manette ni aucun téléphone n'ont servi aux essais.

**Les machines du serveur** (Constituer l'Asset Library AELYRA)
- Les essais automatiques se jouent contre un faux serveur.
- La troisième machine, celle de la voix, attend son programme.
- Aucun joueur n'y est encore venu.

**La page d'accueil du dépôt** (Refaire un README incroyable)
- L'outil d'origine du tableau de la cité reste à préciser.

**Le serveur multijoueur** (Construire le serveur multijoueur)
- Des défauts trouvés par une première relecture sont en cours de correction.
- Aucun serveur dédié Unreal n'existe : le moteur installé par le lanceur ne sait pas en construire.

**Le chat vocal de proximité** (Ajouter le chat vocal de proximité)
- La PR 48 contient aussi le serveur multijoueur, qui doit entrer avant elle.
