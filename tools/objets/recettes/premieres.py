"""Reliques des premières victoires : une seule au monde pour chaque donjon.

Elles partagent une signature, un anneau d'or pâle ouvert qui tient autour de l'objet sans le toucher, avec douze crans et une
treizième goutte dans l'ouverture. Le reste dit le donjon. Rien ici ne donne de force : ce sont des preuves.
"""
from __future__ import annotations

import math

import numpy as np

from . import recette
from ..atelier import formes as F
from ..atelier import matieres as M
from ..atelier import plaque as P
from ..atelier import sculpte as Q
from ..atelier.bruits import cellules, cretes, fbm, lisse
from .communs import TAU
from .forge import AMBRE, BLEU, BRAISE, CORDE, CU_V, CUIR_NOIR, FER, IV, NACRE, VERT, VIOLET, lum, reperes

OR = ("or_premier", M.orfevre, dict(graine=11))
VUE = dict(az=24, el=10, force=1.05, budget=5000)


def anneau_premier(o, centre, R, lumiere, ouvre=48.0, large=34.0, penche=(0, -16, 0), ep=0.026, nom="anneau", axe=(1, 0, 0), tour_s=26.0, autres=()):
    """La signature : un cercle ouvert, douze perles comme les heures d'un cadran, et la treizième goutte dans l'ouverture.

    `ouvre` : direction de l'ouverture en degrés, `large` : sa largeur, `penche` : rotations autour de x, y et z."""
    c = np.asarray(centre, float)
    a0, L = math.radians(ouvre + large / 2), TAU - math.radians(large)
    a = a0 + np.linspace(0, L, 400)
    cercle = lambda a: np.stack([0 * a, R * np.cos(a), R * np.sin(a)], -1)
    m = [F.tube(cercle(a), lambda t: R * ep * (0.30 + 0.70 * np.clip(np.minimum(t, 1 - t) * 9, 0, 1) ** 0.7), haut=(1, 0, 0), aplati=1.25, n=None if F.fin() else 4)]
    for k in range(12):
        p = cercle(np.array(a0 + L * (k + 0.5) / 12))
        m.append(F.boule(R * ep * 1.95, centre=p, densite=0.5) if F.fin() else F.eclat(R * ep * 2.0, 3, 6).bouge(*p))
    m = F.reunit(m)
    b = math.radians(ouvre)
    g = F.tour([(0, -0.9), (0.42, -0.72), (0.72, -0.25), (0.66, 0.22), (0.30, 0.72), (0, 1.25)]).taille(R * 0.085).matrice(F.vers((0, math.cos(b), math.sin(b))), (0, R * math.cos(b), R * math.sin(b)))
    n = np.asarray(axe, float)
    for ax, d in zip("xyz", penche):
        if d:
            m.tourne(ax, d), g.tourne(ax, d)
            n = F.rotation(ax, d) @ n
    o.ajoute(nom, m.bouge(*c), OR, vif=50, flotte=True)
    o.ajoute(nom + "_goutte", g.bouge(*c), lumiere, vif=60, flotte=True)
    p = dict(piece=nom, avec=[nom + "_goutte"], centre=[float(x) for x in c], axe=[float(x) for x in n], genre="tourne", tour_s=tour_s)
    reperes(o, axe_flottant=dict(pieces=[p, *autres], centre=p["centre"], axe=p["axe"]))


def polygone(y, z, pts):
    """Distance signée à un polygone du plan (y, z) : négative dedans."""
    a = np.asarray(pts, float)
    d, dedans = np.full(np.shape(y), 1e18), np.zeros(np.shape(y), bool)
    for (x0, y0), (x1, y1) in zip(a, np.roll(a, -1, 0)):
        ex, ey = x1 - x0, y1 - y0
        wx, wy = y - x0, z - y0
        t = np.clip((wx * ex + wy * ey) / (ex * ex + ey * ey), 0, 1)
        d = np.minimum(d, (wx - ex * t) ** 2 + (wy - ey * t) ** 2)
        if y1 != y0:
            dedans ^= ((y0 <= z) != (y1 <= z)) & (ex * (z - y0) / ey + x0 > y)
    return np.where(dedans, -1.0, 1.0) * np.sqrt(d)


def ecrit(s, h, graine=0, haut=0.30, trait=0.045, vides=0.22):
    """Une ligne d'écriture sans lettre lisible, le long de `s`. `h` : hauteur au-dessus de la ligne. Renvoie 1 sur l'encre."""
    g = np.random.default_rng(graine)
    f = g.uniform(0, TAU, 6)
    onde = lambda l, i: np.sin(s * TAU / (haut * l) + f[i])
    corps = haut * (0.24 * onde(0.62, 0) + 0.11 * onde(1.07, 1) + 0.05 * onde(2.9, 2)) + haut * 0.22
    k = np.exp(-((h - corps) / trait) ** 2)
    u = s / (haut * 0.86) + f[3]                                        # hampes et jambages, un sur deux
    i = np.floor(u)
    q = (np.sin(i * 12.9898 + f[3]) * 43758.5453) % 1
    x = (u - i - 0.5) * haut * 0.86
    k = np.maximum(k, np.exp(-((x - 0.20 * (h - haut * 0.2)) / trait) ** 2) * (q > 0.58) * lisse(h, 0.05 * haut, 0.15 * haut) * lisse(h, haut * 1.10, haut * 0.98))
    k = np.maximum(k, np.exp(-(x / trait) ** 2) * (q < 0.16) * lisse(h, -haut * 0.70, -haut * 0.58) * lisse(h, 0.25 * haut, 0.15 * haut))
    mot = 0.5 + 0.32 * onde(5.3, 4) + 0.18 * onde(2.35, 5)
    return k * lisse(mot, vides - 0.06, vides + 0.06)


def liste(y, z, demi, pas=0.52, graine=0, trait=0.030):
    """Une liste de noms gravée en travers d'une face : un nom par ligne, jamais la même longueur. Renvoie (encre, numéro de ligne)."""
    i = np.floor(z / pas)
    r = np.zeros(len(y))
    for k in np.unique(i):
        w = i == k
        g = np.random.default_rng((int(k) * 7919 + graine) % (2 ** 32))
        l = demi[w] * 0.84
        d, f = -g.uniform(0.62, 1.0), g.uniform(0.10, 1.0)
        r[w] = ecrit(y[w] * 1.0 + 40 * g.uniform(), z[w] - (k + 0.36) * pas, int(g.integers(1e6)), pas * 0.60, trait, 0.12) * lisse(y[w], l * d - 0.02, l * d + 0.02) * lisse(y[w], l * f + 0.02, l * f - 0.02)
    return r, i


