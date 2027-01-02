"""Formes en centimètres, Z en haut. Une recette décrit l'objet une seule fois ; le niveau choisi fixe la finesse.

Le niveau « sculpture » est dense et porte tous les reliefs : il sert aux images et à la cuisson des textures.
Les niveaux 0 à 2 sont les maillages du jeu. Leur nombre de côtés n'est pas choisi à la main : il découle d'une
tolérance, l'écart maximal permis entre la facette et la vraie courbe. Les dépliages UV viennent de la formule de la
forme, donc ils sont identiques à tous les niveaux et une seule texture suffit.
"""
from __future__ import annotations

import math
from contextlib import contextmanager
from dataclasses import dataclass, field

import numpy as np

TAU = 2 * math.pi


# ---- niveaux ----------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Niveau:
    nom: str
    ecart: float          # écart permis, en part de la taille de l'objet
    relief: bool = False  # reliefs et menus détails présents
    mini: int = 3


NIVEAUX = {
    "sculpture": Niveau("sculpture", 0.00006, True, 12),
    "L0": Niveau("L0", 0.0016, False, 5),
    "L1": Niveau("L1", 0.0065, False, 4),
    "L2": Niveau("L2", 0.022, False, 3),
}
_etat = {"niveau": NIVEAUX["sculpture"], "taille": 10.0}


@contextmanager
def niveau(nom, taille=10.0, souple=1.0):
    """Travaille à un niveau donné. `souple` agrandit l'écart permis, pour qu'un petit objet tienne dans son budget."""
    avant = dict(_etat)
    _etat["niveau"], _etat["taille"], _etat["souple"] = NIVEAUX[nom], float(taille), 1.0 if NIVEAUX[nom].relief else float(souple)
    try:
        yield NIVEAUX[nom]
    finally:
        _etat.update(avant)


@contextmanager
def trapu(k):
    """Pour les icônes : raccourcit ce que les recettes mesurent avec `long`, sans déformer les ronds."""
    avant = _etat.get("trapu", 1.0)
    _etat["trapu"] = float(k)
    try:
        yield
    finally:
        _etat["trapu"] = avant


def long(x):
    """Longueur d'une lame ou d'un manche : entière dans le jeu, raccourcie sur l'icône."""
    return x * _etat.get("trapu", 1.0)


def icone():
    """Vrai pendant le dessin d'une icône raccourcie."""
    return long(1.0) < 1.0


def fin():
    """Vrai pour la version sculptée, qui porte les reliefs."""
    return _etat["niveau"].relief


def ecart():
    return _etat["niveau"].ecart * _etat["taille"] * _etat.get("souple", 1.0)


def cotes(rayon, mini=None, maxi=None):
    """Nombre de côtés d'un cercle pour rester sous l'écart permis."""
    e, m = ecart(), mini or _etat["niveau"].mini
    if rayon <= e:
        return max(3, m)
    n = math.ceil(math.pi / math.acos(max(-1.0, 1 - e / rayon)))
    if fin():
        n = min(max(n, 24), 420)
    n = max(m, n)
    return int(min(n, maxi) if maxi else n)


