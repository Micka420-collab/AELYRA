"""La ville d'Ostrelle vue du large : une montagne de terrasses de l'encolure à la croupe, et devant elle les grandes pièces de l'image.

Repère du plan, tourné comme dans Blender : x vers la tête, y vers bâbord, z au-dessus du pont. Rien ici n'appelle Blender.

    v = batir(Carapace(H))          -> Bati en mètres ; v.fige() rend les tableaux, loin_bati.triangles() les triangles

Tout se trace à demi-grandeur : une unité vaut E = 2 mètres. Les maisons ordinaires y deviennent des halles de trente mètres, leurs
fenêtres des baies de deux à quatre : c'est la taille qu'il faut pour qu'une ville se lise à seize cents mètres. Quatre vides, convenus
avec la carte : la Main et ses ascenseurs (|x| < 34 m, y < -150), le quai des reviens-vite (x de -75 à 15, y > 150), la vue du Parvis
vers la Tour de l'Heure (|x| < 20, y de -132 à 0) et le ciel de la grand-place (trente et un mètres autour du centre).

À bâbord, le côté que l'on voit du quai d'Oréa, `heros` pose une à une les pièces relevées sur l'image validée : la halle du sommet,
la grande écaille nue, les rampes qui se croisent, les pignons à horloge. Le reste est tiré au sort, étage par étage, derrière elles.
"""
from __future__ import annotations

import math
import warnings

import numpy as np

from . import loin_bati as L, loin_masses as M
from .loin_bati import Bati, Face
from .loin_planche import BANDES, CASE, LUMIERES, SOLS

E = 2.0
ALLUMEES = .34                                                          # une fenêtre sur trois
SEUIL = 107.0                                                           # où finit le pont, où commencent les terrasses
# Les étages : sol, demi-largeur au-dessus du pont (rien pour le premier : c'est la rue), demi-largeur aux deux bouts, jusqu'où vers la tête, vers la queue.
ETAGES = ((-8, None, 94, 214, -243), (14, 60, 80, 206, -231), (35, 54, 67, 195, -214), (57, 47, 55, 181, -193), (80, 39, 42, 157, -166), (104, 30, 30, 124, -112))
PROUE, POUPE = (.97, .24), (-.87, .50)                                   # où les bouts des terrasses se découpent sur le ciel, vus du quai d'Oréa
ECAILLE = (126, 25, 33, 55, 45, 66)                                      # la grande écaille nue : centre x, y, pied z, demi-axes, hauteur


class Carapace:
    """La carapace nue, en unités de la ville : carapace(x, y) rend sa hauteur au-dessus du pont, bord(...) l'endroit où elle s'arrête."""

    def __init__(self, H, pont, x0=-560.0, y0=-260.0):
        self.H, self.x0, self.y0 = np.where(H > -1e8, H - pont, np.nan), x0, y0

    def __call__(self, x, y, vide=-30.0):
        i, j = (int(round(min(max(v * E - o, 0), n - 1))) for v, o, n in ((x, self.x0, self.H.shape[0]), (y, self.y0, self.H.shape[1])))
        h = self.H[i, j]
        return float(h) / E if np.isfinite(h) else vide

    def bord(self, a, c, cote):
        """Le plus loin que la carapace déborde entre les abscisses a et c."""
        i0, i1 = sorted(int(round(v * E - self.x0)) for v in (a, c))
        j = np.flatnonzero(np.isfinite(self.H[i0:i1 + 1]).any(0)) + self.y0
        return float(abs(j.max() if cote > 0 else j.min())) / E


def trace(p):
    """(points, normales sorties, abscisse) d'un tour ou d'un arc parcouru de bâbord à tribord par l'avant."""
    d = np.gradient(p, axis=0)
    n = np.stack([-d[:, 1], d[:, 0]], 1) / np.linalg.norm(d, axis=1, keepdims=True)
    n *= np.sign((n * (p - p.mean(0))).sum())                            # vers le dehors
    return p, n, np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]


def _quart(xf, yb, n=170, e=2.5):
    """Du nez d'une terrasse (y = 0) à son épaule (|x| = SEUIL, y = yb)."""
    t, c = np.linspace(0, math.pi / 2, n), math.copysign(SEUIL, xf)
    return np.stack([c + (xf - c) * np.cos(t) ** (2 / e), yb * np.sin(t) ** (2 / e)], 1)


