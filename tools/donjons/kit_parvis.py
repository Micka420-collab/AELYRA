"""Le tour de l'entrée : un parvis rond de grosses pierres, un parapet, et le ponton par où l'on arrive.

Le fil qui tient la carte du quai bâtit son propre bastion. Ces modules donnent un fond juste aux images, et restent disponibles s'il les veut.
Même repère que l'entrée : origine au centre du puits, arrivée par -Y, sol à 0.
"""
from __future__ import annotations

from functools import cache

import numpy as np

from .bruits import lisse, volume
from .ferrures import anneau, boulon, clou, touche
from .formes import Maille, _unite, accorde, alea, balayage, bloc, grille, pose
from .kit_seuil import R_SOCLE, _arcs, _cylindre, coussinet, pierre_libre, polaire

COURONNES = (0.66, 0.54, 0.70, 0.60, 0.66, 0.56, 0.64)
R_PARVIS = R_SOCLE + 0.012 + sum(COURONNES)            # 9,32 m
OUVERT = np.radians(40)                    # demi-ouverture du parapet, côté arrivée
PAS, LARGE, EPAIS = 0.252, 0.241, 0.055    # planches du ponton : pas, largeur, épaisseur
PONTON = (-8.30, -19.5, 4.70)              # première planche, dernière, demi-largeur
SOLIVES = (-4.35, -1.55, 1.50, 4.30)


def paves(d=0):
    """Sept couronnes de pierres noires et grises, usées au milieu du chemin, noyées de mousse là où personne ne passe."""
    m, r = Maille(), alea("parvis")
    r0 = R_SOCLE + 0.012
    for j, l in enumerate(COURONNES):
        r1, rm = r0 + l, r0 + l / 2
        n = int(round(2 * np.pi * rm / (1.02 if j % 2 else 0.84)))
        a = np.linspace(0, 2 * np.pi, n + 1)
        a[1:-1] += r.uniform(-0.27, 0.27, n - 1) * (a[1] - a[0])
        for u, v in zip(a, a[1:]):
            x = np.cos((u + v) / 2 + np.pi / 2) * rm
            chemin = np.exp(-(x / 1.3) ** 2) * (np.sin((u + v) / 2 + np.pi / 2) < 0)
            e = (2, 1, 1, 1)[d]
            bloc(m, np.array(_arcs((u * rm, r0), (v * rm, r0), e) + [(v * rm, r0)] + _arcs((v * rm, r1), (u * rm, r1), e) + [(u * rm, r1)]), polaire(rm), r.uniform(-0.016, 0.004) - 0.006 * chemin, "Dalle", r, d=d, joint=0.011, biseau=0.024, fond=-0.10,
                 penche=0.004, ton=float(np.clip(r.normal(0.42, 0.17) + 0.14 * chemin, 0.08, 0.95)))
        r0 = r1
    grille(m, polaire(rm, -0.030), np.linspace(0, 2 * np.pi * rm, (97, 65, 33, 17)[d]), np.linspace(R_SOCLE - 0.3, R_PARVIS + 0.60, 7), "Dalle", c=(0.10, 0.90, 0.0, 0.0))      # le lit de sable et de terre : on ne voit pas la mer par les joints
    return m


def mousse_du_parvis(d=0):
    """Dans les joints, du côté où personne ne marche."""
    m, r = Maille(), alea("mousse_du_parvis")
    bords = R_SOCLE + 0.012 + np.concatenate([[0], np.cumsum(COURONNES)])
    for _ in range(150 if d < 2 else 40 if d < 3 else 0):
        ray = float(r.choice(bords[1:-1]))
        a = r.uniform(0, 2 * np.pi)
        p = np.array([ray * np.cos(a), ray * np.sin(a), -0.010])
        if p[1] < -3 and abs(p[0]) < 2.4:
            continue
        e = r.uniform(0.5, 1.0)
        coussinet(m, p, (-np.sin(a), np.cos(a), 0), 0.10 * e * r.uniform(0.7, 2.2), 0.021 * e, 0.019 * e, r, d)
    return m


