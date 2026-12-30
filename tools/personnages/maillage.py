"""Maillage simple (triangles, attributs par sommet) et outils de géométrie de l'atelier."""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np
from numba import njit, prange
from scipy.ndimage import map_coordinates, spline_filter

EPS = 0.02  # cm : pas des dérivées numériques sur les surfaces


@dataclass
class Maillage:
    v: np.ndarray
    t: np.ndarray
    att: dict[str, np.ndarray] = field(default_factory=dict)

    def __post_init__(self):
        self.v = np.asarray(self.v, dtype=np.float64)
        self.t = np.asarray(self.t, dtype=np.int64).reshape(-1, 3)

    def normales(self) -> np.ndarray:
        return normales_sommets(self.v, self.t)

    def copie(self) -> "Maillage":
        return Maillage(self.v.copy(), self.t.copy(), {k: a.copy() for k, a in self.att.items()})

    def nettoie(self) -> "Maillage":
        """Retire les triangles dégénérés puis les sommets orphelins."""
        t = self.t
        ok = (t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 0] != t[:, 2])
        t = t[ok]
        a = np.linalg.norm(np.cross(self.v[t[:, 1]] - self.v[t[:, 0]], self.v[t[:, 2]] - self.v[t[:, 0]]), axis=1)
        t = t[a > 1e-9]
        garde = np.unique(t)
        rang = np.full(len(self.v), -1)
        rang[garde] = np.arange(len(garde))
        return Maillage(self.v[garde], rang[t], {k: x[garde] for k, x in self.att.items()})


def fusionne(maillages: list[Maillage]) -> Maillage:
    cles = set(maillages[0].att)
    for m in maillages[1:]:
        cles &= set(m.att)
    v, t, base = [], [], 0
    for m in maillages:
        v.append(m.v)
        t.append(m.t + base)
        base += len(m.v)
    return Maillage(np.concatenate(v), np.concatenate(t),
                    {k: np.concatenate([m.att[k] for m in maillages]) for k in sorted(cles)})


def normales_sommets(v, t) -> np.ndarray:
    fn = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
    n = np.zeros_like(v)
    for k in range(3):
        for i in range(3):
            n[:, i] += np.bincount(t[:, k], fn[:, i], minlength=len(v))
    return n / np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)


def normales_soudees(v, t) -> np.ndarray:
    """Normales douces, communes aux sommets confondus (coutures d'UV, tubes fermés)."""
    cle = np.round(np.asarray(v) * 2000).astype(np.int64)
    _, inv = np.unique(cle, axis=0, return_inverse=True)
    inv = inv.ravel()
    n = normales_sommets(np.zeros((inv.max() + 1, 3)) + _premier(v, inv), inv[t])
    return n[inv]


def _premier(v, inv):
    r = np.zeros((inv.max() + 1, 3))
    r[inv] = v
    return r


def croix2(a, b):
    """Produit vectoriel plan (numpy ne l'accepte plus en deux dimensions)."""
    return a[..., 0] * b[..., 1] - a[..., 1] * b[..., 0]


def unitaire(a, axis=-1):
    a = np.asarray(a, dtype=np.float64)
    return a / np.maximum(np.linalg.norm(a, axis=axis, keepdims=True), 1e-12)


# ---- contours dans le plan (u, v), en centimètres --------------------------------------------
@njit(parallel=True, cache=True)
def _distance_polygone(p, a, b, s0):
    n, m = p.shape[0], a.shape[0]
    d = np.empty(n)
    proche = np.empty((n, 2))
    abscisse = np.empty(n)
    for i in prange(n):
        x, y = p[i, 0], p[i, 1]
        best, bx, by, bs, dedans = 1e18, 0.0, 0.0, 0.0, False
        for k in range(m):
            ax, ay, ex, ey = a[k, 0], a[k, 1], b[k, 0] - a[k, 0], b[k, 1] - a[k, 1]
            l2 = ex * ex + ey * ey
            q = 0.0 if l2 == 0 else ((x - ax) * ex + (y - ay) * ey) / l2
            q = min(1.0, max(0.0, q))
            cx, cy = ax + q * ex, ay + q * ey
            dd = (x - cx) ** 2 + (y - cy) ** 2
            if dd < best:
                best, bx, by, bs = dd, cx, cy, s0[k] + q * math.sqrt(l2)
            if (ay > y) != (b[k, 1] > y):
                if x < (b[k, 0] - ax) * (y - ay) / (b[k, 1] - ay) + ax:
                    dedans = not dedans
        r = math.sqrt(best)
        d[i] = r if dedans else -r
        proche[i, 0], proche[i, 1] = bx, by
        abscisse[i] = bs
    return d, proche, abscisse


