"""Analyse complète d'un original d'ambiance : notes YAMNet et niveaux par bande, seconde par seconde, mis en cache."""
import concurrent.futures as cf, json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from chemins import RAPPORTS
import numpy as np, soxr
from mesurer import lire
SR = 48000; BANDES = ((20, 80), (80, 250), (250, 1000), (1000, 4000), (4000, 9000), (9000, 16000))
CACHE = RAPPORTS / 'analyse'

def un(f):
    from oreille import Oreille
    f = pathlib.Path(f); c = CACHE / (f.stem[:60] + '.npz')
    if not c.exists():
        x = lire(f); o = Oreille(1); m = x.mean(axis=1); y = soxr.resample(m, SR, 16000).astype(np.float32)
        N = o.notes(y); fam = np.stack([N[:, v].max(axis=1) for v in o.familles.values()], 1)
        n = len(m) // (SR // 2); w = np.hanning(SR // 2); q = np.fft.rfftfreq(SR // 2, 1 / SR); B = np.empty((n, len(BANDES)))
        for i in range(n):
            P = np.abs(np.fft.rfft(m[i * SR // 2:(i + 1) * SR // 2] * w)) ** 2; B[i] = [10 * np.log10(P[(q >= a) & (q < b)].sum() + 1e-12) for a, b in BANDES]
        CACHE.mkdir(parents=True, exist_ok=True); np.savez(c, fam=fam, bandes=B, noms=np.array(list(o.familles)), notes=N.astype(np.float16), classes=np.array(o.classes), duree=len(m) / SR)
    return f.name

if __name__ == '__main__':
    with cf.ProcessPoolExecutor(4) as ex:
        for r in ex.map(un, sys.argv[1:]): print('ok', r)
