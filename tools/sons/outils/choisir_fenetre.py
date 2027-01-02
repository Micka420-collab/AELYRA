"""Cherche, dans une longue prise, le passage le plus égal pour une boucle : ni claquement isolé, ni vague qui dépasse.

Usage : venv/bin/python -I choisir_fenetre.py <fichier> <durée_s> [coupe_bas_hz] [pas_s] [debut] [fin]
Rend les meilleurs départs, par voie : écart entre la crête et la sonie, puis irrégularité du niveau lent.
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import numpy as np
from scipy.signal import butter, sosfiltfilt
from mesurer import lire
import sonie

SR = 48000
f, duree = sys.argv[1], float(sys.argv[2]); cb = float(sys.argv[3]) if len(sys.argv) > 3 else 60.; pas = float(sys.argv[4]) if len(sys.argv) > 4 else 1.
a0 = float(sys.argv[5]) if len(sys.argv) > 5 else 0.; a1 = float(sys.argv[6]) if len(sys.argv) > 6 else 1e9
x = lire(pathlib.Path(f), 0, None, SR, 2) if True else None
x = sosfiltfilt(butter(2, cb, 'highpass', fs=SR, output='sos'), x, axis=0)
R = []
for v in range(x.shape[1]):
    p = sonie.ponderer(x[:, [v]])[:, 0]; h = SR // 10; k = len(p) // h
    e = (p[:k * h].reshape(k, h) ** 2).mean(axis=1); c = np.abs(x[:k * h, v]).reshape(k, h).max(axis=1)
    lent = 10 * np.log10(np.convolve(e, np.ones(30) / 30, 'same') + 1e-12)
    n = int(duree * 10)
    for i in range(int(max(0, a0) * 10), min(k - n, int(a1 * 10) - n) + 1, max(1, int(pas * 10))):
        s = 10 * np.log10(e[i:i + n].mean() + 1e-12) - .691; q = 20 * np.log10(c[i:i + n].max() + 1e-12)
        R.append((round(q - s, 1), round(float(lent[i:i + n].std()), 2), round(float(np.ptp(lent[i:i + n])), 1), i / 10, v, round(s, 1)))
R.sort(key=lambda r: r[0] + 2 * r[1])
print('crête-sonie  écart-type  étendue  départ  voie  sonie')
for r in R[:12]: print(*[f'{v:>9}' for v in r])
