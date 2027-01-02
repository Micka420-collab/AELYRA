"""Sculpture par volumes de distance : on compose des formes, une grille creuse les évalue, la surface en est extraite.

Une forme est une fonction `f(p)` : points (n, 3) en centimètres -> distance approchée, négative dans la matière.
Elle n'a pas besoin d'être exacte : il suffit que son signe soit juste et que sa pente reste de l'ordre de un.
"""
from __future__ import annotations

import math
import os
from concurrent.futures import ThreadPoolExecutor

import numba
import numpy as np
from numba import njit, prange

from personnages.maillage import Maillage, courbe, reperes_paralleles, unitaire


# ---- volumes simples -----------------------------------------------------------------------------------------
def _local(p, c, m):
    """Coordonnées de p dans le repère d'origine c dont les axes sont les colonnes de m."""
    q = p - np.asarray(c, float)
    return q if m is None else q @ np.asarray(m, float)


def boule(p, c, r):
    return np.linalg.norm(p - np.asarray(c, float), axis=1) - r


def ellipsoide(p, c, rayons, m=None):
    r = np.asarray(rayons, float)
    q = _local(p, c, m)
    k0 = np.linalg.norm(q / r, axis=1)
    k1 = np.linalg.norm(q / (r * r), axis=1)
    return np.where(k1 > 1e-9, k0 * (k0 - 1.0) / np.maximum(k1, 1e-9), -r.min())


def capsule(p, a, b, ra, rb=None):
    """Segment épaissi dont le rayon passe de `ra` à `rb`."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    rb = ra if rb is None else rb
    e = b - a
    t = np.clip((p - a) @ e / max(e @ e, 1e-12), 0, 1)
    return np.linalg.norm(p - a - t[:, None] * e, axis=1) - (ra + (rb - ra) * t)


def pave(p, c, demi, arrondi=0.0, m=None):
    q = np.abs(_local(p, c, m)) - (np.asarray(demi, float) - arrondi)
    return np.linalg.norm(np.maximum(q, 0), axis=1) + np.minimum(q.max(1), 0) - arrondi


def tore(p, c, axe, grand, petit):
    a = unitaire(axe)
    q = p - np.asarray(c, float)
    h = q @ a
    return np.hypot(np.linalg.norm(q - h[:, None] * a, axis=1) - grand, h) - petit


def demi_espace(p, o, n):
    """Matière du côté opposé à la normale n."""
    return (p - np.asarray(o, float)) @ unitaire(n)


# ---- combinaisons --------------------------------------------------------------------------------------------
def fond(a, b, k=0.0):
    """Union ; `k` est la largeur du congé, en centimètres."""
    if k <= 0:
        return np.minimum(a, b)
    h = np.maximum(k - np.abs(a - b), 0) / k
    return np.minimum(a, b) - h * h * k * 0.25


def coupe(a, b, k=0.0):
    """Intersection, arête adoucie sur `k` centimètres."""
    return -fond(-a, -b, k)


def retire(a, b, k=0.0):
    """Enlève b de a."""
    return -fond(-a, b, k)


def autour(p, centre, rayon, f):
    """Évalue f seulement dans une boule. Dehors, la distance à la boule suffit : elle ne dépasse jamais la vraie."""
    d = np.linalg.norm(p - np.asarray(centre, float), axis=1) - rayon
    m = d < 0
    r = d + 1.0
    if m.any():
        r[m] = np.minimum(f(p[m]), 1.0 + np.maximum(r[m], 0))
    return r


def reunit(formes, k=0.0):
    r = formes[0]
    for x in formes[1:]:
        r = fond(r, x, k)
    return r


# ---- membre le long d'une ligne -----------------------------------------------------------------------------
@njit(parallel=True, cache=True)
def _proche_ligne(p, c, s0):
    """Segment le plus proche de chaque point : (indice, position 0..1 sur le segment)."""
    n, m = p.shape[0], c.shape[0] - 1
    k = np.empty(n, np.int64)
    q = np.empty(n)
    for i in prange(n):
        mieux = 1e300
        for j in range(m):
            ex, ey, ez = c[j + 1, 0] - c[j, 0], c[j + 1, 1] - c[j, 1], c[j + 1, 2] - c[j, 2]
            x, y, z = p[i, 0] - c[j, 0], p[i, 1] - c[j, 1], p[i, 2] - c[j, 2]
            t = (x * ex + y * ey + z * ez) / (ex * ex + ey * ey + ez * ez)
            t = min(1.0, max(0.0, t))
            d = (x - t * ex) ** 2 + (y - t * ey) ** 2 + (z - t * ez) ** 2
            if d < mieux:
                mieux, k[i], q[i] = d, j, t
    return k, q


class Axe:
    """Ligne moyenne d'un membre. Situe tout point par son abscisse, son écart vers le côté et vers le dos."""

    def __init__(self, points, dos=(0, 0, 1), pas=0.2, tendu=False):
        # un pas large dessine des facettes sur un membre courbe : à 0,2 cm, l'angle entre deux segments ne se voit plus
        p = np.asarray(points, float)
        self.c = np.concatenate([np.linspace(a, b, max(2, int(np.linalg.norm(b - a) / pas) + 1))[:-1] for a, b in zip(p, p[1:])] + [p[-1:]]) \
            if tendu else courbe(p, pas, ferme=False)
        self.t, self.dos, cote = reperes_paralleles(self.c, dos)
        self.cote = -cote                                   # main droite : t vers l'avant, côté à gauche, dos en haut
        self.s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(self.c, axis=0), axis=1))])
        self.long = float(self.s[-1])

    def situe(self, p):
        """(abscisse 0..1, écart côté, écart dos, dépassement au bout, distance à la ligne)."""
        k, q = _proche_ligne(np.ascontiguousarray(p, np.float64), self.c, self.s)
        mel = lambda x: x[k] + q[:, None] * (x[k + 1] - x[k])
        e = p - mel(self.c)
        t, d = unitaire(mel(self.t)), unitaire(mel(self.dos))
        return ((self.s[k] + q * (self.s[k + 1] - self.s[k])) / self.long, (e * unitaire(mel(self.cote))).sum(1), (e * d).sum(1), (e * t).sum(1),
                np.linalg.norm(e, axis=1))

    def point(self, a, cote=0.0, dos=0.0):
        """Point du membre à l'abscisse a (0..1), décalé vers le côté et vers le dos."""
        a = np.asarray(a, float)
        l = lambda x: np.stack([np.interp(a * self.long, self.s, x[:, i]) for i in range(3)], -1)
        return l(self.c) + np.asarray(cote)[..., None] * unitaire(l(self.cote)) + np.asarray(dos)[..., None] * unitaire(l(self.dos))


