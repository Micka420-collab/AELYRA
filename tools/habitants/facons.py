"""Façons : ce qui sépare un vêtement coupé d'un vêtement fini.

Cols montés, pattes de boutons, lacets, poignets, poches, bretelles, agrafes, franges, trépointes : chaque geste du
tailleur est une fonction. Ce qui a de l'épaisseur devient une couche de plus, cuite avec le reste de la tenue ; ce qui
n'est qu'un fil, un bouton ou une corde attend que tout soit en place, puis se coud avec le `Mercier`.
"""
from __future__ import annotations

import numpy as np
from scipy.ndimage import gaussian_filter, gaussian_filter1d
from scipy.spatial import ConvexHull

from . import formes
from .formes import Coque, nappe
from .garnitures import Assise, decale, suit
from .maille import Couche
from .squelette import NOMS, RANG, unitaire
from .vestiaire import rayon_libre

LIN = (0.60, 0.53, 0.40)
POIX = (0.16, 0.10, 0.055)
BRUN = (0.20, 0.115, 0.060)
NOIR = (0.045, 0.038, 0.032)
ECRU = (0.55, 0.47, 0.33)


def eclaircit(c, k=0.35):
    return tuple(float(x) * (1 - k) + k * y for x, y in zip(c, (0.62, 0.55, 0.43)))


def fonce(c, k=0.5):
    return tuple(float(x) * k for x in c)


def soude(q: Coque, w) -> np.ndarray:
    """Valeurs par point de la coque → par point soudé, dans l'ordre de `de_coque`."""
    return w[np.unique(np.round(q.x, 4), axis=0, return_index=True)[1]]


def nappe_vers(nom, P, N, ferme_u=False) -> Coque:
    """Nappe dont l'endroit regarde vers N (mêmes dimensions que P)."""
    du, dv = np.gradient(P, axis=0), np.gradient(P, axis=1)
    return nappe(nom, P, ferme_u=ferme_u, retourne=bool((np.cross(du, dv) * N).sum() < 0))


def le_long(l, s) -> np.ndarray:
    """Points d'une ligne brisée aux abscisses `s` (cm)."""
    l = np.asarray(l, float)
    a = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(l, axis=0), axis=1))])
    return np.column_stack([np.interp(s, a, l[:, k]) for k in range(l.shape[1])])


def chemin(a: Assise, piece: str, noms, dedans=0.0, debut=0.0, fin=0.0) -> np.ndarray:
    """Plusieurs côtés d'une pièce à la suite, ramenés vers l'intérieur."""
    p = a.o.par_nom[piece]
    l = [np.asarray(p.cote(n), float) for n in noms]
    l = np.concatenate([l[0]] + [x[1:] for x in l[1:]])
    q = np.concatenate([np.asarray(x, float)[:-1] for _, x in p.cotes])
    s = np.sign((q[:, 0] * np.roll(q[:, 1], -1) - np.roll(q[:, 0], -1) * q[:, 1]).sum())
    l = suit(l, 0.8)
    l = decale(l, dedans * s)
    t = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(l, axis=0), axis=1))])
    return le_long(l, np.linspace(debut, t[-1] - fin, max(int((t[-1] - debut - fin) / 0.8), 2)))


# ---- pièces rapportées -------------------------------------------------------------------------------------------
def _plan_souple(P, t) -> np.ndarray:
    """Une pièce solide n'épouse pas chaque pli : `t` = 1 la tend sur sa courbe d'ensemble (un paraboloïde), 0 la laisse suivre."""
    u, v = np.meshgrid(np.linspace(-1, 1, P.shape[0]), np.linspace(-1, 1, P.shape[1]), indexing="ij")
    A = np.stack([np.ones(u.size), u.ravel(), v.ravel(), u.ravel() ** 2, (u * v).ravel(), v.ravel() ** 2], 1)
    B = P.reshape(-1, 3)
    return P * (1 - t) + t * (A @ np.linalg.lstsq(A, B, rcond=None)[0]).reshape(P.shape)


def patte(e, a: Assise, style, pieces, uv, ep=0.16, leve=0.10, lisse=1.0, bombe=0.0, tend=0.0, nom="patte") -> Assise:
    """Une bande d'étoffe ou de cuir posée sur une autre. `uv` (nu, nv, 2) : sa grille dans le patron qui la porte ; `pieces` : une par colonne.

    Renvoie l'assise de la pièce posée : ses centimètres partent du coin (u = 0, v = 0), lisière comprise.
    """
    nu, nv = uv.shape[:2]
    if isinstance(pieces, (str, int)):
        pieces = [pieces] * nu
    P, N, W = np.zeros((nu, nv, 3)), np.zeros((nu, nv, 3)), np.zeros((nu, nv, len(NOMS)))
    for i, q in enumerate(pieces):
        P[i], N[i], _, _ = a.repere(q, uv[i], 12)
        s, b, _ = a.ancre(q, uv[i])
        W[i] = a.poids(s, b)
    k = (min(lisse, nu / 4), min(lisse, nv / 4), 0)
    P, N = gaussian_filter(P, k, mode="nearest"), unitaire(gaussian_filter(N, k, mode="nearest"))
    if tend:
        P, N = _plan_souple(P, tend), unitaire(_plan_souple(N, tend))
    X = P + N * (leve + ep)
    for _ in range(12):
        m = np.clip(leve + ep - e.champ.lit(X.reshape(-1, 3)).reshape(nu, nv), 0, 0.5)
        if m.max() < 0.01:
            break
        X = X + gaussian_filter(m, (0.6, 0.6), mode="nearest")[..., None] * N
    if bombe:
        x, y = np.linspace(-1, 1, nu)[:, None], np.linspace(-1, 1, nv)[None]
        X = X + (bombe * (1 - x ** 4) * (1 - y ** 4) * np.linspace(1.0, 0.7, nv)[None])[..., None] * N
    g = ((1, 1), (1, 1), (0, 0))
    X, N, W = (np.pad(q, g, mode="edge") for q in (X, N, W))
    bord = np.ones(X.shape[:2], bool)
    bord[1:-1, 1:-1] = False
    X[bord] -= N[bord] * (ep + leve * 1.1)
    if tend:                                                    # la lisière, elle, est cousue : elle descend jusqu'à l'étoffe
        X[bord] -= N[bord] * np.clip(e.champ.lit(X[bord]) - 0.04, 0, 2.2)[:, None]
    return e.assise(e.monte(nappe_vers(nom, X, N), style, W.reshape(-1, len(NOMS)), ep=0.05))


def rectangle(u0, u1, v0, v1, pas=1.1) -> np.ndarray:
    nu, nv = max(int(np.ceil((u1 - u0) / pas)), 2) + 1, max(int(np.ceil((v1 - v0) / pas)), 2) + 1
    return np.stack(np.meshgrid(np.linspace(u0, u1, nu), np.linspace(v0, v1, nv), indexing="ij"), -1)


def surpique(M, a: Assise, nom="avant", teinte=LIN, d=0.55, cotes="gdhb", h=0.02, large=None):
    """Une couture tout autour d'une pièce posée, à `d` cm du bord. `cotes` : gauche, droite, haut, bas."""
    U, V = a.taille[0]
    for k, l in (("g", [(d, V - d), (d, d)]), ("d", [(U - d, d), (U - d, V - d)]), ("h", [(U - d, V - d), (d, V - d)]), ("b", [(d, d), (U - d, d)])):
        if k in cotes:
            M.bande(a, 0, np.array(l), nom, teinte, h=h, large=large)


