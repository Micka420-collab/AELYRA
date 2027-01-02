"""De la sculpture au jeu : le maillage livré, ses deux planches, et ce que les siècles ont laissé sur la peau.

    python -m tools.titans.oree.cuire [brouillon]      lit build/titans/oree/tete[_fin].npz, écrit build/titans/oree/livre.npz et build/titans/oree/{Tete,Cou}_{BC,N,ORM}.png

La peau est coupée en deux planches : la tête (en avant de COUPE), puis le cou jusque sous la carapace. Chaque moitié de tube est déroulée
à sa vraie longueur ; la face du museau a son panneau, et chaque œil le sien, presque deux fois plus serré. Là où plusieurs épaisseurs de peau
tombent sur la même place (paupières, narines, lèvres), c'est celle du dessus qui peint. Les couleurs et le grain sont des fonctions de la position : les coutures
ne se voient pas. Tout est en mètres de la carte (x est, y nord, z au-dessus de la mer).
"""
import math
import sys
import time

import numpy as np
from numba import njit, prange
from scipy import ndimage

from . import tete as T
from tools.titans.corps import patine as PA
from .lieux import ici

pas, cellules, teinte = PA.pas, PA.cellules, PA.teinte


@njit(parallel=True, cache=True)
def _nuage_tourne(P, maille, octaves, graine):
    """Le bruit de PA.nuage, mais chaque octave tourne la grille : sans cela ses cases, toutes alignées sur les axes, se croisent comme une toile de lin."""
    r = np.empty(len(P), np.float32)
    for q in prange(len(P)):
        x, y, z, s, a, t = P[q, 0] / maille, P[q, 1] / maille, P[q, 2] / maille, 0.0, 1.0, 0.0
        for o in range(octaves):
            x, y, z = .80 * y + .60 * z, -.80 * x + .36 * y - .48 * z, -.60 * x - .48 * y + .64 * z
            s += a * PA._valeur(x, y, z, graine + 17 * o)
            t += a
            a *= .5
            x, y, z = 2.03 * x + 11.3, 2.03 * y - 7.1, 2.03 * z + 3.7
        r[q] = 1.6 * s / t
    return r


def nuage(P, maille, octaves=4, graine=0):
    """Bruit fractal entre -1 et 1 environ. `maille` : mètres par axe ; la même partout, et la grille tourne d'une octave à l'autre."""
    return _nuage_tourne(P, float(maille[0]), octaves, graine) if maille[0] == maille[1] == maille[2] else PA.nuage(P, maille, octaves, graine)
COUPE, ARRIERE = -30.0, -80.0                                            # abscisses du repère de la tête, en unités de 4,9 m
NEZ = (20.0, 0.0, -2.0)                                                  # le museau vu de face : tout ce qui regarde vers l'avant depuis ce point
MARGE = 1.2                                                              # unités entre deux panneaux
PLANCHES = ("Tete", "Cou")
t0 = time.time()


def dire(*a):
    print("[%6.1f s]" % (time.time() - t0), *a, flush=True)


# ================================================================ déroulé
def _demi_tours():
    """Longueur le long de la peau, du dessous vers le dessus, pour chaque abscisse et chaque angle : table (abscisses, angles)."""
    xs, th = np.arange(-84.0, 46.01, 0.5), np.radians(np.arange(-90.0, 90.01, 1.0))
    S = np.stack([np.interp(xs, T._xs, c) for c in T._table_corps().T], 1)
    out = np.empty((len(xs), len(th)))
    for i, (h, b, zm, w, n1, n2) in enumerate(S):
        c, s = np.cos(th), np.sin(th)
        H, n = np.where(s > 0, h - zm, zm - b), np.where(s > 0, n1, n2)
        r = ((np.abs(c) / w) ** n + (np.abs(s) / H) ** n) ** (-1 / n)
        p = np.stack([r * c, r * s], 1)
        out[i] = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
        out[i] -= np.interp(0.0, th, out[i])
    return xs, th, ndimage.gaussian_filter1d(out, 3, axis=0, mode="nearest"), S[:, 2]


_X, _TH, _TOUR, _ZM = _demi_tours()


ZOOM = np.array([1.0, 1.0, 1.0, 1.8, 1.8])                               # échelle de chaque panneau : nez, gauche, droite, œil gauche, œil droit
OEIL_BOITE = (10.0, 7.6)                                                 # demi-axes du panneau d'un œil
_w = np.array([math.sin(math.radians(24)) * math.cos(math.radians(4)), math.cos(math.radians(24)) * math.cos(math.radians(4)), -math.sin(math.radians(4))])
_u = np.cross([0, 0, 1.0], _w) / np.linalg.norm(np.cross([0, 0, 1.0], _w))
OEIL_VUE = np.stack([_u, np.cross(_w, _u), _w])                          # regard de trois quarts avant, un peu d'en bas : celui du pont


def _vu_de_l_oeil(Q):
    return (np.stack([Q[..., 0], np.abs(Q[..., 1]), Q[..., 2]], -1) - T.OEIL_C) @ OEIL_VUE.T


def region(centre, k, marge=0.0):
    """Les triangles (par leur centre) que le panneau k peut porter, avec un débord de `marge` unités."""
    d = centre - NEZ
    flanc = centre[:, 1] >= 0
    if k == 0:
        return d[:, 0] > 1.06 * np.hypot(d[:, 1], .80 * d[:, 2]) - marge
    if k < 3:
        return centre[:, 1] * (1 if k == 1 else -1) >= -marge
    p = _vu_de_l_oeil(centre)
    return (np.hypot(p[:, 0] / (OEIL_BOITE[0] + marge), p[:, 1] / (OEIL_BOITE[1] + marge)) < 1) & (flanc == (k == 3))


