"""Les pièces du récit : ce que DONJONS.md raconte des Maillons d'Oréa, à l'échelle d'une personne."""
from __future__ import annotations

import numpy as np

from .bruits import lisse, volume
from .formes import Maille, SOL, alea, appareil, balayage, bloc, boite, courbe, ecaille, grille, oriente, os_long, pavage, plan, pose, rectangle, tournage
from .kit import CASE, GABARIT, PIECE, RIVE, arche, berniques, carapace, carte_voute, collier, corde, gravats, lampe_seve, mur, pierres, rivet, sabot, voute_z
from .kit_portes import DEMI, EPAIS, FLECHE, NAISSANCE, anneau_rompu, chaine, hauteur_porte, maillon

BARREAUX, PAS_BARREAU = 40, 0.28           # quarante barreaux ; en comptant d'en haut, le dernier manque
FUT = 1.62                                 # rayon du puits de l'échelle


# ---- 1. l'échelle des pêcheurs -------------------------------------------------------------------------------------------------
def voute_percee(d=0):
    """Case de voûte ouverte en son centre : le puits de l'échelle. Dix plaques rayonnent autour d'un anneau d'os."""
    m, r = Maille(), alea("voute_percee")
    zs, a = GABARIT[PIECE]
    carte = carte_voute(zs, a)
    n = 12
    an = np.linspace(0, 2 * np.pi, n + 1) + 0.13
    bord = lambda t: np.array([np.cos(t), np.sin(t)]) * RIVE / max(abs(np.cos(t)), abs(np.sin(t)))
    polys = []
    for t0, t1 in zip(an, an[1:]):
        p = [FUT * np.array([np.cos(t0), np.sin(t0)]), bord(t0)]
        coin = [c for c in np.radians([45, 135, 225, 315, 405]) if t0 < c < t1]
        p += [bord(c) for c in coin] + [bord(t1), FUT * np.array([np.cos(t1), np.sin(t1)])]
        polys.append(np.array(p))
    carapace(m, polys, carte, r, d, lueur=0.9)
    k = (36, 20, 12, 8)[d]
    t = np.linspace(0, 2 * np.pi, k, endpoint=False)
    z = voute_z(FUT * np.cos(t), FUT * np.sin(t), zs, a)
    balayage(m, np.column_stack([FUT * np.cos(t), FUT * np.sin(t), z - 0.03]), 0.17, "Os", cotes=(10, 7, 5, 4)[d], ferme=True, haut=(0, 0, 1), c=(0.55, 0.2, 0.3, 0))
    return m


def puits_echelle(d=0):
    """Le fût qui monte au quai, et l'échelle de quarante barreaux. Sol de la pièce à z = 0, trappe à 11,6 m."""
    m, r = Maille(), alea("puits_echelle")
    zb, zh = GABARIT[PIECE][0] + 1.2, 11.7
    tour = 2 * np.pi * FUT
    carte = lambda q: np.column_stack([(FUT + 0.04 - q[:, 2]) * np.cos(q[:, 0] / FUT), (FUT + 0.04 - q[:, 2]) * np.sin(q[:, 0] / FUT), q[:, 1]])
    liste = [p + (0, zb) for p in appareil(tour, zh - zb, 5, assises=(0.30, 0.46), longueurs=(0.5, 1.0))]
    if d < 3:
        pierres(m, liste, r, d, carte=carte)
    else:
        grille(m, carte, np.linspace(-tour / 2, tour / 2, 9), [zb, zh], "Calcaire")
    k = (36, 20, 12, 8)[d]
    t = np.linspace(0, 2 * np.pi, k, endpoint=False)
    balayage(m, np.column_stack([(FUT + 0.02) * np.cos(t), (FUT + 0.02) * np.sin(t), 0 * t + zh]), (0.16), "Cuivre", cotes=(8, 6, 4, 4)[d], ferme=True, haut=(0, 0, 1), c=(0.55, 0.2, 0.5, 0))
    # la trappe, ouverte, et un bout de ciel
    boite(m, (2.5, 0.09, 2.5), "Bois", o=(0, FUT + 0.35, zh + 1.25), biseau=0.02, d=d, r=r, fil=2, ton=0.6)
    for x in (-0.8, 0.8):
        boite(m, (0.16, 0.13, 2.5), "Cuivre", o=(x, FUT + 0.35, zh + 1.25), biseau=0.01, d=d, r=r, fil=2)
    # l'échelle
    y = FUT - 0.34
    haut = BARREAUX * PAS_BARREAU + 0.35
    for g in (-0.27, 0.27):
        q = np.column_stack([np.full(9, g) + r.normal(0, 0.004, 9), np.full(9, y), np.linspace(-0.05, haut, 9)])
        balayage(m, q, 0.036, "Bois", cotes=(8, 6, 4, 4)[d], c=(0.55, 0.1, 0.4, 0))
    for i in range(1, BARREAUX + 1):                        # i compte depuis la trappe
        z = (BARREAUX - i + 1) * PAS_BARREAU
        if i == BARREAUX:                                   # le quarantième : deux moignons
            for g in (-1, 1):
                balayage(m, [(g * 0.27, y, z), (g * 0.19, y - 0.01, z - 0.005)], np.array([0.023, 0.010]), "Bois", cotes=5)
            continue
        if d < 3 or i % 3 == 0:
            q = [(-0.29, y, z), (0, y - 0.004, z - 0.006 * (i % 5 == 0)), (0.29, y, z)]
            balayage(m, q, np.array([0.021, 0.018, 0.021]), "Bois", cotes=(7, 5, 3, 3)[d], c=(r.uniform(0.35, 0.8), 0.05, 0.6, 0), dec=(r.uniform(), r.uniform()))
        if d == 0:
            for g in (-0.27, 0.27):
                corde(m, [(g - 0.045, y - 0.03, z + 0.03), (g + 0.045, y - 0.042, z), (g - 0.045, y - 0.03, z - 0.03)], 0.007, 1)
        if i == BARREAUX - 1:                               # la phrase gravée
            c = plan((0, y - 0.030, z), (1, 0, 0), (0, 0, 1), (0, -1, 0))
            q = np.array([(-0.17, -0.075), (0.17, -0.075), (0.17, 0.075), (-0.17, 0.075)])
            boite(m, (0.37, 0.022, 0.18), "Bois", o=(0, y - 0.018, z), biseau=0.004, d=d, r=r, fil=0, ton=0.7)
            m.ajoute(c(np.column_stack([q, np.zeros(4)])), [(0, 1, 2), (0, 2, 3)], [(0.06, 0.97), (0.94, 0.97), (0.94, 0.53), (0.06, 0.53)], "Ecrits", n=np.tile((0, -1.0, 0), (4, 1)), c=np.tile((0.7, 0, 0, 0), (4, 1)))
    for z in np.arange(6.4, 11.4, 1.6):
        for g in (-0.27, 0.27):
            balayage(m, [(g, y, z), (g * 1.02, y + 0.36, z)], 0.018, "Cuivre", cotes=5 if d < 2 else 3)
    return m


