"""Ce qui se porte par-dessus la tunique : spalière, brassard et jambière de cuir bouilli, bandelettes, cordon de nacre.

Chaque pièce rigide est relevée sur le vêtement déjà tombé, puis écartée de son épaisseur : elle repose, elle ne flotte pas.
"""
from __future__ import annotations

import numpy as np
from personnages.attaches import tendu
from personnages.bruits import cretes, fbm, lisse
from personnages.maillage import Contour, Surface, SurfaceGrille, courbe, unitaire
from personnages.pieces import Plaque
from personnages.rayons import Tireur
from scipy.ndimage import gaussian_filter, gaussian_filter1d, maximum_filter

from . import teintures
from .patrons import Bras


class Manchon:
    """Le dehors d'une manche ou d'une botte, autour de l'axe du membre : rayon tendu selon l'angle et l'abscisse."""

    def __init__(self, axe, v, f, t0, t1, loin=17.0, n=144, pas=.5, lissage=(2.0, 2.0), tend=True, porte=None, dedans=False):
        """`porte` : une plaque rigide repose sur ce qui dépasse le plus sous elle (cases autour, en abscisse et en angle).

        `dedans` : mesure depuis l'axe, là où un autre volume touche le membre (l'aisselle).
        """
        T = Tireur(v, f)
        self.axe, self.t = axe, np.arange(t0, t1 + pas, pas)
        self.a = np.linspace(-np.pi, np.pi, n, endpoint=False)
        r = []
        for t in self.t:
            o, d = axe(np.full(n, t), self.a)
            if dedans:
                i, _, q = T.tire(o, d)
                x = np.where(i < 0, 0, q)
            else:
                i, _, q = T.tire(o + d * loin, -d)
                x = np.where(i < 0, 0, loin - q)
            x = np.where(x > loin * .93, 0, x)
            r.append(tendu(x) if tend else x)
        r = np.array(r)
        if porte is not None:
            r = maximum_filter(r, porte, mode=("nearest", "wrap"))
        self.r = gaussian_filter(r, lissage, mode=("nearest", "wrap"))

    def rayon(self, a, t):
        from scipy.ndimage import map_coordinates

        i = (np.mod(np.asarray(a) + np.pi, 2 * np.pi)) / (2 * np.pi) * len(self.a)
        R = np.concatenate([self.r, self.r[:, :1]], 1)
        return map_coordinates(R, [(np.asarray(t) - self.t[0]) / (self.t[1] - self.t[0]), i], order=1, mode="nearest")

    def point(self, a, t, e=0.0):
        o, d = self.axe(t, a)
        return o + d * (self.rayon(a, t) + e)[:, None], d


def axe_bras(B: Bras):
    def f(t, a):
        o, _, h, w = B.axe(t)
        return o, np.cos(a)[:, None] * h + np.sin(a)[:, None] * w
    return f


def axe_jambe(J):
    """Autour du tibia : angle zéro devant, positif vers le dehors ; abscisse = hauteur."""
    def f(t, a):
        return J.axe(t), np.column_stack([J.s * np.sin(a), -np.cos(a), 0 * a])
    return f


def coque(nom, M: Manchon, R, contour, matiere, relief, ecart, epaisseur=.34, pas=.5, **kw):
    """Pièce rigide posée sur un manchon ; (u, v) = (angle fois R, abscisse), `ecart(u, v)` au-dessus du vêtement."""
    c = np.asarray(contour, float)
    u0, v0 = c.min(0) - 1.0
    u1, v1 = c.max(0) + 1.0
    u, v = np.arange(u0, u1 + pas, pas), np.arange(v0, v1 + pas, pas)
    U, V = np.meshgrid(u, v, indexing="ij")
    P, D = M.point(U.ravel() / R, V.ravel(), ecart(U.ravel(), V.ravel()) + epaisseur / 2)
    P = gaussian_filter(P.reshape(len(u), len(v), 3), (1.2, 1.2, 0), mode="nearest")
    S = SurfaceGrille(P, u[0], v[0], pas, pas)
    m = np.array([[.5 * (u0 + u1), .5 * (v0 + v1)]])
    n = S.repere(m[:, 0], m[:, 1])[3][0]
    if n @ M.axe(m[:, 1], m[:, 0] / R)[1][0] < 0:
        S = SurfaceGrille(P, u[0], v[0], pas, pas, retourne=True)
    k = dict(arrondi=.12, pas_bord=1.5, pas_int=2.0, tol_bord=.06, revers="plein", jeu="objets", densite=1.2)
    k.update(kw)
    return Plaque(nom, S, Contour(c), matiere, relief, epaisseur=epaisseur, **k)