def parapet(d=0):
    """Un muret bas vers le large, une tablette débordante, deux bornes à l'ouverture et leurs anneaux d'amarrage."""
    m, r = Maille(), alea("parapet")
    a0, a1 = -np.pi / 2 + OUVERT, 3 * np.pi / 2 - OUVERT
    ri, re = R_PARVIS + 0.02, R_PARVIS + 0.50
    for j, (z0, z1) in enumerate(((-0.10, 0.30), (0.30, 0.62))):
        n = int(round((a1 - a0) * ri / 1.05))
        a = np.linspace(a0, a1, n + 1)
        a[1:-1] += (r.uniform(-0.25, 0.25, n - 1) + 0.5 * (j % 2)) * (a[1] - a[0])
        for u, v in zip(a, a[1:]):
            q = np.array([(-v * ri, z0), (-u * ri, z0), (-u * ri, z1), (-v * ri, z1)])
            bloc(m, q, lambda q: _cylindre(ri, a0=0.0, sens=-1)(np.column_stack([-q[:, 0], q[:, 1], q[:, 2]])), r.uniform(-0.012, 0.006), "Calcaire", r, d=d, joint=0.008, biseau=0.022, fond=-0.16, ton=r.uniform(0.30, 0.72))
    s = np.linspace(a0, a1, (81, 49, 25, 13)[d])            # le coeur du mur, derrière les joints
    for rr, sens in ((ri + 0.045, -1), (re - 0.045, 1)):
        P = np.stack([np.column_stack([rr * np.cos(s), rr * np.sin(s), 0 * s + z]) for z in (-0.10, 0.635)], 1).reshape(-1, 3)
        i = np.arange(len(s) - 1)[:, None] * 2
        tr = np.concatenate([i + (0, 1, 3), i + (0, 3, 2)])
        nn = np.repeat(np.column_stack([np.cos(s), np.sin(s), 0 * s]) * sens, 2, 0)
        m.ajoute(P, accorde(P, tr, nn), np.column_stack([np.repeat(s * rr, 2), P[:, 2]]) / 2, "Calcaire", n=nn, c=np.tile([0.10, 0.95, 0.0, 0.0], (len(P), 1)))
    rm = (ri + re) / 2
    n = int(round((a1 - a0) * rm / 1.30))
    a = np.linspace(a0, a1, n + 1)
    a[1:-1] += r.uniform(-0.2, 0.2, n - 1) * (a[1] - a[0])
    for u, v in zip(a, a[1:]):
        L_ = (v - u) * rm - 0.012
        t = (u + v) / 2
        pierre_libre(m, (L_, re - ri + 0.12, 0.15), pose(rm * np.cos(t), rm * np.sin(t), 0.695 + r.uniform(-0.005, 0.005), lacet=np.degrees(t) - 90 + r.uniform(-0.5, 0.5), roulis=r.uniform(-0.3, 0.3)), "Calcaire", r, d, arrondi=0.030, houle=0.006, ton=r.uniform(0.42, 0.80))
    for g, t in ((-1, a1 + 0.045), (1, a0 - 0.045)):
        o = np.array([rm * np.cos(t), rm * np.sin(t), 0])
        la = np.degrees(t) - 90
        pierre_libre(m, (0.66, 0.70, 1.30), pose(*(o + (0, 0, 0.45)), lacet=la), "Calcaire", r, d, arrondi=0.045, houle=0.010, ton=0.55)
        pierre_libre(m, (0.80, 0.84, 0.17), pose(*(o + (0, 0, 1.19)), lacet=la + 1.0), "Calcaire", r, d, arrondi=0.050, houle=0.008, ton=0.68)
        if d < 3:
            f = -_unite(o[None])[0]
            b = o + f * 0.352 + (0, 0, 0.74)
            boulon(m, b - f * 0.05, b + f * 0.045, 0.020, d, "Fer")
            anneau(m, b + f * 0.055 - (0, 0, 0.105), f + (0, 0, 0.25), 0.095, 0.0135, d, "Fer")
    return m


