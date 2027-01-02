"""Casque « bernique » du garde de cendre : calotte cannelée, bord court devant, longue queue derrière."""
from __future__ import annotations

import math

import numpy as np

from .bruits import cretes, fbm, lisse
from .maillage import Contour, Surface, interpole, reechantillonne
from .pieces import Plaque
from .reliefs import entailles, rivets, tole_battue
from .surfaces import calotte

CENTRE = np.array([0.0, -2.1, 171.0])
CANNELURES = 22
GRAINE = 4100
AMPLEUR = 1.06  # un casque trop grand pour celui qui le porte


def _azimut(phi):
    return abs(math.remainder(phi, 2 * math.pi)) * 180 / math.pi


def _tables(a):
    """Mesures du casque selon l'azimut en degrés (0 devant, 180 derrière)."""
    rayon = float(interpole(a, [(0, 13.4), (18, 12.6), (45, 11.6), (90, 10.7), (135, 11.5), (165, 12.7), (180, 13.2)]))
    ligne = float(interpole(a, [(0, 0.7), (40, -0.5), (90, -4.2), (135, -7.2), (180, -8.6)]))
    bord = float(interpole(a, [(0, 5.4), (14, 4.4), (40, 3.3), (90, 3.6), (125, 5.6), (155, 9.6), (172, 13.0), (180, 13.8)]))
    pente = float(interpole(a, [(0, 17), (45, 27), (90, 46), (135, 40), (180, 27)]))
    galbe = float(interpole(a, [(0, 2.35), (90, 2.15), (180, 2.5)]))
    return rayon, ligne, bord, pente, galbe


SOMMET = 11.6


def profil(phi):
    a = _azimut(phi)
    r, z0, l, p, n = _tables(a)
    p = math.radians(p)
    x = np.array([0, 0.12, 0.27, 0.42, 0.57, 0.71, 0.84, 0.94])
    pts = [(r * k, z0 + (SOMMET - z0) * (1 - k ** n) ** 0.92) for k in x]
    # raccord creux puis bord évasé, légèrement relevé au bout
    e = np.array([math.cos(p), -math.sin(p)])
    b0 = np.array([r + 0.25, z0])
    pts += [tuple(b0), tuple(b0 + e * l * 0.33 + [0, -0.10]), tuple(b0 + e * l * 0.68 + [0, -0.06]),
            tuple(b0 + e * l + [0, 0.22])]
    return pts


def longueur_profil(phi):
    from .maillage import courbe
    c = courbe(profil(phi), 0.05, ferme=False)
    return float(np.linalg.norm(np.diff(c, axis=0), axis=1).sum())


def bord_arriere() -> float:
    """Longueur du profil jusqu'au bord de la queue, là où passent la corde et les rubans."""
    return longueur_profil(math.pi)


def _bandeau(phi):
    """Abscisse du bas de la calotte le long du profil."""
    from .maillage import courbe
    r, z0, _, _, _ = _tables(_azimut(phi))
    c = courbe(profil(phi), 0.05, ferme=False)
    l = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))])
    return float(l[int(np.argmin(np.hypot(c[:, 0] - r - 0.25, c[:, 1] - z0)))])


