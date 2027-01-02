"""Étendards : les douze rangs de la garde, la place du treizième, les bannières de l'arche et celles du corps de garde.

Chaque bannière a vécu sa propre vie : deux voisines ne se ressemblent jamais. Une barre court d'une côte à l'autre de la travée,
brêlée sur l'os ; rien ne se plante dans le mur. Les pièces sont bâties dans le repère de la travée : origine au milieu du pied du mur,
le centre de la salle vers -Y.
"""
from __future__ import annotations

from dataclasses import replace
from functools import cache

import numpy as np

from . import kit_arene as A
from .etoffe import HAMPE, Banniere, Usure, hampe
from .ferrures import brelage, corde, section
from .formes import Maille, alea, accorde, balayage, boite, courbe, pose

LARGE, LONG = 1.50, 5.45                                    # une bannière de la garde, à plat
PAIRE = 0.72                                                # du milieu de la travée au milieu de chaque bannière
SOUS = 0.046                                                # du milieu de la barre au haut de la toile

# ce que chaque ronde a traversé ; la plus ancienne d'abord
RONDES = {
    1: Usure(perte=0.22, dents=0.20, passe=1.0, reprises=((-0.34, 3.55, 4.55),)),                                            # la plus vieille : délavée, recousue
    2: Usure(perte=0.10, dents=0.07, passe=0.80, pieces=((0.27, 4.05, 0.30, 0.38, 7, "Toile"),)),                            # rapiécée dans un habit de veilleur
    3: Usure(perte=1.10, dents=0.42, passe=0.45, braise=0.8, trous=((-0.24, 3.30, 0.045),)),                                 # le feu l'a prise par le bas
    4: Usure(perte=0.14, dents=0.12, passe=0.70, fentes=((0.33, 2.05, 0.05),), reprises=((-0.20, 3.95, 4.75),)),             # fendue, à moitié refermée
    5: Usure(perte=0.18, dents=0.16, passe=0.55, trous=((-0.30, 2.05, 0.040), (0.10, 3.62, 0.055), (0.35, 4.25, 0.035))),    # trois carreaux
    6: Usure(perte=0.20, dents=0.22, passe=0.60, pattes_rompues=(4,)),                                                       # une attache a cédé
    7: Usure(perte=0.34, dents=0.34, passe=0.50, braise=0.6, fentes=((0.30, 1.25, 0.10),), trous=((-0.30, 3.70, 0.05), (-0.22, 3.95, 0.025))),
    8: Usure(perte=0.16, dents=0.14, passe=0.72, trous=((0.28, 3.10, 0.030),)),                                              # elle était de garde la nuit de la crue
    9: Usure(perte=0.26, dents=0.26, passe=0.52, pattes_rompues=(2,), pieces=((-0.18, 4.30, 0.24, 0.30, -11, "Garance"),)),
    10: Usure(perte=0.62, dents=0.58, passe=0.35, fentes=((-0.28, 1.10, 0.12),)),                                            # en lambeaux
    11: Usure(perte=1.35, dents=0.70, passe=0.30, braise=1.0, fentes=((-0.25, 0.90, 0.16), (0.42, 0.60, 0.07)), pattes_rompues=(4,)),
    12: Usure(perte=0.05, dents=0.04, passe=0.12),                                                                           # la dernière relève : presque neuve
    13: Usure(perte=0.0, dents=0.0, passe=0.0),                                                                              # jamais sortie de son pli
}
CRUE_RANG = 8                                               # la ronde qui a vu monter l'eau
DEUX = ((1, 7), (4, 10), (2, 11), (3, 8), (6, 12), (5, 9))  # les deux rangs de chaque travée : jamais deux brûlées ni deux neuves côte à côte


@cache
def ronde(rang):
    """La bannière d'un rang. Sa toile n'est calculée qu'une fois, pour tous les niveaux de détail.
    La crue est venue pendant la huitième ronde : ce qui pendait déjà a trempé jusqu'à la ligne que l'eau a laissée sur les murs, rien d'autre."""
    k = next((i for i, rangs in enumerate(DEUX) if rang in rangs), None)
    trempe = max(0.0, A.CRUE - (hauteur(9, k) - SOUS - LONG)) if k is not None and rang <= CRUE_RANG else 0.0
    return Banniere(l=LARGE, h=LONG, usure=replace(RONDES[rang], maree=round(trempe, 3)), rang=rang, graine=40 + rang, mur=0.45, vent=(0.0, -0.12, 0.0))


