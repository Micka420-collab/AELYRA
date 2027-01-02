"""Du corps sculpté aux pièces du jeu : allègement, découpe en pièces, déroulé par faces planes, et planches cuites depuis la sculpture fine.

    python -m tools.titans.oree.habiller Epaule|Levre|PatteSud|Ecus [brouillon]      écrit build/titans/oree/piece_<nom>.npz et build/titans/oree/<nom>_{BC,N,ORM}.png
    python -m tools.titans.oree.habiller alleger [brouillon]                         d'abord : build/titans/oree/corps_livre.npz

Chaque texel du maillage livré va chercher sa normale et ses masques sur la sculpture fine la plus proche. Tout est en mètres de la carte.
"""
import sys
import time

import numpy as np
from PIL import Image
from scipy import ndimage
from scipy.spatial import cKDTree

from . import cuire as K
from . import tete as T
from tools.titans.corps import patine as PA
from .lieux import ici

pas, nuage, teinte, _vers = PA.pas, PA.nuage, PA.teinte, K._vers
t0 = time.time()
CORPS = ("Epaule", "Levre", "PatteSud")
BANDE = .014                                                             # part de la planche laissée libre, à droite et en haut ; son coin est sombre
COIN = np.array([1 - .5 * BANDE, 1 - .5 * BANDE])                        # centre du carré que lisent les triangles de la doublure (fond.py)
TAILLE = {"Epaule": 4096, "Levre": 4096, "PatteSud": 2048, "Ecus": 4096}


def dire(*a):
    print("[%6.1f s]" % (time.time() - t0), *a, flush=True)