def tour(k):
    """Le tour de l'étage k, fermé : il part de la tête, passe par bâbord, la queue, puis tribord."""
    _, m, y, a, c = ETAGES[k]
    x = np.linspace(SEUIL, -SEUIL, 215)
    b = np.concatenate([_quart(a, y), np.stack([x, m + (y - m) * np.abs(x / SEUIL) ** 4], 1)[1:-1], _quart(c, y)[::-1]])
    return trace(np.concatenate([b, b[-2::-1] * (1, -1)]))


def bout(xf, yb):
    """Le bord du premier étage, de bâbord à tribord en passant par la tête (xf > 0) ou par la queue."""
    q = _quart(xf, yb)
    return trace(np.concatenate([q[::-1], q[1:] * (1, -1)]))


VIDES = ((-10, 10, -66, 0, .25), (-17, 17, -140, -75, 0), (-37.5, 7.5, 75, 140, 0))         # x0, x1, y0, y1, au-dessus de z : Parvis, Main, reviens-vite
CIEL = 15.5                                                             # le rayon laissé ouvert au-dessus de la grand-place


def libre(x0, x1, y0, y1, marge=3.0):
    """Le rectangle évite-t-il les quatre vides, avant-toits compris ?"""
    if any(x0 < b + marge and x1 > a - marge and y0 < d + marge and y1 > c - marge for a, b, c, d, _ in VIDES):
        return False
    return math.hypot(max(x0, min(0, x1)), max(y0, min(0, y1))) > CIEL + marge


def tailler(t: dict) -> dict:
    """Les feuillages qui débordent dans un des vides sont coupés ; un mur ou un toit qui y entrerait reste, et l'essai le dénonce."""
    w = np.array([(i, j) for i in (0, .25, .5, .75, 1) for j in (0, .25, .5, .75, 1)])
    w = np.stack([(1 - w[:, 0]) * (1 - w[:, 1]), w[:, 0] * (1 - w[:, 1]), w[:, 0] * w[:, 1], (1 - w[:, 0]) * w[:, 1]], 1)
    x, y, z = np.moveaxis(np.einsum("kc,qcx->qkx", w, t["P"]), -1, 0)
    dedans = (np.hypot(x, y) < CIEL + .1) & (z > .2)
    for a, b, c, d, bas in VIDES:
        dedans |= (x > a - .1) & (x < b + .1) & (y > c - .1) & (y < d + .1) & (z > bas - .1)
    case = np.floor(t["U"][..., 0].mean(1) / CASE).astype(int)
    garde = ~(dedans.any(1) & (t["B"] == BANDES["sol"]) & np.isin(case, [SOLS[k] for k in ("erable", "erable_or", "pin", "liane", "mousse")]))
    return {k: v[garde] if k != "R" else v for k, v in t.items()}


# ================================================================ ce qui se pose sur un massif
def erable(al, h=None):
    """Un érable géant le plus souvent rouge, parfois un pin."""
    return L.arbre(int(al.integers(1e6)), h or float(al.uniform(15, 24)), ("erable", "erable", "erable", "erable_or", "pin")[int(al.integers(5))])


def longue(al, l, k=1.45, etages=None, bande=None, d=8.5):
    """Une grande galerie de l unités de long, à l'échelle de l'image : (pièce, demi-profondeur, échelle)."""
    n = etages or 1 + int(al.random() < .28)
    return M.galerie(int(al.integers(1e6)), l / k - 2, d, float(al.uniform(2.4, 4.0)), n, float(al.uniform(8.8, 11.0)), bande or ("bois", "colombage", "colombage", "crepi")[int(al.integers(4))], ALLUMEES), d * k / 2 + k, k


def garnir(b: Bati, w, z, al, bati=.60, prof=99.0):
    """Ce que porte un palier : une longue galerie, ou un logis et des érables, ou rien que des arbres. Le mur nu compte autant que le reste.

    prof : la profondeur du palier ; trop court, il n'a que des arbres."""
    de, tirage = float(al.uniform(-1, 1)), al.random()
    if w > 24 and tirage < bati and prof > 17:
        l = min(w - 1, float(al.uniform(30, 56)))
        piece, d, k = longue(al, l, float(al.uniform(1.3, 1.5)))
        c = de * (w - l) / 2
        b.poser(piece, c, d + 1.6, z, echelle=k)
        for s in (-1, 1):
            if w / 2 - s * c - l / 2 > 9:
                b.poser(erable(al), s * (w / 2 - 3), float(al.uniform(4, 7)), z)
    elif w > 15 and tirage < bati + .22 and prof > 19:
        g, l, k = (("haute", 11, 1.7), ("pignon", 12, 1.6), ("longue", 17, 1.5))[int(al.integers(3))]
        b.poser(L.maison(int(al.integers(1e6)), g, ALLUMEES), de * max(0, w / 2 - l * k / 2), 10.5, z, float(al.uniform(-5, 5)), {"ardoise": int(al.integers(8))}, echelle=k)
        b.poser(erable(al), -math.copysign(w / 2 - 4, de), 6, z)
    else:
        for x in np.arange(-w / 2 + 5, w / 2 - 3, 15):
            if al.random() < .62:
                b.poser(erable(al), float(x + al.uniform(-3, 3)), float(al.uniform(3.5, 7)), z)


