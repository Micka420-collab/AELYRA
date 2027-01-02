"""Cheveux, sourcils, cils et barbe, brin par brin.

Chaque brin garde sa racine sur la peau (triangle et barycentriques de la tête moyenne) : posé sur n'importe quel
visage, il repart du bon endroit. Les mêmes brins servent au groom d'Unreal, aux cartes de cheveux et aux rendus.

Unités : centimètres. Un brin est une suite de points, de la racine à la pointe.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .peau import courbe, fbm, miroir, preleve
from .visage import lisse


@dataclass
class Brins:
    """`points` (n, k, 3), `rayon` (n,) à la racine, `pointe` part du rayon au bout, `racine` : triangle et poids."""

    points: np.ndarray
    rayon: np.ndarray
    pointe: float
    tri: np.ndarray
    bary: np.ndarray
    meche: np.ndarray

    def __len__(self):
        return len(self.points)

    def __add__(self, o):
        if self.points.shape[1] != o.points.shape[1]:
            raise ValueError("deux pelages n'ont pas le même nombre de points par brin")
        return Brins(np.concatenate([self.points, o.points]), np.concatenate([self.rayon, o.rayon]), self.pointe, np.concatenate([self.tri, o.tri]),
                     np.concatenate([self.bary, o.bary]), np.concatenate([self.meche, o.meche + (self.meche.max() + 1 if len(self) else 0)]))


class Cuir:
    """La peau d'un visage vue par les poils : où planter, et dans quel sens pousse le poil."""

    def __init__(self, V, w, tuile="visage"):
        (a, b), self.tuile = {"visage": ((0, 9230), 0), "crane": ((9230, 11144), 1)}[tuile]
        q, qu = V.f[a:b], V.fuv[a:b]
        m = q[:, 3] >= 0
        self.t = np.concatenate([q[:, [0, 1, 2]], q[m][:, [0, 2, 3]]])
        self.tu = np.concatenate([qu[:, [0, 1, 2]], qu[m][:, [0, 2, 3]]])
        self.v, self.uv = np.asarray(w, float), V.vt - [self.tuile, 0]
        n = np.zeros_like(self.v)
        q2 = V.f[:11144]
        m2 = q2[:, 3] >= 0
        tt = np.concatenate([q2[:, [0, 1, 2]], q2[m2][:, [0, 2, 3]]])
        c = np.cross(self.v[tt[:, 1]] - self.v[tt[:, 0]], self.v[tt[:, 2]] - self.v[tt[:, 0]])
        for k in range(3):
            np.add.at(n, tt[:, k], c)
        self.n = n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
        p, u = self.v[self.t], self.uv[self.tu]
        e1, e2, a1, a2 = p[:, 1] - p[:, 0], p[:, 2] - p[:, 0], u[:, 1] - u[:, 0], u[:, 2] - u[:, 0]
        det = a1[:, 0] * a2[:, 1] - a1[:, 1] * a2[:, 0]
        det = np.where(np.abs(det) < 1e-14, 1e-14, det)[:, None]
        self.du = (e1 * a2[:, 1:2] - e2 * a1[:, 1:2]) / det
        self.dv = (e2 * a1[:, 0:1] - e1 * a2[:, 0:1]) / det
        self.du /= np.maximum(np.linalg.norm(self.du, axis=1, keepdims=True), 1e-9)
        self.dv /= np.maximum(np.linalg.norm(self.dv, axis=1, keepdims=True), 1e-9)
        self.aire = .5 * np.linalg.norm(np.cross(e1, e2), axis=1)

    def seme(self, par_cm2, masque, rng):
        """Racines tirées au hasard, `par_cm2` là où le masque (image, lignes depuis le bas) vaut 1."""
        c = preleve(masque, self.uv[self.tu].mean(1))
        proche = np.max([preleve(masque, self.uv[self.tu[:, k]]) for k in range(3)] + [c], axis=0)
        n = rng.poisson(self.aire * par_cm2 * (proche > 0))
        t = np.repeat(np.arange(len(n)), n)
        r = np.sqrt(rng.random(len(t)))
        s = rng.random(len(t))
        b = np.column_stack([1 - r, r * (1 - s), r * s])
        uv = (self.uv[self.tu[t]] * b[..., None]).sum(1)
        g = rng.random(len(t)) < preleve(masque, uv)
        return t[g], b[g], uv[g]

    def pose(self, t, b):
        p = (self.v[self.t[t]] * b[..., None]).sum(1)
        n = (self.n[self.t[t]] * b[..., None]).sum(1)
        return p, n / np.linalg.norm(n, axis=1, keepdims=True)

    def sens(self, t, n, angle):
        """Direction tangente : `angle` en radians, 0 vers +u, 90° vers +v (le haut du visage)."""
        d = self.du[t] * np.cos(angle)[:, None] + self.dv[t] * np.sin(angle)[:, None]
        d -= (d * n).sum(1, keepdims=True) * n
        return d / np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9)


