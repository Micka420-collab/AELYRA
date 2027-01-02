"""Le basalte de Cindre, orgue par orgue : les colonnes du dos, la couronne, le casque, la barbe et la massue.

    python -m tools.titans.cindre.orgues [--pose arret|pas]      écrit build/titans/cindre/piece_{Carapace,Orgues}_<pose>.npz et T_AEL_CIN_Loin_Basalte_{BC,N,ORM}.png

Chaque orgue est un vrai prisme : pans plats, coins abattus, tronçons décalés, bouts cassés. Une seule planche sert à tous, rangée par lanières :
quarante-huit pans de dix mètres, quarante-huit dessus, une lanière d'arêtes usées et une de braise. Un pan y tombe au hasard de son orgue, compté
depuis le haut : la cendre et le lichen sont donc toujours au sommet, la suie dessous, quelle que soit la hauteur de la colonne.
Masques des sommets : R creux et arêtes, V cendre et lichen, B mer, A braise.
"""
from __future__ import annotations

import argparse
import math

import numpy as np
from PIL import Image
from scipy.spatial import Voronoi

from ..corps import patine as PA
from . import corps as C

pas, nuage, teinte, _vers = PA.pas, PA.nuage, PA.teinte, PA._vers
COTE = 2048
LANIERES, RANGS = 24, 2                                                  # pans : 24 lanières de 1/32 sur deux rangs, chacun haut comme 200 m
LARGE, HAUT = 10.0, 200.0
DESSUS = (.75, 1 / 16, 3)                                                # dessus : trois colonnes de cases de 1/16, vingt mètres chacune
ARETE, BRAISE = .953125, .984375                                         # milieu des deux dernières lanières, larges de 1/32


class Lot:
    """Des faces qu'on empile : coins, normale, UV et masques, tout par coin."""

    def __init__(s):
        s.P, s.N, s.U, s.M, s.coins = [], [], [], [], []

    def quad(s, a, b, c, d, n, u, m):
        for i in ((0, 1, 2), (0, 2, 3)):
            s.P.append([(a, b, c, d)[k] for k in i]), s.N.append([n] * 3), s.U.append([u[k] for k in i]), s.M.append([m[k] for k in i])

    def tri(s, a, b, c, n, u, m):
        s.P.append([a, b, c]), s.N.append([n] * 3), s.U.append(u), s.M.append(m)

    def allumer(s, feu):
        """Les coins abattus, d'un coup : ceux que la chaleur gagne prennent la lanière de braise, les autres celle des arêtes usées."""
        if not s.coins:
            return
        f = (feu(np.array([c[0] for c in s.coins]).reshape(-1, 3)) if feu else np.zeros(4 * len(s.coins))).reshape(-1, 4)
        for (p, nn, prof), q in zip(s.coins, f):
            x = BRAISE if q.max() > .30 else ARETE
            s.quad(*p, nn, [(x + .012 * e, .04 + .92 * (t % 128) / 128) for e, t in zip((-1, 1, 1, -1), prof)], [(.80, 0, 0, k) for k in q])
        s.coins = []

    def tableaux(s):
        return tuple(np.array(x, float) for x in (s.P, s.N, s.U, s.M))


def abattre(poly, coupe):
    """Les coins du polygone coupés : (2n points, n côtés puis n coins alternés). Le segment 2k est le côté k, le segment 2k+1 le coin qui le suit."""
    q = np.roll(poly, -1, 0)
    l = np.linalg.norm(q - poly, axis=1)
    c = np.minimum(coupe, .30 * np.minimum(l, np.roll(l, 1)))            # au sommet k, entre le côté k-1 et le côté k
    d = (q - poly) / l[:, None]
    out = np.empty((2 * len(poly), 2))
    out[0::2] = poly + d * c[:, None]
    out[1::2] = q - d * np.roll(c, -1)[:, None]
    return out


