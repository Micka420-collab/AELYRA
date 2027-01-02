"""La Salle des Copies : une bibliothèque ronde sous une coquille, tenue par neuf côtes du Titan.

Le tambour est un mur de fenêtres hautes ; derrière le verre, les rayonnages de registres font des ombres. Le dôme est une valve de
coquille : ses côtes partent d'un umbo rejeté vers l'arrière et s'ouvrent en éventail sur la cour. Sous l'égout court une frise de
plumes et de bouches. Elle s'interrompt à chaque côte, et une fois sans raison : là, on a gratté la pierre.

La façade se dessine à plat, puis s'enroule sur le tambour (`rouler`) : x est un arc de cercle, y l'épaisseur du mur.
"""
from __future__ import annotations

import math

import numpy as np

from ..commun import kit
from ..commun.forge import TAU, Forge, arc, bezier, cercle, lineaire, lisser, rotation, unitaire
from ..commun.kit import CARRE, FACADE, baie, courbe, etoile
from .monuments_outils import (BLEU, BRONZE, IVOIRE, NUIT, VERT, Os, S, assises, bras, claveaux, collier, cycle, embrasure, fanal, fil_debout, finir,
                               ossature, pan_loin, paves, volute)

R, SOL, PERRON = 7.2, 1.0, 9.98                               # rayon du tambour, hauteur du sol de la salle, rayon de la dernière marche
Z_FRISE, Z_CORNICHE, Z_EGOUT, Z_DOME = 9.05, 10.25, 10.85, 17.55
UMBO, GODRONS, ALPHA = 2.6, 16, math.radians(78)
# Les écailles du dôme : vert de mer, sombre à l'umbo, pâle à la lèvre, comme une coquille qui a grandi. De quoi ne pas la confondre avec la tour.
MER = (("#8DB9B2", "#7DABA7", "#9AC4BA"), ("#5F9297", "#548489", "#6B9FA1"), ("#3F6D78", "#386471", "#477783"))
OMBRE_ECAILLES = 0.62                                          # ce que mille écailles se font d'ombre l'une à l'autre, quand on ne les modèle plus
FENETRES = ((-160, 2.3), (-122, 2.3), (-88, 2.3), (-56, 2.1), (-27.5, 1.6), (27.5, 1.6), (56, 2.1), (88, 2.3), (122, 2.3), (160, 2.3))
COTES = ((-140, 14.3), (-104.5, 15.6), (-72, 13.9), (-41.5, 15.1), (42.5, 14.2), (71, 15.9), (106, 13.7), (138.5, 15.2), (181, 16.1))   # azimut, hauteur du bout
CASSEE = 6                                                    # la côte qui a cassé, et qu'on a réparée
GRATTEE = (112, 134)                                          # la part de la frise qu'on a effacée


def rouler(p):
    """La façade s'enroule sur le tambour."""
    a, r = p[:, 0] / R, R - p[:, 1]
    return np.stack([r * np.sin(a), -r * np.cos(a), p[:, 2]], 1)


def abscisse(deg):
    return R * math.radians(deg)


# ================================================================================================ la coquille
def _valve(th, t, r):
    """La surface lisse : `th` depuis la façade, `t` de l'umbo (0) à l'égout (1), `r` le rayon de l'égout."""
    a = np.clip(t, 0, 1.0) * ALPHA
    v = np.sin(a) / math.sin(ALPHA)
    k = math.cos(ALPHA) ** 1.12
    h = (np.cos(a) ** 1.12 - k) / (1 - k)
    levre = 0.34 * np.clip((t - 0.88) / 0.12, 0, 1) ** 2
    x = (r * v + levre) * np.sin(th)
    y = UMBO * (1 - v) - (r * v + levre) * np.cos(th)
    return np.stack([x, y, Z_EGOUT + (Z_DOME - Z_EGOUT) * h + 0.10 * levre], -1)


def coque(th, t, h=0.0):
    """Le dôme godronné. `h` : hauteur ajoutée vers le dehors. Rend les points et les normales de la surface lisse."""
    th, t = np.broadcast_arrays(np.asarray(th, float), np.asarray(t, float))
    e = 1e-3
    du = _valve(th + e, np.maximum(t, 0.01), 7.85) - _valve(th - e, np.maximum(t, 0.01), 7.85)
    dv = _valve(th, np.maximum(t, 0.01) + e, 7.85) - _valve(th, np.maximum(t, 0.01) - e, 7.85)
    n = unitaire(np.cross(dv, du))
    n = np.where(np.sum(n * (_valve(th, t, 7.85) - (0, 0.8, 10.0)), -1, keepdims=True) < 0, -n, n)
    onde = np.abs(np.cos(GODRONS * th / 2)) ** 0.85
    p = _valve(th, t, 7.62 + 0.40 * onde)
    p[..., 2] -= 0.26 * onde * np.clip((t - 0.80) / 0.20, 0, 1) ** 2
    bombe = 0.66 * np.sin(np.clip(t, 0, 1) * math.pi / 2) ** 1.4 * onde
    return p + n * (bombe + h)[..., None], n


def _maree(f: Forge, t0, t1):
    """De loin, plus d'écailles : le dernier pan posé prend leur couleur moyenne, en dégradé de l'umbo (t = 0) à la lèvre (t = 1)."""
    p, n, uv, c, m = f.lots[-1]
    t = t0 + (t1 - t0) * uv[..., 1] / uv[..., 1].min()
    mers = np.array([np.mean([lineaire(x) for x in mer], 0) for mer in MER[::-1]])
    c = c.copy()
    c[..., :3] = OMBRE_ECAILLES * np.stack([np.interp(t, (0.18, 0.46, 0.80), mers[:, i]) for i in range(3)], -1)
    f.lots[-1] = (p, n, uv, c, m)


