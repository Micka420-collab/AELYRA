"""Le corps ne se traverse pas : bras contre le buste, la jupe, les cuisses et la tête ; une jambe contre l'autre.

Un geste enregistré sur quelqu'un d'autre pose ses mains dans les hanches de nos habitants et croise leurs pantalons. Chaque
membre est repris image par image : le coude et le poignet (ou le genou et la cheville) s'écartent juste de ce qu'il faut,
les os gardent leur longueur, puis l'écart est lissé dans le temps pour qu'aucune correction ne se voie.
"""
from __future__ import annotations

import numpy as np
from numba import njit
from scipy.ndimage import gaussian_filter1d

from .squelette import RANG, rots_entre, unitaire

# le long de l'avant-bras : part depuis le coude ; puis ce que la main emporte avec elle
BRAS_T = np.array([0.0, 0.2, 0.4, 0.6, 0.8, 1.0])
MAIN = (("hand", 3.0), ("index_01", 2.2), ("pinky_01", 2.2), ("middle_01", 2.4), ("middle_02", 1.8), ("middle_03", 1.5), ("index_03", 1.4), ("pinky_03", 1.4), ("thumb_02", 1.7), ("thumb_03", 1.5))


@njit(cache=True, fastmath=True)
def _fuseau(x, a, b, ra, rb):
    """Distance signée au fuseau a-b et direction de sortie."""
    u = b - a
    l = u[0] * u[0] + u[1] * u[1] + u[2] * u[2]
    t = ((x[0] - a[0]) * u[0] + (x[1] - a[1]) * u[1] + (x[2] - a[2]) * u[2]) / l if l > 1e-9 else 0.0
    t = min(max(t, 0.0), 1.0)
    d = x - a - t * u
    n = (d[0] * d[0] + d[1] * d[1] + d[2] * d[2]) ** 0.5 + 1e-9
    return n - ra - (rb - ra) * t, d / n


@njit(cache=True, fastmath=True)
def _buste(x, C, axes, dim):
    """Distance signée au buste habillé : des tranches en stade (largeur, devant, derrière) empilées le long du dos."""
    S = len(C)
    h = np.empty(S)
    for s in range(S):
        h[s] = (x[0] - C[s, 0]) * axes[s, 0, 2] + (x[1] - C[s, 1]) * axes[s, 1, 2] + (x[2] - C[s, 2]) * axes[s, 2, 2]
    if h[0] < 0.0 or h[S - 1] > 0.0:
        return 99.0, np.zeros(3)
    s = 0
    while s < S - 2 and h[s + 1] > 0.0:
        s += 1
    w = h[s] / max(h[s] - h[s + 1], 1e-6)
    w = min(max(w, 0.0), 1.0)
    c = C[s] * (1 - w) + C[s + 1] * w
    X, Y = axes[s, :, 0], axes[s, :, 1]
    q = dim[s] * (1 - w) + dim[s + 1] * w
    L, av, ar = q[0], q[1], q[2]
    d = x - c
    u, v = d[0] * X[0] + d[1] * X[1] + d[2] * X[2], d[0] * Y[0] + d[1] * Y[1] + d[2] * Y[2]
    r = 0.5 * (av + ar)
    v -= 0.5 * (ar - av)
    b = max(L - r, 0.0)
    du = u - min(max(u, -b), b)
    n = (du * du + v * v) ** 0.5
    if n < 1e-6:
        return -r, X * (1.0 if u >= 0 else -1.0)
    return n - min(r, L), (X * du + Y * v) / n


@njit(cache=True, fastmath=True)
def _nappe(x, q, n):
    """Distance signée à la jupe : plan du point de tissu le plus proche."""
    m, k = 1e9, -1
    for i in range(len(q)):
        d = (x[0] - q[i, 0]) ** 2 + (x[1] - q[i, 1]) ** 2 + (x[2] - q[i, 2]) ** 2
        if d < m:
            m, k = d, i
    if k < 0 or m > 400.0:
        return 99.0, np.zeros(3)
    return (x[0] - q[k, 0]) * n[k, 0] + (x[1] - q[k, 1]) * n[k, 1] + (x[2] - q[k, 2]) * n[k, 2], n[k].copy()


@njit(cache=True, fastmath=True)
def _tete(x, c, axes, dim):
    """Distance (approchée) à l'ellipsoïde de la tête."""
    d = x - c
    l = np.empty(3)
    for k in range(3):
        l[k] = (d[0] * axes[0, k] + d[1] * axes[1, k] + d[2] * axes[2, k]) / dim[k]
    n = (l[0] ** 2 + l[1] ** 2 + l[2] ** 2) ** 0.5 + 1e-9
    g = axes[:, 0] * (l[0] / dim[0]) + axes[:, 1] * (l[1] / dim[1]) + axes[:, 2] * (l[2] / dim[2])
    gn = (g[0] ** 2 + g[1] ** 2 + g[2] ** 2) ** 0.5 + 1e-9
    return (n - 1.0) * n / gn, g / gn