@njit(cache=True)
def _segment_proche(x, y, a, b, k):
    ax, ay, ex, ey = a[k, 0], a[k, 1], b[k, 0] - a[k, 0], b[k, 1] - a[k, 1]
    l2 = ex * ex + ey * ey
    q = 0.0 if l2 == 0 else ((x - ax) * ex + (y - ay) * ey) / l2
    q = min(1.0, max(0.0, q))
    cx, cy = ax + q * ex, ay + q * ey
    return (x - cx) ** 2 + (y - cy) ** 2, cx, cy, q * math.sqrt(l2)


@njit(parallel=True, cache=True)
def _indices_grille(x0, y0, pas, nx, ny, a, b):
    """Segment le plus proche et distance signée en chaque nœud d'une grille."""
    seg = np.empty((nx, ny), dtype=np.int32)
    sd = np.empty((nx, ny), dtype=np.float32)
    m = a.shape[0]
    for i in prange(nx):
        for j in range(ny):
            x, y = x0 + i * pas, y0 + j * pas
            best, bk, dedans = 1e18, 0, False
            for k in range(m):
                dd, _, _, _ = _segment_proche(x, y, a, b, k)
                if dd < best:
                    best, bk = dd, k
                if (a[k, 1] > y) != (b[k, 1] > y):
                    if x < (b[k, 0] - a[k, 0]) * (y - a[k, 1]) / (b[k, 1] - a[k, 1]) + a[k, 0]:
                        dedans = not dedans
            seg[i, j] = bk
            sd[i, j] = math.sqrt(best) if dedans else -math.sqrt(best)
    return seg, sd


@njit(parallel=True, cache=True)
def _distance_grille(p, x0, y0, pas, seg, sd, a, b, s0, avant, apres):
    n = p.shape[0]
    d = np.empty(n)
    proche = np.empty((n, 2))
    abscisse = np.empty(n)
    nx, ny = seg.shape
    for i in prange(n):
        x, y = p[i, 0], p[i, 1]
        fx, fy = (x - x0) / pas, (y - y0) / pas
        ix, iy = int(math.floor(fx)), int(math.floor(fy))
        ix, iy = min(max(ix, 0), nx - 2), min(max(iy, 0), ny - 2)
        best, bx, by, bs, bk = 1e18, 0.0, 0.0, 0.0, 0
        for c in range(4):
            k0 = seg[ix + (c & 1), iy + (c >> 1)]
            k = avant[k0]
            for _ in range(3):
                dd, cx, cy, q = _segment_proche(x, y, a, b, k)
                if dd < best:
                    best, bx, by, bs, bk = dd, cx, cy, s0[k] + q, k
                k = apres[k]
        gx, gy = min(max(fx - ix, 0.0), 1.0), min(max(fy - iy, 0.0), 1.0)
        g = (sd[ix, iy] * (1 - gx) + sd[ix + 1, iy] * gx) * (1 - gy) + (sd[ix, iy + 1] * (1 - gx) + sd[ix + 1, iy + 1] * gx) * gy
        r = math.sqrt(best)
        if r < 1.5 * pas:
            g = (b[bk, 0] - a[bk, 0]) * (y - a[bk, 1]) - (b[bk, 1] - a[bk, 1]) * (x - a[bk, 0])
        d[i] = r if g >= 0 else -r
        proche[i, 0], proche[i, 1] = bx, by
        abscisse[i] = bs
    return d, proche, abscisse