def ovale(phi, cote, dos, n=2.0):
    """Rayon polaire d'une section ovale ou carrée ; phi = 0 vers le côté, 90 degrés vers le dos."""
    return (np.abs(np.cos(phi) / cote) ** n + np.abs(np.sin(phi) / dos) ** n) ** (-1.0 / n)


def section(x, y, a, b, n=2.0):
    """Distance à une section ovale ou carrée de demi-axes a et b. Reste juste pour une lame très plate, au contraire d'`ovale`."""
    u, w = np.abs(x) / a, np.abs(y) / b
    m = np.maximum(np.maximum(u, w), 1e-9)
    g = np.maximum(m * ((u / m) ** n + (w / m) ** n) ** (1.0 / n), 1e-9)
    k = np.hypot((u / g) ** (n - 1) / a, (w / g) ** (n - 1) / b)
    return np.maximum((g - 1.0) / np.maximum(k, 1e-9), -np.minimum(a, b))


def membre(p, axe: Axe, rayon):
    """Volume enroulé autour d'une ligne. `rayon(a, phi)` : centimètres, à l'abscisse a et à l'angle phi."""
    a, c, d, _, r = axe.situe(p)
    return r - rayon(a, np.arctan2(d, c))


# ---- grille creuse et extraction ----------------------------------------------------------------------------
BLOC = 8


