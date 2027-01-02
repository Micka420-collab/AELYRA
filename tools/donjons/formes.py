"""Formes : des morceaux de maillage avec normales, UV en mètres et couleurs de sommet, empilés dans une `Maille`.

Repère d'atelier : mètres, X à droite, Z en haut, main droite comme Blender. Un module de mur regarde vers -Y :
l'intérieur de la pièce est du côté des Y négatifs.

Couleur de sommet, lue par la matière maîtresse :
    R ton du bloc (0,5 neutre) · V creux où la crasse et la patine s'installent · B arête usée · A lueur de sève.

Le paramètre `d` est le niveau de détail : 0 de près, 3 de loin. Chaque forme sait s'écrire à chaque niveau.
"""
from __future__ import annotations

import numpy as np

from .bruits import lisse, volume
from .matieres import TUILE_M
from .sculpture import TAILLES, face

EMISSIFS = ("Seve", "Braise", "Eau")                       # matières sans texture : lumière ou eau, écrites par la matière maîtresse
FIGEES = ("Ecaille", "Ecrits", "Craie", "Chanvre", "Passementerie", "Broderie")    # dessinées pour une pièce ou rangées en bandes : leurs UV ne suivent pas l'échelle


class Maille:
    def __init__(self):
        self.lots = []

    def sommets(self, matiere=None):
        """Tous les points, ou ceux d'une seule matière."""
        p = [l[0] for l in self.lots if matiere in (None, l[5])]
        return np.concatenate(p) if p else np.zeros((0, 3))

    # ---- construction ----
    def ajoute(self, p, t, uv, matiere, n=None, c=None):
        p, t = np.asarray(p, float).reshape(-1, 3), np.asarray(t, int).reshape(-1, 3)
        if len(t) == 0:
            return self
        n = normales(p, t) if n is None else np.asarray(n, float).reshape(-1, 3)
        k = np.empty((len(p), 4))
        k[:] = (0.5, 0.0, 0.0, 0.0)
        if c is not None:
            c = np.asarray(c, float)
            k[:, :c.shape[-1]] = c
        self.lots.append((p, n, np.asarray(uv, float).reshape(-1, 2), np.clip(k, 0, 1), t, matiere))
        return self

    def joint(self, autre, m=None):
        """Ajoute une autre maille, déplacée par la matrice 4 x 4 `m`."""
        for p, n, uv, c, t, mat in (autre.lots if m is None else autre.deplacee(m).lots):
            self.lots.append((p, n, uv, c, t, mat))
        return self

    def deplacee(self, m):
        m = np.asarray(m, float)
        a, b = m[:3, :3], m[:3, 3]
        inv = np.linalg.inv(a).T
        det = np.linalg.det(a)
        retourne, e = det < 0, abs(det) ** (1 / 3)
        r = Maille()
        for p, n, uv, c, t, mat in self.lots:
            q = n @ inv.T
            if abs(e - 1) > 0.02 and mat.split("_")[0] not in FIGEES:     # une pièce agrandie garde le grain de sa matière
                uv = uv * e
            r.lots.append((p @ a.T + b, q / np.linalg.norm(q, axis=1, keepdims=True).clip(1e-12), uv, c, t[:, ::-1] if retourne else t, mat))
        return r

    def deforme(self, f):
        """Déplace chaque sommet par f(p) et recalcule les normales là où la forme a bougé."""
        lots = []
        for p, n, uv, c, t, mat in self.lots:
            q = np.asarray(f(p), float)
            avant, apres = normales(p, t), normales(q, t)
            m = n + (apres - avant)                         # garde les normales voulues, suit la déformation
            lots.append((q, m / np.linalg.norm(m, axis=1, keepdims=True).clip(1e-9), uv, c, t, mat))
        self.lots = lots
        return self

    # ---- lecture ----
    def tableaux(self):
        """Un seul jeu de tableaux ; les matières sont rangées par ordre alphabétique."""
        noms = sorted({l[5] for l in self.lots})
        p, n, uv, c, t, m, base = [], [], [], [], [], [], 0
        for lp, ln, lu, lc, lt, mat in sorted(self.lots, key=lambda l: noms.index(l[5])):
            p.append(lp); n.append(ln); uv.append(lu); c.append(lc); t.append(lt + base)
            m.append(np.full(len(lt), noms.index(mat)))
            base += len(lp)
        if not p:
            return dict(p=np.zeros((0, 3)), n=np.zeros((0, 3)), uv=np.zeros((0, 2)), c=np.zeros((0, 4)), t=np.zeros((0, 3), int), m=np.zeros(0, int), matieres=[])
        return dict(p=np.concatenate(p), n=np.concatenate(n), uv=np.concatenate(uv), c=np.concatenate(c), t=np.concatenate(t), m=np.concatenate(m), matieres=noms)

    @property
    def triangles(self):
        return sum(len(l[4]) for l in self.lots)

    def bornes(self):
        p = np.concatenate([l[0] for l in self.lots])
        return p.min(0), p.max(0)


# ---- repères ------------------------------------------------------------------------------------------------------
def pose(x=0.0, y=0.0, z=0.0, lacet=0.0, tangage=0.0, roulis=0.0, e=(1, 1, 1)):
    """Matrice de placement. Angles en degrés : lacet autour de Z, tangage autour de X, roulis autour de Y."""
    a, b, g = np.radians([lacet, tangage, roulis])
    rz = np.array([[np.cos(a), -np.sin(a), 0], [np.sin(a), np.cos(a), 0], [0, 0, 1]])
    rx = np.array([[1, 0, 0], [0, np.cos(b), -np.sin(b)], [0, np.sin(b), np.cos(b)]])
    ry = np.array([[np.cos(g), 0, np.sin(g)], [0, 1, 0], [-np.sin(g), 0, np.cos(g)]])
    m = np.eye(4)
    m[:3, :3] = rz @ rx @ ry @ np.diag(np.broadcast_to(e, 3).astype(float))
    m[:3, 3] = x, y, z
    return m


def normales(p, t):
    """Normales lisses, pesées par l'angle de chaque triangle."""
    a, b, c = p[t[:, 0]], p[t[:, 1]], p[t[:, 2]]
    f = np.cross(b - a, c - a)
    f /= np.linalg.norm(f, axis=1, keepdims=True).clip(1e-12)
    n = np.zeros_like(p)
    for k, (o, u, v) in enumerate(((a, b, c), (b, c, a), (c, a, b))):
        e1, e2 = u - o, v - o
        w = np.arccos(np.clip((e1 * e2).sum(1) / (np.linalg.norm(e1, axis=1) * np.linalg.norm(e2, axis=1)).clip(1e-12), -1, 1))
        np.add.at(n, t[:, k], f * w[:, None])
    return n / np.linalg.norm(n, axis=1, keepdims=True).clip(1e-12)


def alea(*cle):
    """Générateur reproductible, propre à chaque morceau."""
    return np.random.default_rng([abs(int(k)) if not isinstance(k, str) else sum(ord(x) * 31 ** (i % 5) for i, x in enumerate(k)) for k in cle])


def plan(o=(0, 0, 0), u=(1, 0, 0), v=(0, 0, 1), w=(0, -1, 0)):
    """Carte d'un plan : (a, b, h) donne o + a u + b v + h w. Par défaut, un mur vu depuis la pièce."""
    o, u, v, w = (np.asarray(x, float) for x in (o, u, v, w))
    return lambda q: o + q[:, :1] * u + q[:, 1:2] * v + q[:, 2:3] * w


SOL = plan(u=(1, 0, 0), v=(0, 1, 0), w=(0, 0, 1))


# ---- pavages : des polygones convexes, dans le sens direct ------------------------------------------------------------
def coupe_convexe(poly, a, b, c):
    """Garde la part de poly où a x + b y <= c."""
    s, r = poly @ np.array([a, b]) - c, []
    for i in range(len(poly)):
        j = (i + 1) % len(poly)
        if s[i] <= 0:
            r.append(poly[i])
        if s[i] * s[j] < 0:
            r.append(poly[i] + (poly[j] - poly[i]) * s[i] / (s[i] - s[j]))
    return np.array(r)


