"""Pierre feuilletée, terre vernissée, ardoise, écaille de mue et sève : ce qui ne pourrit pas.

Rien n'est arraché à la bête : l'écaille vient des mues ramassées sur la grève, la sève coule des ambriers.
"""
from __future__ import annotations

import numpy as np

from .bruits import Toile, lisse, mele
from .peinture import coul, creux, flou, saillie
from .planche import Champs, bord_de, bord_piece

IVOIRE_C, IVOIRE_S = coul(0.500, 0.445, 0.350), coul(0.265, 0.226, 0.168)
CRASSE, LICHEN = coul(0.030, 0.026, 0.018), coul(0.330, 0.300, 0.120)
SEVE = coul(0.740, 0.255, 0.024)


def _champ(t: Toile, angle, pas):
    """Phase d'un réseau de traits parallèles, accordée pour que la bande se referme dans les deux sens."""
    c, s = np.cos(np.radians(angle)), np.sin(np.radians(angle))
    m = round(t.l * c / pas)
    n = round(t.h * s / pas) if t.ferme_v else s / pas * t.h
    return m * t.x / t.l + n * t.y / t.h


def _veines(t: Toile, motif, graine, demi, seuil=0.10):
    """Fissures presque droites, aux coudes francs, qui s'amincissent et s'arrêtent. Rend un masque 0..1."""
    w = 0.010 * t.fbm(0.075, 4, graine + 3)
    f1, f2, _ = t.cellules(motif, graine, 0.98, x=t.x + w, y=t.y + 0.010 * t.fbm(0.075, 4, graine + 4))
    d = (f2 - f1) * 0.5 * (motif[0] + motif[1]) * 0.55
    w = demi * np.clip((t.fbm((0.30, 0.24), 2, graine + 1) - seuil) * 3.2, 0, 1) * (1 + 0.7 * t.fbm(0.014, 2, graine + 2))
    x = np.clip((d - 0.5 * w) / np.maximum(0.5 * w, 1e-6), 0, 1)
    return np.where(w > 1e-5, 1 - x * x * (3 - 2 * x), 0.0).astype(np.float32)


def _vacuoles(t: Toile, relief, force, graine):
    """Trous de coquilles en grappes, de trois tailles ; des plages entières n'en ont aucun."""
    amas = lisse(t.fbm((0.34, 0.26), 3, graine), 0.34 - 0.55 * force, 0.62 - 0.55 * force)
    trou = np.zeros_like(relief)
    for k, (mot, prof, seuil) in enumerate(((0.040, 0.0036, 0.84), (0.017, 0.0020, 0.72), (0.0072, 0.0010, 0.62))):
        f1, _, ident = t.cellules((mot, mot * 0.8), graine + 10 + k, 0.9)
        f1 = f1 * (1 + 0.85 * t.fbm(mot * 0.42, 3, graine + 20 + k))
        a = lisse(0.44 * np.clip((ident - seuil) / (1 - seuil), 0, 1) ** 0.6 * amas - f1, -0.02, 0.07)
        relief -= prof * a * (0.7 + 0.5 * t.fbm(mot * 0.3, 2, graine + 30 + k))
        trou = np.maximum(trou, a)
    return trou