# ---- maillage ---------------------------------------------------------------------------------------------
@dataclass
class Maillage:
    """Sommets partagés, quadrilatères et triangles, UV en centimètres par coin, îlot par face."""
    v: np.ndarray
    q: np.ndarray = field(default_factory=lambda: np.zeros((0, 4), np.int32))
    t: np.ndarray = field(default_factory=lambda: np.zeros((0, 3), np.int32))
    uq: np.ndarray | None = None
    ut: np.ndarray | None = None
    iq: np.ndarray | None = None
    it: np.ndarray | None = None
    att: dict = field(default_factory=dict)
    vives: np.ndarray | None = None  # arêtes à garder vives (paires de sommets)

    def __post_init__(s):
        s.v = np.asarray(s.v, float).reshape(-1, 3)
        s.q = np.asarray(s.q, np.int32).reshape(-1, 4)
        s.t = np.asarray(s.t, np.int32).reshape(-1, 3)
        s.uq = np.zeros((len(s.q), 4, 2)) if s.uq is None else np.asarray(s.uq, float).reshape(-1, 4, 2)
        s.ut = np.zeros((len(s.t), 3, 2)) if s.ut is None else np.asarray(s.ut, float).reshape(-1, 3, 2)
        s.iq = np.zeros(len(s.q), np.int32) if s.iq is None else np.asarray(s.iq, np.int32)
        s.it = np.zeros(len(s.t), np.int32) if s.it is None else np.asarray(s.it, np.int32)

    @property
    def triangles(s):
        return len(s.t) + 2 * len(s.q)

    def tri(s):
        return np.concatenate([s.t, s.q[:, [0, 1, 2]], s.q[:, [0, 2, 3]]])

    def normales(s):
        t = s.tri()
        a, b, c = s.v[t[:, 0]], s.v[t[:, 1]], s.v[t[:, 2]]
        f = np.cross(b - a, c - a)
        n = np.zeros_like(s.v)
        for i in range(3):
            np.add.at(n, t[:, i], f)
        l = np.linalg.norm(n, axis=1, keepdims=True)
        return n / np.maximum(l, 1e-12)

    def copie(s):
        return Maillage(s.v.copy(), s.q.copy(), s.t.copy(), s.uq.copy(), s.ut.copy(), s.iq.copy(), s.it.copy(),
                        {k: a.copy() for k, a in s.att.items()}, None if s.vives is None else s.vives.copy())

    def gonfle(s, h):
        """Déplace chaque sommet le long de sa normale. `h` est un tableau ou une fonction des positions."""
        h = h(s.v) if callable(h) else h
        s.v = s.v + s.normales() * np.asarray(h, float).reshape(-1, 1)
        return s

    def bouge(s, dx=0.0, dy=0.0, dz=0.0):
        s.v = s.v + np.array([dx, dy, dz], float)
        return s

    def taille(s, k, centre=(0, 0, 0)):
        c = np.asarray(centre, float)
        s.v = (s.v - c) * np.asarray(k, float) + c
        if np.ndim(k) and np.prod(k) < 0:
            s.retourne()
        return s

    def tourne(s, axe, degres, centre=(0, 0, 0)):
        c = np.asarray(centre, float)
        s.v = (s.v - c) @ rotation(axe, degres).T + c
        return s

    def matrice(s, r, o=(0, 0, 0)):
        s.v = s.v @ np.asarray(r, float).T + np.asarray(o, float)
        return s

    def deforme(s, f):
        s.v = np.asarray(f(s.v), float)
        return s

    def retourne(s):
        s.q, s.uq = s.q[:, ::-1].copy(), s.uq[:, ::-1].copy()
        s.t, s.ut = s.t[:, ::-1].copy(), s.ut[:, ::-1].copy()
        return s

    def __add__(s, o):
        n, k = len(s.v), int(max([-1, *s.iq, *s.it])) + 1
        att = {}
        for c in set(s.att) | set(o.att):
            att[c] = np.concatenate([s.att.get(c, np.zeros(n)), o.att.get(c, np.zeros(len(o.v)))])
        vi = [x for x in (s.vives, None if o.vives is None else o.vives + n) if x is not None]
        return Maillage(np.concatenate([s.v, o.v]), np.concatenate([s.q, o.q + n]), np.concatenate([s.t, o.t + n]),
                        np.concatenate([s.uq, o.uq]), np.concatenate([s.ut, o.ut]),
                        np.concatenate([s.iq, o.iq + k]), np.concatenate([s.it, o.it + k]), att,
                        np.concatenate(vi) if vi else None)

    def bornes(s):
        return s.v.min(0), s.v.max(0)


def reunit(liste):
    liste = [m for m in liste if m is not None and len(m.v)]
    if not liste:   # tout est plus petit que l'écart permis à ce niveau
        return Maillage(np.zeros((0, 3)))
    r = liste[0]
    for m in liste[1:]:
        r = r + m
    return r


def rotation(axe, degres):
    a = {"x": (1, 0, 0), "y": (0, 1, 0), "z": (0, 0, 1)}.get(axe, axe) if isinstance(axe, str) else axe
    x, y, z = np.asarray(a, float) / np.linalg.norm(a)
    c, s = math.cos(math.radians(degres)), math.sin(math.radians(degres))
    k = 1 - c
    return np.array([[c + x * x * k, x * y * k - z * s, x * z * k + y * s],
                     [y * x * k + z * s, c + y * y * k, y * z * k - x * s],
                     [z * x * k - y * s, z * y * k + x * s, c + z * z * k]])


def vers(direction, haut=(0, 0, 1)):
    """Repère dont le Z suit `direction`."""
    z = np.asarray(direction, float)
    z = z / np.linalg.norm(z)
    h = np.asarray(haut, float)
    if abs(z @ h) > 0.98 * np.linalg.norm(h):
        h = np.array([1.0, 0, 0])
    x = np.cross(h, z)
    x /= np.linalg.norm(x)
    return np.stack([x, np.cross(z, x), z], 1)


