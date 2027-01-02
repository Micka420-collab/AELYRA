"""Ce qui luit : papier huilé, verre soufflé, jade, ambre et sève des Titans."""
from __future__ import annotations

import math

import numpy as np

from .marques import fissures, rayures
from .socle import F, Toile, alea, flou, lisse, livrer, mele, norme, nuancer, rampe


def bulles(t, n, tailles, graine, aplati=0.85, dans=None, angle=None):
    """Bulles prises dans la masse. `dans` : carte de densité, elles se groupent là où elle est haute. `angle` : carte des directions.
    Rend (dôme de 0 à 1, liseré, éclat)."""
    r = alea(graine, 41)
    x, y = r.uniform(0, t.m, 40 * n), r.uniform(0, t.m, 40 * n)
    if dans is not None:
        ok = r.random(len(x)) < lire(dans, t, x, y)
        x, y = x[ok], y[ok]
    x, y = x[:n], y[:n]
    k = len(x)
    ray = tailles[0] * (tailles[1] / tailles[0]) ** (r.random(k) ** 2.2)
    an = r.uniform(0, math.pi, k) if angle is None else lire(angle, t, x, y) + r.normal(0, 0.15, k)
    i, a, b, _ = t.semis(x, y, ray, ray * r.uniform(aplati, 1, k), an)
    q = np.sqrt(a * a + b * b)
    vu = (i >= 0).astype(F)
    return np.sqrt(np.clip(1 - q * q, 0, 1)) * vu, lisse(0.55, 0.90, q) * lisse(1.0, 0.92, q) * vu, lisse(0.55, 0.0, q) * vu


def lire(a, t, x, y):
    """Valeur d'une carte aux points (x, y), en mètres."""
    return a[np.floor(y / t.px).astype(int) % t.n, np.floor(x / t.px).astype(int) % t.n]


def courant(t, maille, force, graine, sens=(1.0, 0.0), octaves=3):
    """Un écoulement sans source ni puits : une direction générale et des remous. Rend (vx, vy)."""
    p = t.bruit(maille, octaves, 0.5, graine)
    k = F(force * maille / (2 * math.pi) / t.px / 2)
    return F(sens[0]) + k * (np.roll(p, -1, 0) - np.roll(p, 1, 0)), F(sens[1]) - k * (np.roll(p, -1, 1) - np.roll(p, 1, 1))


def filaments(t, vx, vy, longueur, densite, graine, epais=0.0, dans=None):
    """Des fils clairsemés, étirés par le courant et fondus aux deux bouts. Rend un masque de 0 à 1."""
    r = alea(graine, 42)
    s = (r.random((t.n, t.n), dtype=F) < F(densite)).astype(F) * r.random((t.n, t.n), dtype=F) ** 2
    if dans is not None:
        s = s * dans
    if epais:
        s = flou(s, epais / t.px)
    s = t.couler(s, vx, vy, longueur)
    return np.clip(s / F(max(1e-9, np.percentile(s[::3, ::3], 99.6))), 0, 1)


