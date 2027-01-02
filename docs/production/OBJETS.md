# Objets des joueurs : potions, plats, matières, outils et armes

État : **en développement**. 161 objets sont dessinés et 160 ont leur icône. Un seul modèle est fini et livré, la Lame de Suture ; les autres armes se refabriquent avec les nouvelles matières. **Rien n'a encore été vu dans Unreal.** Toutes les images sont des rendus Blender. L'outil et son mode d'emploi sont dans [tools/objets](../../tools/objets/README.md).

![Les 160 objets dessinés : armes, potions, plats, matières, outils et reliques. Rendu Blender.](images/objets-des-joueurs.jpg)

Ce que l'atelier ne modélise pas, et qui s'en occupe : [sans_modele.json](../../design/objets/sans_modele.json). Objets dessinés avant que leurs règles n'arrivent : [attente.json](../../design/objets/attente.json).

## Ce que l'on doit lire d'un coup d'œil

**La silhouette dit où l'objet se range.** Cela doit rester vrai à 34 pixels et sans les couleurs.

| Forme | Usage |
|---|---|
| Rond | Fiole, à boire en combat |
| Cône ou triangle | Remède, contre un mal |
| Carré dans une cage de cuivre | Garde, contre un élément |
| À plat, dans sa vaisselle | Repas |
| Instrument | Route : lampe, encre, retour |

**La finition dit la rareté.** Aucun halo : les écrans ajoutent leur cadre.

| Rareté | Finition |
|---|---|
| Commun | Bois, grès, lin, corde, fer. Aucune lumière |
| Peu commun | Un cerclage de cuivre en plus |
| Rare | Cuivre verdi, verre taillé, un fil de lumière sous 1 % de la surface |
| Épique | Ivoire ou nacre, lumière intérieure, anneau rompu |
| Légendaire | Une pièce qui flotte ou qui tourne, trois lignes de marée en or pâle |
| Mythique | Silhouette ouverte. Les douze reliques des premières victoires portent un anneau de douze perles et la place d'une treizième |

Douze marques en relief (soin, purge, garde, élan, route…) remplacent les étiquettes écrites : rien à traduire.

## Matières

Direction demandée le 1er janvier 2027 : le photoréalisme. De près, le bois a des cernes, des nœuds, des fentes et des taches d'eau ; l'acier a des piqûres, des traits de meule et un tranchant refait ; le laiton est battu et noirci dans les creux ; les cordes sont de vrais brins tordus. Le dessin est sculpté à deux millions de triangles ou plus, puis cuit dans les textures du modèle léger.

## Budgets

| | Triangles au plus | Textures |
|---|---:|---|
| Arme | 6 000, et 8 000 pour celles des cinq héros | 2K |
| Armure | 8 000, et 9 000 pour un manteau | 2K |
| Potion, plat, outil | 3 000 | 1K |
| Matière, nourriture d'animaux | 2 000 | 1K |
| Relique | 5 000 | 1K, 2K si légendaire ou mythique |

Ces chiffres sont ceux du modèle le plus fin. Ils dépassent les cibles provisoires de la [chaîne 3D](ASSET_PIPELINE.md) pour les armes, parce que la création du personnage les montre de près. Les niveaux plus légers restent à fabriquer à l'import, et la mémoire reste **à mesurer en jeu**.

## La couture des trempes

Une arme s'améliore en cinq trempes. Le modèle ne change pas : une couture de lumière court de la poignée à la pointe et bat autant de fois que l'arme a de trempes, puis se tait. Chaque palier a sa couleur **et** son point : tirets, cordon, croix, chevrons, broderie perlée. On les distingue donc sans voir les couleurs. Une petite texture dit où passe le fil ; la matière dessine le point. Le calcul du moteur est dans [couture.hlsl](../../tools/objets/unreal/couture.hlsl), et un essai vérifie qu'il donne la même image que l'atelier.

## Fiche d'originalité : la Lame de Suture

**Fonction.** Première arme du Bretteur des Plis, niveau 1. Elle doit se reconnaître à trente mètres et raconter le héros : il répare.

**Trois traits propres à Aelyra.**

1. *La lame a été brisée puis recousue.* Un fil de laiton tordu passe par de vrais trous, et le métal garde les couleurs du feu autour de la cassure. Plus haut, deux petits points retiennent une fente plus ancienne.
2. *Une garde dépareillée.* D'un côté un crochet, de l'autre un moignon limé : elle a servi à autre chose.
3. *Le cordon du héros.* Nacre pâle croisée douze fois sur un cuir d'encre, et la place vide du treizième. Aucun nœud : un nœud compte une marée jouée.

**Deux variantes explorées.** Une première lame à garde de fer droite et fil de cuivre croisé, écartée : elle ressemblait à n'importe quelle épée réparée. Une seconde avec les nœuds du cordon déjà faits, écartée : l'ancienneté doit se gagner.

**Sources et droits.** Formes et matières calculées par nos scripts, d'après la direction du héros. Aucun modèle, aucune image et aucune texture de tiers. Revue humaine de ressemblance à faire.

Les autres familles n'ont pas encore leur fiche. Elles sont à écrire avant la revue.

## Contrôles

| Ce qui est vérifié | Comment |
|---|---|
| Chaque objet du jeu a un dessin, ou quelqu'un de nommé pour le faire | `test_donnees.py` |
| Maillages sains, budget, taille réelle, prise à l'origine et qui tient dans une main | `test_modeles.py` |
| Aucun morceau en l'air | `test_modeles.py`, avec la liste de ceux qui restent à recoller |
| Le modèle léger garde la forme de la sculpture, pièce par pièce | `controle.py`, à chaque fabrication : sinon rien n'est écrit |
| Le fichier FBX relu rend les mêmes points, normales et matières | `export.py`, à chaque fabrication |
| La couture du moteur et celle de l'atelier | `test_couture.py` |

## Limites connues

- Aucun modèle n'est importé ni mesuré dans Unreal. Le script d'import reste à écrire.
- Les icônes livrées avant le 2 janvier ont les anciennes matières de bois et d'acier.
- Une quarantaine d'objets ont un morceau qui ne touche rien ; `test_modeles.py` les nomme.
- La vapeur des plats chauds se voit sur les icônes et n'a pas encore d'équivalent en jeu.
- Dix armures et paires de bottes restent à modeler. Le manteau de Quille est dessiné, pas encore essayé sur un corps qui marche.
