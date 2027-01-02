# SPDX-License-Identifier: GPL-3.0-or-later
"""Version légère d'une forme sculptée : réduction, recalage sur la forme fine, coupe en régions et dépliage."""
from __future__ import annotations

import hashlib
import heapq
import os
from pathlib import Path

import numpy as np
from scipy.sparse import coo_matrix, vstack
from scipy.sparse.csgraph import connected_components
from scipy.sparse.linalg import lsqr

from personnages.maillage import Maillage, croix2, normales_sommets, unitaire
from personnages.organiques import Organique, depuis_blender, oublie, reduit, vers_blender

from .reserve import ABIME


# ---- réduction --------------------------------------------------------------------------------------------------
def allege(m: Maillage, triangles: int, recale=True):
    """Réduit une forme fermée à `triangles` triangles, puis gonfle le résultat pour rendre le volume perdu.

    Renvoie (sommets, triangles).
    """
    v, t, _, _ = reduit(m.v, sans_miettes(m), None, None, triangles)
    if len(t) > 1.1 * triangles + 8:
        raise ValueError(f"{len(t)} triangles au lieu de {triangles} : la forme a des parois qui se touchent, sculptez-la à un pas plus large")
    a = np.linalg.norm(np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]]), axis=1)
    # une paroi trop mince se referme en deux triangles dos à dos : ils ne montrent rien
    _, i, nb = np.unique(np.sort(t, 1), axis=0, return_inverse=True, return_counts=True)
    p = Maillage(v, t[(a > 1e-6) & (nb[i.ravel()] == 1)]).nettoie()
    if recale:
        p.v = recale_sur(p.v, p.t, m)
    return p.v, p.t


def sans_miettes(m: Maillage, part=0.02):
    """Triangles de la forme, sans les gouttes détachées qu'une grille trop large laisse autour d'un détail fin."""
    n, c = connected_components(coo_matrix((np.ones(2 * len(m.t)), (m.t[:, [0, 1]].T.ravel(), m.t[:, [1, 2]].T.ravel())), shape=(len(m.v),) * 2), directed=False)
    c = c[m.t[:, 0]]
    k = np.bincount(c, minlength=n)
    return m.t[k[c] >= part * k.max()]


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


def regularise(t, region, tours=8, miettes=6, fige=None):
    """Un triangle entouré d'une autre région la rejoint : les coutures perdent leurs dents de scie.

    Un morceau isolé de moins de `miettes` triangles rejoint sa voisine. `fige` : par région, vrai si elle ne prend
    ni ne donne aucun triangle.
    """
    _, a, b = _voisins(t)
    r = np.asarray(region).copy()
    k = r.max() + 1
    f = np.zeros(k, bool) if fige is None else np.asarray(fige, bool)
    for _ in range(tours):
        vote = np.zeros((len(t), k))
        np.add.at(vote, (a, r[b]), 1)
        np.add.at(vote, (b, r[a]), 1)
        neuf = np.where((vote.max(1) >= 2) & ~f[r] & ~f[vote.argmax(1)], vote.argmax(1), r)
        if (neuf == r).all():
            break
        r = neuf
    # une miette isolée rejoint sa voisine la plus présente
    memes = r[a] == r[b]
    n, c = connected_components(coo_matrix((np.ones(memes.sum()), (a[memes], b[memes])), shape=(len(t), len(t))), directed=False)
    taille = np.bincount(c)
    for i in np.nonzero(taille < miettes)[0]:
        m = c == i
        autour = np.concatenate([r[b[m[a] & ~m[b]]], r[a[m[b] & ~m[a]]]])
        autour = autour[~f[autour]]
        if len(autour) and not f[r[m][0]]:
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
            # un bord déjà touché par une fente précédente n'en demande pas d'autre
            ch = np.array(_chemin(v, vois, pris, x, cout), dtype=np.int64).reshape(-1, 2)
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


def face_boite(n):
    """Face du cube que regarde chaque normale : 0 et 1 pour ±X, 2 et 3 pour ±Y, 4 et 5 pour ±Z."""
    k = np.abs(n).argmax(1)
    return 2 * k + (n[np.arange(len(n)), k] < 0)


def plans_boite(base):
    """Projections droites des six faces, pour les régions base + face_boite(normale)."""
    f = lambda i, j: (lambda p: p[:, [i, j]])
    return {base + 2 * k + s: f(*((1, 2), (0, 2), (0, 1))[k]) for k in range(3) for s in (0, 1)}


