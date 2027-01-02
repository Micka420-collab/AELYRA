"""Les deux kiosques des voyageurs : le relais des courriers et le bureau des reviens-vite.

Au sol, 3,60 m sur 2,40 m ; 2,80 m sous poutre ; on sert du côté -Y. Tout ce qui déborde est au-dessus de 2,60 m. Ils se lisent
de loin par leur toit : l'un porte une volière de laiton où nichent les martinets messagers, l'autre est coiffé d'une vieille
barque retournée, dont la volute tient une lanterne.
"""
from __future__ import annotations

import math

import numpy as np

from ..commun import kit
from ..commun.forge import Forge, cercle, lineaire, rotation, unitaire
from .quais_barque import _coque
from .quais_outils import *  # noqa: F401,F403

LX, LY, POUTRE, SOL = 1.80, 1.20, 2.80, 0.14
LAQUE = "tuile"
COMPTOIR = 1.08
LETTRES = ("#F6EBD0", "#EAD8B4", "#D8B7A0", "#B9C7D6", "#F1DFC0")


def _bati(f: Forge, laque, creme, laine, bras=(2.02, 1.58, 3.05), plafond=3.08):
    """Ce que les deux kiosques ont en commun : la dalle, les poteaux, le cadre des poutres, le comptoir, le mur du fond.
    `plafond` : jusqu'où montent les poutres, de loin, quand plus rien d'autre ne ferme le jour entre elles et le toit."""
    d = f.detail
    f.matiere(MAT_OS, "#E4DAC8")
    f.boite((0, 0, SOL / 2), (2 * LX, 2 * LY, SOL), 0.03 if d == 0 else 0, sans=("-z",))
    f.volume((0, 0, SOL / 2), (2 * LX, 2 * LY, SOL))
    if d < 2:
        f.matiere("bois_clair", "#D9DCDF")
        n = 8 if d == 0 else 1
        lames(f, [(-LX + 0.12 + (2 * LX - 0.24) * k / n, -LX + 0.12 + (2 * LX - 0.24) * (k + 1) / n, -0.60, LY - 0.12) for k in range(n)], SOL + 0.012, fil="y", joint=0.014 if d == 0 else 0)
    # Les poteaux : des os qui s'ouvrent au-dessus de 2,60 m pour porter l'avancée du toit.
    for sx in (-1, 1):
        for sy in (-1, 1):
            o = Os([(sx * 1.66, sy * 1.06, SOL), (sx * 1.70, sy * 1.09, 1.0), (sx * 1.64, sy * 1.02, 2.34), (sx * (1.70 + bras[0]) / 2, sy * (1.05 + bras[1]) / 2, 2.84), (sx * bras[0], sy * bras[1], bras[2])], [0.105, 0.072, 0.066, 0.062, 0.045], 0.9, haut=(0, 1, 0), noeuds=((0.02, 0.2, 0.2),))
            if d < 3:
                o.poser(f, 0, 1 if d < 2 or bras[0] < 1.9 else 0.80, cotes=8, pas=0.36, bouts=False)          # de loin, les bras se perdent sous le toit
                if d < 2:
                    o.collier(f, 0.055, 0.11, 0.018, 8, simple=True)
                    o.collier(f, 0.74, 0.09, 0.018, 8, simple=True)
            else:
                f.matiere(MAT_OS, OS)
                f.boite((sx * 1.66, sy * 1.06, 1.45), (0.14, 0.14, 2.7), 0, sans=("-z", "+z"))
            f.volume((sx * 1.67, sy * 1.07, 1.4), (0.2, 0.2, 2.8))
    f.matiere("bois_sombre", BOIS)
    if d < 3:
        h = 0.16 if d < 2 else plafond - POUTRE
        for sy in (-1, 1):
            f.boite((0, sy * 1.06, POUTRE + h / 2), (3.62, 0.13, h), 0.012 if d == 0 else 0)
        for sx in (-1, 1):
            f.boite((sx * 1.66, 0, POUTRE + h / 2), (0.13, 1.99, h), 0, sans=("+y", "-y"))
    else:
        f.boite((0, 0, (POUTRE + plafond) / 2), (3.46, 2.25, plafond - POUTRE), 0, sans=("+z",))
    # Le mur du fond, et deux joues basses sur les côtés.
    f.boite((0, LY - 0.12, (SOL + 2.84) / 2), (3.24, 0.06, 2.84 - SOL), 0, fil="z", sans=("-z",))
    f.volume((0, LY - 0.12, 1.45), (3.24, 0.10, 2.6))
    for sx in (-1, 1):
        f.boite((sx * 1.68, 0.02, (SOL + 1.0) / 2 + 0.03), (0.06, 2.0, 1.0 - SOL), 0, fil="z", sans=("-z",))
        f.volume((sx * 1.68, 0.0, 0.58), (0.10, 2.1, 0.9))
        if d < 2:
            f.matiere(LAQUE, laque)
            f.boite((sx * 1.72, 0.02, 0.60), (0.03, 1.80, 0.66), 0.008 if d == 0 else 0)
            f.matiere("bois_sombre", BOIS)
            f.boite((sx * 1.68, 0.0, 1.042), (0.12, 2.06, 0.06), 0)
    # Le comptoir : le client y pose ses coudes, à 1,08 m.
    f.boite((0, -0.80, (SOL + COMPTOIR) / 2 - 0.03), (3.20, 0.10, COMPTOIR - SOL - 0.06), 0, fil="z", sans=("-z", "+z"))
    f.boite((0, -0.86, COMPTOIR - 0.03), (3.30, 0.66, 0.06), 0.014 if d == 0 else 0)
    f.volume((0, -0.86, COMPTOIR / 2 + 0.05), (3.30, 0.66, COMPTOIR - 0.10))
    if d < 2:
        for k in range(3):
            x = (k - 1) * 1.05
            f.matiere(LAQUE, laque if k != 1 else creme)
            f.boite((x, -0.862, 0.60), (0.96, 0.03, 0.72), 0.010 if d == 0 else 0, sans=("+y",))
        f.matiere(MAT_OS, OS)
        for x in (-1.575, -0.525, 0.525, 1.575):
            f.tube([(x, -0.87, SOL), (x, -0.93, 0.55), (x, -0.98, 0.86), (x, -1.08, COMPTOIR - 0.06)], [0.05, 0.036, 0.040, 0.034], 6, lisse=6, bouts=False)
        f.matiere("laiton", LAITON)
        f.boite((0, -1.193, COMPTOIR - 0.03), (3.28, 0.012, 0.035), 0)
        f.tube([(-1.5, -1.02, 0.30), (1.5, -1.02, 0.30)], 0.024, 6)                      # la barre où poser le pied
        for x in (-1.45, 0, 1.45):
            f.tube([(x, -1.02, 0.30), (x, -0.86, 0.36)], 0.016, 4, bouts=False)
    else:
        # De loin, le comptoir et le dos gardent leur couleur.
        for a, b, c in ((-1.55, -0.52, laque), (-0.52, 0.52, creme), (0.52, 1.55, laque)):
            f.matiere(LAQUE, c)
            f.polygone([(a, -0.87, 0.20), (b, -0.87, 0.20), (b, -0.87, 1.0), (a, -0.87, 1.0)])
            f.polygone([(b, LY - 0.07, 0.26), (a, LY - 0.07, 0.26), (a, LY - 0.07, 0.98), (b, LY - 0.07, 0.98)])
        f.matiere(LAQUE, laque)
        for sx in (-1, 1):
            f.polygone([(sx * 1.73, -sx * 0.95, 0.20), (sx * 1.73, sx * 0.95, 0.20), (sx * 1.73, sx * 0.95, 1.0), (sx * 1.73, -sx * 0.95, 1.0)])
    if d < 3:
        bandeau_toile(f, [(-1.60, -1.13, POUTRE + 0.02), (1.60, -1.13, POUTRE + 0.02)], 0.33, laine, plis=0.62)
    else:
        f.matiere("toile", melange("toile", *((1, "toile", c) for c in laine)))
        f.polygone([(-1.6, -1.13, POUTRE - 0.24), (1.6, -1.13, POUTRE - 0.24), (1.6, -1.13, POUTRE + 0.02), (-1.6, -1.13, POUTRE + 0.02)])
    for sx in (-1, 1):
        fanal(f, (sx * 1.42, -1.02, 2.06), 0.44, chaine=0.34)              # pendues à la poutre du comptoir
    f.prise("Service", (0, -1.75, 0))
    f.prise("Commis", (0, 0.05, SOL))


