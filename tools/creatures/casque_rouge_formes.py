"""Le Casque rouge, les formes : un casque de bernique géant et vide, une armure moulée dans la cendre, une barre de porte.

Taille réelle, en centimètres, la bête regarde vers +X. Les pièces du tronc sont sculptées à leur place dans le monde, celles
des membres dans le repère de leur os. Toutes les pièces d'armure sont creuses et ouvertes : on voit au travers, il n'y a
personne dedans.
"""
from __future__ import annotations

import math

import numpy as np
from numba import njit, prange

from personnages.bruits import cellules, cretes, fbm, lisse
from personnages.maillage import unitaire

from . import sculpture as S
from .crabe_coque import table

GRAINE = 52000


# ---- outils -----------------------------------------------------------------------------------------------------------
def strates(z, bords, saillie):
    """Lames qui se recouvrent comme les couches d'une coquille : chaque bord dépasse, puis la lame rentre sous la suivante."""
    b = np.asarray(bords, float)
    k = np.clip(np.searchsorted(b, z, "right") - 1, 0, len(b) - 2)
    u = np.clip((z - b[k]) / (b[k + 1] - b[k]), 0, 1)
    return saillie * (1 - u) ** 1.3 * lisse(z, b[0] - 0.5, b[0] + 0.5)


def ronge(p, taille, graine, fort=1.0):
    """Bord mangé : grandes dents molles et petits éclats, en centimètres."""
    return fort * (2.6 * fbm(p, taille, 2, graine) + 1.1 * cretes(p, taille * 0.34, 2, graine + 1) + 0.3 * fbm(p, taille * 0.12, 2, graine + 2))


def tole(d, e):
    """Mur d'épaisseur `e` sous la surface d = 0."""
    return np.maximum(d, -(d + e))


def tube(p, rayon, e, x0, x1, plat=1.0, n=2.0, bord=None):
    """Manche creuse le long de X, ouverte aux deux bouts. `rayon(x)` ; `plat` : largeur sur profondeur."""
    x = p[:, 0]
    r = rayon(x)
    d = S.section(p[:, 1], p[:, 2], r * plat, r, n)
    b = 0.0 if bord is None else bord
    return S.coupe(S.coupe(tole(d, e), x0 - x + b, 0.8), x - x1 + b, 0.8), d


def bernique(p, rayon, haut, cotes, e=2.2, decentre=0.18, graine=0, aplati=1.0):
    """Coquille conique à côtes, pointe vers +Z, ouverte dessous. Sert de coudière, de genouillère et de sommet d'épaule."""
    z = np.clip(p[:, 2] / haut, 0, 1)
    x, y = p[:, 0] + decentre * rayon * z, p[:, 1] / aplati
    r, phi = np.hypot(x, y), np.arctan2(y, x)
    cote = 1 + 0.055 * (np.abs(np.cos(cotes * phi / 2 + 0.3 * np.sin(2 * phi + graine))) ** 0.7 - 0.5) * lisse(r / rayon, 0.10, 0.5)
    profil = haut * (1 - np.clip(r / (rayon * cote), 0, 1.4) ** 1.45)
    pente = haut * 1.45 / rayon
    d = (p[:, 2] - profil) / math.sqrt(1 + (0.75 * pente) ** 2)
    marches = 0.45 * np.abs(((r / rayon * 5.0 + 0.25 * fbm(p, rayon * 0.5, 2, graine + 9)) % 1.0) - 0.5)
    m = tole(d - marches, e)
    return S.coupe(m, r - rayon * cote * (1 + 0.05 * fbm(np.column_stack([np.cos(phi), np.sin(phi)]) * 6, 1.3, 2, graine + 3)), 0.6)


# ---- le casque ----------------------------------------------------------------------------------------------------------
AXE_CASQUE = np.array([-3.0, 0.0])                         # axe vertical du bandeau
SOMMET = np.array([-13.0, 0.0, 297.0])
CANNELURES = 22                                            # les mêmes que sur le casque des gardes
_NA, _NP = 1440, 34


def _mesures(a):
    """Mesures selon l'azimut en degrés (0 devant, 180 derrière) : rayon du bandeau, hauteur, longueur et pente du bord."""
    f = lambda t: table([(k, v) for k, v in t], 721)(a)
    return (f([(0, 43.0), (30, 41.0), (90, 38.5), (140, 43.0), (180, 47.0)]), f([(0, 251.0), (40, 249.0), (90, 243.0), (140, 236.0), (180, 232.0)]),
            f([(0, 19.0), (22, 17.5), (60, 16.0), (95, 18.0), (130, 30.0), (160, 50.0), (180, 56.0)]), f([(0, 15.0), (45, 25.0), (90, 44.0), (135, 43.0), (180, 33.0)]))


def _profils():
    """Pour chaque azimut, la ligne qui va du sommet au bout du bord, en (distance à l'axe, hauteur)."""
    phi = np.arange(_NA) * 2 * math.pi / _NA
    a = np.degrees(np.abs(np.angle(np.exp(1j * phi))))
    r0, z0, l, p = _mesures(a)
    p = np.radians(p)
    q = np.column_stack([np.cos(phi), np.sin(phi)])
    # le bord a vécu : festons des cannelures, un grand morceau arraché devant à droite, des éclats derrière
    l = l - 1.7 * np.abs(np.cos(CANNELURES * phi / 2)) ** 0.7
    l = l + 1.0 * fbm(q * 40, 9.0, 3, GRAINE + 1)
    for centre, large, prof in ((-0.62, 0.23, 14.5), (2.75, 0.10, 17.0), (-2.45, 0.06, 7.0), (1.32, 0.05, 5.0), (0.40, 0.035, 2.6)):
        e = np.angle(np.exp(1j * (phi - centre)))
        l = l - prof * np.clip(1 - np.abs(e / large) ** 1.7, 0, 1) * (0.72 + 0.55 * cretes(q * 40, 3.2, 3, GRAINE + 2))
    l = np.maximum(l, 1.2)
    k = np.linspace(0, 1, 20)
    t = np.zeros((_NA, _NP, 2))
    # la calotte : du sommet, décalé vers l'arrière, jusqu'au bandeau
    dx = SOMMET[0] - AXE_CASQUE[0]
    for i, x in enumerate(k):
        h = (1 - x ** 1.86) ** 0.95
        t[:, i, 0] = r0 * x
        t[:, i, 1] = z0 + (SOMMET[2] - z0) * h
    # le bord : un creux au raccord, puis une aile qui se relève à peine
    m = _NP - 20
    for i in range(m):
        x = (i + 1) / m
        t[:, 20 + i, 0] = r0 + 0.8 + np.cos(p) * l * x
        t[:, 20 + i, 1] = z0 - np.sin(p) * l * x - 1.6 * np.sin(np.pi * x) * (l / 20) + 1.1 * x ** 3 * (l / 20)
    return t, dx