def plan_tore(centre, axe, R, r):
    """Projection d'un anneau : tour de l'axe, puis tour du boudin. Chaque triangle reste d'un seul tenant à la coupure."""
    m = unitaire(np.asarray(axe, float))
    x = unitaire(np.cross(m, [0.31, 0.57, 0.76]))
    y = np.cross(m, x)

    def f(p):
        q = p - centre
        z = q @ m
        l = np.hypot(q @ x, q @ y)
        a, b = np.arctan2(q @ y, q @ x), np.arctan2(z, l - R)
        tour = lambda k: (lambda k3: k3[:, :1] + np.angle(np.exp(1j * (k3 - k3[:, :1]))))(k.reshape(-1, 3)).ravel() if len(k) % 3 == 0 else k
        return np.column_stack([tour(a) * R, tour(b) * r])
    return f


# ---- pièce prête à peindre -----------------------------------------------------------------------------------------
def sculpte(nom, matiere, haute: Maillage, triangles, region, relief3d=None, recale=True, cache_fente=None, finesses=None, projections=None, ote=(),
            miettes=6, reserve=None, **kw) -> Organique:
    """Pièce de l'atelier tirée d'une sculpture. `region(centres, normales)` numérote les morceaux à déplier à part.

    `cache_fente(sommets)` : coût des endroits où passer une couture ; petit là où on ne la verra pas.
    `finesses` : part de définition d'une région, par numéro ; une face cachée peut se contenter de la moitié.
    `projections` : par numéro de région, fonction points -> (n, 2) en centimètres, quand la forme connaît son propre plan.
    `ote` : régions retirées du modèle, parce qu'une autre pièce les cache toujours.
    `reserve` : dossier où retrouver le résultat tant que la forme, le budget et les régions n'ont pas changé.
    """
    f = None if reserve is None else Path(reserve) / f"leger-{nom}-{_cle(haute, triangles, region, recale, cache_fente, finesses, projections, ote, miettes)}.npz"
    if f is not None and f.exists():
        try:
            with np.load(f) as z:
                p = Organique(nom, matiere, haute, z["v"], z["t"], z["uv"], relief3d, **kw)
                p.region = z["region"]
            return p
        except ABIME:                                    # fichier coupé : on le refait
            pass
    v, t = allege(haute, triangles, recale)
    fn = unitaire(np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]]))
    r0 = np.asarray(region(v[t].mean(1), fn))
    if len(ote):
        garde = ~np.isin(r0, ote)
        u, t = np.unique(t[garde], return_inverse=True)
        v, t, r0 = v[u], t.reshape(-1, 3), r0[garde]
    noms, r0 = np.unique(r0, return_inverse=True)
    # une région projetée garde exactement les triangles qui regardent son plan : aucun ne s'y retourne
    fige = np.isin(noms, [k for k in (projections or {})])
    r = regularise(t, r0, miettes=miettes, fige=fige)
    uv = deplie(v, t, r, cout=None if cache_fente is None else cache_fente(v))
    x0 = uv[..., 0].max() + 5.0
    for k, f2 in (projections or {}).items():
        m = noms[r] == k
        if m.any():
            w = np.asarray(f2(v[t[m]].reshape(-1, 3)), float).reshape(-1, 3, 2)
            uv[m] = w - w.reshape(-1, 2).min(0) + [x0, 0]
            x0 = uv[m][..., 0].max() + 5.0
    for k, x in (finesses or {}).items():
        uv[noms[r] == k] *= x
    p = Organique(nom, matiere, haute, v, t, uv, relief3d, **kw)
    p.region = noms[r]
    if f is not None:
        f.parent.mkdir(parents=True, exist_ok=True)
        tmp = f.with_name(f"{f.stem}.{os.getpid()}.tmp.npz")
        np.savez(tmp, v=v, t=t, uv=uv, region=p.region)
        tmp.replace(f)
    return p


def _cle(haute, triangles, region, recale, cache_fente, finesses, projections, ote, miettes) -> str:
    """Empreinte de tout ce qui décide de la version légère ; les fonctions sont jugées sur ce qu'elles rendent."""
    h = hashlib.sha256(np.round(haute.v, 6).tobytes() + haute.t.tobytes())
    q = haute.v[haute.t[::23]]
    n = unitaire(np.cross(q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]))
    h.update(np.asarray(region(q.mean(1), n)).astype(np.int64).tobytes())
    if cache_fente is not None:
        h.update(np.round(np.asarray(cache_fente(q.mean(1)), float), 6).tobytes())
    for k, f in sorted((projections or {}).items()):
        h.update(np.round(np.asarray(f(q.mean(1)), float), 6).tobytes())
    h.update(repr((int(triangles), bool(recale), sorted((finesses or {}).items()), tuple(ote), int(miettes))).encode())
    h.update(Path(__file__).read_bytes())
    return h.hexdigest()[:24]
