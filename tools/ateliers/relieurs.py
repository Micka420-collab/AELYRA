"""Les Relieurs, Hauteurs d'Oréa : l'épée Tranchefile.

Un livre fermé dont la tranche coupe. Le dos est en cuir à cinq nerfs, les plats sont marbrés, la gouttière porte les
filets d'une pile de pages, et la pointe est cornée : le coin replié dépasse du dos et montre l'autre papier.
"""
from __future__ import annotations

import numpy as np
from personnages.bruits import cretes, fbm
from personnages.pieces import Miroir

from .forme import Plat, abscisse, anneau, base, courbe, interpole, ovale, polygone, tige, tourne, unitaire
from .marbrure import Marbrure, Planche
from .matieres import LAITON, LAITON_SOMBRE, LAITON_VIF, MATIERES, NOIR, Couche, dorure, lisse, melange, metal, peau, salit, teinte, tranchant

ID, NOM = "shop_headband_sword", "Tranchefile"
INDIGO, IVOIRE, SANG, OR_ATELIER = (teinte(x) for x in ("#2B3350", "#E6D9BF", "#6B2A2B", "#C79A4B"))
DOS, FIL, PLAT, MORS = -3.8, 5.0, 2.55, -1.45        # y du dos, du fil, du biseau et du bord du cuir
A, B, COIN = np.array([100.6, FIL]), np.array([111.5, -3.25]), np.array([111.7, FIL])  # le pli, du fil au dos, et le coin avant qu'on le corne
PLI = unitaire(B - A)
HORS = np.array([-PLI[1], PLI[0]])                     # vers le coin manquant
LONG = float(np.linalg.norm(B - A))
RAYON, TOLE = 0.42, 0.17                               # rayon moyen du pli, demi-épaisseur de la tôle cornée
NERFS = (21.0, 33.0, 45.0, 57.0, 69.0)
FIN_DOS, TALON = 77.0, 10.75                           # le talon de la lame est pris dans l'épaisseur de la garde


def sur_pli(y):
    """Point du pli à cette hauteur."""
    return tuple(A + (B - A) * (y - A[1]) / (B[1] - A[1]))


def bosse(x, centre, demi, flanc=0.22):
    """1 sur un bandeau de demi-largeur `demi`, 0 autour."""
    return lisse(np.abs(x - centre), demi + flanc, demi - flanc)


def trait(x, centre, demi):
    return lisse(np.abs(x - centre), demi * 1.6, demi * 0.6)


# ---- papiers marbrés ------------------------------------------------------------------------------------------------
def escargots(graine=5):
    """Papier des plats : anneaux d'encre, peigne large, puis un tour de stylet alterné. Un tour manque, vers le milieu."""
    r, m = np.random.default_rng(graine), Marbrure()
    for encre, rayon in ((1, 1.15), (2, 1.15), (3, 0.62), (0, 1.35), (1, 0.75), (0, 1.25), (2, 0.85), (1, 0.55), (0, 1.45)):
        for x in np.arange(6, 120, 4.1):
            m.goutte(x + r.normal(0, 0.42), r.normal(0.2, 1.4), rayon * r.uniform(0.8, 1.15), encre)
    m.peigne(np.pi / 2, 1.8, 0.36, 2.05)
    for i, x in enumerate(np.arange(15.5, 104, 5.2)):
        if i != 9:
            m.rond(x, 0.55 + 0.45 * (-1) ** i, 1.22, 4.6 * (1 if i % 2 else -1), 0.45)
    return m.encre


def peigne(graine=7):
    """Papier de garde, vu au dos du coin corné : petites écailles régulières."""
    r, m = np.random.default_rng(graine), Marbrure()
    for encre, rayon in ((1, 0.8), (0, 0.9), (2, 0.8), (1, 0.5), (0, 0.9), (3, 0.4), (1, 0.7), (2, 0.6), (0, 0.8)):
        for x in np.arange(-3, 18, 2.4):
            m.goutte(x + r.normal(0, 0.3), r.normal(4, 2.2), rayon * r.uniform(0.85, 1.1), encre)
    return m.peigne(np.pi / 2, 3.0, 0.24, 1.15).peigne(0.0, 1.1, 0.30, 1.0).encre


def encres(planche, u, v, zone):
    """Relief gravé et masques d'un papier marbré reporté sur l'acier."""
    e = planche.lis(u, v) * zone[:, None]
    m = {f"encre{k}": e[:, k] for k in range(4)}
    return 0.016 * (e[:, 1] + 1.3 * e[:, 3]) - 0.010 * e[:, 2], {**m, "marbre": zone}


