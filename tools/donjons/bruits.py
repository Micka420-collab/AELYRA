"""Bruits calculés, sans image ni photo : périodiques pour les textures, en volume pour les formes.

Tout part d'une graine : la même graine redonne les mêmes octets.
"""
from __future__ import annotations

import numpy as np
from numba import njit
from scipy import ndimage
from scipy.spatial import cKDTree


def lisse(x, a, b):
    """Passage doux de 0 à 1 entre a et b (b peut être plus petit que a)."""
    t = np.clip((np.asarray(x, float) - a) / (b - a), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def melange(a, b, t):
    return a + (b - a) * t


# ---- textures : tout se raccorde bord à bord -----------------------------------------------------------------
def perlin(n, fx, fy=None, graine=0, decal=None):
    """Bruit de gradient périodique sur une image n x n, fx par fy mailles. Valeurs entre -1 et 1 environ."""
    fy = fx if fy is None else fy
    r = np.random.default_rng([graine, fx, fy, 11])
    angle = r.uniform(0, 2 * np.pi, (fy, fx))
    gx, gy = np.cos(angle), np.sin(angle)
    y, x = np.mgrid[0:n, 0:n].astype(np.float64)
    x, y = (x + 0.5) / n * fx, (y + 0.5) / n * fy
    if decal is not None:
        x, y = x + decal[0] * fx, y + decal[1] * fy
    x0, y0 = np.floor(x).astype(int), np.floor(y).astype(int)
    dx, dy = x - x0, y - y0
    u, v = dx * dx * dx * (dx * (dx * 6 - 15) + 10), dy * dy * dy * (dy * (dy * 6 - 15) + 10)

    def coin(i, j):
        a, b = (y0 + j) % fy, (x0 + i) % fx
        return gx[a, b] * (dx - i) + gy[a, b] * (dy - j)
    return 1.5 * melange(melange(coin(0, 0), coin(1, 0), u), melange(coin(0, 1), coin(1, 1), u), v)


def nuage(n, f, octaves=5, graine=0, gain=0.5, fy=None, decal=None):
    """Somme de bruits de plus en plus fins, périodique."""
    fy = f if fy is None else fy
    s, a, t = 0.0, 1.0, 0.0
    for o in range(octaves):
        if f * 2 ** o > n // 2:
            break
        s = s + a * perlin(n, f * 2 ** o, fy * 2 ** o, graine + 101 * o, decal)
        t += a
        a *= gain
    return s / t


def cretes(n, f, octaves=4, graine=0, fy=None, decal=None):
    """Lignes fines et ramifiées : fissures, veines. Entre 0 et 1, proche de 1 sur la ligne."""
    fy = f if fy is None else fy
    s, a, t = 0.0, 1.0, 0.0
    for o in range(octaves):
        if f * 2 ** o > n // 2:
            break
        s = s + a * (1 - np.abs(perlin(n, f * 2 ** o, fy * 2 ** o, graine + 211 * o, decal)))
        t += a
        a *= 0.5
    return np.clip(s / t, 0, 1)


def tord(n, force, f=4, graine=0, octaves=3):
    """Décalage périodique à passer à une autre fonction, pour casser les lignes droites."""
    return force * nuage(n, f, octaves, graine + 5), force * nuage(n, f, octaves, graine + 6)


def cellules(n, points, decal=None, etire=(1.0, 1.0)):
    """Distances au plus proche et au second plus proche d'un semis périodique de points dans [0, 1[."""
    p = np.asarray(points, float) % 1.0
    y, x = np.mgrid[0:n, 0:n].astype(np.float64)
    q = np.stack([(x + 0.5) / n, (y + 0.5) / n], -1)
    if decal is not None:
        q = q + np.stack(decal, -1)
    q = q % 1.0
    # étirer un axe revient à recopier le semis : on garde l'arbre périodique en unités étirées
    e = np.asarray(etire, float)
    arbre = cKDTree(p * e, boxsize=e)
    d, i = arbre.query((q * e).reshape(-1, 2), k=2, workers=-1)
    return d[:, 0].reshape(n, n), d[:, 1].reshape(n, n), i[:, 0].reshape(n, n)


def aretes(n, points, decal=None):
    """Distance exacte à la frontière entre cellules. L'écart entre les deux plus proches (d2 - d1) s'étale là où deux points se touchent ;
    celle-ci garde un trait de même largeur partout : c'est ce qu'il faut à une fissure."""
    p = np.asarray(points, float) % 1.0
    y, x = np.mgrid[0:n, 0:n].astype(np.float64)
    q = np.stack([(x + 0.5) / n, (y + 0.5) / n], -1)
    if decal is not None:
        q = q + np.stack(decal, -1)
    d, i = cKDTree(p, boxsize=(1.0, 1.0)).query((q % 1.0).reshape(-1, 2), k=4, workers=-1)
    ecart = p[i[:, 1:]] - p[i[:, :1]]
    ecart = np.linalg.norm(ecart - np.round(ecart), axis=-1)
    return ((d[:, 1:] ** 2 - d[:, :1] ** 2) / (2 * ecart)).min(1).reshape(n, n)


def semis(nombre, graine=0, rigueur=0.75):
    """Points répartis sans trous ni tas : grille décalée, périodique."""
    r = np.random.default_rng([graine, nombre, 17])
    k = int(np.ceil(np.sqrt(nombre)))
    g = np.stack(np.meshgrid(np.arange(k), np.arange(k)), -1).reshape(-1, 2) + 0.5
    return ((g + rigueur * r.uniform(-0.5, 0.5, g.shape)) / k) % 1.0


def flou(h, sigma):
    return ndimage.gaussian_filter(h, sigma, mode="wrap")


def normale(h, force, n=None):
    """Normale DirectX d'un relief. `force` : hauteur maximale divisée par la largeur de la tuile."""
    n = n or h.shape[0]
    k = force * n
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 0.5 * k
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * 0.5 * k
    v = np.stack([-dx, -dy, np.ones_like(h)], -1)                    # vert vers le bas de l'image : convention DirectX
    return v / np.linalg.norm(v, axis=-1, keepdims=True)


def occlusion(h, force, n=None):
    """Creux assombris à plusieurs échelles, sans lancer de rayons."""
    n = n or h.shape[0]
    o = np.ones_like(h)
    for s, p in ((n / 512, 0.55), (n / 160, 0.75), (n / 48, 0.65)):
        o *= 1 - p * np.clip((flou(h, s) - h) * force * n / s * 0.9, 0, 0.9)
    return np.clip(o, 0.08, 1)


def courbure(h, sigma):
    """Positive sur les arêtes, négative dans les creux, ramenée entre -1 et 1."""
    c = h - flou(h, sigma)
    return np.clip(c / (2.5 * c.std() + 1e-9), -1, 1)


# ---- volumes : pour déformer les maillages --------------------------------------------------------------------
_P = np.random.default_rng(20261230).permutation(256)
_P = np.concatenate([_P, _P, _P])
_G = np.random.default_rng(813).normal(size=(256, 3))
_G /= np.linalg.norm(_G, axis=1, keepdims=True)


@njit(cache=True)
def _volume(p, octaves, gain, P, G):
    """Le coeur de `volume`, compilé : des millions de points sculptés en quelques secondes."""
    sortie = np.empty(len(p))
    for k in range(len(p)):
        x, y, z = p[k, 0], p[k, 1], p[k, 2]
        s, a, t = 0.0, 1.0, 0.0
        for _ in range(octaves):
            i, j, l = int(np.floor(x)), int(np.floor(y)), int(np.floor(z))
            fx, fy, fz = x - i, y - j, z - l
            ux, uy, uz = fx * fx * fx * (fx * (fx * 6 - 15) + 10), fy * fy * fy * (fy * (fy * 6 - 15) + 10), fz * fz * fz * (fz * (fz * 6 - 15) + 10)
            i, j, l = i & 255, j & 255, l & 255
            v = 0.0
            for dx in range(2):
                for dy in range(2):
                    for dz in range(2):
                        g = P[P[P[i + dx] + j + dy] + l + dz]
                        w = (ux if dx else 1 - ux) * (uy if dy else 1 - uy) * (uz if dz else 1 - uz)
                        v += w * (G[g, 0] * (fx - dx) + G[g, 1] * (fy - dy) + G[g, 2] * (fz - dz))
            s += a * v
            t += a
            a *= gain
            x, y, z = x * 2.03 + 19.19, y * 2.03 + 19.19, z * 2.03 + 19.19
        sortie[k] = 1.6 * s / t
    return sortie


def volume(p, echelle=1.0, octaves=3, graine=0, gain=0.5):
    """Bruit de gradient en trois dimensions, au point p en mètres. `echelle` : taille des bosses en mètres."""
    p = np.asarray(p, float).reshape(-1, 3) / echelle + np.array([graine * 7.31, graine * 3.17, graine * 5.77]) % 97.0
    return _volume(np.ascontiguousarray(p), octaves, gain, _P, _G)
