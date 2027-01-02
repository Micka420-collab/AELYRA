"""Partiels dominants d'un son résonant (gong, cloche, enclume), mesurés après l'attaque."""
import sys, numpy as np, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from mesurer import lire
from scipy.signal import find_peaks
for f in sys.argv[1:]:
    x = lire(f).mean(axis=1); k = int(np.abs(x).argmax()); s = x[k + 2400:k + 2400 + 96000]; s = s * np.hanning(len(s))
    F = 20 * np.log10(np.abs(np.fft.rfft(s, 2 ** 18)) + 1e-9); q = np.fft.rfftfreq(2 ** 18, 1 / 48000); m = (q > 35) & (q < 12000)
    p, _ = find_peaks(F[m], height=F[m].max() - 30, distance=40); p = sorted(p, key=lambda i: -F[m][i])[:7]
    d = 0
    e = np.abs(x[k:]); h = 480; e = 20 * np.log10(e[:len(e) // h * h].reshape(-1, h).max(axis=1) + 1e-7); q60 = np.flatnonzero(e < e[0] - 40)
    print(f"{pathlib.Path(f).stem[:44]:<46} pic {k/48000:5.2f} s, -40 dB en {q60[0]/100 if len(q60) else 99:5.2f} s, partiels : " + ', '.join(f"{q[m][i]:.0f} Hz ({F[m][i]-F[m].max():.0f})" for i in p))
