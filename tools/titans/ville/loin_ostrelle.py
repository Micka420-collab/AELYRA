"""La ville d'Ostrelle vue du large : une citadelle au milieu, des terrasses de l'encolure à la croupe, des murs à arches par-dessus le bord.

Repère du plan, tourné comme dans Blender : x vers la tête, y vers bâbord, z au-dessus du pont. Rien ici n'appelle Blender.

    v = batir(Carapace(H))          -> Bati en mètres ; v.fige() rend les tableaux, loin_bati.triangles() les triangles

Tout se trace à demi-grandeur : une unité vaut E = 2 mètres. Les maisons ordinaires y deviennent des halles de trente mètres, leurs
fenêtres des baies de deux à quatre : c'est la taille qu'il faut pour qu'une ville se lise à seize cents mètres. Quatre vides, convenus
avec la carte : la Main et ses ascenseurs (|x| < 34 m, y < -150), le quai des reviens-vite (x de -75 à 15, y > 150), la vue du Parvis
vers la Tour de l'Heure (|x| < 20, y de -132 à 0) et le ciel de la grand-place (trente et un mètres autour du centre).
"""
from __future__ import annotations

import math

import numpy as np

from . import loin_bati as L, loin_masses as M
from .loin_bati import Bati, Face
from .loin_planche import BANDES, CASE, LUMIERES, SOLS

E = 2.0
ALLUMEES = .34                                                          # une fenêtre sur trois
# La citadelle : pour chaque hauteur, jusqu'où elle va vers la tête, vers la queue, et de chaque côté.
Z_ = np.array([0, 22, 45, 70, 97, 126.0])
TETE = np.array([98, 96, 88, 73, 52, 24.0])
QUEUE = np.array([-103, -102, -100, -96, -89, -76.0])
FLANC = np.array([58, 51, 43, 36, 29, 22.0])
EXPOSANT = 2.7
# Les terrasses des deux bouts, sur la carapace bombée : hauteur, demi-largeur, jusqu'où vers la tête, vers la queue.
TERRASSES = ((-8, 94, 229, -243), (12, 74, 212, -226), (31, 55, 188, -200), (51, 35, 160, -170))
SEUIL = 107.0                                                           # où finit le pont, où commencent les terrasses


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


def _ellipse(c, a, yb, t, e):
    return np.stack([c + a * np.sign(np.cos(t)) * np.abs(np.cos(t)) ** (2 / e), yb * np.sign(np.sin(t)) * np.abs(np.sin(t)) ** (2 / e)], 1)


def contour(z, n=720):
    """Le tour de la citadelle à la hauteur z ; commence à l'avant, tourne par bâbord."""
    xf, xb, yb = (float(np.interp(z, Z_, t)) for t in (TETE, QUEUE, FLANC))
    return trace(_ellipse((xf + xb) / 2, (xf - xb) / 2, yb, np.arange(n + 1) * math.tau / n, EXPOSANT))


def bout(xf, yb, n=400):
    """Le bord d'une terrasse, de bâbord à tribord en passant par la tête (xf > 0) ou par la queue."""
    s = math.copysign(1, xf)
    return trace(_ellipse(s * SEUIL, xf - s * SEUIL, yb, np.linspace(math.pi / 2, -math.pi / 2, n + 1), 2.5))


def libre(x0, x1, y0, y1):
    """Le rectangle évite-t-il les quatre vides ?"""
    touche = lambda a0, a1, b0, b1: x0 < a1 and x1 > a0 and y0 < b1 and y1 > b0
    if touche(-10, 10, -66, 0) or touche(-17, 17, -140, -75) or touche(-37.5, 7.5, 75, 140):
        return False
    return math.hypot(max(x0, min(0, x1)), max(y0, min(0, y1))) > 15.5


