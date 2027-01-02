"""Ce qui vit sur Oréa et donne son échelle : arbres courbés par le vent, arbustes, balanes et moules au ras de l'eau, nids, oiseaux posés, filets d'eau.

    python -m tools.titans.oree.vie        lit build/titans/oree/livre.npz, build/titans/oree/corps_fin.npz ; écrit build/titans/oree/vie.npz, build/titans/oree/filets.npz, build/titans/oree/Vie_{BC,N,ORM}.png
                         et build/titans/oree/nids.npy (places des nids, pour les fientes que peint la cuisson)

Rien n'est posé là où l'on marche : ces sols-là sont à la carte. Tailles vraies, en mètres : un pin de 9 m fait six pixels vu du Pont coupé.
Couleur des sommets : R clarté, V part de verdure (elle bouge au vent), B mouillé, A distance au pied (0 à la racine, 1 au bout).
"""
import json
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.spatial import cKDTree

from . import corps as CO
from . import mousse as MO
from . import socle
from . import tete as T
from .sol import Sol
from tools.titans.corps import patine as PA
from .lieux import ici

pas, teinte = PA.pas, PA.teinte
CASES = {"ecorce": 0, "pin": 1, "pin2": 2, "erable": 3, "erable2": 4, "balane": 5, "moule": 6, "brindille": 7, "blanc": 8, "gris": 9, "noir": 10, "bec": 11, "buis": 12, "sec": 13}
N_CASES = 16
normer = T.normer


class Lot:
    """Accumule des triangles ; N et UV par coin, couleur par sommet."""

    def __init__(s):
        s.P, s.T, s.N, s.U, s.C, s.n = [], [], [], [], [], 0

    def ajoute(s, P, F, N, U, C):
        s.P.append(P), s.T.append(F + s.n), s.N.append(N), s.U.append(U), s.C.append(C)
        s.n += len(P)

    def rend(s):
        P, F, N = np.concatenate(s.P), np.concatenate(s.T).astype(np.int32), np.concatenate(s.N).astype(float)
        n = np.cross(P[F[:, 1]] - P[F[:, 0]], P[F[:, 2]] - P[F[:, 0]])
        a = np.linalg.norm(n, axis=1)
        q = a > 1e-10                                                    # un triangle plat (pointe d'une moule) ne sert à rien
        l = np.linalg.norm(N, axis=2, keepdims=True)
        N = np.where(l > .5, N / np.maximum(l, 1e-9), (n / np.maximum(a, 1e-12)[:, None])[:, None])
        return {"P": P, "T": F[q], "N": N[q], "UV": np.concatenate(s.U)[q], "C": np.concatenate(s.C)}


def case(nom, u, v):
    """Place dans la planche : une colonne par matière, u et v de 0 à 1."""
    return np.stack([(CASES[nom] + .06 + .88 * np.clip(u, 0, 1)) / N_CASES, np.clip(v, 0, 1)], -1)


def tube(pts, ray, cotes, nom, ton, pied=(0, 1), mouille=0.0):
    """Un tronc ou une branche le long d'une ligne."""
    pts, ray = np.asarray(pts, float), np.asarray(ray, float)
    n = len(pts)
    d = normer(np.gradient(pts, axis=0))
    a = normer(np.cross(d, [.31, .87, .22]))
    b = np.cross(d, a)
    th = np.linspace(0, 2 * np.pi, cotes + 1)
    nn = np.cos(th)[None, :, None] * a[:, None] + np.sin(th)[None, :, None] * b[:, None]
    P = pts[:, None] + nn * ray[:, None, None]
    i, j = np.mgrid[0:n - 1, 0:cotes]
    q = i * (cotes + 1) + j
    F = np.stack([q, q + 1, q + cotes + 2, q, q + cotes + 2, q + cotes + 1], -1).reshape(-1, 3)
    L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]
    uv = case(nom, np.broadcast_to(th / 2 / np.pi, (n, cotes + 1)), np.broadcast_to((L / max(L[-1], 1e-6))[:, None], (n, cotes + 1))).reshape(-1, 2)
    C = np.column_stack([np.full(n * (cotes + 1), ton), np.zeros(n * (cotes + 1)), np.full(n * (cotes + 1), mouille), np.repeat(np.linspace(*pied, n), cotes + 1)])
    nn = nn.reshape(-1, 3)
    return P.reshape(-1, 3), F, nn[F], uv[F], C


