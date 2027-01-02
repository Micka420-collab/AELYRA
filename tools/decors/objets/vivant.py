"""Ce qui pousse et s'accroche : mousse pendante, algues, coquillages, feuilles d'érable tombées."""
from __future__ import annotations

import math
from functools import lru_cache

import numpy as np

from ..catalogue import Produit, objet
from ..chute import Sol
from ..formes import VENT, Maille, grille, joint, masques, nettoie, unit
from ..vivant import LOBES, _feuille


def _pan(A, zone, P, vent=None, teinte=None):
    """Une image de la planche Vivant tendue sur une grille (colonnes de gauche à droite, lignes de haut en bas)."""
    z = A.pl["Vivant"].zones[zone]
    return A.nappe(P, [f"Vivant:{zone}"], np.linspace(0, z.l, P.shape[0]), vent=vent, teinte=teinte)


@objet("mousse_pendante", "Mousse pendante", "vivant", "Adoucir le dessous des poutres, des quais et des avant-toits.",
       ("tombe du bois comme un rideau, jamais en touffe ronde", "plus longue du côté de la mer", "bouge au rythme du souffle de la tortue"),
       ("rideau en pans décalés, gardé", "tapis de mousse en relief, déjà fait par la matière"), ("frange", "touffe"), 420, 0.0)
def mousse(A, v):
    n, larg = (5, 1.25) if v == "frange" else (3, 0.34)
    r = []
    for k in range(n):
        l, h = A.u(0.34, 0.46) if v == "frange" else A.u(0.26, 0.34), A.u(0.26, 0.62) if v == "frange" else A.u(0.34, 0.50)
        x0 = (k + 0.5) / n * larg - larg / 2 + A.u(-0.03, 0.03) if v == "frange" else A.u(-0.05, 0.05)
        x, t = np.linspace(-l / 2, l / 2, 5), np.linspace(0, 1, 5)
        P = np.zeros((5, 5, 3))
        P[..., 0], P[..., 2] = x0 + x[:, None], -h * t[None]
        P[..., 1] = -0.012 * k * (-1) ** k + 0.030 * np.sin(9 * x + k)[:, None] * t[None] + 0.02 * np.sin(5 * t + k)[None] * t[None]
        m = _pan(A, A.choix("mousse_pend1", "mousse_pend2"), P, vent=np.ones((5, 1)) * t[None] ** 1.4)
        r.append(m if v == "frange" else m.rz(60 * k + A.u(-12, 12)))
    return Produit(joint(r), [], pendu=True)


@objet("algues", "Algues de marée", "vivant", "Marquent la hauteur de la dernière marée sur les pieux et les murs.",
       ("lanières larges, à flotteurs dorés", "toutes accrochées à la même ligne : celle de la marée", "encore luisantes en bas, sèches en haut"),
       ("couronne de lanières, gardée", "filaments verts, trop proches de la mousse"), ("pieu", "bord"), 640, 0.0)
def algues(A, v):
    r, t = [], np.linspace(0, 1, 6)
    ouvre = np.minimum(1 / (1 - 0.72 * (1 - t) ** 3), 2.5)      # les lanières peintes se rejoignent en haut : la grille les écarte
    for k in range(8 if v == "pieu" else 13):
        l, h = (0.17 * A.u(0.8, 1.1), A.u(0.30, 0.62)) if v == "pieu" else (A.u(0.17, 0.24), A.u(0.24, 0.60) + 0.10 * (k % 2))
        w = np.linspace(-l / 2, l / 2, 4)
        P = np.zeros((4, 6, 3))
        if v == "pieu":                   # autour d'un pieu de 17 cm de rayon
            a = 2 * math.pi * k / 8 + A.u(-0.2, 0.2)
            R = 0.178 + 0.012 * (k % 2) + 0.030 * np.sin(2.4 * t + k)[None] * t[None]
            b = a + w[:, None] / 0.18 * (1 + 0.15 * t[None])
            P[..., 0], P[..., 1] = R * np.cos(b), R * np.sin(b)
            z = A.u(-0.05, 0.03)
        else:                             # deux rangs décalés : on ne lit plus les pans, seulement la ligne de la marée
            P[..., 0] = (k + 0.5) / 13 * 1.05 - 0.525 + A.u(-0.03, 0.03) + w[:, None] * ouvre[None]
            P[..., 1] = -0.006 - 0.0018 * (5 * k % 13) - 0.035 * np.sin(2.2 * t + k)[None] * t[None]      # treize profondeurs : aucun pan dans le plan d'un autre
            z = 0.035 * math.sin(2.1 * k) + 0.06 * (k % 2 == 0) - 0.03
        P[..., 2] = z - h * t[None]
        r.append(_pan(A, A.choix("algue1", "algue2"), P, vent=0.20 * np.ones((4, 1)) * t[None]))
    return Produit(joint(r), [], pendu=True)


