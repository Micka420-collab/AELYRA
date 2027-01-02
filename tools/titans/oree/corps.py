"""Le corps d'Oréa autour du cou, sculpté : grand dôme d'écailles, plis de peau, lèvre et dessous de la carapace, patte sud.

    python -m tools.titans.oree.corps [fin]      lit le champ de la carte (socle.py), écrit build/titans/oree/corps[_fin].npz

La carte donne les volumes et les endroits où l'on marche ; ici on n'ajoute que le relief. Les distances de travail sont en unités de 4,9 m,
comme pour la tête, dans les axes de la carte : x est, y nord, z au-dessus de la mer.
"""
import sys
import time

import numpy as np
from scipy import ndimage
from scipy.spatial import cKDTree

from . import socle
from . import tete as T
from .sol import Sol
from .lieux import ici

U = T.ECHELLE
Pas, Fbm, Crete, ech3, normer = T.Pas, T.Fbm, T.Crete, T.ech3, T.normer
E0 = dict(x=np.arange(2.0), P=np.zeros((2, 3)), T=np.array([[1., 0, 0]] * 2), G=np.array([[0, 1., 0]] * 2), U=np.array([[0, 0, 1.]] * 2))      # pas de courbe porteuse
GENOU = np.array([908., 542., 44.])                                      # le devant du grand dôme : les écailles grandissent vers lui
TAILLES, LARGES = [5.6, 4.3, 2.4, 1.75, 1.60], [1.05, 1.6, 2.3, 2.6]           # écailles du grand dôme, du genou vers la paupière : longueur (unités), largeur relative
PIECES = ("Epaule", "Levre", "PatteSud")
t0 = time.time()


def dire(*a):
    print("[%6.1f s]" % (time.time() - t0), *a, flush=True)


def tangente(V, N):
    return normer(V - (V * N).sum(1, keepdims=True) * N)


def lire_champ(F, o, p, M):
    return ndimage.map_coordinates(F, ((M - o) / p).T, order=1, mode="nearest")


class Peau:
    """La surface et ses repères : M en mètres, W en unités, N normale, et pour chaque point les membres les plus proches."""

    def __init__(s, M, F, N):
        s.M, s.W, s.F, s.N = M, M / U, F, N
        m, r = socle.donnees()
        s.nord = socle.chaine(M, m["shoulder_north"])
        sud, pied = socle.chaine(M, m["shoulder_south"]), socle.chaine(M, m["foreleg_south"])
        k = sud[0] < pied[0]
        s.sud = tuple(np.where(k if a.ndim == 1 else k[:, None], a, b) for a, b in zip(sud, pied))
        # la lèvre : distance et direction du bord le plus proche (grande lèvre nord, puis rebord)
        L = m["lid_north"][:, :3]
        t = np.linspace(0, len(L) - 1, 90)
        L = np.stack([np.interp(t, np.arange(len(L)), c) for c in L.T], 1)
        R = r[:, :3]
        s.dlid, i = cKDTree(L).query(M, workers=T.FILS)
        s.drim, j = cKDTree(R).query(M, workers=T.FILS)
        dl, dr = np.gradient(L, axis=0), np.gradient(R, axis=0)
        kl = s.dlid < s.drim
        s.bord = np.where(kl[:, None], normer(dl)[i], normer(dr)[j])
        s.axe = np.where(kl[:, None], L[i], R[j])                         # le point du bord en face
        s.sr = 5.0 * j + ((M - R[j]) * normer(dr)[j]).sum(1)              # abscisse le long du rebord (m)
        s.zr = R[j, 2]
        s.rebord = ~kl
        s.chute = np.min([np.hypot(M[:, 0] - x, M[:, 1] - y) for x, y in socle.CHUTES], 0)
        z = np.load(socle.CARTE + "SM_Oree_Enveloppe.npz")
        q = z["marche"] > .5
        s.env = (z["V"].astype(float), z["marche"].astype(float))
        d, i = cKDTree(s.env[0]).query(M, k=4, workers=T.FILS)
        w = 1 / (d + .3)
        s.marche = (s.env[1][i] * w).sum(1) / w.sum(1) * Pas(9, 4, d[:, 0]) if q.any() else np.zeros(len(M))


def rangs(M, N, centre, rayons, taille, large, rng):
    """Des graines d'écailles en rangs décalés autour de `centre`, comme sur une vraie peau de reptile : indices des sommets qui les portent.
    `rayons` : premier et dernier rang (mètres) ; `taille` et `large` : fonctions de la distance au centre."""
    d = np.linalg.norm(M - centre, axis=1)
    i = np.argmin(d)
    axe = T.normer(N[d < d[i] + 25].mean(0)[None])[0]
    u = np.cross(axe, [0, 0, 1.0])
    u /= np.linalg.norm(u)
    v = np.cross(axe, u)
    phi = np.arctan2((M - centre) @ v, (M - centre) @ u)
    out, rho, pair = [], rayons[0], 0
    while rho < rayons[1]:
        t, l = taille(rho) * U, taille(rho) * large(rho) * U
        q = np.flatnonzero(np.abs(d - rho) < .8 * t)
        if len(q):
            n = max(int(2 * np.pi * rho / l), 6)
            a = (np.arange(n) + .5 * pair + rng.normal(0, .10, n)) * 2 * np.pi / n - np.pi
            dd = rho + rng.normal(0, .09, n) * t
            arbre = cKDTree(np.stack([d[q], np.cos(phi[q]) * rho, np.sin(phi[q]) * rho], 1))
            e, j = arbre.query(np.stack([dd, np.cos(a) * rho, np.sin(a) * rho], 1))
            out.append(q[j[e < 1.5 * U / 4.9 + .12 * t]])
        rho += t * .92
        pair = 1 - pair
    return np.unique(np.concatenate(out))


