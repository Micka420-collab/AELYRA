"""De la sculpture au jeu : le maillage livré, ses deux planches, et ce que les siècles ont laissé sur la peau.

    python -m tools.titans.oree.cuire [brouillon]      lit build/titans/oree/tete[_fin].npz, écrit build/titans/oree/livre.npz et build/titans/oree/{Tete,Cou}_{BC,N,ORM}.png

La peau est coupée en deux planches : la tête (en avant de COUPE), puis le cou jusque sous la carapace. Chaque moitié de tube est déroulée
à sa vraie longueur ; seule la face du museau a son panneau à part. Les couleurs et le grain sont des fonctions de la position : les coutures
ne se voient pas. Tout est en mètres de la carte (x est, y nord, z au-dessus de la mer).
"""
import sys
import time

import numpy as np
from numba import njit, prange
from scipy import ndimage

from . import tete as T
from tools.titans.corps import patine as PA
from .lieux import ici

pas, nuage, cellules, teinte = PA.pas, PA.nuage, PA.cellules, PA.teinte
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


def derouler(Q, centre):
    """Panneau de chaque triangle (0 nez, 1 gauche, 2 droite) et place (m,3,2) de ses coins, en unités."""
    d = centre - NEZ
    nez = d[:, 0] > 1.06 * np.hypot(d[:, 1], .80 * d[:, 2])
    pan = np.where(nez, 0, np.where(centre[:, 1] >= 0, 1, 2))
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
    reste = a - np.clip(a, -np.pi / 2, np.pi / 2)
    v = v + reste * 26.0
    return pan, np.where(nez[:, None, None], np.stack([y, z], 2), np.stack([x * cote, v], 2))


def planches(Q, F):
    """Planche de chaque triangle (0 tête, 1 cou) et ses UV dans cette planche."""
    C = Q[F]
    c = C.mean(1)
    pan, L = derouler(C, c)
    pl = (c[:, 0] < COUPE).astype(np.int8)
    return pl, pan, L


