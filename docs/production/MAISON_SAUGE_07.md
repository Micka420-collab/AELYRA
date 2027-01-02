# La Maison Sauge 07

La maison à colombages du quai, refaite d'après l'image donnée par Micka le 2 janvier 2027. Tout le modèle sort de `tools/orea_01/sauge07/` : aucune maille n'est dans le dépôt, le poste de développement la fabrique.

**État : bâtie, meublée, vérifiée par le calcul et essayée une première fois dans l'éditeur Unreal, sur sa propre carte. Elle n'est pas encore posée sur le quai ni essayée dans un jeu compilé. Ce que l'essai a montré est noté dans « Essais dans Unreal ».**

## Ce qu'elle contient

| Groupe | Pièces | Rôle |
|---|---|---|
| Bâti | murs, soubassement, marches, colombages, charpente, rives, ardoises, cheminée, poêle de pierre, fenêtres, rosace, porche, gouttières, foyer, planchers, lambris | la maison nue, celle qu'on achète |
| Vie | feux, rideaux et bougies des fenêtres, lanterne du poêle, banc, pupitre et journal | ce qui reste à l'achat : une maison vide n'est jamais éteinte |
| Mezzanine | plancher haut, escalier, garde-corps, deux lanternes | l'agrandissement « Mezzanine » déjà vendu par les règles du logement |
| Jardin | jardinières, jarres, pots, tonneaux, caisses, mousses, feuilles mortes | le décor du seuil ; les coussins de mousse du toit, des marches et du pied des murs, eux, tiennent au bâti |
| Lierre | lierre du poteau, rosier blanc de la rive | la plante qui grandit avec l'âge de la maison |
| Exemple | une décoration complète du rez-de-chaussée et de l'étage | montre ce qu'un joueur peut composer ; chaque meuble est une pièce séparée |

Les deux toits se croisent et chaque ardoise est posée une à une, en rangs réguliers, sur les deux rangs du dessous. La couverture s'enroule sur les rives : c'est la bande d'ardoises qu'on voit de la rue. Deux conduits de pierre la traversent, celui de la cheminée au fond et celui du poêle à gauche du pignon ; chevrons, voliges et pannes s'ouvrent autour d'eux. Les fenêtres et la rosace sont en verre teinté serti de plomb. La porte s'ouvre vers la pièce, autour de ses propres gonds.

## L'usure

Une maison neuve ne raconte rien. Chaque surface porte donc trois couches, de la plus large à la plus fine :

1. **La patine** : rayures, éclats, taches, coulures. Une seule image de 80 cm pour toute la maison, lue en mètres. Elle suit l'objet quand il bouge, et la pluie ne l'atteint pas dedans.
2. **Le grain** : fil du bois, trame de 9 fils au centimètre, pierre, cuir, acier affûté, mie de pain. C'est ce que l'on voit à cinquante centimètres. Une petite image par famille.
3. **Les traces** (`traces.py`) : ce que quelqu'un a fait là. Le rond d'une tasse sur la table, les griffures de la clé autour de la serrure, le poli de la main sous l'anneau de la porte, la suie au-dessus du feu, le chemin usé du seuil à l'âtre, le rideau déchiré puis recousu. Le code dit qui a laissé chacune ; sans réponse, pas de trace.

Le coût est de deux lectures de texture par pixel. Les réglages par famille sont dans `matieres.json`, sous `vieux` et `menus`.

## La refaire

```
python tools/orea_01/sauge07/textures.py DOSSIER/Textures         # 11 jeux Poly Haven CC0, chaque octet vérifié
blender -b --factory-startup -P tools/orea_01/sauge07/fabrique.py -- DOSSIER
```

`fabrique.py` écrit un FBX par pièce, les textures et `kit.json` : empreintes, triangles, collisions, poses, lumières et ancres. Dans l'éditeur, `unreal_maison.py DOSSIER` importe ce kit dans `/Game/Orea/Maisons/Sauge07`. Il refuse de tourner pendant une partie ou si une autre carte attend d'être enregistrée, et il n'écrit que dans sa propre carte d'essai.