def panneau(centre):
    pan = np.where(centre[:, 1] >= 0, 1, 2)
    for k in (0, 3, 4):
        pan = np.where(region(centre, k), k, pan)
    return pan


def place(Q, pan):
    """Place (m,3,2) des coins dans leur panneau, en unités de ce panneau, et profondeur (m,3) : plus grande au-dessus."""
    x, y, z = Q[..., 0], Q[..., 1], Q[..., 2]
    cote = np.where(pan == 2, -1.0, 1.0)[:, None]
    fx = np.clip((x - _X[0]) / .5, 0, len(_X) - 1.001)
    i = fx.astype(int)
    f = fx - i
    zm = _ZM[i] * (1 - f) + _ZM[i + 1] * f
    a = np.arctan2(z - zm, y * cote)                                     # au-delà de la ligne du milieu, l'angle continue : pas de saut
    a = np.where((a < -np.pi / 2) & (z > zm), a + 2 * np.pi, a)
    ft = (np.degrees(np.clip(a, -np.pi / 2, np.pi / 2)) + 90)
    j = np.clip(ft.astype(int), 0, len(_TH) - 2)
    g = ft - j
    v = (_TOUR[i, j] * (1 - g) + _TOUR[i, j + 1] * g) * (1 - f) + (_TOUR[i + 1, j] * (1 - g) + _TOUR[i + 1, j + 1] * g) * f
    v = v + (a - np.clip(a, -np.pi / 2, np.pi / 2)) * 26.0
    L, prof = np.stack([x * cote, v], 2), np.hypot(y, z - zm)
    nez, oeil = pan == 0, pan >= 3
    L[nez], prof[nez] = np.stack([y, z], 2)[nez], x[nez]
    if oeil.any():
        p = _vu_de_l_oeil(Q[oeil])
        L[oeil], prof[oeil] = p[..., :2] * ZOOM[3], p[..., 2]
    return L, prof


def planches(Q, F):
    """Planche de chaque triangle (0 tête, 1 cou), son panneau, ses coins dans ce panneau et leur profondeur."""
    C = Q[F]
    c = C.mean(1)
    pan = panneau(c)
    L, prof = place(C, pan)
    return (c[:, 0] < COUPE).astype(np.int8), pan, L, prof


def debords(Q, F, pan, marge=.55):
    """Les triangles voisins d'un panneau y peignent aussi : rend (triangle, panneau) pour ces doubles. Le maillage livré, plus large, n'y trouve alors aucun trou."""
    c = Q[F].mean(1)
    tete_ = c[:, 0] >= COUPE
    t, p = [], []
    for k in range(5):
        i = np.flatnonzero((pan != k) & region(c, k, marge) & (tete_ | (k in (1, 2))))
        t.append(i)
        p.append(np.full(len(i), k))
    return np.concatenate(t), np.concatenate(p)


def ranger(pl, pan, L):
    """Les panneaux d'une planche côte à côte ; une seule échelle par planche. Rend {planche: (échelle, {panneau: (du, dv)})}."""
    out = {}
    for p in (0, 1):
        B = {k: (L[(pl == p) & (pan == k)].min((0, 1)) - MARGE, L[(pl == p) & (pan == k)].max((0, 1)) + MARGE) for k in range(5) if ((pl == p) & (pan == k)).any()}
        place, x = {}, 0.0
        for k in (2, 1):
            a, b = B[k]
            place[k], x = (x - a[0], -a[1]), x + b[0] - a[0]
        h = max(B[k][1][1] - B[k][0][1] for k in (1, 2))
        larg, haut = x, h
        x = 0.0
        for k in (0, 3, 4):                                              # au-dessus : le nez, puis les deux yeux
            if k in B:
                a, b = B[k]
                place[k], x = (x - a[0], h - a[1]), x + b[0] - a[0]
                larg, haut = max(larg, x), max(haut, h + b[1] - a[1])
        out[p] = (1.0 / max(larg, haut), place)
    return out


def uv(pl, pan, L, rangs):
    U = np.empty(L.shape, np.float64)
    for p, (e, place) in rangs.items():
        for k, d in place.items():
            q = (pl == p) & (pan == k)
            U[q] = (L[q] + d) * e
    return U


# ================================================================ couleurs et grain
def _vers(c, t, f):
    f = np.asarray(f, np.float32)[:, None]
    return c * (1 - f) + np.asarray(t, np.float32) * f


@njit(parallel=True, cache=True)
def _fentes(P, maille, graine, etire, gond):
    """Réseau de fentes : distance au bord de la cellule (0 au fond de la fente, en mailles) et tirage de la cellule. `etire` : allongement par axe."""
    n = len(P)
    r = np.empty((n, 2), np.float32)
    for q in prange(n):
        x, y, z = P[q, 0] / (maille * etire[0]), P[q, 1] / (maille * etire[1]), P[q, 2] / (maille * etire[2])
        x, y, z = (x + gond * PA._valeur(x * 1.7 + 5, y * 1.7, z * 1.7, graine + 31), y + gond * PA._valeur(x * 1.7, y * 1.7 + 9, z * 1.7, graine + 32),
                   z + gond * PA._valeur(x * 1.7, y * 1.7, z * 1.7 + 3, graine + 33))
        i, j, k = int(np.floor(x)), int(np.floor(y)), int(np.floor(z))
        d1, a1, b1, c1, t = 1e9, 0.0, 0.0, 0.0, 0.0
        for a in range(-1, 2):
            for b in range(-1, 2):
                for c in range(-1, 2):
                    u, v, w = i + a, j + b, k + c
                    dx, dy, dz = u + PA._hache(u, v, w, graine) - x, v + PA._hache(u, v, w, graine + 1) - y, w + PA._hache(u, v, w, graine + 2) - z
                    d = dx * dx + dy * dy + dz * dz
                    if d < d1:
                        d1, a1, b1, c1, t = d, dx, dy, dz, PA._hache(u, v, w, graine + 3)
        e = 1e9
        for a in range(-2, 3):
            for b in range(-2, 3):
                for c in range(-2, 3):
                    u, v, w = i + a, j + b, k + c
                    dx, dy, dz = u + PA._hache(u, v, w, graine) - x, v + PA._hache(u, v, w, graine + 1) - y, w + PA._hache(u, v, w, graine + 2) - z
                    ex, ey, ez = dx - a1, dy - b1, dz - c1
                    m = ex * ex + ey * ey + ez * ez
                    if m > 1e-8:
                        e = min(e, (0.5 * (dx + a1) * ex + 0.5 * (dy + b1) * ey + 0.5 * (dz + c1) * ez) / np.sqrt(m))
        r[q, 0], r[q, 1] = e, t
    return r


