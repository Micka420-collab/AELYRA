"""Le travail du port : filets, calfatage, levage, transport."""
from __future__ import annotations

import math

import numpy as np

from .. import drape
from ..catalogue import Produit, c_barre, c_boite, c_cylindre, objet
from ..formes import AO, courbe, joint, unit
from ..pieces import galbe, nervure_section, rect, rond


def flotteurs(A, pts, n, r=0.040, zone=None):
    """Flotteurs enfilés sur une ralingue, à intervalles presque égaux."""
    p = courbe(pts, 0.02)
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
    r_ = []
    for k in range(n):
        x = (k + 0.5 + A.u(-0.12, 0.12)) / n * s[-1]
        o = np.array([np.interp(x, s, p[:, i]) for i in range(3)])
        t = unit(np.array([np.interp(x + 0.02, s, p[:, i]) - np.interp(x - 0.02, s, p[:, i]) for i in range(3)]))
        u = unit(np.cross(t, [0.1, 0.2, 1.0]))
        m = A.tour([(0.012, -0.55 * r), (0.72 * r, -0.50 * r), (r, -0.20 * r), (r, 0.20 * r), (0.72 * r, 0.50 * r), (0.012, 0.55 * r)], zone or "Terre:liege1", 9, v=(0.05, 0.95))
        r_.append(m.pose(np.column_stack([u, np.cross(t, u), t, o])))
    return joint(r_)


@objet("sechoir_filet", "Filet à sécher", "travail", "Grand filet tendu entre deux mâts : filtre la vue sans la fermer.",
       ("mâts en côtes qui se penchent l'un vers l'autre", "une déchirure ravaudée au fil bleu", "flotteurs de liège et plombs de cuivre alternés"),
       ("filet en deux guirlandes entre deux mâts, gardée", "tambour à filet, gardée pour le chantier"), ("a",), 5600, 0.25)
def sechoir_filet(A, v):
    L, r = 3.6, []
    for s in (-1, 1):
        r.append(A.nervure(0, 0.115, 0.130, 0.062, 0.070, [(s * L / 2, 0, 0), (s * (L / 2 + 0.05), 0.02, 1.1), (s * (L / 2 - 0.06), 0, 2.55)], "equarri", 0.45, c=0.006))
        r.append(A.bloc(0.34, 0.36, 0.16, 0.016).deplace(s * L / 2, 0, 0))
        r.append(A.ligature(r, (s * (L / 2 - 0.035), 0, 2.325), r=0.0110, n=4, cotes=5, bout=0.24, limite=0.075))
    haut = lambda x: 2.33 - 0.30 * np.abs(np.sin(np.pi * (x / L + 0.5) * 2)) ** 0.9 * (1 - 0.25 * (x > 0))
    nc, nl = 41, 15
    x, t = np.linspace(-L / 2 + 0.05, L / 2 - 0.05, nc), np.linspace(0, 1, nl)
    G = np.zeros((nc, nl, 3))
    for i in range(nc):
        z1 = 0.36 + 0.10 * math.sin(2.3 * x[i] + 1) + 0.05 * math.sin(7 * x[i])
        G[i, :, 0] = x[i] + 0.04 * np.sin(np.pi * t) * math.sin(3 * x[i])
        G[i, :, 1] = -0.03 - 0.10 * t * math.sin(4.2 * x[i] + 0.5) - 0.05 * np.sin(9 * x[i] + 3 * t) * t
        G[i, :, 2] = haut(x[i]) - t * (haut(x[i]) - z1)
    r.append(A.nappe(G, ["Etoffe:filet1"] * 14, x - x[0], vent=np.sin(np.pi * t)[None] * np.ones((nc, 1)) * 0.6))
    r.append(A.corde(list(G[::2, 0] + [0, 0, 0.004]), 0.0105, "Etoffe:corde1", 5, pas=0.12))
    bas = G[::2, -1]
    r.append(A.corde(list(bas), 0.0085, "Etoffe:corde2", 5, pas=0.12))
    r.append(flotteurs(A, bas, 11))
    r.append(A.corde([(-L / 2 + 0.04, 0, 2.33), (0.0, 0.0, 2.345), (L / 2 - 0.04, 0, 2.33)], 0.0125, "Etoffe:corde1", 6, pas=0.3))
    r += [A.tours(-0.02, 0.013, 0.0060, 3, cotes=4, segments=8, bout=0).ry(90).deplace(q, 0, 2.342 - 0.005) for q in (-1.72, -0.02, 1.70)]
    # la reprise : un carré de fil bleu, un peu de travers
    q = G[24:29, 6:10] - [0, 0.006, 0]
    r.append(A.nappe(q, ["Etoffe:filet1"] * 3, np.linspace(0, 0.35, 5), teinte=0.0, vent=np.sin(np.pi * t[6:10])[None] * np.ones((5, 1)) * 0.6))
    return Produit(joint(r), [c_barre((s * L / 2, 0, 0), (s * (L / 2 - 0.03), 0, 2.5), 0.07) for s in (-1, 1)] + [c_boite(s * L / 2, 0, 0, 0.34, 0.36, 0.17) for s in (-1, 1)])


@objet("filet_tas", "Filet en tas", "travail", "Filet fraîchement débarqué, encore mouillé.",
       ("trois épaisseurs de mailles, jamais une bosse pleine", "flotteurs qui ressortent du tas", "une patte de crabe oubliée dedans"),
       ("tas drapé, gardée", "rouleau ficelé, gardée pour la barque"), ("a",), 4200, 0.0)
def filet_tas(A, v):
    r, n = [], 17
    a, t = np.linspace(0, 2 * math.pi, 2 * n + 1), np.linspace(0.02, 1, 9)
    bosse = lambda b, q, k: 1 + 0.30 * np.sin(3 * b + 4 * q + k) * q + 0.16 * np.sin(7 * b - 6 * q + 2 * k) * q
    for k in range(4):                    # un cœur dense, puis trois épaisseurs de mailles qui s'écartent
        R, H = 0.50 + 0.045 * k, 0.215 + 0.022 * k
        G = np.zeros((len(a), len(t), 3))
        for i, b in enumerate(a):
            rr = R * (1 + 0.12 * math.sin(3 * b + 0.4 * k) + 0.07 * math.sin(5 * b + 1.7 * k) + (0.05 * math.sin(11 * b + 3 * k) if k else 0))
            z = H * (1 - t ** 2.2) * bosse(b, t, 0.35 * k)
            G[i] = np.column_stack([rr * t * math.cos(b) * 1.18, rr * t * math.sin(b) * 0.88, np.maximum(z, 0.004 + 0.004 * k)])
        G[-1] = G[0]
        if k == 0:
            r.append(A.nappe(G, ["Etoffe:jute1"] * 4, a * R * 0.8, teinte=0.0, boucle=True).masque(0, 0.16))
        else:
            r.append(A.nappe(G, ["Etoffe:filet1"] * 8, a * R * 0.8, teinte=0.3 + 0.2 * k, boucle=True))
    z0 = lambda x, y: 0.27 * max(0.0, 1 - (math.hypot(x / 0.66, y / 0.50)) ** 2.2) + 0.012
    def brin(q, R, z):                    # les ralingues serpentent sur le tas
        return A.corde([(x, y, z0(x, y) + 0.6 * R) for x, y in q], R, z, 5, pas=0.055)
    r.append(brin([(-0.62, 0.10), (-0.40, 0.26), (-0.10, 0.20), (0.05, 0.02), (-0.12, -0.18), (-0.36, -0.16), (-0.42, 0.02), (-0.20, 0.08)], 0.0085, "Etoffe:corde1"))
    r.append(brin([(0.58, -0.22), (0.42, -0.10), (0.30, 0.10), (0.38, 0.28), (0.16, 0.36), (-0.02, 0.30)], 0.0075, "Etoffe:corde2"))
    q = [(0.50, -0.20), (0.30, -0.33), (0.05, -0.27), (-0.18, -0.10), (-0.30, 0.12), (-0.08, 0.26), (0.22, 0.18), (0.40, 0.02), (0.64, 0.10), (0.88, 0.02)]
    r.append(brin(q, 0.0105, "Etoffe:corde2"))
    r.append(flotteurs(A, [(x, y, z0(x, y) + 0.012) for x, y in q[:9]], 9, 0.040))
    # la patte de crabe
    r.append(A.tube(courbe([(-0.42, -0.25, 0.028), (-0.50, -0.31, 0.040), (-0.55, -0.27, 0.022), (-0.585, -0.235, 0.010)], 0.02), np.linspace(0.013, 0.003, len(courbe([(-0.42, -0.25, 0.028), (-0.50, -0.31, 0.040), (-0.55, -0.27, 0.022), (-0.585, -0.235, 0.010)], 0.02))), "Terre:terre_cuite", 6, bouts=True))
    return Produit(joint(r), [c_cylindre(0, 0, 0, 0.60, 0.22, 0.30)])


