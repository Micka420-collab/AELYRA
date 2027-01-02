"""S'asseoir, manger, attendre : le mobilier du quai et les traces que les gens y laissent."""
from __future__ import annotations

import math

import numpy as np

from ..catalogue import Produit, c_barre, c_boite, c_cylindre, objet
from ..formes import VENT, courbe, joint, unit
from ..pieces import feu, galbe, marque, nervure_section, rond
from .signes import lisse


@objet("banc_quai", "Banc du quai", "mobilier", "S'asseoir face à la mer ; point d'attente des quêtes.",
       ("deux piètements en côtes qui se croisent", "assise faite d'un bordé de barque, encore courbe", "le dessus est poli à deux places, pas trois"),
       ("assise en bordé de barque, gardée", "banc de pierre, gardée pour la place haute"), ("dossier", "simple"), 44000, 0.22,
       recit="chapitre 1 : sous un banc, « Lisane et moi » ; chapitre 2 : K et B gravés sur le banc du poste")
def banc(A, v):
    L, r = 1.70, []
    fl = lambda x: 0.030 * (2 * x / L) ** 2
    for i, (y, l) in enumerate(((-0.160, 0.135), (-0.012, 0.150), (0.140, 0.140))):
        m = A.planche(L + (0.05 if i == 1 else 0.0), l, 0.036, "brut", ebreche=1.4, pas=0.16)
        r.append(m.deforme(lambda q: q + np.column_stack([0 * q[:, 0], 0 * q[:, 0], fl(q[:, 0]) - 0.10 * (q[:, 1] + y) ** 2 * 0])).deplace(0, y, 0.440))
    for x in (-L / 2 + 0.24, L / 2 - 0.24):
        z = 0.420 + fl(x)
        for s in (-1, 1):
            r.append(A.nervure(0, 0.070, 0.080, 0.050, 0.058, [(x + 0.030 * s, 0.245 * s, 0), (x + 0.030 * s, 0.10 * s, 0.21), (x + 0.030 * s, -0.150 * s, z)], "equarri", 0.2, c=0.006))
        r.append(A.poutre((x, -0.215, z - 0.018), (x, 0.205, z - 0.018), 0.062, 0.040, "equarri", 0.005, pas=1.0))
        r.append(A.ligature(r, (x, 0.015, 0.235), r=0.0105, n=3, zone="Etoffe:corde2", cotes=5, bout=0, limite=0.10))
        r += [A.clou((x + A.u(-0.012, 0.012), y, z + 0.040), (0, 0, 1), 0.0085, "c") for y in (-0.16, -0.012, 0.14)]
    r.append(A.poutre((-L / 2 + 0.24, 0.012, 0.165), (L / 2 - 0.24, 0.012, 0.165), 0.040, 0.050, "equarri", 0.005, pas=0.6))
    corps = [c_boite(0, 0, 0.40, L, 0.46, 0.10), c_boite(-L / 2 + 0.24, 0, 0, 0.14, 0.52, 0.42), c_boite(L / 2 - 0.24, 0, 0, 0.14, 0.52, 0.42)]
    if v == "dossier":
        for x in (-L / 2 + 0.17, L / 2 - 0.17):
            r.append(A.nervure(0, 0.056, 0.060, 0.040, 0.044, [(x, 0.222, 0.30), (x, 0.262, 0.55), (x, 0.345, 0.93)], "equarri", 0.25, c=0.005))
        for z, y, l in ((0.665, 0.246, 0.120), (0.830, 0.282, 0.135)):
            r.append(A.planche(L - 0.06, l, 0.026, "brut", ebreche=1.2, pas=0.17).rx(90 - 13).deforme(lambda q: q + np.column_stack([0 * q[:, 0], 0 * q[:, 0], 0.8 * fl(q[:, 0])])).deplace(0, y, z))
            r += [A.clou((x, y - 0.016, z + d + 0.012), (0, -1, 0.2), 0.0080, "c") for x in (-L / 2 + 0.17, L / 2 - 0.17) for d in (-0.025, 0.025)]
        corps.append(c_boite(0, 0.29, 0.55, L, 0.12, 0.40))
    return Produit(joint(r), corps, prises={"place_1": [-0.40, -0.05, 0.47], "place_2": [0.38, -0.05, 0.47], "gravure": [0.36, -0.16, 0.462]})


@objet("tabouret", "Tabouret à trois pieds", "mobilier", "Se pose partout ; bouge quand on le heurte.",
       ("assise en écaille creusée à la main", "trois pieds : sur un sol qui marche, il ne boite jamais", "cercle de corde à la place des barreaux"),
       ("trois pieds et corde, gardée", "tonnelet, écartée : déjà partout"), ("a",), 1500, 0.10, recit="chapitre 3 : un tabouret porte « Sauf à Néria. »")