def verre_chaud(n=None):
    """Papier huilé collé sur nacre, éclairé de derrière : des plages de clarté larges et douces, la pâte et ses fibres.
    Aucun bord de carreau n'est peint : chaque fenêtre a son pas, et les croisillons sont modelés."""
    t = Toile("verre_chaud", n)
    nuage = t.bruit(0.42, 4, 0.5, 1)
    x, y = t.deforme(0.20, 0.030, 2, 4)
    nacre = t.bruit((0.50, 0.11), 4, 0.5, 3, "", x, y)
    pulpe = 0.6 * t.grain(4, 3.0, 26.0, 1.0) + 0.4 * t.bruit(0.045, 3, 0.6, 5)       # la pâte, vue par transparence
    fibres = np.maximum(rayures(t, 1500, 810, (0.015, 0.075), 0.00085, 0.22), 0.8 * rayures(t, 260, 812, (0.06, 0.17), 0.0011, 0.35))
    brunes = rayures(t, 70, 811, (0.012, 0.055), 0.0012, 0.4)
    huile = lisse(0.2, 1.6, t.bruit(0.13, 4, 0.55, 6))                              # là où l'huile a bien pris, plus clair et plus lisse
    v = 0.115 * nuage + 0.065 * nacre + 0.050 * pulpe + 0.085 * huile
    col = rampe(v, (-0.70, "#E48A3A"), (-0.30, "#F5A858"), (0.0, "#FFC27A"), (0.25, "#FFD79C"), (0.60, "#FFEBC6"))
    col = nuancer(col, "#F7B7C8", 0.34 * lisse(0.3, 1.8, nacre))
    col = nuancer(col, "#BFE3C4", 0.30 * lisse(0.3, 1.8, -nacre))
    col = mele(col, "#FFF0D0", 0.24 * fibres)
    col = mele(col, "#B5713A", 0.30 * brunes)
    h = 0.0011 * t.bruit(0.30, 2, 0.5, 7) + 0.00016 * pulpe + 0.00012 * fibres + 0.00020 * brunes + 0.00010 * nacre
    rug = 0.27 + 0.05 * pulpe * 0.5 + 0.07 * fibres - 0.07 * huile
    return livrer(t, col, h, rug, metal=0.0, occ=t.vide(1.0), salir=0.0, calme=0.8)


def verre_froid(n=None):
    """Verre soufflé : des ondes lentes, des stries d'étirage, des bulles prises dans la masse."""
    t = Toile("verre_froid", n)
    onde = t.bruit(0.24, 3, 0.45, 1)
    x, y = t.deforme(0.5, 0.05, 2)
    tire = t.bruit((0.9, 0.045), 3, 0.5, 3, "", x, y)                              # stries du verre étiré
    dome, liseré, eclat = bulles(t, 170, (0.0022, 0.0105), 820, 0.75, 0.15 + 0.85 * lisse(0.0, 1.4, t.bruit(0.4, 3, 0.5, 7)))
    h = 0.0013 * onde + 0.00016 * tire + 0.0011 * dome
    nuage = t.bruit(0.30, 4, 0.5, 4)
    col = rampe(0.42 * nuage + 0.15 * tire, (-2.4, "#5C7C8A"), (-0.6, "#728F9C"), (0.7, "#86A4AF"), (2.4, "#A9C2C8"))
    col = nuancer(col, "#6FB3A2", 0.24 * lisse(-0.3, 2, t.bruit(0.34, 3, 0.5, 5)))
    col = mele(col, "#C6DADD", 0.55 * liseré + 0.25 * eclat)
    poussiere = lisse(0.4, 2.2, t.bruit(0.20, 5, 0.62, 6))
    rug = 0.10 + 0.08 * poussiere + 0.010 * tire + 0.05 * liseré
    return livrer(t, col, h, rug, metal=0.0, occ=t.vide(1.0), salir=0.0, calme=0.8)


