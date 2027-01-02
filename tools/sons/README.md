# Atelier des sons

De vrais enregistrements, libres de droits pour un jeu vendu, coupés et contrôlés pour AELYRA. Ce dossier contient les outils, les recettes et la provenance. **Aucun son n'est dans le dépôt** : ils vivent dans le dossier partagé du projet, `sons/`.

État : 1 501 sons rangés. Ils sont mesurés et contrôlés par des outils, mais personne ne les a encore écoutés. Aucun ne doit être publié ni déclaré final avant une écoute : c'est le rôle de la page décrite plus bas.

## Ce qui est déjà rangé

| Dossier | Contenu | Sons |
|---|---|---|
| `port` | Pas des héros, harnais, réceptions, eau, brasero, gréement, bois, amarres, lanternes, gouttes, cloche | 106 |
| `effets` | Matière des effets d'attaque | 99 |
| `interface` | Pages, parchemin, plume, pièces, bourse, cuir, étoffe, bois posé, dés, clés, armes, tiroirs | 111 |
| `forge` | Marteau sur fer rouge, jaune et blanc, enclumes, soufflet, trempe, charbon, étau, palan, foyer | 48 |
| `haltes` | Écran de choix des héros : verres, sifflement, rires, cailloux, puits, feuilles, gouttes dans une citerne, mouettes | 48 |
| `scenes` | Première scène animée | 41 |
| `arrivee` | Arrivée à Oréa : foule de fête, acclamations, enfants sur le ponton, voix qui tirent la corde | 28 |
| `histoire` | Les 46 grandes scènes de l'année : souffles et toux des Titans, dalles accordées, cloches fêlées, ville qui tinte et qui cloue ses volets, vrais fils qui chantent dans le vent, foules, rires, portes, pas d'enfant, un quai qui compte « un, deux, trois » | 190 |
| `recit` | Huit courtes scènes montées pour l'oreille, à écouter avant de choisir ; dans le jeu, c'est le moteur qui joue chaque son | 8 |
| `craquements` | Plancher, vieux bois, charpente, porte, chaise, arbre | 39 |
| `voix` | Notes chantées tenues | 24 |
| `ambiances` | Boucles d'ambiance | 16 |
| `originaux` | Prises entières pour la musique : chœur, orchestre, bêtes, orages, chapelle gothique, instruments de rue, alto, cornemuse, citerne | 743 |

`provenance.json` donne pour chaque son ses prises d'origine, leur auteur, leur licence, leur page et le passage utilisé. Les sons d'un recueil de forgeron portent la mention « Public Domain Mark », et ses auteurs y ont joint leur accord écrit, usage commercial compris ; treize de ces prises sont aussi publiées par eux sous CC0, et la dernière colonne donne alors cette adresse. `CREDITS.md` réunit les crédits, ceux qui sont obligatoires en tête.

## Licences admises

CC0, Public Domain Mark, CC BY 3.0 et 4.0 (crédit obligatoire), domaine public du National Park Service, et la permission écrite de l'université de l'Iowa (`textes/`). Jamais NC, ND ni SA, ni un son que son auteur dit fait par une IA. Quand le texte d'un recueil est plus strict que son étiquette, c'est le texte qui compte.

Un site qui refuse les agents n'est pas contourné : on cherche ailleurs.

## Le chemin d'un son

