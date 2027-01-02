"""Repère les pas d'une longue prise (talon puis pointe) et note leur netteté, pour choisir sans deviner.

Usage : python -I pas.py <fichier> [ecart_ms] [montee_db] [json]
ecart_ms : silence qui sépare deux pas (220 par défaut). montee_db : montée franche qui signale un choc (9 ; plus bas pour la terre). Une ligne par pas : talon, pointe, bruit avant, traîne, durée utile.
Les colonnes « avant » et « fin » sont en dB sous la crête du pas : plus c'est bas, plus la prise est propre.
"""
import json, pathlib, sys
import numpy as np, soundfile as sf
from scipy.signal import butter, sosfiltfilt

def reperer(f, ecart=220, montee=9, coupe=60):
    x, sr = sf.read(str(f), always_2d=True, dtype='float64'); x = x.mean(axis=1)
    x = sosfiltfilt(butter(2, coupe, 'highpass', fs=sr, output='sos'), x); h = sr / 1000; n = int(len(x) / h)
    c = np.concatenate([[0], np.cumsum(x ** 2)]); b = (np.arange(n + 1) * h).astype(int); e = 10 * np.log10((c[b[1:]] - c[b[:-1]]) / np.maximum(1, np.diff(b)) + 1e-12)   # une valeur par milliseconde
    m = np.array([e[max(0, i - 14):max(1, i - 2)].mean() for i in range(n)]); saut = e - m
    A = [i for i in range(3, n - 12) if saut[i] > montee and e[i:i + 8].max() > np.quantile(e, .9) - 6]        # montées franches
    G = []
    for i in A:
        if G and i - G[-1][-1] < 12: G[-1].append(i)
        else: G.append([i])
    P = [(g[0], float(e[g[0]:g[0] + 12].max())) for g in G]; pas = []
    for t, v in P:
        if pas and t - pas[-1][-1][0] < ecart: pas[-1].append((t, v))
        else: pas.append([(t, v)])
    R = []
    for k, q in enumerate(pas):
        fort = max(v for _, v in q); talon = next(t for t, v in q if v > fort - 12); suite = [(t, v) for t, v in q if talon + 40 < t < talon + 260]; pointe = max(suite, key=lambda z: z[1]) if suite else None
        prochain = pas[k + 1][0][0] if k + 1 < len(pas) else n; fin = min(prochain - 25, talon + 600); avant = e[max(0, talon - 40):max(1, talon - 4)]
        s = np.array([e[i:i + 20].mean() for i in range(talon + 60, max(talon + 61, fin - 20))]) if fin > talon + 90 else np.array([0.]); bas = np.flatnonzero(s < fort - 42)
        utile = (int(bas[0]) + 80) if len(bas) else fin - talon
        if pointe and utile < pointe[0] - talon + 60: utile = min(fin - talon, pointe[0] - talon + 90)
        R.append({'n': k, 'talon': round(talon / 1000, 3), 'crete': round(fort, 1), 'pointe_ms': pointe and pointe[0] - talon, 'pointe_db': pointe and round(pointe[1] - fort, 1), 'avant': round(float(avant.max()) - fort, 1) if len(avant) else None,
                  'fin': round(float(e[talon + utile - 20:talon + utile].mean()) - fort, 1), 'duree': round(utile / 1000, 3), 'libre': round((fin - talon) / 1000, 3)})
    return R

if __name__ == '__main__':
    R = reperer(sys.argv[1], *[float(v) for v in sys.argv[2:4]])
    print(f'{len(R)} pas'); print('  n   talon  crête  pointe(ms, dB)  avant   fin  durée  libre')
    for r in R: print(f"{r['n']:3d} {r['talon']:7.3f} {r['crete']:6.1f}  {str(r['pointe_ms']):>5} {str(r['pointe_db']):>6}  {str(r['avant']):>6} {r['fin']:6.1f}  {r['duree']:.3f}  {r['libre']:.3f}")
    if len(sys.argv) > 4: json.dump(R, open(sys.argv[4], 'w'))