def au_dessus(polys, bord):
    """Coupe des plaques par la corde d'une courbe : on garde le dessus. La lentille qui reste sous la courbe, quelques centimètres, se replie ensuite sans se retourner."""
    for p in polys:
        x0, x1 = p[:, 0].min(), p[:, 0].max()
        z0, z1 = np.asarray(bord(np.array([x0, x1])), float)
        k = (z1 - z0) / (x1 - x0)
        q = coupe_convexe(p, k, -1.0, k * x0 - z0)
        if len(q) >= 3:
            q = sans_petits_cotes(q, 0.06)
            if np.ptp(q[:, 0]) > 0.12 and np.ptp(q[:, 1]) > 0.12:
                yield q


def pavage(l, h, nombre, graine=0, relax=2, etire=1.0):
    """Cellules de Voronoï dans le rectangle [-l/2, l/2] x [0, h], bornées exactement aux bords."""
    from scipy.spatial import Voronoi
    r = alea(graine, nombre, 5)
    q = r.uniform(0, 1, (nombre, 2)) * (l, h * etire)
    for _ in range(relax + 1):
        miroir = np.concatenate([q, q * (-1, 1), q * (1, -1), (2 * l, 0) + q * (-1, 1), (0, 2 * h * etire) + q * (1, -1)])
        v = Voronoi(miroir)
        polys = [v.vertices[v.regions[v.point_region[i]]] for i in range(nombre)]
        q = np.array([centre(p) for p in polys])
    sortie = []
    for p in polys:
        p = p.clip((0, 0), (l, h * etire)) / (1, etire) - (l / 2, 0)
        c = p.mean(0)
        p = p[np.argsort(np.arctan2(*(p - c).T[::-1]))]
        garde = np.linalg.norm(p - np.roll(p, 1, 0), axis=1) > 0.02
        sortie.append(p[garde] if garde.sum() >= 3 else p)
    return sortie


def centre(p):
    x, y = p.T
    x1, y1 = np.roll(x, -1), np.roll(y, -1)
    k = x * y1 - x1 * y
    a = k.sum()
    return np.array([((x + x1) * k).sum(), ((y + y1) * k).sum()]) / (3 * a) if abs(a) > 1e-9 else p.mean(0)


def rectangle(x0, y0, x1, y1):
    return np.array([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], float)


def appareil(l, h, graine=0, assises=(0.30, 0.44), longueurs=(0.45, 1.15), z0=0.0):
    """Pierres en lits réguliers, comme les posent des maçons : hauteurs et longueurs varient, les joints montants se croisent."""
    r, z, pierres, avant = alea(graine, 7), z0, [], []
    while z < z0 + h - 1e-6:
        e = r.uniform(*assises)
        if z0 + h - z - e < assises[0] * 0.7:
            e = z0 + h - z
        for _ in range(12):
            coupes, x = [], -l / 2
            while True:
                x += r.uniform(*longueurs)
                if x > l / 2 - longueurs[0] * 0.6:
                    break
                coupes.append(x)
            if all(min((abs(c - a) for a in avant), default=1) > 0.09 for c in coupes):
                break
        x = [-l / 2, *coupes, l / 2]
        for a, b in zip(x, x[1:]):
            if e > assises[0] * 1.35 and r.uniform() < 0.16:            # deux pierres minces au lieu d'une grande
                t = z + e * r.uniform(0.38, 0.62)
                pierres += [rectangle(a, z, b, t), rectangle(a, t, b, z + e)]
            else:
                pierres.append(rectangle(a, z, b, z + e))
        avant, z = coupes, z + e
    return pierres


def opus(x0, y0, x1, y1, graine=0, mini=0.55, maxi=1.35):
    """Dallage irrégulier : le rectangle est coupé en deux, encore et encore, jamais au milieu."""
    r, pile, sortie = alea(graine, 9), [(x0, y0, x1, y1)], []
    while pile:
        a, b, c, d = pile.pop()
        w, h = c - a, d - b
        if max(w, h) < maxi and (max(w, h) < mini * 1.7 or r.uniform() < 0.45) or max(w, h) < mini * 1.9:
            sortie.append(rectangle(a, b, c, d))
            continue
        t = r.uniform(0.34, 0.66)
        if w > h * r.uniform(0.8, 1.25):
            pile += [(a, b, a + w * t, d), (a + w * t, b, c, d)]
        else:
            pile += [(a, b, c, b + h * t), (a, b + h * t, c, d)]
    return sortie


def retrait(poly, k):
    """Rentre chaque côté du polygone convexe de k (un nombre, ou un par sommet)."""
    p = np.asarray(poly, float)
    a, b = np.roll(p, 1, 0), np.roll(p, -1, 0)
    u, v = p - a, b - p
    u /= np.linalg.norm(u, axis=1, keepdims=True).clip(1e-9)
    v /= np.linalg.norm(v, axis=1, keepdims=True).clip(1e-9)
    nu, nv = np.stack([-u[:, 1], u[:, 0]], 1), np.stack([-v[:, 1], v[:, 0]], 1)
    s = (nu + nv)
    s /= (1 + (nu * nv).sum(1, keepdims=True)).clip(0.35)
    return p + s * np.broadcast_to(np.asarray(k, float), (len(p),))[:, None]


def sans_petits_cotes(p, mini):
    """Ôte les sommets trop proches du précédent : un côté plus court que le joint se retourne quand on rentre le contour."""
    p = np.asarray(p, float)
    while len(p) > 3:
        l = np.linalg.norm(p - np.roll(p, 1, 0), axis=1)
        if l.min() >= mini:
            break
        i = int(l.argmin())
        p = np.delete(p, i, 0)
    return p


def decoupe(q, n):
    """Triangles d'une face vue le long de n, dans le sens de son contour. L'éventail suffit à une pierre convexe ; un bord en arc qui rentre demande les oreilles,
    sinon des éclats retournés couvrent la pierre voisine et dessinent des croissants noirs."""
    q, n = np.asarray(q, float), np.asarray(n, float).reshape(-1, 3).mean(0)
    k = len(q)
    a = np.cross(q[1:-1] - q[0], q[2:] - q[0]) @ n
    s = 1.0 if a.sum() >= 0 else -1.0
    if (a * s > -1e-10).all():
        return [(0, i, i + 1) for i in range(1, k - 1)]
    e = np.cross(n, np.eye(3)[np.abs(n).argmin()])
    f = np.cross(n, e)
    x, y = q @ e * s, q @ f / np.linalg.norm(n)
    aire = lambda i, j, l: (x[j] - x[i]) * (y[l] - y[i]) - (x[l] - x[i]) * (y[j] - y[i])
    reste, t = list(range(k)), []
    while len(reste) > 3:
        choix = (-1.0, 0)
        for u in range(len(reste)):
            i, j, l = reste[u - 1], reste[u], reste[(u + 1) % len(reste)]
            s2 = aire(i, j, l)
            if s2 <= 1e-12 or any(aire(i, j, o) > -1e-12 and aire(j, l, o) > -1e-12 and aire(l, i, o) > -1e-12 for o in reste if o not in (i, j, l)):
                continue
            forme = s2 / max((x[a] - x[b]) ** 2 + (y[a] - y[b]) ** 2 for a, b in ((i, j), (j, l), (l, i)))
            choix = max(choix, (forme, u))
        u = choix[1]
        t.append((reste[u - 1], reste[u], reste[(u + 1) % len(reste)]))
        del reste[u]
    return t + [tuple(reste)]