def uv_pan(rng_, s, depuis_haut):
    """Un point d'un pan : s mètres depuis le milieu du pan, et sa profondeur sous le haut de l'orgue."""
    k = rng_ % (LANIERES * RANGS)
    u = (k % LANIERES + .5 + np.clip(s / LARGE, -.47, .47)) / 32
    return u, 1 - (k // LANIERES + np.clip(depuis_haut / HAUT, .002, .998)) / RANGS


def uv_dessus(rng_, x, y):
    u0, c, n = DESSUS
    k = rng_ % (n * 16)
    return u0 + c * (k % n + .5 + np.clip(x / 20, -.47, .47)), c * (k // n + .5 + np.clip(y / 20, -.47, .47))


def orgue(lot, axe, profil, t0, t1, vus, rng, haut, bas=True, plat=False, conique=1.0):
    """Un orgue : `axe` = (origine, u, v, w) ; profil (n,2) dans (u, v), sens direct ; de t0 à t1 le long de w.
    vus : pour chaque côté, les intervalles à montrer. haut : biais du bout (pu, pv)."""
    o, u, v, w = axe
    n, tirage = len(profil), int(rng.integers(1 << 30))
    place = lambda p, t: o + p[0] * u + p[1] * v + t * w
    coupe = rng.uniform(1.0, 1.9, n) * min(1.0, np.ptp(profil[:, 0]) / 15)
    # tronçons : chacun a glissé un peu, aucun n'a tout à fait la taille du voisin
    bornes = [t0]
    while bornes[-1] < t1 - 14:
        bornes.append(min(t1, bornes[-1] + rng.uniform(17, 52)))
    bornes[-1] = t1
    L = len(bornes) - 1
    glisse, taille, tour = rng.normal(0, 0 if plat else .45, (L, 2)), rng.uniform(.95, 1.055, L), np.radians(rng.normal(0, 1.6, L))
    casse = np.where(rng.random(2 * n) < .26, rng.uniform(1.0, 6.0, 2 * n), 0) * (not plat)
    casse_bas = np.where(rng.random(2 * n) < .35, rng.uniform(1.0, 8.0, 2 * n), 0)
    anneaux = []
    for k in range(L):
        a = abattre(profil, coupe) * taille[k] * (1 - (1 - conique) * (bornes[k] - t0) / max(t1 - t0, 1))
        c, s = math.cos(tour[k]), math.sin(tour[k])
        anneaux.append(a @ np.array(((c, s), (-s, c))) + glisse[k])
    for k, a in enumerate(anneaux):
        b = np.roll(a, -1, 0)
        ta, tb = bornes[k], bornes[k + 1]
        for j in range(2 * n):
            coin, cote = j % 2, j // 2
            montre = vus[cote] if not coin else vus[cote] + vus[(cote + 1) % n]
            if not montre:
                continue
            e = b[j] - a[j]
            l = np.linalg.norm(e)
            if l < .05:
                continue
            nn = (e[1] * u - e[0] * v) / l
            lo, hi = max(ta, min(m[0] for m in montre)), min(tb, max(m[1] for m in montre))
            if hi - lo < .2:
                continue
            h0 = hi - (casse[j] + haut @ a[j] * -1 if k == L - 1 and hi == t1 else 0)
            h1 = hi - (casse[(j + 1) % (2 * n)] + haut @ b[j] * -1 if k == L - 1 and hi == t1 else 0)
            b0, b1 = (lo + casse_bas[j], lo + casse_bas[(j + 1) % (2 * n)]) if k == 0 and bas and lo == t0 else (lo, lo)
            p = [place(a[j], b0), place(b[j], b1), place(b[j], h1), place(a[j], h0)]
            if coin:
                lot.coins.append((p, nn, [t1 - t for t in (b0, b1, h1, h0)]))
            else:
                lot.quad(*p, nn, [uv_pan(tirage + 7 * cote, x, t1 - t) for x, t in ((-l / 2, b0), (l / 2, b1), (l / 2, h1), (-l / 2, h0))], [(.5, 0, 0, 0)] * 4)
        if k + 1 < L:                                                    # le rebord entre deux tronçons, vu du dessus ou du dessous
            c, t = anneaux[k + 1], tb
            for j in range(2 * n):
                cote = j // 2
                if not (vus[cote] or vus[(cote + 1) % n]):
                    continue
                i = (j + 1) % (2 * n)
                deborde = np.linalg.norm(a[j] + a[i]) > np.linalg.norm(c[j] + c[i])
                q = [place(a[j], t), place(a[i], t), place(c[i], t), place(c[j], t)]
                lot.quad(*(q if deborde else q[::-1]), w if deborde else -w, [(ARETE + .008 * x, .5 + .01 * y) for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1))], [(.45, 0, 0, 0)] * 4)
    a, m = anneaux[-1], anneaux[-1].mean(0)
    bout = [place(x, t1 - casse[j] + haut @ x) for j, x in enumerate(a)]
    sommet = place(m, t1 + haut @ m)
    for j in range(2 * n):
        i = (j + 1) % (2 * n)
        q = np.cross(bout[i] - bout[j], sommet - bout[j])
        if np.linalg.norm(q) < 1e-6:
            continue
        coins = [uv_dessus(tirage, *(x - m)) if w[2] > .6 else uv_pan(tirage, .8 * (x - m)[0], 120 + (x - m)[1]) for x in (a[j], a[i], m)]         # la cendre ne tient que sur un bout qui regarde le ciel
        lot.tri(bout[j], bout[i], sommet, q / np.linalg.norm(q), coins, [(.62, .8 * (w[2] > .6), 0, 0)] * 3)
    if bas:
        a, m = anneaux[0], anneaux[0].mean(0)
        bout, creux = [place(x, t0 + casse_bas[j]) for j, x in enumerate(a)], place(m, t0 + 1.5)
        for j in range(2 * n):
            i = (j + 1) % (2 * n)
            q = np.cross(bout[j] - bout[i], creux - bout[i])
            if np.linalg.norm(q) < 1e-6:
                continue
            lot.tri(bout[i], bout[j], creux, q / np.linalg.norm(q), [uv_pan(tirage, .8 * (x - m)[0], 150 + (x - m)[1]) for x in (a[i], a[j], m)], [(.35, 0, 0, 0)] * 3)