def grave_mat(g, base=None, encre=NACRE, force=1.0, graine=0, **k):
    """Matière gravée : l'attribut « grave » se remplit de lumière."""
    s = (base or M.bronze)(g, graine=graine, **k)
    e = g.att("grave")
    s["couleur"] = g.mel(s["couleur"], tuple(x * 0.12 for x in encre["couleur"]), e.lisse(0.25, 0.7))
    s["lueur"], s["force"] = g.mel(encre["couleur"], encre["coeur"], e.lisse(0.5, 1.0)), e.lisse(0.30, 0.85) * force
    s["metal"] = g.mel(s.get("metal", 0.0), 0.0, e.lisse(0.3, 0.7))
    return s


# ---- La Nuit des Mille Noms -------------------------------------------------------------------------------------------
def troncon(z0, z1, demi, graine=0, casse=0.30, noms=True, ligne=None):
    """Morceau de tige carrée entre deux cassures. Les deux bords d'une même cassure ont la même forme."""
    n = 14
    zs = np.linspace(z0, z1, n)
    pr = [(0, z0)] + [(demi(z0) * 0.93, z0, "v")] + [(demi(z), z) for z in zs[1:-1]] + [(demi(z1) * 0.93, z1, "v"), (0, z1)]
    m = F.tour(pr, section=F.carre(7.0), n=4 * 150 if F.fin() else 8, phase=0 if F.fin() else math.pi / 8)
    r = np.hypot(m.v[:, 0], m.v[:, 1])
    t = np.arctan2(m.v[:, 1], m.v[:, 0])
    # cassures : on déplace les bouts en hauteur, la matière suit
    bord = lambda z, s: np.exp(-np.abs(m.v[:, 2] - z) / 0.55)
    dz = lambda z, g: casse * (np.sin(t * 2 + g * 1.7) * 0.6 + np.sin(t * 5 + g * 3.1) * 0.35) * np.clip(r / demi(z), 0, 1) + (casse * 0.5 * cretes(np.stack([m.v[:, 0], m.v[:, 1], 0 * t + z], -1), 0.7, 3, int(z * 10)) * F.fin() if F.fin() else 0)
    m.v[:, 2] += bord(z0, 0) * dz(z0, z0) + bord(z1, 1) * dz(z1, z1)
    if F.fin() and noms:
        z = m.v[:, 2]
        f = np.round(t / (math.pi / 2))
        y = np.tan(t - f * math.pi / 2) * demi(z)
        k, i = liste(y, z, demi(z), 0.84, graine + 1, 0.055)
        for q in range(1, 4):
            w = (f % 4) == q
            k[w] = liste(y[w], z[w], demi(z[w]), 0.84, graine + 31 * q, 0.055)[0]
        force = np.where(i == ligne, 1.0, 0.66) if ligne is not None else 0.66   # un seul nom plus clair que les autres
        k = k * (np.abs(y) < demi(z) * 0.90) * lisse(z, z0 + 0.25, z0 + 0.55) * lisse(z, z1 - 0.25, z1 - 0.55) * (r > demi(z) * 0.8)
        m.gonfle(0.020 * fbm(m.v, 0.9, 4, graine) - 0.05 * lisse(cretes(m.v, 1.1, 3, graine + 1), 0.74, 0.95) - 0.070 * k)
        m.att["grave"] = k * force
    return m


@recette("first_thousand_names", 24.0, **dict(VUE, pose=[("x", 26), ("z", -20)]))
def first_thousand_names(o):
    """Le clou aux mille noms. Il tenait la cloche. Il s'est cassé en cinq, et aucun morceau n'a lâché les autres."""
    B = ("bronze_noms", grave_mat, dict(graine=5, encre=NACRE, force=2.4, oxy=0.55))
    demi = lambda z: np.interp(z, [-13.0, -12.2, -8.0, 0.0, 8.0], [0.10, 0.42, 1.02, 1.62, 2.02])
    coupes = [(-13.0, -8.6), (-8.05, -4.3), (-3.75, 0.2), (0.80, 4.6)]
    for k, (a, b) in enumerate(coupes):
        m = troncon(a, b, demi, graine=3 + 40 * k, ligne=-2 if k == 2 else None)
        m.bouge(0.10 * math.sin(k * 2.1), 0.14 * math.cos(k * 1.7), 0).tourne("z", (-4, 5, -3, 4)[k])
        o.ajoute(f"tige{k}", m, B, vif=48)
    # ce qui les tient : un fil de lumière, visible seulement dans les cassures
    o.ajoute("ame", F.tube(np.array([[0.03 * math.sin(z * 3), 0.03 * math.cos(z * 2), z] for z in np.linspace(-9.4, 5.6, 40)]), 0.42, n=None if F.fin() else 4), lum("ame_nacre", NACRE, 7.0), vif=70)
    # la tête : une petite cloche écrasée, à quatre pans, avec sa couronne de noms
    tete = F.tour([(0, 5.35), (2.15, 5.35, "v"), (3.55, 5.55), (4.35, 6.30, "v"), (4.30, 6.85, "v"), (3.55, 7.35), (2.60, 8.55), (1.55, 9.35), (0, 9.65)],
                  section=F.carre(2.7), melange=lambda z: lisse(z, 10.0, 6.0), relief=lambda t, s, r, z: 0.035 * fbm(np.stack([r * np.cos(t), r * np.sin(t), z], -1), 1.0, 4, 6) - 0.10 * lisse(cretes(np.stack([r * np.cos(t), r * np.sin(t), z], -1), 1.7, 3, 7), 0.70, 0.93) + 0.10 * np.exp(-((z - 7.35) / 0.12) ** 2))
    if F.fin():
        t, z, r = np.arctan2(tete.v[:, 1], tete.v[:, 0]), tete.v[:, 2], np.hypot(tete.v[:, 0], tete.v[:, 1])
        k = ecrit(t * 4.1, z - 6.50, 91, 0.50, 0.062) * (r > 3.6) * (z > 6.0) * 0.66
        tete.gonfle(-0.07 * k)
        tete.att["grave"] = k
    o.ajoute("tete", tete, B, vif=46)
    anneau_premier(o, (0, 0, -1.6), 8.6, lum("goutte_nacre", NACRE, 6.0), ouvre=62, penche=(0, -14, 10))


