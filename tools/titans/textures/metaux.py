"""Les métaux : laiton martelé, cuivre patiné, fer de forge. La rugosité raconte l'usage : creux mats, arêtes frottées."""
from __future__ import annotations

import numpy as np

from .marques import cuvettes, rayures
from .socle import F, Toile, lisse, livrer, mele, nuancer, rampe


def recentrer(m, cible):
    """Ramène la moyenne du métal sur celle de la fiche."""
    for _ in range(4):
        m = np.clip(m + F(cible - m.mean()), 0, 1)
    return m


def laiton(n=None):
    """Martelé à la main puis patiné : des coups ronds, serrés, en quinconce ; les arêtes brillent, la crasse dort dans les coins."""
    t = Toile("laiton", n)
    x, y = t.deforme(0.40, 0.006, 1, 2)
    m, ar = cuvettes(t, (0.040, 0.0355), 710, 9, gigue=0.58, inegal=0.15, pente=0.17, tourne=1.4, decale=0.5, x=x, y=y)
    m2, _ = cuvettes(t, 0.011, 720, 9, inegal=0.6)
    large, fin = t.bruit(0.35, 3, 0.5, 2), t.bruit(0.016, 4, 0.6, 3)
    ray, longue = rayures(t, 420, 711, (0.02, 0.16), 0.0007), rayures(t, 26, 712, (0.15, 0.45), 0.0009, 0.25)
    # Le vert-de-gris se dépose en poudre au fond des coups, là où l'eau s'est assise ; ailleurs, rien.
    colonie = lisse(0.9, 2.3, t.bruit(0.26, 4, 0.55, 5)) * lisse(0.75, 0.10, m)
    piq = colonie * lisse(-1.6, 1.8, t.grain(12, 2.5, 14.0, 1.0))
    h = 0.0023 * m + 0.00004 * m2 + 0.0012 * large + 0.000012 * fin - 0.00005 * ray - 0.00008 * longue - 0.00003 * piq
    frotte = lisse(0.40, 0.95, m)
    patine = lisse(-0.9, 1.7, t.bruit(0.30, 5, 0.58, 6))                            # voile brun, par larges nappes
    creux = lisse(0.45, 0.0, m) * (0.30 + 0.70 * patine)
    nuage = t.bruit(0.11, 5, 0.6, 7)
    col = rampe(0.22 * nuage + 0.14 * fin + 0.22 * (m2 - 0.5) - 0.60 * (patine - 0.4), (-2.2, "#A0752F"), (-0.4, "#B78C40"), (0.8, "#C79B4C"), (2.2, "#D8B163"))
    col = mele(col, "#7F5A2B", 0.16 * creux)
    col = mele(col, "#EBD198", 0.07 * frotte * (0.4 + 0.6 * ar) + 0.10 * ray + 0.16 * longue)    # l'arête brille par le relief et le poli : peinte, elle ferait du liège de loin
    col = nuancer(col, "#C9925A", 0.20 * lisse(0.0, 2.0, t.bruit(0.30, 4, 0.55, 8)))
    col = mele(col, "#66785F", 0.36 * piq)
    rug = 0.33 + 0.15 * creux + 0.07 * patine - 0.13 * frotte + 0.025 * nuage + 0.05 * ray + 0.12 * piq
    met = np.clip(1.0 - 0.22 * piq - 0.05 * creux, 0, 1)
    return livrer(t, col, h, rug, metal=met, occ=t.creux(h, (0.003, 0.010, 0.03), 1.6), salir=0.25)