def brasier(P):
    """La chaleur remonte entre les orgues, par plages, depuis la chair : de 0 à 1."""
    z = P[:, 2]
    return pas(-.02, .34, nuage(P, (105.,) * 3, 3, 551) + .25 * nuage(P, (24.,) * 3, 2, 513)) * pas(368., 296., z) * pas(244., 262., z)


def mosaique():
    """Les colonnes du dos : {(i, j): (graine, haut, bas, polygone, voisins)}."""
    ij = [(i, j) for i in range(-34, 35) for j in range(-20, 21)]
    G = np.array([C._graine(i, j) for i, j in ij])
    vo, H = Voronoi(G), [C.sommet(g[0], g[1], i, j) for g, (i, j) in zip(G, ij)]
    aretes = {}
    for (a, b), r in zip(vo.ridge_points, vo.ridge_vertices):
        if -1 not in r:
            aretes.setdefault(a, []).append((b, r)), aretes.setdefault(b, []).append((a, r))
    out = {}
    for k, g in enumerate(G):
        if H[k][0] < 0:
            continue
        cotes = []
        for n, (p, q) in aretes[k]:
            p, q = vo.vertices[p] - g, vo.vertices[q] - g
            if p[0] * q[1] - p[1] * q[0] < 0:
                p, q = q, p
            if np.linalg.norm(p - q) > 1.0:                              # un côté d'un pas n'est qu'un coin
                cotes.append((math.atan2(*(.5 * (p + q))[::-1]), p, q, n))
        cotes.sort(key=lambda c: c[0])
        poly = np.array([c[1] for c in cotes])
        out[k] = (g, *H[k], poly, [c[3] for c in cotes], all(H[c[3]][0] > 0 for c in cotes))
    return out


