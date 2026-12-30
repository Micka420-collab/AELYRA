# Oréa · La treizième marée

Le 29 décembre 2026, sur la carte `/Game/Orea/L_Quai` du projet AelyraOrea, Unreal Editor 5.9.

Cette branche contient le code, les contrôles du lot et les références des ressources. La carte, les contenus du projet et ses dépendances Unreal restent sur le poste de développement. Ce dépôt seul ne permet pas de lancer le jeu. Les scripts Python ciblent Play In Editor. Le service économique local est un processus séparé. Le déplacement et la proximité restent simulés dans Unreal et l’autorité d’un serveur MMO distant reste à réaliser.

## Parcours en jeu

Sous les arches, appuyer sur E pour ramasser le Cœur du quai, puis avancer avec Z jusqu’aux caisses. Sur le fût à leur pied, un cachet de cuivre figure un phare entre deux vagues. Appuyer sur E pour examiner le cerclage et sur F pour changer le suivi de piste. Ramasser le sceau sous la dernière arche et le montrer à Lampyrelle, qui répond depuis la fenêtre du phare. La cible devient alors les gardes de cendre. V change de vue. P commande une éclaircie ou une averse. T fait évoluer le moment de la journée.

Seuillan et Perluise gardent la banque. Chacun a six occupations selon l’heure et la météo, comme Lampyrelle, Digueval, Racinore et Toisefond, dont les modèles provisoires ont quitté la carte (voir [Distribution](#distribution)). Les routines ajustent le regard, la vitesse de lecture du geste, le titre et une réplique. Le passage par les quatre moments du jour et sous la pluie a été observé en jeu. La brume dense a été contrôlée par test unitaire. Les déplacements autonomes restent à réaliser.

Les parties ordinaires commencent avec 35 pièces et se déroulent en mémoire. Les anciens profils de développement sont préservés. Seuls les essais avec un chemin explicite utilisent la lecture et l’écriture sur disque.

## Distribution

Le 30 décembre 2026, dix personnages et quatre animaux au modèle provisoire sont sortis de la carte. Les fichiers des modèles restent dans le projet, et les rôles restent dans le code.

| Sur le quai | Apparence |
|---|---|
| Toumandre, Voltebrise et Arpemonde | Les trois voies, d’après l’écran de référence. Arpemonde porte l’armure d’acier et le bandeau violet, et tient l’arme choisie dans son arsenal |
| Seuillan et Perluise | Gardes de la banque, dans une tenue à eux |
| Lampyrelle | Une voix à la fenêtre du phare, pour garder la piste du sceau |
| Trois gardes de cendre | Rivaux du quai, à remplacer par un modèle terminé |
| Goéland | Seul animal conservé |

En réserve : Lampyrelle, Digueval, Racinore, Toisefond, Relisène, une sentinelle, un veilleur, l’intendante, l’herboriste, le boulanger, le cerf, le renard, le loup et le papillon. Leurs réglages sont dans `tools/orea_01/editor/reserve/Quai-personnages.t3d`, un fichier texte sans maillage ni texture. La banque et les étals gardent leurs fonctions.

Dans Unreal, carte ouverte et hors jeu, `personnages.distribuer()` applique la distribution et `personnages.remettre()` repose les acteurs de la réserve. L’aller et le retour ont été essayés sur la carte : 21 acteurs sur 21 retrouvent la même place, les mêmes matières et les mêmes réglages. Le chemin de la réserve ne doit pas contenir d’espace. Pour rendre son corps à un rôle, remplacer d’abord le maillage dans `guetteurs.py`, puis reposer le poste avec `affecter()` : le jeu reconnaît le corps et la voix seule s’efface.

## Ressources et reproduction

Le [catalogue](../assets/library/orea/catalogue.json) regroupe 34 fiches. Quatre sources Poly Haven ont effectivement été chargées dans la carte. Les [reçus](../assets/library/orea/sources-quai.json) contiennent les 16 fichiers, leurs URL et leurs empreintes SHA-256. Le total de 23 093 607 octets exclut les dérivés. Les autres fiches documentent les pistes et outils étudiés. La présence d’une fiche ne vaut pas autorisation d’intégration.

| Source Poly Haven | Artiste | Intégration |
|---|---|---|
| [Rough Wood](https://polyhaven.com/a/rough_wood) | Rob Tuytel | Poutres, bois de charpente, caisses |
| [Rock 01](https://polyhaven.com/a/rock_01) | Rob Tuytel | Dalles sculptées et parvis |
| [Wooden Bucket 02](https://polyhaven.com/a/wooden_bucket_02) | James Ray Cock | Seau de la tonnellerie |
| [Wine Barrel 01](https://polyhaven.com/a/wine_barrel_01) | James Ray Cock | Fûts du quai |

[Licence des ressources CC0](https://polyhaven.com/license) · [Conditions de l’API](https://polyhaven.com/our-api). Le cachet et les rides sur la surface de l’eau sont propres à AELYRA. Le prix d’achat de ce lot est de 0 €.

Exécuter les commandes suivantes à la racine du dépôt sous PowerShell. Le contrôle des fichiers requiert Python 3.11 ou supérieur. Le téléchargement facultatif requiert Pillow.

```powershell
$env:PYTHONPATH = (Resolve-Path tools/orea_01/runtime).Path
python -m unittest discover -s tools/orea_01/tests4
python tools/orea_01/editor/bibliotheque.py
$stock = Join-Path $HOME 'projects/AelyraAssetLibrary'
python tools/orea_01/editor/polyhaven_quai.py $stock
python tools/orea_01/editor/bibliotheque.py --source $stock
blender --background --factory-startup --python-exit-code 1 --python tools/orea_01/editor/modeles_quai.py -- $stock
blender --background --factory-startup --python-exit-code 1 --python tools/orea_01/editor/cachet.py -- $stock
```

Les tests ne demandent ni Unreal ni Pillow. `banc_quai.py` joue des parties entières avec le vrai code du quai et le vrai service local. Le moteur y est remplacé par la doublure `moteur_quai.py`, qui ne reproduit que les contrats utilisés. Ces tests ne disent rien du rendu, des collisions ni des Blueprints d’Unreal.

`polyhaven_quai.py` refuse tout fichier dont la taille ou l’empreinte SHA-256 diffère du reçu `sources-quai.json`. Pour adopter une nouvelle version d’une source, relire le fichier puis mettre à jour son reçu.

Le script `bibliotheque.py` accepte aussi `--cible` avec un dossier de stockage monté. Il contrôle le lot avant et après copie et crée un dossier versionné avec le catalogue, les reçus et les 16 sources. Il ne transfère aucun profil, binaire du moteur ou contenu de packs soumis à autorisation. La publication sur Proxmox reste à faire.

Dans le projet existant, le contenu de `runtime` correspond au dossier `Content/Python`. Le script d’édition `maree.py` travaille sur L_Quai hors jeu. Pour reconstruire le lot sur une copie de travail de la carte d’origine, lancer dans l’ordre les fonctions `maps(stock)`, `shapes(stock)`, `palette()`, `poser()`, `cachet(stock)` et `verifier()`, avec une instance Python de pathlib.Path pour stock. Vérifier la scène avant d’enregistrer le niveau. Pour les foyers des maisons Nanite, exécuter une fois `tools/orea_01/editor/braises.py` dans Unreal hors partie, avant de relancer le code du jeu. Ce script part du matériau original M_BraiseVivante et crée M_BraiseNanite sans écraser sa source. Pour le parcours automatisé, lancer `essai_maree.py` hors partie. Son rapport est écrit dans `Saved/Automation/Quai-Maree.json`. `essai_touches.py` se lance de la même façon : il appuie sur 1, 2 et 3 par les noms QWERTY, par les noms français, puis par de vrais messages clavier de Windows, et arrête le service local en pleine partie (`Saved/Automation/Quai-Touches.json`). Ce test utilise des repositionnements entre points de contrôle.

## Validation et limites

- Le contrôle de la scène a retrouvé 31 acteurs avec 79 affectations de matériau, douze textures 2K, les trois gestes, les seize niveaux de détail des quatre personnages et douze reliques.
- Le tonneau passe de 10 820 à 1 132 triangles, le seau de 7 252 à 756 et le cachet de 2 178 à 514. Les contrôles d’UV sans recouvrement concernent le canal technique UV1, le canal de rendu conserve ses projections.
- Deux traces distinctes touchent le fût et le seau. Les tests de proximité des quatre postes ont retrouvé leurs volumes. Examiner l’indice deux fois n’ajoute aucun butin. Après deux prises, le personnage dispose de 240 pièces. Achat de la Maison de la Braise pour 135 pièces, ouverture de la caméra de décoration, dépôt et retrait des 105 pièces, du cristal et du sceau vérifiés en PIE.
- Le lancement de CompileAllBlueprints limité aux ressources du projet a compilé 50 Blueprints avec zéro erreur et zéro avertissement. Temps du module de compilation de 28,35 s. Aucun exécutable autonome n’a été produit.
- Au 30 décembre 2026, 79 tests unitaires sont passés sous Linux et le [parcours automatisé](../logs/orea/Quai-Maree.json) a réussi 43 contrôles sur 43 dans Unreal, dont l’absence de tout modèle provisoire. Le 29 décembre, le même parcours comptait 18 contrôles. Le test utilise des repositionnements. La marche continue reste à tester.
- Les trois foyers utilisent désormais une copie masquée du matériau animé. Le test contrôle le matériau en jeu et le mode de fusion dans les trois maisons. Les avertissements de matériau incompatible et de composant audio détruit ont disparu sur cette exécution. Le contrôle visuel des flammes en gros plan reste à faire.
- Avant la correction des foyers, le même cadre fixe sous la pluie a été mesuré dans l’éditeur à 1 526 × 862 sur RTX 3070 Ti. Avant, 59,50 et 59,64 images/s. Après, 57,81, 58,07 et 57,74 images/s. Les cinq fenêtres durent environ 6,8 s chacune. Les prises de vue sont exclues des mesures. Le coût observé est de 2,8 % sur cette vue. Une machine modeste reste à mesurer.
- Un avertissement de saturation de la file de marquage des ombres virtuelles hors Nanite apparaît au démarrage du jeu. Les trois réglages expérimentaux ont été restaurés. Examiner en priorité les volumes des maisons et la couverture des personnages dans le profilage suivant.
