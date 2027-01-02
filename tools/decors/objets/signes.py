"""Ce qui parle sans personne : enseignes, bannières, échelle des marées, cloche, bouées à phrase."""
from __future__ import annotations

import math

import numpy as np

from ..catalogue import Produit, c_barre, c_boite, c_cylindre, objet
from ..formes import courbe, joint, unit
from ..pieces import feu, galbe, marque, nervure_section, rond


def miroir(p):
    """Complète un demi-contour (x ≥ 0, de bas en haut) par son symétrique."""
    p = np.asarray(p, float)
    return np.concatenate([p, (p * [-1, 1])[::-1][(1 if p[-1, 0] == 0 else 0):(len(p) - (1 if p[0, 0] == 0 else 0))]])


def lisse(p, pas=0.03):
    """Contour fermé adouci."""
    p = np.asarray(p, float)
    return courbe(np.column_stack([p, np.zeros(len(p))]), pas, ferme=True)[:, :2]


CONTOURS = {
    "poissonnier": lisse([(-0.30, 0.01), (-0.22, 0.09), (-0.06, 0.145), (0.10, 0.115), (0.19, 0.035), (0.31, 0.125), (0.335, 0.105), (0.275, 0.0), (0.330, -0.115), (0.305, -0.130), (0.19, -0.035), (0.08, -0.105), (-0.08, -0.125), (-0.23, -0.075)], 0.036),
    "potier": lisse([(0.0, -0.215), (0.09, -0.210), (0.135, -0.120), (0.175, 0.0), (0.150, 0.100), (0.080, 0.155), (0.105, 0.205), (0.0, 0.215), (-0.105, 0.205), (-0.080, 0.155), (-0.150, 0.100), (-0.175, 0.0), (-0.135, -0.120), (-0.09, -0.210)], 0.036),
    "calfat": lisse([(-0.035, -0.235), (0.035, -0.235), (0.030, 0.020), (0.150, 0.030), (0.185, 0.090), (0.175, 0.165), (0.0, 0.185), (-0.175, 0.165), (-0.185, 0.090), (-0.150, 0.030), (-0.030, 0.020)], 0.038),
}


@objet("enseigne", "Enseigne de métier", "signes", "Dire le métier sans lire : silhouette visible à trente mètres.",
       ("silhouette découpée, sans un mot", "potence en côte de cuivre, tenue au mur par une écaille", "deux anneaux rompus : le vent la fait parler"),
       ("silhouettes de métier, gardées", "panneaux carrés peints, écartés : illisibles de loin"), ("poissonnier", "potier", "calfat", "cordier", "voilier"), 3300, 0.0)