def dos(rng):
    """Les orgues du dos : seuls les pans que rien ne cache sont dessinés."""
    lot, M = Lot(), mosaique()
    Z = np.eye(3)
    for k, (g, haut, bas, poly, voisins, _) in M.items():
        vus = []
        for n in voisins:
            if n not in M or not M[n][5]:                                # derrière le premier rang, tout est dessiné : on voit entre les colonnes
                vus.append([(bas, haut)])
                continue
            h, b = M[n][1], M[n][2]
            vus.append([(x, y) for x, y in ((max(bas, h - 2), haut), (bas, min(haut, b + 2))) if y - x > .5])
        ville = (abs(g[0] / (C.DEMI_VILLE[0] + 14)) ** 3 + abs(g[1] / (C.DEMI_VILLE[1] + 14)) ** 3) ** (1 / 3) < 1
        dehors = not all(n in M for n in voisins) or C.rond(*g) > .80
        orgue(lot, (np.array((*g, 0.0)), *Z), poly, bas, haut, vus, rng, np.zeros(2) if ville else rng.uniform(-.06, .06, 2), bas=dehors, plat=ville)
    lot.allumer(brasier)
    return lot


def taillis(P, rng):
    """Les prismes de la couronne, de la tête et de la queue, tels que corps.prismes les place."""
    lot = Lot()
    for p in P:
        w, u = p[3:6], p[6:9]
        v = np.cross(w, u)
        r = 1 + .10 * np.sin(5.1 * np.arange(6) + p[12] * 40)
        an = np.arange(6) * np.pi / 3
        A = np.stack([np.cos(an), np.sin(an)], 1)
        poly = np.array([np.linalg.solve(np.stack([A[k - 1], A[k]]), p[9] * np.array([r[k - 1], r[k]])) for k in range(6)])
        orgue(lot, (p[:3], u, v, w), poly, -8.0, p[11], [[(-8.0, p[11])]] * 6, rng, np.array([p[12], .35 * p[12]]) * .8, bas=False, conique=p[10] / p[9])
    lot.allumer(None)
    return lot


def fermer(lot, champ, cache=-4.0):
    """Sans ce qui dort dans la chair ou dans la roche ; occlusion lue dans le champ de la bête. Rend (P, T, N par coin, UV, masques par sommet)."""
    G, o, h = champ
    P, N, U, M = lot.tableaux()
    d = C.lire(G, o, h, P.reshape(-1, 3)).reshape(-1, 3)
    q = d.max(1) > cache
    P, N, U, M = P[q], N[q], U[q], M[q]
    X, Y = P.reshape(-1, 3), N.reshape(-1, 3)
    ao = np.clip(C.lire(G, o, h, X + Y * 9) / 9, 0, 1) * .45 + np.clip(C.lire(G, o, h, X + Y * 30) / 30, 0, 1) * .55
    M = M.reshape(-1, 4)
    M[:, 0] = np.clip(M[:, 0] + .85 * (ao - .70), 0, 1)
    mou = .35 * nuage(X, (34.,) * 3, 3, 561) + .25 * nuage(X, (9.,) * 3, 2, 563)
    M[:, 1] = np.clip(M[:, 1] + mou, 0, 1) * pas(.05, .5, Y[:, 2])
    a = np.column_stack([np.round(X, 3), np.round(Y, 3), np.round(U.reshape(-1, 2), 5), np.round(M, 3)])
    _, k, i = np.unique(a, axis=0, return_index=True, return_inverse=True)
    T = i.reshape(-1, 3).astype(np.int32)
    return {"P": X[k].astype(np.float32), "T": T, "N": N.astype(np.float32), "UV": U.astype(np.float32), "C": M[k].astype(np.float32), "ao": ao[k].astype(np.float32)}