def casque() -> Plaque:
    n = 360
    phis = np.arange(n) * 2 * math.pi / n
    total = np.array([longueur_profil(p) for p in phis])
    bande = np.array([_bandeau(p) for p in phis])

    def sur_azimut(table, phi):
        return np.interp(np.mod(phi, 2 * np.pi), np.append(phis, 2 * np.pi), np.append(table, table[0]))

    # bord festonné par les cannelures, avec un morceau arraché derrière à droite
    ph = np.linspace(0, 2 * np.pi, 1400, endpoint=False)
    rho = sur_azimut(total, ph)
    feston = np.abs(np.cos(CANNELURES * ph / 2)) ** 0.7
    rho = rho - 0.42 * feston * lisse(np.abs(np.angle(np.exp(1j * ph))), 0.15, 0.7)
    q = np.column_stack([np.sin(ph), -np.cos(ph)])
    rho += 0.06 * fbm(q * 20, 2.2, 3, GRAINE)
    for centre, large, prof in ((2.50, 0.075, 3.0), (-2.15, 0.035, 0.9), (1.1, 0.03, 0.5)):
        e = np.angle(np.exp(1j * (ph + centre)))
        morsure = np.clip(1 - np.abs(e / large) ** 1.6, 0, 1)
        rho -= prof * morsure * (0.75 + 0.6 * cretes(q * 20, 1.1, 3, GRAINE + 2))
    contour = Contour(reechantillonne(q * rho[:, None], 0.12))

    centres = []
    for k in range(26):
        p = 2 * math.pi * (k + 0.5) / 26
        b = float(sur_azimut(bande, np.array([p]))[0]) - 0.95
        centres.append((b * math.sin(p), -b * math.cos(p)))
    centres = np.array(centres)

    def relief(x, y, d, s, p):
        r, phi = np.hypot(x, y), np.arctan2(x, -y)
        b = sur_azimut(bande, phi)
        q_ = r / b
        # cannelures : creux arrondis séparés par des arêtes fines, comme une coquille
        onde = np.abs(np.cos(CANNELURES * phi / 2 + 0.10 * np.sin(phi * 3)))
        canal = 1 - onde ** 0.55
        force = lisse(q_, 0.22, 0.75) * (1 - 0.55 * lisse(np.abs(q_ - 0.985), 0.10, 0.03)) + 0.25 * lisse(q_, 1.02, 1.3)
        h = 0.34 * (canal - 0.35) * force
        # lignes de croissance, serrées vers le bord
        g = r + 0.45 * fbm(p, 5.0, 3, GRAINE + 4) + 0.2 * canal
        marches = 0.0
        for pos, haut in ((b * 0.62, 0.07), (b * 1.12, 0.09), (b * 1.24, 0.08)):
            marches = marches + haut * lisse(g - pos, 0.07, 0.0)
        for recul, haut in ((0.55, 0.10), (1.25, 0.09), (2.1, 0.07)):
            q2 = d + 0.5 * fbm(p, 2.6, 3, GRAINE + 6) + 0.12 * cretes(p, 0.9, 3, GRAINE + 7)
            marches = marches - haut * lisse(q2 - recul, 0.06, 0.0)
        h = h + marches
        # arête sagittale et cerclage riveté
        arete = np.exp(-(x / 0.55) ** 2)
        h = h + 0.55 * arete * lisse(q_, 1.25, 1.0) + 0.16 * arete
        cercle = lisse(np.abs(r - (b - 0.95)), 0.86, 0.80)
        h = h * (1 - 0.75 * cercle) + 0.17 * cercle
        hr, mr, creux = rivets(x, y, centres, 0.36, 0.19, GRAINE)
        h = h + hr + tole_battue(p, 1.1, GRAINE + 11)
        he, me = entailles(x, y, contour.boite, 34, GRAINE + 13)
        h = h + he * (1 - mr)
        poli = np.exp(-((phi + 0.62) / 0.34) ** 2 - ((q_ - 1.10) / 0.16) ** 2)
        return h, {"canal": canal * force, "cuivre": cercle, "rivet": mr, "creux": creux, "entaille": me,
                   "poli": poli, "marche": marches, "arete": arete, "calotte": lisse(q_, 1.0, 0.93)}

    relief.centres = centres
    coque = calotte(profil, CENTRE, rho_max=36.0)
    s = Surface(lambda u, v: CENTRE + AMPLEUR * (coque.P(u, v) - CENTRE))
    return Plaque("casque", s, contour, "fer_casque", relief, epaisseur=0.34, arrondi=0.13, tol_bord=0.17, pas_bord=2.6,
                  pas_int=3.1, revers="plein", levre=0, jeu="casque", densite=1.0)
