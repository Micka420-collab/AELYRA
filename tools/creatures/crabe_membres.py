"""Le Crabe de quille, les membres : pattes, herminette, fer à calfat, face, yeux et queue repliée.

Chaque morceau est sculpté dans le repère de son os : X vers l'articulation suivante, Z vers le dos, Y à gauche.
"""
from __future__ import annotations

import numpy as np

from personnages.bruits import cretes, fbm, lisse
from personnages.maillage import unitaire

from . import sculpture as S
from .arthropode import emboiture
from .crabe_coque import table

GRAINE = 22000
L1, L2, L3, LA = 27.5, 22.5, 14.0, 21.5                     # cuisse, jambe, ongle, aviron
# rayons des rotules : le début de chaque segment tourne dans le bout du précédent
R1, R2, R3 = 2.55, 2.25, 1.65


def _bosse(phi, centre, large):
    """Arête le long du membre, à l'angle `centre` (degrés, 90 = dos)."""
    e = np.angle(np.exp(1j * (phi - np.radians(centre))))
    return np.exp(-(e / np.radians(large)) ** 2)


def _epines(p, axe, liste, k=0.5):
    """Épines courtes : (abscisse, côté, dos, longueur, rayon, direction (avant, côté, dos))."""
    d = np.full(len(p), 1e3)
    for a, c, h, l, r, e in liste:
        o = axe.point(np.array(a), np.array(c), np.array(h))
        d = S.fond(d, S.capsule(p, o, o + l * unitaire(np.array(e, float)), r, 0.12), 0.0)
    return d


def _hors(p, o, n):
    """Tout ce qui dépasse du plan passant par o : à enlever."""
    return S.demi_espace(p, o, -np.asarray(n, float))


# ---- patte marcheuse ------------------------------------------------------------------------------------------
AXE_1 = S.Axe([(0, 0, 0), (0.22 * L1, 0, -1.9), (0.5 * L1, 0, -2.3), (0.8 * L1, 0, -0.9), (L1, 0, 0)])
_h1 = table([(0, 2.3), (0.06, 2.2), (0.10, 2.6), (0.13, 2.45), (0.30, 3.1), (0.6, 3.4), (0.84, 3.15), (0.93, 3.6), (1, 3.55)])
_e1 = table([(0, 2.2), (0.06, 2.0), (0.10, 2.4), (0.13, 2.1), (0.30, 1.95), (0.6, 2.0), (0.84, 2.15), (0.93, 2.95), (1, 3.05)])


def cuisse(p):
    """Premier os : lame arquée qui passe dans l'échancrure du plat-bord, crête dentée sur le dos, col au genou."""
    def rayon(a, phi):
        r = S.ovale(phi, _e1(a), _h1(a), 2.35)
        m = lisse(a, 0.15, 0.26) * lisse(a, 0.92, 0.80)
        return r + m * (0.45 * _bosse(phi, 90, 13) + 0.26 * _bosse(phi, -76, 14) + 0.26 * _bosse(phi, -104, 14) - 0.20 * _bosse(phi, 40, 16) - 0.20 * _bosse(phi, 140, 16))
    d = S.membre(p, AXE_1, rayon)
    d = S.fond(d, S.boule(p, (0, 0, 0), R1), 0.6)
    ep = [(0.30, 0, 3.2, 0.9, 0.55, (0.5, 0, 1)), (0.42, 0.1, 3.5, 1.2, 0.62, (0.6, 0.1, 1)), (0.55, -0.1, 3.6, 1.6, 0.70, (0.7, -0.1, 1)),
          (0.68, 0.1, 3.5, 1.9, 0.76, (0.8, 0.1, 1)), (0.82, 0, 3.2, 2.5, 0.90, (0.9, 0, 1))]
    d = S.fond(d, _epines(p, AXE_1, ep), 0.8)
    j = np.array([L1, 0, 0])
    creux = S.reunit([S.boule(p, j, R2 + 0.22), S.capsule(p, j, j + [1.2, 0, -6], R2 + 0.15, 2.9), S.capsule(p, j, j + [-1.9, 0, -6], R2, 2.5), _hors(p, j + [1.5, 0, 0.6], (0.80, 0, -0.60))], 0.5)
    return emboiture(d, creux)


