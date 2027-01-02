# Personnages et créatures : modèles 3D

État : le **garde de cendre** est modelé, texturé, pesé sur le squelette du jeu et exporté avec quatre niveaux de détail. **Il n'a pas encore été vu dans Unreal.** Les images existantes sont des rendus Blender. L'outil et son mode d'emploi sont dans [tools/personnages](../../tools/personnages/README.md).

![Trois tenues du garde de cendre : Le Casque rouge, garde, capitaine. Rendu Blender.](images/garde-de-cendre.jpg)

## Voies comparées

Budget d'achat : 0 €. Pages lues le 30 décembre 2026.

| Voie | Droits | Verdict |
|---|---|---|
| Corps humain CC0 (données MPFB2), armure et matières calculées par nos scripts | CC0, usage commercial libre | **Retenue** pour les gardes et les créatures à forme humaine |
| MetaHuman | [Gratuit sous 1 million USD de revenus](https://www.metahuman.com/license) | Meilleure voie pour les visages qui parlent (Lampyrelle). Demande un éditeur connecté à un compte Epic |
| Paragon, sur Fab | Usage permis dans Unreal, sans le nom PARAGON | Déjà employé pour les voies de Toumandre (pack Kwang) et de Voltebrise (pack Yin). Rien à y modeler |
| Quaternius, KayKit | CC0 | Style trop simple pour un premier plan, utile pour une foule |
| Infinity Blade | [Absent de Fab](https://forums.unrealengine.com/t/2157969) d'après un sujet du forum Epic | Écartée |
| Hunyuan3D | [La licence exclut l'Union européenne](https://scancode-licensedb.aboutcode.org/tencent-hunyuan-3d-2.0-cla.html) | Écartée |
| TRELLIS.2 | MIT | Écartée : 10 à 24 Go de mémoire graphique, aucun squelette |
| Higgsfield (Tripo, Meshy) | [Usage commercial permis](https://higgsfield.ai/terms-of-use-agreement), sans exclusivité ; les règles du fournisseur s'ajoutent | Possible pour une image d'étude. Un modèle issu de cette voie porterait `ai.generated: true` et resterait bloqué sans revue humaine |

## Budgets

| | Garde | Capitaine | Règle |
|---|---:|---:|---|
| LOD0 | 17 998 | 18 113 | 18 000 dans `creatures.json`, le ruban en plus |
| LOD1 | 7 997 | 8 050 | 5 000 à 12 000 dans le GDD |
| LOD2 | 2 994 | 3 013 | 1 000 à 3 000 dans le GDD |
| LOD3 | 994 | 1 004 | pour les foules lointaines |

- Trois matières, quatre os par sommet au plus, 89 os : le squelette de Manny, sans os ajouté.
- Textures : deux jeux en 2K, un en 1K. `creatures.json` prévoit 1K. Le 2K sert aux gros plans, et un profil graphique faible peut retirer un niveau de mip.
- Les quatre tenues partagent les mêmes textures. Mémoire **estimée** à 30 Mo, à mesurer en jeu.

## Fiche d'originalité : garde de cendre

**Fonction.** Premier ennemi armé des Dessous d'Oréa (`orea_underways`, niveau 3). Un ancien ancrier vidé de ses souvenirs poursuit sa ronde. Le joueur doit le reconnaître à trente mètres et voir venir son coup : il porte la main au front avant de frapper.

**Trois traits propres à Aelyra.**

1. *La braise tient la place du souvenir.* Le plastron s'est ouvert au-dessus du cœur, et la fente éclaire. Chez la garde pâle, elle est presque éteinte. Une écharpe de laine fait deux tours : il a froid.
2. *Un métier, pas une armée.* Casque en forme de bernique, chaîne d'ancre en bandoulière, lanterne éteinte, lime à rouille dans la ceinture, coutelas forgé dans une patte d'ancre. Ces hommes entretenaient la chaîne du Titan.
3. *Des strates et un anneau rompu.* L'épaulière et les tassettes empilent des lames comme les strates du Titan. L'emblème du guet est un anneau ouvert, à demi noyé sous trois lignes de marée.

**Deux variantes explorées, en plus de la retenue.**

- *Visage fissuré de braise* : premier essai peint, écarté. Le feu sur la joue détournait du regard. La braise du visage est maintenant réservée aux yeux.
- *Garde presque éteinte* : gardée, non comme modèle principal, mais comme tenue pâle prévue par les données.

**Quatre tenues sur un corps.** Garde, garde pâle, casque rouge trop grand de Luciolin, capitaine au ruban du guet.

**Sources et droits.** Corps : données MPFB2 de la communauté MakeHuman, CC0 1.0, lues dans le paquet `anny` 0.6.2. Tout le reste est calculé par les scripts de ce dépôt, écrits avec l'aide de Claude : ni image générée, ni texture scannée, ni modèle tiers. Le squelette et les animations d'essai appartiennent à Epic et restent hors du dépôt. Aucune œuvre n'a servi de modèle. Une revue humaine de ressemblance reste à faire.

## Ce qui est vérifié

- Chaque FBX est relu après écriture : 89 os à leur place à moins de 0,01 mm, normales, coordonnées de texture et matières inchangées.
- Refaire le garde depuis zéro donne exactement le même modèle.
- Les poids tiennent dans l'attente, la marche et la course du jeu.
- Le script d'import passe 23 essais sur un faux éditeur. Une série de vingt pannes introduites exprès a été détectée en entier.

## Ce qui manque

- L'import réel, des captures en jeu, la mémoire et le temps par image mesurés.
- Une étoffe simulée : le tabard et le ruban suivent les os.
- Un visage animé : c'est un masque de cendre.
- Des corpulences différentes : les quatre tenues partagent un corps.

## Suite

1. Première monture : le Sylvarque (`CRT-001`), sur un squelette de quadrupède commun aux autres bêtes.
2. Personnages de l'histoire : Lampyrelle, Digueval, Racinore, Toisefond.