@objet("filet_mural", "Filet au mur", "travail", "Habille un mur ou un garde-corps.",
       ("pendu à trois clous seulement", "flotteurs vernissés au milieu des lièges", "une étoile de mer séchée, cadeau d'enfant"),
       ("guirlande à trois points, gardée", "filet carré tendu, écartée : trop décoratif"), ("a",), 3200, 0.0)
def filet_mural(A, v):
    L, r = 2.4, []
    haut = lambda x: -0.26 * np.abs(np.sin(np.pi * (x / L + 0.5) * 2)) ** 0.85
    nc, nl = 29, 11
    x, t = np.linspace(-L / 2, L / 2, nc), np.linspace(0, 1, nl)
    G = np.zeros((nc, nl, 3))
    for i in range(nc):
        b = haut(x[i]) - 0.62 - 0.10 * math.sin(3.1 * x[i] + 0.6)
        G[i] = np.column_stack([x[i] * (1 - 0.04 * t), -0.022 - 0.018 * np.sin(11 * x[i] + 4 * t) - 0.02 * t, haut(x[i]) + t * (b - haut(x[i]))])
    r.append(A.nappe(G, ["Etoffe:filet1"] * 5, x - x[0]))
    r.append(A.corde(list(G[::2, 0]), 0.0095, "Etoffe:corde1", 5, pas=0.09))
    r.append(A.corde(list(G[::2, -1]), 0.0070, "Etoffe:corde2", 5, pas=0.1))
    r.append(flotteurs(A, G[::2, -1], 9))
    r += [A.crochet(0.07, 0.006).deplace(q, 0.004, 0.022) for q in (-L / 2 + 0.01, 0.0, L / 2 - 0.01)]
    for (a, b, R), z in (((7, 7, 0.062), "Terre:vernis_vert"), ((20, 8, 0.052), "Terre:vernis_bleu"), ((16, 9, 0.046), "Terre:terre_cuite")):
        o = G[a, b] - [0, R * 0.75, 0]
        r.append(A.tour(galbe([(0.0, -R), (0.55 * R, -0.83 * R), (R, 0.0), (0.55 * R, 0.83 * R), (0.0, R)], 0.6 * R), z, 14, v=(0.98, 0.02)).rx(A.u(-40, 40)).ry(A.u(-40, 40)).deplace(*o))
    a = np.linspace(0, 2 * math.pi, 10, endpoint=False)
    c = np.column_stack([np.where(np.arange(10) % 2 == 0, 0.082, 0.030) * np.sin(a), np.where(np.arange(10) % 2 == 0, 0.082, 0.030) * np.cos(a)])
    r.append(A.plaque(c, 0.016, "Terre:terre_cuite", 0.005, dos=False).rx(90).deplace(*(G[11, 5] - [0, 0.018, 0])))
    return Produit(joint(r), [], pendu=True)


@objet("grappe_flotteurs", "Grappe de flotteurs", "travail", "Pendue aux poteaux et aux proues.",
       ("lièges et boules vernissées, tous différents", "corde nouée à la façon des mareyeurs", "un flotteur porte le même trait de cuivre que les poids de la balance"),
       ("grappe pendue, gardée", "guirlande droite, déjà sur le filet"), ("a",), 2400, 0.0)
def grappe(A, v):
    r = [A.corde([(0.0, 0.0, 0.0), (0.004, -0.01, -0.12), (-0.005, -0.02, -0.30), (0.004, -0.015, -0.52)], 0.0115, "Etoffe:corde1", 6), A.tours(-0.09, 0.012, 0.0085, 4, cotes=5, segments=9, bout=0)]
    for k, (z, a, R, m) in enumerate(((-0.17, 20, 0.066, "Terre:vernis_vert"), (-0.23, 150, 0.060, "Terre:liege1"), (-0.27, 265, 0.072, "Terre:vernis_bleu"), (-0.36, 55, 0.062, "Terre:liege1"), (-0.41, 185, 0.074, "Terre:terre_cuite"), (-0.46, 310, 0.058, "Terre:liege1"), (-0.55, 90, 0.066, "Terre:vernis_vert"))):
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        o = np.array([c * (R + 0.012), s * (R + 0.012) - 0.018, z])
        r.append(A.tour(galbe([(0.0, -R), (0.60 * R, -0.80 * R), (R, 0.0), (0.60 * R, 0.80 * R), (0.0, R)], 0.55 * R), m, 14, v=(0.98, 0.02)).rx(A.u(-35, 35)).ry(A.u(-35, 35)).deplace(*o))
        r.append(A.corde([(0, -0.018, z + 0.045), o * [0.7, 0.7, 1] + [0, 0, R * 0.98], o + [0, 0, R * 1.02]], 0.0045, "Etoffe:filin1", 4, bouts=False, pas=0.05))
        if k == 2:
            r.append(A.cerclage(R + 0.0005, 0, 0.012, "Metal:feuillard_c1", 0.002, 16, ouvert=0).deplace(*o))
    return Produit(joint(r), [c_cylindre(0, -0.02, -0.63, 0.15, 0.55)], pendu=True)


@objet("etabli_calfat", "Établi de calfat", "travail", "Réparer les coques : maillet, fers, étoupe et sève chaude.",
       ("plateau taillé dans un vieux gouvernail", "sève tenue au chaud dans une écaille", "chaque outil a son ombre dessinée sur le bois"),
       ("établi et outils, gardée", "simple billot, écartée : on ne lit pas le métier"), ("a",), 7200, 0.15)