# ---- Les Maillons d'Oréa -----------------------------------------------------------------------------------------------
def suie(g, graine=0, vif=1.0):
    """Fonte noire de suie, lisse, polie seulement là où les doigts passent."""
    p = g.pos()
    s = M.metal(g, (0.007, 0.0065, 0.0075), (0.026, 0.024, 0.026), (0.30, 0.285, 0.275), ((0.060, 0.020, 0.010), (0.16, 0.055, 0.020)), graine, 0.0, 0.75 * vif, 0.10, 0.36, 0.9)
    m = (g.bruit(p, 1.9, 4, 0.55, 0.3, graine + 40) * 0.8 + (1 - g.att("occ")) * 0.6).lisse(0.52, 0.86)
    s["couleur"] = g.mel(s["couleur"], (0.018, 0.016, 0.016), m)
    s["rug"] = g.mel(s["rug"], 0.88, m)
    e = g.att("grave")
    s["lueur"], s["force"] = g.mel((1.0, 0.07, 0.0), (1.0, 0.30, 0.015), e.lisse(0.5, 1.0)), e.lisse(0.25, 0.9) * 1.6
    return s


def semelle(s, cote=1):
    """L'avant d'une empreinte de botte : large aux orteils, creusée vers la cambrure."""
    b = [(-0.36, -0.13), (0.10, -0.25), (0.62, -0.38), (1.02, -0.30), (1.16, 0.02), (1.00, 0.30), (0.55, 0.36), (0.05, 0.24), (-0.36, 0.12)]
    m = P.plaque(P.trace([(x * s, z * s * cote) for x, z in b][:: cote], 0.05), lambda d, x, z: 0.03 + 0.12 * s * np.clip(d / (0.20 * s), 0, 1) ** 0.6)
    return m.deforme(lambda v: np.stack([v[:, 1], v[:, 0], v[:, 2]], 1)).retourne()


@recette("first_underways", 17.0, **dict(VUE, pose=[("x", 16)]))
def first_underways(o):
    """Sifflet de la treizième ronde. Noir de suie. Quand on marche, douze pas répondent, un peu derrière."""
    S_ = ("fonte_suie", suie, dict(graine=3))
    # le corps : un bec plat qui s'enroule en chambre ronde, comme un colimaçon de quai
    c = F.courbe([(0, 5.9, 1.35), (0, 3.6, 1.45), (0, 1.0, 1.50), (0, -1.3, 1.25), (0, -3.0, 0.10), (0, -3.2, -1.70), (0, -1.9, -2.95), (0, -0.2, -2.75), (0, 0.55, -1.45), (0, -0.25, -0.45)], 420)
    ray = lambda t: np.interp(t, [0, 0.06, 0.20, 0.42, 0.70, 0.92, 1.0], [0.92, 1.02, 1.02, 1.36, 1.72, 1.30, 0.80])
    m = F.tube(c, ray, haut=(1, 0, 0), section=F.carre(3.0), aplati=0.92)
    if F.fin():
        t = m.att["long"] / m.att["long"].max()
        a = m.att["tour"] * TAU if m.att["tour"].max() < 1.5 else m.att["tour"]
        anneaux = sum(np.exp(-((t - c_) / 0.0075) ** 2) for c_ in (0.052, 0.235, 0.262, 0.405, 0.540, 0.665))
        m.gonfle(0.018 * fbm(m.v, 1.6, 3, 4) + 0.13 * anneaux + 0.05 * np.exp(-((np.abs(np.sin(a / 2)) - 0.0) / 0.035) ** 2))
        # la fenêtre du souffle, encore rouge
        q = m.v - np.array([0, 2.55, 1.62])
        k = lisse(np.maximum(np.abs(q[:, 1] - 0.28 * q[:, 2]) - 0.70, np.abs(q[:, 2]) - 0.62), 0.06, -0.10) * (m.v[:, 0] > 0.4)
        m.gonfle(-0.62 * k)
        m.att["grave"] = lisse(k, 0.75, 1.0)
    o.ajoute("sifflet", m, S_, vif=50)
    o.ajoute("levre", F.tour([(1.02, -0.30, "v"), (1.34, -0.16), (1.34, 0.22), (1.02, 0.36, "v")], section=F.carre(3.0), ferme=True, relief=lambda t, s, r, z: 0.03 * fbm(np.stack([r * np.cos(t), r * np.sin(t), z], -1), 0.6, 3, 5)).matrice(F.vers((0, 1, 0)), (0, 5.85, 1.35)), CU_V, vif=45)
    # bélière et lacet coupé
    t = np.linspace(0, TAU, 120, endpoint=False)
    o.ajoute("beliere", F.tube(np.stack([0.12 * np.sin(2 * t), 0.95 * np.cos(t), 0.95 * np.sin(t)], 1), 0.20, ferme=True).bouge(0, -4.35, 1.45), CU_V, vif=60)
    o.ajoute("lacet", F.corde(F.courbe([(0.1, -4.6, 0.7), (0.35, -5.6, -0.4), (0.2, -5.3, -2.0), (0.45, -6.2, -3.3)], 80), 0.20, poils=0.10, graine=3), CORDE, vif=70)
    # douze pas : deux par deux, de plus en plus loin, de plus en plus légers
    pas = []
    for k in range(12):
        u = k / 11
        a = math.radians(205 + 118 * u)
        rr = 7.45 - 0.15 * u
        c0 = np.array([0.55 * (-1) ** k, rr * math.cos(a) + 0.2, rr * math.sin(a) + 0.0])
        s_ = 1.05 - 0.50 * u
        e = F.reunit([semelle(s_, (-1) ** k), F.boule((0.16 * s_, 0.34 * s_, 0.31 * s_), centre=(0, -0.80 * s_, 0.02), densite=0.5)])
        d = np.array([0, -math.sin(a), math.cos(a)])
        pas.append(e.matrice(np.stack([np.array([1.0, 0, 0]), d, np.cross([1.0, 0, 0], d)], 1), c0 + np.array([0, 0.30 * (-1) ** k * math.cos(a), 0.30 * (-1) ** k * math.sin(a)])))
    o.ajoute("pas", F.reunit(pas), ("cendre_pas", M.uni, dict(couleur=(0.42, 0.395, 0.37), rug=0.95)), vif=70, flotte=True)
    anneau_premier(o, (0, 0.1, 0), 7.5, lum("goutte_braise", BRAISE, 7.0), ouvre=-58, large=122, penche=(0, -10, 0),
                   autres=[dict(piece="pas", centre=[0.0, 0.1, 0.0], axe=[1.0, 0.0, 0.0], genre="suit", tour_s=26.0)])