def tabouret(A, v):
    r = [A.disque(0.172, "Bois:bout_rond1", 20, rangs=[0.0, 0.45, 0.80, 0.95, 1.0], bombe=0.0).deforme(lambda q: q + np.column_stack([0 * q[:, 0], 0 * q[:, 0], -0.014 * (1 - np.clip(np.hypot(q[:, 0], q[:, 1]) / 0.165, 0, 1) ** 2.5)])).deplace(z=0.438),
         A.tour([(0.150, 0.396), (0.166, 0.400), (0.176, 0.414), (0.176, 0.428), (0.172, 0.438)], "Bois:chant1", 20, v=(0.95, 0.05))]
    for k in range(3):
        a = math.radians(120 * k + 90)
        c, s = math.cos(a), math.sin(a)
        r.append(A.prisme(nervure_section(0.042, 0.048), courbe([(0.205 * c, 0.205 * s, 0), (0.165 * c, 0.165 * s, 0.22), (0.108 * c, 0.108 * s, 0.415)], 0.2), "equarri", np.column_stack([[1.0, 0.95, 0.82]] * 2) if len(courbe([(0.205 * c, 0.205 * s, 0), (0.165 * c, 0.165 * s, 0.22), (0.108 * c, 0.108 * s, 0.415)], 0.2)) == 3 else None, 0.004, haut=(-c, -s, 0)))
        r.append(A.tours(0.142, 0.0235, 0.0062, 2, zone="Etoffe:corde1", cotes=5, segments=8, bout=0).deplace(0.181 * c, 0.181 * s, 0))
    p = [((0.200 + 0.004) * math.cos(math.radians(120 * k + 90)), 0.204 * math.sin(math.radians(120 * k + 90)), 0.152) for k in range(3)]
    q = np.concatenate([np.linspace(p[k], p[(k + 1) % 3], 4)[:-1] for k in range(3)])
    r.append(A.tube(q, 0.0072, "Etoffe:corde1", 5, ferme=True, haut=(0, 0, 1)))
    return Produit(joint(r), [c_cylindre(0, 0, 0, 0.21, 0.40, 0.17), c_cylindre(0, 0, 0.395, 0.178, 0.05)], prises={"gravure": [0, 0, 0.428]})


@objet("table_damier", "Table au damier", "mobilier", "On y joue sans se parler ; jeu de table possible plus tard.",
       ("damier cloué sur un fût debout", "pions en rondelles de mue et en galets", "partie arrêtée au cinquième pion"),
       ("fût et damier, gardée", "table basse carrée, gardée pour les intérieurs"), ("a",), 14000, 0.15, recit="chapitre 8 : un damier cloué à un tonneau, cinq pions")