def etabli(A, v):
    L, P, H, r = 1.55, 0.62, 0.82, []
    r.append(A.planche(L, 0.34, 0.065, "equarri", ebreche=2.5, pas=0.2).deplace(0, -0.135, H - 0.032))
    r.append(A.planche(L - 0.08, 0.27, 0.055, "equarri", ebreche=2.0, pas=0.2).deplace(0.03, 0.180, H - 0.036))
    for x in (-L / 2 + 0.20, L / 2 - 0.22):
        for s in (-1, 1):
            r.append(A.nervure(0, 0.088, 0.096, 0.070, 0.076, [(x + 0.03 * s, 0.30 * s, 0), (x, 0.24 * s, 0.40), (x, 0.19 * s, H - 0.06)], "equarri", 0.3, c=0.006))
        r.append(A.poutre((x, -0.255, 0.26), (x, 0.255, 0.26), 0.045, 0.080, "equarri", 0.005, pas=1.0))
    r.append(A.poutre((-L / 2 + 0.20, 0, 0.28), (L / 2 - 0.22, 0, 0.28), 0.050, 0.075, "equarri", 0.005, pas=0.6))
    # maillet
    m = [A.prisme(rond(9, 0.050), [(-0.105, 0, 0), (-0.04, 0, 0), (0.04, 0, 0), (0.105, 0, 0)], "equarri", np.column_stack([[1.12, 0.95, 0.95, 1.12]] * 2), 0.006, haut=(0, 0, 1)), A.tube([(0, 0.0, 0), (0, -0.16, 0.004), (0, -0.34, 0.0)], np.array([0.015, 0.0135, 0.016]), "Bois:fut1", 8, bouts=True, tour=0.35)]
    m += [A.cerclage(0.0535, 0, 0.017, "Metal:feuillard_f1", 0.0025, 14, ouvert=0, sorte="f").ry(90).deplace(x) for x in (-0.078, 0.078)]
    r.append(joint(m).rx(-8).rz(24).deplace(-0.42, -0.06, H + 0.053))
    # trois fers à calfater
    for k in range(3):
        f = [A.prisme(rond(7, 0.0105), [(0, 0, 0), (0, -0.07, 0), (0, -0.135, 0)], "Metal:tole_f1", np.column_stack([[1.0, 0.9, 1.1], [1.0, 0.9, 0.8]]), 0.002, haut=(0, 0, 1)), A.plaque([(-0.010, 0), (-0.030 - 0.006 * k, -0.070), (0.030 + 0.006 * k, -0.070), (0.010, 0)], 0.006, "Metal:tole_f1", 0.002).deplace(0, -0.130, 0)]
        r.append(joint(f).rz(-14 + 9 * k).deplace(-0.07 + 0.095 * k, -0.02, H + 0.012))
    # étoupe : une boule de fils et un cordon tiré
    r.append(A.glene_tas(0.062, 7, 0.010, "Etoffe:corde2", 5, 10).deplace(0.40, 0.16, H - 0.004))
    # écaille de sève chaude sur son trépied
    r.append(A.ecaille(0.105, "Terre:ecaille1", bombe=-0.30, ep=0.12, segments=18, lobes=6).deplace(0.52, -0.12, H + 0.088))
    r.append(A.disque(0.075, "Terre:seve1", 14, bombe=0.006).deplace(0.52, -0.12, H + 0.070))
    r += [A.tube(courbe([(0.062, 0, 0.056), (0.082, 0, 0.030), (0.078, 0, 0.0)], 0.03), 0.0055, "Metal:jonc_f1", 5, bouts=True, haut=(0, 1, 0)).rz(120 * k).deplace(0.52, -0.12, H + 0.002) for k in range(3)]
    r.append(A.tube(courbe([(0.52, -0.10, H + 0.075), (0.62, -0.03, H + 0.150), (0.70, 0.03, H + 0.205)], 0.05), 0.0085, "Bois:fut1", 6, bouts=True, tour=0.3))
    # copeaux et ficelles
    for _ in range(9):
        a = np.linspace(0, A.u(4, 9), 10)
        R = np.linspace(0.006, 0.016, 10)
        q = np.column_stack([R * np.cos(a), np.linspace(0, 0.022, 10), R * np.sin(a) + 0.012])
        r.append(A.ruban(q, np.column_stack([np.cos(a), 0 * a, np.sin(a)]), 0.016, 0.0010, "Bois:chant1", bouts=False).rz(A.u(0, 360)).deplace(A.u(-0.6, 0.6), A.u(-0.25, 0.25), H + 0.002 if A.u() < 0.5 else 0.0))
    r.append(A.crochet(0.08, 0.006).rx(0).deplace(-0.30, -0.315, H - 0.03))
    r.append(A.echeveau(0.34, 0.15, 4, 0.0095, "Etoffe:corde2", 5, 2).deplace(-0.30, -0.335, H - 0.085))
    return Produit(joint(r), [c_boite(0, 0, H - 0.08, L, P, 0.085), c_boite(-L / 2 + 0.20, 0, 0, 0.14, 0.62, H - 0.08), c_boite(L / 2 - 0.22, 0, 0, 0.14, 0.62, H - 0.08)], [dict(position=[0.52, -0.12, H + 0.14], force=0.14, rayon_m=1.8, couleur=[1.0, 0.56, 0.20], sorte="seve")])


@objet("pot_goudron", "Pot de goudron", "travail", "Goudron de calfatage, chaud ou froid ; glisse sous les pieds.",
       ("coulures noires qui ont durci en strates", "brosse plantée dedans, prise pour toujours", "anse de corde brûlée d'un côté"),
       ("chaudron ventru, gardée", "seau de bois, gardée pour l'eau"), ("a",), 1700, 0.0)
def pot(A, v):
    r = [A.tour([(0.0, 0.040)] + galbe([(0.080, 0.042), (0.145, 0.080), (0.165, 0.150), (0.150, 0.225), (0.132, 0.250)], 0.03) + [(0.146, 0.262), (0.144, 0.276), (0.126, 0.272), (0.128, 0.235)], "Metal:tole_f1", 22, "miroir")]
    r.append(A.disque(0.130, "Etoffe:cuir1", 16, teinte=0.0).masque(0, 0.18).deplace(z=0.234))
    for k in range(3):
        r.append(A.tour([(0.0, 0.0), (0.014, 0.001), (0.016, 0.014), (0.024, 0.060)], "Metal:tole_f1", 7, v=(0.1, 0.5)).deplace(0.100, 0, 0).rz(120 * k + 40))
    for a, l, w in ((-100, 0.105, 0.020), (-72, 0.060, 0.014), (-128, 0.045, 0.016), (60, 0.085, 0.018)):      # coulures
        b = math.radians(a)
        z = np.linspace(0.272, 0.272 - l, 6)
        R = np.interp(z, [0.150, 0.225, 0.250, 0.262, 0.276], [0.1665, 0.1525, 0.136, 0.149, 0.146]) + 0.003
        r.append(A.tube(np.column_stack([R * math.cos(b), R * math.sin(b), z]), w * np.array([0.5, 0.62, 0.55, 0.6, 0.8, 0.55]), "Etoffe:cuir1", 7, bouts=True, teinte=0.0).masque(0, 0.12))
    r.append(A.corde([(-0.148, 0, 0.245), (-0.150, 0, 0.330), (0, 0.02, 0.405), (0.150, 0, 0.330), (0.148, 0, 0.245)], 0.0085, "Etoffe:corde3", 6, pas=0.05))
    r += [A.anneau(0.017, 0.0045, "Metal:jonc_f1", 10, 5).rz(90).deplace(x, 0, 0.240) for x in (-0.151, 0.151)]
    r.append(A.tube([(0.03, 0.02, 0.20), (0.075, 0.055, 0.36), (0.118, 0.090, 0.52)], np.array([0.0125, 0.0115, 0.0135]), "Bois:fut1", 7, bouts=True, tour=0.3))
    return Produit(joint(r), [c_cylindre(0, 0, 0, 0.165, 0.28)])


@objet("rames", "Rames et gaffe", "travail", "Appuyées au mur ou couchées dans une barque.",
       ("pelle taillée en nageoire", "poignée polie par une seule main, plus creusée à droite", "la gaffe finit en bec de cuivre"),
       ("rames appuyées et gaffe, gardée", "pagaies simples, écartée"), ("appuyees", "seule"), 2600, 0.12, recit="chapitre 1 : une rame porte le nom « Odrel »")