def _dome(f: Forge):
    """La valve : dix-huit godrons d'écailles, un jonc de cuivre dans chaque creux, qui finit en crosse au-dessus de l'égout."""
    pas = TAU / GODRONS
    if f.detail >= 2:
        m = cycle(f, 0, 0, GODRONS * 2, GODRONS)
        pan_loin(f, lambda u, v: tuple(np.moveaxis(coque(u * TAU, 0.05 + 0.95 * v)[0], -1, 0)), m, cycle(f, 0, 0, 6, 3), None, 0.1, dessous=None, centre=(0, 0.8, 11.0))
        _maree(f, 0.05, 1.0)
        f.matiere("bois_sombre", "#A89080")
        q = coque(np.arange(m) / m * TAU, 1.0)[0]              # les mêmes points que la lèvre : aucun jour entre les deux
        f.polygone(q[::-1])
        if f.detail == 2:
            f.matiere("cuivre_patine", "#C8D8D2")
            t = np.linspace(0.12, 1.0, 6)
            for k in range(GODRONS):
                th = (k + 0.5) * pas
                a, b = (coque(np.full(6, th + s), t, 0.07)[0] for s in (-0.028, 0.028))
                P = np.stack([a[:-1], a[1:], b[1:], b[:-1]], 1)
                N = np.repeat(unitaire(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]))[:, None], 4, 1)
                f.poser(P, N, np.tile(np.array([(0, 0), (1.2, 0), (1.2, 0.4), (0, 0.4)]), (5, 1, 1)))
        return
    for k in range(GODRONS):
        th = k * pas
        # Près de l'umbo les godrons se resserrent : on y met moins d'écailles, pas des écailles plus petites.
        for (t0, t1, col, rangs), mer in zip(((0.60, 1.0, 5, 9), (0.31, 0.62, 3, 6), (0.09, 0.33, 2, 5)), MER):
            def pan(u, v, th=th, t0=t0, t1=t1):
                u, v = np.asarray(u, float), np.asarray(v, float)
                t = t0 + (t1 - t0) * v
                w = pas * ((0.5 - 0.055 - 0.010 / np.maximum(t, 0.08)) if f.detail == 0 else 0.5)      # de loin, pas de fond : les pans se touchent sous le jonc
                return tuple(np.moveaxis(coque(th + (2 * u - 1) * w, t)[0], -1, 0))
            f.matiere("tuile")
            if f.detail:
                pan_loin(f, pan, 4, cycle(f, 0, 3), None, 0.05, dessous=None, centre=(0, 0.8, 11.0), matiere="tuile_rang")
                _maree(f, t0, t1)
            else:
                f.couverture(pan, col, rangs, epaisseur=0.05, leve=0.085, teintes=list(mer))
        # Le fond de la valve, entre les écailles et sous les joncs.
        f.matiere("cuivre_patine", "#6F8C88")
        a, b = th - pas / 2, th + pas / 2
        if f.detail == 0:
            pan_loin(f, lambda u, v: tuple(np.moveaxis(coque(a + (b - a) * u, 0.05 + 0.95 * v, -0.07)[0], -1, 0)), 4, 6, "#5E7A78", 0.04, dessous=None, centre=(0, 0.8, 11.0), matiere="cuivre_patine")
        # Le jonc et sa crosse.
        tb = th + pas / 2
        t = np.linspace(0.07, 1.0, cycle(f, 11, 7))
        q, n = coque(np.full(len(t), tb), t, 0.09)
        d = unitaire(q[-1] - q[-2])
        m = cycle(f, 11, 6)
        phi = np.linspace(0, TAU * 1.25, m + 1)[1:]
        r0 = 0.25 * (1 - 0.68 * phi / phi[-1])
        nd = unitaire(n[-1] - d * np.dot(n[-1], d))
        c = q[-1] + nd * 0.25
        g = c - nd * (r0 * np.cos(phi))[:, None] + d * (r0 * np.sin(phi))[:, None]
        r = np.concatenate([0.07 + 0.14 * t, np.linspace(0.18, 0.05, m)])
        f.matiere("cuivre_patine")
        f.tube(np.vstack([q, g]), np.stack([r, r * 0.85], 1), cycle(f, 6, 5), haut=n[0])
    # Les lignes de croissance : trois filets de cuivre qui suivent les godrons.
    for t, e in ((0.44, 0.05), (0.72, 0.06), (0.985, 0.06)):
        m = GODRONS * cycle(f, 6, 4)
        th = np.linspace(0, TAU, m + 1)
        f.matiere("cuivre_patine", "#C9A084" if t < 0.9 else None)
        f.tube(coque(th, np.full(m + 1, t), 0.11 if t < 0.9 else -0.025)[0], [(e, e * 0.8)] * (m + 1), cycle(f, 5, 4), bouts=False)
    # Le dessous de l'égout.
    f.matiere("bois_sombre", "#A89080")
    m = GODRONS * 4                                            # les mêmes points que la lèvre des pans, à tous les niveaux
    th = np.linspace(0, TAU, m + 1)
    e, i = coque(th, np.full(m + 1, 1.0))[0] - (0, 0, cycle(f, 0.03, 0.0)), np.column_stack([(R + 0.05) * np.sin(th), -(R + 0.05) * np.cos(th), 0 * th + Z_EGOUT + 0.02])
    for k in range(m):
        f.polygone([e[k + 1], e[k], i[k], i[k + 1]])


