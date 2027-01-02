"""Le Crabe de quille, ce qu'il porte : la tôle qui bouche sa voie d'eau, la sève d'Oréa qui l'a soudée, et ses passagers."""
from __future__ import annotations

import numpy as np

from personnages.bruits import cretes, fbm, lisse
from personnages.maillage import unitaire

from . import crabe_coque as C
from . import sculpture as S
from .crabe_coque import table

GRAINE = 23000


# ---- places sur la coque lisse : x le long de la quille, u en montant du plat-bord, en centimètres ------------------------
def developpe(x):
    return 0.5 * np.pi * np.sqrt(0.5 * (C.largeur(x) ** 2 + (C.crete(x) - C.livet(x)) ** 2))


def sur_coque(x, u, cote=1):
    """Point de la coque lisse et normale vers le dehors."""
    x, u = np.broadcast_arrays(np.atleast_1d(np.asarray(x, float)), np.atleast_1d(np.asarray(u, float)))
    a = np.clip(u / developpe(x), 0, 1) * np.pi / 2
    n = 2 / C.rondeur(x)
    p = np.column_stack([x, cote * C.largeur(x) * np.cos(a).clip(0) ** n, C.livet(x) + (C.crete(x) - C.livet(x)) * np.sin(a) ** n])
    d = p + 0.5 * unitaire(p - [0, 0, 22]) * [0.3, 1, 1]
    g = S.pente(lambda q: C.situe(q)[0], d, 0.05)
    return p, unitaire(g)


def _plan(p):
    d, t, x = C.situe(p)
    return d, x, t * developpe(x)


# ---- la tôle peinte ---------------------------------------------------------------------------------------------------
TOLE = np.array([-13.6, 23.5])                             # centre (x, u), flanc gauche arrière
_ca, _sa = np.cos(np.radians(-9)), np.sin(np.radians(-9))
RIVETS = np.array([(-7.2, -5.9), (-2.6, -6.1), (2.2, -5.9), (6.9, -5.7), (7.3, -0.6), (-7.4, -1.2), (-7.2, 3.4), (-6.4, 6.0), (-1.9, 6.2), (2.8, 6.0)])


def _tole_plan(p):
    d, x, u = _plan(p)
    q = np.column_stack([x, u]) - TOLE
    return d, q @ np.array([[_ca, -_sa], [_sa, _ca]])


def _contour_tole(q):
    """Distance au bord de la tôle : un rectangle à coins vifs, un pan coupé, un bord mordu."""
    e = np.abs(q - [0.1, 0.1]) - [8.6, 7.4]
    d = np.hypot(np.maximum(e[:, 0], 0), np.maximum(e[:, 1], 0)) + np.minimum(e.max(1), 0)
    d = np.maximum(d, (q @ [-0.62, -0.78]) - 9.4)
    z = np.column_stack([q, 0 * q[:, 0]])
    return d + 0.10 * fbm(z, 2.3, 3, GRAINE) + 0.35 * lisse(cretes(z, 5.0, 2, GRAINE + 1), 0.45, 0.8)


def leve(q):
    """Le coin haut avant s'est décollé et roule vers le dehors."""
    s = np.maximum(q @ [0.64, 0.77] - 6.6, 0)
    return 0.085 * s ** 2


def tole(p):
    d, q = _tole_plan(p)
    z = np.column_stack([q, 0 * d])
    h = d - 1.66 - leve(q) - 0.10 * fbm(z, 5.0, 2, GRAINE + 3)
    w = np.column_stack([np.abs(h) - 0.25, _contour_tole(q)]) + 0.10
    f = np.linalg.norm(np.maximum(w, 0), axis=1) + np.minimum(w.max(1), 0) - 0.10
    return np.where(p[:, 1] > 0, f, 9.0) * 0.9


# ---- le feuillard ---------------------------------------------------------------------------------------------------------
CLOUS = np.array([3.6, 9.6, 14.2, 33.6, 38.4])


def _feuillard_plan(p):
    d, x, u = _plan(p)
    axe = -14.6 + 0.085 * u + 0.25 * np.sin(u * 0.3)
    return d, x - axe, u


def _appui(u):
    """Le feuillard monte sur la tôle puis redescend ; son bout cassé, près de la quille, s'est relevé."""
    return 1.50 + 0.62 * lisse(u, 13.4, 16.6) * lisse(u, 33.0, 30.4) + 0.055 * np.maximum(u - 37.0, 0) ** 2


def feuillard(p):
    d, x, u = _feuillard_plan(p)
    h = d - _appui(u) - 0.06 * fbm(np.column_stack([x, u, 0 * u]), 3.0, 2, GRAINE + 6)
    bout = np.maximum(1.0 - u, u - 41.5 - 0.5 * np.sin(x * 3.1) - 0.5 * x)
    w = np.column_stack([np.abs(h) - 0.20, np.maximum(np.abs(x) - 1.30 - 0.05 * fbm(np.column_stack([u, 0 * u]), 1.7, 2, GRAINE + 7), bout)]) + 0.09
    f = np.linalg.norm(np.maximum(w, 0), axis=1) + np.minimum(w.max(1), 0) - 0.09
    for k in CLOUS:
        r = np.sqrt(x ** 2 + (u - k) ** 2 + ((h - 0.12) * 1.25) ** 2)
        f = S.fond(f, r - 0.62, 0.12)
    return np.where(p[:, 1] > 0, f, 9.0) * 0.9