def table_damier(A, v):
    R, H, r = 0.275, 0.74, []
    n = 14
    g = lambda t: R * (0.84 + 0.16 * math.sin(math.pi * (0.10 + 0.80 * t)))
    for k in range(n):                                     # douelles
        a0, a1 = 2 * math.pi * k / n, 2 * math.pi * (k + 0.97) / n
        z = np.linspace(0.0, H, 7)
        w = 2 * math.sin(math.pi * 0.97 / n)
        am = 0.5 * (a0 + a1)
        p = np.array([(g(q / H) * math.cos(am) * 0.985, g(q / H) * math.sin(am) * 0.985, q) for q in z])
        ech = np.column_stack([[g(q / H) / R for q in z], np.ones(7)])
        r.append(A.prisme(np.array([(-w * R / 2, -0.010), (-0.18 * w * R, -0.0155), (0.18 * w * R, -0.0155), (w * R / 2, -0.010), (w * R / 2, 0.008), (-w * R / 2, 0.008)]), p, "brut", ech, 0.0015, haut=(-math.cos(am), -math.sin(am), 0), bouts=(False, True), faces=["Bois:etroit1", A.choix("Bois:etroit1", "Bois:etroit2", "Bois:etroit3"), "Bois:etroit2", None, None, None]))
    for z, h in ((0.075, 0.040), (0.200, 0.034), (0.545, 0.034), (0.665, 0.040)):
        c = (g((z - 0.02) / H) - g((z + 0.02) / H)) / 0.04
        r.append(A.cerclage(0.985 * g(z / H) + 0.0160, 0, h, "Metal:feuillard_f1" if z in (0.075, 0.665) else "Metal:feuillard_c1", 0.004, 26, angle=A.u(0, 360), sorte="f", conique=c).deplace(z=z))
    # le plateau : 8 × 8 cases, planches claires et sombres clouées en damier
    c, t = 0.0625, 0.014
    z = H + 0.030
    r.append(A.panneau(0.560, 0.560, 0.024, "brut", 0.19, 0.003, 0.004).deplace(z=H + 0.013))
    for i in range(8):
        for j in range(8):
            x, y = (i - 3.5) * c, (j - 3.5) * c
            sombre = (i + j) % 2
            m = A.plaque([(-c / 2 + 0.0007, -c / 2 + 0.0007), (c / 2 - 0.0007, -c / 2 + 0.0007), (c / 2 - 0.0007, c / 2 - 0.0007), (-c / 2 + 0.0007, c / 2 - 0.0007)], 0.004, "Bois:peint1" if sombre else "Bois:peint2", 0.0008, dos=False, teinte=A.u(0.2, 0.8))
            r.append(m.garde(np.arange(len(m.t)) < 2).deplace(x, y, z - 0.0012))
    for s in (-1, 1):
        r.append(A.poutre((-0.29, s * 0.268, z + 0.001), (0.29, s * 0.268, z + 0.001), 0.034, 0.014, "brut", 0.002, pas=1.0))
        r.append(A.poutre((s * 0.268, -0.25, z + 0.001), (s * 0.268, 0.25, z + 0.001), 0.034, 0.014, "brut", 0.002, haut=(0, 0, 1), pas=1.0))
    for (i, j), zone in (((1, 2), "Terre:ecaille1"), ((3, 4), "Terre:ecaille2"), ((4, 3), "Terre:bloc2"), ((6, 5), "Terre:bloc2"), ((2, 5), "Terre:ecaille3")):
        r.append(joint([A.disque(0.0215, zone, 12, bombe=0.004).deplace(z=0.009), A.tour([(0.0205, 0.0), (0.0225, 0.004), (0.0215, 0.009)], "Terre:liege1" if "ecaille" in zone else "Terre:bloc2", 12, v=(0.2, 0.4))]).deplace((i - 3.5) * c + A.u(-0.006, 0.006), (j - 3.5) * c + A.u(-0.006, 0.006), z + 0.001))
    return Produit(joint(r), [c_cylindre(0, 0, 0, 0.27, 0.74), c_boite(0, 0, H, 0.58, 0.58, 0.05)], prises={"plateau": [0, 0, z]})


@objet("rechaud", "Réchaud aux deux tasses", "mobilier", "Boisson chaude des gardes de nuit.",
       ("deux tasses pendues, l'une ébréchée à gauche", "foyer de terre cuite cerclé de cuivre rompu", "couvercle en écaille, noirci d'un seul côté"),
       ("foyer bas et bouilloire, gardée", "samovar, écartée : trop reconnaissable"), ("a",), 4900, 0.0, recit="chapitre 1 : deux tasses pendues au réchaud, l'une ébréchée à gauche")