# ---- 3. le réfectoire -------------------------------------------------------------------------------------------------------------
def table(d=0):
    """La longue table : trente places, trente assiettes propres, un écriteau. 9,40 m le long de X."""
    m, r = Maille(), alea("table")
    l = 9.4
    for i, y in enumerate((-0.40, -0.135, 0.135, 0.40)):
        coupe = r.uniform(-1.5, 1.5)
        for a, b in ((-l / 2, coupe), (coupe, l / 2)):
            boite(m, (b - a - 0.012, 0.255, 0.075), "Bois", o=((a + b) / 2, y, 0.80 + r.uniform(-0.003, 0.003)), biseau=0.014, d=d, r=r, fil=0, ton=r.uniform(0.35, 0.75))
    for x in np.linspace(-l / 2 + 0.7, l / 2 - 0.7, 5):      # tréteaux d'os liés de cuivre
        for g in (-1, 1):
            os_long(m, [(x, g * 0.46, -0.02), (x, g * 0.34, 0.35), (x, g * 0.24, 0.78)], 0.055, 0.045, r, max(d, 1), cotes=9, pas=0.16, tete=0.9)
        boite(m, (0.10, 0.92, 0.09), "Bois", o=(x, 0, 0.715), biseau=0.012, d=d, r=r, fil=1, ton=0.4)
        boite(m, (0.055, 0.70, 0.055), "Bois", o=(x, 0, 0.30), biseau=0.01, d=d, r=r, fil=1, ton=0.4)
    for g in (-1, 1):                                       # deux bancs
        for k in (-1, 1):
            boite(m, (l / 2 - 0.10, 0.32, 0.06), "Bois", o=(k * l / 4, g * 1.02, 0.46), biseau=0.014, d=d, r=r, fil=0, ton=r.uniform(0.4, 0.7))
            for x in (0.35, l / 4, l / 2 - 0.45):
                boite(m, (0.07, 0.28, 0.44), "Bois", o=(k * x, g * 1.02, 0.215), biseau=0.01, d=d, r=r, fil=2, ton=0.35)
    for i in range(15):                                     # trente places
        for g in (-1, 1):
            x = -l / 2 + 0.36 + i * (l - 0.72) / 14 + r.uniform(-0.02, 0.02)
            un = Maille()
            if d < 3:
                tournage(un, [(0.084, 0.0), (0.122, 0.018), (0.118, 0.024), (0.088, 0.012), (0.075, 0.006), (0.0, 0.006)][:: 1 if d < 2 else 2], "Os", cotes=(16, 10, 6, 6)[d], vif=9, c=(r.uniform(0.6, 0.95), 0.0, 0.4, 0))
                m.joint(un, pose(x, g * 0.34, 0.838))
            if d < 2:                                       # la cuillère, à droite de celui qui s'assoit
                u = -g
                balayage(m, [(x + u * 0.155, g * 0.40, 0.845), (x + u * 0.155, g * 0.29, 0.848)], np.array([0.006, 0.004]), "Cuivre", cotes=4, c=(0.8, 0, 0.8, 0))
                balayage(m, [(x + u * 0.155, g * 0.295, 0.846), (x + u * 0.155, g * 0.262, 0.843), (x + u * 0.155, g * 0.235, 0.846)], np.array([(0.004, 0.004), (0.006, 0.018), (0.003, 0.005)]), "Cuivre", cotes=6, c=(0.8, 0, 0.8, 0), haut=(0, 0, 1))
    # l'écriteau, au bout de la table
    x = l / 2 - 0.16
    boite(m, (0.035, 0.62, 0.30), "Bois", o=(x, 0, 1.02), biseau=0.006, d=d, r=r, fil=1, ton=0.65)
    c = plan((x + 0.0185, 0, 1.02), (0, 1, 0), (0, 0, 1), (1, 0, 0))
    for o, s in ((x + 0.0185, 1), (x - 0.0185, -1)):
        q = np.array([(o, -s * 0.29, 0.885), (o, s * 0.29, 0.885), (o, s * 0.29, 1.155), (o, -s * 0.29, 1.155)])
        m.ajoute(q, [(0, 1, 2), (0, 2, 3)], [(0.06, 0.47), (0.94, 0.47), (0.94, 0.03), (0.06, 0.03)], "Ecrits", n=np.tile((s, 0, 0), (4, 1)), c=np.tile((0.75, 0, 0, 0), (4, 1)))
    return m


