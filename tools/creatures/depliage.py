# SPDX-License-Identifier: GPL-3.0-or-later
"""Version légère d'une forme sculptée : réduction, recalage sur la forme fine, coupe en régions et dépliage."""
from __future__ import annotations

import heapq

import numpy as np
from scipy.sparse import coo_matrix, vstack
from scipy.sparse.csgraph import connected_components
from scipy.sparse.linalg import lsqr

from personnages.maillage import Maillage, croix2, normales_sommets, unitaire
from personnages.organiques import Organique, depuis_blender, oublie, reduit, vers_blender


# ---- réduction --------------------------------------------------------------------------------------------------
def allege(m: Maillage, triangles: int, recale=True):
    """Réduit une forme fermée à `triangles` triangles, puis gonfle le résultat pour rendre le volume perdu.

    Renvoie (sommets, triangles).
    """
    v, t, _, _ = reduit(m.v, m.t, None, None, triangles)
    a = np.linalg.norm(np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]]), axis=1)
    p = Maillage(v, t[a > 1e-6]).nettoie()
    if recale:
        p.v = recale_sur(p.v, p.t, m)
    return p.v, p.t


def recale_sur(v, t, haute: Maillage, points=60_000, souplesse=0.35, borne=0.6, graine=5):
    """Déplace chaque sommet le long de sa normale pour que les facettes passent au plus près de la forme fine.

    Un sommet posé sur une surface bombée laisse les facettes dessous : la silhouette maigrit. On résout au sens des
    moindres carrés le décalage qui annule l'écart moyen, avec un rappel vers zéro et vers les voisins.
    """
    from personnages.rayons import Tireur
    rng = np.random.default_rng(graine)
    n = normales_sommets(v, t)
    fn = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
    aire = np.linalg.norm(fn, axis=1)
    k = rng.choice(len(t), points, p=aire / aire.sum())
    b = rng.dirichlet((1, 1, 1), points)
    p, d = (v[t[k]] * b[..., None]).sum(1), fn[k] / aire[k, None]
    tire = Tireur(haute.v, haute.t)
    tri, bar, ok = tire.plus_proche_le_long(p, d, 1.5)
    q = (haute.v[haute.t[tri]] * bar[..., None]).sum(1)
    e = ((q - p) * d).sum(1)
    ok &= np.abs(e) < 1.4
    lig = np.repeat(np.arange(ok.sum()), 3)
    col = t[k[ok]].ravel()
    poids = (b[ok] * np.einsum("ijk,ik->ij", n[t[k[ok]]], d[ok])).ravel()
    A = coo_matrix((poids, (lig, col)), shape=(ok.sum(), len(v)))
    ar = np.unique(np.sort(np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]), 1), axis=0)
    r = np.sqrt(points / len(v)) * souplesse
    i = np.arange(len(ar))
    lisse = coo_matrix((np.concatenate([np.full(len(ar), r), np.full(len(ar), -r)]), (np.concatenate([i, i]), ar.T.ravel())), shape=(len(ar), len(v)))
    rappel = coo_matrix((np.full(len(v), 0.3 * r), (np.arange(len(v)), np.arange(len(v)))), shape=(len(v), len(v)))
    x = lsqr(vstack([A, lisse, rappel]).tocsr(), np.concatenate([e[ok], np.zeros(len(ar) + len(v))]), iter_lim=300)[0]
    return v + np.clip(x, -borne, borne)[:, None] * n


# ---- régions ----------------------------------------------------------------------------------------------------
def _voisins(t):
    """Pour chaque arête partagée par deux triangles : (arête, triangle a, triangle b)."""
    e = np.sort(np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]), 1)
    f = np.tile(np.arange(len(t)), 3)
    o = np.lexsort((e[:, 1], e[:, 0]))
    e, f = e[o], f[o]
    m = np.nonzero((e[:-1] == e[1:]).all(1))[0]
    return e[m], f[m], f[m + 1]


