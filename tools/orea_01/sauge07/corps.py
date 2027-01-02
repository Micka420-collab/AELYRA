"""Oréa | Maison Sauge 07. Le corps de la maison : soubassement, pans de bois, charpente, ardoises, cheminée, baies, porte, étage.

Repère : origine au milieu du seuil, sur le plancher. X vers la droite quand on regarde la façade, Y vers le fond, Z vers le haut.
L'intérieur mesure 9,648 × 7,628 m, comme les maisons Sauge précédentes : elle prend leur place sans rien déplacer autour.
"""
from functools import lru_cache
from math import atan2, cos, hypot, pi, sin

import numpy as np

from formes import ardoise, assise, bloc, cheville, clou, console, courbe, planche, poutre, spirale, tour, tube
from toile import TAU, Toile, nuage, repere, tourne, unit, vec
from traces import boule, peint, ride

L, P = 9.648, 7.628                       # intérieur
M = L / 2
E = .30                                   # épaisseur des murs, vers l'extérieur
SOL = -.49                                # quai
AVANT, ARRIERE, RIVE = -.86, P + .86, 5.64  # débords du toit
ETAGE, BORD = 2.75, 4.6                   # plancher haut, et son bord avant
FOYER = -1.86
CROISEE = 2.62                            # profondeur du second faîte, parallèle à la rue


class Pan:
    """Un toit à deux pentes, vu dans son repère : faîte le long de y, égouts en x = ±rive. La pente s'adoucit vers le bas, comme un coyau.

    La maison en a deux, qui se croisent : le long faîte va de la rue au fond, la traverse part vers la droite.
    Chacun n'existe que là où il est le plus haut des deux ; `plages` et `fin` disent où il s'arrête, le long des noues."""

    def __init__(self, faite, pente_, creux, relevee, x0, rive, y0, y1):
        self.faite, self.k = faite, (pente_, creux, relevee, x0)
        self.rive, self.y0, self.y1 = rive, y0, y1
        self.X = np.linspace(0, rive, 800)
        self.Z = self.toit(self.X)
        self.S = np.concatenate([[0], np.cumsum(np.hypot(np.diff(self.X), np.diff(self.Z)))])
        self.long = float(self.S[-1])

    def toit(self, x):
        """Hauteur du voligeage à la distance x du faîte."""
        a, b, c, x0 = self.k
        x = np.abs(x)
        return self.faite - a * x + b * x * x + c * np.maximum(0, x - x0) ** 2

    def inverse(self, z):
        """Distance au faîte où le toit passe à la hauteur z."""
        return np.interp(-np.asarray(z, float), -self.Z, self.X)

    def descente(self, x):
        """Longueur de pente depuis le faîte jusqu'à la distance x."""
        return float(np.interp(x, self.X, self.S))

    def pente(self, s, sens=1, dehors=0.):
        """Point à `s` mètres du faîte, avec la descente et la normale. `sens` : 1 vers +x, -1 vers -x."""
        s = np.asarray(s, float)
        k, e = np.clip(s, .01, self.long - .01), .01
        dx, dz = np.interp(k + e, self.S, self.X) - np.interp(k - e, self.S, self.X), np.interp(k + e, self.S, self.Z) - np.interp(k - e, self.S, self.Z)
        n = np.hypot(dx, dz)
        dx, dz = dx / n, dz / n
        x, z = np.interp(k, self.S, self.X) + dx * (s - k), np.interp(k, self.S, self.Z) + dz * (s - k)
        return (sens * (x - dz * dehors), z + dx * dehors), (sens * dx, dz), (-sens * dz, dx)

    def plages(self, s, sens, plus=0., marge=0.):
        """Les morceaux de ce toit, le long du faîte, à `s` mètres de descente. `plus` : ce qui entre dans la noue."""
        z = float(np.interp(s, self.S, self.Z))
        y0, y1 = self.y0 + marge, self.y1 - marge
        if self is TRAVERSE:
            lots = [(max(self.y0, float(LONGUE.inverse(z)) - plus), y1)]
        elif sens < 0:
            lots = [(y0, y1)]
        else:
            d = float(TRAVERSE.inverse(z))
            lots = [(y0, CROISEE - d + plus), (CROISEE + d - plus, y1)]
        return [(a, b) for a, b in lots if b - a > .06]

    def fin(self, y, sens):
        """Longueur de pente avant la noue, à la position y du faîte."""
        if self is TRAVERSE:
            return self.descente(self.inverse(LONGUE.toit(y)))
        if sens < 0 or abs(y - CROISEE) >= TRAVERSE.rive:
            return self.long
        return self.descente(self.inverse(TRAVERSE.toit(y - CROISEE)))


LONGUE = Pan(6.12, .76, .020, .16, 4.11, RIVE, AVANT, ARRIERE)
_d = CROISEE - AVANT                      # la traverse tombe exactement aux coins de la façade
TRAVERSE = Pan(6.12, (6.12 + .030 * _d * _d + .22 * (_d - 2.35) ** 2 - float(LONGUE.Z[-1])) / _d, .030, .22, 2.35, _d, 0., RIVE)
QUART = np.array([[0., 1, 0], [-1, 0, 0], [0, 0, 1]])  # repère de la traverse -> maison : (x, y) devient (y, CROISEE - x)
toit, pente, LONG = LONGUE.toit, LONGUE.pente, LONGUE.long


def dessus(x, y):
    """Hauteur du toit au-dessus d'un point de la maison."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    d = np.abs(y - CROISEE)
    return np.where((x > 0) & (d <= TRAVERSE.rive), np.maximum(LONGUE.toit(x), TRAVERSE.toit(d)), LONGUE.toit(x))


def bourrelet(x, y):
    """Ce que la couverture gagne au-dessus du voligeage : elle se bombe et retombe en rouleau sur les rives, comme un toit de chaume.
    Depuis la rue, on voit donc un bandeau d'ardoises au-dessus de la planche de rive ; à l'égout, tout s'amincit."""
    x, y = np.asarray(x, float), np.asarray(y, float)
    rive = lambda d: 1 - (1 - np.clip(d / .55, 0, 1)) ** 2
    u = np.clip((RIVE + .04 - np.abs(x)) / 1.9, 0, 1)
    return .58 * rive(y - AVANT - .05) * rive(ARRIERE - .05 - y) * u * u * (3 - 2 * u)


def deux_toits(t, geste):
    """Bâtit les deux toits avec le même geste, puis tourne le second d'un quart de tour."""
    geste(t, LONGUE)
    u = Toile(t.nom, t.graine + 40)
    geste(u, TRAVERSE)
    return t.coud(u, QUART, (0, CROISEE, 0))


def glisse_dessous(t, depuis, marge):
    """Ce qui dépasse dans l'autre versant remonte juste sous lui : rien ne pend dans la pièce le long des noues. Dehors, sous les débords, on ne touche à rien."""
    for p in t.P[depuis:]:
        z = dessus(p[:, 0], p[:, 1]) - marge
        chez = (p[:, 0] > .02) & (p[:, 0] < M + E) & (p[:, 1] > -E) & (p[:, 1] < P + E)
        p[:, 2] = np.where(chez & (p[:, 2] < z), z, p[:, 2])


class Mur:
    """Un mur vu en face : u le long, z vers le haut, d vers dehors depuis le milieu de l'épaisseur."""

    def __init__(self, origine, u, n):
        self.o, self.u, self.n = vec(origine), vec(u), vec(n)

    def __call__(self, u, z, d=0.):
        return self.o + self.u * u + vec(0, 0, z) + self.n * d


FACADE = Mur((0, -E / 2, 0), (1, 0, 0), (0, -1, 0))
DOS = Mur((0, P + E / 2, 0), (-1, 0, 0), (0, 1, 0))
GAUCHE = Mur((-M - E / 2, 0, 0), (0, -1, 0), (-1, 0, 0))
DROITE = Mur((M + E / 2, 0, 0), (0, 1, 0), (1, 0, 0))

