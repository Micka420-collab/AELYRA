"""Étoffes : une toile qui tombe vraiment, puis coupée, ourlée, galonnée, brodée et usée.

La toile est calculée une seule fois, avec des fils qui ne s'allongent pas, puis lue comme une surface lisse : chaque niveau
de détail la découpe à sa finesse. Trois règles tiennent la qualité :
    - une déchirure enlève de l'étoffe, elle ne l'étire jamais : la trame et l'emblème restent droits ;
    - l'emblème est dans la matière de la toile, sur les mêmes triangles : rien ne peut passer au travers ;
    - tout bord est fermé : la toile a une épaisseur, un ourlet, et des fils là où elle a cédé.

Repère : la hampe est sur l'axe des X, en z = 0 ; la toile pend vers les Z négatifs et regarde vers -Y.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from functools import lru_cache

import numpy as np
from numba import njit

from .formes import Maille, accorde, alea, balayage, tournage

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


# ---- la toile tombe ----------------------------------------------------------------------------------------------------------------------
@njit(cache=True)
def _tombe(P, w, A, B, L, K, att, dist, vent, mur, pas, dt, g, amorti, tours):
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
            if P[k, 1] > mur:                              # le mur, derrière
                P[k, 1] = mur
                P[k, 0] += 0.5 * (Q[k, 0] - P[k, 0]); P[k, 2] += 0.5 * (Q[k, 2] - P[k, 2])
            for a in range(3):
                V[k, a] = (P[k, a] - Q[k, a]) / dt
    return P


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
        P = _tombe(P, w, q[:, 0], q[:, 1], L, K, att.astype(np.int64), dist, np.asarray(vent, float), mur, pas, 1 / 75, 9.81, 0.985, 14)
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
        n = np.cross(dx, -ds)                               # vers -Y pour une toile droite
        n *= np.where((n * (0, -1, 0)).sum(1, keepdims=True) < 0, 1, 1)
        return p, -n / np.linalg.norm(n, axis=1, keepdims=True).clip(1e-9) * np.sign(np.median((-n)[:, 1]) or 1) * -1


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


def _bords(T, cle):
    """Arêtes qui n'ont qu'un triangle, une fois les points confondus réunis. Rend (a, b) dans le sens du triangle."""
    e = np.concatenate([T[:, (0, 1)], T[:, (1, 2)], T[:, (2, 0)]])
    k = np.sort(cle[e], axis=1)
    _, i, n = np.unique(k, axis=0, return_index=True, return_counts=True)
    return e[i[n == 1]]


def brins(m, depart, sens, longueur, rayon, matiere, uv, d=0, chute=1.0, c=(0.5, 0.1, 0.2, 0.0), graine=0):
    """Des fils défaits : chacun part de `depart` dans la direction `sens`, puis retombe. Tout est écrit d'un coup."""
    depart, sens = np.asarray(depart, float), np.asarray(sens, float)
    n = len(depart)
    if n == 0:
        return
    k, cotes = (4, 3) if d == 0 else (2, 3)
    r = alea("brins", graine, n)
    t = np.linspace(0, 1, k + 1)
    L = np.asarray(longueur, float)[:, None, None]
    cote = r.normal(0, 0.35, (n, 1, 3)) * (1, 1, 0.2)
    f = np.clip(t, 0, 1)[None, :, None]
    axe = depart[:, None] + L * (sens[:, None] * (f - 0.45 * chute * f ** 2) + np.array([0, 0, -1.0]) * chute * 0.75 * f ** 2 + cote * f ** 2 * 0.6)
    tg = np.gradient(axe, axis=1)
    tg /= np.linalg.norm(tg, axis=2, keepdims=True).clip(1e-9)
    u = np.cross(tg, np.array([0.3, 0.9, 0.2]))
    u /= np.linalg.norm(u, axis=2, keepdims=True).clip(1e-9)
    v = np.cross(tg, u)
    a = np.arange(cotes) / cotes * 2 * np.pi
    ray = np.broadcast_to(np.asarray(rayon, float), (n,))[:, None, None, None] * (1 - 0.65 * t)[None, :, None, None]
    nn = u[:, :, None] * np.cos(a)[None, None, :, None] + v[:, :, None] * np.sin(a)[None, None, :, None]
    p = axe[:, :, None] + nn * ray
    i = np.arange(k)[:, None] * cotes + np.arange(cotes)
    j = np.arange(k)[:, None] * cotes + (np.arange(cotes) + 1) % cotes
    q = np.concatenate([np.stack([i, j, j + cotes], -1).reshape(-1, 3), np.stack([i, j + cotes, i + cotes], -1).reshape(-1, 3)])
    T = (q[None] + np.arange(n)[:, None, None] * (k + 1) * cotes).reshape(-1, 3)
    UV = np.empty((n, k + 1, cotes, 2))
    UV[..., 0] = uv[0] + (t[None, :, None] * L[:, :, 0:1] + r.uniform(0, 1, (n, 1, 1))) / 0.4
    UV[..., 1] = uv[1] + (uv[2] - uv[1]) * (0.2 + 0.6 * np.arange(cotes) / cotes)
    P, N = p.reshape(-1, 3), nn.reshape(-1, 3)
    m.ajoute(P, accorde(P, T, N), UV.reshape(-1, 2), matiere, n=N, c=np.tile(c, (len(P), 1)))


