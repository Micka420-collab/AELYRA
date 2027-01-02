"""Écrit les recettes de la scène de l'arrivée à Oréa : foules de nuit, acclamations, enfants sur le ponton, voix qui tirent la corde.

Usage : python -I ecrire_arrivee.py
Écrit arrivee-boucles.json (boucler.py), arrivee-couches.json (couches.py), arrivee.json (decouper.py) et regles_arrivee.json (controler.py).
Aucun vrai groupe d'adultes qui tirent sans paroles n'a été trouvé libre de droits : « hisser » réunit donc des personnes enregistrées seules.
Les tirages au sort ont une graine fixe : la recette écrite dit exactement qui donne de la voix, quand et à quel niveau.
"""
import json, pathlib, random, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'outils'))
from chemins import RECETTES
from recette import Recette

FOULE, ENFANTS = 'brut/radio-aporee/arrivee-foule/foule', 'brut/radio-aporee/arrivee-voix/enfants'
PISE, AARAU = f'{FOULE}/aporee_41452_47282/PiazzadelleVettovagliePisa0610182200.mp3', f'{FOULE}/aporee_32570_37448/VorabendNacht.mp3'
HAKONE, RENNES = f'{ENFANTS}/aporee_70005_81541/20251002HakoneopenairmuseumDPA4060binauralInstallation.flac', f'{ENFANTS}/aporee_59518_68332/cour2copie.mp3'
def fsd(lot, i): return f'brut/fsd50k/arr-{lot}/{i}.wav'
def bsd(lot, i): return f'brut/bsd/arr-{lot}/{i}.wav'

B = [dict(nom='foule_fete_01', source=PISE, debut=197., longueur=132., fondu=6., coupe_bas=90, sonie=-23., usage='une place pleine un soir de fête, dehors : on boit, on rit, on se parle, sans musique'),
     dict(nom='foule_fete_02', source=AARAU, debut=.6, longueur=168., fondu=8., coupe_bas=110, sonie=-23., lisser=.6, usage='une rue la nuit, veille d’une fête de ville : des groupes proches et lointains, sans musique'),
     dict(nom='enfants_jeu_01', source=HAKONE, debut=5., longueur=108., fondu=6., coupe_bas=120, sonie=-23., usage='une dizaine d’enfants jouent et rient dans une grande construction de bois')]

# Chaque ligne : une personne, ses efforts isolés (secondes dans sa prise), le coupe-bas qui retire le grondement du micro.
VOIX = [(fsd('effort', 329908), 90, (.58, 1.43), (1.64, 2.58), (4.55, 5.27)), (bsd('effort', 798753), 100, (.32, 1.40), (2.25, 3.47), (4.51, 5.88)), (bsd('effort', 841313), 90, (2.85, 3.06), (4.50, 4.71), (6.28, 6.51), (7.97, 8.24)),
        (bsd('effort', 803168), 90, (3.02, 3.27), (5.59, 6.14), (7.34, 7.62), (10.12, 10.51), (11.63, 12.05), (13.36, 14.07)), (fsd('effort', 428259), 120, (.10, 1.10), (1.93, 2.59), (4.83, 5.33)), (fsd('effort', 80438), 90, (1.82, 2.29), (3.66, 4.24), (5.68, 6.02)),
        (fsd('effort', 401340), 100, (1.17, 1.50), (3.82, 4.50), (5.76, 6.03)), (fsd('effort', 319104), 110, (2.80, 3.25), (3.73, 4.17), (4.67, 5.04), (6.11, 6.50), (11.61, 12.01)), (fsd('effort', 218894), 90, (.01, .54), (4.07, 4.48), (10.56, 11.17)),
        (fsd('effort', 256603), 90, (.30, .88), (3.66, 4.15), (7.00, 7.48)), (fsd('effort', 427972), 90, (3.25, 3.52), (6.83, 7.17), (9.21, 9.54), (10.36, 10.72), (14.21, 14.52)), (fsd('effort', 238820), 90, (.73, 1.42), (2.60, 3.52), (7.17, 7.92), (12.64, 13.48), (14.86, 15.70), (16.73, 17.41)),
        (bsd('effort', 811258), 90, (4.60, 4.88), (7.52, 8.00), (12.77, 13.04), (14.27, 14.61), (21.12, 21.45), (25.66, 26.04)), (bsd('effort', 812324), 90, (1.42, 2.03), (3.06, 3.72), (4.16, 4.64), (5.24, 5.79), (24.19, 24.80)), (bsd('effort', 815831), 90, (1.06, 1.41), (7.86, 8.45), (15.00, 15.49), (16.82, 17.77)),
        (bsd('effort', 797850), 90, (.32, .73), (1.18, 1.50), (3.00, 3.56))]
