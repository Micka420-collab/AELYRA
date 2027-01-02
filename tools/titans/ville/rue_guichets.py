"""Six guichets d'Ostrelle : emprise 3,6 × 2,4 m, service du côté -Y, le guichetier debout à l'origine.

Un guichet n'a pas besoin d'enseigne : il *est* son enseigne. La banque est un coffre sous un nautile, l'auberge une théière,
le marché une balance, l'écurie une selle, les logements une clé grande comme la maison, les guildes un anneau tressé. Chacun
se lit de face, de dos et de l'autre bout de la place ; de près on y trouve de quoi travailler. Rien ne dépasse de l'emprise
sous 2,6 m. Les deux guichets du voyage (relais des courriers, bureau des reviens-vite) sont dans `quais_kiosques`.
"""
from __future__ import annotations

import math

import numpy as np

from ..commun import kit
from ..commun.actif import Actif
from ..commun.forge import Forge, lineaire, lisser, rotation, unitaire
from .rue_emblemes import balance, cle, coquille, selle
from .rue_etals import GRENAT, OCRE, feston, petite_lanterne, raies
from .rue_lumiere import CARRE, LOIN, OCTO
from .rue_objets import CUIR, PAILLE, botte, brins, caisse, charger, fruit, monceau, panier, sac, tonneau
from .rue_outils import (BLEUE, BLEUE_CLAIRE, BOIS, BOIS_USE, CREME, DOS, FACE, INDIGO, IVOIRE, OS, S, TAU, ardoise, chiffres, collier, debout, fin, finir, gabarit,
                         os_, reunir, rive, ruban, semer, sous_toit, teinter)

MARCHAND = (0.0, 0.0, 0.0)                                                       # le guichetier : on garde |x| < 0,5 et -0,45 < y < 0,6


def _fini(f: Forge, table=None, ombre=0.55, portee=0.55):
    if f.detail >= 2:
        reunir(f, LOIN | {"bois_clair": "bois_sombre", "tuile": OS, "crepi": OS, "verre_chaud": "verre_chaud"} | (table or {}))
    else:
        reunir(f, {"cuivre_patine": "laiton", "fer_noir": "bois_sombre", "bois_clair": "bois_sombre", "corde": "toile", "terre": "toile", "tuile": OS} | (table or {}))
    return finir(f, ombre, portee, 0.25, 0.2)


def contour(a, b, n=40, p=4.5, t0=0.0, t1=TAU, ferme=True):
    """Le contour de la ville en petit : une superellipse, dans le sens direct."""
    t = np.linspace(t0, t1, n + 1)[: n if ferme else n + 1]
    c, s = np.cos(t), np.sin(t)
    r = (np.abs(c / a) ** p + np.abs(s / b) ** p) ** (-1 / p)
    return [(float(x), float(y)) for x, y in zip(r * c, r * s)]