@cache
def _os_nu(cases, boss, v):
    """L'os seul d'une côte : c'est lui que la corde serre."""
    m = Maille()
    m.lots = [l for l in A.cote_arene(cases, boss, 0, v).lots if l[5] == "Os"]
    return m


def _appuis(cases, boss, z, os=(0, 0), large=1.0):
    """Les deux côtes qui bordent la travée, coupées à la hauteur z : de quoi y brêler une barre. `os` : laquelle se dresse de chaque côté ;
    `large` : l'étirement de la travée, car les os, eux, ne s'étirent pas."""
    x = A.TRAVEE / 2 * large
    demi = np.degrees(np.arcsin(x / A.rayon_mur(cases)))
    rendu = []
    for g, v in zip((-1, 1), os):
        q = Maille()
        q.joint(_os_nu(cases, boss, v), pose(g * x, 0, 0, lacet=-g * demi))
        rendu.append(section(q, (g * x, -0.2, z), (0, 0, 1), 0.75, 0.3, ("Os",), vers=(0, -1, 0)))
    return rendu


def _devant(appuis):
    """L'avancée (Y) d'une barre posée sur le devant des deux côtes."""
    a = np.linspace(-0.5, 0.5, 41)
    return min(c0[1] + np.min((np.cos(a) * ray(a)) * u[1] + (np.sin(a) * ray(a)) * v[1]) for c0, u, v, w, ray in appuis) - HAMPE - 0.003


def barre(m, cases, boss, z, d=0, graine=0, os=(0, 0), large=1.0):
    """La barre d'une travée, posée sur le devant des deux côtes et brêlée. Rend l'avancée de la barre (Y)."""
    appuis = _appuis(cases, boss, z, os, large)
    y = _devant(appuis)
    b = Maille()
    hampe(b, A.TRAVEE * large, d, deborde=0.21)
    m.joint(b, pose(0, y, z))
    for k, c in enumerate(appuis):
        brelage(m, c, 0.0, HAMPE, 0.013, min(d + 1, 3) if d else 0, tours=3, graine=graine * 7 + k, bout=0.30 + 0.12 * k)
    return y


def etendards(cases=9, k=0, d=0, os=(0, 0), large=1.0):
    """Une travée de la garde : deux bannières sur la même barre. Les barres voisines sont à des hauteurs différentes et ne se touchent pas."""
    m = Maille()
    z = hauteur(cases, k)
    y = barre(m, cases, True, z, d, graine=k, os=os, large=large)
    for g, rang in zip((-1, 1), DEUX[k]):                   # dans l'axe de la barre : le moindre angle la ferait couper les pattes du bord
        m.joint(ronde(rang).maille(d), pose(g * PAIRE, y, z))
    return m


def hauteur(cases, k):
    """Hauteur de la barre d'une travée, prise sous la naissance du dôme."""
    return A.gabarit(cases, True)[0] + (0.16 if k % 2 == 0 else -0.16)


VIDE = 1                                                    # la travée du treizième suit un rang haut : la sienne est basse, leurs barres ne se rencontrent pas sur la côte


def place_vide(cases=9, d=0, os=(0, 0), large=1.0):
    """La travée du treizième rang : la barre est prête, et personne n'est venu."""
    m = Maille()
    barre(m, cases, True, hauteur(cases, VIDE), d, graine=13, os=os, large=large)
    return m


def garcettes(cases=9, d=0, os=(0, 0), large=1.0):
    """Cinq bouts de corde noués d'avance à la barre vide. Ils servent à hisser la toile : une fois la relève prise, ils n'y sont plus."""
    m, r = Maille(), alea("garcettes")
    if d > 2:
        return m
    z = hauteur(cases, VIDE)
    y = _devant(_appuis(cases, True, z, os, large))
    for i, x in enumerate(np.linspace(-LARGE / 2 + 0.10, LARGE / 2 - 0.10, 5) * 0.86):
        R = HAMPE + 0.0075
        a = np.linspace(0.35, 2 * np.pi * 2 + 0.55, (34, 18, 9)[d])
        q = np.column_stack([x + (a / (2 * np.pi) - 1) * 0.016, y - R * np.cos(a), z + R * np.sin(a)])
        corde(m, q, 0.0075, max(d, 1), lisse_=False, graine=i)
        for g, l in ((-1, 0.20 + 0.05 * r.random()), (1, 0.14 + 0.06 * r.random())):
            o = q[0] if g < 0 else q[-1]                    # un bout part vers le bas, l'autre passe d'abord par-dessus
            corde(m, [o, o + (0.008 * g, -0.012, -0.030 if g < 0 else 0.009), o + (0.018 * g, -0.016, -0.55 * l), o + (0.010 * g, -0.008, -l)], 0.0070, max(d, 1), fin="lie", graine=20 + i)
    return m


