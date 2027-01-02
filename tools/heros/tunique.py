"""La tunique matelassée du Bretteur : torse croisé, col droit, manches et jupe fendue, cousus d'un seul tenant."""
from __future__ import annotations

import dataclasses

import numpy as np

from .couture import MATELASSE, Vetement
from .patrons import Bras, Partie, Torse, aplatit, coud, coupe, deroule, echantillonne, ligne, maille, se_coupe

TAILLE = 104.0  # hauteur de la ceinture
JEU = 1.15
OURLET = 62.0
JUPE = dict(rayon=74.0, tour=96.0, long=43.0, fente=15.0)
# ligne de croisement : angle (degrés, positif vers sa gauche) selon la hauteur au-dessus de la ceinture
CROISE = ((-46, -13), (0, -4), (14, 4), (30, 17), (46, 20), (60, 14))


def croise(t):
    q = np.array(CROISE, float)
    return np.radians(np.interp(t, q[:, 0], q[:, 1]))


def _boucle_depuis(p, premier, sens=None):
    """Ligne fermée qui commence au point `premier`."""
    p = np.roll(p, -premier, axis=0)
    return np.vstack([p, p[:1]])


def taille(corps, h=1.5):
    """Coupe la tunique sur ce corps. Rend les parties assemblées et leurs repères."""
    T = Torse(corps, TAILLE)
    parties, coutures = [], []
    # encolure : plan penché vers l'avant
    o, n = np.array([0, .8, 151.6]), np.array([0, -.40, .917])
    col = coupe(T.v, T.t, o, n, pres=o, rayon=16)
    a, t = T.lit(col)
    haut = T.T1 + T.monte(1.22)
    f0 = float(croise(haut - 2))
    a = deroule(a, f0)
    i = np.argmin(a)
    col, a, t = np.roll(col, -i, 0), np.roll(a, -i), np.roll(t, -i)
    if a[len(a) // 4] > a[-len(a) // 4]:
        col, a, t = col[::-1], a[::-1], t[::-1]
        i = np.argmin(a)
        col, a, t = np.roll(col, -i, 0), np.roll(a, -i), np.roll(t, -i)
    a, t = np.r_[f0, a, f0 + 2 * np.pi], np.r_[.5 * (t[0] + t[-1]), t, .5 * (t[0] + t[-1])]
    am = f0 + np.pi
    # emmanchures
    trous, bras = [], {}
    for c in "lr":
        B = Bras(corps, c)
        s = B.s
        pa, na = _aisselle(T, corps.sq[f"upperarm_{c}"], s)
        l = coupe(T.v, T.t, pa, na, pres=corps.sq[f"upperarm_{c}"], rayon=15)
        bas = np.argmin(l[:, 2])
        l = _boucle_depuis(l, bas)
        # même sens pour les deux bras : du dessous vers l'avant
        if l[len(l) // 4, 1] > l[-len(l) // 4, 1]:
            l = l[::-1]
        l = ligne(_adoucit(ligne(l, .5)[:-1], 2.5), h)[:-1]
        al, tl = T.lit(l)
        trou = T.plan(deroule(al, f0 - .2), tl, am)
        if se_coupe(trou):
            raise ValueError(f"emmanchure {c} : le contour se croise {se_coupe(trou)} fois")
        trous.append(trou)
        bras[c] = (B, l)
    # bord du croisement : mêmes hauteurs des deux côtés
    nf = int(round((t[0] - 0) / h)) + 1
    tf = np.linspace(0, t[0], nf)
    ag = croise(tf)
    ag[-1] = f0
    g, d = T.plan(ag, tf, am), T.plan(ag + 2 * np.pi, tf, am)
    enc = np.column_stack([a, t])
    p3 = T.pose(a, t)
    l = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p3, axis=0), axis=1))]
    ne = int(round(l[-1] / (.8 * h))) + 1
    u = np.linspace(0, l[-1], ne)
    enc = T.plan(*(np.interp(u, l, enc[:, k]) for k in (0, 1)), am)
    nb = int(round(JUPE["tour"] / h)) + 1
    b = np.column_stack([np.linspace(g[0, 0], d[0, 0], nb), np.zeros(nb)])
    # contour dans le sens direct : bas, droite, haut (retourné), gauche (retournée)
    c = np.vstack([b, d[1:], enc[::-1][1:], g[::-1][1:-1]])
    P, F = maille(c, h, trous)
    i_bas = np.arange(nb)
    i_d = np.r_[nb - 1, nb + np.arange(nf - 1)]
    i_enc = np.r_[i_d[-1], i_d[-1] + 1 + np.arange(ne - 1)][::-1]
    i_g = np.r_[0, (i_enc[0] + 1 + np.arange(nf - 2))[::-1], i_enc[0]]
    deb = len(c)
    liens = {"bas": i_bas, "droite": i_d, "gauche": i_g, "col": i_enc}
    for c_, tr in zip("lr", trous):
        liens["bras_" + c_] = deb + np.arange(len(tr))
        deb += len(tr)
    X = T.pose(*T.leve(P, am), JEU)
    # au bord des manches, le rayon du torse est faux : on garde la ligne mesurée, écartée
    for c_, tr in zip("lr", trous):
        B, l = bras[c_]
        X[liens["bras_" + c_]] = l + .6 * JEU * _normale(T, l)
    e = np.zeros((len(F), 3))
    e[:, 2] = 1
    parties.append(Partie("torse", X, F, P, aplatit(X, F, e, 1.035, 1.03), liens))
    coutures.append(((0, "gauche"), (0, "droite")))
    # manches
    for k, c_ in enumerate("lr"):
        B, l = bras[c_]
        parties.append(_manche(B, l, h, "manche_" + c_))
        coutures += [((0, "bras_" + c_), (k + 1, "tete")), ((k + 1, "dessous_a"), (k + 1, "dessous_b"))]
    # col
    parties.append(_col(corps, X[i_enc], h))
    coutures.append(((0, "col"), (3, "pied")))
    # jupe
    parties.append(_jupe(T, T.leve(b, am)[0], h))
    coutures.append(((0, "bas"), (4, "ceinture")))
    coutures.append(((4, "fente_a"), (4, "fente_b")))
    A = coud(parties, coutures)
    A.torse, A.bras = T, bras
    A.liens = {(p.nom, k): A.rang[i][np.asarray(x)] for i, p in enumerate(parties) for k, x in p.liens.items()}
    return A