def calcaire(t: Toile, graine: int, ton=1.0, taille=0.8, use=0.5, trous=0.5, eclate=0.0, fissure=0.0016, sculpte=None) -> Champs:
    """Calcaire coquillier d'Oréa. `taille` : coups de ciseau, par petits champs qui changent de sens ; `use` : part polie par
    les pas ; `eclate` : pierre fendue à la masse, en grandes facettes creuses."""
    masse, moyen, grain = t.fbm(0.19, 4, 3), t.fbm(0.034, 4, 21), t.fbm(0.0060, 3, 4)
    lits = t.fbm((0.55, 0.045), 3, 2, 0.5)
    relief = 0.0030 * masse + 0.0010 * moyen + 0.00032 * grain + 0.0006 * lits
    if eclate:
        w = 0.030 * t.fbm(0.11, 3, 40)
        f1, f2, ident = t.cellules((0.115, 0.085), 41, 0.95, x=t.x + w, y=t.y + 0.6 * w)
        relief += eclate * flou(0.0068 * np.minimum(f1, 0.95) ** 2 + 0.0011 * (ident - 0.5) + 0.0005 * np.sin(26 * f1 + 9 * ident) * lisse(f1, 0.2, 0.7), 0.0016 * t.densite, t.ferme_v)
        f1, f2, ident = t.cellules((0.036, 0.028), 42, 0.95, x=t.x + 0.4 * w, y=t.y)
        relief += eclate * flou(0.0018 * np.minimum(f1, 0.9) ** 2 * (0.4 + 0.6 * ident), 0.0010 * t.densite, t.ferme_v)
    poli = lisse(t.fbm((0.48, 0.40), 3, 6) + 0.25 * moyen, 0.45 - 1.0 * use, 0.95 - 1.0 * use)
    f1, f2, ident = t.cellules((0.125, 0.092), 5, 0.9, x=t.x + 0.012 * t.fbm(0.06, 2, 7), y=t.y + 0.012 * t.fbm(0.06, 2, 8))
    bord = lisse(f2 - f1, 0.02, 0.16)
    trait = np.zeros_like(relief)
    for k, (ang, pas) in enumerate(((52, 0.0064), (118, 0.0070), (86, 0.0056))):
        p = _champ(t, ang, pas) + 0.55 * t.fbm(0.045, 2, 50 + k)
        f = p - np.floor(p)
        champ = (np.floor(ident * 3.999) == k) * bord * (1 - 0.88 * poli) * lisse(t.fbm((0.026, 0.026), 2, 60 + k), -0.55, 0.15)
        trait += champ * f * (1 - lisse(f, 0.80, 1.0))
    pt, _, idp = t.cellules(0.0105, 9, 0.8)
    trait += 0.7 * (ident > 0.75) * bord * (1 - 0.88 * poli) * (1 - lisse(pt, 0.05, 0.42)) * (idp > 0.25) * -1.0       # le quatrième champ : pierre bouchardée
    relief += taille * 0.00115 * trait
    if sculpte is not None:
        relief = 0.45 * relief + sculpte
    trou = _vacuoles(t, relief, trous, 70)
    fi = _veines(t, (0.40, 0.25), 90, fissure) if fissure else np.zeros_like(relief)
    relief -= 0.0032 * fi
    o, haut = creux(relief, t.densite, (0.0014, 0.005, 0.016), t.ferme_v), saillie(relief, t.densite, 0.004, t.ferme_v)
    c = mele(IVOIRE_S, IVOIRE_C, np.clip(0.60 + 0.34 * t.fbm((0.42, 0.34), 3, 10) + 0.20 * t.fbm(0.060, 4, 11) + 0.10 * grain + 0.10 * lits, 0, 1))
    c = c * mele(coul(1.07, 0.99, 0.87), coul(0.94, 0.99, 1.07), lisse(t.fbm((0.6, 0.5), 3, 12), -0.4, 0.4))
    f1, _, ident = t.cellules((0.0135, 0.010), 13, 0.95)               # débris de coquilles : des éclats clairs, à peine
    coq = (ident > 0.66) * (1 - lisse(f1 * (1 + 0.7 * t.fbm(0.004, 2, 14)), 0.10, 0.26))
    c = mele(c, coul(0.62, 0.575, 0.49), 0.34 * coq)
    v = t.fbm((0.8, 0.6), 4, 15)                                         # veines de calcite et d'argile
    c = c * (1 - 0.14 * np.exp(-((v - 0.10) / 0.020) ** 2) + 0.10 * np.exp(-((v + 0.16) / 0.012) ** 2))[..., None]
    c = mele(c, IVOIRE_C * 1.12, np.clip(0.30 * haut + 0.16 * poli, 0, 0.5))
    c = c * (1 - 0.20 * lisse(t.fbm((0.16, 0.13), 4, 16), 0.05, 0.60) * (1 - 0.6 * poli))[..., None]
    c = mele(c, coul(0.150, 0.118, 0.076), np.clip(0.80 * trou * (0.6 + 0.5 * t.fbm(0.01, 2, 17)), 0, 0.85))       # le sable reste au fond des trous
    c = mele(c, CRASSE, np.clip(0.80 * fi + 0.62 * (1 - o) ** 1.35, 0, 0.88))
    rug = np.clip(0.88 - 0.30 * poli * (0.6 + 0.4 * haut) + 0.05 * grain, 0.42, 0.97)
    return Champs(relief, c * ton, mele(rug, 0.95, np.maximum(trou, fi)), 0.0, 0.0, np.minimum(o, 1 - 0.7 * fi))