def rames(A, v):
    def une():
        L = 2.35
        p = courbe([(0, 0, 0.62), (0, 0.004, 1.4), (0, 0, L)], 0.35)
        n = len(p)
        r = [A.tube(p, np.interp(np.linspace(0, 1, n), [0, 0.1, 0.80, 0.86, 1.0], [0.024, 0.023, 0.025, 0.018, 0.0175]), "Bois:fut1", 8, bouts=True, tour=0.4)]
        c = np.array([(0.012, 0.0), (0.052, 0.04), (0.074, 0.22), (0.066, 0.44), (0.026, 0.66), (-0.022, 0.67), (-0.058, 0.46), (-0.066, 0.24), (-0.050, 0.05), (-0.012, 0.0)])
        r.append(A.plaque(c, 0.020, "Bois:peint1", 0.006).rx(90).deforme(lambda q: q + np.column_stack([0 * q[:, 0], 0.05 * (q[:, 2] / 0.66 - 1) ** 2 * 0.6 - 0.03 * 0, 0 * q[:, 0]])).deplace(0, -0.028, 0.0))
        r.append(A.tours(1.62, 0.0245, 0.0060, 9, zone="Etoffe:cuir1", cotes=5, segments=9, bout=0))
        return joint(r)
    if v == "seule":
        m = une().rx(90)
        return Produit(m.deplace(0, 1.17, 0.030), [c_boite(0, 0, 0, 0.16, 2.36, 0.05)], prises={"gravure": [0, 0.20, 0.056]})
    r = [une().rx(-9.5).rz(4).deplace(-0.16, -0.40, 0), une().rx(-8).ry(5).rz(-9).deplace(0.10, -0.36, 0)]
    g = courbe([(0, 0, 0.0), (0, 0.006, 1.3), (0, 0, 2.62)], 0.4)
    m = [A.tube(g, 0.0175, "Bois:fut1", 7, bouts=True, tour=0.3), A.tour([(0.021, 2.52), (0.022, 2.62), (0.013, 2.70), (0.004, 2.79), (0.0, 2.80)], "Metal:tole_c1", 8, v=(0.1, 0.8))]
    m.append(A.tube(courbe([(0, 0, 2.63), (0.055, 0, 2.70), (0.082, 0, 2.665), (0.078, 0, 2.61)], 0.03), np.linspace(0.0105, 0.004, len(courbe([(0, 0, 2.63), (0.055, 0, 2.70), (0.082, 0, 2.665), (0.078, 0, 2.61)], 0.03))), "Metal:jonc_c1", 6, bouts=True, haut=(0, 1, 0)))
    r.append(joint(m).rx(-7).ry(-4).deplace(0.27, -0.33, 0))
    return Produit(joint(r), [c_barre((0, -0.38, 0), (0, 0.0, 2.4), 0.16)], prises={"mur": [0, 0.02, 2.3]})


@objet("cabestan", "Cabestan", "travail", "Haler les barques et lever les herses ; se manœuvre à plusieurs.",
       ("tambour en vertèbre, six côtes en relief", "six barres, dont une plus neuve que les autres", "cliquet de cuivre qui ne revient jamais en arrière"),
       ("tambour vertical à six barres, gardée", "treuil horizontal, gardée pour la potence"), ("a",), 7600, 0.30)
def cabestan(A, v):
    r = [A.tour([(0.62, 0.0), (0.64, 0.02), (0.64, 0.10), (0.61, 0.13), (0.0, 0.135)], "Terre:bloc2", 26, v=(0.0, 1.0))]
    r.append(A.tour([(0.44, 0.13), (0.455, 0.145), (0.455, 0.175), (0.43, 0.19), (0.0, 0.195)], "Metal:fonte_c1", 26, "miroir"))
    n = 24                                                  # crémaillère du cliquet
    for k in range(n):
        a = math.radians(360 * k / n)
        r.append(A.bloc(0.030, 0.050, 0.030, 0.005, matiere="Metal:fonte_c1", pas=1, bossue=0).ry(-22).deplace(0.452, 0, 0.175).rz(math.degrees(a)))
    corps = galbe([(0.300, 0.19), (0.235, 0.30), (0.205, 0.48), (0.225, 0.66), (0.285, 0.78)], 0.06)
    r.append(A.tour(corps, "Bois:fut1", 26, v=(0.0, 0.8)))
    rr = lambda z: float(np.interp(z, [c[1] for c in corps], [c[0] for c in corps]))
    for k in range(6):                                      # six côtes : la corde y mord
        a = math.radians(60 * k)
        q = np.array([((rr(z) + 0.012) * math.cos(a), (rr(z) + 0.012) * math.sin(a), z) for z in np.linspace(0.205, 0.770, 7)])
        r.append(A.prisme(np.array([(-0.034, 0.022), (-0.020, -0.024), (0.020, -0.024), (0.034, 0.022)]), q, "equarri", None, 0.006, haut=(-math.cos(a), -math.sin(a), 0)))
    r.append(A.tour([(0.300, 0.775), (0.345, 0.79), (0.360, 0.82), (0.360, 0.955), (0.340, 0.985), (0.25, 1.005), (0.0, 1.01)], "Bois:equarri1", 28, "miroir"))
    r += [A.cerclage(0.361, z, 0.036, "Metal:feuillard_c1", 0.005, 28, angle=A.u(0, 360), rivets=2) for z in (0.822, 0.950)]
    r.append(A.ecaille(0.205, "Metal:ecaille_c1", bombe=0.24, ep=0.06, segments=20, lobes=6).deplace(z=1.006))
    for k in range(6):
        a = math.radians(60 * k + 30)
        d = np.array([math.cos(a), math.sin(a), 0])
        L = 1.32 if k != 2 else 1.24
        p = courbe([d * 0.30 + [0, 0, 0.886], d * 0.80 + [0, 0, 0.892], d * L + [0, 0, 0.884]], 0.35)
        r.append(A.tube(p, np.linspace(0.036, 0.027, len(p)), "Bois:fut1", 8, bouts=True, tour=0.5, teinte=1.0 if k == 2 else A.u(0, 0.5)))
        r.append(A.plaque(rond(8, 0.056), 0.010, "Metal:tole_c1", 0.002, dos=False).pose(np.column_stack([[-d[1], d[0], 0], [0, 0, 1.0], d, d * 0.362 + [0, 0, 0.886]])))
    a = np.linspace(0, 2 * math.pi * 4.2, 100)
    z = 0.345 + 0.040 * a / (2 * math.pi)
    R = np.array([rr(q) for q in z]) + 0.034 + 0.010 * np.cos(6 * a) * 0.5
    p = np.column_stack([R * np.cos(a - 1.3), R * np.sin(a - 1.3), z])
    e, t = p[0], unit(p[0] - p[1])
    fin = courbe([e, e + 0.35 * t - [0, 0, 0.02], e + 0.80 * t - [0, 0, 0.09]], 0.06)
    r.append(A.tube(np.concatenate([fin[::-1][:-1], p]), 0.0185, "Etoffe:corde1", 7, bouts=True, haut=(0, 0, 1)))
    # cliquet
    r.append(A.prisme(rect(0.045, 0.030), courbe([(0.56, 0.10, 0.165), (0.50, 0.04, 0.175), (0.465, -0.01, 0.180)], 0.05), "Metal:tole_c1", None, 0.004, haut=(0, 0, 1)))
    r.append(A.tour([(0.0, 0.215), (0.022, 0.212), (0.026, 0.19), (0.026, 0.13)][::-1], "Metal:jonc_f1", 9, v=(0.1, 0.8)).deplace(0.56, 0.10, 0))
    return Produit(joint(r), [c_cylindre(0, 0, 0, 0.64, 0.19), c_cylindre(0, 0, 0.19, 0.30, 0.60), c_cylindre(0, 0, 0.78, 0.36, 0.26)] + [c_barre([0.36 * math.cos(math.radians(60 * k + 30)), 0.36 * math.sin(math.radians(60 * k + 30)), 0.886], [1.3 * math.cos(math.radians(60 * k + 30)), 1.3 * math.sin(math.radians(60 * k + 30)), 0.886], 0.036) for k in range(6)], prises={f"barre_{k + 1}": [round(1.15 * math.cos(math.radians(60 * k + 30)), 3), round(1.15 * math.sin(math.radians(60 * k + 30)), 3), 0.886] for k in range(6)})