def mur_craie(d=0):
    """Mur du réfectoire : un enduit d'ardoise, une croix par oublié."""
    m = mur(PIECE, 1, d)
    r = alea("craie")
    l, h = 3.30, 2.20
    o = plan((0, -0.105, 0.55))
    boite(m, (l + 0.10, 0.09, h + 0.10), "Dalle", o=(0, -0.055, 0.55 + h / 2), biseau=0.02, d=d, r=r, ton=0.35, creux=0.2)
    q = np.array([(-l / 2, 0), (l / 2, 0), (l / 2, h), (-l / 2, h)])
    m.ajoute(o(np.column_stack([q, np.zeros(4)])), [(0, 1, 2), (0, 2, 3)], [(0, 1), (0.97, 1), (0.97, 0.02), (0, 0.02)], "Craie", n=np.tile((0, -1.0, 0), (4, 1)))
    for z in (0.50, 0.55 + h + 0.05):
        boite(m, (l + 0.36, 0.16, 0.10), "Bois", o=(0, -0.10, z), biseau=0.016, d=d, r=r, fil=0, ton=0.45)
    if d < 2:                                               # la craie qui reste
        boite(m, (0.07, 0.02, 0.02), "Os", o=(1.22, -0.15, 0.565), biseau=0.006, d=d, r=r, ton=1.0)
        boite(m, (0.045, 0.02, 0.02), "Os", o=(1.32, -0.14, 0.565), biseau=0.006, d=d, r=r, ton=1.0)
    return m


# ---- 4. le puits de la chaîne --------------------------------------------------------------------------------------------------------
def margelle(d=0, v=0):
    """Garde-corps du puits, au bord d'une case. Le vide est vers +Y, la galerie vers -Y."""
    m, r = Maille(), alea("margelle", v)
    for o, u, w, y in (((0, -0.26, 0), (1, 0, 0), (0, -1, 0), 0), ((0, 0.02, 0), (-1, 0, 0), (0, 1, 0), 1)):
        pierres(m, appareil(CASE, 0.98, 21 + v + y, assises=(0.28, 0.38), longueurs=(0.5, 1.2), z0=-0.12), r, d, carte=plan(o, u, (0, 0, 1), w))
    x = -RIVE
    while x < RIVE - 0.01:                                  # le couronnement, poli par les mains
        l = min(r.uniform(0.7, 1.3), RIVE - x)
        l = RIVE - x if RIVE - x - l < 0.4 else l
        boite(m, (l - 0.01, 0.42, 0.13), "Dalle", o=(x + l / 2, -0.12, 0.915), biseau=0.035, d=d, r=r, fil=0, ton=r.uniform(0.55, 0.85))
        x += l
    a = np.linspace(-RIVE, RIVE, 9 if d < 2 else 4)         # la corde va d'une colonne à l'autre
    corde(m, np.column_stack([a, 0 * a - 0.12, 1.24 - 0.10 * np.cos(a / RIVE * np.pi / 2)]), 0.024, d)
    return m


def paroi_puits(v=0, d=0, haut=False):
    """Un pan du puits, 4 m de large : carapace nue, 26 m vers le bas ou 22 m vers le haut. La pièce est vers +Y."""
    m, r = Maille(), alea("paroi", v, haut)
    z0, z1 = (GABARIT[PIECE][0] - 0.2, 24.0) if haut else (-26.0, -0.02)
    pied = (lambda x: sum(GABARIT[PIECE]) - GABARIT[PIECE][1] * (1 - arche(x)) + 0.02) if haut else (lambda x: -99.0)
    carte = lambda q: np.column_stack([-q[:, 0], q[:, 2] - 0.05 - 0.35 * lisse(np.abs(q[:, 1]), 6 if haut else 2, 9) * np.cos(q[:, 0] * np.pi / CASE) ** 2 * (0.6 + 0.4 * np.sin(q[:, 1] * 0.7 + v)), np.maximum(q[:, 1], pied(q[:, 0]))])
    n = int(CASE * (z1 - z0) / (2.4 if d < 2 else 4.5))
    carapace(m, [p + (0, z0) for p in pavage(CASE, z1 - z0, n, r.integers(1 << 30))], carte, r, max(d, 1), h=0.08, lueur=1.0, bombe=0.10)
    return m


