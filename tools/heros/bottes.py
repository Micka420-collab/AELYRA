"""Les bottes : une forme tirée du pied, la tige de cuir dessus, la semelle dessous, le revers et le laçage.

Repère de travail, par pied : x vers le dehors, y vers la pointe, z vers le haut, origine sous la cheville.
"""
from __future__ import annotations

import numpy as np
from personnages.bruits import cretes, fbm
from personnages.maillage import Contour, Maillage, Surface, SurfaceGrille, courbe, interpole, unitaire
from personnages.pieces import Leger, Plaque
from scipy.ndimage import distance_transform_edt, gaussian_filter, gaussian_filter1d

from .couture import Obstacle
from .patrons import triangles
from .visage import lisse

HAUT = 38.6  # bord de la tige
SEMELLE, TALON = 1.0, 2.3  # hauteur du dessous du pied, à l'avant et au talon


class Forme:
    """Le volume chaussant : le pied du corps, ses creux comblés, posé sur une semelle plate."""

    PAS = .35

    def __init__(self, corps, cote="l"):
        sq = corps.sq
        s = self.s = 1 if cote == "l" else -1
        o = sq[f"foot_{cote}"] * [1, 1, 0]
        av = (sq[f"ball_{cote}"] - sq[f"foot_{cote}"]) * [1, 1, 0]
        self.boule = float(np.linalg.norm(av))
        av /= self.boule
        self.o = o
        self.M = np.array([np.array([-av[1], av[0], 0]) * (1 if -av[1] * s > 0 else -1), av, [0, 0, 1.0]])  # lignes : x, y, z du pied
        t = triangles(corps.f)
        g = corps.v[t].mean(1)
        t = t[(g[:, 0] * s > 1) & (g[:, 2] < 62)]
        if np.linalg.det(self.M) < 0:
            t = t[:, ::-1]
        v = (corps.v - o) @ self.M.T
        b = self.boule
        y = v[:, 1]
        v[:, 1] = np.where(y > b, b + (y - b) * 1.10, y)
        bout = lisse(y, b - 2, b + 6)
        v[:, 0] *= 1 + .05 * bout
        # un bout de botte est plus haut que les orteils qu'il abrite
        v[:, 2] += bout * (.8 + .30 * np.clip(v[:, 2], 0, 6))
        bas, haut = np.array([-9.0, -12, -2]), np.array([11.0, b + 17, 48])
        d = Obstacle([(v, t)], self.PAS, bas=bas, haut=haut).d
        self.peau = d
        R = 2.6
        m = d < R
        e = np.where(m, -distance_transform_edt(m), distance_transform_edt(~m)) * self.PAS + R
        # loin des creux, garder la distance exacte
        d = np.where(d - e < .30, d, e)
        d = gaussian_filter(d, (1.2, 1.2, 1.2), mode="nearest")
        ax = [bas[k] + np.arange(d.shape[k]) * self.PAS for k in range(3)]
        self.ax = ax
        zs = self.dessous(ax[1])
        plan = zs[None, :, None] - ax[2][None, None, :]
        k = .5
        self.d = (k * np.logaddexp(d / k, plan / k)).astype(np.float32)
        self.bas = bas
        self._centres()

    def dessous(self, y):
        """Hauteur du dessous du pied : talon, cambrure, avant, pointe un peu relevée."""
        y = np.asarray(y, float)
        return TALON + (SEMELLE - TALON) * lisse(y, 1.0, self.boule - 1.5) + .35 * lisse(y, self.boule + 1.5, self.boule + 9) ** 2

    def champ(self):
        r = object.__new__(Obstacle)
        r.d, r.bas, r.pas, r.n = self.d, self.bas, self.PAS, np.array(self.d.shape)
        return r

    def monde(self, p):
        return np.asarray(p) @ self.M + self.o

    def _centres(self):
        d, ax = self.d, self.ax
        plein = d < -.3
        z = np.arange(13.0, 46.5, .5)
        k = np.round((z - self.bas[2]) / self.PAS).astype(int)
        c = []
        for i in k:
            x, y = np.nonzero(plein[:, :, i])
            c.append([ax[0][x].mean(), ax[1][y].mean()])
        c = gaussian_filter1d(np.array(c), 5, axis=0, mode="nearest")
        tige = np.column_stack([c, z])[::-1]
        x, y, _ = np.nonzero(plein)
        self.pointe = float(ax[1][y].max())
        self.arriere = float(ax[1][y].min())
        yy = np.arange(self.boule * .55, self.pointe - 2.6, .5)
        mx = [ax[0][x[np.abs(ax[1][y] - q) < .4]].mean() for q in yy]
        mx = gaussian_filter1d(np.array(mx), 4, mode="nearest")
        pied = np.column_stack([mx, yy, np.interp(yy, [yy[0], yy[-1]], [4.3, 2.9])])
        a, b = tige[-1], pied[0]
        u = np.linspace(0, 1, 24)[1:-1, None]
        coin = np.array([a[0], a[1] + .3, 4.2])
        arc = (1 - u) ** 2 * a + 2 * u * (1 - u) * coin + u ** 2 * b
        bout = pied[-1]
        w = np.radians(np.linspace(0, 90, 14))[1:, None]
        r = 1.9
        nez = bout + [0, 1, 0] * np.sin(w) * r + [0, 0, -1] * (1 - np.cos(w)) * r
        l = np.vstack([tige, arc, pied, nez, nez[-1] + [[0, 0, -.6], [0, 0, -1.2]]])
        q = np.r_[0, np.cumsum(np.linalg.norm(np.diff(l, axis=0), axis=1))]
        g = np.arange(0, q[-1], .25)
        c = np.column_stack([np.interp(g, q, l[:, k]) for k in range(3)])
        c = gaussian_filter1d(c, 4, axis=0, mode="nearest")
        T = unitaire(np.gradient(c, axis=0))
        lat = np.array([1.0, 0, 0])
        e2 = unitaire(lat - (T @ lat)[:, None] * T)
        self.q, self.c, self.T, self.e2, self.e1 = g, c, T, e2, np.cross(e2, T)

    def rayons(self, a, t, ecart):
        """Points de la surface à `ecart` de la forme : a autour (0 devant puis dessus), t le long du pied."""
        lit = lambda x: np.column_stack([np.interp(t, self.q, x[:, k]) for k in range(3)])
        c, e1, e2 = lit(self.c), unitaire(lit(self.e1)), unitaire(lit(self.e2))
        d = np.cos(a)[:, None] * e1 + np.sin(a)[:, None] * e2
        F = self.champ()
        r = np.arange(.4, 15.0, .25)
        D = F.lit((c[:, None] + r[None, :, None] * d[:, None]).reshape(-1, 3))[0].reshape(len(a), -1) - np.broadcast_to(ecart, (len(a),))[:, None]
        k = np.argmax(D > 0, axis=1)
        k = np.where((D > 0).any(1), np.maximum(k, 1), len(r) - 1)
        i = np.arange(len(a))
        d0, d1 = D[i, k - 1], D[i, k]
        w = np.clip(-d0 / np.where(np.abs(d1 - d0) < 1e-6, 1, d1 - d0), 0, 1)
        return c + d * (r[k - 1] + w * .25)[:, None]


