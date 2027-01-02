"""Formes sans plan ni axe : on écrit une distance, la peau se déduit. Une flamme, une coulée de cire, un tas, une racine.

`peau` tend une surface fermée sur le zéro d'un champ de distance (filet de surface : un sommet par case traversée), puis
ramène chaque sommet sur ce zéro. Les normales viennent du champ lui-même, donc deux volumes fondus n'ont pas de couture.
"""
from __future__ import annotations

import numpy as np


def tige(p, axe, rayons):
    """Distance à une tige de rayon variable le long de `axe`, et l'endroit de la tige le plus proche (0 au pied, 1 à la pointe)."""
    axe, rayons = np.asarray(axe, float), np.asarray(rayons, float)
    a, ab = axe[:-1], np.diff(axe, axis=0)
    long2 = np.maximum((ab ** 2).sum(1), 1e-18)
    t = np.clip(((p[:, None] - a[None]) * ab[None]).sum(2) / long2, 0, 1)
    d = np.linalg.norm(p[:, None] - a[None] - t[..., None] * ab[None], axis=2) - (rayons[:-1] + t * np.diff(rayons))
    k = d.argmin(1)
    s = np.concatenate([[0], np.cumsum(np.sqrt(long2))])
    ligne = np.arange(len(p))
    return d[ligne, k], (s[k] + t[ligne, k] * np.diff(s)[k]) / s[-1]


def fond(a, b, k):
    """Réunion de deux volumes qui se fondent sur une épaisseur `k`."""
    h = np.maximum(k - np.abs(a - b), 0) / k
    return np.minimum(a, b) - 0.25 * k * h * h


def pente(champ, p, e=1e-5):
    """Direction dans laquelle la distance grandit le plus vite : la normale de la peau."""
    return np.column_stack([champ(p + d) - champ(p - d) for d in np.eye(3) * e]) / (2 * e)


def peau(champ, bas, haut, pas):
    """(sommets, normales, triangles) de la surface où `champ` s'annule, dans la boîte [bas, haut], à la maille `pas`."""
    bas = np.asarray(bas, float)
    n = np.ceil((np.asarray(haut, float) - bas) / pas).astype(int) + 1
    axes = [bas[i] + pas * np.arange(n[i]) for i in range(3)]
    G = champ(np.stack(np.meshgrid(*axes, indexing="ij"), -1).reshape(-1, 3)).reshape(n)
    for i in range(3):
        if min(np.take(G, 0, i).min(), np.take(G, -1, i).min()) < 0:
            raise ValueError("le volume touche le bord de sa boîte : la peau serait percée")
    poids, lieu, aretes = np.zeros(n - 1), np.zeros((*(n - 1), 3)), []
    for a in range(3):
        b, c = (a + 1) % 3, (a + 2) % 3
        g0, g1 = np.take(G, np.arange(n[a] - 1), a), np.take(G, np.arange(1, n[a]), a)
        coupe = (g0 < 0) != (g1 < 0)
        t = np.where(coupe, g0 / np.where(coupe, g0 - g1, 1.0), 0.0)
        aretes.append((coupe, g0 < 0))
        for db in (0, 1):
            for dc in (0, 1):
                vue = [slice(None)] * 3
                vue[b], vue[c] = slice(db, n[b] - 1 + db), slice(dc, n[c] - 1 + dc)
                m = coupe[tuple(vue)]
                poids += m
                lieu[..., a] += t[tuple(vue)] * m
                lieu[..., b] += db * m
                lieu[..., c] += dc * m
    plein = poids > 0
    rang = np.full(n - 1, -1)
    rang[plein] = np.arange(plein.sum())
    V = bas + pas * (np.argwhere(plein) + lieu[plein] / poids[plein][:, None])
    T = []
    for a, (coupe, dedans) in enumerate(aretes):
        b, c = (a + 1) % 3, (a + 2) % 3
        ou = np.argwhere(coupe)
        coins = []
        for db, dc in ((-1, -1), (0, -1), (0, 0), (-1, 0)):
            q = ou.copy()
            q[:, b] += db
            q[:, c] += dc
            coins.append(rang[tuple(q.T)])
        q = np.stack(coins, 1)
        envers = ~dedans[tuple(ou.T)]
        q[envers] = q[envers][:, ::-1]
        T += [q[:, [0, 1, 2]], q[:, [0, 2, 3]]]
    for _ in range(3):
        g = pente(champ, V)
        V = V - np.clip(champ(V), -pas, pas)[:, None] * g / np.maximum((g ** 2).sum(1), 1e-3)[:, None]
    N = pente(champ, V)
    return V, N / np.maximum(np.linalg.norm(N, axis=1), 1e-12)[:, None], np.concatenate(T)