1. **Chercher** : `bsd_cherche.py`, `fsd_cherche.py`, `ia_cherche.py`.
2. **Prendre** : `prendre*.py`. Chaque fichier est pris un par un, contrôlé par l'empreinte du site, et gardé avec sa licence. Un original n'est jamais modifié.
3. **Repérer** : `evenements.py`, `pas.py`, `passages.py`, `choisir_fenetre.py`, `planche.py`.
4. **Couper**, d'après une recette de `recettes/` : `decouper.py` (coups isolés), `couches.py` (prises superposées), `boucler.py` (boucles sans raccord), `resonner.py` (prise sèche placée dans l'écho d'un vrai lieu, mesuré sur un coup bref), `monter.py` (scène entière sur une ligne de temps : semis de passages, corps accordé, fêlure, voyelle tenue, boucle enroulée dont la fin s'éteint au début). `recette.py` aide à écrire ces recettes. Sortie : WAV 48 kHz, 24 bits, attaque à 3 ms du début, même niveau perçu dans une famille, crête vraie à -1 dBTP au plus.
5. **Contrôler** : `controler.py`, `controler_boucles.py`, `gammes.py` (la cadence annoncée par une gamme est-elle la vraie ?), puis `oreille.py` (YAMNet), `oreille2.py` (AST) et `mots.py` (Whisper), qui cherchent une voix, un moteur ou un oiseau de trop.
6. **Ranger** : `ranger.py` écrit le catalogue, les sources et les crédits. `deposer.py` fait de même pour les prises entières. `sceller.py` relit ensuite chaque fichier rangé et compare le son lui-même, pas ses étiquettes.
7. **Garder la preuve ici** : `resumer.py`.
8. **Dire où chaque son se joue** : `table_scenes.py` vérifie `recettes/table_histoire.json` contre les sons rangés et contre le livret des scènes, légende par légende, puis écrit la table pour le moteur et pour les gens. `recit.py` pose ensuite des sons rangés sur une ligne de temps, pour écouter un moment entier.

## La page d'écoute

`ecoute/preparer.py` fabrique une page où l'on écoute les sons rangés et où l'on dit, pour chacun, « Garder » ou « À refaire ». Chaque famille y tient dans une seule bande, avec le dessin de son spectre et ses crédits. Elle s'ouvre sur une courte liste, les sons que le jeu utilise en premier. Il faut `ffmpeg` et Pillow.

```sh
python -I tools/sons/ecoute/preparer.py <dossier des sons rangés> <sortie>
node tools/sons/ecoute/essai.js <sortie>
```

- `familles.json` donne le nom et la place de chaque famille. Un son rangé qui n'y a pas sa place arrête la fabrication. Deux rubriques peuvent se partager un dossier, et une ligne réunir plusieurs familles.
- `essai.js` ouvre la page dans un navigateur, sur téléphone et sur ordinateur, et vérifie les gestes un par un. Il demande Playwright.
- La page et ses bandes ne vont pas dans le dépôt : elles contiennent les sons.

## Essais

Il faut Python 3.12 ou plus récent. Les contrôles des sons et la page d'écoute demandent aussi ffmpeg.

```sh
python -m pip install -r tools/sons/exigences.txt
python -m unittest discover -s tools/sons/tests -t .
```

Les essais fabriquent des sons dont la réponse est connue : niveau de référence de la recommandation UIT-R BS.1770, attaque, raccord des boucles, durée d'écho d'une salle, cadence d'une gamme, accord d'une dalle, crédit de chaque prise, refus d'un original modifié. Trois petits sons passent par toute la page d'écoute, du fichier au MP3 ; là où ffmpeg manque, une doublure prend sa place. Ils vérifient aussi qu'aucun son n'entre dans le dépôt public, que chaque crédit obligatoire est écrit, que chaque son rangé a sa place sur la page d'écoute, que la table des scènes ne cite que des sons rangés et que chaque recette est bien celle que son script écrit.

Les fichiers `recettes/ecrire_*.py` écrivent les recettes et les règles de contrôle d'un lot ; les `recettes/lot-*.json`, qui portent des chemins de la machine, restent hors du dépôt. `histoire.json`, un mégaoctet, n'y est pas non plus : `ecrire_histoire.py` le refait à l'identique en une seconde.

L'atelier travaille dans `~/.cache/aelyra/atelier-sons`, ou dans le dossier donné par `AELYRA_ATELIER_SONS`.
