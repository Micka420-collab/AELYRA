"""Cindre, le Titan aux forges : un dos d'orgues de basalte, une tête de roc basse, une queue en massue.

    python -m tools.titans.cindre.corps [--pas 2.0] [--pose arret|pas]      écrit build/titans/cindre/brut_Peau_<pose>.npz

Repère du corps : mètres, tête vers +x, bâbord vers +y, z vers le haut ; le pont de la ville est à z = 402, les soles vers z = -12.
Les pattes viennent du moteur du jeu (native/titans/pas.cpp), pas d'un dessin : hanche, genou, cheville et sole de l'instant demandé.
Tout est calculé ici : aucune photo, aucun modèle tiers.
"""
from __future__ import annotations

import argparse
import math
from pathlib import Path

import numpy as np
from numba import njit, prange
from scipy.interpolate import PchipInterpolator

RACINE = Path(__file__).resolve().parents[3]
SORTIE = RACINE / "build/titans/cindre"
PONT = 402.0                                                             # le pavé de la ville
DEMI_VILLE = (205.0, 152.0)                                              # le plateau de la ville, superellipse de puissance 3
LARGEUR = 245.0                                                          # ce que la carte réserve de chaque côté sur 800 m ; 110 m aux bouts
COLONNE = 16.0                                                           # côté d'une maille d'orgue
X0, DX = -700.0, 1.0


def _table(points):
    """Une courbe donnée par quelques points, lue au mètre près entre -700 et 700."""
    p = np.array(points, float)
    return PchipInterpolator(p[:, 0], p[:, 1])(np.clip(np.arange(1401) * DX + X0, p[0, 0], p[-1, 0]))


# Le tronc : dessus et dessous de la chair, demi-largeur, exposant du bas. Le dessus reste caché sous les orgues.
TRONC = np.stack([_table([(-470, 300), (-430, 330), (-344, 352), (0, 360), (344, 356), (420, 345), (470, 332)]),
                  _table([(-470, 262), (-430, 236), (-344, 196), (-180, 174), (0, 168), (180, 176), (344, 200), (420, 236), (470, 262)]),
                  _table([(-470, 62), (-430, 104), (-344, 158), (-200, 184), (0, 188), (200, 185), (344, 160), (420, 112), (470, 74)]),
                  _table([(-470, 2.0), (-200, 2.5), (200, 2.5), (470, 2.0)])], 1)
COU = np.array([(340, 0, 282, 114), (415, 0, 274, 92), (466, 0, 284, 78), (518, 0, 304, 68)], float)
QUEUE = np.array([(-380, 0, 292, 104), (-460, 0, 280, 74), (-530, 0, 246, 51), (-580, 0, 205, 36), (-600, 0, 186, 33), (-622, 0, 166, 40)], float)


@njit(cache=True)
def pas(a, b, x):
    t = min(1.0, max(0.0, (x - a) / (b - a)))
    return t * t * (3 - 2 * t)


@njit(cache=True)
def smin(a, b, k):
    h = max(k - abs(a - b), 0.0) / k
    return min(a, b) - h * h * h * k / 6


@njit(cache=True)
def _h(i, j, g):
    n = (i * 374761393 + j * 668265263 + g * 2147483647) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    n = ((n ^ (n >> 16)) * 2246822519) & 0xFFFFFFFF
    return ((n ^ (n >> 13)) & 0xFFFFFF) / 16777216.0


@njit(cache=True)
def cone(x, y, z, a, b):
    """Distance à un os rond : deux boules (x, y, z, rayon) et la peau tendue entre elles."""
    dx, dy, dz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
    t = ((x - a[0]) * dx + (y - a[1]) * dy + (z - a[2]) * dz) / (dx * dx + dy * dy + dz * dz)
    t = min(1.0, max(0.0, t))
    return math.sqrt((x - a[0] - t * dx) ** 2 + (y - a[1] - t * dy) ** 2 + (z - a[2] - t * dz) ** 2) - a[3] - t * (b[3] - a[3])


@njit(cache=True)
def oeuf(x, y, z, c, r, n):
    """Distance approchée à un ellipsoïde de puissance n."""
    v = (abs((x - c[0]) / r[0]) ** n + abs((y - c[1]) / r[1]) ** n + abs((z - c[2]) / r[2]) ** n) ** (1.0 / n)
    return (v - 1.0) * min(r[0], r[1], r[2])


@njit(cache=True)
def rond(x, y):
    """1 au bord de la carapace vue de dessus, moins dedans."""
    return (abs(x / 448.0) ** 3.5 + abs(y / 210.0) ** 3.5) ** (1 / 3.5)


@njit(cache=True)
def _graine(i, j):
    return (i + .5 + .62 * (_h(i, j, 3) - .5)) * COLONNE, (j + .5 + .62 * (_h(i, j, 5) - .5)) * COLONNE


@njit(cache=True)
def _onde(x, y, g):
    """Un bruit lisse du plan, entre -1 et 1, une valeur par maille."""
    i, j = int(math.floor(x)), int(math.floor(y))
    u, v = pas(0, 1, x - i), pas(0, 1, y - j)
    a = _h(i, j, g) * (1 - u) + _h(i + 1, j, g) * u
    b = _h(i, j + 1, g) * (1 - u) + _h(i + 1, j + 1, g) * u
    return 2 * (a * (1 - v) + b * v) - 1