@njit(cache=True)
def _sommets(g, blocs, idx, lim):
    """Un sommet par case traversée, à la moyenne des passages par zéro de ses douze arêtes."""
    nx, ny, nz = g.shape
    v = np.empty((lim, 3), np.float64)
    n = 0
    for b in range(len(blocs)):
        for i in range(blocs[b, 0], min(blocs[b, 0] + BLOC, nx - 1)):
            for j in range(blocs[b, 1], min(blocs[b, 1] + BLOC, ny - 1)):
                for k in range(blocs[b, 2], min(blocs[b, 2] + BLOC, nz - 1)):
                    s = 0
                    for c in range(8):
                        s += g[i + (c & 1), j + ((c >> 1) & 1), k + (c >> 2)] < 0
                    if s == 0 or s == 8:
                        continue
                    x = y = z = 0.0
                    m = 0
                    for c in range(8):
                        a0, a1, a2 = c & 1, (c >> 1) & 1, c >> 2
                        fa = g[i + a0, j + a1, k + a2]
                        for d in range(3):
                            if (c >> d) & 1:
                                continue
                            e0, e1, e2 = a0 + (d == 0), a1 + (d == 1), a2 + (d == 2)
                            fb = g[i + e0, j + e1, k + e2]
                            if (fa < 0) == (fb < 0):
                                continue
                            t = fa / (fa - fb)
                            x += a0 + t * (e0 - a0)
                            y += a1 + t * (e1 - a1)
                            z += a2 + t * (e2 - a2)
                            m += 1
                    if n >= lim:
                        return v, -1
                    v[n, 0], v[n, 1], v[n, 2] = i + x / m, j + y / m, k + z / m
                    idx[i, j, k] = n
                    n += 1
    return v[:n], n


@njit(cache=True)
def _faces(g, blocs, idx, lim):
    """Quatre cases autour de chaque arête traversée font une face, tournée vers le dehors."""
    nx, ny, nz = g.shape
    q = np.empty((lim, 4), np.int64)
    n = 0
    for b in range(len(blocs)):
        for i in range(max(blocs[b, 0], 1), min(blocs[b, 0] + BLOC, nx - 1)):
            for j in range(max(blocs[b, 1], 1), min(blocs[b, 1] + BLOC, ny - 1)):
                for k in range(max(blocs[b, 2], 1), min(blocs[b, 2] + BLOC, nz - 1)):
                    a = g[i, j, k] < 0
                    for d in range(3):
                        if a == (g[i + (d == 0), j + (d == 1), k + (d == 2)] < 0):
                            continue
                        if d == 0:
                            f = (idx[i, j - 1, k - 1], idx[i, j, k - 1], idx[i, j, k], idx[i, j - 1, k])
                        elif d == 1:
                            f = (idx[i - 1, j, k - 1], idx[i - 1, j, k], idx[i, j, k], idx[i, j, k - 1])
                        else:
                            f = (idx[i - 1, j - 1, k], idx[i, j - 1, k], idx[i, j, k], idx[i - 1, j, k])
                        if min(f) < 0:
                            return q, -1
                        for c in range(4):
                            q[n, c] = f[c] if a else f[3 - c]
                        n += 1
    return q[:n], n


@njit(parallel=True)
def _eveil(n):
    s = 0
    for i in prange(n):
        s += i
    return s


def _fils() -> int:
    """Nombre de fils utilisables. Sans OpenMP ni TBB, numba interdit les appels simultanés : on reste sur un seul."""
    global _NB_FILS
    if _NB_FILS is None:
        _eveil(8)
        _NB_FILS = min(8, os.cpu_count() or 1) if numba.threading_layer() in ("omp", "tbb") else 1
    return _NB_FILS


_NB_FILS = None


def _seul(a):
    numba.set_num_threads(1)
    return np.asarray(a[0](a[1]), float)


def _par_lots(f, p, lot=50_000):
    """Évalue la forme par petits lots, en parallèle. Le résultat ne dépend ni du nombre de fils ni de leur ordre."""
    lots = [(f, p[i:i + lot]) for i in range(0, max(len(p), 1), lot)]
    if len(lots) < 2 or _fils() == 1:
        return np.concatenate([np.asarray(g(q), float) for g, q in lots])
    with ThreadPoolExecutor(_fils()) as ex:
        return np.concatenate(list(ex.map(_seul, lots)))