def _lanterne(f: Forge):
    """La lanterne sur l'umbo, deux oreilles de cuivre, et la girouette : une plume dans son encrier."""
    with f.repere((0, UMBO, 0)):
        z = Z_DOME - 0.10
        n = cycle(f, 8, 8, 8, 6)
        f.matiere("cuivre_patine")
        f.tour([(1.75, z - 0.12), (1.62, z + 0.10), (1.30, z + 0.22), (1.24, z + 0.42)] if f.detail < 2 else [(1.6, z - 0.1), (1.24, z + 0.42)], round(n * (1 + 0.75 * f.detail)), facettes=True)
        f.matiere("verre_chaud", None if f.detail < 2 else "#BED0EA")
        f.tour([(1.02, z + 0.42), (1.06, z + 1.95)], round(n * (1 + 0.75 * f.detail)), facettes=True)
        f.matiere("cuivre_patine")
        prof = [(1.10, z + 1.90), (1.42, z + 1.98), (1.30, z + 2.12), (0.86, z + 2.42), (0.52, z + 2.80), (0.24, z + 3.06), (0.16, z + 3.20), (0, z + 3.24)]
        f.tour(prof if f.detail < 2 else [prof[1], prof[4], prof[-1]], round(n * (1 + 0.75 * f.detail)), facettes=True)
        if f.detail < 2:
            f.matiere("bois_sombre", S.bois[0])
            for k in range(8):
                a = TAU * k / 8
                c, s = math.cos(a), math.sin(a)
                f.poutre((1.14 * c, 1.14 * s, z + 0.40), (1.20 * c, 1.20 * s, z + 1.98), 0.13, 0.13, 0.015, dessus=(c, s, 0))
            f.matiere("laiton", VERT)
            for h in (0.90, 1.42):
                f.tour([(1.05, z + h), (1.12, z + h), (1.12, z + h + 0.05), (1.05, z + h + 0.05)], round(8 * (1 + 0.75 * f.detail)), facettes=True)
            # Les oreilles de la valve, de part et d'autre de la charnière.
            for s in (-1, 1):
                q = [(1.0 * s, z - 0.55), (2.55 * s, z - 1.15), (2.85 * s, z - 0.55), (2.05 * s, z - 0.05), (1.45 * s, z + 0.62), (1.05 * s, z + 0.80)]
                f.matiere("cuivre_patine", "#C2D2C8")
                f.prisme(q, -0.10, 0.10, 0.03, base=FACADE, centre=(0, 0.35, 0))
                if f.detail == 0:
                    f.matiere("cuivre_patine")
                    for (x0, z0), (x1, z1) in zip([(1.1 * s, z + 0.5)] * 3, ((2.75 * s, z - 0.58), (2.1 * s, z - 0.12), (2.5 * s, z - 1.05))):
                        f.tube([(x0, 0.24, z0 - 0.5), (x1, 0.24, z1)], [0.03, 0.055], 4)
        f.prise("Lumiere_Lanterne", (0, 0, z + 1.2))
        # L'encrier et la plume : la girouette. Elle penche, comme une plume qu'on vient de poser.
        z += 3.18
        f.prise("Girouette", (0, 0, z))
        f.matiere("laiton", BRONZE)
        f.tour([(0.10, z), (0.24, z + 0.10), (0.24, z + 0.28), (0.12, z + 0.36), (0.0, z + 0.37)] if f.detail < 2 else [(0.24, z), (0, z + 0.37)], cycle(f, 10, 8, 10, 12))
        with f.repere((0, 0, z + 0.30), base=rotation("y", math.radians(20))):
            _plume(f, 0, 0, 1.16, 0.06, matiere="laiton", teinte=None, double=True)


# ================================================================================================ la frise
def _plume(f: Forge, x, z, h, relief=0.06, penche=0.0, matiere="calcaire_lisse", teinte=IVOIRE, double=False):
    """Une plume debout, pointe en bas, posée sur la façade. Ses barbes s'ouvrent en deux endroits."""
    g = [(0.0, 0.0), (0.020, 0.16), (0.085, 0.26), (0.115, 0.40), (0.105, 0.52), (0.060, 0.50), (0.118, 0.62), (0.110, 0.80), (0.055, 0.95), (-0.02, 1.0)]
    d = [(-0.090, 0.90), (-0.135, 0.72), (-0.075, 0.70), (-0.130, 0.56), (-0.115, 0.38), (-0.060, 0.24), (-0.016, 0.15)]
    if f.detail:
        g, d = [(0.0, 0.0), (0.10, 0.30), (0.118, 0.66), (0.0, 1.0)], [(-0.13, 0.70), (-0.11, 0.32)]
    q = np.array(g + d) * h * (1.25, 1.0)
    q[:, 0] += 0.10 * h * (q[:, 1] / h) ** 2                 # elle se courbe un peu
    a = math.radians(penche)
    q = q @ np.array([[math.cos(a), math.sin(a)], [-math.sin(a), math.cos(a)]])
    f.matiere(matiere, teinte)
    f.prisme(q, -relief if double else 0, relief, 0.010, base=FACADE, centre=(x, 0, z), sans=() if double else ("bas",))
    if f.detail == 0:
        t = np.linspace(-0.05, 0.93, 6)
        r = np.column_stack([0.10 * h * t ** 2, t * h]) @ np.array([[math.cos(a), math.sin(a)], [-math.sin(a), math.cos(a)]])
        for s in (-1, 1) if double else (-1,):
            f.tube(np.column_stack([x + r[:, 0], np.full(6, s * relief), z + r[:, 1]]), 0.020 * (1 - 0.6 * np.linspace(0, 1, 6)) * max(1, h), 4)


def _bouche(f: Forge, x, z, l, ouverte=0.10, teinte=IVOIRE, matiere="calcaire_lisse"):
    """Deux lèvres en relief. `ouverte` : ce qui les sépare, en part de leur largeur."""
    w = l / 2
    f.matiere(matiere, teinte)
    n = cycle(f, 6, 5)
    haut = np.array([(-w, 0.0, 0), (-0.55 * w, 0.115 * l, 0), (-0.18 * w, 0.150 * l, 0), (0, 0.120 * l, 0), (0.18 * w, 0.150 * l, 0), (0.55 * w, 0.115 * l, 0), (w, 0.0, 0)])
    bas = np.array([(-w, 0.0, 0), (-0.55 * w, -0.105 * l, 0), (0, -0.165 * l, 0), (0.55 * w, -0.105 * l, 0), (w, 0.0, 0)])
    for q, r, s in ((haut, np.array([0.010, 0.050, 0.068, 0.056, 0.068, 0.050, 0.010]), 1), (bas, np.array([0.010, 0.066, 0.086, 0.066, 0.010]), -1)):
        p = np.column_stack([x + q[:, 0], np.full(len(q), -0.045), z + q[:, 1] * (0.55 + ouverte * 4) + s * 0.02 * l])
        f.tube(p, np.stack([r * l, r * l * 0.95], 1), n, haut=(0, -1, 0), bouts=False)
    if f.detail == 0:
        # Le noir entre les deux : il va jusqu'au milieu des lèvres, aucun coin de pierre claire ne reste.
        f.matiere("calcaire_lisse", "#33363C")
        k = 0.55 + ouverte * 4
        f.polygone([(x + a, -0.040, z + b * k + 0.02 * l) for a, b, _ in haut[::-1]] + [(x + a, -0.040, z + b * k - 0.02 * l) for a, b, _ in bas[1:-1]])