AXE_2 = S.Axe([(0, 0, 0), (0.18 * L2, 0, 0.7), (0.32 * L2, 0, 0.75), (0.65 * L2, 0, 0.35), (L2, 0, 0)])
_h2 = table([(0, 2.1), (0.08, 2.05), (0.22, 3.05), (0.315, 2.85), (0.345, 2.30), (0.5, 2.5), (0.8, 2.2), (0.93, 2.5), (1, 2.45)])
_e2 = table([(0, 2.0), (0.08, 1.9), (0.22, 2.30), (0.315, 2.20), (0.345, 1.7), (0.5, 1.7), (0.8, 1.6), (0.93, 2.1), (1, 2.15)])


def jambe(p):
    """Deuxième os : genou en bourse, anneau de mue, puis canon à arêtes."""
    def rayon(a, phi):
        r = S.ovale(phi, _e2(a), _h2(a), 2.3)
        m = lisse(a, 0.36, 0.44) * lisse(a, 0.92, 0.82)
        g = lisse(a, 0.10, 0.18) * lisse(a, 0.31, 0.26)
        return r + m * (0.34 * _bosse(phi, 90, 14) + 0.25 * _bosse(phi, -90, 15) - 0.17 * _bosse(phi, 35, 18) - 0.17 * _bosse(phi, 145, 18)) + g * 0.38 * _bosse(phi, 90, 22)
    d = S.membre(p, AXE_2, rayon)
    d = S.fond(d, S.boule(p, (0, 0, 0), R2), 0.5)
    ep = [(0.25, 0, 3.1, 2.0, 0.95, (0.9, 0, 1)), (0.46, 0, 2.6, 0.8, 0.48, (0.8, 0, 1)), (0.58, 0, 2.45, 0.9, 0.48, (0.9, 0, 1)), (0.72, 0, 2.25, 1.0, 0.48, (1, 0, 1))]
    d = S.fond(d, _epines(p, AXE_2, ep), 0.6)
    j = np.array([L2, 0, 0])
    creux = S.reunit([S.boule(p, j, R3 + 0.2), S.capsule(p, j, j + [3.0, 0, -4.2], R3 + 0.1, 2.0), _hors(p, j + [1.0, 0, 0.2], (0.93, 0, -0.36))], 0.4)
    return emboiture(d, creux, 0.18)


AXE_3 = S.Axe([(0, 0, 0), (0.25 * L3, 0, 0.55), (0.6 * L3, 0, 0.45), (0.88 * L3, 0, -0.2), (L3, 0, -0.75)])
_h3 = table([(0, 1.55), (0.12, 1.55), (0.25, 1.90), (0.6, 1.28), (0.88, 0.62), (1, 0.18)])
_e3 = table([(0, 1.45), (0.12, 1.35), (0.25, 1.36), (0.6, 0.95), (0.88, 0.50), (1, 0.16)])


def griffe(p):
    """Troisième os : ongle cannelé, corne sombre au bout."""
    def rayon(a, phi):
        r = S.ovale(phi, _e3(a), _h3(a), 2.2)
        m = lisse(a, 0.16, 0.28) * lisse(a, 1.0, 0.75)
        return r * (1 + m * 0.10 * np.cos(4 * phi)) + 0.14 * m * _bosse(phi, 90, 16)
    d = S.membre(p, AXE_3, rayon)
    return S.fond(d, S.boule(p, (0, 0, 0), R3), 0.4)


# ---- pattes arrière : les avirons -------------------------------------------------------------------------------
AXE_A = S.Axe([(0, 0, 0), (0.25 * LA, 0, 0.5), (0.6 * LA, 0, 0.7), (LA, 0, 0.0)])
_ha = table([(0, 1.5), (0.12, 1.45), (0.25, 1.35), (0.45, 0.95), (0.75, 0.60), (0.92, 0.45), (1, 0.36)])
_ea = table([(0, 1.5), (0.10, 1.45), (0.22, 1.85), (0.40, 4.1), (0.62, 5.7), (0.84, 5.5), (1, 4.2)])