_TABLE, _DX = _profils()


@njit(parallel=True, cache=True)
def _au_profil(r, z, phi, t):
    """Écart signé (dehors positif) à la ligne de l'azimut du point, et place sur cette ligne (0 sommet, 1 bandeau, 2 bout)."""
    n, na, m = len(r), t.shape[0], t.shape[1]
    d, s = np.empty(n), np.empty(n)
    for i in prange(n):
        u = (phi[i] / (2 * math.pi)) % 1.0 * na
        a = int(u) % na
        b, f = (a + 1) % na, u - int(u)
        mieux, signe, ou = 1e30, 1.0, 0.0
        xa, ya = t[a, 0, 0] * (1 - f) + t[b, 0, 0] * f, t[a, 0, 1] * (1 - f) + t[b, 0, 1] * f
        for j in range(m - 1):
            xb, yb = t[a, j + 1, 0] * (1 - f) + t[b, j + 1, 0] * f, t[a, j + 1, 1] * (1 - f) + t[b, j + 1, 1] * f
            ex, ey = xb - xa, yb - ya
            px, py = r[i] - xa, z[i] - ya
            l2 = ex * ex + ey * ey
            k = 0.0 if l2 < 1e-12 else min(1.0, max(0.0, (px * ex + py * ey) / l2))
            c = (px - k * ex) ** 2 + (py - k * ey) ** 2
            if c < mieux:
                mieux = c
                signe = 1.0 if ex * py - ey * px >= 0 else -1.0
                ou = (j + k) / 19.0 if j < 19 else 1.0 + (j - 19 + k) / (m - 20)
            xa, ya = xb, yb
        d[i], s[i] = signe * math.sqrt(mieux), ou
    return d, s


def sur_casque(p):
    """(écart à la tôle, place du sommet au bout du bord, azimut)."""
    h = np.clip((p[:, 2] - 243) / (SOMMET[2] - 243), 0, 1)
    x, y = p[:, 0] - AXE_CASQUE[0] - _DX * h ** 1.25, p[:, 1]
    phi = np.arctan2(y, x)
    d, s = _au_profil(np.hypot(x, y).astype(float), p[:, 2].astype(float), phi, _TABLE)
    return d, s, phi


def cannelure(s, phi):
    """Côtes de coquille : creux arrondis entre des arêtes fines, éteints au sommet et sous le bandeau."""
    onde = np.abs(np.cos(CANNELURES * phi / 2 + 0.16 * np.sin(phi * 3 + 1)))
    return (0.40 - onde ** 0.6) * (lisse(s, 0.12, 0.45) * (1 - 0.85 * lisse(np.abs(s - 0.985), 0.12, 0.05)) + 0.15)


def casque(p):
    d, s, phi = sur_casque(p)
    h = -2.4 * cannelure(s, phi)
    # le métal s'épaissit par couches vers le bord, et l'arête du dessus court du front à la queue
    h = h + 0.35 * lisse(s, 0.60, 0.605) + 0.35 * lisse(s, 1.30, 1.305) + 0.4 * lisse(s, 1.62, 1.625)
    arete = np.exp(-(p[:, 1] / 1.9) ** 2)
    h = h + 1.5 * arete * lisse(s, 1.35, 0.9)
    bosses = 0.55 * fbm(p, 17, 2, GRAINE + 5) + 0.9 * np.minimum(0, S.boule(p, (22, 34, 262), 10.5) * 0.12) + 0.9 * np.minimum(0, S.boule(p, (-30, -26, 274), 9) * 0.12)
    e = 1.05 + 0.45 * lisse(s, 1.6, 2.0) + 0.55 * np.exp(-((s - 0.985) / 0.028) ** 2)
    m = np.abs(d - h - bosses) - e
    # anneau du sommet, sur son pied
    pied = S.capsule(p, SOMMET + [0, 0, -3], SOMMET + [0, 0, 3.4], 3.2, 2.0)
    a = S.tore(p, SOMMET + [0, 0, 8.6], (0.25, 1, 0), 5.0, 1.45)
    m = S.fond(m, S.fond(pied, a, 1.0), 1.4)
    # une fente part de l'éclat du bord et monte dans la calotte
    q = phi + 0.62 + 0.035 * fbm(np.column_stack([s * 9, 0 * s, 0 * s]), 1.0, 3, GRAINE + 6) - 0.10 * (s - 1)
    r = np.hypot(p[:, 0] - AXE_CASQUE[0], p[:, 1])
    fente = np.maximum(np.abs(np.angle(np.exp(1j * q))) * r - 1.5 * lisse(s, 0.45, 1.3), 0.42 - s) * 0.8
    return S.retire(m, np.where(r > 8, fente, 9.0), 0.3)


# la coiffe : un bandeau de cuir et ses sangles, à la taille d'une tête qui n'existe pas
COIFFE = np.array([-3.0, 0.0, 241.0])
SANGLES = tuple(np.radians(k) for k in (28, 88, 148, 212, 272, 332))


def coiffe(p):
    q = p - COIFFE
    r = np.hypot(q[:, 0], q[:, 1])
    z = q[:, 2] - 1.0 * np.sin(np.arctan2(q[:, 1], q[:, 0]) * 2 + 0.7)
    m = np.maximum(np.abs(r - 23.5) - 0.75, np.abs(z) - 3.6) - 0.25
    for i, a in enumerate(SANGLES):
        c, s = math.cos(a), math.sin(a)
        u, w = q[:, 0] * c + q[:, 1] * s, -q[:, 0] * s + q[:, 1] * c
        ligne = 0.10 * (u - 23) + 2.6 * np.sin(np.clip((u - 23) / 16.5, 0, 1) * np.pi) * -0.4 + 1.5
        b = np.maximum(np.maximum(np.abs(z - ligne) - 0.55, np.abs(w) - 2.1), np.maximum(22.4 - u, u - 39.5)) - 0.2
        if i == 4:                                          # celle-ci a lâché : elle pend
            b = np.maximum(np.maximum(np.abs(u - 24.9 - 0.02 * z * z * 0.2) - 0.5, np.abs(w) - 2.0), np.maximum(-17 - z, z - 2)) - 0.2
        m = S.fond(m, b, 0.5)
    return m


