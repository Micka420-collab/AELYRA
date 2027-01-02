"""Qui, ou quoi, a fait ça ici ? Les traces que l'usage laisse sur un objet, et rien d'autre.

Une main polit et fonce, une corde creuse et lustre, un axe crache sa graisse, la mer laisse son sel du côté du vent, un
clou noircit le chêne autour de lui et coule quand il pleut, une lame entaille la table où l'on coupe. Chaque trace va
dans les masques des sommets ou dans la forme : aucune texture de plus. Un objet n'en porte qu'une seule forte.

Ces fonctions prennent un maillage et en rendent un autre, avec juste assez de points pour porter la trace.
"""
from __future__ import annotations

import math
from dataclasses import replace

import numpy as np
from scipy.spatial import cKDTree

from .formes import AO, BORD, DEPOT, Maille, joint, unit
from .usure import BOIS, FER, PEINT, classes, cotes, coupe, noms_zones, zones

MAIN, GRAISSE, SUIE, SELS = -0.36, -0.95, -0.75, 0.80       # valeurs usuelles du masque DEPOT


def pres(m: Maille, bas, haut, f) -> Maille:
    """Applique `f` aux seules pièces qui touchent la boîte : sur un treuil de deux cent mille triangles, le reste n'est pas relu."""
    t = m.v[m.t]
    k = ((t.max(1) > bas) & (t.min(1) < haut)).all(1)
    k = np.isin(m.p, np.unique(m.p[k]))
    return m if not k.any() else f(m) if k.all() else joint([m.garde(~k), f(m.garde(k))], distinctes=False)


def affine(m: Maille, f, pas, seuil=0.06, tours=6, garde=None) -> Maille:
    """Ajoute des points là où `f(points, normales)` varie : une arête se coupe si ses deux bouts et ce qui est entre eux ne sont pas d'accord."""
    for _ in range(tours):
        i, j = cotes(m)
        d = np.linalg.norm(m.v[i] - m.v[j], axis=1)
        k = np.flatnonzero(d > pas)
        if garde is not None:
            q = garde(m)
            k = k[q[i[k]] & q[j[k]]]
        if not len(k):
            break
        c = np.zeros(len(k), bool)
        for nb, grand in ((7, 0.0), (19, 5.0), (49, 15.0)):                                              # une arête longue peut enjamber une trace étroite : on la regarde de plus près
            s = np.flatnonzero((d[k] >= grand * pas) & (d[k] < {7: 5.0, 19: 15.0, 49: 1e9}[nb] * pas))
            if not len(s):
                continue
            x = np.linspace(0, 1, nb)[:, None, None]
            p, n = m.v[i[k[s]]] * (1 - x) + m.v[j[k[s]]] * x, unit(m.n[i[k[s]]] + m.n[j[k[s]]])
            y = f(p.reshape(-1, 3), np.tile(n, (nb, 1))).reshape(nb, -1)
            c[s] = np.abs(y - (y[:1] * (1 - x[..., 0]) + y[-1:] * x[..., 0])).max(0) > seuil
        if not c.any():
            break
        m = coupe(m, i[k][c], j[k][c])
    return m


def depose(m: Maille, f, pas=0.02, seuil=0.08, tours=5, garde=None) -> Maille:
    """Étale un dépôt : `f(points, normales)` va de −1 (graisse) à 1 (sel). Le plus fort des deux, ancien et nouveau, l'emporte."""
    m = affine(m, f, pas, seuil, tours, garde)
    x = f(m.v, m.n)
    if garde is not None:
        x = np.where(garde(m), x, 0.0)
    c = m.c.copy()
    c[:, DEPOT] = np.where(np.abs(x) > np.abs(c[:, DEPOT]), x, c[:, DEPOT])
    return replace(m, c=c)


def empreint(m: Maille, canal, f, pas=0.02, seuil=0.08, tours=5, garde=None) -> Maille:
    """Peint un masque là où `f(points, normales)` le dit, en ajoutant des points où il varie ; ce qui était plus fort reste."""
    m = affine(m, f, pas, seuil, tours, garde)
    c = m.c.copy()
    c[:, canal] = np.maximum(c[:, canal], f(m.v, m.n))
    return replace(m, c=c)