@njit(cache=True, fastmath=True)
def _longueur(a, b, l, wa, wb):
    d = b - a
    n = (d[0] * d[0] + d[1] * d[1] + d[2] * d[2]) ** 0.5 + 1e-9
    q = (n - l) / n / (wa + wb)
    a += wa * q * d
    b -= wb * q * d


@njit(cache=True, fastmath=True)
def _degage_bras(J0, J1, J2, off, roff, t, rt, C, axes, dim, q, nq, cA, cB, cr, tC, tA, tdim, tours):
    """J1, J2 (F, 2, 3) sont corrigés sur place ; `off` (F, 2, H, 3) les points de la main portés par le poignet."""
    for f in range(len(J0)):
        l1, l2 = np.empty(2), np.empty(2)
        for c in range(2):
            l1[c] = np.sqrt(((J1[f, c] - J0[f, c]) ** 2).sum())
            l2[c] = np.sqrt(((J2[f, c] - J1[f, c]) ** 2).sum())
        for it in range(tours):
            for c in range(2):
                bouge = False
                for s in range(len(t) + off.shape[2]):
                    if s < len(t):
                        w1, w2, rho = 1 - t[s], t[s], rt[s]
                        x = J1[f, c] * w1 + J2[f, c] * w2
                    else:
                        w1, w2, rho = 0.0, 1.0, roff[s - len(t)]
                        x = J2[f, c] + off[f, c, s - len(t)]
                    for o in range(3 + len(cr)):
                        if o == 0:
                            d, n = _buste(x, C[f], axes[f], dim)
                        elif o == 1:
                            d, n = _nappe(x, q[f], nq[f])
                            if d < -14.0:
                                continue
                        elif o == 2:
                            if s < len(t):
                                continue
                            d, n = _tete(x, tC[f], tA[f], tdim)
                        else:
                            d, n = _fuseau(x, cA[f, o - 3], cB[f, o - 3], cr[o - 3, 0], cr[o - 3, 1])
                        if d < rho:
                            k = (rho - d) / (w1 * w1 + w2 * w2)
                            J1[f, c] += w1 * k * n
                            J2[f, c] += w2 * k * n
                            x = x + (rho - d) * n
                            bouge = True
                if bouge:
                    _longueur(J1[f, c], J2[f, c], l2[c], 1.0, 0.15)
                    h = J0[f, c].copy()
                    _longueur(h, J1[f, c], l1[c], 0.0, 1.0)
                    _longueur(J1[f, c], J2[f, c], l2[c], 0.0, 1.0)


@njit(cache=True, fastmath=True)
def _proches(p1, q1, p2, q2):
    """Parts s, t des points les plus proches de deux segments."""
    d1, d2, r = q1 - p1, q2 - p2, p1 - p2
    a, e, f = (d1 * d1).sum(), (d2 * d2).sum(), (d2 * r).sum()
    c, b = (d1 * r).sum(), (d1 * d2).sum()
    den = a * e - b * b
    s = min(max((b * f - c * e) / den, 0.0), 1.0) if den > 1e-6 else 0.5
    t = (b * s + f) / max(e, 1e-9)
    if t < 0.0:
        t, s = 0.0, min(max(-c / max(a, 1e-9), 0.0), 1.0)
    elif t > 1.0:
        t, s = 1.0, min(max((b - c) / max(a, 1e-9), 0.0), 1.0)
    return s, t