BAIES = [(FACADE, -3.216), (FACADE, 3.216), (DOS, -3.216), (DOS, 3.216)]
BAIE = (1.344, .84, 2.49)                 # largeur, allège, linteau : la grande sablière pose dessus
FENESTRONS = [(GAUCHE, -1.35), (DROITE, CROISEE)]
FENESTRON = (.80, 1.46, 2.28)
COMBLE = (-.95, .84, 3.42, 4.22)          # fenêtre haute du dos : u, largeur, bas, haut
VIGIE = (CROISEE, .90, 3.14, 4.08)        # fenêtre haute du pignon de droite
SABLIERE = (2.635, .27)                   # hauteur et épaisseur de la poutre qui fait le tour de la maison
POTEAU = 1.38                             # axe des deux poteaux du pignon, de part et d'autre de la rosace
ROSACE = (4.20, .80)                      # hauteur du centre, rayon du vitrage
PORTE = (1.44, 2.34)


def mousse(P_, pied=SOL, haut=.95, graine=5):
    """Mousse et éclaboussures, plus fortes au pied du mur."""
    P_ = np.asarray(P_)
    return np.clip(.40 - (P_[..., 2] - pied) / haut * .44 + .62 * nuage(P_, 2.6, graine, 3), 0, .95)


# -- enduits --------------------------------------------------------------------------
@lru_cache(maxsize=None)
def _bois_vus():
    return Colombages().bois


def pres_du_bois(mur, u, z, large=.09):
    """1 contre un bois du pan de bois, 0 à une main de distance."""
    loin = np.full(np.shape(u), 9.)
    for m, pts, demi in _bois_vus():
        if m is not mur:
            continue
        for (a, b), (c, d) in zip(pts[:-1], pts[1:]):
            k = np.clip(((u - a) * (c - a) + (z - b) * (d - b)) / max((c - a) ** 2 + (d - b) ** 2, 1e-9), 0, 1)
            loin = np.minimum(loin, np.hypot(u - a - k * (c - a), z - b - k * (d - b)) - demi)
    return np.clip(1 - loin / large, 0, 1) ** 1.5


def enduit(t, mur, u0, u1, bas, haut, d, trous=(), dehors=True, pas=.11, matiere="Enduit", graine=4, creux=.010, sale=None):
    """Panneau d'enduit dressé à la taloche, percé de ses baies. `haut` : nombre ou fonction de u. `trous` : (u0, u1, z0, z1) ou (u, z, r)."""
    ronds = [x for x in trous if len(x) == 3]
    droits = [x for x in trous if len(x) == 4]
    f = haut if callable(haut) else (lambda u: np.full_like(u, haut))
    def crans(a, b, fixes):
        n = max(1, int(round((b - a) / pas)))
        g = np.linspace(a, b, n + 1)
        for x in fixes:
            if a + 1e-6 < x < b - 1e-6:
                i = np.argmin(np.abs(g - x))
                if 0 < i < len(g) - 1 and abs(g[i] - x) < pas * .5:
                    g[i] = x
                else:
                    g = np.sort(np.append(g, x))
        return np.unique(g.round(6))
    U = crans(u0, u1, [x for q in droits for x in q[:2]])
    if callable(haut):
        H = f(U)
        nz = max(2, int(round((H.max() - bas) / pas)))
        k = np.linspace(0, 1, nz + 1)
        Z = bas + np.maximum(H - bas, .004)[None] * k[:, None]
    else:
        V = crans(bas, haut, [x for q in droits for x in q[2:]])
        Z = np.repeat(V[:, None], len(U), 1)
    nv, nu = Z.shape
    UU = np.repeat(U[None], nv, 0)
    q = np.stack([UU, Z, np.zeros_like(Z)], -1)
    vague = creux * nuage(q, 1.3, graine, 3) + .0035 * nuage(q, 5.5, graine + 3, 2)
    if dehors:                                                                             # passé à la truelle, piqué par la pluie ; contre le bois, il s'est retiré
        au_bois = pres_du_bois(mur, UU, Z)
        vague += .0045 * nuage(q, 9., graine + 5, 2) + .0022 * nuage(q, 21., graine + 9, 1) - .006 * au_bois
    Pw = mur.o + mur.u * UU[..., None] + vec(0, 0, 1) * Z[..., None] + mur.n * (d + vague * (1 if dehors else -1))[..., None]
    i, j = np.meshgrid(np.arange(nv - 1), np.arange(nu - 1), indexing="ij")
    i, j = i.ravel(), j.ravel()
    cu, cz = (U[j] + U[j + 1]) / 2, (Z[i, j] + Z[i + 1, j + 1]) / 2
    garde = np.ones(len(i), bool)
    for a, b, c, e in droits:
        garde &= ~((cu > a) & (cu < b) & (cz > c) & (cz < e))
    for a, c, r in ronds:
        garde &= np.hypot(cu - a, cz - c) > r
    i, j = i[garde], j[garde]
    quad = np.stack([i * nu + j, i * nu + j + 1, (i + 1) * nu + j + 1, (i + 1) * nu + j], 1)
    direct = np.dot(np.cross(mur.u, (0, 0, 1)), mur.n) > 0
    if direct != dehors:
        quad = quad[:, ::-1]
    lu = np.stack([UU, Z], -1).reshape(-1, 2) + vec(t.h(0, 3), t.h(0, 3))
    s = np.zeros(nv * nu) if sale is None else sale(Pw.reshape(-1, 3))
    if dehors:                                                                             # le tanin du chêne tache l'enduit sur une main de large
        s = np.clip(s + au_bois.ravel() * (.85 + .6 * nuage(q.reshape(-1, 3), 4.5, graine + 13, 2)), 0, .95)
    return t.pose(Pw.reshape(-1, 3), quad, lu[quad], matiere, 0, s, .5)


def coulures(mur, baies):
    """Traces de pluie sous les appuis et aux pieds des murs."""
    def f(Q):
        u = (Q - mur.o) @ mur.u
        z = Q[:, 2]
        s = np.clip(.46 - (z - .8) * .36, 0, 1) * (.55 + .6 * nuage(Q, 2.2, 8, 3)) + .26 * np.clip(nuage(Q, .8, 6, 4) * 2.2, 0, 1)
        for c, l, bas in baies:
            bord = np.minimum(np.abs(u - c - l / 2), np.abs(u - c + l / 2))
            s += np.clip(1 - bord / .16, 0, 1) * np.clip(1 - (bas - z) / .7, 0, 1) * (z < bas) * (.45 + .4 * nuage(Q * vec(1, 1, .2), 9, 3, 2))
        s += .40 * np.clip((z - SABLIERE[0] + .75) / .6, 0, 1) * (z < SABLIERE[0]) * (.5 + .8 * nuage(Q * vec(1, 1, .15), 7, 12, 2))      # pleurs sous la poutre
        s += .30 * np.clip(1 - (dessus(Q[:, 0], Q[:, 1]) - z) / .5, 0, 1)
        return np.clip(s, 0, .8)
    return f