def _coule(P):
    """Les traînées ne tombent jamais tout à fait droit : le plan est tourné, puis poussé de côté par un bruit ample."""
    a, b = nuage(P, (19., 19., 34.), 2, 501), nuage(P, (19., 19., 34.), 2, 502)
    x, y = .857 * P[:, 0] + .515 * P[:, 1], .857 * P[:, 1] - .515 * P[:, 0]
    return np.stack([x + 3.4 * a, y + 3.4 * b, P[:, 2]], 1)


_BOUCHE = T._table_bouche(T._table_corps())


def levre(E):
    """Distance à la fente de la bouche, en unités : positive sur la lèvre haute ; 99 loin du bec."""
    x, y, z = E[:, 0], np.abs(E[:, 1]), E[:, 2]
    u = np.degrees(np.arctan2(y, x - T.PIVOT))
    d = (z - np.interp(u, T._um, _BOUCHE[:, 0])) * np.interp(u, T._um, _BOUCHE[:, 1])
    return np.where((x > -26) & (u < 119) & (E[:, 0] != 0), d, 99.0)


@njit(parallel=True, cache=True)
def _narines(E, TC, TF, NA):
    """Part d'ombre au fond des narines : près de leur paroi, et sous la peau du museau."""
    r = np.zeros(len(E), np.float32)
    for i in prange(len(E)):
        x, y, z = E[i, 0], abs(E[i, 1]), E[i, 2]
        if x < 24 or z < 5 or z > 19:
            continue
        j = 4 if E[i, 1] < 0 else 0
        d = min(T.capsule(x, y, z, NA[j, 0], NA[j, 1], NA[j, 2], NA[j, 3], NA[j + 1, 0], NA[j + 1, 1], NA[j + 1, 2], NA[j + 1, 3]),
                T.capsule(x, y, z, NA[j + 2, 0], NA[j + 2, 1], NA[j + 2, 2], NA[j + 2, 3], NA[j + 3, 0], NA[j + 3, 1], NA[j + 3, 2], NA[j + 3, 3]))
        ax, ay, az = NA[j + 3, 0] - NA[j + 2, 0], NA[j + 3, 1] - NA[j + 2, 1], NA[j + 3, 2] - NA[j + 2, 2]
        s = ((x - NA[j + 2, 0]) * ax + (y - NA[j + 2, 1]) * ay + (z - NA[j + 2, 2]) * az) / math.sqrt(ax * ax + ay * ay + az * az)
        r[i] = T.pas(.9, .35, d) * T.pas(-.1, .8, s)                     # s : le chemin fait vers le fond, en unités
    return r


_VERS_TETE = (T.vers_carte(np.eye(3)) - T.vers_carte(np.zeros((1, 3)))).T / T.ECHELLE      # une direction de la carte, lue dans le repère de la tête


def enfonce(N, E, d):
    """Ombre des parois de la bouche et des narines, qu'aucun masque ne voit : elles regardent la fente."""
    m = np.zeros(len(E), np.float32)
    k = np.flatnonzero(np.abs(d) < 1.5)
    if len(k):
        e, g = .05, []
        for a in range(3):
            u = np.zeros(3)
            u[a] = e
            g.append((levre(E[k] + u) - levre(E[k] - u)) / (2 * e))
        g = T.normer(np.stack(g, 1))
        m[k] = pas(.05, -.55, ((N[k] @ _VERS_TETE) * g).sum(1) * np.sign(d[k])) * pas(.27, .17, np.abs(d[k]))
    if (E[:, 0] > 24).any():
        m = np.maximum(m, _narines(E.astype(np.float64), T._table_corps(), T.TAB_FRONT, T.NARINE))
    return m