def _frise(f: Forge):
    """Plumes et bouches en alternance. À chaque côte la frise s'arrête ; et sur vingt degrés, quelqu'un a tout gratté."""
    f.matiere("calcaire_lisse", "#B3A895")
    m = cycle(f, 40, 20, 14, 10)
    f.nappe(lambda u, v: ((2 * u - 1) * math.pi * R, 0 * u - 0.03, Z_FRISE + (Z_CORNICHE - Z_FRISE) * v), m * (1 + f.detail), 1)
    if f.detail >= 2:
        return
    os_ = [abscisse(a) for a, _ in COTES] + [abscisse(181 - 360)]
    n = 44
    pas = TAU * R / n
    for k in range(n):
        x = -math.pi * R + (k + 0.5) * pas
        deg = math.degrees(x / R)
        if min(abs(x - o) for o in os_) < 0.62:
            continue
        zc = (Z_FRISE + Z_CORNICHE) / 2
        if GRATTEE[0] < deg < GRATTEE[1]:
            # Des coups de ciseau, rien d'autre.
            if f.detail == 0:
                f.matiere("calcaire_taille", "#8E8778")
                for _ in range(5):
                    a, b = f.alea.uniform(-0.42, 0.42), f.alea.uniform(-0.30, 0.30)
                    l, t = f.alea.uniform(0.10, 0.24), math.radians(f.alea.uniform(28, 52))
                    d = np.array([math.cos(t), 0, math.sin(t)]) * l
                    f.poutre(np.array([x + a, -0.035, zc + b]) - d, np.array([x + a, -0.035, zc + b]) + d, 0.022, 0.03, 0, dessus=(0, -1, 0))
            continue
        if k % 2:
            _plume(f, x + 0.02, zc - 0.54, 1.06, 0.13, penche=f.alea.uniform(-14, 10))
        else:
            _bouche(f, x, zc, 0.96, f.alea.uniform(0.02, 0.17))


# ================================================================================================ le tambour
def _livres(f: Forge, x, z, l, y=0.40):
    """Une étagère de registres vue à contre-jour : des dos épais, des trous, deux ou trois volumes qui penchent."""
    C, D, T, K = [], [], [], []
    teintes = [lineaire(c) for c in ("#8A4A3A", "#5A6A78", "#6E5A3E", "#4E6A5A", "#7A6A50", "#5A4660")]
    q = x - l / 2 + f.alea.uniform(0.02, 0.10)
    while q < x + l / 2 - 0.08:
        if f.alea.random() < 0.17:
            q += f.alea.uniform(0.10, 0.34)
            continue
        e, h = f.alea.uniform(0.07, 0.15), f.alea.uniform(0.38, 0.62)
        a = 0.0 if f.alea.random() > 0.10 else -0.20
        C.append((q + e / 2, y, z + h / 2 * math.cos(a))), D.append((e * 0.93, 0.22, h)), T.append(a)
        K.append(teintes[int(f.alea.integers(0, 6))] * f.alea.uniform(0.7, 1.1))
        q += e + (0.10 if a else 0.004)
    f.matiere("bois_sombre")
    paves(f, C, D, K, ("-y", "+z", "-x", "+x") if f.detail == 0 else ("-y",), T)


