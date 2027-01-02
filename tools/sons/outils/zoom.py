"""Spectrogrammes linéaires zoomés : python -I zoom.py sortie.png fmin fmax fenetre fichier[@debut:duree]..."""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt, numpy as np
from mesurer import lire
s, a, b, n = sys.argv[1], float(sys.argv[2]), float(sys.argv[3]), int(sys.argv[4]); E = sys.argv[5:]
fig, ax = plt.subplots(len(E), 1, figsize=(17, 2.9 * len(E)), squeeze=False)
for x_, e in zip(ax[:, 0], E):
    f, _, q = e.partition('@'); d, _, u = q.partition(':'); d = float(d or 0); x = lire(f, d, float(u) if u else None).mean(axis=1); w = np.hanning(n); pas = n // 4
    k = (len(x) - n) // pas; idx = np.arange(n)[None] + pas * np.arange(k)[:, None] if k * n < 6e7 else None
    P = np.abs(np.fft.rfft(x[idx] * w, axis=1)) ** 2 if idx is not None else np.stack([np.abs(np.fft.rfft(x[i * pas:i * pas + n] * w)) ** 2 for i in range(k)]); fr = np.fft.rfftfreq(n, 1 / 48000); m = (fr >= a) & (fr <= b); D = 10 * np.log10(P[:, m].T + 1e-14)
    x_.imshow(D, origin='lower', aspect='auto', extent=(d, d + len(x) / 48000, a, b), cmap='magma', vmin=np.percentile(D, 10), vmax=np.percentile(D, 99.7)); x_.set_title(pathlib.Path(f).stem[-50:], fontsize=8, pad=2); x_.tick_params(labelsize=7)
fig.tight_layout(pad=.5); fig.savefig(s, dpi=75)