# ---- blocs ------------------------------------------------------------------------------------------------------------
def bloc(m, poly, carte, h, matiere, r, joint=0.011, biseau=0.022, fond=-0.03, d=0, tuile=None, ton=None, tourne=None, haut=None, penche=0.0, creux=0.0):
    """Une pierre taillée : le polygone, rentré du joint, monte de `fond` à `h` avec une arête cassée irrégulière."""
    tuile = tuile or TUILE_M[matiere]
    poly = sans_petits_cotes(poly, 4 * joint)
    p = retrait(poly, joint + (r.uniform(-0.4, 1.5, len(poly)) * joint if d == 0 else 0))
    k = len(p)
    ton = r.uniform(0.25, 0.75) if ton is None else ton
    a = r.uniform(0, 2 * np.pi) if tourne is None else tourne
    dec, rot = r.uniform(0, 1, 2), np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]])
    uv = lambda q, e=0.0: (q @ rot.T) / tuile + dec + e
    pente = r.normal(0, 1, 2) * penche
    hz = lambda q, z: z + (q - p.mean(0)) @ pente
    if d >= 2:
        q, n = carte(np.column_stack([p, hz(p, h)])), _normale_carte(carte, p, h)
        return m.ajoute(q, accorde(q, decoupe(q, n), n), uv(p), matiere, n=n, c=np.tile((ton, 0.10, 0.10, 0), (k, 1)))
    if d == 0 and matiere in TAILLES:
        return _sculptee(m, p, carte, h, matiere, r, fond, ton, uv, pente, creux)
    b = biseau * r.uniform(0.55, 1.7, k)
    casse = r.uniform(size=k) < 0.13                        # un coin sur huit a sauté
    b = np.minimum(np.where(casse, b * 2.8, b), 0.30 * np.linalg.norm(p - np.roll(p, 1, 0), axis=1).min())
    i2 = retrait(p, b)
    h1 = np.maximum(h - biseau * r.uniform(0.6, 1.5, k) - np.where(casse, 0.02, 0), fond + 0.004)
    nh = _normale_carte(carte, i2, h)
    dehors = _dehors(p, carte, h)
    lots_p = [np.column_stack([p, np.maximum(hz(p, h1), fond + 0.004)]), np.column_stack([i2, hz(i2, h)])]
    lots_n = [_unite(dehors * 0.75 + _normale_carte(carte, p, h) * 0.6), nh]
    lots_uv = [uv(p), uv(i2)]
    lots_c = [np.tile((ton, 0.55 + creux, 0.55, 0), (k, 1)), np.tile((ton, creux, 0.30, 0), (k, 1))]
    t, j = [tuple(k + i for i in x) for x in decoupe(carte(lots_p[1]), nh)], np.arange(k)
    s = np.roll(j, -1)
    t += [x for i in range(k) for x in ((j[i], s[i], k + s[i]), (j[i], k + s[i], k + j[i]))]
    if d == 0:                                             # les flancs, dans l'épaisseur du joint
        lots_p.append(np.column_stack([p, np.full(k, fond)]))
        lots_n.append(dehors)
        lots_uv.append(uv(retrait(p, fond - h1)))           # le flanc se déplie vers l'extérieur : le grain ne s'étire pas dans le joint
        lots_c.append(np.tile((ton, 1.0, 0, 0), (k, 1)))
        t += [x for i in range(k) for x in ((2 * k + j[i], 2 * k + s[i], s[i]), (2 * k + j[i], s[i], j[i]))]
    P, n = carte(np.concatenate(lots_p)), np.concatenate(lots_n)
    vers = lambda f: (np.cross(P[f[:, 1]] - P[f[:, 0]], P[f[:, 2]] - P[f[:, 0]]) * n[f].mean(1)).sum()
    f = np.array(t[:k - 2])
    if vers(f) < 0:                                         # carte à l'envers : tout le bloc se retourne
        t = [x[::-1] for x in t]
    f = np.array(t[k - 2:])
    if vers(f) < 0:                                         # contour donné à rebours : ses bords seuls sont à retourner
        t = t[:k - 2] + [x[::-1] for x in t[k - 2:]]
    return m.ajoute(P, t, np.concatenate(lots_uv), matiere, n=n, c=np.concatenate(lots_c))


def _sculptee(m, p, carte, h, matiere, r, fond, ton, uv, pente, creux):
    """La pierre vue de près : sa face sculptée, puis ses flancs jusqu'au fond du joint."""
    q, t, k, clair, sale, arete = face(p, h, fond, r, TAILLES[matiere], pente)
    bas = np.column_stack([q[:k, :2], np.full(k, fond)])
    P = carte(np.concatenate([q, bas]))
    t = oriente(carte, q, t)
    envers = len(t) and np.cross(q[t[0, 1]] - q[t[0, 0]], q[t[0, 2]] - q[t[0, 0]])[2] < 0
    j, s = np.arange(k), np.roll(np.arange(k), -1)
    o = len(q)
    aire = (q[j, 0] * q[s, 1] - q[s, 0] * q[j, 1]).sum()
    f = np.concatenate([np.stack([o + j, o + s, s], 1), np.stack([o + j, s, j], 1)])
    if (aire < 0) != bool(envers):
        f = f[:, ::-1]
    T = np.concatenate([t, f])
    dehors = _dehors(q[:k, :2] if aire > 0 else q[:k, :2][::-1], plan(), 0)[:, [0, 2]]
    deplie = bas[:, :2] + (dehors if aire > 0 else dehors[::-1]) * np.clip(q[:k, 2] - fond, 0, None)[:, None]
    c = np.column_stack([np.concatenate([ton + clair, ton + clair[:k]]), np.concatenate([np.clip(sale + creux, 0, 1), np.ones(k)]), np.concatenate([arete, np.zeros(k)]), np.zeros(o + k)])
    return m.ajoute(P, T, np.concatenate([uv(q[:, :2]), uv(deplie)]), matiere, c=c)


def _unite(v):
    return v / np.linalg.norm(v, axis=1, keepdims=True).clip(1e-9)


def _normale_carte(carte, p, h):
    """Direction de la hauteur sur la carte, au point p : la normale de la surface suivie."""
    q = np.column_stack([p, np.full(len(p), h)])
    e = 1e-3
    a, b = carte(q + (e, 0, 0)) - carte(q - (e, 0, 0)), carte(q + (0, e, 0)) - carte(q - (0, e, 0))
    n = np.cross(a, b)
    s = np.sign((n * (carte(q + (0, 0, e)) - carte(q))).sum(1, keepdims=True))
    return _unite(n * np.where(s == 0, 1, s))


def _dehors(p, carte, h):
    """Vers l'extérieur du contour, à chaque sommet : la bissectrice de ses deux côtés."""
    t = _unite(p - np.roll(p, 1, 0))
    t = _unite(t + np.roll(t, -1, 0))
    o = np.stack([t[:, 1], -t[:, 0]], 1)
    q = np.column_stack([p, np.full(len(p), h)])
    e = 1e-3
    return _unite(carte(q + np.column_stack([o * e, np.zeros(len(p))])) - carte(q))