def enseigne(A, v):
    r = [A.ecaille(0.120, "Metal:ecaille_c1", bombe=0.18, ep=0.08, segments=18, lobes=5).rx(90).deplace(0, -0.004, 0)]
    r += [A.clou([0.088 * math.cos(a), -0.018, 0.088 * math.sin(a)], [0, -1, 0], 0.0090, "c") for a in (0.7, 2.4, 3.9, 5.5)]
    p = courbe([(0, -0.012, -0.02), (0, -0.18, 0.052), (0, -0.46, 0.082), (0, -0.74, 0.070), (0, -0.83, 0.105), (0, -0.80, 0.145), (0, -0.765, 0.125)], 0.040)
    r.append(A.tube(p, 0.0175 - 0.0115 * np.linspace(0, 1, len(p)) ** 1.3, "Metal:jonc_c1", 8, bouts=True, haut=(1, 0, 0)))
    p = courbe([(0, -0.012, -0.075), (0, -0.14, -0.045), (0, -0.25, 0.012), (0, -0.33, 0.070)], 0.045)
    r.append(A.tube(p, 0.0095, "Metal:jonc_c1", 6, bouts=True, haut=(1, 0, 0)))
    yo, zo = -0.46, 0.072
    e = []                                                     # l'enseigne, face vers ±X
    if v in CONTOURS:
        c = CONTOURS[v]
        e.append(A.plaque(c, 0.030, "Bois:peint1" if v != "potier" else "Bois:large2", 0.005))
        h = c[:, 1].max()
        if v == "poissonnier":
            for s in (-1, 1):
                e.append(A.disque(0.017, "Metal:tete_c1", 10, bombe=0.006, teinte=0.6).rx(0 if s > 0 else 180).deplace(-0.205, 0.022, s * 0.0155))
                for x in (-0.115, -0.045, 0.025, 0.090):       # trois lignes d'écailles en cuivre
                    q = [(x, 0.058 - 0.3 * abs(x), s * 0.0165), (x + 0.018, 0.0, s * 0.0165), (x, -0.052 + 0.3 * abs(x), s * 0.0165)]
                    e.append(A.ruban(courbe(q, 0.04), (0, 0, s), 0.011, 0.0022, "Metal:feuillard_c1"))
        elif v == "potier":
            for s in (-1, 1):
                e.append(A.seve([(-0.10, 0.055, s * 0.0155), (-0.02, 0.02, s * 0.0155), (0.03, 0.065, s * 0.0155), (0.12, 0.02, s * 0.0155)], 0.0095, normale=(0, 0, s)))
                e.append(A.ruban([(-0.128, -0.105, s * 0.0150), (0.128, -0.105, s * 0.0150)], (0, 0, s), 0.022, 0.0022, "Metal:feuillard_c1"))
        else:
            for s in (-1, 1):
                e += [A.ruban([(x, 0.034, s * 0.0150), (x, 0.174, s * 0.0150)], (0, 0, s), 0.026, 0.0024, "Metal:feuillard_c1") for x in (-0.115, 0.115)]
    elif v == "cordier":        # un vrai nœud, en vraie corde
        t = np.linspace(0, 2 * math.pi, 90, endpoint=False)
        q = np.column_stack([0.105 * (np.sin(t) + 2 * np.sin(2 * t)) * 0.62, 0.105 * (np.cos(t) - 2 * np.cos(2 * t)) * 0.62, -0.036 * np.sin(3 * t)])
        e.append(A.tube(q, 0.0265, "Etoffe:corde1", 9, ferme=True, haut=(0, 0, 1)))
        h = float(q[:, 1].max()) + 0.02
    else:                       # aiguille et voile
        c = lisse([(-0.15, -0.20), (0.16, -0.17), (0.12, -0.02), (0.02, 0.13), (-0.13, 0.22)], 0.045)
        X = np.stack([np.linspace(c[0], c[1], 2)])
        n = 9
        G = np.zeros((n, 7, 3))
        for i, y in enumerate(np.linspace(-0.19, 0.215, n)):
            t = (y + 0.19) / 0.405
            x0, x1 = -0.145 + 0.010 * t, 0.165 - 0.290 * t ** 1.25
            x = np.linspace(x0, x1, 7)
            G[i] = np.column_stack([x, np.full(7, y), 0.050 * np.sin(np.pi * np.linspace(0, 1, 7)) * math.sin(math.pi * min(1, 0.15 + t))])
        e.append(A.nappe(G, ["Etoffe:ivoire1"], np.linspace(0, 0.42, n), teinte=0.7))
        e.append(A.tube(courbe([(-0.155, -0.235, 0.0), (-0.150, 0.0, 0.002), (-0.140, 0.245, 0.0)], 0.12), np.array([0.0135, 0.0125, 0.0115, 0.0105, 0.010]), "Bois:fut1", 7, bouts=True, tour=0.4))
        e.append(A.tube(courbe([(-0.15, -0.205, 0.0), (0.02, -0.215, 0.0), (0.185, -0.185, 0.0)], 0.10), 0.0105, "Bois:fut1", 6, bouts=True, tour=0.4))
        e.append(A.tube(courbe([(0.16, -0.235, 0.055), (0.03, 0.0, 0.070), (-0.10, 0.215, 0.040)], 0.10), np.linspace(0.0035, 0.0095, 6)[:len(courbe([(0.16, -0.235, 0.055), (0.03, 0.0, 0.070), (-0.10, 0.215, 0.040)], 0.10))], "Metal:jonc_f1", 6, bouts=True))
        e.append(A.corde([(-0.10, 0.215, 0.045), (-0.03, 0.16, 0.07), (-0.07, 0.05, 0.06), (0.04, -0.04, 0.065), (0.0, -0.14, 0.05)], 0.0030, "Etoffe:filin1", 4))
        h = 0.235
    e = joint(e).rx(90).rz(90)
    b = e.boite()
    z = zo - 0.090 - b[1][2]
    ys = (-0.10, 0.10) if v != "voilier" else (-0.10, 0.06)
    if v in ("cordier",):
        ys = (0.0,)
    r.append(e.deplace(0, yo, z))
    for y in ys:
        pts = e.v[np.abs(e.v[:, 1] - y) < 0.045]
        haut = float(pts[:, 2].max()) + z
        r.append(A.anneau(0.019, 0.0040, segments=10, cotes=5, manque=0.05).rz(90).deplace(0, yo + y, haut + 0.012))
        zb = float(np.interp(-(yo + y), [0.18, 0.46, 0.74], [0.052, 0.082, 0.070]))
        r.append(A.anneau(0.019, 0.0040, segments=10, cotes=5).deplace(0, yo + y, zb - 0.030))
        r.append(A.chaine([(0, yo + y, zb - 0.042), (0, yo + y, haut + 0.022)], 0.036, 0.0034, "Metal:jonc_c1", 4, 2))
    return Produit(joint(r), [c_boite(0, yo, z + b[0][2], 0.10, 0.70, b[1][2] - b[0][2]), c_barre((0, 0, 0.03), (0, -0.82, 0.10), 0.03)], pendu=True, prises={"battant": [0, yo, zo]})


