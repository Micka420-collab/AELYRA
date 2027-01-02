# Les cinq héros jouables

Cinq écoles d'armes, cinq silhouettes. Les identifiants, les armes et les couleurs viennent de `design/data/classes.json` et des dessins de l'Arène d'Oréa (`native/arena/arena.html`) : une capuche, une cape à la couleur de l'école, un cordon de nacre en travers du corps, un dessous bleu d'encre. Micka demande des personnages photoréalistes, créés de zéro et personnalisables (1er janvier 2027).

État au 2 janvier 2027 :

- **Implémenté, essayé à l'arrêt dans Blender seulement** : le visage du Bretteur (25 curseurs), sa peau, ses cheveux, son corps, et sa tenue de départ habillée couche par couche, sans point d'étoffe dans le corps au repos.
- **En développement** : les matières définitives des vêtements, l'épée en main, l'étoffe en mouvement.
- **Non commencé** : les quatre autres héros, les fichiers pour Unreal.
- **Aucun des 57 réglages n'a encore son modèle dans le jeu** (`ready` vaut `false` partout dans `looks.json`), et aucun héros n'est dans Unreal.

## Ce que les cinq ont en commun

1. **Le manteau dit le métier.** Chaque cape est coupée selon le geste de son école. On reconnaît un héros à trente mètres par sa découpe, même en gris.
2. **Le cordon de nacre.** Une corde claire descend de l'épaule droite à la hanche gauche et laisse le cœur libre. Elle est nue au premier jour : un nœud s'y ajoute à chaque marée de 28 jours, treize au bout d'un an, et son bout libre s'allonge de 1,6 cm par nœud. C'est le même objet chez les cinq.
3. **Des assemblages lacés.** Ni rivets ni boucles en série : du cuir bouilli, du cuivre verdi, du laiton, cousus ou lacés. Les pièces ne sont jamais symétriques. L'ivoire de titan n'apparaît pas au départ : il se gagne avec les neuf plaques de la progression, qui prennent la place des protections de cuir.
4. **Des matières qui racontent le temps.** La tenue d'école est neuve au niveau 1 : couleur franche, ourlets nets, aucune reprise. L'usure, les reprises et la broderie montent ensuite par trois masques dans la matière (rien au niveau 1, à moitié au 10, entières au 18), sur la même coupe toute l'année.

Teintes des écoles : épée `#d9563f`, hache `#c98a3c`, bâton `#3fa7a0`, cloche `#7f6bb5`, arc `#7ea04d`. Communes : encre `#142d31`, nacre `#f3e7d3`, laiton `#e9c766`, cuir `#5b3a24`, acier `#e8eeea`. Ce sont des teintes de dessin : sur une matière réelle elles sont assombries, salies et variées, jamais posées en aplat.

## 1. Bretteur des Plis (`blade`), vermillon

**Fonction.** Lire le coup, le détourner, répondre. Il se bat à l'épée et au manteau : le pan gauche, lourd et plissé, s'enroule sur l'avant-bras et sert de garde.

**Trois traits propres à AELYRA**
- Le demi-manteau dissymétrique, long à gauche et court à droite, dont les coutures claires au gros fil sont la signature de l'école dès le premier jour.
- Des lames de cuir bouilli lacées à gauche seulement, le côté qui pare : épaule, avant-bras et tibia. Les plaques d'ivoire de titan les remplaceront une à une.
- Les outils du couseur : un dé de laiton au pouce droit, une bobine de bois et un étui à aiguilles à la ceinture.

