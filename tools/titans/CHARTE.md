# Charte de l'atelier des Titans

Ce que tout le monde lit avant de poser une pièce. Une ville doit avoir l'air d'avoir une seule main.

## Où l'on est

Quatre Titans marchent autour du monde d'AELYRA, une ville sur le dos. On commence par **Ostrelle** : 1 560 m du museau à la
queue, six pattes, un pas toutes les dix secondes sans jamais se tromper. Sa ville est une **ville-gare** : horaires, quais,
caravanes. « Ici, on descend de la passerelle quand la cloche le dit. » Le but : la qualité d'un très grand jeu, vue de près
par un joueur d'un mètre soixante-quinze, et lisible à trois kilomètres.

## Direction artistique

- **L'anatomie avant l'architecture.** La ville pousse sur un animal. L'os ivoire sort du pavé en côtes, en racines, en
  consoles ; la pierre et le bois s'y accrochent. Rien n'a l'air posé sur une table. Pas de château générique.
- **Strates** (couches de carapace empilées, terrasses), **motifs interrompus** (une frise s'arrête là où une plaque passe),
  **anneaux asymétriques** (jamais deux cercles concentriques égaux). Signes : étoile à huit pointes, vagues, nacre.
- Bois brun-rouge sombre en arcs cintrés, chevilles et colliers de laiton, enduit ivoire chaud, soubassement de pierre bleue,
  toits d'écailles bleu-vert aux bords relevés, toiles rayées indigo et crème, lanternes à six pans, jade avec parcimonie,
  érables rouges.
- Images de référence du projet, à regarder avant de commencer : `/tmp/ref/*.jpg`. Ce sont les nôtres. On ne reproduit aucun
  objet, emblème ou style reconnaissable d'un jeu ou d'un film existant.
- Trois lectures : **la silhouette** d'abord (à 300 m), **les masses et les rythmes** ensuite (à 30 m), **la matière et la vie**
  enfin (à 2 m : traces d'usage, linge, outils, pots, usure). Une pièce réussie a des zones de repos : tout ne crie pas.
- Rien de parfaitement droit ni répété : petits écarts de pose, bois légèrement cintrés, tuiles décalées, teintes tirées au
  hasard à graine fixe. Mais Ostrelle est la ville exacte : ses rythmes sont réguliers, ce sont les gens qui dérangent.

## Repères

- Mètres, **z vers le haut**. On modélise dans le repère de Blender (main droite). L'origine d'un objet est au sol, au centre
  de son emprise, comme dans le plan.
- **Une façade regarde -Y** ; vue de la rue, X va vers la droite. Le plan de la ville (`villes.json`) a son y vers tribord :
  c'est l'opposé de celui de Blender. L'assemblage s'en charge : tu ne modélises que dans le repère de l'objet.
- Le plan : `/mnt/project-files/carte/villes/villes.json` (premier élément : Ostrelle) et `plan_ostrelle.png`. Contour, rues,
  places, terrasse, rampes, ponton, terrains, guichets et emprises au sol sont **fixes** : des preuves de marche en dépendent.
  Au-dessus de 2,6 m on peut déborder sur la rue ; en dessous, on reste dans l'emprise.

## Outils

- `tools/titans/commun/forge.py` : la classe `Forge`, qui pose boîtes chanfreinées, tours, tubes, prismes, nappes et toits
  d'écailles, avec normales, UV en mètres et couleurs de sommet. **Lis ses docstrings.** Tout est en numpy, sans modificateur.
- `kit.py` : le vocabulaire (lanterne, fenêtre, oculus, porte, colombage, toit, pignon, horloge, étoile, enseigne, auvent,
  bannière, garde-corps, côte d'os, escalier, rail…) et le `Style` d'Ostrelle. Sers-t'en pour que tout se ressemble ;
  dépasse-le pour les pièces uniques.
- `matieres.py` : la seule liste de matières permise. La **teinte** se multiplie à la texture : `#FFFFFF` la laisse telle
  quelle. `tuile` et `toile` sont presque blanches, donc teintées. Le quatrième canal du sommet est la mousse (`mousse=`).
- `apercu.vite(forge, chemin, azimut, hauteur, nuit=, oeil=, visee=)` : une image en une seconde. **C'est ton œil** : regarde
  chaque pièce sous trois angles au moins, dont un à hauteur de joueur (`oeil=(x, y, 1.7)`), et de nuit si elle a des lumières.
  `apercu.rendre` (Cycles) est lent : une fois, à la fin.
- `actif.py` : `Actif(construire, budget)` et `controler`. Un module expose `CATALOGUE = {nom: Actif}` et finit par
  `if __name__ == "__main__": raise SystemExit(main(CATALOGUE))`.
  `python -m tools.titans.ville.<module>` contrôle tout : budgets, niveaux de plus en plus légers, silhouettes gardées,
  faces tournées vers l'extérieur, collisions présentes.

## Règles du jeu vidéo

- Noms : `SM_AEL_OST_<Piece>_<Variante>`. Tout nombre tiré au hasard vient de `f.alea`, à graine fixe : deux constructions
  donnent le même octet.
- Quatre niveaux de détail, écrits par l'auteur : 0 de près ; 1 sans chanfreins ni petit bois, vers 40 m ; 2 les masses, vers
  120 m ; 3 quelques dizaines de triangles, au-delà de 350 m. La silhouette ne change pas d'un niveau à l'autre.
- Budgets de triangles au niveau 0 : maison 18 000, petit objet de rue 1 500 à 4 000, étal 9 000, monument 60 000 à 90 000,
  arbre 9 000. Mets les triangles là où l'œil va ; une grande face plane en vaut deux.
- Une face cachée ne se modélise pas (dessous posé au sol, dos collé au mur) : `sans=("-z",)`.
- Le moins de matières possible par objet (huit au plus pour une maison, quatre pour un petit objet), et moins encore aux
  niveaux 2 et 3.
- Collisions simples (`f.volume`) : on doit pouvoir marcher contre sans s'accrocher. Prises (`f.prise`) pour les lumières, la
  fumée, les portes, ce qui tourne ou se balance.
- Origine et droits : tout sort de nos scripts. Rien n'est téléchargé.

## Conduite

- La machine est partagée (quatre cœurs) : préfixe tes commandes par `nice -n 10`, garde `AELYRA_FILS=2`, aucune commande de
  plus d'une minute, pas de rendu en boucle. Python : `/home/claude/atelier/venv/bin/python`, lancé depuis
  `/home/claude/aelyra`.
- Tu n'écris que dans tes fichiers. Un défaut de `commun/` qui te bloque : retouche minimale et compatible, et tu le dis.
- Pas de git (ni commit, ni branche, ni push), pas de message au dehors : c'est le chef d'atelier qui assemble.
- Sois ton propre juge : rends l'image, **ouvre-la**, dis ce qui cloche, corrige, recommence. Trois tours au moins par pièce
  importante. Une pièce livrée est une pièce regardée.
- Rapport final court et vrai : ce qui est fait, triangles par niveau, ce qui a été contrôlé et comment, ce qui reste faible.