# ---- courbes ----------------------------------------------------------------------------------------------
def _catmull(p, n):
    """Courbe souple qui passe par tous les points, en paramétrage centripète."""
    p = np.asarray(p, float)
    if len(p) == 2:
        return p[0] + (p[1] - p[0]) * np.linspace(0, 1, max(2, n))[:, None]
    a = np.concatenate([[2 * p[0] - p[1]], p, [2 * p[-1] - p[-2]]])
    d = np.maximum(np.linalg.norm(np.diff(a, axis=0), axis=1), 1e-9) ** 0.5
    k = np.concatenate([[0], np.cumsum(d)])
    x = np.linspace(k[1], k[-2], n)
    i = np.clip(np.searchsorted(k, x, "right") - 1, 1, len(a) - 3)
    x = x[:, None]
    k0, k1, k2, k3 = (k[i + j][:, None] for j in (-1, 0, 1, 2))
    p0, p1, p2, p3 = (a[i + j] for j in (-1, 0, 1, 2))
    a1 = (k1 - x) / (k1 - k0) * p0 + (x - k0) / (k1 - k0) * p1
    a2 = (k2 - x) / (k2 - k1) * p1 + (x - k1) / (k2 - k1) * p2
    a3 = (k3 - x) / (k3 - k2) * p2 + (x - k2) / (k3 - k2) * p3
    b1 = (k2 - x) / (k2 - k0) * a1 + (x - k0) / (k2 - k0) * a2
    b2 = (k3 - x) / (k3 - k1) * a2 + (x - k1) / (k3 - k1) * a3
    return (k2 - x) / (k2 - k1) * b1 + (x - k1) / (k2 - k1) * b2


