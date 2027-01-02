# Musique et ambiances

État : **44 pièces et cinq ambiances sont prêtes.** Micka a choisi « Le Serment » et « Le géant passe », puis en a gardé 31 autres sur sa table d'écoute, le 2 janvier 2027. Trois de celles-là ont changé depuis et sont à réécouter : la musique du choix du héros, le combat en forêt et le Casque rouge. Les 16 signaux courts n'ont pas encore été écoutés. 45 pièces de la première manière restent dans le dépôt pour leurs notes et seront réécrites. Le chef d'orchestre du jeu est écrit et essayé hors du jeu. **Rien ne joue encore dans Unreal.**

`python tools/audio/aelyra_son.py liste` donne l'état de chaque pièce.

## La règle du monde

Les huit cités portent huit notes. Ensemble, elles font **le Serment** : ré, *un blanc*, sol, mi, la, do, si, ré. Le blanc est la place de Halmyre, la cité noyée : un fa dièse que le monde a oublié.

- Toute la musique n'emploie que do, ré, mi, sol, la, si. Aucun accord n'est donc majeur ou mineur au sens plein : il manque la tierce du ton. Le joueur l'entend sans savoir ce qui manque.
- Le fa dièse revient avec la révélation de la semaine 43, dans une couche à part, `tierce`. Le treizième coup de la première arrivée le fait entendre une seconde.
- Une cloche du monde ne sonne jamais sa tierce.
- Oréa marche : un pas toutes les 8,000 secondes. La fête du quai dure douze pas exactement, et la mélodie se tait quand le pied tombe.

L'outil refuse une partition qui enfreint ces règles.

## La direction

Micka a choisi « Le géant passe » : un cerf appelle, puis l'orchestre grandit au pas d'une chose immense. Chaque zone suit cet esprit, avec sa bête et son grand moment.

1. **De vrais instruments, de vraies voix, de vraies bêtes.** Le calcul complète ; il ne remplace pas.
2. **Le silence est une note.** Un grand moment naît d'un creux et tient au moins huit secondes.
3. **Aucun souffle constant sous la musique** : même vrai, un lit de vent se lit comme un défaut.
4. **Aucun tintement aigu isolé** : Micka a fait retirer le triangle.
5. **La musique ne trahit jamais un secret** : elle annonce un ennemi visible, jamais un ennemi caché.

## Une musique qui suit le jeu

Chaque pièce est coupée en couches, rendues ensemble, de la même longueur à l'échantillon près. Leur somme est exactement le mélange réglé : ouvrir une couche ne change pas le niveau des autres.

| Genre | Couches, dans l'ordre où le jeu les ouvre | Quand |
|---|---|---|
| `exploration`, `ville` | `fond`, `vie`, `chant`, `ombre` | la promenade ; `ombre` quand un danger est visible ; de 21 h à 5 h, `nuit` remplace `vie` et `chant` quand la zone en a une |
| `combat` | `pouls`, `combat`, `chant`, `peril` | l'engagement, la mêlée, l'élan, la vie basse |
| `boss` | `phase1`, `phase2`, `phase3`, `chant` | les phases ; `chant` s'ouvre quand l'équipe se coordonne |
| `fete` | `luth`, `cadre`, `caisse`, `flute`, `violon`, `foule`, `orchestre`, `choeur` | un musicien de plus à chaque étape |
| `choix` | `fond`, puis `blade`, `axe`, `staff`, `necromancer`, `bow` | la sélection du personnage : la couche du héros qu'on regarde |
| `passage` | propres à la pièce, avec `geant` placé dans le monde | un Titan passe : la seconde `pied` se cale sur son vrai pas |

**Le Quai des Marées** ([orea_quai.py](../../tools/audio/oeuvres/zones/orea_quai.py)) est la suite de la première arrivée. Oréa ne marche plus : l'air de la fête revient deux fois plus lent, les cordes gonflent toutes les huit secondes vers un pas qui ne vient pas, et le premier temps qui suit reste vide. Son passage, « Une ville accoste », se cale sur la halte d'un autre Titan au bout du Môle : sa corne dit ré, un blanc, le phare répond sol, la fête renaît, puis le pied tombe là où l'air avait gardé sa place.

Le calme ne joue pas sans cesse : il laisse la place à la nature, puis revient. Un passage ne se répète pas dans l'heure.

**Le choix du héros** ([choix.py](../../tools/audio/oeuvres/choix.py)) est une seule musique de douze pas du Titan, jouée de cinq façons. Regarder un héros ouvre sa couche, le choisir joue son salut, et quand il prête serment sa première note répond tout de suite ; les quatre autres la reprennent au pas suivant du Titan. `livrer choix` écrit aussi `reperes.json`, avec les noms d'instants de la scène.

