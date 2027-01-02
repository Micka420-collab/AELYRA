"""Ce qui garnit les étals et les tables sans se manger ni se ramasser : vaisselle, étoffes, chandelles."""
from __future__ import annotations

import math

import numpy as np

from ..catalogue import Produit, c_boite, c_cylindre, objet
from ..formes import joint
from ..pieces import courbe, galbe, rect, unit


def bol(A, R, h, zone, ep=0.006, dedans=True):
    """Bol tourné à la main : pied, panse, lèvre un peu irrégulière."""
    p = [(0.0, 0.006), (0.42 * R, 0.0), (0.44 * R, 0.10 * h)] + galbe([(0.40 * R, 0.13 * h), (0.80 * R, 0.42 * h), (R, h)], 0.35 * R)
    q = galbe([(R - ep, h), (0.80 * R - ep, 0.42 * h + ep), (0.30 * R, 0.16 * h + ep), (0.0, 0.14 * h + ep)], 0.35 * R)
    q = q if dedans else [(R - ep, h), (0.86 * R - ep, 0.62 * h)]      # dans une pile, on ne voit que la lèvre des bols du dessous
    return A.tour(p + q, zone, 18, v=(0.98, 0.0), angle=50)


@objet("vaisselle", "Vaisselle du port", "garniture", "Garnir étals, tables et rebords de fenêtre.",
       ("émail vert ou bleu qui s'arrête avant le pied", "un bol du dessous est toujours recollé à la sève", "les tasses se comptent par treize"),
       ("piles et vases séparés, gardés", "vaisselier complet, gardé pour les maisons"), ("bols", "vases", "service"), 4800, 0.0)
def vaisselle(A, v):
    r = []
    if v == "bols":
        for (x, y, R, n, z) in ((-0.15, 0.02, 0.085, 5, "Terre:vernis_vert"), (0.05, -0.03, 0.070, 4, "Terre:vernis_bleu"), (0.20, 0.05, 0.060, 3, "Terre:terre_cuite")):
            for k in range(n):
                r.append(bol(A, R * A.u(0.96, 1.04), 0.52 * R + 0.012, z, dedans=k == n - 1).rz(A.u(0, 360)).deplace(x + A.r.normal(0, 0.0025), y + A.r.normal(0, 0.0025), 0.021 * k))
        r.append(bol(A, 0.055, 0.045, "Terre:vernis_vert").rx(158).deplace(0.10, -0.15, 0.047))
        r.append(A.seve([(-0.215, -0.030, 0.020), (-0.205, -0.050, 0.030), (-0.190, -0.058, 0.024), (-0.178, -0.066, 0.034)], 0.0042, normale=(-0.7, -0.7, 0)))
        return Produit(joint(r), [c_boite(0.02, 0, 0, 0.46, 0.30, 0.13)])
    if v == "vases":
        for (x, y, R, H, z) in ((-0.13, 0.03, 0.080, 0.30, "Terre:vernis_vert"), (0.06, 0.06, 0.066, 0.22, "Terre:vernis_bleu"), (0.17, -0.04, 0.055, 0.15, "Terre:terre_cuite"), (-0.02, -0.08, 0.046, 0.12, "Terre:vernis_vert")):
            p = [(0.0, 0.0), (0.52 * R, 0.0), (0.56 * R, 0.02 * H)] + galbe([(0.60 * R, 0.05 * H), (R, 0.45 * H), (0.74 * R, 0.74 * H), (0.36 * R, 0.86 * H), (0.38 * R, 0.95 * H), (0.52 * R, H)], 0.05) + [(0.44 * R, 0.985 * H), (0.30 * R, 0.90 * H), (0.30 * R, 0.80 * H)]
            r.append(A.tour(p, z, 20, v=(1.0, 0.0), angle=50).rz(A.u(0, 360)).deplace(x, y))
        r.append(A.tours(0.222, 0.029, 0.0045, 3, zone="Etoffe:filin1", cotes=4, segments=10, bout=0.05).deplace(-0.13, 0.03, 0.035))
        return Produit(joint(r), [c_cylindre(-0.13, 0.03, 0, 0.08, 0.30), c_boite(0.09, 0.0, 0, 0.24, 0.24, 0.20)])
    r.append(A.ecaille(0.185, "Terre:ecaille3", bombe=-0.07, ep=0.045, segments=22, lobes=6).deplace(z=0.018))
    r.append(joint([bol(A, 0.062, 0.050, "Terre:vernis_vert").deplace(-0.055, 0.05, 0.022), bol(A, 0.060, 0.048, "Terre:vernis_vert").rz(90).deplace(0.080, -0.045, 0.022)]))
    p = [(0.0, 0.0), (0.040, 0.0)] + galbe([(0.044, 0.006), (0.078, 0.050), (0.060, 0.096), (0.030, 0.112)], 0.02) + [(0.034, 0.118), (0.0, 0.130)]
    r.append(A.tour(p, "Terre:vernis_bleu", 18, v=(1.0, 0.0), angle=50).deplace(0.055, 0.065, 0.022))
    r.append(A.tour([(0.0, 0.0), (0.010, 0.002), (0.011, 0.012), (0.0, 0.018)], "Metal:jonc_c1", 8, v=(0.1, 0.8)).deplace(0.055, 0.065, 0.150))
    r.append(A.tube([(0.122, 0.065, 0.075), (0.150, 0.065, 0.100), (0.172, 0.065, 0.128)], np.array([0.013, 0.010, 0.007]), "Terre:vernis_bleu", 7, u0=0.1))
    r.append(A.tube([(0.030, 0.065, 0.128), (0.020, 0.065, 0.190), (0.055, 0.065, 0.215), (0.090, 0.065, 0.190), (0.080, 0.065, 0.128)], 0.0042, "Metal:jonc_c1", 6))
    return Produit(joint(r), [c_cylindre(0, 0, 0, 0.18, 0.06), c_cylindre(0.055, 0.065, 0.05, 0.08, 0.12)])