# ---- encolures -----------------------------------------------------------------------------------------------------
def tour_du_cou(c: Couche, o):
    """Points soudés de l'encolure, du devant gauche au devant droit par la nuque ; (indices, fermée)."""
    n = o.par_nom
    if "pelerine" in n:
        return o.bord("pelerine", "cou")[::-1], False
    d = o.bord("dos", "cou")[::-1]
    if "devant_l" in n:
        l = [o.bord("devant_l", "cou")[::-1], d, o.bord("devant_r", "cou")]
    elif "cou_p" in dict(n["devant"].cotes):
        l = [o.bord("devant", "cou_p")[::-1], d, o.bord("devant", "cou_n")[::-1]]
    else:
        return np.concatenate([o.bord("devant", "cou")[::-1][:-1], d[:-1]]), True
    return np.concatenate([l[0]] + [x[1:] for x in l[1:]]), False


def col(e, c: Couche, o, style, saute=0, clos=False, **k) -> Assise:
    """Monte un col sur l'encolure de `c`. `saute` : points laissés à chaque bout ; `clos` : une collerette qui fait tout le tour."""
    i, ferme = tour_du_cou(c, o)
    if clos and not ferme:
        raise ValueError("une collerette close demande une encolure fermée")
    if clos:                                                    # sa couture passe sur la nuque
        i = np.roll(i, -int(np.argmax(c.x[i][:, 1])))
        i = np.append(i, i[0])
    elif ferme:                                                 # une encolure ronde s'ouvre devant
        j = int(np.argmin(c.x[i][:, 1]))
        i = np.roll(i, -j)
        saute = max(saute, 1)
    i = i[saute:len(i) - saute] if saute else i
    p = c.x[i]
    q, h, rg = formes.col(p, e.m, e.champ, clos=clos, **k)
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
    f = np.interp(rg, s / s[-1], np.arange(len(i)))
    b = np.minimum(f.astype(int), len(i) - 2)
    w = c.os[i[b]] * (1 - (f - b))[:, None] + c.os[i[b + 1]] * (f - b)[:, None]
    h = 0.35 * np.clip(h, 0, 1)[:, None]
    cc = e.monte(q, style, w * (1 - h) + e.peseur.pese(q.x, "epaules", 16) * h, ep=0.05)
    return e.assise(cc)


def col_roule(e, c: Couche, o, style, haut=3.2, ep=0.5, cotes=62) -> Assise:
    """Bord-côte d'un tricot : il monte, se retourne et redescend."""
    i, ferme = tour_du_cou(c, o)
    if not ferme:
        raise ValueError("un col roulé demande une encolure fermée")
    from .patrons import repartit
    p = c.x[i]
    r = gaussian_filter1d(repartit(np.concatenate([p, p[:1]]), 124)[:-1], 2.0, axis=0, mode="wrap")
    m = e.m
    c0, c1 = m.os("neck_01"), m.os("head")
    n = len(r)
    cote = 0.07 * np.cos(np.arange(n) * 2 * np.pi * cotes / n)

    def rang(t, plus):
        zz = r[:, 2] + haut * t
        cen = c0 + (c1 - c0) * ((zz - c0[2]) / (c1[2] - c0[2]))[:, None]
        d = (r - cen) * [1, 1, 0]
        rb = np.linalg.norm(d, axis=1)
        d = d / rb[:, None]
        rn = gaussian_filter1d(rayon_libre(e.champ, cen, d, 0.25, 15.0), 2.0, mode="wrap")
        rr = np.maximum(rn + np.clip(rb - rn, 0, 3) * (1 - t) ** 2, rn)
        return cen * [1, 1, 0] + zz[:, None] * [0, 0, 1.0] + d * (rr + plus + cote)[:, None]

    q = [rang(-0.10, ep * 0.6), rang(0.0, ep * 1.3), rang(0.15, ep * 1.75), rang(0.45, ep * 1.8), rang(0.75, ep * 1.7), rang(0.95, ep * 1.3), rang(1.03, ep * 0.6), rang(0.98, 0.0), rang(0.75, -0.05), rang(0.4, -0.05)]
    k = nappe("col", np.stack(q, 1), ferme_u=True)
    from scipy.spatial import cKDTree
    w = c.os[i[cKDTree(p).query(k.x)[1]]]
    return e.assise(e.monte(k, style, 0.75 * w + 0.25 * e.peseur.pese(k.x, "epaules", 16), ep=0.05))


# ---- fermetures ------------------------------------------------------------------------------------------------------
def boutonnage(e, a: Assise, style, piece, haut, long_, nombre, bouton="bouton_os", large=3.0, u=0.0, fil=LIN, r=0.62, libre=0):
    """Patte de boutonnage au milieu d'une pièce. `haut` : hauteur du haut de la patte ; `libre` : boutons du haut restés ouverts."""
    q = patte(e, a, style, piece, rectangle(u - large / 2, u + large / 2, haut - long_, haut), nom="patte")

    def coudre(M):
        U, V = q.taille[0]
        surpique(M, q, "avant", eclaircit(fil, 0.1))
        for v in np.linspace(V - 1.7, 1.9, nombre):
            M.case(q, 0, np.array([U / 2 + 0.35, v]), "boutonniere", eclaircit(fil, 0.0), taille=0.85, h=0.02)
            M.bouton(q, 0, np.array([U / 2, v + M.g.normal(0, 0.05)]), bouton, r=r)

    e.apres.append(coudre)
    return q


def rangee(e, a: Assise, piece, u, vs, bouton, r=0.75, ouvre=0.9, fil=LIN):
    """Des boutons cousus à même l'étoffe, avec ou sans leur boutonnière."""
    def coudre(M):
        for v in vs:
            if ouvre:
                M.case(a, piece, np.array([u + ouvre * 0.3, v]), "boutonniere", fil, taille=ouvre, h=0.03)
            M.bouton(a, piece, np.array([u, v + M.g.normal(0, 0.08)]), bouton, r=r)

    e.apres.append(coudre)


def lacage(e, a: Assise, gauche, droite, vs, teinte=BRUN, rayon=0.14, bouts=(11.0, 9.0), oeillet="oeillet_fil", fil=LIN):
    """Un lacet croisé entre deux bords. `gauche`, `droite` : (pièce, u) ; `vs` : hauteurs des œillets, du bas vers le haut."""
    def coudre(M):
        L, R = ([(p, np.array([u, v])) for v in vs] for p, u in (gauche, droite))
        for p, q in L + R:
            M.case(a, p, q, oeillet, fil if oeillet == "oeillet_fil" else (1, 1, 1), taille=0.8, h=0.03, maille=2)
        M.lacet(a, [L[0], R[0]], rayon, teinte)
        for s in (0, 1):
            M.lacet(a, [(L if (k + s) % 2 else R)[k] for k in range(len(vs))], rayon, teinte)
        for k, (pt, l) in enumerate(zip((L[-1], R[-1]), bouts)):
            noeud = M.g.normal(0, 0.1)
            pendant(M, e, a, pt[0], pt[1], l, rayon, teinte, cote=(0.6 if k else -0.6) + noeud)

    e.apres.append(coudre)