def battant(p):
    """Le battant de cloche pend au sommet du casque : une poire de bronze fendue, où brûle la dernière braise. Repère : son attache."""
    z = p[:, 2]
    r, phi = np.hypot(p[:, 0], p[:, 1]), np.arctan2(p[:, 1], p[:, 0])
    prof = table([(-33.5, 0.4), (-32.5, 3.0), (-29.5, 6.6), (-25.0, 8.6), (-20.0, 8.0), (-14.0, 5.0), (-9.0, 2.6), (-4.0, 1.7), (0.0, 1.7), (1.0, 0.5)])
    d = (r - prof(z)) * 0.86
    d = np.where(z > 1, np.hypot(np.maximum(r - 0.5, 0), z - 1), np.where(z < -33.5, np.hypot(np.maximum(r - 0.4, 0), z + 33.5), d))
    m = np.maximum(d, -(S.ellipsoide(p, (0, 0, -23.8), (6.9, 6.9, 7.6))))
    # cinq fentes, dont une éclatée
    n = 5
    k = np.angle(np.exp(1j * (phi - 0.25) * n)) / n * np.maximum(r, 1)
    haut_, bas_ = -17.2, -30.5
    large = 1.55 * np.sqrt(np.clip(1 - ((z - (haut_ + bas_) / 2) / ((haut_ - bas_) / 2)) ** 2, 0, 1)) + 0.02
    m = S.retire(m, np.maximum(np.abs(k) - large, np.maximum(z - haut_, bas_ - z)), 0.4)
    m = S.retire(m, S.boule(p + 1.3 * np.column_stack([fbm(p, 4, 2, GRAINE + 20 + i) for i in range(3)]), (7.4, 3.6, -25.5), 4.3), 0.3)
    m = S.fond(m, S.tore(p, (0, 0, -8.6), (0, 0, 1), 2.7, 0.75), 0.5)
    return S.fond(m, S.tore(p, (0, 0, 1.6), (1, 0, 0), 2.6, 0.95), 0.6)


def braise(p):
    """Le charbon dans le battant."""
    q = p - [0, 0, -23.8]
    return (np.linalg.norm(q * [1, 1, 0.9], axis=1) - 5.5 - 0.9 * cretes(p, 5, 2, GRAINE + 30) - 0.4 * fbm(p, 1.8, 2, GRAINE + 31)) * 0.8


MENTONNIERE = np.array([[14.0, 34.0, 246.0], [16.0, 31.0, 234.0], [19.0, 24.0, 222.0], [21.5, 15.0, 214.0], [22.5, 7.0, 208.0], [22.0, 2.0, 198.0]])
_AM = S.Axe(MENTONNIERE, dos=(1, 0, 0))


def mentonniere(p):
    """La jugulaire, attachée d'un seul côté : l'autre bout pend avec sa boucle."""
    a, c, d, bout, _ = _AM.situe(p)
    m = np.maximum(np.maximum(np.abs(d) - 0.55, np.abs(c) - 1.9), np.abs(bout) - 0.3) - 0.2
    o = _AM.point(0.90)
    t = unitaire(_AM.point(0.95) - _AM.point(0.85))
    e = np.cross(t, (1, 0, 0))
    q = np.column_stack([(p - o) @ t, (p - o) @ e, (p - o) @ np.cross(t, e)])
    cadre = np.maximum(np.maximum(np.abs(q[:, 0]) - 2.6, np.abs(q[:, 1]) - 3.3), 0) + np.minimum(np.maximum(np.abs(q[:, 0]) - 2.6, np.abs(q[:, 1]) - 3.3), 0)
    return np.minimum(m, np.hypot(cadre, q[:, 2]) - 0.62)


# ---- le tronc ---------------------------------------------------------------------------------------------------------------
_prof = table([(140, 26.0), (150, 28.0), (156, 27.0), (164, 29.0), (176, 34.0), (188, 37.5), (198, 37.5), (206, 33.0), (212, 26.5), (218, 22.5), (226, 22.0), (232, 23.0)])
_larg = table([(140, 34.0), (150, 37.0), (156, 36.0), (164, 39.0), (176, 45.0), (188, 51.0), (198, 54.0), (205, 52.0), (211, 41.0), (217, 30.0), (226, 27.5), (232, 28.5)])
_avance = table([(140, 0.0), (164, 1.0), (188, 3.0), (204, 0.5), (218, -2.5), (232, -2.5)])
COL, BAS_CUIRASSE = 217.5, 153.0
EPAULES = np.array([-2.0, 53.0, 203.0])
BRECHE = np.array([31.0, -23.0, 171.0])


def _torse(p):
    z = p[:, 2]
    return S.section(p[:, 0] - _avance(z), p[:, 1], _prof(z), _larg(z), 2.35) * 0.9


def anneau_rompu(y, z, r=14.5, large=3.4):
    """L'emblème du guet, usé : un anneau ouvert en haut à droite, posé sur deux vagues interrompues. Distance au tracé."""
    l, a = np.hypot(y, z), np.degrees(np.arctan2(z, -y))
    d = np.abs(l - r) - large / 2
    d = np.maximum(d, np.where((a > 28) & (a < 52), 1.5, -9))
    d = np.maximum(d, -(z + 4.0) - 2.0)
    for i, (z0, y0, y1) in enumerate(((-6.6, -17.5, 9.0), (-12.0, -8.0, 16.5))):
        v = z - z0 - 1.1 * np.sin(y * 0.36 + i)
        d = np.minimum(d, np.maximum(np.abs(v) - 1.35, np.maximum(y0 - y, y - y1)))
    return d


def _breche(p):
    """Un pan entier du flanc droit a disparu : on voit la chaîne au travers. Une seconde, plus petite, dans le dos."""
    w = p + np.column_stack([3.4 * fbm(p, 9, 2, GRAINE + 40 + i) + 1.2 * cretes(p, 4, 2, GRAINE + 45 + i) for i in range(3)])
    a = np.linalg.norm((w - BRECHE) / [1.6, 0.98, 1.18], axis=1) - 14.0
    b = np.linalg.norm((w - [-33, 23, 184]) / [1.6, 1.0, 0.75], axis=1) - 9.5
    return np.minimum(a, b) * 0.62