def enceinte(a, b, ep, x, n=36, p=4.5):
    """Un mur d'épaisseur `ep` qui suit le contour et s'ouvre devant, entre -x et x."""
    def arc(a, b, n):
        t = math.atan2(-b, x)
        q = contour(a, b, n, p, t, math.pi - t, ferme=False)
        y = -b * (1 - abs(x / a) ** p) ** (1 / p)
        q[0], q[-1] = (x, y), (-x, y)
        return q
    return arc(a, b, n) + arc(a - ep, b - ep, max(6, n // 2))[::-1]


def pastille(f: Forge, c, r, dessin, n=18, base=FACE, recul=0.0):
    """Une image ronde de l'atlas. Elle regarde -y."""
    u0, v0, u1, v1 = kit.case(dessin)
    m = max(8, n // (1 + f.detail))
    a = np.arange(m) / m * TAU
    b = np.asarray(base, float)
    q = np.stack([r * np.cos(a), r * np.sin(a), 0 * a + recul], 1) @ b.T + np.asarray(c, float)
    f.matiere("enseignes")
    k = 0.97
    f.polygone(q, np.stack([(u0 + u1) / 2 + (u1 - u0) / 2 * k * np.cos(a), (v0 + v1) / 2 + (v1 - v0) / 2 * k * np.sin(a)], 1))


def petite_theiere(g: Forge, teinte, bande):
    """Une théière d'étagère, haute d'un mètre : cent trente triangles."""
    g.matiere("tuile", teinte)
    g.tour([(0.22, 0.0), (0.36, 0.20), (0.35, 0.40), (0.20, 0.56), (0.10, 0.64)], 8, seuil=80)
    g.matiere("tuile", bande)
    g.tour([(0.366, 0.22), (0.360, 0.34)], 8)
    g.tour([(0.09, 0.63), (0.06, 0.74), (0, 0.76)], 5, seuil=80)
    g.matiere("tuile", teinte)
    g.tube([(0.30, 0, 0.18), (0.48, 0, 0.32), (0.60, 0, 0.56)], [0.08, 0.05, 0.035], 4, haut=(0, 1, 0), bouts=False)
    g.matiere("laiton")
    t = np.linspace(0, math.pi, 7)
    g.tube(np.stack([0.26 * np.cos(t), 0 * t, 0.52 + 0.42 * np.sin(t)], 1), 0.022, 3, haut=(0, 1, 0), bouts=False)


def aloes(f: Forge, p, r=0.34, h=0.42, feuilles=11, teintes=("#6E9A4E", "#86AE5C", "#5C8848")):
    """Une plante grasse : des feuilles en lame, plus droites au cœur."""
    a = f.alea
    p = np.asarray(p, float)
    m = feuilles if f.detail == 0 else feuilles // 2
    for k in range(m):
        t, c = k * 2.39996, 1 - k / m
        u = np.array([math.cos(t), math.sin(t), 0])
        l = a.uniform(0.85, 1.1)
        f.matiere("toile", teintes[k % len(teintes)])
        f.tube([p + u * 0.03, p + u * r * (0.35 + 0.30 * c) * l + (0, 0, h * (0.62 - 0.22 * c)), p + u * r * (0.45 + 0.85 * c) * l + (0, 0, h * (1.05 - 0.62 * c))], [(0.040, 0.016), (0.046, 0.013), (0.003, 0.003)], 4 if f.detail == 0 else 3, haut=(-u[1], u[0], 0), bouts=False)


def pieces(f: Forge, p, m, r=0.026, teinte=None):
    """Une pile de pièces."""
    f.matiere("laiton", teinte)
    h = 0.007 * m
    f.tour([(r, 0), (r * 0.96, h * 0.33), (r, h * 0.34), (r * 0.96, h * 0.66), (r, h * 0.67), (r, h), (0, h)], 7, p, seuil=100)


# ------------------------------------------------------------------------------------------------ la banque
def banque(d=0):
    """Un coffre de pierre bleue, au contour de la ville, sous un nautile que tiennent quatre côtes. Au dos, la porte ronde."""
    f = Forge("SM_AEL_OST_Guichet_Banque", d, 301)
    f.prise("Marchand", MARCHAND)
    a = f.alea
    A, B, EP, X = 1.58, 1.00, 0.20, 0.96
    n = (40, 22, 12, 8)[d]
    PIERRE, SOMBRE = "#8FA6BC", "#6F87A0"
    f.matiere("calcaire_taille", PIERRE)
    if d < 3:
        f.prisme(contour(A, B, n), 0, 0.96, 0, trous=[contour(A - EP, B - EP, max(10, n // 2))] if d < 2 else [], seuil=40, sans=("bas", "haut") if d < 2 else ("bas",))
        f.prisme(enceinte(A, B, EP, X, n), 0.96, 2.04, 0, seuil=40, sans=("bas", "haut"))
        f.prisme(contour(A, B, n), 2.04, 2.16, 0, trous=[contour(A - EP, B - EP, max(10, n // 2))] if d < 2 else [], seuil=40, sans=("haut",))
    else:
        f.prisme(contour(A, B, n), 0, 2.16, 0, seuil=40, sans=("bas", "haut"))
    f.matiere(OS, SOMBRE)
    if d < 2:
        f.prisme(contour(A + 0.05, B + 0.05, n), 0, 0.15, 0.02, seuil=40, sans=("bas",))
    f.matiere(OS, BLEUE_CLAIRE)
    f.prisme(contour(A + 0.10, B + 0.10, n), 2.14, 2.26, 0.025, seuil=40, sans=("bas",) if d >= 2 else ())
    f.matiere(OS, SOMBRE)
    f.prisme(contour(1.42, 0.86, n), 2.26, 2.38 if d < 3 else 2.50, 0.02, seuil=40, sans=("bas",))
    if d < 3:
        f.prisme(contour(1.12, 0.66, n), 2.38, 2.50, 0.02, seuil=40, sans=("bas",))
    # Le nautile : deux mètres de coquille, la bouche allumée la nuit.
    with f.repere((-0.02, 0, 2.36), echelle=2.25):
        g = Forge("n", d, 7)
        coquille(g, 0.85, lueur=True)
        f.ajouter(g)
    # Quatre côtes sortent du sol, longent les angles et ferment leurs pointes sur la coquille.
    for sx in (-1, 1):
        for sy in (-1, 1):
            p = [(sx * 1.52, sy * 0.985, 0.0), (sx * 1.60, sy * 1.03, 0.75), (sx * 1.58, sy * 1.03, 1.65), (sx * 1.47, sy * 0.97, 2.26), (sx * 1.23, sy * 0.80, 2.68), (sx * 0.98, sy * 0.61, 3.02), (sx * 0.80, sy * 0.45, 3.38), (sx * 0.74, sy * 0.33, 3.68)]
            r = [0.125, 0.105, 0.100, 0.100, 0.086, 0.066, 0.040, 0.010]
            if d < 3:
                os_(f, p, r, 8 if d == 0 else 6, 18, plat=0.85, pas=0.26, anneaux=0.045, haut=(-sy, sx, 0), bouts=False)
            else:
                f.matiere(OS, IVOIRE)
                f.tube([p[0], p[3], p[6]], [0.11, 0.10, 0.04], 3, bouts=False)
    if d < 2:
        for sx in (-1, 1):
            for sy in (-1, 1):
                collier(f, (sx * 1.595, sy * 1.03, 1.02), (0.112, 0.100), 0.07, n=9)
    # La fenêtre : appui de pierre, linteau d'os, grille de laiton et son guichet cintré.
    f.matiere(OS, BLEUE_CLAIRE)
    if d < 2:
        f.boite((0, -0.955, 0.985), (2.06, 0.44, 0.075), 0.018, fil="x")
        for sx in (-1, 1):
            f.boite((sx * 0.72, -1.045, 0.88), (0.14, 0.16, 0.14), 0.016, fil="z", haut=(1, 1.0))
        os_(f, [(-1.12, -1.005, 1.90), (-0.92, -1.025, 2.02), (0, -1.035, 2.065), (0.92, -1.025, 2.02), (1.12, -1.005, 1.90)], [0.035, 0.070, 0.082, 0.070, 0.035], 7, 20, plat=0.8, haut=(0, 0, 1), bouts=False)
        f.matiere("laiton")
        for z in (1.060, 1.66, 1.925):
            f.tube([(-0.95, -0.965, z), (-0.32 if z == 1.66 else 0, -0.965, z)] if z == 1.66 else [(-0.95, -0.965, z), (0.95, -0.965, z)], 0.014, 5, bouts=False)
            if z == 1.66:
                f.tube([(0.32, -0.965, z), (0.95, -0.965, z)], 0.014, 5, bouts=False)
        t = np.linspace(0, math.pi, 11 if d == 0 else 6)
        f.tube(np.vstack([[(0.32, -0.965, 1.04)], np.stack([0.32 * np.cos(t), 0 * t - 0.965, 1.44 + 0.32 * np.sin(t)], 1), [(-0.32, -0.965, 1.04)]]), 0.018, 5 if d == 0 else 4, bouts=False)
        for x in np.linspace(-0.88, 0.88, 13 if d == 0 else 7):
            z0 = 1.44 + math.sqrt(max(0.0, 0.32 ** 2 - x * x)) if abs(x) < 0.32 else 1.04
            f.tube([(x, -0.965, z0), (x, -0.965, 2.00)], 0.0095, 4, bouts=False)
    if d == 0:
        for sx in (-1, 1):                                                       # deux volutes : la vague, dans la grille
            t = np.linspace(0, 1, 15)
            th, r = 0.4 + t * 6.4, 0.115 * (1 - 0.80 * t)
            for z in (1.36,):
                f.tube(np.stack([sx * (0.615 + r * np.cos(th)), 0 * t - 0.975, z + r * np.sin(th)], 1), 0.008, 4, bouts=False)
        # Le mur de coffrets, derrière le guichetier.
        g = gabarit(lambda g: (g.matiere("laiton"), g.boite((0, 0, 0), (0.205, 0.022, 0.185), 0.0, haut=(1, 1), sans=("+y", "-z")), g.tour([(0.020, 0.0), (0.014, 0.020), (0, 0.024)], 5, (0, -0.011, 0), base=FACE)))
        q = np.array([(-0.86 + 0.215 * i, 0.775, 0.81 + 0.195 * j) for j in range(6) for i in range(9)])
        semer(f, g, q, teintes=teinter(f, ["#FFFFFF", "#E8C49A", "#D9B07C"], len(q), 0.14))
        f.matiere("bois_sombre", BOIS)
        f.boite((0, 0.74, 0.35), (2.06, 0.20, 0.70), 0, fil="x", sans=("-z", "+y"))
        # Sur l'appui : les piles de pièces par taille, le plateau à monnaie, le registre.
        for k in range(6):
            pieces(f, (-0.86 + 0.062 * k, -1.055, 1.022), 13 - 2 * k, 0.026, ("#FFFFFF", "#F2D2B0")[k % 2])
        f.matiere("bois_sombre", BOIS_USE)
        f.boite((0.0, -1.03, 1.031), (0.36, 0.20, 0.018), 0.005, fil="x")
        for x, y, m in ((-0.08, -1.05, 1), (0.02, -1.00, 2), (0.10, -1.06, 1)):
            pieces(f, (x, y, 1.040), m)
        with f.repere((0.68, -0.80, 1.022), echelle=0.50):
            g = Forge("b", 0, 3)
            balance(g, 0.0, 0.9, 4.0, plein=False)
            f.ajouter(g)
    # L'enseigne, dans la pierre, sous l'appui.
    if d < 2:
        with fin(f, 1.8):
            f.matiere("laiton")
            f.tour([(0.335, 0), (0.345, 0.03), (0.310, 0.045), (0.295, 0.02)], 22 if d == 0 else 16, (0, -1.002, 0.555), base=FACE, seuil=40)
        pastille(f, (0, -1.022, 0.555), 0.300, "banque", 22)
    # Le dos : la porte ronde du coffre, son volant, ses huit pênes.
    b = DOS
    c = np.array([0, B - 0.01, 1.10])
    f.matiere(OS, SOMBRE)
    if d < 3:
        f.tour([(0.90, 0), (0.90, 0.06), (0.80, 0.075)] if d < 2 else [(0.88, 0), (0.88, 0.07), (0, 0.07)], (28, 20, 20)[d], c, base=b, seuil=30)
    if d < 2:
        with fin(f, 1.4):
            f.matiere("laiton", "#D8C0A0")
            f.tour([(0.80, 0.02), (0.78, 0.095), (0.62, 0.105), (0.60, 0.085), (0.24, 0.085), (0.22, 0.12), (0, 0.13)], 28 if d == 0 else 18, c, base=b, seuil=30)
            f.matiere("laiton")
            t = np.linspace(0, TAU, 19 if d == 0 else 11)
            volant = c + (0, 0.175, 0)
            f.tube(np.stack([0.33 * np.cos(t), 0 * t, 0.33 * np.sin(t)], 1) + volant, 0.022, 6 if d == 0 else 4, bouts=False)
            f.tour([(0.05, 0.10), (0.06, 0.19), (0, 0.205)], 9, c, base=b, seuil=60)
        for k in range(5):
            u = np.array([math.cos(TAU * k / 5 + 0.3), 0, math.sin(TAU * k / 5 + 0.3)])
            f.tube([volant + u * 0.03, volant + u * 0.33], 0.015, 4, bouts=False)
        if d == 0:
            for k in range(8):
                u = np.array([math.cos(TAU * (k + 0.5) / 8), 0, math.sin(TAU * (k + 0.5) / 8)])
                f.tour([(0.045, 0), (0.045, 0.028), (0.028, 0.040), (0, 0.042)], 7, c + u * 0.70 + (0, 0.10, 0), base=b, seuil=50)
            for z in (-0.42, 0.42):                                              # les gonds
                f.tube([(-0.90, B + 0.055, 1.10 + z - 0.11), (-0.90, B + 0.055, 1.10 + z + 0.11)], 0.050, 7)
    # Deux lanternes aux coins du guichet.
    if d < 3:
        for sx in (-1, 1):
            petite_lanterne(f, (sx * 1.24, -1.045, 2.10), 0.34, None, 0.10, 6)
    for k, sx in enumerate((-1, 1)):
        f.prise(f"Lumiere_{k:02d}", (sx * 1.24, -1.10, 1.82))
    f.volume((0, -0.92, 0.51), (2.90, 0.40, 1.02))
    f.volume((0, 0.90, 1.08), (2.90, 0.22, 2.16))
    for sx in (-1, 1):
        f.volume((sx * 1.36, 0, 1.08), (0.60, 2.06, 2.16))
    f.volume((0, 0, 2.33), (3.36, 2.16, 0.34))
    f.volume((0, 0, 3.40), (1.90, 0.95, 1.80))
    return _fini(f, {"calcaire_taille": "calcaire_taille"} if d < 2 else {"calcaire_taille": OS, "enseignes": "laiton", "laiton": "laiton"})



# ------------------------------------------------------------------------------------------------ l'auberge
VENTRE = [(0.80, 0.0), (0.87, 0.05), (0.80, 0.15), (0.985, 0.42), (1.105, 0.78), (1.150, 1.10), (1.150, 1.40), (1.105, 1.72), (1.000, 2.02), (0.830, 2.28), (0.690, 2.42), (0.640, 2.47)]


def _rayon(z):
    return np.interp(z, [q[1] for q in VENTRE], [q[0] for q in VENTRE])


def auberge(d=0):
    """Une théière où l'on entre : la fenêtre est taillée dans le ventre, la vapeur sort par le bec, la porte est au dos."""
    f = Forge("SM_AEL_OST_Guichet_Auberge", d, 302)
    f.prise("Marchand", MARCHAND)
    a = f.alea
    FAIENCE, FILET = "#F4EBDC", INDIGO
    Z0, Z1 = 0.98, 1.98                                                          # la fenêtre
    n = (36, 36, 12, 8)[d]                                                       # dix degrés par face : la fenêtre en ouvre dix
    A0, A1 = 220.0, 320.0

    def tranche(z0, z1):
        z = [q[1] for q in VENTRE]
        k = [(float(_rayon(z0)), z0)] + [q for q in VENTRE if z0 + 1e-6 < q[1] < z1 - 1e-6] + [(float(_rayon(z1)), z1)]
        return k if d == 0 else [k[0]] + k[1:-1][:: 2] + [k[-1]]

    def anneau(profil, m, angles=(0.0, 360.0), sens=1):                          # `tour` simplifie tout seul : on lui rend le nombre voulu
        f.tour(profil, round(m * (1 + 0.75 * d) + 0.01), seuil=60, angles=angles, sens=sens)
    f.matiere("tuile", FAIENCE)
    if d < 2:
        m = n if d == 0 else 18
        anneau(tranche(0.0, Z0), m)
        anneau(tranche(Z0, Z1), round(m * 260 / 360), (A1 - 360.0, A0))
        anneau(tranche(Z1, 2.47), m)
        # Le dedans, visible par la fenêtre : un enduit crème, et l'épaisseur de la faïence.
        f.matiere("tuile", "#E9CFA4")
        for z0, z1, w in ((0.15, Z0, None), (Z0, Z1, (A1 - 360.0, A0)), (Z1, 2.40, None)):
            q = [(r - 0.085, z) for r, z in tranche(z0, z1)]
            anneau(q if w else q[:-1][::2] + q[-1:], 10 if w is None else 14, w or (0.0, 360.0), sens=-1)
        f.matiere("tuile", FAIENCE)
        zz = [q[1] for q in tranche(Z0, Z1)]
        for ang, s in ((A0, 1), (A1, -1)):
            u = np.array([math.cos(math.radians(ang)), math.sin(math.radians(ang)), 0])
            for z0, z1 in zip(zz[:-1], zz[1:]):
                q = [u * _rayon(z0) + (0, 0, z0), u * (_rayon(z0) - 0.09) + (0, 0, z0), u * (_rayon(z1) - 0.09) + (0, 0, z1), u * _rayon(z1) + (0, 0, z1)]
                f.polygone(q if s > 0 else q[::-1])
    else:
        loin = [VENTRE[k] for k in ((0, 3, 5, 7, 9, 11) if d == 2 else (0, 5, 8, 11))]
        f.tour(loin, round(n * (1 + 0.75 * d) + 0.01), seuil=60)
    # Le couvercle, son bouton, son col de laiton.
    if d < 2:
        with fin(f, 1.6):
            f.matiere("laiton")
            f.tour([(0.64, 2.45), (0.715, 2.485), (0.715, 2.535), (0.63, 2.565)], 30, seuil=40)
            f.tour([(0.085, 3.00), (0.165, 3.045), (0.185, 3.12), (0.130, 3.20), (0.05, 3.225), (0.06, 3.26), (0, 3.30)], 11, seuil=70)
        f.matiere("tuile", FAIENCE)
        f.tour([(0.635, 2.555), (0.585, 2.72), (0.44, 2.86), (0.24, 2.96), (0.08, 3.01)], 26, seuil=70)
        f.matiere("tuile", FILET)
        f.tour([(0.592, 2.715), (0.585, 2.74), (0.565, 2.765)], 24)
    else:
        f.matiere("tuile", FAIENCE)
        f.tour([(0.64, 2.45), (0.44, 2.86), (0.12, 3.02), (0, 3.26)], round((10 if d == 2 else 6) * (1 + 0.75 * d)), seuil=60)
    # Le bec, à droite, et l'anse, tressée d'osier au milieu.
    with fin(f, 1.4):
        f.matiere("laiton")
        bec = [(0.95, 0, 0.66), (1.20, 0, 0.80), (1.38, 0, 1.22), (1.45, 0, 1.72), (1.53, 0, 2.18), (1.655, 0, 2.46)]
        f.tube(bec, [(0.30, 0.30), (0.235, 0.235), (0.165, 0.165), (0.125, 0.125), (0.105, 0.105), (0.122, 0.122)], (11, 8, 6, 4)[d], lisse=(16, 20, 15, 16)[d], haut=(0, 1, 0), bouts=d >= 2)
        if d < 2:
            p, q = np.array(bec[-1]), np.array(bec[-2])
            t = unitaire(p - q)
            u = unitaire(np.cross((0, 1.0, 0), t))
            f.tour([(0.12, -0.02), (0.150, 0.01), (0.140, 0.03), (0.105, 0.01), (0.09, -0.12)], 14, p, base=np.stack([u, np.cross(t, u), t], 1), seuil=60)
        t = np.linspace(-0.06, math.pi + 0.06, (27, 15, 9, 6)[d])
        an = np.stack([0.86 * np.cos(t), 0 * t, 2.30 + 1.62 * np.sin(t)], 1)
        f.tube(an, np.stack([0.050 + 0.012 * np.sin(t), 0.075 + 0.012 * np.sin(t)], 1), (8, 5, 4, 3)[d], haut=(0, 1, 0), bouts=False)
        if d < 2:
            for s in (-1, 1):
                f.tour([(0.115, -0.05), (0.115, 0.05)], 12, (0.835 * s, 0, 2.27), base=FACE)
                f.tour([(0, -0.075), (0.115, -0.05)], 12, (0.835 * s, 0, 2.27), base=FACE)
                f.tour([(0.115, 0.05), (0, 0.075)], 12, (0.835 * s, 0, 2.27), base=FACE)
    if d < 2:
        t = np.linspace(0.29 * math.pi, 0.71 * math.pi, 23 if d == 0 else 7)
        an = np.stack([0.86 * np.cos(t), 0 * t, 2.30 + 1.62 * np.sin(t)], 1)
        k = np.arange(len(t)) % 2
        f.matiere("toile", "#C08A54")
        f.tube(an, np.stack([0.074 + 0.012 * k, 0.098 + 0.012 * k], 1), 6 if d == 0 else 5, haut=(0, 1, 0), bouts=True, seuil=20)
    # Les filets bleus et la frise de vagues, peints sur le ventre.
    sur = lambda t, z, e=0.004: np.stack([(_rayon(z) + e) * np.cos(t), (_rayon(z) + e) * np.sin(t), z], -1)
    if d < 2:
        f.matiere("tuile", FILET)
        for z0, z1 in ((0.235, 0.275), (0.865, 0.905), (2.10, 2.135)):
            anneau([(float(_rayon(z0)) + 0.004, z0), (float(_rayon(z1)) + 0.004, z1)], 36 if d == 0 else 18)
    if d == 0:
        m = 9
        trait = lisser(np.array([(-0.10, 0.02), (0.14, 0.06), (0.34, 0.40), (0.52, 0.84), (0.74, 0.92), (0.88, 0.66), (0.78, 0.40), (0.60, 0.46), (0.62, 0.64)]), 15)
        g = np.gradient(trait, axis=0)
        nn = unitaire(np.stack([-g[:, 1], g[:, 0]], 1))
        e = np.interp(np.linspace(0, 1, len(trait)), [0, 0.35, 1], [0.05, 0.105, 0.035])[:, None]
        f.matiere("tuile", FILET)
        for k in range(m):
            if k == 6:                                                           # l'enseigne prend la place d'une vague
                continue
            A, B = (sur((k + 0.25 + w[:, 0] * 0.95) * TAU / m, 0.335 + w[:, 1] * 0.46, 0.006) for w in (trait - nn * e * 0.5, trait + nn * e * 0.5))
            P = np.stack([A[:-1], A[1:], B[1:], B[:-1]], 1)
            if np.dot(np.cross(P[3, 1] - P[3, 0], P[3, 2] - P[3, 0]), P[3, 0] * (1, 1, 0)) < 0:
                P = P[:, ::-1]
            f.poser(P, unitaire(P * (1, 1, 0.12)), P[..., :2])
    # La fenêtre : cadre de laiton, tablette de bois qui suit le ventre, petit auvent rayé.
    if d < 2:
        th = np.radians(np.linspace(A0, A1, 11 if d == 0 else 6))
        zz = np.linspace(Z0, Z1, 7 if d == 0 else 4)
        tour = np.vstack([sur(th, 0 * th + Z0, 0.0), sur(0 * zz + math.radians(A1), zz, 0.0)[1:], sur(th[::-1], 0 * th + Z1, 0.0)[1:], sur(0 * zz + math.radians(A0), zz[::-1], 0.0)[1:]])
        with fin(f, 1.6):
            f.matiere("laiton")
            f.tube(tour, 0.034, 5 if d == 0 else 4, haut=(0, 0, 1), bouts=False)
        t = np.radians(np.linspace(A0 - 3, A1 + 3, 13 if d == 0 else 7))
        ext = [(1.215 * math.cos(x), max(-1.195, 1.215 * math.sin(x))) for x in t]
        f.matiere("bois_sombre", BOIS)
        f.prisme(ext + [(0.78 * math.cos(x), 0.78 * math.sin(x)) for x in t[::-1]], 0.965, 1.02, 0.012, seuil=40)
        bas = lambda u: np.stack([1.19 * np.cos(np.radians(A0 + 6 + 88 * u)), np.maximum(-1.19, 1.19 * np.sin(np.radians(A0 + 6 + 88 * u))), 0 * u + 1.99], -1)
        haut = lambda u: sur(np.radians(A0 + 6 + 88 * u), 0 * u + 2.21, 0.01)
        raies(f, lambda u, v: tuple(np.moveaxis(bas(u) * (1 - v)[..., None] + haut(u) * v[..., None], -1, 0)), 9, (FILET, CREME), 1, 2)
        feston(f, lambda u: bas(u), 9, (FILET, CREME), 0.11, 0.06, (0, 0, 0), 4, 9)
    if d >= 2:                                                                   # de loin, la fenêtre reste : sombre, sous sa bande bleue
        zl = [q[1] for q in loin]

        def peint(angles, zs, matiere, teinte, e=0.02):                          # collé sur les facettes du ventre simplifié
            t = np.radians(np.asarray(angles, float))
            u = np.interp(t, np.arange(n + 1) / n * TAU, np.arange(n + 1))
            pas = u - np.floor(u + 1e-9)
            k = math.cos(math.pi / n) / np.cos((pas - 0.5) * TAU / n) + e
            q = lambda z: np.stack([np.interp(z, zl, [v[0] for v in loin]) * k * np.cos(t), np.interp(z, zl, [v[0] for v in loin]) * k * np.sin(t), 0 * t + z], -1)
            f.matiere(matiere, teinte)
            for z0, z1 in zip(zs[:-1], zs[1:]):
                lo, hi = q(z0), q(z1)
                P = np.stack([lo[:-1], lo[1:], hi[1:], hi[:-1]], 1)
                f.poser(P, unitaire(P * (1, 1, 0)), P[..., :2])
        peint((220, 240, 270, 300, 320) if d == 2 else (225, 270, 315), (Z0, 1.10, 1.72, Z1) if d == 2 else (Z0, 1.10, Z1), "bois_sombre", "#B08A6C")
        peint((220, 240, 270, 300, 320) if d == 2 else (225, 270, 315), (Z1, 2.16), "tuile", "#8E98C0", 0.10)
        f.matiere("tuile", FILET)
        f.tour([(float(np.interp(z, zl, [v[0] for v in loin])) + 0.012, z) for z in (0.45, 0.80)], round(n * (1 + 0.75 * d) + 0.01))
        if d == 2:
            peint((72, 90, 108), (0.10, 0.42, 1.10, 1.70), "bois_sombre", BOIS_USE)
    # Dedans : l'étagère aux théières, les tasses pendues, la lanterne ; dehors : le plateau du jour.
    if d == 0:
        for z, r in ((1.30, 0.94), (1.64, 0.96)):
            t = np.radians(np.linspace(35, 145, 9))
            f.matiere("bois_sombre", BOIS_USE)
            f.prisme([(r * math.cos(x), r * math.sin(x)) for x in t] + [((r - 0.17) * math.cos(x), (r - 0.17) * math.sin(x)) for x in t[::-1]], z, z + 0.022, 0, seuil=40)
        from .rue_emblemes import theiere
        for k, (ang, z, h, c, b) in enumerate(((52, 1.322, 0.24, "#E8C49A", GRENAT), (74, 1.322, 0.20, "#A9C4D0", CREME), (106, 1.322, 0.26, "#F4EBDC", "#5C7E94"), (130, 1.322, 0.19, "#8C5A3C", OCRE), (62, 1.662, 0.18, "#7FA898", CREME), (118, 1.662, 0.22, "#C9614A", CREME))):
            x = math.radians(ang)
            with f.repere((0.855 * math.cos(x), 0.855 * math.sin(x), z), 30 * (k % 3) - 30, echelle=h * 1.15):
                petite_theiere(f, c, b)
        g = gabarit(lambda g: (g.matiere("tuile"), g.tour([(0.020, 0), (0.036, 0.018), (0.040, 0.048)], 7, seuil=70), g.tour([(0.036, 0.046), (0.0, 0.010)], 7, sens=-1), g.tube([(0.038, 0, 0.012), (0.062, 0, 0.022), (0.040, 0, 0.040)], 0.006, 3, bouts=False)))
        t = np.radians(np.linspace(A0 + 9, A1 - 9, 8))
        semer(f, g, np.stack([1.02 * np.cos(t), 1.02 * np.sin(t), 0 * t + 1.82 + 0.02 * np.cos(np.arange(8) * 2.0)], 1), tours=a.uniform(0, 360, 8), echelles=1.15, teintes=teinter(f, ["#F4EBDC", "#A9C4D0", "#E8C49A", "#C98A94"], 8))
        f.matiere("laiton")
        for x in t:
            f.tube([(1.02 * math.cos(x), 1.02 * math.sin(x), 1.87), (1.02 * math.cos(x), 1.02 * math.sin(x), 1.985)], 0.005, 3, bouts=False)
        # Sur la tablette : une théière qui infuse, trois tasses, les brioches du matin, la clé des chambres.
        with f.repere((-0.56, -0.90, 1.022), 25, echelle=0.36):
            g = Forge("t", 0, 9)
            theiere(g, 0.0, "#F4EBDC", INDIGO, prise=None)
            f.ajouter(g)
        g = gabarit(lambda g: (g.matiere("tuile"), g.tour([(0.052, 0.0), (0.066, 0.010), (0.0, 0.004)], 9), g.tour([(0.024, 0.006), (0.042, 0.026), (0.047, 0.062)], 9, seuil=70), g.tour([(0.043, 0.055), (0.0, 0.053)], 9), g.tube([(0.044, 0, 0.020), (0.072, 0, 0.032), (0.046, 0, 0.052)], 0.007, 4, bouts=False)))
        semer(f, g, np.array([(-0.24, -1.02, 1.022), (-0.05, -1.09, 1.022), (0.44, -1.00, 1.022)]), tours=[20, 200, 120], teintes=teinter(f, ["#F4EBDC", "#A9C4D0"], 3))
        f.matiere("tuile", "#E8D6B4")
        f.tour([(0.07, 0), (0.125, 0.018), (0.130, 0.024), (0, 0.016)], 13, (0.20, -0.99, 1.022))
        charger(f, "pain", np.array([(0.05 * math.cos(x), 0.05 * math.sin(x), 0.026 + 0.034 * (k == 2)) for k, x in enumerate((0.3, 2.9, 0.0))]) * (1, 1, 1) + (0.20, -0.99, 1.022), FRUITS_PAIN, echelle=(0.62, 0.70), penche=0.1)
        with f.repere((0.70, -0.84, 1.045), base=rotation("z", 0.7) @ rotation("x", -math.pi / 2), echelle=0.26):
            g = Forge("c", 0, 3)
            cle(g, 0.0)
            f.ajouter(g)
        ardoise(f, (0.66, -0.98, 1.020), "7", 0.13, 0.10, 30, 14)
    # L'enseigne, entre deux vagues, et la porte ronde au dos.
    if d < 2:
        z = 0.565
        r = float(_rayon(z))
        pente = math.atan2(float(_rayon(0.80) - _rayon(0.35)), 0.45)
        b = rotation("x", pente) @ FACE
        with fin(f, 1.8):
            f.matiere("laiton")
            f.tour([(0.300, -0.03), (0.305, 0.030), (0.272, 0.042), (0.262, 0.02)], 20, (0, -r, z), base=b, seuil=40)
        pastille(f, np.array([0, -r, z]) + b @ np.array([0, 0, 0.022]), 0.266, "auberge", 20, b)
        porte = lambda u, v, e: sur(np.radians(90 + (u - 0.5) * 38), 0.16 + v * 1.62, e)
        voute = lambda u: 0.80 + 0.21 * np.sqrt(np.clip(1 - (2 * u - 1) ** 2, 0, 1))
        with debout(f):
            f.matiere("bois_sombre", BOIS_USE)
            f.nappe(lambda u, v: tuple(np.moveaxis(porte(u, v * voute(u), 0.022), -1, 0)), 8 if d == 0 else 8, 6 if d == 0 else 6)
        k = 10 if d == 0 else 8
        w = np.linspace(0, 1, k)
        cadre = np.vstack([porte(np.zeros(k), w * 0.80, 0.02), porte(0.5 - 0.5 * np.cos(w[1:-1] * math.pi), 0.80 + 0.21 * np.sin(w[1:-1] * math.pi), 0.02), porte(np.ones(k), (1 - w) * 0.80, 0.02)])
        f.matiere(OS, IVOIRE)
        f.tube(cadre, [(0.050, 0.040)] * len(cadre), 5 if d == 0 else 4, haut=(0, 1, 0), bouts=False)
        o = porte(np.array(0.5), np.array(0.70), 0.02)
        with fin(f, 1.8):
            f.matiere("laiton")
            f.tour([(0.175, -0.02), (0.180, 0.022), (0.148, 0.030), (0.140, 0.010)], 16, o, base=DOS, seuil=40)
            f.tour([(0.030, 0.0), (0.036, 0.040), (0, 0.060)], 8, porte(np.array(0.86), np.array(0.46), 0.03), base=DOS)
        f.matiere("verre_chaud")
        f.tour([(0.150, 0.012), (0, 0.014)], 16, o, base=DOS)
        for s in (-1, 1):
            f.matiere("laiton")
            f.boite(porte(np.array(0.5), np.array(0.70), 0.045), (0.28, 0.012, 0.014) if s < 0 else (0.014, 0.012, 0.28), 0)
    # La tasse géante : on y a planté un aloès ; sous le bec, un tonneau d'eau et son gobelet.
    c = (-1.44, -0.80, 0)
    f.matiere("tuile", FAIENCE)
    if d < 2:
        f.tour([(0.20, 0), (0.33, 0.035), (0.345, 0.055), (0.20, 0.045)], 20, c, seuil=50)
        f.tour([(0.13, 0.045), (0.145, 0.075), (0.235, 0.20), (0.268, 0.36), (0.275, 0.44), (0.255, 0.44), (0.245, 0.40)], 20, c, seuil=60)
        f.matiere("tuile", FILET)
        f.tour([(0.2735, 0.375), (0.2765, 0.405)], 20, c)
        f.matiere("tuile", FAIENCE)
        f.tube([(c[0] - 0.02, c[1] + 0.25, 0.17), (c[0] - 0.02, c[1] + 0.38, 0.20), (c[0] - 0.02, c[1] + 0.40, 0.31), (c[0] - 0.02, c[1] + 0.26, 0.37)], 0.026, 6, lisse=12, haut=(1, 0, 0), bouts=False)
        f.matiere("terre")
        f.tour([(0.25, 0.40), (0, 0.415)], 12, c)
        aloes(f, (c[0], c[1], 0.40), 0.30, 0.44, 8)
    else:
        f.tour([(0.13, 0.0), (0.27, 0.40), (0, 0.42)], 18, c)
    if d < 2:
        tonneau(f, (1.42, 0.74, 0), 0.25, 0.66, robinet=False)
        petite_lanterne(f, (1.60, 0, 2.13), 0.34, None, 0.08, 6)
        petite_lanterne(f, (0, -0.50, 2.34), 0.40, None, 0.22, 6)
    f.prise("Fumee_00", (1.71, 0, 2.54))
    f.prise("Lumiere_00", (0, -0.50, 1.95))
    f.prise("Lumiere_01", (1.60, 0, 1.84))
    m = 8
    t = np.arange(m) / m * TAU + TAU / 16
    for k in range(m):                                                           # huit pans creux : on peut se tenir dedans, la porte est peinte
        t0, t1 = TAU * k / m - TAU / 16, TAU * k / m + TAU / 16
        q = [(r * math.cos(x), r * math.sin(x)) for r in (0.98, 1.20) for x in (t0, t1)]
        z1 = 1.02 if k == 6 else 2.45
        f.volume_convexe([(x, y, z) for x, y in q for z in (0, z1)])
    f.volume((0, 0, 2.62), (1.40, 1.40, 0.40))
    f.volume((1.44, 0, 1.40), (0.50, 0.40, 2.20))
    f.volume((-1.44, -0.80, 0.22), (0.60, 0.60, 0.44))
    f.volume((1.42, 0.74, 0.33), (0.52, 0.52, 0.66))
    return _fini(f, None if d < 2 else {"terre": "bois_sombre", "enseignes": "laiton", "laiton": "laiton", "bois_sombre": "bois_sombre"}, 0.45, 0.45)


FRUITS_PAIN = ["#C98B4A", "#B87838", "#DCA868"]



# ------------------------------------------------------------------------------------------------ les logements
def grande_cle(f: Forge, p, h=4.0, vers=-1):
    """La clé debout, haute comme la maison : sa tête est une maison, sa fenêtre reste allumée des deux côtés. `vers` : le côté des dents."""
    d = f.detail
    k = h
    with f.repere(p):
        with fin(f, 1.5):
            f.matiere("laiton")
            f.tube([(0, 0, 0.0), (0, 0, 0.58 * k)], 0.036 * k, (12, 8, 5, 4)[d], bouts=False)
            t = [(-0.17, 0.56), (0.17, 0.56), (0.17, 0.755), (0.245, 0.738), (0.0, 1.0), (-0.245, 0.738), (-0.17, 0.755)]
            m = (18, 10, 8, 6)[d]
            rond = [(0.088 * k * math.cos(a), 0.70 * k + 0.088 * k * math.sin(a)) for a in np.arange(m) / m * TAU]
            f.prisme([(x * k, z * k) for x, z in t], -0.034 * k, 0.034 * k, 0.03 if d == 0 else 0, base=FACE, trous=[rond] if d < 2 else [])
            dents = [(0.02, 0.055), (0.17, 0.055), (0.17, 0.115), (0.125, 0.115), (0.125, 0.150), (0.17, 0.150), (0.17, 0.220), (0.02, 0.220)] if d < 2 else [(0.02, 0.055), (0.17, 0.055), (0.17, 0.220), (0.02, 0.220)]
            f.prisme([(vers * x * k, z * k) for x, z in dents], -0.022 * k, 0.022 * k, 0.02 if d == 0 else 0, base=FACE)
            if d < 2:
                n = 14 if d == 0 else 9
                for z0, r0 in ((0.515, 0.062), (0.470, 0.052), (0.255, 0.050), (0.030, 0.056)):
                    f.tour([(0.036 * k, (z0 - 0.016) * k), (r0 * k, (z0 - 0.008) * k), (r0 * k, (z0 + 0.010) * k), (0.036 * k, (z0 + 0.018) * k)], n, seuil=50)
        if d < 2:                                                                # les reliefs : l'ourlet du toit, le cadre, deux vagues sous la fenêtre
            f.matiere("laiton", "#F2D2A0")
            for s in (-1, 1):
                y = s * 0.036 * k
                for e in (-1, 1):
                    f.tube([(0.0, y, 0.984 * k), (e * 0.238 * k, y, 0.738 * k)], 0.013 * k, 5 if d == 0 else 4, bouts=False)
                f.tube([(-0.150 * k, y, 0.752 * k), (-0.150 * k, y, 0.578 * k), (0.150 * k, y, 0.578 * k), (0.150 * k, y, 0.752 * k)], 0.007 * k, 4, bouts=False)
                if d == 0:
                    b = FACE if s < 0 else DOS
                    t = np.linspace(-1, 1, 25)                                   # l'onde des Titans, gravée sous la fenêtre
                    q = np.stack([0.128 * t, 0.605 + 0.0135 * np.sin(4 * math.pi * t)], 1)
                    ruban(f, q * k, 0.007 * k, b, (0, s * 0.0345 * k, 0))
        f.matiere("verre_chaud")
        if d < 2:
            f.prisme(rond, -0.012 * k, 0.012 * k, base=FACE, sans=("cotes",))
            f.matiere("laiton")
            for s in (-1, 1):                                                    # l'étoile à huit branches des croisées
                for a in np.arange(4) * 45:
                    u = np.array([math.cos(math.radians(a)), 0, math.sin(math.radians(a))]) * 0.090 * k
                    f.poutre(np.array([0, s * 0.020 * k, 0.70 * k]) - u, np.array([0, s * 0.020 * k, 0.70 * k]) + u, 0.007 * k, 0.012 * k, 0, dessus=(0, 1, 0))
        elif d == 2:
            for s in (-1, 1):
                q = [(x, s * 0.038 * k, z) for x, z in rond]
                f.polygone(q if s < 0 else q[::-1])


def maisonnette(f: Forge, p, l=0.18, la=0.15, h=0.12, toit="#35607E", mur="#F6EDDA", tour=0.0):
    """Une maquette de maison, avec sa cheminée et sa porte."""
    with f.repere(p, tour):
        f.matiere(OS, mur)
        f.boite((0, 0, h / 2), (l, la, h), 0, sans=("-z", "+z"))
        z, e, r = h, 0.022, la * 0.72
        f.matiere("tuile", toit)
        for s in (-1, 1):
            q = [(-l / 2 - e, s * (la / 2 + e), z - 0.018), (l / 2 + e, s * (la / 2 + e), z - 0.018), (l / 2 + e, 0, z + r), (-l / 2 - e, 0, z + r)]
            f.polygone(q if s < 0 else q[::-1])
        f.matiere(OS, mur)
        for s in (-1, 1):
            q = [(s * l / 2, -la / 2, z), (s * l / 2, la / 2, z), (s * l / 2, 0, z + r - 0.01)]
            f.polygone(q if s > 0 else q[::-1])
        f.matiere(OS, BLEUE)
        f.boite((l * 0.28, la * 0.18, z + r * 0.75), (0.026, 0.030, 0.11), 0, sans=("-z",))
        f.matiere("verre_chaud")
        for x in (-l * 0.28, l * 0.28):
            f.polygone([(x - 0.017, -la / 2 - 0.001, h * 0.45), (x + 0.017, -la / 2 - 0.001, h * 0.45), (x + 0.017, -la / 2 - 0.001, h * 0.80), (x - 0.017, -la / 2 - 0.001, h * 0.80)])
        f.matiere("bois_sombre", "#FFFFFF")
        f.polygone([(-0.018, -la / 2 - 0.001, 0), (0.018, -la / 2 - 0.001, 0), (0.018, -la / 2 - 0.001, h * 0.62), (-0.018, -la / 2 - 0.001, h * 0.62)])


def logements(d=0):
    """Une petite maison au toit raide et, debout à côté d'elle, la clé qui l'ouvre, aussi haute qu'elle."""
    f = Forge("SM_AEL_OST_Guichet_Logements", d, 303)
    f.prise("Marchand", MARCHAND)
    a = f.alea
    CX, W, Y0, Y1, Z, EP = -0.40, 1.25, -0.92, 1.00, 2.16, 0.12                  # l'axe de la maison, sa demi-largeur, ses murs
    MUR = "#F6EDDA"
    YZ = np.array([[0, 1.0, 0], [0, 0, 1.0], [1.0, 0, 0]])
    prof = kit.profil_toit("coque", 2 * W, 1.72, 0.14, 24)
    # La façade : un pignon entier, percé d'une fenêtre et d'un œil rond ; le même au dos, avec sa porte.
    t = np.linspace(0, 1, (13, 8, 5, 3)[d])
    e, hh = prof(t)
    ok = e < W - 1e-3
    e, hh = np.append(e[ok], W), np.append(hh[ok], np.interp(W, prof(np.linspace(0, 1, 40))[0], prof(np.linspace(0, 1, 40))[1]))
    corps = [(CX - x, Z + z - 0.07) for x, z in zip(e[::-1], hh[::-1])] + [(CX + x, Z + z - 0.07) for x, z in zip(e[1:], hh[1:])] + [(CX + W, 0.0), (CX - W, 0.0)]
    arche = [(CX + x, 0.98 + z) for x, z in kit.baie(1.66, 1.06, 0.35, 9 if d == 0 else 5)]
    oeil = [(CX + 0.25 * math.cos(x), 2.86 + 0.25 * math.sin(x)) for x in np.arange((14, 8, 8, 8)[d]) / (14, 8, 8, 8)[d] * TAU]
    f.matiere(OS, MUR)
    f.prisme(corps, 0, EP, 0, trous=[arche, oeil] if d < 2 else [arche] if d == 2 else [], base=FACE, centre=(0, Y0 + EP, 0))
    f.prisme(corps, 0, EP, 0, base=FACE, centre=(0, Y1, 0), sans=() if d < 3 else ("haut",))
    for s in (-1, 1):
        f.boite((CX + s * (W - EP / 2), (Y0 + Y1) / 2, Z / 2 + (0.05 if d >= 2 else 0)), (EP, Y1 - Y0 - 2 * EP + 0.02, Z + (0.10 if d >= 2 else 0)), 0, fil="y", sans=("-z", "+z", "-y", "+y"))
    f.matiere("verre_chaud")
    if d < 2:
        f.polygone([(x, Y0 + 0.06, z) for x, z in oeil])
    # Le toit : écailles, planches de rive, et deux os croisés au faîte.
    YA, YB = -1.065, 1.105                                                       # les bouts du toit, pris dans les arbalétriers
    with f.repere((CX, (YA + YB) / 2, 0), 90):
        l = YB - YA
        for c in (-1, 1):
            f.matiere("tuile", S.toits[0])
            f.couverture(kit.pan(prof, l, c, Z, 0.10), 6, 7, teintes=list(S.toits), epaisseur=0.032, leve=0.055)
            sous_toit(f, kit.pan(prof, l - 0.02, c, Z - 0.040, 0.10), c, 3, 5)
            if d == 0:
                rive(f, kit.pan(prof, l, c, Z, 0.10), (0, c, 0), 7, 0.048, 0.012, "bois_sombre", BOIS, sort=-0.006)
        if d < 2:
            x = np.linspace(-l / 2 - 0.02, l / 2 + 0.02, 7)
            f.matiere("tuile", S.toits[-1])
            f.tube(np.stack([x, 0 * x, Z + 1.735 + 0.10 * np.abs(2 * x / l) ** 3.2], 1), [(0.090, 0.070)] * 7, 7 if d == 0 else 5)
    if d < 3:                                                                    # les arbalétriers d'os : ils sortent du sol et se croisent au-dessus du faîte
        v = np.linspace(1.0, 0.0, 5)
        ey, ez = prof(v)
        for y0, y in ((Y0 - 0.10, YA - 0.045), (Y1 + 0.10, YB + 0.040)) if d < 2 else ((Y0 - 0.10, YA - 0.045),):
            for s in (-1, 1):                                                    # ils s'écartent un peu du mur en montant, et ferment le bout des écailles
                p = [(CX + s * (W + 0.0), y0, 0.0), (CX + s * (W + 0.055), (y0 + y) / 2, 0.9), (CX + s * (W + 0.06), y, 1.7)] + [(CX + s * (b + 0.02), y, Z + c - 0.01) for b, c in zip(ey[1:-1], ez[1:-1])] + [(CX, y - 0.05 * s, Z + 1.80), (CX - s * 0.20, y - 0.06 * s, Z + 2.16)]
                os_(f, p, [0.085, 0.070, 0.068, 0.066, 0.060, 0.054, 0.046, 0.010], 7 if d == 0 else 5, 21, plat=0.8, pas=0.20, haut=(0, 1, 0), bouts=False)
    # La fenêtre du guichet : tablette, encadrement, pan de bois au-dessous.
    if d < 2:
        f.matiere("bois_sombre", BOIS)
        f.boite((CX, Y0 - 0.055, 0.965), (1.96, 0.42, 0.060), 0.014 if d == 0 else 0, fil="x")
        for s in (-1, 1):
            f.boite((CX + s * 0.90, Y0 - 0.035, 1.42), (0.11, 0.09, 0.86), 0.010, fil="z", sans=("-z", "+z", "+y"))
            f.poutre((CX + s * 0.80, Y0 - 0.20, 0.93), (CX + s * 0.80, Y0 - 0.03, 0.70), 0.08, 0.08, 0.006)
        q = np.array([(CX + x, Y0 - 0.02, 0.98 + z) for x, z in kit.baie(1.74, 1.12, 0.35, 9)])[2:]
        f.tube(q[(q[:, 2] > 1.75)], [(0.050, 0.055)] * int((q[:, 2] > 1.75).sum()), section=CARRE, haut=(0, 1, 0), seuil=30, bouts=False)
        f.boite((CX, Y0 - 0.020, 0.09), (2.44, 0.07, 0.18), 0.010, fil="x", sans=("-z", "+y"))
        for s in (-1, 1):
            os_(f, [(CX + s * 1.10, Y0 - 0.012, 0.20), (CX + s * 0.62, Y0 - 0.018, 0.42), (CX + s * 0.20, Y0 - 0.012, 0.90)], [0.045, 0.055, 0.035], 6, 8, plat=0.7, haut=(0, 1, 0), bouts=False)
        with fin(f, 1.8):
            f.matiere("laiton")
            f.tour([(0.300, -0.05), (0.305, 0.03), (0.262, 0.045), (0.245, 0.01)], 18 if d == 0 else 12, (CX, Y0, 2.86), base=FACE, seuil=40)
            for x in (0, 90):
                u = np.array([math.cos(math.radians(x)), 0, math.sin(math.radians(x))]) * 0.26
                f.poutre(np.array([CX, Y0 - 0.005, 2.86]) - u, np.array([CX, Y0 - 0.005, 2.86]) + u, 0.022, 0.03, 0, dessus=(0, -1, 0))
    elif d == 2:
        f.matiere("verre_chaud")
        f.polygone([(x, Y0 - 0.02, z) for x, z in oeil])
    if d < 3:
        f.matiere("bois_sombre", BOIS_USE)                                       # le fond : on ne voit pas à travers la maison
        f.polygone([(CX - W, 0.66, 0.0), (CX + W, 0.66, 0.0), (CX + W, 0.66, Z), (CX - W, 0.66, Z)])
    if d < 2:
        f.polygone([(CX - W, 0.66, Z - 0.02), (CX + W, 0.66, Z - 0.02), (CX + W, Y0, Z - 0.02), (CX - W, Y0, Z - 0.02)])
    if d == 0:
        # Le mur des clés : quatre rangs, chaque clé à son clou ; il en manque trois, elles sont louées.
        f.matiere(OS, "#7FA898")
        f.polygone([(CX - 1.04, 0.655, 0.92), (CX + 1.04, 0.655, 0.92), (CX + 1.04, 0.655, 2.04), (CX - 1.04, 0.655, 2.04)])

        def petite_cle(g):
            g.matiere("laiton")
            m = np.arange(7) / 7 * TAU
            for k in range(7):
                a0, a1 = m[k], m[k] + TAU / 7
                g.polygone([(r * math.cos(x), 0, r * math.sin(x)) for r, x in ((0.036, a0), (0.036, a1), (0.018, a1), (0.018, a0))])
            g.boite((0, 0, -0.085), (0.013, 0.010, 0.105), 0, sans=("+y", "+z"))
            g.polygone([(0.0, -0.002, -0.135), (0.034, -0.002, -0.135), (0.034, -0.002, -0.100), (0.0, -0.002, -0.100)])
        q = np.array([(CX - 0.92 + 0.23 * i, 0.640, 1.93 - 0.245 * j) for j in range(4) for i in range(9) if (i, j) not in ((2, 1), (6, 0), (5, 3))])
        semer(f, gabarit(petite_cle), q, echelles=a.uniform(0.95, 1.15, len(q)), teintes=teinter(f, ["#FFFFFF", "#E8C49A", "#D9D0C0"], len(q)),
              bases=np.stack([np.array([[math.cos(w), 0, -math.sin(w)], [0, 1.0, 0], [math.sin(w), 0, math.cos(w)]]) for w in a.uniform(-0.07, 0.07, len(q))]))
        f.matiere("bois_sombre", BOIS)
        for j in range(4):
            f.boite((CX, 0.648, 1.975 - 0.245 * j), (2.08, 0.020, 0.018), 0, fil="x", sans=("+y",))
        # Sur la tablette : quatre maquettes, de la chambre au logis de famille, avec leur loyer.
        for x, l, la, h, c, m in ((-1.24, 0.14, 0.13, 0.10, "#35607E", "#F6EDDA"), (-1.00, 0.17, 0.15, 0.13, "#8C3B45", "#EAD9C0"), (-0.72, 0.19, 0.16, 0.19, "#3F7C84", "#F6EDDA"), (0.27, 0.22, 0.17, 0.15, "#35607E", "#E8D0B4")):
            f.matiere("bois_sombre", BOIS_USE)
            f.boite((x, Y0 - 0.10, 1.004), (l + 0.07, la + 0.07, 0.018), 0, fil="x", sans=("-z",))
            maisonnette(f, (x, Y0 - 0.10, 1.013), l, la, h, c, m, a.uniform(-5, 5))
        ardoise(f, (-1.12, Y0 - 0.215, 0.995), "9", 0.10, 0.075, 0, 14)
        ardoise(f, (-0.50, Y0 - 0.17, 0.995), "16", 0.13, 0.095, 8, 14)
        f.matiere("bois_sombre", GRENAT)                                         # le registre, et la clé qu'on vient de rendre
        f.boite((-0.16, Y0 - 0.12, 1.012), (0.24, 0.18, 0.034), 0.004, fil="x")
        f.matiere("toile", CREME)
        f.boite((-0.16, Y0 - 0.12, 1.012), (0.232, 0.186, 0.024), 0, fil="x")
        with f.repere((-0.10, Y0 - 0.12, 1.050), base=rotation("z", 0.5) @ rotation("x", -math.pi / 2), echelle=0.22):
            g = Forge("c", 0, 3)
            cle(g, 0.0)
            f.ajouter(g)
        ardoise(f, (0.475, Y0 - 0.19, 0.995), "42", 0.12, 0.09, -8, 14)
    # Le dos : une vraie porte, sa lanterne, sa fente à lettres ; la cheminée fume.
    if d < 2:
        f.matiere(OS, BLEUE_CLAIRE)
        f.boite((CX, Y1 + 0.05, 0.05), (1.06, 0.18, 0.10), 0.012, fil="x", sans=("-z",))
        pt = [(x, z) for x, z in kit.baie(0.84, 1.86, 0.75, 8 if d == 0 else 5)]
        with debout(f):
            f.matiere("bois_sombre", "#C98A74")
            f.prisme(pt, 0, 0.030, 0, base=DOS, centre=(CX, Y1, 0.10), sans=("bas",))
        q = np.array([(CX - x * 1.06, Y1 + 0.03, 0.10 + z * 1.015) for x, z in pt])
        f.matiere("bois_sombre", BOIS)
        f.tube(np.vstack([[q[1] * (1, 1, 0) + (0, 0, 0.08)], q[2:], [q[0] * (1, 1, 0) + (0, 0, 0.08)]]), 0.042, section=CARRE, haut=(0, 1, 0), seuil=30, bouts=False)
        with fin(f, 1.8):
            f.matiere("laiton")
            f.tour([(0.026, 0.0), (0.034, 0.030), (0, 0.046)], 8, (CX + 0.29, Y1 + 0.03, 1.04), base=DOS)
            f.boite((CX, Y1 + 0.034, 1.05), (0.26, 0.012, 0.075), 0)
            for z in (0.46, 1.52):
                f.boite((CX - 0.16, Y1 + 0.034, z), (0.46, 0.012, 0.045), 0, fil="x")
        petite_lanterne(f, (CX + 0.66, Y1 + 0.10, 2.02), 0.32, None, 0.08, 6)
        f.matiere("bois_sombre", BOIS)
        f.poutre((CX + 0.66, Y1, 2.03), (CX + 0.66, Y1 + 0.17, 2.03), 0.04, 0.04, 0)
    if d < 3:
        f.matiere(OS, BLEUE)
        f.boite((CX - 0.62, 0.42, 3.46), (0.30, 0.34, 1.10), 0.02, fil="z")
        f.boite((CX - 0.62, 0.42, 3.99), (0.40, 0.44, 0.09), 0.02, fil="x")
        if d < 2:
            f.matiere("laiton", "#D8A088")
            f.tour([(0.085, 0), (0.075, 0.16), (0.110, 0.20), (0.02, 0.32), (0, 0.33)], 9, (CX - 0.62, 0.42, 4.03), seuil=50)
    f.prise("Fumee_00", (CX - 0.62, 0.42, 4.38))
    # La clé, sur son dé de pierre.
    K = (1.545, 0.06, 0.34)
    f.matiere(OS, BLEUE)
    f.boite((K[0], K[1], 0.13), (0.50, 0.56, 0.26), 0.03, fil="x", haut=(0.94, 0.94), sans=("-z",))
    if d < 3:
        f.matiere(OS, BLEUE_CLAIRE)
        f.boite((K[0], K[1], 0.31), (0.42, 0.47, 0.10), 0.025, fil="x", haut=(0.90, 0.90), sans=("-z",))
    grande_cle(f, K, 4.10, -1)
    if d < 2:
        petite_lanterne(f, (0.62, Y0 - 0.13, 2.10), 0.34, None, 0.09, 6)
        f.matiere("bois_sombre", BOIS)
        f.poutre((0.62, Y0 + 0.02, 2.10), (0.62, Y0 - 0.17, 2.10), 0.04, 0.04, 0)
        if d == 0:                                                               # deux pots d'aloès au pied de la clé
            f.matiere("tuile", "#6E8FA3")
            f.tour([(0.11, 0), (0.17, 0.22), (0.185, 0.27), (0.155, 0.27), (0.14, 0.23)], 12, (1.50, -0.80, 0), seuil=50)
            f.matiere("terre")
            f.tour([(0.155, 0.235), (0, 0.245)], 8, (1.50, -0.80, 0))
            aloes(f, (1.49, -0.80, 0.23), 0.22, 0.34, 9)
    f.prise("Lumiere_00", (0.62, Y0 - 0.13, 1.84))
    f.prise("Lumiere_01", (K[0], K[1] - 0.35, K[2] + 2.8))
    f.prise("Lumiere_02", (CX + 0.66, Y1 + 0.13, 1.80))
    f.volume((CX, Y0 - 0.04, 0.50), (2 * W, 0.44, 1.00))
    f.volume((CX, 0.82, 1.08), (2 * W, 0.36, 2.16))
    for s in (-1, 1):
        f.volume((CX + s * (W - 0.06), 0.04, 1.08), (0.16, Y1 - Y0, 2.16))
        f.volume((CX + s * 1.03, Y0 + 0.02, 1.08), (0.44, 0.24, 2.16))
    f.volume_convexe([(CX + x, y, z) for x, z in ((-1.40, 2.16), (1.40, 2.16), (0, 3.95)) for y in (Y0 - 0.2, Y1 + 0.2)])
    f.volume((K[0], K[1], 1.40), (0.50, 0.56, 2.80))
    f.volume((K[0], K[1], 3.60), (1.60, 0.36, 1.50))
    return _fini(f, {"tuile": "tuile", "tuile_rang": "tuile"} if d < 2 else {"tuile": "tuile_rang", "bois_sombre": OS, "laiton": OS} | ({"verre_chaud": OS} if d == 3 else {}))


# ------------------------------------------------------------------------------------------------ les guildes
def etoile_plate(f: Forge, c, r, base=FACE, matiere="toile", teinte=CREME, recul=0.0):
    """Une étoile cousue : huit pointes inégales, d'un seul tenant."""
    a = math.pi / 2 + np.arange(16) / 16 * TAU
    k = np.where(np.arange(16) % 2 == 1, 0.27, np.where(np.arange(16) % 4 == 0, 1.0, 0.62)) * r
    f.matiere(matiere, teinte)
    q = np.stack([k * np.cos(a), k * np.sin(a), 0 * a + recul], 1) @ np.asarray(base, float).T + np.asarray(c, float)
    f.poser(np.stack([np.broadcast_to(np.asarray(c, float) + np.asarray(base, float)[:, 2] * recul, q.shape), q, np.roll(q, -1, 0)], 1), np.broadcast_to(np.asarray(base, float)[:, 2], (16, 3, 3)), np.zeros((16, 3, 2)))


def guildes(d=0):
    """Un anneau tressé de trois cordons, grand comme la porte d'une ville ; derrière lui, les bannières s'ouvrent en éventail."""
    f = Forge("SM_AEL_OST_Guichet_Guildes", d, 304)
    f.prise("Marchand", MARCHAND)
    a = f.alea
    Y, ZC, R, AMP = -0.86, 1.62, 1.50, 0.165
    BLEU = "#4F7FA6"
    # L'anneau : trois cordons qui se croisent cinq fois, pris dans un socle de pierre.
    n = (92, 34, 14, 9)[d]
    t = np.linspace(-0.5 * math.pi + 0.16, 1.5 * math.pi - 0.16, n + 1)
    if d < 3:
        for j, c in enumerate((CREME, "#C99A45", BLEU)):
            w = (t + math.pi / 2) * (5 if d < 2 else 3) + TAU * j / 3
            r = R + AMP * np.sin(w)
            f.matiere("toile", c)
            f.tube(np.stack([r * np.cos(t), Y + 0.135 * np.sin(2 * w), ZC + r * np.sin(t)], 1), [(0.128, 0.100)] * len(t), (9, 5, 4)[d], haut=(0, 1, 0), bouts=False)
    else:
        f.matiere("toile")
        c = [lineaire(CREME), lineaire("#C99A45"), lineaire(BLEU)]
        for k in range(n):                                                       # neuf segments, trois couleurs : de loin la tresse se devine encore
            f._teinte = 0.6 * c[k % 3] + 0.2 * (c[(k + 1) % 3] + c[(k + 2) % 3])
            q = t[k:k + 2]
            f.tube(np.stack([R * np.cos(q), 0 * q + Y, ZC + R * np.sin(q)], 1), [(0.24, 0.17)] * 2, section=CARRE, haut=(0, 1, 0), bouts=False)
    f.matiere(OS, BLEUE)
    f.boite((0, Y, 0.09), (2.30, 0.60, 0.18), 0.03, fil="x", sans=("-z",))
    f.matiere(OS, BLEUE_CLAIRE)
    f.boite((0, Y, 0.31), (1.16, 0.58, 0.30), 0.035, fil="x", haut=(0.90, 0.92), sans=("-z",))
    if d < 2:                                                                    # la bride de laiton, et l'étoile sur la pierre
        with fin(f, 1.6):
            f.matiere("laiton")
            for x in (-0.40, 0.40):
                f.boite((x, Y, 0.315), (0.085, 0.600, 0.315), 0.010, fil="z", haut=(1.0, 0.925), sans=("-z",))
        etoile_plate(f, (0, Y - 0.279, 0.325), 0.115, rotation("x", -0.075) @ FACE, "laiton", "#FFE9C0", 0.004)
    # L'étoile, suspendue au sommet de l'anneau.
    if d < 2:
        with fin(f, 1.6):
            kit.etoile(f, (0, Y, 2.44), 0.32, relief=0.075)
            kit.etoile(f, (0, Y, 2.44), 0.32, relief=0.075, base=DOS)
            for x in (-0.55, 0.0, 0.55):
                f.tube([(x * 0.30, Y, 2.44 + 0.30 * (1 - abs(x) * 0.6)), (x, Y, ZC + math.sqrt(1.24 ** 2 - x * x))], 0.010, 4, bouts=False)
    # L'éventail : huit bannières, une par guilde, tendues entre des hampes d'os.
    G = np.array([0, 0.93, 1.42])
    LONG_, M, OUV = 2.72, 8, math.radians(56)
    TE = (INDIGO, OCRE, GRENAT, CREME, "#3F7C84", "#6B4A8C", "#C9683E", "#7FA898")
    ang = np.linspace(-OUV, OUV, M + 1)
    rm = 0.30

    def toile(k, dos=1):
        def g(u, v):
            t = ang[k] + (ang[k + 1] - ang[k]) * u
            r = rm + (LONG_ - rm) * v * (1 + 0.055 * np.sin(np.pi * u) * v ** 3)
            creux = 0.085 * np.sin(np.pi * u) * np.sin(np.pi * np.clip(v, 0, 1)) + 0.05 * np.sin(np.pi * u) * v
            return G[0] + r * np.sin(t), G[1] + creux + 0.004 * dos, G[2] + r * np.cos(t)
        return g
    for k in range(M):
        g, vif = toile(k), CREME if TE[k] != CREME else OCRE
        for v0, v1, m, c in ((0, 0.865, 6, TE[k]), (0.865, 0.925, 1, vif), (0.925, 1, 1, TE[k])) if d < 2 else ((0, 1, 6, TE[k]),):   # un galon clair, tissé dans la bannière
            f.matiere("toile", c)
            f.nappe(lambda u, v, v0=v0, v1=v1: g(u, v0 + (v1 - v0) * v), (4, 4, 3, 4)[d], m, recto_verso=True)
        if d == 0:                                                               # et l'étoile des Titans cousue sur chacune
            tm = (ang[k] + ang[k + 1]) / 2
            u = np.array([math.sin(tm), 0, math.cos(tm)])
            for s in (-1, 1):
                b = np.stack([np.array([u[2], 0, -u[0]]) * -s, u, np.array([0, s * 1.0, 0])], 1)
                etoile_plate(f, G + u * 2.02 + (0, 0.085 + 0.018 * s, 0), 0.20, b, teinte=CREME if TE[k] != CREME else INDIGO)
    if d < 3:
        for k in range(M + 1):
            u = np.array([math.sin(ang[k]), 0, math.cos(ang[k])])
            f.matiere(OS, IVOIRE)
            f.tube([G + u * 0.10, G + u * 1.4, G + u * (LONG_ + 0.10)], [0.036, 0.030, 0.018], 6 if d == 0 else 4, bouts=False)
            if d < 2:
                f.matiere("laiton")
                f.tour([(0.020, 0.0), (0.034, 0.03), (0, 0.13)], 6, G + u * (LONG_ + 0.08), base=np.stack([np.array([u[2], 0, -u[0]]), np.cross(u, np.array([u[2], 0, -u[0]])), u], 1))
    # Le pied de l'éventail : un poteau et deux jambes ; les registres des guildes sur leur étagère.
    f.matiere("bois_sombre", BOIS)
    f.boite((0, G[1], 0.72), (0.22, 0.20, 1.44), 0.012, fil="z", sans=("-z",))
    if d < 2:
        for s in (-1, 1):
            f.poutre((s * 1.30, G[1], 0.0), (s * 0.10, G[1], 1.20), 0.10, 0.12, 0.008, dessus=(0, 1, 0))
        with fin(f, 1.6):
            f.matiere("laiton")
            f.tour([(0, -0.13), (0.30, -0.13), (0.32, 0.02), (0.20, 0.07), (0.06, 0.085), (0, 0.09)], 16 if d == 0 else 10, G - (0, 0.02, 0), base=FACE, seuil=40)
        kit.etoile(f, G - (0, 0.10, 0), 0.17, relief=0.03)
        f.matiere("bois_sombre", BOIS_USE)
        for z in (0.42, 0.86):
            f.boite((0, G[1] - 0.08, z), (2.10, 0.26, 0.035), 0.004, fil="x")
        for s in (-1, 1):
            f.boite((s * 1.06, G[1] - 0.08, 0.55), (0.05, 0.28, 1.10), 0.005, fil="z", sans=("-z",))
    if d == 0:
        for j, z in enumerate((0.4375, 0.8775)):                                 # huit registres par rang, à la couleur des guildes
            x = -0.98
            for k in range(20):
                e = a.uniform(0.055, 0.095)
                if x + e > 1.00:
                    break
                if abs(x + e / 2) > 0.15 or j:
                    f.matiere("toile", TE[(k * 3 + j) % 8])
                    f.boite((x + e / 2, G[1] - 0.10, z + 0.135 + 0.015 * (k % 3)), (e - 0.006, 0.19, 0.27 + 0.03 * (k % 3)), 0, sans=("-z", "+y"))
                x += e
    # Le comptoir : une table qui traverse l'anneau, le grand registre ouvert, l'encre, les sceaux.
    f.matiere("bois_sombre", BOIS_USE)
    if d < 2:
        f.prisme([(-0.98, -1.16), (0.98, -1.16), (1.12, -1.02), (1.12, -0.52), (-1.12, -0.52), (-1.12, -1.02)], 0.945, 1.005, 0.014, seuil=30)
        for s in (-1, 1):
            f.boite((s * 0.92, -0.60, 0.47), (0.10, 0.10, 0.94), 0.010, fil="z", sans=("-z",))
        f.boite((0, -0.60, 0.80), (1.84, 0.05, 0.22), 0.006, fil="x")
    else:
        f.boite((0, -0.84, 0.97), (2.24, 0.64, 0.07), 0)
    if d < 2:
        cx = -0.05
        f.matiere("toile", GRENAT)
        f.boite((cx, -0.86, 1.015), (0.76, 0.50, 0.018), 0, fil="x", base=rotation("x", 0.10))
        for s in (-1, 1):                                                        # deux pages qui bombent
            f.matiere("toile", "#F6EDDA")
            f.nappe(lambda u, v, s=s: (cx + s * 0.355 * (u if s > 0 else 1 - u), -1.085 + 0.45 * v, 1.012 + 0.045 * v + 0.052 * np.sin(np.pi * np.clip((u if s > 0 else 1 - u), 0, 1) ** 0.6)), 5, 1)
    if d == 0:
        f.matiere("toile", "#4A4058")
        for s in (-1, 1):
            for k in range(6):
                v = 0.86 - 0.125 * k
                l = 0.20 + 0.06 * ((k * 7) % 3) / 3
                u = np.array([0.24, 0.55, 0.24 + l * 2.4])
                z = lambda u, v: 1.012 + 0.045 * v + 0.052 * np.sin(np.pi * np.clip(u, 0, 1) ** 0.6) + 0.0025
                for u0, u1 in zip(u[:-1], u[1:]):
                    q = [(cx + s * 0.355 * uu, -1.085 + 0.45 * vv, float(z(uu, vv))) for uu, vv in ((u0, v), (u1, v), (u1, v + 0.022), (u0, v + 0.022))]
                    f.polygone(q if s > 0 else q[::-1])
        f.matiere("tuile", INDIGO)
        f.tour([(0.045, 0), (0.050, 0.02), (0.030, 0.055), (0.034, 0.065), (0.0, 0.050)], 9, (0.48, -0.96, 1.005))
        f.matiere(OS, IVOIRE)
        f.tube([(0.48, -0.96, 1.03), (0.54, -0.93, 1.22), (0.63, -0.90, 1.36)], [(0.006, 0.004), (0.030, 0.004), (0.003, 0.002)], 4, lisse=6, haut=(0, 1, 0))
        for k, c in enumerate((GRENAT, INDIGO, OCRE)):                           # trois sceaux de cire et leur tampon
            f.matiere("toile", c)
            f.tour([(0.034, 0), (0.030, 0.010), (0, 0.010)], 8, (-0.62 - 0.09 * k, -1.02 + 0.03 * (k % 2), 1.005))
        f.matiere("laiton")
        f.tour([(0.030, 0), (0.030, 0.02), (0.012, 0.035), (0.020, 0.08), (0, 0.10)], 8, (-0.70, -0.86, 1.005), seuil=60)
        ardoise(f, (0.80, -1.02, 1.003), "8", 0.13, 0.10, 16, 14)
    if d < 2:
        for s in (-1, 1):
            petite_lanterne(f, (s * 0.62, Y, ZC + math.sqrt(1.24 ** 2 - 0.62 ** 2) + 0.02), 0.30, None, 0.10, 6)
    for k, s in enumerate((-1, 1)):
        f.prise(f"Lumiere_{k:02d}", (s * 0.62, Y, 2.42))
    for k in range(12):                                                          # l'anneau, en douze blocs : on passe la main au travers
        x = -0.5 * math.pi + TAU * (k + 0.5) / 12
        if R * math.sin(x) + ZC > 0:
            t0, t1 = x - TAU / 24, x + TAU / 24
            f.volume_convexe([(r * math.cos(q), Y + s, max(0.0, ZC + r * math.sin(q))) for r in (1.24, 1.78) for q in (t0, t1) for s in (-0.22, 0.22)])
    f.volume((0, -0.84, 0.50), (2.24, 0.66, 1.00))
    f.volume((0, 0.88, 0.60), (2.20, 0.42, 1.20))
    f.volume_convexe([(G[0] + r * math.sin(x), G[1] + s, G[2] + r * math.cos(x)) for r, x in ((0.1, 0.0), (2.75, -OUV), (2.75, -OUV / 2), (2.75, 0), (2.75, OUV / 2), (2.75, OUV)) for s in (-0.05, 0.12)])
    return _fini(f, None if d < 2 else {"bois_sombre": OS, "laiton": OS})


# ------------------------------------------------------------------------------------------------ le marché
def marche(d=0):
    """La grande balance du marché : un mât, un fléau, deux plateaux au-dessus des têtes, et la toile vert d'eau tendue dessous."""
    f = Forge("SM_AEL_OST_Guichet_Marche", d, 305)
    f.prise("Marchand", MARCHAND)
    a = f.alea
    MX, MY = 0.0, 0.66
    VERT = "#6E9C8C"
    # Le mât : un pied de pierre, une hampe de bois tourné, un chapiteau de laiton.
    f.matiere(OS, BLEUE)
    f.boite((MX, MY, 0.14), (0.56, 0.56, 0.28), 0.035, fil="x", haut=(0.92, 0.92), sans=("-z",))
    if d < 2:
        f.matiere(OS, BLEUE_CLAIRE)
        f.boite((MX, MY, 0.33), (0.42, 0.42, 0.12), 0.03, fil="x", haut=(0.86, 0.86), sans=("-z",))
    f.matiere("bois_sombre", BOIS)
    f.tube([(MX, MY, 0.30), (MX, MY, 1.9), (MX, MY, 4.20 if d < 2 else 4.46)], [0.125, 0.105, 0.070], section=OCTO if d < 2 else CARRE, seuil=30, bouts=False)
    HF, L, INC = 4.30, 1.56, math.radians(5.5)
    x = np.linspace(-1, 1, (25, 13, 7, 5)[d])
    fleau = np.stack([MX + x * L, 0 * x + MY, HF + 0.17 * (1 - np.abs(x)) + 0.13 * np.sin(np.abs(x) * math.pi * 0.9) - x * math.sin(INC) * L], 1)
    with fin(f, 1.5):
        f.matiere("laiton")
        f.tube(fleau, np.stack([0.034 + 0.034 * (1 - np.abs(x)), 0.052 + 0.062 * (1 - np.abs(x))], 1), (8, 6, 4, 3)[d], haut=(0, 0, 1))
        if d < 2:
            f.tour([(0.075, 4.02), (0.150, 4.09), (0.165, 4.15), (0.110, 4.22)], 14, (MX, MY, 0), seuil=50)
            for z, r in ((1.02, 0.128), (2.02, 0.116)):
                collier(f, (MX, MY, z), r, 0.09, n=10 if d == 0 else 8)
            for s in (-1, 1):
                f.tour([(0, -0.09), (0.15, -0.075), (0.17, 0.0), (0.0, 0.07)], 14, (MX, MY + s * 0.06, HF + 0.16), base=FACE if s < 0 else DOS, seuil=50)
                kit.etoile(f, (MX, MY, HF + 0.62), 0.30, relief=0.07, base=FACE if s < 0 else DOS)
            f.tube([(MX, MY, HF + 0.20), (MX, MY, HF + 0.44)], 0.028, 6, bouts=False)
            f.tube([(MX, MY - 0.02, HF + 0.08), (MX, MY - 0.03, HF - 0.42), (MX, MY - 0.03, HF - 0.50)], [0.030, 0.012, 0.004], 5, haut=(0, 1, 0))   # l'aiguille
    # Les plateaux : à gauche ce qui se mange, à droite ce qui le paie.
    for s in (-1, 1):
        b = fleau[0] if s < 0 else fleau[-1]
        c = b - (0, 0, 1.18)
        rp = 0.56
        with fin(f, 1.4):
            f.matiere("laiton")
            f.tour([(0, -0.155), (rp * 0.45, -0.130), (rp * 0.82, -0.065), (rp, 0.0), (rp * 1.06, 0.018), (rp * 1.03, 0.035), (rp * 0.94, 0.012), (0, -0.03)] if d < 2 else [(0, -0.15), (rp, 0.0), (0, 0.02)], (22, 22, 24, 15)[d], c, seuil=60)
        f.matiere("laiton", "#C9A070")
        for k in range(3 if d < 3 else 2):
            t = TAU * k / 3 + (0.5 if s < 0 else 0.0) if d < 3 else math.pi * k
            f.tube([b, c + (rp * 0.98 * math.cos(t), rp * 0.98 * math.sin(t), 0.02)], 0.011 if d < 2 else 0.020, 4 if d == 0 else 3, bouts=False)
        if d < 2:
            f.tour([(0, -0.06), (0.05, -0.03), (0.05, 0.03), (0, 0.06)], 8, b, seuil=80)
        if s < 0 and d < 2:                                                      # courges, pains et choux, gros comme des tabourets
            couleurs = {"lampion": ["#E8842E", "#F0A53C"], "ronde": ["#9DB84A", "#C9443A"], "pain": ["#C98B4A", "#DCA868"], "vague": ["#6B4A8C"]}
            for g, q, e in (("lampion", (-0.20, -0.14, 0.13), 3.0), ("lampion", (0.19, 0.17, 0.12), 2.6), ("pain", (0.20, -0.16, 0.02), 2.3), ("pain", (0.22, -0.18, 0.16), 1.9), ("ronde", (-0.12, 0.22, 0.10), 2.9), ("ronde", (-0.34, 0.08, 0.10), 2.4), ("vague", (0.0, 0.02, 0.26), 3.0)):
                charger(f, g, np.array([c + np.array(q)]), couleurs[g], echelle=(e, e * 1.01), penche=0.15)
        elif s > 0 and d < 2:                                                    # la bourse, son lien, et les pièces qui débordent
            f.matiere("toile", "#3F8F7C")
            f.tour([(0.20, -0.03), (0.33, 0.10), (0.34, 0.24), (0.24, 0.40), (0.10, 0.50), (0.17, 0.60), (0.08, 0.57)], 13 if d == 0 else 8, c, seuil=80)
            f.matiere("laiton", "#FFE9C0")
            f.tour([(0.105, 0.47), (0.135, 0.495), (0.105, 0.52)], 10, c, seuil=80)
            for k in range(7 if d == 0 else 0):
                t = -0.9 + 0.55 * k
                pieces(f, c + np.array([0.41 * math.cos(t), 0.41 * math.sin(t), 0.0]), 9 + 3 * ((k * 5) % 3), 0.052, ("#FFFFFF", "#FFE0B0")[k % 2])
        elif d == 2:
            f.matiere("toile", "#D98A3C" if s < 0 else "#3F8F7C")
            f.tour([(0.40, 0.0), (0.34, 0.28), (0, 0.42 if s < 0 else 0.55)], 15, c, seuil=80)
    # La toile : tendue du mât aux quatre poteaux, seize raies.
    ZB, ZM = 2.30, 2.98

    def toile(u, v):
        t = np.asarray(u, float) * TAU - math.pi / 2
        c_, s_ = np.cos(t), np.sin(t)
        r = (np.abs(c_ / 1.74) ** 3.4 + np.abs(s_ / 1.14) ** 3.4) ** (-1 / 3.4)
        w = np.asarray(v, float)
        k = 1 - w
        n = 16
        creux = np.abs(np.sin(np.asarray(u, float) * n * math.pi)) * 0.035 * k
        return r * c_ * k, r * s_ * k + MY * w, ZB + (ZM - ZB) * (0.30 * w + 0.70 * w ** 2.2) + 0.10 * (np.abs(c_ * s_) * 2) ** 2 * k ** 3 - creux
    if d < 3:
        raies(f, toile, 16, (VERT, CREME), 2 if d == 0 else 1, (5, 6, 6)[d])
    else:
        f.matiere("toile")
        f._teinte = (lineaire(VERT) + lineaire(CREME)) / 2
        f.nappe(toile, 32, 8, recto_verso=True)
    feston(f, lambda u: np.stack(toile(u, 0 * u), -1), 32, (VERT, CREME), 0.15, 0.08, (0, 0, 0), 3, 32 if d == 0 else 16)
    for sx in (-1, 1):
        for sy in (-1, 1):
            q = [(sx * 1.52, sy * 0.94, 0.0), (sx * 1.56, sy * 0.97, 0.8), (sx * 1.545, sy * 0.96, 1.6), (sx * 1.47, sy * 0.92, 2.36)]
            if d < 2:
                f.matiere(OS, BLEUE)
                f.boite((sx * 1.52, sy * 0.94, 0.06), (0.19, 0.19, 0.12), 0.014, fil="x", haut=(0.88, 0.88), sans=("-z",))
                os_(f, q, [0.058, 0.046, 0.048, 0.036], 7, 10, plat=0.9, pas=0.16, bouts=False)
                collier(f, (sx * 1.552, sy * 0.965, 1.30), 0.054, 0.055, n=8)
            else:
                f.matiere(OS, IVOIRE)
                f.tube([q[0], q[-1]], 0.05, section=CARRE, bouts=False)
    # Le comptoir : trois tables en fer à cheval, un tableau des cours, des échantillons par couleur.
    f.matiere("bois_sombre", BOIS_USE)
    if d >= 2:
        f.boite((0, -0.84, 0.48), (2.70, 0.50, 0.96), 0, sans=("-z",))
    else:
        with fin(f, 1.3):
            f.boite((0, -0.84, 0.955), (2.78, 0.58, 0.055), 0.012, fil="x")
            for s in (-1, 1):
                f.boite((s * 1.14, -0.10, 0.955), (0.50, 0.94, 0.055), 0.012, fil="y")
        for k in range(9):                                                       # la face : neuf planches et leurs deux ceintures
            f.matiere("bois_sombre")
            f._teinte = lineaire((BOIS, "#E2B494", BOIS_USE)[(k * 2) % 3]) * a.uniform(0.88, 1.0)
            f.boite((-1.16 + 0.29 * k, -1.055, 0.49), (0.275, 0.03, 0.87), 0.006 if d == 0 else 0, fil="z", sans=("-z", "+z", "+y"))
        f.matiere("bois_sombre", BOIS_USE)                                       # leur envers, que voit qui passe derrière le comptoir
        for s in (-1, 1):                                                        # et le fond de leurs joints
            y = -1.041 + 0.001 * s
            f.polygone([(s * 1.30, y, 0.055), (s * -1.30, y, 0.055), (s * -1.30, y, 0.925), (s * 1.30, y, 0.925)])
        f.matiere("bois_sombre", BOIS)
        for z in (0.16, 0.80):
            f.boite((0, -1.080, z), (2.66, 0.028, 0.085), 0.006, fil="x", sans=("+y",))
        for s in (-1, 1):
            f.boite((s * 1.36, -0.46, 0.47), (0.03, 1.20, 0.94), 0, fil="y", sans=("-z",))
    if d < 2:
        with fin(f, 1.8):                                                        # l'enseigne, clouée sur la face
            f.matiere("laiton")
            f.tour([(0.295, 0), (0.305, 0.03), (0.272, 0.045), (0.258, 0.02)], 20 if d == 0 else 14, (-0.58, -1.09, 0.49), base=FACE, seuil=40)
        pastille(f, (-0.58, -1.108, 0.49), 0.262, "marche", 20)
        # Le tableau des cours, à droite : trois denrées, leur prix, et si cela monte ou descend.
        b = rotation("x", math.radians(-12)) @ np.eye(3)
        c = np.array([0.90, -0.80, 1.33])
        f.matiere("bois_sombre", "#4A4650")
        f.boite(c, (0.82, 0.030, 0.66), 0, fil="x", base=b)
        f.matiere("bois_sombre", BOIS)
        for s in (-1, 1):
            f.boite(c + b @ np.array([0, 0, s * 0.345]), (0.92, 0.055, 0.055), 0.006, fil="x", base=b)
            f.boite(c + b @ np.array([s * 0.435, 0, 0]), (0.055, 0.050, 0.66), 0.006, fil="z", base=b)
    if d == 0:
        bf = b @ FACE
        for j, (nom, prix, haut_) in enumerate((("racine", "12", 1), ("ronde", "7", 0), ("lampion", "31", 1))):
            z = 0.20 - 0.205 * j
            q = c + b @ np.array([-0.30, -0.030, z])
            with f.repere(q, base=b, echelle=0.85):
                charger(f, nom, np.array([(0, -0.012, 0.0)]), {"racine": ["#F0822C"], "ronde": ["#9DB84A"], "lampion": ["#E8842E"]}[nom], echelle=(0.9, 0.91), penche=0.0)
            chiffres(f, prix, c + b @ np.array([0.0, -0.0165, z]), 0.125, bf, 0.13, matiere="toile", teinte="#F2EFE6")
            f.matiere("toile", "#8FD08A" if haut_ else "#E88A7A")
            t = c + b @ np.array([0.30, -0.018, z])
            w = 1 if haut_ else -1
            q = [t + b @ np.array(v) for v in ((-0.045, 0, -0.03 * w), (0.045, 0, -0.03 * w), (0, 0, 0.05 * w))]
            f.polygone(q if haut_ else q[::-1])
        # Les échantillons : cinq paniers ronds, du plus clair au plus sombre.
        for k, (g, pas, cc) in enumerate((("perle", 0.056, ["#7FA8D8", "#9CC0E8"]), ("corne", 0.0, ["#F2C230", "#E8D048"]), ("nacrine", 0.080, ["#F2A98C", "#F6C8A0"]), ("vague", 0.076, ["#6B4A8C", "#8456A0"]))):
            x = -1.18 + 0.345 * k
            h, r = panier(f, (x, -0.80, 0.983), 0.150, 0.085, n=10)
            if g == "corne":
                semer(f, fruit("corne"), np.array([(x + 0.016 * (j - 3), -0.80 + 0.036 * (j - 3), 0.983 + h + 0.012 * (j % 2)) for j in range(7)]), tours=a.uniform(-12, 12, 7), echelles=1.1, teintes=teinter(f, cc, 7))
            else:
                charger(f, g, monceau(r * 0.95, pas, a, 0.35)[: 14 if g == "perle" else 9] + (x, -0.80, 0.983 + h + 0.004), cc, echelle=(1.0, 1.12))
            ardoise(f, (x, -1.00, 0.983), ("2", "6", "5", "8")[k], 0.10, 0.075, a.uniform(-6, 6), 14)
        # Le boulier, sur l'aile gauche ; un sac de grain ouvert et sa pelle, sur l'aile droite.
        f.matiere("bois_sombre", BOIS)
        o = np.array([-1.14, -0.20, 0.985])
        for s in (-1, 1):
            f.boite(o + (0, s * 0.20, 0.11), (0.05, 0.022, 0.22), 0.003, fil="z", sans=("-z",))
            f.boite(o + (0, 0, 0.11 + s * 0.10), (0.05, 0.42, 0.018), 0.003, fil="y")
        g = gabarit(lambda g: (g.matiere("tuile"), g.tour([(0, -0.013), (0.020, 0.0), (0, 0.013)], 6, base=FACE, seuil=100)))
        q, t = [], []
        for j in range(4):
            f.matiere("laiton")
            z = 0.052 + 0.042 * j
            f.tube([o + (0, -0.19, z), o + (0, 0.19, z)], 0.003, 3, bouts=False)
            m = (3, 6, 1, 4)[j]
            for k in range(8):
                q.append(o + (0, -0.17 + 0.027 * k if k < m else 0.17 - 0.027 * (7 - k), z)), t.append(lineaire((GRENAT, OCRE, "#3F7C84", CREME)[j]))
        semer(f, g, np.array(q), teintes=np.array(t))
        sac(f, (1.14, 0.06, 0.982), 0.145, 0.27, "#E0CDA8", "#D9B45A", n=9)
        sac(f, (1.12, -0.26, 0.982), 0.115, 0.20, "#D9C49E", "#A8483A", n=9)
    if d < 2:                                                                    # au pied du mât : la réserve
        caisse(f, (-0.62, 0.80, 0), 0.60, 0.46, 0.42, -6, rangs=2)
        sac(f, (0.66, 0.78, 0), 0.24, 0.52, "#E0CDA8", n=9)
        sac(f, (1.08, 0.72, 0), 0.20, 0.42, "#D9C49E", n=8)
        for s in (-1, 1):
            petite_lanterne(f, (s * 1.30, -0.98, 2.33), 0.30, None, 0.10, 6)
    for k, s in enumerate((-1, 1)):
        f.prise(f"Lumiere_{k:02d}", (s * 1.30, -0.98, 2.06))
    f.volume((0, -0.82, 0.49), (2.78, 0.60, 0.98))
    for s in (-1, 1):
        f.volume((s * 1.14, -0.10, 0.49), (0.50, 0.96, 0.98))
        for sy in (-1, 1):
            f.volume((s * 1.53, sy * 0.95, 1.18), (0.18, 0.18, 2.36))
        b = fleau[0] if s < 0 else fleau[-1]
        f.volume(tuple(b - (0, 0, 1.0)), (1.16, 1.16, 0.60))
    f.volume((MX, MY, 2.10), (0.44, 0.44, 4.20))
    f.volume((-0.62, 0.80, 0.21), (0.64, 0.50, 0.42))
    f.volume((0.84, 0.76, 0.24), (0.86, 0.50, 0.48))
    return _fini(f, {"bois_clair": "bois_sombre"} if d < 2 else {"laiton": "toile", OS: "toile"})


# ------------------------------------------------------------------------------------------------ l'écurie
def ecurie(d=0):
    """Une selle grande comme un toit, posée sur son chevalet ; ses étriers portent les lanternes, le comptoir est une planche sur des bottes de paille."""
    f = Forge("SM_AEL_OST_Guichet_Ecurie", d, 306)
    f.prise("Marchand", MARCHAND)
    a = f.alea
    SX, SY, SZ, Z0 = 3.42, 3.70, 2.30, 2.03
    with f.repere((0.04, 0, Z0), echelle=(SX, SY, SZ)):
        g = Forge("s", d, 5)
        selle(g, (0.75, 0.6, 0.25, 0.0)[d], teinte="#9A5238", tapis=INDIGO)
        f.ajouter(g)
    # Le galon du tapis de selle : une bande crème le long du bord, devant et derrière.
    if d < 2:
        n = 21 if d == 0 else 9
        u = np.linspace(0.02, 0.98, n)

        def bas(u, haut):                                                        # le même calcul que `selle`, au bord du tapis
            t = math.pi / 2 * 1.02 * (1 - haut)
            tombe = np.clip((abs(t) - 0.9) / 0.70, 0, 1)
            x = (u - 0.5) * 0.92 * 1.06 * (1 - 0.06 * tombe ** 1.3) - 0.05 * tombe
            w = 0.20 + 0.06 * np.cos((u - 0.5) * math.pi)
            creux = (0.10 + 0.17 * u) * np.abs(2 * u - 1) ** 2.2
            chute = tombe * 0.56 * (1 - 0.30 * np.abs(2 * u - 1) ** 2.5)
            return np.stack([0.04 + x * SX, (w - 0.03) * math.sin(min(t, math.pi / 2)) * SY, Z0 + (0.62 + creux * max(0.0, math.cos(t)) ** 0.6 + 0.08 * math.cos(min(t, math.pi / 2)) - chute) * SZ], -1)
        for s in (-1, 1):
            A, B = bas(u, 0.0) * (1, s, 1) + (0, s * 0.054, 0.03), bas(u, 0.075) * (1, s, 1) + (0, s * 0.058, 0)
            P = np.stack([A[:-1], A[1:], B[1:], B[:-1]], 1) if s < 0 else np.stack([A[1:], A[:-1], B[:-1], B[1:]], 1)
            f.matiere("toile", CREME)
            f.poser(P, np.broadcast_to((0.0, float(s), 0.15), P.shape) / math.hypot(1, 0.15), P[..., ::2])
            if d == 0:                                                           # une frange de pompons
                g = gabarit(lambda g: (g.matiere("toile"), g.tour([(0.030, -0.13), (0.022, -0.05), (0.010, -0.02), (0, 0.0)], 5, seuil=80)))
                semer(f, g, A[1:-1] + (0, 0, -0.005), teintes=np.array([lineaire((OCRE, CREME)[k % 2]) for k in range(n - 2)]))
    # Le chevalet : une poutre faîtière et quatre jambes ; deux cornes sortent des têtes de poutre.
    f.matiere("bois_sombre", BOIS)
    f.poutre((-1.62, 0, 2.62), (1.62, 0, 2.62), 0.16, 0.20, 0.014)
    for sx in (-1, 1):
        f.matiere("bois_sombre", BOIS)
        for sy in (-1, 1):
            f.poutre((sx * 1.56, sy * 1.05, 0.0), (sx * 1.40, sy * 0.10, 2.66), 0.125, 0.105, 0.012, dessus=(sx, 0, 0.06))
        if d < 2:
            f.poutre((sx * 1.545, -0.88, 0.50), (sx * 1.545, 0.88, 0.50), 0.08, 0.10, 0.008)
            f.poutre((sx * 1.475, -0.56, 1.46), (sx * 1.475, 0.56, 1.46), 0.07, 0.09, 0.008)
        q = [(sx * 1.45, 0, 2.66), (sx * 1.78, 0, 2.77), (sx * 2.16, 0, 3.05), (sx * 2.30, 0, 3.52), (sx * 2.12, 0, 4.02), (sx * 1.98, 0, 4.20)]
        if d < 3:
            os_(f, q, [0.125, 0.130, 0.110, 0.080, 0.036, 0.008], 8 if d == 0 else 5, 17, plat=0.92, pas=0.20, anneaux=0.05, haut=(0, 1, 0), bouts=False)
        else:
            f.matiere(OS, IVOIRE)
            f.tube([q[0], q[2], q[3], q[5]], [0.12, 0.10, 0.07, 0.01], 3, haut=(0, 1, 0), bouts=False)
        if d < 2:
            with fin(f, 1.5):
                collier(f, (sx * 1.735, 0, 2.785), 0.136, 0.10, (0.95 * sx, 0, 0.30), n=11 if d == 0 else 7)
    # Le comptoir : une planche épaisse sur quatre bottes de paille.
    f.matiere("bois_sombre", BOIS_USE)
    with fin(f, 1.3):
        f.boite((0, -0.82, 0.945), (2.72, 0.56, 0.07), 0.016, fil="x")
    if d < 2:
        for x, z, t in ((-0.86, 0.0, 2), (0.0, 0.0, -1), (0.86, 0.0, 1), (-0.44, 0.455, -2), (0.45, 0.455, 2)):
            botte(f, (x, -0.80, z), 0.84, 0.46, 0.45, t, cartes=False)
    else:
        f.matiere("corde", PAILLE)
        f.boite((0, -0.80, 0.455), (2.55, 0.46, 0.91), 0, sans=("-z", "+z"))
    if d < 2:                                                                    # derrière : une barre, trois selles en vente, les licols pendus
        f.matiere("bois_sombre", BOIS)
        f.poutre((-1.44, 0.80, 0.98), (1.44, 0.80, 0.98), 0.09, 0.10, 0.008)
        for x, tc, tt in ((-0.86, "#7C4934", CREME), (0.02, "#4F6B58", OCRE), (0.90, "#8C3B45", INDIGO)):
            with f.repere((x, 0.80, 0.30), 0, echelle=(0.72, 0.72, 0.90)):
                g = Forge("s", max(1, d), 5)
                selle(g, 0.12, teinte=tc, tapis=tt)
                f.ajouter(g)
    if d == 0:
        for sx, y, r, c in ((-1, -0.35, 0.17, "#C9A46A"), (1, -0.30, 0.18, "#A8483A"), (1, 0.32, 0.16, "#C9A46A")):   # longes et lassos lovés aux jambes
            t = np.linspace(0, 3 * TAU, 40)
            x0 = sx * 1.43
            f.matiere("corde", c)
            f.tube(np.stack([x0 + 0.012 * np.cos(t * 0.5) - sx * 0.016 * t / TAU, y + r * 0.72 * (1 + 0.05 * np.sin(t / 3)) * np.cos(t), 1.46 - r * 0.9 + r * np.sin(t)], 1), 0.012, 4, haut=(1, 0, 0), bouts=False)
        # Sur la planche : une bride, la cloche d'appel, la brosse, le panier de racines, le prix de la journée.
        with fin(f, 1.8):
            f.matiere("laiton")
            f.tour([(0.095, 0), (0.090, 0.02), (0.070, 0.09), (0.040, 0.13), (0.012, 0.14), (0.020, 0.165), (0, 0.175)], 12, (0.98, -0.80, 0.985), seuil=60)
        h, r = panier(f, (-0.96, -0.82, 0.982), 0.17, 0.12, n=10)
        q = monceau(r * 0.9, 0.10, a, 0.35)[:8] + (-0.96, -0.82, 0.982 + h + 0.03)
        charger(f, "racine", q, ["#F0822C", "#E8702C"], penche=1.3)
        f.matiere("bois_sombre", "#E2B494")
        f.boite((0.62, -0.92, 1.000), (0.17, 0.08, 0.034), 0.008, fil="x")
        f.matiere("toile", "#4A4048")
        f.boite((0.62, -0.92, 0.988), (0.155, 0.068, 0.014), 0, sans=("+z", "-z"))
        f.matiere("toile", CUIR)
        t = np.linspace(0, TAU, 17)
        f.tube(np.stack([-0.40 + 0.19 * np.cos(t), -0.86 + 0.085 * np.sin(t) + 0.02 * np.cos(2 * t), 0 * t + 0.990], 1), [(0.014, 0.005)] * 17, 4, bouts=False)
        f.tube([(-0.55, -0.90, 0.990), (-0.42, -0.86, 0.999), (-0.26, -0.80, 0.990)], [(0.014, 0.005)] * 3, 4, bouts=False)
        f.matiere("laiton")
        for x, y in ((-0.585, -0.86), (-0.215, -0.86)):
            t = np.linspace(0, TAU, 9)
            f.tube(np.stack([x + 0.028 * np.cos(t), y + 0.028 * np.sin(t), 0 * t + 0.995], 1), 0.006, 3, bouts=False)
        ardoise(f, (0.24, -0.98, 0.980), "15", 0.17, 0.12, -4, 14)
        ardoise(f, (-0.72, -1.00, 0.980), "3", 0.11, 0.08, 6, 14)
        brins(f, np.stack([a.uniform(-1.4, 1.4, 34), a.uniform(-1.00, -0.42, 34), np.full(34, 0.006)], 1), a.normal(size=(34, 3)) * (1, 1, 0.04), 0.22, 0.007)
        seau = (1.34, 0.52, 0)
        f.matiere("bois_clair", "#D9BC9A")
        with debout(f):
            f.tour([(0.125, 0.0), (0.165, 0.30), (0.150, 0.30), (0.140, 0.20)], 12, seau, seuil=40)
        f.matiere("tuile", "#7FA8B8")
        f.tour([(0.142, 0.24), (0, 0.24)], 12, seau)
        f.matiere("laiton")
        for z, r in ((0.06, 0.135), (0.24, 0.157)):
            f.tour([(r, z - 0.012), (r + 0.006, z), (r + 0.002, z + 0.012)], 12, seau)
    if d < 2:                                                                    # les étriers géants tiennent chacun leur lanterne
        for s in (-1, 1):
            petite_lanterne(f, (0.04 - 0.05 * SX, s * 0.278 * SY, Z0 + 0.075 * SZ), 0.30, None, 0.0, 6)
    for k, s in enumerate((-1, 1)):
        f.prise(f"Lumiere_{k:02d}", (-0.13, s * 0.278 * SY, 2.02))
    f.volume((0, -0.82, 0.49), (2.74, 0.56, 0.98))
    f.volume((0, 0.80, 0.55), (2.90, 0.42, 1.10))
    for sx in (-1, 1):
        f.volume((sx * 1.50, 0, 1.30), (0.22, 2.16, 2.60))
    f.volume((0, 0, 3.10), (3.20, 1.90, 1.20))
    return _fini(f, {"corde": "corde", "bois_clair": "bois_sombre"} if d < 2 else {"bois_sombre": "bois_sombre", "corde": "toile", "laiton": "toile", "bois_clair": "bois_sombre"})



CATALOGUE = {
    "SM_AEL_OST_Guichet_Banque": Actif(banque, 9000, ecrans=(1.0, 0.30, 0.10, 0.03), note="coffre de pierre sous un nautile ; porte ronde au dos"),
    "SM_AEL_OST_Guichet_Logements": Actif(logements, 9000, ecrans=(1.0, 0.30, 0.10, 0.03), note="une maison et sa clé, aussi haute qu'elle"),
    "SM_AEL_OST_Guichet_Guildes": Actif(guildes, 9000, ecrans=(1.0, 0.30, 0.10, 0.03), note="anneau tressé et éventail de bannières"),
    "SM_AEL_OST_Guichet_Marche": Actif(marche, 9000, ecrans=(1.0, 0.30, 0.10, 0.03), note="une balance haute de cinq mètres ; tableau des cours à la craie"),
    "SM_AEL_OST_Guichet_Ecurie": Actif(ecurie, 9000, ecrans=(1.0, 0.30, 0.10, 0.03), note="une selle grande comme un toit, sur son chevalet"),
    "SM_AEL_OST_Guichet_Auberge": Actif(auberge, 9000, ecrans=(1.0, 0.30, 0.10, 0.03), note="une théière ; la vapeur sort à la prise `Fumee_00`"),
}