def rangee(nom, marge=0.06):
    a, b = PASSEMENTERIE[nom]
    return (a + marge) / 8, (b - marge) / 8


def corde(m, points, r, d=0, matiere="Passementerie", c=(0.5, 0.25, 0.35, 0.0), pas=0.22, torons=3, bouts=True):
    """Un cordage : trois torons qui tournent de près, un tube qui porte leur dessin de loin."""
    from .formes import courbe
    q = np.asarray(points, float)
    long = np.linalg.norm(np.diff(q, axis=0), axis=1).sum()
    v0, v1 = rangee("corde")
    if d <= 0 and long / pas < 60:
        n = max(8, int(long / pas * 9))
        a = courbe(q, n)
        t = np.gradient(a, axis=0)
        t /= np.linalg.norm(t, axis=1, keepdims=True).clip(1e-9)
        u = np.zeros_like(a)
        h = np.array([0.0, 0, 1]) if abs(t[0, 2]) < 0.9 else np.array([1.0, 0, 0])
        for i in range(n):                                  # un repère qui avance sans vriller
            h = h - t[i] * (h @ t[i])
            h /= np.linalg.norm(h)
            u[i] = h
        w = np.cross(t, u)
        s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(a, axis=0), axis=1))])
        for k in range(torons):
            f = 2 * np.pi * (s / pas + k / torons)
            x = a + 0.50 * r * (u * np.cos(f)[:, None] + w * np.sin(f)[:, None])
            avant = len(m.lots)
            balayage(m, x, 0.56 * r, matiere, cotes=6, c=c, bouts=bouts)
            _range_uv(m, avant, v0, v1)
        return
    n = max(3, int(long / (0.10, 0.14, 0.35, 0.9)[min(d, 3)]))
    avant = len(m.lots)
    balayage(m, courbe(q, n), r, matiere, cotes=(8, 7, 5, 3)[min(d, 3)], c=c, bouts=bouts)
    _range_uv(m, avant, v0, v1)


def _range_uv(m, avant, v0, v1, tuile=0.4):
    """Ramène les UV des derniers lots dans une rangée de la planche : U le long du fil, V autour."""
    for i in range(avant, len(m.lots)):
        p, n, uv, c, t, mat = m.lots[i]
        q = uv - uv.min(0)
        e = q.max(0).clip(1e-6)
        long = 1 if e[1] > e[0] else 0
        a, b = q[:, long], q[:, 1 - long] / e[1 - long]
        m.lots[i] = (p, n, np.column_stack([a, v0 + (v1 - v0) * (1 - np.abs(2 * b - 1))]), c, t, mat)


