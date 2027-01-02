"""Ce qui plie : la grosse toile des auvents et le chanvre des cordes."""
from __future__ import annotations

import math

import numpy as np

from .marques import rayures
from .socle import F, Toile, fois, lisse, livrer, mele, nuancer, rampe


def toile(n=None):
    t = Toile("toile", n)
    nf = 200                                                                    # fils par mètre, dans chaque sens
    ox, oy = 0.0011 * t.bruit(0.16, 3, 0.5, 1), 0.0011 * t.bruit(0.16, 3, 0.5, 2)
    U, V = (t.x + ox / t.m) * nf, (t.y + oy / t.m) * nf
    iu, iv = np.floor(U), np.floor(V)
    fu, fv = U - iu - 0.5, V - iv - 0.5
    # Grosseur des fils : chacun a la sienne, avec des boutons par endroits.
    gc = 0.42 + 0.030 * t.bruit((0.005, 0.25), 2, 0.5, 3)
    gt = 0.42 + 0.030 * t.bruit((0.25, 0.005), 2, 0.5, 4)
    pair = ((iu + iv) % 2).astype(F)
    c = np.sqrt(np.clip(1 - (fu / np.clip(gc, 0.34, 0.5)) ** 2, 0, 1))
    r = np.sqrt(np.clip(1 - (fv / np.clip(gt, 0.34, 0.5)) ** 2, 0, 1))
    # Armure toile : la chaîne passe dessus une fois sur deux.
    dv, du = np.cos(math.pi * fv), np.cos(math.pi * fu)
    hc = c * (0.55 + 0.45 * np.where(pair > 0, dv, -dv))
    ht = r * (0.55 + 0.45 * np.where(pair > 0, -du, du))
    dessus = hc > ht
    m = np.maximum(hc, ht)
    tors = np.where(dessus, np.sin(2 * math.pi * (V * 1.5 + fu * 2.0)), np.sin(2 * math.pi * (U * 1.5 + fv * 2.0))).astype(F)
    plis = t.bruit((0.55, 0.32), 3, 0.42, 5)
    pli2 = t.bruit((0.9, 0.12), 2, 0.4, 6)
    h = 0.00075 * m + 0.00005 * tors * m + 0.0040 * plis + 0.0009 * pli2
    fil = np.where(dessus, t.bruit((0.005, 0.12), 2, 0.5, 7), t.bruit((0.12, 0.005), 2, 0.5, 8))
    large = t.bruit(0.40, 5, 0.55, 9)
    col = rampe(0.45 * large + 0.75 * fil, (-2.6, "#D2C9B8"), (-0.8, "#E2DBCC"), (0.8, "#EDE8DC"), (2.6, "#F5F2EA"))
    col = fois(col, 0.80 + 0.26 * m + 0.02 * tors)
    col = nuancer(col, "#D9B98A", 0.16 * lisse(0.3, 2.2, t.bruit(0.35, 4, 0.55, 10)))
    rug = 0.92 - 0.03 * m + 0.01 * large
    return livrer(t, col, h, rug, occ=np.clip(0.62 + 0.42 * m, 0, 1) * t.creux(0.0040 * plis, (0.03, 0.08), 0.6), salir=0.25)


def corde(n=None):
    """Trois torons. Chaque phase est une combinaison entière de U et V : l'hélice se referme exactement sur elle-même."""
    t = Toile("corde", n)
    a, b = 12, 21                                                                # torons par répétition ; 3 en commun : trois torons distincts
    pas = t.m / math.hypot(a, b)
    ph = a * t.x + b * t.y + 0.045 * t.bruit(0.12, 3, 0.5, 1)
    k = np.floor(ph)
    f = ((ph - k - 0.5) * 2).astype(F)                                           # -1 à 1 en travers du toron
    k = (k.astype(np.int64) % 3).astype(np.int32)
    rond = np.sqrt(np.clip(1 - (0.98 * f) ** 2, 0, 1))
    # Les fils de caret tournent en sens inverse du toron : sur le dessus, ils filent presque le long de la corde.
    q = -14 * t.x + 100 * t.y + 1.1 * f * np.abs(f) + 0.22 * t.bruit(0.05, 3, 0.5, 2)
    g = ((q - np.floor(q) - 0.5) * 2).astype(F)
    fil = np.sqrt(np.clip(1 - (0.94 * g) ** 2, 0, 1))
    creuse = 1 - fil
    y = t.y + 0.010 * f * np.abs(f)
    fib, fib2 = t.bruit((0.07, 0.0016), 3, 0.6, 3, "", None, y), t.bruit((0.16, 0.004), 2, 0.5, 4, "", None, y)
    mou = t.bruit(0.030, 4, 0.6, 5)
    par = np.array([-0.30, 0.05, 0.28], F)[k]
    h = 0.40 * pas * rond + 0.00085 * fil * (0.35 + 0.65 * rond) + 0.00013 * fib + 0.0004 * mou
    poil, duvet = rayures(t, 420, 760, (0.010, 0.050), 0.00055, 0.5, 0.0, 0.5), rayures(t, 900, 761, (0.004, 0.018), 0.00040, 0.8)
    poil = np.maximum(poil, 0.6 * duvet)
    h = h + 0.0005 * poil
    use = lisse(0.80, 1.0, rond) * lisse(-0.8, 1.2, t.bruit(0.10, 4, 0.55, 6))      # le dessus blanchit à force de servir
    col = rampe(0.55 * fib + 0.40 * fib2 + 0.30 * mou + par, (-2.4, "#7A6643"), (-0.7, "#977F57"), (0.7, "#B09A70"), (2.4, "#CDB88F"))
    col = fois(col, (0.44 + 0.62 * rond) * (1 - 0.34 * creuse ** 2))
    col = mele(col, "#D3C19B", 0.30 * use)
    col = nuancer(col, "#A98A5A", 0.30 * lisse(0.0, 2, t.bruit(0.14, 4, 0.5, 7)))
    col = mele(col, "#5B4A30", 0.45 * lisse(0.42, 0.0, rond))
    col = mele(col, "#DCCBA6", 0.50 * poil)
    rug = 0.90 + 0.02 * fib - 0.05 * use + 0.04 * creuse
    return livrer(t, col, h, rug, occ=np.clip(0.25 + 0.80 * rond, 0, 1) * (1 - 0.25 * creuse ** 2), salir=0.35)


SERIE = {"toile": toile, "corde": corde}
