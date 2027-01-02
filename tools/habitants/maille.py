"""Du vêtement dense au maillage de jeu : ce qui se voit, triangles comptés, ourlets repliés, dépliage rangé.

Chaque `Couche` garde son patron : il sert de dépliage, donc le fil du tissu suit la coupe du vêtement.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
from numba import njit
from scipy.spatial import cKDTree

from .champ import normales, triangles
from .squelette import unitaire


@dataclass
class Couche:
    """Une pièce portée, dense. `p` : patron (cm), une ligne par coin de patron ; `soude` : patron → position."""
    nom: str
    x: np.ndarray                 # (n, 3)
    t: np.ndarray                 # (m, 3) indices de patron
    p: np.ndarray                 # (q, 2)
    soude: np.ndarray             # (q,)
    ilot: np.ndarray              # (q,) numéro de pièce du patron
    etoffe: str = "lin"
    teinte: tuple = (0.5, 0.45, 0.38)
    teinte2: tuple | None = None
    motif: str = ""
    epais: float = 0.18
    ourlet: bool = True
    pan: bool = False             # tombe sous les hanches : suivi par les os d'étoffe
    rigide: str = ""              # un seul os, sinon ""
    metal: tuple = ()             # îlots en métal
    os: np.ndarray | None = None  # (n, B) poids denses
    jour: np.ndarray | None = None      # (n,) part de ciel
    vu: np.ndarray | None = None        # (n,) visible
    cache: np.ndarray | None = None     # (n,) sous une autre pièce, quel que soit le geste
    ecart_: float = 0.0
    fente: int = 0                # numéro de teinte en jeu (0 à 3)
    bas_seul: bool = True         # un galon ne court qu'au bas de la pièce (et le long de l'ouverture)

    @property
    def ts(self) -> np.ndarray:
        return self.soude[self.t]


def _composantes(n, t):
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    a = np.concatenate([t[:, [0, 1]], t[:, [1, 2]]])
    return connected_components(coo_matrix((np.ones(len(a)), (a[:, 0], a[:, 1])), shape=(n, n)), directed=False)[1]


def de_vetement(g, **k) -> Couche:
    return Couche(g.nom, g.x, np.asarray(g.coins), np.asarray(g.patron, float), np.asarray(g.soude), np.asarray(g.groupe), epais=g.matiere.epaisseur, **k)


def de_coque(c, **k) -> Couche:
    t = triangles(c.f)
    q = np.round(c.x, 4)
    _, prem, inv = np.unique(q, axis=0, return_index=True, return_inverse=True)
    inv = inv.reshape(-1)
    ok = (inv[t[:, 0]] != inv[t[:, 1]]) & (inv[t[:, 1]] != inv[t[:, 2]]) & (inv[t[:, 2]] != inv[t[:, 0]])
    k.setdefault("ourlet", False)
    return Couche(c.nom, c.x[prem], t[ok], np.asarray(c.uv, float), inv, _composantes(len(c.x), t), **k)


# ---- lumière et visibilité -----------------------------------------------------------------------------------
def _sphere(n):
    i = np.arange(n) + 0.5
    z = 1 - 2 * i / n
    a = np.pi * (1 + 5 ** 0.5) * i
    r = np.sqrt(1 - z * z)
    return np.column_stack([r * np.cos(a), r * np.sin(a), z])


def eclaire(couches: list[Couche], corps_v, corps_t, rayons=40, portee=38.0):
    """Pour chaque couche et pour le corps : part de ciel et visibilité depuis l'extérieur. Renvoie (jour, vu) du corps."""
    from tools.personnages.rayons import Tireur
    V, T, d = [corps_v], [corps_t], len(corps_v)
    for c in couches:
        V.append(c.x); T.append(c.ts + d); d += len(c.x)
    tir = Tireur(np.concatenate(V), np.concatenate(T))
    dirs = _sphere(rayons * 2)
    res = []
    for v, t, double in [(corps_v, corps_t, False)] + [(c.x, c.ts, True) for c in couches]:
        n = normales(v, t)
        g = np.random.default_rng(len(v))
        som, tot, ech = np.zeros(len(v)), np.zeros(len(v)), np.zeros(len(v))
        for k in range(len(dirs)):
            a = g.uniform(0, 0.25, (len(v), 3)) + dirs[k]
            a = unitaire(a)
            cosi = (a * n).sum(1)
            cote = np.where(cosi >= 0, 1.0, -1.0)
            if not double:                                     # rayons vers l'intérieur : on les retourne
                a = a * cote[:, None]
                cosi, cote = np.abs(cosi), np.ones(len(v))
            o = v + n * (cote * 0.14)[:, None]
            tri, _, loin = tir.tire(o, a)
            libre = tri < 0
            ech += libre
            dehors = cosi > 0
            occ = np.where(libre, 0.0, np.clip(1 - loin / portee, 0, 1) ** 0.8)
            som += np.where(dehors, cosi * (1 - occ), 0)
            tot += np.where(dehors, cosi, 0)
        res.append((som / np.maximum(tot, 1e-6), ech > 0))
    for c, (j, w) in zip(couches, res[1:]):
        c.jour, c.vu = j, w
    return res[0]


