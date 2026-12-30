"""Familles de surfaces utiles aux armures : calottes, viroles autour d'un membre, tronc."""
from __future__ import annotations

import math

import numpy as np
from scipy.ndimage import map_coordinates, spline_filter1d

from .maillage import Surface, courbe, unitaire


def _filtre(a, axe_periodique=0):
    a = spline_filter1d(a, 3, axis=axe_periodique, mode="grid-wrap")
    return spline_filter1d(a, 3, axis=1 - axe_periodique, mode="mirror")


def _lit(coef, i, j):
    """Interpolation cubique : premier axe périodique, second borné."""
    j = np.clip(j, 0, coef.shape[1] - 1)
    # le second axe utilise un bord miroir : identique à la valeur bornée grâce au clip
    n = coef.shape[0]
    marge = 4
    etendu = np.concatenate([coef[-marge:], coef, coef[:marge]])
    return map_coordinates(etendu, np.stack([np.mod(i, n) + marge, j]), order=3, mode="mirror", prefilter=False)


def calotte(profil, centre, haut=(0, 0, 1), avant=(0, -1, 0), rho_max=30.0, nphi=144, pas=0.25) -> Surface:
    """Coque décrite par un profil (rayon, hauteur) qui dépend de l'azimut phi.

    Paramètres (x, y) : projection azimutale équidistante. y = -rho devant, x = +rho côté `gauche`.
    Un seul îlot d'UV, aucune couture, relief identique dans toutes les directions radiales.
    """
    haut, avant = unitaire(haut), np.asarray(avant, float)
    avant = unitaire(avant - (avant @ haut) * haut)
    gauche = np.cross(haut, avant)
    centre = np.asarray(centre, float)
    n = int(math.ceil(rho_max / pas)) + 1
    r, z = np.zeros((nphi, n)), np.zeros((nphi, n))
    s = np.arange(n) * pas
    for k in range(nphi):
        c = courbe(profil(2 * math.pi * k / nphi), 0.05, ferme=False)
        l = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))])
        fin = unitaire(c[-1] - c[-6])
        depasse = np.maximum(s - l[-1], 0)
        r[k] = np.interp(s, l, c[:, 0]) + depasse * fin[0]
        z[k] = np.interp(s, l, c[:, 1]) + depasse * fin[1]
    cr, cz = _filtre(r), _filtre(z)

    def f(x, y):
        rho, phi = np.hypot(x, y), np.arctan2(x, -y)
        i, j = np.mod(phi, 2 * np.pi) / (2 * np.pi) * nphi, rho / pas
        rr, zz = _lit(cr, i, j), _lit(cz, i, j)
        rr = np.where(rho < pas, rho, rr)
        c, s_ = np.cos(phi), np.sin(phi)
        return centre + rr[..., None] * (s_[..., None] * gauche + c[..., None] * avant) + zz[..., None] * haut

    return Surface(f)


def virole(rayon, origine, bout, devant, r_moyen, retourne=False) -> Surface:
    """Surface enroulée autour d'un axe origine -> bout (bras, jambe, épaule).

    u = angle * r_moyen (0 = côté `devant`), v = centimètres le long de l'axe depuis `origine`.
    `rayon(phi, v)` peut aussi renvoyer (rayon, avance) pour incliner les bords.
    """
    origine, bout = np.asarray(origine, float), np.asarray(bout, float)
    axe = unitaire(bout - origine)
    d = np.asarray(devant, float)
    d = unitaire(d - (d @ axe) * axe)
    c = np.cross(axe, d)

    def f(u, v):
        phi = u / r_moyen
        r = rayon(phi, v)
        a = 0.0
        if isinstance(r, tuple):
            r, a = r
        return (origine + (v + a)[..., None] * axe
                + (r * np.cos(phi))[..., None] * d + (r * np.sin(phi))[..., None] * c)

    return Surface(f, retourne)


def tronc(sections, r_moyen=15.0) -> Surface:
    """Torse en sections horizontales. `sections(z)` -> (demi-largeur, avant, arrière, centre y, exposant).

    u = angle * r_moyen, 0 devant, positif vers sa gauche ; v = hauteur.
    """
    def f(u, v):
        phi = u / r_moyen
        a, bf, bb, yc, n = sections(v)
        c, s = np.cos(phi), np.sin(phi)
        b = np.where(c >= 0, bf, bb)
        k = (np.abs(s / a) ** n + np.abs(c / b) ** n) ** (-1.0 / n)
        return np.stack([k * s, yc - k * c, v], -1)

    return Surface(f)
