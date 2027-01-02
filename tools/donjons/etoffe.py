"""Étoffes : une toile qui tombe vraiment, puis coupée, ourlée, galonnée, brodée et usée.

La toile est calculée une seule fois, avec des fils qui ne s'allongent pas, puis lue comme une surface lisse : chaque niveau
de détail la découpe à sa finesse. Trois règles tiennent la qualité :
    - une déchirure enlève de l'étoffe, elle ne l'étire jamais : la trame et l'emblème restent droits ;
    - l'emblème est dans la matière de la toile, sur les mêmes triangles : rien ne peut passer au travers ;
    - tout bord est fermé : la toile a une épaisseur, un ourlet, et des fils là où elle a cédé.

Repère : la hampe est sur l'axe des X, en z = 0 ; la toile pend vers les Z négatifs et regarde vers -Y.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import cached_property

import numpy as np
from numba import njit
from scipy.spatial import cKDTree

from .ferrures import brins
from .formes import Maille, accorde, alea, balayage, courbe, tournage

EPAIS, OURLET, GALON = 0.0052, 0.052, (0.066, 0.166)       # épaisseur, largeur de l'ourlet, bande du galon depuis le bord (mètres)
HAMPE = 0.034                                              # rayon de la hampe
PASSEMENTERIE = dict(vagues=(0, 2), anneaux=(2, 4), corde=(4, 5), satin=(5, 6), fil=(6, 7), frange=(7, 8))   # rangées de la planche, sur 8


@dataclass(frozen=True)
class Usure:
    """Ce que cette bannière a vécu. Tout est en mètres, mesuré sur la toile à plat depuis son milieu et depuis la hampe."""
    perte: float = 0.35                                    # étoffe partie en bas, en moyenne
    dents: float = 0.30                                    # irrégularité du bas
    fentes: tuple = ()                                     # (x, hauteur depuis le bas, ouverture en bas)
    trous: tuple = ()                                      # (x, s, rayon)
    pattes_rompues: tuple = ()                             # rangs des pattes qui ont lâché
    braise: float = 0.0                                    # le bord brûlé couve encore
    passe: float = 0.5                                     # couleur passée, 0 neuve, 1 délavée
    pieces: tuple = ()                                     # (x, s, largeur, hauteur, degrés, matière) : on l'a rapiécée
    reprises: tuple = ()                                   # (x, s du haut, s du bas) : on l'a recousue à grands points
    maree: float = 0.0                                     # hauteur d'étoffe trempée un jour, depuis le bas


# ---- la toile tombe ----------------------------------------------------------------------------------------------------------------------
@njit(cache=True)
def _tombe(P, w, A, B, L, K, att, dist, vent, mur, pas, dt, g, amorti, tours):
    """`mur` : (relief, x0, z0, pas) ; en chaque point (x, z), l'avancée de ce qui se trouve derrière la toile."""
    relief, x0, z0, maille = mur
    nz, nx = relief.shape
    n = len(P)
    V = np.zeros_like(P)
    Q = P.copy()
    for it in range(pas):
        t = it * dt
        for k in range(n):
            for a in range(3):
                Q[k, a] = P[k, a]
            if w[k] > 0:
                b = 1.0 + 0.55 * np.sin(1.7 * t + 2.1 * Q[k, 0] + 0.8 * Q[k, 2]) + 0.35 * np.sin(3.9 * t - 3.3 * Q[k, 0] + 1.9 * Q[k, 2])
                V[k, 0] = (V[k, 0] + dt * vent[0] * b) * amorti
                V[k, 1] = (V[k, 1] + dt * vent[1] * b) * amorti
                V[k, 2] = (V[k, 2] + dt * (vent[2] * b - g)) * amorti
                for a in range(3):
                    P[k, a] += dt * V[k, a]
        for tour in range(tours):
            for m in range(len(A)):
                i, j = A[m], B[m]
                s = w[i] + w[j]
                if s == 0:
                    continue
                x, y, z = P[j, 0] - P[i, 0], P[j, 1] - P[i, 1], P[j, 2] - P[i, 2]
                l = (x * x + y * y + z * z) ** 0.5
                if K[m] < 0.2 and l > L[m]:                # un fil de courbure ne résiste qu'au pli
                    continue
                f = K[m] * (l - L[m]) / max(l, 1e-9) / s
                P[i, 0] += w[i] * f * x; P[i, 1] += w[i] * f * y; P[i, 2] += w[i] * f * z
                P[j, 0] -= w[j] * f * x; P[j, 1] -= w[j] * f * y; P[j, 2] -= w[j] * f * z
        for k in range(n):
            if w[k] == 0:
                continue
            for c in range(att.shape[1]):                  # jamais plus loin d'une patte que la longueur de toile qui l'en sépare
                j = att[k, c]
                if j < 0:
                    continue
                x, y, z = P[k, 0] - P[j, 0], P[k, 1] - P[j, 1], P[k, 2] - P[j, 2]
                l = (x * x + y * y + z * z) ** 0.5
                if l > dist[k, c]:
                    f = dist[k, c] / l
                    P[k, 0], P[k, 1], P[k, 2] = P[j, 0] + x * f, P[j, 1] + y * f, P[j, 2] + z * f
            u = min(max((P[k, 0] - x0) / maille, 0.0), nx - 1.000001)
            v = min(max((P[k, 2] - z0) / maille, 0.0), nz - 1.000001)
            i, j = int(u), int(v)
            u -= i; v -= j
            fond = (relief[j, i] * (1 - u) + relief[j, i + 1] * u) * (1 - v) + (relief[j + 1, i] * (1 - u) + relief[j + 1, i + 1] * u) * v
            if P[k, 1] > fond:                             # le mur, l'os ou la corde, derrière : elle s'y appuie et y frotte
                P[k, 1] = fond
                P[k, 0] += 0.5 * (Q[k, 0] - P[k, 0]); P[k, 2] += 0.5 * (Q[k, 2] - P[k, 2])
            for a in range(3):
                V[k, a] = (P[k, a] - Q[k, a]) / dt
    return P


