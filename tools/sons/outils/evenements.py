"""Repère les coups isolés d'un enregistrement : début, fin, crête, durée utile, bruit de fond.

Usage : python -I evenements.py <fichier> [ecart_db=18] [silence_s=0.12] [debut] [duree]
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import numpy as np
from scipy.ndimage import maximum_filter1d
from mesurer import lire

SR, P = 48000, 96   # enveloppe toutes les 2 ms

def enveloppe(x):
    m = np.abs(x).max(axis=1) if x.ndim > 1 else np.abs(x)
    n = len(m) // P; e = m[:n * P].reshape(n, P).max(axis=1)
    return 20 * np.log10(e + 1e-7)

def evenements(x, ecart=18., silence=.12, mini=.02):
    e = enveloppe(x); lisse = maximum_filter1d(e, 5); fond = np.percentile(lisse, 15)
    s_haut, s_bas = fond + ecart, fond + max(6., ecart / 3); actif = lisse > s_bas; r = []; i = 0; trou = int(silence * SR / P)
    while i < len(e):
        if lisse[i] <= s_haut: i += 1; continue
        a = i
        while a > 0 and actif[a - 1]: a -= 1
        b = i; vide = 0
        while b < len(e) and vide < trou:
            vide = 0 if actif[b] else vide + 1; b += 1
        b -= vide
        if (b - a) * P / SR >= mini:
            seg = e[a:b]; k = a + int(seg.argmax()); c = seg.max(); q = np.flatnonzero(e[k:b] > c - 40)
            r.append({'debut': a * P / SR, 'pic': k * P / SR, 'fin': b * P / SR, 'crete': float(c), 'utile40': float(q[-1] * P / SR) if len(q) else 0., 'fond': float(fond)})
        i = max(b, i + 1)
    return r

if __name__ == '__main__':
    a = sys.argv; f = a[1]; ec = float(a[2]) if len(a) > 2 else 18; si = float(a[3]) if len(a) > 3 else .12
    d = float(a[4]) if len(a) > 4 else 0; du = float(a[5]) if len(a) > 5 else None
    x = lire(f, d, du); R = evenements(x, ec, si); print(pathlib.Path(f).name, len(R), 'événements, fond', round(R[0]['fond']) if R else None)
    for r in R:
        s = x[int(r['debut'] * SR):int(r['fin'] * SR)].mean(axis=1); F = np.abs(np.fft.rfft(s)) ** 2; q = np.fft.rfftfreq(len(s), 1 / SR)
        print(f"  {d+r['debut']:8.3f} → {d+r['fin']:8.3f}  durée {r['fin']-r['debut']:5.2f}  pic à +{(r['pic']-r['debut'])*1000:4.0f} ms  crête {r['crete']:6.1f}  -40 dB après {r['utile40']:4.2f} s  centre {(F*q).sum()/F.sum():6.0f} Hz")
