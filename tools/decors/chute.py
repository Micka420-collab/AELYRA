"""Ce qui tombe se pose sur ce qui est déjà là : feuilles, coquilles, éclats. Rien ne flotte, rien ne s'enfonce."""
from __future__ import annotations

from dataclasses import replace

import numpy as np

from .formes import Maille, rotation, unit


def semis(m: Maille, pas: float) -> np.ndarray:
    """Points serrés sur la surface d'un maillage, à `pas` les uns des autres."""
    f = m.v[m.t]
    c = np.linalg.norm(f - np.roll(f, 1, 1), axis=2).max(1)
    n = np.maximum(2, np.ceil(c / pas).astype(int) + 1)
    r = [m.v]
    for k in np.unique(n):                                                                            # un même découpage pour tous les triangles d'une même taille
        a, b = (x.ravel() for x in np.meshgrid(np.linspace(0, 1, k), np.linspace(0, 1, k)))
        a, b = a[a + b <= 1 + 1e-9], b[a + b <= 1 + 1e-9]
        g = f[n == k]
        r.append((g[:, None, 0] * (1 - a - b)[None, :, None] + g[:, None, 1] * a[None, :, None] + g[:, None, 2] * b[None, :, None]).reshape(-1, 3))
    return np.concatenate(r)


class Sol:
    """Le relief de ce qui est déjà posé, vu de dessus : un carré de `cote` mètres autour de l'origine."""

    def __init__(self, cote: float, pas: float = 0.0015):
        self.cote, self.pas = cote, pas
        self.h = np.zeros((int(np.ceil(cote / pas)) + 1,) * 2)

    def _case(self, p):
        i = np.clip(np.round((p[:, :2] + self.cote / 2) / self.pas).astype(int), 0, len(self.h) - 1)
        return i[:, 0], i[:, 1]

    def garde(self, m: Maille) -> Maille:
        p = semis(m, self.pas)
        np.maximum.at(self.h, self._case(p), p[:, 2])
        return m

    def pose(self, A, m: Maille, x: float, y: float, essais=24, penche=25.0, colle=0.0, mur=None) -> Maille:
        """Laisse tomber `m` en (x, y) : on garde, parmi quelques bascules, celle où il descend le plus bas.

        `colle` : part de la feuille mouillée qui épouse ce qu'il y a dessous. `mur` : ordonnée qu'on ne franchit pas, ou
        fonction qui rend, pour des points, de combien les écarter de l'obstacle."""
        ecarte = mur if callable(mur) or mur is None else lambda q: np.array([0.0, -max(0.0, q[:, 1].max() - mur)])
        c = np.array([x, y, 0.0])
        p = semis(m, 2 * self.pas)
        mieux = None
        for k in range(essais):
            R = rotation((1, 0, 0), A.u(-penche, penche)) @ rotation((0, 1, 0), A.u(-penche, penche)) if k else np.eye(3)
            q = p @ R.T + c
            d = np.zeros(2) if ecarte is None else ecarte(q)
            q[:, :2] += d
            z = float((self.h[self._case(q)] - q[:, 2]).max())
            if mieux is None or q[:, 2].mean() + z < mieux[0]:
                mieux = (q[:, 2].mean() + z, R, np.array([*d, z]))
        _, R, d = mieux
        v = m.v @ R.T + c + d
        if colle > 0:
            bas = self.h[self._case(v)] + 0.0004
            v[:, 2] = np.maximum(bas, v[:, 2] + colle * (bas - v[:, 2]))
        r = replace(m, v=v, n=m.n @ R.T)
        if colle > 0.3:                                                                               # le pli s'est aplati : on relit les normales sur la forme
            g = np.cross(v[m.t[:, 1]] - v[m.t[:, 0]], v[m.t[:, 2]] - v[m.t[:, 0]])
            n = np.zeros_like(v)
            for k in range(3):
                np.add.at(n, m.t[:, k], g)
            r = replace(r, n=unit(np.where((n * r.n).sum(1, keepdims=True) < 0, -n, n) + 1e-12))
        return self.garde(r)