@njit(cache=True, fastmath=True)
def _degage_jambes(J0, J1, J2, part, off, ray, permis, tours):
    """Deux jambes : segment m de `part` (M, 2, 2) = [cuisse / mollet / pied, part] par bout, décalages `off` (F, 2, M, 2, 3)."""
    M = len(part)
    P = np.empty((2, M, 2, 3))
    for f in range(len(J0)):
        l1, l2 = np.empty(2), np.empty(2)
        for c in range(2):
            l1[c] = np.sqrt(((J1[f, c] - J0[f, c]) ** 2).sum())
            l2[c] = np.sqrt(((J2[f, c] - J1[f, c]) ** 2).sum())
        for it in range(tours):
            touche = False
            for c in range(2):
                for m in range(M):
                    for e in range(2):
                        g, u = part[m, e, 0], part[m, e, 1]
                        a, b = (J0[f, c], J1[f, c]) if g == 0 else ((J1[f, c], J2[f, c]) if g == 1 else (J2[f, c], J2[f, c]))
                        P[c, m, e] = a * (1 - u) + b * u + off[f, c, m, e]
            for m in range(M):
                for k in range(M):
                    s, t = _proches(P[0, m, 0], P[0, m, 1], P[1, k, 0], P[1, k, 1])
                    d = P[0, m, 0] * (1 - s) + P[0, m, 1] * s - P[1, k, 0] * (1 - t) - P[1, k, 1] * t
                    n = np.sqrt((d * d).sum()) + 1e-9
                    e = ray[m, 0] * (1 - s) + ray[m, 1] * s + ray[k, 0] * (1 - t) + ray[k, 1] * t - permis[m, k] - n
                    if e <= 0.0:
                        continue
                    touche = True
                    d *= 0.25 * e / n
                    for c, mm, x, sg in ((0, m, s, 1.0), (1, k, t, -1.0)):
                        g = part[mm, 0, 0]
                        u = part[mm, 0, 1] * (1 - x) + part[mm, 1, 1] * x
                        if g == 0:
                            J1[f, c] += sg * d * max(u, 0.3)
                        elif g == 1:
                            J1[f, c] += sg * d * (1 - u)
                            J2[f, c] += sg * d * u
                        else:
                            J2[f, c] += sg * d
            if not touche:
                break
            for c in range(2):
                _longueur(J1[f, c], J2[f, c], l2[c], 1.0, 0.3)
                h = J0[f, c].copy()
                _longueur(h, J1[f, c], l1[c], 0.0, 1.0)
                _longueur(J1[f, c], J2[f, c], l2[c], 0.0, 1.0)


def _lisse(x, x0, boucle, s):
    return x0 + gaussian_filter1d(x - x0, s, axis=0, mode="wrap" if boucle else "nearest")


def _applique(R, bas, mid, J, J1, J2):
    """Écrit les os d'un membre : `J` (F, 3, 3) avant, J1 et J2 après."""
    R[:, bas] = rots_entre(J[:, 1] - J[:, 0], J1 - J[:, 0]) @ R[:, bas]
    R[:, mid] = rots_entre(J[:, 2] - J[:, 1], J2 - J1) @ R[:, mid]


