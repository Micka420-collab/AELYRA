"""Les lumières du port : la sève bat treize fois, s'arrête le temps d'un souffle, puis reprend."""
from __future__ import annotations

import math

import numpy as np

from ..catalogue import Produit, c_barre, c_boite, c_cylindre, objet
from ..formes import courbe, joint, unit
from ..pieces import feu, galbe, rond

BATTEMENT = "treize battements puis une pause"


@objet("lampadaire_nervure", "Lampadaire nervure", "lumière", "Éclairer l'allée ; repère de nuit, un tous les vingt pas de Plume.",
       ("une côte plantée debout, qui se penche sur le passant", "fissure recollée à la sève, qui luit comme la lampe", "treize clous de cuivre le long du fût : on compte les battements"),
       ("côte unique courbée, gardée", "deux côtes en ogive, gardée pour les portes"), ("simple", "corde", "fete"), 29000, 0.30,
       recit="chapitre 5 : une lampe tous les vingt pas ; chapitre 2 : treize, une pause, puis treize ; fête des marées")
def lampadaire(A, v):
    ch = [(0, 0.02, 0.30), (0, 0.055, 0.95), (0, 0.080, 1.75), (0, 0.030, 2.50), (0, -0.150, 3.02), (0, -0.440, 3.34), (0, -0.760, 3.43), (0, -1.00, 3.36)]
    l0, e0, l1, e1 = 0.165, 0.215, 0.050, 0.064
    sec = A.coupe(ch, l0, e0, l1, e1)
    # socle : une semelle de quai, un dé dont les quatre faces portent les vagues, un chapeau
    r = [A.bloc(0.70, 0.70, 0.105, 0.016, bossue=0.6), A.bloc_sculpte(0.545, 0.545, 0.180, 0.118, 0.010).deplace(z=0.100), A.bloc(0.500, 0.500, 0.060, 0.018, bossue=0.4, eclats=1).rz(A.u(-1, 1)).deplace(z=0.277)]
    r.append(A.medaillon((0, -0.2830, 0.190), (0, -1, 0), 0.058, rivets=4))
    r.append(A.nervure(0, l0, e0, l1, e1, ch, "equarri", 0.130, c=0.009))
    # sabot de cuivre : trois degrés, la frise de vagues, une torsade
    for z, h, k, ep in ((0.350, 0.030, 1.20, 0.012), (0.378, 0.026, 1.10, 0.009)):
        r.append(A.ceinture(sec(z + 0.05) * k, z, h, "Metal:tole_c1", ep, rivets=()))
    r.append(A.ceinture(sec(0.46) * 1.02, 0.452, 0.130, "Metal:tole_c1", 0.005, rivets=(0, 1, 2, 3)))
    r.append(A.bandeau_montant(sec(0.545) * 1.03, 0.548, "Metal:frise_c1", ep=0.007, jonc=0.0062))
    r.append(A.bandeau_montant(sec(0.62) * 1.01, 0.604, "Metal:frise_c2", 0.026, 0.005))
    # deux lisses serrent la côte et la doublent, liées par les cercles et la corde
    for s in (-1, 1):
        q = [(s * (0.96 * abs(sec(z)[3, 0]) + 0.007), sec(z)[4, 1] - 0.056, z) for z in (0.36, 0.95, 1.50, 2.05)] + [(s * 0.036, sec(2.42)[4, 1] - 0.030, 2.44)]
        r.append(A.nervure(0, 0.036, 0.060, 0.020, 0.034, q, "equarri", 0.19, c=0.005))
    large = lambda z: (lambda c: np.array([[c[0, 0] - 0.017, c[0, 1] + 0.004], [c[1, 0] - 0.013, c[1, 1] + 0.008], [c[2, 0], c[2, 1]], [c[3, 0] + 0.013, c[3, 1] + 0.008], [c[4, 0] + 0.017, c[4, 1] + 0.004]]))(sec(z))
    r.append(A.trois_cercles(large, 0.86, 0.042, 0.14))
    r.append(A.ceinture(large(1.86), 1.86, 0.030, "Metal:feuillard_c1", 0.005, rivets=(1, 2)))
    # la fissure et sa sève, sur le pan droit de l'arête
    z = np.linspace(1.28, 1.74, 8)
    w = 0.38 + 0.20 * np.sin(np.linspace(0, 5.2, 8) + A.u(0, 6))
    q = np.array([[*(sec(h)[2] * (1 - k) + sec(h)[3] * k), h] for h, k in zip(z, w)])
    n = unit(np.array([1.0, -0.95, 0]))
    r.append(A.seve(q - 0.002 * n, 0.0105, normale=n, goutte=0.12))
    r.append(A.seve([q[4], q[4] + [0.022, 0.020, 0.05], q[4] + [0.036, 0.036, 0.085]], 0.006, normale=n))
    for k in range(13):
        h = 1.98 + 0.036 * k
        c = sec(h)
        r.append(A.clou([*(0.55 * c[2] + 0.45 * c[1]), h], [-1, -0.95, 0], 0.0088, "c"))
    # la plaque du port, à hauteur d'yeux, sur le pan gauche
    c = sec(1.52)
    r.append(A.gravee([*(0.50 * c[2] + 0.50 * c[1] + 0.002 * unit(np.array([-1.0, -0.95]))), 1.52], (-1, -0.95, 0), 0.094))
    # échelons de l'allumeur, polis par ses pieds, et la barre où il cale son échelle
    for k, h in enumerate((1.14, 1.42, 1.72, 2.02, 2.32)):
        s = 1 if k % 2 else -1
        x0 = s * (abs(sec(h)[3, 0]) + 0.028)
        y0 = float(sec(h)[3, 1]) + 0.02
        p = courbe([(x0 - s * 0.05, y0, h), (x0 + s * 0.055, y0, h - 0.002), (x0 + s * 0.098, y0, h + 0.004), (x0 + s * 0.108, y0, h + 0.028)], 0.022)
        r.append(A.tube(p, 0.0088, "Metal:jonc_f1", 7, bouts=0.6, haut=(0, 1, 0), tour=0.6))
        r.append(A.disque(0.020, "Metal:tete_f1", 8, bombe=0.005, bord=0.003, rangs=[0, 0.7, 1.0]).ry(90 * s).deplace(x0 + s * 0.001, y0, h))
    c = sec(2.78)
    barre = np.array([0, float(c[2, 1]) - 0.006, 2.78])
    r.append(A.tube([barre + [x, 0, 0] for x in (-0.235, -0.10, 0.10, 0.235)], 0.0105, "Metal:jonc_c1", 8, haut=(0, 0, 1)))
    for s in (-1, 1):
        r.append(A.tour([(0.0105, -0.012), (0.0175, -0.006), (0.0205, 0.004), (0.0160, 0.016), (0.0, 0.021)], "Metal:tole_c1", 10, v=(0.1, 0.35)).ry(90 * s).deplace(*(barre + [s * 0.236, 0, 0])))
    r.append(A.ceinture(sec(2.78), 2.78, 0.034, "Metal:feuillard_c1", 0.005, rivets=(1, 2)))
    # contre-côte
    y = sec(2.18)[2, 1]
    r.append(A.nervure(0, 0.052, 0.070, 0.036, 0.046, [(0, y + 0.035, 2.16), (0, -0.165, 2.56), (0, -0.335, 2.95), (0, -0.560, 3.36)], "equarri", 0.14, c=0.005))
    c = sec(2.19)
    r.append(A.ceinture(np.array([c[0], c[1], [c[2, 0] - 0.030, c[2, 1] - 0.022], [c[2, 0] + 0.030, c[2, 1] - 0.022], c[3], c[4]]), 2.215, 0.030, "Metal:feuillard_c1", 0.005, rivets=(0, 5)))
    # bout du bras : un manchon de cuivre qui s'enroule comme une vague, l'anneau, la lanterne
    b = np.array([0, -1.00, 3.36])
    a = np.linspace(0, 2 * math.pi * 1.30, 26)
    x = a / a[-1]
    R = 0.078 * (1 - 0.72 * x)
    c0 = np.array([0, -1.030, 3.430])
    sp = c0 + np.column_stack([0 * a, -R * np.sin(a + 0.22), -R * np.cos(a + 0.22)])
    p = np.concatenate([[(0, -0.900, 3.398), (0, -0.955, 3.378)], sp[1:]])
    r.append(A.tube(p, np.concatenate([[0.036, 0.037], 0.034 * (1 - 0.66 * x[1:])]), "Metal:jonc_c1", 10, bouts=True, haut=(1, 0, 0)))
    r.append(A.tour([(0.036, -0.020), (0.042, -0.014), (0.042, 0.014), (0.036, 0.020)], "Metal:frise_c2", 14, v=(1, 0)).rx(75).deplace(0, -0.905, 3.396))
    r.append(A.anneau(0.034, 0.0060, segments=14, cotes=6).deplace(*(b + [0, 0.004, -0.040])))
    r.append(A.chaine([b + [0, 0.004, -0.066], b + [0, 0.004, -0.200]], 0.060, 0.0052, "Metal:jonc_c1", 5, 3))
    o = b + [0, 0.004, -0.180]
    r.append(A.lanterne(0.50, 0.150).rz(15).deplace(*o))
    if v == "corde":
        c = large(1.10)
        r.append(A.ligature(r, (0, float(c[:, 1].mean()) + 0.016, 1.175), r=0.0145, n=5, cotes=8, bout=0.30, limite=0.17))
        m = np.array([*(0.5 * (large(1.62)[3] + large(1.62)[4])), 1.62])
        r += [A.crochet(0.10, 0.0055).rz(90).deplace(*(m + [0.010, 0, 0.04])), A.echeveau(0.44, 0.19, 5, 0.0125, "Etoffe:corde2", 7, 3).rz(90).deplace(*(m + [0.034, 0, -0.02]))]
    if v == "fete":         # les rubans de la fête sont restés, décolorés par le sel ; l'un d'eux a perdu un brin
        for h, z_, L, k in ((1.96, "Etoffe:garance1", 0.44, 2), (1.90, "Etoffe:ivoire1", 0.36, 2), (1.82, "Etoffe:indigo1", 0.50, 1)):
            c = large(h)
            s = A.choix(-1, 1)
            m = 0.5 * (c[2] + (c[3] if s > 0 else c[1]))
            r.append(A.ceinture(c * 1.0, h, 0.016, z_, 0.0022, 0.006, rivets=()))
            r.append(A.faveur([*m, h], (s, -0.95, 0), L, 0.030, z_, k))
        g = barre + [-0.205, 0, 0]                                                     # le bout coupé d'une guirlande est resté noué à la barre
        r.append(A.noeud(g, (1, 0, 0), 0.0105, 0.0050, 2, "Etoffe:filin1", 0.05, 6))
        r.append(A.corde([g + [0, -0.014, 0], g + [-0.012, -0.022, -0.09], g + [0.006, -0.012, -0.26], g + [-0.016, -0.004, -0.40]], 0.0050, "Etoffe:filin1", 6))
    corps = [c_boite(0, 0, 0, 0.70, 0.70, 0.34), c_barre((0, 0.05, 0.3), (0, 0.06, 2.4), 0.11), c_barre((0, 0.05, 2.4), (0, -0.42, 3.36), 0.08), c_barre((0, -0.42, 3.36), (0, -1.05, 3.40), 0.05), c_cylindre(*(o + [0, 0, -0.52]), 0.17, 0.44)]
    return Produit(joint(r), corps, [feu(o + [0, 0, -0.30], 1.0, 9.0)], {"lanterne": [round(float(x), 3) for x in o]})