def _fronton(f: Forge, dessin, p, l=0.95, penche=0.16):
    """L'enseigne dressée sur le toit, au-dessus du comptoir, tenue par deux crosses d'os."""
    d = f.detail
    with f.repere(p, base=rotation("x", -penche)):
        if d == 3:
            return enseigne_de_loin(f, dessin, (0, 0, l / 2), (l + 0.10, 0.07, l + 0.10), l)
        f.matiere("bois_sombre", BOIS)
        f.boite((0, 0, l / 2), (l + 0.10, 0.07, l + 0.10), 0.018 if d == 0 else 0)
        f.matiere("enseignes")
        f.carton((0, -0.041, l / 2), l, l, kit.case(dessin))          # gardée jusqu'au niveau 2 : c'est elle que l'on cherche des yeux
        if d == 2:
            return
        f.matiere(MAT_OS, OS)
        for s in (-1, 1):
            f.tube([(s * (l * 0.5 + 0.24), 0.06, 0.03), (s * (l * 0.5 + 0.12), 0.02, 0.16), (s * (l * 0.5 + 0.08), 0.0, 0.62), (s * (l * 0.5 + 0.20), 0.0, 1.02), (s * (l * 0.5 + 0.02), 0.0, 1.20)], [0.06, 0.055, 0.045, 0.035, 0.018], 6, lisse=10 if d == 0 else 6)
        f.matiere("laiton", LAITON)
        f.tour([(0.05, 0), (0.09, 0.04), (0.04, 0.12), (0.07, 0.18), (0, 0.32)], 7, (0, 0, l + 0.05))


