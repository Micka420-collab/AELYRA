"""Sculpture : chaque pierre des murs et des sols taillée dans la masse, pour la vue de près.

Une vieille pierre n'est pas une boîte aux bords cassés. Ses arêtes se sont arrondies plus ici que là, des éclats ont sauté,
un coin manque, la face bombe entre deux joints, une fissure la traverse et ses deux moitiés ne sont plus tout à fait au même niveau.
Chaque accident apporte ses propres sommets : le maillage est fin là où il y a quelque chose à voir, large au milieu d'une face calme.

Au-delà du premier niveau de détail, `formes.bloc` garde sa pierre simple à arête cassée.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import shapely
from scipy.spatial import Delaunay

from .bruits import lisse, volume


@dataclass(frozen=True)
class Taille:
    """Comment une matière se taille et s'use. Longueurs en mètres."""
    pas: float = 0.026           # écart des sommets le long du bord
    coeur: float = 0.060         # et au milieu de la face
    arrondi: float = 0.020       # rayon de l'arête usée
    houle: float = 0.007         # ondulation de la face
    bombe: float = 0.016         # bossage : la face avance entre les joints
    eclats: float = 1.9          # éclats par mètre d'arête
    gros: tuple = (0.014, 0.085)  # rayon d'un éclat
    coins: float = 0.20          # part des coins cassés
    trous: float = 7.0           # trous par mètre carré
    fissures: float = 0.17       # part des pierres fendues de part en part
    plein: bool = False          # on y marche : rien ne dépasse du plan de la face
    coulures: bool = False       # l'eau descend du joint du dessus


TAILLES = {
    "Calcaire": Taille(coulures=True),
    "Dalle": Taille(pas=0.028, coeur=0.095, arrondi=0.0095, houle=0.0030, bombe=0.0, eclats=0.75, gros=(0.014, 0.048), coins=0.13, trous=1.5, fissures=0.16, plein=True),
    "Ardoise": Taille(pas=0.028, coeur=0.100, arrondi=0.0080, houle=0.0022, bombe=0.0, eclats=1.15, gros=(0.016, 0.075), coins=0.24, trous=0.4, fissures=0.20, plein=True),      # elle s'écaille en minces feuillets
}


def _tour(anneau, pas):
    """Points régulièrement espacés le long d'un contour fermé."""
    k = max(6, int(round(anneau.length / pas)))
    return shapely.get_coordinates(shapely.line_interpolate_point(anneau, np.arange(k) * anneau.length / k))


def _cercles(c, rayons, n, r):
    """Points sur des cercles autour de c : de quoi dessiner le fond et la lèvre d'un accident."""
    q = []
    for i, e in enumerate(rayons):
        a = np.arange(n) / n * 2 * np.pi + 0.5 * i + r.uniform(0, 1)
        q.append(c + e * np.column_stack([np.cos(a), np.sin(a)]))
    return np.concatenate(q)


def _fissure(S, r, amplitude=0.018):
    """Une ligne brisée qui traverse la pierre de bord à bord."""
    x0, y0, x1, y1 = S.bounds
    c = np.array([r.uniform(x0 + 0.3 * (x1 - x0), x1 - 0.3 * (x1 - x0)), r.uniform(y0 + 0.3 * (y1 - y0), y1 - 0.3 * (y1 - y0))])
    a = r.uniform(0.25, np.pi - 0.25) if x1 - x0 > y1 - y0 else r.uniform(-np.pi / 2 + 0.25, np.pi / 2 - 0.25)
    u, v = np.array([np.cos(a), np.sin(a)]), np.array([-np.sin(a), np.cos(a)])
    l = np.hypot(x1 - x0, y1 - y0)
    s = np.arange(-l, l, 0.020)
    e = amplitude * (1.9 * volume(np.column_stack([s, 0 * s, 0 * s]), 0.16, 2, int(r.integers(1 << 12))) + 0.5 * volume(np.column_stack([s, 0 * s, 0 * s + 9]), 0.045, 1, 3))
    return c + s[:, None] * u + e[:, None] * v, v