# ================================================================ ce qui se pose sur un massif
def garnir(b: Bati, w, prof, z, al, arbres=.66):
    """Une longue galerie le plus souvent, sinon deux ou trois maisons ; des érables géants aux bouts, et du vide."""
    graine = lambda: int(al.integers(1e6))
    place = w - 2.5
    erable = lambda x, y, h=None: b.poser(L.arbre(graine(), h or float(al.uniform(13, 21)), ("erable", "erable", "erable_or", "pin")[int(al.integers(4))]), x, y, z)
    if place > 20 and al.random() < .70:
        d = min(10.0, max(7.0, prof - 2))
        l = min(place - 2, float(al.uniform(24, 44)))
        c = float(al.uniform(-1, 1)) * (place - l) / 2
        b.poser(M.galerie(graine(), l - 2, d, float(al.uniform(3.6, 5.4)), 1 + int(al.random() < .32), float(al.uniform(7.2, 9.4)), ("bois", "bois", "colombage", "crepi")[int(al.integers(4))], ALLUMEES), c, d / 2 + 2.6, z)
        for s in (-1, 1):
            vide = place / 2 - s * c - l / 2
            x = s * (place / 2 - vide / 2)
            if vide > 12 and al.random() < .5:
                b.poser(M.pagode(graine(), 8.5, float(al.uniform(9, 15)), 6.5, ALLUMEES), x, 6.5, z)
            elif vide > 4.5 and al.random() < arbres + .2:
                erable(x, 4.5)
    else:
        x = -place / 2
        while x < place / 2 - 8:
            g = ("longue", "haute", "pignon", "arbre", "vide")[int(al.choice(5, p=(.34, .20, .16, .20, .10)))]
            l = {"longue": 17, "haute": 11, "pignon": 12, "arbre": 10, "vide": 6}[g]
            if x + l > place / 2 + 1:
                l, g = place / 2 - x, "arbre"
            if g == "arbre":
                erable(x + l / 2, float(al.uniform(3.5, 6)))
            elif g != "vide":
                b.poser(L.maison(graine(), g, ALLUMEES), x + l / 2, 7.2, z, float(al.uniform(-6, 6)), {"ardoise": int(al.integers(8))}, echelle=1.25)
            x += l
    if al.random() < arbres:                                             # un arbre devant la façade casse la ligne des fenêtres
        erable(float(al.uniform(-.42, .42)) * w, 2.6, float(al.uniform(9, 14)))
    if prof > 25:                                                        # un second rang, plus haut perché
        l = min(place - 4, float(al.uniform(22, 40)))
        b.poser(M.galerie(graine(), l, 9, 9.5, 1, 8.5, ("colombage", "bois")[int(al.integers(2))], ALLUMEES), float(al.uniform(-.5, .5)) * (place - l), 20, z)