def ecaille(m, poly, carte, h, r, joint=0.02, bombe=0.035, d=0, creux=0.0, ton=None, subdivise=0.55):
    """Une plaque de carapace : bord relevé, dos bombé, anneaux de croissance qui suivent le contour."""
    p = retrait(poly, joint)
    if d <= 1:                                             # de longs côtés se courbent avec la surface
        q = []
        for i in range(len(p)):
            a, b = p[i], p[(i + 1) % len(p)]
            k = int(np.ceil(np.linalg.norm(b - a) / subdivise)) if d == 0 else max(1, int(np.linalg.norm(b - a) / subdivise / 1.8))
            q += [a + (b - a) * j / k for j in range(k)]
        p = np.array(q)
    k, c0 = len(p), centre(p)
    ton = r.uniform(0.25, 0.8) if ton is None else ton
    # la rosette : direction depuis le centre, rayon = part du chemin jusqu'au bord
    a = np.arctan2(*(p - c0).T[::-1]) + r.uniform(0, 2 * np.pi)
    quart = np.array([(0.25, 0.25), (0.75, 0.25), (0.25, 0.75), (0.75, 0.75)])[r.integers(4)]
    miroir = r.choice((-1, 1))
    if d == 0:
        return _ecaille_sculptee(m, p, c0, carte, h, r, bombe, creux, ton, quart, miroir)
    cercle = np.stack([np.cos(a) * miroir, np.sin(a)], 1) * 0.243
    boucles = {1: (1.0, 0.92, 0.45), 2: (1.0, 0.6), 3: (1.0,)}[d]
    P, U, C = [], [], []
    for i, s in enumerate(boucles):
        q = c0 + (p - c0) * s
        z = h * (0.55 if i == 0 and d < 2 else 1.0) + bombe * (1 - s ** 2)
        P.append(np.column_stack([q, np.full(k, z)]))
        U.append(quart + cercle * s)
        C.append(np.tile((ton, creux + (0.6 if i == 0 else 0.12 * s), 0.55 if i == 0 else (0.35 if i == 1 else 0.0), 0), (k, 1)))
    P.append([[*c0, h + bombe]]); U.append([quart]); C.append([[ton, creux, 0.15, 0]])
    n, t, j = len(P) - 1, [], np.arange(k)
    s = np.roll(j, -1)
    for b in range(n - 1):
        t += [x for i in range(k) for x in ((b * k + j[i], b * k + s[i], (b + 1) * k + s[i]), (b * k + j[i], (b + 1) * k + s[i], (b + 1) * k + j[i]))]
    t += [((n - 1) * k + j[i], (n - 1) * k + s[i], n * k) for i in range(k)]
    return m.ajoute(carte(np.concatenate(P)), oriente(carte, np.concatenate(P), t), np.concatenate(U), "Ecaille", c=np.concatenate(C))


def _ecaille_sculptee(m, p, c0, carte, h, r, bombe, creux, ton, quart, miroir):
    """Une plaque vue de près : des terrasses de croissance, un bord qui se soulève puis s'arrondit, des éclats de corne perdus, et rien de plat."""
    tour = np.linalg.norm(np.roll(p, -1, 0) - p, axis=1)
    s0 = np.concatenate([[0], np.cumsum(tour)])
    k = int(np.clip(s0[-1] / 0.050, 24, 120))
    u = (np.arange(k) + 0.5) / k * s0[-1]
    b = np.column_stack([np.interp(u, s0, np.append(p[:, i], p[0, i])) for i in (0, 1)])
    graine, e = int(r.integers(1 << 12)), np.linalg.norm(b - c0, axis=1)
    bruit = lambda q, t, o=2, g=0: volume(np.column_stack([q, np.zeros(len(q))]), t, o, graine + g)
    manque = 0.010 * np.clip(bruit(b, 0.10, 2, 1), 0, None) + 0.055 * lisse(bruit(b, 0.22, 2, 2), 0.24, 0.38)          # la corne perdue, en mètres
    b = c0 + (b - c0) * (1 - np.clip(manque / e, 0, 0.3))[:, None]
    e = np.linalg.norm(b - c0, axis=1)
    S = np.array([1.0, 1.0, 0.988, 0.968, 0.940, 0.905, 0.86, 0.80, 0.73, 0.65, 0.56, 0.46, 0.35, 0.23, 0.11])
    q = (c0 + (b - c0)[None] * S[:, None, None]).reshape(-1, 2)
    s, i = np.repeat(S, k), np.tile(np.arange(k), len(S))
    bord = (1 - s) * e[i]                                   # distance au bord, en mètres
    large, moyen = bruit(q, 0.50, 2, 3), bruit(q, 0.13, 2, 4)
    t = s + 0.045 * large + 0.016 * moyen
    marches = np.sort(r.uniform(0.34, 0.95, int(r.integers(3, 6))))
    f = sum(lisse(t, x, x + 0.045) for x in marches)
    levre = np.exp(-((bord - 0.055) / 0.040) ** 2) * (0.6 + 1.2 * bruit(b, 0.35, 2, 5)[i]).clip(0, 1.6)
    rond = 0.026 * (1 - np.sqrt(np.clip(1 - np.clip(1 - bord / 0.026, 0, 1) ** 2, 0, 1)))
    z = h + bombe * (1 - s ** 2) - 0.0055 * f + 0.014 * levre + 0.016 * large + 0.0045 * moyen - rond
    z[:k] = -0.02
    a = np.arctan2(*(b - c0).T[::-1]) + r.uniform(0, 2 * np.pi)
    cercle = np.stack([np.cos(a) * miroir, np.sin(a)], 1) * 0.243
    U = quart + cercle[i] * np.where(np.arange(len(s)) < k, 0.90, s)[:, None]                                              # le flanc reprend le bord de la rosette, en miroir
    marche = sum(np.exp(-((t - x - 0.02) / 0.016) ** 2) for x in marches)
    c = np.column_stack([ton + 0.16 * large, creux + 0.62 * np.exp(-bord / 0.014) + 0.14 * s + 0.22 * np.clip(marche, 0, 1), 0.55 * np.exp(-((bord - 0.020) / 0.016) ** 2) + 0.24 * np.clip(marche, 0, 1), 0 * s])
    c[:k, 1:3] = (1.0, 0.0)
    P = np.vstack([np.column_stack([q, z]), [[*c0, h + bombe + 0.016 * bruit(c0[None], 0.50, 2, 3)[0]]]])
    j, v = np.arange(k), np.roll(np.arange(k), -1)
    T = np.concatenate([np.concatenate([np.stack([o + j, o + v, o + k + v], 1), np.stack([o + j, o + k + v, o + k + j], 1)]) for o in range(0, (len(S) - 1) * k, k)] + [np.stack([(len(S) - 1) * k + j, (len(S) - 1) * k + v, np.full(k, len(S) * k)], 1)])
    return m.ajoute(carte(P), oriente(carte, P, T), np.vstack([U, quart]), "Ecaille", c=np.vstack([c, [[ton, creux, 0.15, 0]]]))


def oriente(carte, q, t):
    """Retourne les triangles si la carte est à l'envers : la hauteur doit sortir de la surface. Un triangle replié par la carte se retourne seul."""
    t = np.asarray(t, int)
    q = np.asarray(q, float)
    p, e = carte(q), carte(q + (0, 0, 1e-3))
    f = np.cross(p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]])
    h = (e - p)[t].sum(1)
    s = (f * h).sum(1)
    if s.sum() < 0:
        t, s = t[:, ::-1], -s
    plis = s < -0.3 * np.linalg.norm(f, axis=1) * np.linalg.norm(h, axis=1)
    return np.where(plis[:, None], t[:, ::-1], t)


def grille(m, carte, u, v, matiere, h=0.0, tuile=None, c=(0.5, 0, 0, 0), decal=(0, 0)):
    """Surface régulière : u et v sont les abscisses des lignes, h une hauteur ou une fonction de (u, v)."""
    a, b = np.meshgrid(u, v)
    q = np.column_stack([a.ravel(), b.ravel()])
    z = h(q) if callable(h) else np.full(len(q), h)
    nu, nv = len(u), len(v)
    i = (np.arange(nv - 1)[:, None] * nu + np.arange(nu - 1)).ravel()
    t = np.concatenate([np.stack([i, i + 1, i + nu + 1], 1), np.stack([i, i + nu + 1, i + nu], 1)])
    q3 = np.column_stack([q, z])
    k = c(q) if callable(c) else np.tile(c, (len(q), 1))
    return m.ajoute(carte(q3), oriente(carte, q3, t), q / (tuile or TUILE_M.get(matiere, 1.0)) + decal, matiere, c=k)


