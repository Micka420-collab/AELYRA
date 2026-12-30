"""Tôles du garde de cendre : épaulière en strates, cuirasse fendue, tassettes, jambières, cubitière."""
from __future__ import annotations

import math

import numpy as np

from .bruits import cretes, fbm, lisse
from .maillage import Contour, Surface, courbe, interpole, reechantillonne, unitaire
from .pieces import Plaque
from .reliefs import (Fissure, aligne, entailles, frise, ligne_brisee, rivets, strates, tole_battue)
from .squelette import Squelette
from .surfaces import calotte, tronc, virole

DEG = math.pi / 180


# ---- relief commun ------------------------------------------------------------------------------
def relief_fer(contour, graine, niveaux=((0.45, 0.07), (1.15, 0.08), (2.3, 0.06)), bande=None, bande_large=1.7,
               rivets_en=None, nb_entailles=16, force=1.0, arete=None, supplement=None, trouble=1.0, marche=0.05):
    """Fer battu, feuilleté sur les bords, avec bande de cuivre gravée et rivets en option.

    `bande` : distance au bord du milieu de la bande de cuivre. `arete(u, v)` : relief d'arête en cm.
    `supplement(u, v, d, s, p)` : relief et masques propres à la pièce.
    """
    centres = np.zeros((0, 2)) if rivets_en is None else np.asarray(rivets_en, float).reshape(-1, 2)

    def f(u, v, d, s, p):
        h, rang, bord = strates(d, p, niveaux, graine, trouble, marche)
        m = {"strate": rang, "bord_strate": bord}
        h = h + tole_battue(p, force, graine + 20)
        if arete is not None:
            a = arete(u, v)
            h = h + a
            m["arete"] = lisse(a, 0.02, 0.3)
        if bande is not None:
            w = d - bande
            zone = lisse(np.abs(w), bande_large / 2, bande_large / 2 - 0.06)
            g = frise(s, w, 2.4, bande_large * 0.86, graine)
            h = h * (1 - 0.8 * zone) + zone * (0.10 - 0.055 * g)
            m["cuivre"], m["gravure"] = zone, g * zone
            m["strate"] = m["strate"] * (1 - zone) + zone
            m["bord_strate"] = bord * (1 - zone)
        hr, mr, creux = rivets(u, v, centres, 0.40, 0.21, graine)
        h = h * (1 - 0.8 * mr) + hr
        m["rivet"], m["creux"] = mr, creux
        if nb_entailles:
            he, me = entailles(u, v, contour.boite, nb_entailles, graine + 40)
            h, m["entaille"] = h + he * (1 - mr), me * (1 - mr)
        if supplement is not None:
            hs, ms = supplement(u, v, d, s, p)
            h = h + hs
            m.update(ms)
        return h, m

    f.centres = centres
    return f


def bord_ronge(points, graine, amplitude=0.10, morsures=(), pas=0.18):
    """Contour lisse puis rongé par la rouille. `morsures` : (position 0..1, largeur cm, profondeur cm)."""
    c = courbe(points, pas)
    n = len(c)
    tg = unitaire(np.roll(c, -2, axis=0) - np.roll(c, 2, axis=0))
    nrm = np.column_stack([-tg[:, 1], tg[:, 0]])
    aire = 0.5 * np.sum(c[:, 0] * np.roll(c[:, 1], -1) - np.roll(c[:, 0], -1) * c[:, 1])
    if aire < 0:
        nrm = -nrm
    s = np.arange(n) * pas
    recul = amplitude * (0.5 + fbm(np.column_stack([c, np.full(n, graine * 0.37)]), 2.4, 3, graine))
    for pos, large, prof in morsures:
        e = np.abs((s - pos * n * pas + n * pas / 2) % (n * pas) - n * pas / 2)
        forme = np.clip(1 - (e / (large / 2)) ** 1.5, 0, 1)
        recul += prof * forme * (0.7 + 0.55 * cretes(np.column_stack([c, np.full(n, pos)]), 0.9, 3, graine + 3))
    return Contour(c + nrm * recul[:, None])


