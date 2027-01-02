"""Les métaux d'Oréa : cuivre qui verdit au sel, fer noirci, et leurs marques de main."""
from __future__ import annotations

import numpy as np

from .bruits import Toile, lisse, mele
from .peinture import coul, creux, flou, saillie
from .planche import Champs, bord_de

CUIVRE_S, CUIVRE_C, CUIVRE_V = coul(0.105, 0.058, 0.031), coul(0.325, 0.188, 0.098), coul(0.600, 0.390, 0.220)          # un vieux bronze, brun et terne, clair où l'on touche
VERT_S, VERT_C = coul(0.050, 0.135, 0.105), coul(0.165, 0.330, 0.255)
FER_S, FER_C, ACIER = coul(0.050, 0.050, 0.054), coul(0.125, 0.121, 0.118), coul(0.500, 0.490, 0.475)
ROUILLE_S, ROUILLE_C, CRASSE = coul(0.058, 0.025, 0.013), coul(0.215, 0.093, 0.040), coul(0.014, 0.011, 0.009)


def martele(t: Toile, motif=0.022, creuse=0.0009, graine=1):
    """Coups de marteau : des coups ronds, serrés, jamais alignés."""
    f1, f2, ident = t.cellules(motif, graine, 0.95)
    return flou(creuse * (1.2 * np.minimum(f1, 0.8) ** 2 + 0.35 * ident), 0.0011 * t.densite, t.ferme_v)


def rayures(t: Toile, n: int, graine: int, prof=0.00012, longueur=(0.02, 0.16)):
    """Rayures fines dans tous les sens, en creux."""
    import cv2
    r = np.random.default_rng(graine)
    im = np.zeros(t.y.shape, np.float32)
    d, x0, y0 = t.densite, float(t.x[0, 0]), float(t.y[0, 0])
    for _ in range(n):
        a, l = r.normal(0, 0.7), r.uniform(*longueur)
        px, py = r.uniform(0, t.l), r.uniform(0, t.h)
        q = np.array([[px + s * l * np.cos(a), py + s * l * np.sin(a) + 0.06 * l * s * s * r.uniform(-1, 1)] for s in np.linspace(-0.5, 0.5, 7)])
        for dec in ((0, 1, -1) if t.l > 0.6 else (0,)):
            p = ((q + [dec * t.l - x0, -y0]) * d * 8).round().astype(np.int32)
            cv2.polylines(im, [p.reshape(-1, 1, 2)], False, float(r.uniform(0.3, 1)), 1, cv2.LINE_AA, 3)
    return prof * im, im


def cuivre(t: Toile, relief, graine: int, patine=0.5, poli=0.5, bord=None) -> Champs:
    """Teinte le relief en cuivre : brun chaud, vert-de-gris au fond des creux, rose vif là où l'on touche.

    Les grandes plaques de vert-de-gris ne sont pas peintes ici : la matière du jeu les pose dans l'espace de l'objet, pour
    que la même tache ne revienne jamais deux fois sur une pièce.
    """
    rel_r, ray = rayures(t, int(260 * t.l * t.h * 8), graine + 3)
    grain = t.fbm(0.0040, 3, 61)
    relief = relief - rel_r + 0.00005 * grain
    o, haut = creux(relief, t.densite, ferme_v=t.ferme_v), saillie(relief, t.densite, 0.0035, t.ferme_v)
    n = t.fbm((0.13, 0.05), 4, 62)
    c = mele(CUIVRE_S, CUIVRE_C, np.clip(0.44 + 0.55 * n + 0.18 * grain, 0, 1))
    rug = 0.46 - 0.07 * n + 0.05 * grain
    base = 0.26 * t.fbm((0.16, 0.07), 5, 63, 0.58) + 0.30 * t.fbm(0.018, 4, 68) + 1.25 * (1 - o) - 0.70 * haut + 0.10 * grain
    if bord is not None:
        base = base + 0.22 * lisse(bord, 0.012, 0.001)
    p = lisse(base, 0.86 - 0.95 * patine, 1.18 - 0.95 * patine)
    lisere = np.clip(4 * p * (1 - p), 0, 1)
    c = mele(c, coul(0.045, 0.026, 0.017), 0.75 * lisere)
    vert = mele(VERT_S, VERT_C, np.clip(0.45 + 0.55 * t.fbm(0.012, 4, 64) + 0.30 * t.fbm((0.10, 0.05), 3, 65), 0, 1))
    c = mele(c, vert, p)
    relief = relief + 0.00012 * p * (1 + t.fbm(0.0035, 3, 66))
    rug = mele(rug, 0.86, p)
    metal = 1.0 - 0.94 * p
    v = np.clip(haut * lisse(t.fbm((0.10, 0.04), 3, 67), -0.35, 0.30), 0, 1) * poli
    v = np.maximum(v, 0.5 * ray * poli * (1 - p))
    c, rug, metal = mele(c, CUIVRE_V, v), mele(rug, 0.27, v), mele(metal, 1.0, v)
    c = mele(c, CRASSE, np.clip(0.75 * (1 - o) ** 1.6, 0, 0.8))
    return Champs(relief, c, np.clip(rug, 0.2, 0.95), np.clip(metal, 0, 1), 0.0, o)