def boite(m, taille, matiere, o=(0, 0, 0), biseau=0.01, d=0, r=None, fil=None, ton=0.5, mat4=None, creux=0.0, tuile=None):
    """Pavé à arêtes cassées, centré en o. `fil` : axe du bois ou de l'os (0, 1 ou 2), le plus long par défaut."""
    s, o = np.asarray(taille, float) / 2, np.asarray(o, float)
    fil = int(np.argmax(s)) if fil is None else fil
    tuile = tuile or TUILE_M.get(matiere, 1.0)
    dec = r.uniform(0, 1, 2) if r is not None else np.zeros(2)
    b = min(biseau, *(s * 0.45)) if d < 2 else 0.0
    P, N, U, C, T = [], [], [], [], []

    def quad(q, n, c):
        i = len(P)
        for x, nn, cc in zip(q, n, c):
            a = int(np.argmax(np.abs(np.mean(n, 0))))
            autres = [k for k in range(3) if k != a]
            v = fil if fil in autres else autres[1]
            w = [k for k in autres if k != v][0]
            P.append(x); N.append(nn); C.append(cc)
            U.append((x[w] / tuile + dec[0] + 0.13 * a, x[v] / tuile + dec[1]))
        T.append((i, i + 1, i + 2)); T.append((i, i + 2, i + 3))
    face = {}
    for a in range(3):
        for g in (-1, 1):
            u, v = (a + 1) % 3, (a + 2) % 3
            q = []
            for e, f in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                x = np.zeros(3)
                x[a], x[u], x[v] = g * s[a], e * (s[u] - b), f * (s[v] - b)
                q.append(x)
            n = np.zeros(3); n[a] = g
            q = q if g > 0 else q[::-1]
            face[a, g] = n
            quad(q, [n] * 4, [(ton, creux, 0.25, 0)] * 4)
    if b > 0:
        for a in range(3):                                  # douze arêtes : la normale passe d'une face à l'autre
            u, v = (a + 1) % 3, (a + 2) % 3
            for gu in (-1, 1):
                for gv in (-1, 1):
                    p = lambda t, en_u: _point(a, u, v, t * (s[a] - b), gu * (s[u] - (0 if en_u else b)), gv * (s[v] - (b if en_u else 0)))
                    q = [p(-1, True), p(1, True), p(1, False), p(-1, False)]
                    n = [face[u, gu]] * 2 + [face[v, gv]] * 2
                    if gu * gv < 0:
                        q, n = q[::-1], n[::-1]
                    quad(q, n, [(ton, creux + 0.1, 0.9, 0)] * 4)
        for gx in (-1, 1):
            for gy in (-1, 1):
                for gz in (-1, 1):
                    g, i = np.array((gx, gy, gz)), len(P)
                    tri = [g * np.where(np.arange(3) == a, s, s - b) for a in range(3)]
                    tri = tri if gx * gy * gz > 0 else tri[::-1]
                    for x in tri:
                        P.append(x); N.append(g / np.sqrt(3)); C.append((ton, creux, 1.0, 0)); U.append(x[:2] / tuile + dec)
                    T.append((i, i + 1, i + 2))
    P, N = np.array(P) + o, np.array(N)
    lot = Maille().ajoute(P, accorde(P, T, N), U, matiere, n=N, c=C)
    return m.joint(lot, mat4)


def accorde(p, t, n):
    """Retourne les triangles qui tournent le dos à leurs normales."""
    t = np.asarray(t, int).copy()
    g = np.cross(p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]])
    dos = (g * n[t].sum(1)).sum(1) < 0
    t[dos] = t[dos][:, ::-1]
    return t


def _point(a, u, v, x, y, z):
    p = np.zeros(3)
    p[a], p[u], p[v] = x, y, z
    return p


# ---- formes courbes -------------------------------------------------------------------------------------------------------
def courbe(points, n):
    """Courbe lisse (Catmull-Rom centripète) passant par les points, à pas réguliers."""
    p = np.asarray(points, float)
    if len(p) == 2:
        return p[0] + (p[1] - p[0]) * np.linspace(0, 1, n)[:, None]
    from scipy.interpolate import CubicSpline
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1) ** 0.5)])
    f = CubicSpline(s, p, bc_type="natural")
    fin = f(np.linspace(0, s[-1], 400))
    q = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(fin, axis=0), axis=1))])
    return np.stack([np.interp(np.linspace(0, q[-1], n), q, fin[:, k]) for k in range(3)], 1)


def cotes_rond(rayon, d=0, mini=(8, 6, 4, 3)):
    """Nombre de côtés d'une pièce ronde : à deux mètres, l'angle ne dépasse jamais du cercle de plus d'un pixel."""
    e = (0.0020, 0.0070, 0.022, 0.060)[d]
    return max(mini[d], int(np.ceil(np.pi / np.arccos(max(1 - e / max(rayon, e), -1.0)))))


def _tour(an, tour, tuile):
    """Abscisse de texture autour d'une pièce ronde, sans couture : un nombre entier de tuiles, ou un aller-retour quand le tour est plus court qu'une tuile."""
    if an[-1] - an[0] < 2 * np.pi - 1e-6:
        return (an - an[0]) / (2 * np.pi) * tour / tuile
    if tour >= 0.7 * tuile:
        return an / (2 * np.pi) * max(1, round(tour / tuile))
    dos = an[len(an) // 2]                                  # le demi-tour tombe sur un sommet : aucune facette sans grain
    return np.where(an <= dos, an / dos, (2 * np.pi - an) / (2 * np.pi - dos)) * tour / 2 / tuile


def balayage(m, chemin, rayons, matiere, cotes=10, haut=None, section=None, tors=0.0, bouts=True, ferme=False, relief=None, tuile=None, c=(0.5, 0, 0, 0), dec=(0, 0)):
    """Tube le long d'un chemin. `rayons` : un nombre, (n,) ou (n, 2) pour une ellipse. `section(a)` module le rayon selon l'angle."""
    q = np.asarray(chemin, float)
    n = len(q)
    ray = np.broadcast_to(np.asarray(rayons, float).reshape((-1, 1) if np.ndim(rayons) == 1 else (-1, 2) if np.ndim(rayons) == 2 else (1, 1)), (n, 2))
    if ferme:
        tg = np.roll(q, -1, 0) - np.roll(q, 1, 0)
    else:
        tg = np.gradient(q, axis=0)
    tg = _unite(tg)
    ref = np.asarray(haut if haut is not None else ((0, 0, 1) if abs(tg[0, 2]) < 0.9 else (0, 1, 0)), float)
    a1 = np.empty_like(q)
    prec = _unite((ref - tg[0] * (ref @ tg[0]))[None])[0]
    for i in range(n):                                     # repère transporté sans torsion parasite
        prec = prec - tg[i] * (prec @ tg[i])
        prec /= max(np.linalg.norm(prec), 1e-9)
        a1[i] = prec
    a2 = np.cross(tg, a1)
    an = np.linspace(0, 2 * np.pi, cotes + 1)
    long = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))])
    if ferme:
        q, a1, a2, ray = (np.concatenate([x, x[:1]]) for x in (q, a1, a2, ray))
        long = np.append(long, long[-1] + np.linalg.norm(q[-1] - q[-2]))
        n += 1
    k = np.ones((n, cotes + 1)) if section is None else np.stack([section(an + tors * l) for l in long])
    if relief is not None:
        k = k * relief(long[:, None] + 0 * an, an[None] + 0 * long[:, None])
    P = q[:, None] + (np.cos(an)[None, :, None] * a1[:, None] * ray[:, None, :1] + np.sin(an)[None, :, None] * a2[:, None] * ray[:, None, 1:2]) * k[..., None]
    tour = 2 * np.pi * ray.mean()
    tuile = tuile or TUILE_M.get(matiere, 1.0)
    U = np.stack([np.broadcast_to(_tour(an, tour, tuile), (n, cotes + 1)), np.broadcast_to(long[:, None] / tuile, (n, cotes + 1))], -1) + dec
    i = (np.arange(n - 1)[:, None] * (cotes + 1) + np.arange(cotes)).ravel()
    t = np.concatenate([np.stack([i, i + 1, i + cotes + 2], 1), np.stack([i, i + cotes + 2, i + cotes + 1], 1)])
    P2 = P.reshape(-1, 3)
    nn = normales(P2, t).reshape(n, cotes + 1, 3)          # la couture partage sa normale
    nn[:, 0] = nn[:, -1] = _unite(nn[:, 0] + nn[:, -1])
    if ferme:
        nn[0] = nn[-1] = _unite(nn[0] + nn[-1])
    co = c(long, an) if callable(c) else np.tile(c, (n * (cotes + 1), 1))
    m.ajoute(P2, t, U.reshape(-1, 2), matiere, n=nn.reshape(-1, 3), c=np.asarray(co).reshape(n * (cotes + 1), -1))
    if bouts and not ferme:
        for b, g in ((0, -1), (n - 1, 1)):
            if ray[b].max() < 0.004:
                continue
            z = P[b, :-1]
            tri = [(cotes, j, (j + 1) % cotes) if g > 0 else (cotes, (j + 1) % cotes, j) for j in range(cotes)]
            uv = np.column_stack([np.cos(an[:-1]), np.sin(an[:-1])]) * ray[b].mean() / tuile
            m.ajoute(np.vstack([z, z.mean(0)]), tri, np.vstack([uv, (0, 0)]), matiere, n=np.tile(tg[b % len(tg)] * g, (cotes + 1, 1)), c=np.tile((0.5, 0.3, 0.3, 0), (cotes + 1, 1)))
    return m