class Contacts:
    """Volumes du corps habillé d'une carrure, lus dans `gabarits.json`."""

    def __init__(self, rep, gab):
        self.rep, self.p = rep, rep.p
        t = np.array(gab["tronc"])                              # [z, y, largeur, devant, derrière]
        self.dim = t[:, 2:5].copy()
        centre = np.column_stack([np.zeros(len(t)), t[:, 1], t[:, 0]])
        os = [RANG[n] for n in ("pelvis", "spine_01", "spine_02", "spine_03")]
        self.os = np.array([max((i for i in os if self.p[i][2] <= z + 0.1), key=lambda i: self.p[i][2], default=os[0]) for z in t[:, 0]])
        self.centre = centre - self.p[self.os]
        self.tete = np.array(gab["tete"])                       # centre depuis l'os, puis demi-axes
        self.r_bras = np.interp(BRAS_T, np.linspace(0, 1, len(gab["bras"])), gab["bras"])
        part, off, ray = [], [], []
        for k, o in enumerate(("thigh", "calf", "foot")):
            st = np.array(gab["pantalon"][o])
            for a, b in zip(st[:-1], st[1:]):
                part.append([[k, a[0]], [k, b[0]]])
                off.append([a[1:4], b[1:4]])
                ray.append([a[4], b[4]])
        self.part, self.off, self.ray = np.array(part, float), np.array(off), np.array(ray)
        self.permis = self._permis()

    def _segments(self, R, P):
        """Décalages portés par chaque jambe (F, 2, M, 2, 3)."""
        o = np.empty((len(R), 2, len(self.part), 2, 3))
        for c, (n, s) in enumerate((("l", 1.0), ("r", -1.0))):
            for m, (g, d) in enumerate(zip(self.part[:, 0, 0], self.off)):
                o[:, c, m] = np.einsum("fij,ej->fei", R[:, RANG[f"{('thigh', 'calf', 'foot')[int(g)]}_{n}"]], d * [s, 1, 1])
        return o

    def _permis(self):
        """Ce que deux jambes debout, au repos, se touchent déjà."""
        R = np.broadcast_to(np.eye(3), (1, len(self.p), 3, 3))
        o = self._segments(R, None)[0]
        p = self.p
        M = len(self.part)
        X = np.empty((2, M, 2, 3))
        for c, n in enumerate("lr"):
            j = [p[RANG[f"{k}_{n}"]] for k in ("thigh", "calf", "foot", "foot")]
            for m in range(M):
                for e in range(2):
                    g, u = int(self.part[m, e, 0]), self.part[m, e, 1]
                    X[c, m, e] = j[g] * (1 - u) + j[g + 1] * u + o[c, m, e]
        d = np.zeros((M, M))
        for m in range(M):
            for k in range(M):
                s, t = _proches(X[0, m, 0], X[0, m, 1], X[1, k, 0], X[1, k, 1])
                n = np.linalg.norm(X[0, m, 0] * (1 - s) + X[0, m, 1] * s - X[1, k, 0] * (1 - t) - X[1, k, 1] * t)
                d[m, k] = max(0.0, self.ray[m, 0] * (1 - s) + self.ray[m, 1] * s + self.ray[k, 0] * (1 - t) + self.ray[k, 1] * t - n)
        return np.maximum(d, d.T)

    def jambes(self, R, bassin, boucle, tours=40):
        """Écarte deux jambes qui se traversent. Renvoie R ; le bassin ne bouge pas."""
        R = R.copy()
        P = self.rep.place(R, bassin)
        J = np.stack([np.stack([P[:, RANG[f"{k}_{c}"]] for k in ("thigh", "calf", "foot")], 1) for c in "lr"], 1)       # (F, 2, 3, 3)
        off = self._segments(R, P)
        a, b = J[:, :, 1].copy(), J[:, :, 2].copy()
        for s in (2.5, 1.5, 0.8):
            _degage_jambes(J[:, :, 0].copy(), a, b, self.part, off, self.ray, self.permis, tours)
            a, b = (np.ascontiguousarray(_lisse(x, y, boucle, s)) for x, y in ((a, J[:, :, 1]), (b, J[:, :, 2])))
            a, b = self._os(J, a, b)
        if max(np.abs(a - J[:, :, 1]).max(), np.abs(b - J[:, :, 2]).max()) > 0.05:
            for c, n in enumerate("lr"):
                _applique(R, RANG[f"thigh_{n}"], RANG[f"calf_{n}"], J[:, c], a[:, c], b[:, c])
        return R

    @staticmethod
    def _os(J, a, b):
        """Rend aux os leur longueur après un lissage."""
        l1, l2 = (np.linalg.norm(J[:, :, k + 1] - J[:, :, k], axis=-1, keepdims=True) for k in (0, 1))
        a = J[:, :, 0] + unitaire(a - J[:, :, 0]) * l1
        return np.ascontiguousarray(a), np.ascontiguousarray(a + unitaire(b - a) * l2)

    def bras(self, R, bassin, boucle, nappe=None, jambes=None, tours=25, jeu=0.5):
        """Sort les avant-bras et les mains du buste, de la jupe, des cuisses et de la tête."""
        R = R.copy()
        P = self.rep.place(R, bassin)
        J = np.stack([np.stack([P[:, RANG[f"{k}_{c}"]] for k in ("upperarm", "lowerarm", "hand")], 1) for c in "lr"], 1)
        off = np.stack([np.stack([P[:, RANG[f"{n}_{c}"]] - P[:, RANG[f"hand_{c}"]] for n, _ in MAIN], 1) for c in "lr"], 1)
        C = np.stack([P[:, i] + R[:, i] @ d for i, d in zip(self.os, self.centre)], 1)
        axes = np.ascontiguousarray(R[:, self.os])
        q, n = nappe if nappe is not None else (np.zeros((len(R), 0, 3)), np.zeros((len(R), 0, 3)))
        A, B, r = jambes if jambes is not None else (np.zeros((len(R), 0, 3)), np.zeros((len(R), 0, 3)), np.zeros((0, 2)))
        h = RANG["head"]
        tC = P[:, h] + R[:, h] @ self.tete[:3]
        a, b = J[:, :, 1].copy(), J[:, :, 2].copy()
        for s in (3.0, 1.6, 0.8):
            _degage_bras(J[:, :, 0].copy(), a, b, off, np.array([x for _, x in MAIN]) + jeu, BRAS_T, self.r_bras + jeu, C, axes, self.dim, q, n, A, B, r,
                         tC, np.ascontiguousarray(R[:, h]), self.tete[3:], tours)
            a, b = (_lisse(x, y, boucle, s) for x, y in ((a, J[:, :, 1]), (b, J[:, :, 2])))
            a, b = self._os(J, a, b)
        for c, n in enumerate("lr"):
            _applique(R, RANG[f"upperarm_{n}"], RANG[f"lowerarm_{n}"], J[:, c], a[:, c], b[:, c])
        return R