def taches(p, graine, tailles=(0.16, 0.05, 0.016), poids=(0.5, 0.32, 0.18)):
    """Bruit doux dans l'espace de l'objet, environ de −1 à 1 : aucune trace n'a un bord régulier."""
    r = np.random.default_rng(graine)
    s = np.zeros(len(p))
    for t, w in zip(tailles, poids):
        for _ in range(4):
            s += 0.62 * w * np.sin(p @ (unit(r.normal(0, 1, 3)) * 2 * math.pi / t) + r.uniform(0, 6.28))
    return s


def mains(m: Maille, points, rayon=0.07, force=1.0, graine=0, pas=0.018) -> Maille:
    """Là où l'on prend l'objet : le bois fonce un peu, se ferme et brille. `points` : un point, ou les points d'un axe."""
    q = np.atleast_2d(np.asarray(points, float))
    if len(q) > 1:
        q = np.concatenate([a + (b - a) * np.linspace(0, 1, 12)[:, None] for a, b in zip(q[:-1], q[1:])])
    a = cKDTree(q)
    f = lambda p, n: MAIN * force * np.clip(1.5 - a.query(p)[0] / rayon + 0.35 * taches(p, graine), 0, 1) ** 1.3
    return pres(m, q.min(0) - 1.9 * rayon, q.max(0) + 1.9 * rayon, lambda x: depose(x, f, pas))


def semelles(m: Maille, graine=0, force=1.0, pas=0.055) -> Maille:
    """Sol où l'on marche : la crasse fonce le bois par longues plages, dans le sens du fil ; les semelles le ferment un peu. À
    `force` nulle, personne n'y passe : le soleil et les embruns l'ont éclairci."""
    b = lambda p: taches(p * [0.20, 1, 1], graine, (0.50, 0.17, 0.05))
    m = affine(m, lambda p, n: np.clip(n[:, 2], 0, 1) * (0.5 + 0.5 * b(p)), pas, 0.10)
    c, ciel, q = m.c.copy(), np.clip(m.n[:, 2], 0, 1), b(m.v)
    c[:, AO] *= 1 - 0.42 * force * ciel * np.clip(0.70 + 0.55 * q, 0, 1)
    c[:, DEPOT] += ciel * np.where(force > 0, -0.11 * force * np.clip(0.6 + 0.8 * q, 0, 1), 0.24 * np.clip(0.8 + 0.5 * q, 0, 1))
    return replace(m, c=c)


def graisse(m: Maille, o, axe, rayon, demi, graine=0, pas=0.016, coulures=3, chute=0.30) -> Maille:
    """Autour d'un axe qui tourne : noire et luisante contre le frottement, chassée en bavures, qui finit par couler."""
    o, t = np.asarray(o, float), unit(np.asarray(axe, float))
    r_ = np.random.default_rng(graine)
    l = unit(np.cross(t, [0, 0, 1.0]))                                                                    # de côté, à l'horizontale
    C = [(r_.uniform(-0.85, 0.85) * rayon, r_.uniform(0.35, 1.0) * chute, r_.uniform(0.006, 0.014), r_.uniform(0, 6.28)) for _ in range(coulures)]
    def f(p, n):
        d = p - o
        x = d @ t
        r = np.linalg.norm(d - x[:, None] * t, axis=1)
        bas = np.clip(-d[:, 2] / max(rayon, 1e-6), 0, 1.6)                                               # le poids l'emmène vers le bas
        y = np.clip(1.25 - np.abs(x) / demi - np.clip(r - rayon, 0, None) / (0.35 * rayon * (1 + 1.1 * bas)) + 0.45 * taches(p, graine, (0.07, 0.025, 0.009)), 0, 1)
        q, b = d @ l, -d[:, 2] - 0.55 * rayon
        for c, h, w, ph in C:                                                                            # coulures : elles serpentent, s'affinent et finissent en goutte
            s = b / h
            e = np.abs(q - c - 0.006 * np.sin(38 * b + ph)) / (w * np.clip(1.15 - 0.55 * s + 0.5 * np.exp(-((s - 0.95) / 0.06) ** 2), 0.2, 2))
            y = np.maximum(y, np.clip(1.5 - e, 0, 1) * np.clip(b / 0.02, 0, 1) * np.clip((1 - s) / 0.04, 0, 1) * (0.62 + 0.38 * np.clip(1 - s, 0, 1)) * (np.abs(x) < 1.25 * demi))
        return GRAISSE * y
    e = np.abs(t) * 1.3 * demi + (1 - np.abs(t)) * 1.9 * rayon
    return pres(m, o - e - [0, 0, chute], o + e, lambda x: depose(x, f, pas))