class Derriere:
    """Ce qui se trouve derrière une étoffe, vu depuis la salle (-Y) : en chaque point (x, z), l'avancée du premier obstacle de `m`.
    Élargi de `marge` et adouci, pour que la toile arrondisse les arêtes au lieu de s'y couper ; `jeu` : l'air qui reste."""

    def __init__(self, m, x, z, pas=0.022, marge=0.050, jeu=0.014, fond=0.6, sauf=("Bois",)):
        from scipy.ndimage import gaussian_filter, minimum_filter
        self.x0, self.z0, self.pas = x[0], z[0], pas
        nx, nz = int(np.ceil((x[1] - x[0]) / pas)) + 1, int(np.ceil((z[1] - z[0]) / pas)) + 1
        Y = np.full((nz, nx), float(fond))
        for p, _, _, _, t, mat in m.lots:
            if mat in sauf:
                continue
            T = p[t]
            T = T[(T[..., 0].max(1) > x[0]) & (T[..., 0].min(1) < x[1]) & (T[..., 2].max(1) > z[0]) & (T[..., 2].min(1) < z[1])]
            if not len(T):
                continue
            cote = np.linalg.norm(T - np.roll(T, 1, 1), axis=2).max(1)
            k = np.ceil(cote / (0.9 * pas)).astype(int).clip(1, 400)
            for j in np.unique(k):                          # chaque triangle est semé de points plus serrés que la grille
                u, v = np.meshgrid(np.arange(j + 1), np.arange(j + 1))
                b = np.stack([u, v, j - u - v], -1)[u + v <= j] / j
                q = np.einsum("kc,tcx->tkx", b, T[k == j]).reshape(-1, 3)
                a, c = np.rint((q[:, 0] - x[0]) / pas).astype(int), np.rint((q[:, 2] - z[0]) / pas).astype(int)
                g = (a >= 0) & (a < nx) & (c >= 0) & (c < nz)
                np.minimum.at(Y, (c[g], a[g]), q[g, 1])
        r = int(np.ceil(marge / pas))
        d = np.hypot(*np.meshgrid(np.arange(-r, r + 1), np.arange(-r, r + 1)))
        large = minimum_filter(Y, footprint=d <= r, mode="nearest")
        self.Y = np.minimum(minimum_filter(Y, footprint=d <= 0.5 * r, mode="nearest"), gaussian_filter(large, 0.5 * r, mode="nearest")) - jeu

    def carte(self):
        return self.Y, self.x0, self.z0, self.pas

    def __call__(self, x, z):
        from scipy.ndimage import map_coordinates
        return map_coordinates(self.Y, [(np.asarray(z) - self.z0) / self.pas, (np.asarray(x) - self.x0) / self.pas], order=1, mode="nearest")


class Drape:
    """Une toile de `l` x `h` tenue par des pattes. `lit(x, s, lé)` rend la position et la normale en tout point de la toile à plat."""

    def __init__(self, l, h, pattes, fentes=(), fronce=0.90, vent=(0.0, -0.4, 0.0), mur=0.10, graine=0, maille=0.075, pas=420):
        from scipy.interpolate import RectBivariateSpline
        r = alea("drape", graine)
        nx, ny = int(round(l / maille)) + 1, int(round(h / maille)) + 1
        self.l, self.h = l, h
        self.x, self.s = np.linspace(-l / 2, l / 2, nx), np.linspace(0, h, ny)
        coupes = sorted((int(np.argmin(np.abs(self.x - x))), h - haut) for x, haut, _ in fentes)
        self.fentes = [(float(self.x[j]), top) for j, top in coupes]
        # chaque lé a ses propres points au-dessous de la fente ; au-dessus, ils sont partagés
        lots = [0, *[j for j, _ in coupes], nx - 1]
        num, tot = [], ny * nx
        base = np.arange(ny * nx).reshape(ny, nx)
        for k in range(len(lots) - 1):
            b = base.copy()
            if k > 0:                                      # le bord gauche de ce lé est dédoublé sous la fente
                j, top = coupes[k - 1]
                bas = np.flatnonzero(self.s > top + 1e-9)
                b[bas, j] = tot + np.arange(len(bas))
                tot += len(bas)
            num.append(b)
        X, S = np.meshgrid(self.x, self.s)
        plat = np.zeros((tot, 2))
        plat[:ny * nx] = np.column_stack([X.ravel(), S.ravel()])
        for b in num:
            plat[b.ravel()] = np.column_stack([X.ravel(), S.ravel()])
        # les liens : chaîne, trame, biais, et courbure qui ne résiste qu'au pli
        liens = {}
        def lie(i, j, k):
            for a, b in zip(i.ravel(), j.ravel()):
                if a != b:
                    q = (min(a, b), max(a, b))
                    liens[q] = max(liens.get(q, 0), k)
        for k, b in enumerate(num):
            c = b[:, lots[k]:lots[k + 1] + 1]
            lie(c[:, :-1], c[:, 1:], 1.0); lie(c[:-1], c[1:], 1.0)
            lie(c[:-1, :-1], c[1:, 1:], 0.22); lie(c[:-1, 1:], c[1:, :-1], 0.22)
            lie(c[:, :-2], c[:, 2:], 0.018); lie(c[:-2], c[2:], 0.05)
        q = np.array(sorted(liens), int)
        K = np.array([liens[tuple(x)] for x in q.tolist()])
        L = np.linalg.norm(plat[q[:, 0]] - plat[q[:, 1]], axis=1)
        # les pattes : tenues à la hampe, plus serrées que la toile ; l'étoffe en trop fait les plis
        w = np.ones(tot)
        P = np.column_stack([plat[:, 0] * (fronce + 0.02), r.normal(0, 0.010, tot) - 0.02 + 0.03 * np.sin(plat[:, 0] * 9 + r.uniform(0, 6)), -0.05 - plat[:, 1]])
        tenus = []
        for x, demi in pattes:
            j = np.flatnonzero(np.abs(self.x - x) <= demi + 1e-6)
            j = j if len(j) else [int(np.argmin(np.abs(self.x - x)))]
            for i in j:
                P[i] = x * fronce + (self.x[i] - x), 0.0, -HAMPE - 0.012
                w[i] = 0
                tenus.append(i)
        tenus = np.array(sorted(set(tenus)))
        self.pattes = [(x * fronce, demi) for x, demi in pattes]
        d = np.linalg.norm(plat[:, None] - plat[tenus][None], axis=2)
        o = np.argsort(d, axis=1)[:, :2]
        att, dist = tenus[o], np.take_along_axis(d, o, 1) * 1.004
        fond = mur.carte() if isinstance(mur, Derriere) else (np.full((2, 2), float(mur)), 0.0, 0.0, 1e6)
        P = _tombe(P, w, q[:, 0], q[:, 1], L, K, att.astype(np.int64), dist, np.asarray(vent, float), fond, pas, 1 / 75, 9.81, 0.985, 14)
        if not np.isfinite(P).all():
            raise ArithmeticError("la toile a divergé")
        self.points = P
        # une surface lisse par lé ; au-delà d'une fente, le lé se prolonge tout droit pour que la courbe ne tire pas dessus
        self.les, self.bornes = [], [(float(self.x[lots[k]]), float(self.x[lots[k + 1]])) for k in range(len(lots) - 1)]
        for k, b in enumerate(num):
            g = P[b].copy()
            for cote, j, top in ((1, lots[k + 1], coupes[k][1] if k < len(coupes) else None), (-1, lots[k], coupes[k - 1][1] if k > 0 else None)):
                if top is None:
                    continue
                for i in np.flatnonzero(self.s > top + 1e-9):
                    pente = g[i, j] - g[i, j - cote]
                    for m in range(1, nx):
                        jj = j + cote * m
                        if not 0 <= jj < nx:
                            break
                        g[i, jj] = g[i, j] + pente * m
            self.les.append([RectBivariateSpline(self.s, self.x, g[..., a], kx=3, ky=3, s=0) for a in range(3)])

    def le(self, x):
        """Rang du lé qui contient l'abscisse x."""
        return int(np.clip(np.searchsorted([a for a, _ in self.bornes], x, side="right") - 1, 0, len(self.bornes) - 1))

    def lit(self, x, s, k=0):
        x, s = np.asarray(x, float), np.asarray(s, float)
        f = self.les[k]
        p = np.column_stack([g.ev(s, x) for g in f])
        dx, ds = np.column_stack([g.ev(s, x, dy=1) for g in f]), np.column_stack([g.ev(s, x, dx=1) for g in f])
        n = np.cross(dx, -ds)                               # vers -Y pour une toile droite ; dans un pli, toujours la même face
        return p, n / np.linalg.norm(n, axis=1, keepdims=True).clip(1e-9)


