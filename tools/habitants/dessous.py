"""Ce que les habits cachent.

Une jambe sous une robe longue ne se voit jamais : elle est enlevée, sauf près de l'ourlet. Sous une tunique ou un manteau ouvert,
elle est amincie, de plus en plus à mesure qu'on s'éloigne du bord. Une étoffe couverte de près par une autre disparaît aussi.
Quand le tissu se trompe d'un centimètre pendant un geste, il n'y a donc rien dessous pour le percer.
"""
from __future__ import annotations

import numpy as np
from scipy.sparse import coo_matrix
from scipy.spatial import cKDTree

from .champ import normales
from .maille import Couche, aretes_libres
from .squelette import RANG, unitaire

ROBES = ("robe", "jupe")                          # fermées tout autour
COUSUES = ("chemise", "tunique", "robe", "jupe", "gilet", "manteau", "braies", "tablier")
OURLET = 16.0                                     # ce qu'on garde de jambe au-dessus de l'ourlet d'une robe (cm)


def _axe(x, w, repos):
    """(part de jambe, point de l'os de jambe le plus proche) de chaque sommet."""
    S = [(repos[RANG[f"{a}_{c}"]], repos[RANG[f"{b}_{c}"]]) for c in "lr" for a, b in (("thigh", "calf"), ("calf", "foot"))]
    part = w[:, [RANG[f"{k}_{c}"] for c in "lr" for k in ("thigh", "calf")]].sum(1)
    p = []
    for a, b in S:
        k = np.clip((x - a) @ (b - a) / ((b - a) @ (b - a)), 0, 1)
        p.append(a + k[:, None] * (b - a))
    p = np.stack(p)
    return part, p[np.linalg.norm(x - p, axis=2).argmin(0), np.arange(len(x))]


def _voisins(n, t):
    a = np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]])
    m = coo_matrix((np.ones(2 * len(a)), (np.r_[a[:, 0], a[:, 1]], np.r_[a[:, 1], a[:, 0]])), shape=(n, n)).tocsr()
    m.data[:] = 1.0
    return m, np.maximum(np.asarray(m.sum(1)).ravel(), 1)


def _bord(c: Couche) -> np.ndarray:
    return c.x[np.unique(aretes_libres(c.ts))]


def _vers_dehors(c: Couche, repos):
    """Normales de la pièce tournées vers l'extérieur du corps."""
    n = normales(c.x, c.ts)
    jambe, axe = _axe(c.x, c.os, repos)
    col = np.array([RANG[k] for k in ("pelvis", "spine_01", "spine_02", "spine_03", "neck_01")])
    z = repos[col, 2]
    tronc = np.column_stack([0 * c.x[:, 2], np.interp(c.x[:, 2], z, repos[col, 1]), c.x[:, 2]])
    bras = np.zeros(len(c.x), bool)
    for s in "lr":
        b = c.os[:, [i for k, i in RANG.items() if k.endswith("_" + s) and k.startswith(("upperarm", "lowerarm", "hand"))]].sum(1) > 0.5
        a, e = repos[RANG[f"upperarm_{s}"]], repos[RANG[f"hand_{s}"]]
        k = np.clip((c.x - a) @ (e - a) / ((e - a) @ (e - a)), 0, 1)
        tronc[b] = (a + k[:, None] * (e - a))[b]
        bras |= b
    centre = np.where((jambe > 0.5)[:, None], axe, tronc)
    d = ((c.x - centre) * n).sum(1)
    for i in np.unique(c.ilot):                                     # une pièce de patron est tout entière à l'endroit ou à l'envers
        s = np.unique(c.soude[c.ilot == i])
        if np.median(d[s]) < 0:
            n[s] = -n[s]
    return n


