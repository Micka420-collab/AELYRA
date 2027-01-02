# Atelier des sons

De vrais enregistrements, libres de droits pour un jeu vendu, coupés et contrôlés pour AELYRA. Ce dossier contient les outils, les recettes et la provenance. **Aucun son n'est dans le dépôt** : ils vivent dans le dossier partagé du projet, `sons/`.

État : la première livraison est complète, 1 225 sons. Les sons sont mesurés et contrôlés par des outils, mais personne ne les a encore écoutés. Aucun ne doit être publié ni déclaré final avant une écoute.

## Ce qui est déjà rangé

| Dossier | Contenu | Sons |
|---|---|---|
| `port` | Pas des héros, harnais, réceptions, eau, brasero, gréement, bois, amarres, lanternes, gouttes, cloche | 106 |
| `effets` | Matière des effets d'attaque | 99 |
| `interface` | Pages, parchemin, plume, pièces, bourse, cuir, étoffe, bois posé, dés, clés, armes, tiroirs | 111 |
| `forge` | Marteau sur fer rouge, jaune et blanc, enclumes, soufflet, trempe, charbon, étau, palan, foyer | 48 |
| `scenes` | Première scène animée | 41 |
| `craquements` | Plancher, vieux bois, charpente, porte, chaise, arbre | 39 |
| `voix` | Notes chantées tenues | 24 |
| `ambiances` | Boucles d'ambiance | 16 |
| `originaux` | Prises entières pour la musique : chœur, orchestre, bêtes, orages, chapelle gothique, instruments de rue, alto, cornemuse | 741 |

`provenance.json` donne pour chaque son ses prises d'origine, leur auteur, leur licence, leur page et le passage utilisé. `CREDITS.md` réunit les crédits, ceux qui sont obligatoires en tête.

## Licences admises

CC0, Public Domain Mark, CC BY 3.0 et 4.0 (crédit obligatoire), domaine public du National Park Service, et la permission écrite de l'université de l'Iowa (`textes/`). Jamais NC, ND ni SA, ni un son que son auteur dit fait par une IA. Quand le texte d'un recueil est plus strict que son étiquette, c'est le texte qui compte.

Un site qui refuse les agents n'est pas contourné : on cherche ailleurs.

## Le chemin d'un son

1. **Chercher** : `bsd_cherche.py`, `fsd_cherche.py`, `ia_cherche.py`.
2. **Prendre** : `prendre*.py`. Chaque fichier est pris un par un, contrôlé par l'empreinte du site, et gardé avec sa licence. Un original n'est jamais modifié.
3. **Repérer** : `evenements.py`, `pas.py`, `passages.py`, `choisir_fenetre.py`, `planche.py`.
4. **Couper**, d'après une recette de `recettes/` : `decouper.py` (coups isolés), `couches.py` (prises superposées), `boucler.py` (boucles sans raccord). Sortie : WAV 48 kHz, 24 bits, attaque à 3 ms du début, même niveau perçu dans une famille, crête vraie à -1 dBTP au plus.
5. **Contrôler** : `controler.py`, `controler_boucles.py`, puis `oreille.py` (YAMNet), `oreille2.py` (AST) et `mots.py` (Whisper), qui cherchent une voix, un moteur ou un oiseau de trop.
6. **Ranger** : `ranger.py` écrit le catalogue, les sources et les crédits. `deposer.py` fait de même pour les prises entières. `sceller.py` relit ensuite chaque fichier rangé et compare le son lui-même, pas ses étiquettes.
7. **Garder la preuve ici** : `resumer.py`.

## Essais

```sh
python -m pip install -r tools/sons/exigences.txt
python -m unittest discover -s tools/sons/tests -t .
```

Les essais fabriquent des sons dont la réponse est connue : niveau de référence de la recommandation UIT-R BS.1770, attaque, raccord des boucles, crédit de chaque prise, refus d'un original modifié. Ils vérifient aussi qu'aucun son n'entre dans le dépôt public et que chaque crédit obligatoire est écrit.

Les fichiers `recettes/ecrire_*.py` écrivent les recettes et les règles de contrôle d'un lot ; les `recettes/lot-*.json`, qui portent des chemins de la machine, restent hors du dépôt.

L'atelier travaille dans `~/.cache/aelyra/atelier-sons`, ou dans le dossier donné par `AELYRA_ATELIER_SONS`.
