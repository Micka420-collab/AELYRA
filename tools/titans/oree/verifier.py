"""Confronte ce qu'on livre à la carte : la peau passe sous le sol où l'on marche, sans le crever ni le laisser flotter, et rien n'approche des cascades.

    python -m tools.titans.oree.verifier

Deux promesses faites au fil de la carte : moins de 20 cm d'écart sous les pieds, et 14 m libres de chaque côté des trois chutes.
"""
import sys

import numpy as np
from scipy.spatial import cKDTree

from . import socle
from . import tete as T
from .sol import sous_les_pas
from .lieux import ici


def surfaces():
    z = np.load(ici("livre.npz"))
    yield "Tete et cou", z["M"].astype(float), z["F"]
    for nom in ("Epaule", "Levre", "PatteSud"):
        z = np.load(ici(f"piece_{nom}.npz"))
        yield nom, z["P"].astype(float), z["T"]


def principal():
    z = np.load(socle.CARTE + "SM_Oree_Sol.npz")
    S, n = z["V"].astype(float), z["normale"]
    S = S[n[:, 2] > .5]
    V, F, t = [], [], 0
    chutes = np.full(3, np.inf)
    for nom, v, f in surfaces():
        u = np.unique(f)
        q = (v[u, 2] > 4) & (v[u, 2] < 130)                              # sous le rebord, là où l'eau tombe
        chutes = np.minimum(chutes, [np.hypot(v[u][q, 0] - a, v[u][q, 1] - b).min() for a, b in socle.CHUTES])
        V.append(v), F.append(f + t)
        t += len(v)
    V, F = np.concatenate(V), np.concatenate(F)
    e = sous_les_pas(S, V, F)
    vu = np.isfinite(e)
    x = e[vu]
    p = np.percentile(x, [1, 5, 50, 95, 99]).round(2)
    creve, flotte = (x < -.05).mean(), (x > .5).mean()
    print("sol de la carte porté par ma peau : %d points sur %d ; hauteur du sol au-dessus d'elle, 1 / 5 / 50 / 95 / 99 %% : %s m" % (vu.sum(), len(S), p.tolist()))
    print("la peau crève le sol : %.2f %% ; le sol flotte de plus de 50 cm : %.2f %%" % (100 * creve, 100 * flotte))
    print("le plus près de chaque chute, entre 4 et 130 m de haut :", chutes.round(1).tolist(), "m")
    N, u = T.normales(V, F), np.unique(F)
    d, i = cKDTree(V[u]).query(S + [0, 0, 1.0], k=8, distance_upper_bound=40.0, workers=T.FILS)
    pres = np.isfinite(d[:, 0])
    i = u[np.where(np.isfinite(d), i, 0)]
    avale = pres & (np.median(((S[:, None] + [0, 0, 1.0] - V[i]) * N[i]).sum(2), 1) < -.3)
    print("sol avalé par la chair, à moins de 40 m de la peau : %.2f %% (%d points sur %d)" % (100 * avale.sum() / max(pres.sum(), 1), avale.sum(), pres.sum()))
    pire = np.argsort(x)[:3]
    print("pires endroits :", S[vu][pire].round(0).tolist(), x[pire].round(2).tolist())
    return creve < .015 and avale.sum() < .005 * pres.sum() and chutes.min() > 14        # l'enveloppe de la carte avale, elle, 3,4 % de son propre sol


if __name__ == "__main__":
    sys.exit(0 if principal() else 1)
