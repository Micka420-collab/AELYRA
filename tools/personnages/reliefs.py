"""Reliefs réutilisables : tôle battue, strates, rivets, entailles, fissures, frises interrompues."""
from __future__ import annotations

import numpy as np
from numba import njit, prange
from scipy.spatial import cKDTree

from .bruits import cellules, cretes, fbm, lisse


@njit(parallel=True, cache=True)
def _distance_segments(p, a, b, larg):
    """Distance normalisée au segment le plus proche ; largeur propre à chaque segment (pointue aux bouts)."""
    n, m = p.shape[0], a.shape[0]
    r = np.full(n, 1e9)
    lat = np.zeros(n)
    for i in prange(n):
        for k in range(m):
            ex, ey = b[k, 0] - a[k, 0], b[k, 1] - a[k, 1]
            l2 = ex * ex + ey * ey + 1e-12
            q = ((p[i, 0] - a[k, 0]) * ex + (p[i, 1] - a[k, 1]) * ey) / l2
            if q < 0 or q > 1:
                continue
            x = p[i, 0] - a[k, 0] - q * ex
            y = p[i, 1] - a[k, 1] - q * ey
            w = larg[k] * (1.0 - (2 * q - 1) ** 2) ** 0.5 + 1e-6
            d = (x * x + y * y) ** 0.5 / w
            if d < r[i]:
                r[i] = d
                lat[i] = (x * ey - y * ex) / (l2 ** 0.5) / w
    return r, lat


def tole_battue(p, force=1.0, graine=0):
    """Petites bosses de marteau et voile général, en centimètres."""
    f1, _, _ = cellules(p, 1.7, graine)
    return force * (0.035 * fbm(p, 7.0, 3, graine + 1) + 0.022 * (f1 ** 2 - 0.25) + 0.006 * fbm(p, 0.5, 3, graine + 2))


def strates(d, p, niveaux=((0.5, 0.05), (1.25, 0.06), (2.4, 0.05)), graine=0, trouble=1.0, marche=0.05):
    """Terrasses de fer feuilleté qui suivent le bord. Renvoie (hauteur, numéro de strate 0..1, bord de marche)."""
    q = d + trouble * (0.75 * fbm(p, 4.2, 3, graine) + 0.30 * cretes(p, 1.3, 3, graine + 5) + 0.05 * fbm(p, 0.25, 2, graine + 9))
    rong = 0.35 + 1.1 * np.clip(0.5 + 0.9 * fbm(p, 13.0, 2, graine + 3), 0, 1)
    h, rang, arete = np.zeros(len(d)), np.zeros(len(d)), np.zeros(len(d))
    for l, e in niveaux:
        x = q - l * rong
        h += e * lisse(x, 0, marche)
        rang += lisse(x, 0, marche)
        arete = np.maximum(arete, np.exp(-((x - marche) / (1.6 * marche)) ** 2))
    return h - sum(e for _, e in niveaux), rang / len(niveaux), arete


def rivets(u, v, centres, rayon=0.42, haut=0.20, graine=0):
    """Têtes de rivets rondes, une goutte d'irrégularité chacune. Renvoie (hauteur, masque, creux autour)."""
    c = np.asarray(centres, float)
    if len(c) == 0:
        z = np.zeros(np.size(u))
        return z, z, z
    d, k = cKDTree(c).query(np.column_stack([u, v]), distance_upper_bound=rayon * 3)
    ok = np.isfinite(d)
    k = np.where(ok, k, 0)
    rng = np.random.default_rng(graine)
    r = (rayon * rng.uniform(0.9, 1.1, len(c)))[k]
    x = np.where(ok, d / r, 9.0)
    h = np.where(x < 1, haut * np.sqrt(np.maximum(1 - x ** 2, 0)) ** 0.8, 0)
    creux = np.exp(-((x - 1.12) / 0.16) ** 2) * (x > 1.0)
    return h - 0.03 * creux, lisse(x, 1.02, 0.96), creux


def aligne(contour, retrait, pas, exclure=None, graine=0):
    """Positions régulières le long du bord, à `retrait` centimètres vers l'intérieur."""
    from .maillage import reechantillonne, unitaire
    b = contour.boucles[0]
    n = max(3, int(round(np.linalg.norm(np.diff(np.concatenate([b, b[:1]]), axis=0), axis=1).sum() / pas)))
    fin = reechantillonne(b, 0.1)
    tg = unitaire(np.roll(fin, -3, axis=0) - np.roll(fin, 3, axis=0))
    q = fin + retrait * np.column_stack([-tg[:, 1], tg[:, 0]])
    q = q[(np.arange(n) * len(q) / n).astype(int)]
    d, _, _ = contour.distance(q[:, 0], q[:, 1])
    q = q[d > 0.8 * retrait]
    if exclure is not None:
        q = q[~exclure(q[:, 0], q[:, 1])]
    return q


