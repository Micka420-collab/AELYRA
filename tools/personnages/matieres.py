"""Peinture des matières : à partir du relief, de l'orientation et de l'occlusion, jamais d'une photo.

Chaque fonction reçoit un `Contexte` (un point par pixel) et renvoie couleur linéaire, rugosité, métal et
un quatrième canal : température de la braise (0..1), ou part de peinture teintable pour le casque.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .bruits import cretes, fbm, lisse


@dataclass
class Contexte:
    P: np.ndarray
    N: np.ndarray
    ao: np.ndarray
    vif: np.ndarray        # arêtes saillantes, 0..1
    creux: np.ndarray      # creux fins, 0..1
    bosse: np.ndarray      # courbure large signée
    m: dict
    zone: np.ndarray
    graine: int = 0

    def __post_init__(self):
        self.n = len(self.P)
        self.haut = self.N[:, 2]

    def __getitem__(self, k):
        x = self.m.get(k)
        return np.zeros(self.n) if x is None else x

    def bruit(self, echelle, octaves=3, graine=0, etire=None):
        p = self.P if etire is None else self.P * np.asarray(etire, float)
        return fbm(p, echelle, octaves, self.graine + graine)

    def rides(self, echelle, octaves=3, graine=0, etire=None):
        p = self.P if etire is None else self.P * np.asarray(etire, float)
        return cretes(p, echelle, octaves, self.graine + graine)


class Couche:
    """Empile des couches de matière : chaque appel recouvre la précédente selon un masque."""

    def __init__(self, c: Contexte, couleur, rugosite, metal):
        self.c = c
        self.base = np.broadcast_to(np.asarray(couleur, float), (c.n, 3)).copy()
        self.rug = np.broadcast_to(np.asarray(rugosite, float), (c.n,)).copy()
        self.metal = np.broadcast_to(np.asarray(metal, float), (c.n,)).copy()
        self.alpha = np.zeros(c.n)

    def pose(self, masque, couleur=None, rugosite=None, metal=None):
        k = np.clip(masque, 0, 1)
        if couleur is not None:
            self.base += (np.asarray(couleur, float) - self.base) * k[:, None]
        if rugosite is not None:
            self.rug += (rugosite - self.rug) * k
        if metal is not None:
            self.metal += (metal - self.metal) * k
        return self

    def multiplie(self, k):
        self.base *= np.asarray(k)[:, None]
        return self

    def braise(self, t, noircit=0.92):
        """Braise : la matière noircit et le quatrième canal porte la température."""
        t = np.clip(t, 0, 1)
        self.pose(lisse(t, 0.02, 0.30) * noircit, (0.020, 0.010, 0.007), 0.95, 0.0)
        self.alpha = np.maximum(self.alpha, t)
        return self

    def fini(self):
        return np.clip(self.base, 0.004, 0.92), np.clip(self.rug, 0.12, 1.0), np.clip(self.metal, 0, 1), np.clip(self.alpha, 0, 1)


def melange(a, b, t):
    t = np.clip(t, 0, 1)[:, None]
    return np.asarray(a, float) * (1 - t) + np.asarray(b, float) * t


# ---- couches communes ------------------------------------------------------------------------------------
ACIER = (0.50, 0.49, 0.475)
CENDRE_CLAIRE = (0.36, 0.335, 0.31)


def rouille(c, g=0):
    a = c.bruit(1.1, 4, 31 + g)
    b = c.rides(0.45, 3, 32 + g)
    return melange((0.070, 0.024, 0.010), (0.300, 0.115, 0.038), 0.45 + 0.9 * a + 0.25 * b)


def poussiere(k: Couche, force=1.0, seuil=0.45):
    """Cendre tombée : elle se dépose sur ce qui regarde le ciel et s'accroche dans les creux."""
    c = k.c
    v = 0.5 + 0.7 * c.bruit(4.5, 4, 51) + 0.25 * c.rides(0.8, 3, 52)
    dep = lisse(c.haut + 0.42 * (v - 0.5), seuil, seuil + 0.55) * (0.35 + 0.65 * c.ao)
    dep = np.maximum(dep * (1 - 0.6 * c.vif), 0.40 * c.creux * lisse(c.haut, -0.2, 0.6) * v)
    return k.pose(force * dep, CENDRE_CLAIRE, 0.95, 0.0)