def aviron(p):
    """Dernier os des pattes arrière, large et plat : une pelle d'aviron, nervure au milieu, bord usé et une ébréchure."""
    a, c, h, bout, _ = AXE_A.situe(p)
    d = S.section(c, h, _ea(a), _ha(a), 2.6)
    d = np.where(bout < 0, np.hypot(np.maximum(d, 0), bout) + np.minimum(d, 0), d)
    m = lisse(a, 0.16, 0.34) * lisse(a, 0.92, 0.70)
    d = d - m * (0.42 * np.exp(-(c / 0.75) ** 2) + 0.10 * np.exp(-((np.abs(c) - 0.55 * _ea(a)) / 0.35) ** 2))
    d = S.coupe(d, (a - 1) * LA + np.maximum(bout, 0) + 0.13 * np.abs(c) ** 1.7 + 0.25 * cretes(np.column_stack([c, 0 * c, 0 * c]), 1.9, 2, GRAINE + 41), 0.3)
    d = S.retire(d, S.capsule(p, AXE_A.point(0.70, 6.5, -2), AXE_A.point(0.70, 6.5, 2), 1.35), 0.3)
    return S.fond(d, S.boule(p, (0, 0, 0), R3), 0.5)


# ---- grande pince : l'herminette ---------------------------------------------------------------------------------
GRAND = 1.28                                              # agrandissement de la paume et de la lame droites
LB = 24.5
RB, RP = 3.3, 3.75                                       # rotules de l'épaule et du poignet
AXE_B = S.Axe([(0, 0, 0), (6.5, 0, -0.5), (14, 0, 0.6), (20, 0, 0.9), (LB, 0, 0)])
_hb = table([(0, 2.8), (0.07, 2.9), (0.12, 3.5), (0.16, 3.3), (0.42, 5.0), (0.56, 4.6), (0.63, 4.0), (0.80, 6.2), (0.92, 6.1), (1, 5.6)])
_eb = table([(0, 2.7), (0.07, 2.7), (0.12, 3.2), (0.16, 2.9), (0.42, 4.1), (0.56, 3.9), (0.63, 3.4), (0.80, 5.3), (0.92, 5.4), (1, 5.0)])


def bras_droit(p):
    """Bras de la grande pince : cuisse à trois faces, puis poignet noueux ouvert vers l'avant."""
    def rayon(a, phi):
        r = S.ovale(phi, _eb(a), _hb(a), 2.2)
        m = lisse(a, 0.18, 0.3) * lisse(a, 0.60, 0.5)
        return r + m * (0.7 * _bosse(phi, 75, 14) + 0.5 * _bosse(phi, -50, 16) + 0.5 * _bosse(phi, 200, 16))
    d = S.membre(p, AXE_B, rayon)
    d = S.fond(d, S.boule(p, (0, 0, 0), RB), 0.7)
    ep = [(0.30, 0.4, 4.5, 1.5, 0.95, (0.4, 0.1, 1)), (0.45, 0.6, 5.1, 2.2, 1.1, (0.5, 0.2, 1)), (0.79, 0.6, 5.7, 3.6, 1.5, (0.25, 0.1, 1)),
          (0.84, -4.8, 1.6, 3.2, 1.45, (0.30, -1, 0.25)), (0.74, -3.6, 4.0, 1.9, 1.1, (0.2, -0.7, 0.8))]
    d = S.fond(d, _epines(p, AXE_B, ep), 1.0)
    j = np.array([LB, 0, 0])
    creux = S.reunit([S.boule(p, j, RP + 0.3), S.capsule(p, j, j + [7, 2.0, 0], RP + 0.2, 4.6), S.capsule(p, j, j + [2.4, 7, 0], RP + 0.2, 4.4), _hors(p, j + [1.9, 0.4, 0], (0.76, 0.65, 0))], 0.6)
    return emboiture(d, creux, 0.30, 0.45)


AXE_P = S.Axe([(0, 0, 0), (7, 0, 0.6), (14, 0, 0.2), (20, 0, -2.4), (27, 0, -4.4), (32.5, 0, -3.9), (35.6, 0, -2.3), (37.2, 0, -0.5)])
_hp = table([(0, 2.8), (0.05, 3.0), (0.16, 6.6), (0.30, 8.9), (0.42, 8.7), (0.52, 6.6), (0.60, 4.3), (0.74, 3.0), (0.87, 2.15), (0.95, 1.25), (1, 0.42)])
_ep = table([(0, 2.6), (0.05, 2.8), (0.16, 4.6), (0.30, 5.7), (0.42, 5.5), (0.52, 4.9), (0.60, 4.1), (0.74, 3.3), (0.87, 2.35), (0.95, 1.35), (1, 0.45)])
CHARNIERE = np.array([17.6, 0.0, 5.4]) * GRAND            # du doigt mobile, dans le repère de la paume