def colonne(d=0, v=0):
    """Os debout au bord du puits : il porte la voûte et tient le garde-corps. Une lampe pend de son collier, côté vide (+Y)."""
    m, r = Maille(), alea("colonne", v)
    zs = GABARIT[PIECE][0]
    os_long(m, [(0, 0, -0.5), (0.02, 0.01, zs * 0.3), (-0.02, 0.015, zs * 0.7), (0, 0, zs + 0.30)], 0.27, 0.27, r, d, cotes=13, tete=0.85, haut=(1, 0, 0))
    sabot(m, (0, 0, 0), 0.40, d)
    collier(m, (0.0, 0.0, zs * 0.60), 0.262, d)
    n = (9, 6, 4, 3)[d]
    balayage(m, courbe([(0, 0.24, zs * 0.60), (0, 0.46, zs * 0.60 + 0.22), (0, 0.74, zs * 0.60 + 0.24), (0, 0.82, zs * 0.60 + 0.12)], n), np.linspace(0.030, 0.017, n), "Cuivre", cotes=6 if d < 2 else 4, c=(0.5, 0.1, 0.5, 0))
    m.joint(lampe_seve(d, 1.15), pose(0, 0.82, zs * 0.60 + 0.11))
    return m


def eau_puits(d=0):
    """L'eau au fond : une case, plate, qui luit un peu."""
    m = Maille()
    grille(m, SOL, [-RIVE, RIVE], [-RIVE, RIVE], "Eau")
    return m


def grande_chaine(n=11, d=0, v=0):
    """La chaîne d'Oréa : maillons de 4,20 m à étai. Origine au milieu ; elle traverse la pièce de haut en bas."""
    l, e = 4.2, 0.46
    m = chaine(n, l, e, d, haut=n * (l - 2 * e * 1.04) / 2, etai=True, graine=11 + v, large=0.60)
    r = alea("grande_chaine", v)
    if d < 2:
        for k in range(26 if d == 0 else 12):               # colonies de berniques sur le fer
            z = r.uniform(-12, 8)
            i = int((n * (l - 2 * e * 1.04) / 2 - z) / (l - 2 * e * 1.04))
            a = r.choice((-1, 1))
            c = np.array([a * (l * 0.30 - e + 0.02), 0, z])
            u = np.array([a * 0.75, r.choice((-1, 1)) * 0.65, 0.0])
            p = c + u * e
            if i % 2:
                p, u = np.array([-p[1], p[0], z]), np.array([-u[1], u[0], 0])
            for _ in range(4):
                s = r.uniform(0.04, 0.10)
                t0 = np.cross(u, (0, 0, 1.0))
                q = p + t0 / np.linalg.norm(t0) * r.normal(0, 0.06) + (0, 0, r.normal(0, 0.14)) - u / np.linalg.norm(u) * 0.02
                un = Maille()
                tournage(un, [(1.0, -0.4), (0.86, 0.20), (0.42, 0.66), (0.10, 0.80), (0, 0.76)], "Os", cotes=6, vif=9, c=(r.uniform(0.2, 0.6), 0.35, 0.5, 0), tuile=0.5)
                w = u / np.linalg.norm(u)
                t1 = np.cross(w, (0, 0, 1.0)); t1 /= np.linalg.norm(t1)
                g = np.eye(4)
                g[:3, 0], g[:3, 1], g[:3, 2], g[:3, 3] = t1 * s, np.cross(w, t1) * s, w * s, q
                m.joint(un, g)
    return m


# ---- objets de règle : ce que le joueur touche ----------------------------------------------------------------------------------------------
def foyer(d=0):
    """Point de reprise : une vasque de cuivre sur trois os, braises entretenues par les ancriers."""
    m, r = Maille(), alea("foyer")
    k = (22, 14, 9, 6)[d]
    for i in range(3):
        a = i * 2 * np.pi / 3 + 0.4
        c, s = np.cos(a), np.sin(a)
        os_long(m, [(c * 0.50, s * 0.50, -0.02), (c * 0.34, s * 0.34, 0.35), (c * 0.40, s * 0.40, 0.80), (c * 0.56, s * 0.56, 1.02)], 0.055, 0.030, r, max(d, 1) if d else 0, cotes=8, pas=0.16, tete=0.9)
    tournage(m, [(0.0, 0.52), (0.18, 0.54), (0.36, 0.66), (0.47, 0.84), (0.50, 0.95), (0.545, 0.97), (0.545, 1.0), (0.49, 1.0), (0.44, 0.86), (0.0, 0.80)], "Cuivre", cotes=k, c=(0.5, 0.15, 0.5, 0))
    un = Maille()
    tournage(un, [(0.445, 0.86), (0.34, 0.93), (0.18, 0.975), (0.0, 0.985)], "Braise", cotes=k, vif=9)
    un.deforme(lambda p: p + np.column_stack([0 * p[:, 0], 0 * p[:, 0], 0.05 * volume(p, 0.14, 2, 5)]))
    for p, n, uv, c, *_ in un.lots:                          # vives au milieu et dans les creux, éteintes au bord
        c[:, 3] = np.clip(1.15 - np.hypot(p[:, 0], p[:, 1]) / 0.52 - 0.6 * volume(p, 0.10, 2, 6), 0.05, 1.0)
    m.joint(un)
    if d < 2:
        for i in range(9):
            q = r.normal(0, 0.16, 2)
            boite(m, r.uniform(0.05, 0.13, 3), "Strate", biseau=0.012, d=1, r=r, ton=0.05, creux=0.9, mat4=pose(q[0], q[1], 0.98, *r.uniform(0, 180, 3)))
    m.joint(anneau_rompu(0.13, d), pose(0, -0.50, 0.78, tangage=-24))
    return m