# ---- La Maison de l'hôte ------------------------------------------------------------------------------------------------
def argent(g, graine=0):
    """Vieil argent : clair sur les bosses, noir dans les creux, un voile jaune où l'on ne frotte pas."""
    s = M.metal(g, (0.075, 0.068, 0.066), (0.42, 0.40, 0.37), (0.88, 0.86, 0.82), None, graine, 0.0, 0.95, 0.0, 0.26, 0.6)
    p = g.pos()
    s["couleur"] = g.mel(s["couleur"], (0.46, 0.33, 0.17), g.bruit(p, 2.2, 3, 0.55, 0.4, graine + 9).lisse(0.52, 0.72) * 0.45)
    return s


def fumee(g, graine=0, teinte=(0.62, 0.68, 0.72)):
    """Vapeur : une matière mince, plus claire sur ses plis, presque absente sur ses bords."""
    e = g.att("voile")
    return dict(couleur=teinte, rug=1.0, lueur=teinte, force=e * 0.42, alpha=e.lisse(0.0, 0.75) * 0.80, sss=0.0)


@recette("first_absent_house", 24.0, **dict(VUE, pose=[("x", -30)]))
def first_absent_house(o):
    """Couvert de l'invité. Une fourchette d'argent qui fume, comme si l'on venait de servir. Le manche attend encore une main."""
    A = ("argent_vieux", argent, dict(graine=4))
    # fourchette : un contour découpé puis cintré
    demi = lambda z: np.interp(z, [-1.0, 0.4, 2.2, 3.6, 4.4, 9.2], [0.42, 0.55, 1.35, 1.72, 1.78, 1.62])
    b = [(-0.42, -1.0, 1), (0.42, -1.0, 1), (0.55, 0.4), (1.35, 2.2), (1.72, 3.6), (1.78, 4.6), (1.66, 9.3), (1.45, 9.75, 1), (1.22, 9.3), (1.06, 5.1), (0.86, 4.55, 1), (0.66, 5.1), (0.60, 9.8), (0.42, 10.25, 1), (0.22, 9.8), (0.17, 5.1), (0.0, 4.6, 1),
         (-0.17, 5.1), (-0.22, 9.8), (-0.42, 10.25, 1), (-0.60, 9.8), (-0.66, 5.1), (-0.86, 4.55, 1), (-1.06, 5.1), (-1.22, 9.3), (-1.45, 9.75, 1), (-1.66, 9.3), (-1.78, 4.6), (-1.72, 3.6), (-1.35, 2.2), (-0.55, 0.4)]
    m = P.plaque(P.trace(b, 0.08), lambda d, x, z: 0.05 + 0.125 * np.clip(d / 0.30, 0, 1) ** 0.55 + 0.10 * lisse(z, 1.5, -0.8), tranche=0.10, relief=lambda x, z, d, c: 0.012 * fbm(np.stack([x, 0 * x + c, z], -1), 0.9, 3, 3))
    cintre = lambda v: np.stack([v[:, 1] * -1.0 + 0.72 * np.sin(np.clip((v[:, 2] + 1.0) / 11.3, 0, 1) * np.pi) ** 1.2 * -1.0 + 0.055 * v[:, 0] ** 2, v[:, 0], v[:, 2]], 1)
    o.ajoute("fourchon", m.deforme(cintre).bouge(0, 0, 2.0), A, vif=46)
    # le manche, séparé : la main de l'hôte est restée entre les deux
    man = F.tour([(0, -11.4), (0.75, -11.2), (1.28, -10.2), (1.18, -8.7), (0.66, -6.8), (0.46, -4.2), (0.44, -1.4), (0.56, -0.62, "v"), (0, -0.62)], section=lambda t: 1 / np.sqrt(np.cos(t) ** 2 / 0.40 ** 2 + np.sin(t) ** 2),
                 relief=lambda t, s, r, z: 0.05 * np.exp(-((r - 0.62 * 0 - 0.9) / 0.10) ** 2) * (z < -8.4) + 0.012 * fbm(np.stack([r * np.cos(t), r * np.sin(t), z], -1), 0.8, 3, 6))
    if F.fin():                                             # une assiette vide gravée au bout du manche
        x, z = man.v[:, 1], man.v[:, 2] + 9.75
        d = np.hypot(x, z)
        man.gonfle((-0.07 * np.exp(-((d - 0.62) / 0.055) ** 2) - 0.05 * np.exp(-((d - 0.36) / 0.045) ** 2)) * (man.v[:, 0] > 0))
    o.ajoute("manche", man.bouge(0, 0, 0.0), A, vif=46, flotte=True)
    # la serviette nouée : un nœud de lin entre les deux morceaux, sans les toucher
    l = []
    for k, (r, z, e) in enumerate(((1.10, 0.05, 0.40), (1.02, 0.62, 0.34))):
        t = np.linspace(0, TAU, 200, endpoint=False)
        l.append(F.tube(np.stack([r * np.cos(t), r * np.sin(t), z + 0.20 * np.sin(t + k)], 1), lambda s, e=e: e * (1 + 0.10 * np.sin(s * 60)), ferme=True, aplati=0.62))
    for s_, pts in ((1, [(0.9, 0.7, 0.4), (1.5, 1.8, 0.3), (1.3, 3.1, -0.9), (1.0, 3.7, -2.6)]), (-1, [(0.9, 0.7, 0.2), (1.6, 1.2, -0.9), (1.5, 1.6, -2.4), (1.1, 1.3, -3.6)])):
        c = F.courbe(pts, 120)
        q = F.tube(c, lambda t: 0.30 + 0.62 * t ** 0.8, aplati=0.22, haut=(1, 0, 0), section=F.carre(2.6))
        if F.fin():
            q.gonfle(0.09 * np.sin(q.att["tour"] * 5) * lisse(q.att["long"] / q.att["long"].max(), 0, 0.5))
        l.append(q)
    o.ajoute("serviette", F.reunit(l), ("lin_serviette", M.toile, dict(clair=(0.66, 0.61, 0.52), sombre=(0.36, 0.31, 0.24), maille=0.06, graine=3)), vif=60)
    # la vapeur : trois rubans qui s'enroulent
    for k, (y, h, ph, am) in enumerate(((-0.95, 6.4, 0.3, 0.85), (0.35, 8.2, 2.1, 1.15), (1.35, 5.2, 4.0, 0.75))):
        def vap(u, v, y=y, h=h, ph=ph, am=am):
            x = 0.4 + 0.5 * np.sin(v * 5 + ph)
            yy = y + am * np.sin(v * 5.6 + ph) * v ** 0.6 + 0.8 * v
            w = 0.95 * np.sin(np.pi * np.clip(v, 0, 1) ** 0.7) + 0.04
            return np.stack([x + (u - 0.5) * w * 0.7 * np.cos(v * 4 + ph), yy + (u - 0.5) * w, 10.8 + h * v], -1)
        q = F.nappe(vap, 40 if F.fin() else 3, 160 if F.fin() else 9)
        u, v = q.att["u"], q.att["v"]
        q.att["voile"] = np.sin(np.pi * u) ** 1.5 * lisse(v, 0, 0.18) * lisse(v, 1.0, 0.45) * (0.65 + 0.35 * np.sin(u * 14 + v * 9 + ph))
        o.ajoute(f"vapeur{k}", q, ("vapeur", fumee, {}), vif=80, flotte=True)
    anneau_premier(o, (0, 0.2, 2.6), 8.4, lum("goutte_ambre", AMBRE, 6.0), ouvre=118, penche=(0, -14, 0))