def paume_droite(p):
    return GRAND * _paume(p / GRAND)


def _paume(p):
    """Paume renflée et doigt fixe : l'enclume, avec ses molaires. Le côté du dehors est bordé à clin, comme la coque."""
    ch = CHARNIERE / GRAND
    a, c, h, _, r = AXE_P.situe(p)
    phi = np.arctan2(h, c)
    m = lisse(a, 0.12, 0.25) * lisse(a, 0.55, 0.45)
    ray = S.ovale(phi, _ep(a), _hp(a), 2.25) + m * (0.55 * _bosse(phi, 90, 11) + 0.3 * _bosse(phi, 62, 9)) + lisse(a, 0.5, 0.62) * lisse(a, 1, 0.85) * 0.35 * _bosse(phi, -90, 18)
    # trois virures sur la joue du dehors (côté négatif), qui se recouvrent vers le bas
    w = (np.degrees(np.arctan2(h, -c)) + 62 + 7 * np.sin(5.2 * a + 0.6)) / 44
    f = w - np.floor(w)
    joue = lisse(w, 0.0, 0.12) * lisse(w, 3.02, 2.9) * lisse(a, 0.13, 0.21) * lisse(a, 0.56, 0.46)
    ray = ray + joue * 0.42 * (1 - f ** 0.8) * lisse(f, 0.0, 0.07)
    d = r - ray
    d = S.fond(d, S.capsule(p, ch + [-5, 0, -1.0], ch + [-0.6, 0, 0], 4.6, 4.3), 1.6)
    # mors : le dessus du doigt fixe est creusé, puis porte cinq molaires inégales
    d = S.retire(d, S.pave(p, (29.5, 0, 3.4), (11.0, 9, 5.0), 2.0), 0.9)
    for x, z, k in ((21.6, -1.6, 1.75), (24.6, -2.2, 1.45), (27.3, -2.55, 1.6), (29.8, -2.6, 1.15), (31.9, -2.5, 0.95)):
        d = S.fond(d, S.ellipsoide(p, (x, 0.2 * np.sin(x), z), (k, k * 1.15, k * 0.95)), 0.5)
    d = S.fond(d, _epines(p, AXE_P, [(0.17, 0, 6.9, 2.1, 1.2, (0.3, 0, 1)), (0.245, 0.2, 8.6, 2.6, 1.35, (0.4, 0.05, 1)), (0.325, -0.1, 9.2, 2.2, 1.2, (0.5, 0, 1))]), 1.1)
    creux = S.fond(S.capsule(p, ch + [0, 0, 0.3], ch + [8, 0, 1.0], 3.35, 5.2), S.capsule(p, ch, ch + [3, 0, 7], 3.2, 4.0), 0.6)
    d = emboiture(d, creux, 0.22, 0.4)
    return S.fond(d, S.boule(p, (0, 0, 0), RP / GRAND), 0.6)


AXE_H = S.Axe([(0, 0, 0), (4.2, 0, 2.7), (9.5, 0, 3.4), (14.4, 0, 1.4), (17.4, 0, -2.4), (18.6, 0, -7.0)], pas=0.1)
_hh = table([(0, 2.9), (0.10, 2.9), (0.26, 2.75), (0.45, 2.1), (0.65, 1.5), (0.85, 0.90), (0.96, 0.42), (1, 0.22)])
_eh = table([(0, 2.7), (0.10, 2.6), (0.26, 2.7), (0.45, 3.2), (0.65, 4.7), (0.85, 6.3), (0.96, 6.8), (1, 6.7)])


def lame_droite(p):
    return GRAND * _lame(p / GRAND)