# ---- la sève : elle a coulé de la voie d'eau, a figé, et garde un peu de la lumière d'Oréa -----------------------------------
# chaque coulée est une ligne (x, u, rayon) sur la coque : elle part de la fente et descend, une perle au bout
COULEES = (
    ((-6.6, 25.6, 0.95), (-4.6, 25.4, 1.25), (-2.2, 26.2, 0.95), (0.4, 27.0, 0.50)),
    ((-4.7, 25.0, 1.05), (-4.9, 21.5, 0.62), (-4.6, 17.0, 0.55), (-4.9, 12.6, 0.62), (-4.9, 10.6, 1.12)),
    ((-2.5, 25.8, 0.75), (-2.3, 21.8, 0.42), (-2.6, 18.6, 0.48), (-2.6, 17.6, 0.80)),
    ((-6.3, 25.0, 0.70), (-6.5, 22.6, 0.40), (-6.4, 21.4, 0.62)))


def _coulee(q, ligne):
    """(distance à la ligne sur la coque, rayon local) ; le rayon passe doucement d'un noeud à l'autre."""
    d, r = np.full(len(q), 1e3), np.ones(len(q))
    for (x0, u0, r0), (x1, u1, r1) in zip(ligne, ligne[1:]):
        a, b = np.array([x0, u0]), np.array([x1 - x0, u1 - u0])
        t = np.clip((q - a) @ b / (b @ b), 0, 1)
        l = np.linalg.norm(q - a - t[:, None] * b, axis=1)
        s = t * t * (3 - 2 * t)
        m = l < d
        d, r = np.where(m, l, d), np.where(m, r0 + (r1 - r0) * s, r)
    return d, r


def appui(p, x, u):
    """Hauteur du bordage lissée sur deux centimètres : ce qui a coulé enjambe les marches en pente douce."""
    l = developpe(x)
    return sum(C.clin(np.clip((u + k) / l, 0, 1), x, p[:, 1], p) for k in (-0.9, -0.45, 0.0, 0.45, 0.9)) / 5


def seve(p):
    """Résine figée : des larmes bombées qui épousent les virures, larges à la fente, fines ensuite, une perle au bout."""
    h, x, u = _plan(p)
    h = h - appui(p, x, u)
    q = np.column_stack([x, u])
    d = np.full(len(p), 1e3)
    for ligne in COULEES:
        l, r = _coulee(q, ligne)
        haut = 0.34 + 0.50 * r
        e = np.hypot(l / r, np.maximum(h, 0) / haut)
        d = S.fond(d, (e - 1) * np.minimum(r, haut) * 0.8, 0.45)
    d = np.maximum(d, -h - 0.25)
    return np.where(p[:, 1] > 0, d, 9.0)


# ---- passagers : balanes et berniques, sculptées debout (Z vers le dehors) ---------------------------------------------------
def balane(p):
    """Petit volcan à six plaques, ouvert, son bec fermé au fond."""
    r, a, z = np.hypot(p[:, 0], p[:, 1]), np.arctan2(p[:, 1], p[:, 0]), p[:, 2]
    joint = np.abs(np.angle(np.exp(6j * a))) / 6 * np.maximum(r, 0.2)
    dehors = 1.02 - 0.60 * np.clip(z / 1.15, 0, 1.1) ** 0.75 + 0.035 * np.cos(30 * a) * lisse(z, 1.2, 0.3) - 0.09 * np.exp(-(joint / 0.07) ** 2)
    haut = 1.12 + 0.10 * np.cos(3 * a + 0.7)
    d = np.maximum((r - dehors) * 0.86, z - haut)
    d = np.maximum(d, -z - 0.45)
    d = S.retire(d, np.maximum((r - 0.30 - 0.16 * z) * 0.95, 0.42 - z), 0.10)
    x, y = p[:, 0], p[:, 1]
    bec = np.maximum(np.abs(x) * 0.8 + 0.55 * z - 0.46 + 0.05 * np.exp(-(y / 0.05) ** 2), r - 0.42)
    return S.fond(d, np.maximum(bec, 0.2 - z), 0.04)


def bernique(p):
    """Chapeau conique à côtes, sommet décalé."""
    x, y, z = p.T
    s = np.clip(z / 1.05, 0, 1)
    x, y = (x - 0.35 * s) / 1.62, y / 1.32
    r, a = np.hypot(x, y), np.arctan2(y, x)
    bord = (1 - s) ** 0.80 * (1 + 0.045 * np.cos(17 * a) * (1 - s)) + 0.05
    d = np.maximum((r - bord) * 0.80, z - 1.05)
    return np.maximum(S.fond(d, S.boule(p, (0.35, 0, 0.92), 0.16), 0.15), -z - 0.4)