def relief_bouilli(graine=0, sillons=(), clous=(), nervure=None):
    """Cuir durci : bord roulé, double filet poussé au fer, clous de laiton, nervures."""
    clous = np.array(clous, float).reshape(-1, 2)

    def f(u, v, d, s, p):
        roule = .16 * np.exp(-((d - .30) / .22) ** 2)
        filet = np.exp(-((d - .80) / .055) ** 2) + .7 * np.exp(-((d - 1.05) / .05) ** 2)
        g = .030 * fbm(p, 2.6, 3, 601 + graine) + .020 * cretes(p, 1.1, 4, 602 + graine) + .010 * cretes(p, .35, 2, 603 + graine)
        h = roule - .045 * filet * lisse(d, .3, .7) + g
        creux = .7 * filet
        for x in sillons:
            e = np.abs(x(u, v))
            h = h - .06 * np.exp(-(e / .07) ** 2) * lisse(d, .9, 1.3) + .035 * np.exp(-((e - .16) / .08) ** 2) * lisse(d, .9, 1.3)
            creux = np.maximum(creux, np.exp(-(e / .08) ** 2) * lisse(d, .9, 1.3))
        if nervure is not None:
            h = h + nervure(u, v, d)
        m = {"creux": np.clip(creux, 0, 1), "plis": np.clip(-cretes(p, 1.1, 4, 602 + graine), 0, 1) * .5}
        if len(clous):
            q = np.hypot(u[:, None] - clous[None, :, 0], v[:, None] - clous[None, :, 1]).min(1)
            tete = np.sqrt(np.maximum(1 - (q / .30) ** 2, 0))
            h = h + .16 * tete - .05 * np.exp(-((q - .38) / .07) ** 2)
            m["clou"] = lisse(q, .33, .28)
            m["creux"] = np.maximum(m["creux"], np.exp(-((q - .36) / .06) ** 2))
        return h, m

    return f


# ---- épaule gauche ------------------------------------------------------------------------------------------------------
# lames : abscisses haut et bas, demi-angle, écart
LAMES = ((-9.4, 2.6, 84, 1.30), (.9, 6.0, 80, .92), (4.7, 9.8, 76, .56), (8.5, 14.2, 68, .22))


def spaliere(B: Bras, v, f, centre=-4.0):
    """Quatre lames de cuir bouilli, chacune recouvrant la suivante, lacées l'une à l'autre."""
    M = Manchon(axe_bras(B), v, f, -11, 17, lissage=(2.5, 3.0), porte=(5, 5))
    R = 7.6
    r = []
    for k, (t0, t1, demi, e0) in enumerate(LAMES):
        x = np.linspace(-1, 1, 41)
        L = np.radians(demi) * R
        c0 = np.radians(centre) * R
        # le bas s'arrondit vers le bas du bras ; les coins se relèvent
        bas = t1 - 1.5 * np.abs(x) ** 2.6 + (.5 if k == 3 else 0) * (1 - x ** 2)
        haut = t0 + (1.9 * np.abs(x) ** 2.2 if k == 0 else .2 * x ** 2)
        c = np.vstack([np.column_stack([c0 + x * L * (1 - .02 * k), bas]), np.column_stack([c0 + x[::-1] * L * (.80 if k == 0 else .95), haut[::-1]])])
        h = t1 - t0
        clous = [(c0 + s * L * .80, t1 - 1.5 * .55 - 1.15) for s in (-1, 1)] + ([(c0 + s * L * .34, t1 - 1.2) for s in (-1, 1)] if k < 3 else [])

        def ecart(u, w, t0=t0, h=h, e0=e0, k=k, L=L, c0=c0):
            q = np.clip((w - t0) / h, 0, 1)
            return e0 + .34 * q ** 2 + .10 * np.sin((u - c0) / L * 2.1 + k)

        def nervure(u, w, d, t1=t1, L=L, c0=c0):
            x_ = (u - c0) / L
            w0 = t1 - 1.5 * np.abs(x_) ** 2.6 - 2.3
            return .10 * np.exp(-((w - w0) / .30) ** 2) * lisse(d, .9, 1.6)

        r.append(coque(f"spaliere_{k + 1}", M, R, c, teintures.cuir_bouilli, relief_bouilli(10 * k, clous=clous, nervure=nervure), ecart, poids=None))
    return r, M


