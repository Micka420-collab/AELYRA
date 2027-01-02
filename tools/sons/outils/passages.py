"""Repère les passages forts d'une prise longue, dans une bande de fréquences choisie.

Usage : python -I passages.py <grave_hz> <aigu_hz> <seuil_db au-dessus du fond> <trou_s> <duree_min_s> <fichier[@debut:duree]>...
Rend pour chaque passage : début, fin, crête de niveau dans la bande, fond, et ce que fait le reste du spectre (>= 2 kHz).
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import numpy as np
from planche_longue import trames

def passages(f, lo, hi, seuil, trou, mini, d=0., du=None):
    S, pas, fr = trames(f, d, du); df = fr[1]; b = S[:, (fr >= lo) & (fr < hi)].sum(1) * df; h = S[:, fr >= 2000].sum(1) * df
    k = max(1, int(.5 / pas)); g = np.convolve(b, np.ones(k) / k, 'same'); L = 10 * np.log10(g + 1e-12); H = 10 * np.log10(np.convolve(h, np.ones(k) / k, 'same') + 1e-12)
    fond = np.percentile(L, 20); T = np.where(L > fond + seuil)[0]; P = []
    for i in T:
        if P and (i - P[-1][1]) * pas <= trou: P[-1][1] = i
        else: P.append([i, i])
    return fond, [(d + a * pas, d + b_ * pas, L[a:b_ + 1].max(), H[a:b_ + 1].max(), np.percentile(H, 20)) for a, b_ in P if (b_ - a) * pas >= mini]

if __name__ == '__main__':
    lo, hi, seuil, trou, mini = map(float, sys.argv[1:6])
    for e in sys.argv[6:]:
        f, _, r = e.partition('@'); d, du = 0., None
        if r: d, _, du = r.partition(':'); d = float(d); du = float(du) if du else None
        fond, P = passages(f, lo, hi, seuil, trou, mini, d, du); print(f"\n{pathlib.Path(f).name}  fond {fond:.0f} dB, {len(P)} passages")
        print('  ' + ' | '.join(f"{a:.0f}-{b:.0f} s ({c:.0f} dB, aigus {h:+.0f})" for a, b, c, h, _ in P))