def vernis(t: Toile, graine: int, email, terre=coul(0.300, 0.135, 0.062), bas=0.34, craquele=0.5, second=None) -> Champs:
    """Terre tournée et vernissée. v = 0 au col, v = largeur au pied ; `bas` : part laissée nue, où l'émail a coulé."""
    v = t.y / t.largeur
    tour = np.sin(2 * np.pi * t.y / 0.0115 + 1.4 * t.fbm((0.5, 0.02), 2, 1)) * (0.6 + 0.4 * t.fbm((0.4, 0.05), 2, 2))
    relief = 0.00017 * tour + 0.0009 * t.fbm((0.25, 0.10), 3, 3)
    ligne = 1 - bas + 0.055 * t.fbm((0.20, 1.0), 2, 4) + 0.10 * np.maximum(0, t.fbm((0.045, 1.0), 2, 5)) ** 0.8
    d = (ligne - v) * t.largeur
    e = lisse(d, 0.0, 0.0016)
    bour = np.exp(-((d - 0.0035) / 0.0035) ** 2)
    relief += 0.0009 * e + 0.0011 * bour
    grain = t.fbm(0.0024, 3, 6)
    ct = terre * (1 + 0.28 * t.fbm((0.30, 0.05), 4, 7) + 0.16 * grain + 0.10 * tour)[..., None]
    prof = np.clip(0.5 + 0.75 * t.fbm((0.14, 0.09), 4, 8) - 0.17 * tour + 1.1 * bour, 0, 1.6)
    ce = np.asarray(email, np.float32) * mele(1.45, 0.55, np.clip(prof, 0, 1))[..., None]
    if second is not None:      # second émail versé par-dessus, du col vers la panse
        l2 = 0.30 + 0.10 * t.fbm((0.22, 1.0), 2, 9) + 0.16 * np.maximum(0, t.fbm((0.055, 1.0), 2, 10))
        e2 = lisse((l2 - v) * t.largeur, 0.0, 0.006)
        ce = mele(ce, np.asarray(second, np.float32) * (0.9 + 0.4 * t.fbm((0.05, 0.05), 4, 11))[..., None], e2)
        relief += 0.0005 * e2
    f1, f2, _ = t.cellules((0.017, 0.017), 12, 0.95, x=t.x + 0.004 * t.fbm(0.03, 3, 13), y=t.y + 0.004 * t.fbm(0.03, 3, 14))
    cr = (1 - lisse(f2 - f1, 0.012, 0.045)) * craquele * lisse(t.fbm(0.2, 3, 15), -0.25, 0.3)
    ce = ce * (1 - 0.62 * cr)[..., None]
    f1, _, ident = t.cellules(0.045, 16)
    f1 = f1 * (1 + 0.6 * t.fbm(0.012, 3, 17))
    ecl = lisse(0.42 * (ident - 0.70) - f1, 0.0, 0.03) * e             # éclats : la terre reparaît
    relief -= 0.0013 * ecl
    c = mele(ct, ce, e * (1 - ecl))
    rug = mele(0.88, 0.16 + 0.10 * np.clip(grain, -1, 1) + 0.25 * lisse(t.fbm(0.12, 4, 18), 0.1, 0.6), e * (1 - ecl))
    o = creux(relief, t.densite, (0.0015, 0.005, 0.014))
    c = c * (1 - 0.40 * lisse(v, 0.86, 1.0))[..., None]
    c = mele(c, CRASSE, np.clip(0.45 * (1 - o), 0, 0.6))
    return Champs(relief, c, np.clip(rug, 0.08, 0.95), 0.0, 0.0, o)


def ecaille(t: Toile, graine: int, cotes=6) -> Champs:
    """Plaque de mue : aréole mate, anneaux de croissance décentrés, flammes d'ambre qui rayonnent."""
    x, y = t.x - t.longueur / 2, t.y - t.largeur / 2
    cx, cy = 0.17 * t.longueur * np.cos(graine * 2.1), 0.17 * t.largeur * np.sin(graine * 2.1)
    dx, dy = (x - cx) / (t.longueur / 2), (y - cy) / (t.largeur / 2)
    a = np.arctan2(dy, dx)
    d = np.maximum(np.hypot(dx, dy) * (1 + 0.055 * np.cos(cotes * a + graine)) + 0.030 * t.fbm(0.09, 4, 1), 0)
    ph = 11.0 * d ** 1.12 + 0.35 * t.fbm(0.16, 2, 2)
    f = ph - np.floor(ph)
    marche = lisse(f, 0.0, 0.16) * (1 - 0.7 * lisse(f, 0.16, 1.0))
    onde = 1.7 * t.fbm(0.12, 3, 4)
    ray = t.fbm(0.05, 2, 3) + 1.0 * np.sin(a * 9 + onde + 2.0 * d) + 0.45 * np.sin(a * 23 + 2 * t.fbm(0.07, 2, 5))
    relief = 0.0013 * marche * lisse(d, 0.10, 0.25) + 0.0005 * t.fbm(0.020, 4, 6) + 0.0016 * (1 - lisse(d, 0.12, 0.20)) * t.fbm(0.012, 3, 7) + 0.00025 * ray * d
    flamme = lisse(ray + 0.7 * t.fbm(0.035, 4, 8), -0.25, 0.85) * lisse(d, 0.10, 0.34)
    c = mele(coul(0.036, 0.018, 0.009), coul(0.400, 0.165, 0.034), flamme * (0.60 + 0.40 * marche))
    c = mele(c, coul(0.250, 0.160, 0.082), 0.75 * (1 - lisse(d, 0.10, 0.22)))
    c = c * (0.76 + 0.40 * marche)[..., None] * (1 + 0.20 * t.fbm(0.05, 3, 9))[..., None]
    o, haut = creux(relief, t.densite), saillie(relief, t.densite, 0.004)
    b = bord_piece(t)
    us = lisse(0.004 + 0.007 * t.fbm(0.030, 4, 10) - b, 0, 0.005)
    c = mele(c, coul(0.340, 0.235, 0.130), 0.60 * us)
    rug = 0.34 + 0.16 * lisse(t.fbm(0.07, 4, 11), -0.2, 0.5) + 0.30 * us + 0.30 * (1 - lisse(d, 0.10, 0.22)) - 0.08 * haut
    c = mele(c, CRASSE, np.clip(0.7 * (1 - o), 0, 0.8))
    return Champs(relief, c, np.clip(rug, 0.15, 0.9), 0.0, 0.0, o)


