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


def deplie(m):
    """Aire du patron à plat rapportée à l'aire du maillage. Vers 1 quand tout va bien, 0 pour une pièce oubliée au dépliage."""
    def aire(p):
        d = p - p[:, :1]
        x, y = d[:, 1:-1], d[:, 2:]
        return np.abs((x[..., 0] * y[..., 1] - x[..., 1] * y[..., 0]).sum(1)).sum() / 2
    t = m.v[m.tri()]
    a3 = np.linalg.norm(np.cross(t[:, 1] - t[:, 0], t[:, 2] - t[:, 0]), axis=1).sum() / 2
    return float((aire(m.uq) if len(m.q) else 0.0) + (aire(m.ut) if len(m.t) else 0.0)) / max(float(a3), 1e-9)


def morceaux(o):
    """Chaque morceau d'un seul tenant : [(pièce, ses triangles)]. Une pièce peut en compter plusieurs, comme une poignée de graines."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    r = []
    for p in o.pieces:
        t = p.m.tri()
        _, w = np.unique(np.round(p.m.v * 1000).astype(np.int64), axis=0, return_inverse=True)
        s = w.reshape(-1)[t]
        lie = coo_matrix((np.ones(2 * len(s)), (np.r_[s[:, 0], s[:, 1]], np.r_[s[:, 1], s[:, 2]])), shape=(s.max() + 1,) * 2)
        e = connected_components(lie, directed=False)[1][s[:, 0]]
        r += [(p, t[e == k]) for k in np.unique(e)]
    return r


def _dedans(x, v, t):
    """Le point `x` est-il dans ce volume ? Un rayon en sort après un nombre impair de faces."""
    d = np.array([0.5217, 0.3061, 0.7964])
    a, e1, e2 = v[t[:, 0]], v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]]
    h = np.cross(d, e2)
    k = np.einsum("ij,ij->i", e1, h)
    k[np.abs(k) < 1e-12] = np.inf
    u = np.einsum("ij,ij->i", x - a, h) / k
    q = np.cross(x - a, e1)
    w, z = q @ d / k, np.einsum("ij,ij->i", e2, q) / k
    return int(((u >= 0) & (w >= 0) & (u + w <= 1) & (z > 0)).sum()) % 2 == 1


def flottants(o, sol=True):
    """Morceaux que rien ne tient : ni contact avec le reste, ni sol, ni volume qui les enferme. [(pièce, taille, écart)], en centimètres.

    Les pièces faites pour flotter le disent (`flotte`) et sont ignorées. Un écart plus petit que cinq millièmes de l'objet ne se
    voit pas et passe."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    from scipy.spatial import cKDTree
    l = [(p, t) for p, t in morceaux(o) if not p.flotte]
    if len(l) < 2:
        return []
    tout = np.concatenate([p.m.v[np.unique(t)] for p, t in l])
    pas = float(np.clip(np.ptp(tout, axis=0).max() / 200, 0.04, 0.5))
    aire = [float(np.linalg.norm(np.cross(p.m.v[t[:, 1]] - p.m.v[t[:, 0]], p.m.v[t[:, 2]] - p.m.v[t[:, 0]]), axis=1).sum() / 2) for p, t in l]
    x = [np.concatenate([p.m.v[np.unique(t)], points(F.Maillage(p.m.v, t=t), int(a / pas ** 2) + 12, k)]) for k, ((p, t), a) in enumerate(zip(l, aire))]
    n, q, qui = len(l), np.concatenate(x), np.repeat(np.arange(len(l)), [len(y) for y in x])
    j = qui[cKDTree(q).query_pairs(1.15 * pas, output_type="ndarray")]
    if sol:                                                   # ce qui touche la table est tenu : le sol est le morceau n
        bas = np.unique(qui[q[:, 2] < q[:, 2].min() + pas])
        j = np.concatenate([j, np.stack([bas, np.full(len(bas), n)], 1)])
    groupe = lambda j: connected_components(coo_matrix((np.ones(len(j)), (j[:, 0], j[:, 1])), shape=(n + 1,) * 2), directed=False)[1]
    e = groupe(j)
    chef = e[n] if sol else e[int(np.argmax(aire))]
    plus = [(k, m) for k in range(n) if e[k] != chef for m in np.argsort(aire)[::-1][:12] if m != k and aire[m] > aire[k] and _dedans(l[k][0].m.v[l[k][1][0, 0]], l[m][0].m.v, l[m][1])]
    if plus:
        e = groupe(np.concatenate([j, np.array(plus)]))
        chef = e[n] if sol else e[int(np.argmax(aire))]
    seuls = np.unique(e[:n][e[:n] != chef])
    tenu = cKDTree(q[e[qui] == chef])
    r = []
    for g in seuls:
        noms = sorted({l[k][0].nom for k in range(n) if e[k] == g})
        y = q[e[qui] == g]
        r.append((" + ".join(noms), round(float(np.ptp(y, axis=0).max()), 2), round(float(tenu.query(y)[0].min()), 2)))
    return sorted(r, key=lambda x: -x[1])


def tourne(axe, angle):
    """Rotation de `angle` degrés autour de `axe`, pour des points rangés en lignes : `x @ tourne(axe, angle).T`."""
    u = np.asarray(axe, float) / np.linalg.norm(axe)
    k = np.array([[0, -u[2], u[1]], [u[2], 0, -u[0]], [-u[1], u[0], 0]])
    a = np.radians(angle)
    return np.eye(3) + np.sin(a) * k + (1 - np.cos(a)) * k @ k


def debattement(o, groupe, centre, axe, maxi=30.0, pas=1.0):
    """Jusqu'où une pièce suspendue balance sans traverser le reste : (angle le plus négatif, angle le plus positif), en degrés.

    Chaque point de la pièce suit son arc par petits pas, et un rayon tiré d'un pas au suivant dit s'il passe à travers une
    surface. L'attache et ce qui touche déjà au repos ne comptent pas."""
    from embreex.mesh_construction import TriangleMesh
    from embreex.rtcore_scene import EmbreeScene
    from scipy.spatial import cKDTree
    sc, autour, x = EmbreeScene(), [], []
    for p in o.pieces:
        if p.nom in groupe:
            x += [p.m.v, points(p.m, 3000)]
        else:
            TriangleMesh(sc, p.m.v.astype(np.float32), p.m.tri().astype(np.int32))
            autour += [p.m.v, points(p.m, 20000)]
    x = np.concatenate(x)
    jeu = max(0.05, 0.0015 * float(np.ptp(np.concatenate([x, *autour]), axis=0).max()))
    loin = np.linalg.norm(x - np.asarray(centre, float), axis=1)
    x = x[(cKDTree(np.concatenate(autour)).query(x)[0] > jeu) & (loin > 0.12 * loin.max())] - np.asarray(centre, float)
    r = []
    for sens in (-1.0, 1.0):
        libre, avant = 0.0, x
        while len(x) and libre + pas <= maxi:
            y = x @ tourne(axe, sens * (libre + pas)).T
            d = y - avant
            n = np.maximum(np.linalg.norm(d, axis=1), 1e-6)
            port = (n + jeu).astype(np.float32)                     # s'arrête un peu avant de toucher
            h = sc.run(np.ascontiguousarray((avant + centre).astype(np.float32)), np.ascontiguousarray((d / n[:, None]).astype(np.float32)), port.copy(), query="DISTANCE")
            if (h < port * 0.999).any():
                break
            libre, avant = libre + pas, y
        r.append(sens * libre)
    return tuple(r)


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