def cuirasse(p):
    z = p[:, 2] + 1.9 * fbm(p * [1, 1, 0.4], 21, 3, GRAINE + 50) + 0.55 * cretes(p, 7, 2, GRAINE + 51)
    d = _torse(p) - strates(z, (151, 163, 175.5, 189, 214), 2.3)
    d = d + 0.55 * fbm(p, 13, 3, GRAINE + 52)
    # arête du plastron, et l'emblème en relief
    dev = p[:, 0] > 0
    d = d - np.where(dev, 1.7 * np.exp(-((p[:, 1] - 0.5) / 3.6) ** 2) * lisse(p[:, 2], 158, 172) * lisse(p[:, 2], 212, 200), 0)
    e = np.where(dev, anneau_rompu(p[:, 1] - 1.0, p[:, 2] - 189.0), 9.0)
    d = d - 1.15 * lisse(e, 0.55, -0.35)
    m = tole(d, 3.9 + 0.8 * fbm(p, 19, 2, GRAINE + 53))
    m = S.coupe(m, BAS_CUIRASSE - p[:, 2] + ronge(p * [1, 1, 0.3], 17, GRAINE + 54, 0.9), 0.9)
    m = S.coupe(m, p[:, 2] - COL, 0.9)
    for s in (1, -1):
        o = EPAULES * [1, s, 1]
        q = p - o
        l = np.hypot(q[:, 0] / 1.04, q[:, 2] + 0.12 * s * q[:, 1])
        trou = np.maximum(l - 17.5, 38.5 - s * p[:, 1])
        m = S.retire(m, trou, 1.0)
        # ourlet de fer autour de l'emmanchure
        y = s * p[:, 1]
        m = S.fond(m, np.maximum(np.hypot(l - 18.6, np.clip(_torse(p) + 1.6, -4, 4)) - 1.75, 36.0 - y), 0.7)
    # ourlet du col
    m = S.fond(m, np.hypot(_torse(p) + 1.9, p[:, 2] - COL) - 2.35, 0.8)
    return S.retire(m, _breche(p), 0.5)


_prof_b = table([(96, 38.5), (104, 37.5), (114, 34.5), (126, 30.5), (136, 26.5), (144, 24.5), (150, 24.5)])
_larg_b = table([(96, 49.5), (104, 48.0), (114, 44.5), (126, 40.0), (136, 35.5), (144, 33.0), (150, 33.0)])
CEINTURE = 139.5


def _hanches(p):
    z = p[:, 2]
    return S.section(p[:, 0], p[:, 1], _prof_b(z), _larg_b(z), 2.25) * 0.93


def bassin(p):
    """Trois lames évasées sous une ceinture : la braconnière. Échancrée devant et derrière, là où pendent les pans du tablier."""
    z = p[:, 2] + 1.4 * fbm(p * [1, 1, 0.4], 18, 3, GRAINE + 60)
    d = _hanches(p) - strates(z, (103, 114.5, 126, 150), 2.1) + 0.5 * fbm(p, 12, 3, GRAINE + 61)
    m = tole(d, 3.1 + 0.5 * fbm(p, 17, 2, GRAINE + 62))
    m = S.coupe(m, 106.0 - p[:, 2] + ronge(p * [1, 1, 0.3], 14, GRAINE + 63, 0.8), 0.8)
    arche = np.hypot(p[:, 1] / 0.92, np.maximum(p[:, 2] - 100, 0) / 1.18) - 21.0
    m = S.retire(m, arche + 0.5 * ronge(p, 12, GRAINE + 64), 0.8)
    m = S.coupe(m, p[:, 2] - 145.0, 0.8)
    # la ceinture de cuir et sa grande boucle ronde
    h = np.hypot(np.maximum(np.abs(p[:, 2] - CEINTURE) - 3.9, 0), np.maximum(np.abs(_hanches(p) - 1.4) - 1.1, 0)) - 0.5
    m = S.fond(m, h, 0.4)
    b = S.tore(p, (float(_prof_b(CEINTURE)) + 3.4, 3.0, CEINTURE), (1, 0, 0), 7.0, 1.5)
    ard = S.capsule(p, (float(_prof_b(CEINTURE)) + 4.6, 3.0, CEINTURE + 6.6), (float(_prof_b(CEINTURE)) + 5.0, 3.0, CEINTURE - 7.8), 1.0, 0.8)
    return np.minimum(m, S.fond(b, ard, 0.5))


def tassette(p):
    """Plaque de cuisse qui pend sous la braconnière. Repère de son os : X vers le bas, Z dehors."""
    x, y = p[:, 0], p[:, 1]
    r = 23.0
    d = np.hypot(y, p[:, 2] + r - 2.0) - r - strates(-x + 1.2 * fbm(p, 9, 2, GRAINE + 70), (-35, -21, -8, 3), 1.4) + 0.35 * fbm(p, 8, 2, GRAINE + 71)
    large = 12.4 - 0.05 * x + 0.25 * ronge(p, 9, GRAINE + 72)
    m = np.maximum(tole(d, 2.0), np.abs(y) - large)
    bas = 31.0 - 0.018 * y * y + 0.5 * ronge(p, 10, GRAINE + 73)
    return S.coupe(S.coupe(m, x - bas, 0.8), -4.0 - x, 0.8)


# ---- les bras ------------------------------------------------------------------------------------------------------------------
LONG_BRAS, LONG_AVANT, LONG_CUISSE, LONG_JAMBE = 56.0, 53.0, 52.0, 48.0
_r_bras = table([(-6, 12.0), (4, 13.2), (16, 13.4), (32, 11.8), (44, 11.0), (54, 11.6)])


def bras(p):
    b = ronge(p * [0.4, 1, 1], 9, GRAINE + 80, 0.55)
    m, d = tube(p, _r_bras, 2.5, 2.0, 45.0, 0.95, 2.1, b)
    x = p[:, 0] + 1.2 * fbm(p, 10, 2, GRAINE + 81)
    s = strates(-x, (-46, -33, -19, 2), 1.5) - 0.4 * fbm(p, 8, 3, GRAINE + 82)
    m = np.maximum(d - s, -(d + 2.5))
    return S.coupe(S.coupe(m, 2.0 - p[:, 0] + b, 0.8), p[:, 0] - 45.0 + b, 0.8)


def coudiere(p):
    """Une bernique de cendre sur la pointe du coude. Son axe est la gauche de l'os."""
    q = np.column_stack([p[:, 0], p[:, 2], p[:, 1] - 5.5])
    return bernique(q, 14.5, 11.5, 11, 2.3, 0.16, GRAINE % 97, 0.92)


_r_avant = table([(-2, 10.6), (6, 11.4), (18, 12.8), (32, 12.2), (42, 13.0), (50, 15.4), (58, 18.6), (64, 20.0)])