# ================================================================ déroulé par faces planes
def quartiers(V, F, n0, k=9, tours=12):
    """Chaque triangle reçoit la direction qui le regarde le mieux ; les îlots trop petits rejoignent leurs voisins. Rend (îlot par triangle, axes)."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    a = np.linalg.norm(np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]), axis=1) / 2
    nf = T.normer(n0[F].sum(1))
    rng = np.random.default_rng(3)
    c = nf[rng.choice(len(nf), 1, p=a / a.sum())]
    while len(c) < k:                                                    # des directions bien écartées, puis quelques tours de moyennes
        d = (1 - (nf @ c.T).max(1)) ** 2 * a
        c = np.concatenate([c, nf[rng.choice(len(nf), 1, p=d / d.sum())]])
    for _ in range(tours):
        l = (nf @ c.T).argmax(1)
        c = T.normer(np.stack([(nf[l == i] * a[l == i, None]).sum(0) + 1e-9 for i in range(k)]))
    l = (nf @ c.T).argmax(1)
    # vote des voisins : un sommet prend l'avis majoritaire de ses triangles, puis un triangle celui de ses sommets
    for _ in range(14):
        vote = np.zeros((len(V), k), np.float32)
        for j in range(3):
            np.add.at(vote, (F[:, j], l), a.astype(np.float32))
        v = vote[F].sum(1) / vote[F].sum((1, 2))[:, None]
        l = (v + .9 * (nf @ c.T)).argmax(1)
    for _ in range(6):                                                   # îlots
        e = np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), 1)
        t = np.tile(np.arange(len(F)), 3)
        o = np.lexsort((e[:, 1], e[:, 0]))
        e, t = e[o], t[o]
        q = (e[1:] == e[:-1]).all(1)
        i, j = t[:-1][q], t[1:][q]
        m = l[i] == l[j]
        _, ilot = connected_components(coo_matrix((np.ones(m.sum(), np.int8), (i[m], j[m])), (len(F),) * 2), directed=False)
        aire = np.bincount(ilot, a)
        petit = aire < .004 * a.sum()
        if not petit.any():
            break
        x = ~m & petit[ilot[i]]
        y = ~m & petit[ilot[j]]
        de, vers = np.r_[ilot[i[x]], ilot[j[y]]], np.r_[ilot[j[x]], ilot[i[y]]]
        if len(de) == 0:
            break
        s = np.lexsort((-aire[vers], de))
        de, vers = de[s], vers[s]
        u, p = np.unique(de, return_index=True)
        lab = np.zeros(len(aire), int)
        lab[ilot] = l
        neuf = lab.copy()
        neuf[u] = lab[vers[p]]
        l = neuf[ilot]
    return ilot, a, nf


def derouler(V, F, n0):
    """UV (m,3,2) dans une planche carrée, et mètres par unité d'UV. Chaque îlot est projeté sur son plan moyen, sans changer d'échelle."""
    ilot, a, nf = quartiers(V, F, n0)
    n = ilot.max() + 1
    UV, boites = np.zeros((len(F), 3, 2)), []
    for i in range(n):
        q = np.flatnonzero(ilot == i)
        w = T.normer((nf[q] * a[q, None]).sum(0)[None])[0]
        h = np.array([0, 0, 1.0]) if abs(w[2]) < .92 else np.array([0, 1.0, 0])
        u = np.cross(h, w)
        u /= np.linalg.norm(u)
        v = np.cross(w, u)
        k = np.unique(F[q])
        c = np.stack([V[k] @ u, V[k] @ v], 1)
        an = np.radians(np.arange(0, 90, 3))                             # la boîte la plus étroite
        ca, sa = np.cos(an), np.sin(an)
        j = np.argmin(np.ptp(c[:, :1] * ca + c[:, 1:] * sa, axis=0) * np.ptp(-c[:, :1] * sa + c[:, 1:] * ca, axis=0))
        u, v = u * ca[j] + v * sa[j], -u * sa[j] + v * ca[j]
        L = np.stack([V[F[q]] @ u, V[F[q]] @ v], 2)
        lo, hi = L.min((0, 1)), L.max((0, 1))
        UV[q] = L - lo
        boites.append(hi - lo)
    return (*ranger(UV, ilot, np.array(boites)), n)


def _poser(B, cote, marge):
    """Ligne d'horizon : chaque boîte (couchée ou debout) se pose au plus bas. Rend (places, tournée) ou None si tout ne tient pas."""
    ligne = [(0.0, 0.0, cote)]                                           # (x, hauteur, largeur)
    place, tour = np.zeros((len(B), 2)), np.zeros(len(B), bool)
    for i in np.argsort(-B.max(1)):
        mieux = None
        for t in (False, True):
            l, h = (B[i, ::-1] if t else B[i]) + 2 * marge
            for k, (x, _, _) in enumerate(ligne):
                if x + l > cote + 1e-9:
                    break
                y, reste, j = 0.0, l, k
                while reste > 1e-9 and j < len(ligne):
                    y = max(y, ligne[j][1])
                    reste -= ligne[j][2]
                    j += 1
                if y + h <= cote and (mieux is None or (y + h, x) < mieux[0]):
                    mieux = ((y + h, x), x, y, l, h, t)
        if mieux is None:
            return None
        _, x, y, l, h, t = mieux
        place[i], tour[i] = (x + marge, y + marge), t
        neuf = []
        for a, e, w in ligne:                                            # la boîte recouvre un morceau de la ligne
            if a + w <= x or a >= x + l:
                neuf.append((a, e, w))
                continue
            if a < x:
                neuf.append((a, e, x - a))
            if a + w > x + l:
                neuf.append((x + l, e, a + w - x - l))
        ligne = sorted(neuf + [(x, y + h, l)])
    return place, tour


def ranger(UV, ilot, B):
    """Range les îlots dans un carré : (UV entre 0 et 1, côté du carré en mètres)."""
    lo = np.sqrt(B.prod(1).sum())
    hi = 3 * lo
    for _ in range(18):
        m = (lo + hi) / 2
        if _poser(B, m, m * .0016) is None:
            lo = m
        else:
            hi = m
    place, tour = _poser(B, hi, hi * .0016)
    t = tour[ilot]
    U = UV.copy()
    U[t] = np.stack([B[ilot[t], 1][:, None] - UV[t][..., 1], UV[t][..., 0]], 2)            # un quart de tour, sans miroir
    return (U + place[ilot][:, None]) / hi, hi


