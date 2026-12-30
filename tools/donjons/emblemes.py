"""Les douze emblèmes, un par donjon : une silhouette et une blessure. Dessins originaux d'AELYRA, tracés par ce fichier.

Chaque emblème tient dans un cercle de rayon 1, reste lisible à trente pixels et se reconnaît sans sa couleur. Les stèles et les bannières en font du relief,
les écrans du jeu en reçoivent l'image blanche. `contours(donjon)` rend des anneaux orientés : dehors dans le sens direct, trous dans l'autre.
"""
from __future__ import annotations

from functools import lru_cache

import numpy as np

# (emblème, ce qu'il montre, couleur sRVB)
EMBLEMES = {
    "dg_underways": ("casque", "un casque à une seule fente, au-dessus de trois lignes de marée", "#A3261B"),
    "dg_memory_gallery": ("masque", "un masque de plâtre sans bouche, fendu du front au menton", "#D9C7B8"),
    "dg_low_sluices": ("vanne", "une roue de vanne à demi noyée, et son reflet qui se défait", "#2FA39A"),
    "dg_absent_house": ("chaise", "une chaise dont le dossier garde la forme de la personne absente, entre deux couverts", "#E3C878"),
    "dg_oath_registry": ("plume", "une plume brisée puis recousue, sur un mot rayé", "#3B4F9E"),
    "dg_rusted_anchor": ("ancre", "une ancre plantée dans une ligne de pouls", "#B5562A"),
    "dg_mute_furnace": ("louche", "une louche de coulée qui penche, et sa goutte", "#FF8A2A"),
    "dg_halmyre_gate": ("lance", "une lance dressée entre deux piliers creusés par les veilleurs", "#C9D3DF"),
    "dg_cut_bridge": ("pont", "un pont de cordes auquel il manque une planche", "#8FA0A3"),
    "dg_dead_beacon": ("lentille", "une lentille de phare fêlée, et ses deux faisceaux qui ne s'accordent pas", "#9FE0C0"),
    "dg_breach": ("porte", "une porte entrouverte, son heurtoir et sa fente à lettres", "#7A4E9A"),
    "dg_thousand_names": ("cloche", "une cloche fendue couverte de noms, dont le battant est un clou", "#D9A441"),
}


# ---- outils de dessin ---------------------------------------------------------------------------------------------------------------
def _poly(p):
    from shapely.geometry import Polygon
    return Polygon(np.asarray(p, float)).buffer(0)


def _disque(x, y, r, ry=None, n=24):
    from shapely import affinity
    from shapely.geometry import Point
    return affinity.scale(Point(x, y).buffer(1.0, quad_segs=n), r, ry or r, origin=(x, y))


def _boite(x0, y0, x1, y1, r=0.0):
    from shapely.geometry import box
    return box(x0 + r, y0 + r, x1 - r, y1 - r).buffer(r, quad_segs=6) if r else box(x0, y0, x1, y1)


def _trait(p, large, rond=True):
    """Un trait d'épaisseur constante, ou variable si `large` est une liste (une valeur par point)."""
    from shapely import union_all
    from shapely.geometry import LineString, Point
    p = np.asarray(p, float)
    if np.ndim(large) == 0:
        return LineString(p).buffer(large / 2, cap_style="round" if rond else "flat", join_style="round", quad_segs=8)
    ronds = [Point(*q).buffer(max(l, 1e-3) / 2, quad_segs=8) for q, l in zip(p, large)]
    return union_all([a.union(b).convex_hull for a, b in zip(ronds, ronds[1:])])


def _courbe(p, n=24):
    from .formes import courbe
    return courbe([(*q, 0.0) for q in p], n)[:, :2]


def _vague(x0, x1, y, creux, longueur, phase, large, n=40):
    """Une ligne de marée : elle ondule et s'amincit aux deux bouts."""
    x = np.linspace(x0, x1, n)
    s = (x - x0) / (x1 - x0)
    return _trait(np.column_stack([x, y + creux * np.sin(2 * np.pi * x / longueur + phase)]), large * np.clip(np.sin(np.pi * s) * 1.7, 0.16, 1.0))