def _verre(t: Toile):
    """Ce que partagent une vitre allumée et une vitre éteinte : verre coulé à la main, stries debout, bulles, coulures, saleté des coins.

    Une vitre est deux fois plus étroite que sa peinture : bulles et coulures sont peintes larges, elles sortent rondes et fines."""
    r = np.random.default_rng(31)
    n1, n2 = t.fbm(0.070, 4, 1), t.fbm(0.018, 3, 2)
    stries = 0.6 * t.fbm((0.011, 0.22), 4, 5, x=t.x + 0.006 * t.fbm(0.05, 2, 8)) + 0.5 * t.fbm((0.0045, 0.30), 2, 6, x=t.x + 0.004 * t.fbm(0.06, 2, 9))
    bulles = np.zeros_like(t.x)
    for k in range(30):                                                       # un anneau sombre, clair d'un côté ; les grosses sont rares
        a = 0.0013 + 0.0026 * r.random() ** 3
        dx, dy = (t.x - r.uniform(0, t.longueur)) / (1.75 * a), (t.y - r.uniform(0, t.largeur)) / (a * r.uniform(1.0, 1.5))
        d = np.hypot(dx, dy)
        bulles += np.exp(-((d - 1.0) / 0.30) ** 2) * (-0.85 - 0.75 * dy / np.maximum(d, 0.3)) + 0.8 * np.exp(-((dx + 0.30) ** 2 + (dy + 0.35) ** 2) / 0.10)
    coule = np.zeros_like(t.x)
    for k in range(8):                                                        # la buée et la suie ont coulé, à peine de travers, puis s'arrêtent en goutte : deux bords sombres, un milieu clair
        x0, y0, l, w = (k + r.uniform(0.2, 0.8)) / 8 * t.longueur, r.uniform(-0.05, 0.40) * t.largeur, r.uniform(0.16, 0.62) * t.largeur, r.uniform(0.0016, 0.0034)
        s_ = (t.y - y0) / l
        x = t.x - x0 - 0.0016 * np.sin(t.y / 0.033 + k) - 0.0006 * np.sin(t.y / 0.0085 + 2 * k)
        e = np.abs(x) / (w * np.clip(0.62 + 0.25 * s_ + 0.85 * np.exp(-((s_ - 0.96) / 0.030) ** 2), 0.3, 2))
        coule += (1.0 * np.exp(-((e - 1.0) / 0.42) ** 2) - 0.45 * np.exp(-(e / 0.55) ** 2)) * lisse(s_, 0.0, 0.25) * lisse(s_, 1.02, 0.985) * (0.35 + 0.65 * np.clip(s_, 0, 1))
    b = np.minimum(np.minimum(t.x, t.longueur - t.x), np.minimum(t.y, t.largeur - t.y))
    return n1, n2, stries, bulles, np.clip(coule, -0.6, 1.2), lisse(b + 0.008 * n1 + 0.003 * n2, 0.0, 0.032)


def lueur(t: Toile, graine: int) -> Champs:
    """Face du dedans d'une vitre ancienne : claire à hauteur de flamme, rousse en montant, suie au plafond, coins sales."""
    x, y = t.x / t.longueur - 0.5, t.y / t.largeur                     # y descend : 1 au ras du brûleur
    n1, n2, stries, bulles, coule, cadre = _verre(t)
    tache = np.exp(-1.30 * np.hypot(x / 0.72, (y - 0.66) / 0.50) ** 2)
    mouche = lisse(t.fbm(0.0052, 2, 12), 0.62, 0.95) * lisse(n1, -0.6, 0.6)                          # poussière grillée, collée au verre
    clair = np.clip(0.86 + 0.15 * n1 + 0.06 * n2 + 0.085 * stries + 0.16 * bulles - 0.24 * coule - 0.26 * mouche, 0.14, 1.45)
    suie = np.clip(lisse(y + 0.11 * n1 + 0.05 * stries + 0.10 * coule, 0.42, -0.04), 0, 1)
    c = mele(coul(0.400, 0.145, 0.046), coul(1.0, 0.440, 0.140), np.clip(0.10 + 1.00 * tache, 0, 1))
    c = mele(c, coul(1.0, 0.560, 0.235), 0.50 * tache ** 2)
    c = c * clair[..., None] * (0.42 + 0.58 * cadre)[..., None] * (1 - 0.66 * suie)[..., None]
    al = (0.065 + 0.30 * tache) * (0.45 + 0.55 * clair) * (0.35 + 0.65 * cadre) * (1 - 0.72 * suie)
    return Champs(0.00010 * stries + 0.0001 * n2 + 0.00025 * np.clip(bulles, -1, 1) + 0.0002 * coule, c, np.clip(0.20 + 0.10 * n2 + 0.45 * suie, 0.12, 0.9), 0.0, np.clip(al, 0, 1), np.ones_like(al))