@objet("lanterne_seve", "Lanterne de sève", "lumière", "Lumière à pendre partout : auvents, mâts, portes.",
       ("vitres de mue amincie, chacune avec ses anneaux", "chapeau d'écaille battue", "six côtes de cuivre galbées comme une cage"),
       ("cage à six côtes, gardée", "bocal de verre soufflé, écartée : le verre est rare à Oréa"), ("grande", "petite"), 13000, 0.0)
def lanterne(A, v):
    h, R = (0.50, 0.150) if v == "grande" else (0.30, 0.088)
    return Produit(A.lanterne(h, R), [c_cylindre(0, 0, -h, 1.05 * R, 0.93 * h)], [feu((0, 0, -0.62 * h), 1.0 if v == "grande" else 0.5, 8.0 if v == "grande" else 5.0)], pendu=True)


@objet("applique_seve", "Applique de sève", "lumière", "Lanterne de mur, à côté des portes et des escaliers.",
       ("bras en corne courbe", "platine en écaille à cinq pans", "la flamme éclaire d'abord le mur"),
       ("bras courbe, gardée", "torchère droite, écartée : trop près d'un château"), ("a",), 14000, 0.0)
def applique(A, v):
    r = [A.ecaille(0.110, "Metal:ecaille_c1", bombe=0.20, ep=0.09, segments=18, lobes=5).rx(90).deplace(0, -0.004, 0.0)]
    r += [A.clou([0.080 * math.cos(a), -0.020, 0.080 * math.sin(a)], [0, -1, 0], 0.0085, "c") for a in (0.7, 2.4, 3.9, 5.5)]
    p = courbe([(0, -0.015, -0.03), (0, -0.09, -0.075), (0, -0.20, -0.03), (0, -0.285, 0.085), (0, -0.345, 0.115), (0, -0.375, 0.075), (0, -0.350, 0.050)], 0.022)
    x = np.linspace(0, 1, len(p))
    r.append(A.tube(p, 0.0165 - 0.0105 * x, "Metal:jonc_c1", 8, bouts=True, haut=(1, 0, 0)))
    p = courbe([(0, -0.06, -0.066), (0, -0.115, 0.01), (0, -0.09, 0.055), (0, -0.05, 0.04), (0, -0.06, 0.012)], 0.02)
    r.append(A.tube(p, 0.0085 - 0.0045 * np.linspace(0, 1, len(p)), "Metal:jonc_c1", 6, bouts=True, haut=(1, 0, 0)))
    o = np.array([0, -0.292, 0.078])
    r += [A.chaine([o, o - [0, 0, 0.085]], 0.044, 0.0038, "Metal:jonc_c1", 4, 2), A.lanterne(0.33, 0.096).deplace(*(o - [0, 0, 0.068]))]
    return Produit(joint(r), [c_boite(0, -0.03, -0.11, 0.22, 0.06, 0.22), c_cylindre(0, -0.292, -0.33, 0.10, 0.34)], [feu(o - [0, 0, 0.27], 0.6, 6.0)], pendu=True)


