"""Volumes organiques décrits par une distance, puis transformés en maillage.

Sert à ce qu'un tour ou un tube ne sait pas faire : deux cols sur une seule panse, une pâte, un poisson, une racine.
Les UV viennent d'une projection par axe dominant, calculée sur la position : ils restent les mêmes à tous les niveaux.
"""
from __future__ import annotations

import numpy as np

from . import formes as F


def longueur(p):
    return np.sqrt((p * p).sum(-1))


def boule(p, c, r):
    return longueur(p - np.asarray(c, float)) - r


def ellipse(p, c, r):
    r = np.asarray(r, float)
    q = (p - np.asarray(c, float)) / r
    k = longueur(q)
    return k * (k - 1) / np.maximum(longueur(q / r), 1e-9)


def cone(p, a, b, ra, rb):
    """Capsule dont le rayon passe de ra en a à rb en b."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    d = b - a
    t = np.clip(((p - a) @ d) / (d @ d), 0, 1)
    return longueur(p - a - t[..., None] * d) - (ra + (rb - ra) * t)


def chaine(p, pts, rayons, k=0.0):
    r = None
    for i in range(len(pts) - 1):
        d = cone(p, pts[i], pts[i + 1], rayons[i], rayons[i + 1])
        r = d if r is None else union(r, d, k)
    return r


def pave(p, c, dim, arrondi=0.0):
    q = np.abs(p - np.asarray(c, float)) - np.asarray(dim, float) / 2 + arrondi
    return longueur(np.maximum(q, 0)) + np.minimum(q.max(-1), 0) - arrondi


def tore(p, c, R, r, axe=2):
    q = p - np.asarray(c, float)
    a, b = [i for i in range(3) if i != axe]
    return np.hypot(np.hypot(q[..., a], q[..., b]) - R, q[..., axe]) - r


def cylindre(p, c, r, h, arrondi=0.0, axe=2):
    q = p - np.asarray(c, float)
    a, b = [i for i in range(3) if i != axe]
    d = np.stack([np.hypot(q[..., a], q[..., b]) - r + arrondi, np.abs(q[..., axe]) - h / 2 + arrondi], -1)
    return longueur(np.maximum(d, 0)) + np.minimum(d.max(-1), 0) - arrondi


def revolution(p, profil):
    """Distance signée à un profil fermé (rayon, hauteur) tourné autour de Z."""
    q = np.stack([np.hypot(p[..., 0], p[..., 1]), p[..., 2]], -1)
    v = np.asarray(profil, float)
    d = np.full(q.shape[:-1], 1e18)
    s = np.ones(q.shape[:-1])
    for i in range(len(v)):
        a, b = v[i], v[i - 1]
        e, w = b - a, q - a
        t = np.clip((w @ e) / max(e @ e, 1e-12), 0, 1)
        d = np.minimum(d, ((w - t[..., None] * e) ** 2).sum(-1))
        c1, c2, c3 = q[..., 1] >= a[1], q[..., 1] < b[1], e[0] * w[..., 1] > e[1] * w[..., 0]
        s = np.where((c1 & c2 & c3) | (~c1 & ~c2 & ~c3), -s, s)
    return s * np.sqrt(d)


def union(a, b, k=0.0):
    if k <= 0:
        return np.minimum(a, b)
    h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1)
    return b + (a - b) * h - k * h * (1 - h)


def moins(a, b, k=0.0):
    return -union(-a, b, k)


def inter(a, b, k=0.0):
    return -union(-a, -b, k)


def volume(f, bas, haut, pas=None, relief=None, lissage=1, erreur=None, axes=(0, 1, 2)):
    """Maillage de la surface f = 0. `pas` est la finesse de la version sculptée, en centimètres."""
    from skimage.measure import marching_cubes
    bas, haut = np.asarray(bas, float), np.asarray(haut, float)
    t = F._etat["taille"]
    pas = pas or 0.011 * t
    h = pas if F.fin() else min(pas * 2.4, float((haut - bas).min()) / 9)
    n = np.maximum(np.ceil((haut - bas) / h).astype(int) + 1, 5)
    ax = [np.linspace(bas[i], bas[i] + h * (n[i] - 1), n[i]) for i in range(3)]
    g = np.stack(np.meshgrid(*ax, indexing="ij"), -1)
    d = np.empty(g.shape[:-1])
    for i in range(0, n[0], 24):
        d[i:i + 24] = f(g[i:i + 24])
    if d.min() >= 0 or d.max() <= 0:
        raise ValueError("Volume vide")
    v, tr, _, _ = marching_cubes(d, 0.0, spacing=(h, h, h))
    v = v + bas
    m = F.Maillage(v, t=tr[:, ::-1])
    if (m.normales()[:2000] * _pente(f, v[:2000], h)).sum() < 0:
        m.retourne()
    for _ in range(lissage):
        m.v = _adoucit(m, 0.5)
    if not F.fin():
        m = simplifie(m, erreur or F.ecart())
    if relief is not None and F.fin():
        m.gonfle(relief)
    return boite(m, axes)


def _pente(f, p, h):
    e = h * 0.5
    return np.stack([f(p + np.eye(3)[i] * e) - f(p - np.eye(3)[i] * e) for i in range(3)], -1)


def _adoucit(m, k):
    t = m.tri()
    e = np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]])
    e = np.concatenate([e, e[:, ::-1]])
    n = np.maximum(np.bincount(e[:, 0], minlength=len(m.v)), 1)[:, None]
    s = np.stack([np.bincount(e[:, 0], m.v[e[:, 1], i], len(m.v)) for i in range(3)], 1) / n
    return m.v * (1 - k) + s * k


def _arrondi(m, tours=2, k=0.5):
    """Adoucit toutes les arêtes d'un maillage dense, sans toucher aux UV."""
    for _ in range(tours):
        m.v = _adoucit(m, k)
    return m


def simplifie(m, erreur, cible=0):
    """Réduit un maillage de triangles en gardant sa forme à `erreur` centimètres près (meshoptimizer)."""
    import meshoptimizer as mo
    v = np.ascontiguousarray(m.v, np.float32)
    i = np.ascontiguousarray(m.tri().ravel(), np.uint32)
    out = np.zeros_like(i)
    n = mo.simplify(out, i, v, target_index_count=int(cible) * 3, target_error=float(erreur), options=mo.SIMPLIFY_ERROR_ABSOLUTE)
    t = out[: int(n)].reshape(-1, 3).astype(np.int32)
    util = np.unique(t)
    nv = np.full(len(v), -1, np.int32)
    nv[util] = np.arange(len(util))
    return F.Maillage(m.v[util], t=nv[t], att={k: a[util] for k, a in m.att.items()})


def boite(m, axes=(0, 1, 2)):
    """UV par projection sur l'axe que la face regarde le plus. Un îlot par direction."""
    def uv(fa, cle_u, cle_i):
        if not len(fa):
            return
        w = m.v[fa]
        n = np.cross(w[:, 1] - w[:, 0], w[:, 2] - w[:, 0])
        k = np.array([1.0 if i in axes else 0.0 for i in range(3)])
        a = np.argmax(np.abs(n) * k, 1)
        s = n[np.arange(len(n)), a] < 0
        autre = np.array([[1, 2], [0, 2], [0, 1]])[a]
        u = np.take_along_axis(w, autre[:, None, :].repeat(w.shape[1], 1), 2)
        u[s, :, 0] *= -1
        setattr(m, cle_u, u)
        setattr(m, cle_i, (a * 2 + s).astype(np.int32))
    uv(m.t, "ut", "it")
    uv(m.q, "uq", "iq")
    return m