def pendant(M, e, a, piece, uv, long_, rayon, teinte, cote=0.0, nom="cordon", bout=True, pas=1.1):
    """Un brin qui part de l'étoffe et pend, sans rien traverser."""
    p, n, _, _ = a.repere(piece, uv, 8)
    lat = unitaire(np.cross([0, 0, 1.0], n[0] * [1, 1, 0.0]))
    s = np.linspace(0, long_, max(int(long_ / pas), 4))
    q = p[0] + n[0] * 0.15 + (cote * np.sin(np.clip(s / 4.0, 0, 1.5)))[:, None] * lat - s[:, None] * [0, 0, 1.0] + (0.25 * np.sin(s * 0.55))[:, None] * lat
    h = unitaire(n[0] * [1, 1, 0.0])
    for _ in range(40):
        d = e.champ.lit(q) < rayon + 0.10
        if not d.any():
            break
        q[d] += 0.25 * h
    q = gaussian_filter1d(q, 1.0, axis=0, mode="nearest")
    q[0] = p[0]
    M.pend(a, piece, uv, q - p[0] - n[0] * 0.12, rayon, teinte, nom, seg=5)
    if bout:                                                    # un nœud au bout, pour qu'il ne s'effiloche pas
        M.pend(a, piece, uv, q[-1] - p[0] - n[0] * 0.12 + np.array([[0, 0, 0.35], [0, 0, 0.1], [0, 0, -0.25]]), np.array([rayon * 1.2, rayon * 2.1, rayon * 1.0]), teinte, nom, seg=6)


def croisure(e, a: Assise, style, vs, bas, haut, bouton="bouton_corne", fil=LIN, r=0.72):
    """Un devant passe sur l'autre : la bande part du pan gauche, traverse l'ouverture et se boutonne sur le droit."""
    nv = max(int((haut - bas) / 1.1), 6)
    v = np.linspace(bas, haut, nv + 1)
    col_ = [("devant_r", -2.9), ("devant_r", -1.7), ("devant_r", -0.9), ("devant_l", 0.9), ("devant_l", 1.7)]
    uv = np.stack([np.column_stack([np.full(len(v), u), v]) for _, u in col_])
    q = patte(e, a, style, [p for p, _ in col_], uv, ep=0.20, leve=0.06, lisse=0.8, nom="patte")

    def coudre(M):
        surpique(M, q, "sellier", fil, d=0.5, h=0.02, large=0.5, cotes="ghb")
        for z in vs:
            p = np.array([1.75, z - bas + 0.25])
            M.case(q, 0, p - [0.35, 0], "boutonniere", fil, taille=0.95, h=0.02)
            M.bouton(q, 0, p + [0, M.g.normal(0, 0.06)], bouton, r=r)

    e.apres.append(coudre)
    return q


def brandebourgs(e, a: Assise, vs, teinte=BRUN, bois="bois"):
    """Bûchettes de bois et boucles de corde : elles ferment le manteau même quand les doigts sont gelés."""
    def coudre(M):
        for z in vs:
            for s, p in ((1, "devant_l"), (-1, "devant_r")):
                M.case(a, p, np.array([s * 4.55, z]), "patte_cuir", teinte, angle=0.0 if s > 0 else 180.0, taille=1.1, h=0.06, gros=True)
            M.olive(a, "devant_l", np.array([2.1, z]), long_=3.4, r=0.52, matiere=bois, h=0.10, angle=90 + M.g.normal(0, 7), pointu=0.55)
            for d in (0.42, -0.42):                             # la boucle fait le tour de la bûchette
                M.lacet(a, [("devant_r", np.array([-3.6, z + d * 1.14])), ("devant_r", np.array([-1.2, z + d])), ("devant_l", np.array([1.5, z + d * 1.1])), ("devant_l", np.array([2.75, z + d * 0.45]))], 0.15, fonce(teinte, 0.9), h=0.22)
                M.lacet(a, [("devant_l", np.array([2.1, z + d * 0.25])), ("devant_l", np.array([3.6, z + d * 1.14]))], 0.15, fonce(teinte, 0.9), h=0.15)

    e.apres.append(coudre)


def corsage(e, a: Assise, style, piece, haut, bas, robe, large=(7.5, 5.0), fil=LIN):
    """Pièce d'estomac lacée sur le devant d'une robe : large en haut, étroite à la taille."""
    n = max(int((haut - bas) / 1.2), 6)
    v = np.linspace(bas, haut, n + 1)
    dem = np.interp(v, [bas, haut], [large[1] / 2, large[0] / 2])
    uv = np.stack([np.column_stack([k * dem, v]) for k in np.linspace(-1, 1, 7)])
    q = patte(e, a, style, piece, uv, ep=0.14, leve=0.06, nom="corsage")
    vs = np.linspace(0.06, 0.94, max(int((haut - bas) / 2.7), 4))

    def coudre(M):
        surpique(M, q, "sellier", eclaircit(robe["teinte"], 0.35), d=0.45, h=0.02, large=0.5)
        U, V = q.taille[0]
        L, R = ([(0, np.array([U / 2 + s * (np.interp(t, [0, 1], [large[1] / 2, large[0] / 2]) - 1.1), V * t])) for t in vs] for s in (-1, 1))
        for p, x in L + R:
            M.case(q, p, x, "oeillet_fil", fil, taille=0.75, h=0.03, maille=2)
        M.lacet(q, [L[0], R[0]], 0.13, BRUN)
        for s in (0, 1):
            M.lacet(q, [(L if (k + s) % 2 else R)[k] for k in range(len(vs))], 0.13, BRUN)
        for k, (p, l) in enumerate(((L[-1], 8.0), (R[-1], 6.5))):
            pendant(M, e, q, p[0], p[1], l, 0.13, BRUN, cote=0.9 if k else -0.9)

    e.apres.append(coudre)
    return q


# ---- manches ----------------------------------------------------------------------------------------------------------------
def poignets(e, style, large=3.6, bouton="bouton_os", fil=LIN, au_bout=1.0, serre=True, ep=0.20, leve=0.10, revers=False):
    """Poignet rapporté et son bouton, ou revers de manche."""
    for s in "lr":
        q = formes.manchette(e.m, e.champ, s, large=large, ep=ep, au_bout=au_bout, leve=leve, serre=serre)
        w = e.peseur.pese(q.x, f"manche_{s}", 16)
        c = e.monte(q, style, w, ep=0.05, lisse=3)
        a = e.assise(c)
        rg = 14                                                  # rangs de la manchette, voir formes.manchette
        v = lambda j: float(q.uv[j, 1] - q.uv[:, 1].min())
        U = float(np.ptp(q.uv[:, 0]))

        def coudre(M, a=a, v=v, U=U, s=s, rg=rg):
            for j, d in ((4, 0.30), (8, -0.05)):
                M.bande(a, 0, np.array([(0.05, v(j) + d), (U - 0.05, v(j) + d)]), "sellier" if revers else "avant", fil, h=0.02)
            if bouton:
                # le bouton ferme le poignet du côté du petit doigt
                for k in ((0.0,) if not revers else (-1.3, 1.3)):
                    M.bouton(a, 0, np.array([U * (0.62 if s == "l" else 0.38) + k, v(6)]), bouton, r=0.5 if not revers else 0.7)

        e.apres.append(coudre)


# ---- poches, pièces et reprises ------------------------------------------------------------------------------------------
def poche(e, a: Assise, style, piece, centre, large=12.0, haut=12.5, rabat=0.0, bouton=None, fil=LIN, bombe=0.5):
    u, v = centre
    q = patte(e, a, style, piece, rectangle(u - large / 2, u + large / 2, v - haut / 2, v + haut / 2, 1.4), bombe=bombe, tend=0.8, nom="poche")
    r = None
    if rabat:
        r = patte(e, a, style, piece, rectangle(u - large / 2 - 0.4, u + large / 2 + 0.4, v + haut / 2 - rabat, v + haut / 2 + 1.0, 1.3), leve=0.30 + bombe * 0.8, tend=0.8, nom="rabat")

    def coudre(M):
        surpique(M, q, "avant", fil, cotes="gdb")
        U, V = q.taille[0]
        M.bande(q, 0, np.array([(U - 0.2, V - 1.6), (0.2, V - 1.6)]), "avant", fil, h=0.02)
        for x in (0.7, U - 0.7):                                # points d'arrêt aux deux coins, là où la poche s'arrache
            M.bande(q, 0, np.array([(x - 0.5, V - 0.55), (x + 0.5, V - 0.55)]), "surjet", fil, h=0.03, pas=0.6)
        if r is not None:
            surpique(M, r, "avant", fil, cotes="gdb")
            if bouton:
                U, V = r.taille[0]
                M.bouton(r, 0, np.array([U / 2, 1.3]), bouton, r=0.7)

    e.apres.append(coudre)