# ---- épaulière gauche -----------------------------------------------------------------------------
class Epauliere:
    R = 11.5
    AMPLEUR = 1.13          # agrandie après le premier essai : la silhouette doit se lire à 30 m
    VERS_LE_COU = 1.5

    def __init__(self, sq: Squelette):
        self.o = sq["upperarm_l"] + np.array([0.0, -0.3, 0.4])
        self.axe = unitaire([0.78, 0.0, -0.626])
        self.devant = np.array([0.626, 0.0, 0.78])

    def surface(self, table, creux=0.0):
        def r(phi, v):
            base = interpole(v, table)
            s2 = np.sin(phi) ** 2
            return base * (1 + 0.10 * s2) - creux * np.cos(phi) ** 8
        base_ = virole(r, self.o, self.o + self.axe, self.devant, self.R)
        o, k, d = self.o, self.AMPLEUR, -self.VERS_LE_COU * self.axe
        return Surface(lambda u, v: o + k * (base_.P(u, v) - o) + d)

    def lames(self) -> list[Plaque]:
        d = DEG * self.R
        r = []
        # écaille maîtresse : remonte vers le cou, dos plus long que l'avant
        t = [(-13.5, 14.2), (-11.5, 12.1), (-9.5, 10.9), (-7, 11.0), (-4, 11.8), (-1, 12.35), (2, 12.45), (4.4, 12.75), (6, 13.3)]
        c = bord_ronge([(-104 * d, -3.0), (-96 * d, 2.6), (-60 * d, 4.2), (0, 4.7), (55 * d, 4.4), (88 * d, 3.0), (97 * d, -1.5),
                        (86 * d, -5.2), (58 * d, -8.6), (24 * d, -11.6), (-14 * d, -12.3), (-52 * d, -10.2), (-86 * d, -7.0)],
                       11, 0.16, ((0.46, 4.2, 1.5), (0.70, 2.2, 0.6), (0.16, 1.8, 0.5)))
        ar = lambda u, v: 0.40 * np.exp(-((u + 0.8 + 0.08 * v) / 0.75) ** 2) * lisse(v, -11, -6)
        bas = [(k * d, 2.05 + 0.6 * math.cos(k * DEG)) for k in range(-84, 85, 14)]
        r.append(Plaque("epauliere_1", self.surface(t), c, "fer", relief_fer(
            c, 11, ((0.5, 0.12), (1.5, 0.13), (3.0, 0.12), (5.2, 0.10)), arete=ar, rivets_en=bas, nb_entailles=26, marche=0.08),
            epaisseur=0.42, arrondi=0.16, pas_bord=3.0, pas_int=3.8, levre=2.2))
        specs = [
            (2, [(0.5, 10.7), (3, 11.1), (6, 11.5), (8.6, 12.2)], 1.2, 7.9, 97, -101, 23),
            (3, [(5.0, 9.8), (8, 10.3), (10.5, 10.6), (12.8, 11.3)], 5.7, 12.0, 90, -95, 37),
            (4, [(9.0, 8.9), (12, 9.4), (14.5, 9.7), (17, 10.6)], 9.9, 16.4, 78, -84, 53),
        ]
        for k, t, v0, v1, fa, fb, g in specs:
            pts = [(fb * d, v0 + 1.4), (fb * d * 0.97, v1 - 1.6), (fb * d * 0.6, v1 - 0.1), (0, v1 + 0.45), (fa * d * 0.6, v1),
                   (fa * d * 0.97, v1 - 1.7), (fa * d, v0 + 1.4), (fa * d * 0.6, v0), (0, v0 - 0.3), (fb * d * 0.6, v0)]
            c = bord_ronge(pts, g, 0.14, ((0.30 + 0.07 * k, 2.4, 0.8),))
            riv = [(a * d, v1 - 1.55 + 0.45 * math.cos(a * DEG)) for a in range(-78, 79, 13 if k < 4 else 15) if fb + 8 < a < fa - 8]
            r.append(Plaque(f"epauliere_{k}", self.surface(t), c, "fer", relief_fer(
                c, g, ((0.45, 0.10), (1.2, 0.10), (2.4, 0.08)), rivets_en=riv, nb_entailles=9, marche=0.07),
                epaisseur=0.38, arrondi=0.15, pas_bord=3.2, pas_int=4.4, levre=1.4))
        return r


