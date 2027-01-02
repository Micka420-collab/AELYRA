# Objets des joueurs : potions, plats, matières, outils et armes

État : **en développement**. 161 objets sont dessinés et 160 ont leur icône. Cinq modèles sont finis et livrés : les armes des cinq héros. **Rien n'a encore été vu dans Unreal**, et toutes les images de cette page sont des rendus Blender. 95 objets sur 161 ont un défaut connu, dont la liste est [plus bas](#défauts-connus). L'outil et son mode d'emploi sont dans [tools/objets](../../tools/objets/README.md).

![Les armes des cinq héros : en haut l'icône, en bas le modèle livré vu de près. Rendu Blender, pas une capture du jeu.](images/armes-des-cinq-heros.jpg)

![Les 160 objets dessinés : armes, potions, plats, matières, outils et reliques. Rendu Blender, pas une capture du jeu.](images/objets-des-joueurs.jpg)

Sur cette seconde planche, les armes gardent leur premier dessin, et le bois et l'acier leurs anciennes matières.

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

## Fiches d'originalité des armes des héros

Chacune se reconnaît à trente mètres et raconte son héros dès le niveau 1. Les variantes citées ont été dessinées, puis écartées.

**Lame de Suture, Bretteur des Plis.** Elle dit la réparation.
1. *La lame a été brisée puis recousue.* Un fil de laiton tordu passe par de vrais trous, et le métal garde les couleurs du feu autour de la cassure.
2. *Une garde dépareillée.* D'un côté un crochet, de l'autre un moignon limé : elle a servi à autre chose.
3. *Le cordon du héros.* Nacre pâle croisée douze fois sur un cuir d'encre, et la place vide du treizième. Aucun nœud : un nœud compte une marée jouée.

Écartées : une garde de fer droite et un fil de cuivre croisé, comme n'importe quelle épée réparée ; des nœuds déjà faits au cordon, car l'ancienneté doit se gagner.

**Hache des marées, Brise-Strate.** Elle dit ce que l'eau a laissé.
1. *Les lignes d'eau sont dans l'acier.* Le fer est corroyé, et ses couches dessinent des niveaux de marée, du tranchant vers l'œil.
2. *Un bec qui se relève comme une vague*, et des joues creusées à la meule où la lumière glisse.
3. *Un manche de bois flotté* où la mer a laissé trois lignes de sel, et une tête tenue par une corde ocre croisée.

Écartées : trois vagues martelées dans un fer uni, un décor posé dessus ; un premier corroyage aux joues plates et trop martelées, où les lignes se perdaient.

**Bâton d'Écho, Tisse-Écho.** Il dit l'écoute, puis le tissage.
1. *Une oreille de bois.* Un frêne clair cintré à la vapeur en limaçon, sur deux tours et un tiers.
2. *Un métier à tisser.* Des fils tendus entre les tours, un tissage commencé dont la bordure se répète en s'effaçant, et la navette encore en place.
3. *Une perle que personne n'a percée*, tenue par trois fils devant et trois derrière.

Écartées : une branche fourchue autour d'un cristal, que tous les mages portent ; des perles en série autour de la hampe.

**Cloche des Noms, Nécromancien des Noms.** Elle dit ce qu'on a voulu effacer.
1. *Douze rangs de noms, raclés.* Un seul a échappé au racloir, et il reste de l'encre au fond.
2. *Une fente arrêtée par un trou*, comme le font les fondeurs, et un vert-de-gris qui part de là.
3. *Rien n'est rivé.* La couronne tient au bois par du fil violet, et le battant d'ivoire par une lanière.

Écartées : un grand papier noué d'un fil rouge, qui portait l'histoire à la place de la cloche ; un raclage clair, où le bronze passait pour du parchemin.

**Arc des Nervures, Archer des Courants.** Il dit d'où vient le vent.
1. *Une nervure de titan refendue en lames et recollée.* On voit les couches sur la tranche, et une ligature là où la colle a lâché.
2. *Le dos garde le dessin de la feuille.*
3. *Une graine ailée au bout d'un fil*, et un coussin de mousse où la flèche se pose.

Écartées : deux branches liées dos à dos avec leurs moignons, où l'on ne lisait que du bois ; une feuille d'un vert trop clair.

**Sources et droits.** Formes et matières calculées par nos scripts, d'après la direction des héros. Aucun modèle, aucune image et aucune texture de tiers. Revue humaine de ressemblance à faire.

Les autres familles n'ont pas encore leur fiche. Elles sont à écrire avant la revue.

## Contrôles

| Ce qui est vérifié | Comment |
|---|---|
| Chaque objet du jeu a un dessin, ou quelqu'un de nommé pour le faire | `test_donnees.py` |
| Maillages sains, budget, taille réelle, prise à l'origine et qui tient dans une main | `test_modeles.py` |
| Aucun morceau en l'air | `test_modeles.py`, avec la liste de ceux qui restent à recoller |
| Ce qui pend ou tourne ne traverse pas l'objet : chaque point suit son arc, et la fiche du modèle dit où s'arrêter | `test_modeles.py`, avec la liste des anneaux à reprendre |
| Le modèle léger garde la forme de la sculpture, pièce par pièce | `controle.py`, à chaque fabrication : sinon rien n'est écrit. `test_modeles.py` refait la mesure sur les 161 objets, avec la liste de ceux à reprendre |
| Le fond d'un creux est mesuré plus sombre que son bord : crasse, rouille et usure suivent cette mesure | `test_modeles.py` |
| Les nombres de défauts écrits sur cette page | `test_modeles.py` les compare aux listes |
| Le fichier FBX relu rend les mêmes points, normales et matières | `export.py`, à chaque fabrication |
| La couture du moteur et celle de l'atelier | `test_couture.py` |

## Défauts connus

| Défaut | Objets | Où est la liste |
|---|---:|---|
| Un morceau ne touche rien | 44 | `A_RECOLLER` dans `test_modeles.py` |
| Un anneau entre dans l'objet en tournant | 11 | `TOURNE_A_TRAVERS` dans `test_modeles.py` |
| Dessin à reprendre après relecture des détails : gardes trop semblables, emblèmes en escalier, objets trop simples | 27 | `DESSIN_A_REPRENDRE` dans `test_modeles.py`, d'après la relecture des détails : aucun essai ne sait le voir |
| Modèle léger trop loin de la sculpture, ou à moins de 5 % de la limite : la fabrication le refuse, ou l'accepte de justesse | 56 | `MODELE_A_REPRENDRE` dans `test_modeles.py` |

Certains objets sont dans plusieurs lignes : cela fait 95 objets différents. À part, les 37 autres armes sont à refabriquer au niveau de celles des héros ; aucune n'est livrée.

## Limites connues

- Les textures livrées de la hache, du bâton, de la cloche et de l'arc datent d'une panne de la mesure des creux : leurs creux y sont trop propres. Elles seront recuites dans la PR suivante ; l'épée est juste.
- Aucun modèle n'est importé ni mesuré dans Unreal. Le script d'import reste à écrire.
- Les icônes des armes des héros ont leur nouveau dessin ; les autres icônes ont encore les anciennes matières de bois et d'acier.
- La vapeur des plats chauds se voit sur les icônes et n'a pas encore d'équivalent en jeu.
- Dix armures et paires de bottes restent à modeler. Le manteau de Quille est dessiné, pas encore essayé sur un corps qui marche.