def ecailles(W, F, N, fil, taille, large, rng, graine, gondole=.25, ondul=1.3, place=None, semer=None):
    """Des écailles en rangs qui se recouvrent : `fil` donne le sens où elles pointent (par point), `taille` leur longueur, `large` leur largeur relative.
    Rend la distance au joint, l'abscisse dans l'écaille (+ vers son bord libre), un tirage, et sa taille."""
    a = T.aires(W, F) / np.maximum((taille ** 2 * large)[F].mean(1), 1e-3)
    nb = int(9 * a.sum())
    if semer is not None:                                                # ailleurs que dans les rangs : au hasard
        a = a * semer[F].mean(1)
    f = F[rng.choice(len(F), nb, p=a / a.sum())]
    r = rng.random((nb, 2))
    r[r.sum(1) > 1] = 1 - r[r.sum(1) > 1]
    b = np.stack([1 - r.sum(1), r[:, 0], r[:, 1]], 1)[:, :, None]
    C, n, t = (W[f] * b).sum(1), normer((N[f] * b).sum(1)), (fil[f] * b).sum(1)
    R, An = (taille[f] * b[:, :, 0]).sum(1), (large[f] * b[:, :, 0]).sum(1)
    if place is not None:                                                # les rangs d'abord : le tirage au hasard comble autour
        C, n, t = np.concatenate([W[place], C]), np.concatenate([N[place], n]), np.concatenate([fil[place], t])
        R, An = np.concatenate([taille[place] * .80, R]), np.concatenate([large[place], An])
    t = tangente(t, n)
    rang = np.cross(n, t)
    cel = float(np.max(R * np.maximum(An, 1))) * 1.02
    lo = W.min(0) - 1
    dim = tuple(int(v) for v in ((W.max(0) - lo + 1) / cel).astype(int) + 1)
    g = T._semis(C, rang, R, An, lo, cel, dim)
    S, t, rang, An = C[g], t[g], rang[g], An[g]
    R = R[g] * (.92 + .16 * rng.random(g.sum()))
    e = np.median(R) * ondul
    Pw = W + np.stack([Fbm(W, ech3(e * 1.6), graine + 3 * k, 3) for k in range(3)], 1) * (gondole * taille[:, None])
    cel2 = cel * 1.45
    dim2 = tuple(int(v) for v in ((W.max(0) - lo + 1) / cel2).astype(int) + 1)
    o, deb = T._cases(S, lo, cel2, dim2)
    out, dec = np.empty((len(W), 6)), rng.normal(0, 1, len(S)).clip(-1.8, 1.8)
    T._voronoi(Pw, S, rang, R, An, o, deb, lo, cel2, dim2, out, None, dec)
    i = out[:, 1].astype(np.int64)
    al = ((Pw - S[i]) * t[i]).sum(1) / R[i]
    return dict(bord=out[:, 0], al=np.clip(al, -1, 1), dec=out[:, 3], R=R[i], id=i, n=len(S))


def relief_ecailles(e, k=1.0, creux=1.0, calme=0.0):
    """Hauteur (unités) : chaque écaille est bombée, son bord libre se soulève et couvre la suivante, le joint est étroit."""
    R, b = e["R"], e["bord"]
    Rj = np.minimum(R, 2.0 + .25 * R)                                    # les très grandes plaques gardent un joint fin et un plateau presque plat
    bombe = 1 - np.exp(-(b / (.15 * Rj)) ** 1.2)
    rampe = (.62 * e["al"] + .12 * e["al"] ** 2) * Pas(0, .08, b / R)
    joint = np.exp(-(b / (.055 * Rj)) ** 1.1)
    ourlet = np.exp(-((b / Rj - .22) / .10) ** 2)
    stries = np.sin(b / (.052 * R) * 2 * np.pi * .5 + 1.7 * e["dec"]) * np.exp(-b / (.30 * R)) * .012
    return k * (Rj * (.10 * bombe - .075 * creux * joint + .030 * ourlet) + R * (.028 * (1 - .35 * calme) * e["dec"] * Pas(0, .1, b / R) + stries) + (.55 * R + .45 * Rj) * .23 * (1 - .40 * calme) * rampe)