# ================================================================ couleurs
def patiner(P, N, C, Z):
    """Comme la tête, avec en plus la carapace. Z = (dôme, patte sud, lèvre, peau, distance au genou, dalle nue)."""
    dome, sud, lev, peau, dk, ecu = Z.T
    cou = np.clip(.60 * dome + dome * .40 * pas(115., 62., dk) + .42 * sud + .55 * peau + .2 * lev, 0, 1)
    x = -26 - 20 * (.5 - np.sin(np.arcsin(np.clip(1 - 2 * cou, -1, 1)) / 3))               # l'inverse de la marche douce
    corne = np.clip(np.maximum(lev, ecu), 0, 1)
    c, h, rug, ao, vert, croute = K.patiner(P, N, np.stack([C[:, 0], C[:, 1], C[:, 2], 0 * x], 1), np.stack([x, 0 * x, 0 * x], 1))
    # relevé sur l'image : écailles gris ardoise, plaques du genou gris bleu, plis du flanc vert sombre ; l'ocre ne reste que sur les arêtes
    nu, lum = (1 - vert) * (1 - croute), np.clip(c.mean(1, keepdims=True) / .50, .4, 1.5)
    genou, large_ = pas(112., 66., dk), nuage(P, (55., 55., 55.), 3, 351)
    arete = pas(.72, .95, C[:, 0])
    c = _vers(c, np.clip(teinte("#77756F") * lum, .02, .92), .58 * dome * nu * (1 - genou) * (1 - .65 * arete))
    c = _vers(c, np.clip(teinte("#58707A") * lum, .02, .92), (.60 + .22 * large_) * dome * nu * genou * (1 - .55 * arete))
    c = _vers(c, np.clip(teinte("#565E54") * lum, .02, .92), (.50 + .25 * large_) * np.maximum(peau, .6 * sud) * (1 - dome) * nu * (1 - .6 * arete))
    if corne.max() > .01:
        expo = C[:, 0]
        grand, moyen, petit, grain = nuage(P, (70., 70., 70.), 3, 311), nuage(P, (22., 22., 22.), 4, 313), nuage(P, (5., 5., 5.), 4, 317), nuage(P, (1.4, 1.4, 1.4), 3, 319)
        lit = nuage(P, (46., 46., 2.4), 4, 323)                          # couches de croissance de la tranche
        fil, large = nuage(P, (2.2, 2.2, 55.), 4, 327), nuage(P, (9., 9., 120.), 3, 329)         # coulures des dalles
        t = np.broadcast_to(teinte("#7C6F69"), P.shape).astype(np.float32).copy()
        t = _vers(t, teinte("#8D8684"), .70 * pas(-.25, .5, grand + .5 * moyen) * (.45 + .55 * ecu))                 # gris mauve
        t = _vers(t, teinte("#A38A6B"), (.52 - .26 * ecu) * pas(.02, .6, moyen + .4 * petit - .2 * grand))                          # miel
        t = _vers(t, teinte("#5B4F42"), .30 * pas(.0, .55, lit + .25 * petit) * lev * (1 - ecu))                      # lits sombres
        t = _vers(t, teinte("#B7AC9C"), .30 * pas(.15, .65, -lit + .2 * petit) * lev * (1 - ecu))
        t = _vers(t, teinte("#4C463D"), .42 * pas(.12, .65, fil + .6 * large) * (.35 + .65 * ecu) * pas(.9, .4, N[:, 2]))
        t = _vers(t, teinte("#BDB1A9"), .30 * pas(.30, .75, nuage(P, (1.6, 1.6, 42.), 3, 331) - .3 * large) * ecu)
        t = _vers(t, teinte("#CBBFAD"), .50 * pas(.80, .98, expo) * pas(-.4, .3, petit))                              # arêtes polies
        t = t * (1 + .10 * petit + .08 * grain)[:, None] * (1 - .48 * pas(.60, .20, expo))[:, None]
        for maille, graine, seuil, coul, force in ((3.4, 341, .40, "#BFC0AC", .65), (2.0, 343, .36, "#B98434", .55), (6.5, 347, .44, "#9DA58E", .45)):
            f = PA.cellules(P, maille, graine)
            m = pas(seuil + .10, seuil - .06, f[:, 0] + .12 * grain) * (f[:, 2] > .5) * pas(.05, .4, nuage(P, (30., 30., 30.), 3, graine + 5) + .3 * petit) * pas(-.25, .35, N[:, 2])
            t = _vers(t, teinte(coul), force * m)
        f = corne * (1 - vert) * (1 - .8 * croute)
        c = _vers(c, np.clip(t, .02, .92), f)
        h = h * (1 - .7 * f) + f * (.09 * grain + .10 * petit + .09 * lit * lev * (1 - ecu) + .05 * fil * ecu)
        rug = rug * (1 - f) + f * np.clip(.74 + .06 * petit - .10 * pas(.8, .98, expo) - .06 * ecu, .3, 1)
    c = c * (1 - .20 * dome * pas(125., 60., dk))[:, None]               # les plaques du genou : pierre bleue, sombre
    return c, h, rug, ao