**Les cinq haltes** ([haltes.py](../../tools/audio/oeuvres/haltes.py)) sont les lieux autour des héros. Chacune est un fond clairsemé et une chose qui répond au pas : les flotteurs des filets, les cailloux, la goutte du puits, les verres de la noce, les graines dans le vent. Elles durent un tour de la musique du choix et partent avec elle. Ce qui sonne est accordé sur ré, mi, sol ou la, donc juste avec l'orchestre à tout moment. Le deuxième verre se tait toujours : la règle est écrite dans `reperes.json`, avec l'instant du rire et celui où le pied passe au-dessus. L'écran s'ouvre sur quinze secondes de route : quelqu'un siffle, l'orchestre finit la phrase, et la musique du choix part juste avant le troisième pas. Dans la musique comme dans les haltes, le pied se pose une seconde après le début du fichier.

Niveaux des fichiers, toutes couches ouvertes : exploration et ville −28 LUFS, fête et combat −23, boss −20, passage −19, choix −18 ; crête à −1 dBTP au plus. Le reste se règle dans le jeu, sur les bus de [reglages.py](../../tools/audio/unreal/reglages.py).

## Le chef d'orchestre du jeu

[chef.h](../../native/audio/chef.h) décide quelle musique joue, quelles couches, à quel instant. À chaque battement, le jeu lui décrit la situation (le lieu, l'heure, les ennemis visibles, la vie, le gardien, l'équipe) ; il rend la feuille complète de ce qui doit sonner, avec des instants en heure du serveur. Il ne sait rien d'Unreal.

- **Le calme** joue deux tours et se tait un tour. Sa place ne dépend que de l'heure : deux joueurs côte à côte entendent la même mesure. Trois formes, tirées au sort sans répétition, évitent que la même promenade revienne.
- **La nuit**, la couche `nuit` prend la place de la vie et du chant. **Le danger** ouvre `ombre` pour un ennemi visible, entre quarante et douze mètres.
- **Un passage** n'arrive que si un vrai Titan passe : [pas.h](../../native/audio/pas.h) lit La Ronde une minute à l'avance, et le pied écrit dans la musique tombe avec le sien, à la milliseconde. Dès qu'il est décidé, aucun calme ne commence : la nature garde la parole.
- **Le combat** entre sur le temps, au plus 1,2 seconde après le premier coup. Ses couches s'ouvrent à la mesure, selon le nombre et le rang des ennemis, moins ceux que des compagnons retiennent.
- **Un gardien** a son lever, sa boucle par phases, sa mue sur la mesure et sa chute. Son chant ne s'ouvre que si l'équipe joue ensemble : accords, attaques coupées, compagnons relevés.
- **Les signaux** ont un rang, attendent le prochain demi-temps, ne se recouvrent jamais, et la musique s'efface un instant sous eux.

Les règles sont dans [chef.json](../../design/audio/chef.json), écrites à la main. [musiques.json](../../design/audio/musiques.json) vient des partitions : `aelyra_son.py tables` le réécrit, et un essai refuse un fichier en retard. Une règle fausse est refusée avec le fichier, l'endroit et le champ. Un lieu sans musique prête n'est pas dans la liste : il garde ses bruits.

`essai verifier` ([essai.cpp](../../native/audio/essai.cpp)) joue des journées entières, des combats, des boss et des parties au hasard, et contrôle chaque battement. La même partie donne la même feuille avec g++ et clang++. Un battement coûte environ deux microsecondes.

**Les platines.** [platines.h](../../native/audio/platines.h) joue la feuille. C'est un seul mélangeur, écrit en C++ à côté du chef : le jeu et les essais entendent la même chose. Unreal ne garantit pas que plusieurs sons lancés ensemble partent au même échantillon ; ici, toutes les couches viennent du même calcul.

- Chaque pièce se pose sur l'heure du serveur. La carte son dérive un peu : une nouvelle pièce repart toujours de l'heure juste, et une boucle qui s'est éloignée de deux centièmes de seconde y revient par un fondu.
- Un son pris en route commence à sa vraie place et s'ouvre d'autant plus doucement qu'il est en retard. Un signal en retard part de son début, ou se tait après une demi-seconde.
- Le fil du son n'attend jamais le jeu, et ne réserve ni ne rend de mémoire. Un fichier abîmé devient un silence, jamais un bruit.
- `FileTape` cache ce que le décodeur d'un fichier compressé fait mal : ses bords, et la reprise après un saut.

