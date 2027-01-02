"""Sépare les notes tenues d'une prise de voix : début, fin, hauteur, stabilité, vibrato, souffle, marge au bruit.

Usage : python -I notes_voix.py <fichier>...      (écrit une ligne JSON par note)
"""
import json, pathlib, sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import numpy as np, soundfile as sf
from hauteur_voix import nom, yin

for f in sys.argv[1:]:
    x, sr = sf.read(f, always_2d=True); x = x.mean(axis=1); r = yin(x, sr); h = int(.01 * sr); T = r[:, 0]
    e = np.array([20 * np.log10(np.sqrt((x[int(t * sr) - h:int(t * sr) + h] ** 2).mean()) + 1e-9) for t in T]); fond = np.percentile(e, 2); p = r[:, 1].copy(); p[e < max(fond + 12, e.max() - 45)] = np.nan
    seg = []; d = None; ref = None
    for i in range(len(p) + 1):
        ok = i < len(p) and not np.isnan(p[i])
        if ok and d is not None and abs(1200 * np.log2(p[i] / np.median(p[max(d, i - 30):i]))) < 250: continue
        if d is not None and i - d >= 60: seg.append((d, i))
        d = i if ok else None
    # deux morceaux de la même note séparés par moins de 80 ms sont recollés
    S = []
    for a, b in seg:
        if S and a - S[-1][1] < 8 and abs(1200 * np.log2(np.median(p[a:b]) / np.median(p[S[-1][0]:S[-1][1]]))) < 120: S[-1] = (S[-1][0], b)
        else: S.append((a, b))
    for a, b in S:
        q = p[a:b]; q = np.interp(np.arange(len(q)), np.flatnonzero(~np.isnan(q)), q[~np.isnan(q)]); m = np.median(q); c = 1200 * np.log2(q / m); n, ec = nom(m); mi = c[len(c) // 6:-len(c) // 6]
        w = mi - np.convolve(np.pad(mi, 25, mode='edge'), np.ones(51) / 51, 'valid'); F = np.abs(np.fft.rfft(w * np.hanning(len(w)))); fr = np.fft.rfftfreq(len(w), .01); v = (fr > 3.5) & (fr < 8.5); tx = float(fr[v][F[v].argmax()]) if v.any() else 0
        print(json.dumps(dict(fichier=pathlib.Path(f).stem, debut=round(float(T[a]) - .025, 2), fin=round(float(T[b - 1]) + .025, 2), duree=round((b - a) * .01, 2), hz=round(float(m), 1), note=n, ecart=round(ec), derive=round(float(np.percentile(mi, 95) - np.percentile(mi, 5))), vibrato_hz=round(tx, 1), vibrato_ct=round(float(w.std() * 2.83)), aperiodicite=round(float(np.median(r[a:b, 2])), 3), niveau=round(float(np.percentile(e[a:b], 90)), 1), marge=round(float(np.percentile(e[a:b], 50) - fond), 1)), ensure_ascii=False))
