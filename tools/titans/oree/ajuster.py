"""Dernier ajustement des pièces finies, après le dépliage : la peau passe sous le sol de la carte, et laisse 14 m libres de chaque côté des trois chutes.

    python -m tools.titans.oree.ajuster      réécrit build/titans/oree/livre.npz et build/titans/oree/piece_{Epaule,Levre,PatteSud}.npz

Toutes les pièces bougent ensemble, soudées, pour que leurs bords restent joints. Les mouvements sont doux : les planches peintes restent justes.
"""
import numpy as np
from scipy.spatial import cKDTree

from . import socle
from . import tete as T
from .sol import Sol
from .lieux import ici

LIBRE = 14.6
NOMS = ("Epaule", "Levre", "PatteSud")


def ecarter(M):
    """Repousse la peau hors du passage de l'eau, sous le rebord."""
    M = M.copy()
    for (a, b), z0 in zip(socle.CHUTES, (191., 229., 253.)):
        d = M[:, :2] - [a, b] + 1e-6
        r = np.hypot(d[:, 0], d[:, 1])
        w = T.Pas(z0 - 22, z0 - 42, M[:, 2])
        M[:, :2] += d / r[:, None] * (((r ** 8 + LIBRE ** 8) ** .125 - r) * w)[:, None]
    return M


def principal():
    z = dict(np.load(ici("livre.npz")))
    pcs = {n: dict(np.load(ici(f"piece_{n}.npz"))) for n in NOMS}
    Vs, Fs = [z["M"]] + [p["P"] for p in pcs.values()], [z["F"]] + [p["T"] for p in pcs.values()]
    t = np.cumsum([0] + [len(v) for v in Vs])
    V = np.concatenate(Vs).astype(float)
    _, k, i = np.unique(np.round(V * 50).astype(np.int64), axis=0, return_index=True, return_inverse=True)
    i = i.ravel()
    F = np.concatenate([i[f + a] for f, a in zip(Fs, t)])
    F = F[(F[:, 0] != F[:, 1]) & (F[:, 1] != F[:, 2]) & (F[:, 0] != F[:, 2])]
    W = V[k]
    N0 = T.normales(W, F)
    sol = Sol()
    M, reste = sol.degager(ecarter(W), F)
    print("points de sentier encore dans la chair :", reste)
    M = ecarter(sol.epouser(sol.corniche(M, F), F)[0])
    N1 = T.normales(M, F)
    dM, dN = (M - W)[i], (N1 - N0)[i]
    d = np.linalg.norm(dM, axis=1)
    print("points soudés %d ; bougés de plus de 1 cm : %.1f %% ; de plus de 3 m : %.2f %% ; au plus %.1f m" % (len(W), 100 * (d > .01).mean(), 100 * (d > 3).mean(), d.max()))

    def normale(N, e):
        N = N + e
        return (N / np.maximum(np.linalg.norm(N, axis=-1, keepdims=True), 1e-9)).astype(np.float32)
    z["M"], z["N"] = (V[:t[1]] + dM[:t[1]]).astype(np.float32), np.where(np.linalg.norm(z["N"], axis=1, keepdims=True) > .5, normale(z["N"], dN[:t[1]]), z["N"])
    np.savez(ici("livre.npz"), **z)
    for j, (n, p) in enumerate(pcs.items()):
        a, b = t[j + 1], t[j + 2]
        p["P"], p["N"] = (V[a:b] + dM[a:b]).astype(np.float32), normale(p["N"], dN[a:b][p["T"]])
        np.savez(ici(f"piece_{n}.npz"), **p)
    # la sculpture fine du corps suit le même mouvement : c'est elle qui porte la mousse, les arbres et les nids
    c = np.load(ici("corps_fin.npz"))
    e, j = cKDTree(W).query(c["V"], k=3, workers=T.FILS)
    w = 1 / np.maximum(e, .05) ** 2
    w = (w / w.sum(1, keepdims=True))[..., None]
    np.savez(ici("corps_pose.npz"), V=(c["V"] + ((M - W)[j] * w).sum(1)).astype(np.float32), N=normale(c["N"], ((N1 - N0)[j] * w).sum(1)), col=c["col"], zones=c["zones"])


if __name__ == "__main__":
    principal()