def rechaud(A, v):
    r = []
    g = galbe([(0.120, 0.045), (0.165, 0.085), (0.180, 0.165), (0.165, 0.245), (0.150, 0.275)], 0.03)
    r.append(A.tour([(0.10, 0.045)] + g + [(0.160, 0.290), (0.158, 0.306), (0.140, 0.305), (0.128, 0.255), (0.10, 0.20), (0.0, 0.19)], "Terre:terre_cuite", 24, v=(1.0, 0.0)))
    for k in range(3):
        a = 120 * k + 30
        r.append(A.tour([(0.0, 0.0), (0.020, 0.002), (0.026, 0.018), (0.034, 0.055), (0.030, 0.075)], "Terre:terre_cuite", 9, v=(0.9, 0.6)).deplace(0.118, 0, 0).rz(a))
    r.append(A.cerclage(0.1805, 0.165, 0.030, "Metal:feuillard_c1", 0.004, 26, ouvert=14, angle=65))
    # bouche de feu, avec sa braise de sève
    r.append(A.plaque(lisse([(-0.050, -0.028), (0.050, -0.028), (0.052, 0.012), (0.0, 0.044), (-0.052, 0.012)], 0.02), 0.006, "Metal:tole_f1", 0.0015).rx(90).deplace(0, -0.1745, 0.125).masque(0, 0.25))
    r += [A.bloc(0.030, 0.022, 0.020, 0.004, matiere="Terre:seve1", pas=1).rz(A.u(0, 90)).deplace(x, -0.172, 0.103 + 0.006 * abs(x) * 0) for x in (-0.026, 0.004, 0.030)]
    for k in range(3):
        a = 120 * k
        r.append(A.tube(courbe([(0.130, 0, 0.300), (0.120, 0, 0.325), (0.075, 0, 0.332)], 0.03), 0.0085, "Metal:jonc_f1", 6, bouts=True, haut=(0, 1, 0)).rz(a))
    # bouilloire
    b = galbe([(0.0, 0.0), (0.085, 0.004), (0.112, 0.035), (0.108, 0.085), (0.070, 0.122), (0.050, 0.130)], 0.024)
    m = [A.tour(b + [(0.052, 0.138), (0.044, 0.140)], "Metal:tole_c1", 20, "miroir"), A.ecaille(0.056, "Metal:ecaille_c1", bombe=0.36, ep=0.08, segments=14, lobes=5).deplace(z=0.139)]
    m.append(A.tour([(0.006, 0.020), (0.011, 0.028), (0.0, 0.036)], "Metal:tete_c1", 7, v=(0.3, 0.6)).deplace(z=0.138))
    m.append(A.tube(courbe([(0.095, 0, 0.045), (0.140, 0, 0.070), (0.150, 0, 0.112), (0.172, 0, 0.128)], 0.02), np.linspace(0.017, 0.0085, len(courbe([(0.095, 0, 0.045), (0.140, 0, 0.070), (0.150, 0, 0.112), (0.172, 0, 0.128)], 0.02))), "Metal:jonc_c1", 8))
    m.append(A.tube(courbe([(-0.070, 0, 0.118), (-0.075, 0, 0.180), (0.0, 0, 0.222), (0.075, 0, 0.180), (0.070, 0, 0.118)], 0.035), 0.0055, "Metal:jonc_c1", 6, bouts=True, haut=(0, 1, 0)))
    m.append(A.tours(-0.030, 0.0060, 0.0036, 9, cotes=4, segments=7, bout=0).ry(90).deplace(-0.005, 0, 0.2225))
    r.append(joint(m).rz(-28).deplace(0, 0, 0.336))
    # deux tasses pendues au cercle
    for x, ebr in ((-0.105, True), (0.095, False)):
        t = [A.tour(galbe([(0.0, 0.0), (0.024, 0.002), (0.034, 0.020), (0.036, 0.056)], 0.012) + [(0.034, 0.058), (0.0325, 0.052), (0.029, 0.018), (0.0, 0.008)], "Terre:vernis_bleu" if ebr else "Terre:vernis_vert", 16, v=(0.95, 0.05))]
        t.append(A.tube(courbe([(0.034, 0, 0.046), (0.058, 0, 0.044), (0.057, 0, 0.018), (0.032, 0, 0.014)], 0.012), 0.0042, "Terre:vernis_vert", 5, haut=(0, 1, 0)))
        m = joint(t)
        if ebr:
            m = m.deforme(lambda q: q - np.column_stack([0 * q[:, 0], 0 * q[:, 0], 0.017 * np.exp(-(((q[:, 0] + 0.032) / 0.011) ** 2 + (q[:, 1] / 0.012) ** 2)) * np.clip((q[:, 2] - 0.03) / 0.02, 0, 1)]))
        y = -math.sqrt(0.186 ** 2 - x * x)
        r.append(m.ry(-90).rx(6).deplace(x + 0.012, y - 0.036, 0.158 - 0.055))
        r.append(A.tube(courbe([(x, y + 0.010, 0.172), (x, y - 0.018, 0.178), (x, y - 0.040, 0.164), (x, y - 0.040, 0.146)], 0.012), 0.0030, "Metal:jonc_f1", 5, bouts=True, haut=(1, 0, 0)))
    return Produit(joint(r), [c_cylindre(0, 0, 0, 0.18, 0.31), c_cylindre(0, 0, 0.31, 0.12, 0.25)], [feu((0, -0.21, 0.12), 0.35, 3.0, (1.0, 0.42, 0.12), "braise")])


@objet("fauteuil_defonce", "Fauteuil derrière les tonneaux", "mobilier", "Cachette d'un guetteur ; détail d'enquête.",
       ("ossature en côtes, sangles de cuir à nu", "toile à voile à la place du cuir, recousue trois fois", "un accoudoir plus usé que l'autre"),
       ("fauteuil bas éventré, gardée", "chaise longue de pont, écartée"), ("a",), 5200, 0.12, recit="chapitre 2 : un fauteuil défoncé derrière les tonneaux")