def feuilles(centres, axes, larges, N, nom, ton, pied, rng, vert=1.0):
    """Des feuilles à quatre coins, chacune avec sa nuance."""
    c = len(centres)
    P = np.stack([centres, centres + .42 * axes + larges, centres + axes, centres + .42 * axes - larges], 1)
    v0 = rng.uniform(.02, .80, c)
    uv = case(nom, np.array([.5, 1, .5, 0])[None].repeat(c, 0), v0[:, None] + np.array([0, .08, .18, .08]))
    F = (np.arange(c)[:, None, None] * 4 + np.array([[0, 1, 2], [0, 2, 3]])[None]).reshape(-1, 3)
    C = np.repeat(np.column_stack([np.broadcast_to(ton, c), np.full(c, vert), np.zeros(c), np.broadcast_to(pied, c)]), 4, 0)
    Nn, uv = np.repeat(N, 4, 0), uv.reshape(-1, 2)
    return P.reshape(-1, 3), F, Nn[F], uv[F], C


def arbre(L, p, n, h, essence, vent, rng):
    """Un petit arbre de falaise : il sort de la pente, se redresse, et le vent le couche. Houppes en nuages."""
    haut = np.array([0, 0, 1.0])
    t = np.linspace(0, 1, 9)[:, None]
    base = p - n * .35
    d0 = normer((.8 * n + haut)[None])[0]
    ligne = base + d0 * h * .42 * t + haut * h * .62 * t ** 1.5 + vent * h * (.30 * t ** 2.1) + np.cross(d0, vent) * h * .07 * np.sin(5 * t + rng.uniform(0, 6))
    r = h * .035 * (1 - .8 * t[:, 0]) + .05
    r[0] *= 1.7
    ton = rng.uniform(.7, 1.0)
    L.ajoute(*tube(ligne, r, 6, "ecorce", ton, (0, .5)))
    nb = int(rng.integers(6, 10)) if essence != "buis" else 5
    for k in range(nb):
        s = .38 + .60 * (k + rng.random()) / nb
        x = s * 8
        i = min(int(x), 7)
        o = ligne[i] * (1 - x + i) + ligne[i + 1] * (x - i)
        a = 2.4 * k + rng.uniform(-.5, .5)
        dd = np.array([np.cos(a), np.sin(a), .25]) + .8 * vent
        lb = h * (.40 - .24 * s) * rng.uniform(.8, 1.25)
        tb = np.linspace(0, 1, 4)[:, None]
        br = o + dd * lb * tb + haut * lb * .22 * tb ** 2
        L.ajoute(*tube(br, r[i] * .5 * (1 - .75 * tb[:, 0]) + .025, 4, "ecorce", ton, (.3, .8)))
        ray = lb * rng.uniform(.55, .78) + .25
        nf = int(70 * (ray / 1.0) ** 1.25) + 30
        q = normer(rng.normal(0, 1, (nf, 3))) * (rng.random((nf, 1)) ** .42)
        plat = np.array([1, 1, .42 if essence == "pin" else .62])
        c = br[-1] + q * ray * plat
        dehors = normer(q * [1, 1, .8] + [0, 0, .55])
        if essence == "pin":
            ax = normer(dehors + .5 * rng.normal(0, 1, (nf, 3)) + [0, 0, .3]) * (rng.uniform(.28, .55, nf) * (.6 + .07 * h))[:, None]
            la = normer(np.cross(ax, rng.normal(0, 1, (nf, 3)))) * (.16 * np.linalg.norm(ax, axis=1))[:, None]
            nom = "pin" if rng.random() < .6 else "pin2"
        else:
            ax = normer(.5 * dehors + .9 * rng.normal(0, 1, (nf, 3)) * [1, 1, .4] - [0, 0, .25]) * (rng.uniform(.26, .48, nf) * (.6 + .06 * h))[:, None]
            la = normer(np.cross(ax, dehors + .4 * rng.normal(0, 1, (nf, 3)))) * (.36 * np.linalg.norm(ax, axis=1))[:, None]
            nom = {"erable": ("erable", "erable2"), "buis": ("buis", "pin")}[essence][int(rng.random() < .45)]
        clar = np.clip(.48 + .42 * (q[:, 2] * .8 + .35) + rng.normal(0, .07, nf), .15, 1)     # le dessous de la houppe est à l'ombre
        L.ajoute(*feuilles(c, ax, la, dehors, nom, clar, .5 + .5 * s, rng))