def etendard_treize(cases=9, d=0, os=(0, 0), large=1.0):
    """Le treizième rang, hissé une fois la relève prise. Neuf : ses plis de rangement se voient encore."""
    m = Maille()
    z = hauteur(cases, VIDE)
    y = _devant(_appuis(cases, True, z, os, large))
    m.joint(ronde(13).maille(d), pose(0, y, z))
    return m


def chaux(m, x0, x1, z0, z1, graine=0):
    """Le mur blanchi derrière une place d'honneur : une brosse large, des bords qui filent, quelques coulures.
    La suie des lampes a noirci tout le tour ; sous la chaux, la sève des joints ne luit plus."""
    r = alea("chaux", graine)
    f = r.uniform(0, 6.28, 6)
    for i, (p, n, uv, c, t, mat) in enumerate(m.lots):
        if mat not in ("Ecaille", "Calcaire", "Strate", "Os", "Seve"):
            continue
        bord = np.minimum(np.minimum(p[:, 0] - x0, x1 - p[:, 0]), np.minimum(p[:, 2] - z0 + 0.10 * np.sin(p[:, 0] * 9 + f[0]) + 0.16 * np.clip(np.sin(p[:, 0] * 23 + f[1]), 0, 1) ** 3, z1 - p[:, 2]))
        brosse = 0.04 * np.sin(p[:, 2] * 7 + f[2]) + 0.03 * np.sin(p[:, 2] * 19 + p[:, 0] * 3 + f[3])
        k = np.clip((bord + brosse) / 0.07, 0, 1) * (0.86 + 0.14 * np.sin(p[:, 0] * 11 + 2.3 * np.sin(p[:, 2] * 1.3) + f[4]))
        c = np.array(c, float)
        if mat == "Seve":
            c[:, 3] *= 1 - k
        else:
            suie = np.clip(1.3 - 0.9 * np.abs(p[:, 0]), 0.45, 1) * np.clip((p[:, 2] - z0 + 0.9) / 1.2, 0, 1)
            c[:, 0] = c[:, 0] * (1 - 0.75 * suie) * (1 - k) + 1.0 * k
            c[:, 1] = np.clip(c[:, 1] + 0.34 * suie, 0, 1) * (1 - 0.94 * k)
        m.lots[i] = (p, n, uv, c, t, mat)
    return m


def mur_blanchi(cases=9, d=0):
    """Le mur plein de la travée du treizième : il attend encore sa bannière."""
    z = hauteur(cases, VIDE)
    return chaux(A.mur_arene(cases, True, 0, d), -0.74, 0.74, z - LONG - 0.02, z - 0.10)