def patiner(P, N, K, E):
    """Albédo sRVB (0-1), hauteur du grain (m), rugosité, occlusion. P carte, N normale de la sculpture, K = (exposition, mousse, lichen, corne),
    E = (abscisse, côté, hauteur) dans le repère de la tête."""
    expo, mou, lic, cor = K.T
    x = E[:, 0]
    cou = pas(-26., -46., x)
    Nz = N[:, 2]
    grand, moyen, petit = nuage(P, (90., 90., 90.), 3, 11), nuage(P, (26., 26., 26.), 4, 23), nuage(P, (6.5, 6.5, 6.5), 4, 37)
    grain, fin = nuage(P, (1.9, 1.9, 1.9), 3, 41), nuage(P, (.55, .55, .55), 2, 43)
    pente = pas(.85, .30, np.abs(Nz))
    creux = pas(.62, .22, expo)
    arete = pas(.78, .97, expo)
    # le fin craquelé ne se montre que par plages : la peau s'y dessèche, le reste est resté souple
    plage, plage2 = pas(.02, .28, nuage(P, (62., 62., 62.), 3, 401)), pas(.06, .32, nuage(P, (38., 38., 38.), 3, 403))

    # ---- la peau : taupe au visage, gris bleu au cou, ocre sur les arêtes ; jamais deux écailles de la même clarté
    f1, f2 = _fentes(P, 7.5, 211, np.array([1., 1., 1.]), .35), _fentes(P, 2.3, 223, np.array([1., 1., .8]), .35)
    c = np.broadcast_to(teinte("#A88A6C"), P.shape).astype(np.float32).copy()
    c = _vers(c, teinte("#84908F"), .82 * cou + .08 * pas(-.1, .5, grand) * (1 - cou))
    c = c * (1 + .16 * (f1[:, 1] - .5) * (.25 + .75 * plage) + .09 * (f2[:, 1] - .5) * plage2 + .13 * moyen + .09 * petit)[:, None]
    c = _vers(c, teinte("#B5804A"), (.56 - .28 * cou) * pas(.05, .55, moyen + .45 * petit + .25 * grand))             # ocre
    c = _vers(c, teinte("#5E6E74"), (.10 + .30 * cou) * pas(.10, .60, -moyen + .3 * petit - .2 * grand))                          # gris bleu
    c = _vers(c, teinte("#D8C4A2"), .66 * arete * pas(-.5, .3, petit))                                             # l'arête est polie par le vent

    # ---- la corne : lisse, tachée par plages, avec les lignes de croissance couchées le long du bec ; rien qui file de haut en bas comme un bois
    fil, large = nuage(P, (7., 7., 1.1), 3, 53), nuage(P, (15., 15., 22.), 3, 59)
    C_ = _coule(P)
    strie, veine = nuage(C_, (1.7, 1.7, 30.), 3, 57), nuage(C_, (5.5, 5.5, 70.), 2, 63)
    ivoire = np.broadcast_to(teinte("#A98A5E"), P.shape).astype(np.float32).copy()
    ivoire = _vers(ivoire, teinte("#CFB68A"), .66 * pas(-.25, .65, large + .5 * moyen))
    ivoire = _vers(ivoire, teinte("#80603E"), .50 * pas(.08, .62, -large - .45 * moyen + .25 * petit))
    ou = pas(-.15, .40, nuage(P, (48., 48., 70.), 2, 65))                # par pans entiers : là où l'eau passe
    ivoire = _vers(ivoire, teinte("#70512F"), .46 * pas(.10, .62, veine + .35 * strie + .25 * petit) * (.25 + .75 * ou))
    ivoire = _vers(ivoire, teinte("#8B8474"), .30 * pas(.10, .60, -moyen - .4 * grand))
    ivoire = _vers(ivoire, teinte("#E4D6B8"), .20 * pas(.25, .95, petit + .4 * grain) * pas(.55, .85, expo))              # éclats usés, plus pâles
    ivoire = ivoire * (1 + .10 * petit + .06 * grain + .10 * moyen + .085 * strie + .15 * veine)[:, None]           # la corne pousse vers le bas : des traînées pâles, à peine
    d = levre(E)
    use = np.exp(-(np.maximum(np.abs(d) - .35, 0) / 1.1) ** 1.2) * cor   # le bord des lèvres frotte : poli, plus pâle, puis une ligne de tartre
    ivoire = _vers(ivoire, teinte("#DCCCAA"), .50 * use * pas(-.5, .35, petit + .5 * moyen))
    ivoire = _vers(ivoire, teinte("#6E6A3E"), .42 * np.exp(-((np.abs(d) - 2.3) / 1.0) ** 2) * pas(.05, .5, moyen + .5 * petit) * cor)
    pli = np.exp(-(np.abs(d + .42) / .34) ** 2) * (.55 + .45 * pas(-.3, .4, moyen)) + .45 * np.exp(-(np.abs(d - .30) / .16) ** 2) * pas(-.2, .5, petit + .6 * moyen)
    ivoire = _vers(ivoire, teinte("#4A3420"), .62 * np.clip(pli, 0, 1) * cor)                # la lèvre basse est dans l'ombre de la haute ; le trait s'épaissit et s'amincit
    c = _vers(c, ivoire, cor)

    # ---- coulures : la pluie noircit sous les arêtes, le calcaire blanchit
    fil2, large2 = nuage(C_, (2.8, 2.8, 46.), 3, 61), nuage(C_, (10., 10., 130.), 3, 67)
    noire = pas(.12, .62, fil2 + .55 * large2 + .2 * grain) * pente
    c = _vers(c, teinte("#35322A"), (.10 + .26 * ou) * noire * (1 - .80 * cor))
    blanche = pas(.36, .74, nuage(C_, (1.9, 1.9, 40.), 3, 71) - .25 * large2) * pente * (1 - noire) * (.25 + .75 * ou)
    c = _vers(c, teinte("#CFC8B4"), .20 * blanche * (1 - .80 * cor))
    c = _vers(c, teinte("#33251A"), .56 * creux * (1 - .25 * cor))       # les fonds gardent leur terre : brun rouge, jamais noir
    dessous = pas(.0, -.6, Nz)
    c = _vers(c, teinte("#4A5140"), .30 * dessous * pas(-.3, .4, moyen + .4 * grand))

    # ---- turquoise : une croûte en lambeaux qui passe par-dessus les joints, son bord usé plus clair
    lic = lic * (1 - .55 * cou)
    ecaille = nuage(P + 2.6 * np.stack([petit, grain, moyen], 1), (11., 11., 11.), 5, 73)     # le bord des lambeaux se tord et s'émiette
    dech = lic + .42 * moyen + .44 * petit + .30 * grain + .30 * ecaille - .25 * np.exp(-f1[:, 0] * 7.5 / .5) + .15 * creux - .24 * arete     # épaisse dans les plis, usée là où la peau frotte
    croute = pas(.34, .52, dech) * pas(.02, .12, lic)
    bord = croute * pas(.80, .44, dech)
    tq = np.broadcast_to(teinte("#55938F"), P.shape).astype(np.float32).copy()
    tq = _vers(tq, teinte("#327B85"), .70 * pas(.0, .6, -moyen + .5 * petit))
    tq = _vers(tq, teinte("#93BBAA"), .65 * bord)
    tq = _vers(tq, teinte("#8C9486"), .55 * pas(-.05, .55, moyen - .4 * petit))
    tq = _vers(tq, teinte("#94805A"), .62 * pas(.12, .55, ecaille + .4 * petit - .3 * moyen))
    c = _vers(c, tq * (1 + .16 * grain + .12 * petit)[:, None], (.68 + .18 * pas(-.4, .4, petit)) * croute)

    # ---- petits lichens ronds, gris clair et orangés, sur ce qui voit le ciel
    for maille, graine, seuil, coul, force, mini in ((4.2, 81, .40, "#B9BBA4", .60, .02), (2.4, 89, .36, "#B07E34", .55, .22)):
        f = cellules(P, maille, graine)
        m = pas(seuil + .10, seuil - .06, f[:, 0] + .12 * grain) * (f[:, 2] > .45) * pas(mini, mini + .35, nuage(P, (34., 34., 34.), 3, graine + 5) + .3 * petit) * pas(-.25, .35, Nz)
        c = _vers(c, teinte(coul) * 1.0, force * m * (1 - croute) * (1 - .6 * cor))

    # ---- mousse
    mt = _vers(np.broadcast_to(teinte("#55601F"), P.shape).astype(np.float32).copy(), teinte("#8C8C34"), pas(-.4, .6, petit + .5 * grain))
    mt = _vers(mt, teinte("#A0893C"), .50 * pas(.15, .65, moyen - .3 * grand))
    mt = _vers(mt, teinte("#343E18"), .60 * creux)
    vert = pas(.25, .75, mou + .18 * grain)
    c = _vers(c, mt * (1 + .22 * grain + .18 * fin)[:, None], .96 * vert)

    # ---- la mer au pied de la gorge : mouillé, algues, laisse de sel
    z = P[:, 2] + 3.0 * moyen + 1.5 * petit
    mouille, algue = pas(9., 2., z), pas(15., 5., z) * pas(-.6, .3, petit + .4 * grain)
    trait = pas(26., 17., z) * pas(11., 16., z)
    c = _vers(c, teinte("#BDB9AA"), .32 * trait * pas(-.3, .5, petit))
    c = _vers(c, teinte("#2C3620"), .72 * algue)
    c = c * (1 - .42 * mouille)[:, None]

    # ---- grain : fentes, petites écailles, stries de la corne, touffes
    nu = (1 - vert) * (1 - .7 * croute)
    h = -.26 * np.exp(-f1[:, 0] * 7.5 / .34) * (.35 + .65 * pas(-.3, .4, moyen)) * plage * (1 - .95 * cor) * nu
    h = h + (-.13 * np.exp(-f2[:, 0] * 2.3 / .20) + .05 * np.minimum(f2[:, 0] * 2.3, .6)) * plage2 * (1 - .95 * cor) * nu * pas(-.5, .2, petit + .3 * cou)
    h = h + .055 * grain * nu + .018 * fin
    h = h + cor * (.035 * strie + .012 * fil * pas(-.3, .5, moyen + .3) + .035 * nuage(P, (1.2, 1.2, .8), 2, 97))
    h = h + croute * (.10 + .07 * grain + .03 * fin) + vert * (.20 * grain + .11 * fin + .14 * petit)
    fente = np.exp(-f1[:, 0] * 7.5 / .30) * plage * (1 - .95 * cor) * nu
    c = c * (1 - .26 * fente)[:, None]
    rug = .80 - .22 * cor + .05 * petit - .06 * arete + .10 * vert + .04 * croute
    rug = rug * (1 - .60 * mouille)
    # ---- le bord de la paupière : rose sombre et mouillé de larmes, avec une coulure au coin de l'œil
    o = np.stack([E[:, 0], np.abs(E[:, 1]), E[:, 2]], 1) - T.OEIL_C
    pres = np.flatnonzero((o ** 2).sum(1) < 12.0 ** 2)
    if len(pres):
        o = o[pres]
        nn, a, b = o @ T.OEIL_N, o @ T.OEIL_A, o @ T.OEIL_B
        g = np.linspace(-9, 9, len(T.FENTE))
        f = np.maximum(np.interp(a, g, T.FENTE[:, 0]) * -1 + b, np.interp(a, g, T.FENTE[:, 1]) - b) * .85
        devant = pas(2.0, 4.5, nn) * pas(8.6, 6.6, np.abs(a))
        m = pas(.42, .10, f) * devant
        ombre = np.exp(-(np.maximum(f, 0) / 1.5) ** 1.3) * devant        # la peau fine autour de l'œil est plus sombre
        larme = np.exp(-((a - 4.9 - .30 * b) / .5) ** 2) * pas(-1.6, -2.8, b) * pas(-9.0, -4.5, b) * pas(2.0, 4.0, nn)
        c[pres] = _vers(c[pres], teinte("#4A3022"), .58 * ombre * (1 - vert[pres]))
        c[pres] = _vers(c[pres], teinte("#5E3226"), .66 * m) * (1 - .30 * m - .26 * larme)[:, None]
        rug[pres] = rug[pres] * (1 - .76 * np.maximum(m, .8 * larme))
    ao = np.clip(.30 + .78 * expo, 0, 1) * (1 - .25 * fente)
    fond = enfonce(N, E, d)
    c = _vers(c, teinte("#1D1510"), .94 * fond)
    ao = ao * (1 - .75 * fond)
    rug = rug * (1 - .35 * fond)                                         # mouillé
    return np.clip(c, .02, .92), h.astype(np.float32), np.clip(rug, .18, 1), np.clip(ao, 0, 1), vert, croute