def _fenetre(f: Forge, x, l, k):
    """Une haute fenêtre : le mur percé, l'embrasure, la lumière au fond, les rayonnages, puis les fers et le cadre."""
    z0, h, n = 2.55, 5.95, cycle(f, 16, 9, 5, 3)
    contour = [(x + a, z0 + b) for a, b in baie(l, h, 1.0, n)]
    w = l / 2 + 0.42
    if f.detail >= 2:
        if f.detail == 2:
            f.matiere("bois_sombre", "#8C7A6C")
            f.polygone([(x + a, -0.04, z0 - 0.08 + b) for a, b in baie(l + 0.24, h + 0.20, 1.0, n)])
            f.matiere("verre_chaud", "#D8CDAE")
            for j in range(6):
                z = z0 + 0.42 + j * 0.96
                w = min(l, 2 * math.sqrt(max(0.0, (l / 2) ** 2 - max(0.0, z + 0.50 - (z0 + h - l / 2)) ** 2))) / 2 - 0.06
                if w > 0.2:
                    f.polygone([(x - w, -0.08, z), (x + w, -0.08, z), (x + w, -0.08, z + 0.50), (x - w, -0.08, z + 0.50)])
            return
        f.matiere("verre_chaud", "#6A7068")
        f.polygone([(x + a, -0.04, z0 + b) for a, b in baie(l - 0.30, h - 0.20, 1.0, n)])
        return
    f.matiere("calcaire_lisse", "#F1E9DA")
    f.prisme([(x + a, b) for a, b in ((-w, 2.2), (0, 2.2), (w, 2.2), (w, Z_FRISE), (w / 2, Z_FRISE), (0, Z_FRISE), (-w / 2, Z_FRISE), (-w, Z_FRISE))], -0.02, 0, base=FACADE, trous=[contour], sans=("bas", "cotes"))
    embrasure(f, contour, 0.74, "calcaire_lisse", "#C9B08C", 0.8)
    f.matiere("verre_chaud", "#EFC289")
    f.prisme(contour, -0.75, -0.74, base=FACADE, sans=("bas", "cotes"))
    r = l / 2
    large = lambda z: l if z < z0 + h - r else 2 * math.sqrt(max(0.0, r * r - (z - (z0 + h - r)) ** 2))
    # Les rayonnages. L'une des fenêtres de devant montre un pupitre.
    pupitre = k == 5
    for j in range(6):
        z = z0 + 0.10 + j * 0.96
        if pupitre and j < 2:
            continue
        lz = large(z + 0.55) - 0.10
        if lz < 0.7:
            continue
        f.matiere("bois_sombre", "#8A7060")
        paves(f, [(x, 0.44, z)], [(large(z) - 0.02, 0.30, 0.055)], [lineaire("#8A7060")], ("-y", "-z", "+z"))
        _livres(f, x, z + 0.03, lz)
    if pupitre and f.detail == 0:
        f.matiere("bois_sombre", "#7A6050")
        f.boite((x, 0.42, z0 + 0.62), (0.16, 0.16, 1.2), 0, sans=("-z",))
        f.boite((x, 0.36, z0 + 1.28), (0.86, 0.10, 0.62), 0, base=rotation("x", math.radians(-52)))
        f.matiere("calcaire_lisse", "#E8D9B8")
        f.boite((x, 0.26, z0 + 1.36), (0.70, 0.03, 0.46), 0, base=rotation("x", math.radians(-52)))
        with f.repere((x + 0.20, 0.16, z0 + 1.36), base=rotation("y", math.radians(24))):
            _plume(f, 0, 0, 0.62, 0.012, matiere="calcaire_lisse", double=True)
        f.tour([(0.05, 0), (0.07, 0.04), (0.03, 0.12)], 6, (x - 0.30, 0.25, z0 + 1.62))
    # Fers, cadre, bandeau d'arc, appui.
    f.matiere("laiton", VERT)
    for s in (-1, 1) if l < 2 else (-1, 0, 1):
        a = s * l * (0.17 if l < 2 else 0.25)
        haut = z0 + h - r + math.sqrt(r * r - a * a)
        f.tube([(x + a, 0.10, z0), (x + a, 0.10, haut)], 0.030, 4, bouts=False)
    for j in range(1, cycle(f, 7, 4)):
        z = z0 + j * (h - 0.6) / cycle(f, 7, 4)
        t = np.linspace(-1, 1, 3) * large(z) / 2
        f.tube(np.column_stack([x + t, 0 * t + 0.10, 0 * t + z]), 0.024, 4, bouts=False)
    ferme = np.array(contour + contour[:1])
    f.matiere("bois_sombre", S.bois[0])
    f.tube(np.column_stack([ferme[:, 0], 0 * ferme[:, 0] - 0.01, ferme[:, 1]]), [(0.10, 0.11)] * len(ferme), section=CARRE, haut=(0, -1, 0), seuil=30, bouts=False)
    arcade = np.array([(x + a, z0 + b) for a, b in baie(l + 0.62, h + 0.31, 1.0, n)][1:] + [(x - l / 2 - 0.31, z0)])
    f.matiere("calcaire_lisse")
    f.tube(np.column_stack([arcade[:, 0], 0 * arcade[:, 0] - 0.05, arcade[:, 1]]), [(0.13, 0.13)] * len(arcade), section=CARRE, haut=(0, -1, 0), seuil=30, bouts=True)
    f.boite((x, -0.16, z0 - 0.09), (l + 1.0, 0.44, 0.18), 0.03, sans=("+y",), div=3)
    if f.detail == 0:
        f.matiere("calcaire_taille", BLEU)
        f.prisme([(-0.17, -0.34), (0.17, -0.34), (0.24, 0.24), (-0.24, 0.24)], 0, 0.30, 0.03, base=FACADE, centre=(x, 0, z0 + h + 0.30), sans=("bas",))


def _tambour(f: Forge):
    """Le mur rond : socle de pierre bleue, soubassement, piles d'ivoire et corniche. Tout est dessiné à plat puis enroulé."""
    tour_ = lambda n, y, z: [((2 * k / n - 1) * math.pi * R, y, z) for k in range(n + 1)]
    n = cycle(f, 48, 24, 14, 10)
    d = 1 + f.detail
    with f.courbe(rouler):
        f.matiere("calcaire_taille", NUIT)
        f.nappe(lambda u, v: ((2 * u - 1) * math.pi * R, -0.62 + 0.10 * v, SOL * v), n * d, 1)
        f.matiere("calcaire_lisse", "#C9CFD6")
        f.nappe(lambda u, v: ((2 * u - 1) * math.pi * R, -0.62 + 0.62 * v, 0 * u + SOL), n * d, 1)
        f.matiere("calcaire_taille", BLEU)
        f.nappe(lambda u, v: ((2 * u - 1) * math.pi * R, -0.18 + 0.02 * v, SOL + 1.2 * v), n * d, 1)
        if f.detail < 3:
            kit.moulure(f, tour_(n, 0, SOL - 0.02), 0.20, 0.70)
            kit.moulure(f, tour_(n, 0, 2.20), 0.24, 0.30)
        f.matiere("calcaire_lisse", cycle(f, "#F1E9DA", "#F1E9DA", "#F1E9DA", "#B2B2AE"))
        if f.detail >= 2:
            f.nappe(lambda u, v: ((2 * u - 1) * math.pi * R, 0 * u, 2.2 + (Z_FRISE - 2.2) * v), n * d, 1)
        else:
            fen = [(abscisse(a), l / 2 + 0.42) for a, l in FENETRES]
            fen.append((fen[0][0] + TAU * R, fen[0][1]))
            for (x0, w0), (x1, w1) in zip(fen[:-1], fen[1:]):
                a, b = x0 + w0, x1 - w1
                if a < 0 < b:
                    f.nappe(lambda u, v: (4.4 * u - 2.2, 0 * u, 6.0 + (Z_FRISE - 6.0) * v), 4 * d, 1)
                for a, b in ((a, -2.15), (2.15, b)) if a < 0 < b else ((a, b),):
                    f.nappe(lambda u, v: (a + (b - a) * u, 0 * u, 2.2 + (Z_FRISE - 2.2) * v), max(1, round((b - a) / 0.9)) * d, 1)
        for k, (a, l) in enumerate(FENETRES):
            _fenetre(f, abscisse(a), l, k)
        _frise(f)
        # Les piles : là où une côte s'appuie, la pierre se double.
        if f.detail < 2:
            for a, _ in COTES:
                x = abscisse(a)
                assises(f, x, 2.32, 8.05, 1.10, 0.24, 0.62, teintes=(BLEU, "#D8D2C4", "#C3CBD4"))
                f.matiere("calcaire_lisse")
                f.boite((x, -0.20, 8.22), (1.34, 0.40, 0.26), 0.05, haut=(1.12, 1.15), sans=("+y",))
                f.boite((x, -0.13, 8.66), (0.92, 0.26, 0.62), 0.05, haut=(1.25, 1.3), sans=("+y",))
        elif f.detail == 2:
            f.matiere("calcaire_taille", "#B4BAC2")
            for a, _ in COTES:
                f.boite((abscisse(a), -0.14, 5.62), (1.14, 0.32, 6.70), 0, sans=("+y", "-z", "+z"))
        kit.moulure(f, tour_(n, 0, Z_FRISE), 0.20, 0.22)
        kit.moulure(f, tour_(n, 0, Z_CORNICHE + 0.10), 0.30, 0.36)
        f.matiere("calcaire_lisse")
        f.nappe(lambda u, v: ((2 * u - 1) * math.pi * R, 0 * u - 0.10, Z_CORNICHE + 0.2 + (Z_EGOUT - Z_CORNICHE - cycle(f, 0.15, 0.15, 0.15, -0.02)) * v), n * d, 1)
        if f.detail == 0:
            q = [(-math.pi * R + (k + 0.5) * TAU * R / 54, -0.30, Z_EGOUT - 0.16) for k in range(54)]
            f.matiere("bois_sombre", S.bois[1])
            paves(f, q, [(0.20, 0.62, 0.24)] * 54, None, ("-y", "-x", "+x", "-z"))