@objet("poteau_directionnel", "Poteau directionnel", "signes", "Dire où va chaque rue ; les noms viennent du jeu, dans la langue du joueur.",
       ("côte plantée, coiffée d'écaille", "flèches taillées en nageoire, chacune d'une autre main", "la plus haute montre la tête de la bête, jamais le nord"),
       ("flèches en nageoire, gardée", "panneaux empilés droits, écartée : trop routier"), ("a",), 5200, 0.35)
def poteau(A, v):
    ch = [(0, 0.0, 0.0), (0.006, 0.026, 1.2), (-0.004, 0.0, 2.72)]
    k = (0.135, 0.155, 0.092, 0.104)
    sec = A.coupe(ch, *k)
    r = [A.bloc(0.52, 0.50, 0.20, 0.020), A.nervure(0, *k, ch, "equarri", 0.34, c=0.008).deplace(z=0.0)]
    r.append(A.ecaille(0.115, "Metal:ecaille_c2", bombe=0.50, ep=0.08, segments=18, lobes=5).deplace(-0.004, 0, 2.715))
    r.append(A.trois_cercles(sec, 0.42, 0.036, 0.12))
    nage = np.array([(-0.30, -0.075), (-0.10, -0.088), (0.20, -0.080), (0.36, -0.050), (0.475, 0.012), (0.36, 0.062), (0.20, 0.086), (-0.10, 0.080), (-0.31, 0.090), (-0.270, 0.004)])
    pr = {}
    for i, (z, cap, s, sorte) in enumerate(((2.42, -12, 1.12, "Bois:peint1"), (2.14, 58, 1.0, "Bois:moyen1"), (1.88, 196, 1.06, "Bois:peint2"), (1.60, 128, 0.92, "Bois:moyen4"))):
        c = nage * [s, 1.0] * [1, A.u(0.92, 1.08)] + A.r.normal(0, 0.0035, nage.shape)
        m = [A.plaque(c, 0.030, sorte, 0.005)]
        m += [A.clou((x, y, 0.0155), (0, 0, 1), 0.0105, "c") for x, y in ((-0.035, 0.040), (0.040, -0.042))]
        q = sec(z)
        R = 0.5 * float(np.ptp(q[:, 0])) + 0.018
        m = joint(m).rx(90).deplace(0.16 * s, -R - 0.012, 0).ry(A.u(-2.5, 2.5)).rz(cap).deplace(*q.mean(0), z)
        r.append(m)
        a = math.radians(cap)
        pr[f"fleche_{i + 1}"] = [round(0.24 * s * math.cos(a) + (R + 0.03) * math.sin(a), 3), round(0.24 * s * math.sin(a) - (R + 0.03) * math.cos(a), 3), z]
    r.append(A.ligature(r, (0.004, 0.020, 1.215), r=0.0110, n=5, zone="Etoffe:corde2", cotes=5, bout=0.20, limite=0.12))
    return Produit(joint(r), [c_boite(0, 0, 0, 0.52, 0.50, 0.20), c_barre((0, 0.01, 0.1), (0, 0.01, 2.75), 0.075)] + [c_barre((0, 0, z), (0.6 * math.cos(math.radians(a)), 0.6 * math.sin(math.radians(a)), z), 0.07) for z, a in ((2.42, -12), (2.14, 58), (1.88, 196), (1.60, 128))], prises=pr)


@objet("banniere", "Bannière d'Oréa", "signes", "Marquer une porte, une guilde ou une fête ; suit le vent.",
       ("anneau rompu brodé sur trois lignes de marée", "bas découpé en deux vagues inégales", "barre taillée dans une côte, pendue par deux cordes de longueurs différentes"),
       ("grande bannière verticale, gardée", "fanion triangulaire sur corde, gardée en guirlande"), ("garance", "indigo", "fanions"), 3900, 0.0)