# ---- couper, fermer, coudre ------------------------------------------------------------------------------------------------------------------
def _rangs(a, b, fixes, pas):
    """Abscisses de a à b, passant exactement par `fixes`, espacées d'au plus `pas`."""
    q = sorted({a, b, *[f for f in fixes if a + 1e-6 < f < b - 1e-6]})
    r = [a]
    for u, v in zip(q, q[1:]):
        n = max(1, int(np.ceil((v - u) / pas - 1e-6)))
        r += list(np.linspace(u, v, n + 1)[1:])
    return np.array(r)


def _coupe(V, T, F):
    """Garde la partie des triangles où F > 0 : les bords passent exactement là où F s'annule."""
    V, T = [tuple(v) for v in V], np.asarray(T)
    s = F >= 0
    tout, rien = s[T].all(1), ~s[T].any(1)
    r, neufs = [tuple(t) for t in T[tout]], {}
    for t in T[~tout & ~rien]:
        q = []
        for a, b in zip(t, np.roll(t, -1)):
            if s[a]:
                q.append(int(a))
            if s[a] != s[b]:
                c = (min(a, b), max(a, b))
                if c not in neufs:
                    f = F[c[0]] / (F[c[0]] - F[c[1]])
                    f = min(max(f, 0.02), 0.98)
                    neufs[c] = len(V)
                    V.append(tuple(np.array(V[c[0]]) * (1 - f) + np.array(V[c[1]]) * f))
                q.append(neufs[c])
        r += [(q[0], q[i], q[i + 1]) for i in range(1, len(q) - 1)]
    return np.array(V), np.array(r, int).reshape(-1, 3)


def _affine(V, T, q):
    """Coupe en deux les arêtes des triangles `q`. Les voisins se partagent en conséquence : aucun point ne reste au milieu d'une arête."""
    e = np.sort(T[:, [[1, 2], [2, 0], [0, 1]]], axis=2)     # l'arête en face de chaque sommet
    u, inv = np.unique(e.reshape(-1, 2), axis=0, return_inverse=True)
    inv = inv.reshape(-1, 3)
    fendue = np.zeros(len(u), bool)
    fendue[inv[q].ravel()] = True
    neuf = np.full(len(u), -1)
    neuf[fendue] = len(V) + np.arange(fendue.sum())
    V = np.concatenate([V, (V[u[fendue, 0]] + V[u[fendue, 1]]) / 2])
    k = neuf[inv]
    n = (k >= 0).sum(1)
    r = [T[n == 0]]
    t, x = T[n == 3], k[n == 3]
    r += [np.stack(z, 1) for z in ((t[:, 0], x[:, 2], x[:, 1]), (x[:, 2], t[:, 1], x[:, 0]), (x[:, 1], x[:, 0], t[:, 2]), (x[:, 0], x[:, 1], x[:, 2]))]
    for i in range(3):
        j, l = (i + 1) % 3, (i + 2) % 3
        z = (n == 1) & (k[:, i] >= 0)
        r += [np.stack([T[z, i], T[z, j], k[z, i]], 1), np.stack([T[z, i], k[z, i], T[z, l]], 1)]
        z = (n == 2) & (k[:, i] < 0)
        r += [np.stack([T[z, i], k[z, l], k[z, j]], 1), np.stack([k[z, l], T[z, j], T[z, l]], 1), np.stack([k[z, l], T[z, l], k[z, j]], 1)]
    return V, np.concatenate(r)


def _porteur(V, T, P, N):
    """Rend une fonction qui porte des points de la toile à plat sur les triangles mêmes de la toile tombée : position, normale, et s'il y a de la toile là."""
    A, B, C = V[T[:, 0]], V[T[:, 1]], V[T[:, 2]]
    arbre = cKDTree((A + B + C) / 3)

    def pose(q):
        _, j = arbre.query(q, k=min(16, len(T)))
        a, ab, ac = A[j], B[j] - A[j], C[j] - A[j]
        aq = q[:, None] - a
        det = ab[..., 0] * ac[..., 1] - ab[..., 1] * ac[..., 0]
        det = np.where(np.abs(det) < 1e-14, 1e-14, det)
        u = (aq[..., 0] * ac[..., 1] - aq[..., 1] * ac[..., 0]) / det
        v = (ab[..., 0] * aq[..., 1] - ab[..., 1] * aq[..., 0]) / det
        w = np.stack([1 - u - v, u, v], -1)
        i = w.min(-1).argmax(1)
        k = np.arange(len(q))
        w, t = w[k, i], T[j[k, i]]
        la = w.min(1) > -0.03
        w = np.clip(w, 0, None)
        w /= w.sum(1, keepdims=True)
        n = (w[..., None] * N[t]).sum(1)
        return (w[..., None] * P[t]).sum(1), n / np.linalg.norm(n, axis=1, keepdims=True).clip(1e-9), la
    return pose


def _bords(T, cle):
    """Arêtes qui n'ont qu'un triangle, une fois les points confondus réunis. Rend (a, b) dans le sens du triangle."""
    e = np.concatenate([T[:, (0, 1)], T[:, (1, 2)], T[:, (2, 0)]])
    k = np.sort(cle[e], axis=1)
    _, i, n = np.unique(k, axis=0, return_index=True, return_counts=True)
    return e[i[n == 1]]


def rangee(nom, marge=0.06):
    a, b = PASSEMENTERIE[nom]
    return (a + marge) / 8, (b - marge) / 8


def points(m, a, b, n, demi=0.0017, bombe=0.0022, c=(0.55, 0.10, 0.30, 0.0)):
    """Des points de couture, de `a` à `b`, couchés sur l'étoffe et bombés au milieu. `n` : la normale de l'étoffe dessous."""
    a, b, n = (np.asarray(q, float).reshape(-1, 3) for q in (a, b, n))
    w = np.cross(b - a, n)
    w *= demi / np.linalg.norm(w, axis=1, keepdims=True).clip(1e-9)
    p = np.stack([a - w, a + w, b + w, b - w, (a + b) / 2 + n * bombe], 1).reshape(-1, 3)
    t = (np.array([(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)])[None] + 5 * np.arange(len(a))[:, None, None]).reshape(-1, 3)
    nn = np.repeat(n, 5, 0)
    v0, v1 = rangee("satin")
    m.ajoute(p, accorde(p, t, nn), np.tile([(0.0, v0), (0.0, v1), (0.03, v1), (0.03, v0), (0.015, (v0 + v1) / 2)], (len(a), 1)), "Passementerie", n=nn, c=np.tile(c, (len(p), 1)))