def socle(d=0):
    """Socle de la clé : des strates qui tournent, un creux en demi-anneau à la taille de la clé. Dessus à 1,02 m."""
    m, r = Maille(), alea("socle")
    z = 0.0
    for i, (e, h) in enumerate(((0.62, 0.16), (0.50, 0.12), (0.43, 0.26), (0.37, 0.30), (0.42, 0.09), (0.47, 0.09))):
        n = 9
        a = np.linspace(0, 2 * np.pi, n, endpoint=False) + i * 0.21
        p = np.column_stack([e * np.cos(a), e * np.sin(a)]) * r.uniform(0.94, 1.05, (n, 1))
        bloc(m, p, plan((0, 0, z), (1, 0, 0), (0, 1, 0), (0, 0, 1)), h, "Calcaire" if i % 2 else "Dalle", r, joint=0, biseau=0.022, fond=0, d=min(d, 1), creux=0.05)
        z += h
    m.joint(anneau_rompu(0.20, d), pose(0, 0, z + 0.012, tangage=-90))
    return m


def levier_socle(d=0):
    """Treuil de herse : la joue de fer où pivote le bras."""
    m, r = Maille(), alea("levier")
    bloc(m, rectangle(-0.42, -0.32, 0.42, 0.32), SOL, 0.22, "Calcaire", r, joint=0, biseau=0.04, fond=0, d=min(d, 1))
    for g in (-1, 1):
        q = [(-0.26, g * 0.13, 0.20), (-0.12, g * 0.13, 0.62), (0, g * 0.13, 0.74), (0.12, g * 0.13, 0.62), (0.26, g * 0.13, 0.20)]
        balayage(m, courbe(q, 11 if d < 2 else 5), np.tile((0.035, 0.052), (11 if d < 2 else 5, 1)), "Fer", cotes=6 if d < 2 else 4)
    balayage(m, [(0, -0.19, 0.70), (0, 0.19, 0.70)], 0.045, "Cuivre", cotes=(12, 8, 5, 4)[d])
    un = Maille()
    tournage(un, [(0.17, -0.05), (0.19, -0.03), (0.19, 0.03), (0.17, 0.05)], "Fer", cotes=(18, 12, 8, 6)[d])
    m.joint(un, pose(0, 0, 0.70, tangage=90))
    m.joint(chaine(3, 0.20, 0.022, max(d, 1), haut=0.62), pose(0.17, 0, 0))
    return m


def levier_bras(d=0):
    """Bras du levier. Origine à l'axe ; au repos il monte vers +Z, actionné il bascule de 70 degrés vers +X."""
    m = Maille()
    balayage(m, [(0, 0, -0.18), (0, 0, 0.55), (0.02, 0, 1.02)], np.array([0.040, 0.034, 0.028]), "Fer", cotes=(8, 6, 4, 4)[d])
    tournage(m, [(0.0, 0.0), (0.045, 0.02), (0.055, 0.09), (0.045, 0.17), (0.0, 0.20)], "Cuivre", cotes=(12, 8, 6, 5)[d], o=(0.02, 0, 0.98), vif=9, c=(0.8, 0, 0.8, 0))
    return m


def cabine(d=0):
    """Monte-charge des ancriers, dans l'épaisseur du mur. Même repère qu'une porte ; la cabine occupe 2,60 m vers +Y."""
    m, r = Maille(), alea("cabine")
    y0, y1, l = EPAIS + 0.05, EPAIS + 2.45, 1.40
    n = 8
    for i in range(n):
        a = -l + i * 2 * l / n
        boite(m, (2 * l / n - 0.01, y1 - y0, 0.07), "Bois", o=(a + l / n, (y0 + y1) / 2, -0.032), biseau=0.01, d=d, r=r, fil=1, ton=r.uniform(0.35, 0.7))
    for x in (-l, l):
        for y in (y0 + 0.06, y1 - 0.06):
            boite(m, (0.11, 0.11, 3.7), "Cuivre", o=(x, y, 1.80), biseau=0.012, d=d, r=r, fil=2)
    for z in (0.10, 1.05, 3.62):
        for x in (-l, l):
            boite(m, (0.06, y1 - y0, 0.09), "Cuivre", o=(x, (y0 + y1) / 2, z), biseau=0.008, d=d, r=r, fil=1)
        boite(m, (2 * l, 0.06, 0.09), "Cuivre", o=(0, y1 - 0.06, z), biseau=0.008, d=d, r=r, fil=0)
    k = 7 if d < 2 else 4
    for i in range(1, k):                                   # treillage de cordage
        for a, b in (((-l, y0, 0), (-l, y1, 0)), ((l, y0, 0), (l, y1, 0)), ((-l, y1 - 0.06, 0), (l, y1 - 0.06, 0))):
            p = np.array(a) + (np.array(b) - a) * i / k
            corde(m, [p + (0, 0, 0.1), p + (0, 0, 1.05)], 0.012, max(1, d))
    # la niche de carapace autour, et la chaîne qui la tire
    for o, u, w, larg in (((0, y1 + 0.18, 0), (1, 0, 0), (0, -1, 0), 3.2), ((-l - 0.20, (y0 + y1) / 2, 0), (0, 1, 0), (1, 0, 0), 2.7), ((l + 0.20, (y0 + y1) / 2, 0), (0, -1, 0), (-1, 0, 0), 2.7)):
        carapace(m, [p - (0, 0.3) for p in pavage(larg, 6.2, 14, 3 + int(larg * 10) + int(o[0] > 0))], plan(o, u, (0, 0, 1), w), r, max(d, 1), h=0.05, lueur=0.7)
    m.joint(chaine(8, 0.42, 0.045, max(d, 1), haut=6.6), pose(0, (y0 + y1) / 2, 0))
    balayage(m, [(-l, (y0 + y1) / 2, 3.64), (l, (y0 + y1) / 2, 3.64)], 0.07, "Fer", cotes=(10, 7, 5, 4)[d])
    m.joint(lampe_seve(d, 0.9), pose(0.75, (y0 + y1) / 2, 3.58))
    return m