def masque(c, n, r, q, cote, dehors, w, d, loin=26.0):
    """Le palier (façade en q, large de w, profond de d) passe-t-il devant l'horloge c, tournée vers n et de rayon r ?"""
    t, l = np.meshgrid(np.linspace(0, loin, 10), np.linspace(-r, r, 5))
    p = np.stack([c[0] + n[0] * t - n[1] * l - q[0], c[1] + n[1] * t + n[0] * l - q[1]], -1)
    u, v = p @ cote, -(p @ dehors)
    return bool(((np.abs(u) < w / 2 + 5) & (v > -4) & (v < d + 4)).any())


def etager(b: Bati, al, fil, z1, bas, prof, largeurs, ferme=True, saut=(-5, -2, 0, 0, 2, 5), cache=None, bati=.60, cadrans=(), proues=()):
    """Pose des massifs inégaux le long d'un bord. z1, bas : nombre ou fonction (x, y). cache(x, y, z) : là, une grande pièce passe devant.
    cadrans : (x, y, z, normale x, normale y, rayon) des horloges, que rien de bâti sur un palier ne doit couper. proues : (x, y, hauteur) des érables géants qui
    tiennent seuls le bout d'une terrasse et se découpent sur le ciel."""
    p, n, s = fil
    geants = [(s[int(np.argmin(np.hypot(*(p - (x, y)).T)))], h) for x, y, h in proues]
    au = lambda v, x, y: v(x, y) if callable(v) else v
    debut, avance = 0.0, 0
    while s[-1] - debut > 6:
        w = float(al.uniform(*largeurs))
        w = s[-1] - debut if s[-1] - debut < w * 1.5 else w
        c = debut + w / 2
        seul = [h for a, h in geants if debut <= a < debut + w or (a >= s[-1] - 1e-6 and debut + w >= s[-1] - 1e-6)]
        debut += w
        q, m = (np.array([np.interp(c, s, v[:, i]) for i in (0, 1)]) for v in (p, n))
        m /= np.linalg.norm(m)
        avance = float(al.choice([a for a in (-3.0, -1.5, 0.0, 1.5, 3.0) if a != avance]))            # deux voisins ne sont jamais au même plan
        lacet = math.degrees(math.atan2(m[1], m[0])) + 90 + float(al.uniform(-7, 7))
        q, d, e = q + m * avance, prof, math.radians(lacet - 90)
        dehors = np.array([math.cos(e), math.sin(e)])
        cote = np.array([-dehors[1], dehors[0]])
        while d > 6:                                                     # plus court s'il mord sur un vide
            coins = np.array([q + cote * u * w / 2 - dehors * v * d for u in (-1, 1) for v in (0, 1)])
            if libre(*np.sort(coins[:, 0])[[0, -1]], *np.sort(coins[:, 1])[[0, -1]]):
                break
            d -= 2.5
        else:
            continue
        haut = au(z1, *q) + float(al.choice(saut))
        pied = (lambda x, y, q=q: bas(*(q + cote * -x - dehors * y)) - 2.0) if callable(bas) else bas
        genre = ("plein", "percee", "niches", "arcade")[int(al.choice(4, p=(.36, .22, .14, .28)))]
        bloc = M.massif(w * 1.04, d, haut, pied, al, genre, "sew", float(al.uniform(.05, .5)), al.random() < .3, baie=float(al.uniform(12, 18)))
        if not (cache and cache(*q, haut)):
            coupe = any(z - r - 30 < haut < z + r and masque((x, y), nu, r, q, cote, dehors, w, d) for x, y, z, *nu, r in cadrans)
            garnir(Bati() if coupe or seul else bloc, w, haut, al, bati, d)
            for h in seul:                                               # le grand au bord, un petit à son ombre ; une graine à part : rien d'autre ne change
                bloc.poser(L.arbre(int(1000 * h + abs(q[0])), h, "erable"), 0, min(9.0, d / 2), haut)
                bloc.poser(L.arbre(int(900 * h + abs(q[0])), h * .62, "erable"), w * .34, min(8.0, d / 2), haut)
            if al.random() < .45:
                h = haut - (pied(0, 0) if callable(pied) else pied)
                bloc.poser(L.liane(int(al.integers(1e6)), float(al.uniform(.3, .7)) * h, float(al.uniform(3, 6))), float(al.uniform(-.45, .45)) * w, -.5, haut + .4)
        b.poser(bloc, float(q[0]), float(q[1]), 0, lacet)


