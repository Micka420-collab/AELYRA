"""Les toits : l'émail d'une écaille vue de près, et les rangs d'écailles vus de loin. Presque blancs : la teinte vient du sommet."""
from __future__ import annotations

import numpy as np

from .socle import F, Toile, alea, fois, lisse, livrer, mele, nuancer, pos, rampe


def bandes(y, bornes):
    """Découpe une coordonnée périodique (0 à 1) en bandes inégales. Rend (numéro, avancée de 0 à 1, largeur)."""
    y = y - np.floor(y)
    b = np.concatenate([bornes, [bornes[0] + 1]]).astype(F)
    k = np.searchsorted(b, y.ravel(), side="right").reshape(y.shape) - 1
    avant = k < 0
    k = np.where(avant, len(bornes) - 1, k)
    larg = (b[1:] - b[:-1])[k]
    t = (np.where(avant, y + 1, y) - b[k]) / larg
    return k, np.clip(t, 0, 1).astype(F), larg


def tuile(n=None):
    """Chaque écaille du toit découpe ici une fenêtre de 40 à 55 cm : l'intérêt se tient à cette échelle."""
    t = Toile("tuile", n)
    r = alea(511)
    # Stries de croissance : des bourrelets doux que l'émail a noyés. Le bas de l'image est le bas du toit.
    y = t.y + (0.020 * t.bruit(0.50, 2, 0.45, 1) + 0.0035 * t.bruit(0.12, 2, 0.5, 2)) / t.m
    n0 = 38
    b = np.concatenate([[0], np.cumsum(r.gamma(3.2, 1.0, n0) + 0.8)])
    k, u, larg = bandes(y, b[:-1] / b[-1])
    par = lambda lo, hi, g: alea(511, g).uniform(lo, hi, n0).astype(F)[k]
    d = (1 - u) * larg * t.m                                                      # jusqu'à la lèvre, en mètres
    fort = par(0.35, 1.0, 3) * lisse(-1.6, 0.2, t.bruit((0.60, 0.25), 3, 0.5, 4))
    bourrelet = (u ** 2.2) * lisse(0.0, 0.011, d)
    large, onde = t.bruit(0.42, 3, 0.5, 5), t.bruit(0.13, 2, 0.5, 6)
    cotes = t.bruit((0.030, 1.1), 2, 0.5, 7)
    h = 0.0021 * fort * bourrelet + 0.0012 * large + 0.00032 * onde + 0.00004 * cotes
    # L'émail s'amasse au pied des bourrelets et s'amincit sur leurs lèvres ; quelques coulures.
    amas = lisse(0.030, 0.0, u * larg * t.m) * fort
    levre = lisse(0.013, 0.002, d) * fort
    coule = pos(t.bruit((0.035, 0.45), 3, 0.5, 8) - 0.7) * lisse(-0.5, 1.2, t.bruit(0.5, 2, 0.5, 9))
    # Craquelures : un premier réseau large, un second dans certaines zones seulement.
    vx, vy = t.deforme(0.11, 0.007, 10)
    w, w2 = t.worley(0.085, 12, 0.95, x=vx, y=vy), t.worley(0.034, 13, 0.95, x=vx, y=vy)
    ou = lisse(-0.2, 1.1, t.bruit(0.45, 3, 0.5, 14))
    craq = np.maximum(lisse(0.0030, 0.0004, w.bord) * (0.30 + 0.70 * ou), 0.55 * lisse(0.0026, 0.0003, w2.bord) * ou)
    # Bulles crevées et éclats où la terre cuite paraît.
    trous = pos(t.bruit(0.012, 2, 0.5, 15) - 2.35)
    use = levre * lisse(-0.1, 1.4, t.bruit(0.055, 4, 0.55, 16)) * par(0.0, 1.0, 17)
    h = h - 0.00020 * craq - 0.0009 * trous - 0.0003 * use
    nuage = t.bruit(0.30, 4, 0.5, 18)
    col = rampe(0.75 * nuage + 0.45 * large, (-2.6, "#C3CACC"), (-0.6, "#D6DBDC"), (0.8, "#E1E5E5"), (2.6, "#ECEEED"))
    col = fois(col, 1 + par(-0.045, 0.045, 19) - 0.17 * amas + 0.075 * levre + 0.030 * coule + 0.008 * cotes)
    col = nuancer(col, "#9FB4C4", 0.30 * amas)
    col = mele(col, "#EFE7D8", 0.70 * use)
    col = mele(col, "#8B9497", np.clip(0.30 * craq + 0.7 * trous, 0, 0.8))
    rug = 0.30 + 0.05 * nuage - 0.07 * amas + 0.16 * levre + 0.28 * use + 0.12 * craq * ou + 0.05 * large
    return livrer(t, col, h, rug, occ=t.creux(h, (0.006, 0.02, 0.06), 2.0), salir=0.35)