def brassard(B: Bras, v, f):
    """Coque d'avant-bras, ouverte dessous, serrée par trois liens."""
    t0, t1 = B.coude + 4.6, B.poignet - 4.0
    M = Manchon(axe_bras(B), v, f, t0 - 3, t1 + 3, lissage=(2.5, 2.5))
    R = 5.4
    x = np.linspace(-1, 1, 41)
    L0, L1 = np.radians(92) * R, np.radians(86) * R
    c0 = np.radians(-8) * R
    haut = np.column_stack([c0 + x[::-1] * L0, t0 - 1.7 * (1 - x[::-1] ** 2) + 1.3 * np.abs(x[::-1]) ** 3])
    bas = np.column_stack([c0 + x * L1 * .93, t1 + 1.1 * (1 - x ** 2) - .5 * np.abs(x) ** 3])
    y = np.linspace(0, 1, 15)[1:-1]
    dr = np.column_stack([c0 + L1 * .93 + (L0 - L1 * .93) * y - .55 * np.sin(np.pi * y), bas[-1, 1] + (haut[0, 1] - bas[-1, 1]) * y])
    ga = np.column_stack([c0 - L1 * .93 - (L0 - L1 * .93) * y + .55 * np.sin(np.pi * y), bas[0, 1] + (haut[-1, 1] - bas[0, 1]) * y])[::-1]
    c = np.vstack([bas, dr, haut, ga])
    h = t1 - t0
    zs = [t0 + h * q for q in (.17, .52, .86)]
    clous = [(c0 + s * (L0 * .80), z) for s in (-1, 1) for z in zs]
    sillons = [lambda u, w, z=z: w - z - 1.55 - .5 * np.cos((u - c0) / L0 * 2.2) for z in zs[:2]]
    creux = lambda u, w, d: .16 * np.exp(-((u - c0) / 1.1) ** 2) * lisse(d, .9, 2.4)
    return coque("brassard_l", M, R, c, teintures.cuir_bouilli, relief_bouilli(50, sillons, clous, creux), lambda u, w: .16 + .12 * np.clip((t0 + 1.5 - w) / 3, 0, 1)), M, zs