# ================================================================ cuisson d'une planche
def normales(V, F):
    return T.normales(V, F)


@njit(parallel=True, cache=True)
def _etaler_dessus(UV, D, A, cote, sortie, prof, bandes):
    """Comme PA._etaler, mais chaque texel garde le triangle le plus haut. Une bande d'image par fil : aucune course."""
    k = A.shape[2]
    for bande in prange(bandes):
        r0, r1 = bande * cote // bandes, (bande + 1) * cote // bandes - 1
        for t in range(len(UV)):
            y0, y1, y2 = (1 - UV[t, 0, 1]) * cote - .5, (1 - UV[t, 1, 1]) * cote - .5, (1 - UV[t, 2, 1]) * cote - .5
            b0, b1 = max(r0, int(np.floor(min(y0, y1, y2)))), min(r1, int(np.ceil(max(y0, y1, y2))))
            if b0 > b1:
                continue
            x0, x1, x2 = UV[t, 0, 0] * cote - .5, UV[t, 1, 0] * cote - .5, UV[t, 2, 0] * cote - .5
            d = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
            if abs(d) < 1e-9:
                continue
            a0, a1 = max(0, int(np.floor(min(x0, x1, x2)))), min(cote - 1, int(np.ceil(max(x0, x1, x2))))
            m = min(.9, .75 * (abs(x1 - x0) + abs(x2 - x0) + abs(y1 - y0) + abs(y2 - y0)) / abs(d))
            for r in range(b0, b1 + 1):
                for c in range(a0, a1 + 1):
                    u = ((c - x0) * (y2 - y0) - (x2 - x0) * (r - y0)) / d
                    v = ((x1 - x0) * (r - y0) - (c - x0) * (y1 - y0)) / d
                    w = 1 - u - v
                    bord = min(u, v, w)
                    if bord < -m:
                        continue
                    recul = 0.0
                    if bord < 0:                                         # le débord d'un demi-texel cède à tout vrai triangle
                        u, v = max(0.0, min(1.0, u)), max(0.0, min(1.0, v))
                        q = u + v
                        if q > 1:
                            u, v = u / q, v / q
                        w, recul = 1 - u - v, .12
                    e = w * D[t, 0] + u * D[t, 1] + v * D[t, 2] - recul
                    if e > prof[r, c]:
                        prof[r, c] = e
                        for q in range(k):
                            sortie[r, c, q] = w * A[t, 0, q] + u * A[t, 1, q] + v * A[t, 2, q]