# ---- Galerie des Murmures -----------------------------------------------------------------------------------------------
def visage(p):
    """Un visage calme, à taille de main. Distance au masque plein, l'avant vers +X."""
    d = Q.ellipse(p, (0, 0, 0), (3.1, 3.9, 5.4))
    d = Q.union(d, Q.ellipse(p, (1.6, 0, -3.3), (1.6, 2.2, 1.9)), 1.2)
    d = Q.union(d, Q.chaine(p, np.array([(2.75, 0, 1.5), (3.45, 0, 0.2), (3.95, 0, -0.75)]), (0.42, 0.50, 0.66), 0.5), 0.55)
    for s in (-1, 1):
        d = Q.union(d, Q.boule(p, (3.05, s * 0.62, -0.85), 0.46), 0.35)
        d = Q.union(d, Q.chaine(p, np.array([(3.0, s * 0.55, 1.9), (2.85, s * 1.7, 2.25), (1.95, s * 2.9, 1.7)]), (0.34, 0.42, 0.25), 0.4), 0.6)
        d = Q.moins(d, Q.ellipse(p, (3.35, s * 1.72, 1.05), (0.75, 1.15, 0.72)), 0.45)
        d = Q.union(d, Q.ellipse(p, (2.05, s * 1.72, 0.88), (0.70, 0.98, 0.60)), 0.20)
        d = Q.union(d, Q.ellipse(p, (1.75, s * 2.05, -0.95), (0.95, 1.10, 0.85)), 0.8)
    d = Q.union(d, Q.ellipse(p, (2.85, 0, -2.45), (0.62, 1.25, 0.34)), 0.30)
    d = Q.union(d, Q.ellipse(p, (2.75, 0, -3.02), (0.62, 0.98, 0.36)), 0.30)
    return Q.moins(d, Q.chaine(p, np.array([(3.45, -1.25, -2.62), (3.62, 0, -2.74), (3.45, 1.25, -2.62)]), (0.05, 0.08, 0.05)), 0.10)


def miroir(g, graine=0):
    """Argent si poli qu'il rend le visage de qui regarde. Un souffle de buée sur les bords."""
    p = g.pos()
    b = g.bruit(p, 1.6, 4, 0.6, 0.3, graine).lisse(0.50, 0.74)
    k = g.att("occ").lisse(0.75, 0.30)
    return dict(couleur=g.mel((0.86, 0.90, 0.93), (0.30, 0.34, 0.40), k), metal=1.0, rug=b * 0.10 + 0.035 + k * 0.25)


BRECHE = [(-0.95, 6.4), (-0.55, 4.7), (0.25, 3.9), (0.05, 2.9), (0.85, 2.15), (0.60, 1.05), (1.35, 0.20), (1.10, -0.65), (2.05, -1.25), (2.55, -0.85), (3.05, -1.75), (5.0, -1.55), (5.4, 6.8)]