def salit(k: Couche, force=1.0, couleur=(0.014, 0.011, 0.009)):
    """Crasse dans les creux et là où la lumière ne va pas."""
    c = k.c
    g = np.clip(0.75 * c.creux + 0.9 * lisse(c.ao, 0.62, 0.18), 0, 1) * (0.75 + 0.5 * c.bruit(1.5, 3, 61))
    return k.pose(0.80 * force * g, couleur, 0.92, 0.0)


def coulures(k: Couche, points, couleur, longueur=5.0, largeur=0.16, force=0.6):
    """Traînées qui descendent sous des rivets ou des bords rouillés."""
    c = k.c
    if points is None or len(points) == 0:
        return k
    m = np.zeros(c.n)
    rng = np.random.default_rng(c.graine)
    for q in np.asarray(points):
        l = longueur * rng.uniform(0.4, 1.1)
        i = np.nonzero((np.abs(c.P[:, 2] - q[2] + l / 2) < l / 2 + 0.3) & (np.abs(c.P[:, 0] - q[0]) < 1.2) & (np.abs(c.P[:, 1] - q[1]) < 1.6))[0]
        if len(i) == 0:
            continue
        p = c.P[i]
        dz = q[2] - p[:, 2]
        e = np.hypot(p[:, 0] - q[0] - 0.12 * np.sin(dz * 1.7 + q[0]), (p[:, 1] - q[1]) * 0.35)
        m[i] = np.maximum(m[i], np.exp(-(e / (largeur * (1 + 0.25 * dz.clip(0)))) ** 2) * lisse(dz, l, 0.2) * lisse(dz, -0.1, 0.25))
    return k.pose(force * m * (0.7 + 0.6 * c.bruit(0.9, 3, 71)), couleur, 0.9, 0.05)


def revenu(k: Couche, d, force):
    """Couleurs de revenu de l'acier chauffé : paille, brun, pourpre, bleu, selon la distance au feu."""
    c = k.c
    d = d + 0.35 * c.bruit(1.6, 3, 81)
    for a, b, coul in ((0.0, 0.45, (0.10, 0.05, 0.035)), (0.35, 1.0, (0.40, 0.21, 0.06)), (0.9, 1.6, (0.20, 0.055, 0.10)), (1.5, 2.6, (0.045, 0.075, 0.17))):
        k.pose(force * lisse(d, a - 0.25, a + 0.1) * lisse(d, b + 0.35, b - 0.1), coul, 0.42, 0.9)
    return k


# ---- métaux -------------------------------------------------------------------------------------------------
def fer(c: Contexte, rivets=None, clair=1.0) -> Couche:
    voile = c.bruit(9.0, 4, 1)
    pluie = c.bruit(1.6, 4, 2, (1, 1, 0.13))
    grain = c.bruit(0.45, 3, 3)
    k = Couche(c, melange((0.050, 0.050, 0.054), (0.125, 0.121, 0.118), 0.5 + 0.75 * voile + 0.35 * pluie) * clair, 0.50 + 0.16 * voile + 0.12 * grain, 0.88)
    # feuilles de fer : plus on approche du bord, plus la rouille a gagné
    st = c.m.get("strate")
    if st is not None:
        mange = np.clip((1 - st) * (0.85 + 0.7 * c.bruit(2.6, 3, 4)), 0, 1)
        k.pose(0.85 * mange, rouille(c), 0.86, 0.12)
        k.pose(0.62 * c["bord_strate"] * lisse(c.bruit(1.8, 3, 5), -0.15, 0.35), ACIER, 0.36, 1.0)
    # piqûres et plaques de rouille au milieu
    pi = lisse(c.bruit(3.6, 5, 6) + 0.35 * pluie, 0.20, 0.44)
    k.pose(0.62 * pi, rouille(c, 40), 0.88, 0.10)
    coulures(k, rivets, (0.20, 0.075, 0.024))
    salit(k)
    # arêtes et coups : métal nu
    us = c.vif * lisse(c.bruit(1.3, 3, 7), -0.45, 0.20)
    if "d" in c.m:
        us = np.maximum(us, 0.9 * lisse(c["d"] + 0.10 * c.bruit(0.7, 3, 8), 0.20, 0.07) * (c.zone == 0) * lisse(c.bruit(2.2, 3, 9), -0.5, 0.1))
    k.pose(0.85 * us, ACIER, 0.33, 1.0)
    k.pose(0.80 * c["entaille"], (0.56, 0.55, 0.53), 0.30, 1.0)
    k.pose(0.55 * c["rivet"], (0.20, 0.19, 0.185), 0.40, 0.95)
    k.pose(0.75 * c["creux"], (0.016, 0.011, 0.008), 0.92, 0.1)
    cu = c["cuivre"]
    if cu.any():
        cuivre_sur(k, cu, c["gravure"])
    ch = (c.zone == 1).astype(float)
    k.pose(0.65 * ch, melange(rouille(c, 3), ACIER, lisse(c.bruit(0.8, 3, 10), -0.1, 0.35)), 0.55, 0.6)
    k.pose(0.8 * (c.zone == 1) * lisse(c["travers"], 0.35, 0.8), (0.020, 0.014, 0.011), 0.92, 0.2)
    k.pose(0.55 * (c.zone == 2), (0.045, 0.028, 0.020), 0.88, 0.35)
    return k