def _place(g, dx=0.0, dy=0.0, e=1.0, tourne=0.0):
    from shapely import affinity
    return affinity.translate(affinity.scale(affinity.rotate(g, tourne, origin=(0, 0)), e, e, origin=(0, 0)), dx, dy)


def _miroir(g):
    from shapely import affinity
    return affinity.scale(g, -1, 1, origin=(0, 0))


def _u(*g):
    from shapely import union_all
    return union_all(g)


# ---- les douze ---------------------------------------------------------------------------------------------------------------------------
def casque():
    c = lambda *p: _courbe(p, 14).tolist()
    d = [(0.0, -0.82), *c((0.10, -0.815), (0.25, -0.77), (0.325, -0.62), (0.40, -0.24)), *c((0.435, -0.165), (0.68, -0.20), (0.97, -0.345)), *c((0.985, -0.31), (0.90, -0.10), (0.70, 0.045), (0.585, 0.17), (0.555, 0.42), (0.43, 0.70), (0.21, 0.90), (0.0, 0.97))]
    g = _poly(d + [(-x, y) for x, y in d[::-1]]).difference(_boite(-0.31, -0.385, 0.31, -0.235, 0.012))
    cerclage = _trait(_courbe([(-0.62, 0.035), (-0.30, -0.055), (0.0, -0.078), (0.30, -0.055), (0.62, 0.035)], 24), 0.036, False)     # le cercle de cuivre qui tient le bord
    return _u(_place(g.difference(cerclage), 0, 0.32, 0.70), _vague(-0.74, 0.66, -0.44, 0.045, 0.80, 0.3, 0.095), _vague(-0.58, 0.86, -0.64, 0.045, 0.86, 2.2, 0.095), _vague(-0.62, 0.52, -0.84, 0.040, 0.78, 4.0, 0.085))


def masque():
    t = np.linspace(0, 2 * np.pi, 72, endpoint=False)
    c, s = np.cos(t), np.sin(t)
    visage = np.column_stack([0.66 * np.sign(c) * np.abs(c) ** 0.86 * (1 - 0.20 * np.clip(-s, 0, 1) ** 1.4), np.where(s > 0, 0.82, 0.94) * np.sign(s) * np.abs(s) ** 0.92 + 0.06])
    g = _poly(visage)
    oeil = _poly([(-0.17, 0.05), (-0.28, 0.155), (-0.42, 0.165), (-0.55, 0.06), (-0.44, -0.015), (-0.29, -0.02)]).buffer(-0.01).buffer(0.02)      # tombant vers la tempe : il est triste
    nez = _u(_trait([(-0.045, 0.02), (-0.075, -0.26)], (0.018, 0.045)), _trait([(-0.075, -0.26), (0.02, -0.285)], 0.035))
    g = g.difference(_u(oeil, _miroir(oeil), nez))
    fente = [(0.20, 1.05), (0.155, 0.74), (0.265, 0.55), (0.205, 0.34), (0.31, 0.17), (0.235, -0.12), (0.335, -0.34), (0.225, -0.58), (0.27, -0.75), (0.19, -1.05)]
    trace = _trait(fente, (0.10, 0.075, 0.05, 0.07, 0.05, 0.055, 0.045, 0.06, 0.05, 0.07))
    droite = _poly(fente + [(1.3, -1.05), (1.3, 1.05)])
    morceau = _place(g.intersection(droite).difference(trace), 0.055, -0.075)                # l'éclat de droite a glissé
    ruban = _trait(_courbe([(-0.64, 0.24), (-0.82, 0.02), (-0.76, -0.30), (-0.90, -0.62), (-0.80, -0.86)]), np.linspace(0.075, 0.05, 24))
    return _u(g.difference(_u(droite, trace)), morceau, ruban.difference(g.buffer(0.045)))


