"""Ce qui retient les bateaux : bittes, pieux, anneaux, cordages, ancre et chaîne."""
from __future__ import annotations

import math

import numpy as np

from ..catalogue import Produit, c_barre, c_boite, c_cylindre, objet
from ..formes import AO, courbe, joint, unit
from ..pieces import galbe, nervure_section, rond


@objet("bitte_vertebre", "Bitte vertèbre", "amarrage", "Amarrer un navire ; borne visible de loin au bord du quai.",
       ("vertèbre coulée d'un bloc : deux apophyses servent de cornes", "bronze noir au creux, poli par les aussières", "socle de calcaire feuilleté, un coin mangé"),
       ("vertèbre à deux cornes, gardée", "crochet simple en fer, écartée : on la trouve dans tous les ports"), ("nue", "amarree"), 6000, 0.45)
def bitte(A, v):
    z0 = 0.13
    pr = [(0.255, 0.0), (0.268, 0.010), (0.268, 0.034), (0.256, 0.046)] + galbe([(0.205, 0.058), (0.150, 0.098), (0.122, 0.180), (0.113, 0.265), (0.124, 0.350), (0.158, 0.425), (0.182, 0.470), (0.176, 0.512), (0.128, 0.540), (0.0, 0.556)], 0.028)
    r = [A.bloc(0.70, 0.64, z0 + 0.012, 0.022), A.tour(pr, "Metal:fonte_c1", 30, "miroir").deplace(z=z0)]
    for s in (-1, 1):
        p = courbe([(s * 0.085, 0.0, 0.372), (s * 0.170, -0.004, 0.384), (s * 0.262, 0.0, 0.420), (s * 0.318, 0.008, 0.478)], 0.026)
        x = np.linspace(0, 1, len(p))
        r.append(A.tube(p, 0.064 - 0.050 * x + 0.036 * x ** 3, "Metal:fonte_c1", 12, bouts=0.75, haut=(0, 1, 0)).deplace(z=z0))
    p = courbe([(0, 0.075, 0.490), (0, 0.150, 0.545), (0, 0.232, 0.562)], 0.03)
    x = np.linspace(0, 1, len(p))
    r.append(A.tube(p, 0.046 - 0.020 * x, "Metal:fonte_c1", 9, bouts=0.8, haut=(1, 0, 0)).deplace(z=z0))
    col = np.array(pr)                                                              # le col : rayon du bronze à chaque hauteur
    pente = unit(np.array([0.058 - 0.046, 0.256 - 0.205]))                          # la semelle descend vers le dehors : les rivets suivent
    absent = int(A.r.integers(6))
    for k in range(6):
        a = math.radians(60 * k + 30)
        c, s = math.cos(a), math.sin(a)
        d = 0.231
        o = [d * c, d * s, z0 + 0.046 + (0.256 - d) * (0.058 - 0.046) / (0.256 - 0.205)]
        n = [pente[0] * c, pente[0] * s, pente[1]]
        r.append(A.trou(o, n, 0.013) if k == absent and v == "nue" else A.rivet(o, n, 0.0145))
    if v == "amarree":
        c = 0.019
        R = lambda h: np.interp(h - z0, col[6:, 1], col[6:, 0])
        # le nœud que le port sait faire dans le noir : quatre tours, une boucle par-dessus la corne droite, et le bout redescend lover au sol
        q = [(0.118, -0.120, 0.318), (0.196, -0.088, 0.336), (0.258, -0.030, 0.372), (0.268, 0.034, 0.430), (0.232, 0.052, 0.478), (0.196, 0.006, 0.486),
             (0.178, -0.052, 0.440), (0.164, -0.116, 0.350), (0.174, -0.168, 0.215), (0.226, -0.232, 0.075), (0.300, -0.340, 0.004), (0.352, -0.424, -0.092)]
        g = [(0.42, -0.50, -0.112), (0.58, -0.56, -0.112), (0.74, -0.47, -0.112), (0.75, -0.31, -0.112), (0.62, -0.26, -0.108), (0.54, -0.38, -0.080), (0.63, -0.55, -0.078), (0.80, -0.62, -0.110), (0.95, -0.60, -0.112)]
        p, plat = A.enroule(z0 + 0.150, R, c, 3.72, [(x, y, h + z0) for x, y, h in q + g], [(0.30, 0.30, z0 - 0.112), (0.215, 0.300, z0 - 0.080), (0.150, 0.262, z0 + 0.040), (0.128, 0.170, z0 + 0.120)], depart=38, segments=20)
        r.append(A.tube(p, c, "Etoffe:corde1", 9, bouts=True, haut=(0, 0, 1), plat=plat))
    return Produit(joint(r), [c_boite(0, 0, 0, 0.70, 0.64, z0 + 0.05), c_cylindre(0, 0, z0, 0.19, 0.55), c_boite(0, 0, z0 + 0.32, 0.70, 0.11, 0.20)], prises={"aussiere": [0.0, -0.13, z0 + 0.25]})