def tournage(m, profil, matiere, cotes=16, o=(0, 0, 0), section=None, tuile=None, c=(0.5, 0, 0, 0), vif=0.6, arc=(0, 2 * np.pi)):
    """Forme de révolution autour de Z. `profil` : (rayon, hauteur) de bas en haut, dehors à droite. Un angle plus vif que `vif` radians casse la normale."""
    p = np.asarray(profil, float)
    an = np.linspace(*arc, cotes + 1)
    # coupe le profil aux arêtes vives
    dir_ = np.diff(p, axis=0)
    ang = np.arctan2(dir_[:, 1], dir_[:, 0])
    vives = [i + 1 for i in range(len(ang) - 1) if abs(np.angle(np.exp(1j * (ang[i + 1] - ang[i])))) > vif]
    tuile = tuile or TUILE_M.get(matiere, 1.0)
    u = _tour(an, 2 * np.pi * p[:, 0].max(), tuile)
    long = np.concatenate([[0], np.cumsum(np.linalg.norm(dir_, axis=1))])
    for a, b in zip([0, *vives], [*vives, len(p) - 1]):
        s, l = p[a:b + 1], long[a:b + 1]
        k = np.ones(cotes + 1) if section is None else section(an)
        P = np.stack([s[:, :1] * np.cos(an) * k, s[:, :1] * np.sin(an) * k, np.broadcast_to(s[:, 1:], (len(s), cotes + 1))], -1)
        i = (np.arange(len(s) - 1)[:, None] * (cotes + 1) + np.arange(cotes)).ravel()
        t = np.concatenate([np.stack([i, i + 1, i + cotes + 2], 1), np.stack([i, i + cotes + 2, i + cotes + 1], 1)])
        P2 = P.reshape(-1, 3)
        aire = np.linalg.norm(np.cross(P2[t[:, 1]] - P2[t[:, 0]], P2[t[:, 2]] - P2[t[:, 0]]), axis=1)
        t = t[aire > 1e-9]
        nn = normales(P2, t).reshape(len(s), cotes + 1, 3)
        if abs(arc[1] - arc[0] - 2 * np.pi) < 1e-6:
            nn[:, 0] = nn[:, -1] = _unite(nn[:, 0] + nn[:, -1])
        for j in range(len(s)):                             # à l'axe, tous les sommets partagent la même normale
            if s[j, 0] < 1e-6:
                nn[j] = _unite(nn[j].sum(0)[None])[0]
        U = np.stack([np.broadcast_to(u, (len(s), cotes + 1)), np.broadcast_to(l[:, None] / tuile, (len(s), cotes + 1))], -1)
        m.ajoute(P2 + np.asarray(o, float), t, U.reshape(-1, 2), matiere, n=nn.reshape(-1, 3), c=np.tile(c, (len(P2), 1)))
    return m


def courbe_souple(points, pas, angle):
    """Courbe lisse dont les points se resserrent là où elle tourne : jamais plus de `pas` mètres ni de `angle` radians entre deux."""
    q = courbe(points, 401)
    t = _unite(np.gradient(q, axis=0))
    dl = np.linalg.norm(np.diff(q, axis=0), axis=1)
    da = np.arccos(np.clip((t[1:] * t[:-1]).sum(1), -1, 1))
    f = np.concatenate([[0], np.cumsum(np.maximum(dl / pas, da / angle) * 0.5 + (dl / pas + da / angle) * 0.25)])
    n = max(4, int(np.ceil(f[-1])) + 1)
    x = np.linspace(0, f[-1], n)
    return np.stack([np.interp(x, f, q[:, k]) for k in range(3)], 1)


def _gerces(r, l, ray, nombre, gros):
    """Les fentes de séchage d'un vieil os : elles suivent sa longueur, hésitent, et une sur trois se sépare. Chacune : (abscisses, angles, demi-largeurs)."""
    L, sorties = l[-1], []
    for _ in range(nombre):
        long = float(np.clip(r.gamma(3.0, 0.20) * (0.5 + gros), 0.16, 1.9))
        l0, a0 = r.uniform(0.06, 0.80) * L, r.uniform(0, 2 * np.pi)
        u = np.linspace(0, 1, max(8, int(long / 0.035)))
        x = l0 + u * long
        y = np.cumsum(r.normal(0, 0.0065, len(u))) + 0.012 * np.sin(u * long * 9 + a0)
        e = r.uniform(0.0024, 0.0062) * (0.60 + gros)
        R_ = np.interp(x, l, ray)
        garde = x < 0.97 * L
        if garde.sum() > 6:
            sorties.append((x[garde], a0 + (y / R_)[garde], (e * np.sin(np.pi * np.clip(u * 0.96 + 0.02, 0, 1)) ** 0.55 * (0.75 + 0.35 * np.sin(23 * u + a0)))[garde]))
        if r.random() < 0.35 and garde.sum() > 12:
            i = int(r.uniform(0.25, 0.6) * garde.sum())
            v = np.linspace(0, 1, max(6, int(0.4 * garde.sum())))
            xb = x[i] + v * long * 0.34
            yb = (a0 + y[i] / R_[i]) + np.sign(r.normal()) * (0.34 * v ** 0.8 * long * 0.34 + np.cumsum(r.normal(0, 0.004, len(v)))) / np.interp(xb, l, ray)
            sorties.append((xb, yb, 0.62 * e * (1 - v) ** 0.6 + 2e-4))
    return sorties


def _dans_la_nappe(P, x, y):
    """Points d'une nappe (n, k, 3) à des rangs fractionnaires, pris sur ses vrais triangles."""
    i, j = np.clip(np.floor(x).astype(int), 0, P.shape[0] - 2), np.clip(np.floor(y).astype(int), 0, P.shape[1] - 2)
    u, v = (x - i)[:, None], (y - j)[:, None]
    a, b, c, e = P[i, j], P[i, j + 1], P[i + 1, j + 1], P[i + 1, j]
    return np.where(v >= u, a + v * (b - a) + u * (c - b), a + u * (e - a) + v * (c - e))