@recette("first_memory_gallery", 16.0, **dict(VUE, az=14, pose=[("z", -8), ("y", -6), ("x", 7)]))
def first_memory_gallery(o):
    """Masque au vrai visage. Le plâtre s'est ouvert, et il n'y a pas de visage dessous : seulement celui de qui regarde."""
    from .ressources import platre_mat
    PL = ("platre", platre_mat, dict(graine=3))
    # sous le plâtre, une face lisse, sans yeux ni bouche
    nue = lambda p: Q.union(Q.union(Q.ellipse(p, (-0.15, 0, 0), (2.72, 3.42, 4.95)), Q.ellipse(p, (1.25, 0, -3.0), (1.45, 1.95, 1.75)), 1.3), Q.chaine(p, np.array([(2.1, 0, 1.6), (2.75, 0, -0.6)]), (0.40, 0.62), 0.5), 0.9)
    face = lambda p: np.maximum(np.maximum(nue(p), -(nue(p) + 0.40)), 0.25 - p[..., 0])
    o.ajoute("miroir", Q.volume(face, (-0.1, -4.0, -5.6), (4.2, 4.0, 5.6), pas=0.085), ("argent_miroir", miroir, dict(graine=2)), vif=50)
    breche = lambda p: polygone(p[..., 1] + 0.10 * np.sin(p[..., 2] * 3.1), p[..., 2] + 0.10 * np.sin(p[..., 1] * 3.7 + 1), BRECHE)
    haut = lambda p: 2.75 + 0.35 * np.sin(p[..., 1] * 2.3) - p[..., 2]                     # négatif au-dessus
    cote = lambda p: 2.35 + 0.30 * np.sin(p[..., 2] * 2.0 + 0.5) - p[..., 1]                # négatif vers l'oreille
    bas = lambda p: 0.15 + 0.25 * np.sin(p[..., 1] * 2.6) - p[..., 2]
    e = 0.05
    eclats = [("visage", lambda p: -breche(p) + e, (0, 0, 0), (0, 0, 0)),
              ("front", lambda p: np.maximum(breche(p), haut(p)) + e, (0.55, 1.15, 0.95), (-10, 4, 8)),
              ("oeil", lambda p: np.maximum(np.maximum(breche(p), -haut(p)), np.maximum(cote(p) * -1, bas(p))) + e, (2.55, 3.35, 0.55), (-9, 6, 22)),
              ("tempe", lambda p: np.maximum(np.maximum(breche(p), -haut(p)), np.maximum(cote(p), bas(p))) + e, (1.20, 1.55, -1.35), (12, 0, 16)),
              ("pommette", lambda p: np.maximum(breche(p), -bas(p)) + e, (1.70, 1.05, -1.75), (14, 10, 10))]
    for k, (nom, zone, d, rot) in enumerate(eclats):
        def coque(p, zone=zone):
            f = visage(p)
            f = np.maximum(np.maximum(f, -(f + 0.50)), 0.10 - p[..., 0])
            return Q.inter(f, zone(p), 0.06)

        def rl(p):
            r = 0.02 * fbm(p, 0.7, 4, 3)
            for s_ in (-1, 1):                                    # les yeux de ce masque-ci sont ouverts : un iris gravé, tourné vers toi
                c = np.hypot((p[:, 1] - s_ * 1.72) / 0.52, (p[:, 2] - 0.86) / 0.40)
                r = r - 0.09 * np.exp(-((c - 1.0) / 0.13) ** 2) * (p[:, 0] > 1.6) - 0.20 * lisse(c, 0.50, 0.32) * (p[:, 0] > 1.6)
                y, z = p[:, 1] - s_ * 1.72, p[:, 2] - 1.42 + 0.22 * ((p[:, 1] - s_ * 1.72) / 0.95) ** 2
                r = r - 0.11 * np.exp(-(z / 0.060) ** 2) * lisse(np.abs(y), 1.0, 0.8) * (p[:, 0] > 1.4)
            d1, d2, _ = cellules(p + 0.3 * fbm(p, 0.8, 2, 4)[:, None], 2.4, 9)
            return r - 0.08 * lisse(d2 - d1, 0.045, 0.0) * lisse(fbm(p, 2.6, 2, 6), -0.05, 0.2)
        m = Q.volume(coque, (-0.2, -4.4, -5.9), (5.0, 4.4, 5.9), pas=0.082, relief=rl)
        c = (m.v.min(0) + m.v.max(0)) / 2
        for ax, r in zip("xyz", rot):
            if r:
                m.tourne(ax, r, c)
        o.ajoute(nom, m.bouge(*d), PL, vif=40, flotte=k > 0)
    anneau_premier(o, (0.6, 0.5, 0.0), 7.4, lum("goutte_violette", VIOLET, 6.0), ouvre=52, penche=(0, -12, 0))


# ---- Sous les Vannes-Basses ----------------------------------------------------------------------------------------------
@recette("first_low_sluices", 21.0, **dict(VUE, pose=[("x", 28)]))
def first_low_sluices(o):
    """Clef des quatre eaux. Une clef de vanne mouillée depuis toujours. Quatre gouttes tournent autour sans tomber."""
    W = ("bronze_mouille", bronze_mouille, dict(graine=5))
    # la tige carrée, et le carré femelle qui prend la vanne
    o.ajoute("tige", F.tour([(0, -7.4), (0.80, -7.3, "v"), (0.80, 5.0, "v"), (0, 5.1)], section=F.carre(6.0), relief=lambda t, s, r, z: 0.03 * fbm(np.stack([r * np.cos(t), r * np.sin(t), z], -1), 0.8, 4, 3) - 0.05 * lisse(cretes(np.stack([r * np.cos(t), r * np.sin(t), z * 0.5], -1), 1.0, 3, 4), 0.72, 0.93)).tourne("z", 0), W, vif=46)
    o.ajoute("carre", F.tour([(0, -6.4), (1.05, -6.6, "v"), (1.70, -6.9, "v"), (1.78, -10.0, "v"), (1.18, -10.1, "v"), (1.10, -7.6, "v"), (0, -7.5)][::-1], section=F.carre(5.0), relief=lambda t, s, r, z: 0.03 * fbm(np.stack([r * np.cos(t), r * np.sin(t), z], -1), 0.9, 4, 5) + 0.07 * np.exp(-((z + 9.35) / 0.14) ** 2) * (r > 1.4)), W, vif=46)
    # le volant : un anneau et quatre branches qui se courbent comme l'eau
    t = np.linspace(0, TAU, 260, endpoint=False)
    m = F.tube(np.stack([0 * t, 4.3 * np.cos(t), 6.6 + 4.3 * np.sin(t)], 1), lambda u: 0.62 + 0.05 * np.sin(u * TAU * 8), ferme=True, haut=(1, 0, 0), aplati=0.92)
    if F.fin():
        m.gonfle(0.04 * fbm(m.v, 0.9, 4, 7) - 0.05 * lisse(cretes(m.v, 1.2, 3, 8), 0.72, 0.94))
    o.ajoute("volant", m, W, vif=50)
    for k in range(4):
        a = math.radians(45 + 90 * k)
        s = np.linspace(0, 1, 40)
        rr, aa = 0.7 + 3.5 * s, a + 0.75 * s * (1 - 0.3 * s)
        o.ajoute(f"branche{k}", F.tube(np.stack([0 * s, rr * np.cos(aa), 6.6 + rr * np.sin(aa)], 1), lambda u: 0.52 - 0.16 * np.sin(np.pi * u), haut=(1, 0, 0), aplati=0.8), W, vif=55)
    o.ajoute("moyeu", F.boule((0.95, 1.12, 1.12), centre=(0, 0, 6.6)), CU_V, vif=50)
    # quatre eaux, quatre couleurs : la marée, la sève, la pluie des toits, la vanne
    eaux = [((0.015, 0.26, 0.95), 2, 6.9, 1.25), ((1.0, 0.30, 0.008), 166, 7.2, 1.12), ((0.02, 0.62, 0.26), 214, 7.4, 1.20), ((0.36, 0.10, 1.0), 314, 7.2, 1.12)]
    for k, (c, a, r, s) in enumerate(eaux):
        a = math.radians(a)
        d = np.array([0, -math.sin(a), math.cos(a)])
        g = F.tour([(0, -1.15), (0.62, -0.98), (1.02, -0.32), (0.92, 0.32), (0.45, 1.05), (0.13, 1.85), (0, 2.25)]).taille(s).matrice(F.vers(-d), np.array([1.0 * math.sin(a * 2), r * math.cos(a) * 0.86, 1.2 + r * math.sin(a) * 0.98]))
        o.ajoute(f"eau{k}", g, (f"eau{k}", goutte_eau, dict(teinte=c, graine=k)), vif=70, flotte=True)
    # l'eau ne sèche pas : quelques gouttes et un filet au bout
    g = np.random.default_rng(8)
    l = []
    for k in range(26):
        z = g.uniform(-6.5, 4.6)
        f = g.integers(0, 4)
        y = g.uniform(-0.6, 0.6)
        q = np.array([0.82, y, z]) if f % 2 == 0 else np.array([y, 0.82, z])
        e = g.uniform(0.09, 0.22)
        l.append(F.boule((e, e, e * 1.35), centre=q, densite=0.4))
    if F.fin():
        o.ajoute("perles", F.reunit(l), ("eau_perle", goutte_eau, dict(teinte=(0.8, 0.92, 0.96), graine=9, clair=True)), vif=70)
    o.ajoute("filet", F.tour([(0, -13.2), (0.36, -12.9), (0.44, -12.4), (0.20, -11.6), (0.12, -10.9), (0.34, -10.2), (0.9, -9.95), (0, -9.9)]), ("eau_perle", goutte_eau, dict(teinte=(0.8, 0.92, 0.96), graine=9, clair=True)), vif=70)
    anneau_premier(o, (0, 0, -0.6), 9.0, lum("goutte_bleue", BLEU, 6.0), ouvre=34, penche=(0, -12, 0),
                   autres=[dict(piece="eau0", avec=["eau1", "eau2", "eau3"], centre=[0.0, 0.0, 1.2], axe=[1.0, 0.0, 0.0], genre="tourne", tour_s=11.0)])


