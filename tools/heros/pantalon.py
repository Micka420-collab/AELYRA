"""Le pantalon : deux jambes cousues à l'entrejambe et au milieu, froncées sous la ceinture, bouffantes sur la botte."""
from __future__ import annotations

import dataclasses

import numpy as np
from scipy.ndimage import gaussian_filter, gaussian_filter1d, map_coordinates
from scipy.spatial import ConvexHull

from .couture import TOILE, Vetement
from .patrons import Jambe, Partie, aplatit, coud, maille
from .visage import lisse

HAUT = 101.5
BOTTE = 38.0
# aisance selon la hauteur : tour, longueur
AISANCE = ((34, 1.42, 1.30), (42, 1.40, 1.26), (50, 1.30, 1.10), (62, 1.20, 1.03), (80, 1.10, 1.02), (102, 1.03, 1.0))


class _Cote:
    """Une jambe de pantalon : rayons du corps autour de l'axe de la jambe, tendus d'une fesse à l'autre en haut."""

    def __init__(self, corps, cote, bas, haut):
        J = self.J = Jambe(corps, cote)
        s = self.s = J.s
        z = self.z = np.arange(bas - 2, haut + 2, 1.0)
        a = self.a = np.radians(np.arange(-96, 277, 1.5))
        axe = J.axe(z)
        p = np.array([J.pose(a, np.full(len(a), v), maxi=26) for v in z])
        r = np.linalg.norm((p - axe[:, None])[:, :, :2], axis=2)
        k = np.argmin(np.abs(a + .5 * np.pi))
        propre = (p[:, k, 0] * s > .25) & (z < corps.sq["thigh_l"][2])
        f = self.fourche = float(z[propre].max())
        d = np.column_stack([s * np.sin(a), -np.cos(a)])
        for i in np.flatnonzero(z > f):
            q = p[i, p[i, :, 0] * s > -.2, :2]
            H = np.concatenate([q, q * [-1, 1]])
            H = H[ConvexHull(H).vertices]
            rh = _rayon_polygone(axe[i, :2], d, H)
            w = float(lisse(z[i], f + 1.5, f + 9))
            r[i] = r[i] * (1 - w) + rh * w
        self.r3 = gaussian_filter(r, (1.0, .8), mode="nearest")
        av, ar = np.full(len(z), -np.pi / 2), np.full(len(z), 1.5 * np.pi)
        x = axe[:, None, 0] * s + self.r3 * np.sin(a)
        m0 = np.argmin(np.abs(a - .35))
        m1 = np.argmin(np.abs(a - 2.8))
        for i in np.flatnonzero(z > f + .5):
            j = m0 - np.argmax(x[i, m0::-1] <= 0)
            av[i] = a[j] + (a[j + 1] - a[j]) * (0 - x[i, j]) / (x[i, j + 1] - x[i, j])
            j = m1 + np.argmax(x[i, m1:] <= 0)
            ar[i] = a[j] - (a[j] - a[j - 1]) * (0 - x[i, j]) / (x[i, j - 1] - x[i, j])
        m = z > f
        av[m] = np.maximum.accumulate(av[m])
        ar[m] = np.minimum.accumulate(ar[m])
        self.av, self.ar = gaussian_filter1d(av, 1.2, mode="nearest"), gaussian_filter1d(ar, 1.2, mode="nearest")
        u = np.linspace(0, 1, 97)
        tour = np.array([np.linalg.norm(np.diff(self.pose(self.av[i] + u * (self.ar[i] - self.av[i]), np.full(97, z[i])), axis=0), axis=1).sum() for i in range(len(z))])
        self.r = gaussian_filter1d(tour / (self.ar - self.av), 2, mode="nearest")

    def pose(self, a, z, jeu=0.0):
        r = map_coordinates(self.r3, [(np.asarray(z) - self.z[0]), (np.asarray(a) - self.a[0]) / (self.a[1] - self.a[0])], order=1, mode="nearest") + jeu
        return self.J.axe(z) + np.column_stack([self.s * np.sin(a) * r, -np.cos(a) * r, np.zeros(len(r))])

    def _i(self, z, x):
        return np.interp(z, self.z, x)

    def plan(self, a, z):
        return np.column_stack([(a - .5 * np.pi) * self._i(z, self.r), z])

    def leve(self, P):
        return P[:, 0] / self._i(P[:, 1], self.r) + .5 * np.pi, P[:, 1]


def _rayon_polygone(o, d, H):
    """Distance de `o` au bord d'un polygone convexe, dans chaque direction."""
    A, B = H - o, np.roll(H, -1, axis=0) - o
    e = B - A
    den = d[:, None, 0] * e[None, :, 1] - d[:, None, 1] * e[None, :, 0]
    with np.errstate(divide="ignore", invalid="ignore"):
        t = (A[None, :, 0] * e[None, :, 1] - A[None, :, 1] * e[None, :, 0]) / den
        u = (A[None, :, 0] * d[:, None, 1] - A[None, :, 1] * d[:, None, 0]) / den
    t[~((t > 0) & (u >= -1e-9) & (u <= 1 + 1e-9))] = np.inf
    return t.min(1)