# ---- lame ---------------------------------------------------------------------------------------------------------------
def bord_lame():
    """Contour d'un plat, du talon au pli."""
    return np.array([(TALON, DOS), (24, DOS), (50, DOS), (FIN_DOS, DOS), (95, DOS), (106, DOS), (B[0] - 0.55, DOS), tuple(B), tuple(0.5 * (A + B)), tuple(A),
                     (82, FIL), (64, FIL), (46, FIL), (31, FIL), (25.2, FIL), (24.1, 4.72), (23.4, 4.35), (18, 4.35), (TALON, 4.35)])


def epais(u, v):
    """Demi-épaisseur : un ais de livre, aminci vers le pli, un biseau franc, la pile de pages en retrait au talon."""
    loin = np.abs((np.column_stack([np.ravel(u), np.ravel(v)]) - A) @ HORS).reshape(np.shape(u))
    ais = interpole(loin, [(0, TOLE), (2.5, 0.22), (9, 0.34), (24, 0.44), (60, 0.50), (110, 0.52)])
    x = np.clip((v - PLAT) / (FIL - PLAT), 0, 1)
    biseau = ais * (1 - 0.10 * (x > 0)) * (1 - x) + 0.015 * x
    pages = np.minimum(ais - 0.12 * lisse(v, PLAT - 0.02, PLAT + 0.10), 0.40)
    k = lisse(u, 25.4, 23.2) * (v > PLAT - 0.02)
    h = biseau * (1 - k) + pages * k
    return np.minimum(h, 0.02 + 1.25 * np.maximum(v - DOS, 0))


def fin_cuir(v):
    """Le cuir du dos s'arrête en biais, comme sur une demi-reliure."""
    return FIN_DOS - 1.2 + 1.75 * (MORS - v)


def relief_lame(planche):
    def f(u, v, p):
        cuir = lisse(v, MORS + 0.03, MORS - 0.03) * lisse(u - fin_cuir(v), 0.04, -0.04)
        fond = lisse(v, PLAT + 0.03, PLAT - 0.03)
        pages = lisse(v, PLAT + 0.02, PLAT + 0.08) * lisse(u, 24.0, 23.5)
        fil = lisse(v, PLAT, PLAT + 0.05) * (1 - pages)
        # filets d'or : un double le long du cuir, un simple le long du biseau ; le double s'interrompt une fois
        dehors = np.maximum(v - MORS, (u - fin_cuir(v)) * 0.496)          # distance au cuir, qui finit en biais
        fil_or = np.maximum(trait(dehors, 0.17, 0.055), 0.9 * trait(dehors, 0.36, 0.028)) * (1 - bosse(u, 51.0, 0.75, 0.05))
        fil_or = np.maximum(fil_or, np.maximum(trait(u, 50.0, 0.07), trait(u, 52.0, 0.07)) * bosse(v, MORS + 0.26, 0.13, 0.03))
        fil_or = np.maximum(fil_or, trait(v, PLAT - 0.16, 0.045)) * (1 - cuir)
        zone = fond * (1 - cuir) * lisse(dehors, 0.42, 0.46) * lisse(v, PLAT - 0.24, PLAT - 0.28)
        h, m = encres(planche, u, v, zone)
        # nerfs qui se prolongent sur les plats et s'y perdent
        nerf = sum(bosse(u, x, 0.34, 0.20) for x in NERFS) * lisse(v, MORS - 0.30, MORS - 1.0)
        grain = cretes(p, 0.34, 3, 41)
        h = h + cuir * (0.050 + 0.010 * grain + 0.11 * nerf) - 0.012 * fil_or
        # la pile de pages : feuillets serrés, quelques-uns dépassent
        feuille = fbm(np.column_stack([u * 0.02, v, 0 * v]), 0.085, 2, 43)
        h = h + pages * (0.030 * feuille + 0.02 * fbm(np.column_stack([u * 0.05, v, 0 * v]), 0.5, 2, 44))
        # trois filets gravés courent au pied du biseau
        gorge = sum(trait(v, PLAT + a, 0.030) for a in (0.16, 0.30, 0.44)) * fil * lisse(u, 25.0, 26.5)
        h = h - 0.022 * gorge + 0.004 * fil * cretes(np.column_stack([u, v * 0.1, 0 * u]), 0.22, 2, 45)
        m.update(cuir=cuir, pore=cuir * lisse(grain, 0.05, -0.45), or_=np.maximum(fil_or, 0), pages=pages, feuille=feuille, affute=fil, gorge=gorge,
                 fil=lisse(v, FIL - 0.32, FIL - 0.10) * lisse(u, 24.4, 25.2))
        return h, m
    return f