@objet("coquillages", "Coquillages accrochés", "vivant", "Balanes et moules sous la ligne de marée.",
       ("en plaques, comme une seconde écaille", "moules d'un bleu presque indigo", "toujours sous les algues, jamais au-dessus"),
       ("plaques en relief, gardées", "coquilles isolées, trop chères pour ce qu'on en voit"), ("pieu", "mur"), 260, 0.0)
def coquillages(A, v):
    r = []
    for k in range(4 if v == "pieu" else 3):
        l, h = 0.30 * A.u(0.8, 1.15), 0.22 * A.u(0.8, 1.2)
        x, y = np.linspace(-1, 1, 7), np.linspace(-1, 1, 5)
        X, Y = np.meshgrid(x, y, indexing="ij")
        b = 0.015 * np.clip(1 - np.maximum(np.abs(X), np.abs(Y)) ** 2, 0, 1)
        P = np.zeros((7, 5, 3))
        if v == "pieu":
            a = 2 * math.pi * k / 4 + A.u(-0.4, 0.4) + X * l / 2 / 0.17
            P[..., 0], P[..., 1] = (0.1705 + b) * np.cos(a), (0.1705 + b) * np.sin(a)
            z = A.u(-0.55, -0.10)
        else:
            P[..., 0], P[..., 1] = (k - 1) * 0.27 + X * l / 2, -0.002 - b
            z = A.u(-0.10, 0.10)
        P[..., 2] = z - Y * h / 2
        r.append(_pan(A, "coquillages", P))
    return Produit(joint(r), [], pendu=True)


RAYON, CREUX_PEINT = 0.056, 0.060         # la feuille peinte : rayon du grand lobe, et ordonnée de son cœur dans sa zone de 10 cm


@lru_cache(maxsize=2)
def _patron(fin: bool):
    """Le limbe d'érable, découpé une fois pour toutes sur la peinture : points à plat (cœur à l'origine, pointe vers +Y), triangles,
    distance à la nervure la plus proche. Le bord passe un demi-millimètre au large : la transparence peinte taille les dents."""
    import cv2
    from scipy.spatial import Delaunay
    k = 8000.0                                                                                        # points par mètre
    x, y = np.meshgrid((np.arange(800) + 0.5) / k - 0.05, (np.arange(800) + 0.5) / k - CREUX_PEINT)
    al = _feuille(x, y, RAYON, 0.004)[0]
    masque = ((al > 0.395) & (y < 0.272 * RAYON)).astype(np.uint8)
    c = max(cv2.findContours(masque, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)[0], key=len)
    c = cv2.approxPolyDP(c, 2.2 if fin else 7.0, True)[:, 0].astype(float)
    tour = (c + 0.5) / k - [0.05, CREUX_PEINT]
    d = np.linalg.norm(np.roll(tour, -1, 0) - tour, axis=1)
    pas = 0.0052 if fin else 0.014
    tour = np.concatenate([p + (q - p) * np.linspace(0, 1, max(1, int(round(e / pas))), endpoint=False)[:, None] for p, q, e in zip(tour, np.roll(tour, -1, 0), d)])
    axes = np.array([[math.sin(a), -math.cos(a)] for a, _ in LOBES])
    nerf = [np.zeros((1, 2))] + [np.arange(pas, 0.90 * q * RAYON, pas)[:, None] * u for u, (_, q) in zip(axes, LOBES)]
    gx, gy = np.meshgrid(np.arange(-0.05, 0.05, pas), np.arange(-0.06, 0.03, 0.87 * pas))
    gx = gx + 0.5 * pas * (np.arange(len(gx)) % 2)[:, None]
    p = np.concatenate([tour, *nerf])
    poly = (tour * 1e4).astype(np.float32).reshape(-1, 1, 2)
    dans = lambda q: cv2.pointPolygonTest(poly, (float(q[0] * 1e4), float(q[1] * 1e4)), True) / 1e4
    for g in np.column_stack([gx.ravel(), gy.ravel()]):
        if dans(g) > 0.45 * pas and np.linalg.norm(p - g, axis=1).min() > 0.62 * pas:
            p = np.vstack([p, g])
    t = Delaunay(p).simplices
    t = t[[dans(c) > 0 for c in p[t].mean(1)]]
    p = p * [1, -1]                                                                                   # la pointe peinte est vers le haut de l'image
    axes = axes * [1, -1]
    d1, d2 = p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]]
    g = d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]
    t[g < 0] = t[g < 0][:, ::-1]
    u, b = p @ axes.T, np.abs(p @ np.column_stack([-axes[:, 1], axes[:, 0]]).T)
    return p, t, np.where(u > 0, b, np.linalg.norm(p, axis=1)[:, None]).min(1)