def Murs():
    t = Toile("Murs", 21)
    larg, a, b = BAIE
    bas, dos_, cote = .22, -E / 2 + .012, SABLIERE[0] + .03
    for mur, signe in ((FACADE, 0), (DOS, 1)):
        g = 1 if mur is FACADE else -1
        trous = [(c * g - larg / 2, c * g + larg / 2, a, b) for m, c in BAIES if m is mur]
        if mur is FACADE:
            trous.append((-PORTE[0] / 2 - .06, PORTE[0] / 2 + .06, 0, PORTE[1] + .06))
        baies = [((x0 + x1) / 2, larg, a) for x0, x1, z0, _ in trous if z0 > .5]
        enduit(t, mur, -M - .2, M + .2, bas, cote, .125, trous, True, .045, graine=31 + signe, sale=coulures(mur, baies))
        enduit(t, mur, -M, M, 0, cote, dos_, trous, False, .2, "EnduitChaud", 41 + signe, .007)
        haut = lambda u: toit(u) - .05
        rond = [(0, ROSACE[0], ROSACE[1] + .05)] if mur is FACADE else []
        for dehors, d, mat in ((True, .125, "Enduit"), (False, dos_, "EnduitChaud")):
            pale = coulures(mur, ()) if dehors else None
            if mur is DOS:
                pignon_perce(t, mur, -M - .2, M + .2, cote - .06, haut, d, COMBLE, dehors=dehors, matiere=mat, graine=51 + signe, sale=pale)
            else:
                enduit(t, mur, -M - .2, M + .2, cote - .06, haut, d, rond, dehors, .045 if dehors else .075, mat, 51 + signe, sale=pale)
    for mur, c in FENESTRONS:
        trou = [(c - FENESTRON[0] / 2, c + FENESTRON[0] / 2, FENESTRON[1], FENESTRON[2])]
        gauche = mur is GAUCHE
        rive_ = float(toit(M + E / 2)) - .05
        enduit(t, mur, *((-P - .2, .2) if gauche else (-.2, P + .2)), bas, rive_ if gauche else cote, .125, trou, True, .06, graine=61, sale=coulures(mur, [(c, FENESTRON[0], FENESTRON[1])]))
        enduit(t, mur, *((-P, 0) if gauche else (0, P)), 0, rive_ if gauche else cote, dos_, trou, False, .2, "EnduitChaud", 66, .007)
        if not gauche:                                # le mur de droite monte en pignon sous la traverse
            haut = lambda u: dessus(M + E / 2, u) - .05
            for dehors, d, mat in ((True, .125, "Enduit"), (False, dos_, "EnduitChaud")):
                pignon_perce(t, mur, -.2, P + .2, cote - .06, haut, d, VIGIE, dehors=dehors, matiere=mat, graine=71, sale=coulures(mur, ()) if dehors else None)
    # La suie : au-dessus de la chandelle du lit, et des deux lanternes du porche.
    for c, rayon, pas, n in (((M, 5.26, 1.25), (.3, .15, .48), .06, (-1, 0, 0)), ((-1.5, -E, 2.66), (.17, .2, .30), .05, (0, -1, 0)), ((1.5, -E, 2.66), (.17, .2, .30), .05, (0, -1, 0))):
        peint(t, ride(boule(c, rayon), .05, 6, 12), pas, None, .62, .22, lambda m: m.startswith("Enduit"), n)
    # Collisions : murs pleins autour du passage de la porte, pignons en gradins sous la pente.
    h = 2.88
    for x in (-1, 1):
        t.volume((x * (M + .36 + PORTE[0] / 2) / 2, -E / 2, h / 2), (M + .36 - PORTE[0] / 2, E, h))
        t.volume((x * (M + E / 2), P / 2, h / 2), (E, P + 2 * E, h))
    t.volume((0, -E / 2, (PORTE[1] + h) / 2), (PORTE[0], E, h - PORTE[1])), t.volume((0, P + E / 2, h / 2), (L + 2 * E, E, h))
    for z0, z1 in ((h, 3.7), (3.7, 4.6), (4.6, 5.5)):
        for y in (-E / 2, P + E / 2):
            t.volume((0, y, (z0 + z1) / 2), (2 * float(LONGUE.inverse(z1)) - .1, E, z1 - z0))
        t.volume((M + E / 2, CROISEE, (z0 + z1) / 2), (E, 2 * float(TRAVERSE.inverse(z1)) - .1, z1 - z0))
    return t


def pignon_perce(t, mur, u0, u1, bas, haut, d, baie, **k):
    """Un pignon d'enduit, coupé proprement autour de sa fenêtre."""
    c, l, z0, z1 = baie
    a, b = c - l / 2, c + l / 2
    enduit(t, mur, u0, a, bas, haut, d, **k), enduit(t, mur, b, u1, bas, haut, d, **k)
    enduit(t, mur, a, b, bas, z0, d, **k), enduit(t, mur, a, b, z1, haut, d, **k)


# -- soubassement ------------------------------------------------------------------------
RANGS = (SOL, -.245, -.005, .245)          # trois rangs réguliers de pierres plates


EPAIS = .27                               # épaisseur des pierres : elles s'arrêtent avant l'enduit de la pièce


def moellons(t, x0, x1, y, z0, z1, n, axe, **k):
    """Rang de pierres plates bien dressées, à joints minces ; une sur huit est faite de deux morceaux."""
    x = x0
    while x < x1 - 1e-6:
        l = min(t.h(.40, .62), x1 - x)
        if x1 - x - l < .24:
            l = x1 - x
        coupes = [z0, z1] if t.h() > .12 else [z0, z0 + (z1 - z0) * t.h(.42, .58), z1]
        for a, b in zip(coupes[:-1], coupes[1:]):
            c = vec(x + l / 2, y + n * t.h(-.010, .012), (a + b) / 2)
            s = vec(l - t.h(.007, .012), EPAIS, b - a - t.h(.007, .011))
            if axe:
                c, s = c[[1, 0, 2]], s[[1, 0, 2]]
            R = tourne((0, 0, 1), t.h(-.008, .008)) @ tourne((0, 1, 0) if not axe else (1, 0, 0), t.h(-.008, .008))
            bloc(t, c, s, "Calcaire", R, **{**k, "arrondi": t.h(.010, .020), "eclat": t.h(.008, .024)})
        x += l


def Fondation():
    """Moellons de calcaire à joints creux, chaînes d'angle, appui en larmier, et le seuil."""
    t = Toile("Fondation", 22)
    k = dict(eclat=.016, arrondi=.016, relief=.007, maille=.085, use=.55, sale=mousse)
    dehors, pied = .36, SOL - .15                     # la pierre entre dans le sol : aucun jour entre elle et les planches, même sur un quai inégal
    for r in range(len(RANGS) - 1):
        z0, z1 = RANGS[r] if r else pied, RANGS[r + 1]
        angle = .62 if r % 2 else .40                 # boutisse et panneresse alternées aux angles
        autre = .40 if r % 2 else .62
        X, Y0, Y1 = M + dehors, -dehors, P + dehors
        for sx in (-1, 1):
            for y, sy in ((Y0, 1), (Y1, -1)):
                bloc(t, (sx * (X - angle / 2), y + sy * autre / 2, (z0 + z1) / 2), (angle - .01, autre - .01, z1 - z0 - .012), "Calcaire", tourne((0, 0, 1), t.h(-.01, .01)), **{**k, "eclat": .022})
        for s in (-1, 1):
            a, b = sorted((s * .98, s * (X - angle)))
            moellons(t, a, b, Y0 + EPAIS / 2, z0, z1, -1, 0, **k)
        moellons(t, -X + angle, X - angle, Y1 - EPAIS / 2, z0, z1, 1, 0, **k)
        for s in (-1, 1):
            moellons(t, Y0 + autre, Y1 - autre, s * (X - EPAIS / 2), z0, z1, s, 1, **k)
    # Lit de mortier derrière les joints.
    X, q, haut = M + dehors - .020, dict(arrondi=.004, eclat=0, relief=.003, maille=.3, use=0, sale=mousse), RANGS[-1]
    for s in (-1, 1):
        bloc(t, (s * (.98 + X) / 2, -.215, (pied + haut) / 2), (X - .98, .25, haut - pied), "Mortier", **q)
        bloc(t, (s * (X - .125), P / 2, (pied + haut) / 2), (.25, P + .6, haut - pied), "Mortier", **q)
    bloc(t, (0, P + .215, (pied + haut) / 2), (2 * X, .25, haut - pied), "Mortier", **q)
    # Massifs d'angle : le gros poteau de la façade pose sur une pierre qui déborde.
    for s in (-1, 1):
        c = (s * (M + .165), -.165)
        for a, b, l in ((pied, -.20, .68), (-.20, .09, .62), (.09, .245, .66)):
            bloc(t, (*c, (a + b) / 2), (l, l, b - a - .010), "Calcaire", tourne((0, 0, 1), t.h(-.012, .012)), **{**k, "eclat": .020, "arrondi": .020})
    # Larmier : pierre d'appui inclinée, posée sous la sablière.
    def coule(p):
        p = p.copy()
        p[:, 2] -= np.where(p[:, 2] > 0, np.clip(-p[:, 1] / .2, 0, 1) * .03, 0)
        return p
    def larmier(mur, a, b):
        u = a
        R = np.stack([mur.u, -mur.n, vec(0, 0, 1)], 1)
        if np.linalg.det(R) < 0:
            R[:, 0] *= -1
        while u < b - 1e-6:
            l = min(t.h(.6, 1.05), b - u)
            if b - u - l < .35:
                l = b - u
            bloc(t, mur(u + l / 2, RANGS[-1] + .036, .17), (l - .008, .30, .075), "CalcaireUse", R, .014, .012, .003, .1, .5, lambda q_: mousse(q_, .3, 1.3) * .6, deforme=coule)
            u += l
    larmier(FACADE, -M - .41, -.98), larmier(FACADE, .98, M + .41), larmier(DOS, -M - .41, M + .41)
    larmier(GAUCHE, -P - .22, .22), larmier(DROITE, -.22, P + .22)
    # Seuil : une seule grande pierre, creusée par les pas.
    def creuse(p):
        p = p.copy()
        p[:, 2] -= np.where(p[:, 2] > 0, .02 * np.exp(-(p[:, 0] / .42) ** 2), 0)
        return p
    bloc(t, (0, -.19, -.075), (1.94, .40, .15), "CalcaireUse", None, .018, .014, .002, .07, .8, .1, deforme=creuse)
    bloc(t, (0, -.17, -.33), (1.94, .36, .33), "Calcaire", **k)
    zc, zh = (SOL + RANGS[-1] + .06) / 2, RANGS[-1] + .06 - SOL
    for s in (-1, 1):
        t.volume((s * (M + .36 + .98) / 2, -.18, zc), (M + .36 - .98, .36, zh))
        t.volume((s * (M + .18), P / 2, zc), (.36, P + .72, zh))
    t.volume((0, P + .18, zc), (L + .72, .36, zh)), t.volume((0, -.18, -.25), (1.96, .40, .49))
    return t