def tuile_rang(n=None):
    t = Toile("tuile_rang", n)
    nc, nl = 7, 6
    r = alea(520)
    lw, lh = t.m / nc, t.m / nl
    X, Y = t.x * t.m + 0.004 * t.bruit(0.30, 3, 0.5, 1), t.y * t.m + 0.005 * t.bruit(0.30, 3, 0.5, 2)
    descend, tourne = r.uniform(-0.022, 0.022, (nl, nc)), r.uniform(-0.05, 0.05, (nl, nc))
    idx, d, dx = t.vide(-1, np.int32), t.vide(), t.vide()
    # Le rang du dessus couvre celui du dessous : le premier dont le bord passe plus bas que le point.
    for l in range(-2, nl + 1):
        b = l % nl
        c = np.floor(X / lw - 0.5 * (b & 1)).astype(np.int64)
        q = (X / lw - 0.5 * (b & 1) - c) * 2 - 1
        a = c % nc
        bord = (l + 1) * lh + descend[b, a].astype(F) + tourne[b, a].astype(F) * q * lw / 2 - 0.200 * (1 - np.sqrt(np.clip(1 - np.abs(q) ** 2.5 * 0.985, 0, 1)))
        pris = (idx < 0) & (Y < bord)
        idx[pris], d[pris], dx[pris] = (b * nc + a)[pris], (bord - Y)[pris], q[pris]
    k = nc * nl
    par = lambda lo, hi, g: alea(520, g).uniform(lo, hi, k).astype(F)[idx]
    # Distance au bord : on corrige la verticale par la pente du contour.
    e = 2.5 * 0.5 * 0.985 * np.abs(dx) ** 1.5 / np.sqrt(np.clip(1 - np.abs(dx) ** 2.5 * 0.985, 0.02, 1)) * 0.200 / (lw / 2)
    s = d / np.sqrt(1 + np.minimum(e, 6) ** 2)
    eclat = pos(t.bruit(0.13, 3, 0.45, 3) - 1.85) * lisse(0.030, 0.0, s)
    s = s - 0.007 * eclat + 0.0008 * t.bruit(0.05, 3, 0.5, 4)
    k0 = np.clip(s / 0.016, 0, 1)
    tranche = (np.sqrt(1 - (1 - k0) ** 2) - 1) * 0.015
    long = np.clip(d / (lh * 1.25), 0, 1.3)
    h = 0.046 * (1 - long) + tranche - 0.011 * dx * dx + par(-0.003, 0.003, 5) + 0.012 * dx * par(-1, 1, 6)
    # Stries de croissance, parallèles au bord : larges, puis serrées près de la lèvre.
    p = (s + 0.004 * t.bruit(0.20, 2, 0.5, 7)) / 0.058
    p = p * (1 + 0.55 * np.exp(-s / 0.10)) + par(0, 1, 8)
    f = p - np.floor(p)
    strie = (1 - f) ** 1.7 * lisse(0.0, 0.16, f)
    fort = lisse(-1.5, 0.5, t.bruit(0.4, 2, 0.5, 9)) * par(0.45, 1.0, 10)
    # Côtes en éventail : elles partent de la tête, cachée, et s'ouvrent vers le bord.
    ev = np.arctan2(dx * lw / 2, 0.55 - d + 1e-3)
    cotes = np.cos(ev * par(26, 40, 11) + par(0, 6, 12)) * lisse(0.45, 0.06, d)
    large, fin = t.bruit(0.30, 3, 0.5, 14), t.bruit(0.05, 3, 0.55, 15)
    h = h + 0.0016 * strie * fort + 0.00035 * cotes * par(0.2, 1, 13) + 0.0008 * large + 0.00010 * fin
    w = t.worley(0.05, 16, 0.95, x=t.x + 0.002 * large, y=t.y + 0.002 * fin)
    craq = lisse(0.0022, 0.0004, w.bord) * lisse(0.3, 1.5, t.bruit(0.6, 3, 0.5, 17))
    levre = lisse(0.034, 0.006, s)
    usure = levre * lisse(-1.0, 0.8, t.bruit(0.06, 4, 0.55, 18))
    ombre = lisse(0.30, 0.62, d)                                                 # vers la tête de l'écaille : poussière et mousse sèche
    amas = lisse(0.55, 0.95, f) * fort
    col = rampe(0.85 * large + 0.15 * cotes, (-2.4, "#BBC2C4"), (-0.4, "#CFD5D6"), (1.0, "#DBE0E0"), (2.4, "#E7EAE9"))
    col = fois(col, par(0.83, 1.13, 19) * (1 + 0.075 * strie * fort - 0.05 * amas - 0.13 * ombre + 0.07 * levre))
    col = mele(col, "#F1ECE1", 0.52 * usure)
    col = mele(col, "#DCCDB6", 0.75 * np.clip(eclat * 2, 0, 1))
    col = mele(col, "#8D9597", 0.28 * craq)
    col = nuancer(col, "#C9C2A8", 0.6 * ombre * lisse(-0.5, 1.5, t.bruit(0.35, 4, 0.55, 20)))
    rug = 0.36 + 0.24 * usure + 0.20 * ombre + 0.03 * large + 0.10 * craq - 0.05 * amas + 0.2 * np.clip(eclat * 2, 0, 1)
    occ = t.creux(h, (0.006, 0.02, 0.06), 0.62)
    return livrer(t, col, h, rug, occ=occ, salir=0.42, calme=0.2)


SERIE = {"tuile": tuile, "tuile_rang": tuile_rang}