def jade(n=None):
    """Un cristal, pas un marbre : des plans de clivage qui se croisent en profondeur, des veines de lait qui bifurquent, un halo autour."""
    t = Toile("jade", n)
    def plans(maille, g, pli):
        x, y = t.deforme(maille * 1.6, pli, g, 3)
        w = t.worley(maille, g + 1, 1.0, x=x, y=y)
        a = w.tirage(g + 2, 0, 2 * math.pi)
        return w, (np.cos(a) * w.dx + np.sin(a) * w.dy) / F(maille), w.tirage(g + 3, -1, 1)
    w1, p1, t1 = plans(0.24, 10, 0.012)
    w2, p2, t2 = plans(0.095, 20, 0.005)
    # Fibres de néphrite : un feutrage très fin, à peine visible.
    vx, vy = courant(t, 0.45, 0.8, 30)
    feutre = norme(0.7 * norme(t.couler(t.grain(31, 2.0, 9.0), vx, vy, 0.014)) + 0.7 * t.grain(38, 3.0, 40.0, 1.0))
    nuage = t.bruit(0.30, 5, 0.52, 32)
    v = np.maximum(fissures(t, 8, 33, (0.35, 0.85), (0.0022, 0.0044), brise=0.32, branches=2, fuseau=True), 0.60 * fissures(t, 20, 34, (0.10, 0.34), (0.0012, 0.0020), brise=0.38, branches=1, fuseau=True))
    v = v * (0.35 + 0.65 * lisse(-1.3, 0.6, t.bruit(0.12, 3, 0.55, 35)))
    halo = np.clip(2.4 * t.flou(v, 0.007) + 3.0 * t.flou(v, 0.024), 0, 1)
    joint = lisse(0.0028, 0.0, w1.bord) * lisse(-0.4, 1.0, t.bruit(0.20, 3, 0.5, 36))
    _, liseré, eclat = bulles(t, 70, (0.0016, 0.0050), 830)
    p = 0.95 * p1 + 0.22 * t1 + 0.62 * p2 + 0.22 * t2 + 0.30 * nuage + 0.11 * feutre
    p = np.where(p < 0, -1.05 * np.tanh(-p / 1.05), p)                             # aucune facette bien plus sombre que les autres : elle se verrait en répétition
    col = rampe(p, (-2.0, "#0F6F63"), (-0.8, "#28A58D"), (0.2, "#4FD6B4"), (1.1, "#7DEBCF"), (2.2, "#BDF8E6"))
    col = mele(col, "#A6F5E0", 0.42 * halo)
    col = mele(col, "#E4FFF6", np.clip(0.72 * v + 0.30 * joint + 0.35 * liseré + 0.25 * eclat, 0, 0.85))
    col = nuancer(col, "#6FE0F0", 0.32 * lisse(-0.2, 2, t.bruit(0.45, 3, 0.5, 37)))
    h = 0.0042 * p1 + 0.0006 * p2 + 0.0008 * nuage - 0.0004 * joint + 0.00022 * v + 0.00002 * feutre
    rug = 0.17 + 0.09 * joint + 0.06 * v + 0.012 * feutre + 0.015 * nuage
    return livrer(t, col, h, rug, metal=0.0, occ=t.vide(1.0), salir=0.0, calme=0.7)


def ambre(n=None):
    """La résine figée : volutes de miel, grappes de bulles, brins de plante, et ces paillettes en éventail que fait la chaleur."""
    t = Toile("ambre", n)
    vx, vy = courant(t, 0.42, 0.95, 1)
    an = np.arctan2(vy, vx)
    volute = norme(t.couler(t.bruit(0.13, 4, 0.52, 2), vx, vy, 0.40))
    voile = norme(t.couler(t.bruit(0.026, 3, 0.55, 3), vx, vy, 0.16))
    fond = t.bruit(0.40, 3, 0.5, 4)
    f1 = filaments(t, vx, vy, 0.34, 0.0016, 5, 0.0014)
    dome, liseré, eclat = bulles(t, 300, (0.0018, 0.0120), 840, 0.70, lisse(0.5, 1.6, t.bruit(0.22, 3, 0.55, 6)), an)
    # Paillettes : des disques minces, inclinés chacun à sa façon, rayés comme un coquillage.
    r = alea(841)
    k = 15
    ray = r.uniform(0.014, 0.040, k)
    i, a, b, _ = t.semis(r.uniform(0, t.m, k), r.uniform(0, t.m, k), ray, ray * r.uniform(0.30, 0.85, k), r.uniform(0, math.pi, k))
    q, th = np.sqrt(a * a + b * b), np.arctan2(b, a)
    de = lambda v: np.append(v, 0).astype(F)[i]
    eventail = 0.45 + 0.55 * np.abs(np.sin(th * de(r.integers(5, 10, k)) + 3 * t.bruit(0.03, 2, 0.5, 7) * 0.3))
    paille = (i >= 0) * lisse(1.0, 0.86, q) * (0.30 + 0.70 * q) * eventail * lisse(-0.9, 0.7, np.cos(th - de(r.uniform(0, 7, k)))) * de(r.uniform(0.5, 1.0, k))
    brins = rayures(t, 46, 842, (0.010, 0.045), 0.0013, 1.0)
    p = 0.50 * volute + 0.46 * fond + 0.14 * voile
    col = rampe(p, (-2.6, "#C24E0C"), (-1.1, "#E9781C"), (0.2, "#FF9E3D"), (1.3, "#FFBC62"), (2.6, "#FFDD9C"))
    col = mele(col, "#FFE6B0", np.clip(0.42 * f1 + 0.50 * liseré + 0.34 * eclat + 0.46 * paille, 0, 0.8))
    col = mele(col, "#8A4212", 0.50 * brins)
    h = 0.0011 * fond + 0.00045 * volute + 0.00010 * voile + 0.0010 * dome + 0.00025 * paille
    rug = 0.20 + 0.012 * voile + 0.06 * brins + 0.04 * paille
    return livrer(t, col, h, rug, metal=0.0, occ=t.vide(1.0), salir=0.0, calme=0.8)


