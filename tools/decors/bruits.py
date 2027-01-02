"""Bruits plans, périodiques et déterministes, compilés avec numba.

Une planche de matière se répète dans le jeu : chaque bruit se referme donc sur lui-même, au pixel près, dans le
sens de la longueur (u) et, si on le demande, dans celui de la largeur (v). Une même graine redonne la même image.
"""
from __future__ import annotations

import math

import numpy as np
from numba import njit, prange


@njit(cache=True, inline="always")
def _melange(h):
    h = np.uint32(h)
    h ^= h >> np.uint32(16)
    h = np.uint32(h * np.uint32(0x7FEB352D))
    h ^= h >> np.uint32(15)
    h = np.uint32(h * np.uint32(0x846CA68B))
    return np.uint32(h ^ (h >> np.uint32(16)))


@njit(cache=True, inline="always")
def _hache(i, j, g):
    h = np.uint32((i * 73856093) & 0xFFFFFFFF) ^ np.uint32((j * 19349663) & 0xFFFFFFFF) ^ np.uint32((g * 2654435761) & 0xFFFFFFFF)
    return _melange(h)


@njit(cache=True, inline="always")
def _u01(h):
    return (int(h) & 0xFFFFFF) / 16777215.0


@njit(cache=True, inline="always")
def _grad(h, x, y):
    a = (int(h) & 1023) * (2.0 * math.pi / 1024.0)
    return math.cos(a) * x + math.sin(a) * y


@njit(cache=True, inline="always")
def _doux(t):
    return t * t * t * (t * (t * 6.0 - 15.0) + 10.0)


@njit(cache=True)
def _perlin(x, y, pu, pv, g):
    fx, fy = math.floor(x), math.floor(y)
    i, j = int(fx), int(fy)
    x -= fx
    y -= fy
    i1, j1 = i + 1, j + 1
    if pu > 0:
        i, i1 = i % pu, i1 % pu
    if pv > 0:
        j, j1 = j % pv, j1 % pv
    u, v = _doux(x), _doux(y)
    a = _grad(_hache(i, j, g), x, y)
    b = _grad(_hache(i1, j, g), x - 1, y)
    c = _grad(_hache(i, j1, g), x, y - 1)
    d = _grad(_hache(i1, j1, g), x - 1, y - 1)
    p = a + u * (b - a)
    return 1.5 * (p + v * (c + u * (d - c) - p))


@njit(parallel=True, cache=True)
def _fbm(U, V, pu, pv, octaves, gain, graine, crete):
    h, w = U.shape
    r = np.empty((h, w), np.float32)
    for i in prange(h):
        for j in range(w):
            a, s, t, f = 1.0, 0.0, 0.0, 1
            x, y = float(U[i, j]), float(V[i, j])
            for o in range(octaves):
                b = _perlin(x * f, y * f, pu * f, pv * f, graine + 101 * o)
                if crete:
                    b = 1.0 - 2.0 * abs(b)
                s += a * b
                t += a
                a *= gain
                f *= 2
            r[i, j] = s / t
    return r


@njit(parallel=True, cache=True)
def _cellules(U, V, pu, pv, graine, gigue):
    h, w = U.shape
    f1, f2, ident = np.empty((h, w), np.float32), np.empty((h, w), np.float32), np.empty((h, w), np.float32)
    for i in prange(h):
        for j in range(w):
            x, y = float(U[i, j]), float(V[i, j])
            ix, iy = int(math.floor(x)), int(math.floor(y))
            d1, d2, c1 = 1e9, 1e9, 0.0
            for a in range(-1, 2):
                for b in range(-1, 2):
                    p, q = ix + a, iy + b
                    k = _hache(p % pu if pu > 0 else p, q % pv if pv > 0 else q, graine)
                    k2 = _melange(k)
                    dx = p + 0.5 + gigue * (_u01(k) - 0.5) - x
                    dy = q + 0.5 + gigue * (_u01(k2) - 0.5) - y
                    d = dx * dx + dy * dy
                    if d < d1:
                        d2, d1, c1 = d1, d, _u01(_melange(k2))
                    elif d < d2:
                        d2 = d
            f1[i, j], f2[i, j], ident[i, j] = math.sqrt(d1), math.sqrt(d2), c1
    return f1, f2, ident


class Toile:
    """Un rectangle de matière : `l` mètres de long (u, qui se répète) sur `h` mètres de haut (v)."""

    def __init__(self, l: float, h: float, densite: float, ferme_v: bool = False, graine: int = 0):
        self.l, self.h, self.densite, self.ferme_v, self.graine = l, h, densite, ferme_v, graine
        self.nx, self.ny = max(4, round(l * densite)), max(4, round(h * densite))
        x = (np.arange(self.nx, dtype=np.float32) + 0.5) * (l / self.nx)
        y = (np.arange(self.ny, dtype=np.float32) + 0.5) * (h / self.ny)
        self.x, self.y = np.meshgrid(x, y)

    def _axes(self, motif, x, y):
        """Convertit des mètres en cases de bruit ; le nombre de cases sur la longueur est entier, donc la bande se referme."""
        mu, mv = (motif, motif) if np.isscalar(motif) else motif
        pu = max(1, round(self.l / mu))
        pv = max(1, round(self.h / mv)) if self.ferme_v else 0
        ku, kv = pu / self.l, (pv / self.h if self.ferme_v else 1.0 / mv)
        x, y = self.x if x is None else x, self.y if y is None else y
        return (np.ascontiguousarray(x * ku, np.float32), np.ascontiguousarray(y * kv, np.float32), pu, pv)

    def fbm(self, motif, octaves=4, graine=0, gain=0.5, x=None, y=None):
        """Bruit fractal, environ dans [-1, 1]. `motif` : taille du plus gros motif en mètres, ou (longueur, largeur)."""
        u, v, pu, pv = self._axes(motif, x, y)
        return _fbm(u, v, pu, pv, octaves, gain, self.graine * 7919 + graine, False)

    def cretes(self, motif, octaves=4, graine=0, gain=0.5, x=None, y=None):
        u, v, pu, pv = self._axes(motif, x, y)
        return _fbm(u, v, pu, pv, octaves, gain, self.graine * 7919 + graine, True)

    def cellules(self, motif, graine=0, gigue=0.95, x=None, y=None):
        """Pavage de Voronoï : (distance au germe, distance au second, identifiant de case)."""
        u, v, pu, pv = self._axes(motif, x, y)
        return _cellules(u, v, pu, pv, self.graine * 7919 + graine, gigue)

    def bord(self):
        """Distance en mètres au bord long le plus proche."""
        return np.minimum(self.y, self.h - self.y)


def lisse(x, a, b):
    """Passage doux de 0 à 1 entre a et b (a > b : descente)."""
    t = np.clip((np.asarray(x, np.float32) - a) / (b - a), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def mele(a, b, t):
    """Mélange linéaire ; `t` peut être une image face à des couleurs."""
    t = np.asarray(t, np.float32)
    a, b = np.asarray(a, np.float32), np.asarray(b, np.float32)
    if t.ndim == 2 and (a.ndim == 3 or b.ndim == 3 or a.ndim == 1 or b.ndim == 1) and not (a.ndim == 2 and b.ndim == 2):
        t = t[..., None]
    return a + (b - a) * t
