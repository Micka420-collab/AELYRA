"""Bruits procéduraux 3D compilés avec numba.

Tout l'atelier s'appuie sur ces fonctions : elles sont déterministes, donc une même graine
redonne exactement le même personnage.
"""
from __future__ import annotations

import math

import numpy as np
from numba import njit, prange


@njit(cache=True, inline="always")
def _melange(h: np.uint32) -> np.uint32:
    h ^= h >> np.uint32(16)
    h = np.uint32(h * np.uint32(0x7FEB352D))
    h ^= h >> np.uint32(15)
    h = np.uint32(h * np.uint32(0x846CA68B))
    h ^= h >> np.uint32(16)
    return h


@njit(cache=True, inline="always")
def _hache(ix: int, iy: int, iz: int, graine: int) -> np.uint32:
    h = np.uint32((ix * 73856093) & 0xFFFFFFFF)
    h ^= np.uint32((iy * 19349663) & 0xFFFFFFFF)
    h ^= np.uint32((iz * 83492791) & 0xFFFFFFFF)
    h ^= np.uint32((graine * 2654435761) & 0xFFFFFFFF)
    return _melange(h)


@njit(cache=True, inline="always")
def _grad(h: np.uint32, x: float, y: float, z: float) -> float:
    c = int(h) & 15
    u = x if c < 8 else y
    v = y if c < 4 else (x if c == 12 or c == 14 else z)
    return (u if (c & 1) == 0 else -u) + (v if (c & 2) == 0 else -v)


@njit(cache=True, inline="always")
def _doux(t: float) -> float:
    return t * t * t * (t * (t * 6.0 - 15.0) + 10.0)


@njit(cache=True)
def _perlin(x: float, y: float, z: float, graine: int) -> float:
    fx, fy, fz = math.floor(x), math.floor(y), math.floor(z)
    ix, iy, iz = int(fx), int(fy), int(fz)
    x -= fx
    y -= fy
    z -= fz
    u, v, w = _doux(x), _doux(y), _doux(z)
    n000 = _grad(_hache(ix, iy, iz, graine), x, y, z)
    n100 = _grad(_hache(ix + 1, iy, iz, graine), x - 1, y, z)
    n010 = _grad(_hache(ix, iy + 1, iz, graine), x, y - 1, z)
    n110 = _grad(_hache(ix + 1, iy + 1, iz, graine), x - 1, y - 1, z)
    n001 = _grad(_hache(ix, iy, iz + 1, graine), x, y, z - 1)
    n101 = _grad(_hache(ix + 1, iy, iz + 1, graine), x - 1, y, z - 1)
    n011 = _grad(_hache(ix, iy + 1, iz + 1, graine), x, y - 1, z - 1)
    n111 = _grad(_hache(ix + 1, iy + 1, iz + 1, graine), x - 1, y - 1, z - 1)
    a = n000 + u * (n100 - n000)
    b = n010 + u * (n110 - n010)
    c = n001 + u * (n101 - n001)
    d = n011 + u * (n111 - n011)
    e = a + v * (b - a)
    f = c + v * (d - c)
    return e + w * (f - e)


@njit(parallel=True, cache=True)
def _fbm(p, octaves, lacune, gain, graine, crete):
    n = p.shape[0]
    r = np.empty(n, dtype=np.float32)
    for i in prange(n):
        x, y, z = p[i, 0], p[i, 1], p[i, 2]
        a, s, t = 1.0, 0.0, 0.0
        for o in range(octaves):
            v = _perlin(x, y, z, graine + o * 101)
            if crete:
                v = 1.0 - 2.0 * abs(v)
            s += a * v
            t += a
            a *= gain
            x = x * lacune + 17.13
            y = y * lacune - 9.71
            z = z * lacune + 4.37
        r[i] = s / t
    return r


@njit(parallel=True, cache=True)
def _cellules(p, graine, gigue):
    """Distances aux deux germes les plus proches et numéro de cellule."""
    n = p.shape[0]
    f1 = np.empty(n, dtype=np.float32)
    f2 = np.empty(n, dtype=np.float32)
    ident = np.empty(n, dtype=np.float32)
    for i in prange(n):
        x, y, z = p[i, 0], p[i, 1], p[i, 2]
        ix, iy, iz = int(math.floor(x)), int(math.floor(y)), int(math.floor(z))
        d1, d2, c1 = 1e9, 1e9, 0.0
        for a in range(-1, 2):
            for b in range(-1, 2):
                for c in range(-1, 2):
                    h = _hache(ix + a, iy + b, iz + c, graine)
                    gx = (int(h) & 1023) / 1023.0
                    gy = ((int(h) >> 10) & 1023) / 1023.0
                    gz = ((int(h) >> 20) & 1023) / 1023.0
                    dx = ix + a + 0.5 + gigue * (gx - 0.5) - x
                    dy = iy + b + 0.5 + gigue * (gy - 0.5) - y
                    dz = iz + c + 0.5 + gigue * (gz - 0.5) - z
                    d = dx * dx + dy * dy + dz * dz
                    if d < d1:
                        d2 = d1
                        d1 = d
                        c1 = (int(_melange(h)) & 65535) / 65535.0
                    elif d < d2:
                        d2 = d
        f1[i] = math.sqrt(d1)
        f2[i] = math.sqrt(d2)
        ident[i] = c1
    return f1, f2, ident


def _points(p, echelle):
    p = np.asarray(p, dtype=np.float64)
    if p.ndim != 2 or p.shape[1] not in (2, 3):
        raise ValueError("les points doivent être un tableau (n, 2) ou (n, 3)")
    if p.shape[1] == 2:
        p = np.column_stack([p, np.zeros(len(p))])
    return np.ascontiguousarray(p / np.asarray(echelle, dtype=np.float64))


def fbm(p, echelle=1.0, octaves=4, graine=0, gain=0.5, lacune=2.03):
    """Bruit fractal, environ dans [-1, 1]. `echelle` est la taille du plus gros motif."""
    return _fbm(_points(p, echelle), octaves, lacune, gain, graine, False)


def cretes(p, echelle=1.0, octaves=4, graine=0, gain=0.5, lacune=2.03):
    """Bruit à crêtes vives : roche, cendre feuilletée, plis cassés."""
    return _fbm(_points(p, echelle), octaves, lacune, gain, graine, True)


def cellules(p, echelle=1.0, graine=0, gigue=0.95):
    """Pavage de Voronoï : renvoie (f1, f2, identifiant) avec des distances en unités de cellule."""
    return _cellules(_points(p, echelle), graine, gigue)


def craquelures(p, echelle=1.0, graine=0, deforme=0.35, gigue=0.95):
    """Distance au bord de cellule la plus proche, bords déformés par un bruit. 0 = au cœur de la fissure."""
    q = _points(p, echelle)
    if deforme:
        d = np.column_stack([_fbm(q * 2.1 + k * 31.7, 3, 2.03, 0.5, graine + 7 * k, False) for k in range(3)])
        q = np.ascontiguousarray(q + deforme * d)
    f1, f2, ident = _cellules(q, graine, gigue)
    return f2 - f1, ident


def lisse(x, a, b):
    """Passage doux de 0 à 1 entre a et b (accepte a > b pour une descente)."""
    t = np.clip((np.asarray(x) - a) / (b - a), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)