def erable(A, taille=0.085, zone="feuille1", sec=0.5, fin=True) -> Maille:
    """Une feuille d'érable tombée, en vraie forme. `sec` : 0 fraîche et souple, 1 recroquevillée. Cœur à l'origine, dos au sol."""
    p, t, b = _patron(fin)
    a, r = np.arctan2(p[:, 0], p[:, 1]), np.linalg.norm(p, axis=1) / RAYON
    lobes = np.array([q for q, _ in LOBES])
    boucle = np.interp(a, lobes, A.r.normal(0.22 * sec, 0.06 + 0.17 * sec, len(lobes)))              # chaque doigt se relève à sa façon
    bout = np.interp(a, lobes, A.r.normal(0.50 * sec, 0.55 * sec + 0.05, len(lobes)))
    w = A.u(0, 2 * math.pi)
    roule = (p @ [math.cos(w), math.sin(w)]) / RAYON                                                  # puis toute la feuille se cintre
    f = b / RAYON * A.u(0.10, 0.22 + 0.34 * sec)                                                      # le pli le long de chaque nervure
    onde = 0.018 * np.sin(9 * a + A.u(0, 6)) * r ** 2 * (0.4 + sec)
    z = f + boucle * r ** 2 + bout * np.maximum(r - 0.60, 0) ** 1.6 + A.u(-0.10, 0.34) * (0.3 + sec) * roule ** 2 + onde
    rentre = 1 - 0.34 * np.clip(boucle * r + 1.2 * bout * np.maximum(r - 0.60, 0) ** 0.6, -1, 1) ** 2                                 # une feuille ne s'étire pas : ce qui monte rentre
    e = taille / (1.62 * RAYON)
    P = np.column_stack([p * rentre[:, None], z * RAYON]) * e
    g = np.cross(P[t[:, 1]] - P[t[:, 0]], P[t[:, 2]] - P[t[:, 0]])
    n = np.zeros_like(P)
    for k in range(3):
        np.add.at(n, t[:, k], g)
    pl = A.pl["Vivant"]
    mat = A.zone(f"Vivant:{zone}")[2]
    uv = pl.uv(zone, 0.05 + p[:, 0], CREUX_PEINT - p[:, 1])
    te = A.u()
    m = [Maille(P, unit(n), uv, masques(len(P), te), t, np.full(len(t), mat), np.zeros(len(t), int))]
    # le pétiole : un fil renflé au bout, peint avec la tige de la feuille
    l, c = A.u(0.55, 0.95) * taille, 4
    s = np.linspace(0, 1, 6)
    arque = A.u(-0.9, 0.9)
    axe = np.column_stack([0.30 * arque * l * s ** 2, -0.16 * RAYON * e - l * s, 0.0016 * e + l * (0.30 * sec * A.u(-0.3, 1.0) * s ** 2 + 0.02)])
    q = np.linspace(0, 2 * math.pi, c)
    ray = taille * np.array([0.011, 0.0095, 0.0090, 0.0090, 0.0100, 0.0150])
    T = unit(np.gradient(axe, axis=0))
    K = unit(np.cross(T, [0, 0, 1.0]))
    L = np.cross(K, T)
    d = np.cos(q)[None, :, None] * K[:, None] + np.sin(q)[None, :, None] * L[:, None]
    V = (axe[:, None] + ray[:, None, None] * d).reshape(-1, 3)
    uvt = pl.uv(zone, np.full(len(V), 0.05), np.repeat(CREUX_PEINT - RAYON * (0.06 + 0.40 * s), c))  # sur la grande nervure, toujours pleine
    tt = grille(6, c)
    m.append(nettoie(Maille(V, d.reshape(-1, 3), uvt, masques(len(V), te), tt, np.full(len(tt), mat), np.zeros(len(tt), int)), 1e-12))
    return joint(m)


