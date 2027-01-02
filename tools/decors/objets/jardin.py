"""Le jardin du quai : touffes à poser en instances, et la jardinière de pierre qui les porte.

Le pivot d'une touffe est au niveau de la terre, au milieu. Chaque variante a son âge : des boutons, des fleurs ouvertes,
des fleurs passées et des feuilles de l'an dernier. Le fichier de places (`scenes.jardinieres`) dit où chacune se pose.
"""
from __future__ import annotations

import math

import numpy as np
from scipy.spatial import cKDTree

from ..catalogue import Produit, c_boite, c_cylindre, objet
from ..formes import AO, MOUSSE, joint
from ..pieces import rect
from .. import plantes as P
from .. import terrain as T
from .. import usages
from ..usure import noms_zones, zones
from .vivant import erable

IRIS = {"a": (3, 2, 0.54), "b": (2, 1, 0.48), "c": (3, 1, 0.58), "d": (2, 0, 0.44)}              # éventails, hampes, longueur des feuilles
LIS = {"a": (4, 3, 0.42), "b": (3, 2, 0.38), "c": (4, 2, 0.45), "d": (3, 1, 0.36)}


@objet("touffe_iris", "Iris des marées", "vivant", "Donner la couleur et la hauteur aux plates-bandes du quai.",
       ("éventails de glaives emboîtés, jamais une rosette", "bouton, fleur ouverte et fleur passée sur la même hampe", "une feuille sur dix est cassée par le vent du large"),
       ("fleurs et feuilles en vraie forme, gardées", "cartes à transparence découpée, plates de près et chères avec Nanite"), tuple(IRIS), 16000, 0.0)