def rapiece(e, a: Assise, style, piece, centre, large=10.0, haut=11.0, fil=LIN, point="surjet", graine=0):
    """Une pièce cousue sur l'usure, un peu de travers."""
    g = np.random.default_rng(graine + 5)
    uv = rectangle(-large / 2, large / 2, -haut / 2, haut / 2, 1.3)
    w = np.radians(g.normal(0, 5))
    k = 1 + 0.05 * np.sin(2.3 * uv[..., 1:2] + g.uniform(0, 6))
    uv = (uv * np.concatenate([k, 1 + 0 * k], -1)) @ np.array([[np.cos(w), np.sin(w)], [-np.sin(w), np.cos(w)]]) + centre
    q = patte(e, a, style, piece, uv, ep=0.10, leve=0.05, nom="piece")
    e.apres.append(lambda M: surpique(M, q, point, fil, d=0.45, h=0.03))


def reprise(e, a: Assise, piece, centre, teinte, taille=1.0, k=None):
    def coudre(M):
        n = int(M.g.integers(0, 3)) if k is None else k
        M.case(a, piece, np.asarray(centre, float), f"reprise{n}", teinte, angle=M.g.normal(0, 8), taille=taille, h=0.03)

    e.apres.append(coudre)


def galon(e, a: Assise, style):
    """La vague d'Oréa n'est plus seulement teinte : elle est brodée, point par point, sur la teinture."""
    def coudre(M):
        for nom, p in a.o.par_nom.items():
            if nom.startswith("manche") or "ourlet" not in dict(p.cotes):
                continue
            l = a.cote(nom, "ourlet", dedans=3.0, bouts=0.4)
            M.bande(a, nom, l, "vague", eclaircit(style.get("teinte2") or style["teinte"], 0.25), large=3.5, h=0.03, echelle=1.125, pas=1.8, phase=lambda q: q[:, 0])

    e.apres.append(coudre)


# ---- cordons tendus : bretelles -------------------------------------------------------------------------------------------
def tendu(champ, depart, arrivee, passe, ecart=0.25, n=60, tours=420) -> np.ndarray:
    """Le plus court chemin posé sur le corps entre deux points, en partant du tracé `passe`."""
    l = np.concatenate([[depart], passe, [arrivee]])
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(l, axis=0), axis=1))])
    x = np.column_stack([np.interp(np.linspace(0, s[-1], n), s, l[:, k]) for k in range(3)])
    for i in range(tours):
        x[1:-1] += 0.48 * (0.5 * (x[:-2] + x[2:]) - x[1:-1])
        e = champ.lit(x)
        d = e < ecart
        d[[0, -1]] = False
        if d.any():
            x[d] += np.clip(ecart - e[d], 0, 0.6)[:, None] * champ.pente(x[d])
    return x


def sangle(e, x, style, w, large=2.0, ep=0.2, leve=0.05, nom="bretelle") -> Assise:
    """Une bande plate le long d'un chemin posé sur le corps. Abscisse en u, largeur en v."""
    n = unitaire(gaussian_filter1d(e.champ.pente(x), 2.0, axis=0, mode="nearest"))
    t = unitaire(np.gradient(x, axis=0))
    n = unitaire(n - (n * t).sum(1, keepdims=True) * t)
    la = np.cross(n, t)
    k = large / 2
    prof = [(-k, 0.0), (-k, ep * 0.8), (-k * 0.85, ep), (0.0, ep * 1.05), (k * 0.85, ep), (k, ep * 0.8), (k, 0.0)]
    p = np.stack([x + la * u + n * (leve + h) for u, h in prof], 1)
    c = e.monte(nappe(nom, p), style, np.repeat(w, len(prof), 0), ep=0.05)
    return e.assise(c)


def bretelle_cou(e, a: Assise, style, piece, coin, large=2.0, attache="bouton_os", fil=LIN):
    """La bretelle d'une bavette passe derrière le cou. `coin` : (u, v) du coin gauche dans le patron, l'autre en miroir."""
    u, v = coin
    p, n, _, _ = a.repere(piece, np.array([(u, v), (-u, v)]), 8)
    p = p + 0.25 * n
    cou = e.m.os("neck_01")
    L = lambda s: np.array([[s * 11.0, cou[1] - 7.0, cou[2] - 2.0], [s * 9.5, cou[1] + 2.0, cou[2] + 2.5]])
    nuque = np.array([[0.0, cou[1] + 9.0, cou[2] + 1.0]])
    x = tendu(e.champ, p[0], p[1], np.concatenate([L(1), nuque, L(-1)[::-1]]), n=84)
    s, b, _ = a.ancre(piece, np.array([(u, v), (-u, v)]))
    we = a.poids(s, b)
    w = e.peseur.pese(x, "epaules", 20)
    ab = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(x, axis=0), axis=1))])
    for k, d in ((0, ab), (1, ab[-1] - ab)):
        m = np.clip(1 - d / 12.0, 0, 1)[:, None]
        w = w * (1 - m) + we[k] * m
    q = sangle(e, x, style, w, large)

    def coudre(M):
        U, V = q.taille[0]
        for y in (0.45, V - 0.45):
            M.bande(q, 0, np.array([(0.2, y), (U - 0.2, y)]), "avant", fil, h=0.02, pas=2.2)
        for x_ in (1.1, U - 1.1):
            if attache == "anneau":
                M.anneau(q, 0, np.array([x_, V / 2]), R=1.25, r=0.17, matiere="laiton", h=0.02)
            else:
                M.bouton(q, 0, np.array([x_, V / 2]), attache, r=0.7)

    e.apres.append(coudre)
    return q


# ---- ceinture --------------------------------------------------------------------------------------------------------------
def enveloppe(r, th) -> np.ndarray:
    """Rayon de l'enveloppe convexe d'un tour donné par angle."""
    p = np.column_stack([r * np.sin(th), -r * np.cos(th)])
    h = p[ConvexHull(p).vertices]
    e = np.roll(h, -1, axis=0) - h
    nn = np.column_stack([e[:, 1], -e[:, 0]])
    nn /= np.linalg.norm(nn, axis=1, keepdims=True) + 1e-12
    o = (nn * h).sum(1)
    den = np.column_stack([np.sin(th), -np.cos(th)]) @ nn.T
    with np.errstate(divide="ignore", invalid="ignore"):
        return np.where(den > 1e-9, o / den, np.inf).min(1)