@objet("etoffes", "Étoffes à vendre", "garniture", "Couleur franche sur les étals ; les rouleaux annoncent le marchand de loin.",
       ("indigo, garance et écru : les trois teintures du port", "roulées sur une côte de poisson-lanterne", "un bout pend toujours, pour qu'on touche"),
       ("rouleaux et piles pliées, gardés", "mannequins habillés, laissés au lot des équipements"), ("rouleaux", "pliees", "coupon"), 20000, 0.0)
def etoffes(A, v):
    r = []
    T = {"i": "Etoffe:indigo1", "g": "Etoffe:garance1", "e": "Etoffe:ivoire1"}
    if v == "pliees":
        hauts = []
        for x, y, pile, a in ((-0.175, 0.0, "ieigei", 4), (0.175, 0.02, "gieg", -7)):
            z = 0.0
            for k, t in enumerate(pile):
                haut_ = k == len(pile) - 1
                m = A.pliee(0.29 * A.u(0.95, 1.04), 0.215 * A.u(0.95, 1.05), 4 if A.u() < 0.6 else 3, A.u(0.0030, 0.0040), T[t], 0.007 if haut_ else 0.003, galon="Etoffe:broderie1" if t != "e" and k % 2 == 0 else None, couture=haut_)
                h = float(np.percentile(m.v[:, 2], 97))
                r.append(m.rz(a + A.u(-3.5, 3.5)).deplace(x + A.u(-0.006, 0.006), y + A.u(-0.006, 0.006), z))
                z += 0.93 * h
            hauts.append(z)
        x, h = -0.175, hauts[0]                                                       # la plus haute pile est ficelée, prête à partir
        r.append(A.corde([(x, -0.119, 0.004), (x, -0.124, 0.5 * h), (x, -0.108, h + 0.003), (x + 0.004, 0.0, h + 0.004), (x, 0.108, h + 0.003), (x, 0.124, 0.5 * h), (x, 0.119, 0.004)], 0.0026, "Etoffe:filin1", 5, bouts=False, pas=0.015))
        r.append(A.noeud((x + 0.003, -0.012, h + 0.005), (0, 1, 0), 0.0028, 0.0025, 2, "Etoffe:filin1", 0.050, 5))
        return Produit(joint(r), [c_boite(-0.175, 0, 0, 0.31, 0.24, hauts[0]), c_boite(0.175, 0.02, 0, 0.31, 0.24, hauts[1])])
    if v == "coupon":                                                               # une seule pièce, défaite pour montrer la broderie
        r.append(A.pliee(0.34, 0.23, 5, 0.0036, T["i"], 0.008, galon="Etoffe:broderie1").rz(-6))
        r.append(A.pliee(0.33, 0.22, 3, 0.0034, T["e"], 0.006, galon="Etoffe:broderie1").rz(9).deplace(0.02, 0.01, 0.031))
        return Produit(joint(r), [c_boite(0, 0, 0, 0.36, 0.25, 0.06)])
    R0, L0 = 0.050, 0.60
    for (x, etage), t in zip(((-0.112, 0), (0.0, 0), (0.112, 0), (-0.056, 1), (0.058, 1), (0.0, 2)), "igegie"):
        R = R0 * A.u(0.93, 1.03)
        m = A.rouleau(L0 * A.u(0.94, 1.05), R, 4.3, 0.0042, T[t], galon="Etoffe:broderie1" if t != "e" and etage else None)
        r.append(m.rx(A.u(0, 360), (0, 0, R + 0.0025)).rz(90 + A.u(-1.5, 1.5)).deplace(x, A.u(-0.02, 0.02), etage * R0 * 1.80))
    # le bout qui pend devant : on le touche en passant
    n = 26
    t = np.linspace(0, 1, n)
    q = [(0.0, -0.285, 0.232), (0.0, -0.322, 0.224), (0.0, -0.338, 0.190), (0.0, -0.334, 0.080), (0.0, -0.342, -0.05), (0.0, -0.336, -0.16)]
    c = courbe(np.array(q), 0.022)
    m = A.drap(c, (1, 0, 0), 0.115, 0.0032, T["e"], onde=0.0025)
    r.append(m)
    r.append(A.bande_brodee(c[2:-1] + np.array([0.030, 0, 0]) + 0.0022 * unit(np.cross(np.gradient(c, axis=0), [1.0, 0, 0]))[2:-1] * -1, (0, -1, 0.2), 0.026))
    r.append(A.frange(c[-1] + [-0.055, 0, 0], c[-1] + [0.055, 0, 0], 0.035, 12, 0.0013))
    return Produit(joint(r), [c_boite(0, 0, 0, 0.36, 0.62, 0.24)])