`essai verifier platines` ([essai_platines.cpp](../../native/audio/essai_platines.cpp)) le met à l'épreuve : retards, horloge qui saute, blocs de toutes tailles, deux fils à la fois. Le banc de [rejouer.py](../../tools/audio/rejouer.py) tient les mêmes promesses, écrites à part : sur trois parties entières, les deux donnent le même son à deux millionièmes près.

**Écouter une partie.** Une partie dit ce qui arrive au joueur, seconde par seconde, et jamais quoi jouer. Il y en a trois dans [parties/](../../tools/audio/parties) : une traque aux Sentiers d'Ambre, le Casque rouge à trois, le soir au quai.

```
python tools/audio/aelyra_son.py rendre sentiers_ambre_calme sentiers_ambre_passage combat_terre --vers SONS
python tools/audio/rejouer.py tools/audio/parties/une_traque.json --sons SONS --vers une_traque.flac
```

Ces parties ont montré ce qu'aucun contrôle ne voyait : un calme qui commençait onze secondes avant un Titan, un claquement quand une boucle est prise au milieu, un boss moins fort que les gardes de sa porte.

## Une note s'entend comme elle est écrite

Un chanteur qui tient un si, bouche ouverte, peut donner plus de force à sa troisième harmonique qu'à tout le reste. L'oreille entend alors un fa dièse aigu, comme un sifflement : la note même que le monde a oubliée. [justesse.py](../../tools/audio/justesse.py) écoute chaque note rendue, cherche les harmoniques étrangères à la gamme qui prennent le dessus, et les baisse le temps de la note. Il en a corrigé 43 dans les pièces prêtes : neuf dans la musique du choix du héros, celle que Micka avait signalée comprise, et quatre et deux au tuba du Casque rouge et du combat en forêt. Les autres sont dans quatre pièces que Micka avait déjà gardées : douze au violon du Quai des Marées, dix à celui de la fête, cinq à celui de la scène de l'arrivée, une dans le départ du Nécromancien. Là, la différence reste à plus de 12 dB sous la musique. « Le Serment » et « Le géant passe » restent tels quels : il n'y a rien trouvé.

## Se servir de l'outil

```
python tools/audio/aelyra_son.py liste                              # chaque pièce, son usage, son état
python tools/audio/aelyra_son.py verifier                           # relit les partitions, sans aucun enregistrement
python tools/audio/aelyra_son.py midi le_serment --vers DOSSIER     # pour ouvrir une partition dans un logiciel de musique
python tools/audio/aelyra_son.py banques --archives DOSSIER         # quelles banques prendre, et si elles sont intactes
python tools/audio/aelyra_son.py rendre heaume_rouge --vers DOSSIER
python tools/audio/aelyra_son.py livrer arrivee choix haltes --vers DOSSIER    # un dossier par livraison : pistes, repères, crédits
python -m unittest discover -s tests/audio
```

Python 3.13, `numpy==2.5.5 scipy==1.18.1 numba==0.68.1 soundfile==0.14.0`. Relire, essayer et exporter en MIDI ne demandent aucun son. **Rendre** demande les enregistrements, qui ne sont pas dans le dépôt :

| Variable | Contenu |
|---|---|
| `AELYRA_BANQUES` | les banques d'instruments et de voix |
| `AELYRA_SONS` | les sons du projet : effets, scènes, bêtes |
| `AELYRA_PRISES` | les prises nettoyées pour la musique |
| `AELYRA_RESERVE` | facultatif : garde les pupitres déjà rendus |

Le même code et les mêmes banques redonnent le même son. Le thème refait ne s'écarte du maître validé que de −120 dB.

## Poser les musiques dans Unreal

```
python tools/audio/aelyra_son.py ranger --maitres MAITRES… --vers jeu     # un FLAC par couche, nommé par musiques.json, et les crédits
py "…/tools/audio/unreal/musiques.py" "…/jeu"                            # dans l'éditeur, fenêtre Output Log
```

Un son compressé se décode mal au bord du fichier et juste après un saut. Chaque fichier porte donc 4 096 échantillons de plus à chaque bout : pour une boucle, sa propre fin puis son propre début ; pour le reste, du silence. Les platines sautent un peu avant l'endroit voulu, jettent ce début et ne jouent jamais la marge. L'essai leur donne un faux décodeur qui rend mille échantillons faux après chaque saut : elles jouent exactement ce qu'elles joueraient avec un fichier parfait.