def ceinture(e, z, style, large=4.2, epais=0.38, incline=0.0, bout=17.0, metal="laiton", trous=5) -> Assise:
    """Ceinture de cuir bouclée devant : elle écrase l'étoffe, et l'étoffe la porte."""
    e.serre(z, large, incline)
    n = 96
    th = np.linspace(0, 2 * np.pi, n, endpoint=False)
    d = np.column_stack([np.sin(th), -np.cos(th), 0 * th])
    c = e.m.milieu(z)
    zz = z - incline * np.sin(th)
    hs = np.linspace(-large / 2, large / 2, 5)
    r = np.stack([enveloppe(rayon_libre(e.champ, np.column_stack([0 * th, 0 * th + c[1], zz + h]), d, 0.06, e.m.depart(z, d)), th) for h in hs])
    r = gaussian_filter1d(r, 1.2, axis=1, mode="wrap")
    b = (hs[:, None] * r).sum(0) / (hs ** 2).sum()                                                      # un cône, pas une vague
    droit = r.mean(0) + hs[:, None] * np.clip(b, -0.25, 0.25)
    r = droit + np.maximum(r - droit, 0).max(0)
    g = formes.ceinturon(c, r, zz, large, epais, bout)
    w = e.poids_dessous(g.x, z, large / 2 + 2.0)
    k = e.monte(g, style, w, ep=0.05, lisse=5)
    a = e.assise(k)
    cadre, ardillon = formes.boucle(c, r, zz, large, epais)
    rigide = e.poids_dessous(cadre, z, large / 2 + 2.0).mean(0)

    def coudre(M):
        U, V = a.taille[0]
        nrg = 9                                                                                         # rangs de la bande
        y = (g.uv[:nrg, 1] - g.uv[:nrg, 1].min())
        for j, dd in ((1, 0.45), (5, -0.45)):
            M.bande(a, 0, np.array([(0.1, y[j] + dd), (U - 0.1, y[j] + dd)]), "sellier", fonce(eclaircit(style["teinte"], 0.4), 0.9), h=0.015, pas=2.0)
        U1, V1 = a.taille[1]
        y1 = (g.uv[(n + 1) * nrg:(n + 1) * nrg + nrg, 1] - g.uv[(n + 1) * nrg, 1])
        for t in range(trous):
            M.case(a, 1, np.array([U1 * (0.30 + 0.13 * t), y1[3]]), "trou", h=0.01, maille=2)
        s, b_, _ = a.ancre(0, np.array([0.5, y[3]]))
        p = a.repere(0, np.array([0.5, y[3]]), 1)[0]
        for l, rr, m in ((cadre, 0.27, metal), (ardillon, 0.17, metal)):
            q = len(l)
            M.tube(a.rang, l, np.repeat(s, q, 0), np.repeat(b_, q, 0), rr, nom=m, seg=7, matiere=True, base=np.repeat(p, q, 0), w=np.repeat(rigide[None], q, 0))

    e.apres.append(coudre)
    return a


def taille_montee(e, z, style, large=3.2, ep=0.30, bouton="bouton_corne", angle=96.0, fil=LIN) -> Assise:
    """La ceinture d'étoffe d'une jupe froncée : elle couvre le haut des fronces, piquée deux fois, boutonnée sur le côté."""
    e.serre(z, large, reste=0.24, fondu=2.6)
    n = 84
    th = np.linspace(0, 2 * np.pi, n, endpoint=False)
    d = np.column_stack([np.sin(th), -np.cos(th), 0 * th])
    c = e.m.milieu(z)
    hs = np.array([-0.5, -0.44, 0.0, 0.44, 0.5]) * large
    r = np.stack([enveloppe(rayon_libre(e.champ, np.column_stack([0 * th, 0 * th + c[1], z + 0 * th + h]), d, 0.05, e.m.depart(z, d)), th) for h in hs[1:4]])
    r = gaussian_filter1d(r, 1.4, axis=1, mode="wrap")
    b = np.clip((hs[1:4, None] * r).sum(0) / (hs[1:4] ** 2).sum(), -0.30, 0.30)     # un cône, pas une vague
    droit = r.mean(0) + hs[:, None] * b
    droit += np.maximum(r - droit[1:4], 0).max(0)
    droit += np.array([0.02, ep, ep * 1.15, ep, 0.02])[:, None]                     # les deux bords rentrent sous la pliure
    P = (c + droit[..., None] * d + np.stack([0 * hs, 0 * hs, hs], -1)[:, None]).transpose(1, 0, 2)
    N = np.repeat(d[:, None], len(hs), 1)
    q = nappe_vers("taille", P, N, ferme_u=True)
    a = e.assise(e.monte(q, style, e.poids_dessous(q.x, z, large / 2 + 2.0), ep=0.05, lisse=5))

    def coudre(M):
        U, V = a.taille[0]
        ton = eclaircit(style["teinte"], 0.30)
        for v in (0.18, 0.82):
            M.bande(a, 0, np.array([(0.1, V * v), (U - 0.1, V * v)]), "avant", ton, h=0.02, pas=2.0)
        u = U * (angle % 360) / 360
        M.bande(a, 0, np.array([(u + 1.5, V * 0.10), (u + 1.5, V * 0.90)]), "avant", ton, h=0.02, pas=1.0)
        M.case(a, 0, np.array([u, V / 2]), "boutonniere", fil, h=0.02)
        M.bouton(a, 0, np.array([u, V / 2]), bouton, r=0.72)

    e.apres.append(coudre)
    return a


# ---- ce qui pend à la ceinture --------------------------------------------------------------------------------------------
def _dans_la_ceinture(e, c, lat, d, u, demi=1.5):
    """Ce que la ceinture ou la longe occupe devant le passant : (bas, haut, dehors) dans le repère (d, z)."""
    L = [k for k in e.couches if k.nom in ("ceinturon", "longe")]
    if not L:
        return None
    P = np.concatenate([k.x for k in L]) - c
    k = (np.abs(P @ lat - u) < demi) & (P @ d > 0) & (np.abs(P[:, 2]) < 5.0)
    if k.sum() < 4:
        return None
    return P[k, 2].min(), P[k, 2].max(), (P[k] @ d).max()


