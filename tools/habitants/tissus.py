"""Étoffes et cuirs dessinés fil par fil : des carreaux qui se répètent sans couture, à l'échelle réelle.

Chaque étoffe donne un relief, une nuance et une rugosité. Le jeu les empile dans une seule texture à
couches ; l'aperçu Blender lit les mêmes images. Rien ne vient d'une photo.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from scipy.ndimage import gaussian_filter


@dataclass(frozen=True)
class Etoffe:
    rang: int                 # couche dans la texture empilée
    cote: float               # côté du carreau, en cm
    rugosite: float
    relief: float             # force de la normale
    duvet: float = 0.0        # lumière rasante
    nuance: float = 0.16      # variation de clarté


ETOFFES = {
    "lin": Etoffe(0, 4.0, 0.86, 1.0, 0.25, 0.20),
    "toile": Etoffe(1, 5.0, 0.82, 1.2, 0.15, 0.22),
    "laine": Etoffe(2, 6.0, 0.93, 1.1, 0.55, 0.22),
    "sergé": Etoffe(3, 4.0, 0.84, 1.0, 0.30, 0.16),
    "tricot": Etoffe(4, 8.0, 0.92, 1.5, 0.50, 0.25),
    "cuir": Etoffe(5, 9.0, 0.52, 0.8, 0.05, 0.16),
    "corde": Etoffe(6, 3.0, 0.90, 1.0, 0.20, 0.25),
    "paille": Etoffe(7, 7.0, 0.62, 1.4, 0.05, 0.28),
    "peau": Etoffe(8, 3.2, 0.50, 1.0, 0.0, 0.10),
}
N = 512


def _bruit(g, s, n=N):
    b = gaussian_filter(g.normal(size=(n, n)), s, mode="wrap")
    return b / (np.abs(b).max() + 1e-9)


def _fil(x, rond=0.5):
    """Profil d'un fil : x de 0 à 1 en travers."""
    return np.clip(1 - (2 * x - 1) ** 2, 0, 1) ** rond


def _armure(g, nx, ny, motif, rond=0.55, irreg=0.25, poil=0.10):
    """Tissage : `motif(i, j)` vrai si la chaîne passe dessus. Renvoie (hauteur, nuance)."""
    v, u = np.mgrid[0:N, 0:N] / N
    # fils irréguliers : on déforme un peu la grille, en restant périodique
    u2 = u + _bruit(g, 22) * 0.20 / nx
    v2 = v + _bruit(g, 22) * 0.20 / ny
    a, b = (u2 * nx) % nx, (v2 * ny) % ny
    i, j = a.astype(int) % nx, b.astype(int) % ny
    fa, fb = a - np.floor(a), b - np.floor(b)
    # le ton et la grosseur d'un fil changent le long du fil : sans cela, le carreau dessine un écossais au loin
    def long_du_fil(n):
        b = gaussian_filter(g.normal(size=(N, n)), (26, 0), mode="wrap")
        return b / (b.std() + 1e-9)
    li, co = np.mgrid[0:N, 0:N]
    gr_c, gr_t, to_c, to_t = long_du_fil(nx)[li, i], long_du_fil(ny)[co, j], long_du_fil(nx)[li, i], long_du_fil(ny)[co, j]
    ep_c, ep_t = 1 + irreg * np.clip(0.7 * gr_c, -1.1, 1.1), 1 + irreg * np.clip(0.7 * gr_t, -1.1, 1.1)
    dessus = motif(i, j)
    hc = _fil(fa, rond) * (0.45 + 0.55 * np.where(dessus, np.sin(np.pi * fb) ** 0.6, 0.0)) * np.clip(ep_c, 0.5, 1.5)
    ht = _fil(fb, rond) * (0.45 + 0.55 * np.where(~dessus, np.sin(np.pi * fa) ** 0.6, 0.0)) * np.clip(ep_t, 0.5, 1.5)
    haut = np.maximum(hc, ht)
    nu = np.where(hc > ht, np.clip(to_c, -1.5, 1.5), np.clip(to_t, -1.5, 1.5)) * 0.30
    # torsion des fils
    tors = np.where(hc > ht, np.sin(2 * np.pi * (fa * 1.2 + b * 2.0)), np.sin(2 * np.pi * (fb * 1.2 + a * 2.0)))
    haut = haut + 0.05 * tors + poil * _bruit(g, 0.8)
    return haut, nu + 0.25 * tors


