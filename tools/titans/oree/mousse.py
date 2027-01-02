"""La mousse qui pend d'Oréa : franges du bec et du menton, guirlandes derrière la joue, longues mèches devant la gorge, drapés de la lèvre.

    python -m tools.titans.oree.mousse      lit build/titans/oree/livre.npz et build/titans/oree/corps_fin.npz, écrit build/titans/oree/mousse.npz (mètres de la carte)
                          et build/titans/oree/Mousse_{BC,N,ORM}.png

Une guirlande a une âme qui tombe droit, suit la peau tant qu'elle avance sous elle, puis pend dans le vide. Autour, des brins serrés en haut
s'écartent puis se rejoignent à la pointe ; chacun porte des lames plates qui se recouvrent vers le bas, comme des tuiles. La mousse couchée
reçoit le même duvet, plus court : sa silhouette n'est jamais lisse.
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
    "menton":  (58, (4, 9), 4.6, 19.0, 1.35, .70),
    "gorge":   (52, (4, 9), 4.0, 16.0, 2.4, .90),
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


def duvet(W, N, V, rng, pas_u=.26):
    """Lames courtes sur la mousse couchée : (place, normale, longueur)."""
    q = np.flatnonzero(V > .55)
    n = min(len(q), int(len(q) * .5))
    j = rng.choice(q, n, replace=False)
    _, k = np.unique(np.floor(W[j] / pas_u).astype(np.int64), axis=0, return_index=True)
    j = j[k]
    return W[j], N[j], .22 + .30 * rng.random(len(j)) ** 1.5


def guirlandes(a, peau, rng, n=26, serre=17.0):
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
    R0 = (.20 + .155 * L ** .62) * rng.uniform(.75, 1.25, k)              # une guirlande de 150 m a 9 m de large en haut
    derive = lambda u: (tg * np.cos(2.3 * u + ph)[:, None] + a["n"] * .55 * np.sin(1.7 * u + 2 * ph)[:, None]) * (.0013 * L)[:, None]
    A = T.chute(O, L, (arbre, W, Nw), n, .10 + .55 * R0, derive)          # l'âme : (guirlandes, n, 3)
    s = np.linspace(0, 1, n)
    nb = np.maximum((3 + 5.5 * R0 / .6 * rng.uniform(.8, 1.2, k)).astype(int), 3)
    g = np.repeat(np.arange(k), nb)
    m = len(g)
    fin = np.clip(1 - .72 * rng.random(m) ** 1.5, .15, 1)                # les brins finissent à des hauteurs différentes
    fin[np.r_[0, np.cumsum(nb)[:-1]]] = 1.0
    th, rho = rng.uniform(0, 2 * np.pi, m), np.sqrt(rng.random(m)) * .95
    prof = np.clip(s / .06, .35, 1)[None] * (1 - s[None]) ** .62 * (1 + .30 * np.sin(s[None] * L[g, None] * .9 + ph[g, None]))
    ray = R0[g, None] * prof * rho[:, None] + .03
    tour = th[:, None] + 1.1 * s[None] + .35 * np.sin(5 * s[None] + ph[g, None] + th[:, None])
    u, v = tg[g][:, None], np.cross(tg[g], [0, 0, 1.0])[:, None]
    dehors = np.cos(tour)[..., None] * u + np.sin(tour)[..., None] * v
    X = A[g] + ray[..., None] * dehors * [1, 1, .15]
    nl = np.maximum((L[g] * fin * serre * (.8 + .5 * (L[g] < 4))).astype(int), 5)
    q = np.repeat(np.arange(m), nl)
    t = rng.random(len(q)) ** 1.08 * fin[q]
    x = t * (n - 1)
    i0 = np.minimum(x.astype(int), n - 2)
    f = (x - i0)[:, None]
    B = X[q, i0] * (1 - f) + X[q, i0 + 1] * f
    D = dehors[q, i0]
    c = len(q)
    lon = (rng.uniform(.30, .74, c) * (1 - .50 * t) * (1 + .18 * (L[g[q]] > 10)))[:, None]
    jit = rng.normal(0, 1, (c, 3))
    d = np.array([0, 0, -1.0]) + D * rng.uniform(.10, .75, c)[:, None] * (1 - .6 * t[:, None]) + .18 * jit
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    e = np.cross(d, D + .35 * rng.normal(0, 1, (c, 3)))
    e /= np.maximum(np.linalg.norm(e, axis=1, keepdims=True), 1e-9)
    ton = np.clip(rng.uniform(.62, 1.0, k)[g[q]] * (1.0 - .45 * t) + rng.normal(0, .08, c), .12, 1)
    col = np.clip(rng.integers(0, 2, c) + 2 * (rng.random(c) < .15 + .75 * t), 0, 3)        # clair en haut, sombre et mouillé vers la pointe
    return lames(B, d, e, lon, .17 + .10 * rng.random((c, 1)), D, ton, t ** 2, np.clip(L[g[q]] / 33, 0, 1), col, rng)


def lames(B, d, e, lon, larg, D, ton, mouille, longueur, col, rng):
    """Des lames à quatre coins : pointe en bas, la plus grande largeur au tiers. La normale regarde dehors et un peu vers le haut : la masse
    s'éclaire d'un seul tenant, pas lame par lame."""
    c = len(B)
    P = np.stack([B, B + d * lon * .36 + e * lon * larg, B + d * lon, B + d * lon * .36 - e * lon * larg], 1)
    nn = np.cross(d, e)
    nn = nn * np.where((nn * D).sum(1) < 0, -1, 1)[:, None]
    doux = .55 * nn + .9 * D + np.array([0, 0, .30])
    doux /= np.linalg.norm(doux, axis=1, keepdims=True)
    u0, v0 = .125 + .2125 * col, rng.uniform(.02, .78, c)
    uv = np.stack([np.stack([u0 + .10, v0 + .20], 1), np.stack([u0 + .19, v0 + .13], 1), np.stack([u0 + .10, v0], 1), np.stack([u0 + .01, v0 + .13], 1)], 1)
    C = np.stack([ton, np.ones(c), mouille, longueur], 1)
    F = (np.arange(c)[:, None, None] * 4 + np.array([[0, 1, 2], [0, 2, 3]])[None]).reshape(-1, 3)
    return P.reshape(-1, 3), F, np.repeat(doux, 4, 0), uv.reshape(-1, 2), np.repeat(C, 4, 0)


def coucher(W, N, l, rng):
    """Le duvet de la mousse couchée : des lames qui suivent la pente."""
    bas = np.array([0, 0, -1.0]) - N * -N[:, 2:3]
    az = rng.normal(0, 1, (len(W), 3))
    d = N * rng.uniform(.25, .8, len(W))[:, None] + 1.1 * bas + .45 * (az - (az * N).sum(1, keepdims=True) * N)
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    e = np.cross(d, N)
    e /= np.maximum(np.linalg.norm(e, axis=1, keepdims=True), 1e-9)
    ton = rng.uniform(.55, 1.0, len(W))
    return lames(W - N * .03, d, e, l[:, None], .20 + .12 * rng.random((len(W), 1)), N, ton, 0 * ton, 0 * ton, rng.choice(4, len(W), p=[.42, .36, .12, .10]), rng)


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
        d = duvet(peau[0][q], peau[1][q], corps["col"][q, 1], rng, .34)
        P, F, N, U, C = joindre([guirlandes(a, peau, rng), coucher(*d, rng)])
        lots.append((P * T.ECHELLE, F, N, U, C))
        zones["levre"], lon = len(a["l"]), np.r_[lon, a["l"]]
    P, F, N, U, C = joindre(lots)
    c = P.reshape(-1, 4, 3).mean(1)
    hors = np.repeat((c[:, 2] > -2.5) & Sol().loin(c, 1.0), 4)           # rien sous la mer, rien en travers des rues
    F = F[hors[F[:, 0]]]
    k = np.flatnonzero(hors)
    P, N, U, C, F = P[k], N[k], U[k], C[k], np.searchsorted(k, F)
    return {"P": P, "T": F.astype(np.int32), "N": N[F], "UV": U[F], "C": C, "zones": zones, "longueurs": lon}


def planche(cote=512, graine=3):
    """Une petite planche : le brin à gauche (un huitième), quatre nuances de feuilles à droite."""
    v, u = np.mgrid[0:cote, 0:cote].astype(np.float64) / cote
    P = np.stack([u.ravel(), v.ravel(), 0 * u.ravel()], 1)
    n1, n2 = PA.nuage(P, (.035, .035, 1.), 4, graine).reshape(cote, cote), PA.nuage(P, (.012, .05, 1.), 3, graine + 1).reshape(cote, cote)
    c = np.ones((cote, cote, 3), np.float32) * teinte("#7E8432")
    col = np.clip(((u - .125) / .2125).astype(int), 0, 3)
    for k, t in enumerate(("#8A8C36", "#A09A42", "#5F6E2A", "#4E5A26")):
        c[(col == k) & (u >= .125)] = teinte(t)
    c[u < .125] = teinte("#55502C")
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