def sel(m: Maille, vers, haut=(0.0, 0.5), force=1.0, graine=0, pas=0.03, laisse=None) -> Maille:
    """Embruns séchés : un voile du côté de la mer (`vers`), entre deux hauteurs, plus épais sur ce qui regarde le ciel. `laisse` :
    la hauteur où l'eau du pont s'est arrêtée en séchant ; le sel y dessine une ligne."""
    w = unit(np.asarray(vers, float))
    def f(p, n):
        p_ = p * [1, 1, 0.34]                                                                            # il coule avant de sécher : les taches s'allongent vers le bas
        z = np.clip((p[:, 2] - haut[0]) / 0.04 + 0.5, 0, 1) * np.clip((haut[1] - p[:, 2]) / (0.35 * (haut[1] - haut[0])), 0, 1)
        y = np.clip(-0.10 + 0.70 * np.clip(n @ w, 0, 1) + 0.30 * np.clip(n[:, 2], 0, 1) + 0.50 * taches(p_, graine, (0.22, 0.07, 0.022)), 0, 1) * z
        if laisse is not None:
            d = p[:, 2] - laisse * (1 + 0.22 * taches(p * [1, 1, 0], graine + 1, (0.5, 0.16, 0.05)))
            y = np.maximum(y, (0.85 * np.exp(-(d / 0.0065) ** 2) + 0.35 * np.exp(-((d + 0.016) / 0.016) ** 2)) * np.clip(0.55 + 0.7 * taches(p, graine + 2, (0.30, 0.09, 0.03)), 0, 1))
        return SELS * force * y
    return depose(m, f, pas if laisse is None else min(pas, 0.012), 0.10)


def gorge(m: Maille, f, pas=0.008, seuil=0.0006) -> Maille:
    """Creuse : `f(points, normales)` donne une profondeur en mètres, le long de la normale. Les normales suivent la nouvelle forme."""
    m = affine(m, f, pas, seuil, 6)
    h = f(m.v, m.n)
    e = 0.0012
    a = np.where(np.abs(m.n[:, 2:]) < 0.9, [[0.0, 0, 1]], [[1.0, 0, 0]])
    x = unit(np.cross(a, m.n))
    y = np.cross(m.n, x)
    gx, gy = ((f(m.v + e * t, m.n) - f(m.v - e * t, m.n)) / (2 * e) for t in (x, y))
    n = unit(m.n + gx[:, None] * x + gy[:, None] * y)
    return replace(m, v=m.v - h[:, None] * m.n, n=np.where(h[:, None] + np.abs(gx)[:, None] + np.abs(gy)[:, None] > 1e-6, n, m.n))