# ================================================================ la planche
def planche(cote=COTE):
    """(couleur, relief, ORM) du basalte, en octets."""
    v, u = np.mgrid[0:cote, 0:cote].astype(np.float64)
    u, v = ((u + .5) / cote).ravel(), (1 - (v + .5) / cote).ravel()
    n = len(u)
    lan, rang = np.floor(u * 32).astype(int), np.floor((1 - v) * RANGS).astype(int)
    pan, dessus, arete, feu = u < .75, (u >= .75) & (u < .9375), (u >= .9375) & (u < .96875), u >= .96875
    k = np.where(pan, lan + LANIERES * rang, 100 + np.floor((u - .75) * 16).astype(int) + 3 * np.floor(v * 16).astype(int))
    k = np.where(arete | feu, 200, k)
    x = np.where(pan, ((u * 32) % 1 - .5) * LARGE, np.where(dessus, (((u - .75) * 16) % 1 - .5) * 20, ((u * 32) % 1 - .5) * 2.4))
    prof = np.where(pan, (((1 - v) * RANGS) % 1) * HAUT, np.where(dessus, ((v * 16) % 1 - .5) * 20, (1 - v) * 128))
    P = np.stack([x, 53.0 * k, prof], 1)                                 # chaque lanière a son propre morceau de bruit
    grand, moyen, petit, grain, fin = (nuage(P, (m,) * 3, o, g) for m, o, g in ((40., 3, 711), (13., 4, 713), (4., 4, 717), (1.2, 3, 719), (.4, 2, 721)))
    alea = np.random.default_rng(5).random((300, 4))[k]
    # la pierre
    c = _vers(np.broadcast_to(teinte("#2B2826"), (n, 3)).astype(np.float32).copy(), teinte("#4B4641"), pas(.05, .95, alea[:, 0] + .35 * moyen))
    c = _vers(c, teinte("#40332A"), .60 * pas(.0, .5, moyen - .3 * grand + .5 * (alea[:, 1] - .5)))
    c = _vers(c, teinte("#604029"), .50 * pas(.25, .62, petit + .5 * moyen))
    coule, large = nuage(P, (1.5, 1.5, 34.), 3, 723), nuage(P, (4.5, 4.5, 90.), 3, 727)
    suie = pas(.02, .5, coule + .7 * large) * pas(4., 30., prof) * pan
    c = _vers(c, teinte("#161413"), .62 * suie)
    c = _vers(c, teinte("#8A837A"), .26 * pas(.30, .7, nuage(P, (1.0, 1.0, 26.), 3, 729) - .3 * large) * pan)
    # les joints des tambours : bombés, jamais à la même hauteur d'une lanière à l'autre
    w = prof + 2.2 * (x / 5) ** 2 * (alea[:, 2] - .5) * 2 + .35 * petit + 40 * alea[:, 3]
    pas_ = 9.0 + 5.0 * alea[:, 1]
    q = np.abs((w / pas_ + .18 * np.sin(.9 * np.floor(w / pas_))) % 1 - .5) * pas_                                   # mètres jusqu'au milieu d'un tambour
    joint = pas(pas_ / 2 - .42, pas_ / 2 - .10, q) * pan
    levre = pas(pas_ / 2 - 1.5, pas_ / 2 - .5, q) * pan * (1 - joint)
    c = _vers(c, teinte("#0D0B0A"), .80 * joint)
    c = _vers(c, teinte("#6E675F"), .34 * levre * pas(-.2, .4, petit))
    bord = pas(.36, .49, np.abs(x) / LARGE) * pan                        # les arêtes verticales sont usées, plus pâles
    c = _vers(c, teinte("#645D55"), .46 * bord * pas(-.35, .35, petit))
    eclat = PA.cellules(P, 5.5, 731)
    conque = pas(.34, .22, eclat[:, 0]) * (eclat[:, 2] > .72) * (pan | dessus)                                       # un éclat sauté : la pierre fraîche, plus noire
    c = _vers(c, teinte("#1B1918"), .60 * conque)
    # la cendre et les lichens tiennent en haut
    cendre = np.where(dessus, pas(-.75, .1, petit + .5 * moyen), pas(7., .5, prof + 6 * petit) * pan)
    c = _vers(c, teinte("#8D867D"), .66 * cendre)
    lich = np.zeros(n)
    for maille, graine, seuil, coul, force in ((3.2, 741, .44, "#B5662A", .85), (1.9, 743, .42, "#C7923A", .75), (4.6, 747, .46, "#A3A995", .60)):
        f = PA.cellules(P, maille, graine)
        m = pas(seuil + .10, seuil - .08, f[:, 0] + .16 * grain) * (f[:, 2] > .46) * np.where(dessus, 1.0, pas(62., 6., prof + 30 * moyen) * pan) * pas(-.15, .3, nuage(P, (11.,) * 3, 3, graine + 5) + .3 * petit)
        c = _vers(c, teinte(coul), force * m)
        lich = np.maximum(lich, m)
    c = c * (1 + .13 * petit + .10 * grain + .05 * fin)[:, None]
    # l'arête usée, et la braise
    c = np.where(arete[:, None], _vers(_vers(np.broadcast_to(teinte("#3C3733"), (n, 3)).astype(np.float32).copy(), teinte("#6C645B"), pas(-.2, .5, petit + .6 * moyen)), teinte("#181514"), .6 * pas(.1, .5, coule)), c)
    chaud = pas(1.15, .15, np.abs(x) + .35 * petit + .2 * grain) * pas(-.9, .3, moyen + .5 * petit)
    c = np.where(feu[:, None], _vers(_vers(np.broadcast_to(teinte("#3A140A"), (n, 3)).astype(np.float32).copy(), teinte("#F2590F"), pas(.05, .55, chaud)), teinte("#FFC163"), pas(.55, 1., chaud)), c)
    h = .05 * petit + .05 * grain + .015 * fin + .10 * moyen - .34 * joint - .10 * bord - .22 * conque + .05 * coule * pan + .05 * lich + .05 * cendre * petit
    px = np.where(pan, LARGE * 32, np.where(dessus, 320, 2.4 * 32)) / cote, np.where(pan, HAUT * RANGS, np.where(dessus, 320, 128)) / cote
    gy, gx = np.gradient(h.reshape(cote, cote))
    gx, gy = gx / px[0].reshape(cote, cote), gy / px[1].reshape(cote, cote)
    gx[:, 1:-1][np.abs(np.diff(lan.reshape(cote, cote), axis=1))[:, 1:] + np.abs(np.diff(lan.reshape(cote, cote), axis=1))[:, :-1] > 0] = 0         # pas de relief en travers de deux lanières
    nm = np.stack([-np.clip(gx, -1.5, 1.5), -np.clip(gy, -1.5, 1.5), np.ones_like(gx)], 2)                            # relief DirectX : le vert descend
    nm /= np.linalg.norm(nm, axis=2, keepdims=True)
    rug = np.clip(.76 + .08 * petit + .12 * cendre - .10 * bord + .06 * lich - .10 * conque, .3, 1)
    occ = np.clip(1 - .65 * joint - .25 * conque, 0, 1)
    o8 = lambda a: (np.clip(a, 0, 1).reshape(cote, cote, 3) * 255 + .5).astype(np.uint8)
    return o8(c), o8(nm * .5 + .5), o8(np.stack([occ, rug, 0 * rug], 1))