def cuivre_patine(n=None):
    """Le cuivre des dômes : martelé large, verdi par la pluie ; coulures pâles et traces brunes le long de V, bosses frottées."""
    t = Toile("cuivre_patine", n)
    x, y = t.deforme(0.7, 0.030, 1, 2)
    m, ar = cuvettes(t, 0.115, 730, 16, gigue=0.75, inegal=0.22, pente=0.30, tourne=1.4, decale=0.5, x=x, y=y)
    large, fin = t.bruit(0.60, 3, 0.5, 2), t.bruit(0.030, 4, 0.62, 3)
    ox = 0.016 * t.bruit((0.30, 0.60), 3, 0.5, 4) / t.m
    c1 = t.bruit((0.085, 1.0), 4, 0.55, 5, "", t.x + ox, None)
    c2 = t.bruit((0.030, 0.66), 3, 0.55, 6, "", t.x + ox, None)
    lave = t.bruit((0.055, 1.0), 3, 0.5, 12, "", t.x + 1.3 * ox, None)              # l'eau qui lave laisse aussi des traces sombres
    x2, y2 = t.deforme(0.12, 0.012, 7, 4)
    taches = t.bruit(0.22, 5, 0.58, 8, "", x2, y2)
    sel = t.grain(11, 3.0, 16.0, 1.0)                                              # la patine est une poudre, en nuages fins
    coule = 0.75 * c1 + 0.45 * c2
    croute = lisse(-0.9, 1.8, 0.85 * taches + 0.45 * c1 + 0.30 * sel + 0.20 * fin)
    fond = lisse(0.40, 0.0, m)                                                     # l'eau s'arrête au pied des bosses
    nu = lisse(0.46, 0.92, m + 0.10 * ar + 0.06 * fin) * lisse(-1.1, 1.7, t.bruit(0.10, 4, 0.6, 9) - 0.30 * taches)    # un peu partout sur les bosses : aucune tache à reconnaître
    h = 0.0078 * m + 0.0040 * large + 0.00026 * croute + (0.00006 * fin + 0.00005 * sel) * (0.4 + croute) + 0.00010 * coule
    col = rampe(0.62 * taches + 0.25 * large + 0.28 * fin + 0.10 * sel, (-2.4, "#477467"), (-0.7, "#568877"), (0.6, "#659A87"), (2.4, "#7DB09C"))
    col = mele(col, "#A3CDBB", 0.42 * lisse(0.3, 2.0, coule + 0.22 * sel + 0.15 * fin))
    col = mele(col, "#4B5F4F", 0.40 * lisse(0.6, 2.2, lave + 0.18 * fin - 0.25 * c1))
    col = mele(col, "#466757", 0.34 * fond)
    col = nuancer(col, "#5C93A6", 0.34 * lisse(-0.2, 2.0, t.bruit(0.45, 4, 0.55, 10)))
    col = mele(col, rampe(fin, (-2, "#6E5340"), (0, "#8A684F"), (2, "#A67F62")), 0.58 * nu)
    rug = 0.55 + 0.12 * croute + 0.03 * fin - 0.18 * nu + 0.05 * fond
    met = recentrer(0.26 - 0.16 * croute + 0.72 * nu + 0.06 * ar, 0.35)
    return livrer(t, col, h, rug, metal=met, occ=t.creux(h, (0.006, 0.02, 0.06), 1.5), salir=0.35)


def fer_noir(n=None):
    """Fer de forge : des facettes franches, une peau bleutée qui s'use sur les arêtes, un rien de rouille au fond."""
    t = Toile("fer_noir", n)
    x, y = t.deforme(0.30, 0.014, 1, 2)
    m, ar = cuvettes(t, (0.078, 0.052), 740, 14, inegal=0.32, pente=0.50, tourne=0.5, x=x, y=y)
    m2, _ = cuvettes(t, 0.024, 750, 9, inegal=0.6)
    large, fin = t.bruit(0.30, 3, 0.5, 2), t.bruit(0.012, 4, 0.62, 3)
    # Calamine : une peau d'oxyde bleutée, qui a sauté par plaques.
    ecaille = t.bruit(0.090, 5, 0.6, 4) + 0.35 * large
    plaque = lisse(0.10, 0.30, ecaille)
    piq = lisse(1.5, 2.4, t.bruit(0.009, 3, 0.55, 5) + 0.4 * t.bruit(0.15, 3, 0.5, 6))
    ray = rayures(t, 260, 741, (0.02, 0.14), 0.0007)
    h = 0.0050 * m + 0.00028 * m2 + 0.0016 * large + 0.00010 * plaque + 0.000030 * fin - 0.00018 * piq - 0.00004 * ray
    frotte = lisse(0.45, 1.0, m) * lisse(-1.6, 0.6, t.bruit(0.16, 3, 0.55, 7))
    col = rampe(0.38 * t.bruit(0.14, 5, 0.6, 8) + 0.24 * fin + 0.4 * (m2 - 0.5) + 1.0 * (m - 0.45), (-2.4, "#201F21"), (-0.4, "#2B2A2C"), (0.9, "#363538"), (2.4, "#47464A"))
    col = mele(col, "#383B43", 0.26 * plaque)
    col = mele(col, "#85858B", 0.42 * frotte * (0.30 + 0.70 * ar) + 0.24 * ray)
    rouille = lisse(0.8, 2.6, t.bruit(0.036, 5, 0.62, 9) + 0.6 * t.bruit(0.30, 2, 0.5, 10)) * lisse(0.62, 0.05, m)
    col = mele(col, rampe(fin, (-2, "#35261E"), (2, "#523828")), np.clip(0.30 * rouille + 0.14 * piq, 0, 0.4))
    rug = 0.55 - 0.16 * frotte + 0.09 * piq + 0.18 * rouille - 0.05 * plaque + 0.025 * fin
    met = recentrer(0.96 - 0.6 * rouille - 0.25 * piq, 0.90)
    return livrer(t, col, h, rug, metal=met, occ=t.creux(h, (0.004, 0.012, 0.04), 1.6), salir=0.3)


SERIE = {"laiton": laiton, "cuivre_patine": cuivre_patine, "fer_noir": fer_noir}