def enroulement(A, X, R0, r, tours, deuxieme, pas_=30):
    """Corde enroulée tour par tour de -X à +X, puis un second lit qui revient ; elle finit devant, et pend. Rend le chemin."""
    p = 2.045 * r
    a1 = 2 * math.pi * tours
    a2 = a1 + 2 * math.pi * 0.55
    a3 = math.pi * (2 * round((a2 + 2 * math.pi * deuxieme) / (2 * math.pi)) + 1)
    a = np.linspace(math.pi * 0.5, a3, int(pas_ * (a3 - 0.5 * math.pi) / (2 * math.pi)))
    ph = A.r.uniform(0, 6.28, 5)
    x1 = -X + p * a / (2 * math.pi)
    xm = -X + p * tours
    x = np.where(a < a1, x1, xm - p * np.clip(a - a2, 0, None) / (2 * math.pi) * 1.04)
    R = R0 + r + 1.78 * r * np.clip((a - a1) / (a2 - a1), 0, 1)
    k = (a > a2).astype(float)
    x = x + 0.0020 * np.sin(0.371 * a + ph[0]) + k * (0.0060 * np.sin(0.173 * a + ph[1]) - 0.30 * r * np.maximum(np.sin(0.0921 * a + ph[2]), 0))
    R = R + 0.0016 * np.sin(0.713 * a + ph[3]) + 0.0011 * np.sin(2.31 * a + ph[4]) + k * 0.0020 * np.sin(1.27 * a)
    return np.column_stack([x, R * np.cos(a), R * np.sin(a)])


@objet("treuil", "Treuil à cordage", "travail", "Haler les navires contre le quai ; grande silhouette au bord de l'eau.",
       ("joues en planches rayonnantes, jantes de chêne et cercle de fer cloué", "chanvre enroulé tour par tour, un second lit commencé, le bout qui pend", "treize dents au rochet : le treuil ne revient jamais en arrière"),
       ("axe couché entre deux chevalets, gardée : on lit la corde de loin", "tambour debout, écarté : c'est déjà le cabestan"), ("a",), 30000, 0.35)