def ranger(pl, pan, L):
    """Les panneaux d'une planche côte à côte ; une seule échelle par planche. Rend {planche: (échelle, {panneau: (du, dv)})}."""
    out = {}
    for p in (0, 1):
        B = {k: (L[(pl == p) & (pan == k)].min((0, 1)) - MARGE, L[(pl == p) & (pan == k)].max((0, 1)) + MARGE) for k in range(3) if ((pl == p) & (pan == k)).any()}
        place, x = {}, 0.0
        for k in (2, 1):
            a, b = B[k]
            place[k], x = (x - a[0], -a[1]), x + b[0] - a[0]
        h = max(B[k][1][1] - B[k][0][1] for k in (1, 2))
        larg, haut = x, h
        if 0 in B:
            a, b = B[0]
            place[0] = (-a[0], h - a[1])
            larg, haut = max(larg, b[0] - a[0]), h + b[1] - a[1]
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

    # ---- la peau : taupe au visage, gris bleu au cou, ocre sur les arêtes ; jamais deux écailles de la même clarté
    f1, f2 = _fentes(P, 7.5, 211, np.array([1., 1., 1.]), .35), _fentes(P, 2.3, 223, np.array([1., 1., .8]), .35)
    c = np.broadcast_to(teinte("#AE8B68"), P.shape).astype(np.float32).copy()
    c = _vers(c, teinte("#84908F"), .82 * cou + .08 * pas(-.1, .5, grand) * (1 - cou))
    c = c * (1 + .16 * (f1[:, 1] - .5) + .09 * (f2[:, 1] - .5) + .10 * moyen + .07 * petit)[:, None]
    c = _vers(c, teinte("#B5804A"), (.56 - .28 * cou) * pas(.05, .55, moyen + .45 * petit + .25 * grand))             # ocre
    c = _vers(c, teinte("#5E6E74"), (.10 + .30 * cou) * pas(.10, .60, -moyen + .3 * petit - .2 * grand))                          # gris bleu
    c = _vers(c, teinte("#C4AC88"), .55 * arete * pas(-.5, .3, petit))                                             # l'arête est polie par le vent

    # ---- la corne : lisse, tachée par plages, avec les lignes de croissance couchées le long du bec ; rien qui file de haut en bas comme un bois
    fil, large = nuage(P, (7., 7., 1.1), 3, 53), nuage(P, (15., 15., 22.), 3, 59)
    ivoire = np.broadcast_to(teinte("#A58558"), P.shape).astype(np.float32).copy()
    ivoire = _vers(ivoire, teinte("#C6AA7E"), .66 * pas(.0, .6, large + .5 * moyen))
    ivoire = _vers(ivoire, teinte("#7C5430"), .58 * pas(.05, .60, -large - .45 * moyen + .25 * petit))
    ivoire = _vers(ivoire, teinte("#5E4C36"), .26 * pas(.15, .70, fil + .5 * petit))
    ivoire = _vers(ivoire, teinte("#77716A"), .40 * pas(.10, .60, -moyen - .4 * grand))
    ivoire = _vers(ivoire, teinte("#D9C6A2"), .30 * pas(.35, .75, petit + .4 * grain) * pas(.55, .85, expo))              # éclats usés, plus pâles
    ivoire = ivoire * (1 + .16 * petit + .09 * grain + .10 * moyen)[:, None]
    c = _vers(c, ivoire, cor)

    # ---- coulures : la pluie noircit sous les arêtes, le calcaire blanchit
    fil2, large2 = nuage(P, (2.6, 2.6, 60.), 3, 61), nuage(P, (9., 9., 150.), 3, 67)
    noire = pas(.12, .62, fil2 + .55 * large2 + .2 * grain) * pente
    c = _vers(c, teinte("#35322A"), .36 * noire * (1 - .80 * cor))
    blanche = pas(.36, .74, nuage(P, (1.7, 1.7, 46.), 3, 71) - .25 * large2) * pente * (1 - noire)
    c = _vers(c, teinte("#CFC8B4"), .26 * blanche * (1 - .80 * cor))
    c = c * (1 - .38 * creux * (1 - .35 * cor))[:, None]                 # les fonds restent lisibles : c'est l'ombre qui creuse
    dessous = pas(.0, -.6, Nz)
    c = _vers(c, teinte("#4A5140"), .30 * dessous * pas(-.3, .4, moyen + .4 * grand))

    # ---- turquoise : une croûte en lambeaux qui passe par-dessus les joints, son bord usé plus clair
    lic = lic * (1 - .55 * cou)
    dech = lic + .34 * moyen + .36 * petit + .22 * grain - .25 * np.exp(-f1[:, 0] * 7.5 / .5) + .15 * creux - .24 * arete     # épaisse dans les plis, usée là où la peau frotte
    croute = pas(.34, .52, dech) * pas(.02, .12, lic)
    bord = croute * pas(.80, .44, dech)
    tq = np.broadcast_to(teinte("#5B9893"), P.shape).astype(np.float32).copy()
    tq = _vers(tq, teinte("#3E7880"), .65 * pas(.0, .6, -moyen + .5 * petit))
    tq = _vers(tq, teinte("#93BBAA"), .65 * bord)
    tq = _vers(tq, teinte("#9A8A60"), .60 * pas(.12, .60, fil2 + .4 * petit))
    c = _vers(c, tq * (1 + .16 * grain)[:, None], .82 * croute)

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
    h = -.26 * np.exp(-f1[:, 0] * 7.5 / .34) * (.35 + .65 * pas(-.3, .4, moyen)) * (1 - .65 * cor) * nu
    h = h + (-.13 * np.exp(-f2[:, 0] * 2.3 / .20) + .05 * np.minimum(f2[:, 0] * 2.3, .6)) * (1 - .80 * cor) * nu * pas(-.5, .2, petit + .3 * cou)
    h = h + .055 * grain * nu + .018 * fin
    h = h + cor * (.07 * fil * pas(-.3, .5, moyen + .3) + .035 * nuage(P, (1.2, 1.2, .8), 2, 97))
    h = h + croute * (.10 + .07 * grain + .03 * fin) + vert * (.20 * grain + .11 * fin + .14 * petit)
    fente = np.exp(-f1[:, 0] * 7.5 / .30) * (1 - .6 * cor) * nu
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
        m = pas(.62, .16, f) * pas(2.0, 4.5, nn) * pas(8.6, 7.6, np.abs(a))
        larme = np.exp(-((a - 6.3 - .25 * b) / .55) ** 2) * pas(-1.5, -3.0, b) * pas(-9.5, -5.0, b) * pas(2.0, 4.0, nn)
        c[pres] = _vers(c[pres], teinte("#6B3A2C"), .62 * m) * (1 - .30 * m - .26 * larme)[:, None]
        rug[pres] = rug[pres] * (1 - .76 * np.maximum(m, .8 * larme))
    ao = np.clip(.30 + .78 * expo, 0, 1) * (1 - .25 * fente)
    return np.clip(c, .02, .92), h.astype(np.float32), np.clip(rug, .18, 1), np.clip(ao, 0, 1), vert, croute