def matiere_lame(c, rivets=None):
    k = marbre(c)
    k.pose(c["cuir"], peau(c, INDIGO * 0.40, INDIGO * 1.05, (0.110, 0.120, 0.190)).base, 0.50, 0.0)
    dorure(k, c["or_"], 0.85)
    tranchant(k, c["affute"])
    k.pose(0.85 * c["gorge"], NOIR, 0.7, 0.4)
    # tranche dorée : or usé par endroits jusqu'au papier
    p = c["pages"]
    k.pose(p, melange(IVOIRE * 0.42, IVOIRE * 0.95, 0.5 + 0.7 * c["feuille"]), 0.80, 0.0)
    k.pose(p * lisse(c.bruit(1.7, 4, 51) + 0.4 * c["feuille"], -0.38, 0.05), melange(LAITON_SOMBRE, LAITON, 0.7 + 0.5 * c["feuille"]), 0.36, 0.95)
    return salit(k, 0.7)


def marbre(c):
    """Encres sur acier : bleu et sang laqués, veines d'ivoire et d'or laissées au métal."""
    a, b = c.bruit(7.0, 3, 1), c.bruit(0.9, 4, 2)
    k = Couche(c, melange(INDIGO * 1.5, INDIGO * 3.2, 0.5 + 0.5 * a + 0.3 * b), 0.36 + 0.08 * a, 0.35)
    k.pose(c["encre0"], melange(INDIGO * 0.55, INDIGO * 1.35, 0.5 + 0.5 * a + 0.4 * b), 0.34 + 0.08 * b, 0.25)
    k.pose(c["encre2"], melange(SANG * 0.65, SANG * 1.45, 0.5 + 0.4 * a + 0.5 * b), 0.36 + 0.08 * b, 0.15)
    k.pose(c["encre1"], melange(IVOIRE * 0.62, IVOIRE * 0.98, 0.6 + 0.4 * a + 0.4 * b), 0.42 + 0.10 * b, 0.05)
    k.pose(c["encre3"], melange(LAITON_SOMBRE, (0.80, 0.53, 0.18), 0.7 + 0.5 * b), 0.27, 1.0)
    # rayures de fourreau : fines, dans la longueur, elles ne prennent que sur le dessus
    r = lisse(c.rides(0.22, 2, 5, (0.035, 1, 1)), 0.62, 0.90) * lisse(c.bruit(4.0, 3, 6), -0.10, 0.35)
    k.pose(0.50 * r * c["marbre"], (0.36, 0.35, 0.34), 0.34, 0.8)
    k.pose(0.55 * c.vif * c["marbre"] * lisse(c.bruit(1.2, 3, 7), -0.3, 0.2), (0.55, 0.54, 0.52), 0.28, 1.0)
    return k


def lame():
    plats = Plat("plat", "relieurs_lame", bord_lame(), epais, relief_lame(Planche(escargots(), ((10, -4.2), (113, 5.4)), 4)), coupes=(41.5, 71.5),
                 lignes=[np.array([(TALON, PLAT), (24.2, PLAT), (46, PLAT), (64, PLAT), (82, PLAT), sur_pli(PLAT)]),
                         np.array([(TALON, -3.42), (50, -3.42), (95, -3.42), (106, -3.42), sur_pli(-3.05)])],
                 points=[(24.2, 0.0), (50, 0.0), (75, 0.0), (92, 0.0), (99, 0.0)])
    return [plats, Miroir("plat_dos", plats, (0, 0, 0), (0, 0, 1))]


# ---- le coin corné -----------------------------------------------------------------------------------------------------------
TOUR = np.pi * RAYON


def feuille(u, w):
    """Feuille moyenne du coin : u le long du pli, w en s'en éloignant ; elle fait un demi-tour puis se relève à peine."""
    a = np.clip(w, 0, TOUR) / RAYON
    s = np.where(w <= TOUR, np.where(w < 0, w, RAYON * np.sin(a)), -(w - TOUR))
    x = np.maximum(w - TOUR, 0)
    z = np.where(w <= TOUR, RAYON * (1 - np.cos(a)), 2 * RAYON + 0.015 * x + 0.012 * x * x)
    p = A + PLI * np.asarray(u)[..., None] + HORS * s[..., None]
    return np.concatenate([p, z[..., None]], -1)