def jambiere(J, v, f, z0=15.5, z1=37.2):
    """Plaque de tibia portée sur la botte ; `J` : axe de la jambe (patrons.Jambe)."""
    M = Manchon(axe_jambe(J), v, f, z0 - 2, z1 + 1.5, lissage=(3.0, 3.0), porte=(11, 7))
    R = 7.0
    zz = np.linspace(0, 1, 23)
    demi = np.radians(np.interp(zz, [0, .25, .8, 1], [30, 40, 54, 50])) * R
    c0 = np.radians(6) * R
    x = np.linspace(-1, 1, 21)[1:-1]
    bas = np.column_stack([c0 + x * demi[0], z0 - .8 * (1 - np.abs(x))])
    haut = np.column_stack([c0 + x[::-1] * demi[-1], z1 + 1.1 * (1 - np.abs(x[::-1]) ** 1.5)])
    c = np.vstack([bas, np.column_stack([c0 + demi, z0 + (z1 - z0) * zz]), haut, np.column_stack([c0 - demi, z0 + (z1 - z0) * zz])[::-1]])
    zs = [z0 + (z1 - z0) * q for q in (.16, .46, .76)]
    clous = [(c0 + s * np.interp((z - z0) / (z1 - z0), zz, demi) * .78, z) for s in (-1, 1) for z in zs]
    arete = lambda u, w, d: .34 * np.exp(-(np.abs(u - c0) / .9) ** 1.3) * lisse(d, .7, 2.2)
    sillons = [lambda u, w, z=z: w - z - 2.6 + .35 * np.abs(u - c0) for z in zs]
    return coque("jambiere_l", M, R, c, teintures.cuir_bouilli, relief_bouilli(80, sillons, clous, arete), lambda u, w: .14 + .10 * np.clip((w - z1 + 4) / 4, 0, 1)), M, zs


# ---- avant-bras droit : bandelettes -----------------------------------------------------------------------------------------
def bandelettes(B: Bras, v, f, tours=5.3, large=5.2):
    """Une bande de toile enroulée du poignet vers le coude, chaque tour pinçant le précédent ; le bout s'amincit et se glisse dessous."""
    t1 = B.poignet - 1.9
    pas = 2.75
    M = Manchon(axe_bras(B), v, f, t1 - pas * tours - 7, t1 + 2, lissage=(1.5, 1.5))
    R = 4.6
    total = 2 * np.pi * tours
    a = np.linspace(-.25, total + .25, int(total / np.radians(5)))
    w = np.linspace(-large / 2 - .4, large / 2 + .4, 13)
    A, W = np.meshgrid(a, w, indexing="ij")
    t = t1 - large / 2 - pas * A / (2 * np.pi) + W * 1.0 + .16 * np.sin(A * 1.7)
    # de biais, le bord du côté du poignet passe dessous le tour suivant
    k = np.clip((large / 2 - W) / large, 0, 1)
    fin = lisse(A, total - 1.9, total - .1)
    e = (.10 + .34 * k + .05 * np.sin(3.1 * A + 1.3 * W)) * (1 - fin) - .10 * fin
    P, _ = M.point(A.ravel(), t.ravel(), e.ravel())
    P = P.reshape(len(a), len(w), 3)
    S = SurfaceGrille(P, a[0] * R, w[0], (a[1] - a[0]) * R, w[1] - w[0])
    m = np.array([a.mean() * R]), np.zeros(1)
    n = S.repere(*m)[3][0]
    if n @ M.axe(np.array([t1 - 6.0]), m[0] / R)[1][0] < 0:
        S = SurfaceGrille(P, a[0] * R, w[0], (a[1] - a[0]) * R, w[1] - w[0], retourne=True)
    L = total * R
    u = np.linspace(0, L, 160)
    bord = lambda x, k_: .07 * np.sin(1.9 * x + 2 * k_) + .04 * np.sin(5.3 * x + k_)
    # le bout est coupé de biais : large du côté du poignet, rien du côté du coude
    biais = lambda x: large * .86 * lisse(x, L - 9.5, L) ** 1.2
    c = np.vstack([np.column_stack([u, -large / 2 + bord(u, 0) + biais(u)]), np.column_stack([u[::-1], large / 2 + bord(u[::-1], 1)])])

    def relief(u, v_, d, s, p):
        pli = cretes(np.column_stack([u * .28, v_ * 1.3, 0 * u]), 1.5, 3, 651)
        h = .075 * pli + .02 * fbm(p, 1.3, 3, 652) - .03 * np.exp(-((d - .35) / .06) ** 2)
        return h, {"plis": np.clip(-pli, 0, 1), "bord": lisse(d, .35, .05), "trame_u": u, "trame_v": v_}

    return Plaque("bandelettes_r", S, Contour(c), teintures.toile_sombre, relief, epaisseur=.13, arrondi=.05, pas_bord=1.2, pas_int=60, tol_bord=.05, levre=0.0, jeu="objets", densite=1.0), M