def tige(F: Forme):
    """Surface du cuir, (u, v) en centimètres : u autour, v depuis le haut de la tige jusqu'à la pointe."""
    zt = F.c[:, 2]
    t0 = float(np.interp(-HAUT, -zt[: len(zt) // 2], F.q[: len(zt) // 2]))
    t = np.arange(t0 - 1.5, F.q[-1], .5)
    a = np.linspace(-np.pi, np.pi, 145)
    A, Tt = np.meshgrid(a, t, indexing="ij")
    z = np.interp(Tt, F.q, zt)
    ecart = .34 + .55 * lisse(z, 9, 24) + .35 * lisse(z, 24, 38)
    P = F.rayons(A.ravel(), Tt.ravel(), ecart.ravel()).reshape(len(a), len(t), 3)
    # le cuir ne suit pas chaque muscle : lissé, et fermé sur lui-même
    B = np.concatenate([P[-9:-1], P, P[1:9]])
    B = gaussian_filter(B, (2.2, 1.6, 0), mode="nearest")
    P = B[8:-8]
    P[0] = P[-1] = .5 * (P[0] + P[-1])
    R = np.linalg.norm(np.diff(P, axis=0), axis=2).sum(0) / (2 * np.pi)
    R = gaussian_filter1d(np.minimum(R, np.median(R) * 1.25), 3, mode="nearest")
    v0 = t0
    grille_ = SurfaceGrille(np.concatenate([P[-7:-1], P, P[1:7]]), a[0] - 6 * (a[1] - a[0]), t[0] - v0, a[1] - a[0], .5)

    def f(u, v):
        return grille_.P(np.asarray(u) / np.interp(v, t - v0, R), v)

    return Surface(f), (lambda v: np.interp(v, t - v0, R)), float(t[-1] - v0)


def contour_tige(F, S, R, fin):
    """Bord du cuir : le haut, la couture arrière, puis la ligne où la tige rejoint la semelle, tout autour du pied."""
    a = np.radians(np.linspace(-180, 180, 1441))
    v = np.arange(0, fin, .1)
    bout = np.full(len(a), fin)
    for k in range(0, len(a), 120):
        A, V = np.meshgrid(a[k:k + 120], v, indexing="ij")
        p = S.P((A * R(V)).ravel(), V.ravel())
        sous = (p[:, 2] < F.dessous(p[:, 1]) + .22).reshape(A.shape)
        bout[k:k + 120] = np.where(sous.any(1), v[sous.argmax(1)], fin)
    bout = np.minimum(bout, bout[::-1] + 2.5)
    bas = np.column_stack([a * R(bout), bout])
    bas = courbe(bas[np.r_[True, np.linalg.norm(np.diff(bas, axis=0), axis=1) > 1e-6]], .25, ferme=False)
    bas[1:-1] = gaussian_filter1d(bas, 1.6, axis=0, mode="nearest")[1:-1]
    dos = np.arange(bout[-1] - .3, .2, -.3)
    x = np.linspace(np.pi, -np.pi, 60)
    face = np.arange(.3, bout[0] - .1, .3)
    return np.vstack([bas, np.column_stack([np.pi * R(dos), dos]), np.column_stack([x * R(0.0), 0 * x]), np.column_stack([-np.pi * R(face), face])])


# ---- pièces --------------------------------------------------------------------------------------------------------
def _dans(F, S):
    """La même surface, dans le repère du personnage."""
    return Surface(lambda u, v: F.monde(S.P(u, v)), retourne=np.linalg.det(F.M) < 0)


def _ligne(points, pas=.2):
    return courbe(np.array(points, float), pas, ferme=False)


class Botte:
    """Une botte entière : tige, semelle, talon, revers, et le trajet du laçage."""

    EP = .30

    def __init__(self, corps, cote="l", jeu="jambes"):
        from . import teintures

        F = self.F = Forme(corps, cote)
        self.cote, self.jeu = cote, jeu
        self.S, self.R, self.fin = tige(F)
        self.contour = contour_tige(F, self.S, self.R, self.fin)
        self.surface = _dans(F, self.S)
        self.trajet = self._lacet()
        self.cuir, self.cuir_semelle, self.cuir_revers = teintures.cuir_brun, teintures.cuir_semelle, teintures.cuir_revers
        self._arbre = None

    # ---- la tige --------------------------------------------------------------------------------------------------
    def _v(self, z):
        """Abscisse de patron d'une hauteur sur la tige."""
        v = np.arange(0, 34, .5)
        p = self.S.P(np.zeros(len(v)), v)[:, 2]
        return float(np.interp(-z, -p, v))

    def relief(self, u, v, d, s, p):
        from scipy.spatial import cKDTree

        q = (p - self.F.o) @ self.F.M.T  # repère du pied
        a = u / self.R(v)
        b = self.F.boule
        # plis : cheville devant et derrière, tige affaissée, flexion des orteils
        dev = np.exp(-(a / 1.15) ** 2)
        der = np.exp(-((np.abs(a) - np.pi) / .9) ** 2)
        z, y = q[:, 2], q[:, 1]
        cou = np.exp(-((z - 11.2) / 3.6) ** 2)
        travers = cretes(np.column_stack([q[:, 0] * .42, y * .42, z * 1.25]), 2.1, 3, 411)
        slouch = cretes(np.column_stack([q[:, 0] * .55 + z * .25, y * .55, z * .95]), 4.2, 2, 412)
        orteils = np.exp(-((y - b + .5) / 2.2) ** 2) * lisse(z, 1.5, 3.0) * np.exp(-(a / 1.3) ** 2)
        plie = cretes(np.column_stack([q[:, 0] * .3, y * 1.1, z * .3]), 1.5, 3, 413)
        h = .07 * travers * cou * np.maximum(dev, .8 * der) + .05 * slouch * lisse(z, 8, 14) * lisse(z, 36, 27) + .12 * plie * orteils
        h = h + .035 * fbm(p, 2.4, 3, 414) + .012 * cretes(p, .55, 3, 415)
        # pièces rapportées : contrefort et bout, chacun avec deux coutures
        ct = 10.6 - 1.9 * lisse(np.abs(a), 1.75, np.pi) - z
        cote_ = np.abs(a) - (1.72 + .05 * (z - 4))
        dc = np.minimum(ct, cote_ * 4.2)
        db = y - (b + 2.6 - .09 * q[:, 0] ** 2)
        coutures = np.zeros(len(u))
        for dd in (dc, db):
            h = h + .105 * lisse(dd, -.03, .05)
            for e in (.28, .58):
                sillon = np.exp(-((dd - e) / .05) ** 2)
                fil = sillon * lisse(np.abs(np.mod(z * 1.0 + y * .9 + 4 * a * (dd is dc), .42) - .21), .155, .115)
                h = h - .035 * sillon + .05 * fil
                coutures = np.maximum(coutures, fil)
        # le laçage serre le cuir
        if self._arbre is None:
            self._arbre = cKDTree(self.trajet)
        e = self._arbre.query(p, distance_upper_bound=2.5)[0]
        e = np.where(np.isfinite(e), e, 9.0)
        h = h - .17 * np.exp(-(e / .48) ** 2) + .06 * np.exp(-((e - .95) / .35) ** 2)
        creux = np.maximum(np.exp(-(e / .5) ** 2), np.exp(-(np.minimum(np.abs(dc), np.abs(db)) / .09) ** 2))
        m = {"couture": coutures, "creux": creux, "plis": np.clip(-(travers * cou + slouch * .4), 0, 1), "z": z, "bout": lisse(y, b + 3, b + 7)}
        return h, m

    def _plis(self, u, v, d):
        """Grands plis du cuir, repris par la version légère : cheville cassée, tige affaissée."""
        q = self.S.P(u, v)
        a = u / self.R(v)
        z = q[:, 2]
        cou = np.exp(-((z - 11.6) / 3.4) ** 2) * np.maximum(np.exp(-(a / 1.3) ** 2), .8 * np.exp(-((np.abs(a) - np.pi) / 1.0) ** 2))
        g = cretes(np.column_stack([q[:, 0] * .34, q[:, 1] * .34, z]), 3.0, 2, 441)
        s = cretes(np.column_stack([q[:, 0] * .5 + z * .35, q[:, 1] * .5, z * .9]), 6.0, 2, 442)
        return (.34 * g * cou + .30 * s * lisse(z, 9, 15) * lisse(z, 35, 26)) * lisse(d, 0, 2.5)

    def _plaque_tige(self):
        return Plaque(f"botte_tige_{self.cote}", self.surface, Contour(self.contour), self.cuir, self.relief, epaisseur=self.EP, arrondi=.10, pas_bord=1.4, pas_int=1.6,
                      tol_bord=.10, levre=1.2, macro=self._plis, jeu=self.jeu, densite=1.0)

    # ---- dessous ----------------------------------------------------------------------------------------------------
    def _plan(self, marge):
        """Contour de la semelle, vu de dessus : le pied de la tige, élargi de la trépointe."""
        k = self.contour
        p = self.S.P(k[:, 0], k[:, 1])
        p = p[(p[:, 2] < self.F.dessous(p[:, 1]) + 1.2)]
        c = p.mean(0)
        an = np.arctan2(p[:, 0] - c[0], p[:, 1] - c[1])
        # rayon par direction autour de deux foyers : un pied est trop long pour un seul
        g = np.linspace(-np.pi, np.pi, 181)[:-1]
        o = np.argsort(an)
        r = np.interp(g, np.r_[an[o] - 2 * np.pi, an[o], an[o] + 2 * np.pi], np.tile(np.linalg.norm((p - c)[o, :2], axis=1), 3))
        q = np.column_stack([c[0] + r * np.sin(g), c[1] + r * np.cos(g)])
        q = courbe(q[::3], .25)
        q = gaussian_filter1d(q, 2.5, axis=0, mode="wrap")
        t = unitaire(np.roll(q, -1, 0) - np.roll(q, 1, 0))
        n = np.column_stack([t[:, 1], -t[:, 0]])
        if ((q - q.mean(0)) * n).sum(1).mean() < 0:
            n = -n
        return q + n * marge

    def _sous(self, nom, contour, haut, ep, relief, **kw):
        F = self.F
        S = Surface(lambda u, v: F.monde(np.stack([np.asarray(u, float), np.asarray(v, float), haut(np.asarray(v, float)) - ep / 2], -1)), retourne=np.linalg.det(F.M) < 0)
        return Plaque(f"{nom}_{self.cote}", S, Contour(contour), self.cuir_semelle, relief, epaisseur=ep, arrondi=.12, pas_bord=1.7, pas_int=6.0, tol_bord=.08, revers="plein", jeu=self.jeu,
                      densite=.8, **kw)

    def _semelle(self):
        k = self._plan(.42)

        def relief(u, v, d, s, p):
            sillon = np.exp(-((d - .20) / .05) ** 2)
            fil = sillon * lisse(np.abs(np.mod(s, .55) - .275), .20, .15)
            h = -.04 * sillon + .055 * fil + .02 * fbm(p, .8, 3, 421)
            return h, {"couture": fil, "creux": .7 * sillon, "z": p[:, 2]}

        return self._sous("botte_semelle", k, lambda y: self.F.dessous(y) + .06, 1.0, relief)

    def _talon(self):
        k = self._plan(.30)
        k = k[k[:, 1] < .9]
        y = k[:, 1].max()
        bord = k[np.argsort(np.arctan2(k[:, 0] - k[:, 0].mean(), -(k[:, 1] - y)))]
        # face avant légèrement creusée
        x0, x1 = bord[0, 0], bord[-1, 0]
        av = np.column_stack([np.linspace(x1, x0, 14)[1:-1], y - .55 * np.sin(np.linspace(0, np.pi, 14))[1:-1]])

        def relief(u, v, d, s, p):
            z = p[:, 2]
            return .03 * fbm(p, .7, 3, 423), {"z": z, "creux": 0 * d}

        return self._sous("botte_talon", np.vstack([bord, av]), lambda yy: 0 * yy + TALON - .94, TALON - .94, relief)

    # ---- revers ---------------------------------------------------------------------------------------------------------
    def _revers(self, tombe=6.4):
        r0, S, R = .34, self.S, self.R
        roule = np.pi * r0

        def f(u, v):
            u, v = np.asarray(u, float), np.asarray(v, float)
            a = np.pi + u / R(0.0)  # u = 0 derrière
            a = np.mod(a + np.pi, 2 * np.pi) - np.pi
            vb = np.maximum(v - roule, 0)
            p, _, _, n = S.repere(a * R(vb), vb)
            n = n * [1, 1, .15]
            n = -unitaire(n) if (n * (p - p.mean(0))).sum() < 0 else unitaire(n)
            th = np.clip(v / roule, 0, 1) * np.pi
            k = vb / tombe
            e = self.EP / 2 - .02 + r0 * (1 - np.cos(th)) + .42 * k ** 1.4 + .20 * k * np.sin(3.0 * a + .8) + .10 * k * np.sin(7 * a)
            return p + n * e[..., None] + np.stack([0 * u, 0 * u, r0 * np.sin(th)], -1)

        su = Surface(f)
        gr = self._grille(su, np.pi * R(0.0), roule + tombe + 1)
        F = self.F
        L = np.pi * R(0.0)
        b = roule + tombe
        x = np.linspace(-1, 1, 41)[1:-1]
        bas = np.column_stack([x * (L - 2.1), b + .28 * np.sin(5.2 * x + .6) - .25 * np.abs(x) ** 3])
        c = np.vstack([[-L + .25, 0], [-L + .32, 2.4], [-L + .9, 4.6], bas, [L - .9, 4.5], [L - .30, 2.2], [L - .25, 0]])

        def relief(u, v, d, s, p):
            pli = cretes(np.column_stack([u * .30, v * .9, 0 * u]), 2.6, 3, 431)
            libre = lisse(v, .3, 1.6)
            sillon = np.exp(-((d - .38) / .06) ** 2) * libre
            fil = sillon * lisse(np.abs(np.mod(s, .62) - .31), .22, .17)
            h = .07 * pli + .03 * fbm(p, 1.6, 3, 432) + .014 * cretes(p, .5, 3, 433) - .04 * sillon + .055 * fil
            return h, {"couture": fil, "creux": .6 * sillon, "z": 20 + 0 * d, "plis": np.clip(-pli, 0, 1), "pli_haut": 1 - libre}

        return Plaque(f"botte_revers_{self.cote}", Surface(lambda u, v: F.monde(gr.P(u, v)), retourne=np.linalg.det(F.M) > 0), Contour(c), self.cuir_revers, relief, epaisseur=.30, arrondi=.11,
                      pas_bord=1.6, pas_int=2.0, tol_bord=.08, revers="plein", jeu=self.jeu, densite=1.0)

    @staticmethod
    def _grille(su, demi, haut):
        u, v = np.linspace(-demi - 1, demi + 1, 161), np.linspace(-.3, haut, 41)
        U, V = np.meshgrid(u, v, indexing="ij")
        # chaque colonne garde sa propre normale : pas de centre commun à toute la grille
        return SurfaceGrille(su.P(U.ravel(), V.ravel()).reshape(len(u), len(v), 3), u[0], v[0], u[1] - u[0], v[1] - v[0])

    # ---- laçage ---------------------------------------------------------------------------------------------------------
    RAYON = .27

    def _lacet(self):
        """Axe de la corde, dans le repère du personnage : trois tours, une diagonale, la cheville, sous la cambrure."""
        F = self.F
        h = self._v
        d = np.pi / 180
        zs = [(75, 27.6), (0, 27.2), (-90, 26.6), (-180, 26.2), (-285, 26.3), (-360, 25.9), (-450, 25.2), (-540, 24.9), (-645, 25.0), (-720, 24.4),
              (-800, 23.0), (-900, 21.0), (-1000, 18.2), (-1080, 15.4), (-1160, 13.4), (-1260, 12.6), (-1345, 12.9), (-1440, 11.4)]
        a = np.array([x[0] * d for x in zs])
        v = np.array([h(x[1]) for x in zs])
        v = v + .25 * np.sin(1.7 * a)
        k = courbe(np.column_stack([a * 4.2, v]), .25, ferme=False)
        haut = self._sur(k[:, 0] / 4.2, k[:, 1])
        # du cou-de-pied, la corde descend en dedans, passe sous la cambrure et remonte en dehors
        vi = k[-1, 1]
        b1 = courbe(np.array([(0, vi), (-28, vi + 1.6), (-62, vi + 4.0), (-92, vi + 5.2)]) * [d * 4.2, 1], .25, ferme=False)
        b2 = courbe(np.array([(92, vi + 5.2), (60, vi + 3.2), (25, vi + .2), (-8, vi - 2.0), (-45, vi - 3.9), (-100, vi - 5.6), (-180, vi - 6.6), (-262, vi - 6.2)]) * [d * 4.2, 1], .25, ferme=False)
        p1, p2 = self._sur(b1[:, 0] / 4.2, b1[:, 1]), self._sur(b2[:, 0] / 4.2, b2[:, 1])
        ya = .5 * (p1[-1, 1] + p2[0, 1])
        za = float(F.dessous(ya)) - .94 - .8 * self.RAYON
        x1, x2 = p1[-1, 0] - .25, p2[0, 0] + .25
        sous = courbe(np.array([p1[-1], [x1 - .15, ya, za + 1.3], [x1 + .5, ya, za], [.5 * (x1 + x2), ya, za], [x2 - .5, ya, za], [x2 + .15, ya, za + 1.3], p2[0]]), .25, ferme=False)
        p = np.vstack([haut, p1[1:], sous[1:-1], p2])
        return F.monde(p)

    def _sur(self, a, v):
        """Point de la corde posée sur la tige."""
        a = np.mod(a + np.pi, 2 * np.pi) - np.pi
        p, _, _, n = self.S.repere(a * self.R(v), v)
        cen = np.column_stack([np.interp(v + self.F.q[0], self.F.q, self.F.c[:, j]) for j in range(3)])
        n = np.where(((p - cen) * n).sum(1)[:, None] < 0, -n, n)
        return p + n * (self.EP / 2 + .80 * self.RAYON - .10)

    def dehors(self, p):
        """Direction du dehors de la botte en chaque point du laçage, sous la cambrure comprise."""
        from scipy.spatial import cKDTree

        q = (p - self.F.o) @ self.F.M.T
        d = q - self.F.c[cKDTree(self.F.c).query(q)[1]]
        return unitaire(gaussian_filter1d(unitaire(d), 3, axis=0, mode="nearest") @ self.F.M)

    def pieces(self):
        return [self._plaque_tige(), self._semelle(), self._talon(), self._revers()]


__all__ = ["Forme", "Botte", "tige", "contour_tige", "HAUT", "Leger", "Maillage", "interpole"]