def releve(f, p, e=0.02):
    """Valeur et gradient de la forme par différences en tétraèdre : quatre évaluations par point."""
    s = np.array([(1, -1, -1), (-1, -1, 1), (-1, 1, -1), (1, 1, 1)], float)
    x = _par_lots(f, (p[None] + e * s[:, None]).reshape(-1, 3)).reshape(4, -1)
    return x.mean(0), (s.T @ x).T / (4 * e)


def pente(f, p, e=0.02):
    return releve(f, p, e)[1]


class SurfaceOuverte(RuntimeError):
    """La surface est sortie des blocs évalués : la pente de la forme dépasse la majoration annoncée."""


def extrait(f, bas, haut, pas=0.3, pente_max=1.8, recale=2, detend=1) -> Maillage:
    """Surface f = 0 dans la boîte [bas, haut], à `pas` centimètres, puis ramenée exactement sur la forme.

    Seuls les blocs que la surface peut traverser sont évalués en entier ; `pente_max` majore la pente de f. Si elle
    est trop basse, la surface sort des blocs : on recommence avec une majoration plus large, jamais avec un trou.
    """
    for k in range(4):
        try:
            return _extrait(f, bas, haut, pas, pente_max * 1.7 ** k, recale, detend)
        except SurfaceOuverte:
            if k == 3:
                raise


