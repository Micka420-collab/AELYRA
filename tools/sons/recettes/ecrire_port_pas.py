"""Écrit recettes/port-pas.json : les pas des héros, un talon puis une pointe par fichier.

Usage : python -I ecrire_port_pas.py <recettes/port-pas.json>
Les instants viennent de outils/pas.py ; seuls les pas les mieux détachés de leurs voisins sont gardés.
"""
import json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / 'outils'))
from chemins import ATELIER as B
from pas import reperer
L = []
def famille(nom, source, instants, geste, coupe_bas, plus=.06, sortie=55, montee=9, ecart=220, maxi=.45, **k):
    R = reperer(B / source, ecart, montee); n0 = sum(l['nom'].startswith(nom) for l in L)
    for j, t in enumerate(instants, 1):
        r = min(R, key=lambda r: abs(r['talon'] - t)); assert abs(r['talon'] - t) < .004, (nom, t, r)
        fin = r['talon'] + min(maxi, r['libre'], r['duree'] + plus)
        L.append({'nom': f'{nom}_{n0 + j:02d}', 'source': source, 'debut': round(r['talon'] - .012, 3), 'fin': round(fin, 3), 'geste': geste, 'coupe_bas': coupe_bas, 'entree_ms': 2, 'sortie_ms': sortie, 'canaux': 1, 'seuil_db': 14, **k})
# les douze plus différents entre eux d'après outils/varier.py, mêmes bottes, même personne
famille('S_Astra_Pas_Pierre', 'brut/fsd50k/273116.wav', [4.245, 5.425, 5.822, 6.637, 11.008, 15.320, 17.319, 20.104, 21.293, 22.098, 23.359, 23.896], 'pas de botte sur des dalles : le talon, puis la pointe', 50)
famille('S_Astra_Pas_Bois', 'brut/fsd50k/273399.wav', [2.938, 3.312, 3.681, 4.057, 8.468, 10.734, 12.694, 13.467, 15.021, 15.456, 17.369, 18.227], 'pas de botte sur des planches creuses : le talon, puis la pointe', 45)
def direct(nom, source, bornes, geste, coupe_bas, sortie=45, **k):
    n0 = sum(l['nom'].startswith(nom) for l in L)
    for j, (a, b) in enumerate(bornes, 1): L.append({'nom': f'{nom}_{n0 + j:02d}', 'source': source, 'debut': a, 'fin': b, 'geste': geste, 'coupe_bas': coupe_bas, 'entree_ms': 2, 'sortie_ms': sortie, 'canaux': 1, 'seuil_db': 14, **k})
famille('S_Astra_Pas_Mouille', 'brut/fsd50k/173596.wav', [3.532, 4.089, 4.406, 4.733, 5.689, 6.028, 6.729, 7.056, 7.343, 8.795], 'pas qui court sur des pierres mouillées', 110, plus=.05, sortie=45, montee=6, ecart=150, maxi=.3, souffle=6)
direct('S_Astra_Pas_Terre', 'brut/fsd50k/353799.wav', [(.29, .88), (1.28, 1.87), (2.265, 2.855), (3.18, 3.745), (4.16, 4.74), (5.10, 5.69)], 'pas de chaussure sur la terre et le gravier', 60, sortie=70)
direct('S_Astra_Pas_Terre', 'brut/fsd50k/398778.wav', [(2.80, 3.16), (6.24, 6.62), (4.54, 4.92), (1.08, 1.45)], 'pas sur du gravier, micro au ras du pied', 120, sortie=60, souffle=8)
for l in L:
    if l['nom'] == 'S_Astra_Pas_Pierre_11': l['fin'] = round(l['debut'] + .012 + .158, 3); l['sortie_ms'] = 40   # le frottement de semelle qui suit s'entendrait à chaque tirage
if __name__ == '__main__':
    pathlib.Path(sys.argv[1]).write_text(json.dumps(L, ensure_ascii=False, indent=1), encoding='utf-8'); print(len(L), 'pas')