# ---- cordon ------------------------------------------------------------------------------------------------------------------
def baudrier(v, f, haut, bas, rayon=.6, cache=.16, loin=27.0, centre_y=1.0, n=260, dos=None):
    """Boucle d'une corde dans le plan qui passe par l'épaule `haut` et la hanche `bas`, tendue sur le vêtement.

    Rend l'axe de la corde, le dehors et le point d'appui. Le premier point est à l'épaule, la suite descend par devant.
    `dos` : un autre maillage (v, f) pour la moitié de derrière, où la corde passe sous la cape.
    """
    haut, bas = np.asarray(haut, float), np.asarray(bas, float)
    c = .5 * (haut + bas)
    c[1] = centre_y
    e1 = unitaire((haut - bas) * [1, 0, 1])
    e2 = np.array([0, -1.0, 0])
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    d = np.cos(a)[:, None] * e1 + np.sin(a)[:, None] * e2
    w = np.cross(e1, e2)

    def releve(T):
        R = []
        for q in np.linspace(-rayon, rayon, 5):
            i, _, r = T.tire(c + q * w + d * loin, -d)
            R.append(np.where(i < 0, 0, loin - r))
        return np.array(R)

    R = releve(Tireur(v, f))
    if dos is not None:
        R = np.where(np.sin(a) > -.12, R, releve(Tireur(*dos)))
    r = np.array([tendu(x) for x in R]).max(0)
    r = gaussian_filter1d(r, 2.0, mode="wrap") + rayon - cache
    p = c + d * r[:, None]
    l = np.r_[0, np.cumsum(np.linalg.norm(np.diff(np.vstack([p, p[:1]]), axis=0), axis=1))]
    s = np.arange(0, l[-1], .1)
    q = np.vstack([p, p[:1]])
    p = np.column_stack([np.interp(s, l, q[:, k]) for k in range(3)])
    # le départ : le point de la boucle le plus proche de l'agrafe
    k = int(np.argmin(np.linalg.norm(p - haut, axis=1)))
    p = np.roll(p, -k, axis=0)
    t = unitaire(np.gradient(p, axis=0))
    o = np.cross(t, w)
    o = np.where(((p - c) * o).sum(1)[:, None] < 0, -o, o)
    return p, o, p - o * (rayon - cache)


def sangle_bras(B: Bras, v, f, t=11.6, large=2.1):
    """La sangle de la spalière, sous le bras, de lame à lame."""
    M = Manchon(axe_bras(B), v, f, t - 4, t + 4, lissage=(1.5, 2.5), loin=9.5, dedans=True)
    R = 6.0
    a0, a1 = np.radians(58), np.radians(298)
    x = np.linspace(a0 * R, a1 * R, 30)
    m = large / 2
    c = np.vstack([np.column_stack([x, t - m + 0 * x]), np.column_stack([x[::-1], t + m + 0 * x])])

    def relief(u, w, d, s, p):
        sillon = np.exp(-((d - .24) / .045) ** 2)
        fil = sillon * lisse(np.abs(np.mod(u, .40) - .20), .15, .11)
        g = cretes(np.column_stack([u, w * .2, 0 * u]), .6, 3, 671)
        return .02 * fbm(p, 1.6, 3, 672) - .03 * sillon + .04 * fil - .015 * np.abs(g), {"couture": fil, "creux": .6 * sillon, "plis": .4 * np.abs(g)}

    return coque("sangle_epaule", M, R, c, teintures.cuir_brun, relief, lambda u, w: .04 + 0 * u, epaisseur=.20, arrondi=.06, pas_bord=1.3, pas_int=60.0, tol_bord=.04, revers="levre", levre=0.0, densite=1.2)


__all__ = ["Manchon", "axe_bras", "coque", "relief_bouilli", "spaliere", "brassard", "jambiere", "bandelettes", "baudrier", "axe_jambe", "sangle_bras", "Surface", "courbe"]