# ================================================================================================ les côtes
def cotes_du_titan():
    """Neuf côtes, chacune sa hauteur : du dallage à la corniche en arc-boutant, puis refermées sur le dôme comme des doigts."""
    out = []
    t = np.linspace(1.0, 0.2, 60)
    for k, (a, h) in enumerate(COTES):
        # Le dôme n'est pas centré : chaque côte suit le profil qu'elle a devant elle, à quarante centimètres.
        q = coque(np.full(60, math.radians(a)), t)[0]
        dome = lambda z: float(np.interp(z, q[:, 2], np.hypot(q[:, 0], q[:, 1])))
        zm = (12.3 + h) / 2
        pts = [(9.10, -0.7), (9.32, 0.9), (9.42, 3.0), (9.38, 5.4), (9.30, 7.8), (9.22, 9.9), (max(9.05, dome(11.2) + 0.36), 11.2), (dome(12.3) + 0.36, 12.3), (dome(zm) + 0.40, zm), (dome(h) + 0.75, h)]
        g = 0.12 * math.sin(k * 2.3)                          # aucune n'est tout à fait dans son plan
        s = np.linspace(0, 1, len(pts))
        w = [0.62, 0.50, 0.43, 0.40, 0.38, 0.37, 0.35, 0.31, 0.23, 0.03]
        e = [0.52, 0.42, 0.35, 0.32, 0.30, 0.30, 0.28, 0.24, 0.17, 0.02]
        p = [(g * math.sin(x * math.pi) * 3, -r, z) for (r, z), x in zip(pts, s)]
        rot = rotation("z", math.radians(a))
        cote = Os(np.array(p) @ rot.T, w, e, 0, cap=rot @ np.array([0, -1.0, 0]), gorge=0.30, vif=1.15, anneaux=0.03, n=90, stries=0.13,
                  noeuds=((0.36, 0.16, 0.7), (0.60, 0.20, 0.6), (0.78, 0.14, 0.4)))
        # L'étai : une petite côte qui rejoint la pile, soudée à la grande.
        q = np.array([(0, -9.50, 5.0), (0, -9.02, 6.45), (0, -8.10, 7.45), (0, -7.02, 7.86)]) @ rot.T
        etai = Os(q, [0.20, 0.25, 0.20, 0.26], [0.18, 0.20, 0.16, 0.22], 0, cap=(0, 0, 1.0), n=24, stries=0.08)
        out.append((a, cote, etai))
    return out


def _cotes(f: Forge):
    for k, (a, cote, etai) in enumerate(cotes_du_titan()):
        if f.detail >= 2:
            ossature(f, [cote], [cycle(f, 0, 0, (8, 5), (4, 3))], k=0, sol=-0.02)
            continue
        ossature(f, [cote, etai], [cycle(f, (34, 13), (15, 7)), cycle(f, (9, 9), (4, 5))], k=0.5, sol=-0.02)
        with f.repere(tour=a):
            # Un sabot de pierre bleue au pied, une agrafe de laiton sur la corniche.
            f.matiere("calcaire_taille", NUIT)
            f.prisme(np.array([(-0.62, -9.86), (0.62, -9.86), (0.70, -9.2), (0.50, -8.50), (-0.50, -8.50), (-0.70, -9.2)]), 0.0, 0.34, 0.05, sans=("bas",))
            if k in (1, 3, 4, 7):
                fanal(f, (0, -8.62, 5.0), 0.74, 1.12)
        collier(f, cote, 0.655, 0.15)
        if k == CASSEE:
            # Celle-ci a cassé un hiver. On l'a remise droite : trois frettes, et deux éclisses de bois.
            for t in (0.27, 0.315, 0.36):
                collier(f, cote, t, 0.13, 0.03)
            if f.detail == 0:
                i = [int(np.argmin(np.abs(cote.s - t * cote.s[-1]))) for t in (0.245, 0.385)]
                f.matiere("bois_sombre", S.bois[2])
                for s in (-1, 1):
                    p, q = (cote.c[j] + cote.v[j] * s * (cote.b[j] + 0.03) for j in i)
                    f.poutre(p, q, 0.24, 0.09, 0.012, dessus=cote.v[i[0]] * s, div=2)