def entailles(u, v, boite, nombre, graine=0, longueur=(1.5, 7.0), largeur=(0.03, 0.11), angle=None):
    """Coups de lame : sillons en V à bourrelets. Renvoie (hauteur, masque du métal mis à nu)."""
    rng = np.random.default_rng(graine)
    (u0, v0), (u1, v1) = boite
    c = rng.uniform((u0, v0), (u1, v1), (nombre, 2))
    a = rng.uniform(0, np.pi, nombre) if angle is None else rng.normal(angle, 0.35, nombre)
    l = longueur[0] + (longueur[1] - longueur[0]) * rng.random(nombre) ** 2.2
    w = largeur[0] + (largeur[1] - largeur[0]) * rng.random(nombre) ** 2
    e = np.column_stack([np.cos(a), np.sin(a)]) * l[:, None] / 2
    x, _ = _distance_segments(np.column_stack([u, v]).astype(np.float64), c - e, c + e, w)
    h = -0.055 * np.clip(1 - x, 0, 1) + 0.016 * np.exp(-((x - 1.25) / 0.35) ** 2)
    return h, lisse(x, 1.25, 0.7)


@njit(parallel=True, cache=True)
def _distance_ligne(p, a, b, s0, larg_a, larg_b):
    n, m = p.shape[0], a.shape[0]
    d = np.full(n, 1e9)
    s = np.zeros(n)
    w = np.zeros(n)
    for i in prange(n):
        for k in range(m):
            ex, ey = b[k, 0] - a[k, 0], b[k, 1] - a[k, 1]
            l2 = ex * ex + ey * ey + 1e-12
            q = ((p[i, 0] - a[k, 0]) * ex + (p[i, 1] - a[k, 1]) * ey) / l2
            q = min(1.0, max(0.0, q))
            x = p[i, 0] - a[k, 0] - q * ex
            y = p[i, 1] - a[k, 1] - q * ey
            dd = (x * x + y * y) ** 0.5
            la = larg_a[k] + q * (larg_b[k] - larg_a[k])
            if dd - la < d[i]:
                d[i] = dd - la
                s[i] = s0[k] + q * l2 ** 0.5
                w[i] = la
    return d, s, w


class Fissure:
    """Réseau de lignes brisées ramifiées, tracé dans le plan (u, v) d'une plaque."""

    def __init__(self, traces):
        """`traces` : liste de (points (k, 2), largeur au début, largeur à la fin)."""
        a, b, s0, la, lb = [], [], [], [], []
        for pts, w0, w1 in traces:
            pts = np.asarray(pts, float)
            l = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))])
            w = w0 + (w1 - w0) * l / l[-1]
            a.append(pts[:-1]); b.append(pts[1:]); s0.append(l[:-1]); la.append(w[:-1]); lb.append(w[1:])
        self.d = [np.concatenate(x) for x in (a, b, s0, la, lb)]

    def distance(self, u, v):
        """Distance au bord de la fissure (négative dedans), abscisse, demi-largeur locale."""
        return _distance_ligne(np.column_stack([u, v]).astype(np.float64), *self.d)


def ligne_brisee(depart, arrivee, pas=1.0, ecart=0.45, graine=0):
    """Trajet irrégulier entre deux points, comme une cassure."""
    rng = np.random.default_rng(graine)
    a, b = np.asarray(depart, float), np.asarray(arrivee, float)
    n = max(2, int(np.linalg.norm(b - a) / pas))
    t = np.linspace(0, 1, n + 1)[:, None]
    p = a + (b - a) * t
    nrm = np.array([-(b - a)[1], (b - a)[0]]) / np.linalg.norm(b - a)
    dec = rng.normal(0, ecart, n + 1)
    dec[0] = 0
    dec = dec * np.where(np.arange(n + 1) == n, 0.4, 1)
    return p + dec[:, None] * nrm


def frise(s, w, periode=2.2, largeur=0.9, graine=0, lacunes=0.35):
    """Bande gravée d'Oréa : anneaux ouverts et traits qui s'interrompent. w = position en travers, centrée.

    Renvoie une profondeur de gravure entre 0 et 1.
    """
    k = np.floor(s / periode)
    x = (s / periode - k - 0.5) * periode
    alea = _alea(k, graine)
    r = largeur * 0.36
    ang = np.arctan2(w, x)
    ouverture = 0.55 + 0.5 * _alea(k, graine + 3)
    cap = (_alea(k, graine + 1) - 0.5) * 2 * np.pi
    ecart = np.abs(np.angle(np.exp(1j * (ang - cap))))
    anneau = np.exp(-((np.hypot(x, w) - r) / 0.055) ** 2) * lisse(ecart, ouverture * 0.55, ouverture * 0.75)
    trait = np.exp(-((np.abs(w) - largeur * 0.46) / 0.045) ** 2)
    coupe = lisse(np.abs(fbm(np.column_stack([s, np.zeros_like(s)]), 3.1, 2, graine + 7)), 0.03, 0.08)
    tiret = np.exp(-(w / 0.05) ** 2) * lisse(np.abs(x), r + 0.18, r + 0.26)
    g = np.maximum(anneau, np.maximum(trait * coupe, tiret))
    return g * np.where(alea < lacunes * 0.6, 0.0, 1.0)


def _alea(k, graine):
    x = np.sin(k * 127.1 + graine * 311.7) * 43758.5453
    return x - np.floor(x)