def etager(b: Bati, al, fil, z1, bas, prof, largeurs, pris=(), ferme=True, saut=(-4, -2, 0, 0, 3, 6), donjon=.14, sauf=None):
    """Pose des massifs inégaux le long d'un bord. z1, bas : nombre ou fonction (x, y). pris : intervalles d'abscisse laissés aux halles."""
    p, n, s = fil
    au = lambda v, x, y: v(x, y) if callable(v) else v
    bornes = sorted(pris) or ([(0.0, 0.0)] if ferme else [])
    libres = [(bornes[i][1], bornes[(i + 1) % len(bornes)][0] + (s[-1] if i == len(bornes) - 1 else 0)) for i in range(len(bornes))] if ferme else \
        list(zip([0.0, *(q[1] for q in bornes)], [*(q[0] for q in bornes), s[-1]]))
    avance = 0
    for debut, fin in libres:
        while fin - debut > 6:
            w = float(al.uniform(*largeurs))
            w = fin - debut if fin - debut < w * 1.5 else w
            c = (debut + w / 2) % s[-1] if ferme else debut + w / 2
            debut += w
            q, m = (np.array([np.interp(c, s, v[:, i]) for i in (0, 1)]) for v in (p, n))
            m /= np.linalg.norm(m)
            if sauf and sauf(*q):
                continue
            avance = float(al.choice([a for a in (-3.0, -1.5, 0.0, 1.5, 3.0) if a != avance]))        # deux voisins ne sont jamais au même plan
            lacet = math.degrees(math.atan2(m[1], m[0])) + 90 + float(al.uniform(-9, 9))
            q = q + m * avance
            d = prof
            e = math.radians(lacet - 90)
            dehors = np.array([math.cos(e), math.sin(e)])
            cote = np.array([-dehors[1], dehors[0]])
            while d > 6:                                                 # plus court s'il mord sur un vide
                coins = np.array([q + cote * u * w / 2 - dehors * v * d for u in (-1, 1) for v in (0, 1)])
                if libre(*np.sort(coins[:, 0])[[0, -1]], *np.sort(coins[:, 1])[[0, -1]]):
                    break
                d -= 2.5
            else:
                continue
            haut = au(z1, *q) + float(al.choice(saut))
            tour = w < 30 and al.random() < donjon
            if tour:
                haut += float(al.uniform(6, 12))
            pied = (lambda x, y, q=q: bas(*(q + cote * -x - dehors * y)) - 2.0) if callable(bas) else bas
            genre = ("plein", "percee", "niches", "arcade")[int(al.choice(4, p=(.30, .26, .18, .26)))]
            bloc = M.massif(w * 1.03, d, haut, pied, al, genre, "sewn" if tour else "sew", float(al.uniform(.05, .5)), al.random() < .3, baie=float(al.uniform(11, 16)))
            garnir(bloc, w, min(d - 1, prof * .8), haut, al)
            if al.random() < .5:
                h = haut - (pied(0, 0) if callable(pied) else pied)
                b_ = float(al.uniform(.3, .7)) * h
                bloc.poser(L.liane(int(al.integers(1e6)), b_, float(al.uniform(2.5, 5.5))), float(al.uniform(-.45, .45)) * w, -.5, haut + .4)
            if al.random() < .12:
                r = float(al.uniform(4.2, 6.5))                          # une tour d'angle trapue, son toit plat ou crénelé
                bloc.poser(M.tour(int(al.integers(1e6)), r, float(al.uniform(9, 15)), r * 1.5, ALLUMEES, crenele=al.random() < .5), float(al.choice([-1, 1])) * (w / 2 - 1), 2.0, haut - 8)
            b.poser(bloc, float(q[0]), float(q[1]), 0, lacet)


# ================================================================ la citadelle
# étage, x, flanc (1 bâbord, -1 tribord, 0 avant, 2 arrière), pièce, socle (largeur, avancée), sol
def halles():
    return (
        (1, -62, 1, L.halle(40, 30, 47, 15, 9.6, 12, zc=34, tourelles=False), 46, 3, 22),
        (0, 20, 1, L.halle(33, 25, 32, 12, 8.0, 13, zc=21, tourelles=False), 36, 4, 14),
        (2, 6, 1, L.beffroi(13, 46, 24, 4.8, 14), 18, 2, 46),
        (1, -48, -1, L.halle(38, 28, 45, 15, 9.0, 16, zc=32, tourelles=False), 42, 3, 22),
        (0, 62, -1, L.halle(32, 24, 32, 12, 7.6, 17, zc=21, tourelles=False), 35, 4, 12),
        (2, 40, -1, L.beffroi(13, 44, 24, 4.8, 18), 18, 2, 46),
        (2, 0, 2, L.halle(28, 22, 32, 11, 7.2, 20, zc=21, tourelles=False), 32, 3, 46),
    )


def nue(x, y):
    """Devant la grande écaille, à bâbord, on ne bâtit pas : la carapace s'y montre."""
    return y > 0 and math.hypot((x - ECAILLE[0]) / ECAILLE[3], (y - ECAILLE[1]) / (ECAILLE[4] + 12)) < .98