@njit(cache=True)
def sommet(sx, sy, i, j):
    """Hauteur du haut et du bas de la colonne (i, j). Plate sous la ville, en marches ailleurs, cassée de plus en plus bas vers le bord."""
    u = rond(sx, sy) - .045 * _onde(sx / 62, sy / 62, 21)                # le bord avance et recule par paquets
    if u > 1.04:
        return -1e3, 0.0
    ville = (abs(sx / (DEMI_VILLE[0] + 14)) ** 3 + abs(sy / (DEMI_VILLE[1] + 14)) ** 3) ** (1 / 3.0)
    h, k = _h(i, j, 7), _h(i, j, 9)
    haut = PONT - 30 * pas(250, 436, abs(sx)) - 58 * pas(.84, 1.06, u) * (.55 + .75 * k)
    haut += 9.0 * (h - .5) * pas(1.0, 1.12, ville)
    haut = min(haut, PONT - .6) if ville < 1.0 else haut
    if u > .80:                                                          # la jupe : basse entre les pattes, relevée en arche au-dessus d'elles et du cou
        bas = 262 + 44 * math.exp(-((abs(sx) - 312) / 78) ** 2) + 62 * pas(372, 446, abs(sx)) * pas(128, 84, abs(sy)) + 26 * (_h(i, j, 11) - .62)
        haut = max(haut, bas + 26)
    else:
        bas = 262.0
    return haut, bas


@njit(cache=True)
def orgues(x, y, z):
    """Distance aux colonnes, et distance au joint le plus proche (pour les braises et la couleur)."""
    if z > PONT + 40 or z < 230 or abs(x) > 470 or abs(y) > 246:
        return 60.0, 9.0
    i0, j0 = int(math.floor(x / COLONNE)), int(math.floor(y / COLONNE))
    m, joint = 60.0, 9.0
    for i in range(i0 - 1, i0 + 2):
        for j in range(j0 - 1, j0 + 2):
            sx, sy = _graine(i, j)
            haut, bas = sommet(sx, sy, i, j)
            if haut < 0:
                continue
            c = -1e3
            for a in range(i - 2, i + 3):
                for b in range(j - 2, j + 3):
                    if a == i and b == j:
                        continue
                    tx, ty = _graine(a, b)
                    nx, ny = tx - sx, ty - sy
                    l = math.sqrt(nx * nx + ny * ny)
                    c = max(c, ((x - .5 * (sx + tx)) * nx + (y - .5 * (sy + ty)) * ny) / l)
            px, py = .10 * (_h(i, j, 13) - .5), .10 * (_h(i, j, 15) - .5)                       # le haut casse un peu de biais
            d = max(c + .35, z - haut - px * (x - sx) - py * (y - sy), bas - z)
            if d < m:
                m = d
            joint = min(joint, abs(c))
    return m, joint


@njit(cache=True)
def os_(x, y, z, T):
    """Le tronc de chair, sous les orgues."""
    k = min(1399, max(0, int((x - X0) / DX)))
    if x < -470 or x > 470:
        k = min(1399, max(0, int(((-470 if x < 0 else 470) - X0) / DX)))
    zh, zb, w, n = T[k, 0], T[k, 1], T[k, 2], T[k, 3]
    zm = zb + .62 * (zh - zb)
    dz = z - zm
    h = (zh - zm) if dz > 0 else (zm - zb)
    e = min(w, .5 * (zh - zb))
    nn = 3.4 if dz > 0 else n
    v = (abs(y / w) ** nn + abs(dz / h) ** nn) ** (1.0 / nn)
    d = (v - 1.0) * e                                                    # la même échelle dessus et dessous : sinon une couture à mi-hauteur
    b = abs(x) - 470
    return d if b <= 0 else math.sqrt(max(d, 0.0) ** 2 + b * b) + min(d, 0.0)


# La tête est dessinée à sa propre échelle autour de ANCRE, puis agrandie et posée au bout du cou.
ECHELLE, ANCRE, POSEE = 1.22, np.array((540.0, 0.0, 300.0)), np.array((516.0, 0.0, 303.0))
CRANE, MUFLE, MENTON, JOUE = (np.array(v, float) for v in (((540, 0, 316), (72, 66, 44)), ((600, 0, 305), (52, 49, 33)), ((588, 0, 266), (62, 50, 22)), ((526, 48, 284), (46, 27, 39))))
BEC = np.array([(635, 0, 290), (19, 28, 33)], float)                     # le crochet du bec, par-dessus la lèvre basse
ARCADE = np.array([(524, 58, 352, 19), (622, 36, 325, 13)], float)       # une barre lourde qui plonge vers le mufle : l'air buté
OEIL = np.array([586.0, 49.5, 313.0, 9.5])


def sur_la_tete(p):
    """Un point du dessin de la tête, rendu à sa place dans le corps."""
    return POSEE + (np.asarray(p, float) - ANCRE) * ECHELLE


@njit(cache=True)
def bouche(x):
    """Hauteur de la fente de la bouche : elle part du bout du mufle, remonte un peu, puis tombe au coin."""
    t = (x - 530) / 120.0
    return 285.0 - 13.0 * (1 - pas(0, .55, t)) - 13.0 * pas(.78, 1.0, t)