def batir(pose="arret", graine=29):
    """{"Carapace": ..., "Orgues": ...} et le champ qui a servi à l'ombre."""
    Gc, Gr, o, _ = C.grilles(pose, 3.0)
    champ = (np.minimum(Gc, Gr), o, 3.0)
    d, m = C.prismes(pose=pose)
    lot = dos(np.random.default_rng(graine))
    plus = taillis(d, np.random.default_rng(graine + 1))
    for a in ("P", "N", "U", "M"):
        getattr(lot, a).extend(getattr(plus, a))
    return {"Carapace": fermer(lot, champ), "Orgues": fermer(taillis(m, np.random.default_rng(graine + 2)), champ)}


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--pose", choices=("arret", "pas"), default="arret")
    o = a.parse_args()
    C.SORTIE.mkdir(parents=True, exist_ok=True)
    for nom, m in batir(o.pose).items():
        np.savez(C.SORTIE / f"piece_{nom}_{o.pose}.npz", **m)
        print(nom, len(m["T"]), "triangles,", len(m["P"]), "sommets")
    for s, im in zip(("BC", "N", "ORM"), planche()):
        Image.fromarray(im).save(C.SORTIE / f"T_AEL_CIN_Loin_Basalte_{s}.png", compress_level=4)


if __name__ == "__main__":
    main()