def _lame(p):
    """Doigt mobile : une herminette. Le tranchant, large et usé, mord en travers comme l'outil du charpentier de marine."""
    a, c, h, bout, _ = AXE_H.situe(p)
    d = S.section(c, h, _eh(a), _hh(a), 2.2 + 2.2 * lisse(a, 0.45, 0.8))
    d = np.where(bout < 0, np.hypot(np.maximum(d, 0), bout) + np.minimum(d, 0), d)
    # une nervure sur le dos raidit la lame, deux gorges l'allègent
    phi = np.arctan2(h, c)
    d = d - 0.75 * _bosse(phi, 90, 16) * lisse(a, 0.12, 0.25) * lisse(a, 0.86, 0.55)
    # biseau affûté sur le dessous, comme l'outil : une arête nette, puis un plan qui file au tranchant
    d = np.maximum(d, (-h - 0.16 - 3.2 * np.maximum(1 - a, 0) * AXE_H.long / 25.4 * 1.9) * 0.85)
    # le bord est à peine courbe, et ébréché
    breche = 0.30 * lisse(cretes(np.column_stack([c, 0 * c, 0 * c]), 2.4, 3, GRAINE + 31), 0.3, 0.9)
    d = S.coupe(d, (a - 1) * AXE_H.long + np.maximum(bout, 0) + breche + 0.012 * c * c, 0.15)
    d = S.fond(d, S.boule(p, (0, 0, 0), 3.1), 0.8)
    return S.fond(d, _epines(p, AXE_H, [(0.20, 0, 3.2, 1.5, 0.9, (0.3, 0, 1)), (0.33, 0, 3.0, 1.2, 0.8, (0.4, 0, 1))]), 0.8)


# ---- petite pince : le fer à calfat -----------------------------------------------------------------------------------
LBG, LPG = 18.6, 25.0
AXE_BG = S.Axe([(0, 0, 0), (5, 0, -0.4), (11, 0, 0.4), (15.5, 0, 0.6), (LBG, 0, 0)])
_hbg = table([(0, 2.4), (0.07, 2.4), (0.12, 2.85), (0.16, 2.7), (0.42, 3.6), (0.56, 3.3), (0.63, 2.8), (0.80, 4.0), (0.92, 3.9), (1, 3.6)])
_ebg = table([(0, 2.3), (0.07, 2.2), (0.12, 2.6), (0.16, 2.4), (0.42, 3.0), (0.56, 2.8), (0.63, 2.4), (0.80, 3.5), (0.92, 3.5), (1, 3.3)])
RBG, RPG = 2.7, 2.3


def bras_gauche(p):
    def rayon(a, phi):
        m = lisse(a, 0.18, 0.3) * lisse(a, 0.60, 0.5)
        return S.ovale(phi, _ebg(a), _hbg(a), 2.2) + m * (0.45 * _bosse(phi, 105, 14) + 0.35 * _bosse(phi, -40, 16) + 0.35 * _bosse(phi, 230, 16))
    d = S.membre(p, AXE_BG, rayon)
    d = S.fond(d, S.boule(p, (0, 0, 0), RBG), 0.6)
    ep = [(0.42, -0.3, 3.6, 1.5, 0.8, (0.5, -0.1, 1)), (0.79, -0.4, 3.7, 2.2, 1.0, (0.3, -0.1, 1)), (0.84, 3.1, 0.9, 1.9, 0.95, (0.3, 1, 0.2))]
    d = S.fond(d, _epines(p, AXE_BG, ep), 0.7)
    j = np.array([LBG, 0, 0])
    creux = S.reunit([S.boule(p, j, RPG + 0.22), S.capsule(p, j, j + [5, -1.4, 0], RPG + 0.15, 3.0), S.capsule(p, j, j + [1.7, -5, 0], RPG + 0.15, 2.9), _hors(p, j + [1.3, -0.3, 0], (0.76, -0.65, 0))], 0.5)
    return emboiture(d, creux, 0.24)


AXE_PG = S.Axe([(0, 0, 0), (4, 0, 0.4), (9, 0, 0.2), (13, 0, -1.0), (19, 0, -1.9), (LPG, 0, -0.9)])
_hpg = table([(0, 2.0), (0.06, 2.2), (0.22, 4.0), (0.40, 4.2), (0.50, 3.3), (0.60, 2.0), (0.80, 1.3), (0.94, 0.95), (1, 0.55)])
_epg = table([(0, 1.9), (0.06, 2.1), (0.22, 2.9), (0.40, 2.9), (0.50, 2.5), (0.60, 1.9), (0.80, 1.5), (0.94, 1.55), (1, 1.35)])
CHARNIERE_G = np.array([11.6, 0.0, 2.7])


