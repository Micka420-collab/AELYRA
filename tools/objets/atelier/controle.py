"""Contrôles sur les modèles : la version du jeu doit rester la même forme que la sculpture, pièce par pièce.

Une pièce trop longue, un trou ou un morceau oublié ne se voient pas toujours sur une image d'ensemble. Ici, chaque point de
la version du jeu cherche la sculpture la plus proche, et chaque point de la sculpture cherche la version du jeu.
"""
from __future__ import annotations

import numpy as np

from . import formes as F

BUDGETS = {"weapon": 6000, "armor": 8000, "consumable": 3000, "resource": 2000, "feed": 2000, "material": 2000, "tool": 3000, "quest": 2500, "relic": 5000}
TOLERANCE = 0.026           # part de la taille : au-delà, l'œil voit une pièce déplacée ou oubliée
ECART_MAX = 0.9             # la même limite en centimètres : sur une longue arme, 2,6 % cacheraient une branche entière
ECART_MIN = 0.02            # inutile de suivre la sculpture de plus près : la texture s'en charge
RATES = 0.12                # part des texels sans sculpture en face ; un modèle sain reste sous 5 %


def cote(categorie, rarete):
    """Côté des textures : 2K pour ce que l'on tient ou porte, 1K pour le reste."""
    return 2048 if categorie in ("weapon", "armor") or rarete in ("legendary", "mythic") else 1024


def points(m, n, graine=0):
    """Points tirés sur la surface d'un maillage, en proportion de l'aire."""
    t = m.tri()
    a, b, c = m.v[t[:, 0]], m.v[t[:, 1]], m.v[t[:, 2]]
    s = np.linalg.norm(np.cross(b - a, c - a), axis=1)
    if s.sum() <= 0:
        return m.v[:1]
    g = np.random.default_rng(graine)
    k = g.choice(len(t), n, p=s / s.sum())
    u, v = g.random(n), g.random(n)
    r = u + v > 1
    u[r], v[r] = 1 - u[r], 1 - v[r]
    return a[k] + (b[k] - a[k]) * u[:, None] + (c[k] - a[k]) * v[:, None]


def pieces_infideles(haut, bas, tolerance=0.012, n=1500):
    """Pièces dont la version du jeu s'écarte de la sculpture. `tolerance` : part de la taille de l'objet.

    Renvoie [(nom, écart en trop, écart en manque, aire du jeu, aire de la sculpture)] : le premier écart mesure ce que le jeu
    ajoute, le second ce qu'il oublie, tous deux en centimètres, au 98e centile pour ignorer un poil isolé."""
    from scipy.spatial import cKDTree
    from .cuisson import attache
    taille = float(max(np.ptp(np.concatenate([p.m.v for p in haut.pieces]), axis=0)))
    r = []
    for p, sources in zip(bas.pieces, attache(haut, bas)):
        propre = [q for q in sources if q.nom == p.nom] or sources
        h = np.concatenate([points(q.m, n) for q in sources] + [q.m.v[:: max(1, len(q.m.v) // 20000)] for q in sources])
        x, y = points(p.m, n), np.concatenate([points(q.m, n) for q in propre])
        trop = float(np.percentile(cKDTree(h).query(x)[0], 98))
        manque = float(np.percentile(cKDTree(np.concatenate([points(p.m, 12000), p.m.v])).query(y)[0], 98))
        if max(trop, manque) > min(tolerance * taille, ECART_MAX):
            r.append((p.nom, round(trop, 2), round(manque, 2)))
    return r


def bilan(id):
    """Tout ce qu'on sait dire d'un objet sans l'image : triangles par niveau, pièces infidèles, pièces oubliées."""
    from ..recettes import fabrique
    haut = fabrique(id, "sculpture")
    bas = {k: fabrique(id, k) for k in ("L0", "L1", "L2")}
    noms = {p.nom for p in bas["L0"].pieces}
    return dict(id=id, triangles={k: o.triangles for k, o in bas.items()}, infideles=pieces_infideles(haut, bas["L0"]),
                sculpture_seule=sorted({p.nom for p in haut.pieces} - noms), jeu_seul=sorted(noms - {p.nom for p in haut.pieces}))


def au_budget(id, budget=None, essais=(0.1, 0.15, 0.22, 0.32, 0.45, 0.65, 1.0, 1.4, 2.0, 2.8, 4.0, 5.6, 8.0)):
    """Version du jeu la plus fine qui tient dans le budget de triangles. Renvoie (objet, souplesse retenue).

    Les essais partent du plus fin et s'arrêtent au premier qui tient. Un petit objet saute ceux qui suivraient la sculpture
    de plus près que `ECART_MIN`."""
    from ..recettes import RECETTES, fabrique
    n = budget or RECETTES[id]["vue"].get("budget") or 3000
    plancher = ECART_MIN / (F.NIVEAUX["L0"].ecart * RECETTES[id]["taille"])
    utiles = [k for k in essais if k >= plancher] or [essais[-1]]
    for k in utiles:
        o = fabrique(id, "L0", k)
        if o.triangles <= n:
            break
    return o, k