# ---- cuirasse ---------------------------------------------------------------------------------------
SECTIONS = np.array([
    # z, demi-largeur, avant, arrière, centre y, exposant
    (95.0, 19.6, 14.6, 13.8, -2.2, 2.35),
    (100.0, 18.0, 13.2, 12.6, -2.5, 2.35),
    (104.5, 16.7, 12.4, 11.4, -2.8, 2.35),
    (109.0, 16.4, 12.8, 11.0, -3.0, 2.3),
    (115.0, 16.9, 14.4, 11.8, -2.8, 2.25),
    (122.0, 17.9, 15.8, 13.0, -2.3, 2.2),
    (129.0, 18.9, 16.2, 14.3, -1.7, 2.25),
    (135.0, 19.6, 15.4, 15.2, -1.1, 2.25),
    (140.0, 19.2, 13.6, 15.0, -0.6, 2.25),
    (145.0, 17.6, 11.0, 13.7, 0.0, 2.2),
    (150.0, 14.6, 8.4, 11.6, 0.6, 2.1),
    (156.0, 10.0, 6.5, 8.0, 0.6, 2.0),
])
RT = 15.0


def sections_cuirasse(z, marge=0.0):
    a, bf, bb, yc, n = interpole(z, SECTIONS)
    return a + marge, bf + marge, bb + marge, yc, n


COEUR = np.array([22 * DEG * RT, 131.5])  # point le plus brûlant, à gauche du sternum


def fissure_plastron() -> Fissure:
    """Éclats rayonnants autour de la braise, et une longue fente qui descend vers la hanche droite."""
    c = COEUR
    tr = [
        (ligne_brisee(c, (-1.5, 121.0), 1.1, 0.42, 5), 0.56, 0.30),
        (ligne_brisee((-1.5, 121.0), (-7.8, 108.5), 1.2, 0.45, 6), 0.30, 0.03),
        (ligne_brisee((-1.5, 121.0), (3.2, 113.0), 1.0, 0.40, 7), 0.18, 0.02),
        (ligne_brisee(c, (15.2, 124.0), 1.0, 0.40, 8), 0.40, 0.04),
        (ligne_brisee(c, (12.5, 139.5), 1.0, 0.38, 9), 0.36, 0.04),
        (ligne_brisee(c, (-3.4, 137.8), 1.0, 0.42, 10), 0.36, 0.05),
        (ligne_brisee((-3.4, 137.8), (-8.0, 136.0), 0.9, 0.3, 11), 0.12, 0.01),
        (ligne_brisee((0.8, 126.0), (-6.2, 125.0), 0.9, 0.35, 12), 0.17, 0.02),
        (ligne_brisee((10.2, 127.8), (11.4, 119.5), 0.9, 0.35, 13), 0.15, 0.01),
    ]
    return Fissure(tr)


def trou_plastron():
    """Brèche déchiquetée au-dessus du cœur, en (u, v)."""
    rng = np.random.default_rng(77)
    n = 26
    a = np.arange(n) * 2 * np.pi / n
    r = np.where(np.arange(n) % 2 == 0, 1.0, 0.70) * (1 + 0.22 * rng.normal(size=n)).clip(0.66, 1.3)
    # plus haute que large, penchée le long de la fente
    x, y = 3.5 * r * np.cos(a), 4.9 * r * np.sin(a)
    t = -0.42
    p = np.column_stack([x * math.cos(t) - y * math.sin(t), x * math.sin(t) + y * math.cos(t)]) + COEUR
    return reechantillonne(p, 0.15)


