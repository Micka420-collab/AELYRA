"""Choisit, parmi les pas propres d'une ou plusieurs prises, les n plus différents entre eux : la répétition s'entend.

Usage : python -I varier.py <n> <avant_max_db> <fichier[:montee[:ecart[:fin_max]]]>…
Ressemblance = plus haut point de la corrélation normalisée, 1 pour deux copies. Recherche gloutonne puis échanges.
"""
import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import numpy as np, soundfile as sf
from scipy.signal import butter, sosfiltfilt
from pas import reperer

def extraits(f, montee, ecart, avant_max, coupe=60, fin_max=-38):
    x, sr = sf.read(f, always_2d=True, dtype='float64'); x = x.mean(axis=1); x = sosfiltfilt(butter(2, coupe, 'highpass', fs=sr, output='sos'), x)
    for r in reperer(f, ecart, montee):
        if r['avant'] is None or r['avant'] > avant_max or r['pointe_ms'] is None or not 60 <= r['pointe_ms'] <= 190 or r['fin'] > fin_max: continue
        a = int((r['talon'] - .003) * sr); y = x[a:a + int(min(r['libre'], r['duree'] + .04) * sr)]; yield r, y / np.sqrt((y ** 2).sum()), sr

def choisir(S, n):
    m = len(S); D = S - 2 * np.eye(m); meilleur = None
    for g in range(m):                                   # un départ par candidat, puis échanges tant que le pire couple baisse
        E = [g]
        while len(E) < n:
            reste = [i for i in range(m) if i not in E]; E.append(min(reste, key=lambda i: D[i, E].max()))
        mieux = True
        while mieux:
            mieux = False; A = D[np.ix_(E, E)]; pire = A.max(); i, j = np.unravel_index(A.argmax(), A.shape)
            for k in (i, j):
                autres = [e for t, e in enumerate(E) if t != k]; c = min((q for q in range(m) if q not in E), key=lambda q: D[q, autres].max(), default=None)
                if c is not None and max(D[c, autres].max(), D[np.ix_(autres, autres)].max()) < pire - 1e-6: E[k] = c; mieux = True; break
        v = (D[np.ix_(E, E)].max(), np.sort(D[np.ix_(E, E)], axis=None)[::-1][:20].mean())
        if meilleur is None or v < meilleur[0]: meilleur = (v, sorted(E))
    return meilleur

if __name__ == '__main__':
    n, avant = int(sys.argv[1]), float(sys.argv[2]); C = []
    for a in sys.argv[3:]:
        f, *q = a.split(':'); C += [(f, *e) for e in extraits(f, float(q[0]) if q else 9, float(q[1]) if len(q) > 1 else 220, avant, fin_max=float(q[2]) if len(q) > 2 else -38)]
    assert len({c[3] for c in C}) == 1; N = max(len(c[2]) for c in C); N2 = 2 ** int(np.ceil(np.log2(2 * N))); F = [np.fft.rfft(c[2], N2) for c in C]
    S = np.array([[np.abs(np.fft.irfft(a * np.conj(b), N2)).max() for b in F] for a in F]); (pire, moyen), E = choisir(S, n)
    print(f'{len(C)} pas propres, {n} gardés : couple le plus ressemblant {pire:.2f}, vingt pires en moyenne {moyen:.2f} ; tous ensemble {(S - 2 * np.eye(len(C))).max():.2f}')
    for i in E: r = C[i][1]; print(f"{pathlib.Path(C[i][0]).stem} {r['talon']:7.3f}  crête {r['crete']:6.1f}  pointe {r['pointe_ms']} ms {r['pointe_db']} dB  avant {r['avant']}  fin {r['fin']}  durée {r['duree']}")