def _aisselle(T, epaule, s, penche=.06):
    """Plan de l'emmanchure : presque droit, juste du côté du bras par rapport au pli de l'aisselle."""
    x, y = np.meshgrid(epaule[0] + s * np.arange(-2, 5, .25), epaule[1] + np.arange(-3.5, 5.6, 1.0))
    o = np.column_stack([x.ravel(), y.ravel(), np.full(x.size, epaule[2] - 31.0)])
    i, _, r = T.tireur.tire(o, np.broadcast_to([0, 0, 1.0], o.shape))
    z = np.where(i < 0, 0, o[:, 2] + r).reshape(x.shape)
    k = z.argmax(1)
    j = np.arange(len(k))
    n = np.array([s, 0, penche]) / np.hypot(1, penche)
    pli = np.column_stack([x[j, k], y[j, k], z[j, k]])
    return pli[(pli @ n).argmax()] + .3 * n, n


def _adoucit(p, sigma):
    from scipy.ndimage import gaussian_filter1d

    q = gaussian_filter1d(p, sigma, axis=0, mode="wrap")
    return np.vstack([q, q[:1]])


def _normale(T, p):
    from personnages.maillage import normales_sommets
    from scipy.spatial import cKDTree

    n = normales_sommets(T.v, T.t)
    u = np.unique(T.t)
    return n[u][cKDTree(T.v[u]).query(p)[1]]