# ================================================================ la mer
def balane(rng, cotes=12):
    """Une balane : six plaques côtelées en cône tronqué, une bouche, deux valves pointues au fond. Taille 1 (diamètre), axe z."""
    th = np.linspace(0, 2 * np.pi, cotes + 1)
    bord = .5 * (1 + .07 * np.cos(6 * th + 1) + .05 * np.cos(cotes * th))
    prof = [(1.06, -.08), (1.0, .05), (.86, .26), (.70, .46), (.56, .58), (.46, .60), (.38, .50), (.30, .22)]
    P = np.array([[bord[j] * r * np.cos(th[j]), bord[j] * r * np.sin(th[j]), z + (.05 * np.cos(6 * th[j]) if .4 < z else 0)] for r, z in prof for j in range(cotes + 1)])
    n = len(prof)
    i, j = np.mgrid[0:n - 1, 0:cotes]
    q = i * (cotes + 1) + j
    F = np.stack([q, q + 1, q + cotes + 2, q, q + cotes + 2, q + cotes + 1], -1).reshape(-1, 3)
    uv = case("balane", np.tile(th / 2 / np.pi, n), np.repeat(np.linspace(0, 1, n), cotes + 1))
    c = np.repeat([.55, .8, .95, 1, 1, .8, .45, .25], cotes + 1)
    b = len(P)
    val = np.array([[-.15, -.02, .24], [.15, -.02, .24], [0, .03, .50], [0, .16, .24], [-.15, .02, .24], [.15, .02, .24], [0, -.16, .24]], float)
    P, F = np.concatenate([P, val]), np.concatenate([F, b + np.array([[1, 3, 2], [3, 0, 2], [4, 6, 2], [6, 5, 2]])])
    uv, c = np.concatenate([uv, case("balane", np.full(7, .5), np.full(7, .9))]), np.r_[c, np.full(7, .6)]
    N = T.normales(P, F)
    return P, F, N, uv, c


def moule():
    """Une moule fermée, dressée : deux valves bombées, pointe en bas. Taille 1, axe z."""
    u, v = np.meshgrid(np.linspace(0, 1, 6), np.linspace(0, 2 * np.pi, 7), indexing="ij")
    w = np.sin(np.pi * u ** .8) ** .7
    P = np.stack([.24 * w * np.cos(v), .13 * w * np.sin(v), u - .12], 2).reshape(-1, 3)
    i, j = np.mgrid[0:5, 0:6]
    q = i * 7 + j
    F = np.stack([q, q + 1, q + 8, q, q + 8, q + 7], -1).reshape(-1, 3)
    return P, F, T.normales(P, F), case("moule", v.ravel() / 2 / np.pi, u.ravel()), .55 + .45 * u.ravel()