def etaler_dessus(UV, D, A, cote):
    """Attributs par coin vers une image, l'épaisseur du dessus gagne. Rend (image, texels peints)."""
    s, prof = np.zeros((cote, cote, A.shape[2]), np.float32), np.full((cote, cote), -1e9, np.float32)
    _etaler_dessus(np.ascontiguousarray(UV, np.float64), np.ascontiguousarray(D, np.float32), np.ascontiguousarray(A, np.float32), cote, s, prof, max(1, T.FILS))
    plein = prof > -1e8
    i, j = ndimage.distance_transform_edt(~plein, return_distances=False, return_indices=True)
    return s[i, j], plein


def cuire(z, liv, p, cote=4096):
    """Une planche : les triangles de la sculpture fine donnent la place, la normale et les masques ; le maillage livré donne le repère."""
    q = (z["pl"] == p) & z["face"]
    F, U = z["F"][q], z["UV"][q]
    zoom = np.repeat(ZOOM[z["pan"][q]][:, None, None], 3, 1)
    A = np.concatenate([z["M"][F], z["N"][F], z["col"][F], z["Q"][F], zoom], 2)
    im, plein = etaler_dessus(U, z["prof"][q], A, cote)
    del A
    dire("  ", PLANCHES[p], "%.0f %% de la planche" % (100 * plein.mean()))
    a = im.reshape(-1, 14)
    vu = ndimage.binary_dilation(plein, iterations=6).ravel()
    i = np.flatnonzero(vu)
    N = a[i, 3:6] / np.maximum(np.linalg.norm(a[i, 3:6], axis=1, keepdims=True), 1e-9)
    BC, rug, ao = np.zeros((cote * cote, 3), np.float32), np.full(cote * cote, .8, np.float32), np.ones(cote * cote, np.float32)
    h = np.zeros(cote * cote, np.float32)
    for k in range(0, len(i), 2_000_000):                                # par tranches : la mémoire
        s = slice(k, k + 2_000_000)
        BC[i[s]], h[i[s]], rug[i[s]], ao[i[s]], _, _ = patiner(a[i[s], :3].astype(np.float64), N[s], a[i[s], 6:10], a[i[s], 10:13])
    dire("   patine")
    m = T.ECHELLE / z["rangs"][p][0] / cote                              # mètres par texel
    h = h.reshape(cote, cote)
    gy, gx = np.gradient(h, m)
    gy, gx = gy * im[..., 13], gx * im[..., 13]                          # le panneau d'un œil est plus serré
    # le repère du maillage livré : normale de sommet, et U vers la droite de l'image
    ql = liv["pl"] == p
    Fl, Ul = liv["F"][ql], liv["UV"][ql]
    M, Nl = liv["M"][Fl].astype(np.float64), liv["N"][Fl].astype(np.float64)
    e1, e2, d1, d2 = M[:, 1] - M[:, 0], M[:, 2] - M[:, 0], Ul[:, 1] - Ul[:, 0], Ul[:, 2] - Ul[:, 0]
    det = d1[:, 0] * d2[:, 1] - d2[:, 0] * d1[:, 1]
    det = np.where(np.abs(det) < 1e-16, 1e-16, det)
    tan = (e1 * d2[:, 1:2] - e2 * d1[:, 1:2]) / det[:, None]
    tan /= np.maximum(np.linalg.norm(tan, axis=1, keepdims=True), 1e-9)
    acc = np.zeros((len(liv["M"]), 3))
    for k in range(3):
        np.add.at(acc, Fl[:, k], tan)
    sens = np.sign(det)
    B, _ = etaler_dessus(Ul, liv["prof"][ql], np.concatenate([Nl, acc[Fl], np.repeat(sens[:, None, None], 3, 1)], 2), cote)
    b = B.reshape(-1, 7)[i].astype(np.float64)
    n0 = b[:, :3] / np.maximum(np.linalg.norm(b[:, :3], axis=1, keepdims=True), 1e-9)
    t = b[:, 3:6] - (b[:, 3:6] * n0).sum(1, keepdims=True) * n0
    t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-9)
    bi = np.cross(n0, t) * np.where(b[:, 6:7] < 0, -1, 1)                # vers le haut de l'image
    nt = np.stack([(N * t).sum(1), -(N * bi).sum(1), (N * n0).sum(1)], 1)            # DirectX : le vert descend
    nt[:, 2] = np.maximum(nt[:, 2], .25)
    nt[:, 0] -= gx.ravel()[i] * nt[:, 2]
    nt[:, 1] -= gy.ravel()[i] * nt[:, 2]
    nt /= np.linalg.norm(nt, axis=1, keepdims=True)
    Nm = np.zeros((cote * cote, 3), np.float32)
    Nm[:] = (0, 0, 1)
    Nm[i] = nt
    j = ndimage.distance_transform_edt(~vu.reshape(cote, cote), return_distances=False, return_indices=True)
    remplir = lambda c: c.reshape(cote, cote, -1)[j[0], j[1]]
    o8 = lambda c: (np.clip(c, 0, 1) * 255 + .5).astype(np.uint8)
    return o8(remplir(BC)), o8(remplir(Nm) * .5 + .5), o8(np.concatenate([remplir(ao), remplir(rug), np.zeros((cote, cote, 1), np.float32)], 2)), m