def citadelle(b: Bati, al):
    a_part = halles()
    for k in range(len(Z_) - 1):
        z0, z1 = float(Z_[k]), float(Z_[k + 1])
        fil = contour(z0 + 1)
        p, n, s = fil
        pris = []
        for etage, x, flanc, piece, w, av, sol in a_part:
            if etage != k:
                continue
            if flanc in (0, 2):
                i = 0 if flanc == 0 else len(p) // 2
            else:
                c = np.where(p[:-1, 1] * flanc > 0)[0]
                i = c[np.argmin(np.abs(p[c, 0] - x))]
            pris.append((s[i] - w / 2, s[i] + w / 2))
            q, lacet = p[i] + n[i] * av, {1: 180, -1: 0, 0: 90, 2: -90}[flanc]
            creux = -piece["P"][..., 1].min()
            bloc = M.massif(w, creux * 2 + 4, sol, z0 - 6, al, "arcade", mousse=.3, pilastres=True)
            bloc.poser(piece, 0, creux + 1.5, sol)
            for u in (-1, 1):
                bloc.poser(L.arbre(int(al.integers(1e6)), float(al.uniform(11, 16)), "erable"), u * (w / 2 - 2), 2.5, sol)
            b.poser(bloc, float(q[0]), float(q[1]), 0, lacet)
        etager(b, al, fil, z1, -3.0 if k == 0 else z0 - 8, 27.0 if k < 4 else 20.0, (22, 40) if k < 3 else (18, 32), pris, sauf=nue if 0 < k < 4 else None)


def sommet(b: Bati, al):
    """Tout en haut : la Grande Halle de l'Heure, carrée, son porche allumé ; un rempart et des tours à ses pieds."""
    z, x = float(Z_[-1]) + 9, -44.0                                       # assez haut pour que son cadran passe au-dessus des toits
    bloc = M.massif(60, 42, z, z - 38, al, "arcade", "nsew", pilastres=True)
    b.poser(bloc, x, 21, 0, 180)
    b.poser(L.halle(54, 38, 38, 17, 9.0, 21, zc=29), x, 1, z, 180)
    b.poser(L.halle(30, 22, 30, 14, 6.0, 22, zc=21, tourelles=False), x - 8, -14, z)
    for dx, y, h in ((-27, 15, 22), (27, 15, 26), (-26, -15, 20), (26, -15, 18)):
        b.poser(M.tour(int(al.integers(1e6)), 3.6, h, 10), x + dx, y, z)
    for dx in (-20, 20):
        b.poser(L.arbre(int(al.integers(1e6)), 15, "erable"), x + dx, 18.5, z, 180)


def remparts(b: Bati, al):
    """Entre la grande écaille et le sommet, un mur crénelé qui monte par paliers, ses tours découpées sur le ciel."""
    t = lambda h, r=3.8: M.tour(int(al.integers(1e6)), r, h, r * 2.9, ALLUMEES)
    M.courtine(b, (54, 21), (24, 24), 108, 70, al, ((0, t(17, 4.4)), (1, t(30, 3.2))))
    M.courtine(b, (23, 23), (-14, 23), 122, 90, al, ((.5, t(13, 4.2)),))
    b.poser(L.aiguille(51, 40, 3.0, 30), 26, 14, 104)
    b.poser(M.pagode(53, 14, 20, 9), -94, 24, 64)
    b.poser(M.pagode(54, 12, 16, 8), 74, -30, 52)


def rampes(b: Bati, al):
    """Les grandes montées en diagonale : à bâbord elles se rejoignent sous le pignon du milieu."""
    def rampe(a, c, z0, z1, large=4.6, pied=None):
        """De a (bas) vers c (haut) ; le dehors à droite du trait, ou en miroir s'il faut monter dans l'autre sens."""
        l = math.hypot(c[0] - a[0], c[1] - a[1])
        u = ((c[0] - a[0]) / l, (c[1] - a[1]) / l)
        t = Bati()
        L.escalier(t, (-l / 2, 0), (1, 0), l, z0, z1, large, pied if pied is not None else z0 - 6, 9.5)
        q = t.fige()
        m = ((a[0] + c[0]) / 2, (a[1] + c[1]) / 2)
        dehors = m[1] * u[0] < 0                                         # à droite du trait : −y pour qui marche vers +x
        b.poser(q if dehors else miroir(q), *m, 0, math.degrees(math.atan2(u[1], u[0])) + (0 if dehors else 180))
    rampe((84, 62), (40, 62), 0, 15), rampe((-36, 62), (1, 62), 0, 15)
    rampe((62, 56), (30, 50), 20, 46), rampe((-16, 52), (-38, 52), 22, 34)
    rampe((-92, 50), (-84, 45), 22, 46)
    rampe((150, 95), (112, 95), -8, 12), rampe((-176, 93), (-136, 95), -8, 12)
    rampe((-80, -60), (-34, -61), 0, 20), rampe((96, -58), (84, -59), 0, 14)
    rampe((150, -95), (112, -95), -8, 12), rampe((-176, -93), (-136, -95), -8, 12)


