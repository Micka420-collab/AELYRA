"""La mousse qui pend d'Oréa : franges du bec et du menton, guirlandes derrière la joue, longues mèches devant la gorge, drapés de la lèvre.

    python -m tools.titans.oree.mousse      lit build/titans/oree/livre.npz et build/titans/oree/corps_fin.npz, écrit build/titans/oree/mousse.npz (mètres de la carte)
                          et build/titans/oree/Mousse_{BC,N,ORM}.png

Une guirlande a une âme qui tombe droit, suit la peau tant qu'elle avance sous elle, puis pend dans le vide. Autour, des brins serrés en haut
s'écartent puis se rejoignent à la pointe ; chacun porte des lames d'un mètre à peine, serrées comme un poil mouillé, autour d'un cœur sombre qui
ferme la masse. La mousse couchée reçoit le même duvet, plus court : sa silhouette n'est jamais lisse.
"""
import math
import sys

import numpy as np
from PIL import Image
from scipy import ndimage
from scipy.spatial import cKDTree

from . import tete as T
from .sol import Sol
from tools.titans.corps import patine as PA
from .lieux import ici

pas, teinte = PA.pas, PA.teinte
L_TETE = 62.0                                                            # longueur de la tête, en unités de 4,9 m
# zone : touffes, brins par touffe, longueur courante et longueur des plus longues (unités), écart entre touffes, étalement d'une touffe
ZONES = {
    "pointe":  (7, (3, 6), 3.0, 10.0, 1.1, .45),
    "menton":  (72, (4, 9), 4.6, 19.0, 1.35, .70),
    "gorge":   (58, (4, 9), 4.0, 16.0, 2.4, .90),
    "machoire": (16, (3, 6), 1.6, 6.0, 2.6, .55),
    "joue":    (26, (3, 6), 1.2, 4.0, 1.8, .45),
    "arcade":  (8, (2, 5), .9, 2.4, 1.6, .35),
    "rideau":  (120, (6, 13), 5.0, 24.0, 1.05, .85),
    "seules":  (11, (3, 6), 20.0, 33.0, 2.8, .30),
    "nuque":   (55, (5, 10), 3.0, 12.0, 1.9, .85),
}


def accroches(z, rng):
    """Les points d'où pendent les touffes : (place, normale, longueur, zone)."""
    W, Q, N, V = T.depuis_carte(z["M"]), z["Q"].astype(float), z["N"], z["col"][:, 1]
    x, y, h = Q.T
    ay = np.abs(y)
    An = T.anatomie()
    E = T.echine()
    Nw = T.depuis_carte(z["M"] + N) - W
    Nw = np.nan_to_num(Nw / np.maximum(np.linalg.norm(Nw, axis=1, keepdims=True), 1e-9))
    Z = T.zones(Q, T.tourne(Nw, x, E, True), An)
    Pas = T.Pas
    dessous, flanc = Pas(-.05, -.50, Nw[:, 2]), Pas(.75, .30, np.abs(Nw[:, 2]))
    arbre = cKDTree(W[::4])
    v = V[::4]
    # lisière basse de la mousse : de la mousse ici et au-dessus, de la pierre au-dessous
    lis = np.zeros(len(W))
    i = np.flatnonzero((flanc > .15) & (V > .45) & (x < 4))
    lit = lambda dz: v[arbre.query(W[i] + [0, 0, dz], k=6, workers=T.FILS)[1]].mean(1)
    lis[i] = Pas(.55, .15, lit(-1.8)) * Pas(.35, .75, lit(1.0))
    mou = np.zeros(len(W))
    mou[i] = V[i]
    paquets = Pas(-.05, .16, T.Fbm(W, T.ech3(5.5), 911, 2))
    larges = Pas(-.15, .20, T.Fbm(W, T.ech3(15.0), 917, 2))
    xi, dl = Z["xi"], Z["delta"]
    poids = {
        "pointe": np.exp(-((x - 41) / 3.5) ** 2) * Pas(5, 2, ay) * Pas(-9.0, -11.5, h) * Pas(-25, -20, h),
        "menton": dessous * paquets * (dl < 0) * Pas(9, 17, x) * (xi > 1.15) * Pas(16, 12, ay),
        "gorge": dessous * paquets * Pas(-58, -36, x) * Pas(15, 8, x) * Pas(-.4, .25, y / 22) * (h < -12),
        "machoire": np.exp(-((xi - 1.05) / .18) ** 2) * (dl < 0) * Pas(-24, -16, x) * Pas(10, 0, x) * Pas(.05, -.25, Nw[:, 2]),
        "joue": np.clip(Z["flanc"] + Z["joue"], 0, 1) * Pas(.35, .7, V) * Pas(-26, -20, x) * (h > -14) * flanc,
        "arcade": np.exp(-((Z["r_oeil"] - 5.8) / .9) ** 2) * (h > 11.5) * (ay > 13) * (np.abs(x - 6) < 10),
        "rideau": (lis * (.25 + .75 * larges) + .25 * mou * flanc) * flanc * Pas(-64, -52, x) * Pas(-6, -16, x) * (h < 13),
        "seules": lis * flanc * Pas(-58, -50, x) * Pas(-18, -26, x) * (h < 6) * (h > -24),
        "nuque": (lis + .15 * mou) * flanc * (.3 + .7 * larges) * Pas(-50, -60, x) * Pas(-80, -74, x),
    }
    place = {k: [] for k in ("p", "n", "l", "zone")}
    for nom, w in poids.items():
        n, _, moy, lon, ecart, _ = ZONES[nom]
        w = np.nan_to_num(np.clip(w, 0, None))
        w = np.where(w > .2, w, 0)
        if w.sum() == 0:
            continue
        cand = rng.choice(len(W), min(9000, int((w > 0).sum())), replace=False, p=w / w.sum())
        pris = np.zeros((0, 3))
        serie = .5 + .5 * np.clip(2.2 * T.Fbm(W[cand], T.ech3(7.0), 931, 2), -1, 1)          # les longues vont par groupes
        for k, j in enumerate(cand):
            if len(pris) >= n:
                break
            p = W[j]
            if len(pris) and ((pris - p) ** 2).sum(1).min() < ecart ** 2:
                continue
            pris = np.vstack([pris, p])
            r = rng.random()
            if nom == "seules":
                l = rng.uniform(moy, lon)
            else:
                l = moy * (.45 + .9 * r) + (lon - moy) * (rng.random() ** 3.2) * (.35 + .9 * serie[k])
            place["p"].append(p), place["n"].append(Nw[j]), place["l"].append(min(l, lon)), place["zone"].append(nom)
    return {k: np.array(v) for k, v in place.items()}, (W, Nw)


