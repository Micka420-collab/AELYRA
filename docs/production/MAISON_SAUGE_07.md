# La Maison Sauge 07

La maison à colombages du quai, refaite d'après l'image donnée par Micka le 2 janvier 2027. Tout le modèle sort de `tools/orea_01/sauge07/` : aucune maille n'est dans le dépôt, le poste de développement la fabrique.

**État : bâtie, meublée et vérifiée par le calcul, vue dans des rendus Blender. Les essais dans Unreal sont notés plus bas ; tant que cette partie est vide, rien n'a été essayé dans le jeu.**

## Ce qu'elle contient

| Groupe | Pièces | Rôle |
|---|---|---|
| Bâti | murs, soubassement, marches, colombages, charpente, rives, ardoises, cheminée, poêle de pierre, fenêtres, rosace, porche, gouttières, foyer, planchers, lambris | la maison nue, celle qu'on achète |
| Vie | feux, rideaux et bougies des fenêtres, lanterne du poêle, coffre, pupitre et journal | ce qui reste à l'achat : une maison vide n'est jamais éteinte |
| Mezzanine | plancher haut, escalier, garde-corps, deux lanternes | l'agrandissement « Mezzanine » déjà vendu par les règles du logement |
| Jardin | jardinières, jarres, pots, tonneaux, caisses, mousses, feuilles mortes | le décor du seuil |
| Lierre | lierre du poteau, rosier blanc de la rive | la plante qui grandit avec l'âge de la maison |
| Exemple | une décoration complète du rez-de-chaussée et de l'étage | montre ce qu'un joueur peut composer ; chaque meuble est une pièce séparée |

Les deux toits se croisent et chaque ardoise est posée une à une, en rangs réguliers, sur les deux rangs du dessous. La couverture s'enroule sur les rives : c'est la bande d'ardoises qu'on voit de la rue. Deux conduits de pierre la traversent, celui de la cheminée au fond et celui du poêle à gauche du pignon ; chevrons, voliges et pannes s'ouvrent autour d'eux. Les fenêtres et la rosace sont en verre teinté serti de plomb. La porte s'ouvre vers la pièce, autour de ses propres gonds.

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
| `matieres.json`, `textures.py`, `peint.py` | matières, sources vérifiées, motifs peints par le code |
| `atelier.py`, `essai.py`, `fabrique.py` | tout ce qui parle à Blender, sous GPL 3.0 ou ultérieure |
| `controle.py`, `plan.py` | les contrôles |

## Ce qui est vérifié sans moteur

`python tools/orea_01/sauge07/tests/test_maison.py` construit chaque pièce puis parcourt la maison :

- aucune face à l'envers dans un morceau fermé, aucune matière inconnue, aucune pièce au-dessus de 180 000 triangles, sauf le toit (200 000) ;
- porte ouverte, un héros de 34 cm de rayon et 1,80 m va du ponton au feu, à la table, au lit, aux livres, aux trophées et à l'étage, sans marche de plus de 30 cm ;
- porte fermée, il n'entre pas ;
- aucun meuble n'est enfoncé dans un autre de plus de 3 cm.

`controle.py MODULE:PIECE` cherche aussi les morceaux qui flottent. Il ne voit pas une feuille isolée retournée, ni deux étoffes qui se croisent : cela se regarde en image.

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
- La maison pèse environ trois millions de triangles, pensés pour Nanite. Sans Nanite, il faudra des versions allégées.
