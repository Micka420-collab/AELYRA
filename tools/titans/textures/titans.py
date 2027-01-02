"""Les corps des Titans : carapace, peau, corne. Un pixel couvre deux centimètres : ce sont des formes de plusieurs mètres."""
from __future__ import annotations

import math

import numpy as np

from .marques import eraflures, fissures
from .socle import F, Toile, alea, fois, lisse, livrer, mele, nuancer, pos, rampe
from .toits import bandes


def carapace(n=None):
    t = Toile("carapace", n)
    r = alea(1010)
    onde = 1.5 * t.bruit(15.0, 2, 0.5, 1) + 0.42 * t.bruit(4.5, 3, 0.5, 2) + 0.050 * t.bruit(0.9, 3, 0.55, 3)
    x = t.x + 0.6 * t.bruit(9.0, 2, 0.5, 4) / t.m
    y = t.y + onde / t.m
    n0 = 30
    b = np.concatenate([[0], np.cumsum(r.gamma(2.2, 1.0, n0) + 0.45)])
    k, u, larg = bandes(y, b[:-1] / b[-1])
    par = lambda lo, hi, g: alea(1010, g).uniform(lo, hi, n0).astype(F)[k]
    d = (1 - u) * larg * t.m
    ebreche = 0.22 * pos(t.bruit(1.6, 4, 0.55, 5) - 0.9)
    d2 = d - ebreche
    pas = par(0.045, 0.165, 6) * lisse(-1.9, -0.3, t.bruit((9.0, 4.0), 3, 0.5, 7))      # la strate s'interrompt par endroits
    marche = u ** 1.4 * lisse(0.0, 0.10, d2)
    # Stries fines, parallèles aux strates ; fibres en travers.
    fines = t.bruit((12.0, 0.36), 4, 0.6, 8, "", x, y)
    fibres = t.bruit((0.30, 5.0), 4, 0.58, 9, "", x + 0.010 * t.bruit(3.0, 2, 0.5, 10), y)
    ampf = lisse(-0.9, 1.0, t.bruit(6.0, 3, 0.5, 11))
    gros, moy, fin = t.bruit(11.0, 3, 0.5, 12), t.bruit(2.2, 5, 0.55, 13), t.bruit(0.20, 4, 0.65, 14)
    h = pas * marche + 0.013 * fines + 0.011 * fibres * ampf + 0.12 * gros + 0.016 * moy + 0.0035 * fin
    gr, bour = eraflures(t, 30, 1011, (3.0, 13.0), (0.05, 0.13))
    casse = lisse(-1.0, 0.0, t.bruit(0.7, 3, 0.5, 15))
    gr, bour = gr * casse, bour * casse
    # Cicatrices de coquillages arrachés, en colonies : des anneaux minces et incomplets, un fond à peine creusé.
    m = 900
    cx, cy = r.uniform(0, t.m, m), r.uniform(0, t.m, m)
    colonie = t.bruit(5.0, 3, 0.5, 16)
    ok = colonie[(cy / t.px).astype(int), (cx / t.px).astype(int)] > 1.05
    cx, cy = cx[ok], cy[ok]
    ray = 0.09 + 0.30 * r.random(len(cx)) ** 2.4
    i, a, bb, _ = t.semis(cx, cy, ray * 1.35, ray * 1.35 * r.uniform(0.62, 1, len(cx)), r.uniform(0, 3, len(cx)))
    vu, q = (i >= 0), np.sqrt(a * a + bb * bb) * 1.35
    cr, th = np.append(ray, 0).astype(F)[i], np.arctan2(bb, a)
    entier = lisse(-0.7, 0.5, np.sin(th + np.append(r.uniform(0, 7, len(cx)), 0).astype(F)[i]) + 0.5 * t.bruit(0.35, 2, 0.5, 23))
    creux = vu * lisse(1.0, 0.72, q)
    anneau = vu * lisse(0.78, 1.0, q) * lisse(1.28, 1.05, q) * (0.15 + 0.85 * entier)
    bouge = [0.045 * t.bruit(0.55, 3, 0.5, g) for g in (24, 25)]
    relief = -0.055 * cr * creux + 0.10 * cr * anneau + 0.020 * cr * creux * np.cos(q * 17)
    relief, creux, anneau = (t.deplacer(z, *bouge) for z in (relief, creux, anneau))
    fe = fissures(t, 17, 1012, (2.5, 9.0), (0.030, 0.080), angle=math.pi / 2)
    h = h - 0.030 * gr + 0.010 * bour + relief - 0.060 * fe
    # Couleur : ivoire usé sur les lèvres, terre et mousse sèche au pied des marches.
    pied = lisse(0.22, 0.0, u * larg * t.m) * par(0.3, 1.0, 17)
    levre = lisse(0.55, 0.05, d2) * par(0.2, 1.0, 18)
    ton = 0.55 * moy + 0.45 * fines + 0.40 * fibres * ampf + 0.35 * gros
    col = rampe(ton, (-2.4, "#8C7F66"), (-0.8, "#A99C80"), (0.5, "#C0B397"), (2.4, "#DACFB4"))
    col = fois(col, par(0.88, 1.10, 19) * (1 + 0.04 * fin))
    col = nuancer(col, "#C78F52", 0.28 * lisse(-0.4, 2.2, t.bruit(6.0, 4, 0.55, 20)))
    col = nuancer(col, "#8AA0A2", 0.36 * lisse(-0.2, 2.2, t.bruit(6.0, 4, 0.55, 21)))
    col = mele(col, "#E2D8BF", 0.50 * levre * lisse(-1.0, 1.0, moy) + 0.42 * gr * 0.8)
    col = mele(col, "#6E604A", 0.55 * pied)
    lichen = lisse(1.0, 1.9, t.bruit(1.6, 5, 0.6, 22) + 0.5 * pied)
    col = mele(col, rampe(fin, (-2, "#7D8560"), (2, "#AEB48C")), 0.45 * lichen)
    col = mele(col, "#6E614B", np.clip(0.30 * creux, 0, 0.5))
    col = mele(col, "#5C4F3C", np.clip(0.8 * fe, 0, 0.9))
    col = mele(col, "#DDD3BB", 0.36 * anneau)
    col = fois(col, 1 + 0.55 * np.clip(t.bosse(h, 0.12), -0.3, 0.25))
    rug = 0.72 - 0.10 * levre + 0.10 * pied + 0.03 * moy + 0.06 * lichen - 0.06 * gr
    return livrer(t, col, h, rug, occ=t.creux(h, (0.07, 0.22, 0.70), 0.9), salir=0.4)