def avant(p):
    """Canon d'avant-bras : il s'évase en manche ouverte autour du poignet, d'où sort la chaîne."""
    b = ronge(p * [0.35, 1, 1], 11, GRAINE + 90, 0.75)
    r = _r_avant(p[:, 0])
    d = S.section(p[:, 1], p[:, 2], r * 1.04, r, 2.2) * 0.95
    x = p[:, 0] + 1.3 * fbm(p, 12, 2, GRAINE + 91)
    d = d - strates(x, (7, 22, 40, 66), 0.0) - 1.4 * lisse(x, 21.6, 22.2) * lisse(x, 40, 22) - 1.6 * lisse(x, 39.6, 40.3) * lisse(x, 62, 41) + 0.42 * fbm(p, 9, 3, GRAINE + 92)
    m = tole(d, 2.5)
    m = S.coupe(S.coupe(m, 5.0 - p[:, 0] + 0.5 * b, 0.8), p[:, 0] - 58.0 + b, 0.8)
    # trois côtes de renfort, comme sur la coquille
    for a in (-0.65, 0.0, 0.65):
        v = np.array([math.sin(a), math.cos(a)])
        e = np.abs(p[:, 1] * v[1] - p[:, 2] * v[0]) if False else np.abs(p[:, 1] * math.cos(a) - p[:, 2] * math.sin(a))
        cote = np.maximum(np.maximum(e - 0.9, np.abs(d - 0.2) - 1.0), np.maximum(25.0 - p[:, 0], p[:, 0] - 54.0))
        m = S.fond(m, np.where(p[:, 2] * math.cos(a) + p[:, 1] * math.sin(a) > 0, cote, 9.0), 0.8)
    return m


def paume(p):
    """Main de gantelet. Repère : X vers les doigts, Z dos de la main, pouce du côté -Y."""
    x, y, z = p.T
    m = S.pave(p, (8.5, 0, -0.5), (9.4, 8.6 + 0.0 * x.mean(), 4.0), 3.0)
    m = S.fond(m, S.capsule(p, (-5, 0, 0), (4, 0, 0), 5.4, 6.4), 2.5)
    m = S.fond(m, S.ellipsoide(p, (5.0, -8.2, -2.0), (6.2, 4.2, 3.9)), 2.2)
    # deux lames sur le dos de la main, puis les phalanges armées
    for x0, x1, h in ((-2.0, 7.2, 4.9), (5.6, 14.6, 4.5)):
        l = np.maximum(np.maximum(x0 - x, x - x1 - 0.05 * y * y * 0.3), np.maximum(np.abs(y) - 8.9, np.abs(z - h + 0.028 * y * y) - 0.85)) - 0.25
        m = S.fond(m, l, 0.35)
    for yk in (-6.7, -2.3, 2.2, 6.6):
        q = p - [16.4, yk, 2.1]
        m = S.fond(m, S.ellipsoide(q, (0, 0, 0), (3.1, 2.3, 2.9)), 0.7)
    return m + 0.22 * fbm(p, 4.5, 3, GRAINE + 100)


def phalange(p):
    """Premier os d'un doigt, sa plaque au-dessus."""
    m = S.capsule(p, (0, 0, 0), (10.0, 0, 0), 2.55, 2.25)
    a = S.capsule(p, (1.6, 0, 0.55), (8.2, 0, 0.45), 2.85, 2.6)
    a = np.maximum(a, np.maximum(0.8 - p[:, 0], p[:, 0] - 9.2) - 0.15)
    a = np.maximum(a, -0.4 - p[:, 2])
    return S.fond(m, a, 0.3) + 0.12 * fbm(p, 2.6, 2, GRAINE + 110)


def griffe(p):
    """Bout du doigt : une pointe de tôle, un peu crochue."""
    x = np.clip(p[:, 0], 0, 11.5)
    q = p + np.column_stack([0 * x, 0 * x, 0.021 * x * x])
    r = table([(-1, 2.0), (0, 2.45), (3, 2.5), (6.5, 2.05), (9.5, 1.15), (11.5, 0.35)])(p[:, 0])
    d = np.linalg.norm(np.column_stack([p[:, 0] - x, q[:, 1], q[:, 2]]), axis=1) - np.where(p[:, 0] < 0, 2.45, r)
    d = d * 0.88 - 0.22 * lisse(np.abs(p[:, 0] - 3.4), 0.5, 0.3)
    return d + 0.10 * fbm(p, 2.4, 2, GRAINE + 111)


# ---- les épaules ----------------------------------------------------------------------------------------------------------------
def _lame_epaule(p, r, y0, z0, z1, ouvre, e, graine):
    """Lame cintrée autour du bras : elle couvre le dehors, de `z1` en haut à `z0` en bas."""
    a = np.arctan2(p[:, 0], p[:, 1] - y0)
    l = np.hypot(p[:, 0] / 1.08, p[:, 1] - y0)
    w = p[:, 2] + 1.0 * fbm(p, 9, 2, graine)
    evase = r + 0.16 * (z1 - p[:, 2]) - 0.5 * fbm(p, 8, 2, graine + 1)
    d = (l - evase) * 0.95
    m = np.maximum(tole(d, e), (np.abs(a) - ouvre) * r * 0.8)
    bas = z0 + 3.4 * (np.abs(a) / ouvre) ** 2 + 0.55 * ronge(p * [1, 1, 0.4], 9, graine + 2)
    return S.coupe(S.coupe(m, bas - w, 0.7), p[:, 2] - z1, 0.7)


def epauliere_g(p):
    """La grande épaule : une bernique couchée sur l'épaule, trois lames dessous, un haut garde-col. Repère du monde, origine à l'épaule."""
    n = unitaire(np.array([0.05, 0.62, 0.78]))
    x = unitaire(np.array([1.0, 0, -0.05]))
    x = unitaire(x - (x @ n) * n)
    r = np.column_stack([x, np.cross(n, x), n])
    m = bernique((p - [0.0, 3.0, 3.5]) @ r, 28.5, 19.5, 17, 2.8, 0.14, 5, 0.96)
    for r_, y0, z0, z1, o, g in ((22.5, 2.0, -17.0, 1.0, 1.75, 120), (20.5, 2.0, -28.5, -12.0, 1.62, 125), (18.4, 1.6, -39.5, -24.0, 1.45, 130)):
        m = np.minimum(m, _lame_epaule(p, r_, y0, z0, z1, o, 2.3, GRAINE + g))
    # garde-col : une joue dressée entre l'épaule et le casque
    q = p - [0, -9.0, 14.0]
    d = np.abs(q[:, 1] + 0.012 * q[:, 0] ** 2 - 0.16 * q[:, 2]) - 1.25
    bord = np.hypot(q[:, 0] / 21.0, (q[:, 2] + 6) / 25.0) - 1 + 0.05 * ronge(p, 9, GRAINE + 135)
    j = np.maximum(np.maximum(d, bord * 19), -7.0 - q[:, 2])
    return S.fond(m, S.coupe(j, d, 0.3), 1.4)