def paume_gauche(p):
    """Petite paume et doigt fixe plat au bout : elle pousse l'étoupe et décolle les coquilles."""
    def rayon(a, phi):
        m = lisse(a, 0.12, 0.25) * lisse(a, 0.5, 0.4)
        return S.ovale(phi, _epg(a), _hpg(a), 2.2) + m * 0.3 * _bosse(phi, 90, 14)
    d = S.membre(p, AXE_PG, rayon)
    d = S.fond(d, S.capsule(p, CHARNIERE_G + [-3, 0, -0.5], CHARNIERE_G + [-0.4, 0, 0], 2.7, 2.5), 0.9)
    d = S.retire(d, S.pave(p, (20.0, 0, 2.2), (6.8, 5, 2.6), 1.2), 0.5)
    for x in np.arange(14.5, 23, 1.35):
        d = S.fond(d, S.ellipsoide(p, (x, 0, -0.35 - 0.03 * (x - 14)), (0.55, 0.75, 0.55)), 0.25)
    d = S.fond(d, _epines(p, AXE_PG, [(0.2, 0, 3.9, 1.1, 0.7, (0.4, 0, 1)), (0.31, 0, 4.3, 1.2, 0.7, (0.5, 0, 1))]), 0.6)
    d = emboiture(d, S.fond(S.capsule(p, CHARNIERE_G + [0, 0, 0.2], CHARNIERE_G + [5, 0, 0.6], 1.95, 3.1), S.capsule(p, CHARNIERE_G, CHARNIERE_G + [2, 0, 4.5], 1.9, 2.4), 0.4), 0.18)
    return S.fond(d, S.boule(p, (0, 0, 0), RPG), 0.5)


AXE_HG = S.Axe([(0, 0, 0), (3, 0, 1.3), (7, 0, 1.2), (11, 0, -0.5), (13.6, 0, -2.9)])
_hhg = table([(0, 1.7), (0.15, 1.7), (0.35, 1.45), (0.7, 0.9), (0.92, 0.45), (1, 0.2)])
_ehg = table([(0, 1.6), (0.15, 1.5), (0.35, 1.35), (0.7, 0.95), (0.92, 0.5), (1, 0.22)])


def lame_gauche(p):
    def rayon(a, phi):
        return S.ovale(phi, _ehg(a), _hhg(a), 2.2) + 0.25 * _bosse(phi, 90, 18) * lisse(a, 0.12, 0.25) * lisse(a, 0.95, 0.7)
    d = S.membre(p, AXE_HG, rayon)
    d = S.fond(d, S.boule(p, (0, 0, 0), 1.8), 0.5)
    for x in np.arange(4.0, 10.5, 1.3):
        a = np.clip(x / 13.6, 0, 1)
        o = AXE_HG.point(np.array(a), np.array(0.0), np.array(-float(_hhg(a)) + 0.1))
        d = S.fond(d, S.ellipsoide(p, o, (0.5, 0.65, 0.5)), 0.25)
    return d


# ---- face, yeux, queue ----------------------------------------------------------------------------------------------
def tete(p):
    """Cadre buccal sous la proue (repère du corps, sans rotation) : front, joues, plancher des antennes."""
    d = S.ellipsoide(p, (22.0, 0, 27.0), (6.6, 10.5, 6.0))
    d = S.fond(d, S.ellipsoide(p, (25.6, 0, 29.6), (3.4, 7.2, 2.2)), 1.2)
    y = np.abs(p[:, 1])
    q = np.column_stack([p[:, 0], y, p[:, 2]])
    d = S.fond(d, S.capsule(q, (25.8, 6.6, 28.6), (28.6, 7.4, 29.4), 1.5, 1.1), 0.8)                # douilles des antennes
    d = S.fond(d, S.capsule(q, (25.6, 7.4, 26.0), (23.0, 8.8, 20.5), 1.5, 1.3), 1.0)                # montants des joues
    return S.retire(d, S.pave(q, (28.5, 0, 23.0), (3.0, 5.4, 5.6), 1.2), 0.8)


PALPE = S.Axe([(1.5, -0.4, -0.5), (2.5, -1.5, -1.3), (2.7, -1.75, -3.6), (2.3, -1.55, -5.8), (1.6, -1.35, -7.4)], (1, 0, 0), 0.35)


