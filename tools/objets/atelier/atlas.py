"""Une seule texture par objet : découpe des îlots, rangement serré, puis place de chaque texel sur le modèle.

Les UV des recettes sont en centimètres : toutes les pièces reçoivent donc la même finesse, en pixels par centimètre.
Règle suivie partout : une arête vive est toujours une couture, et une couture n'est jamais une cassure de l'éclairage.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np
from numba import njit
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

CASE = 4          # le rangement se fait sur une grille de cases de 4 pixels
MARGE = 1         # cases libres gardées autour de chaque îlot : 8 pixels entre deux voisins


# ---- îlots -------------------------------------------------------------------------------------------------------
def normales_faces(v, t):
    n = np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]])
    a = np.linalg.norm(n, axis=1)
    return n / np.maximum(a, 1e-12)[:, None], a / 2


def aretes_vives(v, t, angle):
    """Paires de faces voisines et angle entre elles. Une arête portée par une ou trois faces compte comme vive."""
    e = np.concatenate([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]])
    f = np.tile(np.arange(len(t)), 3)
    c = np.repeat(np.arange(3), len(t))
    cle = np.sort(e, 1)
    o = np.lexsort((cle[:, 1], cle[:, 0]))
    cle, f, c = cle[o], f[o], c[o]
    memes = np.concatenate([[False], (cle[1:] == cle[:-1]).all(1), [False]])
    # rangées par arête : on ne garde que les groupes de deux exactement
    d = np.where(memes[1:-1] & ~memes[:-2] & ~memes[2:])[0]
    n, _ = normales_faces(v, t)
    f0, f1, c0, c1 = f[d], f[d + 1], c[d], c[d + 1]
    plat = (n[f0] * n[f1]).sum(1) >= math.cos(math.radians(angle))
    return f0, c0, f1, c1, plat


def tranche(v, t, uv, longueur):
    """Coupe la pièce en tronçons d'au plus `longueur` centimètres, en travers de sa plus grande dimension.

    Un long triangle de lame obligerait toute la texture à rapetisser. Le plan coupe toutes les faces à la fois : chaque
    arête reçoit un seul point, donc aucune fente. Renvoie les sommets, les triangles, les UV et le tronçon de chacun."""
    a = int(np.argmax(np.ptp(v[np.unique(t)], axis=0))) if len(t) else 0
    if not len(t):
        return v, t, uv, np.zeros(0, int)
    bas, haut = v[np.unique(t), a].min(), v[np.unique(t), a].max()
    n = max(1, math.ceil((haut - bas) / longueur - 1e-6))
    coupes = bas + (haut - bas) * np.arange(1, n) / n
    v, t, uv = list(map(np.asarray, v)), [tuple(x) for x in t], [np.asarray(x) for x in uv]
    eps = max(1e-5, 1e-4 * longueur)
    for c in coupes:
        neufs, nt, nu = {}, [], []

        def point(i, j):
            cle = (min(i, j), max(i, j))
            if cle not in neufs:
                p, q = v[cle[0]], v[cle[1]]
                neufs[cle] = len(v)
                v.append(p + (q - p) * ((c - p[a]) / (q[a] - p[a])))
            return neufs[cle]

        for f, u in zip(t, uv):
            d = [v[i][a] - c for i in f]
            s = [0 if abs(x) < eps else (1 if x > 0 else -1) for x in d]
            if not (1 in s and -1 in s):
                nt.append(f), nu.append(u)
                continue
            # tourne la face pour que le coin seul de son côté, ou posé sur le plan, soit le premier
            k = next(i for i in range(3) if (s[i] == 0 or s.count(s[i]) == 1) and (0 not in s or s[i] == 0))
            i, j, l = (f[(k + m) % 3] for m in range(3))
            ui, uj, ul = (u[(k + m) % 3] for m in range(3))
            di, dj, dl = (d[(k + m) % 3] for m in range(3))
            if s[k] == 0:                          # un coin sur le plan : deux morceaux
                m, um = point(j, l), uj + (ul - uj) * (dj / (dj - dl))
                nt += [(i, j, m), (i, m, l)]
                nu += [np.stack([ui, uj, um]), np.stack([ui, um, ul])]
            else:                                  # un coin d'un côté, deux de l'autre : trois morceaux
                m, um = point(i, j), ui + (uj - ui) * (di / (di - dj))
                o, uo = point(i, l), ui + (ul - ui) * (di / (di - dl))
                nt += [(i, m, o), (m, j, l), (m, l, o)]
                nu += [np.stack([ui, um, uo]), np.stack([um, uj, ul]), np.stack([um, ul, uo])]
        t, uv = nt, nu
    v, t, uv = np.array(v), np.array(t, np.int32), np.array(uv)
    g = v[t][..., a].mean(1)
    return v, t, uv, np.searchsorted(coupes, g)


def ilots(v, t, uv, angle=70.0, troncon=None):
    """Numéro d'îlot par triangle : deux faces voisines restent ensemble si leurs UV se suivent et si l'arête n'est pas vive."""
    if not len(t):
        return np.zeros(0, int)
    f0, c0, f1, c1, plat = aretes_vives(v, t, angle)
    # l'arête va de c à c+1 dans une face et en sens inverse dans l'autre
    a0, a1 = uv[f0, c0], uv[f0, (c0 + 1) % 3]
    b0, b1 = uv[f1, c1], uv[f1, (c1 + 1) % 3]
    s0, s1 = t[f0, c0], t[f1, c1]
    inv = (s0 != s1)[:, None]
    b0, b1 = np.where(inv, b1, b0), np.where(inv, b0, b1)
    colle = plat & (np.abs(a0 - b0).max(1) < 1e-4) & (np.abs(a1 - b1).max(1) < 1e-4)
    if troncon is not None:
        colle &= troncon[f0] == troncon[f1]
    g = coo_matrix((np.ones(colle.sum()), (f0[colle], f1[colle])), shape=(len(t), len(t)))
    return connected_components(g, directed=False)[1]