def bronze_mouille(g, graine=0):
    """Cuivre qui ne sèche jamais : vert partout, brun là où l'on tourne, une pellicule d'eau dessus."""
    s = M.metal(g, *M.CUIVRE, M.VERDET, graine, 0.0, 0.55, 1.0, 0.38, 0.6)
    p = g.pos()
    v = g.bruit(p, 1.1, 4, 0.6, 0.4, graine + 4).lisse(0.40, 0.62)
    s["vernis"], s["vernis_rug"], s["rug"] = v * 0.7 + 0.3, 0.04, s["rug"] * 0.8
    return s


def goutte_eau(g, teinte=(0.02, 0.3, 1.0), graine=0, clair=False):
    """Goutte d'eau colorée : pleine au cœur, un reflet net, une petite lumière à elle."""
    if clair:
        return dict(couleur=(0.93, 0.98, 1.0), rug=0.02, ior=1.33, verre=True)
    r = g.rasant().lisse(0.0, 0.75)
    v = g.bruit(g.pos(), 0.9, 3, 0.5, 0.8, graine).lisse(0.35, 0.65)
    c = g.mel(tuple(x * 0.45 for x in teinte), teinte, v)
    return dict(couleur=c, rug=0.05, vernis=1.0, vernis_rug=0.02, lueur=teinte, force=(1 - r) * 0.55 + 0.12)


# ---- Le Greffe des Serments ----------------------------------------------------------------------------------------------
def barbe_mat(g, graine=0, clair=(0.74, 0.69, 0.60), sombre=(0.115, 0.088, 0.072), encre=0.0):
    """Barbes de plume barrée : l'attribut « bande » fait les raies, « v » dit où l'encre a monté."""
    p = g.pos()
    b, v = g.att("bande"), g.att("v")
    raie = (b * TAU + (g.bruit(p, 1.1, 3, 0.55, 0, graine) - 0.5) * 2.2).sin().lisse(0.05, 0.62)
    c = g.mel(clair, sombre, raie * 0.88)
    fil = (g.att("barbe") * TAU).sin() * 0.5 + 0.5
    c = g.mel(c, tuple(x * 0.42 for x in clair), fil.lisse(0.35, 0.95) * 0.40)
    e = (v + (g.bruit(p * (1, 2.0, 0.5), 0.7, 4, 0.6, 0, graine + 5) - 0.5) * 0.55).lisse(0.52, 0.22) * encre
    c = g.mel(c, (0.008, 0.009, 0.020), e)
    return dict(couleur=c, rug=0.52 - e * 0.36, relief=fil * 0.010, voile=0.25)


def lame_plume(cote, L, W, z0, z1, axe, fentes=(), epaule=0.115):
    """Un côté de la plume entre deux hauteurs. Les barbes montent en oblique, comme les vraies."""
    larg = lambda t: W * np.interp(t, [0, 0.17, 0.24, 0.40, 0.70, 0.88, 0.97, 1.0], [0, 0.02, 0.50, 0.88, 1.0, 0.86, 0.42, 0.03])

    def f(u, v):
        t = z0 + (z1 - z0) * v
        w = larg(t) * (1.0 if cote < 0 else 0.66) * u ** 0.92
        for q, l in fentes if F.fin() else ():
            w = w * (1 - 0.72 * np.exp(-((t - q) / l) ** 2) * u ** 2.0)
        b = axe(t + epaule * u ** 1.25 * lisse(1 - t, 0.0, 0.30))
        return b + np.stack([0.24 * w * u, cote * w, 0 * w], -1)
    m = F.nappe(f, 60 if F.fin() else 4, 460 if F.fin() else 9)
    u, v = m.att["u"], m.att["v"]
    t = z0 + (z1 - z0) * v
    m.att["bande"], m.att["barbe"] = t * 11.0 + 0.10 * u, t * 150.0
    m = F.epaissit(m, 0.055)
    return m if cote < 0 else m.retourne()


def cursive(mots, graine=0):
    """Une ligne de mots en boucles liées : (avance, hauteur, vitesse verticale), sans une seule vraie lettre."""
    g = np.random.default_rng(graine)
    x, X, H = 0.0, [], []
    q = np.linspace(0, TAU, 40, endpoint=False)
    for n in mots:
        for k in range(n):
            h = g.choice([0.42, 0.46, 0.40, 1.0, 0.95, -0.55], p=[0.26, 0.20, 0.18, 0.16, 0.10, 0.10])
            w = 0.62 + 0.16 * g.uniform()
            X.append(x + w * q / TAU - (0.30 if abs(h) > 0.5 else 0.24) * np.sin(q)), H.append(h * (1 - np.cos(q)) / 2)
            x += w
        X.append(x + 0.75 * q / TAU), H.append(0.05 * np.sin(q))
        x += 0.75
    return np.concatenate(X), np.concatenate(H)


