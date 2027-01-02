# SPDX-License-Identifier: GPL-3.0-or-later
"""AELYRA • l'arme de chaque école, couchée : la poutre du métier où pendent les trois cordons de la Trame.

À quoi il sert : l'écran des compétences. Chaque arme est refaite à l'échelle d'une poutre, avec les matières et les outils
d'`icones_armes.py` : même fer, même bois, même usure que son icône. Trois ligatures de soie la serrent, une par branche, et
le brin qui en sort descend vers les points.

    python poutres.py --kit DOSSIER_SOURCES_DU_KIT --sortie DOSSIER [--seules blade,axe] [--echelle 1.] [--qualite 96] [--fils 4]

Repère : 1 unité = 1 point d'écran. L'arme est debout dans son atelier (y le long de l'arme, x vers le bas de l'écran une fois
couchée, z vers la personne). Les trois cordons partent toujours aux mêmes endroits, ceux des branches de la fiche.
Provenance : création originale, procédurale, sans ressource tierce.
"""
import argparse
import math
import sys
import time
from pathlib import Path

import numpy as np

import icones_armes as armes
from icones_armes import Ech, Rx, Ry, Rz, T, cuve, fibre, lisse, ovale, volute

LARGE, HAUTE = 912, 190                                      # cadre, en points d'écran
AXE = 112                                                    # hauteur de l'arme dans le cadre
BRANCHES = (210, 486, 762)                                   # où pend chaque cordon
SOIES = {                                                    # clair, sombre : or, corail, azur
    "or": ((.80, .295, .030), (.27, .080, .008)),
    "corail": ((.68, .070, .030), (.20, .012, .008)),
    "azur": ((.045, .215, .50), (.008, .050, .15)),
}
POUTRES = {}


def poutre(nom, **reglages):
    def deco(f):
        POUTRES[nom] = (f, reglages)
        return f
    return deco


def recaler(f, place):
    """Les deux bouts tiennent dans le cadre et les cordons gardent leur place : seules les parties nues du manche se raccourcissent.

    `place` : des couples (avant, après) le long de l'arme ; entre deux couples, on glisse de l'un à l'autre.
    """
    avant, apres = zip(*place)
    for o in f.pieces:
        co = np.empty(len(o.data.vertices) * 3, np.float32)
        o.data.vertices.foreach_get("co", co)
        co[1::3] = np.interp(co[1::3], avant, apres)
        o.data.vertices.foreach_set("co", co)
        o.data.update()


def soie(f, nom):
    clair, sombre = SOIES[nom]
    return f.toile("Soie_" + nom, clair, sombre, rug=.40, lustre=.9, relief=.12, trame=1.1, taches=.12)


def user(cles, crans, graine, creux=(.6, 2.4), long=(.0012, .0040)):
    """Profil d'une lame qui a servi : des brèches de toutes tailles, jamais régulières. `cles` = ((place, demi-largeur), …)."""
    r = np.random.default_rng(graine)
    points = [(r.uniform(.03, .90), r.uniform(*long), r.uniform(*creux) * r.uniform(.3, 1.)) for _ in range(crans)]
    place, large = zip(*cles)

    def profil(t):
        w = float(np.interp(t, place, large)) + .35 * math.sin(t * 61 + graine) + .2 * math.sin(t * 143)
        return max(.15, w - sum(p * max(0., 1 - abs(t - c) / l) for c, l, p in points))
    return profil


def tour(t, tours, rx, rz, p):
    """Un fil tendu autour d'une section : p = 2 pour un manche rond, 1 pour une lame à deux pans."""
    a = t * tours * 2 * np.pi
    s, c = np.sin(a), np.cos(a)
    return np.sign(s) * np.abs(s) ** (2 / p) * rx, np.sign(c) * np.abs(c) ** (2 / p) * rz