@objet("feuilles_erable", "Feuilles d'érable tombées", "vivant", "Relient les érables rouges au sol, aux marches et à l'eau.",
       ("cinq doigts dentés, en vraie forme, pliés le long des nervures", "rassemblées par le vent contre un pied de mur", "une feuille brune sur trois : la saison avance"),
       ("feuilles une par une, posées l'une sur l'autre, gardées", "tapis peint, gardé pour le lointain en décalcomanie"), ("tas", "pied", "semis", "arbre"), 26000, 0.0)
def feuilles(A, v):
    """`tas` : un creux où le vent tourne. `pied` : 1,2 m le long d'un mur, dont la face est à y = 0. `semis` : ce que le balai a laissé, deux
    ou trois feuilles par mètre carré. `arbre` : autour d'un `pied_arbre`, du côté −Y, à l'abri. Mêmes feuilles que dans les érables : 10 à 16 cm."""
    n = {"tas": 34, "pied": 27, "semis": 9, "arbre": 38}[v]
    def couronne(q):                                                                                  # de combien s'écarter de la bordure ronde
        d = np.hypot(q[:, 0], q[:, 1])
        i = d.argmin()
        return max(0.0, 0.846 - d[i]) * q[i, :2] / max(d[i], 1e-6)
    sol, r = Sol(3.2, 0.003), []
    for k in range(n):
        sec = float(np.clip(A.r.beta(1.3, 1.5), 0, 1)) if v != "semis" else A.u(0.05, 0.6)
        zone = A.choix("feuille1", "feuille1", "feuille2", "feuille3") if sec < 0.6 else A.choix("feuille1", "feuille3", "feuille3")
        m = erable(A, A.u(0.10, 0.16) * (1 - 0.14 * sec), zone, sec, k % 3 != 0 or v == "semis").rz(A.u(0, 360))
        if A.u() < 0.4:                                                                               # une sur deux ou trois montre son envers
            m = m.ry(180)
        if v == "tas":
            d, a = abs(A.r.normal(0, 0.34)), A.u(0, 2 * math.pi)
            x, y = 1.5 * d * math.cos(a), d * math.sin(a)
        elif v == "pied":
            x, y = 0.66 * np.clip(A.r.normal(0, 0.52), -1, 1), -0.060 - abs(A.r.normal(0, 0.085))
        elif v == "arbre":
            a, d = A.r.normal(-0.5 * math.pi, 0.75), 0.905 + abs(A.r.normal(0, 0.10))
            x, y = d * math.cos(a), d * math.sin(a)
        else:
            x, y = A.u(-1.25, 1.25), A.u(-0.85, 0.85)
        m = sol.pose(A, m, x, y, 14, 38 if v == "pied" and y > -0.08 else 13, colle=(1 - sec) * 0.9 if sec < 0.45 else 0.0, mur={"pied": -0.002, "arbre": couronne}.get(v))
        m.c[:, VENT] = 0.10 * np.clip((m.v[:, 2] - m.v[:, 2].min() - 0.006) / 0.03, 0, 1) * (sec > 0.35)      # ce qui touche le sol ne glisse pas, le bord relevé tremble
        r.append(m)
    return Produit(joint(r), [])