def banniere(A, v):
    r = []
    if v == "fanions":
        L, f = 5.0, 0.42
        y = lambda x: -4 * f * (0.25 - (x / L) ** 2)
        r.append(A.corde([(x, 0, y(x)) for x in np.linspace(-L / 2, L / 2, 15)], 0.0075, "Etoffe:corde2", 5, pas=0.2))
        for i in range(13):
            x0 = -L / 2 + 0.36 + (L - 0.72) * i / 12
            l, h = 0.25, 0.30 + A.u(-0.02, 0.03)
            n = 6
            G = np.zeros((n, 3, 3))
            t = np.linspace(0, 1, n)
            for j, w in enumerate((-0.5, 0, 0.5)):
                x = x0 + w * l * (1 - 0.94 * t)
                G[:, j] = np.column_stack([x, 0.035 * t * math.sin(1.7 * i) + 0.030 * np.sin(5 * t + i) * t - 0.004, np.array([y(q) for q in (x0 + w * l * np.ones(n))]) - t * h])
            r.append(A.nappe(G, [("Etoffe:indigo1", "Etoffe:ivoire1", "Etoffe:garance1")[i % 3]], t * h, vent=t[:, None] * np.ones((1, 3))))
        return Produit(joint(r), [], pendu=True)
    H, L = 2.60, 0.86
    r.append(A.tube(courbe([(-L / 2 - 0.13, 0, -0.012), (0, 0, 0.014), (L / 2 + 0.13, 0, -0.008)], 0.16), 0.0225, "Bois:fut1", 8, bouts=True, tour=0.4, haut=(0, 0, 1)))
    for s in (-1, 1):
        r.append(A.tour([(0.0, 0.045), (0.016, 0.036), (0.030, 0.020), (0.030, -0.012), (0.024, -0.030)], "Metal:tole_c1", 9, v=(0.1, 0.6)).ry(90 * s).deplace(s * (L / 2 + 0.140), 0, -0.010))
        r.append(A.corde([(s * (L / 2 + 0.05), 0, 0.02), (s * 0.24, 0.006, 0.15), (0, 0.010, 0.255)], 0.0085, "Etoffe:corde1", 5, pas=0.12))
        r.append(A.tours(-0.018, 0.0225, 0.0080, 3, cotes=5, segments=9, bout=0).ry(90).deplace(s * (L / 2 + 0.055), 0, 0.0))
    nl, nc = 24, 13
    t, w = np.linspace(0, 1, nl), np.linspace(-0.5, 0.5, nc)
    bas = 1.0 - 0.085 * (0.5 + 0.5 * np.cos(2 * np.pi * (w * 1.55 + 0.12))) - 0.05 * (w + 0.5)
    G = np.zeros((nl, nc, 3))
    for j in range(nc):
        z = t * bas[j] * H
        G[:, j, 0] = w[j] * L * (1 - 0.035 * np.sin(np.pi * t))
        G[:, j, 1] = -0.026 - t ** 1.3 * (0.040 * np.sin(7.5 * w[j] + 2.6 * t) + 0.030 * np.sin(14 * w[j] - 4 * t + 1)) - 0.05 * t ** 2
        G[:, j, 2] = -z
    k = "Etoffe:garance1" if v == "garance" else "Etoffe:indigo1"
    r.append(A.nappe(G, [k] * 4, t * H, v=[0, 3, 6, 9, 12], vent=(t ** 1.2)[:, None] * np.ones((1, nc)), teinte=0.55))
    # passants autour de la barre
    r += [A.ruban([(x, -0.024, -0.06), (x, -0.027, 0.005), (x, 0.0, 0.029), (x, 0.027, 0.005), (x, 0.024, -0.06)], [(0, -1, 0), (0, -1, 0.4), (0, 0, 1), (0, 1, 0.4), (0, 1, 0)], 0.055, 0.003, k, bouts=False) for x in np.linspace(-L / 2 + 0.06, L / 2 - 0.06, 5)]
    # emblème cousu : l'anneau rompu, à demi noyé sous trois marées
    from scipy.interpolate import RegularGridInterpolator
    S = [RegularGridInterpolator((t, w), G[..., i], bounds_error=False, fill_value=None) for i in range(3)]
    def pose(x, z):
        q = np.column_stack([z / H, x / L])
        return np.column_stack([f(q) for f in S]) - [0, 0.006, 0]
    for q in marque(0.235):              # un cordon trempé dans la sève : il luit la nuit
        m = A.tube(pose(q[:, 0], 0.86 - q[:, 1]), 0.0105, "Terre:seve1", 4, haut=(0, -1, 0), teinte=0.75, tour=0.22)
        r.append(m.masque(3, lambda p: np.clip(-p[:, 2] / H, 0, 1) ** 1.2))
    return Produit(joint(r), [], pendu=True)


@objet("echelle_marees", "Échelle des marées", "signes", "Lire la marée : le flotteur de cuivre monte et descend avec la vraie mer du jeu.",
       ("treize crans, un par souffle de la bête", "flotteur en écaille de cuivre qui coulisse, pièce à part", "le bas est vert, le haut est gris : la mer a peint l'échelle elle-même"),
       ("mât gradué à flotteur, gardée", "cadran à aiguille, écartée : il ment quand le sol penche"), ("a", "flotteur"), 4600, 0.65)