def bord_de_levre(c, rng):
    """Les points d'où la mousse déborde de la carapace : sur la tranche, là où la mousse du dessus s'arrête ; longue au bout gauche de la grande lèvre."""
    M, N, V = c["V"].astype(float), c["N"].astype(float), c["col"][:, 1]
    lev = c["zones"][:, 2]
    W = M / T.ECHELLE
    q = np.flatnonzero((lev > .6) & (V > .35) & (N[:, 2] > -.1) & (N[:, 2] < .62) & (N[:, 1] > -.2))
    bout = T.Pas(900, 940, M[q, 0]) * (M[q, 1] > 330) * (M[q, 2] < 215)
    lots = T.Pas(-.02, .22, T.Fbm(W[q], T.ech3(9.0), 941, 2))            # par bouquets, jamais tout le long
    w = np.clip(.12 + lots + 1.6 * bout, 0, None)
    cand = rng.choice(q, min(9000, len(q)), replace=False, p=w / w.sum())
    pris, P = np.zeros((0, 3)), []
    for j in cand:
        if len(P) >= 210:
            break
        b = float(T.Pas(900, 940, M[j:j + 1, 0])[0]) * (M[j, 1] > 330) * (M[j, 2] < 215)
        if len(pris) and ((pris - W[j]) ** 2).sum(1).min() < (1.5 - .5 * b) ** 2:
            continue
        pris = np.vstack([pris, W[j]])
        P.append((j, rng.uniform(.8, 2.6) + rng.random() ** 2 * (2.0 + 5.5 * b)))
    j = np.array([k for k, _ in P])
    return {"p": W[j], "n": N[j], "l": np.array([l for _, l in P]), "zone": np.array(["levre"] * len(P))}, (W, N)


def duvet(W, N, V, rng, pas_u=.17):
    """Lames courtes sur la mousse couchée : (place, normale, longueur)."""
    q = np.flatnonzero(V > .55)
    n = min(len(q), int(len(q) * .5))
    j = rng.choice(q, n, replace=False)
    _, k = np.unique(np.floor(W[j] / pas_u).astype(np.int64), axis=0, return_index=True)
    j = j[k]
    return W[j], N[j], .11 + .17 * rng.random(len(j)) ** 1.5


