"""Classe les candidats d'un besoin d'après l'écoute automatique.

Usage : python trier.py <manifeste.json> <besoin> <secondes voulues> <interdits,séparés> <voulus,séparés> <oreille.json>...
Pour chaque fichier : meilleur passage de la durée voulue, part de ce passage où un son interdit dépasse 0,2,
et familles interdites rencontrées.
"""
import json, sys
import numpy as np

PAS = 0.48
manifeste, besoin, sec, interdits, voulus = sys.argv[1], sys.argv[2], float(sys.argv[3]), sys.argv[4].split(','), sys.argv[5].split(',')
ecoutes = {}
for f in sys.argv[6:]:
    ecoutes.update(json.load(open(f, encoding='utf-8')))
lignes = []
for m in json.load(open(manifeste, encoding='utf-8')):
    if m['besoin'] != besoin:
        continue
    e = next((v for k, v in ecoutes.items() if k.endswith(m['local'].split('/')[-1])), None)
    if not e:
        print('non écouté :', m['objet']); continue
    F = {k: np.array(v) for k, v in e['familles'].items()}
    n = len(F['silence']); L = min(n, max(1, int(sec / PAS)))
    mal = np.max([F[k] for k in interdits], axis=0); bon = np.max([F[k] for k in voulus], axis=0)
    cout = np.concatenate([[0], np.cumsum((mal > 0.2) + 0.5 * np.clip(mal, 0, 1))])
    glisse = cout[L:] - cout[:-L]; d = int(np.argmin(glisse)); p = slice(d, d + L)
    vus = sorted(((k, float((F[k][p] > 0.2).mean())) for k in interdits), key=lambda t: -t[1])
    lignes.append((float((mal[p] > 0.2).mean()), -float(bon[p].mean()), m, e, d * PAS, vus, float((mal > 0.2).mean())))
for part, bon, m, e, debut, vus, tout in sorted(lignes, key=lambda t: t[:2]):
    sale = ' '.join(f'{k}:{v:.0%}' for k, v in vus if v >= .01) or 'rien'
    print(f"{part:5.0%} interdit (fichier {tout:4.0%}) | voulu {-bon:.2f} | {e['duree']:6.0f} s, début {debut:5.0f} | {m['objet']:<22} | {sale}")
    print(f"        {m['auteur'][:18]} | {m['titre'][-62:]} | {', '.join(f'{c} {v:.2f}' for c, v in e['dominantes'][:4])}")