# ---- la bannière --------------------------------------------------------------------------------------------------------------------------------
class Banniere:
    """La recette d'une bannière : sa taille, son emblème, son rang et ce qu'elle a vécu. La toile n'est calculée qu'une fois."""

    def __init__(self, l=1.6, h=5.6, fond="Garance", broderie="Broderie_dg_underways", usure=Usure(), rang="", graine=0, pattes=5, vent=(0.0, -0.35, 0.0), mur=0.10, haut_emblème=0.42, fronce=0.86, galon="vagues", large_emblème=None):
        self.l, self.h, self.fond, self.broderie, self.usure, self.rang, self.graine, self.galon = l, h, fond, broderie, usure, rang, graine, galon
        demi = 0.062
        bords = l / 2 - 0.10
        self.places = [(float(x), demi) for x in np.linspace(-bords, bords, pattes)]
        self.vent, self.mur, self.fronce = vent, mur, fronce
        if large_emblème is None:                           # demi-largeur du dessin dans son image
            from .emblemes import EMBLEMES, forme
            x0, _, x1, _ = forme(broderie[9:]).bounds if broderie[9:] in EMBLEMES else (-0.72, 0, 0.72, 0)
            large_emblème = 0.90 * max(-x0, x1)
        self.cote = 2 * (l / 2 - GALON[1] - 0.045) / large_emblème     # le dessin remplit l'espace entre les galons ; son image peut passer dessous
        self.haut = haut_emblème
        self._drape = None

    @property
    def drape(self):
        if self._drape is None:
            tenues = [p for i, p in enumerate(self.places) if i not in self.usure.pattes_rompues]
            self._drape = Drape(self.l, self.h, tenues, self.usure.fentes, self.fronce, self.vent, self.mur, self.graine)
        return self._drape

    def bas(self, x):
        """Longueur de toile qui reste à l'abscisse x : jamais une dent de scie, des lambeaux de toutes tailles."""
        r = alea("bas", self.graine)
        u = self.usure
        f = r.uniform(0, 6.28, 6)
        v = (0.55 * np.sin(x * 2.1 + f[0]) + 0.35 * np.sin(x * 5.3 + f[1]) + 0.22 * np.sin(x * 11.9 + f[2]) + 0.12 * np.sin(x * 27 + f[3]) + 0.07 * np.sin(x * 61 + f[4])) / 0.9
        crans = sum(a * np.maximum(0, 1 - np.abs(x - c) / w) ** 1.5 for c, a, w in zip(r.uniform(-self.l / 2, self.l / 2, 4), r.uniform(0.2, 0.8, 4), r.uniform(0.05, 0.16, 4)))
        return self.h - u.perte - u.dents * (0.5 * v + 0.55 * crans)

    def reste(self, x, s):
        """Positif là où il reste de la toile."""
        f = self.bas(x) - s
        for (xf, haut, ouvre), (xg, top) in zip(sorted(self.usure.fentes), self.drape.fentes):
            y = np.clip((s - top) / haut, 0, 1)
            dedans = np.abs(x - xg) - ouvre * y ** 0.8 * (0.5 + 0.12 * np.sin(s * 31 + xg * 7))
            f = np.where(s > top, np.minimum(f, dedans), f)
        r = alea("trous", self.graine)
        for x0, s0, ray in self.usure.trous:
            a = np.arctan2(s - s0, x - x0)
            bord = ray * (1 + 0.28 * np.sin(3 * a + r.uniform(0, 6)) + 0.16 * np.sin(7 * a + r.uniform(0, 6)))
            f = np.minimum(f, np.hypot(x - x0, (s - s0) * 0.8) - bord)
        return f

    def maille(self, d=0):
        m = Maille()
        D, l, u = self.drape, self.l, self.usure
        tuile = self.cote / 4
        x0, s0 = -self.cote / 2, self.haut
        pas = (0.042, 0.085, 0.20, 0.55)[d]
        fx = [x for x in (x0, -x0) if abs(x) < l / 2 - GALON[1]] + ([g * (l / 2 - e) for g in (-1, 1) for e in (OURLET + 0.003, OURLET - 0.003, *GALON)] if d < 3 else [])
        fs = [s0, s0 + self.cote] + ([OURLET - 0.003, OURLET + 0.003] if d < 2 else [])
        rs = _rangs(0.0, self.h, fs, pas)
        if d == 0:                                          # plus fin là où la toile est coupée
            bas = self.h - u.perte - u.dents * 1.3
            rs = np.concatenate([rs[rs < bas], _rangs(max(bas, rs[0]), self.h, [f for f in fs if f > bas], 0.024)])
            rs = rs[np.concatenate([[True], np.diff(rs) > 1e-4])]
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
                P[q], N[q] = D.lit(V[q, 0], V[q, 1], k)
        N = np.where(N[:, 1:2] > 0.6, -N, N)
        # épaisseur : l'ourlet est replié, le galon est cousu dessus
        bord = l / 2 - np.abs(V[:, 0])
        e = np.full(len(V), EPAIS)
        if d < 2:
            e += 0.0050 * (bord < OURLET) + 0.0030 * ((bord > GALON[0] + 1e-4) & (bord < GALON[1] - 1e-4)) + 0.0040 * (V[:, 1] < OURLET)
        av, ar = P + N * (e / 2)[:, None], P - N * (e / 2)[:, None]
        # couleurs : passée en haut par la poussière, creux des plis, bord roussi
        r = alea("teinte", self.graine)
        pli = np.clip((P[:, 1] - np.array([P[np.abs(V[:, 1] - s) < 0.25, 1].mean() if (np.abs(V[:, 1] - s) < 0.25).any() else 0 for s in np.round(V[:, 1], 1)])) / 0.05, -1, 1)
        fin = np.clip(1 - (self.bas(V[:, 0]) - V[:, 1]) / 0.34, 0, 1)
        nuance = 0.10 * np.sin(V[:, 0] * 1.7 + r.uniform(0, 6)) * np.sin(V[:, 1] * 0.9 + r.uniform(0, 6))
        ton = 0.44 + 0.24 * u.passe + nuance - 0.10 * fin
        creux = np.clip(0.10 + 0.34 * np.clip(pli, 0, 1) + 0.62 * fin ** 2.2 + 0.25 * (np.abs(bord - OURLET) < 0.005) + 0.20 * (V[:, 1] < 0.02), 0, 1)
        arete = np.clip(0.18 + 0.45 * (bord < 0.012) + 0.25 * np.clip(-pli, 0, 1), 0, 1)
        c = np.column_stack([ton, creux, arete, np.zeros(len(V))])
        uv = np.column_stack([(V[:, 0] - x0) / tuile, -(V[:, 1] - s0) / tuile])
        ctr = V[T].mean(1)
        cb = l / 2 - np.abs(ctr[:, 0])
        brode = (np.abs(ctr[:, 0]) < self.cote / 2) & (ctr[:, 1] > s0) & (ctr[:, 1] < s0 + self.cote)
        galon = (cb > GALON[0]) & (cb < GALON[1]) & (d < 3)
        g0, g1 = rangee(self.galon, 0.04)
        uvb = np.column_stack([(V[:, 0] - x0) / self.cote, 1 - (V[:, 1] - s0) / self.cote])
        lar = (GALON[1] - GALON[0])
        uvg = np.column_stack([V[:, 1] / 0.4, g0 + (g1 - g0) * np.clip((bord - GALON[0]) / lar, 0, 1)])
        for q, mat, w in ((~brode & ~galon, self.fond, uv), (brode, self.broderie, uvb), (galon, "Passementerie", uvg)):
            if q.any():
                i, t = np.unique(T[q], return_inverse=True)
                t = t.reshape(-1, 3)
                m.ajoute(av[i], accorde(av[i], t, N[i]), w[i], mat, n=N[i], c=c[i])
        ca = c * (0.85, 1, 1, 1)
        m.ajoute(ar, accorde(ar, T, -N), uv, self.fond, n=-N, c=ca)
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
        coupe = (np.abs(self.reste(V[a, 0], V[a, 1])) < 0.012) & (V[a, 1] > 0.3)
        milieu = P[T].mean(1)
        from scipy.spatial import cKDTree
        voisin = milieu[cKDTree(milieu).query((P[a] + P[b]) / 2)[1]]
        nb = nb * np.tile(np.where(((voisin - P[a]) * dehors).sum(1, keepdims=True) > 0, -1.0, 1.0), (4, 1))
        cc = np.tile(c[a] * (0.7, 1, 1, 1), (4, 1))
        uq = np.concatenate([uv[a], uv[b], uv[b] + (0, 0.012), uv[a] + (0, 0.012)])
        m.ajoute(q, accorde(q, t, nb), uq, self.fond, n=nb, c=cc)
        if d < 2:
            self._fils(m, d, P, N, V, E[coupe], r)
        if d == 0:
            self._points(m, D, l)
        if self.rang and d < 3:
            self._rang(m, d, V, T, av, N)
        self._pattes(m, d, D)
        return m

    def _fils(self, m, d, P, N, V, E, r):
        """Les fils que la déchirure a laissés, et l'étoffe qui couve encore."""
        if not len(E):
            return
        a, b = P[E[:, 0]], P[E[:, 1]]
        lg = np.linalg.norm(b - a, axis=1)
        n = int(min(lg.sum() / (0.016 if d == 0 else 0.05), 420))
        i = r.choice(len(E), n, p=lg / lg.sum())
        f = r.uniform(0, 1, (n, 1))
        dep = a[i] * (1 - f) + b[i] * f
        t = V[E[i, 0]] * (1 - f) + V[E[i, 1]] * f
        e = 1e-3
        gx, gs = (self.reste(t[:, 0] + e, t[:, 1]) - self.reste(t[:, 0] - e, t[:, 1])), (self.reste(t[:, 0], t[:, 1] + e) - self.reste(t[:, 0], t[:, 1] - e))
        s = -np.column_stack([gx, 0 * gx, -gs])
        s /= np.linalg.norm(s, axis=1, keepdims=True).clip(1e-9)
        lon = 0.018 + 0.15 * r.beta(1.2, 3.4, n)
        v0, v1 = rangee("fil")
        clair = r.random(n) < 0.0
        brins(m, dep - s * 0.006, s, lon, r.uniform(0.0011, 0.0020, n) * (1 if d == 0 else 1.6), self.fond, (0.0, 0.0, 0.06), d, 1.0, (0.42, 0.25, 0.3, 0.0), self.graine)
        if self.usure.braise > 0:
            q = r.random(len(E)) < 0.62
            if q.any():
                x, y = a[q], b[q]
                n2 = N[E[q, 0]]
                k = len(x)
                p = np.concatenate([x + n2 * 0.0042, y + n2 * 0.0042, y - n2 * 0.0042 + (0, 0, -0.004), x - n2 * 0.0042 + (0, 0, -0.004)])
                tt = np.concatenate([np.stack([np.arange(k), np.arange(k) + k, np.arange(k) + 2 * k], 1), np.stack([np.arange(k), np.arange(k) + 2 * k, np.arange(k) + 3 * k], 1)])
                nn = np.tile(-np.array([[0, 0, 1.0]]), (4 * k, 1))
                w = self.usure.braise * np.tile(r.uniform(0.2, 1.0, k), 4)
                m.ajoute(p, accorde(p, tt, nn), np.zeros((4 * k, 2)), "Braise", n=nn, c=np.column_stack([np.full(4 * k, 0.5), np.zeros(4 * k), np.zeros(4 * k), w]))

    def _points(self, m, D, l):
        """La couture de l'ourlet : un point tous les vingt-deux millimètres, couché le long du bord."""
        s = np.arange(0.03, self.h, 0.022)
        for g in (-1, 1):
            for x in (g * (l / 2 - OURLET + 0.009), g * (l / 2 - GALON[0] - 0.006), g * (l / 2 - GALON[1] + 0.006)):
                q = s[self.reste(np.full(len(s), x), s) > 0.02]
                if not len(q):
                    continue
                k = D.le(x)
                p0, n0 = D.lit(np.full(len(q), x), q, k)
                p1, _ = D.lit(np.full(len(q), x), q + 0.0135, k)
                n0 = np.where(n0[:, 1:2] > 0.6, -n0, n0)
                h = EPAIS / 2 + (0.0050 / 2 if abs(x) > l / 2 - OURLET else 0.0030 / 2)
                w = np.cross(p1 - p0, n0)
                w /= np.linalg.norm(w, axis=1, keepdims=True).clip(1e-9)
                a, b = p0 + n0 * h, p1 + n0 * h
                z = 0.0017
                pts = np.stack([a - w * z, a + w * z, b + w * z, b - w * z, (a + b) / 2 + n0 * 0.0022], 1).reshape(-1, 3)
                t = np.array([(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)])
                t = (t[None] + 5 * np.arange(len(q))[:, None, None]).reshape(-1, 3)
                nn = np.repeat(n0, 5, 0)
                v0, v1 = rangee("satin")
                m.ajoute(pts, accorde(pts, t, nn), np.tile([(0.0, v0), (0.0, v1), (0.03, v1), (0.03, v0), (0.015, (v0 + v1) / 2)], (len(q), 1)), "Passementerie", n=nn, c=np.tile((0.55, 0.1, 0.3, 0), (len(pts), 1)))

    def _rang(self, m, d, V, T, av, N):
        """Le rang de la ronde, en chiffres brodés, posé exactement sur les triangles de la toile."""
        from shapely import STRtree, box
        from shapely.geometry import Polygon
        from .lettres import TITRE, forme
        g = forme(self.rang, 0.24, TITRE, 0.03) if False else None
        g = chiffres(self.rang, 0.25)
        s1 = self.haut + self.cote - 0.02
        g = _bouge(g, 0.0, s1 + 0.125)
        t2 = V[T]
        polys = [Polygon(q) for q in t2]
        arbre = STRtree(polys)
        P, NN, W, TT = [], [], [], []
        tot = 0
        v0, v1 = rangee("satin")
        for q in getattr(g, "geoms", [g]):
            for i in arbre.query(q):
                z = polys[i].intersection(q)
                for p in getattr(z, "geoms", [z]):
                    if p.geom_type != "Polygon" or p.area < 1e-8:
                        continue
                    a = np.array(p.exterior.coords)[:-1]
                    A, B, C = t2[i]
                    M = np.linalg.inv(np.column_stack([B - A, C - A]))
                    w = (a - A) @ M.T
                    w = np.column_stack([1 - w.sum(1), w])
                    n = w @ N[T[i]]
                    P.append(w @ av[T[i]] + n * 0.0026); NN.append(n); W.append(a)
                    k = np.arange(1, len(a) - 1)
                    TT.append(np.stack([0 * k, k, k + 1], 1) + tot); tot += len(a)
        if not P:
            return
        P, NN, W, TT = np.concatenate(P), np.concatenate(NN), np.concatenate(W), np.concatenate(TT)
        NN /= np.linalg.norm(NN, axis=1, keepdims=True).clip(1e-9)
        haut = (W[:, 1] - W[:, 1].min()) / max(np.ptp(W[:, 1]), 1e-6)
        uv = np.column_stack([W[:, 1] / 0.4, v0 + (v1 - v0) * (0.5 + 0.45 * np.sin(W[:, 0] * 60))])
        c = np.tile((0.60, 0.08, 0.25, 0), (len(P), 1))
        m.ajoute(P, accorde(P, TT, NN), uv, "Passementerie", n=NN, c=c)
        # le bord du fil : une petite falaise de trois millimètres, pour que la lumière l'accroche
        if d == 0:
            for q in getattr(g, "geoms", [g]):
                for an in (q.exterior, *q.interiors):
                    a = np.array(an.segmentize(0.02).coords)
                    k = self.drape.le(float(a[:, 0].mean()))
                    p, n = self.drape.lit(a[:, 0], a[:, 1], k)
                    n = np.where(n[:, 1:2] > 0.6, -n, n)
                    bas, hau = p + n * (EPAIS / 2 - 0.001), p + n * (EPAIS / 2 + 0.0026)
                    j = np.arange(len(a) - 1)
                    x = np.concatenate([bas, hau])
                    t = np.concatenate([np.stack([j, j + 1, j + 1 + len(a)], 1), np.stack([j, j + 1 + len(a), j + len(a)], 1)])
                    tg = np.gradient(p, axis=0)
                    o = np.cross(tg, n)
                    o /= np.linalg.norm(o, axis=1, keepdims=True).clip(1e-9)
                    dans = Polygon(q.exterior).buffer(-1e-4)
                    from shapely.geometry import Point
                    mi = (a[0] + a[1]) / 2
                    vx = np.array([o[0, 0], -o[0, 2]])
                    signe = -1 if q.contains(Point(mi + vx / max(np.linalg.norm(vx), 1e-9) * 0.004)) else 1
                    o = np.tile(o * signe, (2, 1))
                    m.ajoute(x, accorde(x, t, o), np.column_stack([np.tile(np.linspace(0, 1, len(a)), 2), np.repeat([v0, v1], len(a))]), "Passementerie", n=o, c=np.tile((0.50, 0.25, 0.25, 0), (len(x), 1)))

    def _pattes(self, m, d, D):
        """Les pattes passent par-dessus la hampe et sont cousues devant et derrière. Une patte rompue pend, à moitié arrachée."""
        R = HAMPE + 0.006
        for i, (x, demi) in enumerate(self.places):
            xh = x * self.fronce
            rompue = i in self.usure.pattes_rompues
            r = alea("patte", self.graine, i)
            if rompue:                                      # elle tient encore à la hampe, son bas est arraché
                chemin = [(0.010, -R - 0.10 - r.uniform(0, 0.05)), (R * 0.72, -R * 0.6), (R, 0), (R * 0.72, R * 0.72), (0, R), (-R * 0.72, R * 0.72), (-R, 0), (-R * 0.75, -R * 0.6), (-0.014, -R - 0.05 - r.uniform(0, 0.04))]
            else:
                chemin = [(0.0075, -R - 0.085), (0.010, -R - 0.02), (R * 0.72, -R * 0.62), (R, 0), (R * 0.72, R * 0.72), (0, R), (-R * 0.72, R * 0.72), (-R, 0), (-R * 0.72, -R * 0.62), (-0.010, -R - 0.02), (-0.0075, -R - 0.085)]
            from .formes import courbe
            q = courbe([(0, y, z) for y, z in chemin], (26, 14, 8, 5)[d])
            k = len(q)
            ep = 0.0045
            t = np.gradient(q, axis=0)
            n = np.cross(np.array([1.0, 0, 0]), t)
            n /= np.linalg.norm(n, axis=1, keepdims=True).clip(1e-9)
            if (n[k // 2] @ (0, 0, 1)) < 0:
                n = -n
            nx = (4, 3, 2, 2)[d]
            for signe in (1, -1):
                xs = np.linspace(-demi, demi, nx)
                s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))])
                vague = 0.0016 * np.sin(xs * 90 + i)[None, :, None] * n[:, None]
                p = (q[:, None] + np.array([1.0, 0, 0]) * (xh + xs)[None, :, None] + vague + n[:, None] * signe * ep / 2).reshape(-1, 3)
                j = (np.arange(k - 1)[:, None] * nx + np.arange(nx - 1)).ravel()
                tt = np.concatenate([np.stack([j, j + 1, j + nx + 1], 1), np.stack([j, j + nx + 1, j + nx], 1)])
                nn = np.repeat(n * signe, nx, 0)
                uv = np.column_stack([np.tile(xs, k) / 0.4, np.repeat(s, nx) / 0.4])
                m.ajoute(p, accorde(p, tt, nn), uv, self.fond, n=nn, c=np.tile((0.46, 0.18, 0.45, 0), (len(p), 1)))
            for cote in (-1, 1):                            # les tranches
                p = np.concatenate([q + n * ep / 2, q - n * ep / 2]) + (xh + cote * demi, 0, 0)
                j = np.arange(k - 1)
                tt = np.concatenate([np.stack([j, j + 1, j + 1 + k], 1), np.stack([j, j + 1 + k, j + k], 1)])
                nn = np.tile((float(cote), 0, 0), (2 * k, 1))
                m.ajoute(p, accorde(p, tt, nn), np.column_stack([np.tile(s, 2) / 0.4, np.repeat([0.0, 0.012], k)]), self.fond, n=nn, c=np.tile((0.40, 0.25, 0.5, 0), (2 * k, 1)))
            for bout, sens in ((0, -1), (k - 1, 1)):        # les deux bouts
                p = np.array([q[bout] + n[bout] * ep / 2 * a + (xh + b * demi, 0, 0) for a, b in ((1, -1), (1, 1), (-1, 1), (-1, -1))])
                nn = np.tile(t[bout] / np.linalg.norm(t[bout]) * sens, (4, 1))
                m.ajoute(p, accorde(p, np.array([(0, 1, 2), (0, 2, 3)]), nn), np.array([(0, 0), (0.3, 0), (0.3, 0.012), (0, 0.012)]), self.fond, n=nn, c=np.tile((0.40, 0.25, 0.5, 0), (4, 1)))
            if d == 0 and not rompue:                       # la croix de couture qui la tient
                v0, v1 = rangee("satin")
                for a, b in (((-0.7, -0.074), (0.7, -0.032)), ((-0.7, -0.032), (0.7, -0.074)), ((-0.7, -0.074), (0.7, -0.074)), ((-0.7, -0.032), (0.7, -0.032))):
                    f = np.linspace(0, 1, 9)[:, None]
                    u = np.array([xh + a[0] * demi, 0, -R + a[1]]) * (1 - f) + np.array([xh + b[0] * demi, 0, -R + b[1]]) * f
                    u[:, 1] = -0.0095 - ep / 2 - 0.0012
                    avant = len(m.lots)
                    for z in range(0, 8, 2):
                        balayage(m, [u[z], u[z + 1]], 0.0016, "Passementerie", cotes=3, c=(0.55, 0.1, 0.3, 0))
                    _range_uv(m, avant, v0, v1)


