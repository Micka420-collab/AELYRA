"""Les coiffures : des milliers de brins longs qui suivent le crâne, se superposent et se rassemblent.

Un brin parti de loin passe au-dessus de ceux qu'il croise : c'est ce qui donne l'épaisseur sans calcul de
chocs. Le crâne est lu comme un rayon selon la direction, donc aucun brin ne peut passer dessous.
"""
from __future__ import annotations

import numpy as np
from scipy.ndimage import gaussian_filter, map_coordinates

from .peau import fbm
from .poils import Brins, Cuir, _unit, pousse
from .visage import lisse

CENTRE = np.array([0.0, -.8, 5.5])
# hauteur de la lisière selon l'angle : 0 devant, 180 derrière
LISIERE = np.array([(0, 10.45), (14, 10.75), (28, 11.15), (38, 11.05), (48, 9.9), (55, 8.3), (60, 6.9), (64, 5.0), (67, 2.6), (70, 2.2), (72.5, 6.9), (84, 7.2),
                    (96, 6.9), (104, 5.0), (111, 1.6), (120, -2.6), (135, -4.3), (155, -5.1), (180, -5.5)])


def _angle(p):
    return np.degrees(np.arctan2(np.abs(p[..., 0]), -(p[..., 1] + 1.0)))


class Crane:
    """Le crâne vu du centre : un rayon pour chaque direction, sans les oreilles."""

    def __init__(self, V, w, pas=1.0):
        import embreex.mesh_construction as mc
        import embreex.rtcore_scene as rs

        f = V.f[:11144]
        t = np.concatenate([f[:, [0, 1, 2]], f[f[:, 3] >= 0][:, [0, 2, 3]]])
        p = V.v0
        # l'oreille : ce qui dépasse du côté de la tête
        ore = (np.abs(p[:, 0]) > 7.35) & (p[:, 2] > -1.5) & (p[:, 2] < 9.0) & (p[:, 1] > -4.9) & (p[:, 1] < 2.5)
        t = t[~ore[t].any(1)]
        sc = rs.EmbreeScene()
        self._m = mc.TriangleMesh(sc, np.asarray(w, np.float32)[t])
        self.n = (int(180 / pas) + 1, int(360 / pas))
        th = np.radians(np.linspace(0, 180, self.n[0]))
        ph = np.radians(np.arange(self.n[1]) * pas)
        d = np.stack([np.sin(th)[:, None] * np.sin(ph), -np.sin(th)[:, None] * np.cos(ph), np.cos(th)[:, None] * np.ones_like(ph)], -1).reshape(-1, 3)
        r = sc.run(np.repeat(CENTRE[None].astype(np.float32), len(d), 0), d.astype(np.float32), output=1)
        R = np.where(r["primID"] >= 0, r["tfar"], np.nan).reshape(self.n)
        # bouche les oreilles et le bas du cou de proche en proche
        plein = np.isfinite(R)
        a = np.where(plein, R, 0)
        for s in (1.0, 2, 4, 8, 16):
            num = gaussian_filter(a * plein, (s, s), mode=("nearest", "wrap"))
            den = gaussian_filter(plein.astype(float), (s, s), mode=("nearest", "wrap"))
            g = (den > .02) & ~plein
            a[g] = num[g] / den[g]
            plein |= g
        a[~plein] = np.nanmean(R)
        self.R = gaussian_filter(a, (.8, .8), mode=("nearest", "wrap"))
        self.pas = pas

    def rayon(self, d):
        th = np.degrees(np.arccos(np.clip(d[..., 2], -1, 1))) / self.pas
        ph = (np.degrees(np.arctan2(d[..., 0], -d[..., 1])) % 360) / self.pas
        return map_coordinates(self.R, [th, ph], order=1, mode="grid-wrap")

    def dehors(self, p, marge=.06):
        """Repousse les points qui seraient sous la peau."""
        q = p - CENTRE
        r = np.linalg.norm(q, axis=-1)
        d = q / r[..., None]
        m = self.rayon(d) + marge
        return CENTRE + d * np.maximum(r, m)[..., None]