def _dos(f: Forge, laque, creme):
    """Le dos du kiosque, qui se voit autant que sa façade : trois travées entre des montants, des panneaux laqués, une lisse."""
    d = f.detail
    if d >= 2:
        return
    y = LY - 0.085
    for k in range(3):
        x = (k - 1) * 1.08
        f.matiere(LAQUE, laque if k != 1 else creme)
        f.boite((x, y + 0.012, 0.62), (0.98, 0.03, 0.72), 0.010 if d == 0 else 0, sans=("-y",))
    f.matiere("bois_sombre", "#FFFFFF")
    for x in (-1.60, -0.54, 0.54, 1.60):
        f.boite((x, y + 0.025, 1.47), (0.09, 0.06, 2.62), 0, sans=("-y", "+z", "-z"))
    for z in (0.20, 1.06, 2.70):
        f.boite((0, y + 0.030, z), (3.24, 0.07, 0.09), 0, sans=("-y",))
    if d == 0:
        for s, x in ((1, -1.07), (-1, 1.07)):
            f.tube([(x - s * 0.44, y + 0.03, 1.14), (x - s * 0.10, y + 0.03, 1.62), (x + s * 0.40, y + 0.03, 2.62)], [(0.035, 0.028)] * 3, section=kit.CARRE, haut=(0, 1, 0), lisse=6, bouts=False)


def _livre(f: Forge, p, tour=0.0):
    """Un registre ouvert : deux pages bombées, une plume."""
    with f.repere(p, tour):
        f.matiere("toile", "#F4EBD8")
        for s in (-1, 1):
            f.nappe(lambda u, v, s=s: (s * 0.21 * (u if s > 0 else 1 - u), -0.14 + 0.28 * v, 0.016 + 0.022 * np.sin(PI * np.clip(u if s > 0 else 1 - u, 0, 1)) ** 0.8), 4, 1)
        f.matiere("bois_sombre", "#C98F6A")
        f.boite((0, 0, 0.007), (0.45, 0.31, 0.014), 0, sans=("-z",))


def _cloche(f: Forge, p, r=0.075):
    f.matiere("laiton", LAITON)
    f.tour([(r * 1.15, 0), (r * 1.15, 0.012), (r * 0.98, 0.018), (r * 0.80, r * 0.80), (r * 0.25, r * 1.0), (r * 0.12, r * 1.05), (r * 0.18, r * 1.25), (0, r * 1.35)], 10, p, seuil=50)


# ------------------------------------------------------------------------------------------------ le relais des courriers
def martinet(f: Forge, p, tour=0.0, vol=0.0, teinte="#4A4E66"):
    """Un martinet messager, un étui de lettre au cou. `vol` : 0 = perché, ailes fermées ; 1 = ailes ouvertes."""
    d = f.detail
    if d >= 2:
        return
    with f.repere(p, tour, 1.35):
        f.matiere("toile", teinte)
        f.tour([(0, -0.15), (0.030, -0.10), (0.048, -0.01), (0.040, 0.07), (0.028, 0.10), (0.032, 0.125), (0, 0.165)], 7 if d == 0 else 5, (0, 0, 0.075), base=base_vers(rotation("y", -0.55 * (1 - vol)) @ np.array([1.0, 0, 0]), (0, 1, 0)), seuil=80)
        f.matiere("toile", "#33364A")
        for s in (-1, 1):
            if vol:
                q = [(0.06, s * 0.03, 0.09), (0.04, s * 0.20, 0.17), (-0.10, s * 0.44, 0.20), (-0.06, s * 0.18, 0.13), (-0.05, s * 0.03, 0.085)]
            else:
                q = [(0.05, s * 0.046, 0.115), (-0.06, s * 0.058, 0.07), (-0.23, s * 0.020, -0.045), (-0.07, s * 0.044, 0.02)]
            q = q if s > 0 else q[::-1]
            f.polygone(q)
            f.polygone([(-0.11, 0, 0.02 + 0.055 * vol), (-0.23, s * 0.055, -0.07 + 0.13 * vol), (-0.145, 0, -0.03 + 0.10 * vol)][:: s])
        f.matiere("toile", "#F4EBD8")
        f.tour([(0, -0.035), (0.014, -0.03), (0.014, 0.03), (0, 0.035)], 5, (0.075, 0, 0.075), base=base_vers((0, 1, 0)))