Le lot pèse 239 Mo et reste hors du dépôt. [musiques.py](../../tools/audio/unreal/musiques.py) le lit en entier avant de toucher au projet : un fichier absent, coupé ou changé, et rien n'est importé. Il pose ensuite un son par couche dans `/Game/Aelyra/Musique/Jeu`, relit ce que l'éditeur a gardé et finit par `TOUT Y EST` ou `INCOMPLET`. Relancé, il ne refait que ce qui a changé. Il ne remplace jamais un son posé par quelqu'un d'autre, n'efface rien, et laisse 15 Go libres sur le disque. Il n'a encore tourné que sur un [faux éditeur](../../tests/audio/faux_unreal.py), pas sur le vrai.

## Écrire une pièce

Une pièce est une fonction qui rend un `Cadre` ([outils.py](../../tools/audio/oeuvres/outils.py)). Le modèle à suivre est [sentiers_ambre.py](../../tools/audio/oeuvres/zones/sentiers_ambre.py) pour une zone, [maillons.py](../../tools/audio/oeuvres/donjons/maillons.py) pour un donjon.

```python
m = Cadre('ma_zone_calme', 'Ma zone', 84, 'Dsus2 | C6 | Am7 | G/B')
m.voix('hautbois', 'hautbois', 'chant', 'chant').chante(1, 'D4:2 -:2 | G4:1.5 E4:.5_ A4:2 |', 0.55)
m.voix('cordes', 'violoncelles', 'fond', 'nappe').tient(1, 4, ['D3', 'A3'], 0.4)
```

- `chante` : une note et sa durée en temps ; `-` silence, `_` liée, `>` accentuée, `.` piquée. Une mesure incomplète est refusée.
- `tient` : mesure, durée en temps, notes, nuance.
- Le rôle (`chant`, `reponse`, `marche`, `frappe`, `basse`, `nappe`, `lueur`, `coup`) dit la place de l'instrument dans le mélange ; l'outil trouve le niveau.
- Un pupitre par idée : deux idées sur le même pupitre ne s'ouvriront pas séparément.
- Inscrire la pièce dans [repertoire.py](../../tools/audio/repertoire.py) : sans quoi ni l'outil ni les essais ne la voient.

## Les droits

[sources.json](../../design/audio/sources.json) est la liste fermée des enregistrements permis : auteur, licence, page. Le moteur note chaque fichier qu'il ouvre et écrit les crédits dans la fiche du morceau. Un son absent de la liste, ou sous une licence qui interdit la vente, arrête la fabrication.

**Quatre crédits sont obligatoires dans le générique** : les voix (VocalSet, CC BY 4.0), la salle (chapelle d'Aix, CC BY 4.0), la corne de la ville qui accoste (david m, CC BY 3.0) et les cailloux des éboulis (dhi67540, CC BY 4.0). S'y ajoute l'avis MIT entier de MuseScore General. Les œuvres d'origine, les 44 pièces et les cinq ambiances ont leur fiche dans la [bibliothèque](../../assets/library/CREDITS.md) ; `python -m audio.fiches`, depuis `tools/`, les remet à jour.

**Trente-neuf enregistrements portent « Public Domain Mark ».** C'est une étiquette qui dit qu'une œuvre est libre, pas un abandon de droits signé. L'un vient de la forge de Sound of Work, dont les auteurs autorisent par écrit les projets commerciaux. Les 38 autres sortent de 23 prises de Radio Aporee, dont la licence a été relevée une par une sur Internet Archive le 2 janvier 2027. Les règles du site, lues le même jour par un outil qui a pu servir une copie ancienne, disent qu'une licence choisie ne se retire pas et que publier « implies that you own the right to publish it ». Elles ne disent rien de l'usage commercial. Avant une vente, le plus sûr est une ligne d'accord de chaque auteur ; une prise sans réponse se remplace.

À ajouter : `python -m audio.droits sons/effets/nouveau.wav`, depuis `tools/`, avec les catalogues du projet.

**À savoir avant la vente.** Les partitions sont écrites en code par les agents IA du projet, sous la direction de Micka. Aucune note ne sort d'un générateur de musique, mais Steam demande de [déclarer le contenu fait par IA que le joueur voit ou entend](https://partner.steamgames.com/doc/gettingstarted/contentsurvey). Les fiches le disent déjà.

## Ce que nous ne savons pas

Personne dans l'équipe d'agents n'entend. Les instants, les niveaux, les raccords et la justesse se mesurent ; un programme d'écoute compare deux versions et suit jusqu'ici les avis de Micka, sur trois morceaux seulement. Il aide à choisir, il ne remplace pas une oreille.

## Ensuite

1. Brancher le chef d'orchestre et ses platines dans Unreal, puis y poser les musiques.
2. Le Pont coupé, puis les autres zones et les onze autres donjons.
3. Les sons d'interface.