def plastron() -> Plaque:
    d = DEG * RT
    haut = [(-41 * d, 146.2), (-27 * d, 146.4), (-14 * d, 143.4), (0, 142.2), (14 * d, 143.4), (27 * d, 146.4), (41 * d, 146.2)]
    droite = [(47 * d, 141.5), (56 * d, 135.0), (70 * d, 129.0), (84 * d, 126.6), (87 * d, 118.0), (86 * d, 108.0), (80 * d, 103.2)]
    bas = [(48 * d, 101.8), (22 * d, 99.8), (0, 98.0), (-22 * d, 99.8), (-48 * d, 101.8)]
    gauche = [(-a, b) for a, b in reversed(droite)]
    c0 = bord_ronge(haut + droite + bas + gauche, 71, 0.12, ((0.43, 3.0, 1.2), (0.60, 2.0, 0.6), (0.33, 1.6, 0.5)))
    contour = Contour(c0.boucles[0], [trou_plastron()])
    fente = fissure_plastron()

    def arete(u, v):
        k = 0.50 * np.exp(-(u / 0.8) ** 2) * lisse(v, 140.5, 134) * lisse(v, 98, 104)
        # deux côtes en arc sous la poitrine, comme des strates soulevées
        w = v - (117.5 + 0.020 * u ** 2 + 0.6 * np.cos(u * 0.35))
        c1 = 0.26 * np.exp(-(w / 0.34) ** 2) * lisse(np.abs(u), 0.6, 2.2) * lisse(np.abs(u), 21, 17)
        w = v - (112.3 + 0.017 * u ** 2)
        c2 = 0.22 * np.exp(-(w / 0.32) ** 2) * lisse(np.abs(u), 0.6, 2.2) * lisse(np.abs(u), 20, 16)
        return k + c1 + c2

    def supplement(u, v, dd, s, p):
        df, _, w = fente.distance(u, v)
        df = df + 0.05 * fbm(p, 0.5, 3, 91)
        dans = lisse(df, 0.03, -0.03)
        r = np.hypot(u - COEUR[0], (v - COEUR[1]) * 0.75)
        ouvert = lisse(r, 10.5, 3.4)
        # lèvres de la fente soulevées, tôle bombée vers l'extérieur autour de la brèche
        h = -0.34 * dans + 0.13 * np.exp(-(np.maximum(df, 0) / 0.35) ** 2) * (1 - dans)
        h = h + 0.42 * np.exp(-(r / 5.6) ** 2)
        return h, {"fissure": dans, "pres_fissure": np.exp(-(np.maximum(df, 0) / 0.9) ** 2), "chaleur": ouvert}

    riv = aligne(c0, 0.95, 5.2, exclure=lambda u, v: (v > 141) | (v < 101.5))
    rel = relief_fer(contour, 71, ((0.5, 0.09), (1.4, 0.08), (2.8, 0.07)), arete=arete, rivets_en=riv, nb_entailles=30,
                     supplement=supplement, marche=0.07)
    return Plaque("plastron", tronc(sections_cuirasse, RT), contour, "plastron", rel, epaisseur=0.42, arrondi=0.15,
                  pas_bord=3.0, pas_int=3.6, tol_bord=0.14, levre=1.2)


def dossiere() -> Plaque:
    """Dos de la cuirasse, trois lames soudées ; u est mesuré depuis l'arrière."""
    d = DEG * RT
    base = tronc(sections_cuirasse, RT)
    s = Surface(lambda u, v: base.P(u + math.pi * RT, v))
    pts = [(-38 * d, 148.0), (-20 * d, 149.6), (0, 150.2), (20 * d, 149.6), (38 * d, 148.0), (50 * d, 141.0), (60 * d, 134.0), (74 * d, 128.0),
           (86 * d, 126.4), (88 * d, 116.0), (84 * d, 105.0), (55 * d, 102.6), (20 * d, 101.8), (0, 101.4), (-20 * d, 101.8), (-55 * d, 102.6),
           (-84 * d, 105.0), (-88 * d, 116.0), (-86 * d, 126.4), (-74 * d, 128.0), (-60 * d, 134.0), (-50 * d, 141.0)]
    c = bord_ronge(pts, 131, 0.12, ((0.2, 2.4, 0.8), (0.63, 3.0, 1.0)))

    def arete(u, v):
        k = 0.40 * np.exp(-(u / 0.8) ** 2) * lisse(v, 148, 143)
        r = 0
        for z0, a in ((135.0, 0.030), (124.0, 0.024), (113.0, 0.018)):
            w = v - (z0 - a * u ** 2 + 0.25 * np.sin(u * 0.9))
            # marche nette : lame du dessus posée sur celle du dessous
            r = r + 0.22 * lisse(w, 0.0, 0.10) * np.exp(-np.maximum(w, 0) / 3.5)
        return k + r

    riv = [(x, z - a * x ** 2 + 1.0) for z, a in ((135.0, 0.030), (124.0, 0.024), (113.0, 0.018)) for x in (-17, -12, -7, 7, 12, 17)]
    return Plaque("dossiere", s, c, "fer", relief_fer(c, 131, arete=arete, rivets_en=riv, nb_entailles=20, marche=0.07),
                  epaisseur=0.42, arrondi=0.15, pas_bord=4.0, pas_int=5.0, tol_bord=0.18, levre=1.0)