def courbe(points, n=400, ferme=False):
    p = np.asarray(points, float)
    if ferme:
        k = 3
        q = np.concatenate([p[-k:], p, p[:k + 1]])
        c = _catmull(q, n * 4)
        d = lambda x: int(np.argmin(np.linalg.norm(c - x, axis=1)))
        a = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))])
        # la boucle va du premier point au même point, un tour plus loin
        t0 = d(p[0]) if d(p[0]) < len(c) / 2 else len(c) - 1 - d(p[0])
        i0 = int(np.argmin(np.linalg.norm(c[: len(c) // 2] - p[0], axis=1)))
        i1 = len(c) // 2 + int(np.argmin(np.linalg.norm(c[len(c) // 2:] - p[0], axis=1)))
        return reechantillonne(c[i0:i1 + 1], n + 1)[:-1]
    return reechantillonne(_catmull(p, max(n * 3, 60)), n)


def longueur(p):
    return np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])


def reechantillonne(p, n):
    s = longueur(p)
    x = np.linspace(0, s[-1], n)
    return np.stack([np.interp(x, s, p[:, i]) for i in range(p.shape[1])], 1)


def simplifie(p, tol):
    """Indices des points à garder pour que la ligne brisée reste à moins de `tol` de la courbe (Douglas-Peucker)."""
    p = np.asarray(p, float)
    garde = np.zeros(len(p), bool)
    garde[[0, -1]] = True
    pile = [(0, len(p) - 1)]
    while pile:
        a, b = pile.pop()
        if b - a < 2:
            continue
        d = p[b] - p[a]
        l = float(d @ d)
        w = p[a + 1:b] - p[a]
        u = np.clip(w @ d / l, 0, 1)[:, None] if l > 1e-18 else 0.0
        e = np.linalg.norm(w - u * d, axis=1)
        i = int(np.argmax(e))
        if e[i] > tol:
            i += a + 1
            garde[i] = True
            pile += [(a, i), (i, b)]
    return np.flatnonzero(garde)


def profil(points, pas=None):
    """Profil souple. Un point suivi de "v" fait un angle vif, sinon la courbe est lisse."""
    pts = [(float(p[0]), float(p[1])) for p in points]
    vif = [len(p) > 2 for p in points]
    pas = pas or (0.0045 if fin() else 0.003) * _etat["taille"]
    r, coin, a = [], [], 0
    for b in range(1, len(pts)):
        if vif[b] or b == len(pts) - 1:
            seg = np.array(pts[a:b + 1])
            l = np.linalg.norm(np.diff(seg, axis=0), axis=1).sum()
            c = reechantillonne(_catmull(seg, max(40, int(4 * l / pas))), max(3, int(l / pas) + 1))
            r.append(c if not r else c[1:])
            coin += [False] * (len(r[-1]) - 1) + [True]
            a = b
    coin = [True] + coin if len(coin) < sum(map(len, r)) else coin
    return np.concatenate(r), np.array(coin[: sum(map(len, r))])


# ---- tour -------------------------------------------------------------------------------------------------
def rond(t):
    return np.ones_like(t)


def poly(n, doux=0.12, phase=0.0):
    """Section à n pans aux arêtes adoucies."""
    def f(t):
        a = (t - phase) % (TAU / n) - math.pi / n
        plat = math.cos(math.pi / n) / np.cos(a)
        k = 1 - np.exp(-(np.maximum(math.pi / n - np.abs(a), 0) / max(doux, 1e-3)) ** 1.5)
        return plat * k + (1 - k) * (math.cos(math.pi / n) / math.cos(math.pi / n) * (1 - doux * 0.35))
    f.pans = n
    return f


def carre(n=5.0):
    """Section en super-ellipse : n = 2 fait un cercle, n = 6 presque un carré."""
    def f(t):
        return (np.abs(np.cos(t)) ** n + np.abs(np.sin(t)) ** n) ** (-1 / n)
    f.pans = 4
    return f


def _choix_angles(section, r):
    n = cotes(r)
    if getattr(section, "pans", 0):
        n = max(n, section.pans * (2 if not fin() else 60))
        n = int(math.ceil(n / section.pans) * section.pans)
    return n


def tour(points, section=None, relief=None, n=None, phase=0.0, ferme=False, uv=True, melange=None, vif=False):
    """Solide de révolution. `points` : (rayon, hauteur) de bas en haut, dehors puis dedans.

    `section(angle)` déforme le cercle ; `melange(hauteur)` dose cette déformation entre 0 (rond) et 1.
    `relief(angle, s, r, z)` ajoute une hauteur vers l'extérieur, seulement sur la version sculptée.
    """
    fine = None
    if relief is not None and fin() and not isinstance(points, tuple):           # un relief demande des facettes plus petites que lui
        q = np.array([(float(x[0]), float(x[1])) for x in points])
        l = float(np.linalg.norm(np.diff(q, axis=0), axis=1).sum())
        fine = max(0.045, math.sqrt(l * TAU * max(q[:, 0].mean(), 0.1) / 110000))
        fine = min(fine, 0.0045 * _etat["taille"])
    p, coin = profil(points, fine) if not isinstance(points, tuple) else points
    if fine:
        n = n or max(_choix_angles(section, p[:, 0].max()), min(900, int(TAU * p[:, 0].max() / fine)))
    s_ = longueur(p)
    if not fin():
        k = simplifie(p, ecart())
        k = np.union1d(k, np.flatnonzero(coin))
        p, coin, s_ = p[k], coin[k], s_[k]
    n = n or _choix_angles(section, p[:, 0].max())
    a = phase + np.arange(n) * TAU / n
    m = len(p)
    sec = section(a) if section else np.ones(n)
    k = np.ones(m) if melange is None else np.clip(melange(p[:, 1]), 0, 1)
    f = 1 + (sec[None] - 1) * k[:, None]
    r = p[:, :1] * f
    v = np.stack([r * np.cos(a), r * np.sin(a), np.repeat(p[:, 1:], n, 1)], -1)
    # faces
    j = np.arange(n)
    j1 = (j + 1) % n
    pole = p[:, 0] < 1e-7
    idx = np.arange(m * n).reshape(m, n)
    q, t, uq, ut, iq, it = [], [], [], [], [], []
    # îlots : une bande par morceau entre deux angles vifs, ou un disque quand le morceau est presque plat
    morceau = np.cumsum(np.concatenate([[0], coin[1:-1].astype(int)])) if m > 2 else np.zeros(m - 1, int)
    ilot = 0
    att_s = np.repeat(s_ / max(s_[-1], 1e-9), n)
    for b in range(int(morceau.max()) + 1 if m > 1 else 0):
        rg = np.flatnonzero(morceau == b)
        i0, i1 = rg[0], rg[-1] + 1
        dr, dz = abs(p[i1, 0] - p[i0, 0]), abs(p[i1, 1] - p[i0, 1])
        plat = dr > 1.4 * dz and min(p[i0, 0], p[i1, 0]) < 0.35 * max(p[i0, 0], p[i1, 0])
        rref = p[i0:i1 + 1, 0].max()
        if plat:
            centre = i0 if p[i0, 0] < p[i1, 0] else i1
            sens = np.sign(p[i1, 0] - p[i0, 0]) or 1
            ray = p[centre, 0] + np.abs(s_ - s_[centre])
            U = lambda i, jj: np.stack([ray[i] * np.cos(phase + jj * TAU / n), sens * ray[i] * np.sin(phase + jj * TAU / n)], -1)
        else:
            U = lambda i, jj: np.stack([jj * TAU / n * rref, np.broadcast_to(s_[i], np.shape(jj)).astype(float)], -1)
        for i in rg:
            jj = j.astype(float)
            c00, c01, c10, c11 = U(i, jj), U(i, jj + 1), U(i + 1, jj), U(i + 1, jj + 1)
            if pole[i] and pole[i + 1]:
                continue
            if pole[i]:
                t.append(np.stack([np.full(n, idx[i, 0]), idx[i + 1, j1], idx[i + 1, j]], 1)[:, ::-1])
                pt = c00 if plat else (c00 + c01) / 2
                ut.append(np.stack([pt, c11, c10], 1)[:, ::-1])
                it.append(np.full(n, ilot))
            elif pole[i + 1]:
                t.append(np.stack([idx[i, j], idx[i, j1], np.full(n, idx[i + 1, 0])], 1))
                pt = c10 if plat else (c10 + c11) / 2
                ut.append(np.stack([c00, c01, pt], 1))
                it.append(np.full(n, ilot))
            else:
                q.append(np.stack([idx[i, j], idx[i, j1], idx[i + 1, j1], idx[i + 1, j]], 1))
                uq.append(np.stack([c00, c01, c11, c10], 1))
                iq.append(np.full(n, ilot))
        ilot += 1
    M = _compacte(v.reshape(-1, 3), q, t, uq, ut, iq, it, {"s": att_s, "angle": np.tile(a, m)})
    if relief is not None and fin():
        ang, ss = M.att["angle"], M.att["s"] * s_[-1]
        M.gonfle(relief(ang, ss, np.hypot(M.v[:, 0], M.v[:, 1]), M.v[:, 2]))
    return M


def _compacte(v, q, t, uq, ut, iq, it, att):
    q = np.concatenate(q) if q else np.zeros((0, 4), int)
    t = np.concatenate(t) if t else np.zeros((0, 3), int)
    uq = np.concatenate(uq) if uq else np.zeros((0, 4, 2))
    ut = np.concatenate(ut) if ut else np.zeros((0, 3, 2))
    iq = np.concatenate(iq) if iq else np.zeros(0, int)
    it = np.concatenate(it) if it else np.zeros(0, int)
    util = np.zeros(len(v), bool)
    util[q.ravel()] = True
    util[t.ravel()] = True
    nv = np.cumsum(util) - 1
    return Maillage(v[util], nv[q], nv[t], uq, ut, iq, it, {k: a[util] for k, a in att.items()})


# ---- nappes et tubes --------------------------------------------------------------------------------------
def nappe(f, nu, nv, ferme_u=False, ferme_v=False, uv=None, att=None):
    """Surface paramétrée f(u, v) -> (…, 3), u et v entre 0 et 1. Les UV sont en centimètres."""
    u = np.linspace(0, 1, nu, endpoint=not ferme_u)
    w = np.linspace(0, 1, nv, endpoint=not ferme_v)
    U, V = np.meshgrid(u, w, indexing="ij")
    p = np.asarray(f(U, V), float)
    idx = np.arange(nu * nv).reshape(nu, nv)
    iu, iv = np.arange(nu if ferme_u else nu - 1), np.arange(nv if ferme_v else nv - 1)
    A, B = np.meshgrid(iu, iv, indexing="ij")
    A, B = A.ravel(), B.ravel()
    A1, B1 = (A + 1) % nu, (B + 1) % nv
    q = np.stack([idx[A, B], idx[A1, B], idx[A1, B1], idx[A, B1]], 1)
    if uv is None:
        lu = np.linalg.norm(np.diff(p, axis=0), axis=2).sum(0).max()
        lv = np.linalg.norm(np.diff(p, axis=1), axis=2).sum(1).max()
        uv = (lu, lv)
    du, dv = uv[0] / (nu if ferme_u else nu - 1), uv[1] / (nv if ferme_v else nv - 1)
    c = lambda a, b: np.stack([a * du, b * dv], -1)
    uq = np.stack([c(A, B), c(A + 1, B), c(A + 1, B + 1), c(A, B + 1)], 1)
    m = Maillage(p.reshape(-1, 3), q, uq=uq, att={"u": U.ravel(), "v": V.ravel()})
    for k, g in (att or {}).items():
        m.att[k] = np.asarray(g(U, V), float).ravel()
    return m


def epaissit(m, e, bord=True):
    """Donne une épaisseur à une nappe ouverte : dessus, dessous et tranche."""
    n = m.normales()
    haut = Maillage(m.v + n * e / 2, m.q, m.t, m.uq, m.ut, m.iq, m.it, dict(m.att))
    bas = Maillage(m.v - n * e / 2, m.q, m.t, m.uq, m.ut, m.iq, m.it, dict(m.att)).retourne()
    r = haut + bas
    if bord:
        t = np.concatenate([np.stack([m.q[:, i], m.q[:, (i + 1) % 4]], 1) for i in range(4)] +
                           [np.stack([m.t[:, i], m.t[:, (i + 1) % 3]], 1) for i in range(3)])
        cle = {tuple(x) for x in t.tolist()}
        bo = np.array([x for x in t.tolist() if (x[1], x[0]) not in cle], np.int32).reshape(-1, 2)
        if len(bo):
            k = len(m.v)
            l = np.linalg.norm(m.v[bo[:, 0]] - m.v[bo[:, 1]], axis=1)
            # met bout à bout les arêtes du bord pour une tranche continue
            suite, reste = _chaine(bo)
            pos = np.zeros(len(bo))
            x = 0.0
            for i in suite:
                pos[i] = x
                x += l[i]
            q = np.stack([bo[:, 1], bo[:, 0], bo[:, 0] + k, bo[:, 1] + k], 1)
            z = np.zeros(len(bo))
            uq = np.stack([np.stack([pos + l, z + e], 1), np.stack([pos, z + e], 1), np.stack([pos, z], 1), np.stack([pos + l, z], 1)], 1)
            r.q = np.concatenate([r.q, q])
            r.uq = np.concatenate([r.uq, uq])
            r.iq = np.concatenate([r.iq, np.full(len(q), int(max([-1, *r.iq, *r.it])) + 1)])
    return r


def _chaine(bo):
    apres = {int(a): i for i, (a, b) in enumerate(bo)}
    vu, suite = np.zeros(len(bo), bool), []
    for d in range(len(bo)):
        i = d
        while not vu[i]:
            vu[i] = True
            suite.append(i)
            i = apres.get(int(bo[i, 1]), i)
    return suite, None


def reperes(c, ferme=False, haut=(0, 0, 1)):
    """Tangente, normale et binormale sans vrille le long d'une courbe."""
    c = np.asarray(c, float)
    t = np.roll(c, -1, 0) - np.roll(c, 1, 0) if ferme else np.gradient(c, axis=0)
    t /= np.maximum(np.linalg.norm(t, axis=1, keepdims=True), 1e-12)
    n = np.zeros_like(c)
    h = np.asarray(haut, float)
    if abs(t[0] @ h) > 0.95:
        h = np.array([1.0, 0.2, 0])
    n[0] = h - (h @ t[0]) * t[0]
    n[0] /= np.linalg.norm(n[0])
    for i in range(1, len(c)):
        x = n[i - 1] - (n[i - 1] @ t[i]) * t[i]
        n[i] = x / max(np.linalg.norm(x), 1e-12)
    if ferme:  # répartit l'angle de fermeture
        x = n[-1] - (n[-1] @ t[0]) * t[0]
        x /= max(np.linalg.norm(x), 1e-12)
        b = np.cross(t[0], n[0])
        d = math.atan2(x @ b, x @ n[0])
        a = -d * np.arange(len(c)) / len(c)
        bb = np.cross(t, n)
        n = n * np.cos(a)[:, None] + bb * np.sin(a)[:, None]
    return t, n, np.cross(t, n)


def tube(chemin, rayon, n=None, ferme=False, bouts=True, section=None, haut=(0, 0, 1), aplati=1.0, tol=None, vrille=0.0):
    """Tube le long d'une courbe. `rayon` : nombre, ou fonction de la position entre 0 et 1."""
    c = np.asarray(chemin, float)
    x = longueur(np.concatenate([c, c[:1]]) if ferme else c)
    L = x[-1]
    x = x[: len(c)] / max(L, 1e-9)
    R = np.asarray(rayon(x) if callable(rayon) else np.full(len(c), float(rayon)), float) * np.ones(len(c))
    if not fin():
        k = simplifie(np.column_stack([c, R]) if not ferme else np.concatenate([np.column_stack([c, R]), np.column_stack([c, R])[:1]]),
                      tol or max(ecart(), R.max() * 0.10))
        k = k[k < len(c)]
        if ferme and len(k) < 5:
            k = np.linspace(0, len(c), 6, endpoint=False).astype(int)
        c, x, R = c[k], x[k], R[k]
    n = n or cotes(R.max(), maxi=48 if fin() else None)
    t, a, b = reperes(c, ferme, haut)
    th = np.arange(n) * TAU / n
    sec = section(th) if section else np.ones(n)
    vr = vrille * TAU * x
    co, si = np.cos(th[None] + vr[:, None]), np.sin(th[None] + vr[:, None])
    p = c[:, None] + (a[:, None] * co[..., None] + b[:, None] * si[..., None] * aplati) * (R[:, None] * sec[None])[..., None]
    m = len(c)
    idx = np.arange(m * n).reshape(m, n)
    I, J = np.meshgrid(np.arange(m if ferme else m - 1), np.arange(n), indexing="ij")
    I, J = I.ravel(), J.ravel()
    I1, J1 = (I + 1) % m, (J + 1) % n
    q = np.stack([idx[I, J], idx[I, J1], idx[I1, J1], idx[I1, J]], 1)
    lx = np.concatenate([x * L, [L]])
    per = TAU * R.max()
    c_ = lambda i, j: np.stack([lx[i], j * per / n], -1)
    uq = np.stack([c_(I, J), c_(I, J + 1), c_(I + 1, J + 1), c_(I + 1, J)], 1)
    v = p.reshape(-1, 3)
    att = {"long": np.repeat(x * L, n), "tour": np.tile(th, m)}
    tt, ut, it = np.zeros((0, 3), int), np.zeros((0, 3, 2)), np.zeros(0, int)
    if bouts and not ferme:
        v = np.concatenate([v, c[:1], c[-1:]])
        att = {"long": np.concatenate([att["long"], [0, L]]), "tour": np.concatenate([att["tour"], [0, 0]])}
        j, j1 = np.arange(n), (np.arange(n) + 1) % n
        tt = np.concatenate([np.stack([np.full(n, m * n), idx[0, j1], idx[0, j]], 1), np.stack([np.full(n, m * n + 1), idx[-1, j], idx[-1, j1]], 1)])
        d = lambda r, j: np.stack([r * np.cos(j * TAU / n), r * np.sin(j * TAU / n)], -1)
        z = np.zeros((n, 2))
        ut = np.concatenate([np.stack([z, d(R[0], j + 1.0), d(R[0], j + 0.0)], 1), np.stack([z, d(R[-1], j + 0.0), d(R[-1], j + 1.0)], 1)])
        it = np.concatenate([np.full(n, 1), np.full(n, 2)])
    return Maillage(v, q, tt, uq, ut, np.zeros(len(q), int), it, att)


def corde(chemin, rayon, brins=3, pas=None, ferme=False, poils=0.0, graine=0, haut=(0, 0, 1)):
    """Corde torsadée. La version du jeu est un tube simple ; les brins et les poils passent dans la normale."""
    c = np.asarray(chemin, float)
    if not fin():
        return tube(c, rayon, ferme=ferme, haut=haut)
    pas = pas or rayon * 5.2
    L = longueur(np.concatenate([c, c[:1]]) if ferme else c)[-1]
    k = max(24, int(L / (rayon * 0.16)))
    c = reechantillonne(np.concatenate([c, c[:1]]) if ferme else c, k + (1 if ferme else 0))
    if ferme:
        c = c[:-1]
    t, a, b = reperes(c, ferme, haut)
    tours = max(1, round(L / pas)) if ferme else L / pas
    x = np.arange(len(c)) / (len(c) if ferme else len(c) - 1)
    r = []
    rb = rayon * (0.56 if brins == 3 else 0.62 if brins == 2 else 0.46)
    for i in range(brins):
        ph = TAU * (i / brins + x * tours)
        d = (rayon - rb) * 1.03
        ci = c + d * (np.cos(ph)[:, None] * a + np.sin(ph)[:, None] * b)
        m = tube(ci, rb, n=14, ferme=ferme, haut=haut)
        m.att["brin"] = np.full(len(m.v), i / brins)
        r.append(m)
    if poils > 0:
        g = np.random.default_rng(graine)
        for _ in range(int(poils * L / rayon)):
            i = int(g.integers(3, len(c) - 3))
            an = g.uniform(0, TAU)
            d = np.cos(an) * a[i] + np.sin(an) * b[i]
            l = rayon * g.uniform(0.8, 2.6)
            s = np.linspace(0, 1, 7)[:, None]
            f = t[i] * g.choice([-1, 1])
            o = np.cross(d, f) * g.uniform(-0.7, 0.7)
            pts = c[i] + d * rayon * 0.85 + s * l * (f * 0.75 + d * g.uniform(0.2, 0.7)) + s ** 2 * l * (o - d * 0.25)
            m = tube(pts, lambda y: rayon * 0.045 * (1 - 0.7 * y), n=5)
            m.att["brin"] = np.full(len(m.v), g.uniform())
            r.append(m)
    return reunit(r)


# ---- solides ----------------------------------------------------------------------------------------------
def boule(rayon=1.0, relief=None, centre=(0, 0, 0), densite=1.0):
    """Ellipsoïde. `rayon` : nombre ou trois demi-axes."""
    r = np.ones(3) * np.asarray(rayon, float)
    pts = [(math.sin(a), -math.cos(a)) for a in np.linspace(0, math.pi, 25)]
    pts[0], pts[-1] = (0.0, -1.0), (0.0, 1.0)
    g = r.max()
    if fin():
        k = max(12, int(min(160, 60 * densite * (g / _etat["taille"] * 6) ** 0.5)))
        a = np.linspace(0, math.pi, k)
        p = np.stack([np.sin(a), -np.cos(a)], 1)
        p[0], p[-1] = (0, -1), (0, 1)
        m = tour((p, np.isin(np.arange(k), [0, k - 1])), n=2 * k)
    else:
        n = max(cotes(g), 5)
        k = max(3, n // 2 + 1)
        a = np.linspace(0, math.pi, k)
        p = np.stack([np.sin(a), -np.cos(a)], 1)
        p[0], p[-1] = (0, -1), (0, 1)
        m = tour((p, np.isin(np.arange(k), [0, k - 1])), n=n)
    m.v = m.v * r
    m.uq, m.ut = m.uq * g, m.ut * g
    if relief is not None and fin():
        m.gonfle(relief)
    return m.bouge(*centre)


def pave(dim, chanfrein=0.0, div=None, relief=None):
    """Pavé centré, arêtes adoucies, un îlot par face."""
    d = np.asarray(dim, float) / 2
    c = min(chanfrein, d.min() * 0.95)
    r = []
    pas = 0.02 * _etat["taille"]
    for ax in range(3):
        for s in (-1, 1):
            u, w = (ax + 1) % 3, (ax + 2) % 3
            if fin():
                nu, nv = (max(4, min(120, int(2 * d[k] / pas))) for k in (u, w))
            else:
                nu = nv = (2 if c <= ecart() else 4)
            gu = np.linspace(-1, 1, nu)
            gv = np.linspace(-1, 1, nv)
            if not fin() and c > ecart():
                gu, gv = (np.array([-1, -1 + c / d[k], 1 - c / d[k], 1]) for k in (u, w))
            U, V = np.meshgrid(gu, gv, indexing="ij")
            p = np.zeros(U.shape + (3,))
            p[..., ax], p[..., u], p[..., w] = s * d[ax], U * d[u], V * d[w]
            i = np.arange(U.size).reshape(U.shape)
            q = np.stack([i[:-1, :-1], i[1:, :-1], i[1:, 1:], i[:-1, 1:]], -1).reshape(-1, 4)
            uv = np.stack([U * d[u], V * d[w]], -1).reshape(-1, 2)
            m = Maillage(p.reshape(-1, 3), q, uq=uv[q])
            r.append(m if s > 0 else m.retourne())
    m = soude(reunit(r), 1e-6)
    if c > 0:  # arrondi : distance au pavé intérieur
        i = np.clip(m.v, -(d - c), d - c)
        n = m.v - i
        l = np.linalg.norm(n, axis=1, keepdims=True)
        m.v = np.where(l > 1e-9, i + n / np.maximum(l, 1e-9) * c, m.v)
    if relief is not None and fin():
        m.gonfle(relief)
    return m


def soude(m, tol=1e-5):
    """Fusionne les sommets confondus, sans toucher aux UV."""
    k = np.round(m.v / tol).astype(np.int64)
    _, i, inv = np.unique(k, axis=0, return_index=True, return_inverse=True)
    inv = inv.ravel()
    return Maillage(m.v[i], inv[m.q], inv[m.t], m.uq, m.ut, m.iq, m.it, {c: a[i] for c, a in m.att.items()})


def projette(m, axe=2):
    """UV par projection le long d'un axe, dessus et dessous séparés."""
    a, b = [i for i in range(3) if i != axe]
    n = m.normales()
    for F, U, I in ((m.q, "uq", "iq"), (m.t, "ut", "it")):
        if len(F):
            w = m.v[F]
            s = n[F][:, :, axe].mean(1) < 0
            u = np.stack([w[..., a], w[..., b]], -1)
            u[s, :, 0] *= -1
            setattr(m, U, u)
            setattr(m, I, s.astype(np.int32))
    return m


def eclat(rayon=1.0, graine=0, faces=14, etire=(1, 1, 1), chanfrein=0.04):
    """Éclat de roche ou de cristal : enveloppe convexe de points tirés au hasard, une face par plan."""
    from scipy.spatial import ConvexHull
    g = np.random.default_rng(graine)
    p = g.normal(size=(faces, 3))
    p = p / np.linalg.norm(p, axis=1, keepdims=True) * g.uniform(0.72, 1.0, (faces, 1)) * rayon * np.asarray(etire)
    return depuis_enveloppe(p, chanfrein * rayon)


def depuis_enveloppe(p, chanfrein=0.0):
    from scipy.spatial import ConvexHull
    h = ConvexHull(p)
    c = p[h.vertices].mean(0)
    r = []
    for s, e in zip(h.simplices, h.equations):
        a, b, d = p[s]
        if np.dot(np.cross(b - a, d - a), e[:3]) < 0:
            b, d = d, b
        x = b - a
        lx = np.linalg.norm(x)
        x = x / lx
        y = np.cross(e[:3], x)
        uv = np.array([[0, 0], [lx, 0], [(d - a) @ x, (d - a) @ y]])
        r.append(Maillage(np.array([a, b, d]), t=[[0, 1, 2]], ut=uv[None]))
    return reunit(r)


def seme(n, graine, tirage, essais=60, distance=0.0):
    """Tire n positions séparées d'au moins `distance`."""
    g = np.random.default_rng(graine)
    r = []
    for _ in range(n * essais):
        p = np.asarray(tirage(g), float)
        if all(np.linalg.norm(p - q) > distance for q in r):
            r.append(p)
            if len(r) == n:
                break
    return np.array(r)