def plaque_secrete(d=0):
    """Vantail du passage caché : une seule grande écaille, posée dans l'embrasure. Des berniques manquent là où des mains ont poussé."""
    m, r = Maille(), alea("secret")
    x = np.linspace(-DEMI + 0.03, DEMI - 0.03, 9 if d < 2 else 5)
    p = np.vstack([[(-DEMI + 0.03, 0.02), (DEMI - 0.03, 0.02)], np.column_stack([x, hauteur_porte(x * 0.995) - 0.03])[::-1]])
    ecaille(m, p, plan((0, 0.10, 0)), 0.10, r, d=d, joint=0.0, bombe=0.14, ton=0.62)
    c = np.array([0.0, 1.6])
    q = np.column_stack([p, np.zeros(len(p))])
    m.ajoute(plan((0, 0.16, 0))(q), [(0, i + 1, i) for i in range(1, len(p) - 1)], p / 2, "Strate", c=np.tile((0.3, 0.6, 0, 0), (len(p), 1)))
    berniques(m, r, 6 if d == 0 else 3, lambda k: (r.choice((-1, 1)) * r.uniform(0.75, 1.25), -0.06, r.uniform(0.3, 2.3)), d)
    return m


def coffre(d=0):
    """Coffre des ancriers : caisse de pont, couvercle en écaille, deux cercles serrés et un troisième à l'écart. 1,15 x 0,70 x 0,78 m."""
    m, r = Maille(), alea("coffre")
    l, p, h = 1.10, 0.62, 0.46
    for i in range(3):
        z = 0.06 + (i + 0.5) * h / 3
        for g in (-1, 1):
            boite(m, (l, 0.045, h / 3 - 0.008), "Bois", o=(0, g * (p / 2 - 0.022), z), biseau=0.008, d=d, r=r, fil=0, ton=r.uniform(0.35, 0.7))
            boite(m, (0.045, p - 0.10, h / 3 - 0.008), "Bois", o=(g * (l / 2 - 0.022), 0, z), biseau=0.008, d=d, r=r, fil=1, ton=r.uniform(0.35, 0.7))
    boite(m, (l - 0.06, p - 0.06, 0.03), "Bois", o=(0, 0, 0.085), biseau=0.004, d=d, r=r, fil=0, ton=0.3)
    for gx in (-1, 1):
        for gy in (-1, 1):
            os_long(m, [(gx * (l / 2 - 0.02), gy * (p / 2 - 0.02), -0.01), (gx * (l / 2 + 0.012), gy * (p / 2 + 0.012), 0.26), (gx * (l / 2 - 0.01), gy * (p / 2 - 0.01), 0.55)], 0.042, 0.034, r, max(d, 1), cotes=7, pas=0.14, tete=0.5)
    m.joint(coffre_couvercle(d), pose(0, p / 2 - 0.02, h + 0.07))
    a = np.radians(np.linspace(-6, 186, 13 if d < 2 else 7))
    for x in (-0.37, -0.29, 0.31):                          # le cerclage : deux, puis un
        q = np.concatenate([[(x, -p / 2 - 0.012, 0.07)], np.column_stack([0 * a + x, -(p / 2 + 0.014) * np.cos(a), h + 0.08 + 0.255 * np.sin(a).clip(0)]), [(x, p / 2 + 0.012, 0.07)]])
        balayage(m, q, np.tile((0.028, 0.010), (len(q), 1)), "Cuivre", cotes=6 if d < 2 else 4, haut=(1, 0, 0), c=(0.5, 0.15, 0.6, 0))
    m.joint(anneau_rompu(0.085, d), pose(0, -p / 2 - 0.028, h - 0.02))
    return m


def coffre_couvercle(d=0):
    """Le couvercle : une écaille bombée, recollée à la sève. Origine à la charnière, derrière ; il s'ouvre vers +Y."""
    m, r = Maille(), alea("couvercle")
    l, p, f = 1.10, 0.60, 0.235
    carte = lambda q: np.column_stack([q[:, 0], -p / 2 - (p / 2 + 0.01) * np.cos(q[:, 1] * np.pi), (f + q[:, 2]) * np.sin(np.clip(q[:, 1], 0, 1) * np.pi) ** 0.62 * (1 - 0.10 * (2 * q[:, 0] / l) ** 4)])
    q = [np.array([(-l / 2, 0), (-0.10, 0), (0.02, 0.45), (-0.06, 1), (-l / 2, 1)]), np.array([(-0.10, 0), (l / 2, 0), (l / 2, 1), (-0.06, 1), (0.02, 0.45)])]
    for k in q:
        ecaille(m, k, carte, 0.02, r, d=d, joint=0.006, bombe=0.02, ton=0.6, subdivise=0.16)
        n = len(k)
        z = np.column_stack([k, np.full(n, 0.004)])
        m.ajoute(carte(z), [(0, i, i + 1) for i in range(1, n - 1)], k, "Seve", c=np.tile((0.5, 0.3, 0, 0.9), (n, 1)))
    return m


