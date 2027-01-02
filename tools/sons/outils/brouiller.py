"""Rend une foule incompréhensible sans lui ôter sa couleur.

Le passage est coupé aux creux d'énergie, à la taille d'une syllabe ; les morceaux
sont mélangés entre voisins, puis plusieurs couches décalées sont superposées.
Chaque morceau reste joué à l'endroit et à sa hauteur : la foule garde ses voix,
sa pièce et son mouvement, mais aucune phrase ne survit.
"""
import numpy as np
from scipy.signal import butter, sosfiltfilt

SR = 48000

def _coupes(x, mini, maxi, g):
    """Instants de coupe : le creux le plus calme de chaque intervalle [mini, maxi]."""
    v = np.abs(sosfiltfilt(butter(2, (300, 3400), 'bandpass', fs=SR, output='sos'), x.mean(axis=1))); p = 240
    k = len(v) // p; e = v[:k * p].reshape(k, p).mean(axis=1); w = np.hanning(9); e = np.convolve(e, w / w.sum(), 'same'); c = [0]
    while True:
        a = c[-1] // p + int(mini * SR / p); b = c[-1] // p + int(g.uniform(.75, 1) * maxi * SR / p)
        if b >= k - 1: break
        c.append((a + int(e[a:b].argmin())) * p)
    return c + [len(x)]

def _melanger(n, taille, g):
    """Ordre mélangé par blocs, où deux voisins d'origine ne se suivent jamais."""
    o = []
    for d in range(0, n, taille):
        b = list(range(d, min(n, d + taille)))
        for _ in range(200):
            q = list(g.permutation(b)); s = ([o[-1]] if o else []) + q
            if all(s[i + 1] != s[i] + 1 for i in range(len(s) - 1)): break
        o += q
    return o

def _couche(x, mini, maxi, taille, fondu, g):
    c = _coupes(x, mini, maxi, g); f = int(fondu * SR); y = np.zeros((len(x) + f, x.shape[1])); t = 0
    m = np.sin((np.arange(f) + .5) / f * np.pi / 2)[:, None]
    for i in _melanger(len(c) - 1, taille, g):
        s = x[c[i]:min(len(x), c[i + 1] + f)].copy(); k = min(f, len(s) // 2); s[:k] *= m[:k] if k == f else np.linspace(0, 1, k)[:, None]
        s[-k:] *= m[::-1][-k:] if k == f else np.linspace(1, 0, k)[:, None]; y[t:t + len(s)] += s[:max(0, len(y) - t)]; t += c[i + 1] - c[i]
    return y[:len(x)]

def brouiller(x, couches=3, mini=.11, maxi=.30, taille=9, fondu=.018, graine=7, poids=None):
    g = np.random.default_rng(graine); n = len(x); y = np.zeros_like(x); P = poids or [1.] * couches
    for k in range(couches):
        d = int(n * k / couches + g.uniform(-.05, .05) * n * (k > 0)); z = np.concatenate([x[d:], x[:d]]) if d else x
        if k % 2: z = z[:, ::-1]      # gauche et droite échangées : les couches ne se recouvrent pas
        y += P[k] * _couche(z, mini, maxi, taille, fondu, g)
    return y / np.sqrt(sum(p * p for p in P))