def montagne(b: Bati, sol, al, cadrans=()):
    """Les six étages, du bord de la carapace au pied de la halle du sommet."""
    def cache(x, y, z):                                                  # devant la grande écaille et derrière les grandes pièces, rien ne pousse
        return y > 0 and (abs(x - ECAILLE[0]) < ECAILLE[3] * .95 and 45 < z < ECAILLE[2] + ECAILLE[5] - 6)
    for k, (z, _, y, avant, arriere) in enumerate(ETAGES):
        if k == 0:
            for xf, f in ((avant, PROUE), (arriere, POUPE)):
                fil = bout(xf, y)
                etager(b, al, fil, lambda x, y_, z=z: max(z, sol(x, y_) + 7), sol, 26.0, (30, 52), proues=[(*fil[0][np.argmax(fil[0] @ f)], 33)])
        else:
            fil = tour(k)
            etager(b, al, fil, lambda x, y_, z=z: max(z, sol(x, y_) + 7), ETAGES[k - 1][0] - 8.0 if k > 1 else -6.0, 27.0, (30, 54) if k < 4 else (26, 46), cache=cache, bati=.62 if k < 5 else .40, cadrans=cadrans,
                   proues=[(*fil[0][np.argmax(fil[0] @ f)], h) for f, h in ((PROUE, (34, 28, 32, 28, 24)[k - 1]), (POUPE, (35, 33, 33, 30, 24)[k - 1]))])


# ================================================================ les grandes pièces
def socle(b: Bati, al, piece, x, y, z, large, bas, cote=1, genre="arcade", marge=1.6, arbres=(), prof=None, biais=13, **k):
    """Une pièce sur son socle, façade au dehors : y est le nu du socle, `bas` son pied, z son sol. biais : elle se tourne un peu vers la queue,
    et montre ainsi son flanc et un pan de son toit à qui regarde de la tête, où passe le quai."""
    creux = -piece["P"][..., 1].min()
    bloc = M.massif(large, prof or creux * 2 + 2 * marge, z, bas, al, genre, "sewn", .3, pilastres=True, **k)
    bloc.poser(piece, 0, creux + marge, z)
    for u, h in arbres:
        bloc.poser(erable(al, h), u, 4.0, z)
    b.poser(bloc, x, cote * y, 0, 180 + biais if cote > 0 else -biais)


def rampe(b: Bati, a, c, z0, z1, large=5.4, pied=None):
    """De a (bas) vers c (haut) ; le dehors à droite du trait, ou en miroir s'il faut monter dans l'autre sens."""
    l = math.hypot(c[0] - a[0], c[1] - a[1])
    u = ((c[0] - a[0]) / l, (c[1] - a[1]) / l)
    t = Bati()
    L.escalier(t, (-l / 2, 0), (1, 0), l, z0, z1, large, pied if pied is not None else z0 - 6, 11.5)
    m = ((a[0] + c[0]) / 2, (a[1] + c[1]) / 2)
    dehors = m[1] * u[0] < 0                                             # à droite du trait : −y pour qui marche vers +x
    b.poser(t if dehors else miroir(t.fige()), *m, 0, math.degrees(math.atan2(u[1], u[0])) + (0 if dehors else 180))