@njit(cache=True)
def tete(x, y, z, CO, CR, MU, ME, JO, BE, AR, OE):
    """La tête et le cou, d'un seul tenant."""
    ay = abs(y)
    d = 1e3
    for k in range(len(CO) - 1):
        d = smin(d, cone(x, y, z, CO[k], CO[k + 1]), 14.0) if k else cone(x, y, z, CO[0], CO[1])
    if x < 400:
        return d
    x, y, z = ANCRE[0] + (x - POSEE[0]) / ECHELLE, y / ECHELLE, ANCRE[2] + (z - POSEE[2]) / ECHELLE
    ay = abs(y)
    f = oeuf(x, y, z, CR[0], CR[1], 2.3)
    f = smin(f, oeuf(x, y, z, MU[0], MU[1], 2.7), 16.0)
    f = smin(f, oeuf(x, y, z, ME[0], ME[1], 2.5), 9.0)
    f = smin(f, oeuf(x, y, z, BE[0], BE[1], 2.3), 9.0)
    f = smin(f, oeuf(x, ay, z, JO[0], JO[1], 2.2), 16.0)
    f = smin(f, cone(x, ay, z, AR[0], AR[1]), 10.0)
    r = math.sqrt((x - OE[0]) ** 2 + (ay - OE[1]) ** 2 + (z - OE[2]) ** 2)
    if r < 40:                                                           # paupières épaisses, ouvertes en amande sous l'arcade, puis le globe
        a, b = x - OE[0], z - OE[2] + .16 * (x - OE[0])
        f = smin(f, r - OE[3] - 2.6, 5.0)
        f = -smin(-f, (math.sqrt((a / 11.5) ** 2 + ((b + .6) / 4.4) ** 2) - 1.0) * 4.0, .8)
        f = min(f, r - OE[3])
    g = abs(z - bouche(x)) - 1.3
    if x > 524:
        f = -smin(-f, max(g, 530 - x), 2.4)                              # la fente entre les lèvres
    for q in (-1, 1):                                                    # deux naseaux, d'où sort la fumée quand elle tousse
        n = math.sqrt(((x - 643) / 7.0) ** 2 + ((y - 13 * q) / 4.2) ** 2 + ((z - 313) / 5.2) ** 2) - 1.0
        f = -smin(-f, n * 4.2, 2.0)
    return smin(d, f * ECHELLE, 30.0)


@njit(cache=True)
def patte(x, y, z, P):
    """Une patte : hanche, genou, cheville, sole (x, y, z, rayon), et quatre doigts devant."""
    d = cone(x, y, z, P[0], P[1])
    d = smin(d, cone(x, y, z, P[1], P[2]), 22.0)
    d = smin(d, cone(x, y, z, P[2], P[3]), 14.0)
    for k in range(4, len(P)):
        t = math.sqrt((x - P[k, 0]) ** 2 + (y - P[k, 1]) ** 2 + 1.25 * (z - P[k, 2]) ** 2) - P[k, 3]
        d = smin(d, t, 9.0)
    return max(d, P[3, 2] - 46.0 - z)


@njit(cache=True)
def chair(x, y, z, T, CO, QU, PA, CR, MU, ME, JO, BE, AR, OE):
    d = os_(x, y, z, T)
    for k in range(len(PA)):
        d = smin(d, patte(x, y, z, PA[k]), 34.0)
    if x > 250:
        d = smin(d, tete(x, y, z, CO, CR, MU, ME, JO, BE, AR, OE), 40.0)
    if x < -250:
        q = 1e3
        for k in range(len(QU) - 1):
            q = smin(q, cone(x, y, z, QU[k], QU[k + 1]), 12.0) if k else cone(x, y, z, QU[0], QU[1])
        d = smin(d, q, 36.0)
    return d