def Marches():
    """Trois marches de calcaire usées au milieu, mousse dans les angles. La collision est une rampe douce."""
    t = Toile("Marches", 23)
    haut = -SOL / 3
    for i in range(2):
        z1, y1 = -haut * (i + 1), -.37 - .34 * i
        larg, prof = 2.74 + .36 * i, .38
        n = 3 + i % 2
        bords = np.linspace(-larg / 2, larg / 2, n + 1) + np.array([0] + [t.h(-.1, .1) for _ in range(n - 1)] + [0])
        for a, b in zip(bords[:-1], bords[1:]):
            c = (a + b) / 2
            def creuse(p, c=c):
                p = p.copy()
                p[:, 2] -= np.where(p[:, 2] > 0, .024 * np.exp(-((p[:, 0] + c) / .5) ** 2) * (1 + np.clip(-p[:, 1] / .2, -1, 1)) * .7, 0)
                return p
            h = z1 - SOL + .05
            bloc(t, (c, y1 - prof / 2 + .02 + t.h(-.008, .008), z1 - h / 2), (b - a - .009, prof, h), "CalcaireUse", tourne((0, 0, 1), t.h(-.006, .006)), .02, .02, .003, .07, .85,
                 lambda q: np.clip(mousse(q, SOL, .8) * .5 * np.clip(np.abs(q[:, 0]) / 1.0, .15, 1), 0, 1), deforme=creuse)
    a = atan2(-SOL, 1.08)
    t.volume((0, -.37 - .54 + .05, SOL / 2 - .06), (2.74, 1.20, .12), 0, 0, a)
    return t


# -- pans de bois ------------------------------------------------------------------------------
def Colombages():
    """Pans de bois chevillés, visibles dehors et dedans : sablières, poteaux, écharpes, décharges, linteaux."""
    t = Toile("Colombages", 24)
    t.bois = []                                                                            # axes des bois, pour que l'enduit sache où ils sont
    sale = .12

    def bois(mur, a, b, large, prof=E + .025, d=.0, matiere="Charpente", chanfrein=.018, **k):
        k.setdefault("sale", sale)
        t.bois.append((mur, (a, b), large / 2))
        return poutre(t, mur(*a, d), mur(*b, d), large, prof, matiere, mur.n, chanfrein, 1.35, **k)

    def chevilles(mur, *points):
        for u, z in points:
            for s in (-1, 1):
                cheville(t, mur(u + s * t.h(.025, .045), z + t.h(-.02, .02), E / 2 + .008), mur.n, .012, .012)

    def courbe_forte(mur, a, m, b, large=.24, d=.001):
        """Pièce tirée d'un bois courbe : a, b aux bouts, m où passe la courbe."""
        pa, pm, pb = mur(*a, d), mur(*m, d), mur(*b, d)
        t.bois.append((mur, tuple(map(tuple, courbe([(*a, 0), (*m, 0), (*b, 0)], 6)[:, :2])), large / 2))
        return poutre(t, pa, pb, large, E + .034, "Charpente", mur.n, .020, 1.2, axe=courbe([pa, pm, pb], 12), use=.42, sale=sale)
    larg, a, b = BAIE
    zs, hs = SABLIERE
    sous, sur = zs - hs / 2, zs + hs / 2
    X = M + E / 2
    for mur in (FACADE, DOS):
        avant = mur is FACADE
        pied = RANGS[-1] + .06
        if avant:
            for s in (-1, 1):
                bois(mur, (s * .84, .735), (s * (X + .12), .735), .17, E + .04)
        else:
            bois(mur, (-X - .12, .735), (X + .12, .735), .17, E + .04)
        bois(mur, (-X - .17, zs), (X + .17, zs), hs, E + .10)                                # la grande sablière pose sur la porte et les fenêtres
        for s in (-1, 1):
            bois(mur, (s * X, pied), (s * X, sous + .03), .41, E + .12, chanfrein=.030, use=.5)  # poteaux corniers, taillés dans des billes entières
            for u in (3.216 - larg / 2 - .075, 3.216 + larg / 2 + .075):
                bois(mur, (s * u, .70), (s * u, sous + .03), .15, E + .01)
                chevilles(mur, (s * u, zs), (s * u, .74))
            chevilles(mur, (s * X, zs + .06), (s * X, zs - .06), (s * X, .75), (s * X, sous - .12))
            if avant:
                bois(mur, (s * .90, 0), (s * .90, sous + .03), .30, E + .11, chanfrein=.024, use=.5)   # poteaux d'huisserie
                chevilles(mur, (s * .90, zs), (s * .90, .74), (s * .90, 2.40))
            else:
                bois(mur, (s * .84, .69), (s * .84, sous + .03), .19)
                courbe_forte(mur, (s * .90, 1.42), (s * 1.30, 2.10), (s * 2.14, 2.47), .20)
                chevilles(mur, (s * .84, zs), (s * .84, .74))
        if avant:
            bois(mur, (-.94, 2.42), (.94, 2.42), .16, E + .08)                              # linteau de porte
            zr = ROSACE[0]
            for s in (-1, 1):                                                               # deux poteaux et quatre bois courbes tiennent la rosace
                bois(mur, (s * POTEAU, sur - .02), (s * POTEAU, float(toit(POTEAU)) - .12), .30, E + .10, chanfrein=.024, use=.5)
                chevilles(mur, (s * POTEAU, sur + .10), (s * POTEAU, zs), (s * POTEAU, zr - .35), (s * POTEAU, zr + .30))
                courbe_forte(mur, (s * 1.26, zr - .30), (s * 1.06, zr - .92), (s * .46, sur + .04), .20)
                courbe_forte(mur, (s * 1.24, zr + .30), (s * 1.00, zr + .84), (s * .40, zr + 1.36), .19)
                courbe_forte(mur, (s * 1.48, sur + .03), (s * 1.84, zr - .64), (s * 2.52, float(toit(2.52)) - .24), .28)
                chevilles(mur, (s * 1.60, sur + .22), (s * 1.16, zr - .62))
        else:
            u, l, z0, z1 = COMBLE
            for x in (u - l / 2 - .07, u + l / 2 + .07):
                bois(mur, (x, sur - .02), (x, float(toit(x)) - .12), .16)
            bois(mur, (u - l / 2, z0 - .06), (u + l / 2, z0 - .06), .14), bois(mur, (u - l / 2, z1 + .06), (u + l / 2, z1 + .06), .14)
            bois(mur, (.62, sur - .02), (.62, float(toit(.62)) - .12), .24, E + .07)
            for s in (-1, 1):
                bois(mur, (s * 2.36, sur - .02), (s * 2.36, float(toit(2.36)) - .10), .26, E + .07)
                chevilles(mur, (s * 2.36, sur + .10))
                courbe_forte(mur, (s * 2.50, sur + .03), (s * 2.82, 3.24), (s * 3.40, float(toit(3.40)) - .22), .22)
            courbe_forte(mur, (.74, 4.72), (1.16, 4.20), (2.24, 3.86), .20)
    for mur, c in FENESTRONS:
        g = -1 if mur is GAUCHE else 1
        bois(mur, (-.1 * g, .735), (g * (P + .1), .735), .16)
        bois(mur, (-.60 * g, zs), (g * (P + .60), zs), hs, E + .08)                          # elle sort sous les rives et les porte
        l = FENESTRON[0] / 2 + .08
        pos = abs(c)
        poteaux = sorted([x for x in (1.27, 2.54, 3.81, 5.09, 6.36) if abs(x - pos) > l + .12] + [pos - l, pos + l])
        for x in poteaux:
            bois(mur, (g * x, .69), (g * x, sous + .03), .16)
            chevilles(mur, (g * x, .74), (g * x, zs))
        bois(mur, (g * (pos - l), FENESTRON[1] - .07), (g * (pos + l), FENESTRON[1] - .07), .13), bois(mur, (g * (pos - l), FENESTRON[2] + .07), (g * (pos + l), FENESTRON[2] + .07), .13)
        rang = [0, *poteaux, P]
        for i in (0, len(rang) - 2):                                                       # une grande décharge courbe à chaque bout, rien entre les poteaux
            x0, x1 = rang[i] + .1, rang[i + 1] - .1
            h = ((x0, 1.10), (x0 + .20, 1.95), (x1, 2.45)) if i == 0 else ((x1, 1.10), (x1 - .20, 1.95), (x0, 2.45))
            courbe_forte(mur, *((g * u, z) for u, z in h), .22, -.002)
    # Pignon de droite, sous la traverse : sa fenêtre entre deux poteaux, deux grandes écharpes.
    c, l, z0, z1 = VIGIE
    bois(DROITE, (c - l / 2, z0 - .07), (c + l / 2, z0 - .07), .15, E + .05), bois(DROITE, (c - l / 2, z1 + .07), (c + l / 2, z1 + .07), .15, E + .05)
    bois(DROITE, (c, z1 + .13), (c, TRAVERSE.faite - .30), .20, E + .05)
    for s in (-1, 1):
        d = l / 2 + .10
        bois(DROITE, (c + s * d, sur - .02), (c + s * d, float(TRAVERSE.toit(d)) - .12), .22, E + .07)
        bois(DROITE, (c + s * 1.56, sur - .02), (c + s * 1.56, float(TRAVERSE.toit(1.56)) - .12), .28, E + .09, chanfrein=.024, use=.5)
        courbe_forte(DROITE, (c + s * .66, z1 + .05), (c + s * .98, z1 - .30), (c + s * 1.46, z1 - .95), .18)
        courbe_forte(DROITE, (c + s * 1.72, sur + .03), (c + s * 2.02, 3.10), (c + s * 2.46, float(TRAVERSE.toit(2.46)) - .22), .24)
        chevilles(DROITE, (c + s * 1.56, sur + .10), (c + s * 1.56, zs), (c + s * d, sur + .10), (c + s * d, z1 + .07))
    return t