def heros(b: Bati, al):
    """Bâbord, d'après l'image validée, du haut vers le bas."""
    graine = lambda: int(al.integers(1e6))
    halle = lambda w, d, h, ht, r, zc: L.halle(w, d, h, ht, r, graine(), zc=zc, tourelles=False)
    # Le sommet : la Grande Halle de l'Heure, large, son porche allumé, un jardin à ses pieds.
    socle(b, al, halle(62, 28, 43, 19, 8.4, 32), -14, 57, 100, 74, 52, genre="niches", arbres=((-32, 17), (33, 15)))
    for x in (-43, 15):
        b.poser(M.tour(graine(), 3.4, 24, 9, ALLUMEES), x, 20, 100)
    bloc = M.massif(56, 14, 79, 50, al, "arcade", "sew", .3, True)       # en retrait et plus court : il ne mord sur aucun des deux cadrans voisins
    for x, l in ((-14, 26), (14, 25)):
        p, d, k = longue(al, l, 1.3, 1, "bois", 7.0)
        bloc.poser(p, x, d + 1.5, 79, echelle=k)
    bloc.poser(erable(al, 15), 0, 4, 79)
    b.poser(bloc, -6, 64, 0, 180)
    # À sa gauche, le rempart crénelé et ses tours ; à sa droite, des arbres et une tour seule.
    M.courtine(b, (117, 29), (70, 32), 119, 90, al, ((0, M.tour(graine(), 4.4, 20, 13, ALLUMEES)), (1, M.tour(graine(), 5.2, 9, 12, ALLUMEES, True))))
    M.courtine(b, (70, 32), (22, 33), 127, 90, al, ((.55, M.tour(graine(), 3.2, 15, 12, ALLUMEES)),))
    b.poser(M.pagode(graine(), 15, 22, 9), 92, 16, 104), b.poser(M.pagode(graine(), 13, 27, 9), 46, 14, 104)
    p, d, k = longue(al, 40, 1.45, 1, "bois")
    b.poser(p, 52, 46 - d, 99, 180, echelle=k)
    b.poser(M.massif(44, 14, 99, 70, al, "percee", "sew", .2), 52, 47, 0, 180)
    b.poser(M.tour(graine(), 4.6, 30, 13, ALLUMEES), -81, 31, 104)
    for x, y, h in ((-58, 30, 29), (-71, 26, 24), (31, 40, 22), (-98, 24, 31), (-108, 31, 25)):
        b.poser(L.arbre(graine(), h, "erable"), x, y, 103)
    # Les quatre pignons à horloge.
    socle(b, al, halle(34, 24, 24, 12, 7.3, 16), 80, 70, 37, 40, 8, arbres=((-17, 13),))
    socle(b, al, halle(52, 24, 28, 15, 9.3, 19), -3, 71, 31, 58, -2, arbres=((26, 14),))
    socle(b, al, halle(50, 34, 36, 16, 9.6, 23), -50, 61, 54, 56, 10)
    socle(b, al, halle(34, 24, 30, 13, 7.0, 19), -146, 73, 36, 40, 6, arbres=((17, 16),))
    # Les rampes : elles se croisent au-dessus du pignon du milieu.
    rampe(b, (103, 78), (22, 62), 30, 70, pied=12), rampe(b, (22, 58), (88, 51), 70, 97, pied=52), rampe(b, (22, 62), (-22, 62), 70, 80, pied=62)
    bloc = M.massif(18, 16, 70, 28, al, "arcade", "sew", .3)
    b.poser(bloc, 22, 66, 0, 180)
    rampe(b, (-112, 74), (-78, 63), 14, 37, pied=-4)
    # Le côté de la croupe : un bastion rond et ses érables, une tour carrée.
    b.poser(M.bastion(25, 47, 4, al), -112, 50, 0, 180)
    for x, y, h in ((-123, 64, 27), (-102, 67, 22), (-113, 57, 31)):
        b.poser(L.arbre(graine(), h, "erable"), x, y, 47)
    b.poser(M.pagode(graine(), 21, 26, 12), -122, 36, 62)
    b.poser(M.pagode(graine(), 16, 42, 10), 187, 50, 14)


def tribord(b: Bati, al):
    """L'autre flanc, que l'on voit du large quand Ostrelle repart : trois horloges, deux rampes, la Main et la vue du Parvis ouvertes."""
    halle = lambda w, d, h, ht, r, zc: L.halle(w, d, h, ht, r, int(al.integers(1e6)), zc=zc, tourelles=False)
    socle(b, al, halle(48, 30, 42, 16, 9.6, 30), -58, 64, 32, 54, 2, -1)
    socle(b, al, halle(40, 26, 32, 13, 8.2, 21), 62, 66, 34, 46, 4, -1, arbres=((-20, 15),))
    socle(b, al, halle(34, 24, 28, 13, 7.2, 18), 118, 68, 58, 40, 20, -1)
    socle(b, al, halle(34, 24, 28, 13, 7.2, 18), -138, 76, 37, 40, 6, -1, arbres=((18, 16),))
    rampe(b, (104, -74), (84, -68), 14, 34, pied=-4), rampe(b, (-112, -74), (-84, -68), 14, 32, pied=-4), rampe(b, (-30, -56), (-62, -50), 57, 80, pied=34)
    b.poser(M.pagode(int(al.integers(1e6)), 20, 26, 12), 94, -22, 104), b.poser(M.pagode(int(al.integers(1e6)), 18, 24, 11), -76, -18, 104)