def couches(c, epais, graine, n=90):
    """Des couches d'épaisseurs inégales empilées le long de `c` (mètres, zéro au milieu de la pile) : place dans la couche (0 à 1), son épaisseur, un tirage."""
    rng = np.random.default_rng(graine)
    e = np.cumsum(rng.uniform(*epais, n))
    e -= e[n // 2]
    i = np.searchsorted(e, c).clip(1, n - 1)
    return np.clip((c - e[i - 1]) / (e[i] - e[i - 1]), 0, 1), e[i] - e[i - 1], rng.random(n + 1)[i]


def feuillet(f, vif=.10):
    """Profil d'une couche usée : un long dos rond, puis une lèvre qui retombe d'un coup dans le joint."""
    return np.where(f < 1 - vif, (f / (1 - vif)) ** .75, 1 - np.clip((f - 1 + vif) / vif, 0, 1) ** 1.6)


def fentes_du_rebord(n=24):
    """Où la tranche de la carapace est fendue : abscisse le long du bord (m), pente, profondeur (0 à 1), décalage d'un bord à l'autre."""
    rng = np.random.default_rng(52)
    return np.cumsum(rng.uniform(62, 165, n)) - 40, rng.uniform(-.75, .75, n), rng.uniform(.35, 1.0, n), rng.random(n) - .3


def rebord(p, W):
    """La tranche de la carapace (unités) : une seule lèvre courbe qui passe comme un capuchon, un creux d'ombre dessous, puis des couches de plus en
    plus minces, toutes couchées le long du bord. Rend le relief, les fentes et la part de lèvre."""
    t = p.zr - p.M[:, 2]                                                 # mètres sous l'arête
    le_long = lambda a, b, g, o=3: Fbm(np.stack([p.sr / U, t / U, 0 * t], 1), ech3(a, b, 1.0), g, o)
    lent, moyen = le_long(26., 9., 45), le_long(9., 4., 46)
    tv = t + 5.5 * lent + 2.2 * moyen + .035 * (p.M[:, 0] - 900) * Pas(0, 30, t)          # les couches montent et descendent, aucune n'est une règle
    epais = 15 + 4.5 * le_long(34., 60., 47, 2)                          # la lèvre : 10 à 20 m de haut
    u = tv / epais
    rouleau = np.where(u < .62, np.sqrt(np.clip(1 - ((u - .62) / .95) ** 2, 0, 1)), np.clip(1 - ((u - .62) / .40) ** 2, -.2, 1))
    creux = np.exp(-((u - 1.24) / .24) ** 2)                             # l'ombre sous la lèvre
    h = .92 * (rouleau * Pas(-.6, .1, u) * Pas(1.15, .95, u)) - .95 * creux
    f, e, r = couches(tv - 1.5 * epais, (4.5, 15.0), 48)
    vive = np.clip(.40 + 1.9 * le_long(13., 6., 49, 2), 0, 1.15)         # une couche s'efface, une autre prend le relais
    h += (.085 * e / U * feuillet(f, .16) * vive + .22 * (r - .5)) * Pas(1.2, 1.7, u)
    f2, e2, _ = couches(tv + 1.1 * moyen, (1.1, 2.8), 50, 240)           # lignes de croissance, fines, sur la lèvre aussi
    h += .036 * feuillet(f2, .3) * np.clip(.1 + 1.8 * le_long(7., 3., 51, 2), 0, 1)
    # les fentes : rares, penchées, ouvertes à l'arête et refermées plus bas ; d'un bord à l'autre la plaque n'est pas au même niveau
    c, pente, prof, saut = fentes_du_rebord()
    sr = p.sr + 3.2 * moyen + 1.2 * le_long(2.2, 2.2, 53)
    d = (sr[:, None] - c[None] - t[:, None] * pente[None])
    i = np.abs(d).argmin(1)
    dd, bas = np.take_along_axis(d, i[:, None], 1)[:, 0], 12 + 34 * prof[i]
    ouvre = Pas(bas, .35 * bas, t) * Pas(-9, -2, t)
    fente = np.exp(-(np.abs(dd) / (.5 + 1.1 * ouvre)) ** 1.3) * ouvre
    h += -.62 * prof[i] * fente + .20 * np.sign(dd) * np.exp(-np.abs(dd) / 17) * ouvre * saut[i]
    # l'arête est ébréchée par endroits : éclats en coquille, pas une dentelure
    ecl = np.clip(le_long(2.6, 2.0, 54, 2) - .16, 0, .5) * np.exp(-((u - .55) / .5) ** 2)
    h += -1.5 * ecl * np.clip(.2 + 1.4 * le_long(16., 30., 55, 2), 0, 1)
    return h, fente * prof[i], Pas(1.2, .8, u)


def capuchon(p, W):
    """La paupière de peau qui coiffe le grand dôme : trois ou quatre longs plis épais, couchés le long de son bord, qui se rejoignent et se séparent."""
    lat = np.cross(p.bord, [0, 0, 1.0])
    lat = normer(lat * [1, 1, 0] + 1e-9)
    d = p.M - p.axe
    lat = lat * np.where((lat * (GENOU - p.axe)).sum(1) < 0, -1, 1)[:, None]
    c = (d * (.72 * lat + [0, 0, .70])).sum(1)                           # mètres, de l'attache vers la pointe du pli
    s_ = (p.axe * [-.80, .60, 0]).sum(1)                                 # mètres le long du bord
    le_long = lambda a, b, g, o=3: Fbm(np.stack([s_ / U, c / U, 0 * c], 1), ech3(a, b, 1.0), g, o)
    cv = c + 6.5 * le_long(15., 11., 56) + 2.0 * le_long(5., 4., 57) + .05 * s_
    f, e, r = couches(cv, (7.0, 20.0), 58)
    vive = np.clip(.55 + 1.7 * le_long(15., 7., 59, 2), 0, 1.15)
    rond = np.clip(1 - (2 * f - 1.10) ** 2 / 1.21, 0, 1) ** .55          # un boudin, pas une marche
    joint = np.exp(-(np.minimum(f, 1 - f) * e / 1.15) ** 1.2)
    h = (.35 + .65 * vive) * (.30 + .034 * e) * rond - .36 * vive * joint + .22 * (r - .5)
    f2, e2, _ = couches(cv + 1.6 * le_long(4., 2.5, 60), (1.8, 5.0), 61, 200)
    h += .065 * np.clip(1 - (2 * f2 - 1) ** 2, 0, 1) ** .6 * np.clip(.35 + 1.5 * le_long(8., 4., 62, 2), 0, 1)
    return h, joint * np.clip(vive, 0, 1)


def sculpter(p, rng):
    """Trois passes : grandes formes et plis, écailles et strates, puis usure. Rend les places (mètres) et de quoi peindre."""
    M, W, F, N = p.M, p.W, p.F, p.N
    d, a = T.voisinage(F, len(W))
    dn, ds = p.nord[0], p.sud[0]
    dessus = Pas(.35, .75, N[:, 2])
    lev = np.maximum(Pas(60, 44, p.dlid), Pas(70, 40, p.drim)) * Pas(3, 16, dn + 6 * Fbm(W, ech3(7.0), 21, 2)) * Pas(3, 14, ds)
    dome = Pas(20, 6, dn + 5 * Fbm(W, ech3(6.0), 23, 3)) * (1 - lev) * (M[:, 1] > 130)
    sud = Pas(26, 8, ds) * (1 - lev) * (M[:, 1] < 150)
    peau = np.clip(1 - lev - dome - sud, 0, 1)                           # ce qui relie : plis de peau
    derriere = Pas(850, 790, M[:, 0]) * (M[:, 1] > 130)                 # sous la lèvre, à l'ouest du dôme, les plis suivent la lèvre
    dk = np.linalg.norm((M - GENOU) * [1, .8, 1], axis=1)
    fil_dome = tangente(GENOU - M, N)
    bas = tangente(np.tile([0, 0, -1.0], (len(M), 1)) + .25 * p.sud[2], N)
    fil = normer(fil_dome * dome[:, None] + bas * sud[:, None] + p.bord * lev[:, None] + tangente(np.array([[0, 0, -1.0]]) + .6 * (GENOU - M) / 150, N) * (peau * (1 - derriere))[:, None] + p.bord * (peau * derriere)[:, None] + 1e-6)
    garde = 1 - p.marche                                                 # là où l'on marche, le sol de la carte fait foi
    S = T.Surface(W, F, N, W, E0, None)
    sens = lambda G: (lambda q, nn, arbre=cKDTree(W[::7]): G[::7][arbre.query(q, workers=T.FILS)[1]])
    dire("zones : dôme %.0f %%, patte %.0f %%, lèvre %.0f %%, peau %.0f %%" % tuple(100 * c.mean() for c in (dome, sud, lev, peau)))

    # ---- passe 1 : gros plis de peau autour du dôme, ventres et creux de la lèvre
    S.flux = sens(fil)
    f1, c1, _ = T.plis_orientes(S, lambda q, nn: 3.4 * (1 + .9 * Fbm(q, ech3(20.0), 31, 2)).clip(.6, 1.6), rng, 33, tours=12, gondole=.3, drape=.8)
    f2, c2, _ = T.plis_orientes(S, lambda q, nn: 1.5 * (1 + .7 * Fbm(q, ech3(9.0), 35, 2)).clip(.6, 1.6), rng, 37, tours=12, gondole=.3, drape=.5)
    h = peau * ((.72 + .5 * Fbm(W, ech3(15.0), 34, 2)) * f1 * Pas(.05, .5, c1) + .20 * f2 * Pas(.05, .5, c2))
    paup = lev * (1 - Pas(-.1, .1, p.dlid - p.drim) * p.rebord)          # la paupière de peau au-dessus du dôme
    marg = lev - paup                                                    # le rebord de la carapace
    hc, jc = capuchon(p, W)
    libre = .12 + .88 * Pas(12, 20, p.chute)                             # rien ne déborde dans le passage de l'eau
    hr, fr, lip = rebord(p, W)
    h += paup * (hc + .12 * f2 * Pas(.05, .5, c2) + .35 * Fbm(W, ech3(13.0), 41, 2))
    h += marg * (np.where(hr > 0, hr * libre, hr) + .45 * Fbm(W, ech3(15.0), 42, 2))
    h += .55 * Fbm(W, ech3(16.0), 43, 2) * (dome + sud)
    h *= garde
    W1 = W + N * h[:, None]
    N1 = T.normales(W1, F)
    dire("plis")

    # ---- passe 2 : écailles du dôme et de la patte, blocs et strates de la lèvre
    t_dome = np.interp(dk + 16 * Fbm(W, ech3(12.0), 51, 2), [38, 62, 84, 112, 220], TAILLES)
    large = np.interp(dk, [50, 90, 130, 200], LARGES)
    t_sud = np.interp(M[:, 2] + 14 * Fbm(W, ech3(10.0), 53, 2), [-10, 60, 130], [4.2, 3.2, 2.3])
    zone = dome + sud > .02
    taille = np.where(dome >= sud, t_dome, t_sud)
    large = np.where(dome >= sud, large, 1.25)
    Fz = F[zone[F].all(1)]
    k = np.unique(Fz)
    pos = np.full(len(W), -1)
    pos[k] = np.arange(len(k))
    fd = lambda x: np.interp(x, [38, 62, 84, 112, 220], TAILLES)
    fl = lambda x: np.interp(x, [50, 90, 130, 200], LARGES)
    en_rang = (dome[k] > .5) & (dk[k] > 76)
    kr = np.flatnonzero(en_rang)
    place = kr[rangs(M[k[kr]] * 1.0, N1[k[kr]], GENOU, (80, 260), fd, fl, rng)]
    e = ecailles(W1[k], pos[Fz], N1[k], fil[k], taille[k], large[k], rng, 61, gondole=.18, place=place, semer=np.where(en_rang, .15, 1.0))
    dire("écailles : %d" % e["n"])
    he, bord, al, dec = np.zeros(len(W)), np.full(len(W), 9.0), np.zeros(len(W)), np.zeros(len(W))
    gros = Pas(130, 60, dk[k])
    he[k] = relief_ecailles(e, .74 - .02 * gros, .85 + .65 * gros, calme=(1 - gros) * np.clip(1.6 * dome[k], 0, 1))
    bord[k], al[k], dec[k] = e["bord"] / e["R"], e["al"], e["dec"]
    h2 = he * np.clip(dome + sud, 0, 1)
    S1 = T.Surface(W1, F, N1, W1, E0, S.flux)
    v = T.plaques_voronoi(S1, lambda q, nn: 1.45 * (1 + .8 * Fbm(q, ech3(13.0), 63, 2)).clip(.55, 1.7), lambda q, nn: 1.75 + 0 * q[:, 0], rng, 65, gondole=.45)
    f3, c3, _ = T.plis_orientes(S1, lambda q, nn: .85 + 0 * q[:, 0], rng, 67, tours=8, gondole=.35)
    bloc = .34 * v["long"] + .15 * v["decal"] - .30 * np.exp(-v["bord"] / .20)
    dos = 1 - np.exp(-(v["bord"] / .5) ** 1.4)
    casse = Pas(.10, .34, Fbm(W, ech3(17.0), 69, 2))                     # la peau ne se fend en blocs que par plages, là où elle a séché
    h2 += marg * .10 * bloc * casse + (paup + peau) * ((.10 + .26 * casse) * bloc + .10 * dos * casse + .07 * f3 * Pas(.05, .5, c3))
    h2 *= garde
    W2 = W1 + N1 * h2[:, None]
    N2 = T.normales(W2, F)
    dire("strates")

    # ---- passe 3 : usure, fissures, grain
    v2 = T.plaques_voronoi(S1, lambda q, nn: 1.0 + 0 * q[:, 0], lambda q, nn: 1.3 + 0 * q[:, 0], rng, 71, gondole=.45)
    h3 = .17 * Fbm(W, ech3(2.4), 73, 5) + .06 * Fbm(W, ech3(.8), 75, 3)
    h3 -= .09 * np.clip(.3 + 1.5 * Fbm(W, ech3(4.0), 77, 3), 0, 1) * np.exp(-v2["bord"] / .13)
    ecl = np.clip(Fbm(W, ech3(1.8), 79, 4) - .08, 0, .35)
    h3 -= ecl * (dome + sud) * 1.1 * np.exp(-((bord - .03) / .07) ** 2) * taille * .22
    h3 *= garde
    M3 = (W2 + N2 * h3[:, None]) * U
    dire("usure")
    return M3, dict(dome=dome, sud=sud, lev=lev, peau=peau, marg=marg, paup=paup, joint=np.clip(marg * fr + .75 * paup * jc, 0, 1), lip=lip * marg, casse=casse, bord=bord, al=al, dec=dec, dk=dk, h=(h, h2, h3), strate=v, d=d, a=a, dessus=dessus, taille=taille)


def exposition(M, F, C, champ):
    """Ce que le ciel voit de chaque point : lu dans le champ de distance pour les grandes masses, dans la courbure pour le reste."""
    G, o, pg = champ
    N = T.normales(M, F)
    occ = np.zeros(len(M))
    for dd, w in ((5, .22), (10, .24), (20, .24), (40, .18), (75, .12)):
        occ += w * np.clip(1 - lire_champ(G, o, pg, M + N * dd) / (.8 * dd), 0, 1.3)
    c = T.creux_multi(M / U, N, C["d"], C["a"], (3, 12, 45))
    cav = .55 * np.clip(c[0] / .05, -.6, 1) + .75 * np.clip(c[1] / .16, -.5, 1) + .6 * np.clip(c[2] / .45, -.4, 1)
    joint = np.exp(-(C["bord"] / .06) ** 1.2) * np.clip(C["dome"] + C["sud"], 0, 1) + .8 * np.exp(-C["strate"]["bord"] / .2) * C["casse"] * (.12 * C["marg"] + .40 * C["paup"] + .40 * C["peau"]) + .9 * C["joint"]
    return np.clip(.80 - .42 * cav, 0, 1) * np.clip(1.04 - .95 * occ, .02, 1) * (1 - .55 * np.clip(joint, 0, 1)), N, np.clip(c[1] / .2, -1, 1)


def couleurs(M, F, C, champ):
    """R exposition, V mousse, B lichen turquoise, A corne (ici : la carapace)."""
    R, N, ret = exposition(M, F, C, champ)
    W = M / U
    nz = T.lissage(N.copy(), C["d"], C["a"], .6, 14)[:, 2]
    # mousse : tout ce qui regarde le ciel sur la lèvre, en langues qui débordent ; deux arcs sur le grand dôme, comme sur l'image
    brod = 1.3 * Fbm(W, ech3(3.0), 81, 4) + .5 * Fbm(W, ech3(1.0), 83, 3) + .35 * ret
    langue = Crete(np.stack([(W * 1.0)[:, 0] + .6 * W[:, 1], .08 * W[:, 2], 0 * W[:, 0]], 1), ech3(5.0, 9.0, 1.0), 85, 2) ** 2
    lev = C["lev"] * Pas(.05, .50, nz + .28 * brod + .38 * langue - .05)
    dk = C["dk"] + 13 * Fbm(W, ech3(14.0), 87, 3)
    haut = M[:, 2] - GENOU[2]
    arc1 = np.exp(-((dk - 86) / 13) ** 2) * Pas(-34, 8, haut) * Pas(-.10, .14, Fbm(W, ech3(9.0), 89, 3) + .17)
    arc2 = np.exp(-((dk - 64) / 10) ** 2) * Pas(26, -6, haut) * Pas(-25, 10, M[:, 0] - GENOU[0]) * Pas(-.05, .18, Fbm(W, ech3(8.0), 91, 3) + .12)
    arc = np.maximum(arc1, arc2)
    dom = C["dome"] * Pas(.34, .60, arc * (1 + .55 * Fbm(W, ech3(4.0), 95, 4)) + .34 * brod * Pas(.05, .5, arc) + .10 * np.exp(-C["bord"] / .12) * Pas(.2, .7, nz))
    sud = C["sud"] * Pas(.45, .80, nz + .35 * brod + .25 * np.exp(-C["bord"] / .1))
    pea = C["peau"] * Pas(.62, .95, nz + .3 * brod) * Pas(820, 880, M[:, 0])
    m = np.clip(lev + dom + sud + pea, 0, 1)
    # turquoise : le genou, en croûte ; un peu sur la patte sud et sous la lèvre
    n = Fbm(W, ech3(7.0), 93, 4)
    l = C["dome"] * Pas(124, 62, C["dk"]) * np.clip(.86 + 1.1 * n, 0, 1) + C["dome"] * .45 * Pas(.10, .35, n) * Pas(150, 110, C["dk"]) + C["sud"] * .55 * Pas(.05, .30, n) + C["peau"] * .35 * Pas(.15, .35, n)
    l = np.clip(l, 0, 1) * (1 - m)
    return np.clip(np.stack([R, m, l, np.clip(C["marg"], 0, 1)], 1), 0, 1), N


def coussins(M, F, C, col, garde, rng):
    """La mousse prend de l'épaisseur : buttes et touffes de tailles mêlées, qui débordent sur les joints."""
    N = T.normales(M, F)
    W = M / U
    S = T.Surface(W, F, N, W, E0, None)
    S.flux = lambda q, nn: tangente(np.tile([0, 0, -1.0], (len(q), 1)) + 1e-3, nn)
    v = T.plaques_voronoi(S, lambda q, nn: .45 * (1 + .9 * Fbm(q, ech3(4.0), 141, 2)).clip(.6, 1.8), lambda q, nn: 1.6 + 0 * q[:, 0], rng, 143, gondole=.55)
    h = .16 + .14 * (1 - np.exp(-(v["bord"] / .16) ** 1.5)) * (.7 + .3 * v["decal"]) + .30 * Fbm(W, ech3(2.4), 145, 4)
    m = col[:, 1]
    return M + N * (np.clip(h, .03, .8) * m * garde * U)[:, None]


def sans_miettes(F, nv, mini):
    """Retire les morceaux détachés de moins de `mini` triangles."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    r, c = np.concatenate([F[:, 0], F[:, 1]]), np.concatenate([F[:, 1], F[:, 2]])
    _, l = connected_components(coo_matrix((np.ones(len(r), np.int8), (r, c)), (nv, nv)), directed=False)
    return F[np.bincount(l[F[:, 0]], minlength=l.max() + 1)[l[F[:, 0]]] >= mini]


def base(fin):
    """Le maillage de départ : la carte lissée, sans le cou (que porte tete.py) ni ce qui est sous l'eau ou derrière, aux mailles resserrées."""
    from skimage.measure import marching_cubes
    G, o, pg = champ = socle.champ()
    V, F, _, _ = marching_cubes(G, 0.0, spacing=(pg,) * 3)
    V = V + o
    lo, hi = o + 2 * pg, o + pg * (np.array(G.shape) - 3)
    b = np.load(ici("base.npz"))
    Vb, Fb = b["V"].astype(float), b["F"]
    Nb = T.normales(Vb, Fb)
    dist, i = cKDTree(Vb).query(V, workers=T.FILS)
    dans = ((V - Vb[i]) * Nb[i]).sum(1)
    N = T.normales(V, F)
    cou = (dans < -2.0) | ((dist < 16) & ((N * Nb[i]).sum(1) > .55))     # à l'intérieur du cou, ou la même peau que lui
    vu = ((V > lo) & (V < hi)).all(1) & ~cou
    F = F[vu[F].any(1) & ((V > lo) & (V < hi)).all(1)[F].all(1)]
    F = sans_miettes(F, len(V), 1500)
    k = np.unique(F)
    V, F = V[k], np.searchsorted(k, F).astype(np.int32)
    for _ in range(2 if fin else 1):
        V, F, _ = T.subdivise(V, F, np.ones(len(F), bool), [])
    for _ in range(3):                                                   # les milieux d'arête rejoignent la surface
        g = lire_champ(G, o, pg, V)
        N = T.normales(V, F)
        V = V - N * np.clip(g, -1.0, 1.0)[:, None] * .8
    d, a = T.voisinage(F, len(V))
    V = T.lissage(V, d, a, .5, 4)
    return V, F, T.normales(V, F), champ


# ================================================================ les grandes écailles nues de la carapace, derrière la tête
def ecus(fin):
    """Les dalles bombées entre le rebord et la ville, et le dôme nu qui les prolonge à l'ouest jusque sous les terrasses. Leur forme vient de la hauteur
    du sol que donne la carte ; les sillons gardent la mousse. Rien sous les bâtis ni sur les rues : ces sols-là sont à la carte."""
    import json
    c = json.load(open(socle.CARTE + "cou.json"))
    r = c["rebord"]["tous_les_5_m"]
    s, B = np.array([q["s"] for q in r]), np.array([[q["x_est"], q["y_nord"]] for q in r])
    face = np.array([q["face_rad"] for q in r])
    g = c["grandes_ecailles"]
    vieux = sorted({v for q in g["entre_les_sillons_s_m"] for v in q[:2]})
    sill = sorted(set(vieux) | set(g["a_prolonger"]["sillons_s_m"]))
    D = np.load(socle.CARTE + "dome.npz")
    H, o = D["hauteur_m"].astype(np.float32), D["origine"]
    y, x = np.mgrid[0:H.shape[0], 0:H.shape[1]].astype(float)
    xy = np.stack([x + o[0], y + o[1]], 2).reshape(-1, 2)
    d, i = cKDTree(B).query(xy, workers=T.FILS)
    dedans = -((xy[:, 0] - B[i, 0]) * np.cos(face[i]) + (xy[:, 1] - B[i, 1]) * np.sin(face[i]))
    sm = ndimage.gaussian_filter(H, 4.0)                                 # le champ de la carte a des marches de 3 m : elles se liraient comme des empreintes de doigt
    est = (d < 172) & (s[i] > vieux[0] - 12) & (s[i] < vieux[-1] + 12)
    vu = ndimage.binary_dilation(D["vu_du_pont_px_par_m2"] > 0, iterations=12).ravel()
    ok = ((dedans > 1) & (est | (vu & (s[i] <= vieux[0]) & (d < 235) & (xy[:, 0] > 545)))).reshape(H.shape)
    ok &= ~ndimage.binary_erosion(D["bati"], iterations=6)               # la dalle passe un peu sous les murs, pas plus
    ok = ndimage.binary_closing(ndimage.binary_opening(ok, iterations=3), iterations=2)
    loin = np.minimum(ndimage.distance_transform_edt(ok), 40)            # mètres jusqu'au bord de la dalle
    rue = ndimage.distance_transform_edt(~D["rue"])                      # et jusqu'à la rue la plus proche
    n = np.arange(H.size).reshape(H.shape)
    q = ok[:-1, :-1] & ok[:-1, 1:] & ok[1:, 1:] & ok[1:, :-1]
    a, b, cc, e = (k[q] for k in (n[:-1, :-1], n[:-1, 1:], n[1:, 1:], n[1:, :-1]))
    F = np.concatenate([np.stack([a, b, cc], 1), np.stack([a, cc, e], 1)])
    F = sans_miettes(F, H.size, 2500)
    k = np.unique(F)
    M, F = np.column_stack([xy, sm.ravel()])[k], np.searchsorted(k, F).astype(np.int32)
    # les pentes raides étirent la grille : on recoupe les triangles trop longs, puis on détend
    for lim in ((3.2, 1.7) if fin else (3.2,)):
        L = np.linalg.norm(M[F] - M[np.roll(F, -1, 1)], axis=2).max(1)
        M, F, _ = T.subdivise(M, F, L > lim, [])
    adj = T.voisinage(F, len(M))
    N = T.normales(M, F)
    bord = np.zeros(len(M), bool)
    T._relache(M, N, *adj, bord, .5)
    M = T.lissage(M, *adj, .5, 40 if fin else 16)
    N = T.normales(M, F)
    if N[:, 2].mean() < 0:
        F, N = F[:, ::-1].copy(), -N
    dr, i = cKDTree(B).query(M[:, :2], workers=T.FILS)
    sv = s[i] + ((M[:, 0] - B[i, 0]) * -np.sin(face[i]) + (M[:, 1] - B[i, 1]) * np.cos(face[i])) * np.sign(np.interp(1, [0, 1], [0, 1]))
    ecart = sv + 9.0 * Fbm(M / U, ech3(11.0), 101, 3) + .16 * (M[:, 2] - 300)            # un sillon serpente et penche, il n'est pas tracé à la règle
    dj = np.abs(ecart[:, None] - np.array(sill)[None]).min(1) * (1 + .8 * Fbm(M / U, ech3(9.0), 102, 2)).clip(.55, 1.8)
    dalle = np.searchsorted(sill, sv)
    W = M / U
    rng = np.random.default_rng(31)
    pente = tangente(np.tile([0, 0, -1.0], (len(M), 1)), N)
    S = T.Surface(W, F, N, W, E0, None)
    arbre = cKDTree(W[::5])
    S.flux = lambda q, nn: pente[::5][arbre.query(q, workers=T.FILS)[1]]
    gr = np.column_stack([np.round((M[:, 0] - o[0])).astype(int).clip(0, H.shape[1] - 1), np.round((M[:, 1] - o[1])).astype(int).clip(0, H.shape[0] - 1)])
    large_ = ndimage.gaussian_filter(H, 16.0) - sm                       # le fond des sillons : plus bas que la moyenne à 16 m
    creux = large_[gr[:, 1], gr[:, 0]] * np.sqrt(np.clip(N[:, 2], .1, 1)) / 6.0
    dire("écus : %d triangles" % len(F))
    # dalle nue : lignes de croissance parallèles à son contour, longues fentes, éclats ; presque lisse
    cr = np.sin(2 * np.pi * (dj / U / 1.5 + .9 * Fbm(W, ech3(14.0), 103, 3)))
    croiss = .055 * cr * np.clip(.35 + 1.5 * Fbm(W, ech3(18.0), 105, 2), 0, 1) * Pas(2.5, 6, dj / U)
    v = T.plaques_voronoi(S, lambda q, nn: 7.0 * (1 + .6 * Fbm(q, ech3(26.0), 107, 2)).clip(.6, 1.6), lambda q, nn: 2.4 + 0 * q[:, 0], rng, 109, gondole=.5)
    w = T.plaques_voronoi(S, lambda q, nn: 1.6 + 0 * q[:, 0], lambda q, nn: 1.7 + 0 * q[:, 0], rng, 111, gondole=.5)
    fend = np.clip(.15 + 1.9 * Fbm(W, ech3(13.0), 113, 2), 0, 1)
    h1 = .55 * Fbm(W, ech3(20.0), 115, 3) + croiss - .34 * fend * np.exp(-v["bord"] / .17) + .14 * v["decal"] * fend
    h1 += -.085 * np.clip(.1 + 1.6 * Fbm(W, ech3(7.0), 117, 3), 0, 1) * np.exp(-w["bord"] / .12)
    h1 += .13 * Fbm(W, ech3(2.6), 119, 5) + .05 * Fbm(W, ech3(.8), 121, 3)
    # les sillons : pierraille et coussins de mousse
    brod = 1.2 * Fbm(W, ech3(3.2), 123, 4) + .5 * Fbm(W, ech3(1.0), 125, 3)
    mous = Pas(.30, .85, creux + .45 * brod + .30 * Pas(16, 4, dj))
    plaque = Pas(.22, .40, Fbm(W, ech3(8.0), 127, 4) + .12 * np.clip(creux, -1, 1)) * Pas(.30, .65, N[:, 2])
    mous = np.clip(np.maximum(mous, .9 * plaque), 0, 1)
    co = T.plaques_voronoi(S, lambda q, nn: .50 * (1 + .9 * Fbm(q, ech3(4.0), 129, 2)).clip(.6, 1.8), lambda q, nn: 1.5 + 0 * q[:, 0], rng, 131, gondole=.55)
    h1 = h1 * (1 - .6 * mous) + mous * (.16 + .15 * (1 - np.exp(-(co["bord"] / .17) ** 1.5)) + .26 * Fbm(W, ech3(2.2), 130, 3) + .14 * brod)
    # la peau sort juste au-dessus du sol de la carte, et rentre dessous à ses bords : pas de marche ni de scintillement
    lu = lambda A: ndimage.map_coordinates(A.astype(np.float32), [M[:, 1] - o[1], M[:, 0] - o[0]], order=1, mode="nearest")
    b = Pas(2, 12, dr) * Pas(1.0, 11.0, lu(loin)) * Pas(.8, 6.0, lu(rue))
    M3 = M + N * ((np.maximum(h1, -.12) + .22) * U * b - .35 * (1 - b))[:, None]
    C = dict(d=adj[0], a=adj[1], bord=np.full(len(M), 9.0), dome=np.zeros(len(M)), sud=np.zeros(len(M)), lev=np.zeros(len(M)), peau=np.zeros(len(M)), marg=np.zeros(len(M)), paup=np.zeros(len(M)), joint=np.zeros(len(M)), strate=v, casse=np.ones(len(M)))
    N3 = T.normales(M3, F)
    c3 = T.creux_multi(M3 / U, N3, *adj, (3, 12, 45))
    cav = .55 * np.clip(c3[0] / .05, -.6, 1) + .75 * np.clip(c3[1] / .16, -.5, 1) + .6 * np.clip(c3[2] / .45, -.4, 1)
    R = np.clip(.82 - .36 * cav, 0, 1) * (1 - .45 * Pas(.5, 5.0, creux)) * (1 - .4 * fend * np.exp(-v["bord"] / .2))
    lich = np.clip(.5 * Pas(.10, .40, Fbm(W, ech3(9.0), 133, 4)) * Pas(.2, 1.2, creux + .8 * brod), 0, 1) * (1 - mous)
    col = np.clip(np.stack([R, mous, lich, np.full(len(M), .9) * (1 - mous)], 1), 0, 1)
    np.savez(ici("ecus%s.npz" % ("_fin" if fin else "")), V=M3.astype(np.float32), F=F, N=N3.astype(np.float32), col=col.astype(np.float32), N0=N.astype(np.float32), dalle=dalle, dj=dj.astype(np.float32),
             couleur=(np.array([.50, .46, .44]) * (1 - col[:, 1:2]) + np.array([.22, .30, .06]) * col[:, 1:2]) * (.25 + .75 * col[:, :1]))
    dire("écus finis")


if __name__ == "__main__":
    if "ecus" in sys.argv[1:]:
        ecus("fin" in sys.argv[1:])
        sys.exit()
    fin = "fin" in sys.argv[1:]
    M, F, N, champ = base(fin)
    dire("base : %d sommets, %d triangles" % (len(M), len(F)))
    p = Peau(M, F, N)
    M3, C = sculpter(p, np.random.default_rng(20))
    col, _ = couleurs(M3, F, C, champ)
    M3 = coussins(M3, F, C, col, 1 - p.marche, np.random.default_rng(21))
    M3, pas_ = Sol().epouser(M3, F)
    col[:, 1] *= 1 - pas_
    R, N3, _ = exposition(M3, F, C, champ)
    col[:, 0] = R * (1 - col[:, 1]) + np.maximum(R, .25) * col[:, 1]
    z = np.stack([C["dome"] + C["peau"] * (M[:, 1] > 130), C["lev"], C["sud"] + C["peau"] * (M[:, 1] <= 130)], 1)
    piece = z[F].sum(1).argmax(1).astype(np.int8)
    np.savez(ici("corps%s.npz" % ("_fin" if fin else "")), V=M3.astype(np.float32), F=F, N=N3.astype(np.float32), col=col.astype(np.float32), piece=piece, N0=N.astype(np.float32),
             dk=C["dk"].astype(np.float32), zones=np.stack([C["dome"], C["sud"], C["marg"], C["peau"] + C["paup"]], 1).astype(np.float32), marche=p.marche.astype(np.float32),
             couleur=(np.array([.50, .46, .40]) * (1 - col[:, 1:2]) * (1 - .6 * col[:, 2:3]) + np.array([.22, .30, .06]) * col[:, 1:2] + np.array([.15, .42, .46]) * .6 * col[:, 2:3]) * (.25 + .75 * col[:, :1]))
    dire("fini")