# -- charpente --------------------------------------------------------------------------------
CONDUIT = (FOYER, 7.0, 1.08, .94)          # x, y, largeur, profondeur de la souche
POELE = (-3.20, 1.78, 1.04, .88)           # le poêle de l'entrée : sa souche se voit de la rue, à gauche du pignon
CONDUITS = (CONDUIT, POELE)                # toutes deux percent le versant de gauche
CHEVETRES = [tuple(LONGUE.descente(-c[0] + k * (c[2] / 2 + .06)) for k in (-1, 1)) for c in CONDUITS]
PANNES = {id(LONGUE): (LONGUE.descente(POTEAU), LONGUE.descente(3.25)), id(TRAVERSE): (TRAVERSE.descente(1.56),)}


def sous_toiture(t, pan):
    """Le feutre sombre tendu entre les voliges et les ardoises : sans lui, le jour passait au croisement des joints et autour des conduits.
    Il entre dans la pierre des souches ; chaque lé recouvre le suivant."""
    large = .172
    for sens in (-1, 1):
        for i in range(int(pan.long / large) + 1):
            haut_, bas_ = i * large, min((i + 1) * large + .02, pan.long - .03)
            if bas_ - haut_ < .03:
                continue
            (x, z), _, n = pan.pente(np.array([max(haut_, .004), bas_]), sens, .0035)
            for a, b in pan.plages(min(i * large, pan.long), sens, .03, .03):
                coupes = [a, b]
                for cx, cy, lx, ly in CONDUITS:
                    if pan is LONGUE and abs(x.mean() - cx) < lx / 2:                                 # le lé s'arrête dans l'épaisseur de la souche
                        coupes[1:1] = [cy - ly / 2 + .05, cy + ly / 2 - .05]
                coupes.sort()
                for y0, y1 in zip(coupes[::2], coupes[1::2]):
                    dessus_ = np.array([(x[0], y0, z[0]), (x[1], y0, z[1]), (x[1], y1, z[1]), (x[0], y1, z[0])])
                    pts = np.concatenate([dessus_, dessus_ - np.stack([n[0], 0 * n[0], n[1]], 1)[[0, 1, 1, 0]] * .003])
                    f = np.array([(0, 1, 2, 3), (7, 6, 5, 4), (4, 5, 1, 0), (5, 6, 2, 1), (6, 7, 3, 2), (7, 4, 0, 3)])
                    f = f if sens > 0 else f[:, ::-1]
                    t.pose(pts, f, pts[f][..., (1, 0)], "Suie", use=0., sale=.3, lisse=False)