def _extrait(f, bas, haut, pas, pente_max, recale, detend) -> Maillage:
    """Une passe de `extrait`.
    """
    bas, haut = np.asarray(bas, float), np.asarray(haut, float)
    nb = np.ceil((haut - bas) / (pas * BLOC)).astype(int)
    if np.prod((nb * BLOC).astype(float)) > 2.5e8:
        raise ValueError("grille trop fine pour cette boîte")
    cote = pas * BLOC
    nb = nb + nb % 2
    # deux étages : un bloc double loin de la surface est écarté d'un coup, avec ses huit moitiés
    marge = lambda c: pente_max * (c * math.sqrt(3) / 2 + pas)
    grille = lambda n: np.stack(np.meshgrid(*[np.arange(k) for k in n], indexing="ij"), -1).reshape(-1, 3)
    gros = _par_lots(f, bas + (grille(nb // 2) + 0.5) * 2 * cote).reshape(nb // 2)
    etale = lambda x, k: np.repeat(np.repeat(np.repeat(x, k, 0), k, 1), k, 2)
    d = etale(gros, 2).ravel()
    ib = grille(nb)
    m = np.abs(d) < marge(2 * cote)
    d[m] = _par_lots(f, bas + (ib[m] + 0.5) * cote)
    # la moitié de la diagonale d'un bloc, plus une case : une surface voisine doit avoir ses huit coins
    pres = m & (np.abs(d) < marge(cote))
    n = nb * BLOC
    g = np.empty(n, np.float32)
    g[:] = etale(d.reshape(nb), BLOC)
    blocs = ib[pres] * BLOC
    if len(blocs) == 0:
        raise ValueError("aucune surface dans la boîte")
    o = np.stack(np.meshgrid(*[np.arange(BLOC)] * 3, indexing="ij"), -1).reshape(-1, 3)
    for i in range(0, len(blocs), 700):
        k = (blocs[i:i + 700, None] + o).reshape(-1, 3)
        g[k[:, 0], k[:, 1], k[:, 2]] = _par_lots(f, bas + k * pas)
    if not np.isfinite(g).all():
        raise ValueError("la forme rend des valeurs qui ne sont pas des nombres")
    g[g == 0] = 1e-6
    if (g[0] < 0).any() or (g[-1] < 0).any() or (g[:, 0] < 0).any() or (g[:, -1] < 0).any() or (g[:, :, 0] < 0).any() or (g[:, :, -1] < 0).any():
        raise ValueError("la forme touche le bord de la boîte")
    idx = np.full(n, -1, np.int32)
    lim = len(blocs) * 200 + 1000
    v, k = _sommets(g, blocs, idx, lim)
    while k < 0:
        lim *= 2
        idx[:] = -1
        v, k = _sommets(g, blocs, idx, lim)
    q, m = _faces(g, blocs, idx, 4 * len(v) + 16)
    if m < 0:
        raise SurfaceOuverte("surface ouverte : `pente_max` est trop faible pour cette forme")
    v = bas + v * pas
    v = ramene(f, v, recale, pas)
    for _ in range(detend):
        v = ramene(f, _detend(v, q), 2, pas)
    return Maillage(v, triangule(v, q))


def ramene(f, v, tours=3, pas=0.3):
    """Fait glisser chaque point sur la surface, le long de la pente, sans jamais bouger de plus d'une demi-case."""
    for _ in range(tours):
        d, g = releve(f, v, 0.03 * pas)
        l2 = np.maximum((g * g).sum(1), 0.04)
        e = -(d / l2)[:, None] * g
        l = np.linalg.norm(e, axis=1, keepdims=True)
        v = v + e * np.minimum(1, 0.5 * pas / np.maximum(l, 1e-12))
    return v


def touche(f, o, d, portee=60.0, tours=80):
    """Avance chaque rayon (origine o, direction d) jusqu'à la forme. Renvoie (points, trouvé)."""
    o, d = np.atleast_2d(np.asarray(o, float)), unitaire(np.atleast_2d(np.asarray(d, float)))
    t = np.zeros(len(o))
    for _ in range(tours):
        x = np.asarray(f(o + t[:, None] * d), float)
        t = t + np.clip(x, -0.5, 4.0) * 0.6
    p = o + t[:, None] * d
    return p, (np.abs(f(p)) < 0.02) & (t >= 0) & (t <= portee)


def affine(f, detail=None, borne=0.35, tours=3):
    """Relief au pixel d'une pièce sculptée : la forme exacte d'abord, retrouvée le long de la normale, puis son détail fin.

    `detail(P, N, att)` renvoie (hauteur en centimètres, masques), comme tout relief d'une pièce organique.
    """
    def relief(P, N, att):
        h = np.zeros(len(P))
        e = 0.004
        for _ in range(tours):
            a = _par_lots(f, np.concatenate([P + (h - e)[:, None] * N, P + (h + e)[:, None] * N]))
            a, b = a[:len(P)], a[len(P):]
            pente_ = (b - a) / (2 * e)
            ok = pente_ > 0.15                                      # de biais, on garde la surface déjà trouvée
            h = np.clip(np.where(ok, h - 0.5 * (a + b) / np.where(ok, pente_, 1), h), -borne, borne)
        if detail is None:
            return h, {}
        x, masques = detail(P + h[:, None] * N, N, att)
        return h + x, masques
    return relief


def _detend(v, q, force=0.5):
    """Répartit les sommets sur la surface : chacun va vers le milieu de ses voisins, sans quitter le plan tangent."""
    n = len(v)
    a = np.concatenate([q[:, [i, (i + 1) % 4]] for i in range(4)])
    s = np.stack([np.bincount(a[:, 0], v[a[:, 1], k], minlength=n) for k in range(3)], -1)
    m = s / np.maximum(np.bincount(a[:, 0], minlength=n), 1)[:, None] - v
    fn = np.cross(v[q[:, 2]] - v[q[:, 0]], v[q[:, 3]] - v[q[:, 1]])
    nn = unitaire(np.stack([sum(np.bincount(q[:, c], fn[:, k], minlength=n) for c in range(4)) for k in range(3)], -1))
    return v + force * (m - (m * nn).sum(1)[:, None] * nn)


def triangule(v, q):
    """Coupe chaque quadrilatère par sa diagonale la plus courte."""
    a = np.linalg.norm(v[q[:, 0]] - v[q[:, 2]], axis=1) <= np.linalg.norm(v[q[:, 1]] - v[q[:, 3]], axis=1)
    t = np.where(a[:, None], q[:, [0, 1, 2, 0, 2, 3]], q[:, [1, 2, 3, 1, 3, 0]]).reshape(-1, 3)
    p = v[t]
    return t[np.linalg.norm(np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]), axis=1) > 1e-10]
