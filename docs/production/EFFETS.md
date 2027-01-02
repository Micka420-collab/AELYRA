# Effets, gestes et sons d'attaque

État : l'**épée** est faite pour trois techniques sur huit (Entaille de Suture, Ourlet tournant, Treizième Point), la **hache** pour quatre sur huit (Coup de Strate, Bond de faille, Éboulement, Éclat de la Fracture). Les autres armes ont leurs gestes, pas encore leurs effets ni leurs sons. **Rien n'a encore été vu dans Unreal** : les images ci-dessous sortent d'un aperçu à part, avec des mannequins d'essai.

![Épée : Entaille de Suture, Ourlet tournant et Treizième Point. Aperçu hors d'Unreal.](images/effets-epee.jpg)

![Hache : Bond de faille, Coup de Strate, Éboulement et Éclat de la Fracture. Aperçu hors d'Unreal.](images/effets-hache.jpg)

## La règle de style

1. **La classe donne la forme et la couleur.** Épée : couture. Hache : strate. Bâton : écho. Cloche : nom rayé. Arc : courant.
2. **L'élément donne la matière** : acier, pierre, sève, givre, braise, orage, écho.
3. **La puissance donne l'intensité**, sur quatre niveaux. Un coup de base ne brille jamais autant qu'un coup de grâce.
4. **Le danger se lit au sol sans dépendre de la couleur** : bord épais, hachures à 45° qui avancent, remplissage qui touche le bord à l'instant de l'impact.

Tout est dans [style.json](../../design/vfx/style.json). `python tools/vfx/palette.py` mesure l'écart entre les teintes, aussi pour les trois formes de daltonisme. Les motifs suivent [ORIGINALITE.md](ORIGINALITE.md) : pas de cercle runique, des anneaux rompus, des filaments qui se déplient puis s'effacent.

## Comment ça marche

Un effet est une fiche JSON, sans code. Elle empile des **couches** : une forme (croissant, fil, plaque, essaim, lames d'ardoise…), une matière (déchirure, couture, pierre feuilletée, terre qui jaillit…) et des valeurs, qui peuvent être des formules du temps. Une couche se pose sur une coupe de l'arme par son nom, par exemple « chute ».

- **Sans état.** Chaque image se calcule depuis l'âge de l'effet. Rien n'est simulé d'une image à l'autre : un joueur qui arrive au milieu voit la même chose, et un effet se rejoue à l'identique.
- **Un seul moteur.** [native/vfx](../../native/vfx) lit les fiches en C++17, sans dépendance. Le jeu et l'aperçu partagent ce code et les mêmes matières HLSL.
- **Le serveur décide.** Les durées viennent de `cast_s` et `recover_s`. L'image se cale dessus et ne change aucune règle.
- **La caméra encaisse.** Une secousse peut resserrer le champ de vision (`serre`, 15 % au plus) et pousser l'œil dans le sens du coup (`pousse`, 30 cm au plus). Seulement pour ses propres coups et ceux qu'on reçoit, et selon le réglage du joueur.
- **Le sol s'ouvre pour de vrai.** `effondrement` et `brisure` suivent les mêmes joints de dalles : le pixel descend dans la fosse, avec ses couches de terre et la lumière qui dort au fond. `sursaut` fait bondir les dalles au passage d'une onde. Aucun décor n'est modifié.
- **Une dalle arrachée garde la pierre du lieu.** Son dessus relit le sol réel à l'endroit d'où elle vient ; seuls les bords cassés et les flancs montrent de la pierre fraîche.
- **La cible reste visible.** La grande plaie et l'éclair passent derrière le corps, une fente étroite devant. La poussière part dans le dos de la cible et retombe.
- **Un choc se lit d'un coup d'œil.** Deux ou trois images nettes, en deux tons, sans effets : héros, cible et arme. Le flou radial se fait en deux passes, une étincelle ne descend jamais sous un pixel.

| Phase | Elle commence | Elle montre |
|---|---|---|
| `geste` | au début de l'incantation | l'arme et le corps |
| `marque` | avec l'annonce du danger | la zone au sol |
| `coup` | quand le serveur confirme | le lâcher |
| `impact` | au contact, une fois par corps touché | le choc |
| `zone`, `etat` | avec un sol actif, avec un état | ce qui dure |

| Dossier | Contenu |
|---|---|
| `design/vfx/fiches` | les effets, un fichier par classe, et les modèles communs |
| `design/vfx/gestes` | 55 gestes et 8 gardes, en quelques poses clés |
| `design/vfx/couches.json` | les formes et les matières, avec leurs valeurs |
| `design/vfx/coupes.json` | le trajet des armes, mesuré sur les gestes |
| `design/vfx/sons.json`, `prises.json` | les sons, et l'origine des prises réelles |

## Voir une attaque

Il faut Python, Node avec Playwright, et ffmpeg pour le film.

```
pip install numpy==2.6.0 scipy==1.18.1 scikit-image==0.26.0 pillow==13.0.0 fast-simplification==0.2.0 ziglang==0.17.1
python tools/vfx/mannequin.py corps.json
python tools/vfx/textures.py images
python native/vfx/apercu/construire.py corps.json images page.html epee
node tools/vfx/planche.mjs page.html planche.jpg "0.95:1.4:0.05" 4 480 270
```

Après une retouche de fiche, seules les deux dernières lignes sont à refaire : une seconde pour la page, puis une demi-seconde par image. `tools/vfx/filmer.mjs` tourne le film et exporte les sons joués ; `tools/vfx/mixer.py` en fait la bande, calée sur les mêmes instants.

## Sons et droits

Chaque son est une recette. Il part de prises réelles (roche qui casse, tir de mine, canon, éboulis, bois fendu, acier, étoffe) ; des couches calculées les renforcent : l'air de la lame vient de son vrai trajet, et chaque pierre sonne quand l'image la pose. Une arme, un fichier : l'épée dans `sons.py`, la hache dans `sons_hache.py`.

- Les **99 prises** sont en CC0, en domaine public, en CC BY ou sous la permission écrite de l'université de l'Iowa. [prises.json](../../design/vfx/prises.json) donne pour chacune l'auteur, la licence, la page et l'empreinte. Un autre fichier est refusé.
- **Aucun fichier audio n'est dans le dépôt.** Le dossier se donne par `AELYRA_SONS`. Sans lui, les recettes sortent avec leurs seules couches calculées, plus courtes ; les durées écrites sont celles des sons complets.
- `ecoutee` reste à `false` tant qu'une personne n'a pas entendu la prise. Rien ne part dans le jeu avant.

Crédits à afficher dans le jeu :

| Prises | Auteur et titre | Licence |
|---|---|---|
| `roche_casse_04` à `06`, `eboulis_01` à `04` | Matt Rogalsky, [Quarry, Wolfe Island, Ontario - Rocks vs. crumbling cliffs](https://archive.org/details/aporee_50020_57052) | CC BY 3.0, sons modifiés |
| `grave_01` | Vincent Duseigne, [83136 Mazaugues, France - Exploding dynamite](https://archive.org/details/aporee_34293_39423) | CC BY 3.0, son modifié |
| `cuir_tord_01` à `03` | « D W », aujourd'hui « DWOBoyle » | CC BY 3.0 à la collecte, CC BY 4.0 sur la page actuelle, sons modifiés ; citer les deux |
| `bol_chante_01` à `03`, `arc_lache_05` et `06`, `fleche_passe_03` | University of Iowa Electronic Music Studios (Lawrence Fritts) | permission écrite, crédit de courtoisie |

Le code, les gestes, les matières et les images sont écrits pour AELYRA avec l'aide de Claude. Ni contenu Fab, ni contenu d'Epic, ni image générée : le mannequin et les images sortent de formules.

## Budgets

| Qualité | Couches | Lampes | Grains | Distance |
|---|---:|---:|---:|---:|
| Faible | 70 | 0 | 35 % | 34 m |
| Moyenne | 120 | 2 | 60 % | 45 m |
| Élevée | 190 | 4 | 100 % | 60 m |
| Ultra | 280 | 6 | 125 % | 75 m |
| Cinématique | 420 | 6 | 160 % | 120 m |

Quand le budget est plein, les effets des alliés partent d'abord, puis les détails lointains. Les dernières couches gardées s'effacent peu à peu, et deux couches n'échangent jamais leur ordre. Une zone de danger n'est jamais retirée.

Chaque éclat est compté, toutes attaques confondues : trois par seconde au plus, dont deux pour les autres joueurs et les créatures, afin que le coup du joueur garde le sien. Un éclat de trop est presque éteint, avec sa lampe. Une phase qui dépasse la limite à elle seule est refusée à la lecture. L'option « flashs réduits » les baisse encore à 35 %.

Un son part une seule fois, même si l'horloge du jeu recule. En retard de plus de 0,15 s, il ne part plus : un impact appris en retard se joue donc à l'instant où le jeu l'apprend.

**Ces budgets sont des limites écrites, pas des mesures** : aucune carte graphique n'a encore été mesurée.

## Ce qui est vérifié

- Chaque effet est joué du début à la fin aux cinq qualités, sans nombre infini ni budget dépassé, aussi sous contrôle mémoire.
- 600 fiches abîmées au hasard sont lues ou refusées, sans plantage. Le refus dit quelle couche et pourquoi : clé inconnue, liste mal écrite, coupe absente, valeur démesurée, départ qui dépend de l'âge de la couche.
- Les promesses ci-dessus sont rejouées en foule, avec une horloge qui recule, un joueur qui arrive au milieu et des places illisibles.
- L'incantation de chaque fiche égale celle de la règle, et les 40 techniques des classes et les 6 des voies frappent à 0,08 s près de l'instant où le serveur compte le coup. Un bond ou une ruée frappe pendant son quart de seconde de trajet.
- Chaque paire permise de forme et de matière se compile dans un navigateur, soit 275 aujourd'hui.
- Les sons sont sains et identiques d'un calcul à l'autre, et ils collent aux noms cités par les fiches.

## Ce qui manque

- L'essai dans Unreal, puis la mesure sur le PC et sur une petite carte. À reproduire là-bas : le sol du lieu lu par une Runtime Virtual Texture, le flou en deux passes, et la réfraction qui se replie au bord de l'écran au lieu de baver.
- Les effets et les sons des autres techniques, des états et des créatures.
- Le modèle définitif des armes : la hache feuilletée de l'aperçu est une proposition.
- Une écoute par une personne : les sons ont été mesurés, jamais entendus.
- L'intensité liée au palier du joueur : aura, traînée et impact réservés aux hauts niveaux.