def Charpente():
    """Deux faîtières qui se croisent, pannes, chevrons courbes, noues, voligeage, une ferme et un grand entrait, tels qu'on les voit d'en dessous."""
    t = Toile("Charpente", 25)

    def versants(t, pan):
        d0, d1 = pan.y0 + (.10 if pan is LONGUE else 0), pan.y1 - .10
        poutre(t, (0, d0, pan.faite - .30), (0, d1, pan.faite - .30), .20, .26, "Charpente", (0, 0, 1), .018, 1.2, pas=.22, sale=.1)
        for sens in (-1, 1):
            for i, s in enumerate(PANNES[id(pan)]):
                for a, b in pan.plages(s, sens, .10, .10):
                    if i:                                                                   # la panne basse s'arrête dans les murs
                        a, b = max(a, -E), min(b, P + E)
                    (x, z), _, n = pan.pente(s, sens, -.245)
                    bouts = [a, b]
                    for cx, cy, lx, ly in CONDUITS:                                         # une panne qui croise une souche s'y appuie, sans la traverser
                        if pan is LONGUE and abs(x - cx) < lx / 2 + .08:
                            bouts[1:1] = [cy - ly / 2 + .05, cy + ly / 2 - .05]
                    for a, b in zip(bouts[::2], bouts[1::2]):
                        poutre(t, (x, a, z), (x, b, z), .17, .20, "Charpente", (n[0], 0, n[1]), .016, 1.2, pas=.22, sale=.1)
            # Chevrons : ils suivent la courbe et portent les débords.
            n = int(round((pan.y1 - pan.y0) / .56)) + 1
            for y in np.linspace(pan.y0 + .05, pan.y1 - .05, n):
                y = y + (t.h(-.03, .03) if pan.y0 + .1 < y < pan.y1 - .1 else 0)
                bas = pan.fin(y, sens)
                bas -= .03 if bas > pan.long - .01 else .07
                trous = [(.02, bas)]
                for (_, cy, _, ly), (haut_, bas_) in zip(CONDUITS, CHEVETRES):                 # le chevêtre laisse passer la cheminée
                    if pan is LONGUE and sens < 0 and abs(y - cy) < ly / 2 + .13:
                        trous = [(.02, haut_), (bas_, bas)]
                for a, b in trous:
                    if b - a < .22:
                        continue
                    s = np.linspace(a, b, max(4, int((b - a) / .33)))
                    (x, z), _, _ = pan.pente(s, sens, -.083)
                    axe = np.stack([x, np.full_like(x, y), z], 1)
                    poutre(t, axe[0], axe[-1], .095, .115, "Charpente", (0, 0, 1), .011, 1., fente=False, axe=axe, sale=.08, use=.3)
            # Voliges : vues du dessous entre les chevrons.
            large = .172
            for i in range(int(pan.long / large)):
                s = (i + .5) * large
                (x, z), d, nn = pan.pente(s, sens, -.0125)
                for a, b in pan.plages(s, sens, .10, .03):
                    coupes = [a, t.h(a + .3 * (b - a), a + .7 * (b - a)), b] if b - a > 2.4 else [a, b]
                    for (_, cy, _, ly), (haut_, bas_) in zip(CONDUITS, CHEVETRES):
                        if pan is LONGUE and sens < 0 and haut_ < s < bas_:
                            g0, g1 = cy - ly / 2 - .09, cy + ly / 2 + .09
                            k = next((i for i, c in enumerate(coupes[:-1]) if c is not None and coupes[i + 1] is not None and c < g0 and g1 < coupes[i + 1]), None)
                            if k is None:                                                       # le joint tombait dans la trémie
                                coupes = [c for c in coupes if c is None or not g0 - .2 < c < g1 + .2]
                                k = next(i for i, c in enumerate(coupes[:-1]) if c is not None and coupes[i + 1] is not None and c < g0 and g1 < coupes[i + 1])
                            coupes[k + 1:k + 1] = [g0, None, g1]
                    for y0, y1 in zip(coupes[:-1], coupes[1:]):
                        if y0 is not None and y1 is not None:
                            planche(t, (x, y0, z), (x, y1 - .003, z), large - .004, .025, "Solive", (nn[0], 0, nn[1]), .4, 1.3, .003, .15, .06)
    deux_toits(t, versants)
    glisse_dessous(t, 0, .40)
    deux_toits(t, sous_toiture)
    for (_, cy, _, ly), c in zip(CONDUITS, CHEVETRES):
        for s in (c[0] - .03, c[1] + .03):                                                     # chevêtre autour du conduit
            (x, z), _, nn = pente(s, -1, -.083)
            poutre(t, (x, cy - ly / 2 - .37, z), (x, cy + ly / 2 + .33, z), .10, .115, "Charpente", (nn[0], 0, nn[1]), .011, .9, fente=False)
    # Noues : deux gros arêtiers descendent de la croisée jusqu'aux coins du toit.
    for cote in (-1, 1):
        x = np.linspace(.04, RIVE - .10, 22)
        z = LONGUE.toit(x)
        axe = np.stack([x, CROISEE + cote * TRAVERSE.inverse(z), z - .225], 1)
        poutre(t, axe[0], axe[-1], .24, .23, "Charpente", (0, 0, 1), .020, 1.2, axe=axe, sale=.1)
    # Clé pendante : elle descend de la croisée, tournée au bout, et quatre bras courbes la tiennent.
    z = LONGUE.faite
    poutre(t, (0, CROISEE, z - .98), (0, CROISEE, z - .22), .21, .21, "Charpente", (0, -1, 0), .024, 1., sale=.06, use=.5)
    for zz, l in ((z - .94, .27), (z - .50, .25)):
        bloc(t, (0, CROISEE, zz), (l, l, .05), "Charpente", None, .012, .004, .002, .06, .7, .1, fil=0)
    tour(t, [(.0, 0), (.040, .008), (.062, .05), (.050, .10), (.030, .125), (.066, .16), (.088, .205), (.080, .25), (.0, .26)], (0, CROISEE, z - 1.22), "Charpente", 20, use=.6)
    for d, bout in (((-1, 0), None), ((1, 0), None), ((0, -1), None), ((0, 1), None)):
        d = vec(*d, 0)
        loin = 1.28 if d[0] < 0 else 1.02
        haut = float(toit(loin)) - .36 if d[0] < 0 else z - .42
        pa, pb = vec(0, CROISEE, z - .84) + d * .08, vec(0, CROISEE, haut) + d * loin
        poutre(t, pa, pb, .12, .14, "Charpente", (0, 0, 1), .016, 1., axe=courbe([pa, pa + d * .34 + vec(0, 0, .10), pb], 9), use=.45)
    # Grand entrait au droit de la croisée, du long pan jusqu'au pignon, avec ses aisseliers et l'arbalétrier de gauche.
    zt = SABLIERE[0] + .08
    poutre(t, (-M - .05, CROISEE, zt), (M + .05, CROISEE, zt), .24, .29, "Charpente", (0, 0, 1), .022, 1.3, fleche=.035, sale=.06, use=.45)
    def arbaletrier(y, sens, haut=.05, bas=5.95):
        s = np.linspace(haut, bas, 14)
        (x, zz), _, _ = pente(s, sens, -.255)
        axe = np.stack([x, np.full_like(x, y), zz], 1)
        poutre(t, axe[0], axe[-1], .18, .23, "Charpente", (0, 0, 1), .018, 1.2, axe=axe, sale=.08)
    arbaletrier(CROISEE, -1)
    for s in (-1, 1):
        pa, pb = vec(s * (M - .02), CROISEE, 1.62), vec(s * (M - .92), CROISEE, zt - .12)
        if s < 0:                                                                          # à droite, c'est la fenêtre du mur qui prend cette place
            poutre(t, pa, pb, .15, .17, "Charpente", (0, 0, 1), .018, 1., axe=courbe([pa, vec(s * (M - .18), CROISEE, 2.26), pb], 12), use=.5)
            poutre(t, vec(s * (M - .035), CROISEE, .98), vec(s * (M - .035), CROISEE, zt), .18, .10, "Charpente", (-s, 0, 0), .014, 1., sale=.08)
    # Ferme du fond, au-dessus de la mezzanine : arbalétriers, entrait retroussé assez haut pour passer debout, poinçon.
    y, zc = 5.85, 4.90
    for sens in (-1, 1):
        arbaletrier(y, sens)
    demi = float(LONGUE.inverse(zc + .34))
    poutre(t, (-demi - .1, y, zc), (demi + .1, y, zc), .17, .21, "Charpente", (0, 0, 1), .018, 1.2, fleche=.03, sale=.06)
    poutre(t, (0, y, zc + .08), (0, y, LONGUE.faite - .38), .17, .17, "Charpente", (0, -1, 0), .016, 1., sale=.06)
    for s in (-1, 1):
        for p in ((s * (demi - .12), zc), (s * .05, zc)):
            for f in (-1, 1):
                cheville(t, (p[0], y + f * .088, p[1] + t.h(-.03, .03)), (0, f, 0), .012, .012)
    t.volume((0, y, zc), (2 * demi, .18, .22)), t.volume((0, CROISEE, zt), (L, .24, .29))
    # Le toit arrête les caméras et les projectiles : des dalles qui suivent la pente, versant par versant.
    for pan in (LONGUE, TRAVERSE):
        bornes = np.linspace(0, pan.long, 5)
        for sens in (-1, 1):
            for s0, s1 in zip(bornes[:-1], bornes[1:]):
                (x, z), d, _ = pan.pente((s0 + s1) / 2, sens, -.06)
                a = atan2(-d[1], abs(d[0]))
                for y0, y1 in pan.plages((s0 + s1) / 2, sens, .30):
                    if pan is LONGUE:                                                       # remontées sous les ardoises bombées : rien ne s'y enfonce
                        t.volume((x, (y0 + y1) / 2, z + float(bourrelet(x, CROISEE))), (s1 - s0 + .04, y1 - y0, .14), 0, sens * a)
                    else:
                        t.volume(((y0 + y1) / 2, CROISEE - x, z + float(bourrelet((y0 + y1) / 2, CROISEE - x))), (y1 - y0, s1 - s0 + .04, .14), 0, 0, sens * a)
    return t


# -- couverture ---------------------------------------------------------------------------------
def rives(t, pan, y, n, ep=.085):
    """Planche de rive cintrée d'un seul bois, doublée d'une moulure et d'un chant en feuilles."""
    for sens in (-1, 1):
        s = np.linspace(.0, pan.long + .03, 30)
        for creux, w, h, d in ((-.165, ep, .36, 0), (-.020, ep + .05, .062, .012), (-.348, ep + .035, .046, .012), (-.088, ep + .016, .022, .004)):
            (x, z), _, _ = pan.pente(s, sens, creux)
            axe = np.stack([x, np.full_like(x, y + n * d), z], 1)
            poutre(t, axe[0], axe[-1], w, h, "Charpente", (0, 0, 1), .012, 1.3, fente=h > .3, axe=axe, use=.55, sale=.12)
        for s_ in np.arange(.5, pan.long - .2, .46):                                      # clous forgés
            (x, z), _, _ = pan.pente(s_, sens, -.20)
            clou(t, (x, y + n * ep * .54, z), (0, n, 0), .016)