# ---- tassettes de la hanche gauche -------------------------------------------------------------------
def tassettes(sq: Squelette) -> list[Plaque]:
    """Trois écailles qui se chevauchent sur la cuisse gauche ; la droite a perdu les siennes."""
    hanche, genou = sq["thigh_l"], sq["calf_l"]
    dehors = np.array([0.80, -0.60, 0.0])
    r = []
    rm = 11.5
    d = DEG * rm
    for k, (v0, v1, r0, r1, amp, g) in enumerate(((-9.4, 5.6, 11.7, 13.6, 62, 211), (3.2, 14.6, 12.4, 13.3, 57, 223), (12.2, 25.0, 11.9, 12.8, 50, 239))):
        def rayon(phi, v, v0=v0, v1=v1, r0=r0, r1=r1):
            t = np.clip((v - v0) / (v1 - v0), -0.2, 1.2)
            return r0 + (r1 - r0) * t + 0.9 * np.sin(np.pi * np.clip(t, 0, 1)) * 0.6
        s = virole(rayon, hanche, genou, dehors, rm)
        a = amp * d
        if k < 2:
            pts = [(-a, v0), (-a * 0.5, v0 - 0.3), (0, v0 - 0.4), (a * 0.5, v0 - 0.3), (a, v0), (a * 1.04, (v0 + v1) / 2), (a * 0.93, v1 - 2.0),
                   (a * 0.5, v1 - 0.3), (0, v1 + 0.6), (-a * 0.5, v1 - 0.3), (-a * 0.93, v1 - 2.0), (-a * 1.04, (v0 + v1) / 2)]
        else:
            pts = [(-a, v0), (0, v0 - 0.4), (a, v0), (a * 1.0, v0 + 4.5), (a * 0.72, v0 + 8.6), (a * 0.30, v1 - 0.9), (0, v1 + 0.5),
                   (-a * 0.30, v1 - 0.9), (-a * 0.72, v0 + 8.6), (-a * 1.0, v0 + 4.5)]
        c = bord_ronge(pts, g, 0.13, ((0.55 + 0.13 * k, 2.6, 0.9),))
        ar = lambda u, v: 0.32 * np.exp(-(u / 0.7) ** 2)
        riv = [(x * a, v0 + 1.5) for x in (-0.8, -0.4, 0.4, 0.8)]
        r.append(Plaque(f"tassette_{k + 1}", s, c, "fer", relief_fer(c, g, ((0.45, 0.10), (1.3, 0.09), (2.5, 0.08)), arete=ar, rivets_en=riv,
                                                                   nb_entailles=9, marche=0.07),
                        epaisseur=0.40, arrondi=0.15, pas_bord=3.4, pas_int=4.6, tol_bord=0.16, levre=1.4))
    return r


# ---- jambes et bras ------------------------------------------------------------------------------------
def genouillere(sq: Squelette, cote: str) -> Plaque:
    """Coque de genou à éperon, reprise de la forme du casque en plus petit."""
    g = sq[f"calf_{cote}"]
    sg = 1 if cote == "l" else -1
    haut = unitaire([0.10 * sg, -1.0, 0.16])

    def profil(phi):
        a = abs(math.remainder(phi, 2 * math.pi)) / DEG   # 0 = vers le haut
        r = float(interpole(a, [(0, 7.0), (90, 6.9), (180, 7.6)]))
        n = 2.3
        x = np.array([0, 0.15, 0.35, 0.55, 0.75, 0.92, 1.0])
        pts = [(r * k, 5.6 * (1 - k ** n)) for k in x]
        ev = float(interpole(a, [(0, 3.4), (60, 2.0), (90, 3.6), (120, 2.4), (180, 5.4)]))
        pts += [(r + 0.55 * ev, -0.62 * ev), (r + 0.9 * ev, -1.25 * ev)]
        return pts

    s = calotte(profil, g + np.array([0.2 * sg, -6.6, 0.8]), haut=haut, avant=(0, 0, 1), rho_max=20.0, nphi=96)
    pts = []
    for a, rho in ((0, 11.2), (24, 10.0), (50, 9.2), (74, 10.6), (90, 12.0), (106, 10.8), (130, 9.6), (156, 11.6), (180, 14.4)):
        pts.append((rho * math.sin(a * DEG), -rho * math.cos(a * DEG)))
    pts += [(-x, y) for x, y in reversed(pts[1:-1])]
    c = bord_ronge(pts, 311 + sg, 0.13, ((0.35 if sg > 0 else 0.62, 2.2, 0.8),))

    def arete(x, y):
        r = np.hypot(x, y)
        phi = np.arctan2(x, -y)
        k = 0.42 * np.exp(-(x / 0.6) ** 2)
        rayons = 0.20 * (1 - np.abs(np.cos(6 * phi)) ** 0.6) * lisse(r, 3.0, 8.0)
        gorge = -0.16 * np.exp(-((r - 7.6) / 0.35) ** 2)
        return k + rayons + gorge

    riv = [(9.4, -0.6), (-9.4, -0.6), (9.0, 2.4), (-9.0, 2.4)]
    return Plaque(f"genouillere_{cote}", s, c, "fer", relief_fer(c, 311 + sg, ((0.4, 0.09), (1.1, 0.08), (2.2, 0.06)), arete=arete, rivets_en=riv,
                                                               nb_entailles=10, marche=0.06),
                  epaisseur=0.40, arrondi=0.15, pas_bord=3.0, pas_int=3.4, tol_bord=0.17, levre=1.2)


