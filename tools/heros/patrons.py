"""Patrons ajustés : le torse, les manches et les jambes, relevés sur le corps par des rayons.

Chaque partie a ses deux coordonnées en centimètres, `s` autour et `t` le long : elles servent au maillage, à la
trame de l'étoffe et aux coutures. Les bords cousus ensemble ont les mêmes points.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from .couture import echantillonne, maille


def _unit(x):
    return x / np.maximum(np.linalg.norm(x, axis=-1, keepdims=True), 1e-12)


def triangles(f):
    f = np.asarray(f)
    return f if f.shape[1] == 3 else np.concatenate([f[:, [0, 1, 2]], f[f[:, 3] >= 0][:, [0, 2, 3]]])


def coupe(v, f, o, n, pres=None, rayon=30.0):
    """Intersection d'un maillage et d'un plan : la plus longue boucle qui passe près de `pres`, dans l'ordre.

    Une ligne ouverte est refusée : fermée par une corde, elle couperait l'étoffe à travers le corps.
    """
    t = triangles(f)
    d = (v - o) @ n
    s = d[t] > 0
    m = s.any(1) & ~s.all(1)
    suite, pos = {}, {}
    for a, b, c in t[m]:
        pts = []
        for i, j in ((a, b), (b, c), (c, a)):
            if (d[i] > 0) != (d[j] > 0):
                k = (min(i, j), max(i, j))
                u = d[i] / (d[i] - d[j])
                pos[k] = v[i] + (v[j] - v[i]) * u
                pts.append(k)
        if len(pts) == 2:
            suite.setdefault(pts[0], []).append(pts[1])
            suite.setdefault(pts[1], []).append(pts[0])
    lignes, vus = [], set()
    for k in suite:
        if k in vus:
            continue
        l, c = [k], k
        vus.add(k)
        while True:
            s_ = [q for q in suite[c] if q not in vus]
            if not s_:
                break
            c = s_[0]
            vus.add(c)
            l.append(c)
        if len(l) < 3 or l[0] not in suite[l[-1]]:
            continue
        p = np.array([pos[q] for q in l])
        if pres is None or np.linalg.norm(p - pres, axis=1).max() < rayon:
            lignes.append(p)
    if not lignes:
        raise ValueError("aucune boucle fermée dans ce plan")
    return max(lignes, key=lambda l: np.linalg.norm(np.diff(l, axis=0), axis=1).sum())


def se_coupe(p):
    """Nombre de croisements d'un contour fermé avec lui-même."""
    a, b = p, np.roll(p, -1, axis=0)
    def aire(u, v, w):
        return (v[..., 0] - u[..., 0]) * (w[..., 1] - u[..., 1]) - (v[..., 1] - u[..., 1]) * (w[..., 0] - u[..., 0])
    A, B, C, D = a[:, None], b[:, None], a[None], b[None]
    x = (aire(A, B, C) * aire(A, B, D) < 0) & (aire(C, D, A) * aire(C, D, B) < 0)
    return int(x.sum() // 2)


def aplatit(x, f, e1, k1, k2):
    """Chaque triangle posé à plat, étiré de k1 le long de e1 et de k2 en travers : l'aisance du vêtement."""
    a, b, c = x[f[:, 0]], x[f[:, 1]], x[f[:, 2]]
    n = _unit(np.cross(b - a, c - a))
    u = _unit(e1 - (e1 * n).sum(1, keepdims=True) * n)
    w = np.cross(n, u)
    r = np.zeros((len(f), 3, 2))
    for k, p in enumerate((a, b, c)):
        d = p - a
        r[:, k, 0], r[:, k, 1] = (d * u).sum(1) * k1, (d * w).sum(1) * k2
    return r


@dataclass
class Partie:
    nom: str
    x: np.ndarray
    f: np.ndarray
    st: np.ndarray  # coordonnées d'étoffe, cm
    coins: np.ndarray  # longueurs au repos
    liens: dict = field(default_factory=dict)  # bord -> indices dans l'ordre


@dataclass
class Assemble:
    x: np.ndarray
    f: np.ndarray
    coins: np.ndarray
    st: np.ndarray  # par coin de triangle
    partie: np.ndarray  # par triangle
    noms: list
    rang: list  # pour chaque partie : indices globaux de ses sommets


def coud(parties, coutures):
    """Réunit les parties. `coutures` : ((i, bord), (j, bord)) à points confondus."""
    deb = np.r_[0, np.cumsum([len(p.x) for p in parties])]
    pere = np.arange(deb[-1])

    def racine(a):
        while pere[a] != a:
            pere[a] = pere[pere[a]]
            a = pere[a]
        return a

    for (i, a), (j, b) in coutures:
        ia = parties[i].liens[a] if isinstance(a, str) else a
        ib = parties[j].liens[b] if isinstance(b, str) else b
        if len(ia) != len(ib):
            raise ValueError(f"couture {parties[i].nom}/{parties[j].nom} : {len(ia)} et {len(ib)} points")
        for p, q in zip(ia, ib):
            r, s = racine(deb[i] + p), racine(deb[j] + q)
            if r != s:
                pere[max(r, s)] = min(r, s)
    rac = np.array([racine(k) for k in range(deb[-1])])
    u, inv = np.unique(rac, return_inverse=True)
    X = np.concatenate([p.x for p in parties])
    x = np.zeros((len(u), 3))
    np.add.at(x, inv, X)
    x /= np.bincount(inv)[:, None]
    f = np.concatenate([inv[p.f + d] for p, d in zip(parties, deb)])
    st = np.concatenate([p.st[p.f] for p in parties])
    return Assemble(x, f, np.concatenate([p.coins for p in parties]), st, np.repeat(np.arange(len(parties)), [len(p.f) for p in parties]), [p.nom for p in parties],
                    [inv[d:d + len(p.x)] for p, d in zip(parties, deb)])


# ---- le torse --------------------------------------------------------------------------------------------------
class Torse:
    """Le tronc vu de l'intérieur : des rayons horizontaux jusqu'à la poitrine, puis en éventail jusqu'au cou."""

    R = 15.0  # un tour complet vaut 2 pi R cm de patron

    def __init__(self, corps, z0=104.0, zc=129.0):
        from personnages.rayons import Tireur

        self.v, self.t = corps.v, triangles(corps.f)
        self.sq, self.z0, self.zc = corps.sq, z0, zc
        self.tireur = Tireur(self.v, self.t)
        z = np.arange(z0 - 12, zc + 4, 2.0)
        o = np.column_stack([np.zeros(len(z)), np.full(len(z), 1.0), z])
        av = self.tireur.tire(o, np.broadcast_to([0, -1.0, 0], o.shape))[2]
        ar = self.tireur.tire(o, np.broadcast_to([0, 1.0, 0], o.shape))[2]
        from scipy.ndimage import gaussian_filter1d

        self._z, self._y = z, gaussian_filter1d(1.0 + .5 * (ar - av), 2, mode="nearest")
        self.T1 = zc - z0
        # au-dessus de la poitrine : des centimètres d'étoffe le long du corps, non des angles
        g = np.linspace(0, 1.45, 59)
        a = np.radians([-40, -25, -10, 0, 10, 25, 40, 140, 155, 170, 180, 190, 205, 220])
        y = self.yc(zc)
        p = []
        for e in g:
            d = np.column_stack([np.cos(e) * np.sin(a), -np.cos(e) * np.cos(a), np.full(len(a), np.sin(e))])
            o = np.broadcast_to([0, y, zc], d.shape)
            p.append(o + d * self.tireur.tire(o, d)[2][:, None])
        v = np.median(np.linalg.norm(np.diff(np.array(p), axis=0), axis=2), axis=1)
        self._e = np.r_[0, np.cumsum(gaussian_filter1d(np.clip(v, .2, 1.2), 3, mode="nearest"))], g

    def yc(self, z):
        return np.interp(z, self._z, self._y)

    def rayons(self, a, t):
        a, t = np.broadcast_arrays(np.asarray(a, float), np.asarray(t, float))
        e = np.interp(t - self.T1, *self._e)
        z = self.z0 + np.minimum(t, self.T1)
        o = np.column_stack([np.zeros(len(a)), self.yc(z), z])
        d = np.column_stack([np.cos(e) * np.sin(a), -np.cos(e) * np.cos(a), np.sin(e)])
        return o, d

    def pose(self, a, t, jeu=0.0):
        o, d = self.rayons(a, t)
        tr, _, r = self.tireur.tire(o, d)
        if (tr < 0).any():
            raise ValueError("un rayon du torse ne touche pas le corps")
        return o + d * (r + jeu)[:, None]

    def monte(self, e):
        return np.interp(e, self._e[1], self._e[0])

    def large(self, t):
        """Largeur du patron selon la hauteur : il se resserre vers le cou comme le corps."""
        if not hasattr(self, "_w"):
            from scipy.ndimage import gaussian_filter1d

            q = np.arange(0, self.T1 + self._e[0][-1], 1.0)
            a = np.linspace(0, 2 * np.pi, 73)
            w = []
            for x in q:
                p = self.pose(a, np.full(len(a), x))
                w.append(np.linalg.norm(np.diff(p, axis=0), axis=1).sum() / (2 * np.pi * self.R))
            w = np.minimum.accumulate(np.clip(w, .2, 1.05)[::1])
            self._w = q, gaussian_filter1d(w, 3, mode="nearest")
        return np.interp(t, *self._w)

    def plan(self, a, t, a0):
        """Angle et hauteur vers le patron à plat, en centimètres, centré sur l'angle a0."""
        return np.column_stack([(a - a0) * self.R * self.large(t), t])

    def leve(self, P, a0):
        return a0 + P[:, 0] / (self.R * self.large(P[:, 1])), P[:, 1]

    def lit(self, p):
        """Coordonnées (angle, t) d'un point de la surface."""
        y = self.yc(np.minimum(p[:, 2], self.zc))
        a = np.arctan2(p[:, 0], -(p[:, 1] - y))
        bas = p[:, 2] - self.z0
        q = p - np.array([0, self.yc(self.zc), self.zc])
        e = np.arctan2(q[:, 2], np.hypot(q[:, 0], q[:, 1]))
        return a, np.where(p[:, 2] < self.zc, bas, self.T1 + self.monte(e))


class Bras:
    """Le bras vu de son axe, courbé au coude : des rayons autour, du creux de l'épaule au poignet."""

    R = 6.2

    def __init__(self, corps, cote):
        from personnages.rayons import Tireur

        sq = corps.sq
        self.tireur = Tireur(corps.v, triangles(corps.f))
        a, b, c = (sq[f"{n}_{cote}"] for n in ("upperarm", "lowerarm", "hand"))
        self.cote, self.s = cote, 1 if cote == "l" else -1
        L1, L2 = np.linalg.norm(b - a), np.linalg.norm(c - b)
        u1, u2 = (b - a) / L1, (c - b) / L2
        # coude arrondi sur 7 cm de part et d'autre
        r = 7.0
        k = np.linspace(0, 1, 60)[:, None]
        p0, p2 = b - u1 * r, b + u2 * r
        arc = (1 - k) ** 2 * p0 + 2 * k * (1 - k) * b + k ** 2 * p2
        l = np.vstack([a - u1 * 14, a, arc, c, c + u2 * 4])
        q = np.r_[0, np.cumsum(np.linalg.norm(np.diff(l, axis=0), axis=1))] - 14
        g = np.arange(-14, q[-1], .25)
        self.c = np.column_stack([np.interp(g, q, l[:, j]) for j in range(3)])
        self.q = g
        from scipy.ndimage import gaussian_filter1d

        self.tg = _unit(gaussian_filter1d(np.gradient(self.c, axis=0), 6, axis=0, mode="nearest"))
        # repère sans torsion : `haut` part vers l'extérieur et le dessus du bras
        h = np.array([self.s * .82, 0, .58])
        H = np.zeros_like(self.c)
        h = h - (h @ self.tg[0]) * self.tg[0]
        for i in range(len(g)):
            h = h - (h @ self.tg[i]) * self.tg[i]
            h /= np.linalg.norm(h)
            H[i] = h
        self.h, self.w = H, np.cross(self.tg, H) * self.s
        self.coude, self.poignet = L1, q[-1] - 4

    def _au(self, t, x):
        return np.column_stack([np.interp(t, self.q, x[:, j]) for j in range(3)])

    def axe(self, t):
        return self._au(t, self.c), _unit(self._au(t, self.tg)), _unit(self._au(t, self.h)), _unit(self._au(t, self.w))

    def pose(self, a, t, jeu=0.0):
        """Angle 0 dessus, positif vers l'arrière du bras, pi dessous."""
        a, t = np.broadcast_arrays(np.asarray(a, float), np.asarray(t, float))
        o, _, h, w = self.axe(t)
        d = np.cos(a)[:, None] * h + np.sin(a)[:, None] * w
        tr, _, r = self.tireur.tire(o, d)
        r = np.where((tr < 0) | (r > 14), 7.0, r)
        return o + d * (r + jeu)[:, None]

    def lit(self, p):
        from scipy.spatial import cKDTree

        _, i = cKDTree(self.c).query(p)
        for _ in range(3):
            i = np.clip(i + np.round(((p - self.c[i]) * self.tg[i]).sum(1) / .25).astype(int), 0, len(self.c) - 1)
        d = p - self.c[i]
        t = self.q[i] + (d * self.tg[i]).sum(1)
        return np.arctan2((d * self.w[i]).sum(1), (d * self.h[i]).sum(1)), t


class Jambe:
    """La jambe vue de son axe, de l'aine à la cheville."""

    R = 9.0

    def __init__(self, corps, cote):
        from personnages.rayons import Tireur

        sq = corps.sq
        self.tireur = Tireur(corps.v, triangles(corps.f))
        self.s = 1 if cote == "l" else -1
        a, b, c = (sq[f"{n}_{cote}"] for n in ("thigh", "calf", "foot"))
        z = np.arange(c[2] - 2, a[2] + 14, .5)[::-1]
        l = np.vstack([a + [0, 0, 20], a, b, c, c - [0, 0, 6]])
        from scipy.ndimage import gaussian_filter1d

        self.c = np.column_stack([gaussian_filter1d(np.interp(z, l[::-1, 2], l[::-1, j]), 8, mode="nearest") for j in (0, 1)] + [z])
        self.z = z

    def axe(self, z):
        return np.column_stack([np.interp(z, self.z[::-1], self.c[::-1, j]) for j in (0, 1)] + [np.asarray(z, float)])

    def pose(self, a, z, jeu=0.0, maxi=16.0):
        """Angle 0 devant, positif vers l'extérieur."""
        a, z = np.broadcast_arrays(np.asarray(a, float), np.asarray(z, float))
        o = self.axe(z)
        d = np.column_stack([self.s * np.sin(a), -np.cos(a), np.zeros(len(a))])
        tr, _, r = self.tireur.tire(o, d)
        r = np.where((tr < 0) | (r > maxi), maxi * .7, r)
        return o + d * (r + jeu)[:, None]


def deroule(a, debut):
    """Ramène des angles dans [debut, debut + 2 pi[."""
    return debut + np.mod(np.asarray(a) - debut, 2 * np.pi)


def ligne(p, pas):
    """Nombre de points pour un pas donné, puis points à pas égal."""
    n = max(int(round(np.linalg.norm(np.diff(p, axis=0), axis=1).sum() / pas)), 3) + 1
    return echantillonne(p, n)


__all__ = ["Torse", "Bras", "Jambe", "Partie", "Assemble", "coud", "coupe", "aplatit", "se_coupe", "deroule", "ligne", "triangles", "maille", "echantillonne"]