def vitre(t: Toile, graine: int) -> Champs:
    """La même vitre, éteinte et vue du dehors : sombre, luisante, poussière au pied et voile de suie en haut."""
    y = t.y / t.largeur
    n1, n2, stries, bulles, coule, cadre = _verre(t)
    voile = np.clip(0.24 * coule + 0.30 * (1 - cadre) + 0.30 * lisse(y + 0.10 * n1, 0.70, 1.05) + 0.16 * n1 + 0.08 * n2, 0, 1)
    c = mele(coul(0.052, 0.036, 0.021) * np.clip(1 + 0.14 * stries + 0.22 * n1 + 0.5 * bulles, 0.4, 2.4)[..., None], coul(0.235, 0.190, 0.132), 0.85 * voile)
    c = mele(c, coul(0.016, 0.013, 0.010), 0.8 * lisse(y + 0.09 * n1, 0.34, -0.02))
    return Champs(0.0001 * stries + 0.0001 * n2, c, np.clip(0.10 + 0.75 * voile, 0.08, 0.9), 0.0, 0.0, np.ones_like(y))


def flamme(t: Toile, graine: int) -> Champs:
    """Une flamme de sève, de la pointe (v = 0) au pied : rousse, or, presque blanche au cœur, bleutée à la mèche."""
    y = t.y / t.largeur
    n = t.fbm((0.050, 0.20), 3, 1)
    y = y + 0.055 * n
    arrets = ((0.00, (1.0, 0.420, 0.070), 0.66), (0.16, (1.0, 0.500, 0.105), 0.74), (0.36, (1.0, 0.660, 0.230), 0.86), (0.56, (1.0, 0.800, 0.430), 0.95),
              (0.72, (1.0, 0.790, 0.420), 0.90), (0.84, (1.0, 0.640, 0.300), 0.72), (0.92, (0.46, 0.420, 0.640), 0.50), (0.98, (0.12, 0.230, 0.760), 0.44), (1.10, (0.06, 0.120, 0.640), 0.36))
    xs = np.array([a for a, *_ in arrets])
    c = np.dstack([np.interp(y, xs, [k[i] for _, k, _ in arrets]) for i in range(3)]).astype(np.float32)
    al = np.interp(y, xs, [a for *_, a in arrets])
    return Champs(np.zeros_like(y), c, np.full_like(y, 0.9), 0.0, np.clip(al, 0, 1), np.ones_like(y))


def seve(t: Toile, graine: int, lueur=0.8) -> Champs:
    """Sève durcie : une épaisseur d'ambre, des bulles, des fils qui ont coulé et un cœur qui garde la lumière."""
    n = t.fbm((0.10, 0.06), 4, 1)
    fil = t.fbm((0.30, 0.012), 3, 2, y=t.y + 0.01 * n)
    relief = 0.0010 * n + 0.0004 * fil
    f1, _, ident = t.cellules(0.013, 3)
    bulle = (ident > 0.70) * (1 - lisse(np.abs(f1 - 0.20 * ident), 0.02, 0.06))
    coeur = np.clip(0.50 + 0.65 * n + 0.25 * fil, 0, 1)
    c = mele(coul(0.220, 0.044, 0.003), SEVE, coeur)
    c = mele(c, coul(1.0, 0.470, 0.090), 0.50 * coeur ** 3)
    c = mele(c, coul(1.0, 0.600, 0.210), 0.6 * bulle)
    f1, _, ident = t.cellules((0.050, 0.030), 4)
    debris = (ident > 0.86) * (1 - lisse(f1 * (1 + 0.8 * t.fbm(0.01, 3, 5)), 0.08, 0.14))
    c = mele(c, coul(0.050, 0.020, 0.006), 0.85 * debris)
    rug = 0.14 + 0.10 * lisse(t.fbm(0.05, 4, 6), 0, 0.6)
    return Champs(relief, c, rug, 0.0, lueur * (0.25 + 0.75 * coeur) * (1 - 0.8 * debris), creux(relief, t.densite))