def greve(sq: Squelette) -> Plaque:
    """Jambière gauche ; la jambe droite n'a plus que des cordages."""
    genou, cheville = sq["calf_l"], sq["foot_l"]
    rm = 7.2
    d = DEG * rm

    def rayon(phi, v):
        r = interpole(v, [(2, 8.1), (8, 8.3), (15, 8.1), (24, 6.9), (32, 5.9), (38, 6.1), (42, 7.0)])
        return r * (1 + 0.05 * np.cos(phi)) + 0.45 * np.cos(phi).clip(0) ** 6

    s = virole(rayon, genou, cheville, (0.12, -1, 0), rm)
    pts = [(-88 * d, 9.0), (-60 * d, 6.6), (-26 * d, 6.2), (0, 8.4), (26 * d, 6.2), (60 * d, 6.6), (88 * d, 9.0), (95 * d, 18.0), (90 * d, 29.0),
           (82 * d, 35.5), (46 * d, 37.6), (16 * d, 39.0), (0, 40.6), (-16 * d, 39.0), (-46 * d, 37.6), (-82 * d, 35.5), (-90 * d, 29.0), (-95 * d, 18.0)]
    c = bord_ronge(pts, 401, 0.12, ((0.44, 2.6, 0.9), (0.78, 2.2, 0.7)))

    def arete(u, v):
        k = 0.42 * np.exp(-(u / 0.55) ** 2)
        for z0 in (15.0, 25.5):
            w = v - (z0 + 0.05 * u ** 2)
            k = k + 0.20 * lisse(-w, 0.0, 0.08) * np.exp(-np.maximum(-w, 0) / 3.0)
        return k

    riv = [(x, 10.5) for x in (-9.2, 9.2)] + [(x, 32.0) for x in (-8.6, 8.6)]
    return Plaque("greve_l", s, c, "fer", relief_fer(c, 401, arete=arete, rivets_en=riv, nb_entailles=14, marche=0.06),
                  epaisseur=0.38, arrondi=0.14, pas_bord=3.6, pas_int=4.2, tol_bord=0.16, levre=1.2)


def brassard(sq: Squelette) -> Plaque:
    """Canon d'avant-bras gauche, ouvert dessous, avec bande gravée."""
    coude, main = sq["lowerarm_l"], sq["hand_l"]
    rm = 5.6
    d = DEG * rm
    dehors = unitaire(np.array([0.62, 0.45, 0.62]))

    def rayon(phi, v):
        r = interpole(v, [(2, 7.0), (7, 6.7), (14, 5.8), (20, 5.0), (24, 5.2), (27, 6.2)])
        return r + 0.25 * np.cos(phi).clip(0) ** 4

    s = virole(rayon, coude, main, dehors, rm)
    pts = [(-118 * d, 6.8), (-80 * d, 4.8), (-30 * d, 4.0), (0, 3.4), (30 * d, 4.0), (80 * d, 4.8), (118 * d, 6.8), (126 * d, 14), (118 * d, 21.0),
           (70 * d, 23.4), (24 * d, 24.6), (0, 25.6), (-24 * d, 24.6), (-70 * d, 23.4), (-118 * d, 21.0), (-126 * d, 14)]
    c = bord_ronge(pts, 503, 0.11, ((0.86, 2.0, 0.6),))
    ar = lambda u, v: 0.30 * np.exp(-(u / 0.5) ** 2)
    riv = [(x, y) for x in (-10.0, 10.0) for y in (9.0, 14.0, 19.0)]
    return Plaque("brassard_l", s, c, "fer", relief_fer(c, 503, bande=1.35, bande_large=1.7, arete=ar, rivets_en=riv, nb_entailles=12, marche=0.06),
                  epaisseur=0.34, arrondi=0.13, pas_bord=3.4, pas_int=3.8, tol_bord=0.15, levre=1.0)