def cache(couches: list[Couche], v, t, w, repos):
    """Marque ou amincit ce qui est caché. Change `c.cache` et `c.x` des pièces ; renvoie (v, caché) du corps."""
    from tools.personnages.rayons import Tireur
    v = v.copy()
    cousues = [(i, c) for i, c in enumerate(couches) if c.nom in COUSUES]
    bords = {i: _bord(c) for i, c in cousues}
    arbres = {i: cKDTree(b) for i, b in bords.items() if len(b)}
    for c in couches:
        c.cache = np.zeros(len(c.x), bool)
    jambe, axe = _axe(v, w, repos)
    corps = np.zeros(len(v), bool)

    # sous une robe fermée : plus de jambe au-dessus de l'ourlet
    for i, c in cousues:
        if c.nom not in ROBES:
            continue
        b = bords[i]
        bas = b[b[:, 2] < repos[RANG["thigh_l"], 2] - 15]
        if not len(bas):
            continue
        z = float(np.percentile(bas[:, 2], 80)) + OURLET
        corps |= (jambe > 0.3) & (v[:, 2] > z)
        taille = repos[RANG["thigh_l"], 2] + 4
        if c.nom == "jupe":                                         # la chemise y est rentrée : rien n'en ressort sous la ceinture
            taille = float(np.median(b[b[:, 2] > repos[RANG["thigh_l"], 2] - 5, 2])) - 1.2
        for j, d in cousues:
            if j < i:
                d.cache |= (d.x[:, 2] > z) & (d.x[:, 2] < taille)

    # une étoffe couverte de près par une autre, loin du bord de celle-ci
    for i, c in cousues:
        dessus = [(j, d) for j, d in cousues if j > i and not (c.nom == "braies" and d.pan)]
        if not dessus:
            continue
        T = np.concatenate([d.ts + k for k, (_, d) in zip(np.cumsum([0] + [len(d.x) for _, d in dessus[:-1]]), dessus)])
        de = np.repeat(np.arange(len(dessus)), [len(d.ts) for _, d in dessus])
        tir = Tireur(np.concatenate([d.x for _, d in dessus]), T)
        n = _vers_dehors(c, repos)
        tri, _, loin = tir.tire(c.x - n * 0.05, n)
        ok = (tri >= 0) & (loin < 4.5)
        p = c.x + n * np.where(ok, loin, 0)[:, None]
        for k, (j, _) in enumerate(dessus):
            s = np.flatnonzero(ok)[de[tri[ok]] == k]
            if len(s) and j in arbres:
                c.cache[s[arbres[j].query(p[s])[0] > 5.0]] = True

    # sous une tunique ou un manteau : la jambe s'amincit loin du bord
    pans = [(j, d) for j, d in cousues if d.pan and d.nom not in ROBES and d.nom != "tablier"]
    if pans:
        T = np.concatenate([d.ts + k for k, (_, d) in zip(np.cumsum([0] + [len(d.x) for _, d in pans[:-1]]), pans)])
        de = np.repeat(np.arange(len(pans)), [len(d.ts) for _, d in pans])
        tir = Tireur(np.concatenate([d.x for _, d in pans]), T)
        for x, ts, poids in [(v, t, w)] + [(c.x, c.ts, c.os) for c in couches if c.nom == "braies"]:
            part, ax = _axe(x, poids, repos)
            s = np.flatnonzero(part > 0.15)
            if not len(s):
                continue
            r = x[s] - ax[s]
            long_ = np.linalg.norm(r, axis=1)
            d = unitaire(r)
            tri, _, loin = tir.tire(x[s] + d * 0.02, d)
            ok = (tri >= 0) & (loin < 30)
            fond = np.zeros(len(x))
            for k, (j, _) in enumerate(pans):
                q = np.flatnonzero(ok)[de[tri[ok]] == k]
                if len(q):
                    fond[s[q]] = np.clip((arbres[j].query(x[s[q]] + d[q] * loin[q][:, None])[0] - 2.0) / 9.0, 0, 1)
            fond = fond * fond * (3 - 2 * fond) * np.clip(part * 1.6 - 0.3, 0, 1)
            m, deg = _voisins(len(x), ts)
            for _ in range(12):
                fond = 0.5 * fond + 0.5 * (m @ fond) / deg
            x[s] -= d * (fond[s] * np.minimum(2.8, 0.3 * long_))[:, None]
    return v, corps
