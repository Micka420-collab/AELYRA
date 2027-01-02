"""Cherche dans FSD50K (Zenodo 4060432, sons de Freesound, licence par son), d'après le titre et les étiquettes.

Usage : python3 -I fsd_cherche.py <regex> [regex à exclure] [--desc] [--by] [--n=30] [--max=31]
N'affiche que le CC0 ; --by ajoute les sons en CC BY (crédit obligatoire) ; --desc cherche aussi dans la description.
"""
import pathlib, re, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import fsd

def chercher(mots, sauf='', desc=False, by=False, duree_max=31.):
    r = []
    for k, v in fsd.CLIPS.items():
        if 'publicdomain/zero' not in v['license'] and not (by and '/licenses/by/' in v['license']): continue
        t = ' '.join([v['title'], *v['tags'], *([v['description']] if desc else [])]).lower()
        if re.search(mots, t) and not (sauf and re.search(sauf, t)) and (d := fsd.duree(k)) <= duree_max: r.append((d, k, v))
    return sorted(r, key=lambda x: x[:2])

if __name__ == '__main__':
    A = [a for a in sys.argv[1:] if not a.startswith('--')]; O = dict((a[2:].split('=') + [True])[:2] for a in sys.argv[1:] if a.startswith('--'))
    if not A: sys.exit(__doc__)
    R = chercher(A[0], A[1] if len(A) > 1 else '', 'desc' in O, 'by' in O, float(O.get('max', 31)))
    for d, k, v in R[:int(O.get('n', 30))]:
        print(f"{k:>7} {d:5.1f} s {'CC0' if 'zero' in v['license'] else 'BY '} | {v['uploader'][:18]} | {v['title'][:60]} | {' '.join(re.sub('<[^>]+>', '', v['description']).split())[:110]}")
    print(len(R), 'sons trouvés')
