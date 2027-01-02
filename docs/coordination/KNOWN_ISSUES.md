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
- Jamais vue dans Unreal : les images existantes sont des rendus Blender.
- Environ 2,7 millions de triangles, prévus pour Nanite ; aucune version allégée.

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

**Les cinq héros de l'Arène** (Modeler les personnages et créatures)
- Aucun modèle n'est terminé.

## Animations, déplacements et combats

**Les classes et les règles du combat** (Concevoir combat, élevage et guildes)
- Équilibre mesuré avec des joueurs artificiels, jamais avec de vraies personnes.
- En duel, la hache bat encore l'épée neuf fois sur dix.

**Les effets, les gestes et les sons d'attaque** (Créer les effets et animations d'attaque)
- Jamais vus dans Unreal, ni mesurés sur une vraie carte graphique.
- Sept techniques ont leurs effets, trois d'épée et quatre de hache ; les autres n'ont que leurs gestes.
- L'épée est encore rose, alors que Micka a choisi le vermillon.
- Les sons ont été mesurés, jamais écoutés par une personne.

**Les déplacements et les combats en C++ dans Unreal** (Programmer mouvements et combats en C++)
- Aucune animation, aucun effet et aucun son ne sont branchés.
- Le module n'est pas encore chargé dans la copie du jeu qui contient le quai.
- Ses essais dans Unreal tournent sur un sol d'essai, et leur journal n'est pas dans le dépôt.
- Rien n'est enregistré sur disque, comme décidé.

## Histoire, scènes animées et monde vivant

**L'histoire, les quêtes et les noms** (Écrire l'histoire et les quêtes d'AELYRA)
- Des corrections demandées par la relecture du code restent à faire.
- Le quai d'Unreal joue encore ses propres dialogues de prototype, pas ces quêtes.

**La musique et les ambiances** (Créer la musique et les ambiances)
- Personne n'a encore écouté 39 des 41 musiques.
- Rien ne joue encore dans Unreal : il manque le chef d'orchestre qui ouvre les couches selon la situation.

**Les sons du jeu** (Télécharger les sons d'AELYRA)
- Personne n'a encore écouté ces sons, et ils ne sont pas branchés dans Unreal.
- Les fichiers audio vivent hors du dépôt : ici entrent les outils, les recettes, les licences et l'origine de chaque son.

## Donjons, monstres, objets et économie

**L'artisanat et l'amélioration des armes** (Créer l'artisanat et l'amélioration d'armes)
- À deux, un équipement trempé à fond rend les donjons nettement plus faciles.
- Aucun écran n'est encore branché.

**La boutique d'apparences** (Créer la boutique de skins payants)
- Modèle en Python, en mémoire : rien n'est branché au jeu, à un vrai paiement ni à une sauvegarde.
- Les prix en euros et les bornes en or sont des propositions, tirées d'une année simulée avec des personnes artificielles.
- La boutique est fermée : onze conditions restent à remplir avant de l'ouvrir.

**Les diamants** (Créer les diamants pour objets rares)
- Rien n'est dans Unreal ni dans le serveur multijoueur.
- Aucun des quatorze objets n'est modélisé, et rien n'est en vente.

**L'élevage, les domaines, les guildes, la banque et le marché** (Concevoir combat, élevage et guildes)
- Modèle en mémoire, en Python : rien n'est branché dans Unreal ni sauvegardé.
- Économie simulée avec des personnes artificielles.
- Aucun écran pour la stèle, le troc, le baluchon ni la fusée de détresse.

**Les monstres et les boss** (Modeler les monstres et les boss)
- Jamais vus dans Unreal : les images existantes sont des rendus Blender.

**Les monstres de la nuit** (Faire apparaître des monstres plus durs la nuit)
- Aucune meute ne sort encore en jeu : la carte ne leur donne pas de chemin.
- Dureté réglée avec des joueurs artificiels, jamais avec de vraies personnes.
- Rien ne s'affiche encore, et le plugin Unreal n'a pas été recompilé avec ces règles.

**Les potions, les plats, les armes et les armures** (Dessiner potions, nourriture et objets)
- Jamais vus dans Unreal : les images existantes sont des rendus Blender.
- 44 objets ont un morceau qui ne touche rien.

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