def coin():
    """Le coin replié : on y voit l'envers de la page, son papier de garde et son biseau. La face cachée reste en acier nu."""
    pointe = np.array([(COIN - A) @ PLI, TOUR + (COIN - A) @ HORS])
    bord = np.array([(0, 0), (LONG, 0), (LONG, TOUR / 2), (LONG, TOUR), tuple(0.5 * (np.array([LONG, TOUR]) + pointe)), tuple(pointe), tuple(0.5 * (np.array([0, TOUR]) + pointe)),
                     (0, TOUR), (0, TOUR / 2)])
    # distance au fil (bord de gauche, qui tourne avec la feuille) et au bout de la page
    n_fil = np.array([pointe[1] - TOUR, -pointe[0]]) / np.hypot(pointe[0], pointe[1] - TOUR)
    n_bout = np.array([-(pointe[1] - TOUR), pointe[0] - LONG]) / np.hypot(pointe[0] - LONG, pointe[1] - TOUR)

    def au_fil(u, w):
        return np.where(w <= TOUR, u * n_fil[0], u * n_fil[0] + (w - TOUR) * n_fil[1])

    def demi(u, w):
        d = np.maximum(au_fil(u, w), 0)
        e = np.where(w <= TOUR, LONG - u, (u - LONG) * n_bout[0] + (w - TOUR) * n_bout[1])
        return np.minimum(0.012 + (TOLE - 0.012) * np.clip(d / 2.3, 0, 1), 0.03 + 1.1 * np.maximum(e, 0))
    planche = Planche(peigne(), ((-1, -1), (LONG + 1, 10)), 4)

    def dessus(u, w, p):
        d = au_fil(u, w)
        e = np.where(w <= TOUR, LONG - u, (u - LONG) * n_bout[0] + (w - TOUR) * n_bout[1])
        zone = lisse(d, 2.50, 2.54) * lisse(e, 0.30, 0.34)
        h, m = encres(planche, u, w, zone)
        or_ = np.maximum(trait(d, 2.40, 0.045), trait(e, 0.21, 0.045) * lisse(d, 2.36, 2.44))
        gorge = sum(trait(d, 2.3 - a, 0.030) for a in (0.16, 0.30, 0.44))
        aff = lisse(d, 2.32, 2.27)
        # la tôle a souffert au pli : fines rides en travers
        pli = lisse(np.abs(w - TOUR / 2), TOUR * 0.75, 0) * cretes(np.column_stack([u, w * 0.25, 0 * u]), 0.35, 3, 61)
        return h - 0.012 * or_ - 0.022 * gorge + 0.018 * pli, {**m, "or_": or_, "gorge": gorge, "affute": aff, "fil": lisse(d, 0.32, 0.10), "ride": pli}

    def dessous(u, w, p):
        return 0.012 * cretes(np.column_stack([u, w, 0 * u]), 0.8, 3, 63), {"fil": lisse(au_fil(u, w), 0.32, 0.10), "affute": lisse(au_fil(u, w), 2.32, 2.27)}
    lignes = [np.array([(0, TOUR / 4), (LONG, TOUR / 4)]), np.array([(0, TOUR / 2), (LONG, TOUR / 2)]), np.array([(0, 3 * TOUR / 4), (LONG, 3 * TOUR / 4)]), np.array([(0, TOUR), (LONG, TOUR)])]
    return [Plat("coin", "relieurs_lame", bord, demi, dessus, feuille, envers=True, lignes=lignes, densite=1.1),
            Plat("coin_dessous", "relieurs_coin", bord, demi, dessous, feuille, lignes=lignes, densite=0.6)]


def matiere_coin(c, rivets=None):
    k = metal(c, (0.40, 0.39, 0.38), (0.15, 0.15, 0.155), (0.7, 0.69, 0.67), 0.34)
    return tranchant(k, c["affute"])


# ---- dos de cuir à cinq nerfs -------------------------------------------------------------------------------------------------
def section_dos():
    """Profil du dos : rond derrière, creusé au mors, couché sur les plats."""
    q = np.array([(1.10, 0.44), (0.80, 0.50), (0.48, 0.74), (0.08, 0.98), (-0.42, 0.98), (-0.82, 0.70), (-1.02, 0.34)])
    q = courbe(np.concatenate([q, [(-1.06, 0.0)], q[::-1] * [1, -1]]), 0.02, ferme=False)
    l = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]) / 1.0
    return lambda w: np.column_stack([np.interp(w * l[-1], l, q[:, 0]), np.interp(w * l[-1], l, q[:, 1])])