def _bouge(g, dx, dy, ex=1, ey=1):
    from shapely import affinity
    return affinity.translate(affinity.scale(g, ex, ey, origin=(0, 0)), dx, dy)


def chiffres(rang, h):
    """Un nombre en chiffres romains, à la main : des traits de fil, pas une police. Repère de la toile, Y vers le bas."""
    from shapely import union_all
    from shapely.geometry import LineString
    romain = ("", "I", "II", "III", "IIII", "V", "VI", "VII", "VIII", "VIIII", "X", "XI", "XII", "XIII")[int(rang)]
    e, x, r = 0.036, 0.0, []
    for s in romain:
        w = {"I": 0.0, "V": 0.15, "X": 0.15}[s]
        y = h / 2
        for a, b in {"I": (((0, -y), (0, y)),), "V": (((0, -y), (w / 2, y)), ((w, -y), (w / 2, y))), "X": (((0, -y), (w, y)), ((w, -y), (0, y)))}[s]:
            r.append(LineString([(x + a[0], a[1]), (x + b[0], b[1])]).buffer(e / 2, cap_style="flat"))
        for u in ({0.0} if s == "I" else {0.0, w}):         # l'empattement
            r.append(LineString([(x + u - 0.032, -y), (x + u + 0.032, -y)]).buffer(0.009, cap_style="square"))
        for u in ({0.0} if s == "I" else {w / 2} if s == "V" else {0.0, w}):
            r.append(LineString([(x + u - 0.032, y), (x + u + 0.032, y)]).buffer(0.009, cap_style="square"))
        x += w + 0.092
    g = union_all(r)
    return _bouge(g, -(x - 0.092) / 2, 0)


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
            bernique(m, (g * (x + 0.004), 0, 0), g, d)
    return m