# ================================================================ allègement et cuisson
def alleger(brouillon):
    z = np.load(ici("corps%s.npz" % ("" if brouillon else "_fin")))
    V, F = z["V"].astype(float), z["F"]
    Zs = z["zones"]
    k, G = K.alleger(V, F, None, 500_000 if brouillon else 1_550_000)
    dome, sud, lev, peau = Zs[k].T
    nord = (V[k, 1] > 130).astype(float)
    s = np.stack([dome + peau * nord, lev, sud + peau * (1 - nord)], 1)
    piece = s[G].sum(1).argmax(1).astype(np.int8)
    n = T.normer(np.cross(V[k][G[:, 1]] - V[k][G[:, 0]], V[k][G[:, 2]] - V[k][G[:, 0]]))
    cache = (piece == 0) & ((peau > .5)[G].all(1)) & (n[:, 1] < -.15) & (V[k, 0][G].mean(1) < 940)          # l'envers du flanc, tourné vers l'intérieur du corps
    piece[cache] = -1
    np.savez(ici("corps_livre.npz"), V=V[k], F=G, N=T.normales(V[k], G), N0=z["N0"][k], col=z["col"][k], piece=piece, k=k)
    for i, n in enumerate(CORPS):
        dire(n, int((piece == i).sum()), "triangles")