def dos():
    x0, x1 = TALON, FIN_DOS + 1.4

    def rayon(l):
        x = l + x0
        n = sum(bosse(x, a, 0.42, 0.26) for a in NERFS)
        fin = lisse(x, x1 - 2.6, x1 - 2.45)
        return 1 + 0.27 * n + 0.07 * fin - 0.30 * lisse(x, x1 - 0.35, x1)
    st = sorted([0, 1.4, x1 - x0, x1 - x0 - 0.35, x1 - x0 - 2.3, x1 - x0 - 2.65] + [a - x0 + d for a in NERFS for d in (-0.72, -0.30, 0.30, 0.72)])

    def relief(p, n, att):
        x, w = p[:, 0], att["tour"] - 0.5                # w : -0,5 à 0,5 en travers du dos
        nerf = sum(bosse(x, a, 0.42, 0.26) for a in NERFS)
        laiton = lisse(x, x1 - 2.55, x1 - 2.50)
        grain = cretes(p, 0.34, 3, 71)
        fermes = [11.5, *NERFS, x1 - 2.5]
        or_, titre = np.zeros(len(x)), np.zeros(len(x))
        for i, (a, b) in enumerate(zip(fermes, fermes[1:])):
            a, b = a + (0.95 if i else 1.3), b - (0.95 if i < 5 else 0.55)
            dedans = lisse(x, a - 0.03, a + 0.03) * lisse(x, b + 0.03, b - 0.03)
            cadre = np.maximum(trait(x, a + 0.05, 0.05), trait(x, b - 0.05, 0.05)) * lisse(np.abs(w), 0.335, 0.325)
            cadre = np.maximum(cadre, 0.9 * np.maximum(trait(x, a + 0.27, 0.025), trait(x, b - 0.27, 0.025)) * lisse(np.abs(w), 0.335, 0.325))
            c, t = 0.5 * (a + b), w * 5.2
            if i == 1:                                    # pièce de titre, en veau sang
                titre = dedans * lisse(np.abs(w), 0.30, 0.292) * lisse(np.abs(x - c), 3.3, 3.26)
                g = np.maximum(trait(np.abs(x - c), 2.95, 0.05), trait(np.abs(t), 1.25, 0.05) * lisse(np.abs(x - c), 3.0, 2.95))
                # le titre ne se lit pas : cinq filets d'inégale longueur, dont un coupé
                for j, (y, l0) in enumerate(((-0.78, 2.1), (-0.39, 1.5), (0.0, 2.3), (0.39, 1.1), (0.78, 1.8))):
                    g = np.maximum(g, trait(t, y, 0.07) * lisse(np.abs(x - c), l0 + 0.04, l0 - 0.04) * (1 - (j == 2) * bosse(x, c + 0.7, 0.28, 0.04)))
                cadre = np.maximum(cadre, g)
            else:                                         # un anneau ouvert par entre-nerf, tourné à chaque fois
                r, ang = np.hypot(x - c, t), np.arctan2(t, x - c)
                e = np.abs(np.angle(np.exp(1j * (ang - 0.9 - 1.1 * i))))
                g = trait(r, 0.92, 0.075) * lisse(e, 0.30, 0.36)
                g = np.maximum(g, trait(r, 0.62, 0.032) * lisse(e, 0.42, 0.5))
                g = np.maximum(g, lisse(r, 0.20, 0.14))
                for s in (-1, 1):
                    q = np.abs(np.abs(x - c - s * 2.1) + 0.8 * np.abs(t))
                    g = np.maximum(g, trait(q, 0.48, 0.05))
                    g = np.maximum(g, lisse(np.hypot(x - c - s * 2.1, t), 0.13, 0.08))
                cadre = np.maximum(cadre, g * dedans)
            or_ = np.maximum(or_, cadre)
        or_ = or_ * (1 - laiton) * (1 - nerf)
        # filets au pied de chaque nerf
        or_ = np.maximum(or_, sum(trait(np.abs(x - a), 0.80, 0.045) for a in NERFS) * lisse(np.abs(w), 0.40, 0.38))
        bord = np.maximum(trait(x, x1 - 2.35, 0.05), trait(x, x1 - 0.55, 0.05)) * laiton
        h = (1 - laiton) * (0.012 * grain + 0.030 * titre) - 0.018 * or_ + laiton * (0.045 + 0.02 * bord)
        h = h + laiton * 0.05 * np.maximum(lisse(np.hypot(x - x1 + 1.45, w * 5.2), 0.42, 0.30), 0)
        return h, {"pore": lisse(grain, 0.05, -0.45), "or_": or_, "titre": titre, "laiton": laiton, "nerf": nerf}
    return tige("dos", "relieurs_cuir", [(x0, DOS, 0), (x1, DOS, 0)], rayon, 8, st, relief, haut=(0, 1, 0), section=section_dos(), arc=(0.0, 1.0), doux=False, tours=72, pas=0.06)


def matiere_cuir(c, rivets=None):
    k = peau(c, INDIGO * 0.40, INDIGO * 1.05, (0.110, 0.120, 0.190))
    t = c["titre"]
    if t.any():
        k.pose(t, melange(SANG * 0.55, SANG * 1.25, 0.5 + 0.6 * c.bruit(1.5, 4, 12)), 0.44, 0.0)
    dorure(k, c["or_"], 0.75)
    l = c["laiton"]
    if l.any():
        m = MATIERES["laiton"](c)
        k.base = k.base * (1 - l)[:, None] + m.base * l[:, None]
        k.rug, k.metal = k.rug * (1 - l) + m.rug * l, k.metal * (1 - l) + m.metal * l
    return k