def semer_gabarit(L, g, O, Z, tour, taille, haut, mouille, ton):
    """Pose beaucoup de copies d'un petit modèle : place, axe, rotation, taille, étirement de la hauteur."""
    P, F, N, uv, c = g
    k = len(O)
    a = normer(np.cross(Z, np.where(np.abs(Z[:, 2:]) < .9, [[0, 0, 1.0]], [[1.0, 0, 0]])))
    b = np.cross(Z, a)
    ca, sa = np.cos(tour)[:, None], np.sin(tour)[:, None]
    X, Y = a * ca + b * sa, -a * sa + b * ca
    R = np.stack([X, Y, Z], 2)
    S = P[None] * (taille[:, None, None] * np.stack([np.ones(k), np.ones(k), haut], 1)[:, None])
    Q = O[:, None] + np.einsum("kij,knj->kni", R, S)
    nn = np.einsum("kij,nj->kni", R, N)
    F2 = (F[None] + np.arange(k)[:, None, None] * len(P)).reshape(-1, 3)
    C = np.stack([np.clip(c[None] * ton[:, None], 0, 1), np.zeros((k, len(P))), np.repeat(mouille[:, None], len(P), 1), np.zeros((k, len(P)))], 2)
    uvc = np.broadcast_to(uv[F][None], (k, *uv[F].shape)).reshape(-1, 3, 2)
    L.ajoute(Q.reshape(-1, 3), F2, nn.reshape(-1, 3)[F2], uvc, C.reshape(-1, 4))


def rivage(L, M, N, rng):
    """La ceinture de la marée : colonies de balanes géantes, bancs de moules entre elles, rien dans les endroits battus."""
    z = M[:, 2]
    amas = T.Fbm(M / 4.9, T.ech3(3.6), 801, 3) + .6 * T.Fbm(M / 4.9, T.ech3(12.0), 803, 2)
    w = pas(-4.5, -2.0, z) * pas(5.5, 1.5, z + 1.5 * amas) * pas(.02, .30, amas) * (N[:, 2] > -.55)
    cand = np.flatnonzero(w > .05)
    if not len(cand):
        return 0, 0
    j = rng.choice(cand, min(16000, len(cand)), replace=False, p=w[cand] / w[cand].sum())
    d = .45 + 1.9 * rng.random(len(j)) ** 3.2
    garde, arbre = [], {}
    for k, q in enumerate(j):                                            # jamais l'une dans l'autre
        c = tuple(np.floor(M[q] / 2.4).astype(int))
        if all(np.linalg.norm(M[q] - o) > .46 * (d[k] + e) for x in np.ndindex(3, 3, 3) for o, e in arbre.get((c[0] + x[0] - 1, c[1] + x[1] - 1, c[2] + x[2] - 1), ())):
            arbre.setdefault(c, []).append((M[q], d[k]))
            garde.append(k)
        if len(garde) >= 1500:
            break
    j, d = j[garde], d[garde]
    k = len(j)
    axe = normer(N[j] + .22 * rng.normal(0, 1, (k, 3)))
    gab = [balane(rng) for _ in range(1)]
    semer_gabarit(L, gab[0], M[j], axe, rng.uniform(0, 6.28, k), d, rng.uniform(.75, 1.45, k), pas(2.5, .5, z[j]), rng.uniform(.72, 1, k))
    w2 = pas(-4.0, -2.5, z) * pas(2.2, .2, z) * pas(.10, .35, T.Fbm(M / 4.9, T.ech3(2.4), 807, 3)) * (N[:, 2] > -.5)
    cand = np.flatnonzero(w2 > .05)
    nm = 0
    if len(cand):
        j = rng.choice(cand, min(2600, len(cand)), replace=False, p=w2[cand] / w2[cand].sum())
        nm = len(j)
        o = M[j] + .35 * rng.normal(0, 1, (nm, 3))
        semer_gabarit(L, moule(), o, normer(N[j] + .55 * rng.normal(0, 1, (nm, 3))), rng.uniform(0, 6.28, nm), rng.uniform(.5, 1.15, nm), np.ones(nm), np.ones(nm), rng.uniform(.6, 1, nm))
    return k, nm