def fer(t: Toile, relief, graine: int, rouille=0.45, poli=0.4, bord=None) -> Champs:
    """Fer forgé : calamine bleu-noir, rouille qui part des creux et des bords, arêtes blanchies."""
    rel_r, ray = rayures(t, int(200 * t.l * t.h * 8), graine + 3)
    grain = t.fbm(0.0035, 3, 61)
    piq = lisse(t.fbm(0.0075, 3, 60), 0.18, 0.42)
    relief = relief - rel_r - 0.00022 * piq + 0.00006 * grain
    o, haut = creux(relief, t.densite, ferme_v=t.ferme_v), saillie(relief, t.densite, 0.0035, t.ferme_v)
    n = t.fbm((0.11, 0.05), 4, 62)
    c = mele(FER_S, FER_C, np.clip(0.38 + 0.5 * n + 0.15 * grain, 0, 1))
    rug, metal = 0.50 + 0.05 * grain, np.full_like(o, 0.88)
    base = 0.26 * t.fbm((0.15, 0.07), 5, 63, 0.6) + 0.30 * t.fbm(0.016, 4, 68) + 1.15 * (1 - o) - 0.5 * haut + 0.25 * piq
    if bord is not None:
        base = base + 0.20 * lisse(bord, 0.010, 0.001)
    p = lisse(base, 0.88 - 0.95 * rouille, 1.26 - 0.95 * rouille)
    c = mele(c, mele(ROUILLE_S, ROUILLE_C, np.clip(0.42 + 0.7 * t.fbm(0.010, 4, 64), 0, 1)), p)
    relief = relief + 0.00016 * p * (1 + t.fbm(0.003, 3, 66))
    rug, metal = mele(rug, 0.90, p), mele(metal, 0.12, p)
    v = np.clip(haut * lisse(t.fbm((0.10, 0.04), 3, 67), -0.3, 0.35), 0, 1) * poli
    v = np.maximum(v, 0.4 * ray * poli * (1 - p))
    c, rug, metal = mele(c, ACIER * 0.72, v), mele(rug, 0.30, v), mele(metal, 1.0, v)
    c = mele(c, CRASSE, np.clip(0.75 * (1 - o) ** 1.5, 0, 0.8))
    return Champs(relief, c, np.clip(rug, 0.2, 0.96), np.clip(metal, 0, 1), 0.0, o)


def feuillard(t: Toile, graine: int, sorte="cuivre", usure=0.5) -> Champs:
    """Cerclage : une bande martelée, deux bords roulés, une ligne de strate gravée qui s'interrompt."""
    b = bord_de(t)
    h = t.largeur
    relief = martele(t, 0.018, 0.0007, graine) + 0.0016 * np.exp(-((b - 0.0030) / 0.0024) ** 2)
    trait = t.y - h * (0.36 + 0.02 * t.fbm((0.4, 1.0), 2, 7))
    vit = lisse(t.fbm((0.55, 1.0), 2, 8), -0.16, -0.10)            # motif interrompu : la ligne s'arrête et reprend
    relief -= 0.0009 * np.exp(-(trait / 0.0011) ** 2) * vit
    relief -= 0.0007 * np.exp(-((t.y - h * 0.47) / 0.0008) ** 2) * lisse(t.fbm((0.55, 1.0), 2, 8), 0.05, 0.10)
    relief -= 0.0012 * lisse(0.0012 + 0.0022 * t.fbm((0.03, 0.03), 3, 9) - b, 0, 0.0015)
    return (cuivre if sorte == "cuivre" else fer)(t, relief, graine, 0.5 if sorte == "cuivre" else 0.45, usure, b)