def os_long(m, points, gros, fin, r, d=0, cotes=12, pas=0.35, plat=0.8, matiere="Os", haut=None, tete=1.0, creux_bas=True, taches=(), finesse=None, galbe=0.8, gerces=None, bord=0, allure=None, vers=None, soudure=None):
    """Côte du Titan : section ovale, crête sur le dos, bouts renflés, noeuds. `gros` et `fin` : rayons au pied et à la pointe.
    `taches` : abscisses (0 à 1) d'où l'eau du cuivre a coulé ; l'os y verdit. `finesse` : côté des mailles au pied, pour un os qu'on touche ;
    `galbe` : plus il est grand, plus l'os garde sa largeur ; `gerces` : fentes de séchage (par défaut, selon la taille) ;
    `bord` : 1 ou -1, une vraie côte de cage : une face presque plate, un bord tranchant de ce côté, et derrière lui la gouttière où passait l'artère ;
    `soudure` : abscisse d'une vieille cassure, ressoudée en bourrelet ;
    `allure` : largeur relative le long de l'os, en fonction de l'abscisse (0 à 1) ; `vers` : (abscisse basse, abscisse haute, nombre), là où les vers de mer l'ont percé."""
    fin_ = finesse or float(np.clip(0.26 * gros, 0.016, 0.075))       # de près, la finesse suit la grosseur de l'os
    if d == 0 and finesse:                                 # fin à portée de main, plus large en montant
        q = courbe(points, 1601)
        dl = np.linalg.norm(np.diff(q, axis=0), axis=1)
        x = np.concatenate([[0], np.cumsum(dl / (finesse * (1 + 3.0 * np.linspace(0, 1, len(dl)) ** 1.3)))])
        q = np.stack([np.interp(np.linspace(0, x[-1], int(x[-1]) + 1), x, q[:, j]) for j in range(3)], 1)
    else:
        q = courbe_souple(points, fin_ if d == 0 else pas * (1.6, 2.6, 4.5)[d - 1], (0.02, 0.25, 0.50, 0.90)[d])
    n = len(q)
    k = int(np.clip(2 * np.pi * gros * max(1.0, 0.5 + 0.5 * plat) / fin_ * (1.5 if finesse is None else 0.9), 22, 56 if finesse is None else 132)) if d == 0 else max(5, int(round(max(cotes, 12, min(26, 2 * np.pi * gros / 0.115)) * (0.62, 0.42, 0.34)[d - 1])))
    l0 = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))])
    s = l0 / l0[-1]
    ray = gros + (fin - gros) * s ** galbe
    ray = ray * (1 + 0.42 * tete * lisse(s, 0.10, 0.0) + 0.22 * tete * lisse(s, 0.93, 1.0)) * (1 if allure is None else allure(s))
    g = r.uniform(0, 50)
    noeuds = [(r.uniform(0.12, 0.88) * l0[-1], r.uniform(0, 2 * np.pi), r.uniform(0.05, 0.13), r.uniform(0.7, 1.5)) for _ in range(int(min(5, 1 + l0[-1] / (9 * gros))))] if tete > 0 and not bord else []

    plaies = [(r.uniform(0.10, 0.60) * l0[-1], r.uniform(-1.3, 1.3), r.uniform(0.030, 0.045), r.uniform(0.35, 0.75) * gros) for _ in range(int(min(4, l0[-1] / (14 * gros))))] if tete > 0 and gros > 0.18 else []
    gros_os = gros > 0.18 and matiere == "Os"
    ra = alea("gerces", int(1000 * g), int(1000 * gros))
    fentes = _gerces(ra, l0, ray, int(round(l0[-1] * 1.1)) if gerces is None else gerces, gros) if d == 0 and gros_os else []
    trous = [(ra.uniform(0.03, 0.9) * l0[-1], ra.uniform(0, 2 * np.pi), ra.uniform(0.006, 0.015)) for _ in range(int(l0[-1] * 0.8))] if d == 0 and gros_os else []

    if vers and d == 0:                                     # les vers de mer vivent serrés : par nids, jamais un par un
        for _ in range(int(vers[2])):
            lc, ac = ra.uniform(vers[0], vers[1]) * l0[-1], ra.uniform(-1.9, 1.9)
            rn = float(np.interp(lc, l0, ray))
            for x, y in ra.normal(0, 1, (int(ra.integers(7, 19)), 2)) * (0.075, 0.055):
                trous.append((float(np.clip(lc + x, vers[0] * l0[-1], vers[1] * l0[-1])), (ac + y / rn) % (2 * np.pi), float(ra.uniform(0.0032, 0.0078))))

    def pres_des_fentes(l, a, large):
        """1 au bord d'une fente, 0 à `large` mètres : là l'os s'est rongé et la crasse s'est mise."""
        z = np.zeros(np.broadcast_shapes(l.shape, a.shape))
        for x, y, e in fentes:
            c = np.interp(l[:, 0], x, y)
            w = np.clip((l[:, 0] - x[0]) / 0.06 + 0.3, 0, 1) * np.clip((x[-1] - l[:, 0]) / 0.06 + 0.3, 0, 1)
            i = np.nonzero(w > 0)[0]
            if len(i):
                z[i] = np.maximum(z[i], w[i, None] * np.exp(-(np.angle(np.exp(1j * (a[i] - c[i, None]))) * np.interp(l[i], l0, ray) / large) ** 2))
        for lc, ac, e in trous:
            lg = large * (1.0 if e > 0.006 else 0.55)        # autour d'un petit trou, la crasse s'étend moins
            i = np.nonzero(np.abs(l[:, 0] - lc) < 4 * lg)[0]
            if len(i):
                z[i] = np.maximum(z[i], (1.0 if e > 0.006 else 0.7) * np.exp(-(((l[i] - lc) / 1.6) ** 2 + (np.angle(np.exp(1j * (a[i] - ac))) * np.interp(l[i], l0, ray)) ** 2) / (0.8 * lg) ** 2))
        return z

    def couture(l, a):
        """Distance à la ligne de la cassure : elle fait le tour de l'os en zigzag, comme une vraie fracture."""
        return l - soudure * l0[-1] - 0.13 * np.sin(a + g) - 0.055 * np.sin(3 * a + 2 * g) - 0.030 * np.sin(7 * a + 5 * g)

    def relief(l, a):
        if bord:                                            # une côte : lisse et longue, ses reliefs courent d'un bout à l'autre
            u, t_ = l / l0[-1], np.angle(np.exp(1j * a)) * bord
            onde, court = 0.10 * np.sin(0.55 * l + g), lisse(u, 0.02, 0.13) * lisse(u, 1.0, 0.86)
            z = 1 + 0.014 * np.sin(0.8 * l + g) + 0.016 * np.cos(3 * a + 0.35 * l)
            z = z + court * (0.095 * np.exp(-((t_ - 1.22 - onde) / 0.15) ** 2) - 0.150 * np.exp(-((t_ - 0.74 - onde) / 0.20) ** 2) + 0.045 * np.exp(-((t_ + 1.05 + onde) / 0.30) ** 2))
        else:
            z = 1 + 0.055 * np.sin(l * 2.1 + g) + 0.035 * np.sin(l * 5.3 + 2 * a + g) + 0.05 * np.cos(3 * a + 0.5 * l)
        for lc, ac, f, e in noeuds if d < 2 else ():
            z = z + f * np.exp(-((l - lc) / (e * gros)) ** 2 - ((np.angle(np.exp(1j * (a - ac)))) / 0.62) ** 2)
        if d == 0:                                          # une crête où s'attachait le muscle, une gouttière en dessous, des bouts rugueux : c'est un os, pas un poteau
            p = np.stack([l, gros * np.cos(a), gros * np.sin(a)], -1).reshape(-1, 3) / gros
            bosse, grain = (volume(p, x, 2, int(37 * g) + y).reshape(l.shape) for x, y in ((0.85, 1), (0.26, 2)))
            bout = lisse(l / l0[-1], 0.13, 0.0) + lisse(l / l0[-1], 0.92, 1.0)
            tour = np.angle(np.exp(1j * a))
            z = z + 0.050 * bosse + (0.012 + 0.030 * bout * min(1, tete)) * grain
            if soudure is not None:                         # le cal : un bourrelet grumeleux, et la fente qu'il n'a jamais tout à fait comblée
                x = couture(l, a)
                z = z + 0.060 * np.exp(-(x / 0.10) ** 2) * (1 + 1.6 * grain) + 0.030 * np.exp(-(x / 0.26) ** 2) * (1 + 2.5 * grain) - 0.075 * np.exp(-(x / 0.020) ** 2)
            for lc, ac, f, e in plaies:                      # là, toute une plaque a sauté : bord franc, fond rugueux
                x = np.hypot((l - lc) / (e * 1.5), np.angle(np.exp(1j * (a - ac))) * gros * max(1.0, plat) / e) + 0.55 * grain + 0.30 * bosse
                z = z - f * lisse(x, 1.0, 0.90) * (1 - 0.35 * grain)
            if not bord:
                z = z + 0.050 * np.exp(-(tour / 0.13) ** 2) * np.clip(0.7 + 1.4 * bosse, 0, 1.5) - 0.070 * np.exp(-((tour - 2.35 - 0.3 * bosse) / 0.26) ** 2) * lisse(l / l0[-1], 0.05, 0.25) * lisse(l / l0[-1], 1.0, 0.8)
            if fentes:
                z = z - 0.010 / np.interp(l, l0, ray) * pres_des_fentes(l, a, max(0.026, 1.1 * fin_))
            if finesse:                                     # la peau de l'os de mer : de petites cuvettes, que le sable a creusées
                z = z + 0.0045 / np.interp(l, l0, ray) * volume(p * gros, 0.075, 2, int(37 * g) + 5).reshape(l.shape)
        return z
    sec = (lambda a: (np.abs(np.cos(a)) ** 2.5 + np.abs(np.sin(a)) ** 2.5) ** -0.4) if bord else (lambda a: 1 + 0.16 * np.clip(np.cos(a), 0, 1) ** 3 - 0.06 * np.cos(2 * a))
    ton = r.uniform(0.35, 0.7)

    def couleur(l, a):
        z = np.broadcast_to((l / max(l[-1], 1e-6))[:, None], (len(l), len(a)))
        cr = (0.55 * lisse(z, 0.10, 0.0) if creux_bas else 0 * z) + 0.12
        te = np.full(z.shape, ton)
        M = np.stack(np.broadcast_arrays(l[:, None], gros * np.cos(a), gros * np.sin(a)), -1).reshape(-1, 3)
        for lc, ac, f, e in plaies if d == 0 else ():       # la moelle est plus sombre que la peau
            x = np.hypot((l[:, None] - lc) / (e * 1.5), np.angle(np.exp(1j * (a - ac)))[None] * gros * max(1.0, plat) / e)
            x = x + 0.55 * volume(M / gros, 0.26, 2, int(37 * g) + 2).reshape(x.shape) + 0.30 * volume(M / gros, 0.85, 2, int(37 * g) + 1).reshape(x.shape)
            cr = np.maximum(cr, 0.80 * lisse(x, 1.06, 0.96))
        if gros_os:                                         # un os que la pluie et les mains ont sali : de grandes taches, jamais de rayures
            v = volume(M, 1.25, 3, int(37 * g) + 7).reshape(z.shape)
            w = volume(M, 0.34, 3, int(37 * g) + 8).reshape(z.shape) if d < 2 else 0 * z
            te = np.clip(te - 0.10 + 0.62 * v + 0.26 * w, 0.0, 1.0)
            cr = np.clip(cr + 0.95 * np.clip(0.60 * w - 0.9 * v - 0.04, 0, 1) + 0.15 * np.clip(-v, 0, 1), 0, 1)
            if fentes:
                cr = np.maximum(cr, 0.85 * pres_des_fentes(l[:, None], np.broadcast_to(a, z.shape), max(0.034, 1.3 * fin_)))
        if soudure is not None:
            x = couture(*np.broadcast_arrays(l[:, None], a[None]))
            cr = np.maximum(cr, 0.95 * np.exp(-(x / 0.034) ** 2) + 0.35 * np.exp(-(x / 0.16) ** 2))
        for t in taches:                                    # sous chaque cercle, des coulures de toutes les longueurs : l'eau choisit ses chemins
            bas = np.clip((t - z) * l[-1], 0, None)
            e = volume(np.column_stack([gros * np.cos(a), gros * np.sin(a), 0 * a + 17.3 * t]), max(0.10, 0.17 * gros), 3, int(37 * g) + 9)
            e = np.clip(0.42 + 2.1 * e, 0.03, 1.0) ** 1.5
            cr = np.maximum(cr, 0.95 * (z <= t) * (0.30 + 0.70 * e) * np.exp(-(bas / (0.07 + 1.15 * e * (0.6 + gros))) ** 1.4))
        us = 0.35 * np.clip(np.cos(a), 0, 1) ** 4
        if bord:                                            # la gouttière garde la crasse ; le bord tranchant est le premier à s'user
            t_ = np.angle(np.exp(1j * a)) * bord
            onde = 0.10 * np.sin(0.55 * l[:, None] + g)
            cr = np.clip(cr + 0.34 * np.exp(-((t_[None] - 0.72 - onde) / 0.17) ** 2), 0, 1)
            us = 0.18 * np.clip(np.cos(a), 0, 1) ** 4 + 0.62 * np.exp(-((t_[None] - 1.22 - onde) / 0.12) ** 2)
        return np.stack([te, cr, np.broadcast_to(us, z.shape), 0 * z], -1)
    ici = len(m.lots)
    balayage(m, q, np.column_stack([ray, ray * plat]), matiere, cotes=k, section=sec, relief=relief if d < 3 else None, c=couleur, haut=haut, dec=tuple(r.uniform(0, 1, 2)))
    if fentes or trous:                                     # le noir des fentes et des pores, posé sur les vrais triangles
        P, Q = (m.lots[ici][j].reshape(n, k + 1, 3) for j in (0, 1))
        rang, tour = lambda l: np.interp(l, l0, np.arange(n)), lambda a: np.mod(a, 2 * np.pi) / (2 * np.pi) * k
        for x, y, e in fentes:
            bords = []
            for g_, h_ in ((-1, 0.0002), (0, 0.0007), (1, 0.0002)):
                i, j = rang(x), tour(y + g_ * e / np.interp(x, l0, ray * (0.5 + 0.5 * plat)))
                nn = _unite(_dans_la_nappe(Q, i, j))
                bords.append(_dans_la_nappe(P, i, j) + h_ * nn)
            B = np.stack(bords, 1)
            i = (np.arange(len(x) - 1)[:, None] * 3 + np.arange(2)).ravel()
            tr = np.concatenate([np.stack([i, i + 1, i + 4], 1), np.stack([i, i + 4, i + 3], 1)])
            N_ = np.repeat(nn, 3, 0)
            m.ajoute(B.reshape(-1, 3), accorde(B.reshape(-1, 3), tr, N_), np.column_stack([np.tile([0.0, 0.01, 0.02], len(x)), np.repeat(x, 3)]), "Seve", n=N_, c=np.tile([0.0, 1.0, 0.0, 0.0], (3 * len(x), 1)))
        for lc, ac, e in trous:
            o = np.linspace(0, 2 * np.pi, 9)[:-1]
            i, j = rang(lc + 1.7 * e * np.cos(o) * (1 + 0.2 * np.sin(3 * o + lc))), tour(ac + e * np.sin(o) / np.interp(lc, l0, ray))
            if np.ptp(j) > k / 2:                           # à cheval sur la couture : on s'en passe
                continue
            nn = _unite(_dans_la_nappe(Q, i, j))
            B = _dans_la_nappe(P, i, j) + 0.0004 * nn
            B, nn = np.vstack([B, B.mean(0)]), np.vstack([nn, _unite(nn.mean(0)[None])])
            m.ajoute(B, accorde(B, [(x, (x + 1) % 8, 8) for x in range(8)], nn), B[:, :2] * 0.3, "Seve", n=nn, c=np.tile([0.0, 1.0, 0.0, 0.0], (9, 1)))
    return m


def rouille_bruit(maille, force=0.012, echelle=0.35, graine=0):
    """Irrégularité douce de toute une pièce : plus rien n'est tout à fait droit."""
    return maille.deforme(lambda p: p + force * np.stack([volume(p, echelle, 2, graine + k) for k in range(3)], 1))