def regularise(t, region, tours=8):
    """Un triangle entouré d'une autre région la rejoint : les coutures perdent leurs dents de scie."""
    _, a, b = _voisins(t)
    r = np.asarray(region).copy()
    k = r.max() + 1
    for _ in range(tours):
        vote = np.zeros((len(t), k))
        np.add.at(vote, (a, r[b]), 1)
        np.add.at(vote, (b, r[a]), 1)
        neuf = np.where(vote.max(1) >= 2, vote.argmax(1), r)
        if (neuf == r).all():
            break
        r = neuf
    # une miette isolée rejoint sa voisine la plus présente
    memes = r[a] == r[b]
    n, c = connected_components(coo_matrix((np.ones(memes.sum()), (a[memes], b[memes])), shape=(len(t), len(t))), directed=False)
    taille = np.bincount(c)
    for i in np.nonzero(taille < 6)[0]:
        m = c == i
        autour = np.concatenate([r[b[m[a] & ~m[b]]], r[a[m[b] & ~m[a]]]])
        if len(autour):
            r[m] = np.bincount(autour).argmax()
    return r


def _boucles(aretes):
    """Composantes des arêtes de bord : une par boucle."""
    u, i = np.unique(aretes, return_inverse=True)
    i = i.reshape(-1, 2)
    n, c = connected_components(coo_matrix((np.ones(len(i)), i.T), shape=(len(u), len(u))), directed=False)
    return [u[c == k] for k in range(n)]


def _chemin(v, voisins, departs, arrivees, cout):
    """Plus court chemin le long des arêtes, d'un ensemble de sommets à un autre ; `cout` renchérit les endroits vus."""
    d = {int(s): 0.0 for s in departs}
    pred, tas, but = {}, [(0.0, int(s)) for s in departs], {int(x) for x in arrivees}
    heapq.heapify(tas)
    while tas:
        c, s = heapq.heappop(tas)
        if c > d.get(s, 1e18):
            continue
        if s in but:
            r = []
            while s in pred:
                r.append((s, pred[s]))
                s = pred[s]
            return r
        for x in voisins[s]:
            e = c + float(np.linalg.norm(v[x] - v[s])) * float(cout[x] + cout[s])
            if e < d.get(x, 1e18):
                d[x], pred[x] = e, s
                heapq.heappush(tas, (e, x))
    raise RuntimeError("région sans chemin entre ses deux bords")


def _plus_loin(v, voisins, departs):
    """Sommet le plus éloigné du bord, en suivant les arêtes."""
    d = {int(s): 0.0 for s in departs}
    tas = [(0.0, int(s)) for s in departs]
    heapq.heapify(tas)
    dernier = int(departs[0])
    while tas:
        c, s = heapq.heappop(tas)
        if c > d[s]:
            continue
        dernier = s
        for x in voisins[s]:
            e = c + float(np.linalg.norm(v[x] - v[s]))
            if e < d.get(x, 1e18):
                d[x] = e
                heapq.heappush(tas, (e, x))
    return dernier


def coutures(v, t, region, cout=None, creuse=2.2):
    """Arêtes à couper pour que chaque région s'ouvre à plat : ses bords, plus une fente entre deux bords d'un même anneau.

    Une région en doigt de gant, dont l'aire dépasse `creuse` fois celle du disque de même bord, est fendue jusqu'au bout.
    """
    cout = np.ones(len(v)) if cout is None else np.asarray(cout, float)
    e, a, b = _voisins(t)
    diff = region[a] != region[b]
    coupe = [e[diff]]
    memes = ~diff
    n, c = connected_components(coo_matrix((np.ones(memes.sum()), (a[memes], b[memes])), shape=(len(t), len(t))), directed=False)
    for k in range(n):
        q = t[c == k]
        ar = np.sort(np.concatenate([q[:, [0, 1]], q[:, [1, 2]], q[:, [2, 0]]]), 1)
        u, nb = np.unique(ar, axis=0, return_counts=True)
        bord = u[nb == 1]
        if len(bord) == 0:
            raise ValueError("une région est fermée sur elle-même : il lui faut une couture")
        bs = _boucles(bord)
        tour = np.linalg.norm(v[bord[:, 0]] - v[bord[:, 1]], axis=1).sum()
        aire = np.linalg.norm(np.cross(v[q[:, 1]] - v[q[:, 0]], v[q[:, 2]] - v[q[:, 0]]), axis=1).sum() / 2
        if len(bs) == 1 and aire < creuse * tour ** 2 / (4 * np.pi):
            continue
        vois = {}
        for x, y in u:
            vois.setdefault(int(x), []).append(int(y))
            vois.setdefault(int(y), []).append(int(x))
        pris = bs[0]
        if len(bs) == 1:
            bs = bs + [np.array([_plus_loin(v, vois, pris)])]
        for x in bs[1:]:
            ch = np.array(_chemin(v, vois, pris, x, cout))
            coupe.append(np.sort(ch, 1))
            pris = np.concatenate([pris, x, ch.ravel()])
    return np.unique(np.concatenate(coupe), axis=0)