# ================================================================ les oiseaux
def oiseau(L, p, face, t, sombre, rng):
    """Un grand oiseau de mer posé : corps, tête, bec, queue, ailes repliées, deux pattes. Environ cent cinquante triangles."""
    av = np.array([np.cos(face), np.sin(face), 0.0])
    co = np.array([-av[1], av[0], 0.0])
    u = np.array([0, 0, 1.0])
    pt = lambda a, b, c: p + t * (a * av + b * co + c * u)
    corps = [pt(-.42, 0, .34), pt(-.30, 0, .36), pt(-.08, 0, .42), pt(.14, 0, .50), pt(.26, 0, .62), pt(.32, 0, .74), pt(.38, 0, .80), pt(.45, 0, .79)]
    L.ajoute(*tube(corps, t * np.array([.02, .085, .145, .135, .085, .062, .066, .03]), 8, "blanc", .95))
    L.ajoute(*tube([pt(.43, 0, .80), pt(.52, 0, .785), pt(.60, 0, .755)], t * np.array([.030, .022, .004]), 5, "bec", .9))
    for c in (-1, 1):
        a = np.array([pt(.16, .11 * c, .54), pt(-.10, .15 * c, .50), pt(-.34, .09 * c, .42), pt(-.60, .03 * c, .33)])
        b = np.array([pt(.14, .12 * c, .42), pt(-.10, .155 * c, .35), pt(-.34, .09 * c, .34), pt(-.60, .02 * c, .31)])
        P = np.concatenate([a, b])
        F = np.array([[i, i + 1, i + 5] for i in range(3)] + [[i, i + 5, i + 4] for i in range(3)])
        F = F if c < 0 else F[:, ::-1]
        nn = np.tile(co * c * .9 + u * .3, (8, 1))
        uv = case("noir" if sombre else "gris", np.tile(np.linspace(0, 1, 4), 2), np.repeat([.2, .8], 4))
        L.ajoute(P, F, nn[F], uv[F], np.column_stack([np.full(8, .9), np.zeros(8), np.zeros(8), np.zeros(8)]))
        L.ajoute(*tube([pt(.02, .06 * c, .32), pt(.03, .06 * c, .16), pt(.02, .06 * c, 0)], t * np.array([.016, .012, .016]), 4, "bec", .7))


def nid(L, p, n, r, rng):
    """Un nid de branches : trois couronnes de brindilles croisées, un creux de mousse sèche."""
    for k in range(64):
        a = rng.uniform(0, 6.28)
        h = rng.random()
        c = p + np.array([np.cos(a), np.sin(a), 0]) * r * (.72 + .22 * h + rng.normal(0, .05)) + np.array([0, 0, .12 + .42 * h * r])
        d = np.array([-np.sin(a), np.cos(a), 0]) + rng.normal(0, .28, 3) * [1, 1, .5]
        l = r * rng.uniform(.45, .95)
        L.ajoute(*tube([c - d * l * .5, c + [0, 0, .05], c + d * l * .5], np.array([.03, .042, .02]) * (.7 + .3 * r), 3, "brindille", rng.uniform(.55, 1)))
    q = rng.uniform(-1, 1, (70, 2)) * r * .62
    c = np.column_stack([p[0] + q[:, 0], p[1] + q[:, 1], np.full(70, p[2] + .22)])
    ax = normer(rng.normal(0, 1, (70, 3)) * [1, 1, .3]) * .35
    L.ajoute(*feuilles(c, ax, np.cross(ax, [0, 0, 1.0]) * .3, np.tile([0, 0, 1.0], (70, 1)), "sec", rng.uniform(.6, 1, 70), .0, rng, 0.0))