def epauliere_d(p):
    """L'autre épaule a brûlé : il n'en reste qu'une calotte ébréchée et une lame. Sculptée pour la droite."""
    q = p * [1, -1, 1]
    d = S.ellipsoide(q, (-0.5, 1.0, -5.0), (21.5, 20.5, 21.0))
    d = d - strates(q[:, 2] + 1.3 * fbm(p, 9, 2, GRAINE + 141), (-14, -3, 7, 20), 1.6) + 0.45 * fbm(p, 8, 3, GRAINE + 142)
    m = tole(d, 2.4)
    m = S.coupe(m, -10.0 - q[:, 2] + ronge(p * [1, 1, 0.4], 10, GRAINE + 143, 0.9), 0.7)
    m = S.coupe(m, -(q[:, 1] + 8.0 + 0.10 * q[:, 2]) + 0.4 * ronge(p, 9, GRAINE + 144), 0.7)
    w = q + np.column_stack([2.6 * fbm(p, 7, 2, GRAINE + 145 + i) for i in range(3)])
    m = S.retire(m, (np.linalg.norm((w - [15, 14, 3]) / [1.2, 1.2, 0.85], axis=1) - 8.0) * 0.75, 0.4)
    return np.minimum(m, _lame_epaule(q, 18.6, 1.0, -26.0, -9.0, 1.35, 2.2, GRAINE + 150))


# ---- les jambes ------------------------------------------------------------------------------------------------------------------
_r_cuisse = table([(-8, 15.0), (2, 17.2), (12, 17.6), (26, 16.0), (40, 13.6), (52, 13.0)])
_r_jambe = table([(-4, 12.6), (6, 13.6), (15, 14.2), (28, 12.4), (40, 10.2), (47, 10.6), (53, 12.0)])


def cuisse(p):
    r = _r_cuisse(p[:, 0])
    d = S.section(p[:, 1], p[:, 2] - 0.6, r * 0.96, r, 2.15) * 0.95
    x = p[:, 0] + 1.3 * fbm(p, 11, 2, GRAINE + 160)
    d = d - strates(-x, (-47, -30, -14, 8), 1.7) + 0.45 * fbm(p, 9, 3, GRAINE + 161)
    m = tole(d, 2.7)
    haut_ = 3.0 - 0.20 * p[:, 2] + 0.10 * p[:, 1]
    b = ronge(p * [0.4, 1, 1], 11, GRAINE + 162, 0.6)
    return S.coupe(S.coupe(m, haut_ - p[:, 0] + b, 0.8), p[:, 0] - 43.0 - 0.18 * p[:, 2] + b, 0.8)


def genouillere(p):
    """Une bernique devant le genou, une aile dehors. Repère : X le long de la jambe, Z devant."""
    m = bernique(p - [0, 0, 5.0], 14.8, 12.5, 13, 2.3, -0.14, 31, 0.96)
    q = p - [1.0, 15.0, 3.0]
    l, a = np.hypot(q[:, 0], q[:, 2]), np.arctan2(q[:, 2], q[:, 0])
    aile = np.maximum(np.abs(q[:, 1] - 0.018 * l * l) - 1.0, l - 10.5 - 0.7 * np.abs(np.cos(3.5 * a)) - 0.35 * ronge(p, 7, GRAINE + 171))
    return S.fond(m, S.coupe(aile, l - 11.6, 0.4), 1.2)


def jambe(p):
    r = _r_jambe(p[:, 0])
    d = S.section(p[:, 1], p[:, 2] + 0.6, r * 0.95, r, 2.1) * 0.95
    x = p[:, 0] + 1.2 * fbm(p, 11, 2, GRAINE + 180)
    arete = 1.5 * np.exp(-(p[:, 1] / 2.6) ** 2) * (p[:, 2] > 0)
    d = d - 1.5 * lisse(x, 18.5, 17.8) * lisse(x, 4, 17) - 1.4 * lisse(x, 35.8, 35.1) * lisse(x, 19, 34) - arete + 0.42 * fbm(p, 9, 3, GRAINE + 181)
    m = tole(d, 2.4)
    b = ronge(p * [0.4, 1, 1], 11, GRAINE + 182, 0.6)
    haut_ = 5.0 - 0.32 * p[:, 2]
    return S.coupe(S.coupe(m, haut_ - p[:, 0] + b, 0.8), p[:, 0] - 47.0 + 0.6 * b, 0.8)


SEMELLE = -18.0


def pied(p):
    """Soleret, du talon à la pliure des orteils. Repère : cheville, X vers l'avant, Z en haut."""
    x, y, z = p.T
    dessus = table([(-15, -8.0), (-10, 1.0), (-4, 4.5), (3, 3.5), (9, -2.0), (15, -6.4), (22, -8.8)])(x)
    demi = table([(-15, 6.0), (-10, 8.4), (0, 9.0), (10, 9.8), (18, 10.2), (22, 10.0)])(x)
    s = strates(-x + 0.7 * fbm(p, 7, 2, GRAINE + 190), (-23, -16.5, -10, -3.5, 16), 1.1)
    zc = (dessus + SEMELLE) / 2
    d = S.section(y, z - zc, demi + 0.7 * s, (dessus - SEMELLE) / 2 + s, 2.6)
    d = np.maximum(d, SEMELLE - z)
    d = S.coupe(d, np.maximum(-14.6 - x, x - 20.5), 1.6)
    # ouvert en haut : la jambe y plonge
    d = S.retire(d, S.ellipsoide(p, (-3.0, 0, 7.0), (9.0, 7.0, 11.0)), 0.7)
    semelle = S.pave(p, (2.5, 0, SEMELLE + 1.3), (17.5, 10.4, 1.3), 0.8)
    return S.fond(d, semelle, 0.3) + 0.25 * fbm(p, 6, 3, GRAINE + 191)


def orteils(p):
    """Bout du soleret. Repère : pliure des orteils, 12 cm au-dessus de la semelle."""
    x, y, z = p.T
    bas = SEMELLE + 12.0
    dessus = table([(-4, 2.6), (2, 2.4), (8, 0.6), (13, -1.8), (17, -4.2)])(x)
    demi = table([(-4, 10.0), (3, 10.2), (9, 8.6), (14, 5.4), (17.5, 1.0)])(x)
    s = strates(-x + 0.6 * fbm(p, 6, 2, GRAINE + 195), (-18, -8, -1, 6), 1.0)
    d = S.section(y, z - (dessus + bas) / 2, demi + 0.5 * s, (dessus - bas) / 2 + s, 2.5)
    d = np.maximum(d, bas - z)
    d = S.coupe(d, np.maximum(-3.0 - x, x - 17.4), 1.2)
    return d + 0.22 * fbm(p, 5, 3, GRAINE + 196)


# ---- la barre de porte -----------------------------------------------------------------------------------------------------------
BARRE = (-50.0, 186.0)                                      # bouts de la poutre ; l'origine est la main droite
PIERRE = np.array([128.0, 0.0, 22.5])
CERCLES = (40.0, 92.0, 164.0)
_hy = table([(-50, 4.3), (22, 4.3), (32, 5.2), (186, 5.0)])
_hz = table([(-50, 4.7), (22, 4.7), (33, 8.6), (100, 9.0), (186, 8.3)])


