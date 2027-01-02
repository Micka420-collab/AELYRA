"""La peau de fond : une doublure lisse et sombre, un mètre sous les plis, là où deux pièces se rejoignent. Sans elle, l'œil passe entre deux plis
et voit l'intérieur du corps, ou le ciel.

    python -m tools.titans.oree.fond      après ajuster.py : ajoute la doublure à build/titans/oree/piece_Epaule.npz (le coin sombre de sa planche est réservé par habiller.py)

La forme vient du champ de la carte, pris vers l'intérieur. Chaque point est ensuite repoussé sous la peau livrée : la doublure ne perce jamais.
Après elle, ce que le pont voit encore par l'envers reçoit un dos : le moteur ne dessine qu'un côté d'une face.
"""
import math

import numpy as np
from numba import njit
from scipy.spatial import cKDTree

from . import habiller as H
from . import socle
from . import tete as T
from .lieux import ici

PROFOND, PORTEE, TRIANGLES = 1.0, 34.0, 26_000                           # mètres sous la peau, mètres autour d'un bord ouvert, budget
RATES = np.array([[959, 360, 88], [949, 369, 107], [976, 361, 8], [966, 367, 15]], float)      # trous vus du pont dans la version 1


OEIL, AVANT, DROITE = np.array((1280., 1290., 107.)), np.array((.1866, -.9824, 0.)), np.array((-.9824, -.1866, 0.))         # la vue du Pont coupé
PAS_DE_COTE = ((0, 0, 0), (14, 0, 0), (-14, 0, 0), (0, 0, 9), (0, 0, -5))                                                # et ce qu'on voit en marchant dessus : droite, avant, haut


@njit(cache=True)
def _premieres(X, Y, W, F, large, haut):
    """Par pixel, la première face rencontrée (-1 : rien). W = 1 / distance le long de l'axe ; au-delà du plan de l'œil, W <= 0."""
    Z, Q = np.zeros((haut, large)), np.full((haut, large), -1, np.int32)
    for f in range(len(F)):
        a, b, c = F[f, 0], F[f, 1], F[f, 2]
        if W[a] <= 0 or W[b] <= 0 or W[c] <= 0:
            continue
        x0, x1 = min(X[a], X[b], X[c]), max(X[a], X[b], X[c])
        y0, y1 = min(Y[a], Y[b], Y[c]), max(Y[a], Y[b], Y[c])
        if x1 < 0 or y1 < 0 or x0 > large or y0 > haut:
            continue
        s = (X[b] - X[a]) * (Y[c] - Y[a]) - (X[c] - X[a]) * (Y[b] - Y[a])
        if s == 0:
            continue
        for j in range(max(0, int(math.ceil(y0 - .5))), min(haut - 1, int(math.floor(y1 - .5))) + 1):
            for i in range(max(0, int(math.ceil(x0 - .5))), min(large - 1, int(math.floor(x1 - .5))) + 1):
                u = ((X[b] - i - .5) * (Y[c] - j - .5) - (X[c] - i - .5) * (Y[b] - j - .5)) / s
                v = ((X[c] - i - .5) * (Y[a] - j - .5) - (X[a] - i - .5) * (Y[c] - j - .5)) / s
                if u < 0 or v < 0 or u + v > 1:
                    continue
                w = u * W[a] + v * W[b] + (1 - u - v) * W[c]
                if w > Z[j, i]:
                    Z[j, i], Q[j, i] = w, f
    return Q


def regarder(V, F, oeil=OEIL, finesse=2.0, large=1500, haut=430):
    """La première face sous chaque pixel de la vue du pont (1500 x 430 points, `finesse` fois plus serrés), et si on la voit par l'envers."""
    q = V - oeil
    f = q @ AVANT
    w = np.where(f > 1, 1 / np.maximum(f, 1), 0)
    Q = _premieres((750 + 681 * (q @ DROITE) * w) * finesse, (285 - 681 * q[:, 2] * w) * finesse, w, F, int(large * finesse), int(haut * finesse))
    n = np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]])
    return Q, (Q >= 0) & (((V[F[:, 0]] - oeil) * n).sum(1)[Q] > 0)


def un_dos(V, F, tours=4, anneaux=1):
    """Les faces que le pont voit par l'envers, recopiées dos à dos, cinq centimètres en arrière : (points, faces) du dos."""
    Vd, Fd = np.zeros((0, 3)), np.zeros((0, 3), np.int32)
    fait = np.zeros(len(F), bool)
    for tour in range(tours):
        vus = np.zeros(len(F) + len(Fd), bool)
        for d in PAS_DE_COTE:
            Q, e = regarder(np.concatenate([V, Vd]), np.concatenate([F, Fd + len(V)]), OEIL + d[0] * DROITE + d[1] * AVANT + np.array((0, 0, d[2])))
            vus[Q[e]] = True
        q = vus[:len(F)] & ~fait
        if not q.any():
            break
        for _ in range(anneaux):                                         # les faces voisines aussi : le dos dépasse un peu le trou
            p = np.zeros(len(V), bool)
            p[F[q].ravel()] = True
            q = p[F].any(1)
        fait |= q
        n = T.normales(V, F[fait])                                       # la normale du seul morceau recopié
        k, G = np.unique(F[fait], return_inverse=True)
        Vd, Fd = V[k] - .05 * n[k], G.reshape(-1, 3)[:, ::-1].astype(np.int32)
    return Vd, Fd