@recette("first_oath_registry", 25.0, **dict(VUE, pose=[("x", -34), ("z", 6)]))
def first_oath_registry(o):
    """Plume qui ne raye plus. Brisée en deux, recousue de fil rouge. Derrière elle, l'encre s'écrit toute seule dans l'air."""
    L, W, coup = 23.0, 2.15, 0.53
    axe = lambda t: np.stack([0.35 * np.sin(t * 2.2), 1.9 * t ** 2 - 0.3 * t, L * t], -1)
    HA = ("hampe", M.ivoire, dict(graine=6, clair=(0.80, 0.72, 0.56), sombre=(0.44, 0.35, 0.22)))
    d, c0 = np.array([0.30, 0.55, 1.55]), axe(np.array(coup))
    haut = lambda m: m.tourne("x", -8, c0).bouge(*d)                 # le morceau d'en haut a glissé, le fil le retient
    for s_, fb, fh in ((-1, ((0.34, 0.010), (0.47, 0.008)), ((0.68, 0.010), (0.83, 0.012))), (1, ((0.41, 0.009),), ((0.62, 0.008), (0.76, 0.011), (0.90, 0.010)))):
        n = "gd"[s_ > 0]
        o.ajoute("barbes_bas_" + n, lame_plume(s_, L, W, 0.17, coup - 0.004, axe, fb), ("barbes_encre", barbe_mat, dict(graine=4, encre=1.0)), vif=70)
        o.ajoute("barbes_haut_" + n, haut(lame_plume(s_, L, W, coup + 0.004, 1.0, axe, fh)), ("barbes", barbe_mat, dict(graine=4)), vif=70, flotte=True)
    o.ajoute("hampe_bas", F.tube(axe(np.linspace(0.0, coup, 160)), lambda u: 0.42 - 0.12 * u, n=None if F.fin() else 5), HA, vif=50)
    o.ajoute("hampe_haut", haut(F.tube(axe(np.linspace(coup, 0.99, 160)), lambda u: 0.30 - 0.25 * u, n=None if F.fin() else 4)), HA, vif=50, flotte=True)
    if F.fin():                                                       # duvet à la naissance des barbes
        g, l = np.random.default_rng(5), []
        for k in range(46):
            t, s_ = g.uniform(0.145, 0.235), (-1) ** k
            e = g.uniform(0.7, 1.9)
            l.append(F.tube(F.courbe([axe(np.array(t)), axe(np.array(t + 0.02)) + [g.uniform(-0.3, 0.4), s_ * e * 0.55, 0.1], axe(np.array(t + 0.05)) + [g.uniform(-0.5, 0.6), s_ * e, g.uniform(-0.6, 0.6)]], 16), lambda u: 0.030 * (1 - 0.7 * u), n=5))
        o.ajoute("duvet", F.reunit(l), ("duvet", M.uni, dict(couleur=(0.62, 0.57, 0.50), rug=0.9)), vif=80)
    # le bec taillé, noir d'encre
    o.ajoute("bec", F.tour([(0, -2.3), (0.05, -2.25), (0.24, -1.3), (0.44, -0.4), (0.45, 0.9, "v"), (0, 0.9)], section=lambda t: 1 - 0.30 * lisse(np.cos(t), 0.2, 0.9)), ("encre_bec", M.uni, dict(couleur=(0.010, 0.009, 0.016), rug=0.10)), vif=50)
    # le laçage : un seul fil rouge, d'un bord à l'autre de la cassure
    bord = lambda y: 0.115 * L * (abs(y) / (W * (0.90 if y < 0 else 0.60))) ** 1.25
    R = F.rotation("x", -8)
    pts = []
    for k in range(11):
        y = -1.55 + 2.65 * k / 10
        q = c0 + np.array([0.24 * abs(y) + 0.02, y, bord(y)])
        q = q + np.array([0.13, 0, -0.62]) if k % 2 == 0 else c0 + R @ (q - c0 + np.array([0.13, 0, 0.55])) + d
        pts.append(q)
    lac = []
    for a, b in zip(pts[:-1], pts[1:]):
        lac += [a - [0.16, 0, 0], a + [0.03, 0, 0], (a + b) / 2 + [0.22, 0, 0], b + [0.03, 0, 0]]
    lac += [pts[-1] - [0.16, 0, 0]]
    fil = ("fil_rouge", M.corde, dict(clair=(0.70, 0.045, 0.026), sombre=(0.30, 0.012, 0.012), graine=2))
    o.ajoute("laçage".replace("ç", "c"), F.tube(F.courbe(lac, 420), 0.115, n=None if F.fin() else 3), fil, vif=60)
    q = pts[-1]
    o.ajoute("bout_fil", F.tube(F.courbe([q + [0.05, 0, 0], q + [0.5, 0.7, 0.15], q + [0.4, 1.3, -0.7], q + [0.6, 1.1, -1.8], q + [0.5, 1.5, -2.6]], 70), 0.10, n=None if F.fin() else 3), fil, vif=60)
    # l'encre qui s'écrit seule : la phrase part du bec et suit l'anneau
    c, r = np.array([0.1, 1.0, 9.9]), 6.25
    x, h = cursive((4, 3, 4), 12)
    a = math.radians(-104) + x / r * 1.22
    e = 2.0
    p = np.stack([0.9 + 0.12 * np.sin(x), (r - h * e) * np.cos(a) + c[1], (r - h * e) * np.sin(a) + c[2]], 1)
    p = np.concatenate([F.courbe([(0.0, 0.0, -2.2), (0.5, 0.1, -0.4), (0.8, 0.0, 1.8), p[0]], 40)[:-1], p])
    v = np.abs(np.gradient(np.concatenate([np.zeros(39), h])))
    ep = 0.085 + 0.105 * v / v.max()
    o.ajoute("phrase", F.tube(p, lambda u: np.interp(u, np.linspace(0, 1, len(ep)), ep) * np.clip((1 - u) * 14, 0.2, 1), n=None if F.fin() else 3), ("encre_vive", encre_vive, {}), vif=70, flotte=True)
    anneau_premier(o, c, 9.0, lum("goutte_encre", BLEU, 5.0), ouvre=162, penche=(0, -12, 0))


def encre_vive(g):
    """Encre qui n'a pas fini de sécher : noire au cœur, bleue sur la tranche, comme éclairée par ce qu'elle dit."""
    r = g.rasant().lisse(0.10, 0.75)
    return dict(couleur=(0.010, 0.016, 0.060), rug=0.06, vernis=1.0, vernis_rug=0.03, lueur=g.mel((0.02, 0.16, 1.0), (0.05, 0.42, 1.0), r), force=r * 0.85 + 0.32)