def banniere_pliee(d=0):
    """Le treizième rang, plié en huit sur son tabouret, l'emblème dessus. Origine au sol."""
    m, r = Maille(), alea("pliee")
    tabouret(m, d)
    z = 0.475
    l, h = 0.46, 0.36
    n = (22, 11, 6, 4)[d]
    for k in range(7 if d < 2 else 3 if d == 2 else 1):
        e = 0.018 if d < 2 else 0.042 if d == 2 else 0.126
        ex, ey = l / 2 * (1 - 0.02 * r.random()), h / 2 * (1 - 0.03 * r.random())
        dx, dy = r.normal(0, 0.004, 2)
        u = np.linspace(-1, 1, n)
        X, Y = np.meshgrid(u, u)
        q = np.maximum(np.abs(X), np.abs(Y)) ** 8
        for haut in (1, -1):
            zz = z + e / 2 + haut * e / 2 * np.sqrt(np.clip(1 - q, 0, 1)) + 0.0015 * np.sin(X * 4 + k) * np.cos(Y * 3 - k)
            p = np.column_stack([(X * ex + dx).ravel(), (Y * ey + dy).ravel(), zz.ravel()])
            j = (np.arange(n - 1)[:, None] * n + np.arange(n - 1)).ravel()
            t = np.concatenate([np.stack([j, j + 1, j + n + 1], 1), np.stack([j, j + n + 1, j + n], 1)])
            g = np.stack(np.gradient(p.reshape(n, n, 3), axis=(0, 1)), 0)
            nn = np.cross(g[1], g[0]).reshape(-1, 3)
            nn /= np.linalg.norm(nn, axis=1, keepdims=True).clip(1e-12)
            nn *= np.where(nn[:, 2:] * haut < 0, -1, 1)
            dessus = k == (6 if d < 2 else 2 if d == 2 else 0) and haut > 0
            uv = np.column_stack([0.5 + X.ravel() * 0.44, 0.5 + Y.ravel() * 0.44]) if dessus else p[:, :2] / 0.4
            c = np.column_stack([np.full(len(p), 0.46), np.clip(0.05 + 0.6 * q.ravel(), 0, 1), np.full(len(p), 0.15), np.zeros(len(p))])
            m.ajoute(p, accorde(p, t, nn), uv, "Broderie_dg_underways" if dessus else "Garance", n=nn, c=c)
        z += e
    if d < 2:                                               # deux liens l'ont tenue pliée tout ce temps
        for x in (-0.13, 0.14):
            b, t_ = h / 2 + 0.006, 0.475
            corde(m, [(x, -b, t_ + 0.02), (x, -b + 0.004, z - 0.02), (x, -b + 0.04, z + 0.007), (x, 0, z + 0.0075), (x, b - 0.04, z + 0.007), (x, b - 0.004, z - 0.02), (x, b, t_ + 0.02)], 0.0065, max(d, 1), graine=int(100 * (x + 1)))
    return m


def tabouret(m, d=0):
    """Un tabouret de veille : trois pieds d'os, une assise de bois."""
    boite(m, (0.52, 0.40, 0.045), "Bois", o=(0, 0, 0.4525), biseau=0.010, d=d, ton=0.52)
    for i, (x, y) in enumerate(((-0.19, -0.13), (0.19, -0.13), (-0.19, 0.13), (0.19, 0.13))):
        q = courbe([(x * 1.18, y * 1.22, 0.0), (x * 1.03, y * 1.06, 0.22), (x * 0.96, y * 0.98, 0.436)], (7, 5, 3, 2)[d])
        balayage(m, q, np.interp(np.linspace(0, 1, len(q)), [0, 0.5, 1], [0.020, 0.0165, 0.022]), "Os", cotes=(9, 7, 5, 4)[d], c=(0.5, 0.15, 0.4, 0))
    if d < 2:
        for y in (-0.137, 0.137):
            balayage(m, [(-0.195, y, 0.16), (0.195, y, 0.16)], 0.011, "Bois", cotes=(7, 5)[d], c=(0.5, 0.2, 0.3, 0))
    return m


# ---- le corps de garde : l'indigo du guet, avant la garance du Casque ------------------------------------------------------------------------
GUET = {
    0: Usure(perte=0.16, dents=0.16, passe=0.85, reprises=((-0.30, 1.90, 2.45),)),       # quatorze mètres plus haut que le gardien : la crue n'est jamais venue ici
    1: Usure(perte=0.45, dents=0.45, passe=0.60, fentes=((0.25, 1.20, 0.10),)),
    2: Usure(perte=0.20, dents=0.18, passe=0.70, pattes_rompues=(0,), pieces=((0.22, 2.35, 0.26, 0.30, 9, "Garance"),)),
}


@cache
def guet(v):
    return Banniere(l=LARGE, h=3.20, fond="Toile", broderie="Broderie_guet", usure=GUET[v], rang="", graine=70 + v, mur=0.35, vent=(0.0, -0.12, 0.0), galon="anneaux", haut_embleme=0.30)


def banniere_guet(cases=9, v=0, d=0):
    """Une travée du corps de garde : une seule bannière, au milieu de sa barre."""
    m = Maille()
    z = A.gabarit(cases, False)[0] + 0.06
    y = barre(m, cases, False, z, d, graine=50 + v)
    m.joint(guet(v).maille(d), pose((-0.12, 0.10, 0.0)[v], y, z))
    return m