def echelle_marees(A, v):
    H = 2.75
    if v == "flotteur":
        r = [A.tour([(0.105, -0.06)] + galbe([(0.150, -0.050), (0.182, 0.0), (0.150, 0.050)], 0.03) + [(0.105, 0.06)], "Metal:tole_c1", 22, "miroir"), A.tour([(0.105, 0.06), (0.098, 0.0), (0.105, -0.06)], "Terre:liege1", 22)]
        r.append(A.plaque(lisse([(0, -0.028), (0.085, -0.010), (0.125, 0.0), (0.085, 0.010), (0, 0.028)], 0.03), 0.006, "Metal:tole_c1", 0.0015).rx(90).deplace(0.165, -0.02, 0))
        return Produit(joint(r), [c_cylindre(0, 0, -0.06, 0.18, 0.12)], pendu=True, humide=0.0)
    r = [A.pieu(H, 0.090, 0.080, 12, chemin=[(0, 0, -0.6), (0.004, 0.003, 1.0), (0, 0, H)])]
    r.append(A.ecaille(0.150, "Metal:ecaille_c1", bombe=0.46, ep=0.07, segments=20, lobes=6).deplace(0, 0, H - 0.01))
    r.append(A.tour([(0.03, 0.06), (0.028, 0.10), (0.012, 0.125), (0.0, 0.17)], "Metal:tole_c1", 8, v=(0.1, 0.5)).deplace(0, 0, H + 0.0))
    # règle graduée : une planche ivoire et indigo devant le pieu
    for k in range(13):
        z = 0.24 + 0.182 * k
        r.append(A.planche(0.176, 0.128, 0.022, "ivoire" if k % 2 else "indigo", ebreche=0, dessous=False).ry(90).rz(-90).deplace(0, -0.098, z + 0.088))
        r.append(A.ruban([(-0.066, -0.1095, z), (0.066 + (0.05 if k in (0, 4, 8, 12) else 0), -0.1095, z)], (0, -1, 0), 0.016, 0.003, "Metal:feuillard_c1"))
    r += [A.cerclage(0.087, z, 0.034, "Metal:feuillard_f1", segments=14, sorte="f", angle=90) for z in (0.10, 2.62)]
    r.append(A.ligature(r, (0, -0.010, 1.392), r=0.0105, n=3, zone="Etoffe:corde2", cotes=5, bout=0.22, limite=0.17))
    return Produit(joint(r), [c_cylindre(0, 0, -0.6, 0.11, H + 0.75)], prises={"flotteur_bas": [0, 0, 0.24], "flotteur_haut": [0, 0, 2.42]})


@objet("panneau_avis", "Panneau d'avis", "signes", "Quêtes, avis de la ville, objets perdus : on s'y arrête.",
       ("toit d'écailles qui se chevauchent", "papiers cloués les uns sur les autres, jamais arrachés", "un clou sans papier : l'avis a été pris par quelqu'un"),
       ("panneau couvert à deux montants, gardée", "colonne ronde, écartée : elle cache le passage"), ("a",), 15000, 0.35)