def _unit(x):
    return x / np.maximum(np.linalg.norm(x, axis=-1, keepdims=True), 1e-12)


def pousse(p, n, d, longueur, leve, couche, k=6, enfonce=.03, courbure=None, rng=None, frise=0.0):
    """Brins courts : ils sortent de la peau avec l'angle `leve` et se couchent vers `couche` (radians)."""
    t = np.linspace(0, 1, k)
    a = leve[:, None] + (couche - leve)[:, None] * np.minimum(t[None] * 1.35, 1) ** .8
    lat = np.cross(n, d)
    c = (courbure if courbure is not None else np.zeros(len(p)))[:, None] * t[None]
    pas = longueur[:, None] / (k - 1)
    dirs = np.cos(a)[..., None] * (np.cos(c)[..., None] * d[:, None] + np.sin(c)[..., None] * lat[:, None]) + np.sin(a)[..., None] * n[:, None]
    pts = np.concatenate([np.zeros((len(p), 1, 3)), np.cumsum(.5 * (dirs[:, 1:] + dirs[:, :-1]) * pas[..., None], 1)], 1) + p[:, None]
    pts[:, 0] -= enfonce * dirs[:, 0]
    if frise and rng is not None:
        b = _unit(rng.normal(size=(len(p), 3)))
        ph = rng.random(len(p)) * 6.28
        pts += frise * longueur[:, None, None] * (t ** 1.3)[None, :, None] * np.sin(ph[:, None] + t[None] * rng.uniform(2, 5, len(p))[:, None])[..., None] * b[:, None]
    return pts