@njit(parallel=True, cache=True)
def remplir(G, roche, o, h, bloc, T, CO, QU, PA, CR, MU, ME, JO, BE, AR, OE):
    """Le champ de la chair, ou celui de la roche, sur une grille ; un bloc loin de la surface n'est mesuré qu'en son centre."""
    nx, ny, nz = G.shape
    demi = .5 * bloc * h
    sur = 1.9 * demi * 1.7321 + 6
    for a in prange((nx + bloc - 1) // bloc):
        for b in range((ny + bloc - 1) // bloc):
            for c in range((nz + bloc - 1) // bloc):
                x, y, z = o[0] + a * bloc * h + demi, o[1] + b * bloc * h + demi, o[2] + c * bloc * h + demi
                m = orgues(x, y, z)[0] if roche else chair(x, y, z, T, CO, QU, PA, CR, MU, ME, JO, BE, AR, OE)
                for i in range(a * bloc, min(nx, (a + 1) * bloc)):
                    for j in range(b * bloc, min(ny, (b + 1) * bloc)):
                        for k in range(c * bloc, min(nz, (c + 1) * bloc)):
                            if abs(m) > sur:
                                G[i, j, k] = m
                            else:
                                x, y, z = o[0] + i * h, o[1] + j * h, o[2] + k * h
                                G[i, j, k] = orgues(x, y, z)[0] if roche else chair(x, y, z, T, CO, QU, PA, CR, MU, ME, JO, BE, AR, OE)


@njit(cache=True)
def prisme(x, y, z, p, n):
    """Distance à un prisme taillé : p = base (3), axe (3), côté (3), rayon bas, rayon haut, longueur, biais du bout ; n pans."""
    dx, dy, dz = x - p[0], y - p[1], z - p[2]
    t = dx * p[3] + dy * p[4] + dz * p[5]
    u = dx * p[6] + dy * p[7] + dz * p[8]
    wx, wy, wz = p[4] * p[8] - p[5] * p[7], p[5] * p[6] - p[3] * p[8], p[3] * p[7] - p[4] * p[6]
    v = dx * wx + dy * wy + dz * wz
    r = p[9] + (p[10] - p[9]) * min(1.0, max(0.0, t / p[11]))
    c = -1e3
    for k in range(n):
        a = 2 * math.pi * k / n
        c = max(c, u * math.cos(a) + v * math.sin(a) - r * (1 + .10 * math.sin(5.1 * k + p[12] * 40)))
    return max(c, -t - 8, t - p[11] - p[12] * u - .35 * p[12] * v)


@njit(parallel=True, cache=True)
def planter(G, o, h, PR):
    """Ajoute les prismes à la grille, chacun dans sa boîte ; une tranche d'image par fil."""
    nx, ny, nz = G.shape
    for i in prange(nx):
        x = o[0] + i * h
        for q in range(len(PR)):
            p = PR[q]
            r = 1.25 * max(p[9], p[10]) + 6
            lo, hi = min(p[0], p[0] + p[3] * p[11]) - r, max(p[0], p[0] + p[3] * p[11]) + r
            if x < lo or x > hi:
                continue
            ya, yb = min(p[1], p[1] + p[4] * p[11]) - r, max(p[1], p[1] + p[4] * p[11]) + r
            za, zb = min(p[2], p[2] + p[5] * p[11]) - r, max(p[2], p[2] + p[5] * p[11]) + r
            for j in range(max(0, int((ya - o[1]) / h)), min(ny, int((yb - o[1]) / h) + 2)):
                for k in range(max(0, int((za - o[2]) / h)), min(nz, int((zb - o[2]) / h) + 2)):
                    d = prisme(x, o[1] + j * h, o[2] + k * h, p, 6)
                    if d < G[i, j, k] + 3:
                        G[i, j, k] = smin(G[i, j, k], d, 2.0)


def pattes(pose="arret"):
    """Les quatre pattes à l'arrêt du Môle, telles que le moteur les pose ; `pas` ouvre la foulée."""
    from ..corps import allure
    from ..corps.squelette import jambes
    i = allure.instants("cindre", [360.0])[0]
    out = []
    for j, p in zip(jambes("cindre"), i.pattes):
        h, g, c, s = (np.array(p[k], float) for k in ("hanche", "genou", "cheville", "sole"))
        if pose == "pas":
            d = np.array([h[0] + FOULEE[j.nom] - c[0], 0, 0])
            c, s = c + d, s + d
            g = allure.plier(h, c, j.cuisse, j.tibia, (j.genou, 0, 0))
        a = p["cap"] + np.radians((-54, -18, 18, 54))
        doigts = np.stack([s[0] + 37 * np.cos(a), s[1] + 37 * np.sin(a), np.full(4, s[2] + 9.0), np.full(4, 15.5)], 1)
        out.append(np.concatenate([[[*h, 72], [*g, 63], [*c, 45], [s[0], s[1], s[2] + 2, 47]], doigts]))
    return np.array(out), i


FOULEE = {"avant_g": 62.0, "avant_d": -78.0, "arriere_g": -74.0, "arriere_d": 66.0}


def gerbe(base, vers, n, long, rayon, rng, ouvre=.34):
    """Un éventail d'orgues : n prismes serrés au pied, qui s'écartent, les plus longs au milieu."""
    v = np.array(vers, float)
    v /= np.linalg.norm(v)
    u = np.cross(v, (0, 0, 1.0))
    u /= np.linalg.norm(u)
    w = np.cross(u, v)
    out = []
    for k in range(n):
        r, a = math.sqrt((k + .3) / n), 2.39996 * k + rng.uniform(-.3, .3)
        e = r * (math.cos(a) * u + math.sin(a) * w)
        d = v + ouvre * e + rng.normal(0, .03, 3)
        d /= np.linalg.norm(d)
        c = np.cross(d, rng.normal(0, 1, 3))
        c /= np.linalg.norm(c)
        q = rayon * rng.uniform(.78, 1.2)
        out.append([*(np.array(base, float) + e * rayon * 1.5 * math.sqrt(n) * .55 - d * 12), *d, *c, q, q * rng.uniform(.72, .95), 12 + long * (1 - .55 * r * r) * rng.uniform(.72, 1.05), rng.uniform(-.5, .5)])
    return out


def _poser(x, y, z, vers, long, rayon, rng, biais=.35):
    """Un seul prisme, dans le repère du corps."""
    v = np.array(vers, float)
    v /= np.linalg.norm(v)
    c = np.cross(v, rng.normal(0, 1, 3))
    c /= np.linalg.norm(c)
    return [x, y, z, *v, *c, rayon, rayon * rng.uniform(.88, 1.0), long, rng.uniform(-biais, biais)]


def _sur_la_peau(x, y, z, sens, chaine=(COU, CRANE, MUFLE, MENTON, JOUE, BEC, ARCADE, OEIL), forme=None):
    """Le point de la tête (ou de `forme`) rencontré depuis (x, y, z) dans la direction `sens`, et sa normale ; None si rien."""
    forme = forme or tete
    p, v = np.array((x, y, z), float), np.array(sens, float)
    for _ in range(90):
        d = forme(*p, *chaine)
        if d < .15:
            g = np.array([forme(*(p + e), *chaine) - forme(*(p - e), *chaine) for e in np.eye(3) * .8])
            return p, g / np.linalg.norm(g)
        p = p + v * max(.55 * d, .25)
        if abs(p - (x, y, z)).max() > 220:
            return None
    return None


def casque(rng):
    """La tête de basalte : des bouts d'orgues qui pavent le crâne, une visière au-dessus de l'œil, et des tuyaux sous la mâchoire."""
    out, e = [], 17.0
    for i in range(-2, 12):
        for j in range(-6, 7):
            x, y = 505 + (i + .5 * (j % 2)) * e, j * e * .866
            x, y = x + rng.uniform(-2.5, 2.5), y + rng.uniform(-2.0, 2.0)
            if abs(y) > 86 - .20 * max(0, x - 520) or x > 628:
                continue
            q = _sur_la_peau(x, y, 430, (0, 0, -1))
            if q is None or q[1][2] < .35:
                continue
            p, n = q
            v = n + (-.30, 0, .55)                                       # couchés vers l'arrière, comme poussés par la marche
            out.append(_poser(*(p - 9 * n), v, 9 + 4.5 + 9.5 * rng.random() ** 1.6, 9.6 * rng.uniform(.9, 1.1), rng))
    for s in (1, -1):
        for k, t in enumerate(np.linspace(0, 1, 8)):                     # la visière : elle jette l'œil dans l'ombre
            p = sur_la_tete(((1 - t) * ARCADE[0, :3] + t * ARCADE[1, :3]) * (1, s, 1))
            out.append(_poser(*p, (.42 + .25 * t, s * (.86 - .30 * t), -.05 + .12 * rng.random()), 40 - 13 * t + rng.uniform(-5, 5), 13.2 - 3.4 * t, rng))
        for k, x in enumerate(np.linspace(497, 606, 9)):                 # la barbe : des tuyaux d'orgue, de plus en plus courts vers le menton
            for rang in (0, 1):
                q = _sur_la_peau(x + 6 * rang, s * 130, 262 - 5 * rang + .05 * (x - 497), (0, -s, 0))
                if q is None:
                    continue
                p = q[0] - (0, s * (3 + 11 * rang), 0)
                long = (58 - 4.2 * k) * rng.uniform(.45, 1.20) - 5 * rang
                out.append(_poser(p[0], p[1], p[2] + 4 - .5 * k, (-.16, s * .12, -1), 10 + long, (8.8 - .30 * k) * rng.uniform(.85, 1.15), rng, .6))
    return out


def socques(PA, rng):
    """Les pattes chaussées de basalte : une chaussée de géants autour de chaque pied, qui descend en marches vers l'eau, et des plaques aux genoux."""
    out = []
    for P in PA:
        (sx, sy, sz), g = P[3, :3], P[1, :3]
        avant = math.atan2(*(P[4:8, :2].mean(0) - P[3, :2])[::-1])
        for r, n, devant, derriere in ((44.5, 20, 15.0, 52.0), (53.0, 25, 4.0, 19.0)):
            for k in range(n):
                a = math.tau * (k + .5 * (r > 50)) / n + rng.normal(0, .045)
                t = devant + (derriere - devant) * (.5 - .5 * math.cos(a - avant)) ** .8
                d = np.array((math.cos(a), math.sin(a)))
                out.append(_poser(*(np.array((sx, sy)) + r * d), sz - 2, (*(.07 * d + rng.normal(0, .025, 2)), 1), 14 + t * rng.uniform(.45, 1.25), 7.4 * rng.uniform(.84, 1.16), rng, .12))
        for i, z in enumerate((-29, -14, 1, 16, 31)):
            for j in range(4):
                a = avant + .42 * (j - 1.5 + .5 * (i % 2)) + rng.normal(0, .05)
                d = np.array((math.cos(a), math.sin(a), 0))
                q = _sur_la_peau(*(g + 130 * d + (0, 0, z + rng.uniform(-2.5, 2.5))), -d, (P,), patte)
                if q:
                    out.append(_poser(*(q[0] - 7 * q[1]), q[1] + (0, 0, .30), 7 + rng.uniform(3.0, 11.0), 9.4 * rng.uniform(.85, 1.12), rng, .2))
    return out


def prismes(graine=11, pose="arret"):
    """La couronne : (prismes du dos, prismes de la tête, du cou, de la queue et des pattes). Un côté répond à l'autre sans le copier."""
    rng, dos, chair_ = np.random.default_rng(graine), [], []
    for s in (1, -1):
        for x, y, z, vx, vy, vz, n, l, r in ((296, 146, 352, .46, .46, .90, 12, 104, 10.5), (232, 176, 346, .20, .60, .84, 8, 66, 9.5), (372, 100, 336, .66, .32, .78, 9, 66, 9.0), (330, 46, 372, .52, .12, .84, 6, 46, 8.5),
                                            (-290, 148, 352, -.44, .46, .90, 12, 110, 10.5), (-226, 178, 346, -.18, .60, .84, 8, 62, 9.5), (-372, 102, 334, -.66, .34, .78, 10, 78, 9.5), (-338, 44, 368, -.52, .12, .84, 6, 52, 8.5)):
            dos += gerbe((x + rng.uniform(-9, 9), s * y, z + rng.uniform(-5, 5)), (vx, s * vy, vz), n, l * rng.uniform(.86, 1.12), r, rng)
        T_ = lambda *p: sur_la_tete((p[0], s * p[1], p[2]))
        # une corne maîtresse de trois orgues, couchée vers l'arrière, et ses rejets ; puis la barbe : des orgues serrées sous la mâchoire
        for (x, y, z), (vx, vy, vz), n, l, r, o in (((516, 50, 344), (-.80, .34, .50), 3, 118, 13.5, .10), ((530, 56, 348), (-.62, .46, .62), 3, 58, 9.5, .22), ((508, 60, 322), (-.84, .50, .20), 4, 62, 9.0, .22),
                                                    ((500, 62, 296), (-.80, .58, -.12), 3, 44, 8.0, .24)):
            chair_ += gerbe(T_(x, y, z), (vx, s * vy, vz), n, l, r, rng, o)
        for k, x in enumerate(np.linspace(-424, -598, 7)):
            z = np.interp(-x, -QUEUE[:, 0], QUEUE[:, 2] + .86 * QUEUE[:, 3])
            chair_ += gerbe((x, s * (16 - 1.6 * k), z), (-.52, s * .34, .80), 4, 56 - 5.6 * k, 9.0 - .7 * k, rng, .28)
        for k, x in enumerate((462, 492)):
            z = np.interp(x, COU[:, 0], COU[:, 2] + .80 * COU[:, 3])
            chair_ += gerbe((x, s * (34 - 3 * k), z), (-.50, s * .42, .80), 3, 24 - 3.0 * k, 7.0 - .6 * k, rng, .25)
    chair_ += gerbe(sur_la_tete((612, 0, 330)), (.50, 0, .86), 3, 62, 11.5, rng, .12)           # la corne du nez
    chair_ += gerbe(sur_la_tete((590, 0, 340)), (.20, 0, .96), 4, 30, 8.5, rng, .22)
    for k in range(13):                                                  # la massue : des orgues dans tous les sens
        a = 2.39996 * k
        chair_ += gerbe((-622 - 8 * math.sin(k), 20 * math.cos(a), 168 + 20 * math.sin(a)), (-.35, math.cos(a), math.sin(a)), 2, 34, 10.0, rng, .3)
    return np.array(dos, float), np.array(chair_ + casque(rng) + socques(pattes(pose)[0], rng), float)


def grilles(pose="arret", h=2.0, bloc=8, cols=False):
    """(champ de la chair, champ de la roche, origine, pattes). cols : la chair seule, soulevée en collerette au pied de chaque prisme."""
    o = np.array([-672.0, -250.0, -16.0])
    n = tuple(int(v) for v in np.ceil((np.array([672.0, 250.0, 468.0]) - o) / h).astype(int) + 1)
    PA, _ = pattes(pose)
    out = []
    dos, membres = prismes(pose=pose)
    if cols:
        membres = membres.copy()
        membres[:, 9:11] *= 1.22
        membres[:, 11] = np.minimum(membres[:, 11], 11.0)
    for roche, PR in zip((False, True), (membres, dos)):
        G = np.empty(n, np.float32)
        remplir(G, roche, o, float(h), bloc, TRONC, COU, QUEUE, PA, CRANE, MUFLE, MENTON, JOUE, BEC, ARCADE, OEIL)
        planter(G, o, float(h), PR)
        out.append(G)
    return (*out, o, PA)


def maillage(G, o, h):
    from skimage.measure import marching_cubes
    V, F, _, _ = marching_cubes(G, 0.0, spacing=(h,) * 3)
    return V + o, F.astype(np.int32)


def sans_miettes(V, F, aire=400.0):
    """Le maillage sans ses éclats détachés : un morceau de moins de `aire` mètres carrés qui ne tient à rien flotterait dans le ciel."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    n = len(V)
    g = coo_matrix((np.ones(2 * len(F), np.int8), (np.concatenate([F[:, 0], F[:, 1]]), np.concatenate([F[:, 1], F[:, 2]]))), (n, n))
    qui = connected_components(g, directed=False)[1][F[:, 0]]
    a = np.linalg.norm(np.cross(V[F[:, 1]] - V[F[:, 0]], V[F[:, 2]] - V[F[:, 0]]), axis=1) / 2
    k, F = np.unique(F[np.bincount(qui, a)[qui] >= aire], return_inverse=True)
    return V[k], F.reshape(-1, 3).astype(np.int32)


def _membre(P, chaine):
    """Le point le plus proche d'une chaîne d'os : distance à la peau de l'os, chemin parcouru depuis le premier."""
    d, s, l0 = np.full(len(P), 1e9), np.zeros(len(P)), 0.0
    for a, b in zip(chaine[:-1], chaine[1:]):
        v = b[:3] - a[:3]
        l = np.linalg.norm(v)
        t = np.clip((P - a[:3]) @ v / l ** 2, 0, 1)
        e = np.linalg.norm(P - a[:3] - t[:, None] * v, axis=1) - a[3] - t * (b[3] - a[3])
        m = e < d
        d, s, l0 = np.where(m, e, d), np.where(m, l0 + t * l, s), l0 + l
    return d, s


@njit(parallel=True, cache=True)
def nature(V, roche, T, CO, QU, PA, CR, MU, ME, JO, BE, AR, OE, PR):
    """Pour chaque sommet : 1 sur la roche, 0 sur la chair ; distance au joint entre deux orgues ; 1 sur un prisme de la couronne."""
    r = np.empty((len(V), 3), np.float32)
    for i in prange(len(V)):
        x, y, z = V[i]
        o, j = orgues(x, y, z)
        c = o if roche else chair(x, y, z, T, CO, QU, PA, CR, MU, ME, JO, BE, AR, OE)
        q = 60.0
        for k in range(len(PR)):
            p = PR[k]
            if abs(x - p[0]) < 130 and abs(y - p[1]) < 130:
                q = min(q, prisme(x, y, z, p, 6))
        r[i, 0], r[i, 1], r[i, 2] = 1.0 if roche else pas(-.6, .8, c - q), j, 1.0 if q < c else 0.0
    return r


@njit(parallel=True, cache=True)
def colonnes(V):
    """Pour chaque point du dos : un nombre au hasard propre à son orgue (0 à 1), et la distance au joint le plus proche, en mètres."""
    r = np.empty((len(V), 2), np.float32)
    for q in prange(len(V)):
        x, y = V[q, 0], V[q, 1]
        i0, j0 = int(math.floor(x / COLONNE)), int(math.floor(y / COLONNE))
        d1, d2, t = 1e9, 1e9, 0.0
        for i in range(i0 - 1, i0 + 2):
            for j in range(j0 - 1, j0 + 2):
                sx, sy = _graine(i, j)
                d = (x - sx) ** 2 + (y - sy) ** 2
                if d < d1:
                    d1, d2, t = d, d1, _h(i, j, 17)
                elif d < d2:
                    d2 = d
        r[q, 0], r[q, 1] = t, .5 * (math.sqrt(d2) - math.sqrt(d1))
    return r


@njit(parallel=True, cache=True)
def lire(G, o, h, P):
    """Le champ lu entre les points de la grille."""
    r = np.empty(len(P), np.float32)
    for q in prange(len(P)):
        u = [min(G.shape[k] - 1.001, max(0.0, (P[q, k] - o[k]) / h)) for k in range(3)]
        i, j, k = int(u[0]), int(u[1]), int(u[2])
        a, b, c = u[0] - i, u[1] - j, u[2] - k
        s = 0.0
        for di in range(2):
            for dj in range(2):
                for dk in range(2):
                    s += G[i + di, j + dj, k + dk] * (a if di else 1 - a) * (b if dj else 1 - b) * (c if dk else 1 - c)
        r[q] = s
    return r


def _plis(s, grand, large, creux):
    """Des rouleaux de chair et leurs sillons : 0 sur le rouleau, -1 au fond. `large` : part du pas que prend le sillon."""
    f = np.abs((s / grand) % 1.0 - .5) * 2                               # 1 au fond du sillon
    return -np.clip((f - 1 + large) / large, 0, 1) ** 1.5 * creux


def reseau(V):
    """La peau craquelée : (fente de 0 à 1, clarté de l'écaille autour de 0). Serrée ici, large là, absente ailleurs : jamais un carrelage."""
    from ..corps import patine as P
    n = lambda m, k, g: P.nuage(V, (float(m),) * 3, k, g)
    zone = n(78, 3, 647) + .35 * n(24, 2, 649)
    serre, large = P.pas(.02, .26, zone), P.pas(-.04, -.30, zone)
    Q = V + 5.5 * np.stack([n(21, 3, g) for g in (641, 643, 645)], 1)    # des écailles étirées et tordues, pas des polygones
    a, b = P.cellules(Q, 6.5, 627), P.cellules(Q, 17.0, 629)
    fente = np.maximum(serre * np.exp(-((a[:, 1] - a[:, 0]) / .13) ** 2), .9 * large * np.exp(-((b[:, 1] - b[:, 0]) / .055) ** 2))
    return fente, (a[:, 2] - .5) * serre + .8 * (b[:, 2] - .5) * large


def sculpter(V, N, roche, G, o, h, PA, PR):
    """Les plis, les écailles et les cassures, poussés le long de la normale. Rend (V, masques bruts)."""
    from ..corps import patine as P
    bosse = lambda m, k, g: P.nuage(V, (float(m),) * 3, k, g)
    nat = nature(V, roche, TRONC, COU, QUEUE, PA, CRANE, MUFLE, MENTON, JOUE, BEC, ARCADE, OEIL, PR)
    roc, joint, cour = nat.T
    # où sont les sommets le long de la bête : le tronc, le cou et la tête, la queue, chaque patte
    st, sc, sq = V[:, 0], _membre(V, COU)[1], _membre(V, QUEUE)[1]
    patte_, sp, rang = np.full(len(V), 1e9), np.zeros(len(V)), np.zeros(len(V), int)
    for k in range(4):
        d, s = _membre(V, PA[k][:4])
        m = d < patte_
        patte_, sp, rang = np.where(m, d, patte_), np.where(m, s + 37 * k, sp), np.where(m, k, rang)
    bas = P.pas(190., 150., V[:, 2])                                     # les pattes, sous le ventre
    avant, arriere = P.pas(400., 430., V[:, 0]), P.pas(-400., -430., V[:, 0])
    fil = st * (1 - bas) * (1 - avant) * (1 - arriere) + sp * bas + (340 + sc) * avant * (1 - bas) - (380 + sq) * arriere * (1 - bas)
    tete_ = P.pas(474., 512., V[:, 0])
    doux = bosse(70, 2, 41)
    genou = np.exp(-((V[:, 2] - np.where(rang % 2 == 0, 172, 138)) / 34) ** 2) * bas
    cheville = np.exp(-((V[:, 2] - 34) / 20) ** 2) * bas
    aine = np.exp(-((np.abs(np.abs(V[:, 0]) - 262) - 20) / 62) ** 2) * P.pas(290., 240., V[:, 2]) * P.pas(140., 190., V[:, 2])
    force = np.clip(.42 + .9 * aine + .7 * genou + .8 * cheville + .9 * avant * (1 - tete_) + .5 * arriere, 0, 1.3) * (1 - roc) * (1 - .45 * tete_)
    w = fil + 9 * doux + 3.2 * bosse(24, 2, 43)
    d = _plis(w, 21.0, .42, 3.6) * force * P.pas(-.5, .25, bosse(46, 2, 47) + .5 * force)
    d += _plis(w + 5 + 2.2 * bosse(13, 2, 53), 8.2, .5, 1.25) * np.clip(force + .15, 0, 1) * P.pas(-.35, .3, bosse(30, 2, 59))
    # le ventre pèse : de longs plis couchés
    ventre = P.pas(-.1, -.6, N[:, 2]) * (1 - bas) * (1 - avant) * (1 - arriere) * (1 - roc)
    d += _plis(V[:, 1] + 7 * doux + 2.5 * bosse(20, 2, 61), 17.0, .4, 2.6) * ventre * .8
    # la peau craquelée, en écailles plus grandes sur le devant des genoux
    fente, clair = reseau(V)
    d += (1 - roc) * (-.62 * fente + .8 * clair) * (.45 + 1.4 * genou)
    # la roche : chaque orgue se casse en tronçons, et s'ébrèche en haut
    tron = np.abs(((V[:, 2] + 31 * (np.floor(V[:, 0] / COLONNE) % 7) + 3 * bosse(9, 2, 67)) / 13.5) % 1 - .5) * 2
    d += roc * (-.75 * np.clip((tron - .90) / .10, 0, 1) + .9 * bosse(7, 3, 73) - 1.1 * P.pas(.25, .7, bosse(17, 3, 79)))
    V = V + N * d[:, None]
    ao = np.clip(lire(G, o, h, V + N * 9) / 9, 0, 1) * .5 + np.clip(lire(G, o, h, V + N * 30) / 30, 0, 1) * .5
    return V, {"roc": roc, "joint": joint, "couronne": cour, "relief": d, "ao": ao, "tete": tete_, "genou": genou, "pattes": bas, "force": force}


def batir(pose="arret", h=2.0):
    """La chair seule, entière et pleine de détail : sommets, faces, normales et masques bruts. Le basalte vient d'orgues.py, prisme par prisme."""
    from ..oree import tete as T
    Gc, Gr, o, PA = grilles(pose, h, cols=True)
    V, F = maillage(Gc, o, h)
    F = F[(lire(Gr, o, h, V) > -5.0)[F].any(1)]                          # ce qui dort à plus de cinq mètres sous le basalte ne se verra jamais
    V, F = sans_miettes(V, F)
    V, m = sculpter(V, T.normales(V, F), False, np.minimum(Gc, Gr), o, h, PA, prismes(pose=pose)[1])
    return {"V": V, "F": F, "N": T.normales(V, F), **m}


def main():
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    a.add_argument("--pas", type=float, default=2.0)
    a.add_argument("--pose", choices=("arret", "pas"), default="arret")
    o = a.parse_args()
    SORTIE.mkdir(parents=True, exist_ok=True)
    m = batir(o.pose, o.pas)
    np.savez(SORTIE / f"brut_Peau_{o.pose}.npz", F=m["F"], **{k: np.asarray(v, np.float32) for k, v in m.items() if k != "F"})
    print("Peau", f"{len(m['V'])} sommets, {len(m['F'])} triangles ;", " ".join(f"{a}..{b}" for a, b in zip(m["V"].min(0).round().astype(int), m["V"].max(0).round().astype(int))))


if __name__ == "__main__":
    main()
