"""Bruits 3D déterministes : une même graine redonne exactement le même objet."""
from __future__ import annotations

import math

import numpy as np
from numba import njit, prange


@njit(cache=True, inline="always")
def _hache(x, y, z, g):
    h = (x * 374761393 + y * 668265263 + z * 2147483647 + g * 1274126177) & 0xFFFFFFFF
    h = ((h ^ (h >> 13)) * 1274126177) & 0xFFFFFFFF
    h = ((h ^ (h >> 16)) * 2246822519) & 0xFFFFFFFF
    return h ^ (h >> 15)


@njit(cache=True, inline="always")
def _pente(h, x, y, z):
    c = h & 15
    u = x if c < 8 else y
    v = y if c < 4 else (x if c == 12 or c == 14 else z)
    return (u if (c & 1) == 0 else -u) + (v if (c & 2) == 0 else -v)


@njit(cache=True, inline="always")
def _perlin(x, y, z, g):
    fx, fy, fz = math.floor(x), math.floor(y), math.floor(z)
    i, j, k = int(fx), int(fy), int(fz)
    x -= fx
    y -= fy
    z -= fz
    u = x * x * x * (x * (x * 6 - 15) + 10)
    v = y * y * y * (y * (y * 6 - 15) + 10)
    w = z * z * z * (z * (z * 6 - 15) + 10)
    r = 0.0
    for a in range(2):
        for b in range(2):
            for c in range(2):
                p = _pente(_hache(i + a, j + b, k + c, g), x - a, y - b, z - c)
                r += p * (u if a else 1 - u) * (v if b else 1 - v) * (w if c else 1 - w)
    return r


@njit(cache=True, parallel=True)
def _fbm(p, ech, oct_, g, gain, mode):
    n = len(p)
    r = np.empty(n)
    for i in prange(n):
        s = 0.0
        a = 1.0
        t = 0.0
        f = 1.0 / ech
        for o in range(oct_):
            b = _perlin(p[i, 0] * f + 17.3 * o, p[i, 1] * f - 9.1 * o, p[i, 2] * f + 4.7 * o, g + o * 101)
            if mode == 1:
                b = 1 - 2 * abs(b) * 1.4
            elif mode == 2:
                b = 2 * abs(b) * 1.4 - 1
            s += a * b
            t += a
            a *= gain
            f *= 2.03
        r[i] = s / t
    return r


def _pts(p):
    p = np.ascontiguousarray(np.asarray(p, float))
    return p.reshape(-1, 3), p.shape[:-1]


def fbm(p, echelle=1.0, octaves=4, graine=0, gain=0.5):
    """Bruit doux, à peu près entre -1 et 1. `echelle` est la taille des taches en centimètres."""
    q, f = _pts(p)
    return (_fbm(q, float(echelle), int(octaves), int(graine), float(gain), 0) * 1.5).reshape(f)


def cretes(p, echelle=1.0, octaves=4, graine=0, gain=0.5):
    """Bruit à arêtes vives, pour la roche et l'écorce."""
    q, f = _pts(p)
    return _fbm(q, float(echelle), int(octaves), int(graine), float(gain), 1).reshape(f)


def bosses(p, echelle=1.0, octaves=3, graine=0, gain=0.5):
    """Bruit à bosses rondes et creux pincés, pour la pâte et la cire."""
    q, f = _pts(p)
    return _fbm(q, float(echelle), int(octaves), int(graine), float(gain), 2).reshape(f)


@njit(cache=True, parallel=True)
def _cellules(p, ech, g, jeu):
    n = len(p)
    r = np.empty((n, 3))
    for i in prange(n):
        x, y, z = p[i, 0] / ech, p[i, 1] / ech, p[i, 2] / ech
        a, b, c = math.floor(x), math.floor(y), math.floor(z)
        d1 = d2 = 1e9
        k = 0.0
        for u in range(-1, 2):
            for v in range(-1, 2):
                for w in range(-1, 2):
                    q, s, t = int(a) + u, int(b) + v, int(c) + w
                    h = _hache(q, s, t, g)
                    h2 = _hache(q, s, t, g + 7)
                    h3 = _hache(q, s, t, g + 13)
                    dx = q + 0.5 + jeu * (h / 4294967295.0 - 0.5) - x
                    dy = s + 0.5 + jeu * (h2 / 4294967295.0 - 0.5) - y
                    dz = t + 0.5 + jeu * (h3 / 4294967295.0 - 0.5) - z
                    d = math.sqrt(dx * dx + dy * dy + dz * dz)
                    if d < d1:
                        d2, d1 = d1, d
                        k = (h ^ h2) / 4294967295.0
                    elif d < d2:
                        d2 = d
        r[i, 0], r[i, 1], r[i, 2] = d1, d2, k
    return r


def cellules(p, echelle=1.0, graine=0, jeu=1.0):
    """Distance au centre le plus proche, au second, et numéro de cellule entre 0 et 1."""
    q, f = _pts(p)
    r = _cellules(q, float(echelle), int(graine), float(jeu))
    return r[:, 0].reshape(f), r[:, 1].reshape(f), r[:, 2].reshape(f)


def lisse(x, a, b):
    """Passage doux de 0 à 1 quand x va de a à b (a peut être plus grand que b)."""
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def mel(a, b, t):
    return a + (b - a) * t