def _manche(B, l, h, nom):
    R = B.R
    a, t = B.lit(l)
    # le premier point est dessous : on déroule à partir de lui
    a = np.unwrap(a)
    if a[-1] < a[0]:
        a = -a
        signe = -1
    else:
        signe = 1
    a0 = a[0]
    tete = np.column_stack([np.r_[a, a0 + 2 * np.pi] * R, np.r_[t, t[0]]])
    fin = B.poignet - 1.2
    nd = int(round((fin - t[0]) / h)) + 1
    td = np.linspace(t[0], fin, nd)
    ga = np.column_stack([np.full(nd, a0 * R), td])
    dr = ga + [2 * np.pi * R, 0]
    np_ = int(round(21.0 / h)) + 1
    poi = np.column_stack([np.linspace(a0 * R, (a0 + 2 * np.pi) * R, np_), np.full(np_, fin)])
    c = np.vstack([tete, dr[1:], poi[::-1][1:], ga[::-1][1:-1]])
    P, F = maille(c, h)
    n = len(tete)
    i_d = np.r_[n - 1, n + np.arange(nd - 1)]
    i_p = np.r_[i_d[-1], i_d[-1] + 1 + np.arange(np_ - 1)][::-1]
    i_g = np.r_[0, (i_p[0] + 1 + np.arange(nd - 2))[::-1], i_p[0]]
    X = B.pose(signe * P[:, 0] / R, P[:, 1], JEU * .85)
    X[:n - 1] = l
    X[n - 1] = l[0]
    o, tg, _, _ = B.axe(P[:, 1])
    # sens des faces : vers l'extérieur
    nf = np.cross(X[F[:, 1]] - X[F[:, 0]], X[F[:, 2]] - X[F[:, 0]])
    if ((X[F].mean(1) - o[F].mean(1)) * nf).sum(1).mean() < 0:
        F = F[:, ::-1]
    tt = P[F].mean(1)[:, 1]
    from .visage import lisse

    loin = lisse(tt - np.interp(P[F].mean(1)[:, 0], tete[:, 0], tete[:, 1]), 1.0, 9.0)
    pli = 1 + loin * (.05 + .07 * np.exp(-((tt - B.coude) / 8) ** 2) + .05 * np.exp(-((tt - fin + 4) / 6) ** 2))
    return Partie(nom, X, F, P * [signe, 1], aplatit(X, F, tg[F].mean(1), pli, .985 + .085 * loin),
                  {"tete": np.arange(n - 1), "dessous_a": i_g, "dessous_b": i_d, "poignet": i_p})


def _col(corps, pied, h, haut=4.9, rangs=5):
    """Col droit, ouvert devant."""
    n = len(pied)
    c = np.array([0, 1.0, 0])
    t = np.linspace(0, 1, rangs)
    X = np.zeros((rangs, n, 3))
    axe = corps.sq["head"] - corps.sq["neck_01"]
    axe = axe / np.linalg.norm(axe)
    for k in range(rangs):
        q = pied + axe * haut * t[k]
        cen = pied.mean(0) + axe * haut * t[k]
        d = q - cen
        # le col se resserre d'abord, puis monte droit
        q = cen + d * (1 - .17 * np.sin(np.pi * .5 * min(t[k] * 1.6, 1)))
        X[k] = q + c * 0
    X = X.reshape(-1, 3)
    i = np.arange(rangs * n).reshape(rangs, n)
    q = np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 4)
    F = np.concatenate([q[:, [0, 1, 2]], q[:, [0, 2, 3]]])
    nf = np.cross(X[F[:, 1]] - X[F[:, 0]], X[F[:, 2]] - X[F[:, 0]])
    if ((X[F].mean(1) - X.mean(0)) * nf).sum(1).mean() < 0:
        F = F[:, ::-1]
    l = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pied, axis=0), axis=1))]
    st = np.stack([np.broadcast_to(l, (rangs, n)), np.broadcast_to(t[:, None] * haut, (rangs, n))], -1).reshape(-1, 2)
    return Partie("col", X, F, st, aplatit(X, F, np.broadcast_to([0, 0, 1.0], (len(F), 3)), 1.0, np.full(len(F), .90)), {"pied": i[0], "bord": i[-1], "a": i[:, 0], "b": i[:, -1]})