def fauteuil(A, v):
    L, P, r = 0.70, 0.66, []
    for s in (-1, 1):
        x = s * L / 2
        r.append(A.nervure(0, 0.056, 0.064, 0.042, 0.048, [(x, -P / 2 + 0.04, 0), (x, -P / 2 + 0.02, 0.30), (x, -P / 2 + 0.05, 0.56)], "equarri", 0.2, c=0.005))
        r.append(A.nervure(0, 0.056, 0.064, 0.036, 0.042, [(x, P / 2 - 0.10, 0), (x, P / 2 - 0.02, 0.34), (x, P / 2 + 0.14, 1.02)], "equarri", 0.25, c=0.005))
        r.append(A.planche(P - 0.02, 0.105, 0.030, "brut", ebreche=2.5 if s < 0 else 0.5).rz(90).rx(2.5 * s).deplace(x, -0.02, 0.575))
        r.append(A.poutre((x, -P / 2 + 0.03, 0.27), (x, P / 2 - 0.03, 0.31), 0.036, 0.062, "equarri", 0.004, pas=1.0))
    for y, z in ((-P / 2 + 0.03, 0.27), (P / 2 - 0.05, 0.30), (P / 2 + 0.115, 0.95)):
        r.append(A.poutre((-L / 2, y, z), (L / 2, y, z), 0.045, 0.055, "equarri", 0.005, pas=0.7))
    for i, x in enumerate(np.linspace(-0.23, 0.23, 4)):       # sangles, dont une a lâché
        if i == 2:
            r.append(A.ruban(courbe([(x, -P / 2 + 0.04, 0.300), (x + 0.02, -0.17, 0.255), (x + 0.05, -0.12, 0.13), (x + 0.045, -0.13, 0.03)], 0.06), (0, 0.3, 1), 0.062, 0.005, "Etoffe:cuir1"))
        else:
            r.append(A.ruban(courbe([(x, -P / 2 + 0.03, 0.302), (x, 0, 0.245), (x, P / 2 - 0.05, 0.332)], 0.10), (0, 0, 1), 0.062, 0.005, "Etoffe:cuir1"))
    nl, nc = 15, 9
    t, w = np.linspace(0, 1, nl), np.linspace(-0.5, 0.5, nc)
    axe = courbe([(0, -P / 2 + 0.02, 0.325), (0, -0.10, 0.262), (0, 0.13, 0.268), (0, 0.27, 0.48), (0, 0.39, 0.80), (0, 0.455, 0.985)], 0.01)
    s = np.linspace(0, len(axe) - 1, nl).astype(int)
    G = np.zeros((nl, nc, 3))
    creux = np.sin(np.pi * t) ** 0.7
    for j in range(nc):
        b = 1 - (2 * w[j]) ** 2
        G[:, j] = axe[s] + np.column_stack([np.full(nl, w[j] * (L - 0.10)), 0.050 * b * creux * (t > 0.45), -0.050 * b * creux * (t < 0.62)])
        G[:, j, 2] += 0.012 * np.sin(9 * w[j] + 11 * t) * creux
    r.append(A.nappe(G, ["Etoffe:ivoire1", "Etoffe:indigo1", "Etoffe:ivoire1", "Etoffe:ivoire1"], np.linspace(0, 1.35, nl), v=[0, 2, 4, 6, 8]))
    r.append(A.nappe(G[::-1] - [0, 0, 0.012], ["Etoffe:ivoire1"] * 4, np.linspace(0, 1.35, nl), v=[0, 2, 4, 6, 8]).masque(0, 0.4))
    return Produit(joint(r), [c_boite(0, 0, 0, L + 0.06, P, 0.40), c_boite(0, 0.36, 0.35, L, 0.22, 0.68), c_boite(-L / 2, -0.02, 0.4, 0.10, P, 0.19), c_boite(L / 2, -0.02, 0.4, 0.10, P, 0.19)])


@objet("bottes", "Bottes au sec", "vie", "Quelqu'un est rentré ; ou n'est pas revenu.",
       ("cuir gras, blanchi de sel jusqu'à la cheville", "l'une tient droite, l'autre s'est couchée", "un lacet remplacé par du filin"),
       ("paire dépareillée, gardée", "sabots, écartée"), ("a",), 2400, 0.0)