def courbure(x, t, tours=2) -> np.ndarray:
    """Arêtes saillantes > 0, creux < 0, à l'échelle du centimètre (de -1 à 1)."""
    from scipy.sparse import coo_matrix
    a = np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]])
    a = np.concatenate([a, a[:, ::-1]])
    m = coo_matrix((np.ones(len(a)), (a[:, 0], a[:, 1])), shape=(len(x), len(x))).tocsr()
    m.data[:] = 1
    d = np.maximum(np.asarray(m.sum(1)).ravel(), 1)[:, None]
    n = normales(x, t)
    long_ = np.linalg.norm(x[a[:, 0]] - x[a[:, 1]], axis=1).mean()
    c = ((x - (m @ x) / d) * n).sum(1, keepdims=True) / (long_ ** 2)
    for _ in range(tours):
        c = 0.5 * c + 0.5 * (m @ c) / d
    return np.tanh(c[:, 0] * 2.2)


def proche(x, vu, marge) -> np.ndarray:
    """Étend une zone visible de `marge` cm."""
    if vu.all() or not vu.any():
        return vu.copy()
    return cKDTree(x[vu]).query(x, distance_upper_bound=marge)[0] <= marge


# ---- simplification ---------------------------------------------------------------------------------------------
def _meshopt():
    import ctypes as C
    from meshoptimizer._loader import lib
    f = lib.meshopt_simplifyWithAttributes
    n, p = C.c_size_t, C.c_void_p
    f.argtypes = [p, p, n, p, n, n, p, n, p, n, p, n, C.c_float, C.c_uint, p]
    f.restype = n
    return f


def simplifie(x, attributs, poids, t, erreur=1e9, triangles_=0) -> np.ndarray:
    """Triangles simplifiés (indices d'origine). Les coutures de patron sont suivies des deux côtés."""
    u, inv = np.unique(t, return_inverse=True)
    q = np.ascontiguousarray(inv.ravel(), np.uint32)
    v, a = np.ascontiguousarray(x[u], np.float32), np.ascontiguousarray(attributs[u], np.float32)
    w = np.asarray(poids, np.float32) / max(float(np.ptp(v, axis=0).max()), 1e-6)
    dest = np.zeros(len(q), np.uint32)
    k = _meshopt()(dest.ctypes.data, q.ctypes.data, len(q), v.ctypes.data, len(v), 12, a.ctypes.data, 4 * a.shape[1], w.ctypes.data, a.shape[1],
                   None, int(triangles_) * 3, float(min(erreur, 1e6)), 1 << 2, None)
    r = u[dest[:k]].reshape(-1, 3)
    p = x[r]
    aire = np.linalg.norm(np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]), axis=1)
    return r[aire > 1e-5]


def aretes_libres(t) -> np.ndarray:
    """Arêtes orientées portées par un seul triangle."""
    e = np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]])
    c = np.sort(e, 1)
    _, inv, nb = np.unique(c, axis=0, return_inverse=True, return_counts=True)
    return e[nb[inv.reshape(-1)] == 1]