@objet("guirlande_lanternes", "Guirlande de lanternes", "lumière", "Relier deux façades au-dessus d'une ruelle, les soirs de fête.",
       ("cinq lanternes, jamais à égale distance", "la corde garde les nœuds des autres années", "une lanterne sur cinq n'est pas allumée : celle de ceux qui sont en mer"),
       ("cinq petites lanternes sur corde, gardée", "fanions de toile, gardée en bannière"), ("a",), 52000, 0.0, recit="fête des marées")
def guirlande(A, v):
    L, f = 6.0, 0.62
    y = lambda x: -4 * f * (0.25 - (x / L) ** 2)
    pts = [(x, 0.02 * math.sin(3 * x), y(x)) for x in np.linspace(-L / 2, L / 2, 19)]
    r, feux = [A.corde(pts, 0.0085, "Etoffe:corde2", 5, pas=0.2)], []
    for i, x in enumerate((-2.05, -1.12, -0.08, 0.98, 2.10)):
        h, R = 0.215 + A.u(-0.015, 0.02), 0.064
        o = np.array([x, 0.02 * math.sin(3 * x), y(x) - 0.012])
        r += [A.tours(-0.009, 0.0085, 0.0045, 2, cotes=4, segments=6, bout=0).ry(90).deplace(*(o + [0, 0, 0.012])), A.corde([o, o - [0.004, 0, 0.05]], 0.0045, "Etoffe:filin1", 4, bouts=False)]
        seule = i == 3                                                # celle de ceux qui sont en mer reste éteinte
        r.append(A.lanterne(h, R, cotes=5, anneau=False, allumee=not seule).rz(A.u(0, 72)).ry(A.u(-4, 4)).deplace(*o))
        if not seule:
            feux.append(feu(o - [0, 0, 0.62 * h], 0.28, 3.5))
    return Produit(joint(r), [], feux, pendu=True)


