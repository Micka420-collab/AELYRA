"""Grain de la peau : pores, sillons fins orientés, points épars. Calculé en 3D, donc sans couture entre deux textures.

Toutes les longueurs sont en centimètres sur la tête moyenne. Même graine, même peau.
"""
from __future__ import annotations

import math

import numpy as np
from numba import njit, prange

from personnages.bruits import _hache


@njit(cache=True, inline="always")
def _alea(h, k):
    """Un nombre de 0 à 1 tiré de la case, différent pour chaque k."""
    x = np.uint32(int(h) ^ ((k * 0x9E3779B1) & 0xFFFFFFFF))
    x ^= x >> np.uint32(16)
    x = np.uint32((int(x) * 0x7FEB352D) & 0xFFFFFFFF)
    x ^= x >> np.uint32(15)
    x = np.uint32((int(x) * 0x846CA68B) & 0xFFFFFFFF)
    x ^= x >> np.uint32(16)
    return float(x) / 4294967295.0


@njit(parallel=True, fastmath=True, cache=True)
def piqures(P, N, pas, densite, rayon, graine, irregulier=0.6):
    """Petits creux ronds posés sur la surface : 0 loin d'un creux, 1 en son centre."""
    n = len(P)
    sortie = np.zeros(n, np.float32)
    for i in prange(n):
        if densite[i] <= 0.0 or rayon[i] <= 0.0:
            continue
        x, y, z = float(P[i, 0]), float(P[i, 1]), float(P[i, 2])
        a, b, c = math.floor(x / pas), math.floor(y / pas), math.floor(z / pas)
        s = 0.0
        for da in range(-1, 2):
            for db in range(-1, 2):
                for dc in range(-1, 2):
                    h = _hache(int(a) + da, int(b) + db, int(c) + dc, graine)
                    if _alea(h, 1) > densite[i]:
                        continue
                    dx = (a + da + _alea(h, 2)) * pas - x
                    dy = (b + db + _alea(h, 3)) * pas - y
                    dz = (c + dc + _alea(h, 4)) * pas - z
                    dn = dx * N[i, 0] + dy * N[i, 1] + dz * N[i, 2]
                    if abs(dn) > 0.5 * pas:
                        continue
                    r = rayon[i] * (1.0 + irregulier * (2.0 * _alea(h, 5) - 1.0))
                    d2 = (dx * dx + dy * dy + dz * dz - dn * dn) / (r * r)
                    if d2 < 9.0:
                        e = math.exp(-d2) * (0.55 + 0.45 * _alea(h, 6))
                        s = max(s, e)
        sortie[i] = s
    return sortie


@njit(parallel=True, fastmath=True, cache=True)
def sillons(P, N, D, pas, tire, graine):
    """Réseau de fines lignes : des cellules étirées le long de D. 1 au milieu d'une cellule, 0 dans le sillon."""
    n = len(P)
    sortie = np.zeros(n, np.float32)
    for i in prange(n):
        x, y, z = float(P[i, 0]), float(P[i, 1]), float(P[i, 2])
        a, b, c = math.floor(x / pas), math.floor(y / pas), math.floor(z / pas)
        t = float(tire[i])
        k = 1.0 / (t * t) - 1.0
        f1, f2 = 1e9, 1e9
        for da in range(-2, 3):
            for db in range(-2, 3):
                for dc in range(-2, 3):
                    h = _hache(int(a) + da, int(b) + db, int(c) + dc, graine)
                    dx = (a + da + _alea(h, 1)) * pas - x
                    dy = (b + db + _alea(h, 2)) * pas - y
                    dz = (c + dc + _alea(h, 3)) * pas - z
                    dn = dx * N[i, 0] + dy * N[i, 1] + dz * N[i, 2]
                    if abs(dn) > 0.75 * pas:
                        continue
                    l = dx * D[i, 0] + dy * D[i, 1] + dz * D[i, 2]
                    d2 = dx * dx + dy * dy + dz * dz - 0.6 * dn * dn + k * l * l
                    if d2 < f1:
                        f2 = f1
                        f1 = d2
                    elif d2 < f2:
                        f2 = d2
        if f2 < 1e8:
            e = (math.sqrt(f2) - math.sqrt(f1)) / pas
            sortie[i] = min(1.0, max(0.0, e * 2.2))
        else:
            sortie[i] = 1.0
    return sortie


@njit(parallel=True, fastmath=True, cache=True)
def taches(P, N, pas, densite, rmin, rmax, graine, flou=0.35):
    """Taches rondes éparses (grains de beauté, rousseur) : couverture de 0 à 1, chacune avec sa force."""
    n = len(P)
    sortie = np.zeros(n, np.float32)
    for i in prange(n):
        if densite[i] <= 0.0:
            continue
        x, y, z = float(P[i, 0]), float(P[i, 1]), float(P[i, 2])
        a, b, c = math.floor(x / pas), math.floor(y / pas), math.floor(z / pas)
        s = 0.0
        for da in range(-1, 2):
            for db in range(-1, 2):
                for dc in range(-1, 2):
                    h = _hache(int(a) + da, int(b) + db, int(c) + dc, graine)
                    if _alea(h, 1) > densite[i]:
                        continue
                    dx = (a + da + _alea(h, 2)) * pas - x
                    dy = (b + db + _alea(h, 3)) * pas - y
                    dz = (c + dc + _alea(h, 4)) * pas - z
                    dn = dx * N[i, 0] + dy * N[i, 1] + dz * N[i, 2]
                    if abs(dn) > 0.5 * pas:
                        continue
                    q = _alea(h, 5)
                    r = rmin + (rmax - rmin) * q * q
                    # un contour un peu ovale, jamais un disque parfait
                    o = 1.0 + 0.25 * math.sin(3.0 * math.atan2(dz, dx + 0.7 * dy) + 6.28 * _alea(h, 7))
                    d = math.sqrt(max(0.0, dx * dx + dy * dy + dz * dz - dn * dn)) / (r * o)
                    if d < 1.0 + flou:
                        e = 1.0 - min(1.0, max(0.0, (d - 1.0 + flou) / (2.0 * flou)))
                        e = e * e * (3.0 - 2.0 * e) * (0.4 + 0.6 * _alea(h, 6))
                        s = max(s, e)
        sortie[i] = s
    return sortie