def besace(e, z, style, angle=-62.0, taille=(7.2, 3.1, 7.6), descend=12.5, ferme="bois", fil=LIN, outils=()) -> Assise:
    """Sacoche de cuir pendue à la ceinture par deux passants : corps à soufflet, rabat cousu au fil poissé, bûchette et ganse.

    `outils` : ce qui dépasse du sac (voir `_outil`).
    """
    a = np.radians(angle)
    d, lat, h = np.array([np.sin(a), -np.cos(a), 0.0]), -np.array([np.cos(a), np.sin(a), 0.0]), np.array([0, 0, 1.0])
    R = np.column_stack([lat, d, h])
    tx, ty, tz = taille
    c = e.m.milieu(z)
    bas = c - [0, 0, descend]
    U, V = np.meshgrid(np.linspace(-0.85, 0.85, 7) * tx, np.linspace(-0.9, 1.0, 9) * tz, indexing="ij")
    o = bas + U.ravel()[:, None] * lat + V.ravel()[:, None] * h
    r = rayon_libre(e.champ, o, np.repeat(d[None], len(o), 0), 0.25, 30.0)
    r = min(r.max(), np.median(r) + 2.0)
    porte = _dans_la_ceinture(e, c, lat, d, 0.0, tx)
    if porte is not None:                                       # elle pend droit sous la ceinture : c'est l'étoffe qui cède
        r = min(r, porte[2] + 1.6)
        e.presse(bas + r * d, R, (tx, tz))

    # le corps : plat contre la hanche, gonflé vers le bas, pincé sur les côtés par le soufflet
    sac = formes.boite("sac", (tx, ty, tz), 0.42, n=9)
    x = sac.x
    k = np.clip(x[:, 2] / tz, -1, 1)
    prof = lambda t: 0.98 - 0.30 * np.clip(t, 0, 1) ** 1.5 + 0.10 * np.clip(-t, 0, 1)                      # épaisseur selon la hauteur
    x[:, 1] *= prof(k) * np.where(x[:, 1] < 0, 0.80, 1.0)
    x[:, 0] *= 1 - 0.11 * np.clip(1 - (x[:, 1] / (0.8 * ty)) ** 2, 0, 1) * np.abs(x[:, 0] / tx) ** 10 + 0.03 * np.clip(-k, 0, 1)
    x += np.column_stack([0 * k, 0.10 * np.sin(x[:, 0] * 0.9 + 1.0) * np.cos(x[:, 2] * 0.7), 0 * k])        # le cuir a pris la forme de ce qu'il porte
    centre = bas + (r + 0.8 * ty) * d
    poids_h = e.peseur.pese((bas + r * d + tz * h)[None], "tronc", 24)
    w = 0.65 * poids_h + 0.35 * e.peseur.pans((bas + (r + ty) * d - 3.0 * h)[None], poids_h)
    fc = e.monte(sac.deplace(R, centre), style, np.repeat(w, len(x), 0), ep=0.05)

    # le rabat : du dos du sac, par-dessus, jusqu'aux deux tiers de la façade
    ep, long_ = 0.26, tz * 1.28
    face = lambda u, t: ty * prof(t) * np.clip(1 - np.abs(t) ** 4.76 - np.minimum(np.abs(u), 0.94) ** 4.76, 0.02, 1) ** 0.21
    nu, nv = 17, 20
    us, vs = np.linspace(-1, 1, nu), np.linspace(0, 1, nv)
    P = np.zeros((nu, nv, 3))
    for i, u in enumerate(us):
        q = [(-0.55 * ty, tz - 1.6), (-0.50 * ty, tz - 0.2), (-0.20 * ty, tz + 0.42), (0.25 * ty, tz + 0.36)]
        for t in np.linspace(0.86, 1 - long_ * (1 + 0.07 * (1 - u * u)) / tz, 12):
            q.append((face(u, t) + 0.30, t * tz))
        q = np.array(q)
        s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))])
        t = vs * s[-1]
        coin = np.clip((t - (s[-1] - 3.4)) / 3.4, 0, 1)
        P[i, :, 0] = u * (tx * 1.045 - 3.2 * (1 - np.sqrt(1 - coin ** 2)) * 0.9)
        P[i, :, 1], P[i, :, 2] = np.interp(t, s, q[:, 0]), np.interp(t, s, q[:, 1])
    P[..., 1] -= 0.35 * np.clip(np.abs(P[..., 0]) / tx - 0.9, 0, 1) / 0.145
    P = gaussian_filter(P, (0.5, 0.7, 0), mode="nearest")
    du, dv = np.gradient(P, axis=0), np.gradient(P, axis=1)
    N = unitaire(np.cross(du, dv))
    N = N * (1.0 if (N[nu // 2, -3] @ [0, 1, 0]) > 0 else -1.0)
    X, NN = (np.pad(q, ((1, 1), (1, 1), (0, 0)), mode="edge") for q in (P + ep * N, N))
    bord = np.ones(X.shape[:2], bool)
    bord[1:-1, 1:-1] = False
    X[bord] -= NN[bord] * (ep + 0.16)
    rabat = nappe_vers("rabat", X @ R.T + centre, NN @ R.T)
    fr = e.assise(e.monte(rabat, style, np.repeat(w, X.shape[0] * X.shape[1], 0), ep=0.05))
    LU, LV = fr.taille[0]

    # les deux passants : ils sortent de derrière la ceinture, tombent devant elle et se cousent sur le rabat
    passants, haut = [], centre + h * tz
    for u in (-0.56, 0.56):
        b = _dans_la_ceinture(e, c, lat, d, u * tx)
        zb, zh, hors = b if b is not None else (-1.0, 1.0, r)
        fond = max(rayon_libre(e.champ, (c + u * tx * lat + zh * h)[None], d[None], 0.15, 30.0)[0], hors - 2.2)
        tb = (haut - c) @ h
        q = np.array([(fond, zh - 0.9), (fond + 0.10, zh + 0.15), (0.5 * (fond + hors), zh + 0.55), (hors + 0.22, zh - 0.05), (hors + 0.34, 0.5 * (zh + zb)), (hors + 0.26, zb - 0.2),
                      (0.5 * (hors + r + 1.05 * ty) + 0.1, 0.5 * (zb + tb) + 0.3), (r + 1.02 * ty, tb + 0.80), (r + 1.42 * ty, tb + 0.30), (r + 1.62 * ty, tb - 0.75), (r + 1.72 * ty, tb - 2.3)])
        s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))])
        t = np.linspace(0, s[-1], 30)
        q = gaussian_filter1d(np.column_stack([np.interp(t, s, q[:, j]) for j in range(2)]), 1.1, axis=0, mode="nearest")
        l = c + u * tx * lat + q[:, :1] * d + q[:, 1:] * h
        loc = (l - centre) @ R                                   # sur le sac, le passant se couche sur le cuir du rabat
        k = loc[:, 2] < tz + 0.2
        loc[k, 1] = np.maximum(loc[k, 1], np.interp(loc[k, 2], P[nu // 4, ::-1, 2], P[nu // 4, ::-1, 1]) + ep + 0.04) if k.any() else loc[k, 1]
        l = centre + loc @ R.T
        pc = e.poids_dessous(l, z, 3.5)
        m = np.clip((l[:, 2] - haut[2]) / max((c[2] + zb) - haut[2], 0.8), 0, 1)[:, None]
        tg = unitaire(np.gradient(l, axis=0))
        nn = unitaire(np.cross(np.repeat(lat[None], len(l), 0), tg))
        nn = nn * np.sign((nn * d).sum(1).mean() or 1.0)
        kk, e2 = 1.05, 0.24
        profil = [(-kk, 0.0), (-kk, e2 * 0.8), (-kk * 0.85, e2), (0.0, e2 * 1.05), (kk * 0.85, e2), (kk, e2 * 0.8), (kk, 0.0)]
        p3 = np.stack([l + lat * f + nn * g_ for f, g_ in profil], 1)
        passants.append(e.assise(e.monte(nappe_vers("passant", p3, np.repeat(nn[:, None], len(profil), 1)), style, np.repeat(pc * m + w * (1 - m), len(profil), 0), ep=0.05)))

    def coudre(M):
        clair, sombre = fonce(eclaircit(style["teinte"], 0.45), 0.95), fonce(style["teinte"], 0.55)
        dd = 0.55
        tour = [(dd, 2.2), (dd, LV - 1.1), (1.3, LV - 0.62), (LU - 1.3, LV - 0.62), (LU - dd, LV - 1.1), (LU - dd, 2.2)]
        M.bande(fr, 0, suit(np.array(tour), 0.7, 60.0), "sellier", clair, h=0.02, pas=1.0)
        for q in passants:
            Lp, lp = q.taille[0]
            for y in (0.34, lp - 0.34):
                M.bande(q, 0, np.array([(3.0, y), (Lp - 0.3, y)]), "sellier", clair, h=0.02, pas=1.2)
            M.bande(q, 0, np.array([(Lp - 0.45, 0.35), (Lp - 0.45, lp - 0.35)]), "sellier", clair, h=0.02)
        # une bûchette passée dans une ganse : elle se ferme d'une main
        ctr = np.array([LU / 2, LV - 2.0])
        M.olive(fr, 0, ctr, long_=3.3, r=0.44, matiere=ferme, h=0.14, angle=0.0, pointu=0.45)
        p, n, u, v = fr.repere(0, ctr, 8)
        bas_ = -1.0 if v[0] @ h > 0 else 1.0
        for s in (-1, 1):
            t = np.linspace(0, 1, 9)
            ch = np.outer(s * 0.35 * np.sin(np.pi * np.clip(t * 1.1, 0, 1)) + s * 0.10, u[0]) + np.outer(t * 3.1 * bas_ - 0.3 * bas_, v[0]) + np.outer(0.35 * np.sin(np.pi * np.clip(t * 1.6, 0, 1)) + 0.05 - 0.28 * t, n[0])
            M.pend(fr, 0, ctr, ch, 0.13, sombre, seg=5)
        for s, l in ((0.35, 5.5), (-0.30, 4.2)):                 # les bouts de la ganse pendent
            pendant(M, e, fr, 0, np.array([LU / 2 + s, LV - 1.1]), l, 0.12, sombre, cote=0.25 * np.sign(s))

    e.apres.append(coudre)
    return fc


# ---- agrafes, châles et fichus -------------------------------------------------------------------------------------------------
def fibule(e, a: Assise, piece, uv, R=2.1, matiere="laiton", angle=25.0):
    """Broche en anneau ouvert, et son épingle qui traverse l'étoffe."""
    def coudre(M):
        M.anneau(a, piece, np.asarray(uv, float), R=R, r=0.26, matiere=matiere, h=0.10, coupe=0.5, angle=angle - 90)
        M.olive(a, piece, np.asarray(uv, float), long_=R * 2.9, r=0.14, matiere=matiere, h=0.42, angle=angle, pointu=0.25, seg=6)
        for s in (-1, 1):                                       # deux boules au bout de l'anneau ouvert
            w = np.radians(angle - 90) + s * 0.30
            M.olive(a, piece, np.asarray(uv, float) + R * np.array([np.cos(w), np.sin(w)]), long_=0.95, r=0.42, matiere=matiere, h=0.08, pointu=1.0, seg=8, n=7)

    e.apres.append(coudre)


def agrafe_cape(e, a: Assise, teinte=BRUN, matiere="os"):
    """Deux disques d'os et un cordon double ferment la pèlerine sous le cou."""
    o = a.o
    p = o.par_nom["pelerine"]
    g, d = np.asarray(p.cote("n"), float), np.asarray(p.cote("p"), float)[::-1]                          # du cou vers l'ourlet
    pts = []
    for l in (g, d):
        u = unitaire(l[-1] - l[0])
        s = 1.0 if l is g else -1.0
        pts.append(l[0] + u * 2.6 + 1.7 * s * np.array([-u[1], u[0]]))

    def coudre(M):
        for q in pts:
            M.bouton(a, "pelerine", q, "bouton_" + matiere, r=1.25, h=0.15, seg=18)
        for dz in (0.35, -0.35):
            M.lacet(a, [("pelerine", pts[0] + [0, dz]), ("pelerine", pts[1] + [0, dz])], 0.17, teinte, h=0.35, mou=0.8)

    e.apres.append(coudre)


def frange_de(e, a: Assise, piece, cotes, nom="frange", teinte=ECRU, long_=6.5, dedans=0.3):
    def coudre(M):
        M.frange(a, piece, chemin(a, piece, cotes, dedans), nom, teinte, long_, e.champ)

    e.apres.append(coudre)


def noeud_fichu(e, style, tete, long_=(13.0, 10.0), large=5.0):
    """Le nœud d'un fichu sur la nuque, et ses deux pans."""
    zc = tete[:, 2].max() - 11.5
    o0 = np.array([0.0, tete[:, 1].max() - 4.0, zc - 7.5])
    d = np.array([0.0, 1.0, 0.0])
    o = o0 + (rayon_libre(e.champ, o0[None], d[None], 0.5, 18.0)[0] + 0.2) * d
    tete_ = np.zeros((1, len(NOMS)))
    tete_[0, RANG["head"]] = 1.0
    b = formes.boite("noeud", (1.5, 1.0, 1.25), 0.75, 6)
    b.x[:, 2] += 0.25 * np.sin(b.x[:, 0] * 3.0)
    b = b.deplace(t=o)
    e.monte(b, style, np.repeat(tete_, len(b.x), 0), ep=0.05)
    for s, l in zip((1.0, -1.0), long_):
        u = np.linspace(0, 1, 11)
        m = o + np.column_stack([s * (0.8 + 3.4 * u), 0.3 + 0.5 * np.sin(2.5 * u), -l * u - 0.3])
        for _ in range(40):
            k = e.champ.lit(m) < 0.5
            if not k.any():
                break
            m[k] += 0.3 * d
        m = gaussian_filter1d(m, 1.0, axis=0, mode="nearest")
        lar = (0.9 + (large - 0.9) * np.sin(np.pi * np.clip(u * 0.62 + 0.04, 0, 1)) * np.clip((1 - u) / 0.25, 0.05, 1)) / 2
        v = np.linspace(-1, 1, 7)
        q = m[:, None] + (lar[:, None] * v)[..., None] * np.array([0.92, 0.0, 0.38 * s]) + (0.28 * np.cos(v * 4.2 + s) * np.clip(u[:, None] * 3, 0, 1))[..., None] * d
        w = e.peseur.pese(m, "epaules", 24)
        k = np.clip(u * 0.55, 0, 1)[:, None]
        e.monte(nappe_vers("pan", q, np.broadcast_to(d, q.shape)), style, np.repeat(tete_ * (1 - k) + w * k, 7, 0), ep=0.05)


# ---- chaussures -----------------------------------------------------------------------------------------------------------------------
class Cordonnier:
    """Coud une chaussure : œillets, garants et lacets, ou brides et boucles ; trépointe, bout rapporté, couture du talon."""

    def __init__(self, e, dessus: Coque, semelle: Coque, a_des: Assise, a_sem: Assise, style, grille, miroir):
        self.e, self.d, self.s, self.a, self.b, self.st = e, dessus, semelle, a_des, a_sem, style
        self.g, self.miroir = grille, miroir
        self.nphi, self.nv = self.g.shape[0], self.g.shape[1]
        self.uv = dessus.uv.reshape(self.nphi + 1, self.nv, 2)
        self.uv = self.uv - self.uv.reshape(-1, 2).min(0)
        self.fil = eclaircit(style["teinte"], 0.45)

    def lieu(self, phi, j) -> np.ndarray:
        """Centimètres de patron d'un angle (tours, 0 derrière, 0,5 devant) et d'un rang."""
        f = np.clip(np.asarray(phi, float), 0, 1) * self.nphi
        j = np.clip(np.asarray(j, float), 0, self.nv - 1)
        i, k = np.minimum(f.astype(int), self.nphi - 1), np.minimum(j.astype(int), self.nv - 2)
        a, b = (f - i)[..., None], (j - k)[..., None]
        U = self.uv
        return (U[i, k] * (1 - a) + U[i + 1, k] * a) * (1 - b) + (U[i, k + 1] * (1 - a) + U[i + 1, k + 1] * a) * b

    def devant(self):
        """Abscisse de chaque rang le long du cou-de-pied."""
        l = self.g[self.nphi // 2]
        return np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(l, axis=0), axis=1))])

    def tour(self, j):
        l = self.g[:, int(np.clip(j, 0, self.nv - 1))]
        return float(np.linalg.norm(l - np.roll(l, -1, 0), axis=1).sum())

    def ligne(self, phis, j, n=60):
        return self.lieu(np.linspace(*phis, n), np.full(n, float(j)) if np.isscalar(j) else np.linspace(*j, n))

    def coutures(self, bout=True):
        r = self.d.rangs
        s = self.devant()
        jb = float(np.interp(s[r["bout"]] - 3.6, s, np.arange(self.nv)))

        def coudre(M):
            U = self.b.taille[0][0]
            v = self.s.uv[:10, 1] - self.s.uv[:10, 1].min()
            M.bande(self.b, 0, np.array([(0.05, v[7] + 0.16), (U - 0.05, v[7] + 0.16)]), "sellier", self.fil, large=0.5, h=0.01, pas=1.6)
            if bout:
                for d in (0.0, 0.35):
                    M.bande(self.a, 0, self.ligne((0.24, 0.76), jb + d), "sellier", self.fil, large=0.42, h=0.015, pas=1.5)
            haut = r["tige"] + 0.8
            M.bande(self.a, 0, self.ligne((0.005, 0.995), haut), "sellier", self.fil, large=0.42, h=0.015, pas=1.6)
            for p in (0.012, 0.988):                            # de part et d'autre de la couture du talon
                M.bande(self.a, 0, self.ligne((p, p), (r["tige"] + 1.0, r["talon"] + 0.55 * (r["avant"] - r["talon"]))), "sellier", self.fil, large=0.42, h=0.015, pas=1.6)

        self.e.apres.append(coudre)

    def lacets(self, paires=5, demi=1.25, teinte=NOIR, oeillet="oeillet_laiton"):
        """Deux garants de cuir sur le cou-de-pied, et le lacet qui les ferme."""
        s, r = self.devant(), self.d.rangs
        haut = s[r["tige"]] + 1.1
        bas = min(s[r["avant"]] + 4.6, s[r["bout"]] - 6.0)
        ss = np.linspace(bas, haut, paires)
        js = np.interp(ss, s, np.arange(self.nv))
        ecart = lambda j: demi / self.tour(round(float(j)))
        G = {}
        for c in (-1, 1):
            q = np.interp(np.linspace(bas + 1.0, haut - 0.9, max(int((bas - haut) / 1.0), 6)), s, np.arange(self.nv))
            uv = np.stack([np.stack([self.lieu(0.5 + c * (ecart(j) * k), j) for j in q]) for k in (0.42, 1.0, 1.6, 2.2)])
            if c < 0:
                uv = uv[::-1]
            st = dict(self.st, teinte=fonce(self.st["teinte"], 0.80))
            G[c] = patte(self.e, self.a, st, 0, uv, ep=0.10, leve=0.02, lisse=0.6, nom="garant")
        L, R = ([self.lieu(0.5 + c * ecart(j), j) for j in js] for c in (-1, 1))

        def coudre(M):
            for c in (-1, 1):
                surpique(M, G[c], "sellier", self.fil, d=0.38, h=0.01, large=0.36)
            for p in L + R:
                M.case(self.a, 0, p, oeillet, taille=0.62, h=0.17, maille=2)
            lac = lambda pts: M.lacet(self.a, [(0, p) for p in pts], 0.12, teinte, h=0.24, pas=0.6)
            lac([L[0], R[0]])
            for k in (0, 1):
                lac([(L if (i + k) % 2 else R)[i] for i in range(paires)])
            # le nœud : deux boucles et deux brins
            m = self.lieu(0.5, js[-1] + 0.2)
            p, n, _, _ = self.a.repere(0, m, 10)
            t = np.linspace(0, 1, 12)
            lat = unitaire(np.cross(n[0], [0, 0, 1.0]))
            for c in (-1, 1):
                f = np.sin(np.pi * t)
                b = (c * 2.6 * f ** 0.9)[:, None] * lat + (0.35 + 0.35 * f)[:, None] * n[0] - (1.9 * f ** 1.5 + 0.5 * t)[:, None] * [0, 0, 1.0]
                M.pend(self.a, 0, m, self._pose(p[0], b), 0.11, teinte, seg=5)
                l = 4.2 + 0.8 * c
                b = (c * 1.5 * t)[:, None] * lat + (0.4 - 0.1 * t)[:, None] * n[0] - (l * t ** 1.1)[:, None] * [0, 0, 1.0]
                M.pend(self.a, 0, m, self._pose(p[0], b), 0.11, teinte, seg=5)

        self.e.apres.append(coudre)

    def _pose(self, o, b, ecart=0.16):
        q = o + b
        for _ in range(30):
            d = self.e.champ.lit(q) < ecart
            if not d.any():
                break
            q[d] += 0.15 * self.e.champ.pente(q[d])
        return q - o

    def bride(self, j, large=2.0, phi0=0.0, boucle=0.30, metal="laiton", nom="bride"):
        """Une sangle de cuir qui fait le tour de la tige, bouclée sur le côté extérieur."""
        k = large / 2 / max(np.linalg.norm(self.g[:, min(int(j) + 1, self.nv - 1)] - self.g[:, int(j)], axis=1).mean(), 0.2)
        f = lambda x: self.g[:, int(x)] * (1 - (x - int(x))) + self.g[:, min(int(x) + 1, self.nv - 1)] * (x - int(x))
        a, b, m = f(j - k), f(j + k), f(j)
        c = m.mean(0)
        o = unitaire((m - c) - ((m - c) @ unitaire(b.mean(0) - a.mean(0)))[:, None] * unitaire(b.mean(0) - a.mean(0)))
        o = unitaire(gaussian_filter1d(o, 1.5, axis=0, mode="wrap"))
        sur = lambda t, h: a * (1 - t) + b * t + o * h
        p = np.stack([sur(t, h) for t, h in ((0.02, 0.0), (0.0, 0.16), (0.08, 0.25), (0.5, 0.27), (0.92, 0.25), (1.0, 0.16), (0.98, 0.0))], 1)
        if self.miroir:
            p, o = p * [-1, 1, 1], o * [-1, 1, 1]
        st = dict(self.st, teinte=fonce(self.st["teinte"], 0.70))
        q = nappe_vers(nom, p, np.repeat(o[:, None], p.shape[1], 1), ferme_u=True)
        w = self.e.peseur.pese(q.x, "jambe_r" if self.miroir else "jambe_l", 16)
        aa = self.e.assise(self.e.monte(q, st, w, ep=0.05, lisse=3))
        V = float(np.ptp(q.uv[:, 1]))
        U = float(np.ptp(q.uv[:, 0]))

        def coudre(M):
            for y in (0.27, 0.73):
                M.bande(aa, 0, np.array([(0.05, V * y), (U - 0.05, V * y)]), "sellier", self.fil, large=0.36, h=0.01, pas=1.6)
            cadre(M, aa, 0, np.array([U * boucle, V / 2]), (1.15, large * 0.72), metal)
            for t in (2.2, 3.2, 4.2):
                M.case(aa, 0, np.array([U * boucle + t, V / 2]), "trou", taille=0.7, h=0.01, maille=2)

        self.e.apres.append(coudre)


def cadre(M, a: Assise, piece, uv, demi=(1.2, 1.5), matiere="laiton", r=0.17):
    """Boucle rectangulaire posée à plat, avec son ardillon."""
    t = np.linspace(0, 2 * np.pi, 25)
    s = lambda x: np.sign(x) * np.abs(x) ** 0.5
    p, n, u, v = a.repere(piece, uv, 10)
    R = np.column_stack([u[0], v[0], n[0]])
    i, b, _ = a.ancre(piece, uv)
    for l in (np.column_stack([demi[0] * s(np.cos(t)), demi[1] * s(np.sin(t)), np.full(len(t), r + 0.05)]),
              np.column_stack([np.linspace(-demi[0], demi[0] * 1.1, 6), np.zeros(6), r + 0.05 + 0.30 * np.sin(np.linspace(0.2, np.pi * 0.75, 6))])):
        k = len(l)
        M.tube(a.rang, p[0] + l @ R.T, np.repeat(i, k, 0), np.repeat(b, k, 0), r if k > 10 else r * 0.7, nom=matiere, seg=6, matiere=True, base=np.repeat(p, k, 0), w=np.repeat(a.poids(i, b), k, 0))