def bords_ouverts(F):
    """Les sommets des arêtes qui n'ont qu'un triangle."""
    e = np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 0]]]), 1).astype(np.int64)
    u, n = np.unique(e[:, 0] << 32 | e[:, 1], return_counts=True)
    u = u[n == 1]
    return np.unique(np.r_[u >> 32, u & 0xffffffff])


def doublure(peau, N, autour, champ):
    """Maillage (V, F) de la doublure : `peau` et `N` sont les points et normales de tout ce que le joueur voit, `autour` les bords à doubler."""
    from skimage.measure import marching_cubes

    from . import cuire as K
    G, o, p = champ
    V, F, _, _ = marching_cubes(G, -PROFOND - 1.2, spacing=(p,) * 3)
    V = V + o
    lo, hi = o + 2 * p, o + p * (np.array(G.shape) - 3)
    ok = (cKDTree(autour).query(V, distance_upper_bound=PORTEE, workers=T.FILS)[0] < PORTEE) & ((V > lo) & (V < hi)).all(1) & (V[:, 2] > -14)
    F = F[ok[F].all(1)]
    k = np.unique(F)
    V, F = V[k], np.searchsorted(k, F).astype(np.int32)
    adj = T.voisinage(F, len(V))
    arbre = cKDTree(peau)
    for tour in range(6):                                                # lisser, puis rentrer sous la peau la plus proche
        V = T.lissage(V, *adj, .5, 3)
        d, i = arbre.query(V, k=6, workers=T.FILS)
        s = ((V[:, None] - peau[i]) * N[i]).sum(2).max(1)                # le pli le plus creux des six commande
        n = T.normer(N[i].mean(1))
        V = V - n * np.clip(s + PROFOND, 0, 6)[:, None]
    d, i = arbre.query(V, k=6, workers=T.FILS)
    s = ((V[:, None] - peau[i]) * N[i]).sum(2).max(1)
    F = F[(s < -.25 * PROFOND)[F].all(1)]                                # ce qui dépasse encore s'en va
    k, F = K.alleger(V, F, None, TRIANGLES)
    return V[k], F


def principal():
    z = np.load(ici("livre.npz"))
    pcs = {n: np.load(ici(f"piece_{n}.npz")) for n in H.CORPS}
    peau = [z["M"]] + [q["P"] for q in pcs.values()]
    nor = [T.normales(z["M"].astype(float), z["F"])] + [T.normales(q["P"].astype(float), q["T"]) for q in pcs.values()]
    c = np.load(ici("corps_livre.npz"))
    F = c["F"][c["piece"] >= 0]
    b = c["V"][bords_ouverts(F)]
    b = b[(b[:, 2] > -6) & (b[:, 1] > -150)]
    V, F = doublure(np.concatenate(peau).astype(float), np.concatenate(nor).astype(float), np.concatenate([b, RATES]), socle.champ())
    oeil = np.load(ici("oeil.npz"))
    lots = [(z["M"], z["F"])] + [(q["P"], q["T"]) if "doublure" not in q else (q["P"][:int(q["doublure"][0])], q["T"][:int(q["doublure"][1])]) for q in pcs.values()]
    lots += [(q["P"], q["T"]) for q in (oeil, np.load(ici("piece_Ecus.npz")))] + [(V, F)]
    t = np.cumsum([0] + [len(p) for p, _ in lots])
    Vd, Fd = un_dos(np.concatenate([p for p, _ in lots]).astype(float), np.concatenate([f + a for (_, f), a in zip(lots, t)]).astype(np.int32))
    print("un dos pour %d faces vues par l'envers et leurs voisines" % len(Fd))
    V, F = np.concatenate([V, Vd]), np.concatenate([F, Fd + len(V)]).astype(np.int32)
    e = dict(pcs["Epaule"])
    if "doublure" in e:                                                  # déjà posée : on la remplace
        n, t = (int(v) for v in e["doublure"])
        e["P"], e["T"], e["N"], e["UV"], e["C"] = e["P"][:n], e["T"][:t], e["N"][:t], e["UV"][:t], e["C"][:n]
    n, t = len(e["P"]), len(e["T"])
    N = T.normales(V, F)
    e["P"], e["T"] = np.concatenate([e["P"], V.astype(np.float32)]), np.concatenate([e["T"], (F + n).astype(np.int32)])
    e["N"] = np.concatenate([e["N"], N[F].astype(np.float32)])
    e["UV"] = np.concatenate([e["UV"], np.broadcast_to(H.COIN + .25 * H.BANDE * np.array([[-1, -1], [1, -1], [0, 1.0]]), (len(F), 3, 2)).astype(e["UV"].dtype)])
    e["C"] = np.concatenate([e["C"], np.broadcast_to(np.array([.06, 0, 0, 0], np.float32), (len(V), 4))])
    e["doublure"] = np.array([n, t])
    np.savez(ici("piece_Epaule.npz"), **e)
    print("doublure : %d triangles autour de %d bords ; x %.0f..%.0f, y %.0f..%.0f, z %.0f..%.0f" % (len(F), len(b), *np.ravel(np.stack([V.min(0), V.max(0)], 1))))


if __name__ == "__main__":
    principal()