def taille(corps, h=1.6, haut=HAUT, bas=BOTTE - .6, jeu=.9):
    parties, coutures = [], []
    for k, c in enumerate("lr"):
        K = _Cote(corps, c, bas, haut)
        zf = K.fourche
        nj, nm = int(round((zf - bas) / h)) + 1, int(round((haut - zf) / h)) + 1
        zb = np.r_[np.linspace(bas, zf, nj), np.linspace(zf, haut, nm)[1:]]
        g, d = K.plan(K._i(zb, K.av), zb), K.plan(K._i(zb, K.ar), zb)
        nh = int(round((d[-1, 0] - g[-1, 0]) / h)) + 1
        nb = int(round(1.2 * (d[0, 0] - g[0, 0]) / h)) + 1
        hh = np.column_stack([np.linspace(g[-1, 0], d[-1, 0], nh), np.full(nh, haut)])
        bb = np.column_stack([np.linspace(g[0, 0], d[0, 0], nb), np.full(nb, bas)])
        cont = np.vstack([bb, d[1:], hh[::-1][1:], g[::-1][1:-1]])
        P, F = maille(cont, h, phase=(.37 * k, .41 * k))
        nz = len(zb)
        i_b = np.arange(nb)
        i_d = np.r_[nb - 1, nb + np.arange(nz - 1)]
        i_h = np.r_[i_d[-1], i_d[-1] + 1 + np.arange(nh - 1)][::-1]
        i_g = np.r_[0, (i_h[0] + 1 + np.arange(nz - 2))[::-1], i_h[0]]
        a, z = K.leve(P)
        X = K.pose(a, z, jeu)
        milieu = np.r_[i_g[nj - 1:], i_d[nj - 1:]]
        X[milieu, 0] = 0
        cen = K.J.axe(z)
        nf = np.cross(X[F[:, 1]] - X[F[:, 0]], X[F[:, 2]] - X[F[:, 0]])
        if ((X[F].mean(1) - cen[F].mean(1)) * nf).sum(1).mean() < 0:
            F = F[:, ::-1]
        q = np.array(AISANCE)
        zz = P[F].mean(1)[:, 1]
        e = np.zeros((len(F), 3))
        e[:, 2] = 1
        st = np.column_stack([P[:, 0] * K.s, haut - P[:, 1]])
        parties.append(Partie("jambe_" + c, X, F, st, aplatit(X, F, e, np.interp(zz, q[:, 0], q[:, 2]), np.interp(zz, q[:, 0], q[:, 1])),
                              {"av": i_g, "ar": i_d, "haut": i_h, "bas": i_b, "jambe_av": i_g[:nj], "jambe_ar": i_d[:nj], "milieu_av": i_g[nj - 1:], "milieu_ar": i_d[nj - 1:]}))
        coutures.append(((k, "jambe_av"), (k, "jambe_ar")))
    coutures += [((0, "milieu_av"), (1, "milieu_av")), ((0, "milieu_ar"), (1, "milieu_ar"))]
    A = coud(parties, coutures)
    A.liens = {(p.nom, k): A.rang[i][np.asarray(x)] for i, p in enumerate(parties) for k, x in p.liens.items()}
    return A


def tombe(A, obstacle, secondes=(1.1, .7), etoffe=TOILE):
    """Simule le pantalon : tenu à la taille et dans la tige de la botte."""
    v = Vetement(A.x, A.f, None, etoffe=etoffe, coins=A.coins)
    v.partie, v.st = A.partie, A.st
    for c in "lr":
        for bord, e in (("haut", .35), ("bas", .30)):
            i = np.unique(A.liens["jambe_" + c, bord])
            p = v.x[i].copy()
            d, g = obstacle.lit(p)
            v.attache(i, p - g * (d - e)[:, None], 1e-8)
    v.simule(obstacle, secondes[0])
    f = v.affine()
    q = v.st
    mab, mbc, mca = .5 * (q[:, 0] + q[:, 1]), .5 * (q[:, 1] + q[:, 2]), .5 * (q[:, 2] + q[:, 0])
    f.st = np.concatenate([np.stack(z, 1) for z in ((q[:, 0], mab, mca), (mab, q[:, 1], mbc), (mca, mbc, q[:, 2]), (mab, mbc, mca))])
    f.partie = np.tile(v.partie, 4)
    f.etoffe = dataclasses.replace(etoffe, soi=.6, pli=etoffe.pli * .5)
    f.attaches = v.attaches
    f.simule(obstacle, secondes[1])
    return f


__all__ = ["taille", "tombe", "HAUT", "BOTTE"]