def guirlandes(a, peau, rng, n=26, serre=40.0):
    """Toutes les guirlandes d'une surface, en unités : lames (P, T, N, UV, C)."""
    W, Nw = peau
    arbre = cKDTree(W)
    L = a["l"]
    O = a["p"] + a["n"] * .06
    k = len(L)
    tg = np.cross(a["n"], [0, 0, 1.0])
    tg = np.where(np.linalg.norm(tg, axis=1, keepdims=True) > .1, tg, [1.0, 0, 0])
    tg /= np.linalg.norm(tg, axis=1, keepdims=True)
    ph = rng.uniform(0, 100, k)
    R0 = (.22 + .18 * L ** .62) * rng.uniform(.75, 1.25, k)               # une guirlande de 150 m a 10 m de large en haut
    derive = lambda u: (tg * np.cos(2.3 * u + ph)[:, None] + a["n"] * .55 * np.sin(1.7 * u + 2 * ph)[:, None]) * (.0013 * L)[:, None]
    A = T.chute(O, L, (arbre, W, Nw), n, .10 + .55 * R0, derive)          # l'âme : (guirlandes, n, 3)
    s = np.linspace(0, 1, n)
    nb = np.maximum((3 + 6.5 * R0 / .6 * rng.uniform(.8, 1.2, k)).astype(int), 3)
    g = np.repeat(np.arange(k), nb)
    m = len(g)
    fin = np.clip(.16 + .84 * rng.random(m) ** 1.7, .16, 1)             # une touffe serrée en haut, puis quelques ficelles : peu de brins vont au bout
    fin[np.r_[0, np.cumsum(nb)[:-1]]] = 1.0
    th, rho = rng.uniform(0, 2 * np.pi, m), np.sqrt(rng.random(m)) * .95
    prof = np.clip(s / .05, .35, 1)[None] * (.34 + .66 * np.exp(-s[None] * (1.6 + .22 * L[g, None]))) * (1 + .30 * np.sin(s[None] * L[g, None] * .9 + ph[g, None]))
    ray = R0[g, None] * prof * rho[:, None] + .03
    tour = th[:, None] + 1.1 * s[None] + .35 * np.sin(5 * s[None] + ph[g, None] + th[:, None])
    u, v = tg[g][:, None], np.cross(tg[g], [0, 0, 1.0])[:, None]
    dehors = np.cos(tour)[..., None] * u + np.sin(tour)[..., None] * v
    X = A[g] + ray[..., None] * dehors * [1, 1, .15]
    nl = np.maximum((L[g] * fin * serre * (2.1 + .5 * (L[g] < 4))).astype(int), 12)
    q = np.repeat(np.arange(m), nl)
    t = rng.random(len(q)) ** 1.08 * fin[q]
    tour_ = rng.uniform(.7, 1.9, m)                                      # un chapelet : des petits paquets de feuilles enfilés sur un brin, tous les trois à neuf mètres
    perle = (.5 + .5 * np.sin(2 * np.pi * (t * L[g[q]] / tour_[q] + ph[g[q]] + 7.3 * q))) ** 1.6
    garde = rng.random(len(q)) < np.clip(.36 + .80 * perle + 1.2 * (.10 - t), 0, 1)
    q, t, perle = q[garde], t[garde], perle[garde]
    x = t * (n - 1)
    i0 = np.minimum(x.astype(int), n - 2)
    f = (x - i0)[:, None]
    B = X[q, i0] * (1 - f) + X[q, i0 + 1] * f
    D = dehors[q, i0]
    c = len(q)
    lon = (rng.uniform(.13, .33, c) * (1 - .35 * t / fin[q]) * (.80 + .45 * perle))[:, None]
    jit = rng.normal(0, 1, (c, 3))
    d = np.array([0, 0, -1.0]) + D * rng.uniform(.10, .75, c)[:, None] * (1 - .6 * t[:, None]) + .18 * jit
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    e = np.cross(d, D + .35 * rng.normal(0, 1, (c, 3)))
    e /= np.maximum(np.linalg.norm(e, axis=1, keepdims=True), 1e-9)
    ton = np.clip(rng.uniform(.70, 1.0, k)[g[q]] * (.72 + .34 * perle) * (1.0 - .18 * t) + rng.normal(0, .08, c), .12, 1)
    col = np.clip(rng.integers(0, 2, c) + 2 * (rng.random(c) < .12 + .40 * t), 0, 3)        # les paquets prennent la lumière, les brins nus restent sombres
    brins = lames(B, d, e, lon, .20 + .12 * rng.random((c, 1)), D, ton, t ** 2, np.clip(L[g[q]] / 33, 0, 1), col, rng)
    return joindre([brins, coeurs(A, R0, L, ph, rng)])