@objet("chandelles", "Chandelles de sève", "garniture", "Petite lumière de table, de rebord et d'autel de rue.",
       ("trois hauteurs, comme les trois cercles de cuivre", "la sève fondue a débordé puis durci en gouttes", "posées dans une écaille tombée"),
       ("groupe de trois, gardé", "bougeoir de cuivre, trop proche des lanternes"), ("a",), 1500, 0.0)
def chandelles(A, v):
    r = [A.ecaille(0.088, "Terre:ecaille3", bombe=-0.10, ep=0.07, segments=16, lobes=5).deplace(z=0.012)]
    feux = []
    for (x, y, R, h) in ((-0.030, 0.018, 0.023, 0.125), (0.026, 0.026, 0.019, 0.080), (0.006, -0.034, 0.021, 0.050)):
        r.append(A.tour([(R * 1.25, 0.0), (R * 1.05, 0.010), (R, 0.3 * h), (R * 0.97, 0.92 * h), (R * 0.90, h), (R * 0.62, h - 0.004), (0.0, h - 0.007)], "Terre:seve1", 12, v=(0.05, 0.9), teinte=0.4).deplace(x, y, 0.014))
        r.append(A.tour([(0.0052, 0.0), (0.0062, 0.010), (0.0035, 0.024), (0.0, 0.034)], "Terre:seve1", 7, v=(0.4, 0.6), teinte=1.0).deplace(x, y, 0.014 + h + 0.002))
        for _ in range(2):
            a = A.u(0, 6.28)
            z = np.linspace(h, h * A.u(0.35, 0.7), 5)
            r.append(A.tube(np.column_stack([x + R * np.cos(a) * np.ones(5), y + R * np.sin(a) * np.ones(5), 0.014 + z]), np.array([0.003, 0.0036, 0.0034, 0.0042, 0.0052]), "Terre:seve1", 5, bouts=True, teinte=0.6))
        feux.append(dict(position=[x, y, 0.014 + h + 0.03], force=0.10, rayon_m=1.6, couleur=[1.0, 0.56, 0.20], sorte="seve"))
    return Produit(joint(r), [c_cylindre(0, 0, 0, 0.09, 0.05), c_cylindre(-0.03, 0.018, 0.05, 0.024, 0.12)], feux)