def ardoise(t: Toile, graine: int, craie=None) -> Champs:
    """Ardoise d'étal : feuillets, effacements au chiffon et dessin à la craie (`craie` : masque 0..1)."""
    lits = t.fbm((0.45, 0.10), 5, 1)
    b = bord_piece(t)
    relief = 0.0006 * np.round(lits * 6) / 6 + 0.0004 * lits + 0.00008 * t.fbm(0.003, 3, 2)
    relief -= 0.0016 * lisse(0.003 + 0.004 * t.fbm(0.02, 3, 3) - b, 0, 0.002)
    c = mele(coul(0.022, 0.024, 0.029), coul(0.055, 0.060, 0.068), np.clip(0.4 + 0.7 * lits, 0, 1))
    chiffon = lisse(t.fbm((0.16, 0.035), 4, 4, y=t.y + 0.25 * t.x), -0.15, 0.55)
    c = mele(c, coul(0.200, 0.205, 0.210), 0.34 * chiffon)
    if craie is not None:
        m = np.clip(craie, 0, 1) * lisse(t.fbm(0.0022, 3, 5) + 0.5 * t.fbm(0.010, 3, 6), -0.42, 0.12)
        c = mele(c, coul(0.720, 0.700, 0.650), 0.92 * m)
        relief += 0.00010 * m
    o = creux(relief, t.densite)
    c = mele(c, CRASSE, np.clip(0.5 * (1 - o), 0, 0.6))
    return Champs(relief, c, np.clip(0.62 + 0.2 * chiffon, 0, 0.95), 0.0, 0.0, o)


def papier(t: Toile, graine: int, encre=None, peint=None, cachet=None, rature=0.0, ton=1.0) -> Champs:
    """Feuille affichée : fibre, plis, taches d'eau, coins mangés. `encre` : masque 0..1 ; `peint` : [(masque, couleur)] posés
    au pinceau ; `cachet` : (x, y, rayon) d'un sceau de cire ; `rature` : part de l'encre grattée, comme si l'on effaçait un nom."""
    b = bord_piece(t)
    pli = np.exp(-(np.abs(t.x - t.longueur * (0.5 + 0.010 * t.fbm(0.05, 2, 20))) / 0.0012)) + np.exp(-(np.abs(t.y - t.largeur * (0.52 + 0.010 * t.fbm(0.05, 2, 21))) / 0.0012))
    froisse = t.cretes(0.09, 3, 1)
    relief = 0.0005 * froisse + 0.0005 * pli + 0.00005 * t.fbm(0.0018, 3, 2)
    c = mele(coul(0.500, 0.400, 0.255), coul(0.660, 0.580, 0.430), np.clip(0.5 + 0.7 * t.fbm(0.07, 4, 3), 0, 1))
    s0 = t.fbm(0.12, 4, 4)
    c = c * (1 - 0.35 * np.exp(-((s0 - 0.12) / 0.015) ** 2) - 0.16 * lisse(s0, 0.12, 0.3))[..., None]
    c = c * (1 - 0.35 * lisse(b, 0.016, 0.0) - 0.20 * np.clip(pli, 0, 1))[..., None]
    for m, teinte in (peint or ()):
        brosse = t.fbm((0.09, 0.0028), 3, 30) + 0.4 * t.fbm(0.03, 3, 31)
        k = np.clip(m, 0, 1) * lisse(brosse, -0.85, -0.10) * (0.72 + 0.28 * lisse(t.fbm(0.05, 4, 32), -0.4, 0.3))
        c = mele(c, np.asarray(teinte, np.float32) * (1 + 0.24 * brosse)[..., None], 0.92 * k)
        relief += 0.00010 * k
    if encre is not None:
        garde = 1 - rature * lisse(t.fbm((0.10, 0.012), 3, 33), -0.10, 0.25)
        c = mele(c, coul(0.030, 0.026, 0.040), 0.88 * np.clip(encre, 0, 1) * lisse(t.fbm(0.004, 3, 5), -0.7, -0.1) * garde)
        if rature:                                                       # le grattoir a emporté la fleur du papier
            c = mele(c, coul(0.700, 0.640, 0.510), 0.35 * (1 - garde))
    rug = np.full_like(b, 0.93)
    if cachet:
        x0, y0, r0 = cachet
        d, a = np.hypot(t.x - x0, t.y - y0) / r0, np.arctan2(t.y - y0, t.x - x0)
        m = lisse(d + 0.07 * np.sin(3 * a + 1) + 0.05 * np.sin(7 * a), 1.0, 0.93)
        rel = 0.0022 * np.sqrt(np.clip(1 - (d / 1.05) ** 4, 0, 1)) - 0.0010 * lisse(np.abs(d - 0.56), 0.10, 0.04) * (np.abs(a - 0.8) > 0.45) - 0.0008 * lisse(d, 0.72, 0.66)
        relief += m * rel
        c = mele(c, coul(0.300, 0.030, 0.014) * (1 + 0.35 * t.fbm(0.010, 3, 34))[..., None], m)
        rug = mele(rug, 0.30, m)
    c = c * (1 - 0.55 * lisse(b + 0.0035 * t.fbm(0.014, 4, 6), 0.0026, 0.0006))[..., None]     # tranche salie : la découpe est dans la forme
    return Champs(relief, c * ton, rug, 0.0, 0.0, creux(relief, t.densite))