FEMMES = [(fsd('effort', 242622), 160, (.08, .34)), (fsd('effort', 242623), 160, (.04, .32)), (bsd('effort', 838819), 180, (.94, 1.14))]
def hisser(graine, nom):
    """Douze personnes le long de la corde : trois proches, neuf plus loin, toutes parties dans le même dixième de seconde."""
    h = random.Random(graine); qui = h.sample(VOIX, 10) + h.sample(FEMMES, 2); L = []
    for j, (source, grave, *efforts) in enumerate(qui):
        a, b = h.choice(efforts); pres = j < 3
        L.append(dict(source=source, debut=a, fin=b, niveau_db=round(-h.uniform(0, 2.5) if pres else -h.uniform(3, 9), 1), retard_ms=round(min(110, abs(h.gauss(0, 40)))) if j else 0, coupe_bas=grave, coupe_haut=9000 if pres else 5200, souffle=6, seuil_db=26, entree_ms=4, sortie_ms=90, role=f'voix {j + 1}'))
    dure = max(c['retard_ms'] / 1000 + c['fin'] - c['debut'] for c in L); dure = round(min(.96, max(.6, dure)), 2)
    return dict(nom=nom, geste='douze voix seules réunies, un effort bref tiré ensemble, sans parole', duree_s=dure, entree_ms=2, sortie_ms=150, couches=L)

GRAINES = (59, 4, 21, 17, 33, 25)     # retenues parmi 60 tirages : ni toux, ni grognement de bête, et un vrai groupe pour les deux juges
C = [hisser(g, f'hisser_{k:02d}') for k, g in enumerate(GRAINES, 1)]

def cri(source, debut, fin, place, niveau=0., retard=0, entree=3, grave=140): return dict(source=source, debut=debut, fin=fin, niveau_db=niveau, retard_ms=retard, coupe_bas=grave, seuil_db=40, entree_ms=entree, sortie_ms=120, place=place, role='groupe')
JOIE = 'plusieurs vrais groupes crient de joie ensemble, dehors, puis retombent'
C += [dict(nom='acclamation_01', geste=JOIE, duree_s=3.9, entree_ms=2, sortie_ms=2300, couches=[cri(fsd('acclam', 337000), .10, 5.3, -.1), cri(fsd('acclam', 99634), 0., 3.65, -.75, -2, 20), cri(bsd('acclam', 834338), 4.55, 8.6, .75, -3, 40, 60), cri(fsd('acclam', 267248), .14, 4.1, .4, -4, 55)]),
      dict(nom='acclamation_02', geste=JOIE, duree_s=3.5, entree_ms=2, sortie_ms=2100, couches=[cri(fsd('acclam', 267247), .27, 4.6, .1), cri(fsd('acclam', 99634), 0., 3.65, .7, -2, 35), cri(fsd('acclam', 332300), .40, 4.6, -.65, -2, 10), cri(bsd('acclam', 834338), 9.6, 13.6, -.25, -4, 50, 60)]),
      dict(nom='acclamation_03', geste=JOIE, duree_s=3.1, entree_ms=2, sortie_ms=1900, couches=[cri(fsd('acclam', 99634), 0., 3.65, 0.), cri(fsd('acclam', 410868), .05, 3.3, -.7, -1, 25), cri(fsd('acclam', 267248), .14, 4.1, .65, -2, 15), cri(bsd('acclam', 834338), 13., 17., .25, -4, 45, 60)])]

