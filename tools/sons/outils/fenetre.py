"""Cherche le meilleur passage d'un original d'ambiance pour en faire une boucle.

Usage : python -I fenetre.py <fichier> <longueur_s> <fondu_s> <interdits,separes> [nombre]
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from chemins import RAPPORTS
import numpy as np
CACHE = RAPPORTS / 'analyse'

def chercher(fichier, L, X, interdits, n=3, seuil=.25):
    z = np.load(CACHE / (pathlib.Path(fichier).stem[:60] + '.npz')); fam, B, noms, duree = z['fam'], z['bandes'], [str(a) for a in z['noms']], float(z['duree'])
    mauvais = fam[:, [noms.index(i) for i in interdits]]; utile = 10 * np.log10((10 ** (B[:, 2:5] / 10)).sum(axis=1)); r = []
    for s in np.arange(0, duree - L - X, .5):
        a, b = int(s / .48), int((s + L + X) / .48); m = mauvais[a:b]; i, j, k = int(s * 2), int((s + L) * 2), max(1, int(X * 2)); u = utile[i:j]
        part = float((m.max(axis=1) > seuil).mean()); moyenne = float(m.max(axis=1).mean())
        ec = float(np.abs(B[i:i + k].mean(axis=0) - B[j:j + k].mean(axis=0))[1:].mean()); var = float(np.percentile(u, 95) - np.percentile(u, 5))
        r.append((100 * part + 40 * moyenne + 1.0 * var + 1.5 * ec, s, part, moyenne, var, ec))
    r.sort(); choix = []
    for c in r:
        if all(abs(c[1] - d[1]) > L / 3 for d in choix): choix.append(c)
        if len(choix) == n: break
    return choix, duree

if __name__ == '__main__':
    f, L, X, I = sys.argv[1], float(sys.argv[2]), float(sys.argv[3]), sys.argv[4].split(',')
    c, d = chercher(f, L, X, I, int(sys.argv[5]) if len(sys.argv) > 5 else 3); print(f"{pathlib.Path(f).stem[:44]} ({d:.0f} s)")
    for k in c: print(f"   début {k[1]:7.1f}  indésirable {100*k[2]:4.0f} % (moy {k[3]:.2f})  variation {k[4]:4.1f} dB  écart des bouts {k[5]:3.1f} dB  note {k[0]:.1f}")
