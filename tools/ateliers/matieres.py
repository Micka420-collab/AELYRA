"""Matières des ateliers : métaux entretenus, cuir de relieur, soie, papier marbré.

Même principe que dans `personnages.matieres` : tout part du relief, de l'orientation et de l'occlusion, jamais d'une
photo. Chaque matière varie à trois échelles (environ 9, 1,6 et 0,5 cm), se salit dans les creux et s'use aux arêtes.
Les couleurs sont linéaires ; `teinte` convertit celles de la palette d'un atelier.
"""
from __future__ import annotations

import numpy as np
from personnages.bruits import lisse
from personnages.matieres import MATIERES, Contexte, Couche, melange, salit


def teinte(hexa: str, clarte=1.0):
    """Couleur « #RRVVBB » d'une palette, en linéaire."""
    x = np.array([int(hexa[i:i + 2], 16) for i in (1, 3, 5)]) / 255
    return np.where(x <= 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4) * clarte


ACIER_CLAIR, ACIER_SOMBRE = (0.60, 0.585, 0.56), (0.245, 0.240, 0.235)
LAITON, LAITON_SOMBRE, LAITON_VIF = (0.62, 0.385, 0.125), (0.245, 0.128, 0.040), (0.88, 0.66, 0.31)
OR, NOIR = (0.86, 0.56, 0.17), (0.012, 0.010, 0.009)


# ---- métaux entretenus ----------------------------------------------------------------------------------------
def metal(c: Contexte, clair, sombre, vif, rug=0.30, patine=NOIR, sens=(0.07, 1, 1), usure=1.0) -> Couche:
    """Métal poli à la main puis porté : voile, traits de polissage, crasse au fond, arêtes ravivées."""
    a, b, g = c.bruit(9.0, 3, 1), c.bruit(1.6, 4, 2), c.bruit(0.5, 3, 3)
    traits = c.rides(0.30, 2, 4, sens)
    k = Couche(c, melange(sombre, clair, 0.62 + 0.40 * a + 0.34 * b + 0.10 * traits), rug + 0.11 * a + 0.09 * b + 0.07 * g + 0.05 * traits, 1.0)
    fond = np.clip(0.85 * c.creux + 0.9 * lisse(c.ao, 0.66, 0.20), 0, 1) * (0.65 + 0.6 * b)
    k.pose(0.78 * fond, patine, 0.78, 0.25)
    # taches de doigts : mates, à peine plus sombres
    k.pose(0.30 * lisse(c.bruit(2.6, 3, 5), 0.10, 0.42), np.multiply(sombre, 1.25), rug + 0.22)
    k.pose(0.85 * usure * c.vif * lisse(c.bruit(1.1, 3, 6), -0.55, 0.05), vif, 0.62 * rug, 1.0)
    return k


def acier(c, rivets=None):
    return metal(c, ACIER_CLAIR, ACIER_SOMBRE, (0.74, 0.725, 0.70), 0.27)


def laiton(c, rivets=None):
    k = metal(c, LAITON, LAITON_SOMBRE, LAITON_VIF, 0.28, (0.040, 0.026, 0.012))
    # un peu de vert-de-gris, au fond seulement
    return k.pose(0.45 * c.creux * lisse(c.bruit(1.3, 3, 11), 0.02, 0.30), (0.075, 0.150, 0.105), 0.88, 0.05)


def tranchant(k: Couche, masque, sens=(1, 0.07, 1)):
    """Biseau affûté : acier clair, traits de meule en travers, fil presque blanc."""
    c = k.c
    r = c.rides(0.16, 2, 21, sens)
    b = c.bruit(2.4, 3, 22)
    k.pose(masque, melange(ACIER_SOMBRE, ACIER_CLAIR, 0.80 + 0.22 * b + 0.16 * r), 0.23 + 0.07 * r + 0.06 * b, 1.0)
    return k.pose(c["fil"] * masque, (0.80, 0.79, 0.77), 0.16, 1.0)


# ---- cuir et or du relieur ---------------------------------------------------------------------------------------
def dorure(k: Couche, masque, reste=0.80):
    """Or à la feuille poussé au fer chaud : il manque là où la main a frotté."""
    c = k.c
    m = masque * lisse(c.bruit(1.2, 4, 31) + 0.5 * c.bruit(0.25, 2, 32), -0.62, -0.30 + 0.35 * (1 - reste))
    return k.pose(m, melange((0.55, 0.32, 0.085), OR, 0.6 + 0.6 * c.bruit(0.7, 3, 33)), 0.30 + 0.12 * c.bruit(0.4, 2, 34), 1.0)


def peau(c: Contexte, fonce, clair, frotte, lustre=0.46) -> Couche:
    """Cuir ciré : grain fin, reflets de cire, arêtes blondies par l'usage."""
    a, b = c.bruit(5.0, 4, 1), c.bruit(1.3, 4, 2)
    k = Couche(c, melange(fonce, clair, 0.48 + 0.55 * a + 0.38 * b), lustre + 0.11 * a + 0.10 * b, 0.0)
    k.pose(0.45 * c["pore"], np.multiply(fonce, 0.40), 0.80)
    k.pose(0.62 * c.vif * lisse(c.bruit(1.5, 3, 3), -0.40, 0.15), frotte, 0.40)
    k.pose(0.30 * lisse(c.bosse, 0.10, 0.75) * lisse(b, -0.25, 0.35), frotte, 0.36)
    salit(k, 0.85, np.multiply(fonce, 0.22))
    return k


MATIERES.update(acier=acier, laiton=laiton)

__all__ = ["ACIER_CLAIR", "ACIER_SOMBRE", "Contexte", "Couche", "LAITON", "LAITON_SOMBRE", "LAITON_VIF", "MATIERES", "NOIR", "OR", "acier", "dorure",
           "laiton", "lisse", "melange", "metal", "peau", "salit", "teinte", "tranchant"]