NOIR = 1 / 128                                                          # côté de la place sombre, en part de la planche


@njit(parallel=True, cache=True)
def _sous_la_peau(E, TC, TF):
    """Profondeur sous le contour de la tête, en unités (négative dedans), sans la fente ni les narines."""
    r = np.empty(len(E), np.float32)
    for i in prange(len(E)):
        r[i] = T.corps(E[i, 0], abs(E[i, 1]), E[i, 2], TC, TF)
    return r


def cavites(E):
    """Ce qui est dans la bouche, une narine ou une orbite : (peut-être, sûrement)."""
    E = np.ascontiguousarray(E, np.float64)
    f, n, d = _sous_la_peau(E, T._table_corps(), T.TAB_FRONT), _narines(E, T._table_corps(), T.TAB_FRONT, T.NARINE), np.abs(levre(E))
    o = np.stack([E[:, 0], np.abs(E[:, 1]), E[:, 2]], 1) - T.OEIL_C
    orbite = (o ** 2).sum(1) < (1.05 * T.OEIL_R) ** 2
    return (n > .2) | ((d < 1.2) & (f < -.25)) | orbite, (n > .55) | ((d < .8) & (f < -.9))


def enfouir(liv, z, cote=1024, sous=.45):
    """L'intérieur de la bouche, des narines et des orbites n'a pas de place à lui : sa peau serait celle du dessus, en pleine lumière.
    Ces triangles vont lire un petit carré sombre, dans un coin vide de la planche. Rend (UV, coin du carré)."""
    q = (z["pl"] == 0) & z["face"]
    _, plein = etaler_dessus(z["UV"][q], z["prof"][q], np.zeros((q.sum(), 3, 1), np.float32), cote)
    prof = np.full((cote, cote), -1e9, np.float32)
    _etaler_dessus(np.ascontiguousarray(z["UV"][q], np.float64), np.ascontiguousarray(z["prof"][q], np.float32), np.zeros((q.sum(), 3, 1), np.float32), cote, np.zeros((cote, cote, 1), np.float32), prof, max(1, T.FILS))
    k = int(np.ceil(3 * NOIR * cote)) | 1                                # le carré, et de l'air autour
    libre = np.argwhere(~ndimage.binary_dilation(plein | np.pad(np.zeros((cote - 2, cote - 2), bool), 1, constant_values=True), np.ones((k, k))))
    assert len(libre), "plus de place pour le carré sombre"
    i, j = libre[np.argmin(libre[:, 0] - libre[:, 1])]                   # le plus en haut à droite
    coin = np.array([j / cote, 1 - i / cote])                            # son centre
    UV = liv["UV"].copy()
    c = UV.mean(1)
    a, b = np.clip(((1 - c[:, 1]) * cote).astype(int), 0, cote - 1), np.clip((c[:, 0] * cote).astype(int), 0, cote - 1)
    dessus = ndimage.maximum_filter(prof, 3)[a, b]
    e1, e2 = UV[:, 1] - UV[:, 0], UV[:, 2] - UV[:, 0]
    s = e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]
    envers = np.zeros(len(UV), bool)
    for k in range(5):
        p = liv["pan"] == k
        envers[p] = s[p] * np.sign(np.median(s[p])) <= 0
    m = (liv["pl"] == 0) & ((liv["prof"].mean(1) < dessus - sous) | (envers & (liv["prof"].mean(1) < dessus - .5 * sous)))
    large, sur = cavites(liv["Q"][liv["F"]].mean(1))                     # seulement dans un vrai creux : un pli serré n'est pas un trou
    m = (m & large) | (sur & (liv["pl"] == 0))
    UV[m] = coin + .3 * NOIR * np.array([[-1, -1], [1, -1], [0, 1.0]])
    dire("enfouis : %d triangles, %.2f %%" % (m.sum(), 100 * m.mean()))
    return UV, coin


