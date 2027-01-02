"""Pièces découpées dans un contour : lames, fers de hache, limes, plaques. L'épaisseur et les biseaux suivent la distance au bord.

Le contour est tracé dans le plan (x, z), l'épaisseur va le long de y. Au niveau du jeu, on ne garde que les points
du contour et des arêtes utiles ; au niveau sculpture, une grille fine porte les coups de marteau et les gravures.
"""
from __future__ import annotations

import math

import numpy as np
from numba import njit
from scipy.spatial import Delaunay, cKDTree

from . import formes as F
from .bruits import cretes, fbm, lisse


def trace(points, pas=0.12):
    """Contour fermé. Un point suivi de 1 fait un angle vif ; entre deux angles vifs la courbe est souple."""
    p = np.array([(q[0], q[1], 0.0) for q in points], float)
    vifs = [i for i, q in enumerate(points) if len(q) > 2 and q[2]]
    if not vifs:
        n = max(12, int(F.longueur(np.concatenate([p, p[:1]]))[-1] / pas))
        return F.courbe(p, n, ferme=True)[:, :2]
    r = []
    for a, b in zip(vifs, vifs[1:] + [vifs[0] + len(p)]):
        s = p[[i % len(p) for i in range(a, b + 1)]]
        n = max(2, int(F.longueur(s)[-1] / pas) + 1)
        c = F.courbe(s, n) if len(s) > 2 else s[0] + (s[1] - s[0]) * np.linspace(0, 1, n)[:, None]
        r.append(c[:-1, :2])
    return np.concatenate(r)


def ruban(axe, largeur, pas=0.12):
    """Contour d'une bande autour d'une ligne ouverte. `largeur(t)` rend (côté gauche, côté droit) en centimètres."""
    c = np.array([(x, y, 0.0) for x, y in axe], float)
    n = max(8, int(F.longueur(c)[-1] / pas))
    c = F.courbe(c, n)[:, :2]
    t = np.linspace(0, 1, n)
    d = np.gradient(c, axis=0)
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    q = np.stack([-d[:, 1], d[:, 0]], 1)
    a, b = largeur(t)
    return np.concatenate([c + q * np.broadcast_to(a, t.shape)[:, None], (c - q * np.broadcast_to(b, t.shape)[:, None])[::-1]])


def aire(b):
    x, y = b[:, 0], b[:, 1]
    return 0.5 * float(np.sum(x * np.roll(y, -1) - np.roll(x, -1) * y))


def use(b, graine=0, force=0.05, coups=6, creux=(0.10, 0.45), zone=None, ech=1.6):
    """Bord vécu : un tremblement léger et quelques entailles. `zone(x, z)` dit où elles ont le droit de tomber.

    Au jeu, les niveaux fins gardent les mêmes entailles ; la simplification du contour n'en laisse que les profondes."""
    if not F.fin() and F.ecart() > 0.06:
        return b
    g = np.random.default_rng(graine)
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(np.concatenate([b, b[:1]]), axis=0), axis=1))])
    L, s = s[-1], s[:-1]
    d = np.roll(b, -2, 0) - np.roll(b, 2, 0)
    d /= np.maximum(np.linalg.norm(d, axis=1, keepdims=True), 1e-9)
    q = np.stack([-d[:, 1], d[:, 0]], 1) * (1 if aire(b) > 0 else -1)
    r = force * (0.5 + fbm(np.column_stack([b, 0 * s]), ech, 4, graine))
    ok = np.ones(len(b), bool) if zone is None else zone(b[:, 0], b[:, 1])
    if ok.any():
        for i in g.choice(np.flatnonzero(ok), min(coups, int(ok.sum())), replace=False):
            e = np.abs((s - s[i] + L / 2) % L - L / 2)
            l = g.uniform(0.18, 0.55)
            r = r + g.uniform(*creux) * np.clip(1 - (e / l) ** g.uniform(1.1, 1.8), 0, 1)
    return b + q * (r * (ok if zone is not None else 1))[:, None]


@njit(cache=True)
def _dedans(p, a, b):
    r = np.zeros(len(p), np.bool_)
    for i in range(len(p)):
        x, y = p[i]
        k = False
        for j in range(len(a)):
            if (a[j, 1] > y) != (b[j, 1] > y) and x < (b[j, 0] - a[j, 0]) * (y - a[j, 1]) / (b[j, 1] - a[j, 1]) + a[j, 0]:
                k = not k
        r[i] = k
    return r