def peau(n=None):
    t = Toile("peau", n)
    x, y = t.deforme(6.0, 0.62, 1, 2, 0.45)
    x, y = x + 0.030 * t.bruit(0.8, 3, 0.5, 21) / t.m, y + 0.030 * t.bruit(0.8, 3, 0.5, 22) / t.m
    # Grandes plaques de cuir, polygones moyens, puis grain de peau.
    w = t.worley(2.05, 2, 0.92, detendre=2, rondeur=0.20, x=x, y=y)
    w2 = t.worley(0.62, 5, 0.95, detendre=1, rondeur=0.06, x=x, y=y)
    w3 = t.worley(0.19, 6, 0.95, x=x, y=y)
    g1 = np.clip(w.bord / 0.62, 0, 1)
    dome = np.sqrt(1 - (1 - g1) ** 2)
    g2 = np.clip(w2.bord / 0.17, 0, 1)
    d2 = np.sqrt(1 - (1 - g2) ** 2)
    d3 = lisse(0.0, 0.05, w3.bord)
    # Plis croisés, en biais : la peau travaille à chaque pas. Ils ne passent que par endroits.
    k5 = math.sqrt(5)
    p1 = t.bruit((13.0 * k5, 3.4 * k5), 3, 0.42, 7, "plis", *t.tourner(2, 1, x, y))
    p2 = t.bruit((12.0 * k5, 3.8 * k5), 3, 0.42, 8, "plis", *t.tourner(1, -2, x, y))
    ou1, ou2 = lisse(-0.7, 0.9, t.bruit(8.0, 3, 0.5, 9)), lisse(-0.2, 1.1, t.bruit(8.0, 3, 0.5, 19))
    f1, f2 = lisse(-0.62, -1.28, p1) * ou1, lisse(-0.70, -1.28, p2) * ou2
    pli = np.maximum(f1, 0.8 * f2)
    bourrelet = np.maximum(lisse(-1.0, -0.72, p1) * lisse(0.1, -0.5, p1) * ou1, lisse(-1.0, -0.78, p2) * lisse(0.0, -0.55, p2) * ou2)
    fin = t.bruit(0.10, 4, 0.65, 10)
    pores = pos(t.bruit(0.15, 2, 0.5, 11) - 1.45) * lisse(0.3, 0.9, dome)
    gros = t.bruit(6.0, 4, 0.5, 12)
    h = 0.115 * dome * w.tirage(13, 0.75, 1.1) + 0.024 * d2 * (0.35 + 0.65 * dome) + 0.0060 * d3 - 0.115 * pli + 0.030 * bourrelet + 0.035 * gros + 0.0030 * fin - 0.010 * pores
    fond = 1 - lisse(0.08, 0.45, dome)
    ton = 0.6 * (d2 - 0.6) * 2 + 0.35 * gros + 0.30 * fin + 0.40 * t.bruit(1.4, 4, 0.55, 14) + w.tirage(15, -0.7, 0.7) + w2.tirage(20, -0.35, 0.35)
    col = rampe(ton, (-2.4, "#474441"), (-0.8, "#5F5C58"), (0.5, "#73706B"), (2.4, "#979389"))
    col = nuancer(col, "#8A6A50", 0.50 * lisse(-0.4, 2.2, t.bruit(4.5, 4, 0.55, 16)))
    col = nuancer(col, "#6A7C94", 0.42 * lisse(-0.2, 2.2, t.bruit(5.0, 4, 0.55, 17)))
    col = mele(col, "#3F342C", 0.66 * fond)
    col = mele(col, "#3A2F28", 0.50 * pli)
    use = lisse(0.75, 1.0, dome) * lisse(0.4, 0.9, d2) * lisse(-0.6, 1.0, t.bruit(2.5, 4, 0.55, 18)) * (1 - pli)
    col = mele(col, "#ABA598", 0.40 * use + 0.15 * bourrelet)
    col = fois(col, 1 - 0.28 * np.clip(pores, 0, 1.2))
    rug = 0.80 + 0.08 * fond - 0.13 * use + 0.02 * fin + 0.05 * pli
    return livrer(t, col, h, rug, occ=t.creux(h, (0.05, 0.16, 0.50), 0.9), salir=0.45)