# ---- garde, poignée, tranchefiles -----------------------------------------------------------------------------------------------
def ais(u, v):
    """Garde : un petit plat de livre, un peu voilé, plus long du côté du tranchant."""
    return np.stack([10.55 + 0.018 * (u - 0.4) ** 2, u, v], -1)


def bord_ais(du=0.0, n=10):
    r, pts = 0.95, []
    for cx, cy, a0 in ((6.6, 1.55, 0), (-4.7, 1.55, 1), (-4.7, -1.55, 2), (6.6, -1.55, 3)):
        a = np.linspace(a0, a0 + 1, n) * np.pi / 2
        pts.append(np.column_stack([cx + (r + du) * np.cos(a), cy + (r + du) * np.sin(a)]))
    return np.concatenate(pts)


def coins_laiton(u, v):
    """Coins de laiton de la garde : triangles à bord creux."""
    a, b = np.where(u > 0, 7.55 - u, u + 5.65), 2.5 - np.abs(v)
    return 2.35 - (a + b) - 0.25 * np.exp(-((a - b) / 0.8) ** 2)


def garde():
    def relief(u, v, p):
        k = coins_laiton(u, v)
        l = lisse(k, -0.03, 0.03)
        d = np.minimum(np.where(u > 0, 7.55 - u, u + 5.65), 2.5 - np.abs(v))
        grain = cretes(p, 0.34, 3, 81)
        or_ = np.maximum(trait(d, 0.55, 0.05), 0.9 * trait(d, 0.78, 0.028)) * (1 - l)
        clou = lisse(np.hypot(np.where(u > 0, 6.75 - u, u + 4.85), 1.7 - np.abs(v)), 0.34, 0.22)
        return (1 - l) * 0.012 * grain - 0.015 * or_ + l * (0.055 + 0.12 * clou - 0.03 * trait(k, 0.16, 0.04)), \
            {"pore": lisse(grain, 0.05, -0.45), "or_": or_, "laiton": l}
    leger = polygone(bord_ais(), 0.05, 2.9)               # le voile du plat se lit sur ses longs côtés
    milieu = [(x, 0.0) for x in (-4.6, -2.3, 0.3, 3.0, 6.3)]
    dessus = Plat("garde_dessus", "relieurs_cuir", leger, 0.42, relief, ais, points=milieu)
    dessous = Plat("garde_dessous", "relieurs_cuir", leger, 0.42, relief, ais, envers=True, points=milieu)
    q = bord_ais()
    i = 5                                                 # la tranche se referme au milieu d'un coin de laiton
    leger, q = np.roll(leger, -int(np.argmin(np.hypot(*(leger - q[i]).T))), axis=0), np.roll(q, -i, axis=0)
    q = polygone(np.concatenate([leger[:1], q[1:], leger[:1]]), 1e-6, 0.25, ferme=False)
    c = ais(q[:, 0], q[:, 1])

    def tranche(p, n, att):
        k = coins_laiton(p[:, 1], p[:, 2])
        l = lisse(k, -0.03, 0.03)
        grain = cretes(p, 0.34, 3, 83)
        return (1 - l) * 0.012 * grain + 0.055 * l, {"pore": lisse(grain, 0.05, -0.45), "laiton": l}
    s = np.concatenate([abscisse(ais(leger[1:, 0], leger[1:, 1]), c), [np.linalg.norm(np.diff(c, axis=0), axis=1).sum()]])
    # la section part dans le plan même du plat, qui est voilé : sinon elle s'en écarterait tout autour
    sort = unitaire(q[0] - np.array([6.6, 1.55]))
    rim = tige("garde_tranche", "relieurs_cuir", c, 1.0, 4, np.concatenate([[0], s]), tranche, haut=(0.036 * (q[0, 0] - 0.4) * sort[0], *sort), doux=False,
               section=lambda w: np.column_stack([0.30 * np.cos(w) ** 0.8, 0.42 * np.sin(w)]), arc=(-np.pi / 2, np.pi / 2), tours=24)
    return [dessus, dessous, rim]


PRISES = (-6.0, -2.0, 2.0, 6.0)