# ================================================================ l'eau qui goutte
def filets(M, N, mousse, jt, rebord, rng):
    """Des rubans d'eau : sous les mèches du menton, et un ruisselet dans les joints de la carapace. UV : u en travers, v en mètres le long de la chute."""
    L = Lot()
    lignes = []
    z = mousse
    lame = MO.lames_de(z)
    bouts, c = z["P"][lame[:, 2]], z["C"][lame[:, 0]]
    q = np.flatnonzero((c[:, 2] > .86) & (c[:, 3] > .22) & (bouts[:, 2] > 25))
    for j in rng.permutation(q):
        p = bouts[j]
        if all(np.hypot(*(p - o)[:2]) > 7 for o, _, _ in lignes):
            lignes.append((p, 0.0 + rng.uniform(.10, .28), p[2] * rng.uniform(.35, .9)))
        if len(lignes) >= 46:
            break
    n0 = len(lignes)
    for s in jt:
        i = int(np.argmin(np.abs(np.arange(len(rebord)) * 5.0 - s)))
        x, y, zz, f = rebord[i]
        if not (x > 590 and y > -60) or min(np.hypot(x - a, y - b) for a, b in socle.CHUTES) < 24:
            continue
        for _ in range(int(rng.integers(1, 4))):
            p = np.array([x + 1.2 * np.cos(f), y + 1.2 * np.sin(f), zz - 31]) + [rng.normal(0, 1.6), rng.normal(0, 1.6), 0]
            lignes.append((p, rng.uniform(.25, .95), rng.uniform(.45, 1.0) * (zz - 31)))
    for p, large, haut in lignes:
        n = max(int(haut / 3.5), 4)
        t = np.linspace(0, 1, n + 1)
        der = np.column_stack([.9 * np.sin(3 * t + p[0]) * t, .9 * np.cos(2.3 * t + p[1]) * t])
        x = np.column_stack([p[0] + der[:, 0], p[1] + der[:, 1], p[2] - haut * t])
        w = large * (.55 + .75 * t) * (1 + .25 * np.sin(17 * t + p[1]))
        ph = rng.random()
        for a in (.3, 1.87):                                             # deux plans croisés : le filet se voit de partout
            e = np.array([np.cos(a + p[0]), np.sin(a + p[0]), 0])
            P = np.concatenate([x - e * w[:, None], x + e * w[:, None]])
            i = np.arange(n)
            F = np.concatenate([np.stack([i, i + n + 1, i + n + 2], 1), np.stack([i, i + n + 2, i + 1], 1)])
            nn = np.tile(np.cross(e, [0, 0, 1.0]), (len(P), 1))
            uv = np.column_stack([np.repeat([0.0, 1.0], n + 1), np.tile(haut * t / 8, 2)])
            C = np.column_stack([np.tile(np.clip(1.15 * (1 - t ** 2), 0, 1) * pas(0, .03, t), 2), np.full(2 * n + 2, ph), np.tile(t, 2), np.full(2 * n + 2, min(large, 1))])
            L.ajoute(P, F, nn[F], uv[F], C)
    return L.rend(), n0, len(lignes) - n0


# ================================================================ la planche
def planche(cote=1024, graine=5):
    v, u = np.mgrid[0:cote, 0:cote].astype(np.float64) / cote
    k = np.clip((u * N_CASES).astype(int), 0, N_CASES - 1)
    uu = u * N_CASES - k
    Q = np.stack([u.ravel() * 4, v.ravel() * 4, 0 * u.ravel()], 1)
    nu = lambda e, o, g: PA.nuage(Q, e, o, graine + g).reshape(cote, cote)
    n1, n2, fil = nu((.30, .30, 1.), 4, 1), nu((.05, .05, 1.), 3, 2), nu((.022, .5, 1.), 4, 3)
    c, h, rug = np.zeros((cote, cote, 3), np.float32), np.zeros((cote, cote)), np.full((cote, cote), .8)
    T_ = {"ecorce": ("#5A4A3A", "#8A7A62"), "pin": ("#3F5A2C", "#6C8038"), "pin2": ("#506A30", "#8A9444"), "erable": ("#A82218", "#DE5424"), "erable2": ("#8C1A1C", "#C63A20"), "balane": ("#C9C2AC", "#F0EBDA"),
          "moule": ("#1C2230", "#3E4C66"), "brindille": ("#5E4C36", "#9A8460"), "blanc": ("#D8D6CE", "#F4F3EE"), "gris": ("#7E868E", "#A9B0B6"), "noir": ("#26282C", "#4A4E54"), "bec": ("#C9871E", "#E8B040"),
          "buis": ("#4C5E28", "#7D8A3A"), "sec": ("#8A7A46", "#BBA868")}
    for nom, i in CASES.items():
        m = k == i
        a, b = teinte(T_[nom][0]), teinte(T_[nom][1])
        g = fil if nom in ("ecorce", "balane", "brindille", "moule") else .5 * n1 + .7 * n2
        t = np.clip(.5 + .75 * g, 0, 1)[m][:, None]
        c[m] = a * (1 - t) + b * t
        h[m] = .6 * g[m]
    nerv = np.exp(-((uu - .5) / .035) ** 2)
    f = np.isin(k, [CASES[x] for x in ("pin", "pin2", "erable", "erable2", "buis", "sec")])
    c[f] *= (1 - .18 * nerv)[f][:, None]
    cot = np.isin(k, [CASES["balane"]])
    cotes = np.abs(np.sin(uu * np.pi * 18)) ** .6
    c[cot] *= (.72 + .34 * cotes)[cot][:, None]
    c[cot & (v > .87)] *= .62                                            # le pied, toujours mouillé
    h[cot] += .9 * cotes[cot]
    mo = k == CASES["moule"]
    c[mo] *= (.8 + .35 * np.sin(v * 70 + 3 * n1) ** 2)[mo][:, None]
    rug[mo], rug[k == CASES["bec"]], rug[cot] = .28, .45, .7
    gy, gx = np.gradient(h)
    n = np.stack([-gx * 1.6, -gy * 1.6, np.ones_like(h)], 2)
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    o8 = lambda q: (np.clip(q, 0, 1) * 255 + .5).astype(np.uint8)
    return o8(c), o8(n * .5 + .5), o8(np.stack([np.clip(.9 + .2 * n1, 0, 1), np.clip(rug + .06 * n2, 0, 1), 0 * u], 2))