def jonc(t: Toile, graine: int, sorte="cuivre", usure=0.6) -> Champs:
    """Tour d'une tige, d'un anneau ou d'un crochet."""
    relief = martele(t, 0.014, 0.0005, graine) + 0.0004 * t.fbm((0.10, 0.02), 3, 5)
    return (cuivre if sorte == "cuivre" else fer)(t, relief, graine, 0.42 if sorte == "cuivre" else 0.40, usure)


def tole(t: Toile, graine: int, sorte="cuivre", usure=0.45) -> Champs:
    """Plaque battue, pour les capuchons, les vasques et les plaques de fixation."""
    if sorte != "cuivre":                                            # plaque de forge, presque plane, huilée : la rouille vient des années (`usure`), pas de la planche
        return fer(t, martele(t, 0.034, 0.0006, graine) + 0.0006 * t.fbm(0.16, 3, 5), graine, 0.12, usure)
    return cuivre(t, martele(t, 0.030, 0.0014, graine) + 0.0008 * t.fbm(0.16, 3, 5), graine, 0.55, usure)


def noirci(t: Toile, graine: int, usure=0.55) -> Champs:
    """Bronze battu, passé à l'huile et au feu : presque noir, il ne redevient jaune que là où l'on y touche."""
    rel_r, ray = rayures(t, int(1800 * t.l * t.h), graine + 7, 0.00010)
    relief = martele(t, 0.017, 0.0011, graine) + 0.0005 * t.fbm(0.12, 3, 5) - rel_r
    o, haut = creux(relief, t.densite, (0.0015, 0.005, 0.012), t.ferme_v), saillie(relief, t.densite, 0.004, t.ferme_v)
    n1, n2 = t.fbm(0.11, 4, 1), t.fbm(0.013, 3, 2)
    c = mele(coul(0.036, 0.031, 0.026), coul(0.112, 0.090, 0.070), np.clip(0.42 + 0.30 * n1 + 0.16 * n2 + 0.45 * haut, 0, 1))
    nu = lisse(0.75 * haut + 0.28 * n1 + 0.20 * n2 + 0.35 * ray, 0.55 - 0.42 * usure, 1.05 - 0.42 * usure)             # les bosses ont pris les doigts
    c = mele(c, coul(0.255, 0.182, 0.118), 0.45 * nu)
    suie = np.clip(lisse(t.fbm((0.16, 0.10), 4, 3), 0.10, 0.65) + 0.8 * (1 - o), 0, 1)
    c = mele(c, coul(0.012, 0.011, 0.010), 0.70 * suie)
    rug = np.clip(0.46 - 0.10 * nu + 0.30 * suie + 0.06 * n2, 0.28, 0.92)
    return Champs(relief, c, rug, np.clip(0.52 + 0.38 * nu - 0.40 * suie, 0, 1), 0.0, o)                  # une patine couvre le métal : à demi mate, elle garde sa couleur à l'ombre


def fonte(t: Toile, graine: int, sorte="cuivre", usure=0.7) -> Champs:
    """Bronze coulé au sable : grain, soufflures, et de longs polis là où passent les cordes."""
    f1, _, ident = t.cellules(0.021, 21)
    f1 = f1 * (1 + 0.5 * t.fbm(0.006, 2, 22))
    souffle = lisse(0.75 * (ident - 0.72) - f1, -0.02, 0.10) * (ident > 0.74)
    relief = 0.00022 * t.fbm(0.0030, 3, 5) + 0.0010 * t.fbm(0.09, 4, 6) - 0.0014 * souffle
    return (cuivre if sorte == "cuivre" else fer)(t, relief, graine, 0.50 if sorte == "cuivre" else 0.45, usure)


def tete(t: Toile, graine: int, sorte="cuivre") -> Champs:
    """Tête de clou ou de rivet vue de face : facettes de forge, bourrelet, ombre au pied."""
    x, y = t.x - t.longueur / 2, t.y - t.largeur / 2
    r, a = np.hypot(x, y) / (t.longueur / 2), np.arctan2(y, x)
    k = np.cos((a + graine) * 1.0 % (2 * np.pi / 5) - np.pi / 5)
    relief = 0.0010 * (1 - np.clip(r * k, 0, 1) ** 2) + 0.0004 * t.fbm(0.008, 3, 5) - 0.0018 * lisse(r, 0.90, 1.02)
    return (cuivre if sorte == "cuivre" else fer)(t, relief, graine, 0.35, 0.8)