@dataclass
class Morceau:
    """Maillage de jeu d'une matière. Tout est par sommet ; `forme` : décalages des expressions."""
    v: np.ndarray
    n: np.ndarray
    uv: np.ndarray
    uv1: np.ndarray
    c: np.ndarray                 # (n, 4) couleur de sommet, 0 à 1
    w: np.ndarray                 # (n, B)
    t: np.ndarray
    forme: dict[str, np.ndarray] = field(default_factory=dict)

    def __add__(self, o: "Morceau") -> "Morceau":
        cat = lambda a, b: np.concatenate([a, b])
        noms = set(self.forme) | set(o.forme)
        z = lambda m, k: m.forme.get(k, np.zeros_like(m.v))
        return Morceau(cat(self.v, o.v), cat(self.n, o.n), cat(self.uv, o.uv), cat(self.uv1, o.uv1), cat(self.c, o.c), cat(self.w, o.w),
                       cat(self.t, o.t + len(self.v)), {k: cat(z(self, k), z(o, k)) for k in sorted(noms)})

    def compact(self) -> "Morceau":
        u, inv = np.unique(self.t, return_inverse=True)
        return Morceau(self.v[u], self.n[u], self.uv[u], self.uv1[u], self.c[u], self.w[u], inv.reshape(-1, 3), {k: x[u] for k, x in self.forme.items()})


def redresse(p, x, t, mini=0.06, tours=4) -> np.ndarray:
    """Retourne l'arête des triangles sans surface dans l'image : trois points d'une couture droite, courbée sur le corps, y dessinaient une écaille grise.

    `p` : place de chaque point à plat (patron ou texture), à n'importe quelle échelle."""
    t = np.array(t)
    if not len(t):
        return t

    def plat(q):
        u, w = p[q[..., 1]] - p[q[..., 0]], p[q[..., 2]] - p[q[..., 0]]
        return 0.5 * (u[..., 0] * w[..., 1] - u[..., 1] * w[..., 0])

    def vrai(q):
        return 0.5 * np.linalg.norm(np.cross(x[q[..., 1]] - x[q[..., 0]], x[q[..., 2]] - x[q[..., 0]]), axis=-1)

    seuil = mini * float(np.median(np.abs(plat(t)) / np.maximum(vrai(t), 1e-9)))
    for _ in range(tours):
        mauvais = np.flatnonzero(np.abs(plat(t)) < seuil * vrai(t))
        if not len(mauvais):
            break
        aretes = {(int(f[k]), int(f[(k + 1) % 3])): i for i, f in enumerate(t) for k in range(3)}
        fait = set()
        for i in mauvais:
            f = t[i]
            k = int(np.argmax([np.linalg.norm(p[f[(j + 1) % 3]] - p[f[j]]) for j in range(3)]))
            a, c_, b = int(f[k]), int(f[(k + 1) % 3]), int(f[(k + 2) % 3])       # a → c : la plus longue ; b est dessus
            j = aretes.get((c_, a))
            if j is None or j in fait or i in fait:
                continue
            d = int(next(s for s in t[j] if s not in (a, c_)))
            n1, n2, sens = np.array([a, d, b]), np.array([d, c_, b]), np.sign(plat(t[j]))
            if min(sens * plat(n1) - seuil * vrai(n1), sens * plat(n2) - seuil * vrai(n2)) > 0:
                t[i], t[j] = n1, n2
                fait |= {i, j}
        if not fait:
            break
    return t


PLI = 1.0                                                       # ce que pèse la forme pliée face à la forme droite


def leger(c: Couche, n, erreur: float, normale: float, garde_tri=None, plie=None) -> np.ndarray:
    """Triangles de patron allégés de la couche. `plie` : place de chaque point genoux et coudes pliés, à respecter aussi."""
    t = c.t if garde_tri is None else c.t[garde_tri]
    if not len(t):
        return t
    a, p = (n, np.full(3, normale)) if plie is None else (np.column_stack([n, plie]), np.repeat([normale, PLI], 3))
    return redresse(c.p, c.x[c.soude], simplifie(c.x[c.soude], a[c.soude], p, t, erreur))