def miroir(t: dict, x=0.0) -> dict:
    """La même pièce, vue dans une glace : x change de signe, les faces restent tournées vers le dehors."""
    o = [1, 0, 3, 2]
    P, N = t["P"][:, o] * (-1, 1, 1) + (x, 0, 0), t["N"][:, o] * (-1, 1, 1)
    r = t["R"] * (1, -1, 1, 1, -1, 1, 1, 1) + (0, x, 0, 0, 0, 0, 0, 0)
    return {"P": P, "N": N, "U": t["U"][:, o], "B": t["B"], "A": t["A"], "R": r}


# ================================================================ sur la carapace
def ecaille(b: Bati, al):
    """La grande écaille nue, du côté de la tête : la carapace perce la ville, quelques érables s'y accrochent."""
    x, y, z, a, c, h = ECAILLE
    b.poser(M.dome(31, a, c, h), x, y, z)
    for _ in range(6):
        r, f = math.sqrt(float(al.uniform(.02, .22))), float(al.uniform(0, math.tau))
        t = math.acos(r ** 1.28)
        b.poser(L.arbre(int(al.integers(1e6)), float(al.uniform(10, 17)), ("pin", "erable")[int(al.integers(2))]), x + a * r * math.cos(f), y + c * r * math.sin(f), z + h * math.sin(t) ** 1.08 - 1)


PANS = {1: ((50, 109, -28, -76, 3), (111, 168, -24, -70, 3), (-168, -50, -30, -82, 5)), -1: ((44, 104, -27, -74, 3), (106, 165, -32, -72, 3), (-164, -44, -28, -80, 5))}


def bords(b: Bati, sol, al, pendus: Bati):
    """Les pans à grandes arches qui passent par-dessus le bord, entre les pattes, et ce qu'ils portent (`pendus`) ; le rempart du pont au-dessus."""
    for cote, pans in PANS.items():
        lacet = 180 if cote > 0 else 0
        for n_pan, (x0, x1, z, creux, arches) in enumerate(pans):
            w, xc = x1 - x0, (x0 + x1) / 2
            bord = lambda x: sol.bord(max(x0, min(x1 - 12, x - 9)), min(x1, max(x0 + 12, x + 9)), cote) + 7.0 - 10.0 * abs(2 * (x - xc) / w) ** 3
            y = max(bord(x) for x in np.linspace(x0, x1, 13))
            recul = lambda u: y - bord(xc - cote * u)                    # l'abscisse locale court à rebours à bâbord
            bloc = Bati()
            bloc.poser(M.pan_tombant(w, 30, z, creux, al, arches, recul=recul))
            L.dalle(bloc, -w / 2, w / 2, 28, 44, z, "sol", SOLS["pave"], .3)
            fond = Bati()
            for u in np.linspace(-.5, .5, 5 * arches):                   # le pied du mur se perd dans une frange de mousse et de lianes
                r, bas = float(al.uniform(3.5, 7.5)), creux + .42 * (z - creux) * abs(2 * u) ** 2.2
                c = (u * w, float(recul(u * w)) + float(al.uniform(-1, 4)), bas + float(al.uniform(-2, 3)))
                L.boule(fond, c, r, int(al.integers(1e6)), SOLS["mousse" if al.random() < .5 else "liane"], 9, 6, float(al.uniform(.5, .9)), None, .30)
                if al.random() < .55:
                    fond.poser(L.liane(int(al.integers(1e6)), float(al.uniform(8, 24)), float(al.uniform(3, 6))), c[0], c[1] - r * .7, c[2])
            bloc.poser(fond)
            suite = [(-w / 2, w / 2)]
            pente = lambda u: math.degrees(math.atan2(float(recul(u + 6) - recul(u - 6)), 12))
            if x0 < -100:                                                # la plus grande horloge, au ras du vide
                c = (xc + 84) * cote                                     # l'abscisse locale de x = −84
                bloc.poser(L.halle(52, 34, 52, 18, 10.9, 11, zc=36, tourelles=False), c, float(recul(c)) + 24, z, 13 * cote)
                suite = [(-w / 2, c - 28), (c + 28, w / 2)]
            elif n_pan == 0:                                             # le grand pavillon de bois
                piece, d, k = longue(al, 50, 1.45, 2, "bois", 11)
                bloc.poser(piece, 0, float(recul(0)) + d + 2, z, echelle=k)
                suite = []
                for u in (-1, 1):
                    bloc.poser(erable(al, 15), u * (w / 2 - 3), float(recul(u * (w / 2 - 3))) + 5, z)
            for a, e in suite:
                while e - a > 12:
                    l = min(e - a, float(al.uniform(40, 62)))
                    l = e - a if e - a < l + 18 else l
                    t = Bati()
                    garnir(t, l, z, al, .95)
                    bloc.poser(t, a + l / 2, float(recul(a + l / 2)) + 1.5, 0, pente(a + l / 2))
                    a += l
            pendus.poser(bloc, xc, cote * y, 0, lacet)
        for x0, x1 in (((8.5, 104), (-104, -38.5)) if cote > 0 else ((18, 104), (-104, -18))):
            x = x0
            while x < x1 - 1:
                w = min(x1 - x, float(al.uniform(30, 48)))
                w = x1 - x if x1 - x < w + 16 else w
                b.poser(M.massif(w, 12, 0, -34, al, ("plein", "percee", "niches")[int(al.integers(3))], mousse=.5, pilastres=al.random() < .4), x + w / 2, cote * (87 + float(al.uniform(-2, 2))), 0, lacet)
                x += w