@objet("pieu_amarrage", "Pieu d'amarrage", "amarrage", "Tenir le bord des pontons ; les barques s'y nouent.",
       ("coiffe d'écaille battue en cuivre contre la pluie", "ligne de marée : vert en bas, gris en haut", "cinq tours de corde jamais défaits, le dernier effiloché"),
       ("pieu coiffé de cuivre, gardée", "pieu nu avec anneau, écartée : rien ne dit Oréa"), ("simple", "grappe"), 4600, 0.60)
def pieu(A, v):
    r, corps = [], []
    if v == "simple":
        t = A.pieu(1.12, 0.145, 0.132, 14, chemin=[(0, 0, -0.35), (0.004, 0.006, 0.4), (0.012, 0.0, 1.12)])
        r += [t, A.ecaille(0.182, "Metal:ecaille_c2", bombe=0.42, ep=0.06, segments=20, lobes=5, creux=0.05).deplace(0.012, 0, 1.115)]
        r.append(A.cerclage(0.139, 0.99, 0.045, "Metal:feuillard_c1", segments=18, angle=200, rivets=2))
        r.append(A.tours(0.56, 0.139, 0.0165, 5, zone="Etoffe:corde2", cotes=8, segments=16, bout=0.26).deplace(0.005, 0.004, 0))
        r += [A.clou([0.137 * math.cos(a), 0.137 * math.sin(a), 0.93], [math.cos(a), math.sin(a), 0], 0.010, "f") for a in (0.4, 2.3, 4.4)]
        corps = [c_cylindre(0, 0, -0.35, 0.16, 1.55)]
    else:       # trois pieux serrés : le duc-d'albe où s'appuient les gros navires
        for k, (h, a) in enumerate(((1.72, 90), (1.42, 210), (1.55, 330))):
            x, y = 0.150 * math.cos(math.radians(a)), 0.150 * math.sin(math.radians(a))
            r.append(A.pieu(h, 0.142, 0.128, 12, chemin=[(1.75 * x, 1.75 * y, -0.35), (1.3 * x, 1.3 * y, 0.5), (x, y, h)]))
            r.append(A.ecaille(0.172, "Metal:ecaille_c2", bombe=0.42, ep=0.06, segments=16, lobes=5).deplace(x, y, h - 0.004))
        sec = lambda z, m=1.0: rond(18, (0.305 - 0.022 * z) * m) * (1 + 0.075 * np.cos(3 * (np.linspace(0, 2 * math.pi, 18, endpoint=False) - math.pi / 2)))[:, None]
        for z, n, zone in ((0.98, 4, "Etoffe:corde1"), (0.44, 3, "Etoffe:corde2")):
            a = np.linspace(0, 2 * math.pi * n, 26 * n)
            R = (0.290 - 0.020 * z) * (1 + 0.085 * np.cos(3 * (a - math.pi / 2))) + 0.018
            p = np.column_stack([R * np.cos(a), R * np.sin(a), z + 0.041 * a / (2 * math.pi)])
            r.append(A.tube(p, 0.020, zone, 8, haut=(0, 0, 1), bouts=True))
        r.append(A.corde([(0.20, -0.24, 1.10), (0.24, -0.29, 0.98), (0.21, -0.27, 0.78), (0.23, -0.29, 0.62)], 0.019, "Etoffe:corde1", 8))
        corps = [c_cylindre(0, 0, -0.35, 0.36, 1.85, 0.30)]
    return Produit(joint(r), corps, prises={"aussiere": [0.0, -0.16, 0.62]})


@objet("glene", "Glène de cordage", "cordages", "Cordage rangé : dit qu'un équipage travaille ici.",
       ("trois torons d'agave de mer, blonds, grisés par le sel", "le bout libre part toujours vers la mer", "lovée dans le sens où marche la bête"),
       ("spirale à plat, couronne jetée et écheveau pendu, gardées", "rouleau de cordage neuf sur touret, écartée pour ce lot"), ("plate", "tas", "goudronnee", "pendue"), 24000, 0.0)