class Contour:
    """Une ou plusieurs boucles fermées ; une boucle dans une autre fait un trou."""

    def __init__(s, *boucles):
        s.b = [np.asarray(x, float) for x in boucles]
        s.a = np.concatenate(s.b)
        s.z = np.concatenate([np.roll(x, -1, 0) for x in s.b])
        s.arbre = cKDTree((s.a + s.z) / 2)
        s.demi = float(np.linalg.norm(s.z - s.a, axis=1).max()) / 2

    def dedans(s, p):
        return _dedans(np.ascontiguousarray(p, float), s.a, s.z)

    def distance(s, p):
        """Positive dedans, négative dehors."""
        p = np.asarray(p, float).reshape(-1, 2)
        _, k = s.arbre.query(p, k=min(8, len(s.a)))
        a, z = s.a[k], s.z[k]
        d = z - a
        w = p[:, None] - a
        u = np.clip((w * d).sum(-1) / np.maximum((d * d).sum(-1), 1e-12), 0, 1)
        r = np.linalg.norm(w - u[..., None] * d, axis=-1).min(1)
        return np.where(s.dedans(p), r, -r)

    @property
    def bornes(s):
        return s.a.min(0), s.a.max(0)

    def niveau(s, d, pas):
        """Lignes à la distance `d` du bord."""
        from skimage.measure import find_contours
        a, b = s.bornes
        n = np.maximum(((b - a) / pas).astype(int) + 3, 4)
        x, y = np.linspace(a[0] - pas, b[0] + pas, n[0]), np.linspace(a[1] - pas, b[1] + pas, n[1])
        X, Y = np.meshgrid(x, y, indexing="ij")
        f = s.distance(np.stack([X, Y], -1).reshape(-1, 2)).reshape(X.shape)
        return [np.stack([x[0] + c[:, 0] * (x[1] - x[0]), y[0] + c[:, 1] * (y[1] - y[0])], 1) for c in find_contours(f, d) if len(c) > 5]


def _garde(p, tol, ferme=True):
    """Garde les points utiles d'une ligne. Une boucle garde toujours au moins quatre points, quel que soit le niveau."""
    if not ferme:
        return p[F.simplifie(p, tol)]
    # part du point le plus loin du centre, pour ne pas couper la boucle au milieu d'un plat
    p = np.roll(p, -int(np.argmax(np.linalg.norm(p - p.mean(0), axis=1))), 0)
    q = np.concatenate([p, p[:1]])
    while True:
        r = q[F.simplifie(q, tol)][:-1]
        if len(r) >= 4 or tol < 1e-4:
            return r
        tol *= 0.6


def bascule(p, t, h, vraie, passes=12):
    """Retourne les diagonales qui coupent la forme. Entre deux triangles voisins, on garde celle qui suit le mieux la
    vraie hauteur : sans cela, une arête tendue d'un bord à l'autre creuse un pli au milieu d'une partie étroite."""
    s = np.array([0.25, 0.5, 0.75])
    t = t.copy()
    for _ in range(passes):
        e = np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]])
        f, o = np.tile(np.arange(len(t)), 3), np.concatenate([t[:, 2], t[:, 0], t[:, 1]])
        r = {}
        for x, (a, b) in enumerate(e.tolist()):
            r.setdefault((min(a, b), max(a, b)), []).append(x)
        pa = np.array([v for v in r.values() if len(v) == 2])
        if not len(pa):
            break
        a, b, c, d = e[pa[:, 0], 0], e[pa[:, 0], 1], o[pa[:, 0]], o[pa[:, 1]]
        # l'autre diagonale c-d doit passer strictement entre a et b
        cote = lambda i, j, k: (p[j, 0] - p[i, 0]) * (p[k, 1] - p[i, 1]) - (p[j, 1] - p[i, 1]) * (p[k, 0] - p[i, 0])
        aire_ = np.abs(cote(a, b, c)) + np.abs(cote(a, b, d))
        ok = (cote(c, d, a) * cote(c, d, b) < 0) & (np.minimum(np.abs(cote(c, d, a)), np.abs(cote(c, d, b))) > 0.02 * aire_)

        def ecart(i, j):
            m = p[i][:, None] * (1 - s)[None, :, None] + p[j][:, None] * s[None, :, None]
            return np.abs(h[i][:, None] * (1 - s) + h[j][:, None] * s - vraie(m.reshape(-1, 2)).reshape(-1, 3)).sum(1)
        gain = np.where(ok, ecart(a, b) - ecart(c, d), 0)
        pris, change = np.zeros(len(t), bool), False
        for x in np.argsort(-gain):
            if gain[x] < 2e-3:
                break
            f0, f1 = f[pa[x, 0]], f[pa[x, 1]]
            if pris[f0] or pris[f1]:
                continue
            pris[f0] = pris[f1] = change = True
            t[f0], t[f1] = (a[x], d[x], c[x]), (d[x], b[x], c[x])
        if not change:
            break
    return t