# ================================================================================================ l'entrée
def _entree(f: Forge):
    """Le portail en avant-corps, sa conque, son livre ouvert, et le perron."""
    y0, l, ht = -7.95, 2.5, 4.15
    zt = 6.05
    n = cycle(f, 14, 8, 4, 3)
    contour = [(a, SOL + b) for a, b in baie(l, ht, 1.0, n)]
    with f.repere((0, y0, 0)):
        f.matiere("calcaire_taille", BLEU if f.detail < 2 else "#6E7D8E")
        f.prisme([(-2.3, 0), (-l / 2, 0)] + [contour[0]] + contour[2:][::-1] + [contour[1]] + [(l / 2, 0), (2.3, 0), (2.3, zt), (-2.3, zt)] if f.detail < 2 else [(-2.3, 0), (2.3, 0), (2.3, zt), (-2.3, zt)], -1.1, 0, base=FACADE, sans=("bas",))
        # Les vantaux : deux feuilles de bois ferrées de laiton, une plume dans chacune.
        prof = -0.52 if f.detail < 2 else 0.03
        f.matiere("bois_sombre", "#F0DCCB" if f.detail < 2 else "#B4A498")
        i0 = len(f.lots)
        f.prisme(contour, prof - 0.06, prof, base=FACADE, sans=("bas", "cotes"))
        fil_debout(f, i0)
        if f.detail < 2:
            y = 0.52
            if f.detail == 0:
                f.matiere("bois_sombre", "#6A5548")
                for a in np.linspace(-1.05, 1.05, 8):
                    b = ht - l / 2 + math.sqrt((l / 2) ** 2 - a * a)
                    f.boite((a, y - 0.004, SOL + b / 2), (0.022, 0.012, b - 0.04), 0, sans=("+y", "-z", "+z"))
            f.matiere("laiton", BRONZE)
            f.boite((0, y - 0.02, SOL + ht / 2), (0.09, 0.06, ht - 0.05), 0.01, sans=("+y",))
            for s in (-1, 1):
                for z in (0.35, 1.55, 2.85):
                    f.boite((s * 0.66, y - 0.02, SOL + z), (1.06, 0.05, 0.12), 0.012, sans=("+y",))
                    if f.detail == 0:
                        for q in (0.24, 0.52, 0.80, 1.08):
                            f.tour([(0.034, 0), (0.024, 0.022), (0, 0.03)], 5, (s * q, y - 0.045, SOL + z), base=FACADE)
                if f.detail == 0:
                    with f.repere((s * 0.66, y, SOL + 1.68), echelle=(s, 1, 1)):
                        _plume(f, 0, 0, 1.05, 0.045, matiere="laiton", teinte="#E8CFA0")
                    f.matiere("laiton")
                    a = np.linspace(0, TAU, 13)
                    f.tube(np.column_stack([s * 0.22 + 0.11 * np.cos(a), 0 * a + y - 0.10, SOL + 1.12 + 0.11 * np.sin(a)]), 0.020, 5, bouts=False)
            claveaux(f, l, SOL + ht, 1.0, 13, 0.46, 0.10, 0.12)
            for s in (-1, 1):
                assises(f, s * 1.98, SOL + 0.05, zt - 0.05, 0.62, 0.12, 0.5, cote=-s)
                bras(f, (s * 1.66, 0, SOL + 3.0), 0.55, 0.72)
            kit.moulure(f, [(-2.3, 0, zt), (2.3, 0, zt)], 0.24, 0.24)
        f.prise("Porte", (0, -0.4, SOL))
    _conque(f, y0, zt)
    # Le perron, entre deux échiffres qui finissent en queues enroulées.
    y1 = y0 - 0.72
    f.matiere("calcaire_lisse", "#E4E4E0" if f.detail < 2 else "#B8B4AA")
    if f.detail < 2:
        # Les marches épousent le tambour : cinq arcs concentriques, le dernier à un doigt des dix mètres.
        x = np.linspace(-2.7, 2.7, cycle(f, 13, 6))
        for k in range(5):
            r = PERRON - 0.31 * (4 - k)
            f.prisme(np.vstack([np.column_stack([x, -np.sqrt(r * r - x * x)]), [(2.7, -7.0), (-2.7, -7.0)]]), 0, SOL - 0.2 * k, cycle(f, 0.022, 0), sans=("bas",))
    else:
        f.prisme([(-PERRON + 0.37, 0), (-7.0, 0), (-7.0, SOL), (y1, SOL)], -2.7, 2.7, base=np.array([[0, 0, 1.0], [1.0, 0, 0], [0, 1.0, 0]]), sans=("bas",) if f.detail > 2 else ())
        return
    for s in (-1, 1):
        x = s * 2.90
        profil = [(-7.3, 0), (-9.30, 0), (-9.30, 0.92), (-8.92, 1.02), (-8.35, 1.62), (-7.3, 1.72)]
        f.matiere("calcaire_taille", BLEU)
        f.prisme([(a, b) for a, b in profil], -0.19, 0.19, 0.03, base=np.array([[0, 0, 1.0], [1.0, 0, 0], [0, 1.0, 0]]), centre=(x, 0, 0))
        f.matiere("calcaire_lisse")
        f.tube([(x, -7.3, 1.77), (x, -8.32, 1.67), (x, -8.89, 1.08), (x, -9.32, 0.97)], [(0.26, 0.06)] * 4, section=CARRE, seuil=20)
        if f.detail == 0:
            base = np.array([[0, 0, float(s)], [-1.0, 0, 0], [0, -float(s) * 0 + 1.0, 0]])
            base = np.array([[0, 0, 1.0], [1.0, 0, 0], [0, 1.0, 0]])
            volute(f, (x + s * 0.22, -8.62, 0.80), 0.34, 1.35, 0.085, base=base if s > 0 else np.array([[0, 0, -1.0], [-1.0, 0, 0], [0, 1.0, 0]]), sens=1, debut=100, n=20)
        f.matiere("calcaire_lisse")
        f.boite((x, -9.13, 1.06), (0.50, 0.50, 0.16), 0.03)
        fanal(f, (x, -9.13, 1.20), 0.92)