def vanne():
    t = np.linspace(0, 2 * np.pi, 5, endpoint=False) + 0.30
    roue = _disque(0, 0.12, 0.84).difference(_disque(0, 0.12, 0.655))
    rayons = [_trait(np.column_stack([r * np.cos(a + 0.30 * r) * 0.84, 0.12 + r * np.sin(a + 0.30 * r) * 0.84]), 0.125) for a in t for r in [np.linspace(0.1, 0.90, 9)]]
    crans = [_disque(0.84 * np.cos(a + 0.27), 0.12 + 0.84 * np.sin(a + 0.27), 0.115) for a in t]
    moyeu = _disque(0, 0.12, 0.215).difference(_boite(-0.075, 0.045, 0.075, 0.195))
    tout = _u(roue, *rayons, *crans).difference(_disque(0, 0.12, 0.27)).union(moyeu)
    x = np.linspace(-1.1, 1.1, 90)
    eau = lambda y, p: np.column_stack([x, y + 0.055 * np.sin(2 * np.pi * x / 0.86 + p)])
    hors = _poly(np.vstack([eau(-0.16, 0.4), [(1.1, 1.3), (-1.1, 1.3)]]))
    reflet = []                                             # sous l'eau, la roue se défait en bandes
    for k, (y, e, q) in enumerate(((-0.265, 0.105, 0.92), (-0.455, 0.095, 0.80), (-0.635, 0.080, 0.60), (-0.79, 0.060, 0.36))):
        reflet.append(_vague(-q + 0.07 * (-1) ** k, q + 0.07 * (-1) ** k, y, 0.045, 0.86, 0.4 + 0.9 * k, e))
    return _u(tout.intersection(hors), *reflet)


def chaise():
    dossier = _u(_poly([(-0.42, -0.30), (-0.46, 0.55), (-0.36, 0.80), (0.0, 0.93), (0.36, 0.80), (0.46, 0.55), (0.42, -0.30)]).buffer(0.03), _disque(-0.45, 0.70, 0.085), _disque(0.45, 0.70, 0.085))
    absent = _u(_disque(0, 0.43, 0.165, 0.20), _poly([(-0.075, 0.27), (0.075, 0.27), (0.10, 0.15), (0.25, 0.06), (0.30, -0.14), (-0.30, -0.14), (-0.25, 0.06), (-0.10, 0.15)]).buffer(0.018))
    siege = _boite(-0.53, -0.36, 0.53, -0.20, 0.035)
    pieds = _u(*[_trait([(s * 0.44, -0.33), (s * 0.41, -0.62), (s * 0.47, -0.93)], (0.125, 0.085, 0.105)) for s in (-1, 1)], _trait([(-0.40, -0.62), (0.40, -0.62)], 0.055))
    fourchette = _u(_trait([(-0.80, -0.92), (-0.80, 0.02)], (0.10, 0.062)), _trait([(-0.90, 0.40), (-0.895, 0.18), (-0.80, 0.07), (-0.705, 0.18), (-0.70, 0.40)], 0.052), _trait([(-0.80, 0.07), (-0.80, 0.40)], 0.052))
    couteau = _u(_trait([(0.80, -0.92), (0.80, -0.22)], (0.10, 0.072)), _poly([(0.75, -0.18), (0.86, -0.18), (0.885, 0.12), (0.84, 0.36), (0.765, 0.44)]))
    return _u(dossier.difference(absent), siege, pieds, fourchette, couteau)