def carreau(t: Toile, graine: int, trace=None) -> Champs:
    """Carreau de faïence du port : émail ivoire, dessin indigo au pinceau, bords ébréchés jusqu'à la terre."""
    b = bord_piece(t)
    relief = 0.0016 * lisse(b, 0.0, 0.0060) + 0.0003 * t.fbm(0.05, 3, 1)
    m = np.clip(trace, 0, 1)
    c = mele(coul(0.560, 0.520, 0.420), coul(0.660, 0.625, 0.530), np.clip(0.5 + 0.6 * t.fbm(0.06, 3, 2), 0, 1))
    eau = np.clip(0.60 + 0.55 * t.fbm(0.020, 3, 3), 0.25, 1)              # l'indigo est plus clair là où le pinceau glissait
    c = mele(c, mele(coul(0.105, 0.165, 0.300), coul(0.018, 0.030, 0.092), eau), 0.94 * m)
    f1, f2, _ = t.cellules((0.014, 0.014), 4, 0.95)
    cr = (1 - lisse(f2 - f1, 0.012, 0.050)) * lisse(t.fbm(0.05, 3, 5), -0.2, 0.3)
    c = c * (1 - 0.30 * cr)[..., None]
    ecl = lisse(0.0022 + 0.0075 * np.maximum(t.fbm(0.028, 3, 6), 0) ** 1.4 * 2.0 - b, 0.0, 0.0010)
    c = mele(c, coul(0.300, 0.140, 0.070) * (1 + 0.3 * t.fbm(0.006, 3, 7))[..., None], ecl)
    relief -= 0.0013 * ecl
    o = creux(relief, t.densite)
    return Champs(relief, mele(c, CRASSE, np.clip(0.6 * (1 - o), 0, 0.6)), mele(0.16 + 0.10 * cr, 0.88, ecl), 0.0, 0.0, o)


def cire(t: Toile, graine: int) -> Champs:
    """Cire d'ambre des chandelles : lisse, laiteuse, avec les plis de ce qui a coulé."""
    fil = t.fbm((0.018, 0.10), 3, 1)
    relief = 0.0007 * fil + 0.0002 * t.fbm(0.006, 3, 2)
    c = mele(coul(0.480, 0.205, 0.052), coul(0.780, 0.470, 0.175), np.clip(0.55 + 0.45 * fil + 0.35 * t.fbm(0.05, 3, 3), 0, 1))
    return Champs(relief, c * (1 - 0.35 * lisse(t.fbm(0.018, 3, 4), 0.35, 0.65))[..., None], np.clip(0.34 + 0.10 * fil, 0.22, 0.6), 0.0, 0.06, creux(relief, t.densite))


def ecorce(t: Toile, graine: int) -> Champs:
    """Écorce des bottes de défense : des plaques longues, crevassées, encore fibreuses."""
    f1, f2, ident = t.cellules((0.070, 0.016), 1, 0.95, x=t.x + 0.02 * t.fbm(0.05, 2, 2))
    cre = 1 - lisse((f2 - f1) * 0.016, 0.0004, 0.0032)
    fib = t.fbm((0.09, 0.0016), 3, 3)
    relief = 0.0030 * (1 - cre) * (0.7 + 0.5 * ident) + 0.0005 * fib
    c = mele(coul(0.062, 0.034, 0.018), coul(0.180, 0.112, 0.064), np.clip(0.42 + 0.35 * (ident - 0.5) + 0.40 * fib + 0.2 * t.fbm(0.10, 3, 4), 0, 1))
    o = creux(relief, t.densite)
    return Champs(relief, mele(c, CRASSE, np.clip(0.9 * cre + 0.3 * (1 - o), 0, 0.92)), 0.90 + 0 * o, 0.0, 0.0, o)


def osier(t: Toile, graine: int, brin=0.0085) -> Champs:
    """Vannerie : des brins qui passent devant et derrière des montants réguliers."""
    n = 2 * round(t.l / 0.052 / 2)
    m = max(4, round(t.largeur / brin))
    a, b = t.x / t.l * n, t.y / t.largeur * m + 0.10 * t.fbm((0.10, 0.02), 2, 1)
    j = np.floor(b)
    fb = b - j - 0.5
    phase = np.where(j % 2 == 0, 1.0, -1.0)
    onde = np.sin(np.pi * a) * phase
    brin_h = np.sqrt(np.clip(1 - (2.02 * fb) ** 2, 0, 1)) * (0.55 + 0.45 * onde)
    mont = np.sqrt(np.clip(1 - ((1 - np.abs((a - 0.5) % 1.0 * 2 - 1)) / 0.34 - 0) ** 2, 0, 1)) * 0.52
    h = np.maximum(brin_h, mont)
    relief = 0.0040 * h + 0.0003 * t.fbm((0.05, 0.0014), 3, 2)
    r = np.random.default_rng(graine).normal(0, 1, 4 * m + 8).astype(np.float32)
    ident = r[(j.astype(int) % len(r))]
    c = mele(coul(0.110, 0.062, 0.028), coul(0.330, 0.215, 0.105), np.clip(0.45 + 0.35 * h + 0.13 * ident + 0.30 * t.fbm((0.06, 0.0016), 3, 3), 0, 1))
    c = c * (1 + 0.25 * t.fbm((0.30, 0.10), 3, 4))[..., None]
    o = creux(relief, t.densite, (0.0015, 0.004, 0.010))
    c = mele(c, coul(0.018, 0.012, 0.008), np.clip(1.15 * (1 - o) + 0.75 * (h < 0.12), 0, 0.95))
    return Champs(relief, c, np.clip(0.62 + 0.10 * t.fbm(0.03, 3, 5), 0.4, 0.9), 0.0, 0.0, o)