def dessine(nom: str):
    """(hauteur, nuance) du carreau, toutes deux centrées, périodiques."""
    g = np.random.default_rng(ETOFFES[nom].rang + 40)
    v, u = np.mgrid[0:N, 0:N] / N
    if nom == "lin":
        h, n = _armure(g, 56, 52, lambda i, j: (i + j) % 2 == 0, irreg=0.32)
    elif nom == "toile":
        h, n = _armure(g, 40, 40, lambda i, j: (i + j) % 2 == 0, irreg=0.18, poil=0.06)
    elif nom == "sergé":
        h, n = _armure(g, 64, 64, lambda i, j: (i + j) % 4 < 2, irreg=0.15)
    elif nom == "laine":
        h, n = _armure(g, 40, 36, lambda i, j: (i + j) % 4 < 2, irreg=0.35, poil=0.25)
        h = 0.55 * gaussian_filter(h, 1.6, mode="wrap") + 0.45 * _bruit(g, 1.0) * 0.7 + 0.25 * _bruit(g, 3)
    elif nom == "tricot":
        nx, ny = 16, 24
        a, b = u * nx, v * ny
        i = np.floor(a)
        x = a - i
        haut = np.zeros((N, N))
        for s in (-1, 1):                                      # chaque maille : deux brins en V
            c = 0.5 + s * (0.10 + 0.24 * ((b + 0.12 * np.sin(2 * np.pi * b)) % 1))
            haut = np.maximum(haut, np.clip(1 - ((x - c) / 0.20) ** 2, 0, 1) ** 0.5 * (0.75 + 0.25 * np.sin(np.pi * ((b) % 1))))
        h = haut + 0.12 * np.sin(2 * np.pi * (x * 3 + b * 4)) * (haut > 0.1) + 0.14 * _bruit(g, 0.9)
        n = 0.3 * _bruit(g, 5) + 0.3 * (h - h.mean())
    elif nom == "cuir":
        # grain : cellules de Voronoï périodiques, plis fins par-dessus
        from scipy.spatial import cKDTree
        p = g.random((2600, 2))
        q = np.concatenate([p + [dx, dy] for dx in (-1, 0, 1) for dy in (-1, 0, 1)])
        d, _ = cKDTree(q).query(np.column_stack([(u + 0.010 * _bruit(g, 10)).ravel(), (v + 0.010 * _bruit(g, 10)).ravel()]), k=2)
        h = np.clip((d[:, 1] - d[:, 0]).reshape(N, N) * 95, 0, 1) ** 0.6 * 0.8 + 0.22 * _bruit(g, 4) - 0.5 * np.clip(_bruit(g, 2.5) - 0.55, 0, 1)
        n = 0.55 * _bruit(g, 26) + 0.25 * _bruit(g, 6)
    elif nom == "corde":
        a = (u * 3 + v * 3)
        h = _fil(a % 1, 0.6) + 0.20 * np.sin(2 * np.pi * (a * 5 - v * 6)) + 0.12 * _bruit(g, 0.9)
        n = 0.4 * _bruit(g, 3) + 0.3 * np.sin(2 * np.pi * (a * 5))
    elif nom == "peau":                                        # pores et fines rides croisées
        from scipy.spatial import cKDTree
        p = g.random((1500, 2))
        for _ in range(3):                                     # écarte les points : les pores ne se touchent pas
            q = np.concatenate([p + [dx, dy] for dx in (-1, 0, 1) for dy in (-1, 0, 1)])
            d, k = cKDTree(q).query(p, k=7)
            p = (p + 0.45 * (p - q[k[:, 1:]].mean(1))) % 1.0
        q = np.concatenate([p + [dx, dy] for dx in (-1, 0, 1) for dy in (-1, 0, 1)])
        w = np.column_stack([(u + 0.004 * _bruit(g, 6)).ravel(), (v + 0.004 * _bruit(g, 6)).ravel()])
        d, _ = cKDTree(q).query(w, k=3)
        d = d.reshape(N, N, 3)
        sillon = np.clip((d[..., 1] - d[..., 0]) * 70, 0, 1) ** 0.5
        pore = np.exp(-(d[..., 0] / 0.0042) ** 2)
        h = 0.55 * sillon - 0.75 * pore + 0.22 * _bruit(g, 3.5) + 0.10 * _bruit(g, 1.0)
        n = 0.5 * _bruit(g, 14) + 0.3 * _bruit(g, 4) - 0.5 * pore
    elif nom == "paille":
        h, n = _armure(g, 20, 28, lambda i, j: (i + j) % 2 == 0, rond=0.30, irreg=0.12, poil=0.03)
        n = n + 0.35 * np.sin(2 * np.pi * u * 110) * 0.4 + 0.3 * _bruit(g, 2)
    else:
        raise KeyError(nom)
    h = h - h.mean()
    n = n - n.mean()
    return h / (np.abs(h).max() + 1e-9), np.clip(n / (2.2 * n.std() + 1e-9), -1, 1)


def carreau(nom: str):
    """Images (N, N, 4) et (N, N, 3) : normale DirectX + hauteur, puis nuance, rugosité, creux."""
    e = ETOFFES[nom]
    h, n = dessine(nom)
    cm = e.cote / N
    amp = {"lin": 0.016, "toile": 0.020, "laine": 0.035, "sergé": 0.014, "tricot": 0.085, "cuir": 0.018, "corde": 0.10, "paille": 0.06, "peau": 0.0065}[nom]
    gy, gx = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * 0.5, (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 0.5
    k = amp / cm * e.relief
    nx, ny = -gx * k, gy * k                                   # ligne 0 en haut : v descend ; DirectX garde le vert vers le bas
    z = 1 / np.sqrt(1 + nx ** 2 + ny ** 2)
    normale = np.stack([nx * z, -ny * z, z], -1)
    creux = np.clip(0.62 + 0.55 * h, 0, 1)
    rug = np.clip(e.rugosite - 0.10 * h + 0.04 * n, 0.05, 1)
    return np.dstack([normale * 0.5 + 0.5, np.clip(h * 0.5 + 0.5, 0, 1)]), np.stack([np.clip(0.5 + 0.5 * n * e.nuance / 0.28, 0, 1), rug, creux], -1)