def casque(d=0, matiere="Fer"):
    """Casque de garde vide : une bernique de fer, une fente. 0,34 m de haut, posé."""
    m = Maille()
    tournage(m, [(0.165, 0.0), (0.172, 0.05), (0.160, 0.14), (0.128, 0.23), (0.075, 0.305), (0.030, 0.335), (0.0, 0.33)], matiere, cotes=(26, 16, 10, 7)[d], section=lambda a: 1 + 0.055 * np.cos(11 * a), vif=0.9, c=(0.5, 0.1, 0.7, 0))
    if d < 3:
        tournage(m, [(0.150, 0.01), (0.146, 0.10), (0.0, 0.20)], "Strate", cotes=(16, 10, 8, 6)[d], c=(0.0, 1.0, 0, 0))
    a = np.radians(np.linspace(-138, -42, 7 if d < 2 else 4))
    for z, e in ((0.150, 0.013), (0.108, 0.013)):           # l'ourlet de la fente
        balayage(m, np.column_stack([0.170 * np.cos(a), 0.170 * np.sin(a), 0 * a + z]), e, "Cuivre", cotes=5, c=(0.6, 0.1, 0.8, 0))
    q = np.concatenate([np.column_stack([0.1755 * np.cos(a), 0.1755 * np.sin(a), 0 * a + z]) for z in (0.112, 0.146)])
    n = len(a)
    m.ajoute(q, [t for i in range(n - 1) for t in ((i, i + 1, n + i + 1), (i, n + i + 1, n + i))], q[:, (0, 2)], "Strate", c=np.tile((0.0, 1.0, 0, 0), (2 * n, 1)))
    return m


def pieu_casque(v=0, d=0):
    """Un garde qui n'a pas été relevé : un pieu d'os, son casque, sa gamelle encore pleine, sa clé qui n'ouvre plus rien. Origine au pied, contre un mur."""
    m, r = Maille(), alea("pieu", v)
    p = r.uniform(-0.05, 0.05)
    os_long(m, [(0, -0.30, -0.10), (p, -0.24, 0.8), (0, -0.20, 1.62)], 0.055, 0.034, r, d, cotes=8, pas=0.22, tete=0.9)
    m.joint(casque(d), pose(0, -0.20, 1.50, lacet=r.uniform(-16, 16), roulis=r.uniform(-7, 7)))
    for k, z in enumerate((1.18, 1.10, 0.86)):              # deux cercles serrés, un troisième à l'écart
        a = np.radians(np.linspace(0, 320, 9 if d < 2 else 5) + 40 * k)
        balayage(m, np.column_stack([0.058 * np.cos(a) + p * z / 1.6, 0.058 * np.sin(a) - 0.232, 0 * a + z]), 0.011, "Cuivre", cotes=5 if d < 2 else 3)
    un = Maille()
    tournage(un, [(0.0, 0.0), (0.085, 0.0), (0.105, 0.075), (0.098, 0.075), (0.082, 0.045), (0.0, 0.045)], "Fer", cotes=(14, 10, 7, 5)[d], c=(0.7, 0.1, 0.8, 0))
    m.joint(un, pose(0.30 * (1 if v % 2 else -1), -0.42, 0.0))
    if d < 2:                                               # la clé au collier
        corde(m, [(0.05, -0.27, 1.14), (0.09, -0.31, 0.98)], 0.006, 1)
        a = np.linspace(0, 2 * np.pi, 9)
        balayage(m, np.column_stack([0.09 + 0.030 * np.cos(a), 0 * a - 0.31, 0.95 + 0.030 * np.sin(a)]), 0.007, "Cuivre", cotes=4)
        balayage(m, [(0.09, -0.31, 0.92), (0.09, -0.31, 0.79)], 0.007, "Cuivre", cotes=4)
        boite(m, (0.045, 0.012, 0.035), "Cuivre", o=(0.112, -0.31, 0.805), biseau=0.003, d=1, r=r)
    return m


def tableau_releve(d=0):
    """Le tableau de la relève : treize crochets, douze jetons retournés. Le treizième attend. Contre un mur, 3,30 m de large."""
    m, r = Maille(), alea("releve")
    l = 3.2
    for i in range(6):
        boite(m, (l + r.uniform(-0.06, 0.06), 0.05, 0.235), "Bois", o=(0, -0.10, 1.05 + i * 0.245), biseau=0.010, d=d, r=r, fil=0, ton=r.uniform(0.35, 0.7))
    for g in (-1, 1):
        os_long(m, [(g * (l / 2 - 0.05), -0.15, -0.05), (g * (l / 2 - 0.10), -0.17, 1.2), (g * (l / 2 - 0.02), -0.14, 2.75)], 0.065, 0.045, r, d, cotes=8, pas=0.25, tete=0.8)
    n = 0
    for j, (z, k) in enumerate(((2.10, 7), (1.45, 6))):
        for i in range(k):
            x = (i - (k - 1) / 2) * 0.40
            n += 1
            balayage(m, courbe([(x, -0.12, z), (x, -0.20, z - 0.01), (x, -0.21, z + 0.06)], 5 if d < 2 else 3), 0.012, "Cuivre", cotes=5 if d < 2 else 3, c=(0.7, 0, 0.7, 0))
            if n == 13:                                     # le bois poli par les mains, et rien au crochet
                continue
            un = Maille()
            tournage(un, [(0.0, -0.010), (0.075, -0.010), (0.088, 0.0), (0.075, 0.012), (0.0, 0.012)], "Cuivre" if n != 12 else "Fer", cotes=(14, 9, 6, 5)[d], c=(r.uniform(0.3, 0.8), 0.2, 0.5, 0))
            m.joint(un, pose(x, -0.205, z - 0.12, lacet=r.uniform(-14, 14), tangage=90))
    m.joint(anneau_rompu(0.22, d), pose(0, -0.16, 2.72))
    return m