def _voliere(f: Forge, z):
    """La volière : un tambour percé de nichoirs, une cage de laiton en bulbe, des perchoirs, une étoile au sommet."""
    d = f.detail
    r = 0.66
    f.matiere("bois_sombre", BOIS)
    n = 10 if d == 0 else 8
    f.tour([(r * 1.10, -0.42), (r * 1.06, 0.16), (r * 1.20, 0.20), (r * 1.20, 0.26), (0, 0.27)] if d < 3 else [(r * 1.1, -0.35), (r * 1.1, 0.26), (0, 0.27)], n if d < 3 else 5, (0, 0, z), facettes=True)
    profil = [(r * 1.04, 0.26), (r * 1.14, 0.58), (r * 1.06, 0.98), (r * 0.72, 1.32), (r * 0.30, 1.52), (r * 0.10, 1.68)]
    m = (16, 8, 6, 4)[d]
    f.matiere("laiton", LAITON)
    for k in range(m):
        a = TAU * k / m
        f.tube([(q * math.cos(a), q * math.sin(a), z + h) for q, h in (profil if d == 0 else profil[::2] + [profil[-1]] if d == 1 else [profil[0], profil[2], profil[5]])], (0.013, 0.015, 0.024, 0.034)[d], 4 if d == 0 else 3, bouts=False)
    if d >= 2:
        f.tour([(0.07, 1.60), (0.09, 1.72), (0, 2.12)], 4, (0, 0, z), facettes=True)
        return
    for q, h in ((r * 1.13, 0.52), (r * 1.08, 0.94), (r * 0.55, 1.41)) if d == 0 else ((r * 1.1, 0.7),):
        a = np.arange(m + 1) / m * TAU
        f.tube(np.stack([q * np.cos(a), q * np.sin(a), 0 * a + z + h], 1), 0.013, 4, bouts=False)
    f.tour([(0.06, 1.62), (0.11, 1.68), (0.05, 1.76), (0.09, 1.86), (0.03, 1.98), (0, 2.12)], 8, (0, 0, z), seuil=60)
    if d == 0:
        for a in (PI / 8, 5 * PI / 8):
            c, s = math.cos(a) * r, math.sin(a) * r
            f.matiere("bois_clair", "#D9DCDF")
            f.tube([(-c * 1.12, -s * 1.12, z + 0.55 + 0.12 * a), (c * 1.12, s * 1.12, z + 0.55 + 0.12 * a)], 0.016, 5, bouts=False)          # d'un barreau à l'autre
        for k in range(5):                                # les nichoirs, un par pan qui se voit
            a = -PI / 2 + (k - 2) * TAU / 10
            b = base_vers((math.cos(a), math.sin(a), 0), (-math.sin(a), math.cos(a), 0))
            c = np.array([math.cos(a) * r * 1.035, math.sin(a) * r * 1.035, z - 0.08])
            f.matiere("bois_sombre", "#2A2626")
            f.prisme(cercle(0.085, 9), 0.0, 0.004, base=b, centre=c, sans=("bas", "cotes"))
            f.matiere("laiton", LAITON)
            f.prisme(cercle(0.115, 9), 0.0, 0.025, trous=[cercle(0.083, 9)], base=b, centre=c, sans=("bas",))
            f.tube([c - (0, 0, 0.13), c - (0, 0, 0.13) + b[:, 2] * 0.12], 0.010, 4)
    f.prise("Voliere", (0, 0, z + 0.7))


def _casiers(f: Forge):
    """Le mur de lettres : dix colonnes, six rangs, et du courrier dans deux cases sur trois."""
    d = f.detail
    x0, x1, z0, z1, y0, y1 = -1.52, 1.52, 1.02, 2.56, 0.78, 1.05
    if d >= 2:
        f.matiere("toile", "#846F5F")                          # l'ombre des cases compte autant que les lettres
        f.polygone([(x0, y0 + 0.1, z0), (x1, y0 + 0.1, z0), (x1, y0 + 0.1, z1), (x0, y0 + 0.1, z1)])
        return
    c, r = (10, 6) if d == 0 else (5, 3)
    f.matiere("bois_clair", "#E6DCD2")
    for k in range(c + 1):
        f.boite((x0 + (x1 - x0) * k / c, (y0 + y1) / 2, (z0 + z1) / 2), (0.022, y1 - y0, z1 - z0), 0, fil="z", sans=("+y", "+z", "-z"))
    for k in range(r + 1):
        f.boite(((x0 + x1) / 2, (y0 + y1) / 2 + 0.003, z0 + (z1 - z0) * k / r), (x1 - x0, y1 - y0 - 0.006, 0.022), 0, sans=("+y", "+x", "-x"))
    with tirage(f, 17):
        f.matiere("toile")
        w, h = (x1 - x0) / c, (z1 - z0) / r
        for i in range(c):
            for j in range(r):
                if f.alea.random() < 0.30:
                    continue
                f._teinte = lineaire(LETTRES[int(f.alea.integers(0, 5))])
                e, g, p = w * f.alea.uniform(0.25, 0.7), h * f.alea.uniform(0.45, 0.75), f.alea.uniform(0.02, 0.09)
                f.boite((x0 + w * (i + 0.5) + f.alea.uniform(-0.03, 0.03), y0 + p + 0.09, z0 + h * j + 0.013 + g / 2), (e, 0.18, g), 0, sans=("+y", "-z"))