def _poutre(p):
    x = np.clip(p[:, 0], *BARRE)
    a, b = _hy(x), _hz(x)
    ch = lisse(p[:, 0], 30, 22)                              # la poignée est presque ronde, la poutre presque carrée
    d = S.section(p[:, 1], p[:, 2], a, b, 5.5) * (1 - ch) + S.section(p[:, 1], p[:, 2], a, b, 2.2) * ch
    return np.maximum(d, np.maximum(BARRE[0] - p[:, 0], p[:, 0] - BARRE[1]))


def poutre(p):
    """Vieux chêne : arêtes usées par deux mille ouvertures, gerces, un éclat perdu sous le bout."""
    d = _poutre(p)
    q = p * [0.09, 1, 1]
    d = d + 0.35 * fbm(q, 3.2, 3, GRAINE + 200) * lisse(p[:, 0], 24, 34)
    for y, z, x0, x1, g in ((5.0, 2.6, 46, 118, 0.42), (5.0, -3.4, 100, 160, 0.38), (-5.0, 1.0, 52, 150, 0.45), (0.8, 9.0, 60, 112, 0.36), (-1.0, -9.0, 44, 90, 0.40)):
        w = 0.7 * fbm(np.column_stack([p[:, 0] / 11, 0 * p[:, 0], 0 * p[:, 0]]), 1.0, 3, GRAINE + int(10 * abs(z)) + 210)
        l = np.hypot(np.maximum(np.abs(p[:, 1] - y) - 1.6, 0), p[:, 2] - z - w) if abs(y) > 4 else np.hypot(p[:, 1] - y - w, np.maximum(np.abs(p[:, 2] - z) - 1.6, 0))
        t = np.clip((p[:, 0] - x0) / (x1 - x0), 0, 1)
        d = S.retire(d, l - g * np.sin(np.pi * t) ** 0.5 + 0.02, 0.15)
    eclat = S.demi_espace(p, (150, 0, -5.6), (0.10, 0.12, 1.0)) + 0.8 * cretes(q, 2.4, 2, GRAINE + 205)
    d = S.retire(d, np.maximum(eclat, np.maximum(118 - p[:, 0], 0) - 2.5 + 0.0 * p[:, 0]), 0.5)
    # cordage serré autour de la poignée
    tour = 0.62 * np.abs(np.sin(np.pi * (p[:, 0] / 2.6 + 0.10 * np.sin(np.arctan2(p[:, 2], p[:, 1])))))
    return d - np.where((p[:, 0] > -40) & (p[:, 0] < 19), tour, 0.0) * lisse(np.abs(p[:, 0] + 10.5), 29.5, 28.0)


def ferrures(p):
    """Cercles, sabot, pommeau, et la gâche arrachée du mur avec sa pierre."""
    x = p[:, 0]
    d0 = S.section(p[:, 1], p[:, 2], _hy(np.clip(x, *BARRE)) + 0.9, _hz(np.clip(x, *BARRE)) + 0.9, 6.0)
    mur = lambda e: np.maximum(d0 - e, -(d0 + 1.3))
    m = np.full(len(p), 1e3)
    for i, c in enumerate(CERCLES):
        m = np.minimum(m, np.maximum(mur(0.25), np.abs(x - c - 0.25 * fbm(p, 6, 2, GRAINE + 220 + i)) - 3.6) - 0.2)
    # le sabot : un étui de fer, puis une langue brisée
    sab = np.maximum(d0 - 0.7, np.maximum(172.0 - x, x - 190.0))
    creux = S.section(p[:, 1], p[:, 2], 4.4, 7.6, 5.5)
    sab = S.retire(sab, np.maximum(creux, x - 186.5), 0.1)
    q = p - [190, 0, 1.5]
    langue = np.maximum(np.abs(q[:, 1]) - 2.0 + 0.035 * q[:, 0], np.abs(q[:, 2] + 0.12 * q[:, 0]) - 7.0 + 0.24 * q[:, 0])
    langue = np.maximum(langue, np.maximum(-3 - q[:, 0], q[:, 0] - 18.5 + 0.5 * q[:, 2] + 0.8 * ronge(p, 7, GRAINE + 225)))
    m = np.minimum(m, S.fond(sab, langue, 1.0))
    # le pommeau et son anneau
    pom = np.maximum(S.section(p[:, 1], p[:, 2], 5.6, 6.0, 2.4), np.maximum(-56.5 - x, x + 44.0))
    pom = S.retire(pom, np.maximum(S.section(p[:, 1], p[:, 2], 4.1, 4.5, 2.2), -50.5 - x), 0.1)
    oeil = S.tore(p, (-60.5, 0, 0), (0, 1, 0), 4.6, 1.5)
    m = np.minimum(m, S.fond(S.coupe(pom, pom, 0.5), oeil, 1.0))
    # la gâche : une bride en U qui passe sous la poutre et tient la pierre
    q = p - [PIERRE[0], 0, 0]
    u = np.maximum(np.abs(q[:, 1]), 0)
    jamb = np.maximum(np.maximum(np.abs(u - 7.2) - 1.15, np.abs(q[:, 0]) - 4.2), np.maximum(-10.5 - p[:, 2], p[:, 2] - 24.0))
    fond_ = np.maximum(np.maximum(np.abs(p[:, 2] + 10.6) - 1.15, np.abs(q[:, 0]) - 4.2), u - 8.35)
    m = np.minimum(m, S.fond(jamb, fond_, 0.8) - 0.15)
    # une seconde, tordue, qui n'a gardé que ses clous
    q = p - [70.0, 0, 0]
    k = 0.045 * np.maximum(-p[:, 2] - 8, 0) ** 1.4
    jamb = np.maximum(np.maximum(np.abs(np.abs(q[:, 1] - k) - 6.6) - 1.0, np.abs(q[:, 0] - 0.5 * k) - 3.4), np.maximum(p[:, 2] - 11.2, -p[:, 2] - 19.0 - 3.0 * np.sign(q[:, 1])))
    fond_ = np.maximum(np.maximum(np.abs(p[:, 2] - 11.0) - 1.0, np.abs(q[:, 0]) - 3.4), np.abs(q[:, 1]) - 7.6)
    return np.minimum(m, S.fond(jamb, fond_, 0.8) - 0.12)


