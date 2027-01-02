"""Mesures de niveau : pondération K (ITU-R BS.1770-4), sonie courte et intégrée, crête vraie."""
import numpy as np
import soxr
from scipy.signal import lfilter

SR = 48000
# Coefficients de la recommandation pour 48 kHz : plateau aigu puis passe-haut.
_B1, _A1 = [1.53512485958697, -2.69169618940638, 1.19839281085285], [1., -1.69065929318241, .73248077421585]
_B2, _A2 = [1., -2., 1.], [1., -1.99004745483398, .99007225036621]

def ponderer(x):
    return lfilter(_B2, _A2, lfilter(_B1, _A1, x, axis=0), axis=0)

def _blocs(x, fenetre, pas):
    k = ponderer(np.atleast_2d(x.T).T); n, p = int(fenetre * SR), int(pas * SR)
    if len(k) < n: k = np.pad(k, ((0, n - len(k)), (0, 0)))
    c = np.vstack([np.zeros((1, k.shape[1])), np.cumsum(k ** 2, axis=0)])
    d = np.arange(0, len(k) - n + 1, max(p, 1))
    return ((c[d + n] - c[d]) / n).sum(axis=1)

def courte(x, fenetre=.1):
    """Sonie de la fenêtre la plus forte, pour comparer des coups brefs entre eux."""
    return float(-0.691 + 10 * np.log10(_blocs(x, fenetre, fenetre / 8).max() + 1e-14))

def integree(x):
    """Sonie intégrée avec les deux seuils de la recommandation (-70 LUFS, puis -10 LU)."""
    p = _blocs(x, .4, .1); l = -0.691 + 10 * np.log10(p + 1e-14); g = p[l > -70]
    if not len(g): return -70.
    s = -0.691 + 10 * np.log10(g.mean()) - 10; g = p[(l > -70) & (l > s)]
    return float(-0.691 + 10 * np.log10(g.mean()))

def crete_vraie(x):
    """Crête reconstruite par suréchantillonnage 8x, en dBTP."""
    y = soxr.resample(np.pad(np.atleast_2d(x.T).T.astype(np.float64), ((256, 256), (0, 0))), SR, SR * 8, quality='VHQ')
    return float(20 * np.log10(max(np.abs(y).max(), np.abs(x).max()) + 1e-12))