def trace(m: Maille, lignes, normale, demi=0.0042, efface=0.45, graine=0, craie=False, pas=0.0035) -> Maille:
    """Une marque sur une face, à demi effacée par les frottements : brûlée au fer, ou tracée à la craie. `lignes` : des suites de points."""
    q = np.concatenate([np.concatenate([a + (b - a) * np.linspace(0, 1, max(2, int(np.linalg.norm(b - a) / 0.0015)))[:, None] for a, b in zip(l[:-1], l[1:])]) for l in (np.asarray(l, float) for l in lignes)])
    N, arbre = unit(np.asarray(normale, float)), cKDTree(q)
    def f(p, n):
        reste = np.clip(1.20 - efface * (1.0 + 1.7 * taches(p, graine + 1, (0.14, 0.05, 0.018))), 0, 1)
        return np.clip(1.5 - arbre.query(p)[0] / demi + 0.45 * taches(p, graine, (0.030, 0.010, 0.005)), 0, 1) * reste * np.clip(4 * (n @ N) - 2, 0, 1)
    def travail(x):
        x = affine(x, f, pas, 0.12, 8)
        o, c = f(x.v, x.n), x.c.copy()
        if craie:
            c[:, DEPOT] = np.maximum(c[:, DEPOT], 0.85 * o)
        else:
            c[:, AO] *= 1 - 0.93 * o
        return replace(x, c=c)
    return pres(m, q.min(0) - 2 * demi, q.max(0) + 2 * demi, travail)


def arrondi(m: Maille, a, b, n1, n2, rayon=0.012, graine=0, pas=0.006) -> Maille:
    """Use l'arête a-b, entre deux faces de normales n1 et n2 : manches, cordes ou semelles l'ont arrondie, surtout au milieu."""
    a, b, n1, n2 = (np.asarray(x, float) for x in (a, b, n1, n2))
    L = np.linalg.norm(b - a)
    t = (b - a) / L
    def mesure(p):
        s = (p - a) @ t / L
        r = rayon * np.clip(np.sin(math.pi * np.clip(s, 0, 1)), 0, 1) ** 0.7 * (0.80 + 0.35 * taches(p, graine, (0.30, 0.10, 0.04)))
        x, y = r - (a - p) @ n1, r - (a - p) @ n2                                                       # de combien on dépasse le centre de l'arrondi
        l = np.hypot(x, y)
        dans = (x > 0) & (y > 0) & (r > 1e-4) & (x < r + 0.004) & (y < r + 0.004)
        return r, x, y, l, dans
    def trop(p, n=None):
        r, _, _, l, dans = mesure(p)
        return np.where(dans, np.clip(l - r, 0, None), 0.0)
    m = affine(m, trop, pas, 0.00025, 7)
    r, x, y, l, dans = mesure(m.v)
    k = dans & (l > r - 1e-5)
    d = x[:, None] * n1 + y[:, None] * n2
    v = np.where(k[:, None], m.v - d * (1 - r / np.maximum(l, 1e-9))[:, None], m.v)
    n = np.where((k & (m.n @ t < 0.5) & (m.n @ t > -0.5))[:, None], unit(d + 1e-12), m.n)
    c = m.c.copy()
    c[k, BORD] = np.maximum(c[k, BORD], 0.9)                                                              # usé, pas écaillé : le bois y est fermé et poli
    return replace(m, v=v, n=n, c=c)