class Contour:
    """Forme plane : un bord extérieur et des trous. Distance positive à l'intérieur de la matière."""

    def __init__(self, bord, trous=()):
        self.boucles = [np.asarray(bord, dtype=np.float64)] + [np.asarray(x, dtype=np.float64) for x in trous]
        self.boucles[0] = oriente(self.boucles[0], +1)
        self.boucles[1:] = [oriente(x, -1) for x in self.boucles[1:]]
        a = np.concatenate(self.boucles)
        b = np.concatenate([np.roll(x, -1, axis=0) for x in self.boucles])
        s0, c = [], 0.0
        for x in self.boucles:
            l = np.linalg.norm(np.roll(x, -1, axis=0) - x, axis=1)
            s0.append(c + np.concatenate([[0], np.cumsum(l)[:-1]]))
            c += l.sum()
        self._a, self._b, self._s0 = a, b, np.concatenate(s0)
        av, ap, k = [], [], 0
        for x in self.boucles:
            i = np.arange(len(x))
            av.append(k + (i - 1) % len(x))
            ap.append(k + (i + 1) % len(x))
            k += len(x)
        self._av, self._ap = np.concatenate(av), np.concatenate(ap)
        self._grille = None

    @property
    def boite(self):
        return self.boucles[0].min(0), self.boucles[0].max(0)

    def distance(self, u, v):
        """(distance signée, point du bord le plus proche, abscisse le long du bord)."""
        p = np.column_stack([np.ravel(u), np.ravel(v)]).astype(np.float64)
        if len(p) < 20000 and self._grille is None:
            return _distance_polygone(p, self._a, self._b, self._s0)
        if self._grille is None:
            m0, m1 = self.boite
            pas = max(0.08, float(np.max(m1 - m0)) / 700)
            x0, y0 = m0 - 4 * pas
            nx, ny = (np.ceil((m1 - m0) / pas).astype(int) + 9)
            self._grille = (x0, y0, pas, *_indices_grille(x0, y0, pas, int(nx), int(ny), self._a, self._b))
        return _distance_grille(p, *self._grille, self._a, self._b, self._s0, self._av, self._ap)


def oriente(p, sens):
    a = 0.5 * np.sum(p[:, 0] * np.roll(p[:, 1], -1) - np.roll(p[:, 0], -1) * p[:, 1])
    return p if a * sens > 0 else p[::-1]


def courbe(points, pas=0.25, ferme=True, tension=0.5):
    """Catmull-Rom centripète passant par les points, rééchantillonnée à pas constant."""
    p = np.asarray(points, dtype=np.float64)
    n = len(p)
    segs = n if ferme else n - 1
    sortie = []
    for i in range(segs):
        if ferme:
            p0, p1, p2, p3 = p[(i - 1) % n], p[i], p[(i + 1) % n], p[(i + 2) % n]
        else:
            p1, p2 = p[i], p[i + 1]
            p0 = p[i - 1] if i > 0 else 2 * p1 - p2
            p3 = p[i + 2] if i + 2 < n else 2 * p2 - p1
        k = max(2, int(math.ceil(np.linalg.norm(p2 - p1) / pas)) * 2)
        t = np.linspace(0, 1, k, endpoint=False)[:, None]
        m1, m2 = tension * (p2 - p0), tension * (p3 - p1)
        # tangentes bornées pour éviter les boucles quand les points sont inégalement espacés
        lim = 1.5 * np.linalg.norm(p2 - p1)
        m1 = m1 * min(1, lim / max(np.linalg.norm(m1), 1e-9))
        m2 = m2 * min(1, lim / max(np.linalg.norm(m2), 1e-9))
        h = (2 * t**3 - 3 * t**2 + 1) * p1 + (t**3 - 2 * t**2 + t) * m1 + (-2 * t**3 + 3 * t**2) * p2 + (t**3 - t**2) * m2
        sortie.append(h)
    if not ferme:
        sortie.append(p[-1:])
    return reechantillonne(np.concatenate(sortie), pas, ferme)


def reechantillonne(p, pas, ferme=True):
    p = np.asarray(p, dtype=np.float64)
    q = np.concatenate([p, p[:1]]) if ferme else p
    l = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))])
    n = max(3, int(round(l[-1] / pas)))
    s = np.linspace(0, l[-1], n + (0 if ferme else 1), endpoint=not ferme)
    return np.column_stack([np.interp(s, l, q[:, k]) for k in range(q.shape[1])])