def _planche_usee(m, x0, x1, y, r, d, clous):
    """Une planche de ponton : creusée par l'eau au milieu, mâchée aux bords, grise, noircie autour de ses clous."""
    n = max(4, int((x1 - x0) / (0.055, 0.25, 1.0, 9.0)[d]))
    k = (20, 10, 6, 4)[d]
    x = np.linspace(x0, x1, n)
    g, ton = r.uniform(0, 90), float(np.clip(r.normal(0.42, 0.16), 0.10, 0.80))
    la = LARGE * r.uniform(0.955, 1.0) / 2
    z = -EPAIS / 2 + r.uniform(-0.004, 0.003) + 0.003 * np.sin(1.3 * x + g)
    section = lambda a: (np.abs(np.cos(a)) ** 9 + np.abs(np.sin(a)) ** 9) ** (-1 / 9)

    def relief(l, a):
        p = np.stack([(l + x0) * 0.22, la * np.sin(a) + g, EPAIS * np.cos(a)], -1).reshape(-1, 3)      # le bruit s'étire dans le fil
        v, f = (volume(p, e, 3, s).reshape(l.shape) for e, s in ((0.13, 1), (0.022, 2)))
        dessus = np.clip(np.cos(a), 0, 1) ** 0.5
        fente = np.exp(-((np.sin(a) * la - 0.03 * np.sin(g) - 0.010 * v) / 0.006) ** 2) * (lisse(l, 0.45, 0.10) + lisse(l, x1 - x0 - 0.35, x1 - x0 - 0.08))
        return 1 + 0.055 * v * (1 - 0.3 * dessus) + 0.085 * f * dessus - 0.16 * dessus * np.exp(-(np.sin(a) / 0.55) ** 2) - 0.50 * dessus * fente

    def couleur(l, a):
        X, A = np.meshgrid(l + x0, a, indexing="ij")
        p = np.stack([X * 0.22, la * np.sin(A) + g, EPAIS * np.cos(A)], -1).reshape(-1, 3)
        v, f = (volume(p, e, 3, s).reshape(X.shape) for e, s in ((0.16, 3), (0.022, 2)))
        sale = 0.10 + 0.30 * np.clip(-f, 0, 1) + 0.25 * np.clip(-v, 0, 1) + 0.35 * np.exp(-np.minimum(X - x0, x1 - X) / 0.05)
        for cx, cy in clous:                                # le fer a pleuré dans le bois
            sale = np.maximum(sale, 0.95 * np.exp(-np.hypot((X - cx) / 0.055, (la * np.sin(A) - cy) / 0.018) ** 2) * (np.cos(A) > 0))
        passe = np.exp(-(X / 1.25) ** 2)
        return np.stack([ton + 0.16 * v + 0.10 * passe, sale, 0.10 + 0.34 * passe * (np.cos(A) > 0) * np.clip(0.6 + 1.5 * f, 0, 1) + 0.20 * (np.abs(np.sin(A)) > 0.93), 0 * X], -1).clip(0, 1)
    avant = len(m.lots)
    balayage(m, np.column_stack([x, 0 * x + y, z]), np.column_stack([np.full(n, EPAIS / 2), np.full(n, la)]), "Bois", cotes=k, haut=(0, 0, 1), section=section, relief=relief if d < 2 else None, c=couleur, dec=tuple(r.uniform(0, 1, 2)))
    for i in range(avant, len(m.lots)):                     # le fil du bois court dans la longueur
        p, nn, uv, c, t, mat = m.lots[i]
        m.lots[i] = (p, nn, uv[:, ::-1], c, t, mat)
    if d < 2:
        for cx, cy in clous:
            clou(m, (cx, y + cy, -0.0105), (0, 0, 1), 0.0095, d, "Fer", 0.35)


def ponton(d=0):
    """Des planches en travers, clouées sur quatre solives, et deux longues rives."""
    m, r = Maille(), alea("ponton")
    y0, y1, l = PONTON
    for j, y in enumerate(np.arange(y0, y1, -PAS)):
        bord = np.sqrt(max((R_PARVIS + 0.015) ** 2 - (abs(y) - LARGE / 2) ** 2, 0.0)) if abs(y) - LARGE / 2 < R_PARVIS + 0.015 else 0.0
        bouts = [(-l, -bord), (bord, l)] if bord > 0 else [(-l, l)]
        for a, b in bouts:
            if b - a < 0.25:
                continue
            coupes = [x + r.uniform(-0.02, 0.02) for x in SOLIVES[1:3] if a + 0.7 < x < b - 0.7]
            coupes = [x for i, x in enumerate(coupes) if (i + j) % 2 == 0 or r.random() < 0.18]
            for u, v in zip([a] + coupes, coupes + [b]):
                clous = [(x + (0.035 if abs(x - u) < 0.05 else -0.035 if abs(x - v) < 0.05 else 0) + r.normal(0, 0.006), s * 0.072 + r.normal(0, 0.006)) for x in SOLIVES if u - 0.03 < x < v + 0.03 for s in (-1, 1)]
                _planche_usee(m, u + 0.002, v - 0.002, y, r, d, [c for c in clous if u + 0.03 < c[0] < v - 0.03])
    for x in (*SOLIVES, -l - 0.09, l + 0.09):               # les solives, et les rives rondes
        ronde = abs(x) > l
        n = (60, 20, 8, 4)[d]
        y = np.linspace(y0 + 0.1 if not ronde else y0 + 0.9, y1 - 0.3, n)
        g = r.uniform(0, 50)
        avant = len(m.lots)
        balayage(m, np.column_stack([0 * y + x + 0.012 * np.sin(y + g), y, np.full(n, 0.035 if ronde else -EPAIS - 0.115)]), 0.085 if ronde else 0.11, "Bois", cotes=(18, 9, 6, 4)[d], haut=(0, 0, 1), c=(0.30, 0.25, 0.20 if ronde else 0.0, 0),
                 relief=lambda l_, a_: 1 + 0.09 * volume(np.stack([l_ * 0.25, 0.1 * np.cos(a_), 0.1 * np.sin(a_) + g], -1).reshape(-1, 3), 0.07, 3, 2).reshape(l_.shape))
        for i in range(avant, len(m.lots)):
            p, nn, uv, c, t, mat = m.lots[i]
            m.lots[i] = (p, nn, uv[:, ::-1], c, t, mat)
    return m