def bottes(A, v):
    def une(droite):
        prof = [(0.036, 0.0), (0.050, 0.004), (0.052, 0.030), (0.048, 0.060), (0.050, 0.10), (0.052, 0.17), (0.062, 0.25), (0.070, 0.31)]
        m = A.tour(prof, "Etoffe:cuir1", 14, "miroir")
        def f(q):
            z = q[:, 2]
            k = np.exp(-(z / 0.062) ** 2)
            av = np.clip(-q[:, 1] / 0.05, 0, 1)
            y = q[:, 1] * (1 + 1.75 * k * av) + 0.012 * (1 - k)
            x = q[:, 0] * (1 - 0.10 * k * (1 - av)) * (1 + 0.012 * np.sin(60 * z))
            pli = 0.006 * np.sin(95 * z + 3 * q[:, 0] / 0.05) * np.exp(-((z - 0.115) / 0.05) ** 2)
            return np.column_stack([x + pli, y + pli, z * (1 - 0.18 * k * av) + 0.012])
        m = m.deforme(f)
        s = lisse([(-0.047, 0.050), (0.047, 0.050), (0.044, -0.02), (0.050, -0.09), (0.030, -0.142), (-0.030, -0.142), (-0.050, -0.09), (-0.044, -0.02)], 0.022)
        r = [m, A.plaque(s, 0.014, "Etoffe:cuir1", 0.002).deplace(z=0.007)]
        r.append(A.tour([(0.069, 0.300), (0.073, 0.312), (0.068, 0.322), (0.060, 0.310), (0.050, 0.22), (0.0, 0.18)], "Etoffe:cuir1", 14, "miroir").deplace(0, 0.012, 0.010).masque(0, 0.75))
        for k in range(4):
            z = 0.115 + 0.032 * k
            r.append(A.corde([(-0.022, -0.036 - 0.001 * k, z), (0.0, -0.047 - 0.002 * k, z + 0.012), (0.022, -0.036 - 0.001 * k, z + 0.004)], 0.0028, "Etoffe:filin1", 4, pas=0.02))
        return joint(r)
    a = une(True).rz(9).deplace(-0.085, 0, 0)
    b = une(False)
    b = b.rx(86).rz(-38)
    return Produit(joint([a, b.deplace(0.105, 0.115, -b.v[:, 2].min() - 0.004)]), [c_boite(0.02, 0.02, 0, 0.34, 0.36, 0.14)])


@objet("bateau_jouet", "Petit bateau de bois", "vie", "Jouet oublié au bord de l'eau.",
       ("coque taillée au couteau dans une chute de bordé", "voile découpée dans un vrai vélum", "un nom gravé dessous, pour qui le retourne"),
       ("barque à voile, gardée", "petite tortue sculptée, gardée pour les maisons"), ("a",), 900, 0.0, recit="chapitre 5 : un petit bateau en bois marqué « Céles »")
def bateau_jouet(A, v):
    r = []
    n = 9
    x = np.linspace(-0.13, 0.15, n)
    t = (x + 0.13) / 0.28
    w = 0.046 * np.sin(np.pi * np.clip(0.16 + 0.84 * t, 0, 1)) ** 0.75
    h = 0.046 + 0.018 * (2 * t - 0.8) ** 2
    G = np.zeros((n, 7, 3))
    for i in range(n):
        a = np.linspace(-1, 1, 7)
        G[i] = np.column_stack([np.full(7, x[i]) + 0.012 * (t[i] > 0.9) * (1 - np.abs(a)), w[i] * a, h[i] * np.abs(a) ** 2.4 + 0.004])
    r.append(A.nappe(G[:, ::-1], ["Bois:peint1"], x - x[0]))
    pont = np.zeros((n, 3, 3))
    for i in range(n):
        pont[i] = [(x[i], w[i] * a * 0.98, h[i] - 0.004) for a in (-1, 0, 1)]
    r.append(A.nappe(pont, ["Bois:moyen1"], x - x[0]))
    r.append(A.tube([(0.018, 0, 0.04), (0.016, 0, 0.13), (0.012, 0, 0.225)], np.array([0.0052, 0.0046, 0.0034]), "Bois:fut1", 6, bouts=True, tour=0.25))
    V = np.array([[(0.022 + q * (0.095 * (1 - 0.86 * k)), 0.016 * math.sin(math.pi * q) * math.sin(math.pi * min(1, 0.2 + k)), 0.068 + 0.145 * k) for q in np.linspace(0, 1, 4)] for k in np.linspace(0, 1, 5)])
    r.append(A.nappe(V, ["Etoffe:garance1"], np.linspace(0, 0.145, 5), vent=0.05 * np.ones((5, 1)) * np.sin(np.pi * np.linspace(0, 1, 4))))
    r.append(A.corde([(0.148, 0, 0.068), (0.08, 0, 0.14), (0.013, 0, 0.215)], 0.0014, "Etoffe:filin1", 3, pas=0.06))
    r.append(A.corde([(-0.125, 0, 0.062), (-0.16, 0.02, 0.02), (-0.24, 0.05, 0.004), (-0.33, 0.01, 0.004), (-0.38, 0.05, 0.004)], 0.0017, "Etoffe:filin1", 3, pas=0.03))
    return Produit(joint(r).ry(-3).deplace(z=0.004), [c_boite(0.01, 0, 0, 0.29, 0.10, 0.07)], prises={"gravure": [0, 0, 0.004]})


@objet("canne_peche", "Canne à pêche posée", "vie", "Un pêcheur s'est levé ; sa place est encore chaude.",
       ("canne en côte fine, ligaturée au filin", "flotteur en deux moitiés de coquille", "calée dans une fourche de cuivre"),
       ("canne posée au bord, gardée", "canne debout dans un seau, gardée en vignette"), ("a",), 2000, 0.0)
