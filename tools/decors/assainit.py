"""Dernière toilette d'un objet monté : des normales franches partout, et aucune face confondue avec une autre.

Deux faces dans le même plan scintillent en jeu : la carte graphique ne sait pas laquelle est devant. À la main, on en
oublie toujours. Ici, des rayons les trouvent, et la plus petite des deux pièces avance d'un petit millimètre.
"""
from __future__ import annotations

from dataclasses import replace

import numpy as np

from .formes import Maille, nettoie, unit

JEU = 0.00030            # en dessous de trois dixièmes de millimètre, deux faces parallèles sont confondues
MEME_PLAN = 0.9998       # cosinus : à plus d'un degré d'écart, les faces se croisent seulement, et rien ne scintille


def contacts(m: Maille, rayons=5, jeu=JEU, graine=1) -> dict:
    """Faces confondues et tournées du même côté : numéros de triangles, surface de chaque contact, point, normale.

    De chaque triangle, un rayon part de 1,5 mm devant la surface et y revient. S'il touche un autre triangle juste au
    même endroit, les deux se disputent le pixel.
    """
    vide = dict(a=np.zeros(0, int), b=np.zeros(0, int), aire=np.zeros(0), point=np.zeros((0, 3)), normale=np.zeros((0, 3)))
    if not len(m.t):
        return vide
    from embreex.mesh_construction import TriangleMesh
    from embreex.rtcore_scene import EmbreeScene
    sc = EmbreeScene()
    _garde = TriangleMesh(sc, m.v.astype(np.float32), m.t.astype(np.int32))
    q = m.v[m.t]
    g = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])
    n, aire = unit(g), 0.5 * np.linalg.norm(g, axis=1)
    r = np.random.default_rng(graine)
    R = [vide]
    for _ in range(rayons):
        b = r.dirichlet((1.4, 1.4, 1.4), len(q))
        p = np.einsum("ij,ijk->ik", b, q)
        h = sc.run((p + 0.0015 * n).astype(np.float32), np.ascontiguousarray((-n).astype(np.float32)), np.full(len(p), 0.0015 + 2 * jeu, np.float32), output=True)
        w = h["primID"].astype(np.int64)
        k = np.nonzero((w >= 0) & (w != np.arange(len(q))) & (np.abs(h["tfar"] - 0.0015) < jeu))[0]
        w = w[k]
        ok = np.einsum("ij,ij->i", n[k], n[w]) > MEME_PLAN
        k, w = k[ok], w[ok]
        # deux triangles voisins d'une même face partagent un sommet : ce n'est pas un défaut
        loin = (np.linalg.norm(q[k][:, :, None] - q[w][:, None], axis=-1) > 1e-5).all((1, 2)) | (m.p[k] != m.p[w])
        k, w = k[loin], w[loin]
        R.append(dict(a=k, b=w, aire=aire[k] / rayons, point=p[k], normale=n[k]))
    return {c: np.concatenate([x[c] for x in R]) for c in vide}


def confondues(m: Maille, rayons=5) -> float:
    """Surface disputée, en m²."""
    return float(contacts(m, rayons)["aire"].sum())


def decolle(m: Maille, ecart=0.0008, tours=8, seuil=2e-6) -> Maille:
    """Avance d'un petit millimètre la plus petite des deux pièces, jusqu'à ce que plus rien ne se dispute."""
    v = m.v.copy()
    taille = np.bincount(m.p, m.aires, int(m.p.max(initial=0)) + 1)
    sp = np.zeros(len(v), int)
    sp[m.t.ravel()] = np.repeat(m.p, 3)
    for tour in range(tours):
        c = contacts(replace(m, v=v), 4, graine=tour + 1)
        a, b = m.p[c["a"]], m.p[c["b"]]
        autre = a != b
        a, b, s, n = a[autre], b[autre], c["aire"][autre], c["normale"][autre]
        if s.sum() < seuil:
            break
        petite = np.where((taille[a] < taille[b]) | ((taille[a] == taille[b]) & (a < b)), a, b)
        bouge = np.zeros((len(taille), 3))
        for k in np.unique(petite):
            i = np.nonzero(petite == k)[0]
            if s[i].sum() < 0.1 * seuil:
                continue
            axe = n[i[np.argmax(s[i])]]                       # le côté le plus disputé
            bouge[k] = unit(((n[i] @ axe > 0.5) * s[i]) @ n[i]) * ecart * (1 + 0.23 * tour)
        v += bouge[sp]
    return replace(m, v=v)


def redresse(m: Maille) -> Maille:
    """Redonne une normale aux sommets qui n'en ont plus (pointe d'une coque, bord pincé), puis oriente les triangles."""
    l = np.linalg.norm(m.n, axis=1)
    n = m.n / np.maximum(l, 1e-12)[:, None]
    nus = l < 0.5
    if nus.any():
        q = m.v[m.t]
        g = np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0])
        g = g * np.where(np.einsum("ij,ij->i", g, m.n[m.t].sum(1)) < 0, -1.0, 1.0)[:, None]
        s = np.zeros_like(n)
        for k in range(3):
            np.add.at(s, m.t[:, k], g)
        n[nus] = np.where(np.linalg.norm(s[nus], axis=1, keepdims=True) > 1e-14, unit(s[nus]), [[0.0, 0.0, 1.0]])
    return nettoie(replace(m, n=n))


def assainit(m: Maille) -> Maille:
    return decolle(redresse(m)) if len(m.t) else m