def seve(n=None):
    """La résine coule lentement selon U : des nappes de miel, des filaments étirés par le courant, des bulles en grappes, une peau qui se plisse."""
    t = Toile("seve", n)
    vx, vy = courant(t, 4.5, 0.46, 1)
    an = np.arctan2(vy, vx)
    # Nappes : un bruit doux que le courant étire. Rien de tranché.
    nappe = norme(t.couler(t.bruit(1.6, 4, 0.5, 2), vx, vy, 7.0))
    fond = t.bruit((7.0, 3.5), 3, 0.5, 3)
    voile = norme(t.couler(t.bruit(0.30, 3, 0.55, 4), vx, vy, 2.6))
    ou = lisse(-0.6, 1.0, t.bruit((5.0, 2.5), 3, 0.5, 5))
    f1 = filaments(t, vx, vy, 6.5, 0.0016, 6, 0.022, 0.15 + 0.85 * ou)
    f2 = filaments(t, vx, vy, 3.2, 0.006, 7, 0.0, 1 - 0.8 * ou)
    dome, liseré, eclat = bulles(t, 420, (0.030, 0.21), 850, 0.72, lisse(0.7, 1.7, t.bruit((3.0, 1.6), 3, 0.55, 8)), an)
    # Peau : de petites rides en travers du courant, là où la résine a pris.
    s = t.bruit((0.26, 2.4), 3, 0.5, 9, "", t.x + 0.35 * t.bruit(2.5, 2, 0.5, 10) / t.m, t.y)
    prise = lisse(0.5, 1.6, t.bruit((3.5, 2.2), 4, 0.55, 11))
    poudre = lisse(1.9, 2.6, t.bruit(0.60, 4, 0.5, 12) + 0.80 * prise)
    p = 0.62 * nappe + 0.32 * fond + 0.32 * voile
    col = rampe(p, (-2.6, "#C8590C"), (-1.1, "#EC8219"), (0.2, "#FFA136"), (1.4, "#FFBE5C"), (2.8, "#FFDD94"))
    col = mele(col, "#FFE9B4", 0.60 * f1 + 0.34 * f2)
    col = mele(col, "#FFE3A4", 0.55 * liseré + 0.35 * eclat)
    col = mele(col, "#E07A16", 0.30 * np.clip(dome - eclat - liseré, 0, 1))
    col = mele(col, "#C46A1C", 0.34 * poudre)
    h = 0.030 * nappe + 0.060 * fond + 0.0055 * voile + 0.040 * dome + 0.010 * f1 + 0.008 * s * prise + 0.006 * poudre
    rug = 0.24 + 0.10 * prise + 0.22 * poudre - 0.03 * f1 + 0.015 * voile
    return livrer(t, col, h, rug, metal=0.0, occ=t.vide(1.0), salir=0.0, calme=0.75)


SERIE = {"verre_chaud": verre_chaud, "verre_froid": verre_froid, "jade": jade, "ambre": ambre, "seve": seve}