def treuil(A, v):
    zc, Rj, xj = 0.800, 0.620, 0.560
    fer, chanvre = "Metal:tole_f1", "Etoffe:corde1"
    axe = lambda m: m.ry(90).deplace(z=zc)                                                              # un tour fait autour de Z se couche le long de X
    r = []
    def joue(s):
        q = []
        n = 12
        for k in range(n):                                                                              # planches rayonnantes
            a = math.pi / n - 0.004 / 0.3
            c = [(0.120, -0.120 * math.tan(a)), (0.492 * math.cos(a), -0.492 * math.sin(a)), (0.492, 0.0), (0.492 * math.cos(a), 0.492 * math.sin(a)), (0.120, 0.120 * math.tan(a))]
            q.append(A.plaque(c, 0.046, A.choix("Bois:moyen1", "Bois:moyen2", "Bois:moyen3"), 0.004, teinte=A.u(0.1, 0.8)).deplace(z=A.u(-0.002, 0.002)).rz(360 * k / n))
        n = 8
        for k in range(n):                                                                              # jantes : huit morceaux de chêne courbe
            a = np.linspace(-math.pi / n + 0.004, math.pi / n - 0.004, 7)
            c = np.concatenate([np.column_stack([Rj * np.sin(a), Rj * np.cos(a)])[::-1], np.column_stack([0.468 * np.sin(a), 0.468 * np.cos(a)])])
            q.append(A.plaque(c, 0.088, A.choix("Bois:large1", "Bois:large2"), 0.007, teinte=A.u(0.1, 0.9)).deplace(z=A.u(-0.0015, 0.0015)).rz(360 * k / n + 11))
            e = 360 * (k + 0.5) / n + 11                                                                 # un fer plat sur chaque joint, replié sur la jante
            for f in (1, -1):
                q.append(A.plaque([(-0.052, 0.500), (0.052, 0.500), (0.058, 0.612), (-0.058, 0.612)][::-1], 0.005, fer, 0.0015).deplace(z=0.0465).rx(0 if f > 0 else 180).rz(-e if f > 0 else -e))
                for cx, cy in ((-0.034, 0.522), (0.034, 0.522), (-0.036, 0.590), (0.036, 0.590)):
                    b = math.radians(e)
                    q.append(A.clou((cx * math.cos(b) + cy * math.sin(b), cy * math.cos(b) - cx * math.sin(b), f * 0.0492), (0, 0, f), 0.0105, "f", segments=8))
        q.append(A.tour([(0.118, -0.012), (0.474, -0.012), (0.474, 0.012), (0.118, 0.012)], "Bois:large2", 24, v=(0.1, 0.9)).masque(AO, 0.35))   # l'âme : aucun jour entre les planches
        q.append(A.tour([(Rj - 0.001, -0.030), (Rj + 0.0065, -0.029), (Rj + 0.0065, 0.029), (Rj - 0.001, 0.030)], "Metal:feuillard_f1", 52, v=(0.0, 1.0), repete=3))
        for k in range(16):
            b = math.radians(360 * k / 16 + 4)
            q.append(A.clou(((Rj + 0.0062) * math.cos(b), (Rj + 0.0062) * math.sin(b), A.u(-0.004, 0.004)), (math.cos(b), math.sin(b), 0), 0.0115, "f", segments=8))
        q.append(A.tour([(0.098, 0.060), (0.170, 0.056), (0.186, 0.040), (0.186, 0.022)][::-1], fer, 30, v=(0.05, 0.9)))         # flasque boulonnée
        for k in range(6):
            b = math.radians(60 * k + 15)
            q.append(A.clou((0.150 * math.cos(b), 0.150 * math.sin(b), 0.055), (0, 0, 1), 0.0150, "f", segments=6))
        return axe(joint(q).rx(0 if s > 0 else 180)).deplace(s * (xj + 0.046))
    r += [joue(-1), joue(1)]
    # axe : un fût de chêne, et son gros bout ferré
    r.append(axe(A.tour([(0.0, -0.985), (0.088, -0.985), (0.095, -0.975), (0.095, 0.84)], "Bois:fut1", 22, v=(0.0, 1.0), repete=1)))
    r.append(axe(A.tour([(0.095, 0.800), (0.122, 0.806), (0.126, 0.820), (0.124, 1.060), (0.118, 1.085), (0.100, 1.096), (0.0, 1.090)], fer, 26, v=(0.02, 0.98))))
    r += [axe(A.cerclage(0.1255, z, 0.030, "Metal:feuillard_f1", 0.005, 26, angle=A.u(0, 360), rivets=2)) for z in (0.850, 1.030)]
    r += [axe(A.cerclage(0.0955, z, 0.034, "Metal:feuillard_f1", 0.004, 22, angle=A.u(0, 360), rivets=1)) for z in (-0.800, -0.960)]
    for k, (x, g) in enumerate(((-0.855, 24), (-0.915, 114))):                                          # barres de manœuvre, l'une plus neuve
        d = np.array([0, math.cos(math.radians(g)), math.sin(math.radians(g))])
        r.append(A.tube(courbe([d * -0.56 + [x, 0, zc], [x, 0, zc + 0.002], d * 0.56 + [x, 0, zc]], 0.28), np.array([0.0235, 0.027, 0.030, 0.027, 0.0235]), "Bois:fut1", 12, bouts=True, tour=0.5, teinte=0.95 if k else 0.3))
    # rochet à treize dents et son cliquet
    c = []
    for k in range(13):                                                                                 # dent de scie : un front droit, un dos qui redescend
        for e, d in ((0.000, 0.168), (0.012, 0.204), (0.060, 0.205), (0.250, 0.187), (0.440, 0.170)):
            c.append((d * math.cos(2 * math.pi * k / 13 + e), d * math.sin(2 * math.pi * k / 13 + e)))
    r.append(axe(A.plaque(np.array(c), 0.024, fer, 0.002)).deplace(-0.672))
    # chevalets
    for s in (-1, 1):
        x = s * 0.770 if s > 0 else -0.755
        r.append(A.poutre((x, 0, 0.065), (x, 0, zc - 0.075), 0.135, 0.120, "equarri", 0.009, haut=(0, 1, 0), pas=0.3))
        r.append(A.poutre((x, -0.70, 0.045), (x, 0.70, 0.045), 0.140, 0.090, "equarri", 0.009, haut=(0, 0, 1), pas=0.35))
        for t in (-1, 1):
            r.append(A.poutre((x + s * 0.012, t * 0.085, zc + 0.015), (x + s * 0.030, t * 0.630, 0.080), 0.105, 0.100, "equarri", 0.008, haut=(1, 0, 0), pas=0.35))
            r.append(A.cheville((x + s * 0.072, t * 0.345, 0.43), (s, 0, 0), 0.013, 0.008))
            b = np.array([x + s * 0.030, t * 0.630, 0.095])                                             # sabot de fer au pied de chaque jambe
            r += [A.clou(b + [s * 0.054, -t * 0.03 * j, 0.05 * j], (s, 0, 0), 0.0095, "f", segments=6) for j in (0, 1)]
        # palier : un demi-collier de fer par-dessus l'axe, boulonné sur les jambes
        b = np.linspace(-0.25, math.pi + 0.25, 13)
        p = np.column_stack([np.full(13, x), 0.1030 * np.cos(b), zc + 0.1030 * np.sin(b)])
        p = np.vstack([[x, 0.158, zc - 0.030], p, [x, -0.158, zc - 0.030]])
        e = np.vstack([[0, 0.25, 1.0], np.column_stack([0 * b, np.cos(b), np.sin(b)]), [0, -0.25, 1.0]])
        r.append(A.ruban(p, e, 0.064, 0.007, "Metal:feuillard_f1"))
        r += [A.clou((x, t * 0.140, zc - 0.027), (0, 0, 1), 0.0130, "f", segments=6) for t in (-1, 1)]
    r.append(A.poutre((-0.70, 0.0, 0.046), (0.72, 0.0, 0.046), 0.110, 0.084, "equarri", 0.008, haut=(0, 0, 1), pas=0.4))
    # cliquet, sur la jambe avant
    r.append(A.prisme(rect(0.026, 0.040), courbe([(-0.672, -0.345, zc - 0.130), (-0.672, -0.270, zc - 0.060), (-0.672, -0.196, zc - 0.012)], 0.06), fer, None, 0.004, haut=(1, 0, 0)))
    r.append(A.tube([(-0.735, -0.345, zc - 0.130), (-0.640, -0.345, zc - 0.130)], 0.016, "Metal:jonc_f1", 9, bouts=True, haut=(0, 0, 1)))
    # la corde
    rc = 0.0240
    X = xj - rc * 1.02
    tours = (2 * X) / (2.045 * rc)
    q = enroulement(A, X, 0.318, rc, tours, 10)
    r.append(axe(A.tour([(0.300, -xj - 0.004), (0.3185, -xj), (0.3185, xj), (0.300, xj + 0.004)], "Bois:fut1", 30, v=(0.0, 1.0))))
    f = q[-1]
    fin = courbe([f, f + [0.004, -0.006, -0.10], f + [0.016, 0.004, -0.27], f + [0.014, -0.010, -0.445]], 0.040)
    p = np.concatenate([q, fin[1:]]) + [0, 0, zc]
    r.append(A.tube(p, rc, chanvre, 12, bouts=True, haut=(1, 0, 0), tour=1.0))
    r.append(A.surliure(p[-1] + [0, 0, 0.050], (0, 0, 1), rc * 1.02, 0.034))
    sol = [(-0.30, -0.700, rc), (-0.22, -0.800, rc), (-0.02, -0.860, rc), (0.17, -0.800, rc), (0.245, -0.690, rc), (0.19, -0.610, rc * 1.1), (0.10, -0.640, rc * 1.1)]
    r.append(A.corde(sol, rc * 0.97, chanvre, 12, pas=0.05))                                     # un bout oublié par terre
    corps = [np.array([(s * (xj + 0.046) + i * 0.046, (Rj + 0.006) * math.cos(b), zc + (Rj + 0.006) * math.sin(b)) for i in (-1, 1) for b in np.linspace(0, 2 * math.pi, 12, endpoint=False)]) for s in (-1, 1)]
    corps.append(np.array([(i * xj, 0.405 * math.cos(b), zc + 0.405 * math.sin(b)) for i in (-1, 1) for b in np.linspace(0, 2 * math.pi, 10, endpoint=False)]))
    corps += [c_barre((-0.985, 0, zc), (-0.60, 0, zc), 0.095), c_barre((0.60, 0, zc), (1.095, 0, zc), 0.120)]
    for s in (-1, 1):
        corps.append(np.array([(s * 0.762 + i * 0.062 + (s * 0.024 if z < 0.5 else 0), y * t, z) for i in (-1, 1) for t in (-1, 1) for y, z in ((0.70, 0.0), (0.68, 0.10), (0.10, zc + 0.08))]))
    return Produit(joint(r), corps, prises={"manoeuvre": [-0.885, -0.85, 0.0], "corde": [round(float(p[-1][0]), 3), round(float(p[-1][1]), 3), round(float(p[-1][2]), 3)]})


@objet("potence", "Potence de levage", "travail", "Décharger les navires ; silhouette haute au bord de l'eau.",
       ("fût et flèche taillés dans deux côtes", "palan à deux poulies en écaille", "filet de charge et sa caisse, qui tournent un peu dans le vent"),
       ("flèche courbe sur fût pivotant, gardée", "grue à roue, gardée pour l'arsenal"), ("a",), 12500, 0.25)
