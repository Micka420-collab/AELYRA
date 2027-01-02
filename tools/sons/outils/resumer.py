"""Résume la provenance de tous les sons rangés, pour la garder dans le dépôt sans y mettre un seul son.

Usage : python -I resumer.py <racine partagée>
Écrit provenance.json (un son par ligne) et CREDITS.md à côté de ce dossier d'outils.
"""
import json, pathlib, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from chemins import ICI
from provenance import identifiant
from ranger import prises

def ligne(e):
    P = [[p['titre'], p['auteur'], identifiant(p['licence_url']), p['page'], *(p.get('extrait_s') or [None, None])] for p in prises(e)]
    return {'fichier': e['fichier'], 'usage': e.get('usage'), 'duree_s': e.get('duree_s'), 'sha256_son': e['sha256_son'], 'prises': P}

def resumer(R):
    L = []
    for c in sorted(R.glob('*/catalogue.json')):
        J = json.loads(c.read_text(encoding='utf-8'))
        L.append((c.parent.name, J))
    for c in sorted(R.glob('originaux/*/fiches.json')):
        J = json.loads(c.read_text(encoding='utf-8'))
        J['sons'] = [{**f, 'usage': None} for f in J['fiches']]; L.append((f'originaux/{c.parent.name}', J))
    T = []
    for nom, J in L:
        S = ',\n'.join('   ' + json.dumps(ligne(e), ensure_ascii=False) for e in J['sons'])
        T.append(f'  {{"dossier": {json.dumps(nom)}, "titre": {json.dumps(J["lot"], ensure_ascii=False)}, "sons": [\n{S}\n  ]}}')
    return '{\n "prise": ["titre", "auteur", "licence", "page", "debut_s", "fin_s"],\n "lots": [\n' + ',\n'.join(T) + '\n ]\n}\n'

if __name__ == '__main__':
    R = pathlib.Path(sys.argv[1]); t = resumer(R); n = sum(len(l['sons']) for l in json.loads(t)['lots'])
    (ICI / 'provenance.json').write_text(t, encoding='utf-8'); (ICI / 'CREDITS.md').write_text((R / 'CREDITS.md').read_text(encoding='utf-8'), encoding='utf-8')
    print(n, 'sons résumés,', len(t) // 1000, 'ko')