def cubitiere(sq: Squelette) -> Plaque:
    """Petite coque sur la pointe du coude gauche."""
    c0 = sq["lowerarm_l"]
    a = unitaire(sq["upperarm_l"] - c0)
    b = unitaire(sq["hand_l"] - c0)
    dehors = unitaire(-(a + b))          # la pointe du coude, à l'opposé du pli
    axe = unitaire(b - a)

    def profil(phi):
        x = np.array([0, 0.2, 0.42, 0.65, 0.85, 1.0])
        pts = [(6.0 * k, 4.6 * (1 - k ** 2.2)) for k in x]
        return pts + [(7.4, -1.2), (8.6, -2.6)]

    s = calotte(profil, c0 + dehors * 3.2, haut=dehors, avant=-axe, rho_max=15.0, nphi=72)
    pts = [(9.4 * math.sin(k * DEG) * (1.12 if k in (90, 270) else 1), -8.4 * math.cos(k * DEG)) for k in range(0, 360, 30)]
    c = bord_ronge(pts, 601, 0.12)
    ar = lambda x, y: 0.34 * np.exp(-(x / 0.5) ** 2) - 0.12 * np.exp(-((np.hypot(x, y) - 6.2) / 0.3) ** 2)
    return Plaque("cubitiere_l", s, c, "fer", relief_fer(c, 601, ((0.4, 0.08), (1.1, 0.07)), arete=ar, nb_entailles=8, marche=0.06),
                  epaisseur=0.36, arrondi=0.14, pas_bord=3.2, pas_int=3.6, tol_bord=0.16, levre=1.0)


def ceinture() -> Plaque:
    """Large ceinture de cuir bouilli ; la couture est cachée sous la boucle."""
    base = tronc(lambda z: sections_cuirasse(z, 1.6), RT)
    s = Surface(lambda u, v: base.P(u, v))
    u1 = math.pi * RT - 0.02
    n = 60
    us = np.linspace(-u1, u1, n)
    # la ceinture plonge vers la hanche gauche, côté crochet
    mil = 101.6 - 0.9 * np.sin(us / RT) + 0.25 * np.cos(us / RT * 3)
    c = Contour(np.concatenate([np.column_stack([us, mil + 2.9]), np.column_stack([us[::-1], mil[::-1] - 2.9])]))

    def rel(u, v, d, s_, p):
        m = 101.6 - 0.9 * np.sin(u / RT) + 0.25 * np.cos(u / RT * 3)
        w = v - m
        couture = np.exp(-((np.abs(w) - 2.25) / 0.07) ** 2) * (np.mod(u, 0.62) < 0.40)
        filet = np.exp(-((np.abs(w) - 1.85) / 0.06) ** 2)
        x = np.mod(u, 4.4) - 2.2
        clou = np.hypot(x, w) / 0.62
        h = 0.10 * couture - 0.05 * filet + np.where(clou < 1, 0.24 * np.sqrt(np.maximum(1 - clou ** 2, 0)), 0)
        rides = cretes(p * [1, 1, 0.45], 1.1, 4, 701)
        h = h + 0.030 * rides + 0.05 * fbm(p, 6.0, 2, 702)
        return h, {"couture": couture, "clou": lisse(clou, 1.02, 0.95), "rides": rides, "creux": np.exp(-((clou - 1.12) / 0.15) ** 2)}

    return Plaque("ceinture", s, c, "cuir", rel, epaisseur=0.45, arrondi=0.18, pas_bord=4.2, pas_int=5.8, levre=0.6, jeu="armure")