def tete_rongee(t: Toile, graine: int) -> Champs:
    """Tête d'un clou de pont : la rouille l'a feuilletée et piquée, les semelles en ont bruni le sommet."""
    x, y = t.x - t.longueur / 2, t.y - t.largeur / 2
    r, a = np.hypot(x, y) / (t.longueur / 2), np.arctan2(y, x)
    k = np.cos((a + graine) % (2 * np.pi / 5) - np.pi / 5)
    lame = lisse(t.fbm(0.0060, 3, 5), -0.12, 0.02)                                       # une écaille de rouille soulevée, son bord net
    trou = lisse(t.fbm(0.0022, 2, 9), 0.22, 0.55)
    relief = 0.0009 * (1 - np.clip(r * k, 0, 1) ** 2) + 0.00022 * lame - 0.00030 * trou + 0.00005 * t.fbm(0.0009, 2, 7) - 0.0018 * lisse(r, 0.90, 1.02)
    o = creux(relief, t.densite)
    c = mele(coul(0.030, 0.017, 0.011), coul(0.088, 0.042, 0.021), np.clip(0.42 + 0.55 * t.fbm(0.0050, 4, 11), 0, 1))
    c = mele(c, coul(0.158, 0.070, 0.030), 0.55 * (1 - lame) * lisse(t.fbm(0.0030, 3, 12), -0.1, 0.5))
    brun = lisse(0.62 - r + 0.25 * t.fbm(0.0060, 3, 13), 0, 0.35) * (1 - trou)
    c = mele(c, coul(0.046, 0.034, 0.027), 0.70 * brun)
    c = mele(c, CRASSE, np.clip(0.8 * (1 - o) ** 1.4, 0, 0.85))
    return Champs(relief, c, np.clip(0.88 - 0.38 * brun + 0.05 * t.fbm(0.0015, 2, 14), 0.3, 0.96), 0.30 * brun, 0.0, o)


def anneau_rompu(x, y, r):
    """L'emblème d'Oréa : un anneau rompu, à demi noyé sous trois lignes de marée qui se décalent. Rend une hauteur de 0 à 1."""
    d, a = np.hypot(x, y), np.arctan2(y, x)
    largeur = 0.115 * r * (1 + 0.35 * np.sin(a - 0.6))              # anneau asymétrique : plus lourd d'un côté
    rayon = 0.66 * r
    anneau = 1 - lisse(np.abs(d - rayon), largeur * 0.72, largeur)
    rupture = 1 - lisse(np.abs((a - 0.95 + np.pi) % (2 * np.pi) - np.pi), 0.20, 0.26)
    anneau = anneau * (1 - rupture) * lisse(y, -0.02 * r, 0.03 * r)     # la moitié basse est sous l'eau (y vers le haut)
    m = anneau
    for k, (yy, x0, x1) in enumerate(((-0.13, -0.80, 0.52), (-0.36, -0.52, 0.78), (-0.59, -0.62, 0.36))):
        onde = yy * r + 0.045 * r * np.sin(x / r * 7.2 + 1.3 * k)
        l = 0.052 * r * np.sqrt(np.clip(1 - ((x / r - (x0 + x1) / 2) / ((x1 - x0) / 2)) ** 2, 0, 1)) + 1e-6
        m = np.maximum(m, (1 - lisse(np.abs(y - onde), l * 0.75, l * 1.05)) * (l > 0.006 * r))
    return m


def embleme(t: Toile, graine: int, sorte="cuivre") -> Champs:
    """Disque frappé à l'emblème, bord cordé et ébréché."""
    x, y = t.x - t.longueur / 2, -(t.y - t.largeur / 2)
    R = min(t.longueur, t.largeur) / 2
    d, a = np.hypot(x, y), np.arctan2(y, x)
    m = flou(anneau_rompu(x, y, 0.86 * R).astype(np.float32), 0.0009 * t.densite)
    relief = martele(t, 0.020, 0.0008, graine) + 0.0034 * m + 0.0030 * np.exp(-((d - 0.945 * R) / (0.032 * R)) ** 2) * (1 + 0.18 * np.sin(46 * a))
    relief -= 0.004 * lisse(d, 0.99 * R, 1.01 * R)
    ch = cuivre(t, relief, graine, 0.62, 0.8)
    dore = np.clip(m * 0.85, 0, 1) * lisse(t.fbm(0.03, 4, 77), -0.55, -0.15)
    ch.couleur = mele(ch.couleur, coul(0.78, 0.46, 0.15), dore)
    ch.rugosite, ch.metal = mele(ch.rugosite, 0.34, dore), mele(ch.metal, 1.0, dore)
    return ch