# Les objets viennent du catalogue du quai (SM_Decor_<Clé>[_Variante]) ; ici, seulement leur place. À gauche, ce que le port a laissé là ;
# à droite, ceux qui attendent qu'on remonte. (clé, variante, rayon, angle en degrés, hauteur, rotation en plus) : le dos de chaque objet regarde le muret.
TABLETTE = "tablette"                      # posé sur le muret : la hauteur vraie se lit sur la pierre
GARNITURE = (
    ("caisse_quai", "large", 8.86, 205.0, 0.0, 4), ("caisse_quai", "indigo", 8.88, 205.3, 0.475, -11), ("caisse_quai", "haute", 8.88, 198.2, 0.0, -7),
    ("casier_crabes", "pile", 8.38, 213.0, 0.0, 6), ("panier_poisson", "hotte", 8.72, 191.6, 0.0, 25), ("glene", "goudronnee", 7.86, 203.0, 0.0, 40),
    ("filet_tas", None, 8.25, 221.0, 0.0, 15), ("bitte_vertebre", "amarree", 7.55, 226.0, 0.0, 150), ("glene", "tas", 8.35, 184.0, 0.0, 100),
    ("brasero", None, 8.05, -14.0, 0.0, 0), ("tabouret", None, 7.95, -24.5, 0.0, 115), ("tabouret", None, 7.42, -7.5, 0.0, -70),
    ("caisse_quai", "pas_touche", 8.90, -20.5, 0.0, 9), ("vaisselle", "bols", 8.90, -20.5, 0.338, 20), ("jarre", "bassine", 8.85, -8.6, 0.0, 0),
    ("jarre", "recollee", 8.92, -30.0, 0.0, 30), ("banc_quai", "simple", 8.94, 3.0, 0.0, 0), ("etoffes", "pliees", 8.98, 5.3, 0.475, 4), ("bottes", None, 8.42, 6.8, 0.0, 190),
    ("chandelles", None, 9.56, 12.5, TABLETTE, 0), ("chandelles", None, 9.60, 14.6, TABLETTE, 130), ("chandelles", None, 9.54, 17.4, TABLETTE, 250), ("bateau_jouet", None, 9.58, 21.5, TABLETTE, 12),
    ("feuilles_erable", "tas", 8.92, 160.0, 0.0, 0), ("feuilles_erable", "tas", 8.95, -36.5, 0.0, 180), ("feuilles_erable", "tas", 5.28, 197.0, 0.0, 180), ("feuilles_erable", "tas", 5.30, -20.0, 0.0, 170),
    ("feuilles_erable", "semis", 6.6, 214.0, 0.0, 20), ("feuilles_erable", "semis", 7.3, 236.0, 0.0, 75), ("feuilles_erable", "semis", 6.4, -52.0, 0.0, 130), ("feuilles_erable", "semis", 7.6, -44.0, 0.0, 10),
    ("feuilles_erable", "semis", 7.0, 170.0, 0.0, 200), ("feuilles_erable", "semis", 6.7, 12.0, 0.0, 300), ("feuilles_erable", "semis", 4.0, 215.0, 0.362, 60), ("feuilles_erable", "semis", 4.1, -33.0, 0.362, 240),
)


@cache
def _muret():
    return parapet(0)


def garniture():
    """Chaque objet du catalogue et sa place : (clé, variante, x, y, z, cap en degrés)."""
    f = []
    for cle, variante, r, a, z, cap in GARNITURE:
        x, y = r * np.cos(np.radians(a)), r * np.sin(np.radians(a))
        if z == TABLETTE:
            z = float(min(touche(_muret(), (x + i, y + j, 2.0), (0, 0, -1.0), None, 3.0)[0][2] for i in (-0.05, 0.05) for j in (-0.05, 0.05)))
        f.append((cle, variante, float(x), float(y), z, a - 90.0 + cap))
    return f