def relais_courriers(d: int) -> Forge:
    f = Forge("SM_AEL_OST_Relais_Courriers", d, 111)
    _bati(f, "#3C5F86", "#F3E6C8", (INDIGO, CREME), plafond=3.08 if d < 3 else 3.10)
    _dos(f, "#3C5F86", "#F3E6C8")
    if d < 2:
        # Au dos, les boîtes des habitués : dix portillons de laiton, chacun son bouton.
        for i in range(5):
            for j in range(2):
                f.matiere("laiton", LAITON if (i + j) % 2 else BRONZE)
                c = (-0.40 + 0.20 * i, LY - 0.078, 1.62 + 0.30 * j)
                f.boite(c, (0.175, 0.03, 0.265), 0.006 if d == 0 else 0, sans=("-y",))
                if d == 0:
                    f.tour([(0.018, 0), (0.024, 0.014), (0, 0.022)], 6, (c[0] + 0.05, c[1] + 0.014, c[2]), base=base_vers((0, 1, 0), (1, 0, 0)))
    profil = kit.profil_toit("coque", 2.5, 0.95, 0.72)
    with f.repere((0, 0, POUTRE + 0.18)):
        petit_toit(f, 4.75, profil, 0.0, 0.26, (0.36, 0.34), EMAUX, epi=True)
    f.volume_convexe([(x, y, z) for x in (-2.35, 2.35) for y, z in ((-1.95, 2.95), (1.95, 2.95), (0, 3.9))])
    _voliere(f, 4.02)
    f.volume((0, 0, 4.9), (1.5, 1.5, 1.9))
    _casiers(f)
    _fronton(f, "courrier", (0, -1.615, 3.06))
    if d < 2:
        # Sur le comptoir : une balance à lettres, le registre, la cloche, un paquet ficelé, un sac prêt à partir.
        f.matiere("laiton", LAITON)
        p = np.array([-0.72, -0.86, COMPTOIR])
        f.tour([(0.10, 0), (0.09, 0.02), (0.025, 0.05), (0.018, 0.26), (0.03, 0.29), (0, 0.31)], 8, p)
        f.tube([p + (-0.20, 0, 0.24), p + (0, 0, 0.285), p + (0.20, 0, 0.30)], [(0.010, 0.014)] * 3, 4)
        for x, z in ((-0.20, 0.06), (0.20, 0.12)):
            f.tour([(0, 0), (0.075, 0.012), (0.085, 0.028), (0, 0.020)], 9, p + (x, 0, z), seuil=80)
            if d == 0:
                for a in (0.5, 2.6, 4.7):
                    f.tube([p + (x + 0.08 * math.cos(a), 0.08 * math.sin(a), z + 0.027), p + (x, 0, 0.245 if x < 0 else 0.30)], 0.004, 3, bouts=False)
        _livre(f, (0.06, -0.92, COMPTOIR), 6)
        _cloche(f, (0.52, -1.0, COMPTOIR))
        with tirage(f, 23):
            caisse(f, (0.86, -0.84, COMPTOIR), (0.34, 0.26, 0.20), 14, "#E8CFA4", cercle=False)
            f.matiere("toile", "#F6EBD0")
            for k in range(5):
                with f.repere((0.84, -0.84, COMPTOIR + 0.20 + 0.010 * k), 14 + float(f.alea.uniform(-14, 14))):
                    f.boite((0, 0, 0.005), (0.21, 0.14, 0.008), 0, sans=("-z",))
            sac(f, (1.33, -0.78, COMPTOIR), 0.20, 0.50, "#D9C6A0")
            for x, y, h, c in ((-1.28, 0.36, 0.72, "#D9C6A0"), (-0.82, 0.50, 0.60, "#C9B48C"), (1.24, 0.42, 0.78, "#D9C6A0")):
                sac(f, (x, y, SOL), 0.30, h, c)
        # La fente aux lettres, au milieu du comptoir, sous une vague de laiton.
        f.matiere("laiton", LAITON)
        f.prisme([(-0.20, -0.055), (0.20, -0.055), (0.20, 0.035), (0.10, 0.075), (0, 0.055), (-0.10, 0.075), (-0.20, 0.035)], 0, 0.022, 0.006 if d == 0 else 0, trous=[[(-0.14, -0.022), (0.14, -0.022), (0.14, 0.018), (-0.14, 0.018)]], base=kit.FACADE, centre=(0, -0.876, 0.74), sans=("bas",))
        if d == 0:
            kit.etoile(f, (0, -0.880, 0.46), 0.14)
        # Les martinets : deux sur le faîte, deux au bord du toit, deux dans la cage.
        for p, t, v in (((-1.10, 0.02, 4.06), 150, 0), ((1.32, 0.0, 4.08), 25, 0), ((0.70, -1.40, 3.26), -70, 0), ((0.28, 0.116, 4.60), -110, 0), ((-0.22, -0.091, 4.60), -60, 0), ((-1.18, -1.40, 3.29), -120, 0)) if d == 0 else (((-1.10, 0.02, 4.06), 150, 0), ((1.32, 0.0, 4.08), 25, 0)):
            martinet(f, p, t, v)
        cable(f, (0, -0.05, 2.55), (0, -0.05, 3.80), 0.010, cotes=3)                          # jusqu'à la volige
    lampion(f, (0, -0.05, 2.38), 0.17, 0.34, "#FFE0B0", 8, "Lumiere_Comptoir")
    return finir(f)


# ------------------------------------------------------------------------------------------------ le bureau des reviens-vite
def _carene(t, s, h=0.0):
    """La barque retournée du toit, bord -Y : t de la poupe à la proue, s du plat-bord (0) à la quille (1)."""
    t, s = np.broadcast_arrays(np.asarray(t, float), np.asarray(s, float))
    b = np.interp(t, (0, 0.08, 0.2, 0.36, 0.52, 0.68, 0.82, 0.93, 1.0), (0.06, 0.62, 1.22, 1.66, 1.80, 1.70, 1.28, 0.62, 0.06))
    k = np.interp(t, (0, 0.08, 0.2, 0.36, 0.52, 0.68, 0.82, 0.93, 1.0), (0.12, 0.62, 1.02, 1.24, 1.30, 1.26, 1.08, 0.70, 0.12))
    a = (1 - s) * PI / 2 * 1.06
    y, z = b * np.sin(a), k * np.cos(a)
    dy, dz = b * np.cos(a), -k * np.sin(a)
    n = np.maximum(np.hypot(dy, dz), 1e-6)
    y, z = y - dz / n * h, z + dy / n * h
    return -2.62 + 5.30 * t, -y, POUTRE + 0.20 + 0.10 - 0.16 * np.abs(2 * t - 1) ** 3 + z