def tournage_x(m, profil, matiere, cotes, o, sens=1, c=(0.55, 0.15, 0.6, 0.0), section=None):
    """Un tournage dont l'axe est X. `profil` : (rayon, abscisse), de l'intérieur vers le bout."""
    q = Maille()
    tournage(q, profil, matiere, cotes=cotes, c=c, section=section)
    r = np.array([[0, 0, 1.0 * sens, o[0]], [0, 1.0 * sens, 0, o[1]], [-1.0, 0, 0, o[2]], [0, 0, 0, 1]])
    m.joint(q, r)


def bernique(m, o, sens, d=0, r=0.062):
    """Le bout de la hampe : une bernique de cuivre, seize côtes, un peu de travers."""
    cotes = (32, 14, 7)[min(d, 2)]
    a = np.linspace(0, 2 * np.pi, cotes, endpoint=False)
    section = (lambda a: 1 + 0.07 * np.cos(16 * a)) if d == 0 else None
    tournage_x(m, [(0.030, -0.010), (r * 0.98, -0.006), (r, 0.004), (r * 0.86, 0.020), (r * 0.55, 0.044), (r * 0.20, 0.060), (0.0, 0.064)], "Cuivre", cotes, o, sens, (0.5, 0.25, 0.65, 0), section)


def chainette(m, a, b, d=0, r=0.0075, long=0.062, matiere="Fer", mou=0.0):
    """Des maillons vrais entre deux points, un sur deux tourné d'un quart de tour. Chacun tient dans le précédent."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    if d >= 2:
        balayage(m, [a, b], r * 1.5, matiere, cotes=4, c=(0.45, 0.3, 0.5, 0))
        return
    from .formes import courbe
    pas = long - 2.0 * r * 1.10
    total = np.linalg.norm(b - a)
    q = courbe([a, (a + b) / 2 - (0, 0, mou), b], 40) if mou else np.linspace(a, b, 40)
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))])
    n = max(1, int(round(s[-1] / pas)))
    for k in range(n):
        u = (k + 0.5) / n * s[-1]
        c = np.array([np.interp(u, s, q[:, i]) for i in range(3)])
        t = np.array([np.interp(min(u + 0.01, s[-1]), s, q[:, i]) - np.interp(max(u - 0.01, 0), s, q[:, i]) for i in range(3)])
        t /= np.linalg.norm(t)
        h = np.array([1.0, 0, 0]) if abs(t[0]) < 0.8 else np.array([0, 1.0, 0])
        v = h - t * (h @ t); v /= np.linalg.norm(v)
        w = np.cross(t, v)
        if k % 2:
            v, w = w, v
        an = np.linspace(0, 2 * np.pi, (13, 9)[d])
        demi = max(s[-1] / n, 1e-6) / 2 + r * 1.10
        droit = np.sign(np.cos(an)) * np.maximum(np.abs(np.cos(an)) - 0.0, 0)
        p = c + np.outer(np.sign(np.sin(an)) * (demi - 0.021) + np.sin(an) * 0.0 + np.where(np.abs(np.sin(an)) > 1e-6, 0, 0), t) * 0
        lar = long * 0.33 - r
        x = lar * np.cos(an)
        y = np.where(np.sin(an) >= 0, 1, -1) * np.maximum(demi - r - lar, 0) * (np.abs(np.sin(an)) > 1e-3) + lar * np.sin(an)
        p = c + np.outer(x, v) + np.outer(y, t)
        balayage(m, p[:-1], r, matiere, cotes=(6, 4)[d], ferme=True, c=(0.45, 0.25, 0.55, 0))


def potence(m, x, d=0, avance=0.30, haut=0.0):
    """La ferrure de mur : une platine à quatre clous, un bras de fer forgé, un crochet où repose la hampe. Le mur est en y = avance."""
    from .formes import boite, courbe
    boite(m, (0.11, 0.016, 0.24), "Fer", o=(x, avance - 0.008, haut + 0.02), biseau=0.004, d=d, ton=0.45)
    if d < 2:
        for u in (-0.034, 0.034):
            for v in (-0.085, 0.095):
                tournage(m, [(0.012, 0.0), (0.0115, 0.004), (0.007, 0.009), (0.0, 0.011)], "Fer", cotes=(8, 5)[d], c=(0.55, 0.1, 0.8, 0)) if False else _clou(m, (x + u, avance - 0.016, haut + 0.02 + v), 0.012, d)
    q = courbe([(x, avance - 0.012, haut - 0.045), (x, avance * 0.60, haut - 0.115), (x, 0.055, haut - HAMPE - 0.036), (x, 0.0, haut - HAMPE - 0.017), (x, -0.045, haut - 0.030), (x, -0.062, haut + 0.012), (x, -0.050, haut + 0.040)], (22, 11, 6, 4)[d])
    balayage(m, q, np.interp(np.linspace(0, 1, len(q)), [0, 0.7, 1], [0.0155, 0.0135, 0.0065]), "Fer", cotes=(8, 6, 4, 3)[d], c=(0.45, 0.2, 0.55, 0))
    if d < 3:
        q = courbe([(x, avance - 0.012, haut + 0.09), (x, avance * 0.72, haut + 0.045), (x, avance * 0.45, haut - 0.080)], (12, 6, 4)[d])
        balayage(m, q, 0.0095, "Fer", cotes=(7, 5, 3)[d], c=(0.45, 0.2, 0.55, 0))


def _clou(m, o, r, d=0, matiere="Fer", vers=(0, -1, 0)):
    """Une tête de clou forgée, tournée vers la pièce."""
    n = np.asarray(vers, float)
    u = np.cross(n, (0.0, 0, 1)) if abs(n[2]) < 0.9 else np.array([1.0, 0, 0])
    u /= np.linalg.norm(u)
    v = np.cross(n, u)
    k = (8, 5, 4, 4)[d]
    a = np.arange(k) / k * 2 * np.pi
    pts, nn = [], []
    for ray, h, i in ((r, 0.0, 0.2), (r * 0.92, r * 0.38, 0.6)):
        e = np.outer(np.cos(a), u) + np.outer(np.sin(a), v)
        pts.append(np.asarray(o) + e * ray + n * h); nn.append(e * (1 - i) + n * i)
    pts.append(np.asarray(o)[None] + n * r * 0.68); nn.append(n[None])
    p, nn = np.concatenate(pts), np.concatenate(nn)
    j = np.arange(k); jj = (j + 1) % k
    t = np.concatenate([np.stack([j, jj, jj + k], 1), np.stack([j, jj + k, j + k], 1), np.stack([j + k, jj + k, 0 * j + 2 * k], 1)])
    nn /= np.linalg.norm(nn, axis=1, keepdims=True)
    m.ajoute(p, accorde(p, t, nn), p[:, (0, 2)], matiere, n=nn, c=np.tile((0.55, 0.1, 0.75, 0), (len(p), 1)))