def cuivre_sur(k: Couche, masque, gravure=0.0):
    c = k.c
    a = c.bruit(1.4, 4, 21)
    brun = melange((0.12, 0.052, 0.026), (0.42, 0.185, 0.082), 0.5 + 0.8 * a)
    k.pose(masque, brun, 0.42 + 0.1 * a, 0.95)
    vert = np.clip(0.95 * np.asarray(gravure) + 0.9 * c.creux + lisse(c.bruit(2.0, 4, 22), 0.08, 0.36), 0, 1)
    k.pose(masque * 0.82 * vert, melange((0.050, 0.135, 0.105), (0.165, 0.330, 0.255), 0.5 + a), 0.86, 0.05)
    k.pose(masque * 0.9 * c.vif * lisse(c.bruit(1.0, 3, 23), -0.3, 0.2), (0.70, 0.37, 0.20), 0.26, 1.0)
    return k


def plastron(c: Contexte, rivets=None) -> Couche:
    k = fer(c, rivets)
    pf, ch, fi = c["pres_fissure"], c["chaleur"], c["fissure"]
    loin = np.sqrt(np.maximum(-np.log(np.clip(pf, 1e-4, 1)), 0)) * 0.9
    f = np.clip(1.4 * ch + 0.35, 0, 1) * lisse(loin, 2.3, 0.6)
    revenu(k, loin, 0.70 * f)
    # suie autour de la brèche
    k.pose(0.55 * lisse(ch, 0.35, 1.0) * (0.6 + 0.6 * c.bruit(2.0, 3, 91)), (0.014, 0.010, 0.009), 0.9, 0.2)
    veine = 0.72 + 0.45 * c.bruit(1.1, 3, 92)
    k.braise(fi * np.clip(0.42 + 0.70 * ch, 0, 1) * veine)
    k.alpha = np.maximum(k.alpha, 0.16 * np.exp(-(loin / 0.30) ** 2) * (1 - fi) * np.clip(ch + 0.3, 0, 1))
    return k


def fer_casque(c: Contexte, rivets=None) -> Couche:
    k = fer(c, rivets, 1.05)
    k.pose(0.45 * c["canal"], (0.040, 0.034, 0.030), 0.72, 0.6)
    k.pose(0.80 * c["arete"] * lisse(c.bruit(1.6, 3, 101), -0.3, 0.3), ACIER, 0.34, 1.0)
    if c["cuivre"].any():
        cuivre_sur(k, c["cuivre"], 0.0)
        k.pose(0.6 * c["rivet"], (0.24, 0.22, 0.20), 0.4, 1.0)
    # là où il porte la main au front, le fer brille
    k.pose(0.88 * c["poli"] * (1 - 0.6 * c["canal"]), (0.62, 0.60, 0.57), 0.20, 1.0)
    # part de peinture : intacte au creux des cannelures, écaillée sur les arêtes, au bord et là où il salue
    e = c.bruit(2.4, 5, 111) + 0.35 * c.rides(0.7, 3, 112)
    peint = lisse(e, 0.42, 0.26)
    peint *= 1 - 0.95 * lisse(c["entaille"], 0.1, 0.5)
    peint *= 1 - 0.85 * c.vif
    peint *= lisse(c["d"] + 0.55 * c.bruit(1.7, 3, 113), 0.25, 0.75)
    peint *= (1 - c["cuivre"]) * (1 - 0.9 * c["poli"]) * (c.zone == 0) * (1 - c["rivet"])
    k.alpha = peint * (0.72 + 0.28 * lisse(c.bruit(5.0, 3, 114), -0.4, 0.4))
    return k