def miroir(t: dict, x=0.0) -> dict:
    """La même pièce, vue dans une glace : x change de signe, les faces restent tournées vers le dehors."""
    o = [1, 0, 3, 2]
    P, N = t["P"][:, o] * (-1, 1, 1) + (x, 0, 0), t["N"][:, o] * (-1, 1, 1)
    r = t["R"] * (1, -1, 1, 1, -1, 1, 1, 1) + (0, x, 0, 0, 0, 0, 0, 0)
    return {"P": P, "N": N, "U": t["U"][:, o], "B": t["B"], "A": t["A"], "R": r}


# ================================================================ sur la carapace
def terrasses(b: Bati, sol, al):
    """Quatre gradins à chaque bout, de l'encolure à la croupe. Le long de l'échine, une rue reste ouverte : les lames des Heures y percent."""
    for sens in (1, -1):
        for k, (z, y, avant, arriere) in enumerate(TERRASSES):
            fil = bout(avant if sens > 0 else arriere, y)
            p, _, s = fil
            rue = np.flatnonzero(np.abs(p[:, 1]) < 7.5)
            pris = [(s[rue[0]], s[rue[-1]])] if k < 3 else []
            if k == 1:                                                   # une petite horloge au coude, de chaque côté
                for cote in (1, -1):
                    i = int(np.argmin(np.abs(p[:, 0] - sens * 116) + 500 * (p[:, 1] * cote < 0)))
                    if sens > 0 or cote < 0:
                        pris.append((s[i] - 15, s[i] + 15))
                        t = L.halle(28, 22, 27, 11, 6.8, 30 + cote, zc=17.5, tourelles=False)
                        bloc = M.massif(30, 26, z, lambda *_: -10.0, al, "arcade", pilastres=True)
                        bloc.poser(t, 0, 12.5, z)
                        b.poser(bloc, float(p[i, 0]), float(p[i, 1]) + cote * 2, 0, 180 if cote > 0 else 0)
            suivant = TERRASSES[k + 1][1] if k < 3 else 6
            etager(b, al, fil, lambda x, y, z=z: max(z, sol(x, y) + 6), sol, y - suivant + 6, (24, 42) if k < 2 else (20, 34), pris, False, donjon=.10)