def panneau_avis(A, v):
    L, r = 1.36, []
    for s in (-1, 1):
        r.append(A.nervure(0, 0.105, 0.120, 0.078, 0.088, [(s * L / 2, 0, 0), (s * (L / 2 + 0.012), 0.02, 1.0), (s * (L / 2 - 0.004), 0, 2.10)], "equarri", 0.42, c=0.006))
        r.append(A.bloc(0.30, 0.32, 0.13, 0.014).deplace(s * L / 2, 0, 0))
        r.append(A.ceinture(nervure_section(0.096, 0.110) + [s * (L / 2 + 0.006), 0.008], 0.30, 0.040, "Metal:feuillard_c1", 0.004, rivets=(1, 2)))
    r.append(A.panneau(L - 0.07, 0.92, 0.026, "brut", 0.15, 0.004, 0.0).rx(90).deplace(0, 0.022, 1.36))
    for z in (0.88, 1.84):
        r.append(A.poutre((-L / 2 + 0.03, 0.0, z), (L / 2 - 0.03, 0.0, z), 0.060, 0.050, "equarri", 0.005, pas=0.7))
    # toit : deux rangs d'écailles de mue
    r.append(A.poutre((-L / 2 - 0.20, 0.0, 2.17), (L / 2 + 0.20, 0.0, 2.17), 0.070, 0.070, "equarri", 0.006, pas=0.7))
    for s in (-1, 1):
        r.append(A.poutre((s * (L / 2 + 0.13), -0.30, 1.985), (s * (L / 2 + 0.13), 0.0, 2.205), 0.040, 0.050, "equarri", 0.004, pas=1.0))
        r.append(A.poutre((s * (L / 2 + 0.13), 0.30, 1.985), (s * (L / 2 + 0.13), 0.0, 2.205), 0.040, 0.050, "equarri", 0.004, pas=1.0))
        for rang, (y, z) in enumerate(((0.235, 2.045), (0.115, 2.145))):
            for i in range(7 - rang):
                x = -L / 2 - 0.13 + (L + 0.26) * (i + 0.5 + 0.5 * rang) / 7
                m = A.ecaille(0.150, A.choix("Terre:ecaille1", "Terre:ecaille2", "Terre:ecaille3"), bombe=0.10, ep=0.07, segments=12, lobes=6, creux=0.05, dessous=False)
                r.append(m.rx(-s * 38).deplace(x + A.u(-0.008, 0.008), s * y, z + 0.030 + A.u(0, 0.008)))
    r.append(A.tube(courbe([(-L / 2 - 0.19, 0, 2.262), (0, 0, 2.270), (L / 2 + 0.19, 0, 2.262)], 0.3), 0.036, "Bois:fut1", 7, bouts=True, tour=0.5, haut=(0, 0, 1)))
    # les avis
    def feuille(z, l, h):
        n = 11
        a = np.array([(-1, -1), (-0.3, -1.01), (0.4, -0.99), (1, -1), (1.01, -0.2), (0.99, 0.5), (1, 1), (0.3, 1.01), (-0.4, 0.99), (-1, 1), (-1.01, 0.1)]) * [l / 2, h / 2]
        a = a + A.r.normal(0, 0.0022, a.shape)
        a[3] += [-A.u(0.004, 0.026), A.u(0.004, 0.026)]
        m = A.plaque(a, 0.0016, z, 0.0004, dos=False)
        c, w = A.u(6, 14) * A.r.choice([-1, 1]), A.u(3, 9)
        return m.deforme(lambda q: np.column_stack([q[:, 0], q[:, 1], q[:, 2] + 0.0025 + np.maximum(0, -q[:, 1] / h) ** 2 * h * w / 60 + 0.004 * np.sin(c * q[:, 0] + 1) * (0.5 - q[:, 1] / h)]))
    k = 0
    for x, z, a in ((-0.44, 1.52, 4), (-0.17, 1.46, -3), (0.12, 1.55, 2), (0.42, 1.44, -6), (-0.34, 1.20, -5), (0.02, 1.17, 7), (0.33, 1.13, 3), (-0.09, 1.56, 9)):
        l, h = (0.20, 0.27) if k % 3 else (0.17, 0.225)
        r.append(feuille(("Terre:papier1", "Terre:papier2")[k % 2], l, h).rz(a).rx(90).deplace(x, 0.006 - 0.0022 * (k // 4), z))
        r.append(A.clou((x + A.u(-0.01, 0.01), 0.001 - 0.0022 * (k // 4), z + 0.40 * h), (0, -1, 0), 0.0070, "c" if k % 2 else "f"))
        k += 1
    r.append(A.clou((0.56, 0.006, 1.66), (0, -1, 0), 0.0070, "c"))
    return Produit(joint(r), [c_boite(-L / 2, 0, 0, 0.14, 0.15, 2.1), c_boite(L / 2, 0, 0, 0.14, 0.15, 2.1), c_boite(0, 0, 0.86, L, 0.10, 1.0), c_boite(0, 0, 1.98, L + 0.4, 0.70, 0.32)])


@objet("cloche_quai", "Cloche au battant emmailloté", "signes", "Appel des barques. Son battant est emmailloté : elle ne sonne plus.",
       ("portique en deux côtes qui se touchent", "bronze coulé en trois strates décalées", "battant emmailloté de toile ivoire, noué par une main pressée"),
       ("portique à deux côtes, gardée", "cloche au mur, gardée pour les maisons"), ("a",), 9200, 0.45, recit="chapitre 1 : le battant de la cloche est emmailloté")
def cloche(A, v):
    r = []
    for s in (-1, 1):
        ch = [(s * 0.62, 0, 0.10), (s * 0.60, 0, 0.75), (s * 0.44, 0, 1.55), (s * 0.12, 0, 2.05), (s * -0.03, 0, 2.13)]
        r.append(A.nervure(0, 0.135, 0.150, 0.070, 0.082, ch, "equarri", 0.22, c=0.008))
        r.append(A.bloc(0.40, 0.42, 0.17, 0.018).deplace(s * 0.62, 0, 0))
        for z in (0.32, 0.375, 0.53):
            x = float(np.interp(z, [0.10, 0.75], [0.62, 0.60]))
            r.append(A.ceinture(nervure_section(0.128, 0.142) + [s * x, 0], z, 0.036 if z < 0.5 else 0.026, "Metal:feuillard_c1", 0.005, rivets=(1, 2)))
    r.append(A.poutre((-0.50, 0, 1.40), (0.50, 0, 1.40), 0.075, 0.085, "equarri", 0.007, pas=0.4))
    r.append(A.ligature(r, (0, 0, 2.08), r=0.0125, n=4, bout=0.20, limite=0.12))
    # cloche : trois strates qui ne tombent pas d'aplomb
    zc = 1.335
    g = galbe([(0.215, -0.420), (0.196, -0.395), (0.168, -0.330)], 0.03) + [(0.172, -0.322), (0.170, -0.306)] + galbe([(0.160, -0.300), (0.146, -0.215)], 0.04) + [(0.151, -0.207), (0.149, -0.190)] + galbe([(0.140, -0.184), (0.128, -0.095), (0.085, -0.030), (0.0, -0.018)], 0.035)
    r.append(A.tour(g, "Metal:fonte_c1", 28, "miroir").deplace(z=zc))
    r.append(A.tour([(0.0, -0.045), (0.080, -0.055), (0.118, -0.110), (0.150, -0.310), (0.196, -0.418), (0.215, -0.420)], "Metal:fonte_c1", 24, "miroir").masque(0, 0.35).deplace(z=zc))
    r.append(A.anneau(0.042, 0.0115, "Metal:jonc_c1", 14, 7).deplace(0, 0, zc + 0.018))
    r.append(A.ligature(r, (-0.012, 0, 1.40), (1, 0, 0), r=0.0110, n=3, zone="Etoffe:corde2", bout=0, limite=0.075))
    r.append(A.tube([(0, 0, zc - 0.06), (0.012, 0, zc - 0.25), (0.022, 0, zc - 0.37)], 0.0095, "Metal:jonc_f1", 6))
    r.append(A.tour(galbe([(0.020, 0.095), (0.034, 0.075), (0.058, 0.030), (0.064, -0.015), (0.050, -0.052), (0.0, -0.068)], 0.022), "Etoffe:ivoire1", 14).deforme(lambda q: q * (1 + 0.075 * np.sin(5 * np.arctan2(q[:, 1], q[:, 0]) + 40 * q[:, 2]))[:, None]).deplace(0.024, 0, zc - 0.435))
    r.append(A.tours(zc - 0.372, 0.028, 0.0042, 4, zone="Etoffe:filin1", cotes=4, segments=9, bout=0.10).deplace(0.022, 0, 0))
    r.append(A.corde([(0.024, 0, zc - 0.50), (0.05, -0.02, zc - 0.62), (0.03, -0.03, zc - 0.74), (0.045, -0.025, zc - 0.86)], 0.0090, "Etoffe:corde1", 6))
    return Produit(joint(r), [c_boite(-0.62, 0, 0, 0.40, 0.42, 0.18), c_boite(0.62, 0, 0, 0.40, 0.42, 0.18), c_barre((-0.62, 0, 0.1), (-0.44, 0, 1.55), 0.075), c_barre((0.62, 0, 0.1), (0.44, 0, 1.55), 0.075), c_barre((-0.44, 0, 1.55), (0, 0, 2.12), 0.06), c_barre((0.44, 0, 1.55), (0, 0, 2.12), 0.06), c_cylindre(0, 0, zc - 0.42, 0.21, 0.42, 0.10)])


@objet("bouee_phrase", "Bouée à phrase", "signes", "Balise du chenal : treize en tout, chacune porte un morceau de phrase et autant de clous que son rang.",
       ("flotteur de liège gainé d'écailles de cuivre", "autant de clous que son rang : 1, 5 ou 13", "goutte de sève en tête, qui bat avec les lampes du quai"),
       ("flotteur galbé à mât court, gardée", "baril peint, écartée : confusion avec un tonneau"), ("un", "cinq", "treize"), 7100, 0.55, recit="Ysmée et ses treize bouées")
def bouee(A, v):
    n = {"un": 1, "cinq": 5, "treize": 13}[v]
    r = [A.tour(galbe([(0.055, -0.350), (0.24, -0.22), (0.335, -0.02), (0.345, 0.09), (0.290, 0.235), (0.165, 0.330)], 0.055), "Terre:ecaille1", 30, v=(0.96, 0.04), repete=6)]
    r.append(A.tour([(0.0, -0.40), (0.045, -0.395), (0.085, -0.365), (0.110, -0.325)], "Metal:tole_c1", 14, v=(0.1, 0.8)))
    prof = lambda z: float(np.interp(z, [-0.36, -0.345, -0.22, -0.02, 0.09, 0.235, 0.33], [0, 0.10, 0.24, 0.335, 0.345, 0.290, 0.165]))
    for z, h in ((-0.115, 0.046), (0.030, 0.046), (0.222, 0.036)):      # trois cercles, posés sur la pente de la coque
        c = (prof(z - 0.5 * h) - prof(z + 0.5 * h)) / h
        r.append(A.cerclage(prof(z) + 0.002, 0, h, "Metal:feuillard_c2", 0.006, segments=28, angle=A.u(0, 360), rivets=2, conique=c).deplace(z=z))
    r.append(A.ecaille(0.205, "Metal:ecaille_c1", bombe=0.24, ep=0.06, segments=20, lobes=6).deplace(z=0.315))
    r.append(A.prisme(nervure_section(0.060, 0.070), courbe([(0, 0, 0.34), (0.004, 0.012, 0.75), (0, 0, 1.20)], 0.28), "equarri", np.column_stack([np.linspace(1, 0.62, 4)] * 2), 0.005, (0, 1, 0)))
    r.append(A.tour([(0.0, 1.30), (0.050, 1.265), (0.062, 1.225), (0.036, 1.185), (0.022, 1.165)][::-1], "Terre:seve1", 12, v=(0.1, 0.9)))
    for k in range(3):
        a = 2 * math.pi * k / 3
        q = np.array([(0.025, 0, 1.155), (0.076, 0, 1.205), (0.070, 0, 1.275), (0.012, 0, 1.335)])
        r.append(A.tube(courbe(q, 0.04), 0.0060, "Metal:jonc_c1", 5, bouts=True, haut=(0, 1, 0)).rz(math.degrees(a)))
    # planchette de la phrase, et les clous du rang
    r.append(A.planche(0.46, 0.115, 0.018, "ivoire", ebreche=1).rx(90).deplace(0, -0.045, 0.84))
    r.append(A.planche(0.40, 0.100, 0.018, "indigo", ebreche=1).rx(90).ry(-4).deplace(0.01, -0.043, 0.70))
    r += [A.clou((x, -0.056, z), (0, -1, 0), 0.0075, "c") for x in (-0.03, 0.03) for z in (0.84, 0.70)]
    for i in range(n):
        a = math.radians(-90 + (i - (n - 1) / 2) * 13.5)
        R = prof(0.125) + 0.002
        r.append(A.clou((R * math.cos(a), R * math.sin(a), 0.125), (math.cos(a), math.sin(a), 0.25), 0.0125, "c"))
    r.append(A.anneau(0.050, 0.0085, "Metal:jonc_f1", 14, 6, manque=0.05).deplace(0, 0, -0.395))
    r.append(A.corde([(0.0, 0.0, -0.42), (0.02, 0.0, -0.60), (-0.03, 0.02, -0.85), (0.01, 0, -1.10)], 0.0125, "Etoffe:corde2", 6))
    return Produit(joint(r), [c_cylindre(0, 0, -0.34, 0.20, 0.30, 0.345), c_cylindre(0, 0, -0.04, 0.345, 0.38, 0.18), c_barre((0, 0, 0.3), (0, 0, 1.32), 0.06)], [feu((0, 0, 1.24), 0.30, 5.0)], {"phrase_haute": [0, -0.06, 0.84], "phrase_basse": [0.01, -0.058, 0.70], "flottaison": [0, 0, 0.0]}, pendu=True)


@objet("mat_pavois", "Mât de pavois", "signes", "Porte une bannière ; se voit de loin et guide vers l'entrée du quai.",
       ("mât en côte, planté dans une vertèbre de pierre", "vergue ligaturée, qu'on abaisse pour changer la toile", "coiffe d'écaille, visible par-dessus les toits"),
       ("mât seul et bannière séparée, gardé : la toile bouge, le mât non", "mât et bannière d'un bloc, écarté"), ("a",), 5100, 0.30)
def mat_pavois(A, v):
    H = 4.9
    ch = [(0, 0, 0.16), (0, 0.030, 1.6), (0, 0.020, 3.3), (0, -0.030, H)]
    k = (0.150, 0.168, 0.074, 0.084)
    r = [A.bloc(0.62, 0.62, 0.20, 0.022), A.bloc(0.42, 0.42, 0.14, 0.018).deplace(z=0.20), A.nervure(0, *k, ch, "equarri", 0.5, c=0.008)]
    r.append(A.trois_cercles(A.coupe(ch, *k), 0.42, 0.046, 0.16))
    r.append(A.ecaille(0.120, "Metal:ecaille_c1", bombe=0.50, ep=0.07, segments=18, lobes=6).deplace(0, -0.030, H - 0.01))
    r.append(A.tour([(0.030, 0.0), (0.012, 0.05), (0.018, 0.075), (0.0, 0.155)], "Metal:tole_c1", 10, v=(0.1, 0.8)).deplace(0, -0.030, H + 0.050))
    r.append(A.ligature(r, (0, 0, 4.147), r=0.0115, n=4, bout=0.30, limite=0.095))
    r.append(A.crochet(0.10, 0.008).ry(0).deplace(0, -0.078, 4.12))
    return Produit(joint(r), [c_boite(0, 0, 0, 0.62, 0.62, 0.34), c_barre((0, 0.02, 0.3), (0, -0.02, H), 0.07)], prises={"banniere": [0, -0.10, 4.08]})