def pont(b: Bati, al):
    """La rue du bord, au pied de la montagne. Le quai des reviens-vite et la Main restent ouverts."""
    for cote, rangs in ((1, ((-103, -40), (28, 102))), (-1, ((-100, -22), (22, 100)))):
        for x0, x1 in rangs:
            x = x0
            while x < x1 - 8:
                w = min(x1 - x, float(al.uniform(30, 50)))
                w = x1 - x if x1 - x < w + 16 else w
                t = Bati()
                garnir(t, w, 0, al, .55)
                b.poser(t, x + w / 2, cote * 78, 0, 180 if cote > 0 else 0)
                x += w
    for x in (-31, -14, 3):                                              # des érables devant le quai, rien de plus haut
        b.poser(L.arbre(int(al.integers(1e6)), float(al.uniform(12, 16)), "erable"), x, 63 + float(al.uniform(-2, 2)), 0)


def fleches(b: Bati, sol, al):
    """Ce que le ciel découpe aux deux bouts : peu de tours, franches, et de longues toiles rouges sur les murs."""
    for x, y, h, r in ((188, 26, 26, 3.6), (150, -14, 28, 3.6), (-186, 14, 26, 3.6), (-160, 24, 22, 3.2)):
        z = max(sol(x, y), max((e[0] for e in ETAGES if abs(y) < e[2] and (x < e[3] if x > 0 else x > e[4])), default=-30))
        b.poser(M.tour(int(al.integers(1e6)), r, h, r * 3.0, ALLUMEES), x, y, z)
    for x, y, z, h in ((-118, 75.8, 34, 20), (-176, 60, 48, 18), (30, 73.5, 29, 17), (-33, 50.8, 98, 17), (5, 50.8, 98, 17)):
        b.poser(L.banniere(h, 5.0), x, y, z, 180)