def deplie(v, t, region, methode="MINIMUM_STRETCH", cout=None):
    """UV par coin de triangle, un îlot par région, chacun à l'échelle du modèle (centimètres)."""
    import bpy
    s = coutures(v, t, region, cout)
    o = vers_blender("tmp_uv", v, t)
    me = o.data
    ne = len(me.edges)
    ar = np.empty(ne * 2, np.int32)
    me.edges.foreach_get("vertices", ar)
    cle = lambda x: np.sort(x, 1) @ np.array([len(v), 1])
    me.edges.foreach_set("use_seam", np.isin(cle(ar.reshape(-1, 2).astype(np.int64)), cle(s)))
    me.uv_layers.new(name="UV")
    bpy.context.view_layer.objects.active = o
    o.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.unwrap(method=methode, fill_holes=False, margin=0.0, iterations=30)
    bpy.ops.object.mode_set(mode="OBJECT")
    _, t2, uv, _ = depuis_blender(o)
    oublie(o)
    if not np.array_equal(t2, t):
        raise RuntimeError("Blender a réordonné les triangles")
    return _a_l_echelle(v, t, uv, s)


def _a_l_echelle(v, t, uv, coupe):
    """Remet chaque îlot en centimètres et le range à part des autres."""
    e, a, b = _voisins(t)
    cle = lambda x: x @ np.array([len(v), 1])
    lie = ~np.isin(cle(e), cle(coupe))
    n, c = connected_components(coo_matrix((np.ones(lie.sum()), (a[lie], b[lie])), shape=(len(t), len(t))), directed=False)
    # une fente ne sépare pas l'îlot : les deux lèvres restent dans la même composante par l'autre côté
    uv, x0 = uv.copy(), 0.0
    for k in range(n):
        m = c == k
        q, w = v[t[m]], uv[m]
        a3 = np.linalg.norm(np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]), axis=1).sum()
        a2 = np.abs(croix2(w[:, 1] - w[:, 0], w[:, 2] - w[:, 0])).sum()
        w = w * np.sqrt(a3 / max(a2, 1e-12))
        w = w - w.reshape(-1, 2).min(0) + [x0, 0]
        x0 = w[..., 0].max() + 1.0
        uv[m] = w
    return uv


def etirement_uv(v, t, uv):
    """Par triangle : (plus grand, plus petit) agrandissement de la surface vers l'image, et signe de l'aire."""
    p = v[t]
    e1, e2 = p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]
    x = np.linalg.norm(e1, axis=1)
    i = unitaire(e1)
    y1 = (e2 * i).sum(1)
    y2 = np.linalg.norm(e2 - y1[:, None] * i, axis=1)
    u1, u2 = uv[:, 1] - uv[:, 0], uv[:, 2] - uv[:, 0]
    a = u1 / np.maximum(x, 1e-9)[:, None]
    b = (u2 - y1[:, None] * a) / np.maximum(y2, 1e-9)[:, None]
    s = np.linalg.svd(np.stack([a, b], -1), compute_uv=False)
    return s[:, 0], s[:, 1], np.sign(croix2(u1, u2))


# ---- pièce prête à peindre -----------------------------------------------------------------------------------------
def sculpte(nom, matiere, haute: Maillage, triangles, region, relief3d=None, recale=True, cache_fente=None, finesses=None, **kw) -> Organique:
    """Pièce de l'atelier tirée d'une sculpture. `region(centres, normales)` numérote les morceaux à déplier à part.

    `cache_fente(sommets)` : coût des endroits où passer une couture ; petit là où on ne la verra pas.
    `finesses` : part de définition d'une région, par numéro ; une face cachée peut se contenter de la moitié.
    """
    v, t = allege(haute, triangles, recale)
    fn = unitaire(np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]]))
    r0 = np.asarray(region(v[t].mean(1), fn))
    noms, r0 = np.unique(r0, return_inverse=True)
    r = regularise(t, r0)
    uv = deplie(v, t, r, cout=None if cache_fente is None else cache_fente(v))
    for k, x in (finesses or {}).items():
        uv[noms[r] == k] *= x
    p = Organique(nom, matiere, haute, v, t, uv, relief3d, **kw)
    p.region = noms[r]
    return p