def plume():
    axe = _courbe([(-0.70, -0.60), (-0.36, -0.20), (0.02, 0.22), (0.36, 0.56), (0.66, 0.98)], 40)
    s = np.linspace(0, 1, 40)
    tg = np.gradient(axe, axis=0)
    tg /= np.linalg.norm(tg, axis=1, keepdims=True)
    no = np.column_stack([-tg[:, 1], tg[:, 0]])
    large = 0.30 * np.clip((s - 0.20) / 0.16, 0, 1) ** 0.6 * np.clip((1.03 - s) / 0.42, 0, 1) ** 0.55
    barbe = _poly(np.vstack([axe + no * (large * 1.05)[:, None], (axe - no * (large * 0.82)[:, None])[::-1]]))
    hampe = _trait(axe, 0.052 - 0.030 * s)
    entailles = [_trait([axe[k] + no[k] * g * 0.045 - tg[k] * 0.0, axe[k] + no[k] * g * 0.40 - tg[k] * 0.20], (0.012, 0.055)) for k, g in ((17, 1), (24, -1), (30, 1), (33, -1))]
    rainure = _trait(axe[8:], 0.030)                        # le tuyau se lit en creux dans les barbes
    bec = _poly([(-0.70, -0.60), (-0.615, -0.555), (-0.665, -0.505), (-0.865, -0.80)]).buffer(0.012)
    corps = _u(barbe.difference(_u(rainure, *entailles)), _trait(axe[:14], 0.062), bec)
    k = 20                                                  # la cassure, et les points de suture
    c, a, b = axe[k], tg[k], no[k]
    casse = _trait([c + b * 0.50 + a * 0.03, c + b * 0.16 - a * 0.05, c - b * 0.02 + a * 0.05, c - b * 0.20 - a * 0.03, c - b * 0.50 + a * 0.04], 0.070)
    points = [_trait([c + b * q - a * 0.115, c + b * (q + 0.02) + a * 0.115], 0.050) for q in (0.17, 0.0, -0.155)]
    ligne = _u(_boite(-0.40, -0.90, 0.30, -0.80, 0.03), _boite(0.40, -0.90, 0.80, -0.80, 0.03))
    raye = _trait([(-0.46, -0.77), (0.36, -0.93)], 0.050)
    return _u(corps.difference(casse), *points, ligne.difference(raye.buffer(0.030)), raye)


def ancre():
    fut = _trait([(0, 0.62), (0, -0.62)], (0.105, 0.135))
    jas = _u(_trait([(-0.42, 0.42), (0.42, 0.42)], (0.085, 0.085)), _disque(-0.43, 0.42, 0.075), _disque(0.43, 0.42, 0.075))
    organeau = _disque(0, 0.80, 0.175).difference(_disque(0, 0.80, 0.092))
    bras = _u(*[_trait(_courbe([(0, -0.62), (s * 0.34, -0.52), (s * 0.60, -0.26), (s * 0.68, 0.0)]), np.linspace(0.16, 0.085, 24)) for s in (-1, 1)])
    pattes = _u(*[_poly([(s * 0.70, 0.17), (s * 0.90, -0.12), (s * 0.66, -0.10), (s * 0.47, -0.17)]).buffer(0.01) for s in (-1, 1)])
    a = _place(_u(fut, jas, organeau, bras, pattes, _poly([(-0.10, -0.62), (0.10, -0.62), (0, -0.84)])), 0, 0.03)
    pouls = _trait([(-1.0, -0.62), (-0.66, -0.62), (-0.585, -0.50), (-0.49, -0.86), (-0.36, -0.33), (-0.235, -0.93), (-0.15, -0.62), (0.32, -0.62), (0.40, -0.70), (0.50, -0.46), (0.60, -0.78), (0.67, -0.62), (1.0, -0.62)], 0.070)
    return _u(a, pouls.difference(a.buffer(0.065)))


def louche():
    pot = _poly([(-0.52, 0.30), (0.50, 0.30), (0.68, 0.36), (0.52, 0.17), (0.43, -0.28), (0.28, -0.46), (-0.28, -0.46), (-0.43, -0.28)]).buffer(-0.02).buffer(0.035)
    cercles = _u(_boite(-0.60, 0.085, 0.60, 0.135), _boite(-0.60, -0.205, 0.60, -0.155))
    anse = _trait(_courbe([(-0.53, 0.05), (-0.62, 0.52), (0.0, 0.92), (0.60, 0.54), (0.50, 0.02)], 30), 0.080)
    croc = _disque(0.0, 0.93, 0.125).difference(_disque(0.0, 0.93, 0.055))
    corps = _place(_u(pot.difference(cercles), anse.difference(pot.buffer(0.035)), croc, _disque(-0.53, 0.05, 0.075), _disque(0.50, 0.02, 0.075)), -0.10, 0.10, 0.86, -27)
    from shapely import affinity
    bout = affinity.translate(affinity.scale(affinity.rotate(_disque(0.67, 0.34, 0.01), -27, origin=(0, 0)), 0.86, 0.86, origin=(0, 0)), -0.10, 0.10).centroid
    x, y = bout.x, bout.y
    filet = _trait([(x - 0.02, y), (x + 0.035, y - 0.10), (x + 0.045, y - 0.30)], (0.085, 0.075, 0.030))
    goutte = _poly(np.column_stack([x + 0.045 + 0.115 * np.sin(t) * np.sin(t / 2) ** 0.9 * np.ones_like(t), y - 0.515 + 0.165 * np.cos(t)])) if (t := np.linspace(0, 2 * np.pi, 40, endpoint=False)) is not None else None
    choc = _u(_trait([(x - 0.30, -0.93), (x + 0.36, -0.93)], (0.045, 0.045)), *[_trait([(x + 0.045 + s * 0.15, -0.86), (x + 0.045 + s * 0.27, -0.72)], (0.058, 0.03)) for s in (-1, 1)])
    return _u(corps, filet, goutte, choc)