| Fichier | Contenu |
|---|---|
| `toile.py`, `formes.py` | points, faces, usures ; poutre, planche, pierre, ardoise, fer |
| `corps.py`, `ouvrages.py` | le bâti et les ouvrages |
| `mobilier.py`, `etoffes.py`, `jardin.py`, `souvenirs.py` | les pièces mobiles |
| `maison.py` | le plan de pose et les groupes |
| `matieres.json`, `textures.py`, `peint.py` | matières, sources vérifiées, motifs et grains peints par le code |
| `traces.py` | les traces de vie posées sur une pièce déjà bâtie |
| `unreal_matieres.py`, `unreal_maison.py`, `seance.py` | les matières, l'import et la séance dans l'éditeur |
| `atelier.py`, `regard.py` | les seuls à appeler Blender, sous GPL 3.0 ou ultérieure : voir une pièce, chercher ses trous |
| `essai.py`, `fabrique.py` | voir une pièce seule, fabriquer le lot : ils passent par `atelier.py` |
| `controle.py`, `plan.py` | les contrôles |

## Ce qui est vérifié sans moteur

`python tools/orea_01/sauge07/tests/test_maison.py` construit chaque pièce puis parcourt la maison :

- aucune face à l'envers dans un volume, même ouvert aux deux bouts comme un tuyau ou une planche (Blender la montre, Unreal la rend invisible) ; aucune matière inconnue, aucune pièce au-dessus de 180 000 triangles, sauf le toit (200 000) ;
- porte ouverte, un héros de 36 cm de rayon (la capsule du jeu en fait 35) et 1,80 m va du ponton au feu, à la table, au lit, aux livres, aux trophées et à l'étage, sans marche de plus de 30 cm ;
- porte fermée, il n'entre pas ;
- aucun meuble n'est enfoncé dans un autre de plus de 3 cm ;
- une trace garde la matière, le fil et la hauteur de ce qu'elle marque ; un grain se répète sans couture ; les images se refont quand leur recette change ;
- aucun bois ne passe devant une ouverture, et aucune face n'est pincée au point de n'avoir plus de surface.

`python tools/orea_01/sauge07/tests/test_regard.py`, avec Blender ou son module `bpy`, regarde ensuite chaque pièce de partout, 24 000 regards par pièce, comme Unreal la montre : une face vue de dos n'y existe pas. Aucune pièce ne doit perdre plus de deux regards sur mille, sauf ce qui repose sur le sol, s'appuie au mur ou se cache dans la maison (la liste et ses raisons sont dans l'essai). Il a trouvé ce que le premier contrôle laissait passer : douze consoles sculptées, des étoiles de laiton et le dessous des ardoises qui débordent. La CI n'a pas Blender et saute cet essai.

`python tools/orea_01/sauge07/tests/test_import.py` rejoue l'entrée dans Unreal sur un moteur feint (`moteur_feint.py`). Toute l'importation court jusqu'au bout, et l'essai vérifie que :

- chaque réglage d'une matière est bien lu par sa matière maîtresse, car Unreal accepte sans un mot un réglage qui ne sert à rien ;
- seuls les modèles dont le fichier a changé sont importés de nouveau, tous quand la façon de les importer change, et celui qui change de matières repart de zéro ;
- une pièce refaite à neuf entraîne la maison et sa carte : aucun blueprint ne garde un trou à sa place ;
- la marche du héros dit vrai : un mur sur son chemin est une erreur, une porte close qui le laisse passer aussi ;
- un fichier abîmé, ou une autre copie de travail, arrête tout avant le premier import ;
- chaque nuance écrite en HLSL se compile, si `glslangValidator` est installé ;
- la flamme d'une lanterne éclaire au loin comme une vraie, sans blanchir la paroi qui la touche.

`controle.py MODULE:PIECE` cherche aussi les morceaux qui flottent. Il ne voit pas deux étoffes qui se croisent : cela se regarde en image.

## Essais dans Unreal

`seance.py`, lancé sur le poste, ouvre l'éditeur, importe le kit, prend les vues, mesure et referme. Il refuse de commencer si un éditeur est déjà ouvert, et il ne ferme que le sien.

```
python -X utf8 seance.py libre                                   # personne d'autre n'a l'éditeur
python -X utf8 seance.py ouvrir                                  # puis : attendre ; api
python -X utf8 seance.py etape textures matieres modeles maison carte
python -X utf8 seance.py etape vues                              # puis : etape jeu ; bilan ; fermer
```

Un import interrompu reprend où il s'était arrêté avec `etape suite`.

Premier essai, le 2 janvier 2027, sur une RTX 3070 Ti ([journal](../../logs/orea/MaisonSauge07.json)) :

- les 142 modèles entrent sans erreur ;
- dehors, 82 images par seconde avec la maison et 94 sans elle ; dedans, 76. Mesures prises dans l'éditeur, en 1518 × 699 : elles ne valent pas pour un jeu compilé en 1440p ;
- la porte fermée arrête le héros, la porte ouverte le laisse entrer ;
- **la rampe l'arrêtait au palier de l'escalier.** Son volume penché ne laissait que 66 cm à une capsule de 70. Le calcul du plan ne l'avait pas vu, car il comptait 34 cm de rayon au lieu de 35. Les deux sont corrigés ; l'escalier reste à rejouer dans Unreal.

Ce que ces vues montrent et qu'il reste à corriger : le jour passe autour du conduit du poêle et par quelques joints d'ardoises, un vide se voit entre le soubassement et le ponton, les ombres sont trop noires, la lumière des lanternes trop jaune, les vitres trop sombres et le lierre trop clair.

Trois pièges de l'éditeur : il ne rend aucune capture en arrière-plan tant que `bThrottleCPUWhenNotForeground` est actif (`seance.py` s'en occupe) ; la première image après un saut de caméra montre des modèles Nanite incomplets ; il jette les triangles sans surface, que la fabrique retire donc elle-même.