def face(poly, h, fond, r, T, pente=(0.0, 0.0)):
    """Taille la face d'une pierre. Rend les points (x, y, hauteur), les triangles, le tour du bord, et trois valeurs par point : ton ajouté, creux, arête."""
    S = shapely.Polygon(poly)
    if not S.is_valid:
        S = S.buffer(0)
    petit = np.sqrt(S.area)
    ro = T.arrondi * r.uniform(0.75, 1.55) * min(1.0, petit / 0.35)
    C = S.buffer(-1.1 * ro, quad_segs=2).buffer(1.1 * ro, quad_segs=3)
    if C.is_empty or C.geom_type != "Polygon":
        C = S
    bord = _tour(C.exterior, T.pas)
    centre = np.array(poly).mean(0)
    graine = int(r.integers(1 << 12))

    points = []
    for e, p in ((0.13, 1.0), (0.36, 1.0), (0.78, 1.0), (1.45, 1.15), (2.7, 1.6)):
        q = C.buffer(-e * ro, quad_segs=2)
        for g in getattr(q, "geoms", (q,)):
            if not g.is_empty and g.area > 2e-4:
                points.append(_tour(g.exterior, T.pas * p))
    dedans = C.buffer(-max(3.6 * ro, 0.6 * T.coeur))
    if not dedans.is_empty:
        x0, y0, x1, y1 = dedans.bounds
        dy = T.coeur * 0.866
        a, b = np.meshgrid(np.arange(x0, x1 + T.coeur, T.coeur), np.arange(y0, y1 + dy, dy))
        a = a + 0.5 * T.coeur * (np.arange(len(b))[:, None] % 2)
        q = np.column_stack([a.ravel(), b.ravel()]) + r.normal(0, 0.10 * T.coeur, (a.size, 2))
        points.append(q[shapely.contains_xy(dedans, q[:, 0], q[:, 1])])

    # ---- les accidents, chacun avec ses points ----
    accidents = []
    L = C.exterior.length
    for s in r.uniform(0, L, r.poisson(T.eclats * L)):
        c = shapely.get_coordinates(C.exterior.interpolate(s))[0]
        rho = min(T.gros[0] * (T.gros[1] / T.gros[0]) ** (r.uniform() ** 1.7), 0.26 * petit)
        vers = (c - centre) / max(np.linalg.norm(c - centre), 1e-6)
        accidents.append(("éclat", c + vers * rho * r.uniform(-0.05, 0.45), rho, rho * r.uniform(0.30, 0.62), r.uniform(0.3, 1.0)))
        points.append(_cercles(accidents[-1][1], rho * np.array([0.35, 0.72, 0.95, 1.05]), 7 + int(rho / 0.007), r))
    sommets = np.asarray(poly, float)
    if T.coins > 0 and len(sommets) <= 8:
        for c in sommets[r.uniform(size=len(sommets)) < T.coins]:
            rho = min(r.uniform(0.035, 0.11), 0.28 * petit)
            accidents.append(("coin", c, rho, rho * r.uniform(0.35, 0.8), r.uniform(0.2, 0.8)))
            points.append(_cercles(c, rho * np.array([0.35, 0.7, 0.94, 1.05]), 30, r))
    for _ in range(r.poisson(T.trous * S.area)):
        q = r.uniform(C.bounds[:2], C.bounds[2:])
        rho = r.uniform(0.006, 0.017)
        if C.buffer(-2.5 * rho).contains(shapely.Point(q)):
            accidents.append(("trou", q, rho, rho * r.uniform(0.5, 1.0), 0.0))
            points.append(_cercles(q, rho * np.array([0.0001, 0.55, 0.92, 1.12]), 9, r))
    fente = None
    if petit > 0.34 and r.uniform() < T.fissures:
        ligne, v = _fissure(C, r)
        large = r.uniform(0.0035, 0.0075)
        for k in (-2.2, -1.0, 0.0, 1.0, 2.2):
            points.append(ligne + v * large * k)
        fente = (ligne, v, large, r.uniform(0.008, 0.020), r.uniform(-0.005, 0.005) if not T.plein else -r.uniform(0.0, 0.004))

    q = np.concatenate([bord, *points])
    garde = np.ones(len(q), bool)
    garde[len(bord):] = shapely.contains_xy(C.buffer(-0.05 * ro), q[len(bord):, 0], q[len(bord):, 1])
    q = q[garde]
    _, i = np.unique(np.round(q / 0.0011), axis=0, return_index=True)          # deux points au même endroit feraient un triangle nul
    i = np.concatenate([np.arange(len(bord)), np.sort(i[i >= len(bord)])])
    q = q[i]

    # ---- la hauteur ----
    f = shapely.points(q)
    delta = shapely.distance(C.exterior, f)
    delta[:len(bord)] = 0
    proche = shapely.get_coordinates(shapely.line_interpolate_point(C.exterior, shapely.line_locate_point(C.exterior, f)))
    v3 = lambda p, e, o=2, g=0: volume(np.column_stack([p, np.zeros(len(p))]), e, o, graine + g)
    a = ro * np.clip(0.95 + 1.15 * v3(proche, 0.15, 2, 1), 0.30, 2.1)
    k = np.clip(1 - delta / a, 0, 1)
    z = h - a * (1 - np.sqrt(np.clip(1 - k * k, 0, 1)))
    vague = T.houle * (v3(q, 0.34, 2, 2) + 0.45 * v3(q, 0.10, 2, 3))
    if T.plein:
        vague = np.minimum(vague - 0.35 * T.houle, 0)
    z = z + vague * lisse(delta, 0, 0.03) + T.bombe * r.uniform(0.0, 1.25) * lisse(delta, 0.0, min(0.13, 0.30 * petit))
    creux = 0.62 * np.exp(-delta / 0.0075) + 0.16 * np.exp(-delta / 0.035)
    arete = 0.62 * np.exp(-((delta - 0.55 * a) / (0.55 * a)) ** 2) * np.clip(0.75 + 1.1 * v3(q, 0.07, 2, 4), 0.1, 1.3)
    ton = 0.16 * v3(q, 0.45, 2, 5)
    rugueux = v3(q, 0.030, 2, 6)
    for genre, c, rho, dp, frais in accidents:
        d = np.linalg.norm(q - c, axis=1)
        ou = d < 1.6 * rho
        if not ou.any():
            continue
        if genre == "trou":
            e = np.clip(1 - (d[ou] / rho) ** 2, 0, 1)
            z[ou] -= dp * np.sqrt(e)
            creux[ou] = np.maximum(creux[ou], np.clip(1.25 - d[ou] / rho, 0, 1))
            continue
        d = d[ou] * (1 + 0.26 * v3(q[ou], 0.6 * rho + 0.012, 2, 7))
        if genre == "éclat":                                # la cassure a la forme d'un fond de coquille
            R = rho * rho / (2 * dp) + dp / 2
            fond_ = h - dp + R - np.sqrt(np.clip(R * R - d * d, 0, None))
        else:                                               # un coin qui a sauté laisse un plan incliné
            fond_ = h - dp * (1 - d / rho) - 0.10 * rho
        fond_ = np.where(d < rho, fond_ + 0.0030 * rugueux[ou], np.inf)
        prend = fond_ < z[ou]
        z[ou] = np.where(prend, fond_, z[ou])
        i = np.flatnonzero(ou)[prend]
        arete[i] = np.maximum(arete[i] * 0.3, 0.20 + 0.62 * frais)
        creux[i] = np.minimum(creux[i], 0.34 * (1 - frais) + 0.5 * np.exp(-delta[i] / 0.005))
        ton[i] += 0.16 * frais
    if fente:
        ligne, v, large, dp, marche = fente
        l = shapely.LineString(ligne)
        d = shapely.distance(l, f)
        p = shapely.get_coordinates(shapely.line_interpolate_point(l, shapely.line_locate_point(l, f)))
        cote = np.sign((q - p) @ v)
        z = z + np.where(cote > 0, marche, 0.0) - dp * np.clip(1 - d / (1.25 * large), 0, 1)
        creux = np.maximum(creux, np.clip(1.5 - d / large, 0, 1))
        arete = np.maximum(arete, 0.42 * np.exp(-((d - 2.0 * large) / large) ** 2))
    if T.coulures:                                          # la pluie de huit siècles, depuis le joint du dessus
        haut = C.bounds[3] - q[:, 1]
        for x in r.uniform(C.bounds[0], C.bounds[2], r.poisson(1.2 * (C.bounds[2] - C.bounds[0]))):
            l = r.uniform(0.12, 0.55)
            creux = np.maximum(creux, r.uniform(0.18, 0.42) * np.exp(-haut / l) * np.exp(-((q[:, 0] - x + 0.02 * np.sin(9 * haut)) / r.uniform(0.018, 0.055)) ** 2))
    z = z + (q - centre) @ np.asarray(pente)
    if T.plein:
        z = np.minimum(z, h + np.abs((q - centre) @ np.asarray(pente)))
    z = np.maximum(z, fond + 0.004)

    t = Delaunay(q).simplices
    c = q[t].mean(1)
    u, w = q[t[:, 1]] - q[t[:, 0]], q[t[:, 2]] - q[t[:, 0]]
    aire = u[:, 0] * w[:, 1] - u[:, 1] * w[:, 0]
    t = np.where((aire < 0)[:, None], t[:, ::-1], t)[(np.abs(aire) > 1e-8) & shapely.contains_xy(shapely.Polygon(bord).buffer(1e-6), c[:, 0], c[:, 1])]
    return np.column_stack([q, z]), t, len(bord), ton, np.clip(creux, 0, 1), np.clip(arete, 0, 1)