def mot_si(d=0):
    """Bien caché : sous la table, à hauteur de genou, un mot d'une écriture d'enfant. « Si ». L'encre tache encore."""
    m = Maille()
    boite(m, (0.24, 0.012, 0.15), "Os", o=(0, 0.006, 0), biseau=0.003, d=min(d, 1), ton=0.9)
    if d < 2:
        s = [(-0.030, 0.040), (-0.052, 0.050), (-0.078, 0.036), (-0.070, 0.010), (-0.044, -0.006), (-0.040, -0.034), (-0.066, -0.048), (-0.092, -0.034)]
        c = dict(cotes=4, c=(0.0, 1.0, 0, 0))
        balayage(m, courbe([(x, -0.002, z) for x, z in s], 14), 0.0045, "Fer", **c)
        balayage(m, courbe([(0.022, -0.002, 0.014), (0.026, -0.002, -0.018), (0.040, -0.002, -0.044)], 5), 0.0045, "Fer", **c)
        balayage(m, [(0.020, -0.002, 0.044), (0.027, -0.002, 0.050)], 0.0060, "Fer", **c)
    return m


# ---- toiles --------------------------------------------------------------------------------------------------------------------------------------
def tenture(l=1.5, h=3.2, v=0, d=0, matiere="Toile"):
    """Toile lourde, déchirée en bas, sur une barre de cuivre. Accrochée en haut à l'origine, contre un mur."""
    m, r = Maille(), alea("tenture", v, int(l * 10))
    n, k = ((25, 21), (13, 10), (7, 5), (4, 3))[d]
    u, t = np.linspace(-l / 2, l / 2, n), np.linspace(0, 1, k)
    f1, f2 = r.uniform(0, 6, 2)
    dech = np.interp(u, np.linspace(-l / 2, l / 2, 7), r.uniform(0.70, 1.0, 7)) + 0.05 * np.sin(u * 37 + f1)
    P = np.array([[(x * (1 - 0.06 * s), -0.10 - (0.035 + 0.055 * s) * np.sin(x * 9.5 + f1 + 0.7 * s) - 0.025 * np.sin(x * 23 + f2 + 1.5 * s) * s, -h * s * dech[i]) for i, x in enumerate(u)] for s in t]).reshape(-1, 3)
    i = (np.arange(k - 1)[:, None] * n + np.arange(n - 1)).ravel()
    f = np.concatenate([np.stack([i, i + n + 1, i + 1], 1), np.stack([i, i + n, i + n + 1], 1)])
    from .formes import normales
    nn = normales(P, f)
    uv = np.column_stack([np.tile(u, k), P[:, 2]]) / 0.6
    c = np.tile((r.uniform(0.35, 0.65), 0.1, 0, 0), (len(P), 1))
    c[:, 1] += 0.35 * np.repeat(t, n) ** 3
    m.ajoute(P, f, uv, matiere, n=nn, c=c)
    m.ajoute(P - nn * 0.012, f[:, ::-1], uv, matiere, n=-nn, c=c)
    balayage(m, [(-l / 2 - 0.10, -0.10, 0.02), (l / 2 + 0.10, -0.10, 0.02)], 0.024, "Cuivre", cotes=(7, 5, 4, 3)[d])
    return m


def gong(d=0):
    """Plaque de cuivre des sonneurs, pendue entre deux côtes : c'est sur elle qu'on frappait les heures de la chaîne. Diamètre 2,20 m."""
    m = Maille()
    un = Maille()
    k = (32, 20, 12, 8)[d]
    tournage(un, [(1.07, -0.09), (1.10, -0.09), (1.08, -0.05), (0.94, 0.0), (0.62, 0.05), (0.30, 0.03), (0.22, 0.10), (0.0, 0.10)], "Cuivre", cotes=k, c=(0.6, 0.1, 0.4, 0), vif=0.9)
    m.joint(un, pose(0, -0.12, 0, tangage=90))
    for g in (-1, 1):
        m.joint(chaine(5, 0.30, 0.03, max(1, d), haut=0), pose(g * 0.62, -0.10, 2.05))
    return m


def chaines_pendantes(d=0, v=0):
    """Chaînes mortes qui pendent du dôme de la troisième arène, toutes au-dessus de 4,5 m. Origine à l'oculus."""
    m, r = Maille(), alea("pendantes", v)
    for i in range(7):
        a, q = i * 2 * np.pi / 7 + r.uniform(-0.3, 0.3), r.uniform(1.2, 2.5)
        l, e = 1.25, 0.13
        m.joint(chaine(int(r.integers(3, 8)), l, e, max(d, 1), etai=True, graine=i, large=0.6), pose(q * np.cos(a), q * np.sin(a), 0, lacet=r.uniform(0, 90)))
    return m