## Ce que le jeu lit

- **Porte** : l'acteur porte `Porte_<maison>` et `Battant=96,0`, soit l'angle d'ouverture et la distance de la charnière au pivot, en centimètres. Sans l'étiquette `Battant`, `orea_play.py` garde la porte des trois premières maisons.
- **Maison vendue** : l'acteur `BP_MaisonSauge07` porte `Maison_MaisonSauge`, et `BP_Sauge07_Interieur` porte `Exemple_MaisonSauge`. À l'achat, le décor d'exemple s'efface et les meubles du joueur prennent sa place ; le bâti et le groupe Vie restent.
- **Atelier** : `orea_mobilier.py` connaît les deux bâtis. Le jour où la nouvelle maison entre sur le quai, `BATI['MaisonSauge']` passe à `'sauge07'`, dans la même fusion que la carte. Un plan dessiné avant garde tout ce que les nouveaux murs laissent en place ; le reste retourne à l'atelier. Si la carte et ce réglage ne disent pas la même chose, le journal d'Unreal le signale.
- **Finitions** : Origine, Aurore et Crépuscule changent la peinture des volets et des croisées, et les étoffes des rideaux. `matieres.json` décrit chaque habit ; l'import fabrique `MI_Sauge07_<matière>_Aurore` et `_Crepuscule`, et pose l'étiquette `Finitions=Volet+Croisee` sur les pièces concernées. `orea_finitions.py` les échange sur place, sans rien enregistrer.
- **Lumière du logis** : Éteinte, Ambre ou Clair de lune règlent les lampes du dedans. Les lanternes de la rue (étiquette `Bati`) ne changent pas, et un feu baisse sans jamais s'éteindre.
- **Groupes** : chaque composant porte le nom de son groupe en étiquette. Un groupe s'allume ou s'éteint d'un bloc.
- **Pluie** : le paramètre `Averse`, de 0 à 1, mouille ce qui est dehors et laisse l'intérieur sec.
- **Ancres** : flammes, trophées, rayons, lanternes et fumée sont dans `kit.json`, en mètres, dans le repère de leur pièce.

Le repère de la maison : origine au milieu du seuil, au niveau du plancher, façade vers -Y, hauteur vers +Z. Le ponton est 49 cm plus bas.

## Sources

Les onze jeux de matières viennent de Poly Haven, sous CC0. Auteurs, adresses, tailles et empreintes : `assets/library/orea/sources-maison-sauge.json`. Les motifs des tapis, des cartes et des pages sont dessinés par `peint.py`. Aucune ressource payante ni réservée à un usage non commercial.

## Limites connues

- Les flammes sont des volumes simples ; leur mouvement vient de la matière dans Unreal.
- La maison pèse environ 4,1 millions de triangles en 145 pièces, pensés pour Nanite. Sans Nanite, il faudra des versions allégées.