def mortier(poly, interieur, r, graine, fond, pas=0.07):
    """Le joint d'une pierre : du bord de sa case jusque sous elle. Creusé, granuleux, parfois parti."""
    S = shapely.Polygon(poly).buffer(0.003, join_style="mitre")
    I = shapely.Polygon(interieur).buffer(-0.012)
    if I.is_empty or I.geom_type != "Polygon":
        return None
    a = _tour(S.exterior, pas)
    b = shapely.get_coordinates(shapely.line_interpolate_point(I.exterior, shapely.line_locate_point(I.exterior, shapely.points(a))))
    q = np.concatenate([a, a * 0.5 + b * 0.5, b])
    n = volume(np.column_stack([q, np.full(len(q), 3.3)]), 0.16, 3, 77) if graine is None else volume(np.column_stack([q, np.full(len(q), 3.3)]), 0.16, 3, graine)
    parti = lisse(volume(np.column_stack([q, np.full(len(q), 8.1)]), 0.55, 2, 78), 0.10, 0.30)
    z = np.maximum(-0.010 + 0.009 * n - 0.030 * parti, fond + 0.002)
    k = len(a)
    i = np.arange(k)
    j = np.roll(i, -1)
    t = np.concatenate([np.concatenate([np.stack([o + i, o + j, o + k + j], 1), np.stack([o + i, o + k + j, o + k + i], 1)]) for o in (0, k)])
    return np.column_stack([q, z]), t, np.clip(0.55 + 0.45 * parti - 0.25 * n, 0.3, 1.0)