def lance():
    pilier = _u(_boite(-0.90, -0.92, -0.36, -0.79, 0.02), _boite(-0.83, -0.80, -0.43, 0.56), _boite(-0.90, 0.55, -0.36, 0.68, 0.02), _boite(-0.84, 0.70, -0.42, 0.78, 0.02))
    niche = _u(_boite(-0.735, -0.62, -0.525, 0.16), _disque(-0.63, 0.16, 0.105))            # une place creusée par quatre cents ans de dos
    pas = _u(_disque(-0.675, -0.665, 0.04, 0.065), _disque(-0.585, -0.665, 0.04, 0.065))
    pilier = pilier.difference(_u(niche, pas))
    autre = _miroir(pilier).difference(_poly([(0.30, 0.86), (0.98, 0.86), (0.98, 0.40), (0.70, 0.30), (0.62, 0.44), (0.48, 0.38)]))     # l'autre a perdu sa tête
    fer = _poly([(0, 1.0), (0.135, 0.62), (0.105, 0.44), (0.045, 0.36), (-0.045, 0.36), (-0.105, 0.44), (-0.135, 0.62)]).difference(_trait([(0, 0.80), (0, 0.47)], (0.012, 0.030)))
    hampe = _u(_trait([(0, 0.36), (0, -0.90)], 0.072), _boite(-0.085, 0.27, 0.085, 0.325, 0.015), _boite(-0.075, 0.185, 0.075, 0.230, 0.015))
    fanion = _poly([(0.055, 0.14), (0.27, 0.10), (0.21, 0.01), (0.27, -0.09), (0.055, -0.07)])
    return _u(pilier, autre, fer, hampe, fanion)


def pont():
    def bord(s, u):                                         # deux cordes qui fuient et pendent
        return np.array([s * (0.80 - 0.56 * u), -0.86 + 1.36 * u - 0.10 * np.sin(np.pi * u)])
    u = np.linspace(0, 1, 9) ** 0.86
    planches = []
    for k in range(8):
        a, b = u[k] + 0.012, u[k] + (u[k + 1] - u[k]) * 0.66
        g, h = bord(-1, a), bord(1, a)
        i, j = bord(-1, b), bord(1, b)
        l = 0.09 * (1 - 0.55 * u[k])
        p = _poly([g - (l, 0), h + (l, 0), j + (l, 0), i - (l, 0)])
        if k == 3:                                          # celle qui manque : deux moignons
            p = p.difference(_poly([(-0.30, -0.6), (-0.36, -0.2), (-0.22, -0.02), (0.33, 0.1), (0.24, -0.18), (0.36, -0.45), (0.20, -0.62)]))
        planches.append(p)
    cordes = [_trait([bord(s, v) + (s * 0.10 * (1 - v * 0.55), 0.40 * (1 - 0.62 * v) - 0.10 * np.sin(np.pi * v)) for v in np.linspace(0, 1, 16)], np.linspace(0.075, 0.034, 16)) for s in (-1, 1)]
    suspentes = [_trait([bord(s, v) + (s * 0.05, 0.0), bord(s, v) + (s * 0.10 * (1 - v * 0.55), 0.40 * (1 - 0.62 * v) - 0.10 * np.sin(np.pi * v))], 0.034 * (1 - 0.4 * v)) for s in (-1, 1) for v in (0.30, 0.58, 0.82)]
    poteaux = [_trait([(s * 0.90, -0.92), (s * 0.885, -0.18)], (0.13, 0.11)) for s in (-1, 1)] + [_trait([(s * 0.255, 0.46), (s * 0.262, 0.86)], (0.066, 0.056)) for s in (-1, 1)]
    corbeau = _trait([(-0.262, 0.80), (0.262, 0.80)], 0.050)
    return _u(*planches, *cordes, *suspentes, *poteaux, corbeau)