def simplifie(p, tolerance, ferme=True):
    """Ramer-Douglas-Peucker."""
    p = np.asarray(p, dtype=np.float64)
    if ferme:
        i = int(np.argmin(p[:, 0]))
        p = np.roll(p, -i, axis=0)
        j = int(np.argmax(np.linalg.norm(p - p[0], axis=1)))
        a = simplifie(p[: j + 1], tolerance, False)
        b = simplifie(np.concatenate([p[j:], p[:1]]), tolerance, False)
        return np.concatenate([a[:-1], b[:-1]])
    garde = np.zeros(len(p), bool)
    garde[[0, -1]] = True
    pile = [(0, len(p) - 1)]
    while pile:
        a, b = pile.pop()
        if b <= a + 1:
            continue
        ab = p[b] - p[a]
        l = np.linalg.norm(ab)
        r = p[a + 1:b] - p[a]
        if l < 1e-12:
            d = np.linalg.norm(r, axis=1)
        elif p.shape[1] == 2:
            d = np.abs(ab[0] * r[:, 1] - ab[1] * r[:, 0]) / l
        else:
            d = np.linalg.norm(np.cross(np.broadcast_to(ab, r.shape), r), axis=1) / l
        k = int(np.argmax(d))
        if d[k] > tolerance:
            k += a + 1
            garde[k] = True
            pile += [(a, k), (k, b)]
    return p[garde]


# ---- surfaces paramétrées --------------------------------------------------------------------
class Surface:
    """Une surface lisse S(u, v). u et v sont proches de longueurs en centimètres."""

    def __init__(self, fonction, retourne=False):
        self.fonction = fonction
        self.signe = -1.0 if retourne else 1.0

    def P(self, u, v):
        return self.fonction(np.asarray(u, dtype=np.float64), np.asarray(v, dtype=np.float64))

    def repere(self, u, v):
        """Position, dérivées Su et Sv, normale."""
        u, v = np.asarray(u, dtype=np.float64), np.asarray(v, dtype=np.float64)
        p = self.P(u, v)
        su = (self.P(u + EPS, v) - self.P(u - EPS, v)) / (2 * EPS)
        sv = (self.P(u, v + EPS) - self.P(u, v - EPS)) / (2 * EPS)
        return p, su, sv, unitaire(np.cross(su, sv)) * self.signe


class SurfaceGrille(Surface):
    """Surface interpolée (spline cubique) sur une grille régulière de positions (nu, nv, 3)."""

    def __init__(self, grille, u0, v0, du, dv, retourne=False, ordre=3):
        g = np.asarray(grille, dtype=np.float64)
        self.grille, self.u0, self.v0, self.du, self.dv, self.ordre = g, u0, v0, du, dv, ordre
        self.coef = [spline_filter(g[..., k], order=ordre, mode="nearest") if ordre > 1 else g[..., k] for k in range(3)]
        super().__init__(self._evalue, retourne)

    def _evalue(self, u, v):
        c = np.stack([(np.ravel(u) - self.u0) / self.du, (np.ravel(v) - self.v0) / self.dv])
        lit = lambda x: np.stack([map_coordinates(k, x, order=self.ordre, mode="nearest", prefilter=False) for k in self.coef], -1)
        d = np.clip(c, 0, np.array(self.grille.shape[:2])[:, None] - 1.0)
        r = lit(d)
        # au-delà du bord, la surface continue tout droit : sans cela, elle s'arrête et n'a plus de normale
        for k in range(2):
            reste = c[k] - d[k]
            i = np.nonzero(reste)[0]
            if len(i):
                e = np.zeros((2, len(i)))
                e[k] = np.sign(reste[i]) * 0.25
                r[i] += (lit(d[:, i]) - lit(d[:, i] - e)) * (np.abs(reste[i]) / 0.25)[:, None]
        return r.reshape(np.shape(u) + (3,))


def grille(surface: Surface, bornes_u, bornes_v, pas=0.25) -> SurfaceGrille:
    """Échantillonne une surface coûteuse sur une grille pour l'évaluer ensuite très vite."""
    nu = max(4, int(math.ceil((bornes_u[1] - bornes_u[0]) / pas)) + 1)
    nv = max(4, int(math.ceil((bornes_v[1] - bornes_v[0]) / pas)) + 1)
    us, vs = np.linspace(*bornes_u, nu), np.linspace(*bornes_v, nv)
    uu, vv = np.meshgrid(us, vs, indexing="ij")
    p = surface.P(uu.ravel(), vv.ravel()).reshape(nu, nv, 3)
    return SurfaceGrille(p, us[0], vs[0], us[1] - us[0], vs[1] - vs[0], retourne=surface.signe < 0)