def coeurs(A, R0, L, ph, rng, cotes=5):
    """Le dedans d'une guirlande : un fuseau sombre et bosselé sous l'attache, là où la masse est épaisse ; plus bas, une ficelle de dix centimètres."""
    A = A[:, ::2]
    k, n = A.shape[:2]
    s = np.linspace(0, 1, n)[None]
    r = (.42 * R0[:, None] * np.clip(s / .06, .35, 1) * np.exp(-s * (2.2 + .30 * L[:, None])) * (1 + .25 * np.sin(s * L[:, None] * 1.3 + ph[:, None])) + .020 * (1 - .6 * s))[:, :, None]
    an = np.arange(cotes) * 2 * np.pi / cotes + ph[:, None, None] + .9 * s[:, :, None]
    dehors = np.stack([np.cos(an), np.sin(an), 0 * an], 3)
    P = A[:, :, None] + dehors * (r * rng.uniform(.75, 1.2, an.shape))[..., None]
    i = (np.arange(k)[:, None, None] * n * cotes + np.arange(n - 1)[None, :, None] * cotes + np.arange(cotes)[None, None]).ravel()
    j = i - i % cotes + (i + 1) % cotes
    F = np.concatenate([np.stack([i, j, j + cotes], 1), np.stack([i, j + cotes, i + cotes], 1)])[:, ::-1]
    uv = np.stack([np.broadcast_to(.02 + .08 * np.abs(np.arange(cotes) / cotes * 2 - 1), an.shape), np.broadcast_to((s[:, :, None] * 3) % 1 * .9 + .05, an.shape)], 3)
    ton = np.broadcast_to(.42 - .22 * s[:, :, None], an.shape)
    C = np.stack([ton, np.ones_like(ton), np.broadcast_to(s[:, :, None] ** 2, an.shape), np.broadcast_to(np.clip(L / 33, 0, 1)[:, None, None], an.shape)], 3)
    return P.reshape(-1, 3), F, dehors.reshape(-1, 3), uv.reshape(-1, 2), C.reshape(-1, 4)


def lames(B, d, e, lon, larg, D, ton, mouille, longueur, col, rng):
    """Des lames à trois coins, pointe en bas : du pont, une lame fait moins d'un pixel et un quatrième coin ne se verrait pas. La normale regarde
    dehors et un peu vers le haut : la masse s'éclaire d'un seul tenant, pas lame par lame."""
    c = len(B)
    nn = np.cross(d, e)
    cote = np.where((nn * D).sum(1) < 0, -1, 1)[:, None]                 # l'ordre des coins suit la normale : sinon la lame sort noire
    nn, e = nn * cote, e * cote
    P = np.stack([B + e * lon * larg, B - e * lon * larg, B + d * lon], 1)
    doux = .55 * nn + .9 * D + np.array([0, 0, .30])
    doux /= np.linalg.norm(doux, axis=1, keepdims=True)
    u0, v0 = .125 + .2125 * col, rng.uniform(.02, .78, c)
    uv = np.stack([np.stack([u0 + .17, v0 + .17], 1), np.stack([u0 + .04, v0 + .17], 1), np.stack([u0 + .105, v0], 1)], 1)
    C = np.stack([ton, np.ones(c), mouille, longueur], 1)
    return P.reshape(-1, 3), np.arange(3 * c).reshape(-1, 3), np.repeat(doux, 3, 0), uv.reshape(-1, 2), np.repeat(C, 3, 0)


def lames_de(z):
    """Les lames seules, sans les cœurs, d'une mousse finie : les trois coins de chacune (flanc, flanc, pointe). Une lame ne partage ses coins avec personne."""
    n = np.bincount(z["T"].ravel(), minlength=len(z["P"]))
    return z["T"][(n[z["T"]] == 1).all(1)]


def coucher(W, N, l, rng):
    """Le duvet de la mousse couchée : des lames qui suivent la pente."""
    bas = np.array([0, 0, -1.0]) - N * -N[:, 2:3]
    az = rng.normal(0, 1, (len(W), 3))
    d = N * rng.uniform(.25, .8, len(W))[:, None] + 1.1 * bas + .45 * (az - (az * N).sum(1, keepdims=True) * N)
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    e = np.cross(d, N)
    e /= np.maximum(np.linalg.norm(e, axis=1, keepdims=True), 1e-9)
    ton = rng.uniform(.55, 1.0, len(W))
    return lames(W - N * .03, d, e, l[:, None], .24 + .14 * rng.random((len(W), 1)), N, ton, 0 * ton, 0 * ton, rng.choice(4, len(W), p=[.42, .36, .12, .10]), rng)