def cuivre(c: Contexte, rivets=None) -> Couche:
    k = Couche(c, (0.2, 0.1, 0.05), 0.5, 0.9)
    cuivre_sur(k, np.ones(c.n), 0.3 * lisse(c.ao, 0.75, 0.3))
    return salit(k, 0.8)


def fer_chaine(c: Contexte, rivets=None) -> Couche:
    a = c.bruit(1.3, 4, 1)
    k = Couche(c, melange((0.055, 0.053, 0.052), (0.15, 0.14, 0.13), 0.5 + a), 0.52, 0.9)
    k.pose(lisse(c.bruit(0.9, 4, 2), -0.05, 0.32), rouille(c), 0.88, 0.12)
    k.pose(0.6 * c["piqure"], (0.030, 0.016, 0.010), 0.92, 0.2)
    # les maillons se frottent bout à bout : l'intérieur des arrondis est poli
    x, y = np.abs(c.P[:, 0]), np.hypot(c.P[:, 1], c.P[:, 2])
    frotte = lisse(x, 1.7, 2.5) * lisse(-c.N[:, 0] * np.sign(c.P[:, 0]), 0.15, 0.7) * lisse(y, 2.0, 1.2)
    k.pose(0.9 * frotte, (0.60, 0.58, 0.56), 0.24, 1.0)
    k.pose(0.55 * lisse(np.abs(c.P[:, 2]), 0.52, 0.68), (0.34, 0.33, 0.32), 0.38, 1.0)
    return salit(k, 0.8)


def fer_lame(c: Contexte, rivets=None) -> Couche:
    a = c.bruit(3.0, 4, 1)
    k = Couche(c, melange((0.060, 0.060, 0.064), (0.17, 0.168, 0.168), 0.5 + a), 0.44 + 0.12 * a, 0.95)
    k.pose(0.55 * lisse(c.bruit(1.6, 5, 2), 0.12, 0.40), rouille(c), 0.86, 0.15)
    k.pose(0.60 * (1 - c["strate"]) * (1 - c["fil"]) * lisse(c.bruit(1.2, 3, 3), -0.3, 0.3), rouille(c, 11), 0.84, 0.15)
    salit(k, 0.7)
    k.pose(0.94 * c["fil"], (0.60, 0.595, 0.58), 0.23 + 0.06 * a, 1.0)
    k.pose(0.80 * c["entaille"], (0.62, 0.61, 0.59), 0.26, 1.0)
    k.pose(0.80 * c.vif, ACIER, 0.30, 1.0)
    loin = np.sqrt(np.maximum(-np.log(np.clip(c["pres_fissure"], 1e-4, 1)), 0)) * 0.8
    revenu(k, loin, 0.75 * lisse(loin, 2.3, 0.6))
    k.braise(c["fissure"] * (0.80 + 0.35 * c.bruit(1.3, 3, 5)))
    k.alpha = np.maximum(k.alpha, 0.14 * np.exp(-(loin / 0.28) ** 2) * (1 - c["fissure"]))
    return k


def lanterne(c: Contexte, rivets=None) -> Couche:
    k = Couche(c, melange((0.05, 0.045, 0.04), (0.13, 0.11, 0.09), 0.5 + c.bruit(1.5, 3, 1)), 0.6, 0.85)
    cuivre_sur(k, 0.75 * lisse(c.bruit(2.4, 3, 2), -0.25, 0.15), 0.25)
    k.pose(0.8 * c.vif, (0.50, 0.33, 0.20), 0.32, 1.0)
    salit(k)
    v = c["verre"]
    k.pose(v, melange((0.010, 0.010, 0.011), (0.060, 0.050, 0.040), 0.4 + c.bruit(1.4, 4, 3)), 0.18 + 0.25 * lisse(c.bruit(1.1, 3, 4), -0.2, 0.3), 0.0)
    k.pose(0.8 * c["fele"], (0.30, 0.30, 0.29), 0.4, 0.0)
    return k