def poincon(t, pan, y, n):
    """Poinçon sculpté, qui dépasse du faîte et pend devant le pignon."""
    o = pan.faite - 6.32
    poutre(t, (0, y + n * .05, 5.46 + o), (0, y + n * .05, 6.66 + o), .26, .18, "Charpente", (0, n, 0), .024, 1.2, use=.55, sale=.15)
    for z, l, h in ((6.70, .33, .07), (6.53, .30, .05), (5.94, .31, .06), (5.47, .30, .07)):
        bloc(t, (0, y + n * .05, z + o), (l, .235, h), "Charpente", None, .014, .006, .002, .06, .7, .2, fil=0)
    A = []
    for z, k in ((6.73, 1.), (6.76, 1.06), (6.85, .72), (7.02, .10)):                       # pointe de diamant
        A.append([(s * .135 * k, y + n * .05 + f * .10 * k, z + o) for s, f in ((-1, -1), (1, -1), (1, 1), (-1, 1))])
    t.peau(np.array(A), "Charpente", bouts=(True, True), use=.7, sale=.15)
    tour(t, [(.0, 0), (.05, .01), (.068, .06), (.045, .11), (.026, .14), (.042, .18), (.036, .23), (.0, .30)], (0, y + n * .05, 5.16 + o), "Charpente", 16, use=.6)
    for k in (-1, 1):
        tube(t, spirale((k * .060, y + n * .142, 6.22 + o), ((k, 0, 0), (0, 0, 1)), .052, .010, 1.5, -6.4, 22), np.linspace(1, .6, 22), "Charpente", plat=(.018, .016), haut=(0, n, 0), use=.9, sale=.2)


def Rives():
    """Ce qui borde le toit : rives courbes, poinçons, corbeaux taillés au bout des pannes, bras de coin, aisseliers des égouts."""
    t = Toile("Rives", 26)

    def pignons(t, pan):
        for y, n in ([(pan.y0, -1)] if pan is LONGUE else []) + [(pan.y1, 1)]:
            mur = {(LONGUE, -1): -E, (LONGUE, 1): P + E, (TRAVERSE, 1): M + E}[pan, n]
            rives(t, pan, y, n), poincon(t, pan, y + n * .02, n)
            for sens in (-1, 1):                                                          # têtes de panne : un corbeau taillé serre la rive, sa console descend sur le poteau
                (x, z), _, _ = pan.pente(PANNES[id(pan)][0], sens, -.245)
                bloc(t, (x, y + n * .045, z + .02), (.30, .20, .30), "Charpente", None, .024, .010, .004, .06, .7, .15, fil=2)
                bloc(t, (x, y + n * .055, z + .19), (.35, .235, .05), "Charpente", None, .012, .006, .002, .06, .7, .2, fil=0)
                bloc(t, (x, y + n * .055, z - .155), (.25, .18, .055), "Charpente", None, .014, .006, .002, .06, .7, .2, fil=0)
                console(t, (x, mur, z - .10), (0, n, 0), abs(y - mur) - .02, .52, .22)
    deux_toits(t, pignons)
    # Coins : la sablière du long pan sort sur un corbeau, un bras courbe part du poteau vers la pointe de la rive.
    zs, hs = SABLIERE
    X = M + E / 2
    for sx in (-1, 1):
        for y, n in ((-E, -1), (P + E, 1)):
            console(t, (sx * X, y - n * .01, zs - hs / 2 + .01), (0, n, 0), .46, .62, .26, use=.6)
            bloc(t, (sx * X, y + n * .315, zs), (E + .12, .09, hs + .03), "Charpente", None, .026, .010, .004, .06, .7, .2, fil=1)
            a, b = vec(sx * (X + .16), y + n * .02, 1.86), vec(sx * (RIVE - .10), y + n * .50, float(toit(RIVE - .10)) - .20)
            poutre(t, a, b, .15, .17, "Charpente", (sx * .7, n * .7, 0), .020, 1.2, axe=courbe([a, a * .62 + b * .38 + vec(0, 0, .16), b], 12), use=.55, sale=.12)
    # Aisseliers sous les égouts : tout le long pan de gauche, et le bout du long pan de droite. Le premier s'appuie au poteau du fenestron, jamais devant.
    for sens, rang, y0 in ((-1, (.87, 3.81, 6.36), AVANT + .06), (1, (6.95,), CROISEE + TRAVERSE.rive + .06)):
        x1 = RIVE - .17
        z1 = float(toit(x1)) - .205
        for y in rang:
            a_, b_ = vec(sens * (M + E + .02), y, 1.88), vec(sens * x1, y, z1)
            poutre(t, a_, b_, .14, .17, "Charpente", (0, 1, 0), .018, 1.1, axe=courbe([a_, vec(sens * (M + E + .12), y, 2.36), b_], 10), use=.5, sale=.1)
            poutre(t, (sens * (M + E + .01), y, 1.74), (sens * (M + E + .01), y, zs - hs / 2), .18, .09, "Charpente", (sens, 0, 0), .014, 1., use=.4, sale=.1)
        poutre(t, (sens * x1, y0, z1), (sens * x1, ARRIERE - .06, z1), .13, .15, "Charpente", (0, 0, 1), .016, 1.1, pas=.22, use=.4, sale=.12)
    return t


def Ardoises():
    """Ardoises épaisses, rang par rang : deux centimètres de schiste, dix-neuf de pureau, chaque rang porté par les deux du dessous.
    Les deux toits se marient dans les noues, puis la couverture se bombe (voir `bourrelet`)."""
    t = Toile("Ardoises", 27)

    def couvre(t, pan):
        h = t.h
        y0, y1 = pan.y0 - (.125 if pan is LONGUE else .0), pan.y1 + .125                   # les ardoises débordent la rive : on voit leur tranche
        raide = lambda y: float(np.hypot(1, (bourrelet(0, y + .02) - bourrelet(0, y - .02)) / .04)) if pan is LONGUE else 1.   # le rouleau étire : on y pose plus étroit et plus épais
        for sens in (-1, 1):
            s, joints = pan.long + .040, []
            while s > .10:
                pureau = .172 + .030 * (s / pan.long)
                long, leve = pureau * 2.1, .020 / pureau
                haut = max(s - long, -.02)
                (x, z), d, n = pan.pente(max((s + haut) / 2, .02), sens)
                R = np.array([np.cross((d[0], 0, d[1]), (n[0], 0, n[1])), (d[0], 0, d[1]), (n[0], 0, n[1])])
                (x, z), _, _ = pan.pente(max(haut, 0), sens, .012)
                avant, joints = joints, []
                for a, b in pan.plages(min((s + haut) / 2, pan.long), sens, .11):
                    noue_a, noue_b = a > pan.y0 + .01 if pan is LONGUE else True, b < pan.y1 - .01
                    a, b = a if noue_a else y0 + h(-.012, .012), b if noue_b else y1 + h(-.012, .012)
                    for c, n_ in ([] if noue_a else [(a, 1)]) + ([] if noue_b else [(b, -1)]):    # la rive est feuilletée : trois ardoises de plus sous chaque rang
                        for k in range(1, 4):
                            _pose_ardoise(t, x - R[2, 0] * .019 * k, c + n_ * (.11 + h(-.006, .012) + .006 * k), z - R[2, 2] * .019 * k, R, .22, s - haut - h(.0, .035), s / pan.long, 0., h(.017, .021), leve, .7)
                    y = a
                    while y < b - .001:
                        f = raide(y + .10)
                        l = h(.22, .32) / f
                        for _ in range(4):                                                  # un joint ne tombe jamais sur celui du rang d'en dessous
                            if min((abs(y + l - j) for j in avant), default=1) > .055 / f:
                                break
                            l = h(.20, .34) / f
                        l = b - y if b - y - l < .13 / f else l
                        c = y + l / 2
                        q = x + d[0] * (s - haut) * .7
                        if not any(pan is LONGUE and sens < 0 and abs(c - cy) < ly / 2 + .04 and abs(q - cx) < lx / 2 for cx, cy, lx, ly in CONDUITS):
                            creux = max(np.exp(-abs(c - a) / .24) if noue_a else 0, np.exp(-abs(c - b) / .24) if noue_b else 0)
                            rive = max(0 if noue_a else np.exp(-abs(c - a) / .20), 0 if noue_b else np.exp(-abs(c - b) / .20))
                            _pose_ardoise(t, x, c, z, R, l - .006, s - haut, s / pan.long, creux, h(.017, .023) * f, leve * f, rive)
                        y += l
                        joints.append(y)
                s -= pureau
        # Faîtières taillées dans le schiste, à recouvrement, scellées au mortier et prises par la mousse.
        y = y0
        while y < pan.y1:
            l = min(.44, pan.y1 + .05 - y)
            a = np.linspace(-1.18, 1.18, 11)
            r1, serre = .178, 1. if pan is LONGUE else .80
            ex = np.stack([np.sin(a) * r1 * serre, 0 * a, np.cos(a) * r1], 1)
            de = np.stack([np.sin(a[::-1]) * (r1 - .024) * serre, 0 * a, np.cos(a[::-1]) * (r1 - .024)], 1)
            tour_ = np.concatenate([ex, de])
            dx, dz = h(-.006, .006), h(-.005, .005) + .030
            an = [tour_ * k + vec(dx, yy, pan.faite - .130 + dz) for k, yy in ((1.03, y), (1.05, y + .02), (1.05, y + .05), (1., y + .065), (.99, y + l * .5), (.985, y + l + .035))]
            t.peau(np.array(an), "Ardoise", sale=h(.15, .85), use=.45)
            y += l
        for s in (-1, 1):                                                                  # le mortier de scellement affleure à peine, noirci
            x = .158 * serre
            z = float(pan.toit(x)) + .060
            for c in np.arange(y0 + .02, pan.y1, .31):
                bloc(t, (s * x, c + .15, z + h(-.004, .004)), (.030, .31 + h(0, .03), .030), "Mortier", None, .008, .008, .006, .05, .1, h(.55, .95))
    deux_toits(t, couvre)
    glisse_dessous(t, 0, .022)
    for p in t.P:
        p[:, 2] += bourrelet(p[:, 0], p[:, 1])
    return t


