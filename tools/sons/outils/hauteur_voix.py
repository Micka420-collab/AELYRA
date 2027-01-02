"""Hauteur d'une note tenue, par YIN (de Cheveigné et Kawahara, 2002), avec contrôle sur des notes fabriquées.

Usage : python -I hauteur_voix.py --controle | <fichier>...
"""
import pathlib, sys
import numpy as np, soundfile as sf

NOMS = 'do do# ré ré# mi fa fa# sol sol# la la# si'.split()

def yin(x, sr, bas=90, haut=1100, fen=.05, pas=.01, seuil=.15):
    """Rend (temps, hauteur en Hz ou nan, apériodicité) toutes les 10 ms."""
    W = int(fen * sr); T = int(sr / bas) + 2; t0 = max(2, int(sr / haut)); R = []
    for d in range(0, len(x) - W - T, int(pas * sr)):
        a = x[d:d + W]; b = x[d:d + W + T]; n = 1 << int(np.ceil(np.log2(2 * W + T)))
        c = np.fft.irfft(np.conj(np.fft.rfft(a, n)) * np.fft.rfft(b, n), n)[:T]; e = np.concatenate([[0], np.cumsum(b ** 2)])
        D = e[W] + (e[W:W + T] - e[:T]) - 2 * c; D[0] = 0; m = np.ones(T); q = np.cumsum(D[1:]); m[1:] = D[1:] * np.arange(1, T) / np.maximum(q, 1e-12)
        k = np.flatnonzero(m[t0:T - 1] < seuil)
        if len(k):
            i = t0 + k[0]
            while i + 1 < T - 1 and m[i + 1] < m[i]: i += 1
        else: i = t0 + int(np.argmin(m[t0:T - 1]))
        y0, y1, y2 = m[i - 1], m[i], m[min(i + 1, T - 1)]; z = y0 - 2 * y1 + y2; u = i + (.5 * (y0 - y2) / z if z > 0 else 0)
        R.append(((d + W / 2) / sr, sr / u if y1 < .35 else np.nan, y1))
    return np.array(R)

def nom(hz):
    m = 69 + 12 * np.log2(hz / 440); r = int(round(m)); return f'{NOMS[r % 12]}{r // 12 - 1}', 100 * (m - r)

if __name__ == '__main__':
    if sys.argv[1] == '--controle':
        sr = 44100; t = np.arange(int(1.2 * sr)) / sr; g = np.random.default_rng(1); pire = 0
        for hz in (146.8, 196, 220, 261.6, 329.6, 440, 587.3, 784, 987.8):
            for forme in ('douce', 'riche', 'sans fondamentale'):
                p = 2 * np.pi * np.cumsum(hz * 2 ** (.5 * np.sin(2 * np.pi * 5.5 * t) / 12)) / sr; h = np.arange(1, 13)
                a = {'douce': .5 ** h, 'riche': 1 / h, 'sans fondamentale': np.where(h == 1, .05, 1 / h)}[forme]; x = (a[:, None] * np.sin(h[:, None] * p)).sum(0) * (1) + .003 * g.standard_normal(len(t))
                r = yin(x, sr); f = np.nanmedian(r[:, 1]); c = 1200 * np.log2(f / hz); pire = max(pire, abs(c))
                if abs(c) > 15: print('ÉCART', hz, forme, round(f, 1), round(c), 'cents')
        print(f'27 notes fabriquées avec vibrato, écart au pire {pire:.1f} cents'); sys.exit()
    for f in sys.argv[1:]:
        x, sr = sf.read(f, always_2d=True); x = x.mean(axis=1); r = yin(x, sr); h = int(.01 * sr); e = np.array([20 * np.log10(np.sqrt((x[int(t * sr) - h:int(t * sr) + h] ** 2).mean()) + 1e-9) for t in r[:, 0]])
        ok = ~np.isnan(r[:, 1]) & (e > e.max() - 30)
        if ok.sum() < 10: print(pathlib.Path(f).name, 'aucune note nette'); continue
        z = r[ok]; med = np.median(z[:, 1]); n, c = nom(med); ct = 1200 * np.log2(z[:, 1] / med); print(f"{pathlib.Path(f).stem:<22} {len(x)/sr:5.1f} s  note de {z[0,0]:4.1f} à {z[-1,0]:4.1f} s ({ok.mean():.0%} tenue)  {med:6.1f} Hz {n:>5} {c:+4.0f} ct  étendue 5-95 % {np.percentile(ct,5):+5.0f} à {np.percentile(ct,95):+5.0f} ct  apériodicité {np.median(z[:,2]):.3f}  niveau max {e.max():5.1f} dB  fond {np.percentile(e,1):5.0f} dB")