@dataclass
class Ilot:
    piece: int
    faces: np.ndarray       # triangles de la pièce
    uv: np.ndarray          # coins, en centimètres, posés à l'origine et mis dans le sens de la longueur
    aire: float


def _redresse(p):
    """Rotation qui couche le nuage dans son plus petit rectangle, longueur en X."""
    from scipy.spatial import ConvexHull, QhullError
    q = p.reshape(-1, 2)
    try:
        h = q[ConvexHull(q + 0.0).vertices]
    except (QhullError, ValueError):
        h = q
    d = np.diff(np.vstack([h, h[:1]]), axis=0)
    a = np.unique(np.round(np.arctan2(d[:, 1], d[:, 0]) % (math.pi / 2), 5))
    c, s = np.cos(a), np.sin(a)
    x, y = h[:, :1] * c + h[:, 1:] * s, -h[:, :1] * s + h[:, 1:] * c
    i = int(np.argmin(np.ptp(x, 0) * np.ptp(y, 0)))
    c, s = c[i], s[i]
    if np.ptp(y[:, i]) > np.ptp(x[:, i]):
        c, s = s, -c                                   # un quart de tour de plus
    r = np.stack([q[:, 0] * c + q[:, 1] * s, -q[:, 0] * s + q[:, 1] * c], 1)
    return (r - r.min(0)).reshape(p.shape)


def decoupe(piece, v, t, uv, longueur, angle=70.0, troncon=None):
    """Îlots d'une pièce ; ceux qui dépassent encore `longueur` centimètres une fois dépliés sont partagés face par face."""
    num, r = ilots(v, t, uv, angle, troncon), []
    for k in range(num.max() + 1 if len(num) else 0):
        f = np.where(num == k)[0]
        p = _redresse(uv[f])
        l = p[..., 0].max()
        n = max(1, math.ceil(l / (longueur * 1.12) - 1e-6))
        c = np.minimum((p[..., 0].mean(1) / max(l, 1e-9) * n).astype(int), n - 1)
        for i in range(n):
            g = f[c == i]
            if not len(g):
                continue
            q = _redresse(uv[g]) if n > 1 else p
            e1, e2 = q[:, 1] - q[:, 0], q[:, 2] - q[:, 0]
            r.append(Ilot(piece, g, q, float(np.abs(e1[:, 0] * e2[:, 1] - e1[:, 1] * e2[:, 0]).sum() / 2)))
    return r