def assombrir(BC, N, ORM, coin):
    c = len(BC)
    r = int(NOIR * c)
    j, i = int(coin[0] * c), int((1 - coin[1]) * c)
    s = (slice(i - r, i + r), slice(j - r, j + r))
    BC[s], N[s], ORM[s] = (34, 25, 19), (128, 128, 255), (40, 200, 0)


def alleger(M, F, Q, cible):
    """Un sous-ensemble des sommets, serré là où la forme tourne : (sommets gardés, triangles)."""
    import meshoptimizer as mo
    F = np.ascontiguousarray(F, np.uint32).ravel()
    if len(F) <= 3 * cible:
        k = np.unique(F)
        return k, np.searchsorted(k, F).reshape(-1, 3).astype(np.int32)
    out = np.empty(len(F), np.uint32)
    err = np.zeros(1, np.float32)
    n = mo.simplify(out, F, np.ascontiguousarray(M, np.float32), target_index_count=3 * cible, target_error=1.0, options=0, result_error=err)
    G = out[:n].reshape(-1, 3)
    k = np.unique(G)
    dire("   allégé à %d triangles, écart %.4f" % (n // 3, err[0]))
    return k, np.searchsorted(k, G).astype(np.int32)


def main(fin=True, cible=1_500_000, cote=4096):
    from PIL import Image
    z0 = np.load(ici("tete%s.npz" % ("_fin" if fin else "")))
    z = {"M": z0["V"].astype(np.float64), "F": z0["F"], "col": z0["col"], "Q": z0["Q"]}
    garde = z["Q"][z["F"]][:, :, 0].min(1) > ARRIERE
    F = z["F"][garde]
    k = np.unique(F)
    z = {"M": z["M"][k], "F": np.searchsorted(k, F).astype(np.int32), "col": z["col"][k], "Q": z["Q"][k].astype(np.float64)}
    z["N"] = normales(z["M"], z["F"])
    dire("sculpture : %d triangles" % len(z["F"]))
    z["pl"], z["pan"], L, z["prof"] = planches(z["Q"], z["F"])
    z["rangs"] = ranger(z["pl"], z["pan"], L)
    t, k = debords(z["Q"], z["F"], z["pan"])                             # doubles des bords : ils peignent, ils ne comptent pas
    n0 = len(z["F"])
    L2, prof2 = place(z["Q"][z["F"][t]], k)
    z["F"], z["pl"], z["pan"] = np.concatenate([z["F"], z["F"][t]]), np.concatenate([z["pl"], z["pl"][t]]), np.concatenate([z["pan"], k])
    L, z["prof"] = np.concatenate([L, L2]), np.concatenate([z["prof"], prof2])
    # le dedans des orbites, des narines et de la bouche retombe sur la même place que la peau qui le cache : il ne peint pas
    e1, e2 = L[:, 1] - L[:, 0], L[:, 2] - L[:, 0]
    sens = e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]
    z["face"] = np.ones(len(sens), bool)
    for k in range(5):
        q = z["pan"] == k
        z["face"][q] = sens[q] * np.sign(np.median(sens[q])) > 0
    dire("tournés vers le dedans : %.2f %%" % (100 * (1 - z["face"].mean())))
    z["UV"] = uv(z["pl"], z["pan"], L, z["rangs"])
    k, Fl = alleger(z["M"], z["F"][:n0], z["Q"], cible)
    liv = {"M": z["M"][k], "F": Fl, "col": z["col"][k], "Q": z["Q"][k]}
    liv["N"] = normales(liv["M"], Fl)
    liv["pl"], liv["pan"], L, liv["prof"] = planches(liv["Q"], Fl)
    liv["UV"] = uv(liv["pl"], liv["pan"], L, z["rangs"])
    dire("livré : %d sommets, %d triangles" % (len(k), len(Fl)))
    liv["UV"], noir = enfouir(liv, z)
    np.savez(ici("livre.npz"), **{a: liv[a] for a in ("M", "F", "N", "col", "Q", "pl", "UV")})
    for p, nom in enumerate(PLANCHES):
        BC, N, ORM, m = cuire(z, liv, p, cote)
        if p == 0:
            assombrir(BC, N, ORM, noir)
        for s, im in (("BC", BC), ("N", N), ("ORM", ORM)):
            Image.fromarray(im).save(ici(f"{nom}_{s}.png"), compress_level=1)
        dire("%s : %.3f m par texel" % (nom, m))


if __name__ == "__main__":
    b = "brouillon" in sys.argv[1:]
    main(not b, cote=2048 if b else 4096)