def lime(c: Contexte, rivets=None) -> Couche:
    met = c["metal"]
    bois = melange((0.055, 0.028, 0.014), (0.17, 0.095, 0.045), 0.5 + 0.9 * c.bruit(0.5, 3, 1, (1, 1, 0.2)))
    k = Couche(c, bois, 0.6, 0.0)
    k.pose(met, melange((0.10, 0.098, 0.095), (0.30, 0.29, 0.28), 0.5 + c.bruit(1.2, 3, 2)), 0.42, 0.95)
    k.pose(0.75 * met * c["piqure"], rouille(c), 0.88, 0.1)
    k.pose(0.8 * c.vif * met, ACIER, 0.3, 1.0)
    return salit(k, 0.9)


# ---- cuirs et étoffes -------------------------------------------------------------------------------------------
def cuir(c: Contexte, rivets=None, fonce=(0.040, 0.018, 0.009), clair=(0.125, 0.058, 0.028), usure=(0.27, 0.155, 0.085)) -> Couche:
    a = c.bruit(3.4, 4, 1)
    k = Couche(c, melange(fonce, clair, 0.5 + 0.85 * a + 0.25 * c["rides"]), 0.52 + 0.14 * a, 0.0)
    k.pose(0.55 * lisse(-c["rides"], 0.15, 0.65), np.multiply(fonce, 0.45), 0.72)
    us = np.maximum(c.vif, 0.8 * lisse(c["d"], 0.22, 0.05) * (c.zone == 0)) if "d" in c.m else c.vif
    k.pose(0.70 * us * lisse(c.bruit(1.4, 3, 3), -0.4, 0.2), usure, 0.66)
    k.pose(0.75 * c["couture"], (0.30, 0.235, 0.15), 0.85)
    k.pose(c["clou"], melange((0.13, 0.065, 0.035), (0.42, 0.24, 0.12), 0.5 + c.bruit(0.9, 3, 4)), 0.38, 0.95)
    k.pose(0.8 * c["creux"], (0.010, 0.006, 0.004), 0.9, 0)
    salit(k, 0.9)
    k.pose(0.5 * (c.zone == 1), usure, 0.75)
    return k


def cuir_souple(c, rivets=None):
    k = cuir(c, None, (0.050, 0.026, 0.014), (0.135, 0.074, 0.040), (0.30, 0.19, 0.115))
    return poussiere(k, 0.16, 0.75)


def cuir_botte(c, rivets=None):
    k = cuir(c, None, (0.018, 0.010, 0.006), (0.068, 0.036, 0.020), (0.19, 0.110, 0.064))
    k.pose(0.55 * c["revers_cuir"], (0.135, 0.080, 0.048), 0.78)
    k.pose(0.55 * c["pointe"] * lisse(c.bruit(1.3, 4, 14), -0.2, 0.25), (0.175, 0.115, 0.075), 0.80)
    k.pose(0.9 * c["semelle"], (0.030, 0.020, 0.013), 0.9)
    z = c.P[:, 2] + 3.2 * c.bruit(3.0, 4, 11)
    k.pose(0.75 * lisse(z, 9.0, 1.5) * (0.65 + 0.6 * c.bruit(1.1, 4, 12)), melange((0.050, 0.037, 0.026), (0.135, 0.102, 0.074), 0.5 + c.bruit(1.6, 3, 13)), 0.93)
    return poussiere(k, 0.30, 0.70)


