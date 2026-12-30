"""Marbrure de relieur, calculée : des gouttes d'encre posées sur l'eau, puis étirées au peigne et au stylet.

Chaque geste est une transformation exacte du plan. Pour connaître la couleur d'un point, on défait les gestes du
dernier au premier jusqu'à tomber dans une goutte : le dessin reste net à toute échelle, et aucune image n'est copiée.
"""
from __future__ import annotations

import numpy as np
from numba import njit, prange

GOUTTE, PEIGNE, CERCLE = 0, 1, 2


@njit(parallel=True, cache=True)
def _defait(p, g):
    n, m = p.shape[0], g.shape[0]
    r = np.full(n, -1.0)
    for i in prange(n):
        x, y = p[i, 0], p[i, 1]
        for k in range(m - 1, -1, -1):
            t = g[k, 0]
            if t == 0.0:                                   # goutte : centre, rayon, encre
                dx, dy = x - g[k, 1], y - g[k, 2]
                d2, r2 = dx * dx + dy * dy, g[k, 3] ** 2
                if d2 < r2:
                    r[i] = g[k, 4]
                    break
                q = (1.0 - r2 / d2) ** 0.5
                x, y = g[k, 1] + dx * q, g[k, 2] + dy * q
            elif t == 1.0:                                 # peigne : direction, origine, force, portée, écart des dents
                c, s = g[k, 1], g[k, 2]
                d = -x * s + y * c - g[k, 3]
                if g[k, 6] > 0:
                    d = d - g[k, 6] * np.floor(d / g[k, 6] + 0.5)
                a = g[k, 4] * g[k, 5] / (abs(d) + g[k, 5])
                x, y = x - a * c, y - a * s
            else:                                          # stylet en rond : centre, rayon, force, portée
                dx, dy = x - g[k, 1], y - g[k, 2]
                d = (dx * dx + dy * dy) ** 0.5 + 1e-9
                a = -g[k, 4] * g[k, 5] / (abs(d - g[k, 3]) + g[k, 5]) / max(d, 0.15 * g[k, 3])
                c, s = np.cos(a), np.sin(a)
                x, y = g[k, 1] + c * dx - s * dy, g[k, 2] + s * dx + c * dy
    return r


class Marbrure:
    """Une suite de gestes. `encre(u, v)` rend le numéro de l'encre en chaque point, -1 pour le bain nu."""

    def __init__(self):
        self._gestes = []

    def goutte(self, x, y, rayon, encre):
        self._gestes.append((GOUTTE, x, y, rayon, encre, 0, 0))
        return self

    def peigne(self, angle, force, portee, ecart=0.0, origine=0.0):
        self._gestes.append((PEIGNE, np.cos(angle), np.sin(angle), origine, force, portee, ecart))
        return self

    def rond(self, x, y, rayon, force, portee):
        self._gestes.append((CERCLE, x, y, rayon, force, portee, 0))
        return self

    def encre(self, u, v):
        return _defait(np.column_stack([np.ravel(u), np.ravel(v)]).astype(float), np.array(self._gestes, float)).reshape(np.shape(u))


class Planche:
    """Image d'un dessin plat, en centimètres : une couche par encre, lue ensuite avec interpolation."""
    PAS = 0.011                                            # un demi-pixel de texture ; plus gros pour un aperçu

    def __init__(self, dessin, boite, encres, flou=0.9):
        import cv2
        (self.u0, self.v0), (u1, v1) = boite
        self.pas = pas = self.PAS
        u, v = np.arange(self.u0, u1 + pas, pas), np.arange(self.v0, v1 + pas, pas)
        uu, vv = np.meshgrid(u, v)
        n = dessin(uu, vv)
        self.couches = np.stack([cv2.GaussianBlur((n == k).astype(np.float32), (0, 0), flou) for k in range(encres)], -1)

    def lis(self, u, v):
        import cv2
        x, y = ((u - self.u0) / self.pas).astype(np.float32), ((v - self.v0) / self.pas).astype(np.float32)
        r, l = [], 30000                                   # OpenCV refuse les images de plus de 32 767 lignes
        for i in range(0, len(x), l):
            q = np.stack([cv2.remap(self.couches[..., k], x[i:i + l, None], y[i:i + l, None], cv2.INTER_LINEAR, borderMode=cv2.BORDER_REPLICATE)[:, 0]
                          for k in range(self.couches.shape[2])], -1)
            r.append(q)
        return np.concatenate(r).astype(float)