def liege(t: Toile, graine: int) -> Champs:
    """Liège des flotteurs : une chair rousse et tendre, ses couches d'écorce, ses pores noirs d'un à trois millimètres, tous couchés dans le même sens."""
    mie, large = t.fbm(0.0050, 2, 1), t.fbm(0.050, 3, 2)
    y = t.y + 0.0022 * t.fbm((0.09, 0.03), 3, 3)
    couche = t.cretes((0.30, 0.0085), 2, 4, y=y)
    f1, _, ident = t.cellules((0.0170, 0.0080), 5, 0.95)
    g1, _, id2 = t.cellules((0.0085, 0.0048), 6, 0.95)
    pore = np.maximum((ident > 0.55) * (1 - lisse(f1 + 0.05 * mie, 0.14, 0.24)), (id2 > 0.66) * (1 - lisse(g1 + 0.05 * mie, 0.16, 0.28)))
    fente = lisse(t.cretes((0.085, 0.020), 3, 7, y=y), 0.90, 0.985) * lisse(large, -0.1, 0.5)
    relief = 0.00032 * mie + 0.0006 * t.fbm(0.028, 3, 8) + 0.00016 * couche - 0.0014 * pore - 0.0012 * fente
    o = creux(relief, t.densite, (0.001, 0.003, 0.008))
    c = mele(coul(0.175, 0.090, 0.041), coul(0.420, 0.262, 0.138), np.clip(0.58 + 0.24 * mie + 0.34 * large - 0.26 * lisse(couche, 0.45, 0.95), 0, 1))
    c = mele(c, coul(0.455, 0.405, 0.325), 0.30 * lisse(t.fbm(0.075, 4, 9) + 0.3 * mie, 0.15, 0.70))          # blanchi par le sel
    c = mele(c, coul(0.026, 0.013, 0.007), np.clip(0.94 * pore + 0.80 * fente, 0, 0.96))
    return Champs(relief, c, np.clip(0.90 + 0.04 * mie, 0.8, 0.98), 0.0, 0.0, o)


def sel(t: Toile, graine: int) -> Champs:
    """Gros sel de quai : des grains gris et blancs, à facettes, tassés par l'humidité."""
    f1, f2, ident = t.cellules(0.0042, 1, 0.95)
    g1, g2, id2 = t.cellules(0.0021, 2, 0.95)
    gros = ident > 0.45
    pan = t.fbm(0.0030, 2, 3)
    relief = np.where(gros, 0.0019 * np.sqrt(np.clip(1 - 1.5 * f1 ** 2, 0, 1)) + 0.0005 * pan, 0.0009 * np.sqrt(np.clip(1 - 1.4 * g1 ** 2, 0, 1)))
    relief = relief + 0.0022 * t.fbm(0.045, 3, 4)
    o = creux(relief, t.densite, (0.0008, 0.0022, 0.0060))
    c = mele(coul(0.330, 0.315, 0.290), coul(0.780, 0.765, 0.735), np.clip(0.55 + 0.6 * np.where(gros, ident - 0.7, id2 - 0.5) + 0.35 * pan, 0, 1))
    c = mele(c, coul(0.250, 0.225, 0.185), 0.45 * lisse(t.fbm(0.05, 4, 6), 0.05, 0.6))
    c = c * (0.55 + 0.45 * o)[..., None]
    return Champs(relief, c, np.clip(0.42 + 0.30 * (1 - o) + 0.12 * pan, 0.2, 0.95), 0.0, 0.0, o)


def frise_vagues(t: Toile):
    """Hauteur d'une frise taillée : neuf vagues en relief sur un fond creusé, deux plates-bandes, un trou de trépan sous chaque crête."""
    from .metal import vagues
    b = bord_de(t)
    m = flou(vagues(t, 9, 0.022, t.largeur - 0.022, 0.0090), 0.0022 * t.densite)
    fond = lisse(b, 0.0085, 0.0125)
    r = -0.0080 * fond + 0.0085 * np.clip(1.5 * m, 0, 1) ** 0.8 * fond
    p = t.l / 9
    d = np.hypot((t.x / p - np.floor(t.x / p) - 0.12) * p, t.y - 0.034)
    r -= 0.0050 * (1 - lisse(d, 0.0025, 0.0045))
    return r + 0.0008 * fond * (1 - m) * t.fbm(0.010, 3, 201)
