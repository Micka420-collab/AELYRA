"""Ce que l'on verrait par l'envers, donc que le moteur ne dessinerait pas : le trouver, puis le fermer.

Unreal ne montre qu'un côté d'une face. Un pan de mur sans dos, une terrasse vue de dessous laissent un trou sur le ciel, et du quai la
ville se voit toujours par en dessous. `regarder` tourne autour du modèle, l'œil sous lui, à sa hauteur et au-dessus, et compte les pixels
de chaque face, à l'endroit et à l'envers ; `doubler` coud un dos aux fautives, quelques centimètres derrière.
"""
from __future__ import annotations

import math

import numpy as np
from numba import njit, prange

from .loin_planche import LONG



def vues(n=300, bas=-36.0, haut=55.0, serre=1.6) -> np.ndarray:
    """n regards (azimut, hauteur) en degrés, tout autour, en spirale d'or : jamais deux fois le même azimut, et serrés vers le bas.

    Une hauteur négative met l'œil plus bas que la ville, comme sur le quai : c'est là que les joueurs la verront le plus."""
    t = (np.arange(n) + .5) / n
    return np.stack([np.arange(n) * 180 * (3 - math.sqrt(5)) % 360, bas + (haut - bas) * t ** serre], 1)


@njit(cache=True)
def _peindre(X, Y, Z, x0, y0, pas, nx, ny, image, fond, egal):
    """Tampon de profondeur : au centre de chaque pixel, la face la plus proche (le plus grand Z). À profondeur égale, celle qui se montre
    à l'endroit : une feuille cousue dos à dos n'est pas un trou."""
    for t in range(len(X)):
        ax, bx, cx, ay, by, cy = X[t, 0], X[t, 1], X[t, 2], Y[t, 0], Y[t, 1], Y[t, 2]
        d = (bx - ax) * (cy - ay) - (cx - ax) * (by - ay)
        if abs(d) < 1e-12:
            continue
        avance = egal if d > 0 else 0.0
        i0, i1 = max(0, int(math.ceil((min(ax, bx, cx) - x0) / pas - .5))), min(nx - 1, int(math.floor((max(ax, bx, cx) - x0) / pas - .5)))
        j0, j1 = max(0, int(math.ceil((min(ay, by, cy) - y0) / pas - .5))), min(ny - 1, int(math.floor((max(ay, by, cy) - y0) / pas - .5)))
        for j in range(j0, j1 + 1):
            y = y0 + (j + .5) * pas - ay
            for i in range(i0, i1 + 1):
                x = x0 + (i + .5) * pas - ax
                u, v = (x * (cy - ay) - (cx - ax) * y) / d, ((bx - ax) * y - x * (by - ay)) / d
                if u >= 0 and v >= 0 and u + v <= 1:
                    z = Z[t, 0] + u * (Z[t, 1] - Z[t, 0]) + v * (Z[t, 2] - Z[t, 0]) + avance
                    if z > fond[j, i]:
                        fond[j, i], image[j, i] = z, t


@njit(parallel=True, cache=True)
def _passer(P, N, R, m, pas, vus, dos):
    """Une vue par tâche ; R : (droite, haut, vers l'œil). Combien de pixels montrent chacune des m premières faces, et combien par l'envers."""
    for k in prange(len(R)):
        X, Y, Z = np.empty((len(P), 3)), np.empty((len(P), 3)), np.empty((len(P), 3))
        x0 = y0 = np.inf
        x1 = y1 = -np.inf
        for t in range(len(P)):
            for c in range(3):
                x, y, z = P[t, c, 0], P[t, c, 1], P[t, c, 2]
                X[t, c] = x * R[k, 0, 0] + y * R[k, 0, 1] + z * R[k, 0, 2]
                Y[t, c] = x * R[k, 1, 0] + y * R[k, 1, 1] + z * R[k, 1, 2]
                Z[t, c] = x * R[k, 2, 0] + y * R[k, 2, 1] + z * R[k, 2, 2]
                if t < m:                                                # le cadre se règle sur ce que l'on examine, pas sur ce qui le cache
                    x0, x1, y0, y1 = min(x0, X[t, c]), max(x1, X[t, c]), min(y0, Y[t, c]), max(y1, Y[t, c])
        nx, ny = int((x1 - x0) / pas) + 2, int((y1 - y0) / pas) + 2
        image, fond = np.full((ny, nx), -1, np.int32), np.full((ny, nx), -np.inf)
        _peindre(X, Y, Z, x0, y0, pas, nx, ny, image, fond, .004)
        for j in range(ny):
            for i in range(nx):
                t = image[j, i]
                if 0 <= t < m:
                    vus[k, t] += 1
                    if N[t, 0] * R[k, 2, 0] + N[t, 1] * R[k, 2, 1] + N[t, 2] * R[k, 2, 2] < 0:
                        dos[k, t] += 1


def normales(P: np.ndarray) -> np.ndarray:
    return np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0])


def regarder(P: np.ndarray, ecran: np.ndarray | None = None, regards=None, pas=.7):
    """(pixels qui montrent chaque face, pixels qui la montrent par l'envers), une ligne par vue.

    P : (m,3,3) en mètres. ecran : des faces qui cachent sans compter. Les vues se font en projection droite, l'œil à l'infini."""
    tout = np.ascontiguousarray(P if ecran is None else np.concatenate([P, ecran]), np.float64)
    a, h = np.radians(vues() if regards is None else np.asarray(regards, float)).T
    v = np.stack([np.cos(h) * np.cos(a), np.cos(h) * np.sin(a), np.sin(h)], 1)
    u = np.stack([-np.sin(a), np.cos(a), np.zeros(len(a))], 1)
    vus, dos = np.zeros((len(a), len(P)), np.int32), np.zeros((len(a), len(P)), np.int32)
    _passer(tout, normales(P), np.ascontiguousarray(np.stack([u, np.cross(v, u), v], 1)), len(P), pas, vus, dos)
    return vus, dos


def part(P: np.ndarray, ecran: np.ndarray | None = None, **k) -> tuple[float, float]:
    """(part moyenne, part de la pire vue) de la surface visible de P qui se montre par l'envers."""
    vus, dos = (q.sum(1) for q in regarder(P, ecran, **k))
    return float(dos.sum() / max(vus.sum(), 1)), float((dos / np.maximum(vus, 1)).max())


def doubler(tr: dict, f: np.ndarray, recul=.03, revers=None) -> dict:
    """Coud un dos aux triangles f : la même face retournée, `recul` mètres derrière, avec ses propres sommets, rangée à la suite des autres.

    revers : {bande: bande du dos}, pour qu'un sol vu de dessous montre de la pierre et non des pavés ; une fenêtre n'éclaire pas par derrière."""
    n = normales(tr["P"][f])
    n /= np.maximum(np.linalg.norm(n, axis=1, keepdims=True), 1e-12)
    ordre, b = [0, 2, 1], tr["B"][f].copy()
    for de, vers in (revers or {}).items():
        b[tr["B"][f] == de] = vers
    uv = tr["UV"][f][:, ordre].copy()
    uv[..., 1] -= (16 * (b - tr["B"][f]) / LONG)[:, None]                # la planche se lit de haut en bas : une bande plus loin, v plus petit
    dos = {"P": (tr["P"][f] - n[:, None] * recul)[:, ordre], "N": -tr["N"][f][:, ordre], "UV": uv, "A": tr["A"][f] * (0, 1), "B": b}
    return {c: np.concatenate([tr[c], dos[c]]).astype(tr[c].dtype) for c in dos}
