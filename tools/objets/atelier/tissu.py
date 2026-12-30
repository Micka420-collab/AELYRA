"""Tissu simulé une fois, puis échantillonné à la finesse voulue : les plis sont les mêmes à tous les niveaux.

Méthode : particules et contraintes de distance (dynamique par positions), collisions avec une forme donnée par sa distance.
Le calcul ne dépend que des paramètres, donc un même objet retombe toujours de la même façon.
"""
from __future__ import annotations

import numpy as np
from numba import njit

from . import formes as F

_CACHE: dict = {}


@njit(cache=True)
def _tend(p, w, a, b, l0, k, tours):
    for _ in range(tours):
        for i in range(len(a)):
            ia, ib = a[i], b[i]
            wa, wb = w[ia], w[ib]
            s = wa + wb
            if s == 0:
                continue
            x = p[ib, 0] - p[ia, 0]
            y = p[ib, 1] - p[ia, 1]
            z = p[ib, 2] - p[ia, 2]
            l = (x * x + y * y + z * z) ** 0.5
            if l < 1e-9:
                continue
            c = k[i] * (l - l0[i]) / (l * s)
            p[ia, 0] += wa * c * x
            p[ia, 1] += wa * c * y
            p[ia, 2] += wa * c * z
            p[ib, 0] -= wb * c * x
            p[ib, 1] -= wb * c * y
            p[ib, 2] -= wb * c * z


def _liens(nu, nv, pu, pv, plis, ferme_u):
    n = np.arange(nu * nv).reshape(nu, nv)
    A, B, L, K = [], [], [], []

    def lie(du, dv, k):
        i = np.arange(nu if ferme_u else nu - du)
        j0, j1 = max(0, -dv), nv - max(0, dv)
        j = np.arange(j0, j1)
        I, J = np.meshgrid(i, j, indexing="ij")
        A.append(n[I, J].ravel())
        B.append(n[(I + du) % nu, J + dv].ravel())
        L.append(np.full(I.size, np.hypot(du * pu, dv * pv)))
        K.append(np.full(I.size, k))

    lie(1, 0, 1.0), lie(0, 1, 1.0)
    lie(1, 1, 0.45), lie(1, -1, 0.45)
    lie(2, 0, plis), lie(0, 2, plis)
    a, b, l, k = (np.concatenate(x) for x in (A, B, L, K))
    o = np.random.default_rng(7).permutation(len(a))  # ordre mélangé : pas de traînée dans un sens
    return a[o].astype(np.int64), b[o].astype(np.int64), l[o], k[o]


def tombe(cle, depart, dim, obstacle, maille=0.35, pas=420, plis=0.10, poids=1.0, frotte=0.55, ecart=0.05, guide=None, ferme_u=False, amorti=0.985, tours=6, graine=0, froisse=0.0, sol=None):
    """Laisse tomber un tissu de `dim` centimètres. Renvoie la grille (nu, nv, 3) des positions finales.

    `depart(u, v)` donne la position de départ (u et v entre 0 et 1), `obstacle(p)` la distance à la forme (négative dedans),
    `guide(p, t)` peut corriger les positions à chaque pas (t va de 0 à 1) pour nouer ou pincer.
    """
    if cle in _CACHE:
        return _CACHE[cle]
    nu, nv = max(6, int(round(dim[0] / maille))) + (0 if ferme_u else 1), max(6, int(round(dim[1] / maille))) + 1
    u = np.arange(nu) / (nu if ferme_u else nu - 1)
    U, V = np.meshgrid(u, np.linspace(0, 1, nv), indexing="ij")
    p = np.asarray(depart(U, V), float).reshape(-1, 3).copy()
    g = np.random.default_rng(graine)
    if froisse:
        from .bruits import fbm
        p[:, 2] += froisse * fbm(np.stack([U.ravel() * dim[0], V.ravel() * dim[1], np.full(U.size, graine + 0.5)], 1), 2.2, 3, graine)
    pu, pv = dim[0] / (nu if ferme_u else nu - 1), dim[1] / (nv - 1)
    a, b, l0, k = _liens(nu, nv, pu, pv, plis, ferme_u)
    w = np.ones(len(p))
    q = p.copy()
    grav = np.array([0, 0, -0.012 * poids * maille / 0.35])
    d = lambda x: np.minimum(obstacle(x), x[..., 2] - sol) if sol is not None else obstacle(x)
    e = 0.02 * maille
    for i in range(pas):
        t = i / (pas - 1)
        v = (p - q) * amorti
        lim = 0.35 * maille
        n = np.linalg.norm(v, axis=1, keepdims=True)
        v *= np.minimum(1, lim / np.maximum(n, 1e-9))
        q = p.copy()
        p = p + v + grav
        _tend(p, w, a, b, l0, k, tours)
        if guide is not None:
            r = guide(p.reshape(nu, nv, 3), t)
            p = (r if r is not None else p).reshape(-1, 3)
        x = d(p)
        s = x < ecart
        if s.any():
            z = p[s]
            gr = np.stack([d(z + np.eye(3)[j] * e) - d(z - np.eye(3)[j] * e) for j in range(3)], 1)
            gr /= np.maximum(np.linalg.norm(gr, axis=1, keepdims=True), 1e-9)
            z = z + gr * (ecart - x[s])[:, None]
            m = z - q[s]
            tang = m - (m * gr).sum(1, keepdims=True) * gr
            p[s] = z - tang * frotte
    r = p.reshape(nu, nv, 3)
    _CACHE[cle] = r
    return r


def _lit(grille, U, V, ferme_u):
    """Lecture bicubique de la grille simulée."""
    from scipy.ndimage import map_coordinates
    nu, nv, _ = grille.shape
    if ferme_u:
        m = 4
        gr = np.concatenate([grille[-m:], grille, grille[: m + 1]])
        c = [U * nu + m, V * (nv - 1)]
    else:
        gr, c = grille, [U * (nu - 1), V * (nv - 1)]
    return np.stack([map_coordinates(gr[..., i], c, order=3, mode="nearest") for i in range(3)], -1)


def etoffe(grille, dim, epais=0.06, ferme_u=False, n=None, double=True, ourlet=0.0, bord=None):
    """Transforme la grille simulée en maillage au niveau courant.

    `ourlet` épaissit le bord, `bord(u, v)` renvoie de nouveaux (u, v) pour manger ou effranger le contour.
    """
    t = F._etat["taille"]
    if F.fin():
        nu, nv = (max(24, min(420, int(d / (0.0050 * t)))) for d in dim)
    else:
        k = {"L0": 20, "L1": 11, "L2": 6}[F._etat["niveau"].nom]
        nu, nv = n and tuple(max(3, int(round(x * k / 20))) for x in n) or tuple(max(3, int(round(k * d / max(dim)))) for d in dim)

    def f(U, V):
        if bord is not None and F.fin():
            U, V = bord(U, V)
        return _lit(grille, U, V, ferme_u)

    m = F.nappe(f, nu, nv, ferme_u=ferme_u, uv=dim)
    if double and epais > 0:
        if ourlet and F.fin():
            b = np.minimum(np.minimum(m.att["u"], 1 - m.att["u"]) * dim[0] if not ferme_u else 1e9, np.minimum(m.att["v"], 1 - m.att["v"]) * dim[1])
            n_ = m.normales()
            h = ourlet * np.exp(-((b - ourlet * 1.6) / (ourlet * 1.1)) ** 2)
            k = F.epaissit(m, epais)
            hh = np.concatenate([h, h])
            k.v += k.normales() * hh[:, None] * 0.5
            return k
        return F.epaissit(m, epais)
    return m