def potence(A, v):
    from .stockage import caisse_nue
    r = [A.bloc(1.02, 1.02, 0.24, 0.026), A.tour([(0.40, 0.24), (0.42, 0.26), (0.42, 0.31), (0.38, 0.335), (0.0, 0.34)], "Metal:fonte_c1", 24, "miroir")]
    ch = [(0, 0, 0.30), (0.0, 0.050, 1.3), (0, 0.030, 2.5), (0, -0.02, 3.35)]
    k = (0.290, 0.320, 0.190, 0.210)
    sec = A.coupe(ch, *k)
    r.append(A.nervure(0, *k, ch, "equarri", 0.42, c=0.012))
    r.append(A.trois_cercles(sec, 0.55, 0.060, 0.18, zone="Metal:feuillard_c2", ep=0.007))
    r.append(A.ecaille(0.215, "Metal:ecaille_c1", bombe=0.42, ep=0.07, segments=20, lobes=6).deplace(0, -0.02, 3.35))
    fl = [(0, 0.16, 2.35), (0, -0.55, 2.86), (0, -1.45, 3.34), (0, -2.35, 3.52)]
    r.append(A.nervure(0, 0.170, 0.200, 0.095, 0.110, fl, "equarri", 0.32, c=0.009))
    r.append(A.nervure(0, 0.115, 0.130, 0.090, 0.100, [(0, -0.05, 1.42), (0, -0.66, 2.16), (0, -1.16, 3.17)], "equarri", 0.35, c=0.007))
    r.append(A.ceinture(sec(2.42) * 1.06, 2.42, 0.10, "Metal:tole_c1", 0.008, rivets=(1, 2, 3)))
    r.append(A.ligature(r, (0, 0.045, 1.47), r=0.017, n=4, bout=0.35, limite=0.21))
    # hauban
    r.append(A.corde([(0, -0.02, 3.42), (0, -1.10, 3.52), (0, -2.24, 3.58)], 0.0145, "Etoffe:corde1", 6, pas=0.3))
    r.append(A.tours(-0.03, 0.062, 0.0145, 3, 0.070, "Etoffe:corde1", 6, 12, bout=0).rx(78).deplace(0, -2.20, 3.50))
    def poulie(R=0.105):
        m = [A.ecaille(R, "Metal:ecaille_c2", bombe=0.12, ep=0.10, segments=16, lobes=5, dessous=False).deplace(z=0.024), A.ecaille(R, "Metal:ecaille_c2", bombe=0.12, ep=0.10, segments=16, lobes=5, dessous=False).rx(180).deplace(z=-0.024)]
        m.append(A.tour([(0.86 * R, -0.022), (0.72 * R, -0.004), (0.72 * R, 0.004), (0.86 * R, 0.022)], "Bois:chant1", 18, v=(0.1, 0.9)))
        m.append(A.tube([(0, 0, -0.042), (0, 0, 0.042)], 0.014, "Metal:jonc_f1", 7, bouts=True))
        return joint(m).ry(90)
    b = np.array([0, -2.30, 3.22])
    r += [A.anneau(0.040, 0.010, "Metal:jonc_f1", 12, 6).rz(90).deplace(*(b + [0, 0, 0.150])), A.ruban([b + [0, 0, 0.29], b + [0, 0, 0.19]], (0, -1, 0), 0.05, 0.007, "Metal:feuillard_f1"), poulie().deplace(*b)]
    c = np.array([0, -2.30, 2.02])
    r += [poulie(0.092).deplace(*c), A.anneau(0.034, 0.009, "Metal:jonc_f1", 12, 6).rz(90).deplace(*(c - [0, 0, 0.115]))]
    r.append(A.crochet(0.20, 0.0125, "Metal:jonc_f1", 7).deplace(*(c - [0, 0, 0.135])))
    for y in (-0.078, 0.078):
        r.append(A.corde([b + [0, y, 0.0], b + [0, 0.90 * y, -0.6], c + [0, 0.88 * y, 0.0]], 0.0120, "Etoffe:corde1", 6, bouts=False, pas=0.4))
    r.append(A.corde([b + [0, 0.080, 0.0], (0, -1.30, 2.62), (0, -0.30, 1.52), (0, -0.16, 1.47)], 0.0120, "Etoffe:corde1", 6, pas=0.3))
    # charge : caisse dans son élingue
    o = np.array([0, -2.30, 1.06])
    r.append(joint(caisse_nue(A, 0.70, 0.52, 0.44, poignees=False)).rz(17).deplace(*o))
    h = c - [0, 0, 0.335]
    R = lambda q: np.array([q[0] * math.cos(math.radians(17)) - q[1] * math.sin(math.radians(17)), q[0] * math.sin(math.radians(17)) + q[1] * math.cos(math.radians(17)), q[2]]) + o
    for x in (-0.20, 0.20):
        for y in (-1, 1):
            r.append(A.corde([h, R((x, y * 0.275, 0.45)), R((x, y * 0.272, 0.20)), R((x, y * 0.262, -0.008)), R((x, 0, -0.010))], 0.0125, "Etoffe:corde1", 5, bouts=False, pas=0.12))
    r.append(A.corde([R((0.36, -0.2, 0.05)), R((0.42, -0.26, -0.3)), R((0.40, -0.22, -0.62))], 0.0085, "Etoffe:corde2", 5))
    return Produit(joint(r), [c_boite(0, 0, 0, 1.02, 1.02, 0.34), c_barre((0, 0.03, 0.3), (0, 0, 3.4), 0.15), c_barre((0, 0.1, 2.38), (0, -2.35, 3.52), 0.10), c_barre((0, -0.05, 1.42), (0, -1.1, 3.05), 0.065), c_boite(0, -2.30, 1.05, 0.74, 0.56, 0.47, 17)], prises={"charge": [0, -2.30, 1.55]})


@objet("echelle", "Échelle de quai", "travail", "Descendre du quai aux barques ; vraie échelle de jeu.",
       ("montants en côtes, plus larges en bas", "barreaux ligaturés, jamais cloués", "les trois derniers barreaux sont verts"),
       ("montants courbes et ligatures, gardée", "échelle de corde, gardée pour les navires"), ("a",), 4200, 0.75)
def echelle(A, v):
    H, r = 3.0, []
    for s in (-1, 1):
        r.append(A.nervure(0, 0.070, 0.078, 0.052, 0.058, [(s * 0.262, 0, 0), (s * 0.236, 0.020, 1.4), (s * 0.215, 0, H)], "equarri", 0.45, c=0.005))
    for k in range(9):
        z = 0.26 + 0.31 * k
        x = 0.262 - 0.0157 * z
        r.append(A.tube(courbe([(-x - 0.055, -0.004, z), (0, -0.010, z - 0.007), (x + 0.055, -0.004, z)], 0.2), 0.0185, "Bois:fut1", 7, bouts=True, tour=0.35, haut=(0, 0, 1)))
        for s in (-1, 1):
            r.append(A.ligature(r, (s * x, 0.004, z), r=0.0075, n=3, cotes=4, bout=0, limite=0.070))
    return Produit(joint(r), [c_boite(0, 0, 0, 0.62, 0.10, H)])


@objet("garde_corps", "Garde-corps de cordage", "travail", "Border le quai sans cacher la mer ; se met bout à bout.",
       ("poteaux en côtes coiffés d'écaille", "deux cordes qui pendent, jamais tendues", "à chaque poteau, un nœud différent"),
       ("poteaux et cordes, gardée", "balustrade de bois, gardée pour la place haute"), ("droit", "poteau"), 3600, 0.40)
