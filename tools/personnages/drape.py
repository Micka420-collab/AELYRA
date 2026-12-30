"""Pan d'étoffe qui tombe : dynamique par positions (XPBD) sur une grille, collisions par champ de distance.

Le moteur de tissu de Blender divergeait dès que le tabard frôlait la jupe. Ce petit solveur est stable,
reproductible au bit près, et drape un pan de 3 500 points en environ une seconde.
"""
from __future__ import annotations

import numpy as np
from numba import njit
from scipy.spatial import cKDTree

from .maillage import normales_sommets


class Champ:
    """Distance signée aux obstacles (positive dehors), rangée sur une grille régulière."""

    def __init__(self, bas, haut, pas=1.0):
        self.bas, self.pas = np.asarray(bas, float), float(pas)
        self.n = np.ceil((np.asarray(haut, float) - self.bas) / pas).astype(int) + 1
        axes = [self.bas[k] + np.arange(self.n[k]) * pas for k in range(3)]
        self.points = np.stack(np.meshgrid(*axes, indexing="ij"), -1).reshape(-1, 3)
        self.d = np.full(len(self.points), 1e3)

    def ajoute_maillage(self, v, t, voisins=6, mince=False):
        """Solide fermé orienté vers l'extérieur, ou tôle mince : sans intérieur, seule la distance compte."""
        t = np.asarray(t)
        if t.shape[1] == 4:
            t = np.concatenate([t[:, [0, 1, 2]], t[:, [0, 2, 3]]])
        util = np.unique(t)
        if mince:
            self.d = np.minimum(self.d, cKDTree(v[util]).query(self.points)[0])
            return self
        n = normales_sommets(v, t)[util]
        p = v[util]
        dist, i = cKDTree(p).query(self.points, k=voisins)
        plan = ((self.points[:, None] - p[i]) * n[i]).sum(-1)
        w = 1.0 / (dist + 0.05) ** 2
        moyen = (plan * w).sum(1) / w.sum(1)
        self.d = np.minimum(self.d, np.where(moyen >= 0, dist[:, 0], -dist[:, 0]))
        return self

    def ajoute_colonne(self, rayon, z0, z1):
        """Solide de révolution déformé : `rayon(phi, z)` -> (rayon, centre x, centre y), plein à l'intérieur."""
        q = self.points
        ok = (q[:, 2] >= z0) & (q[:, 2] <= z1)
        s = q[ok]
        r, cx, cy = rayon(s)
        self.d[ok] = np.minimum(self.d[ok], np.hypot(s[:, 0] - cx, s[:, 1] - cy) - r)
        return self

    def grille(self):
        return self.d.reshape(self.n)


@njit(cache=True)
def _lit(d, bas, pas, x, y, z):
    a, b, c = (x - bas[0]) / pas, (y - bas[1]) / pas, (z - bas[2]) / pas
    n0, n1, n2 = d.shape
    if a < 0 or b < 0 or c < 0 or a >= n0 - 1 or b >= n1 - 1 or c >= n2 - 1:
        return 1e3
    i, j, k = int(a), int(b), int(c)
    a, b, c = a - i, b - j, c - k
    r = 0.0
    for q in range(8):
        qi, qj, qk = q & 1, (q >> 1) & 1, (q >> 2) & 1
        r += (a if qi else 1 - a) * (b if qj else 1 - b) * (c if qk else 1 - c) * d[i + qi, j + qj, k + qk]
    return r