def glene(A, v):
    if v == "plate":
        m = A.glene_plate(0.050, 5.4, 0.0205, cotes=5, queue=0.55, segments=26)
        return Produit(m, [c_cylindre(0, 0, 0, 0.27, 0.042)])
    if v in ("tas", "goudronnee"):
        r = 0.0215 if v == "tas" else 0.0185
        p = A.couronne(0.29 if v == "tas" else 0.25, 7.3 if v == "tas" else 8.2, r)
        m = A.cable(p, r, cotes=5, pas=0.85, bouts=("net", "effiloche"), teinte=0.6 if v == "tas" else 0.0)
        if v == "goudronnee":                                       # chanvre passé au goudron : brun noir, il ne boit plus l'eau
            m = m.masque(AO, 0.30)
        return Produit(m, [c_cylindre(0, 0, 0, 0.32, float(np.quantile(m.v[:, 2], 0.98)))])
    r = [A.crochet(0.13, 0.0065).deplace(0, -0.012, 0.055), A.echeveau(0.52, 0.22, 6, 0.0125, "Etoffe:corde1", 6, 3)]
    return Produit(joint(r), [c_boite(0, -0.03, -0.52, 0.24, 0.09, 0.55)], pendu=True)


@objet("ancre", "Ancre à deux becs", "amarrage", "Ancre au repos contre un mur ou posée au bord du quai.",
       ("deux bras en côtes, jas de bois cerclé de cuivre", "fer noir, rouille aux jointures seulement", "l'anneau est rompu, et tient quand même : l'emblème de la ville"),
       ("ancre à jas de bois et bras en côtes, gardée", "grappin à quatre dents, écartée : confusion avec un outil de pillard"), ("a",), 3500, 0.10)
def ancre(A, v):
    r = []
    verge = np.array([(0, 0, 0.10), (0, 0, 0.60), (0, 0, 1.18)])
    r.append(A.prisme(rond(8, 0.036, 0.030, math.pi / 8), courbe(verge, 0.2), "Metal:tole_f1", np.column_stack([np.linspace(1.25, 0.9, 6)] * 2) if False else None, 0.005))
    for s in (-1, 1):
        p = courbe([(0, 0, 0.075), (s * 0.17, 0, 0.085), (s * 0.34, 0, 0.20), (s * 0.43, 0, 0.40)], 0.05)
        x = np.linspace(0, 1, len(p))
        r.append(A.prisme(nervure_section(0.074, 0.086), p, "Metal:tole_f1", np.column_stack([1.15 - 0.55 * x] * 2), 0.005, haut=(0, 0, 1)))
        bec = [(0, -0.17), (0.060, -0.13), (0.118, -0.02), (0.100, 0.060), (0.0, 0.165), (-0.100, 0.060), (-0.118, -0.02), (-0.060, -0.13)]
        d = unit(p[-1] - p[-3])
        n = unit(np.cross([0, 1, 0], d)) * -s
        r.append(A.plaque(bec, 0.016, "Metal:tole_f1", 0.004).pose(np.column_stack([[0, 1.0, 0], d, np.cross([0, 1.0, 0], d), p[-1] - 0.05 * d - 0.026 * np.cross([0, 1.0, 0], d) * s])))
    r.append(A.prisme(rond(8, 0.034, 0.034, math.pi / 8), [(0, -0.50, 1.00), (0, -0.25, 1.012), (0, 0, 1.018), (0, 0.25, 1.012), (0, 0.50, 1.00)], "equarri", np.column_stack([[0.72, 0.95, 1.15, 0.95, 0.72]] * 2), 0.005, haut=(0, 0, 1)))
    for y in (-0.36, -0.30, -0.10, 0.10, 0.30, 0.36):
        r.append(A.cerclage(0.0355, 0, 0.026, "Metal:feuillard_c1", 0.003, 10, ouvert=0).rx(90).deplace(0, y, 1.0145))
    r.append(A.anneau(0.085, 0.0125, "Metal:jonc_f1", 18, 7, manque=0.05).rz(90).deplace(0, 0, 1.245))
    r.append(A.tours(0.62, 0.034, 0.011, 6, zone="Etoffe:corde2", cotes=6, segments=10, bout=0.16))
    m = joint(r)
    return Produit(m, [c_barre((0, 0, 0.03), (0, 0, 1.3), 0.05), c_boite(0, 0, 0.02, 0.95, 0.20, 0.42), c_barre((0, -0.5, 1.01), (0, 0.5, 1.01), 0.045)])