def raser(t: dict, sol: Carapace, marge=.9, lame=4.0) -> dict:
    """Ce qui s'enfonce dans la carapace s'arrête juste sous sa peau : sans cela, les murs ressortent par-dessous, où le quai les voit.

    Une face enfouie disparaît ; une face à demi enfouie est coupée de niveau, au point le plus bas de la peau sous elle. Là où la peau
    est en pente, un pan droit est d'abord fendu en lames, pour que chacune la suive. Les pièces qui pendent hors du bord ne passent pas ici."""
    C = ("P", "N", "U")
    pente = lambda z: np.nan_to_num(np.nanmax(z, (1, 2)) - np.nanmin(z, (1, 2)))
    with np.errstate(all="ignore"), warnings.catch_warnings():
        warnings.simplefilter("ignore")                                  # des faces entières hors de la carapace : rien que des « nan »
        g, z = _peau(t, sol, marge)
        droit = np.abs(t["P"][:, [0, 1], :2] - t["P"][:, [3, 2], :2]).max((1, 2)) < 1e-6
        n = np.where(droit & (g[..., 2] < z).any((1, 2)) & (pente(z) > 1.5), np.ceil(np.linalg.norm(t["P"][:, 1] - t["P"][:, 0], axis=1) / lame), 1).astype(int).clip(1, 12)
        q = np.repeat(np.arange(len(n)), n)
        r = (np.arange(len(q)) - np.repeat(np.cumsum(n) - n, n))[:, None] / n[q][:, None]
        l = {k: np.stack([v[q, a] + (v[q, b] - v[q, a]) * (r + d / n[q][:, None]) for a, b, d in ((0, 1, 0), (0, 1, 1), (3, 2, 1), (3, 2, 0))], 1) for k, v in ((k, t[k]) for k in C)}
        g, z = _peau(l, sol, marge)
        niveau = np.where(np.isfinite(z).all((1, 2)), np.nan_to_num(z).min((1, 2)), -1e9)
    garde = ~(g[..., 2] < z).all((1, 2)) & (l["P"][..., 2].max(1) > niveau + .02)
    coupe = garde & (l["P"][..., 2].min(1) < niveau - .02)
    entier = np.flatnonzero(garde & ~coupe)
    morceaux, vient = {k: [] for k in C}, []
    for i in np.flatnonzero(coupe):
        d, bout = l["P"][i, :, 2] - niveau[i], []
        for a in range(4):                                               # le demi-plan du haut, arête par arête
            b = (a + 1) % 4
            if d[a] >= 0:
                bout.append({k: l[k][i, a] for k in C})
            if (d[a] >= 0) != (d[b] >= 0):
                s = d[a] / (d[a] - d[b])
                bout.append({k: l[k][i, a] + (l[k][i, b] - l[k][i, a]) * s for k in C})
        for p in ((0, 1, 2, 3), (0, 3, 4, 4)) if len(bout) == 5 else ((0, 1, 2, len(bout) - 1),):
            vient.append(i)
            for k in C:
                morceaux[k].append([bout[j][k] for j in p])
    i = np.concatenate([entier, np.asarray(vient, int)])
    plein = {k: np.concatenate([l[k][entier], np.asarray(morceaux[k], float).reshape(-1, *l[k].shape[1:])]) for k in C}
    return {**plein, "B": t["B"][q][i], "A": t["A"][q][i], "R": t["R"]}


def _peau(t: dict, sol: Carapace, marge):
    """Neuf fois neuf points sur chaque face, et la hauteur de la peau de la carapace sous chacun, moins la marge ; « nan » hors d'elle."""
    u = np.linspace(0, 1, 9)[None, :, None, None]
    v = np.linspace(0, 1, 9)[None, None, :, None]
    a, b, c, d = (t["P"][:, k, None, None] for k in range(4))
    g = (a * (1 - u) + b * u) * (1 - v) + (d * (1 - u) + c * u) * v
    i, j = (np.clip(np.round(g[..., k] * E - o).astype(int), 0, n - 1) for k, o, n in ((0, sol.x0, sol.H.shape[0]), (1, sol.y0, sol.H.shape[1])))
    return g, sol.H[i, j] / E - marge


def eteindre(t: dict, graine=7) -> dict:
    """Une fenêtre sur trois reste allumée ; les autres prennent la case du verre sombre. Cadrans, lanternes et verrières gardent leur feu."""
    U, A = t["U"].copy(), t["A"].copy()
    case = np.floor(U[..., 0].mean(1) / CASE).astype(int)
    vitre = (t["B"] == BANDES["lumiere"]) & np.isin(case, [LUMIERES[k] for k in ("carreaux", "vantaux", "haute", "verriere")])
    sombre = vitre & (A[:, 0] < .02)
    U[sombre, :, 0] += (CASE * (LUMIERES["eteinte"] - case[sombre]))[:, None]
    A[sombre, 0] = 0
    return {**t, "U": U, "A": A}


def batir(sol: Carapace, graine=5) -> dict:
    """Toute la ville, figée, en mètres."""
    al = np.random.default_rng(graine)
    b, pendus, repere = Bati(), Bati(), Bati()
    heros(repere, np.random.default_rng(0)), tribord(repere, np.random.default_rng(0))                     # une première pose, pour savoir où sont les cadrans
    r = repere.fige()["R"]
    montagne(b, sol, al, [(*c[1:6], c[7]) for c in r[r[:, 0] == 0] if c[2] * c[5] > 0])
    heros(b, al)
    tribord(b, al)
    ecaille(b, al)
    bords(b, sol, al, pendus)
    pont(b, al)
    fleches(b, sol, al)
    b = raser(b.fige(), sol)
    tout, v = Bati(), Bati()
    tout.poser(b), tout.poser(pendus)
    v.poser(tailler(tout.fige()), echelle=E)
    return eteindre(v.fige())