def replie(c: Couche, n, t, profond=1.1, plans=()):
    """Ourlets : chaque bord libre est retourné vers l'intérieur. Renvoie (positions, normales, source, triangles, décalages) à ajouter.

    `plans` : patrons ou images à plat (q, 2), en cm ; pour chacun, le décalage qui fait continuer l'étoffe sur l'envers au lieu d'étirer son bord."""
    libres_s = aretes_libres(c.ts)
    bord = np.zeros(len(c.x), bool)
    bord[libres_s.ravel()] = True
    e = aretes_libres(c.soude[t])                              # bords du maillage allégé, en indices soudés
    vrai = bord[e].all(1)
    e = e[vrai]
    if not len(e):
        return None
    # retrouver les indices de patron de ces arêtes
    et = np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]])
    tiers = np.concatenate([t[:, 2], t[:, 0], t[:, 1]])
    cle = {(int(a), int(b)): k for k, (a, b) in enumerate(c.soude[et])}
    ids = [cle[(int(a), int(b))] for a, b in e if (int(a), int(b)) in cle]
    et, tiers = et[ids], tiers[ids]
    x, q = c.x[c.soude], n[c.soude]
    u, inv = np.unique(et, return_inverse=True)
    inv = inv.reshape(-1, 2)
    # direction vers l'intérieur de l'étoffe, par sommet
    dirs = np.zeros((len(u), 3))
    for k in range(2):
        d = x[tiers] - x[et[:, k]]
        a = unitaire(x[et[:, 1]] - x[et[:, 0]])
        np.add.at(dirs, inv[:, k], unitaire(d - (d * a).sum(1, keepdims=True) * a))
    # les deux côtés d'une couture partagent la même direction
    su = c.soude[u]
    som = np.zeros((len(c.x), 3))
    np.add.at(som, su, dirs)
    dirs = unitaire(som[su])
    roule, suite = np.concatenate([np.zeros(len(u)), np.full(len(u), 0.3), np.full(len(u), 0.3 + profond)]), []
    for plan in plans:
        g = np.zeros((len(u), 2))
        for k in range(2):
            d, a = plan[tiers] - plan[et[:, k]], unitaire(plan[et[:, 1]] - plan[et[:, 0]])
            np.add.at(g, inv[:, k], unitaire(d - (d * a).sum(1, keepdims=True) * a))
        suite.append(np.tile(unitaire(g), (3, 1)) * roule[:, None])
    ep = max(c.epais * 1.4, 0.22)
    r0 = x[u]
    r1 = x[u] - q[u] * ep + dirs * 0.12
    r2 = x[u] - q[u] * ep * 1.15 + dirs * profond
    m = len(u)
    a, b = inv[:, 0], inv[:, 1]
    tri = np.concatenate([np.column_stack([b, a, a + m]), np.column_stack([b, a + m, b + m]), np.column_stack([b + m, a + m, a + 2 * m]), np.column_stack([b + m, a + 2 * m, b + 2 * m])])
    V = np.concatenate([r0, r1, r2])
    N = np.concatenate([unitaire(q[u] - dirs), unitaire(-q[u] - 0.6 * dirs), -q[u]])
    return V, N, np.concatenate([u, u, u]), tri, suite


# ---- rangement du dépliage ------------------------------------------------------------------------------------------
def aire_plane(p, t) -> np.ndarray:
    """Aire des triangles d'un plan."""
    a, b = p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]]
    return 0.5 * np.abs(a[:, 0] * b[:, 1] - a[:, 1] * b[:, 0])