def _conque(f: Forge, y0, zt):
    """L'auvent du portail : une petite valve en encorbellement, et dans son creux un livre ouvert."""
    c = np.array([0, y0 + 0.02, zt + 0.10])

    def valve(u, v, e=0.0):
        psi = math.pi * (1.03 - 1.06 * np.asarray(u, float))
        b = np.asarray(v, float) * math.radians(84)
        onde = np.abs(np.cos(psi * 4.5 - math.pi * 0.25)) ** 0.8
        r = (2.52 + 0.16 * onde * np.asarray(v, float) + e) * np.sin(b)
        return r * np.cos(psi), c[1] + e * np.cos(b) - 1.42 * (1 - np.cos(b)) - 0.02 + 0.12 * onde * np.sin(b), c[2] + 0.94 * r * np.sin(psi)
    if f.detail >= 2:
        return pan_loin(f, valve, 8 if f.detail == 2 else 4, 2 if f.detail == 2 else 1, "#8FB8B0", 0.12, dessous="#D8CDB8", centre=(0, y0 - 1.0, zt), matiere="cuivre_patine", doublure="calcaire_lisse")
    nu, nv = cycle(f, (40, 7), (20, 5))
    pan_loin(f, lambda u, v: valve(u, v, 0.10), nu, nv, None, 0.10, dessous=None, centre=(0, y0 - 1.0, zt), matiere="cuivre_patine")
    f.matiere("calcaire_lisse", "#F6EEDC")
    d = 1 + f.detail
    f.nappe(lambda u, v: valve(np.asarray(u), v), nu * d, nv * d)
    t = np.linspace(0, 1, nu + 1)
    bord = np.stack(valve(t, 0 * t + 1.0, 0.05), 1)
    f.matiere("cuivre_patine")
    f.tube(bord, [(0.09, 0.09)] * len(bord), cycle(f, 6, 4), haut=(0, -1, 0))
    if f.detail == 0:
        # Le livre ouvert et sa plume.
        for s in (-1, 1):
            q = np.linspace(0, 1, 7)
            haut = np.column_stack([s * q * 0.72, c[1] - 0.34 - 0.16 * np.sin(q * math.pi * 0.85), zt + 0.62 + 0.10 * q])
            bas = haut + (0, -0.16, 0.92) * np.array([1, 1, 1.0])
            P = np.stack([haut[:-1], haut[1:], bas[1:], bas[:-1]], 1)
            m = unitaire(np.cross(P[:, 1] - P[:, 0], P[:, 3] - P[:, 0]))
            if m[0, 1] > 0:
                P, m = P[:, ::-1], -m
            f.matiere("calcaire_lisse")
            f.poser(P, np.repeat(m[:, None], 4, 1), np.tile(np.array([(0, 0), (0.12, 0), (0.12, 0.9), (0, 0.9)]), (len(P), 1, 1)))
            f.matiere("laiton")
            f.poser(P[:, ::-1] + (0, 0.05, 0), -np.repeat(m[:, None], 4, 1), np.tile(np.array([(0, 0), (0.12, 0), (0.12, 0.9), (0, 0.9)]), (len(P), 1, 1)))
            f.tube(np.vstack([haut, haut[-1] + (0, -0.16, 0.92)]), 0.035, 4)
            f.tube(bas, 0.030, 4)
        with f.repere((0.22, c[1] - 0.62, zt + 0.78), base=rotation("y", math.radians(28))):
            _plume(f, 0, 0, 1.15, 0.03, matiere="laiton", teinte=None, double=True)


def _collisions(f: Forge):
    a = np.arange(16) / 16 * TAU
    rond = lambda r, z, y=0.0: np.column_stack([r * np.cos(a), y + r * np.sin(a), np.full(16, z)])
    f.volume_convexe(np.vstack([rond(7.75, 0.0), rond(7.75, SOL)]))
    f.volume_convexe(np.vstack([rond(7.45, SOL), rond(7.55, Z_EGOUT)]))
    f.volume_convexe(np.vstack([coque(a, np.full(16, t))[0] for t in (1.0, 0.75, 0.5, 0.2)]))
    f.volume_convexe(np.vstack([rond(1.5, Z_DOME - 0.4, UMBO), rond(1.4, Z_DOME + 2.0, UMBO), rond(0.2, Z_DOME + 3.4, UMBO)]))
    f.volume((0, -7.5, 3.1), (4.6, 1.1, 6.2))
    f.volume((0, -7.85, SOL / 2), (5.4, 1.65, SOL))
    # Les marches : une pente douce, coupée en éventail comme les arcs du perron.
    for x0, x1 in ((-2.7, -0.9), (-0.9, 0.9), (0.9, 2.7)):
        f.volume_convexe([(x, y, z) for x in (x0, x1) for y, z in ((-8.4, 0), (-8.4, SOL), (-math.sqrt((PERRON - 1.24) ** 2 - x * x), SOL), (-math.sqrt(PERRON ** 2 - x * x), 0.0))])
    for s in (-1, 1):
        f.volume((s * 2.90, -8.30, 0.85), (0.42, 2.0, 1.7))
        f.volume((s * 2.90, -9.13, 1.1), (0.55, 0.42, 2.2))
    for deg, _ in COTES:
        with f.repere(tour=deg):
            for r0, r1, z0, z1, e in ((9.18, 9.46, 0.0, 3.0, 0.40), (9.46, 9.34, 3.0, 6.0, 0.34), (9.34, 8.3, 6.0, 9.9, 0.32)):
                f.volume_convexe([(x, -r + q, z) for r, z in ((r0, z0), (r1, z1)) for x in (-e, e) for q in (-0.42, 0.42)])


def salle_copies(d):
    """La Salle des Copies."""
    f = Forge("SM_AEL_OST_Salle_Copies", d, graine=505)
    _tambour(f)
    _cotes(f)
    _entree(f)
    _dome(f)
    _lanterne(f)
    if d == 0:
        _collisions(f)
    finir(f, {"fer_noir": ("laiton", "#5B4A3C"), "bois_clair": ("bois_sombre", "#FFFFFF"), "verre_froid": "verre_chaud"}, mousse=0.6,
          loin=cycle(f, 1.0, 0.86, 0.66, 0.56), lueur=cycle(f, 1.0, 0.85, 0.45, 0.45),
          passage=lambda x, y, z: (z < SOL + 0.05) * (y < -6.9) * (np.abs(x) < 2.75))
    return f