def poignee():
    def rayon(l):
        x = l - 9.0
        return 1 + 0.045 * np.cos(x / 9.0 * np.pi / 2)

    def relief(p, n, att):
        x = p[:, 0]
        nerf = sum(bosse(x, a, 0.26, 0.20) for a in PRISES)
        grain = cretes(p, 0.30, 3, 91)
        or_ = sum(trait(np.abs(x - a), 0.62, 0.045) + 0.8 * trait(np.abs(x - a), 0.80, 0.022) for a in PRISES)
        # couture du dessous, là où le cuir se rejoint
        t = np.abs(np.angle(np.exp(1j * (att["tour"] - np.pi))))
        cout = trait(t, 0, 0.035)
        return 0.13 * nerf + 0.012 * grain - 0.012 * or_ - 0.03 * cout, {"pore": lisse(grain, 0.05, -0.45), "or_": np.clip(or_, 0, 1), "nerf": nerf}
    st = np.array([0, 2.4, 3.0, 5.0, 7.0, 9.0, 11.0, 13.0, 15.0, 15.6, 18.0])
    return tige("poignee", "relieurs_cuir", [(-9.0, 0, 0), (9.0, 0, 0)], rayon, 16, st, relief, section=ovale(1.52, 1.18), doux=False, tours=64)


def tranchefiles():
    """Le bourrelet de soie : deux fils, sang et ivoire, passés tour à tour, et leur chaînette au pied."""
    def relief(p, n, att):
        x = np.abs(p[:, 0])
        # la spire penche un peu : le fil fait le tour du bourrelet
        a = att["tour"] / (2 * np.pi) * 54 + (x - 9.3) * 1.1
        fil = np.abs(np.sin(np.pi * a))
        bloc = np.mod(np.floor(a), 5) < 2
        brin = 0.5 + 0.5 * np.sin(2 * np.pi * (a * 3 + (x - 9.3) * 6))
        chaine = lisse(np.abs(x - 8.92), 0.20, 0.13)
        b = np.mod(att["tour"] / (2 * np.pi) * 27, 1.0)
        perle = np.sqrt(np.clip(1 - ((b - 0.5) / 0.5) ** 2, 0, 1))
        h = (1 - chaine) * (0.060 * fil ** 0.6 + 0.008 * brin - 0.03) + chaine * (0.10 * perle - 0.02)
        rouge = np.where(chaine > 0.5, np.mod(np.floor(att["tour"] / (2 * np.pi) * 27), 2) < 1, bloc)
        return h, {"rouge": rouge.astype(float), "brin": brin * (1 - chaine) + chaine * perle, "sillon": np.where(chaine > 0.5, 1 - perle, 1 - fil ** 0.5)}
    q = [(8.65, 1.48), (8.72, 1.78), (9.05, 1.86), (9.20, 2.02), (9.55, 2.20), (9.90, 2.02), (10.06, 1.5)]
    a = tourne("tranchefile", "relieurs_soie", q, 20, relief, section=ovale(1.0, 0.86), doux=True, tours=360, pas=0.03, densite=1.1)
    return [a, Miroir("tranchefile_bas", a, (0, 0, 0), (1, 0, 0))]


def matiere_soie(c, rivets=None):
    a, b = c.bruit(2.6, 3, 1), c.bruit(0.4, 3, 2)
    r = c["rouge"]
    k = Couche(c, melange(IVOIRE * 0.55, IVOIRE * 0.92, 0.55 + 0.4 * a + 0.3 * b), 0.50 + 0.08 * b, 0.0)
    k.pose(r, melange(SANG * 0.75, SANG * 1.9, 0.5 + 0.4 * a + 0.3 * b), 0.46 + 0.08 * b)
    k.multiplie(0.78 + 0.30 * c["brin"])
    k.pose(0.80 * lisse(c["sillon"], 0.45, 0.95), np.where(r[:, None] > 0.5, SANG * 0.16, IVOIRE * 0.13), 0.9)
    k.pose(0.30 * lisse(c.bosse, 0.1, 0.8), np.where(r[:, None] > 0.5, SANG * 2.4, IVOIRE), 0.36)
    return salit(k, 0.7, (0.030, 0.020, 0.014))


# ---- pommeau et signet ------------------------------------------------------------------------------------------------------------
def pommeau():
    def relief(p, n, att):
        x = p[:, 0]
        cran = sum(trait(x, a, 0.035) for a in (-10.10, -10.24))
        # languettes de fermoir, limées autour de la calotte
        a = np.mod(att["tour"] / (2 * np.pi) * 6, 1) - 0.5
        lang = lisse(np.abs(a), 0.36, 0.32) * lisse(x, -10.95, -10.85) * lisse(x, -10.34, -10.42)
        return 0.03 * lang - 0.03 * cran + 0.006 * fbm(p, 0.8, 3, 101), {"cran": cran}
    q = [(-9.86, 1.35), (-9.90, 1.86), (-10.34, 1.92), (-10.95, 1.55), (-11.22, 0.80), (-11.34, 0.0)]
    calotte = tourne("calotte", "laiton", q[::-1], 18, relief, section=ovale(1.0, 0.86), tours=96)
    o = np.array([-12.55, 0, 0])
    boucle = anneau("anneau", "laiton", 1.42, 0.34, 0.62, 2.35, 18, 7, lambda p, n, att: (0.006 * fbm(p, 0.7, 3, 103), {}), repere=(np.eye(3), o))
    return [calotte, boucle]