@objet("brasero", "Brasero du quai", "lumière", "Se chauffer pendant la garde ; point de rencontre des dockers.",
       ("vasque d'écaille battue, noire dedans", "trois pieds en côtes, liés par un cercle rompu", "on y brûle des éclats de sève, pas du charbon"),
       ("vasque sur trois côtes, gardée", "tonneau percé, écartée : trop moderne"), ("a",), 5300, 0.0)
def brasero(A, v):
    r = []
    ext = [(0.0, 0.50), (0.10, 0.505)] + galbe([(0.17, 0.525), (0.27, 0.590), (0.335, 0.685), (0.350, 0.760)], 0.04) + [(0.368, 0.772), (0.366, 0.790)]
    r.append(A.tour(ext, "Metal:tole_c1", 26, "miroir"))
    r.append(A.tour([(0.366, 0.790), (0.338, 0.786), (0.325, 0.700), (0.262, 0.620), (0.0, 0.600)], "Metal:tole_f1", 26, "miroir"))
    for k in range(3):
        a = math.radians(120 * k + 90)
        c, s = math.cos(a), math.sin(a)
        ch = [(0.42, 0, 0.0), (0.335, 0, 0.16), (0.245, 0, 0.36), (0.275, 0, 0.56), (0.372, 0, 0.72), (0.415, 0, 0.83)]
        q = courbe(ch, 0.07)
        x = np.linspace(0, 1, len(q))
        r.append(A.tube(q, 0.024 - 0.012 * x + 0.012 * (1 - x) ** 6, "Metal:jonc_f1", 7, bouts=True, haut=(0, 1, 0)).rz(math.degrees(a)))
        r.append(A.clou([0.318 * c, 0.318 * s, 0.655], [c, s, -0.6], 0.013, "c"))
    r.append(A.anneau(0.272, 0.0085, "Metal:jonc_c1", 28, 6, manque=0.03).rx(90).deplace(z=0.265))
    # braises : éclats de sève dessus, cendre dessous
    r.append(A.disque(0.332, "Terre:bloc2", 18, bombe=0.05, teinte=0.0).masque(0, 0.16).deplace(z=0.700))
    for k in range(24):
        a, d = A.u(0, 6.28), 0.25 * math.sqrt(A.u())
        t = A.u(0.034, 0.070)
        vif = A.u() < 0.6
        m = A.bloc(t * A.u(1.0, 1.7), t, t * A.u(0.6, 1.0), 0.008, "Terre:seve1" if vif else "Terre:bloc2", bossue=2.0, pas=1.0)
        if not vif:
            m = m.masque(0, 0.10)
        r.append(m.rx(A.u(-35, 35)).ry(A.u(-35, 35)).rz(A.u(0, 360)).deplace(d * math.cos(a), d * math.sin(a), 0.735 - 0.14 * d + A.u(0, 0.034)))
    return Produit(joint(r), [c_cylindre(0, 0, 0, 0.42, 0.5, 0.26), c_cylindre(0, 0, 0.5, 0.28, 0.33, 0.40)], [feu((0, 0, 0.92), 1.1, 7.0, (1.0, 0.42, 0.12), "braise")])