def maquette(f: Forge, p, l=0.9, tour=0.0, teinte="#C98F6A", fils=0.0):
    """Une maquette de barque : une coque de deux nappes, une quille claire en volute, trois rangs de lanternes grosses comme des noix."""
    d = f.detail
    if d >= 2:
        return
    k = l / 13.6
    with f.repere(p, tour, k):
        for s in (1, -1):
            with f.repere((0, 0, 0), 0, (1, s, 1)):
                f.matiere("bois_sombre", teinte)
                f.nappe(lambda u, v: _coque(1 - u, v), 10, 4)
                f.matiere("toile", INDIGO)
                f.nappe(lambda u, v: _coque(1 - u, 0.86 + 0.14 * v, 0.10), 10, 1)
        f.matiere("bois_clair", "#D9DCDF")
        t = np.linspace(0.08, 0.92, 8)
        x, y, _ = _coque(t, 0.92)
        f.nappe(lambda u, v: (np.interp(u, np.linspace(0, 1, 8), x), (2 * v - 1) * np.interp(u, np.linspace(0, 1, 8), y), 0 * u + 0.55), 7, 1)
        f.matiere(MAT_OS, OS)
        a = np.linspace(-0.8, 6.6, 12)
        r = 1.35 * np.exp(-0.16 * (a + 0.8))
        q = [(-6.9, 0, 2.7), (-6.3, 0, 1.2), (-3.2, 0, -1.4), (0, 0, -1.95), (3.4, 0, -1.4), (5.9, 0, 1.0)] + [(5.2 + u * math.cos(v), 0, 3.5 + u * math.sin(v)) for u, v in zip(r, a)]
        f.tube(q, np.interp(np.arange(len(q)), (0, 3, 7, len(q) - 1), (0.16, 0.28, 0.28, 0.12)), 5)
        f.matiere("bois_sombre", BOIS)
        f.tube([(1.0, 0, 0.5), (0.6, 0, 9.2)], [0.18, 0.10], 4)
        for z, w, n in ((3.6, 2.3, 4), (5.6, 2.8, 5), (7.6, 1.7, 3)):
            f.matiere("bois_sombre", BOIS)
            f.tube([(0.6, -w, z + 0.3), (1.2, 0, z), (0.6, w, z + 0.3)], 0.09, 3, bouts=False)
            f.matiere("verre_chaud", "#FFD9A2")
            for i in range(n):
                f.tour([(0, -0.62), (0.58, 0), (0, 0.62)], 6 if d == 0 else 4, (1.0, (i - (n - 1) / 2) * 2 * w / n, z + 0.95), seuil=179)
    if fils:
        c, si = math.cos(math.radians(tour)), math.sin(math.radians(tour))
        f.matiere("bois_sombre", "#5E4A3C")
        for x in (-4.6, 4.8):
            q = np.array(p, float) + (x * k * c, x * k * si, 0.5 * k)
            f.tube([q, (q[0], q[1], fils)], 0.005, 3, bouts=False)