def gambison(c: Contexte, rivets=None) -> Couche:
    a, b = c.bruit(6.0, 4, 1), c.bruit(1.2, 3, 2)
    k = Couche(c, melange((0.110, 0.084, 0.056), (0.300, 0.248, 0.176), 0.42 + 0.85 * a + 0.45 * b + 0.40 * (c["boudin"] - 0.75)), 0.90, 0.0)
    k.multiplie(0.50 + 0.50 * lisse(c["boudin"], 0.05, 0.80))
    k.pose(0.80 * c["couture"], (0.050, 0.035, 0.022), 0.95)
    k.pose(0.75 * c["point"], (0.40, 0.34, 0.24), 0.9)
    # auréoles de sueur, de rouille et de suie
    t = lisse(c.bruit(8.0, 4, 3), 0.06, 0.30)
    k.pose(0.55 * t, (0.090, 0.052, 0.027), 0.92)
    k.pose(0.50 * lisse(c.bruit(3.2, 5, 9, (1, 1, 0.35)), 0.10, 0.34), (0.050, 0.038, 0.028), 0.93)
    # la manche arrachée a brûlé contre le bras de cendre
    br = lisse(np.linalg.norm((c.P - [-33.0, 2.0, 128.0]), axis=1) + 3.5 * c.bruit(3.0, 4, 4), 13.0, 5.0)
    be = c["bord_etoffe"] * (0.75 + 0.6 * c.bruit(2.0, 4, 5))
    k.pose(0.92 * np.maximum(br, lisse(be, 0.10, 0.75)), (0.016, 0.012, 0.010), 0.95)
    lis = lisse(c["d"], 0.34, 0.10) * lisse(c["bord_etoffe"], 0.55, 0.9) * (c.zone < 2) if "d" in c.m else 0
    k.braise(0.62 * lis * lisse(c.bruit(2.4, 3, 6), 0.02, 0.32), 0.6)
    salit(k, 0.75, (0.030, 0.022, 0.015))
    k.pose(0.45 * c.vif, (0.42, 0.36, 0.265), 0.9)
    k.pose(0.5 * (c.zone == 2), (0.060, 0.045, 0.030), 0.95)
    return poussiere(k, 0.22, 0.62)


def toile(c: Contexte, rivets=None) -> Couche:
    a = c.bruit(5.0, 4, 1)
    k = Couche(c, melange((0.032, 0.028, 0.026), (0.088, 0.078, 0.069), 0.5 + 0.8 * a + 0.25 * c.bruit(0.6, 3, 2)), 0.92, 0.0)
    k.pose(0.6 * c["couture"], (0.018, 0.015, 0.013), 0.95)
    # genoux et cuisses blanchis par l'usure
    k.pose(0.45 * lisse(c.bosse + 0.25 * c.bruit(2.0, 3, 3), 0.05, 0.45), (0.165, 0.145, 0.125), 0.92)
    z = c.P[:, 2] + 6 * c.bruit(4.0, 4, 4)
    k.pose(0.55 * lisse(z, 52, 30) * (0.6 + 0.6 * c.bruit(1.4, 4, 5)), (0.135, 0.105, 0.078), 0.95)
    salit(k, 0.8, (0.012, 0.010, 0.009))
    return poussiere(k, 0.5, 0.5)


def laine(c: Contexte, rivets=None) -> Couche:
    a = c.bruit(3.0, 4, 1)
    k = Couche(c, melange((0.105, 0.076, 0.050), (0.355, 0.285, 0.200), 0.34 + 0.75 * a + 0.55 * c["maille"]), 0.95, 0.0)
    # deux liserés indigo, usés
    k.pose(0.80 * c["raie"] * lisse(c.bruit(1.2, 3, 2), -0.5, 0.0), melange((0.016, 0.022, 0.048), (0.045, 0.060, 0.125), c["maille"]), 0.95)
    k.pose(0.55 * lisse(c["fronce"], 0.35, 0.0) * (c["fronce"] != 0), (0.075, 0.055, 0.036), 0.95)
    k.pose(0.7 * lisse(c["bord_etoffe"] + 0.3 * a, 0.35, 0.95), (0.035, 0.025, 0.018), 0.95)
    salit(k, 0.85, (0.050, 0.036, 0.024))
    return poussiere(k, 0.12, 0.75)