# ---- l'amarre : un anneau ouvert passé dans le talon de quille, et son bout de cordage ------------------------------------------
def anneau(p):
    """Anneau de fer ouvert, dans le plan XZ, ses deux bouts écartés."""
    a = np.degrees(np.arctan2(p[:, 0], -p[:, 2]))                                        # 0 en bas
    r = np.hypot(p[:, 0], p[:, 2])
    d = np.hypot(r - 3.1, p[:, 1] - 0.45 * np.sin(np.radians(a - 60))) - 0.52 - 0.05 * fbm(p, 1.0, 2, GRAINE + 20)
    vide = np.abs((a - 118 + 180) % 360 - 180)
    return S.coupe(d, (15.0 - vide) * 0.05, 0.25)


AXE_CORDE = S.Axe([(0, 0, 0), (0.3, 0.1, -3.0), (0.0, -0.2, -6.5), (0.5, 0.1, -10.0), (0.2, 0, -13.0)], (1, 0, 0), 0.3)


def cordage(p, torons=1.0):
    """Bout de cordage à trois torons : une ganse autour de l'anneau, une surliure, le bout effiloché.

    `torons` = 0 rend la forme sans torsade : elle porte les triangles, les torons sont peints au pixel.
    """
    a, c, h, bout, r = AXE_CORDE.situe(p)
    phi = np.arctan2(h, c) - 2 * np.pi * a * 4.2
    ray = 0.60 + 0.17 * (torons * np.abs(np.cos(1.5 * phi)) + (1 - torons) * 0.75) + 0.30 * lisse(a, 0.80, 1.0) + 0.16 * np.exp(-((a - 0.20) / 0.05) ** 2)
    d = np.where(bout > 0, np.hypot(np.maximum(np.hypot(c, h) - ray, 0), bout) + np.minimum(np.hypot(c, h) - ray, 0), r - ray)
    meches = (0.35 + 0.55 * torons) * np.abs(np.sin(2.5 * np.arctan2(h, c) + 1.3)) * lisse(a, 0.86, 1.0)
    d = S.coupe(d, (a - 1) * AXE_CORDE.long + np.maximum(bout, 0) + meches, 0.2)
    q = p - [0, 0, 0.9]
    ganse = np.hypot(np.hypot(q[:, 1], q[:, 2]) - 1.05, q[:, 0]) - 0.52 - 0.08 * torons * np.abs(np.cos(6 * np.arctan2(q[:, 2], q[:, 1]) + 4 * q[:, 0]))
    return S.fond(d, ganse, 0.35)


# ---- le goémon à vésicules ----------------------------------------------------------------------------------------------------------
_BRINS = [S.Axe(x, (0, 1, 0.1), 0.35) for x in (
    [(0, 0, 0), (0.5, 0.5, -2.6), (0.2, 0.2, -5.4), (0.0, -0.3, -7.6)],
    [(0.0, -0.3, -7.6), (-1.0, 0.0, -9.6), (-2.3, 0.5, -12.0), (-2.6, 0.2, -15.0)],
    [(0.0, -0.3, -7.6), (1.0, -0.2, -9.4), (2.2, -0.7, -11.2), (2.7, -0.2, -13.4)],
    [(0.35, 0.35, -4.2), (1.6, 0.8, -5.6), (3.1, 0.9, -7.6), (3.6, 0.4, -9.8)])]
_LARG = [table([(0, 0.55), (0.3, 0.95), (1, 1.05)]), table([(0, 1.0), (0.55, 1.15), (0.9, 0.80), (1, 0.35)]), table([(0, 1.0), (0.55, 1.05), (0.9, 0.75), (1, 0.35)]), table([(0, 0.8), (0.5, 1.0), (0.9, 0.7), (1, 0.3)])]


def goemon(p):
    """Lanières qui se dédoublent, nervure au milieu, vésicules par paires."""
    d = np.full(len(p), 1e3)
    for i, (axe, l) in enumerate(zip(_BRINS, _LARG)):
        a, c, h, bout, _ = axe.situe(p)
        h = h + 0.30 * np.sin(a * axe.long * 1.5 + i) * (c / 1.1) ** 2
        x = S.section(c, h, l(a), 0.17 + 0.16 * np.exp(-(c / 0.22) ** 2), 2.4)
        d = S.fond(d, np.hypot(np.maximum(x, 0), bout) + np.minimum(x, 0), 0.35)
        for k in ((0.45, 0.62) if i else (0.62,)):
            for s in (-1, 1):
                d = S.fond(d, S.ellipsoide(p, axe.point(k + 0.03 * s, 0.55 * s, 0.0), (0.42, 0.42, 0.62)), 0.18)
    return d