def lentille():
    tige = []
    for r0, r1, trous in ((0.0, 0.235, ()), (0.315, 0.445, (90, 270)), (0.525, 0.655, (90, 270, 180, 0)), (0.735, 0.83, (90, 270))):
        c = _disque(0, 0, r1 * 0.88, r1).difference(_disque(0, 0, max(r0 * 0.88, 1e-3), max(r0, 1e-3))) if r0 else _disque(0, 0, r1 * 0.88, r1)
        for a in trous:
            c = c.difference(_trait([(0, 0), (np.cos(np.radians(a)), np.sin(np.radians(a)))], 0.055))
        tige.append(c)
    g = _u(*tige, _boite(-0.30, 0.875, 0.30, 0.965, 0.02), _boite(-0.38, -0.975, 0.38, -0.875, 0.02))
    felure = _u(_trait([(0.36, 0.86), (0.20, 0.50), (0.30, 0.31), (0.06, 0.05), (0.13, -0.16), (-0.13, -0.42), (-0.06, -0.60), (-0.26, -0.88)], (0.075, 0.055, 0.045, 0.06, 0.045, 0.055, 0.045, 0.07)), _trait([(0.06, 0.05), (-0.20, 0.13), (-0.40, 0.05)], (0.055, 0.035, 0.012)), _trait([(0.13, -0.16), (0.36, -0.26), (0.50, -0.22)], (0.045, 0.032, 0.010)))
    faisceaux = _u(_poly([(-0.80, 0.045), (-1.0, 0.13), (-1.0, -0.11), (-0.80, -0.045)]), _poly([(0.80, 0.12), (0.99, 0.30), (1.0, 0.07), (0.80, 0.03)]))     # celui de droite ment un peu
    return _u(g.difference(felure), faisceaux)


def porte():
    arc = lambda l, h, y0: _u(_boite(-l, y0, l, h - l * 0.92), _disque(0, h - l * 0.92, l, l * 0.92))
    cadre = arc(0.68, 0.96, -0.90).difference(arc(0.52, 0.80, -0.95))
    vide = arc(0.455, 0.735, -0.90)
    # le battant tourne vers nous : son bord libre avance, plus haut et plus bas que la charnière
    battant = _poly([(-0.455, -0.88), (0.14, -0.985), (0.14, 0.80), (0.02, 0.785), (-0.12, 0.70), (-0.30, 0.55), (-0.42, 0.36), (-0.455, 0.25)]).intersection(_boite(-0.455, -1.0, 0.20, 0.86))
    joints = _u(_trait([(-0.265, -1.0), (-0.265, 0.9)], 0.030), _trait([(-0.075, -1.0), (-0.075, 0.9)], 0.034))
    heurtoir = _u(_disque(-0.075, 0.16, 0.175).difference(_disque(-0.075, 0.16, 0.100)), _disque(-0.075, 0.335, 0.068), _disque(-0.075, -0.015, 0.060))
    fente = _boite(-0.225, -0.42, 0.075, -0.335, 0.02)
    b = battant.difference(_u(joints, heurtoir.buffer(0.045), fente)).union(heurtoir)
    rai = _poly([(0.215, -0.90), (0.215, 0.66), (0.30, 0.55), (0.36, -0.90)]).intersection(vide)       # la lumière de l'autre côté
    sol = _poly([(0.215, -0.93), (0.365, -0.93), (0.82, -1.0), (0.24, -1.0)])
    seuil = _u(_boite(-0.82, -0.99, -0.50, -0.88, 0.02), _boite(0.56, -0.965, 0.82, -0.88, 0.02))
    return _u(cadre, b, rai, seuil, sol)