def bureau_reviens_vite(d: int) -> Forge:
    f = Forge("SM_AEL_OST_Bureau_Reviens_Vite", d, 112)
    _bati(f, "#8E4A3A", "#F3E6C8", ("#B8674C", CREME), (1.74, 1.18, 2.98), 2.975)
    _dos(f, "#8E4A3A", "#F3E6C8")
    if d < 2:
        # Au dos, deux pagaies croisées, la pelle en éventail : elles ont servi, elles sont usées du même côté.
        for s in (-1, 1):
            a = s * 0.42
            v, y = np.array([math.sin(a), 0, math.cos(a)]), LY - 0.038 + 0.022 * s
            c = np.array([0, y, 1.88])
            f.matiere("bois_clair", "#F1DFC0")
            f.tube([c - v * 0.72, c + v * 0.42], 0.022, 6)
            u = np.cross((0, 1.0, 0), v)
            q = [c + v * 0.40, *(c + v * (0.40 + 0.40 * math.cos(b)) + u * 0.40 * math.sin(b) * 0.55 for b in np.linspace(-0.95, 0.95, 6 if d == 0 else 3))]
            f.matiere("toile", ("#B8674C", INDIGO)[s > 0])
            f.polygone(q)
            f.polygone([k - (0, 0.004, 0) for k in q[::-1]])
    # Le toit : une barque qui a fini de voler, posée la quille en l'air.
    teintes = np.random.default_rng(9).uniform(0.72, 1.0, 9)
    m = 7
    for s in (1, -1):
        with f.repere((0, 0, 0), 0, (1, s, 1)):
            if d >= 2:
                f.matiere("bois_sombre", "#E8D4C4")
                f.nappe(lambda u, v: _carene(u, v, 0.03), 26, 12)
                f.matiere(LAQUE, INDIGO)
                f.nappe(lambda u, v: _carene(u, 0.15 * v, 0.07), 26, 1)
                f.matiere(MAT_OS, OS)
                for t in (0.22, 0.40, 0.62, 0.80) if d == 2 else ():                                      # ses membrures, à plat sur le bordé
                    f.nappe(lambda u, v, t=t: _carene(t + 0.0085 * (2 * u - 1), v, 0.08), 1, 12)
                x, y, z = _carene(np.linspace(0.0, 1.0, (8, 5)[d - 2]), 0.0)
                f.matiere("bois_sombre", BOIS)                                     # le plafond, par moitié
                f.polygone([*zip(x, y, z)][::-1])
                continue
            for k in range(m):
                f.matiere("toile" if k == 0 else "bois_sombre", INDIGO if k == 0 else lineaire("#FFF0E2") * teintes[k])
                f.nappe(lambda u, v: _carene(u, (k + v) / m, 0.045 * (1 - v)), 16, 1)
                f.nappe(lambda u, v: _carene(u, k / m, 0.045 * v - 0.004), 16, 1)
            # Le plat-bord, devenu l'égout : il ferme l'épaisseur entre le bordé et le vaigrage.
            x, y, z = _carene(np.linspace(0.012, 0.988, 15 if d == 0 else 8), 0.0)
            f.matiere("bois_sombre", BOIS)
            f.tube(np.stack([x, y, z - 0.01], 1), [(0.075, 0.035)] * len(x), section=kit.CHANFREIN if d == 0 else kit.CARRE, seuil=30)
            f.matiere("bois_clair", "#C9B8A8")
            f.nappe(lambda u, v: _carene(1 - u, v, -0.05), 12, 4)
            f.matiere(MAT_OS, OS)
            for t in (0.22, 0.40, 0.62, 0.80):
                x, y, z = _carene(t, np.linspace(0.0, 0.97, 6), 0.05)
                f.tube(np.stack([x, y, z], 1), np.linspace(0.030, 0.048, 6), 5, haut=(1, 0, 0), bouts=False)
    x, _, z = _carene(np.linspace(0.02, 0.97, 9), 1.0)
    a = np.linspace(math.radians(52), math.radians(52 - 520), 26)
    c, r = np.array([2.80, 3.03]), 0.42 * np.exp(-0.150 * (a[0] - a))              # tout reste au-dessus de 2,60 m
    vol = np.stack([c[0] + r * np.cos(a), 0 * a, c[1] + r * np.sin(a)], 1)
    q = np.concatenate([[(-2.96, 0, 2.82), (-2.74, 0, 3.02)], np.stack([x, 0 * x, z + 0.05], 1), vol])
    n = len(q)
    o = Os(q, np.interp(np.arange(n), (0, 2, 6, 11, n - 1), (0.03, 0.075, 0.10, 0.10, 0.030)), 0.75, haut=(-0.5, 0, 1), crete=0.14)
    o.poser(f, 0, (1, 1, 0.92, 0.86)[d], 8 if d < 2 else 6, (0.20, 0.20, 0.10, 0.09)[d], bouts=d < 2)          # de loin, la volute perd son dernier tour
    lampion(f, (c[0], 0, c[1]), 0.13, 0.26, "#FFE0B0", 8, "Lumiere_Volute", bague=False)
    f.volume_convexe([(x, y, z) for x, y, z in ((-2.6, 0, 3.0), (2.7, 0, 3.0), (-1.4, -1.6, 2.98), (-1.4, 1.6, 2.98), (1.4, -1.75, 2.98), (1.4, 1.75, 2.98), (-1.2, 0, 4.3), (1.2, 0, 4.3))])
    # Sur la quille, une petite voile de lanternes : on la voit du bout de la rue.
    zq = float(_carene(0.5, 1.0)[2])
    f.matiere("bois_sombre", BOIS)
    f.tube([(0.03, 0, zq), (0.0, 0, zq + 1.0), (-0.06, 0, zq + 2.0)] if d < 3 else [(0.03, 0, zq), (-0.06, 0, zq + 2.0)], [0.05, 0.04, 0.022] if d < 3 else [0.05, 0.022], (6, 4, 4, 3)[d], bouts=d < 3)
    for k, (h, w, nb) in enumerate(((0.42, 0.62, 3), (0.94, 0.72, 4), (1.46, 0.42, 2))):
        if d < 2:
            f.matiere("bois_sombre", BOIS)
            f.tube([(-w, 0.10, zq + h + 0.10), (-w * 0.5, 0.0, zq + h + 0.02), (0, -0.04, zq + h), (w * 0.5, 0.0, zq + h + 0.02), (w, 0.10, zq + h + 0.10)], [0.012, 0.02, 0.024, 0.02, 0.012], 5)
        for i in range(nb):
            u = (i - (nb - 1) / 2) * 2 / nb
            lampion(f, (u * w * 0.95, -0.03 + 0.10 * u * u, zq + h + 0.175 + float(np.interp(abs(u) * 0.95, (0, 0.5, 1), (0, 0.02, 0.10)))), 0.125, 0.26, PAPIER[k], 8, bague=d == 0)          # posé sur sa vergue
    f.prise("Lumiere_Voile", (0, -0.1, zq + 1.1))
    _fronton(f, "reviens_vite", (0, -1.80, 2.98), 0.92, 0.10)
    # Le mur du fond : la ronde des quatre villes, les horaires, une étagère de cartes roulées.
    if d < 2:
        y = LY - 0.165
        f.matiere("enseignes")
        u0, v0, u1, v1 = kit.case("cadran_ronde")
        e = np.array(cercle(1.0, 22 if d == 0 else 10))
        f.polygone([(-0.80 + 0.50 * px, y - 0.03, 1.86 + 0.50 * pz) for px, pz in e], [((u0 + u1) / 2 + (u1 - u0) * 0.485 * px, (v0 + v1) / 2 + (v1 - v0) * 0.485 * pz) for px, pz in e])
        f.carton((0.42, y - 0.03, 1.90), 0.90, 0.90, kit.case("horaires"))
        f.matiere("laiton", LAITON)
        f.prisme(cercle(0.56, 22 if d == 0 else 10), 0, 0.05, 0.010 if d == 0 else 0, trous=[cercle(0.50, 22 if d == 0 else 10)], base=kit.FACADE, centre=(-0.80, y + 0.018, 1.86), sans=("bas",))
        f.matiere("bois_sombre", BOIS)
        for sx, sz, l, h in ((0, 0.485, 1.06, 0.07), (0, -0.485, 1.06, 0.07), (0.485, 0, 0.07, 0.92), (-0.485, 0, 0.07, 0.92)):
            f.boite((0.42 + sx, y - 0.02, 1.90 + sz), (l, 0.06, h), 0)
        for z in (1.12, 2.50):
            f.boite((0, LY - 0.27, z), (3.1, 0.26, 0.035), 0)
        with tirage(f, 31):
            for k in range(11 if d == 0 else 4):
                h = 1.34 + float(f.alea.uniform(-0.035, 0.035))
                f.matiere("toile", LETTRES[k % 5])
                xx, yy = (1.10 + 0.066 * k, LY - 0.20) if k < 7 else (1.16 + 0.08 * (k - 7), LY - 0.31)          # deux rangs : sept cartes au mur, quatre devant
                f.tube([(xx, yy, 1.14), (xx + float(f.alea.uniform(-0.006, 0.006)), yy + 0.02, h + 0.35 + 0.08 * (k % 3))], 0.028, 6)
        maquette(f, (-1.0, LY - 0.30, 2.60), 0.62, 8, "#B98A72")
        maquette(f, (0.95, LY - 0.30, 2.60), 0.55, 184, "#C98F6A")
        maquette(f, (0.45, -0.42, 2.26), 0.98, 14, "#D8A184", fils=4.28)          # deux fils, jusqu'aux bordés du toit
        # Sur le comptoir : le guichet, le registre, la cloche, un sablier - quatre minutes de vol -, des billets.
        f.matiere("laiton", LAITON)
        f.tube([(-1.38, -0.92, COMPTOIR), (-1.38, -0.92, 1.48), (-1.24, -0.92, 1.72), (-1.02, -0.92, 1.80), (-0.80, -0.92, 1.72), (-0.66, -0.92, 1.48), (-0.66, -0.92, COMPTOIR)], [(0.028, 0.02)] * 7, 6, haut=(0, 1, 0), bouts=False)
        for k in range(1, 7 if d == 0 else 3):
            xx = -1.38 + 0.72 * k / (7 if d == 0 else 3)
            f.tube([(xx, -0.92, 1.30), (xx, -0.92, 1.80 - 0.34 * abs(2 * k / (7 if d == 0 else 3) - 1) ** 2.4)], 0.009, 4, bouts=False)
        f.tube([(-1.38, -0.92, 1.30), (-0.66, -0.92, 1.30)], 0.013, 4, bouts=False)
        _livre(f, (-0.22, -0.92, COMPTOIR), -5)
        _cloche(f, (0.24, -1.02, COMPTOIR))
        p = np.array([0.62, -0.92, COMPTOIR])
        f.matiere("verre_chaud", "#FFE7BE")
        f.tour([(0.052, 0.02), (0.060, 0.07), (0.014, 0.13), (0.060, 0.19), (0.052, 0.24)], 8, p, seuil=80)
        f.matiere("laiton", LAITON)
        for z in (0.0, 0.24):
            f.tour([(0.080, 0), (0.080, 0.02), (0, 0.02)], 8, p + (0, 0, z))
        for a_ in (0.6, 2.7, 4.8):
            f.tube([p + (0.068 * math.cos(a_), 0.068 * math.sin(a_), 0.01), p + (0.068 * math.cos(a_), 0.068 * math.sin(a_), 0.25)], 0.006, 3, bouts=False)
        with tirage(f, 37):
            f.matiere("toile", "#F6EBD0")
            for k in range(6 if d == 0 else 2):
                with f.repere((1.02 + 0.02 * k, -0.95 + 0.012 * k, COMPTOIR + 0.007 * k), float(f.alea.uniform(-24, 24))):
                    f.boite((0, 0, 0.003), (0.19, 0.09, 0.006), 0, sans=("-z",))
        kit.etoile(f, (0, -0.880, 0.60), 0.22) if d == 0 else None
        # Une glène de corde et une bouée de liège, chacune au bout de sa ficelle, sous la poutre du côté.
        for sx, r in ((1, 0.17), (-1, 0.15)):
            f.matiere("toile", "#C9A974")
            f.tube([(sx * 1.762, -0.55, 1.50 + r * 1.35), (sx * 1.70, -0.55, 2.84)], 0.009, 3, bouts=False)
            for k in range(3 if d == 0 else 1):
                e = np.arange(13) / 12 * TAU
                f.tube(np.stack([sx * 1.755 + 0 * e + sx * 0.014 * k, -0.55 + (r - 0.008 * k) * np.cos(e), 1.52 + (r * 1.35 - 0.01 * k) * np.sin(e)], 1), 0.018, 4, bouts=False)
    else:
        f.matiere("toile", "#66585C")                          # les cartes, les horaires et leurs cadres de bois, fondus
        f.polygone([(-1.5, LY - 0.2, 1.12), (1.5, LY - 0.2, 1.12), (1.5, LY - 0.2, 2.55), (-1.5, LY - 0.2, 2.55)])
    return finir(f)


PAPIER = ("#FFB46A", "#FFD193", "#FFEFD2")