def interpole(x, noeuds):
    """Interpolation douce (PCHIP) d'une table [(x, y1, y2…)…]."""
    from scipy.interpolate import PchipInterpolator
    t = np.asarray(noeuds, dtype=np.float64)
    f = PchipInterpolator(t[:, 0], t[:, 1:], extrapolate=False)
    x = np.clip(np.asarray(x, dtype=np.float64), t[0, 0], t[-1, 0])
    r = f(x)
    return r[..., 0] if t.shape[1] == 2 else np.moveaxis(r, -1, 0)


# ---- balayage d'une section le long d'une courbe -----------------------------------------------
def reperes_paralleles(c, haut0):
    """Tangente, normale et binormale sans torsion parasite le long d'une polyligne."""
    c = np.asarray(c, dtype=np.float64)
    t = unitaire(np.gradient(c, axis=0))
    n = np.zeros_like(c)
    h = np.asarray(haut0, dtype=np.float64)
    n[0] = unitaire(h - (h @ t[0]) * t[0])
    for i in range(1, len(c)):
        a = n[i - 1] - (n[i - 1] @ t[i]) * t[i]
        n[i] = a / max(np.linalg.norm(a), 1e-9)
    return t, n, np.cross(t, n)


def tube_uv(c, rayons, cotes, haut0=(0, 0, 1), boucle=False, bouts=True, section=None):
    """Tube prêt à texturer : la couture est dédoublée, u suit la longueur, v le tour. Renvoie (v, t, uv)."""
    c = np.asarray(c, dtype=np.float64)
    if boucle:
        c = np.concatenate([c, c[:1]])
    n = len(c)
    r = np.asarray(rayons, dtype=np.float64)
    r = np.full((n, 2), float(r)) if r.ndim == 0 else (np.column_stack([r, r]) if r.ndim == 1 else r)
    if boucle:
        ext = np.concatenate([c[-2:-1], c, c[1:2]])
        tg = unitaire(ext[2:] - ext[:-2])
        a = np.zeros_like(c)
        h = np.asarray(haut0, float)
        for i in range(n):
            x = (h if i == 0 else a[i - 1])
            x = x - (x @ tg[i]) * tg[i]
            a[i] = x / max(np.linalg.norm(x), 1e-9)
        # rattrape la torsion accumulée pour que le tour se referme
        b = np.cross(tg, a)
        ec = math.atan2(a[-1] @ b[0], a[-1] @ a[0])
        k = -ec * np.arange(n) / (n - 1)
        a, b = np.cos(k)[:, None] * a + np.sin(k)[:, None] * b, np.cos(k)[:, None] * b - np.sin(k)[:, None] * a
    else:
        _, a, b = reperes_paralleles(c, haut0)
    w = np.linspace(0, 2 * np.pi, cotes + 1)
    sec = np.column_stack([np.cos(w), np.sin(w)]) if section is None else np.concatenate([section, section[:1]])
    k = len(sec)
    p = c[:, None] + a[:, None] * (sec[None, :, 0:1] * r[:, None, 0:1]) + b[:, None] * (sec[None, :, 1:2] * r[:, None, 1:2])
    i = np.arange(n * k).reshape(n, k)
    q = np.stack([i[:-1, :-1], i[:-1, 1:], i[1:, 1:], i[1:, :-1]], -1).reshape(-1, 4)
    v, t = p.reshape(-1, 3), np.concatenate([q[:, [0, 1, 2]], q[:, [0, 2, 3]]])
    l = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))])
    tour = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(sec, axis=0), axis=1))]) * r.mean()
    uv = np.stack(np.broadcast_arrays(l[:, None], tour[None]), -1).reshape(-1, 2)
    if bouts and not boucle:
        m = len(v)
        for g, (rang, sens) in enumerate(((0, -1), (n - 1, 1))):
            an = p[rang, :-1]
            v = np.concatenate([v, an, c[rang:rang + 1]])
            z = np.column_stack([sec[:-1, 0] * r[rang, 0], sec[:-1, 1] * r[rang, 1]]) * [1, sens]
            uv = np.concatenate([uv, z + [l[-1] + r.max() * (1.6 + 2.6 * g), r.max()], [[l[-1] + r.max() * (1.6 + 2.6 * g), r.max()]]])
            j = np.arange(k - 1)
            j2 = (j + 1) % (k - 1)
            f = np.column_stack([np.full(k - 1, m + k - 1), m + j, m + j2])
            t = np.concatenate([t, f if sens > 0 else f[:, ::-1]])
            m = len(v)
    return v, t, uv
