"""Écrit recettes/craquements.json et regles_craquements.json : bois, charpente, porte, arbre et corde, hors du port.

Usage : python -I ecrire_craquements.py
"""
import json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'outils'))
from chemins import RECETTES

F, R = [], {}
def famille(nom, duree, lignes, attendu=('animal',), depart_ms=250, **commun):
    R[nom] = dict(n=len(lignes), duree=list(duree), attendu=list(attendu), depart_ms=depart_ms)
    for k, (source, debut, fin, geste, *reste) in enumerate(lignes, 1):
        F.append(dict(nom=f'{nom}_{k:02d}', source=source, debut=debut, fin=fin, geste=geste, **{**dict(entree_ms=4, sortie_ms=60, seuil_db=24), **commun, **(reste[0] if reste else {})}))

S, B = 'brut/fsd50k/{}.wav', 'brut/bsd/{}.wav'
def de(i, geste, *bornes): return [(B.format(i), a, b, geste) for a, b in bornes]
LAMES = {802573: .97, 802574: .73, 802575: .33, 802577: .52, 802580: .58, 802582: .70, 802594: .87, 802596: .27, 802597: .65, 802598: 1.12, 802599: .25}
famille('craquement_plancher', (.2, 1.15), [(B.format(i), 0., d, 'une lame de plancher craque sous le pied') for i, d in LAMES.items()], coupe_bas=70, seuil_db=30)
famille('craquement_bois', (.5, 1.15), de(822745, 'un vieux bois cède et se plaint', (0., .66), (1.08, 1.78), (2.11, 3.06), (3.33, 4.17), (4.50, 5.33), (5.65, 6.77), (7.12, 7.89)), coupe_bas=70, seuil_db=30)
famille('craquement_charpente', (.6, 2.4), de(826144, 'une charpente travaille, le bois grince lentement', (.11, 1.82), (2.73, 4.26), (7.04, 9.39), (9.59, 10.30), (12.30, 13.11)), coupe_bas=110, souffle=6, depart_ms=500)
famille('tension', (.9, 1.7), de(824667, 'le bois se tend et se plaint, comme une grosse corde qui prend la charge', (.16, 1.27), (2.28, 3.63), (22.74, 24.14), (25.23, 26.69), (27.36, 28.60)), coupe_bas=90, souffle=6, depart_ms=500)
famille('chaise_grince', (.2, .65), [(S.format(159645), a, b, 'une vieille chaise de bois grince') for a, b in ((.65, .97), (1.33, 1.85), (5.55, 6.10))], coupe_bas=160, souffle=8)
famille('porte_grince', (.85, 2.), [(B.format(i), a, b, 'une vieille porte de bois s’ouvre lentement') for i, a, b in ((806582, .05, 1.95), (806584, .04, 1.36), (806586, 0., 1.10), (806587, .13, 1.90), (806581, 0., 1.80))], depart_ms=1200, coupe_bas=110, souffle=6)
famille('arbre', (.3, .8), [(S.format(95264), 14.87, 15.40, 'un tronc grince quand le vent le plie')] + de(798280, 'un grand pin plie dans le vent', (10.25, 10.95), (12.35, 13.02)), coupe_bas=180, souffle=8)
(RECETTES / 'craquements.json').write_text(json.dumps(F, ensure_ascii=False, indent=1), encoding='utf-8'); (RECETTES / 'regles_craquements.json').write_text(json.dumps(R, ensure_ascii=False, indent=1), encoding='utf-8')
print(len(F), 'sons,', len(R), 'familles')
