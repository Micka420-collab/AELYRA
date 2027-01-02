"""Dessins au trait posés sur un papier sculpté.

Chaque trait est gardé comme une distance portée par les sommets, puis seuillée par la matière : il reste net quelle que soit la
taille de l'image, et il se cuit avec le reste. Les coordonnées sont en centimètres sur la feuille, origine au centre.
"""
from __future__ import annotations

import math

import numpy as np

from .bruits import fbm

TAU = 2 * math.pi


def dedans(x, y, poly):
    """Vrai pour les points à l'intérieur du polygone (règle pair-impair)."""
    p = np.asarray(poly, float)
    r = np.zeros(np.shape(x), bool)
    for (x0, y0), (x1, y1) in zip(p, np.roll(p, -1, 0)):
        k = (y0 > y) != (y1 > y)
        with np.errstate(divide="ignore", invalid="ignore"):
            r ^= k & (x < (x1 - x0) * (y - y0) / np.where(y1 == y0, 1e-12, y1 - y0) + x0)
    return r


class Dessin:
    """Traits rangés par couleur. `main` : tremblement de la main, en centimètres. `gras` : largeur de tous les traits, multipliée."""

    def __init__(s, main=0.03, graine=0, gras=1.0):
        s.traits, s.main, s.graine, s.gras, s.n = {}, main, graine, gras, 0

    def trait(s, couleur, points, larg=0.06, ferme=False, main=None, courbe=False, leve=0.0):
        """`leve` : part du trait où la main quitte la feuille, par morceaux."""
        from . import formes as F
        p = np.asarray(points, float)
        if ferme:
            p = np.concatenate([p, p[:1]])
        q = np.column_stack([p, np.zeros(len(p))])
        if courbe and len(p) > 2:
            q = F.courbe(q, 40 * len(p))
        l = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))])
        n = max(2, int(l[-1] / 0.025))
        t = np.linspace(0, l[-1], n)
        c = np.stack([np.interp(t, l, q[:, k]) for k in (0, 1)], 1)
        s.n += 1
        m = s.main if main is None else main
        if m:
            k = np.stack([t, np.full(n, s.n * 3.7), np.full(n, s.graine + 0.5)], 1)
            c = c + m * np.stack([fbm(k, 0.9, 3, s.graine + 1), fbm(k, 0.9, 3, s.graine + 2)], 1) * 1.6
        w = np.full(n, larg * s.gras / 2) * (1 + 0.22 * np.sin(t * 3.1 + s.n))
        if leve:
            g = fbm(np.stack([t, np.full(n, s.n * 1.3), 0 * t], 1), 1.1, 2, s.graine + 5)
            k = g > np.quantile(g, leve)
            c, w = c[k], w[k]
        s.traits.setdefault(couleur, []).append(np.column_stack([c, w]))
        return s

    def cercle(s, couleur, c, r, larg=0.06, de=0.0, a=TAU, ry=None, **k):
        t = np.linspace(de, a, max(12, int(abs(a - de) * r * 6)))
        return s.trait(couleur, np.stack([c[0] + r * np.cos(t), c[1] + (ry or r) * np.sin(t)], 1), larg, **k)

    def hachures(s, couleur, poly, pas=0.16, angle=35.0, larg=0.07, deborde=0.0, **k):
        """Remplit un polygone de traits parallèles, comme un coloriage."""
        p = np.asarray(poly, float)
        a = math.radians(angle)
        d, n = np.array([math.cos(a), math.sin(a)]), np.array([-math.sin(a), math.cos(a)])
        h, l = p @ n, p @ d
        for i, y in enumerate(np.arange(h.min() + pas / 2, h.max(), pas)):
            x = np.arange(l.min(), l.max(), 0.04)
            q = x[:, None] * d + y * n
            ok = np.flatnonzero(np.diff(np.concatenate([[0], dedans(q[:, 0], q[:, 1], p).astype(int), [0]])))
            for u, v in zip(ok[::2], ok[1::2]):
                if v - u > 2:
                    e = deborde * math.sin(i * 2.7)
                    s.trait(couleur, [q[u] - d * e, q[v - 1] + d * e], larg, **k)
        return s

    def pose(s, m, x, y):
        """Écrit sur le maillage la distance de chaque sommet au trait le plus proche, une valeur par couleur. Négatif : dans le trait."""
        from scipy.spatial import cKDTree
        q = np.column_stack([x, y])
        for c, l in s.traits.items():
            a = np.concatenate(l)
            d, i = cKDTree(a[:, :2]).query(q, k=min(6, len(a)))
            d, i = d.reshape(len(q), -1), i.reshape(len(q), -1)
            m.att[c] = (d - a[i, 2]).min(1)
        return m