def _tourne(d0, d1, t):
    """Interpolation sur la sphère, de d0 à d1."""
    c = np.clip((d0 * d1).sum(-1), -1, 1)
    a = np.arccos(c)[:, None]
    s = np.maximum(np.sin(a), 1e-6)
    return (np.sin((1 - t) * a) / s)[..., None] * d0[:, None] + (np.sin(t * a) / s)[..., None] * d1[:, None]


class Cheveux:
    def __init__(self, V, w, graine=40):
        self.V, self.w, self.graine = V, np.asarray(w, float), graine
        self.crane = Crane(V, w)
        self.cuirs = [Cuir(V, w, "visage"), Cuir(V, w, "crane")]

    def lisiere(self, p0, recul=0.0, flou=.9):
        """Part de cheveu en un point de la tête moyenne : 0 sur la peau nue, 1 dans la chevelure."""
        a = _angle(p0)
        h = np.interp(a, LISIERE[:, 0], LISIERE[:, 1]) + recul * np.exp(-((a - 32) / 16) ** 2)
        h = h + .55 * fbm(p0, .9, 3, self.graine + 1) + .35 * fbm(p0, 2.6, 2, self.graine + 2)
        d = (p0[:, 2] - h) * np.where(a < 50, .8, np.where(a < 74, .55, 1.0))
        # l'oreille reste nue
        ore = (np.abs(p0[:, 0]) > 7.55) & (p0[:, 2] < 8.6) & (p0[:, 2] > -2) & (p0[:, 1] > -4.3) & (p0[:, 1] < 1.9)
        return np.where(ore, 0, lisse(d, -.12, flou))

    def racines(self, par_cm2, rng, recul=0.0, flou=.9):
        """Racines sur tout le cuir chevelu : point, normale, triangle, poids, tuile."""
        P, N, T, B, D0 = [], [], [], [], []
        for k, c in enumerate(self.cuirs):
            n = rng.poisson(c.aire * par_cm2)
            t = np.repeat(np.arange(len(n)), n)
            r, s = np.sqrt(rng.random(len(t))), rng.random(len(t))
            b = np.column_stack([1 - r, r * (1 - s), r * s])
            p0 = (self.V.v0[c.t[t]] * b[..., None]).sum(1)
            g = (p0[:, 2] > -7) & (rng.random(len(t)) < self.lisiere(p0, recul, flou))
            p, nn = c.pose(t[g], b[g])
            P.append(p), N.append(nn), T.append(t[g] + k * 10 ** 6), B.append(b[g]), D0.append(p0[g])
        return tuple(np.concatenate(x) for x in (P, N, T, B, D0))

    # ---- les cheveux tirés vers un nœud ------------------------------------------------------
    def nouees(self, par_cm2=88, epaisseur=1.55, noeud=(0.0, 9.4, 5.6), recul=.35, bas=-7.6, k=40, grosseur=1.0):
        """Cheveux tirés en arrière et noués, ceux de la nuque laissés libres. Rend (dessus, nuque, fous, cordon)."""
        rng = np.random.default_rng(self.graine + 5)
        p, n, t, b, p0 = self.racines(par_cm2, rng, recul)
        a = _angle(p0)
        K = np.asarray(noeud, float)
        q = K - CENTRE
        dK = q / np.linalg.norm(q)
        K = CENTRE + dK * (self.crane.rayon(dK[None])[0] + .75)
        limite = np.interp(a, [0, 84, 100, 130, 180], [-9, -9, 7.0, 4.4, 3.3]) + .7 * fbm(p0, .7, 2, self.graine + 9)
        haut = p0[:, 2] > limite
        tout = []
        d0 = _unit(p - CENTRE)

        # 1. tirés vers le nœud
        i = np.flatnonzero(haut)
        m = self._meches(d0[i], 150, rng)
        u = np.linspace(0, 1, k)
        e = u ** .92
        D = _tourne(d0[i], np.broadcast_to(dK, (len(i), 3)), np.broadcast_to(e, (len(i), k)))
        A0 = np.arccos(np.clip((d0[i] * dK).sum(1), -1, 1))
        # la mèche ondule un peu, d'un seul tenant
        cote = _unit(np.cross(D, np.broadcast_to(dK, D.shape)))
        graine_m = rng.random((m.max() + 1, 4))
        g = graine_m[m]
        onde = (.046 * np.sin(6.28 * (g[:, :1] + e[None] * (1.1 + g[:, 1:2]))) + .020 * np.sin(6.28 * (g[:, 2:3] + e[None] * 2.3))) * np.sin(np.pi * e)[None] ** .8
        # au-dessus du front, la mèche part d'abord vers le haut
        D = _unit(D + onde[..., None] * cote)
        r0 = np.linalg.norm(p[i] - CENTRE, axis=1)
        fait = 1 - np.exp(-(A0[:, None] * e[None]) / .30)
        h = epaisseur * np.interp(np.degrees(A0), [0, 40, 80, 130], [.22, .50, .78, 1.0])
        alea = rng.random(len(i))
        O = h[:, None] * fait * (.25 + .75 * alea[:, None]) * (1 + .75 * (g[:, 3:4] - .5))
        O *= 1 - .45 * lisse(e, .72, 1.0)[None]
        R = self.crane.rayon(D) + O + .03
        R[:, 0] = r0 - .03
        R[:, 1] = np.maximum(R[:, 1], r0 + .04)
        X = CENTRE + D * R[..., None]
        # chaque brin se resserre sur l'axe de sa mèche, sans s'y confondre
        X = self._serre(X, m, e, .55, rng)
        X = self._frise(X, .050, 2.6, rng)
        # arrivée au lien : les brins se rangent dans un disque
        arr = lisse(e, .80, 1.0)[None, :, None]
        ax1 = _unit(np.cross([0, 0, 1.0], dK))
        ax2 = np.cross(dK, ax1)
        v = X[:, -2] - K
        v -= (v @ dK)[:, None] * dK
        phi = np.arctan2(v @ ax2, v @ ax1) + rng.normal(0, .25, len(i))
        rho = .62 * grosseur * np.sqrt(rng.random(len(i)) * .8 + .2)
        lien = K + rho[:, None] * (np.cos(phi)[:, None] * ax1 + np.sin(phi)[:, None] * ax2)
        X = X * (1 - arr) + lien[:, None] * arr
        X[:, 1:] = self.crane.dehors(X[:, 1:], .04)
        C = self._chignon(K, dK, ax1, ax2, phi, rho / .62, k, rng, grosseur)
        X = np.concatenate([X, C], 1)
        r = Brins(X, rng.uniform(.0044, .0062, len(i)), .55, t[i], b[i], m)
        tout.append(r)

        # 2. la nuque, libre
        j = np.flatnonzero(~haut)
        tout.append(self._tombe(p[j], n[j], t[j], b[j], rng, bas, 26))

        # 3. cheveux fous et duvet de la lisière
        tout.append(self._fous(X, r, rng))
        tout.append(self._duvet(rng, recul, dK))
        self.noeud, self.axe = K, dK
        return tout

    def _meches(self, d, nb, rng):
        from scipy.spatial import cKDTree

        c = d[rng.choice(len(d), min(nb, len(d)), replace=False)]
        return cKDTree(c).query(d + rng.normal(0, .035, d.shape))[1]

    def _serre(self, X, m, e, force, rng):
        s = np.zeros((m.max() + 1, *X.shape[1:]))
        np.add.at(s, m, X)
        s /= np.maximum(np.bincount(m, minlength=len(s)), 1)[:, None, None]
        f = force * lisse(e, .05, .8)[None, :, None] * (1 - .6 * rng.random(len(X)) ** 2)[:, None, None]
        return X + (s[m] - X) * f

    def _frise(self, X, ampleur, ondes, rng):
        """Chaque brin garde sa petite ondulation : sans elle la lumière fait des bandes nettes."""
        N, k = X.shape[:2]
        u = np.linspace(0, 1, k)
        d = _unit(np.cross(np.gradient(X, axis=1), X - CENTRE))
        a = ampleur * rng.gamma(1.6, .6, (N, 1))
        s = np.sin(6.28 * (rng.random((N, 1)) + u[None] * ondes * rng.uniform(.5, 1.5, (N, 1)))) + .5 * np.sin(6.28 * (rng.random((N, 1)) + u[None] * ondes * 2.3))
        return X + d * (a * s * np.sin(np.pi * np.clip(u * .9 + .02, 0, 1))[None] ** .7)[..., None]

    def _chignon(self, K, n, a, b, phi, rho, k, rng, gros):
        """La torsade enroulée : un tour et demi autour de l'axe du nœud, le bout rentré."""
        N = len(phi)
        u = np.linspace(0, 1, k + 1)[1:]
        tours = 1.45
        th = 2 * np.pi * tours * u + .6
        entre = lisse(u, 0, .16)
        R = (1.28 * gros * entre) * (1 - .62 * lisse(u, .78, 1.0))
        H = .55 + .95 * entre * gros + .30 * np.sin(np.pi * u) - .25 * lisse(u, .8, 1)
        cx = K + n * H[:, None] + R[:, None] * (np.cos(th)[:, None] * a + np.sin(th)[:, None] * b)
        t = np.gradient(cx, axis=0)
        t = _unit(t)
        rad = _unit(np.cos(th)[:, None] * a + np.sin(th)[:, None] * b)
        bi = _unit(np.cross(t, rad))
        rad = np.cross(bi, t)
        vrille = phi[:, None] + 2 * np.pi * 1.6 * u[None] + rng.normal(0, .10, (N, 1))
        ep = (.62 + .36 * np.sin(np.pi * np.clip(u * 1.05, 0, 1)) ** .6) * gros * (1 - .25 * lisse(u, .85, 1))
        r = rho[:, None] * ep[None] * (1 + .10 * np.sin(vrille * 5 + 9 * u[None]))
        X = cx[None] + r[..., None] * (np.cos(vrille)[..., None] * rad[None] + np.sin(vrille)[..., None] * bi[None])
        # quelques brins s'échappent
        fou = rng.random(N) < .05
        X[fou] += (_unit(rng.normal(size=(fou.sum(), 3))) * rng.uniform(.15, .6, (fou.sum(), 1)))[:, None] * (np.sin(np.pi * u) ** 2)[None, :, None]
        bout = rng.random(N) < .10
        X[bout] += (_unit(X[bout, -1] - K + rng.normal(0, .8, (bout.sum(), 3))) * rng.uniform(.3, 1.5, (bout.sum(), 1)))[:, None] * (lisse(u, .80, 1) ** 1.5)[None, :, None]
        return X

    def _tombe(self, p, n, t, b, rng, bas, k):
        """Cheveux libres de la nuque : ils suivent le cou et s'en écartent un peu au bout."""
        N = len(p)
        m = self._meches(_unit(p - CENTRE), 70, rng)
        g = rng.random((m.max() + 1, 4))[m]
        fin = bas + rng.normal(0, .55, N) + 2.6 * (g[:, 3] - .35) + 3.0 * rng.random(N) ** 4
        X = np.zeros((N, k, 3))
        X[:, 0] = p - .03 * n
        x = p + .04 * n
        couche = .15 + 1.05 * rng.random(N) * lisse(p[:, 2], bas, 4) * (.6 + .8 * g[:, 2])
        long = np.maximum(p[:, 2] - fin, 1.2)
        pas = long / (k - 1)
        d = _unit(n * .8 + np.array([0, .25, -.6]))
        for i in range(1, k):
            s = i / (k - 1)
            vise = np.column_stack([-.16 * p[:, 0] / 6 + .16 * np.sin(6.28 * (g[:, 0] + s * (1 + g[:, 1]))), np.full(N, .05 + .30 * s ** 3), np.full(N, -1.0)])
            d = _unit(.55 * d + .45 * _unit(vise))
            x = x + d * pas[:, None] * 1.04
            q = x - CENTRE
            r = np.linalg.norm(q, axis=1)
            dr = q / r[:, None]
            plan = self.crane.rayon(dr) + couche * (1 - np.exp(-s * 5)) + .05 + .35 * s ** 2 * g[:, 2]
            x = CENTRE + dr * (np.maximum(r, plan) * .75 + plan * .25)[:, None]
            X[:, i] = x
        X = self._serre(X, m, np.linspace(0, 1, k), .55, rng)
        X = self._frise(X, .11, 1.7, rng)
        X[:, 1:] = self.crane.dehors(X[:, 1:], .05)
        return Brins(X, rng.uniform(.0044, .0060, N), .25, t, b, m)

    def _fous(self, X, r, rng, part=.022):
        """Quelques cheveux sortent de la masse et attrapent la lumière."""
        i = rng.choice(len(X), int(len(X) * part), replace=False)
        k = X.shape[1]
        u = np.linspace(0, 1, k)
        d = _unit(X[i] - CENTRE)
        a = rng.uniform(.08, .55, len(i))[:, None] * np.sin(np.pi * np.clip(u * 1.9, 0, 1))[None] ** 1.3
        l = .25 * np.sin(6.28 * (rng.random(len(i))[:, None] + u[None] * rng.uniform(1, 3, len(i))[:, None])) * np.sin(np.pi * np.clip(u * 1.9, 0, 1))[None]
        Y = X[i] + d * a[..., None] + _unit(np.cross(d, [0, 0, 1.0])) * l[..., None]
        return Brins(Y, rng.uniform(.0030, .0042, len(i)), .4, r.tri[i], r.bary[i], np.zeros(len(i), int))

    def _duvet(self, rng, recul, dK):
        """Petits cheveux de la lisière, trop courts pour aller au nœud."""
        c = self.cuirs[0]
        n = rng.poisson(c.aire * 46)
        t = np.repeat(np.arange(len(n)), n)
        r, s = np.sqrt(rng.random(len(t))), rng.random(len(t))
        b = np.column_stack([1 - r, r * (1 - s), r * s])
        p0 = (self.V.v0[c.t[t]] * b[..., None]).sum(1)
        m = self.lisiere(p0, recul, .9)
        pres = self.lisiere(p0 + np.array([0, 0, .45]), recul, .9)
        g = (rng.random(len(t)) < .9 * np.clip(pres * 1.2, 0, 1) * (1 - lisse(m, .55, 1))) & (p0[:, 2] > 3.5)
        p, nn = c.pose(t[g], b[g])
        d = dK - (nn @ dK)[:, None] * nn
        d = _unit(_unit(d) + rng.normal(0, .28, d.shape))
        d = _unit(d - (d * nn).sum(1, keepdims=True) * nn)
        L = rng.uniform(.5, 2.4, len(p)) * (.5 + .5 * m[g])
        X = pousse(p, nn, d, L, np.full(len(p), .42), np.full(len(p), .06), 8, .03, rng.normal(0, .35, len(p)), rng, .05)
        X[:, 1:] = self.crane.dehors(X[:, 1:], .03)
        return Brins(X, rng.uniform(.0026, .0038, len(p)), .2, t[g], b[g], np.zeros(len(p), int))