# Un vrai groupe qui court dans sa cour d'école, et dessous de petits pas sur du bois : un enfant dans un escalier, des coureurs légers lus un peu plus vite.
ESCALIER, PIEDS_NUS, BASKETS, SAUTS = [fsd('enfants', i) for i in (378727, 369639, 273407, 404092)]
def pas(source, debut, fin, vitesse, niveau, retard): return dict(source=source, debut=debut, fin=fin, vitesse=vitesse, niveau_db=niveau, retard_ms=retard, coupe_bas=60, souffle=4, seuil_db=30, entree_ms=2, sortie_ms=60, role='pas sur le bois')
for k, a in enumerate((114.7, 129.1, 159.4)):
    L = [dict(source=RENNES, debut=a, fin=a + 3.5, niveau_db=0, coupe_bas=170, souffle=7, seuil_db=60, entree_ms=180, sortie_ms=500, role='groupe qui court')]
    L += [pas(ESCALIER, 0., 2.02, 1., -9., 120), pas(PIEDS_NUS, 1. + 4 * k, 5.2 + 4 * k, 1.22, -10.2, 290), pas(BASKETS, 1. + 4 * k, 5.1 + 4 * k, 1.18, -11.4, 460), pas(PIEDS_NUS, 3. + 3 * k, 7.3 + 3 * k, 1.28, -12.6, 630), pas(SAUTS, .1, 2.2, 1.1, -13.8, 800)]
    C.append(dict(nom=f'enfants_courent_{k + 1:02d}', geste='une dizaine d’enfants courent ensemble, leurs pieds sonnent sur du bois', duree_s=3.5, entree_ms=60, sortie_ms=600, couches=L))

# Pour le compte tapé des pieds : un cri de groupe très court, sans mot.
BREF = [((1.06, 1.76), (119.52, 120.16), -4), ((1.44, 2.10), (113.28, 113.96), -3), ((1.24, 1.92), (202.92, 203.60), -3)]
for k, ((a, b), (c, d), n) in enumerate(BREF, 1):
    C.append(dict(nom=f'enfants_cri_bref_{k:02d}', geste='des enfants poussent ensemble un cri très court, sans mot', duree_s=.72, entree_ms=3, sortie_ms=190, couches=[dict(source=fsd('enfants', 145801), debut=a, fin=b, niveau_db=0, coupe_bas=170, seuil_db=26, entree_ms=4, sortie_ms=120, role='groupe proche'),
                                                                                                                                                               dict(source=RENNES, debut=c, fin=d, niveau_db=n, retard_ms=12, coupe_bas=380, souffle=9, seuil_db=26, entree_ms=6, sortie_ms=120, role='groupe plus loin')]))

R = Recette('arrivee'); commun = dict(coupe_bas=170, souffle=6, seuil_db=30, entree_ms=6)
R.famille('enfants_rires', (1.2, 2.4), [(fsd('enfants', 416703), a, b, 'plusieurs enfants rient ensemble') for a, b in ((1.05, 2.60), (3.10, 5.00), (4.60, 6.62))] + [(fsd('enfants', 36938), a, b, 'une classe rit, dans le couloir d’une école') for a, b in ((.0, 1.56), (3.20, 4.96), (6.05, 7.95))],
          ('parole', 'foule', 'animal', 'oiseau', 'musique'), depart_ms=400, sortie_ms=260, **commun)
R.famille('enfants_cris', (.8, 2.1), [(fsd('enfants', 145801), 1.06, 2.90, 'un groupe d’enfants crie de joie'), (RENNES, 119.38, 120.42, 'une cour d’école crie ensemble', dict(canaux=1, coupe_bas=380, souffle=9)), (RENNES, 112.60, 114.22, 'une cour d’école crie ensemble', dict(canaux=1, coupe_bas=380, souffle=9)), (RENNES, 201.85, 203.85, 'une cour d’école crie et rit ensemble', dict(canaux=1, coupe_bas=380, souffle=9))],
          ('parole', 'foule', 'animal', 'oiseau', 'musique'), depart_ms=500, sortie_ms=280, **commun)
R.regles |= {'hisser': dict(n=6, duree=[.6, .96], attendu=['parole', 'foule', 'animal'], depart_ms=120), 'acclamation': dict(n=3, duree=[3., 4.], attendu=['parole', 'foule', 'musique', 'animal'], depart_ms=200, canaux=2), 'enfants_courent': dict(n=3, duree=[3.4, 3.6], attendu=['parole', 'foule', 'animal'], depart_ms=300),
             'enfants_cri_bref': dict(n=3, duree=[.7, .74], attendu=['parole', 'foule', 'animal', 'oiseau'], depart_ms=60)}
for nom, lignes in (('arrivee-boucles', B), ('arrivee-couches', C)): (RECETTES / f'{nom}.json').write_text(json.dumps(lignes, ensure_ascii=False, indent=1), encoding='utf-8')
R.ecrire(); print(len(C), 'assemblages,', len(B), 'boucles')