def touffe_iris(A, v):
    n, h, L = IRIS[v]
    brins, r, t0 = [], [], A.u(0, 180)
    centres = []
    for k in range(n):
        a = math.radians(t0 + 360 * k / n + A.u(-25, 25))
        d = A.u(0.030, 0.062) if n > 1 else 0.0
        o = np.array([d * math.cos(a), d * math.sin(a), 0.0])
        centres.append((o, math.degrees(a) + 90 + A.u(-30, 30)))
        brins += P.eventail(A, o, centres[-1][1], int(A.r.integers(6, 9)), L * A.u(0.88, 1.06), 0.031)
    r += P.bouquet(A, brins, P.GLAIVE, 0.0, P.VERTES, 4, onde=0.0)
    r += P.bouquet(A, P.vieilles(A, (0, 0, 0), 2 + n // 2, L), P.LANIERE, 22.0, P.PAILLE, 4)
    for k in range(h):
        o, plan = centres[k % n]
        H = L * A.u(1.06, 1.24)
        tete = ("iris_ouverte", A.u(0.80, 1.0), A.u(0.92, 1.06)) if k == 0 or A.u() < 0.6 else ("iris_bouton", 1.0, 1.0)
        bas = A.choix("iris_bouton", "iris_fanee", "iris_ouverte")
        fleurs = [(1.0, 0.0, 0.0, *tete), (A.u(0.70, 0.78), 26, 0.070, bas, A.u(0.62, 0.9), A.u(0.86, 0.98))]
        if A.u() < 0.6:
            fleurs.append((A.u(0.50, 0.60), 24, 0.085, "iris_bouton", A.u(0.7, 1.0), 0.85))
        r.append(P.hampe(A, o + [0, 0, -0.012], H, 0.0052, A.u(3, 11), plan + A.u(-40, 40), "Jardin:tige1", fleurs))
    return Produit(joint(r), [])


@objet("touffe_lis", "Lis des quais", "vivant", "Éclaircir les plates-bandes, du printemps aux premières pluies.",
       ("fontaine de lanières pliées en gouttière", "ocre pâle à gorge brune, la couleur des voiles d'Oréa", "toutes les fleurs cherchent le même soleil"),
       ("lanières qui ploient sous leur propre poids, gardées", "courbes dessinées à la main, trop régulières"), tuple(LIS), 12000, 0.0)
def touffe_lis(A, v):
    n, h, L = LIS[v]
    brins, r, t0 = [], [], A.u(0, 180)
    centres = []
    for k in range(n):
        a = math.radians(t0 + 360 * k / n + A.u(-25, 25))
        d = A.u(0.022, 0.055)
        o = np.array([d * math.cos(a), d * math.sin(a), 0.0])
        centres.append(o)
        brins += P.fontaine(A, o, A.u(0, 180), int(A.r.integers(6, 9)), L * A.u(0.90, 1.08), 0.031)
    r += P.bouquet(A, brins, P.LANIERE, 27.0, P.LANIERES, 5)
    r += P.bouquet(A, P.vieilles(A, (0, 0, 0), 2, L), P.LANIERE, 22.0, P.PAILLE, 4)
    for k in range(h):
        H = L * A.u(0.84, 1.08)
        genre = "lis_ouverte" if k < max(1, h - 1) or A.u() < 0.5 else "lis_fanee"
        fleurs = [(1.0, A.u(14, 38), 0.022, genre, A.u(0.78, 1.0), A.u(0.94, 1.10)), (0.985, A.u(20, 34), 0.040, "lis_bouton", A.u(0.5, 1.0), 0.95)]
        if A.u() < 0.55:
            fleurs.append((0.97, A.u(24, 40), 0.030, A.choix("lis_bouton", "lis_fanee"), A.u(0.45, 0.8), 0.9))
        r.append(P.hampe(A, centres[k % n] + [0, 0, -0.012], H, 0.0042, A.u(2, 10), A.u(0, 360), "Jardin:tige2", fleurs))
    return Produit(joint(r), [])


@objet("touffe_herbe", "Herbe de quai", "vivant", "Pousser où personne ne marche : pied des arbres, des bornes et des murs, joints des pavés.",
       ("des brins de trois longueurs, les plus vieux couchés et blonds", "quelques épis montés, aucun à la même hauteur", "coupée court du côté du passage par les semelles"),
       ("brins en vraie forme, gardés", "cartes à transparence découpée, plates de près et chères avec Nanite"), ("a", "b", "c"), 9000, 0.0)
def touffe_herbe(A, v):
    """`a` : pied d'arbre ou de mur, 25 cm. `b` : plus claire, 16 cm. `c` : un joint de pavés, 7 cm."""
    n, L, R, epis = {"a": (64, 0.25, 0.055, 4), "b": (40, 0.16, 0.040, 2), "c": (26, 0.072, 0.020, 0)}[v]
    brins = []
    for k in range(n):
        q = (k + 0.5) / n                                                  # 0 : le plus vieux, dehors et couché
        cap, d = A.u(0, 360), R * (1 - q) ** 0.6 * A.u(0.5, 1.0)
        long = L * (0.55 + 0.45 * q ** 0.5) * A.u(0.62, 1.12)
        brins.append(((d * math.cos(math.radians(cap)), d * math.sin(math.radians(cap)), -0.006), cap + A.u(-50, 50), 34 + 50 * q ** 0.7 + A.u(-7, 7), A.u(-30, 30), long,
                      A.u(0.0030, 0.0052) * (0.72 if v == "c" else 1.0), A.u(8, 21) * (long / 0.30) ** 2 * (1.25 - 0.5 * q), np.clip(0.12 + 0.95 * q + A.u(-0.25, 0.2), 0, 0.999),
                      (A.u(0.35, 0.7), A.u(0.3, 1.0)) if A.u() < 0.08 else None))
    r = P.bouquet(A, brins, P.BRIN, 20.0, P.HERBES, 3, onde=0.0)
    for _ in range(epis):
        r.append(P.epi(A, (A.u(-0.5, 0.5) * R, A.u(-0.5, 0.5) * R, -0.004), L * A.u(1.15, 1.55), A.u(4, 17), A.u(0, 360)))
    return Produit(joint(r), [])


@objet("touffe_feuilles", "Touffe de feuilles", "vivant", "Remplir les plates-bandes et le pied des murs entre les fleurs.",
       ("les mêmes lanières que les lis, sans fleur", "les bouts jaunissent et se cassent les premiers", "la paille de l'an passé reste au pied"),
       ("touffes de tailles différentes, gardées", "une seule touffe agrandie, dont on reconnaît la silhouette"), ("a", "b", "c"), 9000, 0.0)
def touffe_feuilles(A, v):
    n, L = {"a": (4, 0.38), "b": (3, 0.30), "c": (2, 0.22)}[v]
    brins, t0 = [], A.u(0, 180)
    for k in range(n):
        a = math.radians(t0 + 360 * k / n + A.u(-25, 25))
        d = A.u(0.015, 0.045)
        brins += P.fontaine(A, (d * math.cos(a), d * math.sin(a), 0), A.u(0, 180), int(A.r.integers(6, 9)), L * A.u(0.85, 1.1), 0.029, leve=(46, 84))
    r = P.bouquet(A, brins, P.LANIERE, 27.0, P.LANIERES, 5) + P.bouquet(A, P.vieilles(A, (0, 0, 0), 2, L), P.LANIERE, 22.0, P.PAILLE, 4)
    return Produit(joint(r), [])


# ------------------------------------------------------------------------------------------------- jardinière de pierre
HM, HC, HR, HP, HB = 0.450, 0.115, 0.070, 0.110, 0.130          # hauteurs : mur, couronnement, contremarche, chapeau des angles, bordure
EP, SAILLIE, RESSAUT, BORDURE, JOINT = 0.220, 0.028, 0.015, 0.055, 0.006
JARDINIERES = {"grande": (3.60, 1.50, 0.80, 0.60), "petite": (1.90, 0.95, 0.42, 0.42)}          # longueur, largeur, piliers d'angle


def debite(A, a, b, pas, jeu=0.10) -> np.ndarray:
    """Coupe une longueur en pierres d'environ `pas`, jamais deux pareilles."""
    n = max(1, round((b - a) / pas))
    x = np.linspace(a, b, n + 1)
    x[1:-1] += A.r.uniform(-jeu, jeu, n - 1) if n > 1 else 0.0
    return x


def _mur(A, k, lx, ly, px, py, nord) -> list:
    """Un côté, vu de face (dehors vers −Y) puis tourné : pierres, couronnement, bordure, et la mousse où l'eau s'attarde."""
    L, D, P_ = (lx, ly / 2, px) if k % 2 == 0 else (ly, lx / 2, py)
    a, b, r = -L / 2 + P_, L / 2 - P_, []
    pierre = dict(bossue=1.1, dessus="Jardin:gres1", cotes="Jardin:gres1")
    mur, tete = debite(A, a, b, 0.72), debite(A, a, b, 0.80, 0.14)
    m = joint([A.bloc(x1 - x0 - JOINT, EP, HM - JOINT, 0.010, pas=0.10, **pierre).deplace((x0 + x1) / 2, -D + EP / 2 + A.u(-0.0025, 0.0025), 0) for x0, x1 in zip(mur[:-1], mur[1:])])
    ph = A.u(0, 99)
    def vert(p, n):                                                     # l'eau du couronnement s'échappe par ses joints : sous chacun, une traînée verte
        t = usages.taches(p + [ph, 0, 0], 11 + k, (0.30, 0.10, 0.035))
        q = 0.0
        for x in tete[1:-1]:
            h = np.clip(HM - p[:, 2], 0, 1)
            q = q + 0.50 * np.exp(-((p[:, 0] - x - 0.010 * np.sin(23 * h)) / (0.016 + 0.05 * h)) ** 2) * np.clip(1 - h / 0.34, 0, 1)
        return np.clip(-n[:, 1], 0, 1) * np.clip(q * (0.62 + 0.62 * t + 0.35 * nord), 0, 0.72)
    r.append(usages.empreint(m, MOUSSE, vert, 0.022, 0.07))
    r += [A.bloc(x1 - x0 - JOINT, EP + SAILLIE, HC, 0.012, pas=0.10, dessous=True, **pierre).deplace((x0 + x1) / 2, -D + EP / 2 - SAILLIE / 2, HM + A.u(-0.002, 0.002)) for x0, x1 in zip(tete[:-1], tete[1:])]
    r.append(A.prisme(rect(EP - 0.030, HC - 0.020), [(a, -D + EP / 2, HM + HC / 2), (b, -D + EP / 2, HM + HC / 2)], "Jardin:gres1", haut=(0, 0, 1), teinte=0.2).masque(MOUSSE, 0.55).masque(AO, 0.40))      # le mortier des joints
    e = D + RESSAUT + BORDURE
    l = L / 2 + RESSAUT + BORDURE - (0.0 if k % 2 == 0 else HB)
    pied = debite(A, -l, l, 0.52, 0.05)
    r += [A.bloc(x1 - x0 - 0.004, HB, HB + A.u(-0.002, 0.003), 0.009, pas=0.12, matiere="Jardin:granit1", bossue=0.8).deplace((x0 + x1) / 2, -e + HB / 2 + A.u(-0.003, 0.003), 0) for x0, x1 in zip(pied[:-1], pied[1:])]
    dehors, haut, bas = (0, -1, 0), (0, 0, 1), (0, 0, -1)
    r += [T.mousse_le_long(A, [(a, -D, HM), (b, -D, HM)], bas, dehors, 0.095, dehors, bas, 0.022, 0.012, 0.16 + 0.3 * nord),
          T.mousse_le_long(A, [(a, -D, HB), (b, -D, HB)], haut, dehors, 0.085, dehors, haut, 0.055, 0.014, 0.34 + 0.3 * nord),
          T.mousse_le_long(A, [(-l, -e, 0), (l, -e, 0)], haut, dehors, 0.030, dehors, haut, 0.022, 0.009, -0.10 + 0.3 * nord, haute=False, semis=(60, 0))]
    for x in tete[1:-1]:
        if A.u() < 0.75:
            r.append(T.mousse_le_long(A, [(x, -D + EP - 0.01, HM + HC), (x, -D - SAILLIE + 0.012, HM + HC)], (-1, 0, 0), haut, 0.026, (1, 0, 0), haut, 0.026, 0.008, 0.10 + 0.4 * nord, haute=False))
    for s, x in ((1, a), (-1, b)):                                      # contre le pilier, dans l'angle
        r.append(T.mousse_le_long(A, [(x, -D, HB + 0.01), (x, -D, HM - 0.01)], (s, 0, 0), dehors, 0.040, dehors, (s, 0, 0), RESSAUT, 0.009, 0.05 + 0.4 * nord, haute=False))
    for s in (-1, 1):                                                   # le pilier : même mousse sous son bandeau, et un vrai lit sur la contremarche, où la pluie reste
        x0, x1 = s * (L / 2 + RESSAUT), s * (L / 2 - P_)
        y = -(D + RESSAUT)
        r += [T.mousse_le_long(A, [(x0, y, HM + HC), (x1, y, HM + HC)], haut, dehors, 0.064, dehors, haut, SAILLIE + 0.004, 0.015, 0.62 + 0.3 * nord),
              T.mousse_le_long(A, [(x0, y, HM), (x1, y, HM)], bas, dehors, 0.080, dehors, bas, 0.022, 0.011, 0.05 + 0.3 * nord),
              T.mousse_le_long(A, [(x0, y, HB), (x1, y, HB)], haut, dehors, 0.080, dehors, haut, 0.050, 0.014, 0.36 + 0.3 * nord)]
    return [joint(r).rz(90 * k)]


# ------------------------------------------------------------------------------------------------- pied d'arbre
RD, RB, NB, HAUT, FOND = 0.670, 0.170, 13, 0.205, 0.070          # rayon du dedans, largeur des pierres, leur nombre, hauteur, part enterrée
TERRE = 0.150                                                   # niveau de la terre contre la pierre


def _couronne(m):
    """Enroule une bande droite, le dehors vers −Y, autour du pied d'un arbre."""
    R = RD + RB / 2
    return m.deforme(lambda v: np.column_stack([(R - v[:, 1]) * np.sin(v[:, 0] / R), -(R - v[:, 1]) * np.cos(v[:, 0] / R), v[:, 2]]))


def _verdit(m, f, pas=0.024):
    """Sépare la mousse du reste, puis verdit la pierre autour d'elle : le coussin n'est que le plus épais. `f(points, normales, taches)` : où l'eau passe."""
    verte = (np.array(noms_zones()) == ("Jardin", "mousse1")).all(1)[zones(m)]
    mousses, m = m.garde(np.flatnonzero(verte)), m.garde(np.flatnonzero(~verte))
    pres = cKDTree(mousses.v)
    def vert(p, n):
        t = usages.taches(p, 11, (0.28, 0.10, 0.035))
        q = np.clip(1.3 - 1.6 * np.abs(n[:, 2]), 0, 1) * f(p)
        return np.clip(np.maximum(q, 0.80 * np.exp(-pres.query(p)[0] / 0.030)) * (0.85 + 0.55 * t), 0, 0.72)
    return mousses, usages.empreint(m, MOUSSE, vert, pas, 0.09)


@objet("pied_arbre", "Pied d'arbre bordé de pierre", "vivant", "Donner de la terre aux érables de la rue, et garder les charrettes loin de leur tronc.",
       ("treize pierres cintrées, taillées pour ce cercle", "une racine a soulevé une pierre et l'a couchée vers la rue", "les enfants sautent d'une pierre à l'autre : trois dessus sont polis"),
       ("couronne basse à ras de terre, gardée", "grille de fer au ras du sol, écartée : elle fait ville moderne"), ("a", "b"), 190000, 0.25)
def pied_arbre(A, v):
    """Le tronc passe au milieu : 50 cm de rayon libres au ras de la terre. La bordure descend de 7 cm sous le sol, pour les planches
    comme pour les pavés. La pierre soulevée regarde −Y : on la tourne vers la rue."""
    R, w = RD + RB / 2, RB / 2
    pas, r = 2 * math.pi * R / NB, []
    leve, pierre = {"a": 6, "b": 7}[v], dict(dessus="Jardin:gres1", cotes="Jardin:gres1", dessous=True)
    for k in range(NB):
        H = HAUT + FOND + A.u(-0.007, 0.007)
        m = A.bloc(pas - 0.009, RB + A.u(-0.007, 0.007), H, 0.017, pas=0.06, bossue=1.35, **pierre)
        if k == leve:                                                    # la racine pousse de dessous : la pierre monte et bascule dehors
            m = m.deplace(z=-H / 2).rx(7.0).ry(-3.0).deplace(0, -0.012, H / 2 + 0.030)
        r.append(m.deplace((k - NB / 2 + 0.5) * pas, A.u(-0.005, 0.005), -FOND))
    L, haut, dehors, dedans = NB * pas / 2, (0, 0, 1), (0, -1, 0), (0, 1, 0)
    r += [T.mousse_le_long(A, [(-L, -w, 0), (L, -w, 0)], haut, dehors, 0.058, dehors, haut, 0.030, 0.011, 0.02, semis=(70, 20)),
          T.mousse_le_long(A, [(-L, w, TERRE), (L, w, TERRE)], haut, dedans, 0.046, dedans, haut, 0.060, 0.014, 0.42)]
    for k in range(NB + 1):
        if A.u() < 0.72 and k not in (leve, leve + 1):
            x = (k - NB / 2) * pas
            r.append(T.mousse_le_long(A, [(x, w - 0.006, HAUT), (x, -w + 0.016, HAUT)], (-1, 0, 0), haut, 0.030, (1, 0, 0), haut, 0.030, 0.009, 0.16, haute=False))
    mousses, m = _verdit(_couronne(joint(r)), lambda p: 0.52 * np.exp(-np.clip(p[:, 2], 0, 1) / 0.060))
    sur = lambda k: (R * math.sin((k - NB / 2 + 0.5) * pas / R), -R * math.cos((k - NB / 2 + 0.5) * pas / R), HAUT)
    for k in range(3):                                                   # là où l'on saute : la pierre s'est lissée et a noirci
        m = usages.mains(m, [sur((leve + 3 + 2 * k) % NB)], 0.070, 0.9, graine=6 + k, pas=0.022)
    sol, creuse = T.terre(A, 2 * RD + 0.06, 2 * RD + 0.06, TERRE - 0.012, 0.072, rond=True)
    places = []
    while len(places) < 34:
        a, d = A.u(0, 2 * math.pi), A.u(0.36, RD - 0.03)
        places.append((d * math.cos(a), d * math.sin(a)))
    r = [mousses, m, sol, T.mottes(A, places, creuse)]
    for k in range(9):                                                   # les feuilles de l'arbre, prises contre la pierre du côté abrité
        a, d, sec = A.r.normal(0.9, 0.9), RD - A.u(0.05, 0.16), float(A.r.beta(1.4, 1.5))
        x, y = d * math.cos(a), d * math.sin(a)
        f = erable(A, A.u(0.10, 0.15), A.choix("feuille1", "feuille2", "feuille3"), sec, True).rz(A.u(0, 360)).rx(A.u(-12, 12)).ry(A.u(-12, 12))
        r.append(f.deplace(x, y, float(creuse(x, y)) + 0.004 - min(0.0, float(np.quantile(f.v[:, 2], 0.15)))))
    return Produit(joint(r), [c_cylindre(0, 0, -FOND, RD + RB, HAUT + FOND)])


@objet("jardiniere_pierre", "Jardinière de pierre", "vivant", "Border le ponton et la rue d'une vraie plate-bande ; on s'assoit sur son bord en attendant le bateau.",
       ("quatre piliers d'angle plus hauts, à chapeau épais", "la mousse pousse où l'eau s'attarde : sous le couronnement, sur la contremarche, au pied", "le bord du devant est poli par ceux qui attendent"),
       ("murets de blocs séparés, gardés : chaque joint est un vrai creux", "un seul volume à la pierre peinte, plat dès que le soleil rase"), tuple(JARDINIERES), 320000, 0.25)
def jardiniere_pierre(A, v):
    lx, ly, px, py = JARDINIERES[v]
    r = []
    for k in range(4):
        r += _mur(A, k, lx, ly, px, py, 0.5 if k == 2 else 0.0)
    pierre = dict(bossue=1.2, dessus="Jardin:gres1", cotes="Jardin:gres1")
    for sx in (-1, 1):
        for sy in (-1, 1):
            def pose(debord, h, z, arete, **q):
                l, w = px + RESSAUT + debord, py + RESSAUT + debord
                return A.bloc(l, w, h, arete, pas=0.10, **pierre, **q).deplace(sx * (lx / 2 - px + l / 2), sy * (ly / 2 - py + w / 2), z)
            r += [pose(0.0, HM - JOINT, 0.0, 0.011), pose(SAILLIE, HC, HM, 0.012, dessous=True),
                  pose(0.0, HR, HM + HC, 0.006, eclats=0).masque(MOUSSE, 0.42), pose(SAILLIE, HP, HM + HC + HR, 0.014, dessous=True)]
    r.append(A.plaque(rect(lx - 0.030, ly - 0.030), HM - 0.012, "Jardin:gres1", 0.004, teinte=0.2).deplace(z=(HM - 0.012) / 2).masque(MOUSSE, 0.60).masque(AO, 0.35))                                                                      # le mortier, au fond des joints
    def eau(p):
        z = p[:, 2]
        return np.where(z < HM + 0.002, 0.40 * np.exp(-np.clip(HM - z, 0, 1) / 0.050) + 0.46 * np.exp(-np.clip(z - HB, 0, 1) / 0.070), 0.40 * np.exp(-np.abs(z - HM - HC) / 0.055))
    mousses, m = _verdit(joint(r), eau)
    bord = -ly / 2 - SAILLIE + 0.030
    m = usages.mains(m, [(-0.16 * lx, bord, HM + HC), (0.15 * lx, bord, HM + HC)], 0.115, 0.85, graine=4, pas=0.028)
    # la terre : bombée au milieu, tassée contre la pierre, des mottes, ce qui est tombé des fleurs
    tx, ty = lx - 2 * EP + 0.010, ly - 2 * EP + 0.010
    sol, haut = T.terre(A, tx, ty, HM + 0.052, 0.080)
    libre = lambda x, y: abs(x) > lx / 2 - px - 0.02 and abs(y) > ly / 2 - py - 0.02                     # sous un pilier
    q = [(A.u(-0.5, 0.5) * (tx - 0.03), A.u(-0.5, 0.5) * (ty - 0.03)) for _ in range(round(46 * tx * ty))]
    r = [m, mousses, sol, T.mottes(A, [o for o in q if not libre(*o)], haut)]
    for k in range(round(9 * lx)):                                                                       # pétales tombés : la plupart sur la terre, quelques-uns sur la pierre
        zone, L, l = A.choix(("Jardin:tepale1", 0.046, 0.019), ("Jardin:petale1", 0.040, 0.030), ("Jardin:sepale1", 0.050, 0.038), ("Jardin:fane1", 0.044, 0.022))
        x, y = A.u(-0.5, 0.5) * (tx - 0.08), A.u(-0.5, 0.5) * (ty - 0.08)
        z = None
        if k % 4 == 0 and abs(x) < lx / 2 - px - 0.05:
            y, z = -ly / 2 + A.u(0.0, EP - 0.03), HM + HC + 0.0015
        elif libre(x, y):
            continue
        c, d = A.u(4, 16), A.u(6, 30)
        f = P.petale(A, zone, L * A.u(0.85, 1.1), l, lambda u: 92 - c + d * u, P.TEPALE, cuve=A.u(0.1, 0.5), rangs=7, colonnes=5)
        r.append(f.deplace(-L / 2, 0, 0).rz(A.u(0, 360)).deplace(x, y, float(haut(x, y)) + 0.003 if z is None else z))
    corps = [c_boite(0, 0, 0, tx, ty, HM + 0.085)]
    for s in (-1, 1):
        corps += [c_boite(0, s * (ly / 2 - EP / 2 + SAILLIE / 2), 0, lx, EP + SAILLIE, HM + HC), c_boite(s * (lx / 2 - EP / 2 + SAILLIE / 2), 0, 0, EP + SAILLIE, ly, HM + HC)]
        corps += [c_boite(s * (lx / 2 - px / 2 + 0.02), t * (ly / 2 - py / 2 + 0.02), 0, px + 0.045, py + 0.045, HM + HC + HR + HP) for t in (-1, 1)]
    return Produit(joint(r), corps)
