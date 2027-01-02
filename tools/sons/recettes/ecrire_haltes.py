"""Écrit les recettes de l'écran de choix des héros : verres, sifflement, rire, cailloux, puits, feuilles, mouettes.

Usage : python -I ecrire_haltes.py
Écrit haltes.json (prises isolées, decouper.py), haltes-echo.json (prises dans l'écho d'une vraie citerne, resonner.py),
haltes-boucles.json (ressac et mouettes, boucler.py) et regles_haltes.json (controler.py).
"""
import json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'outils'))
from chemins import RECETTES
from recette import Recette

def bsd(i, geste, *bornes): return [(f'brut/bsd/{i}.wav', a, b, geste) for a, b in bornes]
def fsd(i, geste, *bornes): return [(f'brut/fsd50k/{i}.wav', a, b, geste) for a, b in bornes]
R = Recette('haltes')

R.famille('verre', (1.5, 2.3), bsd(797577, 'deux verres à pied en cristal se touchent', (.484, 2.576), (3.538, 5.322), (6.166, 8.314), (9.160, 11.348), (12.234, 14.440), (15.474, 17.674)), ('musique', 'bip'), coupe_bas=300, sortie_ms=250, proches=.93)
R.famille('verre_bref', (.25, .6), bsd(799584, 'un verre à vin en touche un autre, tintement bref', (.704, 1.270), (4.220, 4.532), (7.386, 7.784), (10.882, 11.418), (12.500, 12.946), (15.792, 16.282)), ('musique', 'bip'), coupe_bas=300, souffle=6, sortie_ms=90)
R.famille('siffle', (3.4, 6.7), bsd(811503, 'une personne siffle un air au hasard, un peu faux', (.06, 6.60), (7.15, 11.12), (15.45, 18.92)) + bsd(811504, 'une personne siffle un air au hasard, un peu faux', (.25, 4.42), (5.05, 9.22)), ('musique', 'bip', 'oiseau'), depart_ms=400, coupe_bas=500, souffle=8, entree_ms=8, sortie_ms=120)
RIRES = [(235099, .06, 1.58), (241500, .08, 1.33), (190627, .08, .80)]      # hauteurs mesurées : 356, 368 et 245 Hz
R.famille('rire', (.65, 1.6), [x for i, a, b in RIRES for x in fsd(i, 'un rire bref et clair, une seule personne', (a, b))], ('parole', 'foule', 'animal'), depart_ms=250, coupe_bas=130, souffle=8, sortie_ms=80)
R.famille('cailloux', (.45, 1.15), bsd(822739, 'de petits cailloux lisses retombent sur une dalle', (10.680, 11.764), (16.232, 16.848), (25.392, 26.092), (26.286, 26.944), (27.326, 27.920), (28.156, 28.828), (29.050, 29.900)), depart_ms=250, coupe_bas=120, souffle=8, sortie_ms=80)
R.famille('puits', (1.1, 2.4), fsd(146947, 'une pierre tombe dans l’eau d’un vrai puits', (2.670, 4.750)) + fsd(147644, 'une petite pièce tombe dans l’eau du même puits', (1.025, 2.300)) + fsd(326128, 'un petit caillou tombe dans l’eau d’une vieille citerne de château', (.420, 2.750)), ('musique',), depart_ms=250, canaux=1, coupe_bas=150, souffle=12, sortie_ms=350)
R.famille('feuilles', (1., 1.75), bsd(836390, 'de petites feuilles sèches frôlées de la main', (1.640, 2.730), (9.070, 10.784), (11.980, 13.336), (14.260, 15.764), (16.734, 17.966)), depart_ms=500, coupe_bas=200, souffle=6, entree_ms=6, sortie_ms=140)
R.famille('volette', (.7, 1.65), bsd(811719, 'un papier très léger volette, dix à douze battements par seconde, comme une samare', (11.690, 13.180), (18.000, 19.440), (19.440, 21.040), (21.060, 21.830)), ('bip',), depart_ms=250, coupe_bas=700, souffle=8, entree_ms=6, sortie_ms=120)

# La citerne du château de Marvão : dix coups brefs, la même durée d'écho à chaque fois. On garde les quatre coups les plus nets.
CITERNE = 'brut/radio-aporee/haltes/aporee_44865_50983/CISTERNAMARVAO.wav'; COUPS = (147.446, 162.206, 100.314, 82.450)
def lieu(k): return dict(source=CITERNE, impact=COUPS[k % 4], duree_s=9., nom='la citerne du château de Marvão')
E = [dict(nom=f'goutte_citerne_{k + 1:02d}', geste=g, source=f'brut/fsd50k/{i}.wav', debut=a, fin=b, coupe_bas=cb, souffle=8, seuil_db=24, sortie_sec_ms=25, lieu=lieu(k), echo_db=0, duree_s=6.5, sortie_ms=3000)
     for k, (i, a, b, cb, g) in enumerate([(410335, .585, .830, 260, 'une goutte ronde et grave tombe dans une citerne'), (197900, .108, .240, 700, 'une goutte claire tombe dans une citerne'), (272392, .430, .800, 350, 'un petit objet tombe dans l’eau d’une citerne'), (273870, 0., .200, 500, 'une goutte nette tombe dans une citerne')])]
E += [dict(nom=f'rire_puits_{k + 1:02d}', geste='le même rire que rire_%02d, remonté d’un puits' % (k + 1), source=f'brut/fsd50k/{i}.wav', debut=a, fin=b, coupe_bas=180, souffle=8, seuil_db=28, loin_m=10, sortie_sec_ms=80, lieu=lieu(0) | dict(raccourci=.5, coupe_bas=180), echo_db=-6, duree_s=5., sortie_ms=2000) for k, (i, a, b) in enumerate(RIRES)]
E += [dict(nom='reponse_citerne_01', geste='l’écho seul de la citerne, à charger dans un effet de convolution', lieu=lieu(0), duree_s=9., sortie_ms=2500)]
(RECETTES / 'haltes-echo.json').write_text(json.dumps(E, ensure_ascii=False, indent=1), encoding='utf-8')
R.regles |= {'goutte_citerne': dict(n=4, duree=[6.5, 6.5], attendu=['musique', 'bip', 'animal', 'oiseau'], depart_ms=60), 'rire_puits': dict(n=3, duree=[5., 5.], attendu=['parole', 'foule', 'animal', 'musique'], depart_ms=250), 'reponse_citerne': dict(n=1, duree=[9., 9.], attendu=['musique'], depart_ms=60)}

B = [dict(nom='mouettes_ressac_01', source='brut/radio-aporee/haltes/aporee_60137_69073/CBNvagues15h55.wav', debut=52., longueur=72., fondu=5., coupe_bas=150, pente=3, sonie=-24., usage='des mouettes lointaines au-dessus d’un ressac régulier')]
(RECETTES / 'haltes-boucles.json').write_text(json.dumps(B, ensure_ascii=False, indent=1), encoding='utf-8')
for l in R.lignes:
    if 'proches' in l: R.regles[l['nom'][:-3]]['proches'] = l.pop('proches')
R.ecrire(); print(len(E), 'prises dans l’écho,', len(B), 'boucle')