**Silhouette.** Droite, équilibrée, ouverte à droite (le bras d'épée est libre), fermée et lourde à gauche.

**Visage de départ.** Un homme d'une trentaine d'années, sec, peau olivâtre tannée, nez droit et fort, yeux noisette, barbe courte, cheveux châtain sombre noués bas. Une vieille cicatrice recousue sur la pommette gauche. Ce n'est qu'un départ : chaque joueur change tout le visage.

**Lame de Suture.** Une lame droite et large, brisée puis recousue : des points de fil de laiton tordu traversent la gorge de biais. Garde de laiton dissymétrique, un quillon recourbé comme un crochet. Poignée gainée de corde de nacre, pommeau rond et sombre. Le modèle vient du fil des objets (`iron_suture`).

**Variantes explorées.** A, le demi-manteau dissymétrique, capuche à pointe tombée (retenue). B, la cape longue à panneau plié en paravent, plastron de lames (écartée : elle cache l'épée et ferme la silhouette). Ses plis cousus à l'épaule et sa capuche relevée resteront des choix du joueur.

## 2. Brise-Strate (`axe`), ocre

**Fonction.** Ouvrir les armures. Lent, massif, planté au sol.

**Trois traits**
- Le manteau court en strates : des feutres d'ocres différents, découpés en gradins comme une coupe de falaise.
- Des protections d'ardoise et d'ivoire fendus, serrées par des coins de bois, comme on fend un bloc de carrière.
- Des lignes de marée : le sel a laissé des traits blancs à hauteurs régulières sur le cuir et le tablier de carrier.

**Silhouette.** Un trapèze large, le poids bas, les avant-bras nus et bandés.

**Visage de départ.** Une femme de quarante ans, large d'épaules, peau rougie par le vent, nez cassé, taches de rousseur, cheveux blond roux tressés au ras du crâne.

**Hache des marées.** Un seul grand fer, dont l'acier feuilleté dessine des lignes de niveau, un talon court à l'arrière, un manche de bois flotté gainé de corde.

**Variantes.** A, les feutres en gradins (retenue). B, une carapace d'ardoise complète (écartée : une armure de roche vue ailleurs, et elle cache la musculature).

## 3. Tisse-Écho (`staff`), turquoise

**Fonction.** Soigner, protéger, faire revenir un son.

**Trois traits**
- Des bords répétés : chaque ourlet est redit trois fois, de plus en plus pâle, comme un écho.
- Une ceinture de lames sonores en pierre fine, accordées, qui bougent à la marche.
- Une capuche ouverte comme un coquillage, qui dégage l'oreille droite.

**Silhouette.** Longue, verticale, des étoffes légères superposées et de grandes manches.

**Visage de départ.** Une femme de cinquante-cinq ans, peau brun sombre, cheveux d'argent tressés de fils turquoise, rides d'attention autour des yeux.

**Bâton d'Écho.** Un bois clair dont la tête s'enroule en limaçon d'oreille autour d'une perle, tendue de fils comme un métier à tisser.

**Variantes.** A, les voiles répétés (retenue). B, une robe sèche à col haut couverte de lames sonores (écartée : trop rigide pour des soins en mouvement).

## 4. Nécromancien des Noms (`necromancer`), violet

**Fonction.** Rayer les noms des vivants, rappeler l'écho des oubliés.

**Trois traits**
- Le manteau de noms : des centaines de rubans de lin cousus, chacun portant une écriture rayée, illisible.
- Une cloche au poing, et le silence autour : aucune pièce de métal libre, tout est attaché par du fil.
- L'encre : doigts tachés, ourlet trempé d'encre violette qui remonte par capillarité.

**Silhouette.** Haute, étroite, fermée, le bas frangé.

**Visage de départ.** Un homme de vingt-huit ans, maigre, peau très pâle, cernes, yeux gris violet, cheveux noirs longs et fins.

**Cloche des Noms.** Un bronze ancien, gravé de noms puis raclé, un battant d'ivoire, une poignée de bois gainée.

**Variantes.** A, les rubans rayés (retenue). B, un masque de nacre sans bouche (gardé comme accessoire, pas comme visage : le joueur doit voir son héros).

## 5. Archer des Courants (`bow`), vert mousse

**Fonction.** Tenir la distance, lire le vent, percer.

**Trois traits**
- Une cape courte taillée comme une samare, la graine ailée de l'érable : une aile longue dans le dos, rien devant.
- Des samares vraies à la place des plumes : sur les flèches, à la capuche.
- Un fil de vent noué au bois de l'arc, et des brins de mousse pris dans les coutures.

**Silhouette.** Légère, oblique, jambes dégagées, carquois bas sur la hanche.

**Visage de départ.** Une femme de vingt-quatre ans, peau claire hâlée, cheveux cuivre courts, yeux verts, lèvres gercées par le vent.

**Arc des Nervures.** Une nervure de titan fendue et lamellée, veinée comme une feuille, poignée de cuir, corde de nacre.

**Variantes.** A, la cape samare (retenue). B, un camouflage de feuillage complet (écartée : silhouette confuse à distance).

## Base commune

- **Squelette.** Celui de Manny : mêmes 89 os, mêmes noms, même pose. Les os ajoutés (mâchoire, yeux, pans, cheveux) sont des enfants d'os existants.
- **Un seul maillage de tête, et deux corps** (`a` et `b`) qui partagent le même ordre des sommets et les mêmes coordonnées de texture. La jonction du cou est cachée par le col de chaque tenue. Visages, morphologies et expressions sont des cibles de morphing : elles se mélangent et servent aux cinq.
- **Tenues en pièces** : tête, torse, bras, mains, jambes, pieds, cape, accessoires, arme. Chaque pièce reçoit les mêmes cibles de morphologie que le corps, calculées à la fabrication.
- **Changer d'école garde la personne.** Visage, corps, peau, cheveux et marques sont rangés à part de la tenue.

### Budgets

| | Triangles, arme comprise | Usage |
|---|---|---|
| LOD0 | 90 000 au plus | création du personnage, dialogues, gros plans |
| LOD1 | 30 000 | le joueur en jeu, budget du GDD |
| LOD2 | 12 000 | autres joueurs proches |
| LOD3 | 3 500 | foule |
| LOD4 | 1 000 | au loin |

Le LOD0 dépasse volontairement le budget du GDD : il ne sert qu'à un personnage à la fois, dans la scène de création et les gros plans. À confirmer par une mesure dans Unreal.

## Personnalisation

La liste exacte des réglages (57 sur les 62 rangs permis), leurs bornes et leurs noms de cibles sont dans `design/data/looks.json`. Aucun réglage ne change une règle de combat : la taille visible ne touche ni la portée ni la zone de collision.

## Provenance et droits

- **Corps** : maillage de base et cibles MakeHuman / MPFB2, CC0 1.0 (fiche `mpfb2_corps_humain`).
- **Tête** : ICT Face Model Light, de l'USC Institute for Creative Technologies, sous licence MIT (fiche `ict_face_model_light`, commit `da5f95a6`). L'usage commercial est permis, à une condition : l'avis `docs/production/avis/ICT-FACEKIT-MIT.txt` doit figurer dans les crédits du jeu livré. Le modèle complet de l'ICT a une autre licence et n'est pas utilisé. Les données du modèle ne sont pas dans ce dépôt : `visage.py` les lit dans un clone local.
- Tout le reste (sculpture du visage, peau, yeux, cheveux, étoffes, protections) est fabriqué par les scripts de ce dépôt.
- Squelette d'Epic : il reste dans le dossier privé du projet, jamais ici.
- Les images générées (Higgsfield) servent de recherche. Elles sont étiquetées « concept » et n'entrent dans aucun fichier du jeu.
- Comparaison avec des œuvres existantes et revue humaine : à faire sur les planches, avant production finale. Une recherche de similitudes ne prouve jamais leur absence.