def range_formes(ilots, W: int, H: int, marge: int = 4, cel: int = 8, essais: int = 9):
    """Emboîte des îlots selon leur vraie silhouette, pas selon leur rectangle : une main se glisse contre un front.

    `ilots` : (points (n, 2) partant de zéro, triangles) ; renvoie (échelle, pixels de chaque îlot).
    """
    import cv2
    w, h = W // cel, H // cel
    boites = np.array([p.max(0) for p, _ in ilots])
    aires = np.array([aire_plane(p, t).sum() for p, t in ilots])
    ordre = np.argsort(-aires - 0.35 * boites.prod(1))

    def silhouette(i, ech):
        p, t = ilots[i]
        q = p * ech + marge
        m = np.zeros((int((boites[i, 1] * ech + 2 * marge) // cel) + 1, int((boites[i, 0] * ech + 2 * marge) // cel) + 1), np.uint8)
        k = np.round(q / cel * 16 - 8).astype(np.int32)
        for s in t:
            cv2.fillConvexPoly(m, k[s], 1, cv2.LINE_8, 4)
        n = 2 * int(np.ceil(marge / cel)) + 1
        return cv2.dilate(m, np.ones((n, n), np.uint8))

    def place(ech):
        pris = np.zeros((h, w), np.float32)
        r_ = [None] * len(ilots)
        for i in ordre:
            m, meilleur = silhouette(i, ech), None
            for k in range(4):
                r = np.rot90(m, k)                              # vers la gauche, image comprise
                a, b = r.shape
                if a > h or b > w:
                    continue
                gene = cv2.filter2D(pris, cv2.CV_32F, r.astype(np.float32), anchor=(0, 0), borderType=cv2.BORDER_CONSTANT)[:h - a + 1, :w - b + 1]
                y, x = np.nonzero(gene < 0.5)
                if len(y):
                    j = int(np.argmin(y * 1000 + x))
                    note = (y[j] + a, y[j], x[j])
                    if meilleur is None or note < meilleur[0]:
                        meilleur = note, k, y[j], x[j], r
            if meilleur is None:
                return None
            _, k, y, x, r = meilleur
            pris[y:y + r.shape[0], x:x + r.shape[1]] = np.maximum(pris[y:y + r.shape[0], x:x + r.shape[1]], r)
            r_[i] = tourne(ilots[i][0] * ech + marge, (m.shape[1] * cel, m.shape[0] * cel), k) + [x * cel, y * cel]
        return r_

    haut = np.sqrt(0.92 * W * H / max(aires.sum(), 1e-9))
    bas, bon = 0.45 * haut, None
    for _ in range(essais):
        m = 0.5 * (bas + haut)
        r = place(m)
        if r is None:
            haut = m
        else:
            bas, bon = m, (m, r)
    if bon is None:
        raise ValueError("les îlots ne tiennent pas dans l'image")
    return bon


def tourne(d, boite, k) -> np.ndarray:
    """Coordonnées `d` d'un îlot de taille `boite` après `k` quarts de tour, comme `np.rot90` sur l'image."""
    x, y = d[:, 0], d[:, 1]
    return np.column_stack([(x, y), (y, boite[0] - x), (boite[0] - x, boite[1] - y), (boite[1] - y, x)][k])


def range_rectangles(tailles: np.ndarray, W: int, H: int, marge: int = 6, essais=26):
    """Place des rectangles (cm) dans W × H pixels : (px par cm, positions, tournés). Ligne d'horizon, du plus haut au plus bas."""
    def place(ech):
        cel = 4
        hor = np.zeros(W // cel, int)
        pos, tour = np.zeros((len(tailles), 2)), np.zeros(len(tailles), bool)
        r = np.ceil(tailles * ech).astype(int) + 2 * marge
        for i in np.argsort(-r.max(1) * 1000 - r.min(1)):
            meilleur = None
            for k in (0, 1):
                w, h = (r[i, 0], r[i, 1]) if k == 0 else (r[i, 1], r[i, 0])
                n = -(-w // cel)
                if n > len(hor):
                    continue
                m = np.lib.stride_tricks.sliding_window_view(hor, n).max(1)
                j = int(np.argmin(m))
                y = m[j]
                if y + h > H:
                    continue
                note = (y + h, h)
                if meilleur is None or note < meilleur[0]:
                    meilleur = note, j, y, k, n, h
            if meilleur is None:
                return None
            _, j, y, k, n, h = meilleur
            hor[j:j + n] = y + h
            pos[i], tour[i] = (j * cel + marge, y + marge), bool(k)
        return pos, tour
    bas, haut = 0.0, 2.0 * np.sqrt(W * H / max((tailles.prod(1)).sum(), 1e-6))
    bon = None
    for _ in range(essais):
        m = 0.5 * (bas + haut)
        r = place(m)
        if r is None:
            haut = m
        else:
            bas, bon = m, (m, *r)
    if bon is None:
        raise ValueError("rien ne tient dans l'atlas")
    return bon


@njit(cache=True)
def balaye(uv, t, W, H, debord):
    """Triangle et barycentriques de chaque pixel. uv en pixels, ligne 0 en haut."""
    tri = np.full((H, W), -1, np.int32)
    bar = np.zeros((H, W, 3), np.float32)
    dist = np.full((H, W), 1e9, np.float32)
    for k in range(len(t)):
        x0, y0 = uv[t[k, 0], 0] - 0.5, uv[t[k, 0], 1] - 0.5
        x1, y1 = uv[t[k, 1], 0] - 0.5, uv[t[k, 1], 1] - 0.5
        x2, y2 = uv[t[k, 2], 0] - 0.5, uv[t[k, 2], 1] - 0.5
        a = (x1 - x0) * (y2 - y0) - (x2 - x0) * (y1 - y0)
        if abs(a) < 1e-9:
            continue
        l0 = ((x2 - x1) ** 2 + (y2 - y1) ** 2) ** 0.5 / abs(a)
        l1 = ((x0 - x2) ** 2 + (y0 - y2) ** 2) ** 0.5 / abs(a)
        l2 = ((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5 / abs(a)
        for i in range(max(0, int(np.floor(min(y0, y1, y2) - debord))), min(H, int(np.ceil(max(y0, y1, y2) + debord)) + 1)):
            for j in range(max(0, int(np.floor(min(x0, x1, x2) - debord))), min(W, int(np.ceil(max(x0, x1, x2) + debord)) + 1)):
                b0 = ((x1 - j) * (y2 - i) - (x2 - j) * (y1 - i)) / a
                b1 = ((x2 - j) * (y0 - i) - (x0 - j) * (y2 - i)) / a
                b2 = 1.0 - b0 - b1
                e = max(0.0, -b0 / l0, -b1 / l1, -b2 / l2)
                if e <= debord and e < dist[i, j]:
                    dist[i, j] = e
                    tri[i, j] = k
                    if e > 0:                                  # hors du triangle : on reste sur son bord
                        b0, b1, b2 = max(b0, 0.0), max(b1, 0.0), max(b2, 0.0)
                        s = b0 + b1 + b2
                        b0, b1, b2 = b0 / s, b1 / s, b2 / s
                    bar[i, j, 0], bar[i, j, 1], bar[i, j, 2] = b0, b1, b2
    return tri, bar


def interpole(val, t, tri, bar, plein):
    """Valeurs de sommets interpolées aux pixels `plein`."""
    k, b = t[tri[plein]], bar[plein]
    v = val[k]
    return (v * (b if v.ndim == 2 else b[..., None])).sum(1)


def tangentes(x, n, uv, t):
    """Tangente par sommet (x, y, z, signe). uv : u à droite, v vers le haut."""
    e1, e2 = x[t[:, 1]] - x[t[:, 0]], x[t[:, 2]] - x[t[:, 0]]
    d1, d2 = uv[t[:, 1]] - uv[t[:, 0]], uv[t[:, 2]] - uv[t[:, 0]]
    det = d1[:, 0] * d2[:, 1] - d2[:, 0] * d1[:, 1]
    r = np.where(np.abs(det) < 1e-12, 0, 1 / np.where(np.abs(det) < 1e-12, 1, det))[:, None]
    T = unitaire((e1 * d2[:, 1:] - e2 * d1[:, 1:]) * r)
    B = unitaire((e2 * d1[:, :1] - e1 * d2[:, :1]) * r)
    st, sb = np.zeros_like(x), np.zeros_like(x)
    for k in range(3):
        a, b, c = x[t[:, k]], x[t[:, (k + 1) % 3]], x[t[:, (k + 2) % 3]]
        ang = np.arccos(np.clip((unitaire(b - a) * unitaire(c - a)).sum(1), -1, 1))[:, None]
        np.add.at(st, t[:, k], T * ang)
        np.add.at(sb, t[:, k], B * ang)
    T = unitaire(st - (st * n).sum(1, keepdims=True) * n)
    s = np.where((np.cross(n, T) * sb).sum(1) < 0, -1.0, 1.0)
    return np.column_stack([T, s])