def embleme(u, v, bruit):
    """Marque du guet d'Oréa : un anneau rompu, à demi noyé sous trois lignes de marée qui se décalent."""
    # l'étoffe est froncée : le dessin est élargi pour paraître rond une fois porté
    x, y = u / 1.22 + 0.10 * bruit, v - 20.5 + 0.10 * bruit
    r, a = np.hypot(x, y), np.degrees(np.arctan2(x, -y))        # 0 en haut
    anneau = lisse(np.abs(r - 8.3), 1.25, 1.08)
    rompu = lisse(np.abs((a - 52 + 180) % 360 - 180), 13, 15.5)
    vague = lambda y0, ph: y - y0 - 0.34 * np.sin(x * 0.95 + ph)
    m = anneau * rompu * lisse(vague(3.0, 0.0), -0.05, -0.25)
    # le morceau manquant a glissé vers le dehors
    m = np.maximum(m, lisse(np.hypot((x - 8.6) * 0.9, (y + 6.6)) , 1.15, 0.98))
    for y0, x0, x1, ph in ((4.3, -9.6, 6.6, 0.0), (7.2, -5.4, 8.8, 0.9), (10.1, -7.0, 2.4, 1.8)):
        w = vague(y0, ph)
        trait = lisse(np.abs(w), 0.86, 0.70) * lisse(np.abs(x - (x0 + x1) / 2), (x1 - x0) / 2, (x1 - x0) / 2 - 0.25)
        coupe = lisse(np.abs(x - (x0 + 0.68 * (x1 - x0)) - 0.4 * w), 0.45, 0.62)
        m = np.maximum(m, trait * coupe)
    return m


def tabard(c: Contexte, rivets=None) -> Couche:
    a, f = c.bruit(7.0, 4, 1), c["fronce"]
    k = Couche(c, melange((0.021, 0.027, 0.052), (0.064, 0.080, 0.130), 0.45 + 0.8 * a + 0.35 * f), 0.92, 0.0)
    u, v = c["motif_u"], c["motif_v"]
    usure = lisse(c.bruit(1.5, 5, 2) + 0.35 * c.rides(0.5, 3, 3), 0.46, 0.18)
    em = embleme(u, v, c.bruit(1.2, 2, 4)) * (c.zone == 0) * c["devant"]
    k.pose(0.88 * em * usure, melange((0.27, 0.225, 0.155), (0.46, 0.405, 0.30), 0.5 + a), 0.9)
    gal = c["ourlet"] * (c.zone == 0)
    k.pose(0.55 * gal * lisse(c.bruit(1.1, 3, 5), -0.4, 0.1), (0.125, 0.105, 0.075), 0.92)
    k.pose(0.8 * c["point"], (0.40, 0.35, 0.25), 0.9)
    k.pose(0.35 * lisse(c.bosse, 0.05, 0.5), (0.128, 0.148, 0.195), 0.92)
    salit(k, 0.7, (0.010, 0.010, 0.013))
    # poussière du bas, puis brûlure : cendre, charbon, liseré qui rougeoie encore
    k.pose(0.35 * lisse(v + 5 * c.bruit(4.0, 3, 6), 30, 50), (0.16, 0.14, 0.12), 0.95)
    be = c["bord_etoffe"] + 0.28 * c.bruit(1.7, 4, 7)
    k.pose(0.65 * lisse(be, 0.18, 0.45), (0.115, 0.088, 0.066), 0.95)
    k.pose(0.96 * lisse(be, 0.42, 0.78), (0.011, 0.009, 0.008), 0.96)
    lis = lisse(c["d"], 0.30, 0.08) * lisse(c["bord_etoffe"], 0.45, 0.8)
    k.braise(0.80 * lis * lisse(c.bruit(3.0, 3, 8), -0.02, 0.26), 0.5)
    return k


def ruban(c: Contexte, rivets=None) -> Couche:
    a = c.bruit(4.0, 3, 1)
    k = Couche(c, melange((0.011, 0.019, 0.054), (0.028, 0.047, 0.112), 0.45 + a + 0.45 * c["fronce"]), 0.82, 0.0)
    k.pose(0.80 * c["raie"] * lisse(c.bruit(1.3, 4, 3), -0.55, -0.15), (0.27, 0.235, 0.17), 0.85)
    k.pose(0.6 * lisse(c["bord_etoffe"] + 0.4 * c.bruit(0.8, 3, 2), 0.4, 1.0), (0.010, 0.016, 0.042), 0.9)
    salit(k, 0.6, (0.010, 0.012, 0.024))
    # suie qui remonte du bas du ruban
    return k.pose(0.65 * lisse(c["motif_v"] + 6 * c.bruit(4.0, 3, 6), 34, 60), (0.030, 0.027, 0.026), 0.95)