def lien(f, y, rx, rz, nom, x=0., p=2., tours=11, r=2.35, tombe=HAUTE - AXE + 6, serre=21.):
    """Un cordon noué sur l'arme : une couche de soie, un croisé par-dessus, le nœud, le brin qui descend et deux bouts effilochés."""
    g, m = f.rng, soie(f, nom)
    n = tours * 40
    t = np.linspace(0, 1, n)
    k = np.arange(tours + 1)
    faux = np.interp(t * tours, k, g.normal(0, .42, tours + 1))         # aucun tour n'est tout à fait à sa place
    large = np.interp(t * tours, k, g.uniform(0, .5, tours + 1))
    u, w = tour(t, tours, rx + r * .55, rz + r * .55, p)
    f.corde(np.stack([x + u + np.sign(u) * large, y - serre + 2 * serre * t + faux, w + np.sign(w) * large], 1), r, m, brins=3, pas=8.5)
    for sens in (1, -1):                                                # le croisé
        u, w = tour(t[:n // 3] * 3, 1.5, rx + r * 1.9, rz + r * 2., p)
        f.corde(np.stack([x + u, y + sens * (serre * .78 - 1.56 * serre * t[:n // 3] * 3), w], 1), r * .95, m, brins=3, pas=8.5)
    bas = x + rx + r * 1.4                                              # le nœud, sous l'arme
    f.balayer(lisse([(bas - 5, y - 6, rz * .5 + 1), (bas + 1, y - 3.4, rz * .5 + 4.4), (bas + 2.6, y + 2.4, rz * .5 + 3.6), (bas - 2, y + 5.4, rz * .3 + 1), (bas + .6, y, -1)], 10), r * 1.25, m, cote=12)
    f.corde([(bas - 1, y, 2.), (bas + 8, y + .6, 2.6), (max(bas + 12, tombe), y, 2.)], 3.1, m, brins=3, pas=11)
    for dy, l in ((-7.5, 11), (8.4, 8)):
        f.balayer(lisse([(bas - 2, y + dy * .4, 3), (bas + l * .5, y + dy, 5), (bas + l, y + dy * 1.35, 3.4)], 8), ((0, r * .8), (.7, r * .6), (1, .25)), m, cote=8)


def liens(f, tailles, **k):
    for y, nom, (rx, rz, p) in zip(BRANCHES, SOIES, tailles):
        lien(f, y, rx, rz, nom, p=p, **k)


# ───────────────────────────────── les cinq armes ─────────────────────────────────

@poutre("blade", expo=1.06, place=((-40, -26), (165, 179), (187, 187), (786, 786), (812, 798), (940, 926)))
def _(f):
    """Lame de Suture, à deux mains : deux demi-lames de fer recousues, garde en aiguille courbe."""
    lame = f.metal("FerRecousu", (.82, .87, .92), (.37, .42, .47), (.040, .052, .072), .27, .10, .85, .09, (.15, .085, .050))
    f.lame([(0, 158), (0, 902)], user(((0, 30), (.05, 27), (.70, 25.5), (.84, 23.5), (.91, 18), (.96, 10), (1, .2)), 26, 3), ((0, 7.6), (.8, 6.4), (1, .6)), lame, f.fil,
           "losange", n=900, larg2=user(((0, 30), (.05, 27), (.70, 25.5), (.84, 23.5), (.91, 18), (.96, 10), (1, .2)), 22, 8))
    f.lame([(0, 160), (0, 800)], ((0, 3.5), (.9, 3.), (1, .2)), ((0, 8.1), (.8, 7.), (1, 5.6)), f.fer, section="plate", n=160)
    for a, b in ((250, 445), (527, 722)):
        f.couture([(0, a), (0, b)], fibre(f), pas=19.5, long=12.6, r=2.5, M=T(0, 0, 7.2), biais=4.2)
    f.balayer(lisse([(-45, 136), (-33, 150), (0, 156), (30, 152), (46, 138)], 12), ((0, .8), (.2, 5.4), (.5, 7.4), (.8, 5.2), (.94, 4.4), (1, 3.2)), f.fer,
              ep=((0, .8), (.3, 6.4), (.5, 9.), (1, 3.)))
    f.bague(48.6, 133, 0, 4.6, 1.7, f.fer, axe="z")
    f.tourner([(10.4, 148), (11.6, 151), (11.6, 160), (9.8, 163)], f.fer, 8, angle=20, M=Ech(1, 1, 1.05))
    f.tourner([(6.2, 32), (7.6, 52), (7., 88), (7.6, 124), (8.6, 150)], f.cuir())
    f.ligature(36, 148, ((0, 7.2), (.5, 7.8), (1, 8.8)), fibre(f), 1.9)
    for y in (64, 92, 120):
        f.ligature(y - 3.6, y + 3.6, 9.4, f.cuir_rouge, 1.9)
    f.tourner([(.1, 4), (8, 5.4), (13.6, 13), (13.2, 21), (8.4, 30), (6.4, 35)], f.fer, 8, angle=20)
    f.boule(0, 17, 12.6, 4.2, f.ambre, (1, 1, .55))
    liens(f, ((28, 8, 1.25), (27, 7.4, 1.25), (25.5, 6.8, 1.25)))


@poutre("axe", expo=1.1, place=((-40, -24), (146, 162), (186, 186), (940, 940)))
def _(f):
    """Hache de Strate : un fer de roche feuilletée, sertie d'or ; le manche noirci a la longueur d'une poutre."""
    roche = f.pierre("Strates", (.80, .62, .40), (.12, .060, .045), armes.STRATES, axe="X", pas=.0135, tord=2.2, relief=.9)
    M = T(0, 838, 0) @ Ech(.79)
    fil = lisse([(-60, -68), (-79, -47), (-90, -21), (-93, 4), (-89, 29), (-77, 51), (-56, 67)], 12)
    c = np.vstack([lisse([(-6, -15), (-25, -18), (-44, -37), (-60, -68)], 12), fil[1:], lisse([(-56, 67), (-42, 37), (-25, 18), (-6, 15)], 12)[1:]])
    c[1:-1] += np.random.default_rng(4).normal(0, .30, (len(c) - 2, 2))

    def fer(d, x, y):
        g = np.floor((-x + 3.5 * np.sin(y * .07) + y ** 2 * .0026) / 8.)
        return np.clip((8.5 + 2.3 * np.sin(g * 2.4) + 1.4 * np.sin(g * 5.1)) * np.minimum(1, d / 3.4), 0, None) * np.clip(1.2 - (-x - 10) / 96, .16, 1.2)
    f.plaque(c, fer, [roche, f.fil], M, pas=.95, chant=.3, angle=24, retraits=(3, 7),
             zone=lambda d, x, y: (d < 7) & (armes.distance(x, y, [fil]) < 7.4))
    dos = np.array([(6, 15), (20, 20), (33, 12), (29, 0), (36, -13), (19, -18), (6, -15)], float)
    f.plaque(dos, lambda d, x, y: np.minimum(d * 1.2, 8.) + .8 * np.sin(x * .7), roche, M, pas=1.6, chant=.6, angle=22)
    bois = f.bois("BoisNoirci", (.16, .085, .050), (.020, .011, .009), rug=.36, relief=.75)
    f.balayer(lisse([(2, 24, 0), (-1.6, 220, 0), (1.4, 480, 0), (-1, 700, 0), (0, 882, 0)], 40), ((0, 10), (.25, 8.8), (.7, 9.2), (.92, 10), (1, 9)), bois,
              ep=((0, 11), (.5, 10), (1, 10.6)), cote=20)
    for y in (810, 866):
        f.tourner([(9.6, y - 5), (11.8, y - 3.6), (11.8, y + 3.6), (9.6, y + 5)], f.or_vif, 8, angle=20, M=Ech(1, 1, 1.25))
    f.plaque([(-11, -19), (11, -19), (15, 0), (11, 19), (0, 30), (-11, 19), (-15, 0)], lambda d, x, y: np.minimum(d * .9, 3.6) + 9.6,
             f.lisse_mat("MueSombre", (.10, .055, .028), .3, 0., .8), M, pas=2., chant=.5)
    f.facettes(9.6, 5, 5, f.cristal_jade, 8, M=M @ T(0, 0, 13.2))
    f.bague(0, 0, 13.2, 10.2, 1.8, f.or_vif, axe="z", M=M)
    for y in (18, -16):
        f.boule(0, y, 13.2, 2., f.or_vif, M=M)
    f.ligature(40, 132, ((0, 10.8), (1, 10.2)), f.cuir_rouge, 2.6)                # la prise basse
    for y in (34, 138, 300, 396, 576, 672):                                     # viroles d'or, usées là où la main passe
        f.tourner([(10, y - 5), (12, y - 3.6), (11, y), (12, y + 3.6), (10, y + 5)], f.or_vif, 40, angle=24, M=Ech(1, 1, 1.12))
    for a in (306, 582):                                                        # entailles comptées dans le bois
        for i in range(8):
            f.balayer([(-5, a + 12 + i * 9.6, 9.), (0, a + 13 + i * 9.6, 10.3), (5, a + 14 + i * 9.6, 9.)], ((0, .3), (.5, 1.3), (1, .3)), f.encre, n=8, cote=6)
    f.tourner([(.1, 2), (9, 4), (14, 12), (13, 21), (9.4, 27)], f.or_vif, 8, angle=20)
    liens(f, ((9., 10.2, 2), (9., 10.2, 2), (9.6, 10.6, 2)), tours=10)


@poutre("staff", expo=1.05, place=((-40, -25), (80, 95), (186, 186), (940, 940)))
def _(f):
    """Bâton d'Écho : bois de nervure noueux, liane, jeunes feuilles ; sous la crosse, la goutte de sève fait vibrer ses deux cercles."""
    b = f.bois("Nervure", (.50, .27, .105), (.105, .042, .016), relief=.9)
    P = np.vstack([lisse([(3, 22), (-3, 120), (3, 250), (-2, 400), (3, 560), (-3, 700), (2, 780), (20, 812), (37, 838)], 22),
                   volute(-4, 852, 44, 17, -18, .88, 90)[1:]])
    f.balayer(P, lambda t: (8.4 + 1.1 * math.sin(t * 24) + .5 * math.sin(t * 71)) * (1 if t < .74 else max(.28, 1 - (t - .74) * 2.7)), b,
              ep=lambda t: (9.2 + 1. * math.sin(t * 24)) * (1 if t < .74 else max(.28, 1 - (t - .74) * 2.7)), cote=18)
    for y, x, s in ((168, 7, 1), (352, -8, -1), (640, 7, 1)):                   # nœuds du bois
        f.boule(x, y, 2, 5.2, b, (1, 1.5, .9))
        f.balayer(lisse([(x, y, 3), (x + s * 6, y + 6, 4), (x + s * 8, y + 13, 3)], 6), ((0, 2.6), (1, .9)), b, cote=8)
    t = np.linspace(0, 1, 420)                                                  # la liane
    f.balayer(np.stack([11.8 * np.sin(t * 27), 120 + 660 * t, 12 * np.cos(t * 27)], 1), ((0, .8), (.06, 2.5), (.9, 2.1), (1, .6)), f.bois("Liane", (.30, .30, .10), (.055, .070, .022), relief=.5), cote=10)
    c = (-5, 851)
    f.bague(*c, 1, 24.5, 2.1, f.airain, axe="z")
    f.bague(*c, 2, 16., 1.6, f.laiton, axe="z")
    f.tourner(lisse([(.1, 12), (3.2, 6.6), (7.6, -1.4), (6.2, -8), (.1, -10.6)], 8), f.ambre, 32, M=T(*c, 4) @ Rz(-90), angle=80)
    for a in (40, 160, 280):
        x, y = c[0] + 24.5 * math.cos(math.radians(a)), c[1] + 24.5 * math.sin(math.radians(a))
        x2, y2 = c[0] + 10 * math.cos(math.radians(a)), c[1] + 10 * math.sin(math.radians(a))
        f.balayer([(x, y, 1), (x2, y2, 3)], 1., fibre(f), n=6, cote=6)
    for y in (64, 300, 396, 584):
        f.ligature(y - 13, y + 13, 10, fibre(f), 2.)
    f.ligature(776, 794, 10, fibre(f), 2., M=T(6, 0, 0))
    vert, nervure = f.lisse_mat("Feuille", (.13, .33, .085), .42, 0., .35), b
    for x, y, a, l in ((-10, 176, 62, 25), (10, 338, -128, 21), (-9, 438, 48, 19), (9, 622, -60, 24), (-11, 690, 118, 21), (24, 800, -58, 19)):
        f.plume(l, l * .30, vert, nervure, M=T(x, y, 6) @ Rz(a), fentes=0, courbe=.15)
    f.tourner([(.1, 3), (4.6, 6), (8.6, 17), (8, 27), (9.2, 30), (7.6, 33)], f.airain, 28, M=T(3, 0, 0))
    liens(f, ((9.4, 10.2, 2), (9.4, 10.2, 2), (9.4, 10.2, 2)), tours=10)


@poutre("necromancer", expo=1.1, place=((-40, -26), (60, 74), (130, 130), (940, 940)))
def _(f):
    """Cloche des Noms : sa poignée est devenue une hampe tournée, et les noms écrits y pendent, dans l'ordre où on les a dits."""
    bois = f.bois("BoisTourne", (.34, .150, .060), (.060, .021, .009), rug=.40, relief=.45)
    prof = [(7.4, 30), (8.6, 60), (7.6, 130), (9.6, 150), (9.6, 156), (7.4, 166), (7.8, 262), (9.8, 276), (9.8, 283), (7.4, 292), (7.2, 420), (9.8, 434), (9.8, 441), (7.6, 452),
            (7.6, 540), (9.8, 552), (9.8, 559), (7.4, 570), (7.4, 690), (9.8, 704), (9.8, 711), (7.8, 722), (8.2, 790)]
    f.tourner([(r * 1.16, y) for r, y in prof], bois, 48, angle=40)
    for y in (153, 279.5, 437.5, 555.5, 707.5):
        f.bague(0, y, 0, 11.5, 1.6, f.airain)
    f.tourner([(.1, 4), (7, 5), (11.4, 13), (10.6, 21), (7.6, 27), (9.4, 30), (8, 34)], f.airain, 40)
    B = T(0, 875, 0) @ Rx(180) @ Ech(.9)                                                   # la cloche, gueule vers le large
    p = cuve(46, 92)
    f.tourner(p, f.airain, 120, M=B)
    for y, r in ((84, 28.4), (78, 29.2), (32, 34.6), (27, 35.8), (7, 42.6)):
        f.bague(0, y, 0, r, 1.5 if y > 10 else 2.5, f.airain, M=B)
    for i in range(30):                                                          # les noms frappés autour de la robe, un par trait
        a = math.radians(i * 12)
        r = 31.6 + .6 * (i % 2)
        f.balayer([(r * math.sin(a), 66 - 3 * (i % 3), r * math.cos(a)), ((r + 1.) * math.sin(a), 46 + 2 * (i % 2), (r + 1.) * math.cos(a))], ((0, .5), (.5, 1.2), (1, .5)), f.encre, n=6, cote=6, M=B)
    f.tourner([(5.6, 90), (10.4, 92), (11.2, 99), (7.6, 103), (9.2, 108), (8.4, 114)], f.airain, 48, M=B)
    f.boule(0, -7, 0, 8.6, f.fer, M=B)
    fil = fibre(f)
    for y, x, a, l, k in ((345, 40, -6, 1., 4), (367, 52, 4, 1.15, 5), (389, 36, -3, .95, 3), (621, 50, 5, 1.1, 5), (643, 37, -5, 1., 4), (665, 46, 3, 1.05, 4)):   # entre deux étiquettes
        f.ligature(y - 2.4, y + 2.4, 9.8, fil, 1.2, tours=3)
        f.balayer(lisse([(9, y, 6), (x * .55, y + 1.4, 8), (x - 17, y, 6)], 8), .9, fil, cote=8)
        M = T(x, y, 6) @ Rz(-90 + a) @ Ry(-8 + 5 * (k % 3)) @ Ech(1.08)
        f.plaque([(-7.4 * l, 14), (-4, 18), (4, 18), (7.4 * l, 14), (7.4 * l, -16 * l), (-7.4 * l, -16 * l)], lambda d, u, v: .5 + .6 * np.sin(v * .16 + k), f.papier, M, pas=2., chant=.35)
        for i in range(k):
            f.balayer(lisse([(-4., 9.4 - 5.4 * i, 1.4), (-1.6, 10.6 - 5.4 * i, 1.5), (.4, 8.6 - 5.4 * i, 1.5), (4 - 1.9 * ((i + k) % 2), 9.8 - 5.4 * i, 1.4)], 5), ((0, .6), (.4, 1.15), (1, .5)), f.encre, cote=6, M=M)
    liens(f, ((9., 9., 2), (8.8, 8.8, 2), (9.3, 9.3, 2)), tours=10)


@poutre("bow", expo=1.04, place=((-40, -28), (12, 24), (187, 187), (785, 785), (900, 888), (940, 928)))
def _(f):
    """Arc des Nervures, couché, corde en bas : deux côtes de Titan dos à dos. Les cordons sont noués sur la corde."""
    bas, milieu = 32, 456
    for s in (1, -1):
        P = lisse([(-16, milieu - s * 40), (-16, milieu + s * 40), (-13.4, milieu + s * 150), (-4, milieu + s * 268), (11, milieu + s * 362), (22, milieu + s * 410), (28, milieu + s * 436)], 26)
        f.balayer(P, ((0, 9.4), (.3, 11.4), (.7, 8.8), (.94, 5.), (1, 3.4)), f.os, ep=((0, 9.), (.3, 9.4), (1, 3.2)),
                  section=[(math.cos(a) * (1.1 if math.cos(a) > 0 else .9), math.sin(a)) for a in np.linspace(0, 6.283, 20, endpoint=False)])
        f.balayer(lisse([(28, milieu + s * 436, 0), (37, milieu + s * 444, 0), (43, milieu + s * 436, 0)], 8), ((0, 3.6), (1, 1.2)), f.os)
        for t, l in ((.40, 9), (.60, 8), (.80, 7)):
            i = int(t * (len(P) - 1))
            q, d = P[i], P[min(len(P) - 1, i + 3)] - P[i - 3]
            f.ligature(-l, l, 12.6 - 5. * t, fibre(f), 1.9, M=T(q[0], q[1], 0) @ Rz(-math.degrees(math.atan2(d[0], d[1]))))
        for y, r in ((58, 5.6), (74, 3.6)):
            f.boule(-25 + (r < 5) * 1.4, milieu + s * y, 1, r, f.ambre, (1, 1.5, 1))
        for i in range(5):                                                      # fentes fines de l'os
            u = .16 + i * .10
            q = P[int(u * (len(P) - 1))]
            f.balayer(lisse([(q[0] - 3, q[1] - 9, 9.), (q[0] + 1.4 * (-1) ** i, q[1], 9.6), (q[0] + 2, q[1] + 10, 8.8)], 6), ((0, .15), (.5, .55), (1, .15)), f.encre, cote=6)
    f.ligature(milieu - 32, milieu + 32, 11.6, f.cuir(), 2.8, M=T(-16, 0, 0))
    for s in (1, -1):
        f.ligature(milieu + s * 37 - 4, milieu + s * 37 + 4, 12.4, fibre(f), 1.9, M=T(-16, 0, 0))
    f.corde([(bas + 4, milieu - 436, 0), (bas, milieu, 0), (bas + 4, milieu + 436, 0)], 2.3, fibre(f), brins=3, pas=9)
    for y, nom in zip(BRANCHES, SOIES):
        lien(f, y, 3.4, 3.4, nom, x=bas + 1, tours=8, r=2.2, serre=15.)


# ───────────────────────────────── prise de vue ─────────────────────────────────

def fabriquer(nom, o):
    bpy = armes.bpy
    dessin, regl = POUTRES[nom]
    suréchant = 1.5
    l = int(LARGE * 2 * o.echelle * suréchant)
    s = armes.studio(l, o.qualite, o.fils)
    s.render.resolution_x, s.render.resolution_y = l, int(round(l * HAUTE / LARGE))
    for x in bpy.data.objects:                                                   # la scène est trois fois plus large qu'une icône : les lampes reculent d'autant
        if x.type == "LIGHT" and x.name in ("Contre-jour", "Liseré bas"):
            x.location = x.location * 2.2
            x.data.size, x.data.size_y, x.data.energy = x.data.size * 2.2, x.data.size_y * 2.2, x.data.energy * 2.2 ** 2
    f = armes.Forge(s, graine=sum(map(ord, nom)))
    dessin(f)
    recaler(f, regl["place"])
    racine = bpy.data.objects.new("Racine", None)
    s.collection.objects.link(racine)
    for x in f.pieces:
        x.parent = racine
    racine.matrix_world = Rz(-90) @ Ry(regl.get("roulis", 9))                    # un rien tournée : on voit le dessus et la face
    cam = s.camera.data
    cam.type, cam.ortho_scale = "ORTHO", LARGE
    s.camera.location = (LARGE / 2, AXE - HAUTE / 2, 900)
    essais = Path(o.essais)
    essais.mkdir(parents=True, exist_ok=True)
    exr = essais / f"poutre_{nom}.exr"
    s.render.filepath = str(exr)
    bpy.ops.render.render(write_still=True)
    taille = (int(LARGE * 2 * o.echelle), int(HAUTE * 2 * o.echelle))
    im = armes.finir(exr, regl.get("halo", 1.), regl.get("expo", 1.), LARGE, taille)
    exr.unlink()
    Path(o.sortie).mkdir(parents=True, exist_ok=True)
    im.save(Path(o.sortie) / f"T_UI_Metier_{nom}.png", optimize=True)


def principal():
    q = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    q.add_argument("--kit", default="")
    q.add_argument("--sortie", required=True)
    q.add_argument("--essais", default="/tmp/poutres")
    q.add_argument("--seules", default="")
    q.add_argument("--echelle", type=float, default=1.)
    q.add_argument("--qualite", type=int, default=96)
    q.add_argument("--fils", type=int, default=4)
    o = q.parse_args()
    for nom in o.seules.split(",") if o.seules else POUTRES:
        debut = time.time()
        fabriquer(nom, o)
        print("%s %.0f s" % (nom, time.time() - debut), flush=True)


if __name__ == "__main__":
    sys.exit(principal())