def bords(b: Bati, sol, al):
    """Les pans à grandes arches qui passent par-dessus le bord, entre les pattes, et ce qu'ils portent ; le rempart du pont au-dessus."""
    for cote, pans in ((1, ((50, 111, -28, -76, 3), (113, 167, -23, -70, 3), (-166, -50, -30, -78, 5))), (-1, ((44, 104, -27, -74, 3), (106, 165, -32, -72, 3), (-164, -44, -28, -77, 5)))):
        for x0, x1, z, creux, arches in pans:
            w, xc = x1 - x0, (x0 + x1) / 2
            y = sol.bord(x0, x1, cote) + 3.0
            bloc = Bati()
            bloc.poser(M.pan_tombant(w, 24, z, creux, al, arches))
            L.dalle(bloc, -w / 2, w / 2, 24, 42, z, "sol", SOLS["pave"], .3)
            horloge = x0 < -100
            libre_ = [(-w / 2, w / 2)]
            if horloge:                                                  # la plus grande horloge, au ras du vide
                c = (xc + 107) * cote                                    # l'abscisse locale de x = −107
                bloc.poser(L.halle(47, 34, 58, 17, 10.9, 11, zc=40, tourelles=False), c, 26, z)
                libre_ = [(-w / 2, c - 26), (c + 26, w / 2)]
            for a, e in libre_:
                while e - a > 12:
                    l = min(e - a, float(al.uniform(30, 46)))
                    l = e - a if e - a < l + 14 else l
                    t = Bati()
                    garnir(t, l, 15, z, al, .7)
                    if al.random() < .6:
                        t.poser(M.galerie(int(al.integers(1e6)), min(l - 4, 30), 9, 8.5, 1, 8, "colombage", ALLUMEES), 0, 22, z)
                    bloc.poser(t, (a + l / 2), 2.0)
                    a += l
            b.poser(bloc, xc, cote * y, 0, 180 if cote > 0 else 0)
        for x0, x1 in (((8.5, 104), (-104, -38.5)) if cote > 0 else ((18, 104), (-104, -18))):
            x = x0
            while x < x1 - 1:
                w = min(x1 - x, float(al.uniform(26, 40)))
                w = x1 - x if x1 - x < w + 12 else w
                bloc = M.massif(w, 12, 0, -32, al, ("plein", "percee", "niches")[int(al.integers(3))], mousse=.5, pilastres=al.random() < .4)
                b.poser(bloc, x + w / 2, cote * 87, 0, 180 if cote > 0 else 0)
                x += w


def pont(b: Bati, al):
    """La rue du bord, au pied de la citadelle : des logis à la même échelle que le reste. Le quai des reviens-vite et la Main restent ouverts."""
    for cote, rangs in ((1, ((-100, -40), (10, 98))), (-1, ((-98, -20), (20, 98)))):
        for x0, x1 in rangs:
            x = x0
            while x < x1 - 8:
                w = min(x1 - x, float(al.uniform(24, 38)))
                w = x1 - x if x1 - x < w + 12 else w
                t = Bati()
                garnir(t, w, 11, 0, al, .6)
                b.poser(t, x + w / 2, cote * 74, 0, 180 if cote > 0 else 0)
                x += w
    for x in (-33, -22, -11, 2):                                         # des érables devant le quai, rien de plus haut
        b.poser(L.arbre(int(al.integers(1e6)), float(al.uniform(9, 13)), "erable"), x, 67 + float(al.uniform(-2, 2)), 0)


ECAILLE = (82, 13, 10, 60, 46, 60)                                       # centre x, y, pied z, demi-axes, hauteur


def ecaille(b: Bati, al):
    """La grande écaille nue, du côté de la tête : roche lisse, sillons moussus, quelques érables accrochés en haut."""
    x, y, z, a, c, h = ECAILLE
    b.poser(M.dome(31, a, c, h), x, y, z)
    for _ in range(11):
        r, f = math.sqrt(float(al.uniform(.01, .35))), float(al.uniform(0, math.tau))
        t = math.acos(r ** 1.28)
        b.poser(L.arbre(int(al.integers(1e6)), float(al.uniform(10, 18)), ("pin", "erable", "erable_or")[int(al.choice(3, p=(.35, .5, .15)))]), x + a * r * math.cos(f), y + c * r * math.sin(f), z + h * math.sin(t) ** 1.08 - 1)


def fleches(b: Bati, sol, al):
    """La ligne des toits aux deux bouts : peu de tours, franches, là où le ciel les découpe."""
    for x, y, h, r in ((206, 30, 22, 3.0), (150, -14, 26, 3.2), (-186, 18, 22, 3.2)):
        z = max(sol(x, y), max((t[0] for t in TERRASSES if abs(y) < t[1] and (x < t[2] if x > 0 else x > t[3])), default=-30))
        b.poser(L.aiguille(int(al.integers(1e6)), h, r, 20), x, y, z)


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
    b = Bati()
    citadelle(b, al)
    sommet(b, al)
    remparts(b, al)
    rampes(b, al)
    ecaille(b, al)
    terrasses(b, sol, al)
    bords(b, sol, al)
    pont(b, al)
    fleches(b, sol, al)
    v = Bati()
    v.poser(b, echelle=E)
    return eteindre(v.fige())