def _jupe(T, ab, h):
    """Quatre panneaux d'un seul tenant : un secteur à plat, froncé sous la ceinture, fendu devant."""
    k = JUPE
    R0, L = k["rayon"], k["long"]
    tour = k["tour"] / R0
    nb = len(ab)
    psi = np.linspace(0, tour, nb)
    haut = np.column_stack([R0 * np.sin(psi), -R0 * np.cos(psi)])
    nl = int(round(L / h)) + 1
    r = np.linspace(R0, R0 + L, nl)
    # le croisement continue de biais : un bord avance de ce que l'autre recule
    biais = np.interp(r - R0, [0, L], [0, 4.0])
    ga = np.column_stack([r * np.sin(-biais / r), -r * np.cos(-biais / r)])
    dr = np.column_stack([r * np.sin(tour - biais / r), -r * np.cos(tour - biais / r)])
    no = int(round((R0 + L) * tour / h)) + 1
    po = np.linspace(-biais[-1] / r[-1], tour - biais[-1] / r[-1], no)
    bas = np.column_stack([r[-1] * np.sin(po), -r[-1] * np.cos(po)])
    c = np.vstack([haut, dr[1:], bas[::-1][1:], ga[::-1][1:-1]])
    P, F = maille(c, h)
    i_d = np.r_[nb - 1, nb + np.arange(nl - 1)]
    i_o = np.r_[i_d[-1], i_d[-1] + 1 + np.arange(no - 1)][::-1]
    i_g = np.r_[0, (i_o[0] + 1 + np.arange(nl - 2))[::-1], i_o[0]]
    rr = np.linalg.norm(P, axis=1)
    ps = np.arctan2(P[:, 0], -P[:, 1])
    a = ps / tour * 2 * np.pi + ab[0]
    z = T.z0 - (rr - R0) * .985
    # autour des hanches : une ellipse qui s'ouvre vers le bas
    w = rr - R0
    X = np.column_stack([(17.2 + .17 * w) * np.sin(a), T.yc(z) - .3 - (12.6 + .17 * w) * np.cos(a), z])
    haut3 = T.pose(ab, np.zeros(nb), JEU)
    X[:nb] = haut3
    nf = np.cross(X[F[:, 1]] - X[F[:, 0]], X[F[:, 2]] - X[F[:, 0]])
    cen = X[F].mean(1) * [1, 1, 0]
    if (cen * nf).sum(1).mean() < 0:
        F = F[:, ::-1]
    m = int(round(k["fente"] / h)) + 1
    st = np.column_stack([ps * (R0 + .5 * L), rr - R0])
    return Partie("jupe", X, F, st, P[F], {"ceinture": np.arange(nb), "fente_a": i_g[:m], "fente_b": i_d[:m], "ourlet": i_o, "devant_a": i_g, "devant_b": i_d})


def vetement(A, etoffe=MATELASSE):
    v = Vetement(A.x, A.f, None, etoffe=etoffe, coins=A.coins)
    v.partie, v.st = A.partie, A.st
    return v


def tombe(A, obstacle, secondes=(1.2, .8), dit=None):
    """Simule la tunique sous sa ceinture, maille large puis fine."""
    v = vetement(A)
    L = A.liens
    zt = A.torse.z0
    serre = np.unique(L["torse", "bas"])
    # sous la ceinture l'étoffe est tenue contre le corps
    ceint = np.flatnonzero(np.abs(v.x[:, 2] - zt) < 1.3)
    ceint = np.union1d(ceint[np.hypot(v.x[ceint, 0], v.x[ceint, 1]) < 24], serre)
    cible = v.x[ceint].copy()
    d, g = obstacle.lit(cible)
    cible -= g * (d - .55)[:, None]
    v.attache(ceint, cible, 1e-7)
    for c in "lr":
        p = np.unique(L["manche_" + c, "poignet"])
        q = v.x[p].copy()
        d, g = obstacle.lit(q)
        v.attache(p, q - g * (d - .5)[:, None], 1e-7)
    v.attache(np.unique(L["col", "pied"]), None, 2e-5)
    v.attache(np.unique(L["col", "bord"]), None, 2e-5)
    v.simule(obstacle, secondes[0])
    if dit:
        dit("maille large")
    at, gros = v.attaches, v
    f = v.affine()
    f.partie = np.tile(gros.partie, 4)
    q = gros.st
    mab, mbc, mca = .5 * (q[:, 0] + q[:, 1]), .5 * (q[:, 1] + q[:, 2]), .5 * (q[:, 2] + q[:, 0])
    f.st = np.concatenate([np.stack(z, 1) for z in ((q[:, 0], mab, mca), (mab, q[:, 1], mbc), (mca, mbc, q[:, 2]), (mab, mbc, mca))])
    f.etoffe = dataclasses.replace(gros.etoffe, soi=.7, pli=gros.etoffe.pli * .5)
    f.attaches = at
    f.simule(obstacle, secondes[1])
    if dit:
        dit("maille fine")
    return f


__all__ = ["taille", "vetement", "tombe", "TAILLE", "JEU", "croise", "echantillonne"]