def pierre(p):
    """Un morceau du mur, parti avec la barre : deux assises, du mortier, des angles cassés."""
    q = p - PIERRE
    w = q + np.column_stack([0.8 * fbm(p, 9, 3, GRAINE + 230 + i) for i in range(3)])
    a = S.pave(w - [-3.5, 0.4, -1.5], (0, 0, 0), (15.0, 12.0, 7.4), 1.6)
    b = S.pave(w - [4.5, -0.6, 11.6], (0, 0, 0), (12.0, 11.2, 5.8), 1.6)
    m = S.fond(a, b, 0.7)
    for o, n in (((13, 9, 12), (0.8, 0.5, 0.75)), ((-17, -9, 5), (-0.85, -0.5, 0.45)), ((-15, 11, -6), (-0.6, 0.8, -0.35)), ((14, -10, -5), (0.75, -0.7, -0.35)), ((3, 3, 18.4), (0.2, 0.3, 1.0))):
        m = S.coupe(m, S.demi_espace(q, o, n) + 0.9 * cretes(p, 6, 2, GRAINE + 240), 0.5)
    return S.retire(m, _poutre(p) - 0.2, 0.2)


# ---- la chaîne ----------------------------------------------------------------------------------------------------------------------
MAILLE, LARGE, FIL = 40.0, 22.0, 3.0                         # longueur et largeur hors tout, rayon du fer
PAS_CHAINE = MAILLE - 4 * FIL                                # d'une maille à la suivante


def maille(p, etai=True):
    """Maille d'ancre, avec son étai au milieu. X le long de la chaîne, à plat dans XY."""
    a, b = MAILLE / 2 - LARGE / 2, LARGE / 2 - FIL
    x = np.maximum(np.abs(p[:, 0]) - a, 0)
    d = np.hypot(np.hypot(x, p[:, 1]) - b, p[:, 2]) - FIL * (1 + 0.05 * fbm(p, 5, 2, GRAINE + 250))
    if etai:
        d = S.fond(d, S.capsule(p, (0, -b, 0), (0, b, 0), 2.2 - 0.0), 1.2)
    return d


def crochet(p):
    """Grappin au bout de la chaîne : trois ongles autour d'une tige. X vers l'avant."""
    m = S.fond(S.capsule(p, (0, 0, 0), (22, 0, 0), 2.4, 3.0), S.tore(p, (-4.0, 0, 0), (0, 1, 0), 4.2, 1.5), 1.0)
    for i in range(3):
        a = 2 * math.pi * i / 3 + 0.5
        v = np.array([0, math.cos(a), math.sin(a)])
        pts = np.array([[20, 0, 0], [26, 0, 0], [25, 0, 0], [17, 0, 0], [9, 0, 0]], float) + np.outer([0, 5, 12, 16.5, 17.5], v)
        for (u, w), (r0, r1) in zip(zip(pts, pts[1:]), ((3.0, 2.7), (2.7, 2.3), (2.3, 1.6), (1.6, 0.4))):
            m = S.fond(m, S.capsule(p, u, w, r0, r1), 0.8)
    return m


# ---- étoffe et affaires du guet ------------------------------------------------------------------------------------------------------
PAN = (137.0, 58.0)                                          # haut et bas du tablier


def tablier(p):
    """Pan du tablier du guet, devant : drap épais, plis droits, bas brûlé. L'autre pan est le même, tourné vers le dos."""
    z, y = p[:, 2], p[:, 1]
    u = (PAN[0] - z) / (PAN[0] - PAN[1])
    plis = (1.7 * np.sin(y * 0.36 + 0.8) + 0.9 * np.sin(y * 0.71 + 2.2 + 0.02 * z)) * lisse(u, 0.02, 0.5)
    x0 = 33.5 + 9.5 * lisse(u, 0.0, 0.42) + 1.0 * u + plis - 0.010 * y * y * (0.4 + u)
    d = np.abs(p[:, 0] - x0) * 0.86 - 0.75
    large = 19.5 + 4.5 * u + 0.8 * fbm(p * [0, 1, 0.3], 9, 2, GRAINE + 260)
    bas = PAN[1] + 4.0 * fbm(np.column_stack([y, 0 * y, 0 * y]), 9, 2, GRAINE + 261)
    for yc, h, w in ((-12.5, 26.0, 3.2), (-1.5, 13.0, 2.0), (8.0, 33.0, 2.6), (17.5, 17.0, 3.0)):
        bas = np.maximum(bas, PAN[1] + h * np.clip(1 - np.abs(y - yc - 0.05 * (z - 60)) / w, 0, 1) ** 0.6)
    m = np.maximum(d, np.abs(y - 1.0) - large)
    m = np.maximum(m, np.maximum((bas - z) * 0.55 + 0.5 * cretes(p * [0, 1, 1], 4, 2, GRAINE + 262), z - PAN[0]))
    trou = np.hypot((y + 11) / 1.1, (z - 98) / 0.8) - 3.4 - 1.2 * fbm(p, 4, 2, GRAINE + 263)
    return np.maximum(m, -trou * 0.8)


def cles(p):
    """Le trousseau qui n'ouvre plus rien. Repère : attache en haut, il pend vers -Z."""
    m = S.tore(p, (0, 0, -6.0), (1, 0, 0.0), 5.6, 0.85)
    for i, (a, l) in enumerate(((-0.42, 15.0), (0.02, 18.0), (0.40, 13.5))):
        o = np.array([0.0, 5.6 * math.sin(a), -6.0 - 5.6 * math.cos(a)])
        t = np.array([0.10 * (i - 1), math.sin(a * 0.8), -math.cos(a * 0.8)])
        e = unitaire(np.cross((1.0, 0.2 * (i - 1), 0), t))
        n = np.cross(t, e)
        m = np.minimum(m, S.tore(p, o + 2.9 * t, n, 2.7, 0.75))
        m = S.fond(m, S.capsule(p, o + 5.4 * t, o + l * t, 0.95, 0.85), 0.3)
        for k, h in ((0.80, 3.4), (0.94, 4.2)):
            c = o + k * l * t + 0.5 * h * e
            m = S.fond(m, S.pave(p, c, (h / 2, 0.95, 0.6), 0.2, np.column_stack([e, t, n])), 0.2)
    return m


def gamelle(p):
    """Gamelle encore pleine, pendue par son anse. Repère : attache en haut."""
    z = p[:, 2] + 15.0
    l = np.hypot(p[:, 0], p[:, 1])
    pot = np.maximum(l - 8.2 - 0.05 * z, np.abs(z) - 6.6) * 0.95
    m = S.coupe(pot, pot, 0.8)
    m = S.fond(m, np.hypot(l - 8.7, z - 3.4) - 0.65, 0.3)
    m = S.fond(m, np.maximum(l - 7.4, np.abs(z - 7.3) - 0.9) - 0.2, 0.4)
    anse = np.hypot(np.hypot(p[:, 1] / 0.95, np.maximum(z - 1.5, 0) / 1.45) - 9.4, p[:, 0]) - 0.75
    return S.fond(m, np.maximum(anse, 1.0 - z), 0.4)