def cuire(nom, brouillon=False):
    cote = TAILLE[nom] // (2 if brouillon else 1)
    suf = "" if brouillon else "_fin"
    if nom == "Ecus":
        z = np.load(ici(f"ecus{suf}.npz"))
        V, F, N, N0, col = z["V"].astype(float), z["F"], z["N"].astype(float), z["N0"].astype(float), z["col"]
        fV, fN, fC = V, N, col
        fZ = np.zeros((len(V), 6), np.float32)
        fZ[:, 2] = fZ[:, 5] = 1
    else:
        L = np.load(ici("corps_livre.npz"))
        q = L["piece"] == CORPS.index(nom)
        k, F = np.unique(L["F"][q], return_inverse=True)
        F = F.reshape(-1, 3).astype(np.int32)
        V, N, N0, col = L["V"][k], L["N"][k], L["N0"][k].astype(float), L["col"][k]
        z = np.load(ici(f"corps{suf}.npz"))
        pres = (z["V"] > V.min(0) - 3).all(1) & (z["V"] < V.max(0) + 3).all(1)
        fV, fN, fC = z["V"][pres].astype(float), z["N"][pres].astype(float), z["col"][pres]
        fZ = np.column_stack([z["zones"][pres], z["dk"][pres], np.zeros(pres.sum(), np.float32)]).astype(np.float32)
    for _ in range(2):                                                   # une normale de départ très lisse : peu d'îlots, grands
        adj = T.voisinage(F, len(V))
        N0 = T.normer(T.lissage(N0.copy(), *adj, .6, 30))
    UV, metres, n = derouler(V, F, N0)
    UV, metres = UV * (1 - BANDE), metres / (1 - BANDE)
    dire(nom, len(F), "triangles,", n, "îlots, %.3f m par texel" % (metres / cote))
    im, plein = PA.etaler(UV, np.concatenate([V[F], N[F]], 2), cote)
    vu = ndimage.binary_dilation(plein, iterations=6).ravel()
    i = np.flatnonzero(vu)
    a = im.reshape(-1, 6)[i].astype(np.float64)
    del im
    dire("planche remplie à %.0f %%" % (100 * plein.mean()))
    # le repère du maillage livré
    e1, e2, d1, d2 = V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]], UV[:, 1] - UV[:, 0], UV[:, 2] - UV[:, 0]
    det = d1[:, 0] * d2[:, 1] - d2[:, 0] * d1[:, 1]
    tan = (e1 * d2[:, 1:2] - e2 * d1[:, 1:2]) / np.where(np.abs(det) < 1e-16, 1e-16, det)[:, None]
    tan /= np.maximum(np.linalg.norm(tan, axis=1, keepdims=True), 1e-9)
    t, _ = PA.etaler(UV, np.concatenate([np.repeat(tan[:, None], 3, 1), np.repeat(np.sign(det)[:, None, None], 3, 1)], 2), cote)
    t = t.reshape(-1, 4)[i].astype(np.float64)
    BC, Nm, ORM = np.zeros((cote * cote, 3), np.float32), np.zeros((cote * cote, 3), np.float32), np.zeros((cote * cote, 3), np.float32)
    Nm[:, 2] = 1
    hh, NN = np.zeros(cote * cote, np.float32), np.zeros((len(i), 3), np.float32)
    arbre = cKDTree(fV)
    for k in range(0, len(i), 1_500_000):
        s = slice(k, k + 1_500_000)
        d, j = arbre.query(a[s, :3], k=4, workers=T.FILS)
        w = 1 / (d ** 2 + .02)
        w /= w.sum(1, keepdims=True)
        prend = lambda A: (A[j] * w[..., None]).sum(1)
        nf = T.normer(prend(fN))
        NN[s] = nf
        BC[i[s]], h, rug, ao = patiner(a[s, :3], nf, prend(fC), prend(fZ))
        hh[i[s]] = h
        ORM[i[s]] = np.stack([ao, rug, 0 * ao], 1)
    dire("patine")
    gy, gx = np.gradient(hh.reshape(cote, cote), metres / cote)
    plein6 = ndimage.binary_erosion(vu.reshape(cote, cote), iterations=2)
    gy, gx = gy * plein6, gx * plein6
    n0 = T.normer(a[:, 3:])
    tt = T.normer(t[:, :3] - (t[:, :3] * n0).sum(1, keepdims=True) * n0)
    bi = np.cross(n0, tt) * np.where(t[:, 3:] < 0, -1, 1)
    nt = np.stack([(NN * tt).sum(1), -(NN * bi).sum(1), np.maximum((NN * n0).sum(1), .25)], 1)
    nt[:, 0] -= gx.ravel()[i] * nt[:, 2]
    nt[:, 1] -= gy.ravel()[i] * nt[:, 2]
    Nm[i] = T.normer(nt)
    ou = ndimage.distance_transform_edt(~vu.reshape(cote, cote), return_distances=False, return_indices=True)
    o8 = lambda c: (np.clip(c.reshape(cote, cote, -1)[ou[0], ou[1]], 0, 1) * 255 + .5).astype(np.uint8)
    b = int(BANDE * cote)
    fond = {"BC": (34, 25, 19), "N": (128, 128, 255), "ORM": (40, 210, 0)}
    for s, c in (("BC", BC), ("N", Nm * .5 + .5), ("ORM", ORM)):
        c = o8(c)
        c[:b, -b:] = fond[s]                                             # le coin sombre
        Image.fromarray(c).save(ici(f"{nom}_{s}.png"), compress_level=1)
    np.savez(ici(f"piece_{nom}.npz"), P=V, T=F, N=N[F], UV=UV, C=col, cartes=np.array([ici(f"{nom}_{s}.png") for s in ("BC", "N", "ORM")]), metres=metres / cote)
    dire(nom, "fini")


if __name__ == "__main__":
    b = "brouillon" in sys.argv[1:]
    for nom in sys.argv[1:]:
        if nom == "alleger":
            alleger(b)
        elif nom != "brouillon":
            cuire(nom, b)