@objet("chaine_tas", "Tas de chaîne", "amarrage", "Chaîne de mouillage en attente, lourde, qu'on contourne.",
       ("maillons forgés inégaux", "un maillon remplacé par un nœud de corde", "rouille seulement là où l'eau s'arrête"),
       ("chaîne lovée en tas, gardée", "chaîne tendue entre deux bornes, gardée pour les garde-corps"), ("a",), 4200, 0.12)
def chaine_tas(A, v):
    a = np.linspace(0, 2 * math.pi * 3.6, 80)
    R = 0.24 - 0.012 * a / 2 + 0.03 * np.sin(1.7 * a)
    z = 0.022 + 0.030 * a / (2 * math.pi) + 0.008 * np.sin(5 * a)
    p = np.column_stack([R * np.cos(a), R * np.sin(a), z])
    fin = np.array([(0.30, -0.20, 0.055), (0.42, -0.14, 0.022), (0.60, -0.20, 0.020), (0.80, -0.10, 0.020)])
    m = joint([A.chaine(np.concatenate([p[::4][::-1], [(0.27, -0.04, 0.05)], fin[1:]]), 0.112, 0.0105, "Metal:jonc_f1", 5, 3)])
    return Produit(m, [c_cylindre(0, 0, 0, 0.29, 0.14, 0.18)])


@objet("anneau_quai", "Anneau de quai", "amarrage", "Anneau scellé dans la pierre pour les petites barques.",
       ("plaque d'écaille battue, jamais ronde", "anneau rompu", "coulure de vert-de-gris sous la plaque"),
       ("anneau sur écaille, gardée", "organeau à tige, écartée"), ("a",), 900, 0.15)
def anneau_quai(A, v):
    r = [A.ecaille(0.105, "Metal:ecaille_c2", bombe=0.22, ep=0.08, segments=18, lobes=5, dessous=True).rx(90).deplace(0, -0.004, 0.22)]
    r += [A.clou([0.074 * math.cos(a), -0.022, 0.22 + 0.074 * math.sin(a)], [0, -1, 0], 0.009, "c") for a in (0.7, 2.4, 3.9, 5.5)]
    r.append(A.anneau(0.022, 0.0085, "Metal:jonc_c1", 10, 6).rz(90).deplace(0, -0.038, 0.222))
    r.append(A.anneau(0.072, 0.0092, "Metal:jonc_f1", 20, 7, manque=0.045).rx(14).deplace(0, -0.052, 0.150))
    return Produit(joint(r), [c_boite(0, -0.03, 0.06, 0.20, 0.07, 0.27)], pendu=True, prises={"aussiere": [0, -0.06, 0.08]})


@objet("defense_corde", "Défense en corde", "amarrage", "Coussin tressé pendu au quai : il amortit les coques.",
       ("tressée autour d'un cœur de liège", "coiffe de cuivre en écaille", "écrasée du côté où viennent les bateaux"),
       ("poire tressée, gardée", "pneu, écartée : aucun sens ici"), ("a",), 3700, 0.30)
def defense(A, v):
    n, k = 13, 14
    a = np.linspace(0, 2 * math.pi * n, n * k)
    t = np.linspace(0, 1, len(a))
    R = 0.030 + 0.088 * np.sin(math.pi * np.clip(0.06 + 0.90 * t, 0, 1)) ** 0.62
    p = np.column_stack([R * np.cos(a), R * np.sin(a) * np.where(np.sin(a) < 0, 0.84, 1.0), -0.17 - 0.46 * t])
    r = [A.tube(p, 0.0205, "Etoffe:corde2", 8, haut=(0, 0, 1), bouts=True)]
    r.append(A.ecaille(0.078, "Metal:ecaille_c2", bombe=0.55, ep=0.1, segments=14, lobes=5).deplace(z=-0.165))
    r.append(A.corde([(0, 0, -0.12), (0.006, 0, -0.05), (0, 0, 0.0), (-0.01, 0.03, 0.05)], 0.014, "Etoffe:corde1", 7))
    r.append(A.tours(-0.115, 0.010, 0.008, 4, cotes=5, segments=9, bout=0))
    return Produit(joint(r), [c_cylindre(0, 0, -0.66, 0.12, 0.52)], pendu=True)