def canne(A, v):
    p = courbe([(0, 0.55, 0.012), (0, 0.10, 0.24), (0, -0.90, 0.74), (0, -1.65, 0.98), (0, -2.05, 1.00)], 0.17)
    x = np.linspace(0, 1, len(p))
    r = [A.tube(p, 0.0150 * (1 - x) ** 0.8 + 0.0035, "Bois:fut1", 7, bouts=True, tour=0.3, haut=(1, 0, 0))]
    r += [A.tours(-0.03, 0.0148 * (1 - q) + 0.003, 0.0022, 7, cotes=4, segments=7, bout=0).tourne((1, 0, 0), 90 - ang).deplace(*o) for q, ang, o in ((0.05, 27, (0, 0.40, 0.088)), (0.32, 27, (0, -0.18, 0.378)), (0.60, 24, (0, -0.86, 0.722)))]
    r.append(A.tube(courbe([(0, 0.10, 0.0), (0, 0.095, 0.19)], 0.1), 0.0080, "Metal:jonc_c1", 6, bouts=True))
    r.append(A.tube(courbe([(-0.035, 0.092, 0.285), (-0.026, 0.094, 0.215), (0, 0.095, 0.190), (0.026, 0.094, 0.215), (0.035, 0.092, 0.285)], 0.03), 0.0062, "Metal:jonc_c1", 6, bouts=True, haut=(0, 1, 0)))
    f = np.array([0.02, -2.10, 0.10])
    r.append(A.corde([p[-1], p[-1] + [0.004, -0.02, -0.35], f + [0, 0, 0.05]], 0.0012, "Etoffe:filin1", 3, pas=0.25).masque(VENT, lambda q: 0.25 * np.clip((p[-1][2] - q[:, 2]) / (p[-1][2] - f[2]), 0, 1)))
    r.append(A.tour(galbe([(0.0, -0.034), (0.022, -0.012), (0.024, 0.010), (0.0, 0.036)], 0.014), "Terre:vernis_bleu", 10, v=(0.9, 0.1)).deplace(*f).masque(VENT, 0.25))
    return Produit(joint(r), [c_barre((0, 0.55, 0.02), (0, -0.9, 0.74), 0.025)])


@objet("linge", "Linge qui sèche", "vie", "Relie deux maisons ; bouge au vent, donne l'échelle.",
       ("pièces de vraies voiles recoupées en chemises", "pinces en éclats de mue", "un drap ivoire garde le trou d'un hublot"),
       ("corde et cinq pièces, gardée", "étendoir sur pied, écartée : trop domestique"), ("a",), 3400, 0.0)
def linge(A, v):
    L, f, r = 4.6, 0.34, []
    y = lambda x: -4 * f * (0.25 - (x / L) ** 2)
    r.append(A.corde([(x, 0, y(x)) for x in np.linspace(-L / 2, L / 2, 15)], 0.0065, "Etoffe:corde2", 5, pas=0.18))
    x0 = -1.98
    for i, (l, h, z) in enumerate(((0.62, 0.86, "ivoire1"), (0.46, 0.60, "indigo1"), (0.84, 1.05, "ivoire1"), (0.40, 0.52, "garance1"), (0.66, 0.74, "indigo1"))):
        nl, nc = 10, 9
        t, w = np.linspace(0, 1, nl), np.linspace(0, 1, nc)
        pince = np.sin(np.pi * w * 2) ** 2 if l > 0.5 else np.sin(np.pi * w) ** 2
        G = np.zeros((nl, nc, 3))
        for j in range(nc):
            x = x0 + w[j] * l * 0.97
            G[:, j, 0] = x + 0.010 * np.sin(6 * t + i)
            G[:, j, 1] = -0.008 + (0.030 * np.sin(2 * math.pi * w[j] * (2 if l < 0.7 else 3) + i) * (0.35 + 0.65 * t)) + 0.12 * t ** 1.6 * math.sin(0.8 + i) * 0.6
            G[:, j, 2] = y(x) - 0.004 - 0.030 * pince[j] * (1 - 0.6 * t) - t * h * (1 + 0.02 * math.sin(5 * w[j] + i))
        r.append(A.nappe(G, [f"Etoffe:{z}"] * max(1, round(l / 0.27)), t * h, v=None if round(l / 0.27) in (1, 2) else [0, 3, 5, 8] if round(l / 0.27) == 3 else None, vent=(t ** 1.1)[:, None] * np.ones((1, nc))))
        for w_ in ((0.03, 0.5, 0.97) if l > 0.5 else (0.05, 0.95)):
            x = x0 + w_ * l * 0.97
            r.append(A.bloc(0.013, 0.022, 0.052, 0.002, matiere="Terre:ecaille3", pas=1, bossue=0).deplace(x, -0.004, y(x) - 0.036))
        x0 += l + 0.13 + A.u(0, 0.05)
    return Produit(joint(r), [], pendu=True)