def corde(c: Contexte, rivets=None) -> Couche:
    a = c.bruit(1.8, 3, 1)
    k = Couche(c, melange((0.115, 0.074, 0.036), (0.330, 0.235, 0.128), 0.45 + 0.6 * a + 0.35 * (c["fil"] - 0.5)), 0.93, 0.0)
    k.pose(0.75 * lisse(c["toron"], 0.55, 0.10) * (c["toron"] != 0), (0.040, 0.025, 0.013), 0.95)
    k.pose(0.8 * lisse(c["entre"], 0.55, 0.95), (0.022, 0.014, 0.008), 0.95)
    salit(k, 0.8, (0.026, 0.018, 0.011))
    return poussiere(k, 0.4, 0.5)


# ---- cendre vive --------------------------------------------------------------------------------------------------
def cendre(c: Contexte, rivets=None) -> Couche:
    e, e2, f = c["ecaille"], c["ecaille2"], c["feuille"]
    teinte = np.clip(0.42 + 0.50 * (e - 0.5) + 0.26 * (e2 - 0.5) + 0.30 * f + 0.45 * c.bruit(5.0, 4, 1), 0, 1)
    k = Couche(c, melange((0.085, 0.079, 0.075), (0.430, 0.405, 0.375), teinte), 0.93, 0.0)
    # près du feu, la cendre redevient charbon
    ch = c["chaleur"]
    k.pose(0.62 * lisse(ch + 0.25 * c.bruit(1.8, 3, 2), 0.35, 1.0), (0.050, 0.043, 0.040), 0.9)
    k.pose(0.45 * c["joint_fin"], (0.055, 0.047, 0.042), 0.95)
    k.pose(0.94 * c["joint"], (0.012, 0.009, 0.008), 0.95)
    k.pose(0.55 * c.vif, (0.50, 0.475, 0.445), 0.92)
    salit(k, 0.8, (0.018, 0.014, 0.012))
    k.pose(0.93 * c["orbite"], (0.012, 0.008, 0.007), 0.95)
    b = c["braise"] * (0.62 + 0.50 * ch) * (0.85 + 0.35 * c.bruit(1.3, 3, 3))
    b = np.maximum(b, 0.95 * c["fournaise"] * (0.55 + 0.75 * lisse(c["joint"], 0.0, 0.6) + 0.35 * c.bruit(0.9, 3, 4)))
    k.braise(b, 0.85)
    # chaleur qui déborde des joints
    k.alpha = np.maximum(k.alpha, 0.10 * lisse(ch, 0.55, 1.1) * (1 - c["joint"]) * lisse(c.creux, 0.0, 0.5))
    return k


def oeil(c: Contexte, rivets=None) -> Couche:
    k = Couche(c, (0.02, 0.012, 0.008), 0.6, 0.0)
    k.braise(np.clip(0.55 + 0.65 * c["oeil"] - 0.55 * c["croute"], 0.10, 1.0), 0.6)
    return k


MATIERES = {"fer": fer, "plastron": plastron, "fer_casque": fer_casque, "cuivre": cuivre, "fer_chaine": fer_chaine, "fer_lame": fer_lame,
            "lanterne": lanterne, "lime": lime, "cuir": cuir, "cuir_souple": cuir_souple, "cuir_botte": cuir_botte, "gambison": gambison,
            "toile": toile, "laine": laine, "tabard": tabard, "ruban": ruban, "corde": corde, "cendre": cendre, "oeil": oeil}


def peint(nom, c: Contexte, rivets=None):
    """Applique la matière puis la cendre du sous-sol, commune à toutes les tôles. Une pièce peut apporter la sienne."""
    if callable(nom):
        return nom(c, rivets).fini()
    k = MATIERES[nom](c, rivets)
    if nom in ("fer", "plastron", "fer_casque"):
        poussiere(k, 0.42 if nom != "fer_casque" else 0.30, 0.55)
        if nom == "fer_casque":
            pass
    return k.fini()