@njit(cache=True)
def _drape(x, w, paires, repos, souplesse, champ, bas, pas, epaisseur, images, sous_pas, gravite, amorti, frottement, vent, phase):
    n, m = x.shape[0], paires.shape[0]
    dt = 1.0 / 60.0 / sous_pas
    v = np.zeros_like(x)
    prec = x.copy()
    for im in range(images):
        souffle = 0.55 + 0.45 * np.sin(im * 0.21)
        for _ in range(sous_pas):
            for i in range(n):
                for k in range(3):
                    prec[i, k] = x[i, k]
                if w[i] > 0:
                    v[i, 2] -= gravite * dt
                    b = souffle * (0.6 + 0.4 * np.sin(0.23 * x[i, 0] + 0.17 * x[i, 2] + im * 0.13 + phase))
                    for k in range(3):
                        v[i, k] = (v[i, k] + vent[k] * b * dt) * amorti
                        x[i, k] += v[i, k] * dt
            for c in range(m):
                i, j = paires[c, 0], paires[c, 1]
                s = w[i] + w[j]
                if s == 0:
                    continue
                dx, dy, dz = x[i, 0] - x[j, 0], x[i, 1] - x[j, 1], x[i, 2] - x[j, 2]
                l = (dx * dx + dy * dy + dz * dz) ** 0.5 + 1e-9
                k = (l - repos[c]) / (s + souplesse[c] / (dt * dt)) / l
                x[i, 0] -= w[i] * k * dx; x[i, 1] -= w[i] * k * dy; x[i, 2] -= w[i] * k * dz
                x[j, 0] += w[j] * k * dx; x[j, 1] += w[j] * k * dy; x[j, 2] += w[j] * k * dz
            for i in range(n):
                if w[i] == 0:
                    continue
                e = _lit(champ, bas, pas, x[i, 0], x[i, 1], x[i, 2])
                if e < epaisseur:
                    h = 0.5 * pas
                    gx = _lit(champ, bas, pas, x[i, 0] + h, x[i, 1], x[i, 2]) - _lit(champ, bas, pas, x[i, 0] - h, x[i, 1], x[i, 2])
                    gy = _lit(champ, bas, pas, x[i, 0], x[i, 1] + h, x[i, 2]) - _lit(champ, bas, pas, x[i, 0], x[i, 1] - h, x[i, 2])
                    gz = _lit(champ, bas, pas, x[i, 0], x[i, 1], x[i, 2] + h) - _lit(champ, bas, pas, x[i, 0], x[i, 1], x[i, 2] - h)
                    l = (gx * gx + gy * gy + gz * gz) ** 0.5 + 1e-9
                    p = min(epaisseur - e, 0.35)
                    x[i, 0] += p * gx / l; x[i, 1] += p * gy / l; x[i, 2] += p * gz / l
                    for k in range(3):
                        x[i, k] += (prec[i, k] - x[i, k]) * frottement
                for k in range(3):
                    v[i, k] = (x[i, k] - prec[i, k]) / dt
    return x


def drape(p, epingles, champ: Champ, long_u, long_v, epaisseur=0.45, images=150, sous_pas=14, pliage=2e-6, cisaille=4e-7,
          vent=(0.0, 0.0, 0.0), amorti=0.9985, frottement=0.02, phase=0.0) -> np.ndarray:
    """`p` : grille (nu, nv, 3) de départ. `long_u`, `long_v` : pas au repos de l'étoffe, en centimètres."""
    nu, nv = p.shape[:2]
    k = np.arange(nu * nv).reshape(nu, nv)
    diag = float(np.hypot(long_u, long_v))
    fam = [(k[:-1, :], k[1:, :], long_u, 0.0), (k[:, :-1], k[:, 1:], long_v, 0.0),
           (k[:-1, :-1], k[1:, 1:], diag, cisaille), (k[1:, :-1], k[:-1, 1:], diag, cisaille),
           (k[:-2, :], k[2:, :], 2 * long_u, pliage), (k[:, :-2], k[:, 2:], 2 * long_v, pliage),
           (k[:-4, :], k[4:, :], 4 * long_u, pliage * 3), (k[:, :-4], k[:, 4:], 4 * long_v, pliage * 3)]
    pa = np.concatenate([np.column_stack([a.ravel(), b.ravel()]) for a, b, _, _ in fam])
    re = np.concatenate([np.full(a.size, l) for a, _, l, _ in fam])
    so = np.concatenate([np.full(a.size, s) for a, _, _, s in fam])
    ordre = np.random.default_rng(5).permutation(len(pa))   # sans ordre de balayage, pas de dérive latérale
    x = _drape(p.reshape(-1, 3).astype(float).copy(), np.where(np.asarray(epingles).ravel(), 0.0, 1.0), pa[ordre].astype(np.int64), re[ordre], so[ordre],
               champ.grille(), champ.bas, champ.pas, epaisseur, images, sous_pas, 981.0, amorti, frottement, np.asarray(vent, float), phase)
    if not np.isfinite(x).all() or np.abs(x - p.reshape(-1, 3)).max() > 80:
        raise RuntimeError("le drapé a divergé")
    return x.reshape(nu, nv, 3)