def cloche():
    d = [(0.0, 0.70), (0.20, 0.69), (0.33, 0.60), (0.39, 0.40), (0.43, 0.10), (0.52, -0.16), (0.70, -0.36), (0.75, -0.48), (0.0, -0.48)]
    p = np.vstack([_courbe(d[:-1], 30), [(0.75, -0.50)], [(-0.75, -0.50)], (_courbe(d[:-1], 30) * (-1, 1))[::-1]])
    robe = _poly(p)
    levre = _boite(-0.80, -0.585, 0.80, -0.445, 0.055)
    anse = _u(_trait(_courbe([(-0.17, 0.68), (-0.20, 0.86), (0.0, 0.94), (0.20, 0.86), (0.17, 0.68)], 16), 0.080), _boite(-0.25, 0.655, 0.25, 0.715, 0.02))
    noms = []                                               # des noms, serrés, de longueurs inégales
    for y, xs in ((0.39, ((-0.27, -0.10), (-0.05, 0.18))), (0.245, ((-0.31, -0.02), (0.03, 0.12))), (0.10, ((-0.33, -0.20), (-0.15, 0.13))), (-0.045, ((-0.37, -0.09), (-0.04, 0.15))), (-0.19, ((-0.42, -0.24), (-0.19, 0.10))), (-0.335, ((-0.52, -0.20), (-0.14, 0.07)))):
        noms += [_boite(a, y - 0.026, b, y + 0.026, 0.02) for a, b in xs]
    fente = _trait([(0.33, -0.62), (0.29, -0.40), (0.36, -0.27), (0.24, -0.06), (0.31, 0.10), (0.24, 0.26)], (0.095, 0.075, 0.060, 0.055, 0.040, 0.010))
    clou = _u(_boite(-0.155, -0.70, 0.155, -0.625, 0.015), _poly([(-0.058, -0.72), (0.058, -0.72), (0.030, -0.93), (0.0, -1.0), (-0.030, -0.93)]))
    return _u(_u(robe, levre).difference(_u(fente, *noms)), anse, clou)


def _sans_miettes(g, mini=0.0022):
    """Retire les éclats trop petits pour être brodés, gravés ou lus."""
    from shapely.geometry import MultiPolygon
    return MultiPolygon([q for q in getattr(g, "geoms", [g]) if q.area >= mini])


@lru_cache
def forme(donjon):
    """La surface de l'emblème, centrée et mise à l'échelle du cercle de rayon 1."""
    from shapely import affinity
    g = _sans_miettes(globals()[EMBLEMES[donjon][0]]())
    x0, y0, x1, y1 = g.bounds
    p = np.concatenate([np.array(q.exterior.coords) for q in getattr(g, "geoms", [g])])
    c = np.array([(x0 + x1) / 2, (y0 + y1) / 2])
    return affinity.scale(affinity.translate(g, *(-c)), *(2 * (1 / np.linalg.norm(p - c, axis=1).max(),)), origin=(0, 0))


def contours(donjon, fin=0.004):
    """Anneaux orientés, simplifiés à `fin` près : dehors dans le sens direct, trous dans l'autre."""
    from shapely.geometry.polygon import orient
    g = forme(donjon).simplify(fin)
    r = []
    for q in getattr(g, "geoms", [g]):
        q = orient(q, 1.0)
        r += [np.array(a.coords)[:-1] for a in (q.exterior, *q.interiors) if len(a.coords) > 3]
    return r


def image(donjon, cote=512, marge=0.06, couleur=(255, 255, 255)):
    """L'emblème seul sur fond transparent, bords lissés."""
    from PIL import Image, ImageDraw
    k = 4
    n = cote * k
    a = Image.new("L", (n, n), 0)
    d = ImageDraw.Draw(a)
    e = n / 2 * (1 - marge)
    for q in getattr(forme(donjon), "geoms", [forme(donjon)]):
        for i, an in enumerate((q.exterior, *q.interiors)):
            d.polygon([(n / 2 + x * e, n / 2 - y * e) for x, y in an.coords], fill=0 if i else 255)
    a = a.resize((cote, cote), Image.LANCZOS)
    im = Image.new("RGBA", (cote, cote), (*couleur, 0))
    im.putalpha(a)
    return im