def plaque(contour, demi, aretes=(), lignes=(), relief=None, tranche=0.0, pas=None, tol=None, fond=None):
    """Plaque fermée. `demi(d, x, z)` : demi-épaisseur selon la distance au bord. `lignes` : distances où passe une arête.

    `aretes` : lignes libres à garder, comme une gouttière. `relief(x, z, d, cote)` : ajout en centimètres, sculpture seulement.
    `tranche` : épaisseur au bord ; zéro donne un fil coupant.
    """
    c = contour if isinstance(contour, Contour) else Contour(*(contour if isinstance(contour, (list, tuple)) else [contour]))
    a, b = c.bornes
    surf = abs(sum(aire(x) for x in c.b))
    fin = F.fin()
    pas = pas or max(0.10, math.sqrt(surf / 52000)) if fin else None
    tol = tol or (0.0 if fin else min(max(F.ecart() * 1.3, 0.05), 0.075 * math.sqrt(surf)))
    bo = [x if fin else _garde(x, tol) for x in c.b]
    lib = []
    for d in lignes:
        for l in c.niveau(d, pas * 1.1 if fin else max(0.12, math.sqrt(surf) / 220)):
            f = np.linalg.norm(l[0] - l[-1]) < 1e-6
            l = l[:-1] if f else l
            if fin:
                lib.append(F.reechantillonne(np.column_stack([l, 0 * l[:, 0]]), max(4, int(F.longueur(l)[-1] / pas)))[:, :2])
            elif len(l) > 6:
                lib.append(_garde(l, tol * 1.6, f))
    for l in aretes:
        l = np.asarray(l, float)
        lib.append(F.reechantillonne(l, max(3, int(F.longueur(l)[-1] / pas))) if fin else _garde(l, tol * 1.6, False))
    bord = np.concatenate(bo)
    dur = [bord]
    if lib:
        l = np.concatenate(lib)
        l = l[c.distance(l) > (0.45 * pas if fin else 0.25 * tol)]
        dur.append(l)
    if fin:
        n = ((b - a) / (pas * np.array([1.0, 0.866]))).astype(int) + 2
        I, J = np.meshgrid(np.arange(n[0]), np.arange(n[1]), indexing="ij")
        g = np.stack([a[0] + (I + 0.5 * (J % 2)) * pas, a[1] + J * pas * 0.866], -1).reshape(-1, 2)
        g = g[c.distance(g) > 0.55 * pas]
        if len(dur) > 1:
            g = g[cKDTree(dur[1]).query(g)[0] > 0.55 * pas]
        dur.append(g)
    p = np.concatenate(dur)
    nb = len(bord)
    # deux points confondus feraient un triangle vide
    _, k = np.unique(np.round(p / 1e-5).astype(np.int64), axis=0, return_index=True)
    k = np.sort(k)
    p, nb = p[k], int((k < nb).sum())
    t = Delaunay(p).simplices
    fin_c = Contour(*bo) if not fin else c
    m = p[t].mean(1)
    u, v = p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]]
    s2 = u[:, 0] * v[:, 1] - u[:, 1] * v[:, 0]
    t = np.where((s2 < 0)[:, None], t[:, [0, 2, 1]], t)
    t = t[fin_c.dedans(m) & (np.abs(s2) > 1e-9)]
    d = np.maximum(c.distance(p), 0)
    d[:nb] = 0
    x, z = p[:, 0], p[:, 1]
    h = np.maximum(np.asarray(demi(d, x, z), float) * np.ones(len(p)), tranche / 2)
    if not fin:
        t = bascule(p, t, h, lambda q: np.maximum(np.asarray(demi(np.maximum(c.distance(q), 0), q[:, 0], q[:, 1]), float) * np.ones(len(q)), tranche / 2))
    ha, hb = h.copy(), h.copy()
    if fin and relief is not None:
        doux = lisse(d, 0.0, 0.16)
        ha = np.maximum(ha + relief(x, z, d, 1) * doux, 0.0)
        hb = np.maximum(hb + relief(x, z, d, -1) * doux, 0.0)
    y0 = np.zeros(len(p)) if fond is None else np.asarray(fond(x, z), float)
    ouvert = tranche > 1e-6
    if not ouvert:
        ha[:nb] = hb[:nb] = 0
    av = np.stack([x, y0 - ha, z], 1)             # face qui regarde -y : (x, z) y est direct
    ar = np.stack([x, y0 + hb, z], 1)
    N = len(p)
    if ouvert:
        idx = np.arange(N) + N
        V = np.concatenate([av, ar])
    else:
        idx = np.arange(N) + N - nb
        idx[:nb] = np.arange(nb)
        V = np.concatenate([av, ar[nb:]])
    ta, tb = t, idx[t][:, [0, 2, 1]]
    uv = lambda f, k: np.stack([k * p[f, 0], p[f, 1]], -1)
    T, ut, it = [ta, tb], [uv(ta, 1), uv(t[:, [0, 2, 1]], -1)], [np.zeros(len(ta), int), np.ones(len(tb), int)]
    q, uq, iq = np.zeros((0, 4), int), np.zeros((0, 4, 2)), np.zeros(0, int)
    if ouvert:
        e = np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]])
        cle = e[:, 0].astype(np.int64) * N + e[:, 1]
        inv = e[:, 1].astype(np.int64) * N + e[:, 0]
        e = e[~np.isin(cle, inv)]
        q = np.stack([e[:, 1], e[:, 0], idx[e[:, 0]], idx[e[:, 1]]], 1)
        suivant = {int(i): int(j) for i, j in e}
        lon, vu = {}, set()
        for i0 in suivant:
            if i0 in vu:
                continue
            i, s = i0, 0.0
            while i not in vu:
                vu.add(i)
                j = suivant.get(i)
                if j is None:
                    break
                lon[i] = (s, s + float(np.linalg.norm(p[j] - p[i])))
                s = lon[i][1]
                i = j
        s0 = np.array([lon.get(int(i), (0, 0)) for i in e[:, 0]]).reshape(-1, 2)
        th = tranche
        uq = np.stack([np.stack([s0[:, 1], 0 * s0[:, 0]], -1), np.stack([s0[:, 0], 0 * s0[:, 0]], -1), np.stack([s0[:, 0], 0 * s0[:, 0] + th], -1), np.stack([s0[:, 1], 0 * s0[:, 0] + th], -1)], 1)
        iq = np.full(len(q), 2)
    att = {"d": np.concatenate([d, d if ouvert else d[nb:]]), "cote": np.concatenate([np.ones(N), -np.ones(len(V) - N)])}
    return F.Maillage(V, q, np.concatenate(T), uq, np.concatenate(ut), iq, np.concatenate(it), att)


def biseau(ep, larg, p=0.9):
    """Profil simple : biseau de `larg` centimètres, puis un plat de `ep` centimètres d'épaisseur."""
    return lambda d, x, z: ep / 2 * np.clip(d / larg, 0, 1) ** p


def battu(graine=0, taille=1.3, force=0.02, grain=0.006):
    """Coups de marteau et peau de forge."""
    from .bruits import cellules

    def f(x, z, d, cote):
        p = np.stack([x, 0 * x + 7.3 * cote, z], -1)
        d1, _, _ = cellules(p, taille, graine)
        return -force * (1 - np.clip(d1 / (0.62 * taille), 0, 1) ** 2) + grain * fbm(p, 0.35, 4, graine + 1) - force * 0.9 * lisse(cretes(p, 1.9, 3, graine + 2), 0.72, 0.95)
    return f