# ---- la bannière --------------------------------------------------------------------------------------------------------------------------------
class Banniere:
    """La recette d'une bannière : sa taille, son emblème, son rang et ce qu'elle a vécu. La toile n'est calculée qu'une fois."""

    def __init__(self, l=1.6, h=5.6, fond="Garance", broderie="Broderie_dg_underways", usure=Usure(), rang="", graine=0, pattes=5, vent=(0.0, -0.35, 0.0), mur=0.10, haut_embleme=0.42, fronce=0.86, galon="vagues", large_embleme=None):
        self.l, self.h, self.fond, self.broderie, self.usure, self.rang, self.graine, self.galon = l, h, fond, broderie, usure, rang, graine, galon
        demi = 0.062
        bords = l / 2 - 0.10
        self.places = [(float(x), demi) for x in np.linspace(-bords, bords, pattes)]
        self.vent, self.mur, self.fronce = vent, mur, fronce
        if large_embleme is None:                           # demi-largeur du dessin dans son image
            from .emblemes import EMBLEMES, forme
            x0, _, x1, _ = forme(broderie[9:]).bounds if broderie[9:] in EMBLEMES else (-0.72, 0, 0.72, 0)
            large_embleme = 0.90 * max(-x0, x1)
        self.cote = 2 * (l / 2 - GALON[1] - 0.045) / large_embleme     # le dessin remplit l'espace entre les galons ; son image peut passer dessous
        self.haut = haut_embleme
        self._drape = None

    @property
    def drape(self):
        if self._drape is None:
            tenues = [p for i, p in enumerate(self.places) if i not in self.usure.pattes_rompues]
            self._drape = Drape(self.l, self.h, tenues, self.usure.fentes, self.fronce, self.vent, self.mur, self.graine)
        return self._drape

    @cached_property
    def lambeaux(self):
        """Le bas de la toile, tel que le temps l'a laissé : des bandes de largeurs inégales, séparées par des fentes qui suivent la chaîne."""
        r, u, l = alea("bas", self.graine), self.usure, self.l
        b = [-l / 2]
        while b[-1] < l / 2 - 0.16:
            b.append(b[-1] + r.uniform(0.09, 0.30))
        b[-1] = l / 2
        b, n = np.array(b), len(b) - 1
        onde = np.sin(np.linspace(0, r.uniform(2, 5), n) + r.uniform(0, 6.28))
        long = self.h - u.perte - u.dents * (0.50 * onde + r.uniform(-0.45, 0.45, n))
        haut = np.array([min(long[i], long[i + 1]) - u.dents * (0.06 + 0.90 * r.random() ** 1.6) for i in range(n - 1)])
        bord = np.concatenate([[-np.inf], haut, [-np.inf]])
        morsures = []
        if u.braise > 0:                                    # le feu mange rond
            for x in r.uniform(-l / 2, l / 2, 3 + int(5 * u.braise)):
                ray = r.uniform(0.03, 0.11)
                i = int(np.clip(np.searchsorted(b, x) - 1, 0, n - 1))
                morsures.append((x, long[i] + ray * r.uniform(0.0, 0.7), ray))
        return dict(b=b, long=long, pente=r.normal(0, 0.20, n), pointe=r.uniform(0.10, 0.50, n), haut=haut, ouvre=r.uniform(0.003, 0.020, n - 1), phase=r.uniform(0, 6.28, 8),
                    depart=np.maximum(bord[:-1], bord[1:]), boucle=r.normal(0, 0.030, n).clip(-0.05, 0.05), morsures=morsures)

    def _bande(self, x):
        b = self.lambeaux["b"]
        return np.clip(np.searchsorted(b, x, side="right") - 1, 0, len(b) - 2)

    def bas(self, x):
        """Longueur de toile qui reste à l'abscisse x, sans les fentes ni les trous."""
        g, x = self.lambeaux, np.asarray(x, float)
        i = self._bande(x)
        c, w = (g["b"][i] + g["b"][i + 1]) / 2, (g["b"][i + 1] - g["b"][i]) / 2
        return g["long"][i] + min(self.usure.dents * 3, 1) * (g["pente"][i] * (x - c) - g["pointe"][i] * w * np.abs((x - c) / w) ** 3)

    def reste(self, x, s):
        """Positif là où il reste de la toile ; près d'une coupe, c'est à peu près la distance au bord, en mètres."""
        x, s = np.asarray(x, float), np.asarray(s, float)
        g, u = self.lambeaux, self.usure
        if u.perte <= 0 and u.dents <= 0:
            f = np.full(np.broadcast(x, s).shape, 1.0)
        else:
            f = self.bas(x) - s
            for x0, top, ouvre, p in zip(g["b"][1:-1], g["haut"], g["ouvre"], g["phase"][np.arange(len(g["haut"])) % 8]):
                y = np.clip((s - top) / 0.30, 0, 1)
                f = np.where(s > top, np.minimum(f, np.abs(x - x0 - 0.004 * np.sin(s * 23 + p)) - 0.0012 - ouvre * y), f)
            for x0, s0, ray in g["morsures"]:
                f = np.minimum(f, np.hypot(x - x0, s - s0) - ray * (1 + 0.10 * np.sin(5 * np.arctan2(s - s0, x - x0) + x0 * 40)))
        for (_, haut, ouvre), (xg, top) in zip(sorted(u.fentes), self.drape.fentes):
            y = np.clip((s - top) / haut, 0, 1)
            f = np.where(s > top, np.minimum(f, np.abs(x - xg) - ouvre * y ** 0.8 * (0.5 + 0.12 * np.sin(s * 31 + xg * 7))), f)
        r = alea("trous", self.graine)
        for x0, s0, ray in u.trous:
            a = np.arctan2(s - s0, x - x0)
            f = np.minimum(f, np.hypot(x - x0, (s - s0) * 0.8) - ray * (1 + 0.28 * np.sin(3 * a + r.uniform(0, 6)) + 0.16 * np.sin(7 * a + r.uniform(0, 6))))
        p = g["phase"]                                      # la trame cède fil à fil : le bord n'est jamais net
        fin = np.sin(x * 311 + s * 57 + p[0]) + np.sin(x * 173 - s * 211 + p[1]) + 0.8 * np.sin(s * 290 + x * 101 + p[2])
        return f + 0.0017 * fin * np.clip(1 - np.abs(f) / 0.03, 0, 1)

    def lit(self, x, s, k=0):
        """La toile tombée, et ses lambeaux qui s'enroulent chacun de son côté."""
        p, n = self.drape.lit(x, s, k)
        if self.usure.dents <= 0:
            return p, n
        g, x, s = self.lambeaux, np.asarray(x, float), np.asarray(s, float)
        i = self._bande(x)
        y = np.clip(s - np.where(np.isfinite(g["depart"][i]), g["depart"][i], self.h), 0, None)
        e, de = g["boucle"][i] * (y / 0.30) ** 2, g["boucle"][i] * 2 * y / 0.30 ** 2
        q = n + de[:, None] * np.array([0, 0, 1.0])
        return p + n * e[:, None], q / np.linalg.norm(q, axis=1, keepdims=True)

    def maille(self, d=0):
        m = Maille()
        D, l, u = self.drape, self.l, self.usure
        tuile = self.cote / 4
        x0, s0 = -self.cote / 2, self.haut
        pas = (0.042, 0.085, 0.20, 0.55)[d]
        fx = [x for x in (x0, -x0) if abs(x) < l / 2 - GALON[1]] + ([g * (l / 2 - e) for g in (-1, 1) for e in (OURLET + 0.003, OURLET - 0.003, *GALON)] if d < 3 else [])
        fs = [s0, s0 + self.cote] + ([OURLET - 0.003, OURLET + 0.003] if d < 2 else [])
        rs = _rangs(0.0, self.h, fs, pas)
        V, T, lé = [], [], []
        tot = 0
        for k, (a, b) in enumerate(D.bornes):
            rx = _rangs(a, b, fx, pas)
            X, S = np.meshgrid(rx, rs)
            nx = len(rx)
            i = (np.arange(len(rs) - 1)[:, None] * nx + np.arange(nx - 1)).ravel()
            alt = ((np.arange(len(rs) - 1)[:, None] + np.arange(nx - 1)) % 2).ravel().astype(bool)
            t = np.concatenate([np.stack([i, i + nx, i + nx + 1], 1)[~alt], np.stack([i, i + nx + 1, i + 1], 1)[~alt], np.stack([i, i + nx, i + 1], 1)[alt], np.stack([i + 1, i + nx, i + nx + 1], 1)[alt]])
            v = np.column_stack([X.ravel(), S.ravel()])
            for tour in range((3, 2, 0, 0)[d]):             # plus fin là où la toile a cédé, et là seulement
                q, lg = v[t], np.linalg.norm(v[t] - v[np.roll(t, 1, 1)], axis=2).max(1)
                c_ = np.concatenate([q, q.mean(1, keepdims=True)], 1)
                pres = np.abs(self.reste(c_[..., 0].ravel(), c_[..., 1].ravel())).reshape(-1, 4).min(1) < 0.60 * lg
                pres &= lg > (0.016, 0.034)[d]
                if not pres.any():
                    break
                v, t = _affine(v, t, pres)
            v, t = _coupe(v, t, self.reste(v[:, 0], v[:, 1]))
            V.append(v); T.append(t + tot); lé.append(np.full(len(v), k)); tot += len(v)
        V, T, lé = np.concatenate(V), np.concatenate(T), np.concatenate(lé)
        garde = np.unique(T)
        neuf = np.full(len(V), -1); neuf[garde] = np.arange(len(garde))
        V, T, lé = V[garde], neuf[T], lé[garde]
        P, N = np.empty((len(V), 3)), np.empty((len(V), 3))
        for k in range(len(D.bornes)):
            q = lé == k
            if q.any():
                P[q], N[q] = self.lit(V[q, 0], V[q, 1], k)
        # épaisseur : l'ourlet est replié, le galon est cousu dessus
        bord = l / 2 - np.abs(V[:, 0])
        e = np.full(len(V), EPAIS)
        if d < 2:
            e += 0.0050 * (bord < OURLET) + 0.0030 * ((bord > GALON[0] + 1e-4) & (bord < GALON[1] - 1e-4)) + 0.0040 * (V[:, 1] < OURLET)
        av, ar = P + N * (e / 2)[:, None], P - N * (e / 2)[:, None]
        # couleurs : passée en haut par la poussière, creux des plis, bord roussi
        r = alea("teinte", self.graine)
        pli = np.clip((P[:, 1] - np.array([P[np.abs(V[:, 1] - s) < 0.25, 1].mean() if (np.abs(V[:, 1] - s) < 0.25).any() else 0 for s in np.round(V[:, 1], 1)])) / 0.05, -1, 1)
        coupure = self.reste(V[:, 0], V[:, 1])
        fin = np.maximum(0.55 * np.clip(1 - (self.bas(V[:, 0]) - V[:, 1]) / 0.40, 0, 1) * (u.perte + u.dents > 0), (0.25 + 0.75 * min(u.braise, 1)) * np.clip(1 - coupure / (0.012 + 0.05 * u.braise), 0, 1))     # sali en bas, roussi au bord des coupes
        nuance = 0.10 * np.sin(V[:, 0] * 1.7 + r.uniform(0, 6)) * np.sin(V[:, 1] * 0.9 + r.uniform(0, 6))
        ton = 0.44 + 0.24 * u.passe + nuance - 0.36 * fin
        creux = np.clip(0.10 + 0.34 * np.clip(pli, 0, 1) + 0.62 * fin ** 2.2 + 0.25 * (np.abs(bord - OURLET) < 0.005) + 0.20 * (V[:, 1] < 0.02), 0, 1)
        if u.maree > 0:                                     # l'eau a monté là, puis s'est retirée : un fond plus sombre, un liseré de sel
            y = V[:, 1] - (self.h - u.maree) + 0.05 * np.sin(V[:, 0] * 5 + r.uniform(0, 6)) + 0.02 * np.sin(V[:, 0] * 17)
            creux = np.clip(creux + 0.42 * np.clip(y / 0.05, 0, 1), 0, 1)
            ton = ton + 0.55 * np.exp(-((y + 0.01) / 0.030) ** 2) - 0.10 * np.clip(y / 0.05, 0, 1)
        arete = np.clip(0.18 + 0.45 * (bord < 0.012) + 0.25 * np.clip(-pli, 0, 1), 0, 1)
        c = np.column_stack([ton, creux, arete, np.zeros(len(V))])
        uv = np.column_stack([(V[:, 0] - x0) / tuile, -(V[:, 1] - s0) / tuile])
        ctr = V[T].mean(1)
        cb = l / 2 - np.abs(ctr[:, 0])
        galon = (cb > GALON[0]) & (cb < GALON[1]) & (d < 3)
        brode = (np.abs(ctr[:, 0]) < self.cote / 2) & (ctr[:, 1] > s0) & (ctr[:, 1] < s0 + self.cote) & ((cb > GALON[1]) | (d == 3))     # jamais deux matières sur le même triangle
        g0, g1 = rangee(self.galon, 0.04)
        uvb = np.column_stack([(V[:, 0] - x0) / self.cote, 1 - (V[:, 1] - s0) / self.cote])
        lar = (GALON[1] - GALON[0])
        uvg = np.column_stack([V[:, 1] / 0.4, g0 + (g1 - g0) * np.clip((bord - GALON[0]) / lar, 0, 1)])
        # là où le feu a mangé, un centimètre de croûte noire, et la chaleur qui couve encore par endroits
        chaud = u.braise * np.clip(1.9 * np.sin(V[:, 0] * 13 + r.uniform(0, 6)) * np.sin(V[:, 1] * 11 + r.uniform(0, 6)) - 0.75, 0, 1) * np.clip(1 - coupure / 0.012, 0, 1)
        croute = np.column_stack([ton, creux, arete, chaud])
        brule = (coupure[T].mean(1) < 0.007 + 0.006 * np.sin(ctr[:, 0] * 57) * np.sin(ctr[:, 1] * 49)) & (u.braise > 0) & (d < 2)
        for q, mat, w in ((~brode & ~galon & ~brule, self.fond, uv), (brode & ~brule, self.broderie, uvb), (galon & ~brule, "Passementerie", uvg), (brule, "Braise", uv)):
            if q.any():
                i, t = np.unique(T[q], return_inverse=True)
                t = t.reshape(-1, 3)
                m.ajoute(av[i], accorde(av[i], t, N[i]), w[i], mat, n=N[i], c=(croute if mat == "Braise" else c)[i])
        for q, mat, ca in ((~brule, self.fond, c * (0.85, 1, 1, 1)), (brule, "Braise", croute)):
            if q.any():
                i, t = np.unique(T[q], return_inverse=True)
                m.ajoute(ar[i], accorde(ar[i], t.reshape(-1, 3), -N[i]), uv[i], mat, n=-N[i], c=ca[i])
        # le tour de la toile, fermé ; là où elle a brûlé, il couve
        cle = np.unique(np.round(np.column_stack([P, V]) * 2e4).astype(np.int64), axis=0, return_inverse=True)[1].reshape(-1)
        E = _bords(T, cle)
        a, b = E[:, 0], E[:, 1]
        dehors = np.cross(P[b] - P[a], N[a])
        dehors /= np.linalg.norm(dehors, axis=1, keepdims=True).clip(1e-9)
        q = np.concatenate([av[a], av[b], ar[b], ar[a]])
        nb = np.tile(dehors, (4, 1))
        k = len(E)
        t = np.concatenate([np.stack([np.arange(k), np.arange(k) + k, np.arange(k) + 2 * k], 1), np.stack([np.arange(k), np.arange(k) + 2 * k, np.arange(k) + 3 * k], 1)])
        coupe = (np.abs(coupure[a]) < 0.010) & (V[a, 1] > 0.3)
        milieu = P[T].mean(1)
        voisin = milieu[cKDTree(milieu).query((P[a] + P[b]) / 2)[1]]
        nb = nb * np.tile(np.where(((voisin - P[a]) * dehors).sum(1, keepdims=True) > 0, -1.0, 1.0), (4, 1))
        uq = np.concatenate([uv[a], uv[b], uv[b] + (0, 0.012), uv[a] + (0, 0.012)])
        feu = (u.braise > 0) & (d < 2) & (coupure[a] < 0.006) & (V[a, 1] > 0.3)
        for z, mat, ca in ((~feu, self.fond, c * (0.7, 1, 1, 1)), (feu, "Braise", croute)):
            if z.any():
                i, t_ = np.unique(t[np.tile(z, 2)], return_inverse=True)
                t_ = t_.reshape(-1, 3)
                m.ajoute(q[i], accorde(q[i], t_, nb[i]), uq[i], mat, n=nb[i], c=np.concatenate([ca[a], ca[b], ca[b], ca[a]])[i])
        if d < 2:
            self._fils(m, d, P, N, V, E[coupe], r)
        if d == 0:
            self._points(m, D, l)
        if self.rang and d < 3:
            self._rang(m, d, V, T, av, N)
        if (u.pieces or u.reprises) and d < 3:
            self._repare(m, d, V, T, av, N)
        self._pattes(m, d, D)
        return m

    def _fils(self, m, d, P, N, V, E, r):
        """Les fils que la déchirure a laissés."""
        if not len(E):
            return
        a, b = P[E[:, 0]], P[E[:, 1]]
        lg = np.linalg.norm(b - a, axis=1)
        for pas, long, plafond, niveau in (((0.011, 0.030, 420, 1), (0.050, 0.15, 90, 0)) if d == 0 else ((0.05, 0.10, 90, 1),)):
            n = int(min(lg.sum() / pas, plafond))
            if not n:
                continue
            i = r.choice(len(E), n, p=lg / lg.sum())
            f = r.uniform(0, 1, (n, 1))
            dep, t = a[i] * (1 - f) + b[i] * f, V[E[i, 0]] * (1 - f) + V[E[i, 1]] * f
            e = 4e-3
            gx, gs = (self.reste(t[:, 0] + e, t[:, 1]) - self.reste(t[:, 0] - e, t[:, 1])), (self.reste(t[:, 0], t[:, 1] + e) - self.reste(t[:, 0], t[:, 1] - e))
            x = np.abs(gs) > 0.45 * np.abs(gx)              # un fil de chaîne pend, un fil de trame sort à l'horizontale
            sens = np.column_stack([np.where(x, -0.25 * gx, -gx), r.normal(0, 0.25, n) * np.abs(gx + gs), np.where(x, gs, 0.1 * gs)])
            sens /= np.linalg.norm(sens, axis=1, keepdims=True).clip(1e-9)
            brins(m, dep - sens * 0.004, sens, 0.25 * long + long * r.beta(1.2, 3.0, n), r.uniform(0.0009, 0.0015, n) * (1 if d == 0 else 1.8), self.fond, (0.0, 0.0, 0.06), niveau, 1.0, (0.52, 0.12, 0.35, 0.0), self.graine + niveau)

    def _points(self, m, D, l):
        """La couture de l'ourlet et des galons : un point tous les vingt-deux millimètres, couché le long du bord."""
        s = np.arange(0.03, self.h, 0.022)
        for g in (-1, 1):
            for x in (g * (l / 2 - OURLET + 0.009), g * (l / 2 - GALON[0] - 0.006), g * (l / 2 - GALON[1] + 0.006)):
                q = s[self.reste(np.full(len(s), x), s) > 0.02]
                if not len(q):
                    continue
                k = D.le(x)
                p0, n0 = self.lit(np.full(len(q), x), q, k)
                p1, _ = self.lit(np.full(len(q), x), q + 0.0135, k)
                h = EPAIS / 2 + (0.0050 / 2 if abs(x) > l / 2 - OURLET else 0.0030 / 2)
                points(m, p0 + n0 * h, p1 + n0 * h, n0)

    def _repare(self, m, d, V, T, av, N):
        """Les pièces cousues par-dessus et les déchirures refermées à grands points : quelqu'un en a pris soin."""
        pose, r = _porteur(V, T, av, N), alea("repare", self.graine)
        for x, s, l, h, deg, mat in self.usure.pieces:
            c, q = np.cos(np.radians(deg)), np.sin(np.radians(deg))
            tourne = lambda p: np.column_stack([x + p[:, 0] * c - p[:, 1] * q, s + p[:, 0] * q + p[:, 1] * c])
            pas = (0.030, 0.060, 0.15)[d]
            a, b = (np.concatenate([[-e / 2, -e / 2 + 0.006], np.linspace(-e / 2 + 0.006, e / 2 - 0.006, max(2, int(e / pas)) + 1)[1:-1], [e / 2 - 0.006, e / 2]]) for e in (l, h))
            X, Y = np.meshgrid(a, b)
            p = np.column_stack([X.ravel(), Y.ravel()])
            bord = np.minimum(l / 2 - np.abs(p[:, 0]), h / 2 - np.abs(p[:, 1]))
            flou = np.column_stack([np.sin(p[:, 1] * 71 + deg), np.sin(p[:, 0] * 83 + x * 9)]) * 0.0022 * (bord < 0.004)[:, None]
            P, n, la = pose(tourne(p + flou))
            P = P + n * np.where(bord < 0.004, -0.0004, 0.0036)[:, None]
            k = len(a)
            j = (np.arange(len(b) - 1)[:, None] * k + np.arange(k - 1)).ravel()
            t = np.concatenate([np.stack([j, j + 1, j + k + 1], 1), np.stack([j, j + k + 1, j + k], 1)])
            t = t[la[t].all(1)]
            m.ajoute(P, accorde(P, t, n), (p + 0.31) / 0.6, mat, n=n, c=np.column_stack([np.full(len(P), 0.72), 0.10 + 0.5 * (bord < 0.004), np.full(len(P), 0.2), np.zeros(len(P))]))
            if d == 0:                                      # le surjet : il mord la pièce et la toile
                e = np.arange(0.012, 2 * (l + h) - 0.006, 0.015)
                coins = np.array([(-l / 2, -h / 2), (l / 2, -h / 2), (l / 2, h / 2), (-l / 2, h / 2), (-l / 2, -h / 2)])
                long = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(coins, axis=0), axis=1))])
                bords = np.column_stack([np.interp(e, long, coins[:, 0]), np.interp(e, long, coins[:, 1])])
                dedans = -np.sign(bords) * np.where(np.abs(np.abs(bords) - (l / 2, h / 2)) < 1e-6, 1.0, 0.0) + 0.35 * r.normal(0, 1, (len(e), 2)).clip(-1, 1)
                A, na, l0 = pose(tourne(bords - dedans * 0.0045))
                B, nb, l1 = pose(tourne(bords + dedans * 0.0075))
                z = l0 & l1
                if z.any():
                    points(m, A[z] + na[z] * 0.0006, B[z] + nb[z] * 0.0042, na[z], 0.0013, 0.0026, (0.34, 0.2, 0.3, 0))
        for x, s0, s1 in self.usure.reprises:
            s = np.arange(s0, s1, (0.017, 0.034, 0.09)[d])
            fil_ = x + 0.006 * np.sin(s * 17 + x * 5)
            P, n, la = pose(np.column_stack([np.repeat(fil_, 2) + np.tile((-0.0022, 0.0022), len(s)), np.repeat(s, 2)]))
            k = np.arange(len(s) - 1) * 2
            t = np.concatenate([np.stack([k, k + 1, k + 3], 1), np.stack([k, k + 3, k + 2], 1)])
            t = t[la[t].all(1)]
            P = P + n * 0.0007
            m.ajoute(P, accorde(P, t, n), np.column_stack([np.tile((0, 0.01), len(s)), np.repeat(s, 2)]), self.fond, n=n, c=np.tile((0.0, 1.0, 0, 0), (len(P), 1)))
            if d < 2:
                e = 0.012 + 0.004 * r.uniform(-1, 1, len(s))
                A, na, l0 = pose(np.column_stack([fil_ - e, s + 0.004 * r.uniform(-1, 1, len(s))]))
                B, nb, l1 = pose(np.column_stack([fil_ + e, s + 0.006 + 0.004 * r.uniform(-1, 1, len(s))]))
                z = l0 & l1
                if z.any():
                    points(m, A[z] + na[z] * 0.0008, B[z] + nb[z] * 0.0008, na[z], 0.0017, 0.0030, (0.50, 0.25, 0.3, 0))

    def _rang(self, m, d, V, T, av, N):
        """Le rang de la ronde, brodé au point de satin : chaque jambe du chiffre est un bourrelet de fils couchés en travers, posé sur les triangles mêmes de la toile."""
        lat, haut = {0: ((-1, -0.62, 0, 0.62, 1), (0.4, 2.4, 3.2, 2.4, 0.4)), 1: ((-1, 0, 1), (4.0, 6.0, 4.0)), 2: ((-1, 1), (6.0, 6.0))}[d]      # de loin la toile est à grands plis : le fil passe plus haut
        lat, haut = np.array(lat, float), np.array(haut) * 1e-3
        pose = _porteur(V, T, av, N)
        r = alea("rang", self.graine, self.rang)
        v0, v1 = rangee("satin", 0.10)
        bas = self.haut + self.cote + 0.105
        for i, (a, b, e) in enumerate(traits(self.rang)):
            a, b = np.array(a) + (0, bas), np.array(b) + (0, bas)
            L = np.linalg.norm(b - a)
            u = (b - a) / L
            n = max(2, int(np.ceil(L / (0.012, 0.030, 0.10)[d]))) + 1
            s = np.linspace(0, L, n)
            bout = np.clip(0.55 + 0.45 * np.minimum(s, L - s) / (0.9 * e), 0, 1) if d < 2 else np.ones(n)     # les bouts s'amincissent
            large = e * bout * (1 + (0.045 * r.normal(0, 1, n).clip(-1.5, 1.5) if d == 0 else 0))             # une main, pas une machine
            q = a + u * s[:, None, None] + np.array([-u[1], u[0]]) * (large[:, None] * lat)[..., None]
            P, nn, la = pose(q.reshape(-1, 2))
            P = P + nn * (bout[:, None] * haut + 0.0018 * (i % 2)).reshape(-1, 1)                             # une jambe passe sur l'autre
            k = len(lat)
            g = P.reshape(n, k, 3)
            vif = np.cross(np.gradient(g, axis=0), np.gradient(g, axis=1)).reshape(-1, 3)
            vif *= np.sign((vif * nn).sum(1, keepdims=True))
            nn = nn if d == 2 else vif / np.linalg.norm(vif, axis=1, keepdims=True).clip(1e-12)
            j = (np.arange(n - 1)[:, None] * k + np.arange(k - 1)).ravel()
            t = np.concatenate([np.stack([j, j + 1, j + k + 1], 1), np.stack([j, j + k + 1, j + k], 1)])
            t = t[la[t].all(1)]
            if not len(t):
                continue
            uv = np.column_stack([np.repeat(s / 0.4 + r.uniform(0, 1), k), np.tile(v0 + (v1 - v0) * (lat + 1) / 2, n)])
            creux = np.tile(np.clip(0.50 - 0.45 * (1 - np.abs(lat)), 0, 1), n)
            m.ajoute(P, accorde(P, t, nn), uv, "Passementerie", n=nn, c=np.column_stack([np.full(len(P), 0.60), creux, np.full(len(P), 0.25), np.zeros(len(P))]))

    def _pattes(self, m, d, D):
        """Les pattes passent par-dessus la hampe et sont cousues devant et derrière. Une patte rompue pend, à moitié arrachée."""
        R = HAMPE + 0.0085
        for i, (x, demi) in enumerate(self.places):
            xh = x * self.fronce
            rompue = i in self.usure.pattes_rompues
            r = alea("patte", self.graine, i)
            if rompue:                                      # elle tient encore à la hampe, son bas est arraché
                chemin = [(0.010, -R - 0.10 - r.uniform(0, 0.05)), (R * 0.76, -R * 0.68), (R, 0), (R * 0.72, R * 0.72), (0, R), (-R * 0.72, R * 0.72), (-R, 0), (-R * 0.76, -R * 0.68), (-0.014, -R - 0.05 - r.uniform(0, 0.04))]
            else:
                chemin = [(0.0075, -R - 0.085), (0.010, -R - 0.02), (R * 0.76, -R * 0.68), (R, 0), (R * 0.72, R * 0.72), (0, R), (-R * 0.72, R * 0.72), (-R, 0), (-R * 0.76, -R * 0.68), (-0.010, -R - 0.02), (-0.0075, -R - 0.085)]
            q = courbe([(0, y, z) for y, z in chemin], (26, 14, 8, 5)[d])
            k = len(q)
            ep = 0.0045
            t = np.gradient(q, axis=0)
            n = np.cross(np.array([1.0, 0, 0]), t)
            n /= np.linalg.norm(n, axis=1, keepdims=True).clip(1e-9)
            if (n[k // 2] @ (0, 0, 1)) < 0:
                n = -n
            nx = (4, 3, 2, 2)[d]
            vague = lambda x: 0.0008 * (1 + np.sin(x * 90 + i))      # elle godille un peu, toujours vers le dehors ; ses tranches la suivent
            for signe in (1, -1):
                xs = np.linspace(-demi, demi, nx)
                s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))])
                p = (q[:, None] + np.array([1.0, 0, 0]) * (xh + xs)[None, :, None] + vague(xs)[None, :, None] * n[:, None] + n[:, None] * signe * ep / 2).reshape(-1, 3)
                j = (np.arange(k - 1)[:, None] * nx + np.arange(nx - 1)).ravel()
                tt = np.concatenate([np.stack([j, j + 1, j + nx + 1], 1), np.stack([j, j + nx + 1, j + nx], 1)])
                nn = np.repeat(n * signe, nx, 0)
                uv = np.column_stack([np.tile(xs, k) / 0.4, np.repeat(s, nx) / 0.4])
                m.ajoute(p, accorde(p, tt, nn), uv, self.fond, n=nn, c=np.tile((0.46, 0.18, 0.45, 0), (len(p), 1)))
            for cote in (-1, 1):                            # les tranches
                p = np.concatenate([q + n * (vague(cote * demi) + ep / 2), q + n * (vague(cote * demi) - ep / 2)]) + (xh + cote * demi, 0, 0)
                j = np.arange(k - 1)
                tt = np.concatenate([np.stack([j, j + 1, j + 1 + k], 1), np.stack([j, j + 1 + k, j + k], 1)])
                nn = np.tile((float(cote), 0, 0), (2 * k, 1))
                m.ajoute(p, accorde(p, tt, nn), np.column_stack([np.tile(s, 2) / 0.4, np.repeat([0.0, 0.012], k)]), self.fond, n=nn, c=np.tile((0.40, 0.25, 0.5, 0), (2 * k, 1)))
            for bout, sens in ((0, -1), (k - 1, 1)):        # les deux bouts
                p = np.array([q[bout] + n[bout] * (vague(b * demi) + ep / 2 * a) + (xh + b * demi, 0, 0) for a, b in ((1, -1), (1, 1), (-1, 1), (-1, -1))])
                nn = np.tile(t[bout] / np.linalg.norm(t[bout]) * sens, (4, 1))
                m.ajoute(p, accorde(p, np.array([(0, 1, 2), (0, 2, 3)]), nn), np.array([(0, 0), (0.3, 0), (0.3, 0.012), (0, 0.012)]), self.fond, n=nn, c=np.tile((0.40, 0.25, 0.5, 0), (4, 1)))
            if d == 0 and not rompue:                       # la croix de couture qui la tient, cousue sur la face de la patte
                face = q[k // 2:][::-1]                     # la moitié de devant, du bas vers la hampe
                a, b = [], []
                for (x0, z0), (x1, z1) in (((-0.72, -0.074), (0.72, -0.030)), ((-0.72, -0.030), (0.72, -0.074)), ((-0.72, -0.074), (0.72, -0.074)), ((-0.72, -0.030), (0.72, -0.030)), ((-0.72, -0.074), (-0.72, -0.030)), ((0.72, -0.074), (0.72, -0.030))):
                    n_ = max(2, int(np.hypot((x1 - x0) * demi, z1 - z0) / 0.013))
                    f = np.arange(n_)[:, None] / n_
                    u0 = np.array([xh + x0 * demi, 0, -R + z0])
                    u1 = np.array([xh + x1 * demi, 0, -R + z1])
                    a.append(u0 + (u1 - u0) * (f + 0.12 / n_)); b.append(u0 + (u1 - u0) * (f + 0.82 / n_))
                a, b = np.concatenate(a), np.concatenate(b)
                for g in (a, b):
                    g[:, 1] = np.interp(g[:, 2], face[:, 2], face[:, 1]) - ep / 2 - 0.0016
                points(m, a, b, np.tile((0.0, -1.0, 0.0), (len(a), 1)), 0.0015, 0.0016)


ROMAIN = ("", "I", "II", "III", "IIII", "V", "VI", "VII", "VIII", "VIIII", "X", "XI", "XII", "XIII")


def traits(rang, h=0.25):
    """Un nombre en chiffres romains, jambe par jambe, dans l'ordre où l'aiguille les pose : (début, fin, demi-largeur).

    Repère de la toile, X à droite, Y vers le bas, centré. La première jambe d'une lettre est pleine, la seconde déliée."""
    plein, delie, serif, blanc = 0.018, 0.0125, 0.0095, 0.092
    x, y, r = 0.0, h / 2, []
    for s in ROMAIN[int(rang)]:
        w = 0.0 if s == "I" else 0.15
        jambes, hauts, pieds = {"I": (((0, 0),), (0,), (0,)), "V": (((0, w / 2), (w, w / 2)), (0, w), (w / 2,)), "X": (((0, w), (w, 0)), (0, w), (0, w))}[s]
        for (a, b), e in zip(jambes, (plein, delie)):
            r.append(((x + a, -y), (x + b, y), e))
        for u, v in [(u, -y) for u in hauts] + [(u, y) for u in pieds]:
            r.append(((x + u - 0.034, v), (x + u + 0.034, v), serif))
        x += w + blanc
    milieu = (x - blanc) / 2
    return [((a[0] - milieu, a[1]), (b[0] - milieu, b[1]), e) for a, b, e in r]


# ---- ce qui la tient ---------------------------------------------------------------------------------------------------------------------------
def hampe(m, l, d=0, deborde=0.20):
    """La hampe de bois cerclée de cuivre, et ses deux bouts en bernique."""
    x = l / 2 + deborde
    n = (15, 7, 3, 2)[d]
    a = np.column_stack([np.linspace(-x, x, n), 0 * np.linspace(0, 1, n), 0.004 * np.sin(np.linspace(0, 7, n))])
    balayage(m, a, HAMPE, "Bois", cotes=(12, 8, 6, 4)[d], c=(0.45, 0.2, 0.4, 0))
    if d < 3:
        for g in (-1, 1):
            for u in (x - 0.028, x - 0.115):
                tournage_x(m, [(HAMPE - 0.002, -0.018), (HAMPE + 0.006, -0.014), (HAMPE + 0.0085, 0.0), (HAMPE + 0.006, 0.014), (HAMPE - 0.002, 0.018)], "Cuivre", (14, 9, 6)[d], (g * u, 0, 0), g)
            embout(m, (g * (x + 0.004), 0, 0), g, d)
    return m


def tournage_x(m, profil, matiere, cotes, o, sens=1, c=(0.55, 0.15, 0.6, 0.0), section=None):
    """Un tournage dont l'axe est X. `profil` : (rayon, abscisse), de l'intérieur vers le bout."""
    q = Maille()
    tournage(q, profil, matiere, cotes=cotes, c=c, section=section)
    r = np.array([[0, 0, 1.0 * sens, o[0]], [0, 1.0 * sens, 0, o[1]], [-1.0, 0, 0, o[2]], [0, 0, 0, 1]])
    m.joint(q, r)


def embout(m, o, sens, d=0, r=0.062):
    """Le bout de la hampe, en forme de bernique de cuivre, seize côtes, un peu de travers."""
    cotes = (64, 16, 7)[min(d, 2)]
    profil = [(0.030, -0.010), (r * 0.98, -0.006), (r, 0.004), (r * 0.965, 0.011), (r * 0.86, 0.020), (r * 0.72, 0.032), (r * 0.55, 0.044), (r * 0.37, 0.053), (r * 0.20, 0.060), (r * 0.08, 0.0635), (0.0, 0.064)]
    tournage_x(m, profil if d == 0 else profil[::2], "Cuivre", cotes, o, sens, (0.5, 0.25, 0.65, 0), (lambda a: 1 + 0.045 * np.cos(16 * a) + 0.012 * np.cos(2 * a + 1)) if d == 0 else None)