def choisir(M, w, n, ecart, rng):
    """n places tirées selon un poids, jamais à moins de `ecart` mètres l'une de l'autre."""
    w = np.clip(np.nan_to_num(w), 0, None)
    c = np.flatnonzero(w > .05)
    if not len(c):
        return np.zeros(0, int)
    c = rng.choice(c, min(len(c), 6000), replace=False, p=w[c] / w[c].sum())
    pris = []
    for j in c:
        if all(np.linalg.norm(M[j] - M[k]) > ecart for k in pris):
            pris.append(j)
        if len(pris) >= n:
            break
    return np.array(pris, int)


def principal():
    rng = np.random.default_rng(2027)
    z = np.load(ici("livre.npz"))
    c = np.load(ici("corps_pose.npz"))
    M, N, col = [np.concatenate([a, b]) for a, b in ((z["M"].astype(float), c["V"].astype(float)), (z["N"].astype(float), c["N"].astype(float)), (z["col"], c["col"]))]
    N = np.nan_to_num(normer(np.maximum(np.abs(N), 1e-12) * np.sign(N + 1e-15)))
    tete = np.arange(len(M)) < len(z["M"])
    Q = np.concatenate([z["Q"].astype(float), np.full((len(c["V"]), 3), 999.0)])
    vers = np.array([1280., 1290., 107.]) - M                            # seulement la face que l'on voit du Pont coupé ou des rues, jamais le dos coupé des pièces
    vue = ((N * vers).sum(1) > -.12 * np.linalg.norm(vers, axis=1)) & (M[:, 0] > 640)
    libre = Sol().loin(M, 3.0) & vue
    L = Lot()
    vent = np.array([.55, .30, 0.0])                                     # le vent vient de l'ouest-sud-ouest : tout penche vers l'avant du Titan
    mou = col[:, 1]
    # arbres et arbustes : dans la mousse, sur la nuque, l'arcade, le haut de la paupière du dôme et la tranche de la carapace
    nuq = tete & (Q[:, 0] < 6) & (Q[:, 0] > -95)
    w = libre * pas(.45, .8, mou) * pas(.05, .45, N[:, 2])
    ja = choisir(M, w * (nuq * 1.0 + ~tete * 1.2), 74, 8.5, rng)
    genre, hauts = [], []
    for j in ja:
        g = "erable" if rng.random() < .24 else "pin"
        genre.append(g)
        hauts.append(rng.uniform(4.0, 10.5) * (1.1 if g == "pin" else .9))
        arbre(L, M[j], N[j], hauts[-1], g, vent * rng.uniform(.6, 1.3), rng)
    bosquets = 1 + 2 * (T.Fbm(M / 4.9, T.ech3(5.0), 811, 2) > .1)
    # le front et la nuque en portent le plus : à côté d'eux, l'œil du Titan retrouve sa taille
    front = tete & (Q[:, 2] > 12) & (Q[:, 0] > -12) & (Q[:, 0] < 31)
    wb = libre * pas(.10, .45, N[:, 2]) * (pas(.45, .8, mou) * (1 + 1.5 * nuq) + 2.2 * front * pas(.12, .5, mou + .25 * (T.Fbm(M / 4.9, T.ech3(2.5), 813, 2) > .12))) * bosquets
    jb = choisir(M, wb, 420, 2.4, rng)
    for j in jb:
        arbre(L, M[j], N[j], rng.uniform(.9, 2.9) * (.8 if front[j] else 1.0), "buis", vent, rng)
    nb, nm = rivage(L, M[vue], N[vue], rng)
    # nids : replats de l'arcade, de la joue, du front ; l'un des deux oiseaux est posé à côté
    arc = tete & (Q[:, 2] > 10) & (Q[:, 0] > -20) & (Q[:, 0] < 30)
    dome = ~tete & (M[:, 2] > 95)
    jn = choisir(M, libre * pas(.55, .85, N[:, 2]) * pas(.5, .2, mou) * (arc * 1.0 + dome * .5), 16, 15.0, rng)
    nids = []
    for j in jn:
        r = rng.uniform(.95, 1.5)
        nid(L, M[j] + N[j] * .1, N[j], r, rng)
        nids.append([*M[j], r])
        oiseau(L, M[j] + np.array([.25 * r, .1, .30]), rng.uniform(0, 6.28), rng.uniform(.85, 1.1), rng.random() < .35, rng)
    # troupes d'oiseaux posés : ils regardent tous le vent
    w = libre * pas(.45, .8, N[:, 2]) * (arc * 1.5 + (tete & (Q[:, 0] > 28)) * 1.2 + dome * .8) * (T.Fbm(M / 4.9, T.ech3(4.0), 821, 2) > .12) * pas(.6, .2, mou)
    jo = choisir(M, w, 96, 1.5, rng)
    for j in jo:
        oiseau(L, M[j], np.arctan2(-vent[1], -vent[0]) + rng.normal(0, .5), rng.uniform(.75, 1.05), rng.random() < .3, rng)
    r = L.rend()
    np.savez(ici("vie.npz"), **{k: v.astype(np.float32) if k != "T" else v for k, v in r.items()})
    np.save(ici("nids.npy"), np.array(nids))
    place = lambda j: [round(float(v), 2) for v in M[j]]
    Path(ici("places.json")).write_text(json.dumps({
        "repere": "mètres de la carte, x est, y nord, z haut", "pourquoi": "là où un héros passe à moins de 30 m, un vrai arbre du décor peut prendre la place du mien",
        "arbres": [{"lieu": place(j), "essence": g, "hauteur": round(float(h), 1)} for j, g, h in zip(ja, genre, hauts)],
        "arbustes": [place(j) for j in jb], "nids": [place(j) for j in jn], "oiseaux": [place(j) for j in jo]}, ensure_ascii=False, indent=0))
    _, reb = socle.donnees()
    jt = CO.fentes_du_rebord()[0]                                        # l'eau suinte par les fentes de la tranche
    mz = np.load(ici("mousse.npz"))
    f, a, b = filets(M, N, {k: mz[k] for k in ("P", "T", "C")}, jt, reb, rng)
    np.savez(ici("filets.npz"), **{k: v.astype(np.float32) if k != "T" else v for k, v in f.items()})
    for k, im in zip(("BC", "N", "ORM"), planche()):
        Image.fromarray(im).save(ici(f"Vie_{k}.png"))
    print(len(ja), "arbres dont", genre.count("erable"), "érables,", len(jb), "arbustes,", nb, "balanes,", nm, "moules,", len(jn), "nids,", len(jo), "oiseaux,", a, "filets de mousse,", b, "ruisselets ;", len(r["T"]), "+", len(f["T"]), "triangles")
    print("places fausses :", int((~np.isfinite(r["P"])).sum()), "normales fausses :", int((np.abs(np.linalg.norm(r["N"], axis=2) - 1) > .05).sum()))


if __name__ == "__main__":
    principal()