def ecaille_battue(t: Toile, graine: int, patine=0.6, usure=0.55) -> Champs:
    """Capuchon en écaille de cuivre : anneaux de croissance décentrés, comme sur une plaque de carapace."""
    x, y = t.x - t.longueur / 2, t.y - t.largeur / 2
    R = min(t.longueur, t.largeur) / 2
    cx, cy = 0.20 * R * np.cos(graine * 1.7), 0.20 * R * np.sin(graine * 1.7)
    a = np.arctan2(y - cy, x - cx)
    d = np.hypot(x - cx, y - cy) * (1 + 0.075 * np.cos(6 * a + graine)) / R
    d = np.maximum(d + 0.020 * t.fbm(0.06, 3, 3), 0)
    ph = 8.5 * d ** 1.15
    f = ph - np.floor(ph)
    marche = lisse(f, 0.0, 0.14) * (1 - 0.55 * lisse(f, 0.2, 1.0))
    ray = np.sin(a * 17 + 3 * t.fbm(0.05, 2, 4)) * lisse(d, 0.25, 0.8)
    relief = 0.0019 * marche + 0.00035 * ray + martele(t, 0.024, 0.0006, graine) + 0.0022 * np.exp(-((np.hypot(x, y) / R - 0.95) / 0.04) ** 2)
    return cuivre(t, relief, graine, patine, usure)


# ------------------------------------------------------------------------------------------------ ornements

def vagues(t: Toile, n: int, y0: float, y1: float, gras: float, sens=1):
    """Frise de vagues qui s'enroulent, `n` par longueur de bande : la marée, comme les dinandiers d'Oréa la dessinent. Masque 0..1."""
    import cv2
    im, p, H = np.zeros(t.y.shape, np.uint8), t.l / n, y1 - y0
    o = np.array([float(t.x[0, 0]), float(t.y[0, 0])])
    for k in range(-2, n + 2):
        cx, cy, r0 = (k + 0.60) * p, y0 + 0.44 * H, 0.42 * H
        s = np.linspace(0, 1, 16)
        dos = np.column_stack([cx - 0.92 * p * (1 - s), y1 - (y1 - cy + r0) * np.sin(0.5 * np.pi * s) ** 1.7])
        a = np.linspace(0, 1, 34)[1:]
        th = np.radians(-90 + 450 * a)
        boucle = np.column_stack([cx + r0 * (1 - 0.80 * a) * np.cos(th), cy + r0 * (1 - 0.80 * a) * np.sin(th)])
        q = np.concatenate([dos, boucle])
        if sens < 0:
            q[:, 0] = t.l - q[:, 0]
        cv2.polylines(im, [((q - o) * t.densite * 16).round().astype(np.int32).reshape(-1, 1, 2)], False, 255, max(1, round(gras * t.densite)), cv2.LINE_AA, 4)
    return im.astype(np.float32) / 255


def perles(t: Toile, n: int, y: float, r: float):
    """Rang de perles rondes, `n` par longueur de bande. Hauteur 0..1."""
    p = t.l / n
    d = np.hypot((t.x / p - np.floor(t.x / p) - 0.5) * p, t.y - y)
    return np.sqrt(np.clip(1 - (d / r) ** 2, 0, 1))


def frise(t: Toile, graine: int, dessin="vagues", usure=0.75) -> Champs:
    """Bande de cuivre repoussé : des vagues et des perles, ou des godrons obliques comme une corde."""
    b, h = bord_de(t), t.largeur
    relief = martele(t, 0.012, 0.0004, graine) + 0.0021 * np.exp(-((b - 0.0032) / 0.0021) ** 2)
    if dessin == "vagues":
        m = vagues(t, 26, 0.0100, h - 0.0130, 0.0032)
        relief += 0.0030 * flou(m, 0.0008 * t.densite) ** 0.8 - 0.0008 * flou(m, 0.0035 * t.densite)
        relief += 0.0019 * perles(t, 156, h - 0.0085, 0.0030)
        fond = (1 - m) * lisse(b, 0.0060, 0.0085)
        pointe = t.cellules(0.0032, 5, 0.75)[0]                    # fond maté au poinçon, comme sur l'argenterie de bord
        relief -= 0.0006 * fond * lisse(pointe, 0.42, 0.10)
    else:
        p = t.l / 100
        ph = (t.x + 0.85 * t.y) / p
        relief += 0.0028 * np.abs(np.sin(np.pi * ph)) ** 0.75 * lisse(b, 0.0050, 0.0075)
    relief -= 0.0010 * lisse(t.fbm((0.05, 0.03), 4, 9), 0.36, 0.52)     # coups et creux des années
    return cuivre(t, relief, graine, 0.50, usure, b)