def entailles(m: Maille, traits, normale=(0, 0, 1.0), pas=0.0030, jeu=0.010) -> Maille:
    """Coups de couteau dans une face : (a, b, demi-largeur, profondeur) chacun. Le fond a déjà noirci. `jeu` : de combien la
    face peut s'écarter du plan des traits, une table n'étant jamais plate."""
    N = unit(np.asarray(normale, float))
    A_, B_ = (np.array([t[k] for t in traits], float) for k in (0, 1))
    w, p = (np.array([t[k] for t in traits], float) for k in (2, 3))
    plat = lambda x: x - (x @ N)[..., None] * N
    haut = float((A_ @ N).mean())
    a, ab = plat(A_), plat(B_ - A_)
    l2 = np.maximum(np.einsum("ij,ij->i", ab, ab), 1e-12)
    arbre = cKDTree(np.concatenate([o + d * np.linspace(0, 1, max(2, int(np.linalg.norm(d) / 0.006)))[:, None] for o, d in zip(a, ab)]))
    loin = lambda x, n=None: np.clip(1 - arbre.query(plat(x), distance_upper_bound=0.05)[0] / 0.012, 0, 1) * (np.abs(x @ N - haut) < jeu)
    def creux(x, n=None):
        h = np.zeros(len(x))
        touches = np.flatnonzero(loin(x) > 0)
        for k in np.array_split(touches, max(1, len(touches) // 20000)):
            q = plat(x[k])[:, None] - a[None]
            u = np.clip(np.einsum("nkj,kj->nk", q, ab) / l2, 0, 1)
            d = np.linalg.norm(q - u[..., None] * ab[None], axis=-1)
            fuse = np.clip(4.0 * np.minimum(u, 1 - u) + 0.15, 0, 1)                                      # une lame entre et sort en mourant
            h[k] = (p * fuse * np.clip(1 - d / (w * (0.35 + 0.65 * fuse)), 0, 1)).max(1)
        return h
    def travail(m):
        m = affine(m, loin, 0.010, 0.10, 8)                                                              # d'abord trouver les traits, larges d'un millimètre, puis les suivre
        m = affine(m, creux, pas, 0.00016, 8)
        h = creux(m.v) * np.clip(4 * (m.n @ N) - 2, 0, 1)
        c = m.c.copy()
        c[:, AO] *= 1 - 0.85 * np.clip(h / p.max() * 1.8, 0, 1)
        return replace(m, v=m.v - h[:, None] * m.n, c=c)
    return pres(m, np.minimum(A_, B_).min(0) - 0.01, np.maximum(A_, B_).max(0) + 0.01, travail)


def clous(m: Maille, graine=0, force=1.0) -> Maille:
    """Autour de chaque tête de fer, le tanin du chêne a noirci dans le sens du fil ; sous elle, la pluie a tiré une coulure. Sur une
    plaque de fer, c'est le joint du rivet qui retient l'eau : la rouille part de là."""
    return _autour_des_tetes(_autour_des_tetes(m, graine, force, False), graine + 1, force, True)


def _autour_des_tetes(m: Maille, graine, force, fers) -> Maille:
    z = zones(m)
    noms = noms_zones()
    tete = np.array([p == "Metal" and n.startswith("tete_") for p, n in noms])[z]
    if not tete.any():
        return m
    k = classes(m, z)
    support = lambda x, zx, kx: (kx == FER) & ~np.array([n.startswith("tete_") for _, n in noms])[zx] if fers else np.isin(kx, (BOIS, PEINT))
    bois = support(m, z, k)
    if not bois.any():
        return m
    # une tête : les triangles d'une même pièce
    g = np.cross(m.v[m.t[tete, 1]] - m.v[m.t[tete, 0]], m.v[m.t[tete, 2]] - m.v[m.t[tete, 0]])
    _, q = np.unique(m.p[tete], return_inverse=True)
    nb = np.bincount(q)
    milieu = np.stack([np.bincount(q, m.v[m.t[tete]].mean(1)[:, j]) / nb for j in range(3)], 1)
    normale = unit(np.stack([np.bincount(q, g[:, j]) for j in range(3)], 1))
    etendue = np.zeros(len(nb))
    np.maximum.at(etendue, q, np.linalg.norm(m.v[m.t[tete]] - milieu[q][:, None], axis=2).max(1))
    fer = np.zeros(len(nb), bool)
    fer[q] = np.array([n.startswith(("tete_f", "tete_r")) for _, n in noms])[z[tete]]
    # le fil du bois sous la tête : la direction où l'abscisse de la texture avance
    t = m.t[bois]
    a, b, c = m.v[t].transpose(1, 0, 2)
    ua, ub, uc = m.uv[t].transpose(1, 0, 2)
    nt = np.cross(b - a, c - a)
    d1, d2 = ub - ua, uc - ua
    det = d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]
    fil = unit((d2[:, 1:] * (b - a) - d1[:, 1:] * (c - a)) * np.sign(np.where(det == 0, 1, det))[:, None])
    nt = unit(nt)
    plan = np.einsum("kj,tj->kt", normale, nt) > 0.85
    ecart = np.abs(np.einsum("tj,tj->t", a, nt)[None] - milieu @ nt.T)
    r = np.random.default_rng(graine)
    O, U, V, N, RX, RY, F, L = ([] for _ in range(8))
    for i in range(len(nb)):
        if not 0.002 < etendue[i] < 0.03:
            continue
        bons = np.flatnonzero(plan[i] & (ecart[i] < 0.02))
        if not len(bons):
            continue
        s = bons[np.argmin(np.linalg.norm((a + b + c)[bons] / 3 - milieu[i], axis=1))]
        n = nt[s]
        u = unit(fil[s] - (fil[s] @ n) * n)
        R = etendue[i]
        O.append(milieu[i]); N.append(n); U.append(u); V.append(np.cross(n, u))
        if fers:                                                                                          # en rond, et pas chez tous
            RX.append(R * r.uniform(1.3, 2.3)); RY.append(R * r.uniform(1.3, 2.3)); F.append(r.uniform(0.45, 1.0) * (r.random() < 0.8))
            L.append(r.uniform(3.0, 8.0) * R if abs(n[2]) < 0.6 and r.random() < 0.6 else 0.0)
            continue
        RX.append(min(0.060, R * r.uniform(2.6, 6.5))); RY.append(R * r.uniform(1.35, 2.1)); F.append(r.uniform(0.72, 1.0) * (1.0 if fer[i] else 0.50))
        L.append(r.uniform(3.0, 9.0) * R if abs(n[2]) < 0.6 and r.random() < 0.7 else 0.0)
    if not O:
        return m
    O, U, V, N, RX, RY, F, L = map(np.array, (O, U, V, N, RX, RY, F, L))
    bas = unit(np.array([0, 0, -1.0]) - (-N[:, 2:]) * N * 1.0)
    cote = np.cross(N, bas)
    arbre = cKDTree(O)
    porte = float(max(2.2 * RX.max(), 1.3 * L.max()))
    def ombre(p, n):
        """Noirceur laissée en chaque point par les clous voisins."""
        s = np.zeros(len(p))
        for rang in range(min(3, len(O))):
            d, i = arbre.query(p, rang + 1, distance_upper_bound=porte)
            d, i = (np.atleast_2d(np.asarray(x).T).T[:, -1] for x in (d, i))
            ok = np.flatnonzero(np.isfinite(d))
            j = i[ok]
            e = p[ok] - O[j]
            x, y, h = (np.einsum("ij,ij->i", e, w[j]) for w in (U, V, N))
            a_ = F[j] * np.minimum(1.35 * np.exp(-1.25 * ((x / RX[j]) ** 2 + (y / RY[j]) ** 2)), 1.0)
            g_, l_ = np.einsum("ij,ij->i", e, bas[j]), np.einsum("ij,ij->i", e, cote[j])
            w = np.maximum(L[j], 1e-6)
            coule = np.where(L[j] > 0, 0.75 * F[j] * np.clip(1 - g_ / w, 0, 1) * np.clip(g_ / 0.004 + 1, 0, 1) * np.exp(-(l_ / (0.55 * RY[j])) ** 2), 0.0)
            vu = np.clip(1.4 - np.abs(h) / 0.012, 0, 1) * np.clip(4 * (np.einsum("ij,ij->i", n[ok], N[j]) - 0.6), 0, 1)
            s[ok] = np.maximum(s[ok], np.maximum(a_, coule) * vu)
        return s
    def garde(x):
        w = np.zeros(len(x.v), bool)
        zx = zones(x)
        w[x.t[support(x, zx, classes(x, zx))]] = True
        return w
    m = affine(m, ombre, 0.0060 if fers else 0.0085, 0.10, 6, garde)
    o = np.where(garde(m), ombre(m.v, m.n), 0.0) * force
    c = m.c.copy()
    if fers:
        c[:, DEPOT] = np.where(c[:, DEPOT] < 0, c[:, DEPOT] * (1 - np.clip(1.5 * o, 0, 1)) + 0.95 * o, np.maximum(c[:, DEPOT], 0.95 * o))          # là où il y a de la graisse, le fer ne rouille qu'à peine
        return replace(m, c=c)
    c[:, AO] *= 1 - 0.97 * o                                                 # jamais TEINTE : elle dit de quelle pièce il s'agit, et l'eau s'y fie
    return replace(m, c=c)