def joindre(lots):
    P, F, N, U, C = [], [], [], [], []
    n = 0
    for p, f, nn, u, c in lots:
        P.append(p), F.append(f + n), N.append(nn), U.append(u), C.append(c)
        n += len(p)
    return [np.concatenate(x) for x in (P, F, N, U, C)]


def pendre(z, corps=None, graine=11):
    """Toute la mousse du Titan : P, T, N, UV, C (masques des sommets : clarté, mousse, mouillé, longueur), en mètres de la carte."""
    rng = np.random.default_rng(graine)
    a, peau = accroches(z, rng)
    d = duvet(peau[0], peau[1], z["col"][:, 1], rng)
    P, F, N, U, C = joindre([guirlandes(a, peau, rng), coucher(*d, rng)])
    M = T.vers_carte(P)
    Nc = T.vers_carte(P + N) - M
    lots = [(M, F, Nc / np.linalg.norm(Nc, axis=1, keepdims=True), U, C)]
    zones = {k: int((a["zone"] == k).sum()) for k in ZONES}
    lon = a["l"]
    if corps is not None:
        a, peau = bord_de_levre(corps, rng)
        q = corps["V"][:, 1] > 130
        d = duvet(peau[0][q], peau[1][q], corps["col"][q, 1], rng, .22)
        P, F, N, U, C = joindre([guirlandes(a, peau, rng), coucher(*d, rng)])
        lots.append((P * T.ECHELLE, F, N, U, C))
        zones["levre"], lon = len(a["l"]), np.r_[lon, a["l"]]
    P, F, N, U, C = joindre(lots)
    hors = (P[:, 2] > -2.5) & Sol().loin(P, 1.0)                         # rien sous la mer, rien en travers des rues
    F = F[hors[F].all(1)]
    hors = np.zeros(len(P), bool)
    hors[F.ravel()] = True
    k = np.flatnonzero(hors)
    P, N, U, C, F = P[k], N[k], U[k], C[k], np.searchsorted(k, F)
    return {"P": P, "T": F.astype(np.int32), "N": N[F], "UV": U[F], "C": C, "zones": zones, "longueurs": lon}


def planche(cote=512, graine=3):
    """Une petite planche : le brin à gauche (un huitième), quatre nuances de feuilles à droite."""
    v, u = np.mgrid[0:cote, 0:cote].astype(np.float64) / cote
    P = np.stack([u.ravel(), v.ravel(), 0 * u.ravel()], 1)
    n1, n2 = PA.nuage(P, (.035, .035, 1.), 4, graine).reshape(cote, cote), PA.nuage(P, (.012, .05, 1.), 3, graine + 1).reshape(cote, cote)
    c = np.ones((cote, cote, 3), np.float32) * teinte("#857F34")
    col = np.clip(((u - .125) / .2125).astype(int), 0, 3)
    for k, t in enumerate(("#9A923E", "#B7A551", "#767935", "#5B612E")):
        c[(col == k) & (u >= .125)] = teinte(t)
    c[u < .125] = teinte("#665F35")
    c = c * (1 + .28 * n1 + .22 * n2)[..., None]
    h = n1 * .6 + n2 * .5
    gy, gx = np.gradient(h)
    n = np.stack([-gx * 2, -gy * 2, np.ones_like(h)], 2)
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    orm = np.stack([np.clip(.85 + .2 * n1, 0, 1), np.clip(.82 + .1 * n2, 0, 1), 0 * n1], 2)
    o8 = lambda q: (np.clip(q, 0, 1) * 255 + .5).astype(np.uint8)
    return o8(c), o8(n * .5 + .5), o8(orm)


if __name__ == "__main__":
    import os
    z = np.load(ici("livre.npz"))
    c = np.load(ici("corps_pose.npz")) if os.path.exists(ici("corps_pose.npz")) else None
    m = pendre({k: z[k] for k in z.files}, c if c is None else {k: c[k] for k in ("V", "N", "col", "zones")})
    print(m.pop("zones"), "longueurs (m)", np.percentile(m.pop("longueurs") * T.ECHELLE, [5, 50, 90, 100]).round(0), len(m["T"]), "triangles, du bas", m["P"][:, 2].min().round(1), "m")
    np.savez(ici("mousse.npz"), **m)
    for k, im in zip(("BC", "N", "ORM"), planche()):
        Image.fromarray(im).save(ici(f"Mousse_{k}.png"))