def medaillon(t: Toile, graine: int) -> Champs:
    """La tortue qui porte la ville, vue d'en haut, dans un cercle de treize perles."""
    R = t.longueur / 2
    x, y = (t.x - R) / R, (t.y - R) / R
    r = np.hypot(x, y)
    def ovale(cx, cy, a, b, tourne=0.0):
        c, s = np.cos(tourne), np.sin(tourne)
        u, v = (x - cx) * c + (y - cy) * s, -(x - cx) * s + (y - cy) * c
        return np.sqrt(np.clip(1 - (u / a) ** 2 - (v / b) ** 2, 0, 1))
    dos = ovale(0, 0.04, 0.40, 0.48)
    membres = np.maximum.reduce([ovale(0, -0.55, 0.13, 0.19), ovale(-0.40, -0.30, 0.13, 0.32, -0.75), ovale(0.40, -0.30, 0.13, 0.32, 0.75), ovale(-0.34, 0.42, 0.10, 0.22, 0.65), ovale(0.34, 0.42, 0.10, 0.22, -0.65), ovale(0, 0.60, 0.05, 0.13)])
    relief = R * (0.10 * dos + 0.05 * membres * (dos <= 0))
    # écailles de la carapace : cinq au milieu, une couronne autour
    c = [(0, -0.24), (0, 0.04), (0, 0.32)] + [(sx * 0.24, sy) for sx in (-1, 1) for sy in (-0.16, 0.10, 0.36)]
    d = np.sort(np.stack([np.hypot(x - a, (y - b) * 0.92) for a, b in c]), 0)
    relief -= R * 0.028 * lisse(d[1] - d[0], 0.030, 0.004) * (dos > 0.12)
    relief += R * 0.040 * np.exp(-((r - 0.93) / 0.035) ** 2)
    a = np.arctan2(y, x)
    k = np.round(a / (2 * np.pi / 13))
    relief += R * 0.045 * np.sqrt(np.clip(1 - (np.hypot(x - 0.80 * np.cos(k * 2 * np.pi / 13), y - 0.80 * np.sin(k * 2 * np.pi / 13)) / 0.052) ** 2, 0, 1))
    relief += martele(t, 0.010, 0.0003, graine)
    pointe = t.cellules(0.0028, 5, 0.75)[0]
    relief -= 0.0005 * (np.maximum(dos, membres) <= 0) * (r < 0.88) * lisse(pointe, 0.42, 0.10)
    return cuivre(t, flou(relief, 0.0004 * t.densite), graine, 0.48, 0.85, (1 - r) * R)


def plaque(t: Toile, graine: int, lignes=()) -> Champs:
    """Plaque gravée au burin : des noms, usés par les mains qui passent dessus."""
    from .vivant import ecrit
    from .dessins import Trait
    d = Trait(t, graine)
    for texte, x, y, corps in lignes:
        ecrit(d, texte, x, y, corps, gras=0.075 * corps, tremble=0.0004, vacille=0.015)
    m = d.im.astype(np.float32) / 255
    b = bord_de(t)
    b = np.minimum(b, np.minimum(t.x, t.longueur - t.x))
    relief = martele(t, 0.020, 0.0004, graine) + 0.0016 * np.exp(-((b - 0.0045) / 0.0022) ** 2) - 0.0013 * flou(m, 0.0005 * t.densite)
    c = cuivre(t, relief, graine, 0.40, 0.7, b)
    return Champs(c.relief, mele(c.couleur, CRASSE, 0.80 * m), np.clip(mele(c.rugosite, 0.9, 0.7 * m), 0.2, 0.95), np.clip(mele(c.metal, 0.2, 0.7 * m), 0, 1), 0.0, np.minimum(c.ombre, 1 - 0.5 * m))