def mandibule(p):
    """Porte de la bouche, côté gauche, charnière en haut : deux plaques qui se recouvrent, une baguette dehors, un palpe qui pend."""
    x, y, z = p.T
    q = p - np.column_stack([0.012 * (z + 5) ** 2 - 0.035 * (y + 0.4) ** 2, 0 * x, 0 * x])               # portes bombées
    bas = S.pave(q, (0.0, -0.35, -6.9), (0.85, 1.95, 3.4), 0.7)
    bas = bas + 0.35 * np.exp(-((y - 0.35) / 0.35) ** 2) * lisse(q[:, 0], 0.2, 0.7)                       # gorge de la plaque basse
    haut = S.pave(q, (0.45, -0.25, -2.1), (0.85, 2.15, 2.3), 0.75)
    d = S.fond(bas, haut, 0.12)
    d = S.fond(d, S.capsule(p, (0.0, 2.05, -9.4), (0.35, 2.25, -1.0), 0.46, 0.60), 0.25)                   # exopodite
    d = S.fond(d, S.capsule(p, (-0.4, 0.4, 0.2), (0.1, 0.4, -1.0), 1.2, 1.2), 0.5)
    a, _, _, _, r = PALPE.situe(p)
    d = S.fond(d, r - (0.74 - 0.34 * a - 0.11 * np.cos(a * 3 * 2 * np.pi)), 0.12)
    dents = 0.22 * np.abs(np.sin(z * 2.4)) * lisse(-y, 1.5, 2.2) * lisse(z, -3.6, -4.6)
    return d + dents


def pedoncule(p):
    """Œil : X sort de l'écubier. Tige en deux bagues, globe allongé."""
    d = S.capsule(p, (-3.2, 0, 0), (3.6, 0, 0), 1.55, 1.95)
    d = S.fond(d, S.tore(p, (0.9, 0, 0), (1, 0, 0), 1.6, 0.45), 0.35)
    d = S.fond(d, S.tore(p, (2.5, 0, 0), (1, 0, 0), 1.75, 0.40), 0.30)
    return S.fond(d, S.ellipsoide(p, (5.2, 0, 0.35), (2.35, 2.5, 3.0)), 0.25)


AXE_Q = S.Axe([(4.0, 0, 3.0), (0.4, 0, 0.4), (-1.6, 0, -4.0), (-0.2, 0, -9.0), (4.6, 0, -12.6), (10.5, 0, -13.6), (16.0, 0, -13.0)], (-1, 0, 0.3))
_lq = table([(0, 8.4), (0.2, 9.4), (0.45, 7.9), (0.7, 5.9), (0.9, 3.8), (1, 2.6)])


def queue(p):
    """Queue repliée sous la poupe, à la place du gouvernail : six anneaux qui se recouvrent."""
    a, c, h, bout, _ = AXE_Q.situe(p)
    n = a * 6.0 + 0.10 * np.cos(c * 0.55)                                           # bord de chaque anneau légèrement cintré
    f = n - np.floor(n)
    w = f * lisse(f, 1.0, 0.90)
    x = h + 0.020 * c * c
    ep = 1.20 - 0.45 * a + 0.40 * w + 0.42 * np.exp(-(c / 0.8) ** 2) * lisse(f, 0.35, 0.85) * lisse(f, 1.0, 0.92) * (x > 0)
    q = np.column_stack([np.abs(c) - _lq(a) * (1 + 0.05 * w), np.abs(x) - ep]) + 0.6
    d = np.linalg.norm(np.maximum(q, 0), axis=1) + np.minimum(q.max(1), 0) - 0.6
    return S.coupe(d, np.maximum((a - 1) * AXE_Q.long, -a * AXE_Q.long) + np.abs(bout) + 0.16 * c * c * lisse(a, 0.75, 0.95), 0.5) * 0.85


ANTENNE = S.Axe([(0, 0, 0), (3.0, 0.6, 1.0), (7.5, 2.6, 3.6), (13.5, 6.4, 5.4), (19.5, 11.4, 4.6), (24.0, 16.4, 1.4)], pas=0.4)


def antenne(p):
    """Antenne : deux articles trapus, puis un fouet annelé."""
    a, _, _, _, r = ANTENNE.situe(p)
    base = 0.62 * lisse(a, 0.135, 0.12) + 0.16 * lisse(a, 0.072, 0.062) + 0.16
    fouet = 0.42 * (1 - a) ** 1.15 + 0.10
    return r - np.maximum(base, fouet) - 0.03 * np.abs(np.sin(np.pi * a * 40)) * lisse(a, 0.14, 0.2)