# ================================================================ cuisson d'une planche
def normales(V, F):
    return T.normales(V, F)


def cuire(z, liv, p, cote=4096):
    """Une planche : les triangles de la sculpture fine donnent la place, la normale et les masques ; le maillage livré donne le repère."""
    q = (z["pl"] == p) & z["face"]
    F, U = z["F"][q], z["UV"][q]
    A = np.concatenate([z["M"][F], z["N"][F], z["col"][F], z["Q"][F]], 2)
    im, plein = PA.etaler(U, A, cote)
    del A
    dire("  ", PLANCHES[p], "%.0f %% de la planche" % (100 * plein.mean()))
    a = im.reshape(-1, 13)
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
    B, _ = PA.etaler(Ul, np.concatenate([Nl, acc[Fl], np.repeat(sens[:, None, None], 3, 1)], 2), cote)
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
    z["pl"], z["pan"], L = planches(z["Q"], z["F"])
    z["rangs"] = ranger(z["pl"], z["pan"], L)
    # le dedans des orbites, des narines et de la bouche retombe sur la même place que la peau qui le cache : il ne peint pas
    e1, e2 = L[:, 1] - L[:, 0], L[:, 2] - L[:, 0]
    sens = e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]
    z["face"] = np.ones(len(sens), bool)
    for k in range(3):
        q = z["pan"] == k
        z["face"][q] = sens[q] * np.sign(np.median(sens[q])) > 0
    dire("tournés vers le dedans : %.2f %%" % (100 * (1 - z["face"].mean())))
    z["UV"] = uv(z["pl"], z["pan"], L, z["rangs"])
    k, Fl = alleger(z["M"], z["F"], z["Q"], cible)
    liv = {"M": z["M"][k], "F": Fl, "col": z["col"][k], "Q": z["Q"][k]}
    liv["N"] = normales(liv["M"], Fl)
    liv["pl"], liv["pan"], L = planches(liv["Q"], Fl)
    liv["UV"] = uv(liv["pl"], liv["pan"], L, z["rangs"])
    dire("livré : %d sommets, %d triangles" % (len(k), len(Fl)))
    np.savez(ici("livre.npz"), **{a: liv[a] for a in ("M", "F", "N", "col", "Q", "pl", "UV")})
    for p, nom in enumerate(PLANCHES):
        BC, N, ORM, m = cuire(z, liv, p, cote)
        for s, im in (("BC", BC), ("N", N), ("ORM", ORM)):
            Image.fromarray(im).save(ici(f"{nom}_{s}.png"), compress_level=1)
        dire("%s : %.3f m par texel" % (nom, m))


if __name__ == "__main__":
    b = "brouillon" in sys.argv[1:]
    main(not b, cote=2048 if b else 4096)