# ---- rangement ---------------------------------------------------------------------------------------------------
@njit(cache=True)
def _masque(tris, m):
    """Cases touchées par les triangles, sans en manquer une : test de séparation entre case et triangle."""
    h, l = m.shape
    for k in range(len(tris)):
        a = tris[k]
        x0, x1 = a[:, 0].min(), a[:, 0].max()
        y0, y1 = a[:, 1].min(), a[:, 1].max()
        s = (a[1, 0] - a[0, 0]) * (a[2, 1] - a[0, 1]) - (a[1, 1] - a[0, 1]) * (a[2, 0] - a[0, 0])
        s = 1.0 if s >= 0 else -1.0
        for j in range(max(0, int(math.floor(y0))), min(h, int(math.floor(y1)) + 1)):
            for i in range(max(0, int(math.floor(x0))), min(l, int(math.floor(x1)) + 1)):
                if m[j, i]:
                    continue
                dehors = False
                for e in range(3):
                    p, q = a[e], a[(e + 1) % 3]
                    nx, ny = -(q[1] - p[1]) * s, (q[0] - p[0]) * s
                    # coin de la case le plus à l'intérieur de cette arête
                    cx, cy = i + (1.0 if nx > 0 else 0.0), j + (1.0 if ny > 0 else 0.0)
                    if (cx - p[0]) * nx + (cy - p[1]) * ny < 0:
                        dehors = True
                        break
                if not dehors:
                    m[j, i] = 1
    return m


def _dilate(m, n):
    r = np.pad(m, n)
    for _ in range(n):
        s = r.copy()
        s[1:] |= r[:-1]; s[:-1] |= r[1:]
        r = s.copy()
        r[:, 1:] |= s[:, :-1]; r[:, :-1] |= s[:, 1:]
    return r


@njit(cache=True)
def _place(occ, m, ymax):
    """Première place libre, du bas vers le haut. `occ` et `m` : une case par octet. -1 si rien ne va."""
    H, L = occ.shape
    h, l = m.shape
    # pour chaque ligne du masque, son premier et son dernier plein suffisent à rejeter vite
    for y in range(0, min(H - h, ymax) + 1):
        x = 0
        while x <= L - l:
            saut = 0
            for j in range(h):
                for i in range(l):
                    if m[j, i] and occ[y + j, x + i]:
                        # avance jusqu'à ce que cette case pleine sorte du masque sur cette ligne
                        k = i
                        while k > 0 and m[j, k - 1]:
                            k -= 1
                        saut = i - k + 1
                        break
                if saut:
                    break
            if not saut:
                return y, x
            x += saut
    return -1, -1


def _essai(liste, cote_x, cote_y, ech):
    """Tente de ranger tous les îlots à l'échelle donnée, en pixels par centimètre. Renvoie les places, ou rien."""
    L, H = cote_x // CASE, cote_y // CASE
    occ = np.zeros((H, L), np.uint8)
    r, bas = [None] * len(liste), 0
    ordre = sorted(range(len(liste)), key=lambda i: (-liste[i].uv[..., 0].max() * max(1.0, liste[i].uv[..., 1].max()), i))
    for i in ordre:
        p = liste[i].uv * ech / CASE
        l, h = p[..., 0].max(), p[..., 1].max()
        mieux = None
        for tour in (0, 1, 2, 3):
            q = _tourne(p, l, h, tour)
            tx, ty = (l, h) if tour % 2 == 0 else (h, l)
            if tx + 2 * MARGE + 1 > L or ty + 2 * MARGE + 1 > H:
                continue
            m = np.zeros((int(math.ceil(ty + 1e-6)) or 1, int(math.ceil(tx + 1e-6)) or 1), np.uint8)
            m = _dilate(_masque(q, m), MARGE)
            y, x = _place(occ, m, H)
            if y >= 0 and (mieux is None or (y + m.shape[0], y, x) < mieux[0]):
                mieux = ((y + m.shape[0], y, x), tour, m, y, x)
        if mieux is None:
            return None
        _, tour, m, y, x = mieux
        occ[y:y + m.shape[0], x:x + m.shape[1]] |= m
        bas = max(bas, y + m.shape[0])
        r[i] = (tour, (x + MARGE) * CASE, (y + MARGE) * CASE)
    return r, bas * CASE, float(occ.mean())


def _tourne(p, l, h, tour):
    x, y = p[..., 0], p[..., 1]
    return np.stack([(x, y), (h - y, x), (l - x, h - y), (y, l - x)][tour], -1)