@objet("rideau_porte", "Rideau de porte", "mobilier", "Ferme une boutique sans la fermer : on voit les pieds de qui attend derrière.",
       ("trois pans, celui du milieu plus court d'une main", "tringle en côte, tenue par deux écailles", "l'emblème à demi noyé, coupé par la fente"),
       ("trois pans fendus, gardé", "perles de mue enfilées, gardées pour les bains"), ("indigo", "ivoire"), 2400, 0.0)
def rideau_porte(A, v):
    L, r = 1.16, []
    r.append(A.tube(courbe([(-L / 2 - 0.09, -0.05, 0.0), (0, -0.05, 0.012), (L / 2 + 0.09, -0.05, 0.002)], 0.16), 0.0165, "Bois:fut1", 7, bouts=True, tour=0.4, haut=(0, 0, 1)))
    for s in (-1, 1):
        r.append(A.ecaille(0.046, "Metal:ecaille_c2", bombe=0.30, ep=0.10, segments=12, lobes=5, dessous=False).rx(90).deplace(s * (L / 2 + 0.055), -0.004, 0.0))
        r.append(A.crochet(0.050, 0.0055, "Metal:jonc_c1").deplace(s * (L / 2 + 0.055), -0.050, 0.028))
    zone = "Etoffe:indigo1" if v == "indigo" else "Etoffe:ivoire1"
    n, G = 3, []
    for k in range(n):
        l, h = L / n - 0.012, (1.02, 0.90, 1.05)[k]
        t, w = np.linspace(0, 1, 13), np.linspace(-0.5, 0.5, 7)
        P = np.zeros((13, 7, 3))
        x0 = (k - 1) * L / n
        P[..., 0] = x0 + l * w[None] * (1 - 0.05 * np.sin(math.pi * t))[:, None] + 0.018 * (t ** 1.5)[:, None] * (k - 1)
        P[..., 1] = -0.072 - 0.026 * np.sin(11 * w + 1.9 * k)[None] * (0.25 + 0.75 * t)[:, None] - 0.030 * (t ** 1.6)[:, None] * math.sin(1.3 + 2.1 * k)
        P[..., 2] = -0.004 - h * t[:, None] - 0.010 * np.cos(5 * w + k)[None] * t[:, None]
        r.append(A.nappe(P, [zone, zone], t * h, vent=(t ** 1.2)[:, None] * np.ones((1, 7)) * 0.7, teinte=0.5))
        G.append(P)
        r += [A.ruban([(x, -0.076, -0.05), (x, -0.074, -0.004), (x, -0.050, 0.022), (x, -0.026, -0.002), (x, -0.030, -0.05)], [(0, -1, 0), (0, -1, 0.4), (0, 0, 1), (0, 1, 0.4), (0, 1, 0)], 0.036, 0.0026, zone, bouts=False) for x in (x0 - 0.125, x0 + 0.125)]
    # emblème cousu sur les trois pans : chaque pan n'en porte qu'un morceau
    from scipy.interpolate import LinearNDInterpolator
    fil = "Terre:seve1" if v == "indigo" else "Etoffe:corde3"
    f = [LinearNDInterpolator(np.column_stack([P[..., 0].ravel(), P[..., 2].ravel()]), P[..., 1].ravel()) for P in G]
    for q in marque(0.205, (-0.0125, 0.0, 0.0125), (-0.0065, 0.0065), 0.012):
        q = q + [0.0, -0.40]
        for g, k in zip(f, range(3)):
            m = np.abs(q[:, 0] - (k - 1) * L / n) < L / n / 2 - 0.022
            for bout in np.split(np.where(m)[0], np.where(np.diff(np.where(m)[0]) > 1)[0] + 1):
                if len(bout) > 3:
                    b = q[bout][np.unique(np.r_[0:len(bout):3, len(bout) - 1])]
                    y = g(b[:, 0], b[:, 1])
                    ok = np.isfinite(y)
                    if ok.sum() > 2:
                        r.append(A.tube(np.column_stack([b[ok, 0], y[ok] - 0.004, b[ok, 1]]), 0.0068, fil, 4, teinte=0.75, tour=0.22)
                                 .masque(VENT, lambda s, h=(1.02, 0.90, 1.05)[k]: 0.7 * np.clip(-s[:, 2] / h, 0, 1) ** 1.2))
    return Produit(joint(r), [], pendu=True)