@objet("lumignon_flottant", "Lumignon flottant", "lumière", "Posé sur l'eau pour chaque absent, pendant la fête des marées.",
       ("une goutte de sève dans une coquille", "radeau taillé dans une écaille de mue", "un nom gratté dessous, que personne ne doit lire"),
       ("coquille sur écaille, gardée", "bougie sur feuille, écartée : trop courante"), ("a",), 900, 0.0, recit="fête des marées")
def lumignon(A, v):
    r = [A.ecaille(0.150, "Terre:ecaille2", bombe=-0.10, ep=0.10, lobes=7, segments=20).deplace(z=0.030)]
    r.append(A.tour(galbe([(0.030, 0.020), (0.062, 0.034), (0.078, 0.066), (0.074, 0.088)], 0.014) + [(0.069, 0.086), (0.055, 0.050), (0.0, 0.040)], "Terre:vernis_vert", 16, v=(0.9, 0.1)))
    r.append(A.disque(0.056, "Terre:seve1", 12, bombe=0.030).deplace(z=0.055))
    r.append(A.corde([(0.10, 0.02, 0.035), (0.03, 0.09, 0.055), (-0.06, 0.07, 0.050), (-0.10, -0.01, 0.036)], 0.004, "Etoffe:filin1", 4))
    return Produit(joint(r), [c_cylindre(0, 0, 0, 0.15, 0.09)], [feu((0, 0, 0.12), 0.18, 2.0)])