def corne(n=None):
    """Kératine : des stries droites et serrées, des anneaux de croissance bombés, des lamelles qui se lèvent, un poli de vieille corne."""
    t = Toile("corne", n)
    onde = (0.16 * t.bruit((14.0, 6.0), 2, 0.45, 1) + 0.022 * t.bruit((3.5, 1.2), 2, 0.5, 2)) / t.m
    y = t.y + onde
    s1 = t.bruit((24.0, 0.80), 3, 0.55, 3, "", None, y)
    s2 = t.bruit((12.0, 0.20), 2, 0.55, 4, "", None, y)
    cannel = t.bruit((24.0, 2.4), 2, 0.5, 5, "", None, y)
    # Lamelles : de longs feuillets en pointe, posés comme des tuiles, chacun avec un bord franc et un dos qui se fond.
    r = alea(1030)
    m = 300
    la, lo = r.uniform(0.12, 0.42, m), r.uniform(1.8, 7.0, m)
    i, a, b, _ = t.semis(r.uniform(0, t.m, m), r.uniform(0, t.m, m), lo, la, r.normal(0, 0.030, m))
    b = b + 0.22 * t.bruit((1.6, 0.4), 3, 0.5, 6)
    de = lambda v, dehors=0.0: np.append(v, dehors).astype(F)[i]
    dm = pos(1 - np.sqrt(a * a + b * b)) * de(la)                                  # distance au bord, en mètres
    cote = b * de(np.sign(r.uniform(-1, 1, m)), 1)
    lame = lisse(0.0, 0.10, dm) * lisse(-1.0, 0.6, cote) * de(r.uniform(0.3, 1.0, m))
    bordl = lisse(0.0, 0.03, dm) * lisse(0.12, 0.04, dm) * lisse(0.0, 0.5, cote)
    # Anneaux de croissance : des bourrelets inégaux qui s'effacent par endroits. Ils se lisent au relief et au poli, à peine à la couleur.
    X = t.x + (0.62 * t.bruit((12.0, 8.0), 2, 0.35, 7) + 0.016 * s1 + 0.030 * t.bruit((1.5, 0.6), 2, 0.5, 8)) / t.m
    n0 = 14
    bo = np.concatenate([[0], np.cumsum(r.gamma(5.0, 1.0, n0) + 3.0)])
    k, u, larg = bandes(X, bo[:-1] / bo[-1])
    par = lambda lo, hi, g: alea(1030, g).uniform(lo, hi, n0).astype(F)[k]
    fort = par(0.35, 1.0, 21) * lisse(-1.2, 1.2, t.bruit((6.0, 3.0), 3, 0.5, 13))
    bosse = (0.5 - 0.5 * np.cos(2 * math.pi * (0.72 * u + 0.28 * u * u))) ** 0.75
    gorge = (1 - bosse) ** 5 * fort
    fin = t.bruit((0.60, 0.09), 3, 0.55, 9)
    # Éclats : de longues échardes parties, où la corne est plus claire et mate.
    ecl = t.bruit((3.2, 0.26), 4, 0.55, 10, "", None, y)
    eclat = lisse(1.95, 2.60, ecl)
    h = 0.055 * cannel + 0.010 * s1 + 0.0050 * s2 + 0.024 * lame + 0.0012 * fin - 0.026 * eclat
    creuse = 1 + 0.6 * np.clip(t.bosse(h, 0.10), -0.3, 0.3)                        # avant les anneaux : peints, ils feraient un écossais de loin
    h = h + 0.075 * bosse * fort
    ton = 0.40 * s1 + 0.34 * s2 + 0.34 * cannel + 0.16 * (bosse - 0.6) * fort + 0.40 * (lame - 0.3)
    ton = 2.1 * np.tanh(ton / 2.1)
    col = rampe(ton, (-2.8, "#4C3E2C"), (-1.0, "#735F43"), (0.3, "#94815F"), (1.5, "#B5A27C"), (3.0, "#D8C9A4"))
    col = nuancer(col, "#C9853F", 0.40 * lisse(-0.6, 2.2, t.bruit((9.0, 1.6), 4, 0.5, 11, "", None, y)))
    col = nuancer(col, "#6D7F86", 0.34 * lisse(-0.2, 2.2, t.bruit((8.0, 1.8), 4, 0.5, 12, "", None, y)))
    col = mele(col, "#3F3224", np.clip(0.40 * bordl + 0.05 * gorge, 0, 0.7))
    col = mele(col, rampe(fin + s2, (-2, "#A89570"), (2, "#CDBD98")), 0.60 * eclat)
    col = fois(col, creuse)
    ray, _ = eraflures(t, 22, 1031, (1.2, 4.5), (0.035, 0.060), (1, 4), 0.2)
    ray = ray * lisse(-0.8, 0.6, t.bruit(0.8, 3, 0.5, 14))
    col = mele(col, "#CDBF9B", 0.26 * ray)
    h = h - 0.007 * ray
    rug = 0.44 + 0.12 * bordl + 0.20 * eclat + 0.16 * gorge - 0.06 * bosse * fort - 0.05 * s1 - 0.03 * s2 + 0.02 * fin + 0.08 * ray
    return livrer(t, col, h, rug, occ=t.creux(h, (0.06, 0.18, 0.5), 1.0), salir=0.35, calme=0.6)


SERIE = {"carapace": carapace, "peau": peau, "corne": corne}