def signet():
    """Le signet : un ruban sang replié autour de l'anneau, cousu sur lui-même, et coupé net en biais."""
    fil = np.array([-13.97, 0.0, 0.0])                    # l'anneau, là où le ruban en fait le tour
    tour = [(0.40 * np.cos(a), 0.0, 0.40 * np.sin(a)) for a in np.radians([-120, -80, -40, 0, 40, 80, 120])]
    c = courbe(np.array([(-15.95, -0.30, -0.02), (-15.1, -0.12, -0.13), *(fil + tour), (-15.1, -0.12, 0.13), (-16.0, -0.32, 0.05), (-18.4, -1.15, -0.25), (-21.2, -1.75, 0.35),
                         (-24.2, -1.60, 0.30), (-27.6, -2.35, -0.35)]), 0.03, ferme=False)
    l = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))])
    t = unitaire(np.gradient(c, axis=0))
    vrille = interpole(l, [(0, 0.0), (4.6, 0.0), (8.5, 0.55), (12.5, 0.10), (l[-1], -0.35)])
    lat = np.column_stack([0 * l, np.cos(vrille), np.sin(vrille)])
    lat = unitaire(lat - (lat * t).sum(1)[:, None] * t)

    def surface(u, v):
        i = lambda x: np.stack([np.interp(u, l, x[:, k]) for k in range(3)], -1)
        cre = 0.05 * np.sin(np.asarray(v) * 5.2 + np.asarray(u) * 0.7)
        return i(c) + i(lat) * np.asarray(v)[..., None] + np.cross(i(t), i(lat)) * cre[..., None]
    f = l[-1]
    pas = np.concatenate([[0.8, 1.45, 1.85, 2.2, 2.55, 2.9, 3.3, 4.1], np.arange(5.2, f - 1.6, 1.35)])
    bord = np.array([(0, -0.55), *[(x, -0.55) for x in pas], (f - 1.15, -0.55), (f, 0.55), *[(x, 0.55) for x in pas[::-1]], (0, 0.55)])

    def relief(u, v, p):
        cote = np.sin(2 * np.pi * u / 0.115)
        lis = lisse(np.abs(v), 0.47, 0.50)
        use = np.maximum(lisse(f - 1.15 * (0.55 - v) / 1.1 - u, 0.5, 0.0), lisse(u, 0.25, 0.0))
        # la couture qui ferme la boucle : quatre points, dont un a lâché
        points = sum(trait(u, 4.05, 0.07) * lisse(np.abs(v - y), 0.10, 0.07) for y in (-0.36, -0.12, 0.36))
        return 0.010 * cote * (1 - lis) + 0.012 * lis + 0.03 * points, {"cote": cote, "lisiere": lis, "effile": use, "point": points}
    a = Plat("signet", "relieurs_ruban", bord, 0.028, relief, surface, densite=0.9)
    b = Plat("signet_envers", "relieurs_ruban", bord, 0.028, relief, surface, envers=True, densite=0.7)
    return [a, b]


def matiere_ruban(c, rivets=None):
    a, b = c.bruit(3.0, 3, 1), c.bruit(0.6, 3, 2)
    k = Couche(c, melange(SANG * 0.75, SANG * 1.75, 0.5 + 0.5 * a + 0.25 * b + 0.16 * c["cote"]), 0.52 + 0.08 * b, 0.0)
    k.pose(0.6 * c["lisiere"], SANG * 0.8, 0.6)
    k.pose(0.55 * c["effile"] * lisse(c.bruit(0.16, 2, 3), 0.0, 0.3), SANG * 3.0, 0.8)
    k.pose(c["point"], IVOIRE * 0.8, 0.6)
    return salit(k, 0.6, SANG * 0.12)


MATIERES.update(relieurs_lame=matiere_lame, relieurs_coin=matiere_coin, relieurs_cuir=matiere_cuir, relieurs_soie=matiere_soie, relieurs_ruban=matiere_ruban)


def epee():
    return [*lame(), *coin(), dos(), *garde(), poignee(), *tranchefiles(), *pommeau(), *signet()]


__all__ = ["ID", "NOM", "epee", "base"]