def rassemble(pts, par, force, rng, hasard=.5):
    """Groupe des brins voisins vers leur mèche : la racine reste, la pointe se rapproche."""
    from scipy.spatial import cKDTree

    n = len(pts)
    if n < par:
        return pts, np.zeros(n, int)
    chefs = rng.choice(n, max(1, n // par), replace=False)
    _, m = cKDTree(pts[chefs, 0]).query(pts[:, 0])
    t = np.linspace(0, 1, pts.shape[1])[None, :, None] ** 1.4
    f = force * (1 - hasard * rng.random(n))[:, None, None]
    cible = pts[chefs[m]]
    return pts + (cible - pts) * t * f, m


class Pelage:
    def __init__(self, peau, w, graine=21):
        self.peau, self.V, self.w, self.graine = peau, peau.V, w, graine
        self.face, self.crane = Cuir(peau.V, w, "visage"), Cuir(peau.V, w, "crane")
        T = peau.petite
        peau._visage = True
        P = T.P
        q = P + .35 * np.column_stack([fbm(P, .45, 2, peau.graine + k) for k in range(3)])
        self.im_barbe = T.image(peau._barbe(T, q))
        self.im_levres = T.image(peau.dans(T, [peau._levres(1.02)], .02))

    # ---- sourcils ----------------------------------------------------------------------------
    def sourcils(self, epais=1.0, densite=1.0, long=1.0, casse=None):
        rng = np.random.default_rng(self.graine + 1)
        axe = courbe([(.4655, .7800), (.440, .7885), (.395, .7985), (.345, .8015), (.300, .7935), (.258, .7770)])
        larg = np.interp(np.linspace(0, 1, len(axe)), [0, .12, .35, .62, .85, 1], [.0105, .0142, .0136, .0108, .0066, .0020]) * epais
        tout = None
        for cote in (1, -1):
            a = axe if cote == 1 else miroir(axe)
            im = np.zeros((1024, 1024), np.float32)
            y, x = np.mgrid[0:1024, 0:1024]
            uv = (np.column_stack([x.ravel(), y.ravel()]) + .5) / 1024
            b = (uv[:, 1] > .72) & (uv[:, 1] < .86)
            from scipy.spatial import cKDTree

            d, i = cKDTree(a).query(uv[b])
            m = 1 - lisse(d / larg[i], .62, 1.12)
            s = i / (len(a) - 1)
            m *= .55 + .45 * lisse(s, 0, .10)
            if casse is not None and casse[0] == cote:
                m *= np.abs(s - casse[1]) > .035
            im.ravel()[b] = m
            t, ba, uvr = self.face.seme(190 * densite, im, rng)
            p, n = self.face.pose(t, ba)
            d, i = cKDTree(a).query(uvr)
            s = i / (len(a) - 1)
            tg = np.gradient(a, axis=0)[i]
            nor = np.column_stack([-tg[:, 1], tg[:, 0]]) * (-cote)
            e = np.sign(((uvr - a[i]) * nor).sum(1)) * d / larg[i]  # -1 en bas du sourcil, +1 en haut
            base = np.arctan2(tg[:, 1], tg[:, 0] * -cote)  # vers la tempe, compté comme si on regardait un seul côté
            an = np.interp(s, [0, .10, .25, .5, .8, 1], np.radians([82, 66, 44, 22, 8, 2])) - np.radians(30) * e * lisse(s, .05, .3) + rng.normal(0, .13, len(s))
            an = base * .8 + an
            ang = np.pi - an if cote == 1 else an
            L = np.interp(s, [0, .15, .5, .85, 1], [.62, .88, .98, .80, .55]) * rng.uniform(.72, 1.15, len(s)) * long
            pts = pousse(p, n, self.face.sens(t, n, ang), L, rng.normal(.50, .10, len(s)), np.full(len(s), .10), 6, .03, rng.normal(0, .22, len(s)) - (.25 * cote) * (1 - s), rng, .02)
            pts, m = rassemble(pts, 5, .35, rng)
            r = Brins(pts, rng.uniform(.0032, .0046, len(s)), .25, t, ba, m)
            tout = r if tout is None else tout + r
        return tout

    # ---- cils ----------------------------------------------------------------------------------
    def cils(self, long=1.0):
        rng = np.random.default_rng(self.graine + 2)
        w = self.w
        tout = None
        from scipy.spatial import cKDTree

        arbre = cKDTree(w[:9409])
        for cote in (1, -1):
            (a, b) = (21451, 22221) if cote == 1 else (23021, 23791)
            c = w[a:b].mean(0)
            haut, bas = self._bords(cote)
            for bord, nb, l0, courbe_, signe in ((haut, 136, .84, 1.30, 1), (bas, 70, .48, .75, -1)):
                s = np.sort(np.clip((np.arange(nb) + rng.uniform(.1, .9, nb)) / nb, 0, 1)) * .90 + .07
                ligne = courbe3(bord, 200)
                u = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(ligne, axis=0), axis=1))])
                u /= u[-1]
                p = np.column_stack([np.interp(s, u, ligne[:, k]) for k in range(3)])
                _, i = arbre.query(p)
                p = p + (rng.random(nb)[:, None] - .35) * .045 * _unit(np.array([0, 0, signe * 1.0]) + .2 * _unit(p - c))
                # la racine est sur la lèvre avant du bord, pas contre l'œil
                av = _unit(p - c)
                ext = np.column_stack([np.full(nb, cote * 1.0), np.zeros(nb), np.zeros(nb)])
                d = _unit(av * .95 + ext * np.interp(s, [0, .35, .65, 1], [-.42, -.05, .32, .95])[:, None] + np.array([0, 0, signe * .22]) + rng.normal(0, .05, (nb, 3)))
                lg = l0 * long * np.interp(s, [0, .2, .55, .85, 1], [.45, .78, .96, 1.12, .85]) * rng.uniform(.75, 1.08, nb)
                k = 7
                t = np.linspace(0, 1, k)
                up = np.array([0, 0, 1.0]) * signe
                ang = courbe_ * t[None] ** 1.1 * rng.uniform(.8, 1.15, nb)[:, None] - (.30 if signe > 0 else .05)
                lat = _unit(np.cross(d, np.cross(np.broadcast_to(up, d.shape), d)))
                dirs = np.cos(ang)[..., None] * d[:, None] + np.sin(ang)[..., None] * lat[:, None]
                pts = np.concatenate([np.zeros((nb, 1, 3)), np.cumsum(.5 * (dirs[:, 1:] + dirs[:, :-1]) * (lg / (k - 1))[:, None, None], 1)], 1) + p[:, None]
                # par deux ou trois, les pointes se touchent
                g = np.cumsum(rng.random(nb) < .42)
                moy = np.stack([np.bincount(g, pts[:, -1, j]) / np.maximum(np.bincount(g), 1) for j in range(3)], 1)[g]
                pts += ((moy - pts[:, -1]) * rng.uniform(.35, .85, nb)[:, None])[:, None] * (t ** 1.6)[None, :, None]
                f = self.V.f[:9230]
                r = Brins(pts, rng.uniform(.0052, .0068, nb) * (1 if signe > 0 else .8), .12, *self._ancre(w[i], f), g)
                tout = r if tout is None else tout + r
        return tout

    def _bords(self, cote):
        """Lèvre avant des deux paupières : quatrième anneau de sommets autour de l'ouverture, du nez vers la tempe."""
        from collections import defaultdict

        f, v0 = self.V.f[:9230], self.V.v0
        proche = np.linalg.norm(v0[:9409] - np.array([3.1 * cote, -9.3, 3.5]), axis=1) < 3.2
        g = f[(proche[np.maximum(f, 0)] | (f < 0)).all(1)]
        nb, vois = defaultdict(int), defaultdict(set)
        for q in g:
            q = q[q >= 0]
            for x, y in zip(q, np.roll(q, -1)):
                nb[min(x, y), max(x, y)] += 1
                vois[x].add(y), vois[y].add(x)
        bord = {x for e, k in nb.items() if k == 1 for x in e if np.linalg.norm(v0[x] - np.array([3.17 * cote, -9.07, 3.48])) < 1.6}
        vus = set(bord)
        for _ in range(4):
            bord = set().union(*[vois[x] for x in bord]) - vus
            vus |= bord
        i = np.array(sorted(bord))
        q = v0[i]
        m = np.array([3.17 * cote, 3.48])
        # coins : points extrêmes de l'anneau ; on trie chaque moitié par l'abscisse
        x = (q[:, 0] - m[0]) * cote
        ligne = np.interp(x, [x.min(), x.max()], [q[np.argmin(x), 2], q[np.argmax(x), 2]])
        h = q[:, 2] >= ligne
        rend = []
        for s in (h, ~h | (x == x.min()) | (x == x.max())):
            o = np.argsort(x[s])
            rend.append(self.w[i[s][o]])
        return rend

    def _ancre(self, p, f):
        """Triangle et poids du point de peau le plus proche."""
        from scipy.spatial import cKDTree

        c = self.face
        m = c.v[c.t].mean(1)
        _, i = cKDTree(m).query(p, k=12)
        meilleur, t, b = np.full(len(p), 1e9), np.zeros(len(p), int), np.zeros((len(p), 3))
        for j in range(12):
            q = c.v[c.t[i[:, j]]]
            e1, e2, r = q[:, 1] - q[:, 0], q[:, 2] - q[:, 0], p - q[:, 0]
            d00, d01, d11, d20, d21 = (e1 * e1).sum(1), (e1 * e2).sum(1), (e2 * e2).sum(1), (r * e1).sum(1), (r * e2).sum(1)
            den = np.maximum(d00 * d11 - d01 * d01, 1e-14)
            v, w = (d11 * d20 - d01 * d21) / den, (d00 * d21 - d01 * d20) / den
            x = np.clip(np.column_stack([1 - v - w, v, w]), 0, 1)
            x /= x.sum(1, keepdims=True)
            e = np.linalg.norm((q * x[..., None]).sum(1) - p, axis=1)
            g = e < meilleur
            meilleur[g], t[g], b[g] = e[g], i[g, j], x[g]
        return t, b

    # ---- barbe -----------------------------------------------------------------------------------
    def barbe(self, longueur=.95, densite=62.0):
        rng = np.random.default_rng(self.graine + 3)
        levre = lisse(np.linspace(0, 1, self.im_barbe.shape[0]), .485, .51)[:, None] * (1 - lisse(np.abs(np.linspace(0, 1, self.im_barbe.shape[1]) - .5), .10, .15))[None]
        im = np.clip(self.im_barbe * (.62 + .38 * levre) * 1.0, 0, 1)
        t, b, uv = self.face.seme(densite / .62, im, rng)
        p, n = self.face.pose(t, b)
        x, v = uv[:, 0] - .5, uv[:, 1]
        cote = np.sign(x)
        ax = np.abs(x)
        # sens de la pousse : vers le bas, en éventail sous le nez, vers l'avant sur la mâchoire
        moust = lisse(v, .485, .51) * (1 - lisse(ax, .10, .15))
        ouvre = np.interp(ax, [0, .02, .06, .12], [.0, .45, .95, 1.1])
        joue = lisse(ax, .12, .24)
        menton = (1 - lisse(ax, .03, .11)) * (1 - lisse(v, .36, .39))
        ang = np.full(len(x), -np.pi / 2)
        ang += cote * (moust * ouvre - joue * .30 * lisse(v, .25, .42) - menton * .22 * np.minimum(ax / .05, 1))
        ang += .55 * fbm(p, .9, 2, self.graine + 31) + rng.normal(0, .16, len(x))
        im = preleve(self.im_barbe, uv)
        L = longueur * rng.uniform(.62, 1.15, len(x)) * (.35 + .65 * im) * (1 + .75 * menton - .38 * joue - .15 * moust)
        cou = 1 - lisse(v, .14, .25)
        L *= 1 - .55 * cou
        pts = pousse(p, n, self.face.sens(t, n, ang), L, rng.normal(.62, .13, len(x)), rng.normal(.27, .08, len(x)), 6, .03, rng.normal(0, .35, len(x)), rng, .05)
        pts, m = rassemble(pts, 9, .45, rng)
        return Brins(pts, rng.uniform(.0040, .0060, len(x)), .35, t, b, m)


def courbe3(p, n):
    """Catmull-Rom en trois dimensions, n points."""
    p = np.vstack([2 * p[0] - p[1], p, 2 * p[-1] - p[-2]])
    s = []
    for i in range(1, len(p) - 2):
        a, b, c, d = p[i - 1:i + 3]
        t = np.linspace(0, 1, n // (len(p) - 3) + 1)[:, None]
        s.append(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t ** 2 + (3 * b - a - 3 * c + d) * t ** 3))
    return np.vstack(s)