def _pose_ardoise(t, x, c, z, R, l, long, bas, noue, ep, leve, rive=0., egout=None):
    """Une ardoise posée à plat sur les deux d'en dessous. `bas` : 0 au faîte, 1 à l'égout ; `noue`, `rive` : 1 là où l'eau et la mousse s'arrêtent."""
    h = t.h
    q = vec(x, c, z)
    tache = np.clip((nuage(q[None], .8, 9, 3)[0] - .30) * 1.4, 0, .35)
    vert = np.clip(.05 + tache + .25 * (bas > .93) + .70 * noue * h(.4, 1.2) + .55 * rive * h(0, 1.3), 0, .95)
    ar = np.clip(t.h(-.018, .018) + t.h(-.018, .018), -.032, .032)
    Rz = np.stack([R[0] * cos(ar) + R[1] * sin(ar), R[1] * cos(ar) - R[0] * sin(ar), R[2]])
    leve = leve * h(1., 1.10)
    releve = np.stack([Rz[0], unit(Rz[1] + Rz[2] * leve), unit(Rz[2] - Rz[1] * leve)])
    ardoise(t, q + R[1] * h(-.006, .008), releve, l, long, ep, casse=.03 + .06 * (bas > .93), sale=vert, dessous=bool(rive > .25 or (bas > .96 if egout is None else egout)))


def Cheminee():
    """Les deux souches de pierre moussue : celle de l'âtre, au fond, et celle du poêle, qu'on voit de la rue à gauche du pignon."""
    t = Toile("Cheminee", 28)
    _souche(t, CONDUIT, 4.06, 6.95, 0), _souche(t, POELE, 3.30, 6.85, 1)
    return t


def _souche(t, conduit, pied, tete, rang):
    """Une souche : assises croisées, solin de plomb, couronne en ressauts, un conduit de cuivre noirci."""
    cx, cy, lx, ly = conduit
    gonfle = float(bourrelet(cx, cy))
    z, r = pied, 0
    k = dict(eclat=.026, arrondi=.026, relief=.010, maille=.075, use=.6)
    def vert(q):
        return np.clip(.16 + .55 * nuage(q, 1.9, 4, 3) + .55 * np.clip((q[:, 2] - tete) / .5, 0, 1) + .35 * np.clip((tete - 1.3 - q[:, 2]) / .7, 0, 1), 0, .95)
    def assises(z0, z1, a, b, e=.24, r=0, sale=vert):
        for s in (-1, 1):
            if r % 2:
                assise(t, cx - a / 2, cx + a / 2, cy + s * (b - e) / 2, z0, z1, e, normale=s, long=(.24, .56), sale=sale, **k)
                assise(t, cy - b / 2 + e, cy + b / 2 - e, cx + s * (a - e) / 2, z0, z1, e, normale=s, axe=1, long=(.22, .46), sale=sale, **k)
            else:
                assise(t, cy - b / 2, cy + b / 2, cx + s * (a - e) / 2, z0, z1, e, normale=s, axe=1, long=(.24, .50), sale=sale, **k)
                assise(t, cx - a / 2 + e, cx + a / 2 - e, cy + s * (b - e) / 2, z0, z1, e, normale=s, long=(.22, .52), sale=sale, **k)
    while z < tete:
        h = t.h(.17, .27)
        assises(z, z + h, lx, ly, r=r)
        z, r = z + h, r + 1
    bloc(t, (cx, cy, (pied + z) / 2), (lx - .07, ly - .07, z - pied), "Mortier", None, .004, 0, .003, .3, 0, .35)
    for a, h in ((.12, .12), (.26, .17), (.16, .10)):
        assises(z, z + h, lx + a, ly + a, .34, r)
        z, r = z + h, r + 1
    bloc(t, (cx, cy, z - .03), (lx + .04, ly + .04, .14), "Mortier", None, .04, .012, .010, .1, .2, .6)
    h = .44                                                                              # un seul conduit de cuivre, bruni par les feux, et son col roulé
    profil = [(.0, .0), (.300, 0), (.300, .030), (.268, .045), (.262, h * .45), (.264, h * .80), (.292, h * .84), (.300, h * .90), (.296, h * .97), (.272, h), (.246, h), (.240, h * .6), (.0, h * .5)]
    tour(t, profil, (cx, cy, z + .01), "Cuivre", 40, use=.5, sale=np.repeat(np.array([0, .4, .5, .5, .25, .3, .45, .5, .55, .8, 1, 1, 1.]), 40), ondule=.012)
    for b in range(16):
        o = b * TAU / 16
        clou(t, (cx + cos(o) * .300, cy + sin(o) * .300, z + .026), (cos(o), sin(o), 0), .010, "Cuivre")
    tour(t, [(.264, 0), (.276, .006), (.276, .030), (.264, .036)], (cx, cy, z + .20), "Cuivre", 40, sale=.35, use=.7)
    t.ancre(f"fumee_{rang}", (cx, cy, z + h))
    # Solin de plomb battu, en gradins sur la pente.
    for s in (-1, 1):
        for i in range(6):
            x0 = cx - lx / 2 - .03 + i * (lx + .06) / 6
            x1 = x0 + (lx + .06) / 6 + .03
            zz = float(toit((x0 + x1) / 2)) + gonfle
            bloc(t, ((x0 + x1) / 2, cy + s * (ly / 2 + .008), zz + .07), (x1 - x0, .012, .20), "Plomb", tourne((0, 1, 0), t.h(-.03, .03)), .003, .002, .002, .06, .4, .3)
    for x, dz in ((cx - lx / 2 - .012, .07), (cx + lx / 2 + .012, .08)):
        bloc(t, (x, cy, float(toit(x)) + gonfle + dz), (.014, ly + .05, .22), "Plomb", None, .003, .002, .003, .06, .4, .3)
    # Cerclage de fer qui retient la souche depuis une vieille fissure.
    for zc in (tete - .70,):
        q = [(cx - lx / 2 - .012, cy - ly / 2 - .012), (cx + lx / 2 + .012, cy - ly / 2 - .012), (cx + lx / 2 + .012, cy + ly / 2 + .012), (cx - lx / 2 - .012, cy + ly / 2 + .012)]
        for (x0, y0), (x1, y1) in zip(q, q[1:] + q[:1]):
            n = unit(np.cross((x1 - x0, y1 - y0, 0), (0, 0, 1)))
            tube(t, [(x0, y0, zc), ((x0 + x1) / 2, (y0 + y1) / 2, zc + .004), (x1, y1, zc)], 1, "Fer", plat=(.010, .05), haut=(0, 0, 1), sale=.35, use=.3)
            clou(t, (x0 + (x1 - x0) * .2 + n[0] * .006, y0 + (y1 - y0) * .2 + n[1] * .006, zc), n, .016)
    t.volume((cx, cy, (pied + z + h) / 2), (lx + .05, ly + .05, z + h - pied))