def garde_corps(A, v):
    def poteau(x):
        ch = [(x, 0, -0.05), (x, 0.012, 0.5), (x, 0, 1.02)]
        k = (0.100, 0.112, 0.082, 0.092)
        m = [A.nervure(0, *k, ch, "equarri", 0.4, c=0.007), A.ecaille(0.086, "Metal:ecaille_c2", bombe=0.45, ep=0.08, segments=14, lobes=5).deplace(x, 0, 1.015)]
        m.append(A.ceinture(A.coupe(ch, *k)(0.16), 0.16, 0.036, "Metal:feuillard_c1", 0.004, rivets=(1, 2)))
        for z, z_ in ((0.90, "Etoffe:corde1"), (0.52, "Etoffe:corde2")):
            m.append(A.ligature(m, (x, 0.008, z), r=0.0155, n=2, zone=z_, bout=0.10 if z > 0.6 else 0, limite=0.085))
        return joint(m)
    if v == "poteau":
        return Produit(poteau(0.0), [c_boite(0, 0, 0, 0.13, 0.14, 1.07)])
    L = 2.4
    r = [poteau(-L / 2)]
    for z, f, zone in ((0.905, 0.115, "Etoffe:corde1"), (0.525, 0.090, "Etoffe:corde2")):
        x = np.linspace(-L / 2, L / 2, 13)
        r.append(A.tube(np.column_stack([x, 0.008 + 0 * x, z - 4 * f * (0.25 - (x / L) ** 2)]), 0.0165, zone, 7, haut=(0, 0, 1)))
    return Produit(joint(r), [c_boite(-L / 2, 0, 0, 0.13, 0.14, 1.07), c_boite(0, 0, 0.30, L, 0.06, 0.66)], prises={"suivant": [L, 0, 0]})


@objet("charrette", "Charrette à bras", "travail", "Transporter la pêche ; bloque une ruelle.",
       ("roues à huit rais dont un remplacé, plus clair", "ridelles en côtes", "moyeux en écaille de cuivre"),
       ("deux roues et brancards, gardée", "brouette à une roue, gardée en variante plus tard"), ("a",), 9800, 0.20)
def charrette(A, v):
    L, P, z0, r = 1.45, 0.82, 0.62, []
    r.append(A.panneau(L, P, 0.026, "brut", 0.15, 0.005, 0.01).deplace(z=z0))
    for s in (-1, 1):
        r.append(A.nervure(0, 0.070, 0.078, 0.040, 0.044, [(-L / 2 + 0.02, s * 0.30, z0 - 0.045), (0.2, s * 0.30, z0 - 0.050), (0.95, s * 0.285, z0 - 0.010), (1.62, s * 0.275, z0 + 0.10)], "equarri", 0.35, c=0.005))
    r += [A.poutre((x, -P / 2 + 0.02, z0 - 0.045), (x, P / 2 - 0.02, z0 - 0.045), 0.055, 0.060, "equarri", 0.005, pas=1.0) for x in (-L / 2 + 0.10, L / 2 - 0.10)]
    r.append(A.poutre((-0.08, -P / 2 - 0.15, z0 - 0.115), (-0.08, P / 2 + 0.15, z0 - 0.115), 0.062, 0.075, "equarri", 0.006, pas=0.8))
    for s in (-1, 1):       # ridelles
        for x in (-0.62, -0.20, 0.22, 0.62):
            r.append(A.nervure(0, 0.040, 0.046, 0.028, 0.032, [(x, s * (P / 2 + 0.005), z0 - 0.05), (x, s * (P / 2 + 0.03), z0 + 0.16), (x, s * (P / 2 + 0.085), z0 + 0.36)], "equarri", 0.25, c=0.004))
        for z, d in ((0.17, 0.018), (0.31, 0.055)):
            r.append(A.planche(L - 0.02, 0.085, 0.018, "brut", ebreche=1).rx(90 + 10 * s).deplace(0, s * (P / 2 + d - 0.018), z0 + z))
    r.append(A.panneau(P - 0.03, 0.26, 0.020, "indigo", 0.13, 0.005, 0.0).rx(90).rz(90).deplace(-L / 2 + 0.01, 0, z0 + 0.155))
    R = 0.44
    for s in (-1, 1):       # roues
        m, n = [], 8
        for k in range(n):
            a = 2 * math.pi * k / n + 0.2
            d = np.array([math.cos(a), 0, math.sin(a)])
            m.append(A.prisme(nervure_section(0.040, 0.034), [d * 0.05, d * 0.20, d * (R - 0.045)], "equarri", np.column_stack([[1.15, 0.92, 0.80]] * 2), 0.003, haut=(0, 1, 0), bouts=(False, False), teinte=1.0 if k == 3 else A.u(0, 0.55)))
        a = np.linspace(0, 2 * math.pi, 28, endpoint=False)
        jante = np.column_stack([(R - 0.030) * np.cos(a), 0 * a, (R - 0.030) * np.sin(a)])
        q = np.concatenate([jante, jante[:2]])
        m.append(self_roue(A, R))
        m.append(A.tour([(0.0, -0.095), (0.034, -0.092), (0.050, -0.070), (0.062, -0.030), (0.062, 0.030), (0.050, 0.066), (0.0, 0.070)], "Bois:equarri2", 14, "miroir").rx(90))
        m.append(A.ecaille(0.050, "Metal:ecaille_c2", bombe=0.42, ep=0.1, segments=12, lobes=5, dessous=False).rx(90).deplace(0, -0.078, 0))
        m += [A.cerclage(0.0625, 0, 0.014, "Metal:feuillard_c1", 0.003, 14, ouvert=0).rx(90).deplace(0, y, 0) for y in (-0.030, 0.030)]
        m = joint(m)
        r.append((m if s < 0 else m.rz(180)).deplace(-0.08, s * (P / 2 + 0.145), R))
    r.append(A.nervure(0, 0.045, 0.050, 0.036, 0.040, [(0.62, 0.0, 0.0), (0.60, 0, 0.30), (0.60, 0, z0 - 0.02)], "equarri", 0.3, c=0.004))
    r += [A.tours(-0.05, 0.022, 0.0060, 9, zone="Etoffe:cuir1", cotes=4, segments=8, bout=0).ry(82).deplace(1.55, s * 0.276, z0 + 0.088) for s in (-1, 1)]
    r.append(A.corde([(0.70, -0.30, z0 - 0.05), (0.72, -0.10, z0 - 0.19), (0.71, 0.14, z0 - 0.17), (0.70, 0.30, z0 - 0.05)], 0.0085, "Etoffe:corde1", 5, pas=0.08))
    return Produit(joint(r), [c_boite(0, 0, z0 - 0.09, L, P + 0.1, 0.13), c_boite(0, -P / 2 - 0.05, z0, L, 0.10, 0.38), c_boite(0, P / 2 + 0.05, z0, L, 0.10, 0.38)] + [c_boite(-0.08, s * (P / 2 + 0.145), 0, 0.88, 0.09, 0.88) for s in (-1, 1)] + [c_barre((0.7, s * 0.29, z0 - 0.02), (1.62, s * 0.275, z0 + 0.1), 0.03) for s in (-1, 1)], prises={"plateau": [0, 0, z0 + 0.015], "poignee_droite": [1.55, 0.276, z0 + 0.088], "poignee_gauche": [1.55, -0.276, z0 + 0.088]})


def self_roue(A, R):
    """Jante en quatre segments cerclée de fer."""
    m = []
    for k in range(4):
        a = np.linspace(k * math.pi / 2 + 0.006, (k + 1) * math.pi / 2 - 0.006, 9)
        p = np.column_stack([(R - 0.034) * np.cos(a), 0 * a, (R - 0.034) * np.sin(a)])
        m.append(A.prisme(rect(0.052, 0.050), p, "equarri", None, 0.005, haut=(0, 1, 0), bouts=(False, False)))
    a = np.linspace(0, 2 * math.pi, 33)
    m.append(A.ruban(np.column_stack([(R - 0.008) * np.cos(a), 0 * a, (R - 0.008) * np.sin(a)]), np.column_stack([np.cos(a), 0 * a, np.sin(a)]), 0.050, 0.008, "Metal:feuillard_f1", bouts=False))
    return joint(m)