def range_(liste, cote_x, cote_y, ech_max=60.0):
    """Range les îlots à la plus grande échelle possible. Renvoie les UV en pixels de chaque îlot et l'échelle."""
    aire = sum(i.aire for i in liste)
    ech = min(ech_max, math.sqrt(cote_x * cote_y * 0.92 / max(aire, 1e-9)))
    for i in liste:                                    # la plus longue pièce doit tenir dans un sens ou dans l'autre
        l, h = i.uv[..., 0].max(), i.uv[..., 1].max()
        place = max(cote_x, cote_y) - (2 * MARGE + 2) * CASE
        ech = min(ech, place / max(l, 1e-9), (min(cote_x, cote_y) - (2 * MARGE + 2) * CASE) / max(h, 1e-9))
    for _ in range(60):
        r = _essai(liste, cote_x, cote_y, ech)
        if r:
            break
        ech *= 0.955
    else:
        raise RuntimeError("Les îlots ne tiennent pas dans la texture")
    places, _, plein = r
    pix = []
    for i, (tour, x, y) in zip(liste, places):
        p = i.uv * ech
        pix.append(_tourne(p, p[..., 0].max(), p[..., 1].max(), tour) + (x, y))
    return pix, ech, plein


# ---- texels --------------------------------------------------------------------------------------------------------
@njit(cache=True)
def texels(uv, L, H, bord):
    """Triangle et poids de chaque texel. Un texel hors des triangles mais à moins de `bord` pixels prend le plus proche.

    `uv` : (n, 3, 2) en pixels, V vers le haut. Renvoie (indice ou -1, poids 1, poids 2, distance au triangle)."""
    num = np.full((H, L), -1, np.int32)
    b1 = np.zeros((H, L), np.float32)
    b2 = np.zeros((H, L), np.float32)
    ds = np.full((H, L), 1e9, np.float32)
    for k in range(len(uv)):
        ax, ay, bx, by, cx, cy = uv[k, 0, 0], uv[k, 0, 1], uv[k, 1, 0], uv[k, 1, 1], uv[k, 2, 0], uv[k, 2, 1]
        det = (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
        if abs(det) < 1e-9:
            continue
        for j in range(max(0, int(min(ay, by, cy) - bord - 1)), min(H, int(max(ay, by, cy) + bord + 2))):
            for i in range(max(0, int(min(ax, bx, cx) - bord - 1)), min(L, int(max(ax, bx, cx) + bord + 2))):
                x, y = i + 0.5, j + 0.5
                u = ((x - ax) * (cy - ay) - (y - ay) * (cx - ax)) / det
                v = ((bx - ax) * (y - ay) - (by - ay) * (x - ax)) / det
                if u >= 0 and v >= 0 and u + v <= 1:
                    num[j, i], b1[j, i], b2[j, i], ds[j, i] = k, u, v, 0.0
                    continue
                if ds[j, i] == 0.0:
                    continue
                # point du triangle le plus proche
                md, mu, mv = 1e18, 0.0, 0.0
                for e in range(3):
                    if e == 0:
                        px, py, qx, qy = ax, ay, bx, by
                    elif e == 1:
                        px, py, qx, qy = bx, by, cx, cy
                    else:
                        px, py, qx, qy = cx, cy, ax, ay
                    dx, dy = qx - px, qy - py
                    l2 = dx * dx + dy * dy
                    s = 0.0 if l2 < 1e-12 else min(1.0, max(0.0, ((x - px) * dx + (y - py) * dy) / l2))
                    d = (px + s * dx - x) ** 2 + (py + s * dy - y) ** 2
                    if d < md:
                        md = d
                        if e == 0:
                            mu, mv = s, 0.0
                        elif e == 1:
                            mu, mv = 1.0 - s, s
                        else:
                            mu, mv = 0.0, 1.0 - s
                d = math.sqrt(md)
                if d <= bord and d < ds[j, i]:
                    num[j, i], b1[j, i], b2[j, i], ds[j, i] = k, mu, mv, d
    return num, b1, b2, ds


def remplit(image, plein):
    """Étale la couleur du bord dans tout le vide, pour que les niveaux réduits de la texture ne bavent pas."""
    from scipy.ndimage import distance_transform_edt
    if plein.all() or not plein.any():
        return image
    i = distance_transform_edt(~plein, return_distances=False, return_indices=True)
    return image[tuple(i)]
