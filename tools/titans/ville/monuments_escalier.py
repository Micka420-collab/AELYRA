"""Le grand escalier d'Ostrelle, et les deux rampes des caravanes. Tous deux montent de douze mètres vers +Y.

L'escalier : soixante-dix marches de 0,40 m, deux paliers de 0,60 m. Leur ligne de nez reste à six centimètres d'une pente droite : on le
gravit comme une rampe. Au milieu descend une chaîne d'eau, une file de queues de pierre où l'eau saute de l'une à l'autre, entre
des lavandes ; elle ne dépasse pas des marches, on marche dessus. De chaque côté, un os long de trente mètres sert de main courante :
il sort d'une grande queue enroulée, une goutte d'ambre dans l'œil, et finit en crosse au bord de la terrasse.

La rampe : du pavé, deux filets de laiton pour les roues, des chevrons de pierre pour les sabots, des bornes pour protéger les murs.
"""
from __future__ import annotations

import math

import numpy as np

from ..commun import kit
from ..commun.forge import TAU, Forge, lineaire
from ..commun.kit import CARRE, FACADE, baie, case
from .monuments_outils import (BLEU, BRONZE, IVOIRE, NUIT, OS_FIL, Os, claveaux, collier, coquille, cycle, embrasure, fanal, finir, grande_lanterne, limon,
                               ossature, pierres, raser, volute)
from .monuments_terrasse import CLAIR, SOCLE, _lignes, vague_de_pierre

H = 12.0
# --- l'escalier
LARGE, LONG = 14.0, 28.0
N, GIRON, PALIER, SUR_PALIER = 70, 0.40, 0.60, (24, 47)       # marches, giron, profondeur des paliers, marches qui en portent un
PAS = H / N
Y = np.concatenate([[0.0], np.cumsum([PALIER if k in SUR_PALIER else GIRON for k in range(1, N)])])      # le pied de chaque contremarche
Z = PAS * np.arange(1, N + 1)                                 # le dessus de chaque marche
JOUR = 0.66                                                   # demi-largeur de la chaîne d'eau
MURET = 6.80                                                  # l'axe des garde-corps
# --- la rampe
R_LARGE, R_LONG, R_MURET = 7.0, 32.0, 3.30


def nez(y):
    """La hauteur de la ligne de nez de l'escalier à la distance y."""
    return np.interp(y, Y, Z)


def pente(y):
    """Le plan de la rampe."""
    return np.clip(np.asarray(y, float), 0, R_LONG) * H / R_LONG


# ================================================================================================ les marches
def _marches(f: Forge, hasard):
    """Chaque marche est faite de dalles ; le milieu de chaque volée est creusé par les pas. L'angle rentrant garde de l'ombre."""
    if f.detail >= 3:
        f.matiere("calcaire_lisse", "#A79F92")
        for a, b in ((-6.62, -JOUR), (JOUR, 6.62)):
            f.polygone([(a, 0.0, 0.0), (b, 0.0, 0.0), (b, LONG, H), (a, LONG, H)])
        f.matiere("calcaire_lisse", "#5F8684")
        f.polygone([(-JOUR, 0.0, 0.0), (JOUR, 0.0, 0.0), (JOUR, LONG, H), (-JOUR, LONG, H)])
        return
    saut = 2 if f.detail == 2 else 1
    m = cycle(f, 5, 2, 1)
    b = 0.022 if f.detail == 0 else 0.0
    creux = lambda x: -0.024 * np.exp(-((np.abs(x) - 3.5) / 1.5) ** 2) if f.detail < 2 else 0 * x
    tons = np.array([lineaire(c) for c in ("#FFFFFF", "#F1EADC", "#E8E3DA", "#DADDDF", "#F6EFE2")])
    P, No, T, K = [], [], [], []
    gauche, droite = [], []
    for k in range(0, N, saut):
        z0, z1, y0 = Z[k] - PAS, Z[min(N - 1, k + saut - 1)], Y[k]
        y1 = Y[k + saut] if k + saut < N else LONG + 0.05      # la dernière touche les dalles de la terrasse, posées cinq centimètres en retrait
        for a, c in ((-6.62, -JOUR), (JOUR, 6.62)):
            x = np.linspace(a, c, m + 1)
            if m > 1:
                x[1:-1] += hasard.uniform(-0.30, 0.30, m - 1)
            u, w = x[:-1], x[1:]
            e0, e1 = creux(u), creux(w)
            t = tons[hasard.integers(0, len(tons), m)] * hasard.uniform(0.88, 1.0, (m, 1))
            d = hasard.uniform(0, 3, (m, 2))
            pas_ = (0.86 + 0.14 * np.exp(-((np.abs(u + w) / 2 - 3.5) / 1.6) ** 2))[:, None]      # plus clair là où l'on marche
            ici = lambda y, z, e: np.column_stack([np.where(e, w, u), np.full(m, y), np.full(m, z) + np.where(e, e1, e0)])
            o, l = np.zeros(m, bool), np.ones(m, bool)
            def quad(ya, za, yb, zb, na, nb, sa, sb, plat):
                P.append(np.stack([ici(ya, za, o), ici(ya, za, l), ici(yb, zb, l), ici(yb, zb, o)], 1))
                No.append(np.broadcast_to(np.array([na, na, nb, nb], float), (m, 4, 3)))
                v0, v1 = (ya, yb) if plat else (za, zb)
                T.append(np.stack([np.column_stack([u, 0 * u + v0]), np.column_stack([w, 0 * u + v0]), np.column_stack([w, 0 * u + v1]), np.column_stack([u, 0 * u + v1])], 1) + d[:, None])
                K.append(np.stack([t * pas_ * sa, t * pas_ * sa, t * pas_ * sb, t * pas_ * sb], 1))
            av, ht = (0, -1.0, 0), (0, 0, 1.0)
            if f.detail < 2:
                # Le creux de deux marches voisines n'a pas les mêmes joints : la contremarche descend de trois centimètres
                # derrière la marche du dessous, sinon une fente de quelques millimètres laisse voir la lumière du dedans.
                quad(y0, z0 - (0.03 if k else 0.0), y0, z1 - b, av, av, 0.62, 0.92, False)
                if b:
                    quad(y0, z1 - b, y0 + b, z1, av, ht, 0.98, 1.0, False)
                quad(y0 + b, z1, y1, z1, ht, ht, 1.0, 0.68, True)
            else:
                quad(y0, z0, y0, z1, av, av, 0.50, 0.72, False)
                quad(y0, z1, y1, z1, ht, ht, 0.92, 0.70, True)
    f.matiere("calcaire_lisse")
    f.poser(np.concatenate(P), np.concatenate(No), np.concatenate(T), teinte=np.concatenate(K))


# ================================================================================================ la chaîne d'eau
def _chaine(f: Forge, hasard):
    """Trente-cinq vasques en file. L'eau dort dans l'une, passe une lèvre que tiennent deux queues de pierre, saute dans la suivante ;
    des lavandes dans les angles. En bas, une vasque ronde au ras du pavé, et sa grille."""
    if f.detail >= 3:
        return
    y = np.array([0.0, *[v for k in SUR_PALIER for v in (Y[k - 1], Y[k])], LONG])
    q = nez(y)
    if f.detail < 2:                                          # en tronçons : la patine se pose sommet par sommet
        y = np.sort(np.concatenate([y, np.arange(1.6, LONG - 1, 1.6)]))
        q = nez(y)
    # Les deux bordures : trois faces chacune, elles descendent jusque sous l'eau.
    f.matiere("calcaire_lisse", "#E6E1D6")
    for s in (-1, 1):
        a, b = s * (JOUR + 0.025), s * (JOUR - 0.125)          # dehors, dedans
        pose = lambda *p: f.polygone(p if s > 0 else p[::-1])
        for y0, y1, z0, z1 in zip(y[:-1], y[1:], q[:-1], q[1:]):
            pose((a, y0, max(0, z0 - 0.20)), (a, y1, z1 - 0.20), (a, y1, z1 + 0.035), (a, y0, z0 + 0.035))
            pose((b, y0, z0 + 0.035), (a, y0, z0 + 0.035), (a, y1, z1 + 0.035), (b, y1, z1 + 0.035))
            pose((b, y1, z1 - 0.52), (b, y0, max(0, z0 - 0.52)), (b, y0, z0 + 0.035), (b, y1, z1 + 0.035))
        pose((b, 0, 0), (a, 0, 0), (a, 0, q[0] + 0.035), (b, 0, q[0] + 0.035))
    j = JOUR - 0.12
    if f.detail == 2:
        f.matiere("calcaire_lisse", "#5F8684")
        for y0, y1, z0, z1 in zip(y[:-1], y[1:], q[:-1], q[1:]):
            f.polygone([(-j, y0, z0 - 0.12), (j, y0, z0 - 0.12), (j, y1, z1 - 0.12), (-j, y1, z1 - 0.12)])
        return
    n = 35
    pas = (LONG - 0.36) / n
    ys = 0.34 + pas * np.arange(n + 1)
    zs = nez(ys) - 0.05
    zs[-1] = H - 0.03
    bas = np.concatenate([[0.0], zs[:-1] - 0.05])              # le fond de la vasque qui reçoit chaque chute
    # Le lit : une contremarche, une lèvre, un fond, et ainsi de suite.
    f.matiere("calcaire_lisse", "#8F9A84")
    for k in range(n + 1):
        profil = [(ys[k] - 0.03, bas[k]), (ys[k], zs[k])]
        if k < n:
            profil += [(ys[k] + 0.08, zs[k]), (ys[k] + 0.13, zs[k] - 0.05), (ys[k + 1] - 0.03, zs[k] - 0.05)] if f.detail == 0 else [(ys[k + 1] - 0.03, zs[k] - 0.05)]
        else:
            profil += [(LONG, zs[k])]
        for (ya, za), (yb, zb) in zip(profil[:-1], profil[1:]):
            f.polygone([(-j, ya, za), (j, ya, za), (j, yb, zb), (-j, yb, zb)])
    incl = math.atan(H / LONG)
    c, s_ = math.cos(incl), math.sin(incl)
    plan = np.array([[1.0, 0, 0], [0, c, -s_], [0, s_, c]])     # x, le long de la pente, sa normale
    # Une queue, modelée une fois : elle naît au bord de son dé, et la spire vient tenir la lèvre.
    mm = cycle(f, 10, 4)
    t = np.linspace(0, 1, mm)
    a = np.radians(200 - 400 * t)
    r = 0.165 * (1 - 0.70 * t)
    forme = np.vstack([[(0.146, -0.12)], np.column_stack([-0.02 + r * np.cos(math.pi - a), r * np.sin(math.pi - a)])])
    ray = np.interp(np.linspace(0, 1, len(forme)), (0, 0.15, 0.7, 1), (0.046, 0.062, 0.050, 0.030))
    section = [(-1, -1), (1, -1), (0.85, 0.35), (0, 1), (-0.85, 0.35)] if f.detail == 0 else [(-1, -1), (1, -1), (0, 1)]
    for k in range(n):
        for cote in (-1, 1):
            f.matiere("calcaire_lisse", ("#FFFFFF", "#F1EADC", "#E4DFD4")[int(hasard.integers(3))])
            p = np.column_stack([cote * (0.40 + forme[:, 0]), forme[:, 1], 0 * forme[:, 0]])
            f.tube(p @ plan.T + (0, ys[k] + 0.03, zs[k] + 0.045), np.stack([ray, ray * 0.9], 1), section=section if cote > 0 else [(-x, v) for x, v in section[::-1]], haut=plan[:, 2], seuil=70, bouts=f.detail == 0)
            if f.detail == 0 and k:                            # le dé sous la spire, les pieds dans l'eau
                f.boite((cote * 0.385, ys[k] - 0.05, (zs[k] + bas[k]) / 2), (0.31, 0.22, zs[k] - bas[k] + 0.03), 0, sans=("+y", "-z"))
        if f.detail == 0 or k % 2 == 0:
            nom = ("lavande", "fleur_violette", "herbe_a", "fleur_blanche", "lavande", "fougere")[int(hasard.integers(6))]
            cote, z = (1 if k % 2 else -1), zs[k] - 0.02
            kit.touffe(f, nom, (cote * hasard.uniform(0.39, 0.43), ys[k] + pas * 0.52, z), hasard.uniform(0.34, 0.46), hasard.uniform(0.30, 0.44), 2)
            if f.detail == 0 and hasard.random() < 0.55:
                kit.touffe(f, "herbe_a", (-cote * 0.48, ys[k] + pas * hasard.uniform(0.35, 0.6), z), 0.30, 0.24, 1)
    # L'eau : claire et mince sur la lèvre et dans la chute, plus sombre où elle dort.
    for k in range(n + 1):
        y0, z0, fond = ys[k], zs[k] + 0.014, (zs[k - 1] + 0.014 if k else 0.030)
        chute = [(y0 - 0.15, fond, 0.25), (y0 - 0.12, fond + (z0 - fond) * 0.60, 0.185), (y0 - 0.05, z0 - 0.012, 0.175), (y0 + 0.10, z0, 0.185)] if f.detail == 0 else [(y0 - 0.12, fond, 0.21), (y0, z0, 0.19)]
        f.matiere("eau")
        for (ya, za, la), (yb, zb, lb) in zip(chute[:-1], chute[1:]):
            f.polygone([(-la, ya, za), (la, ya, za), (lb, yb, zb), (-lb, yb, zb)])
        if k < n:
            f.matiere("eau", "#A8B4B0")
            f.polygone([(-j, y0 + 0.10, z0), (j, y0 + 0.10, z0), (j, ys[k + 1] - 0.03, z0), (-j, ys[k + 1] - 0.03, z0)])
    # La vasque du pied, au ras du pavé.
    f.matiere("calcaire_lisse", "#E6E1D6")
    m = cycle(f, 20, 10)
    f.tour([(0.70, 0.0), (0.68, 0.05), (0.58, 0.055), (0.55, 0.012)], m, (0, -0.42, 0), seuil=40)
    f.matiere("eau", "#C4CCC8")
    f.tour([(0.56, 0.028), (0.0, 0.028)], m, (0, -0.42, 0))
    if f.detail == 0:
        f.matiere("laiton", "#8E7455")
        for r in (0.13, 0.23, 0.33):
            f.tube([(r * math.cos(v), -0.50 + r * math.sin(v), 0.036) for v in np.linspace(0, TAU, 17)], 0.016, 4, bouts=False)
        for v in np.arange(4) * TAU / 8:
            f.poutre((0.33 * math.cos(v), -0.50 + 0.33 * math.sin(v), 0.034), (-0.33 * math.cos(v), -0.50 - 0.33 * math.sin(v), 0.034), 0.024, 0.014, 0)
    # La source : une dalle posée au ras de la terrasse, l'eau sort de dessous.
    f.matiere("calcaire_lisse", "#F1EADC")
    f.boite((0, LONG - 0.13, H + 0.012), (2 * JOUR + 0.05, 0.24, 0.07), 0.015 if f.detail == 0 else 0, sans=("-z",))


# ================================================================================================ l'os qui sert de main courante
OEIL = (0.10, 1.10)                                            # le centre de la queue du pied, en (y, z)


def main_courante(s):
    """L'os du garde-corps, du côté s : une spirale au pied, trente mètres de pente, une crosse en haut."""
    t = np.linspace(0, 1, 17)
    a = np.radians(90 + 360 * 1.62 * (1 - t))
    q = 0.14 + 0.80 * t ** 0.92
    pied = [(OEIL[0] + r * math.cos(b), OEIL[1] + r * math.sin(b)) for r, b in zip(q, a)]
    cours = [(1.05, 1.98), (2.05, 2.06), (3.2, 2.44)] + [(y, float(nez(y)) + 0.93) for y in np.arange(4.6, 26.2, 2.4)]
    b = np.radians(np.linspace(-66, 262, 9))
    haut = [(27.42 + 0.42 * (1 - 0.055 * k) * math.cos(x), 13.62 + 0.46 * (1 - 0.055 * k) * math.sin(x)) for k, x in enumerate(b)]
    p = pied + cours + [(26.75, 12.62)] + haut
    r = np.concatenate([np.interp(t, (0, 0.25, 0.7, 1), (0.045, 0.12, 0.20, 0.225)), [0.22, 0.205, 0.195], np.full(len(cours) - 3, 0.175), [0.165], np.linspace(0.155, 0.035, 9)])
    return Os([(s * MURET, y, z) for y, z in p], r, r * 0.94, 0, cap=(1.0, 0, 0), n=420, stries=0.11, gorge=0.10,
              noeuds=((0.21, 0.10, 0.5), (0.36, 0.13, 0.6), (0.52, 0.12, 0.6), (0.70, 0.13, 0.6), (0.86, 0.12, 0.5)))


def _garde_corps(f: Forge, hasard, s):
    o = main_courante(s)
    k = 5.9 / o.s[-1]                                          # la part de la spirale du pied
    t = {0: np.concatenate([np.linspace(0, k, 27)[:-1], np.linspace(k, 0.915, 38)[:-1], np.linspace(0.915, 1, 15)]),
         1: np.concatenate([np.linspace(0, k, 14)[:-1], np.linspace(k, 0.915, 16)[:-1], np.linspace(0.915, 1, 8)]),
         2: np.concatenate([np.linspace(0, k, 10)[:-1], [k, k + 0.035, k + 0.08], np.linspace(k + 0.08, 0.915, 5)[1:-1], np.linspace(0.915, 1, 5)])}.get(f.detail, np.concatenate([np.linspace(0, k, 11)[:-1], [k, k + 0.06, 0.915, 0.935, 0.952, 0.968, 0.984, 1.0]]))
    ossature(f, [o], [(t, cycle(f, 10, 7, 4, 3))], k=0)
    for q in (0.20, 0.44, 0.68):
        collier(f, o, q, 0.20, 0.035, 10, BRONZE)
    f.matiere("ambre")
    f.tour([(0, -0.10), (0.09, -0.04), (0.10, 0.03), (0.05, 0.11), (0, 0.17)] if f.detail < 2 else [(0, -0.1), (0.1, 0), (0, 0.16)], cycle(f, 8, 8), (s * MURET, OEIL[0] + 0.01, OEIL[1]))
    f.prise(f"Lumiere_Oeil_{1 if s < 0 else 2}", (s * (MURET - 0.3), OEIL[0], OEIL[1]))
    # Une main courante de laiton, plus basse, pour ceux qui montent en tenant quelque chose.
    if f.detail < 2:
        f.matiere("laiton", "#C39C66")
        yy = np.array([1.95, *[v for q in SUR_PALIER for v in (Y[q - 1], Y[q])], 27.2])
        q = np.column_stack([0 * yy + s * (MURET - 0.33), yy, nez(yy) + 0.80])
        q = np.vstack([q[:1] + (s * 0.13, -0.10, -0.16), q, q[-1:] + (s * 0.13, 0.10, -0.12)])
        f.tube(q, 0.030, cycle(f, 6, 6), bouts=False)
        if f.detail == 0:
            for v in np.arange(3.0, 27.0, 2.4):
                z = float(nez(v))
                f.tube([(s * (MURET - 0.12), v, z + 0.66), (s * (MURET - 0.30), v, z + 0.66), (s * (MURET - 0.33), v, z + 0.79)], 0.016, 4, bouts=False)
    # Le sabot de pierre sous la spirale, le socle rampant.
    f.matiere("calcaire_lisse", "#E6E1D6")
    f.boite((s * MURET, 0.10, 0.10), (0.44, 1.30, 0.20), 0.03, sans=("-z",))
    y = np.array([0.55, *[v for q in SUR_PALIER for v in (Y[q - 1], Y[q])], LONG - 0.01])
    if f.detail < 3:
        f.matiere("calcaire_lisse", "#EFE9DD")
        limon(f, np.column_stack([0 * y + s * MURET, y, nez(y) - 0.07]), 0.20, 0.225)
    else:
        f.matiere("calcaire_lisse", "#CFC7B8")
        limon(f, np.array([(s * MURET, 1.0, nez(1.0) + 0.27), (s * MURET, LONG, H + 0.37)]), 0.14, 0.58)
    # Des dés, portant les lanternes : au-dessus du pied, à chaque palier, et en haut.
    des = (1.62, Y[SUR_PALIER[0] - 1] + 0.30, Y[SUR_PALIER[1] - 1] + 0.30, 27.55)
    for j, yy in enumerate(des):
        z, dernier = float(nez(yy)), j == 3
        ha = 1.30 if not dernier else 1.0
        if f.detail < 3:
            f.matiere("calcaire_lisse", IVOIRE)
            f.boite((s * MURET, yy, z - 0.30 + (ha + 0.30) / 2), (0.42, 0.50, ha + 0.30), 0.03, sans=("-z",))
            f.boite((s * MURET, yy, z + ha + 0.05), (0.50, 0.58, 0.10), 0.025)
        if dernier:
            continue
        if f.detail < 2:
            f.matiere("laiton", BRONZE)
            f.tour([(0.13, 0), (0.13, 0.03), (0.05, 0.07), (0.035, 0.30), (0.09, 0.36)], cycle(f, 8, 8), (s * MURET, yy, z + ha + 0.10))
        fanal(f, (s * MURET, yy, z + ha + 0.44), 0.86)
    # La maille du parapet monte avec les marches : des vagues, penchées comme la pente.
    if f.detail >= 2:
        if f.detail == 2:
            f.matiere("calcaire_lisse", "#B9B1A2")
            for a, b in zip((*des[:3],), (*des[1:],)):
                n = 6
                for i in range(n):
                    c = a + (b - a) * (i + 0.5) / n
                    f.tube([(s * MURET, c - 0.35, nez(c - 0.35) + 0.12), (s * MURET, c + 0.15, nez(c + 0.15) + 0.80)], 0.07, 3, bouts=False)
        return
    def incliner(p):
        return np.column_stack([s * MURET - p[:, 1], p[:, 0], p[:, 2] + nez(p[:, 0])])
    for a, b in zip(des[:-1], des[1:]):
        a, b = a + 0.27, b - 0.27
        n = round((b - a) / 1.12)
        l = (b - a) / n
        with f.courbe(incliner):
            for i in range(n):
                vague_de_pierre(f, a + l * (i + 0.5), 0.15, l, 0.66, 1, "calcaire_lisse", ("#FFFFFF", "#F1E9DA", "#E8E2D6")[int(hasard.integers(3))])


# ================================================================================================ les flancs
def flanc(f: Forge, hasard, ligne, longueur, arcs, contenu, lits=True, sous=0.34, fond=0.20, miroir=False, lobe=(0.44, 0.82), grains=4):
    """Le mur sous une volée, vu de la ville basse : dans un repère où X suit la pente, dehors vers -Y. `ligne(x)` : le dessus.
    Il reprend les hauteurs du mur de la terrasse : deux rangs de pierre bleue, l'ivoire, les lits du Titan à la même altitude."""
    haut = lambda x: float(ligne(x)) - sous
    sur = lambda z: float(np.interp(z, [haut(v) for v in np.linspace(0, longueur, 60)], np.linspace(0, longueur, 60)))     # où le dessus atteint z
    n = cycle(f, 10, 6, 4, 3)
    formes = [np.array(baie(l, h, 1.0, n)) + (x, SOCLE) for x, l, h in arcs]
    # Le retour contre le mur de la terrasse : il ferme l'angle rentrant, où l'on verrait le jour.
    f.matiere(*(("calcaire_taille", CLAIR) if f.detail < 2 else ("calcaire_lisse", "#D5CCB9")))
    e = longueur - 0.015
    f.polygone([(e, fond + 0.01, 0), (e, -0.06, 0), (e, -0.06, haut(longueur) + 0.1), (e, fond + 0.01, haut(longueur) + 0.1)])
    if f.detail >= 2:
        f.matiere("calcaire_lisse", "#D5CCB9")
        f.polygone([(0.3, fond, 0), (longueur, fond, 0), (longueur, fond, haut(longueur) + 0.10), (sur(0.05), fond, 0.15)])     # il monte un peu dans le muret
        f.matiere("calcaire_lisse", "#8C9AAA")
        a = sur(SOCLE)
        f.polygone([(a, 0.02, 0), (longueur, 0.02, 0), (longueur, 0.02, SOCLE), (a + 0.1, 0.02, SOCLE)])
        if lits:
            f.matiere("calcaire_lisse", "#B3A995")
            f.polygone([(sur(6.75) + 0.6, fond - 0.12, 6.75), (longueur, fond - 0.12, 6.75), (longueur, fond - 0.05, 9.0), (sur(9.0) + 0.6, fond - 0.05, 9.0)])
        for c, quoi in zip(formes, contenu):
            m, t = ("verre_chaud", "#C9A878") if quoi == "vitre" else ("calcaire_lisse", "#8F877A")
            f.matiere(m, t)
            f.prisme(c, -fond, -fond + 0.02, base=FACADE, sans=("bas", "cotes"))
        return
    f.matiere("calcaire_taille", CLAIR)
    f.prisme([(0.5, 0.0), (longueur, 0.0), (longueur, haut(longueur) + 0.2), (sur(0.02), 0.05)], -fond - 0.01, -fond, base=FACADE, trous=formes, sans=("bas", "cotes"))
    # Deux rangs de pierre bleue, coupés par la pente.
    for z0, z1, av, long, t in ((0.0, 0.62, 0.0, 1.4, (NUIT, "#74869C", BLEU)), (0.62, 1.12, -0.07, 1.1, (BLEU, NUIT, "#A9B6C4"))):
        a = sur(z1) + 0.10
        if f.detail == 0:
            pierres(f, hasard, a, longueur, z0, z1, av, long, t, 0.04, 0.02, 0.026, fond=fond)
        else:
            f.matiere("calcaire_taille", "#8596AB")
            f.boite(((a + longueur) / 2, fond / 2 - av / 2, (z0 + z1) / 2), (longueur - a, fond + av, z1 - z0), sans=("+y", "-z"))
    a = sur(1.24) + 0.10
    f.matiere("calcaire_lisse", "#D9D8D2")
    f.boite(((a + longueur) / 2, 0.08, 1.18), (longueur - a, 0.26, 0.12), 0.025, sans=("+y",))
    # Le bandeau qui souligne la pente.
    f.matiere("calcaire_lisse", "#E4DCCB")
    x = np.array([sur(0.10), longueur])
    f.tube(np.column_stack([x, 0 * x + fond - 0.03, [haut(v) - 0.05 for v in x]]), [(0.10, 0.09)] * 2, section=CARRE, haut=(0, 0, 1), bouts=False)
    if lits:
        for k, (long, clair) in enumerate(((2.3, "#FFFFFF"), (1.7, "#EDEFEE"), (2.1, "#FFFDF8"), (1.6, "#E8EAE8"))):
            z = (6.75, 7.38, 7.94, 8.52, 9.0)
            onde = lambda v: 0.10 * np.sin(v * 0.9 + 0.4)
            bas_ = lambda v, z=z[k]: z + onde(v)
            haut_ = lambda v, z=z[k + 1]: np.minimum(z + onde(v), ligne(v) - sous - 0.13)      # la volée les tranche en biseau
            a = sur(z[k] + 0.32)
            if longueur - a > 0.8:
                coquille(f, hasard, bas_, haut_, a, longueur, fond - (0.02, 0.0, 0.01, 0.0)[k], 0.05, (0.12, 0.20), lobe=lobe, clair=clair, grains=grains, long=long)
    for (x, l, h), c, quoi in zip(arcs, formes, contenu):
        embrasure(f, c, fond + 0.50, "calcaire_taille", "#B9B4A8", 0.85, avant=fond)
        if f.detail == 0:
            with f.repere((x, fond, SOCLE)):
                claveaux(f, l, h, 1.0, 7, 0.34, 0.07, 0.18, dent=0.06)
        else:
            f.matiere("calcaire_taille", BLEU)
            f.prisme(np.array(baie(l + 0.62, h + 0.31, 1.0, n)) + (x, SOCLE), -fond, -fond + 0.09, base=FACADE, trous=[c], sans=("bas",))
        y = fond + 0.50
        if quoi == "vitre":
            f.matiere("verre_chaud", "#FFE2B8")
            f.prisme(c, -y - 0.01, -y, base=FACADE, sans=("bas", "cotes"))
            f.prise(f"Lumiere_Flanc_{sum(k.startswith('Lumiere_Flanc') for k in f.prises)}", (x, -0.4, SOCLE + h * 0.5))
            if f.detail == 0:
                f.matiere("laiton", "#6E5844")
                for q in np.linspace(-0.5, 0.5, 5)[1:-1]:
                    zz = h - l / 2 + math.sqrt(max(0.0, (l / 2) ** 2 - (q * l) ** 2))
                    f.boite((x + q * l, y - 0.04, SOCLE + zz / 2), (0.05, 0.05, zz), 0, sans=("+y", "+z", "-z"))
                for q in (0.30, 0.62):
                    f.boite((x, y - 0.045, SOCLE + h * q), (l, 0.04, 0.05), 0, sans=("+y", "-x", "+x"))
        elif quoi == "queue":
            f.matiere("calcaire_lisse", "#6F8DB4")
            f.prisme(c, -y - 0.01, -y, base=FACADE, sans=("bas", "cotes"))
            volute(f, (x, y - 0.12, SOCLE + h * 0.50), l * 0.36, 1.5, 0.12, matiere="calcaire_lisse", teinte=IVOIRE, n=18, debut=-80)
        else:                                                  # un tableau de l'atlas : la consigne, les horaires
            f.matiere("calcaire_lisse", "#D3CABA")
            f.prisme(c, -y - 0.01, -y, base=FACADE, sans=("bas", "cotes"))
            q = min(l * 0.40, 0.72)
            f.matiere("enseignes")
            u0, v0, u1, v1 = case(quoi)
            f.carton((x, y - 0.06, SOCLE + h * 0.46), 2 * q, 2 * q, (u1, v0, u0, v1) if miroir else (u0, v0, u1, v1))
            f.matiere("laiton", BRONZE)
            e = q + 0.04
            zc = SOCLE + h * 0.46
            f.tube([(x - e, y - 0.06, zc - e), (x + e, y - 0.06, zc - e), (x + e, y - 0.06, zc + e), (x - e, y - 0.06, zc + e), (x - e, y - 0.06, zc - e)], [(0.05, 0.05)] * 5, section=CARRE, haut=(0, -1, 0), bouts=False)


def _cote(f: Forge, s, x):
    """Le repère d'un flanc : X monte la pente, -Y sort du mur, des deux côtés."""
    return f.repere((s * x, 0, 0), tour=90 * s, echelle=(s, 1, 1))


# ================================================================================================ l'escalier
def collisions_escalier(f: Forge):
    """Une rampe lisse au nez des marches, deux murs."""
    f.volume_convexe([(x, y, z) for x in (-6.62, 6.62) for y, z in ((-0.40, 0.0), (LONG, H), (LONG, 0.0))])
    for s in (-1, 1):
        f.volume_convexe([(s * x, y, z) for x in (6.60, 7.00) for y, z in ((-0.90, 0.0), (-0.90, 1.90), (1.2, 2.2), (LONG, H + 1.10), (LONG, 0.0))])


def grand_escalier(d):
    """Le grand escalier : quatorze mètres de large, vingt-huit de long, douze de haut."""
    f = Forge("SM_AEL_OST_Grand_Escalier", d, graine=70)
    hasard = np.random.default_rng(7012)
    _marches(f, hasard)
    _chaine(f, hasard)
    for s in (-1, 1):
        _garde_corps(f, hasard, s)
        with _cote(f, s, LARGE / 2):
            flanc(f, hasard, nez, LONG, ((12.0, 1.7, 2.5), (16.9, 2.1, 4.0), (22.4, 2.5, 5.0)), ("queue", "vitre", "quai") if s < 0 else ("vitre", "horaires", "vitre"), miroir=s < 0)
    if d == 0:
        collisions_escalier(f)
    f.prise("Bas", (0, 0, 0)), f.prise("Haut", (0, LONG, H))
    raser(f)
    finir(f, {"fer_noir": ("laiton", "#5B4A3C"), "bois_clair": ("bois_sombre", "#FFFFFF"), "bois_sombre": ("laiton", "#3E322A"), "ambre": ("verre_chaud", "#FFC46A")}, mousse=0.55, humide=3.0, loin=cycle(f, 1.0, 1.0, 1.0, 0.88),
          passage=lambda x, y, z: np.clip((np.abs(x) - 0.95) / 0.35, 0, 1) * np.clip((6.3 - np.abs(x)) / 0.8, 0, 1))
    return f


# ================================================================================================ la rampe
def collisions_rampe(f: Forge):
    """Le plan de la chaussée, deux murs. Au pied du mur, un fruit lisse passe au ras des chasse-roues : on glisse le long, on ne s'y accroche pas."""
    f.volume_convexe([(x, y, z) for x in (-3.14, 3.14) for y, z in ((0.0, 0.0), (R_LONG, H), (R_LONG, 0.0))])
    for s in (-1, 1):
        f.volume_convexe([(s * x, y, z + h) for x, h in ((2.82, 0.0), (3.06, 0.68), (3.10, 1.03), (3.50, 1.03)) for y, z in ((0.05, 0.0), (R_LONG, H))]
                         + [(s * 3.50, 0.05, 0.0), (s * 3.50, R_LONG, 0.0)])


def rampe(d):
    """La rampe des caravanes : sept mètres de large, trente-deux de long, douze de haut."""
    f = Forge("SM_AEL_OST_Rampe", d, graine=32)
    hasard = np.random.default_rng(3207)
    bord = 3.12
    # Le pavé : deux ornières usées par les roues, plus claires au milieu, mousse aux bords.
    if d < 2:
        def sol(u, v):
            x, y = (2 * u - 1) * bord, v * R_LONG
            orniere = np.exp(-((np.abs(x) - 0.55) / 0.22) ** 2)
            return x, y, pente(y) - 0.022 * orniere + 0.012 * np.sin(x * 2.3 + y * 1.7) * np.sin(y * 0.9) * (np.abs(2 * v - 1) < 0.995)
        def ton(u, v):
            x = (2 * np.asarray(u) - 1) * bord
            k = 0.74 + 0.26 * np.exp(-((np.abs(x) - 0.8) / 0.9) ** 2)
            return (np.array([1.0, 1.0, 1.0]) * k[..., None]) * (1, 0.99, 0.96)
        f.matiere("pave")
        f.nappe(sol, cycle(f, 12, 6) * (1 + d), cycle(f, 44, 16) * (1 + d), uv_m=(2 * bord, R_LONG * math.hypot(1, H / R_LONG)), teinte=ton)
        if d == 0:
            # Des chevrons de pierre, un tous les deux mètres, pour les sabots.
            f.matiere("calcaire_taille", "#C6CDD2")
            for k in range(16):
                y = 1.2 + 2.0 * k
                for s in (-1, 1):
                    a, b = np.array([s * 0.78, y + 0.42, pente(y + 0.42) + 0.004]), np.array([s * 2.72, y - 0.18, pente(y - 0.18) + 0.004])
                    f.poutre(a, b, 0.17, 0.05, 0, dessus=(0, -H / R_LONG, 1))
        kit.rail(f, [(0, y, pente(y) + 0.004) for y in (0.05, 10.7, 21.3, R_LONG - 0.02)])
    else:
        f.matiere("calcaire_lisse", "#BAB4AD")
        f.polygone([(-bord, 0, 0), (bord, 0, 0), (bord, R_LONG, H), (-bord, R_LONG, H)])
    for s in (-1, 1):
        # Le muret : de grosses pierres dressées selon la pente, une tablette arrondie.
        if d == 0:
            n = 18
            c = np.linspace(0.45, R_LONG, n + 1)
            c[1:-1] += hasard.uniform(-0.18, 0.18, n - 1)
            for a, b in zip(c[:-1], c[1:]):
                f.matiere("calcaire_taille", "#FFFFFF" if hasard.random() < 0.18 else ("#B4C0CE", BLEU, "#D9D6CC", "#C6CDD2")[int(hasard.integers(4))])
                e = 0.18 + hasard.uniform(-0.012, 0.014)
                with f.courbe(lambda p: np.column_stack([p[:, 0], p[:, 1], p[:, 2] + pente(p[:, 1])])):
                    f.boite((s * R_MURET, (a + b) / 2, 0.24), (2 * e, b - a - 0.012, 1.04), 0.028, fil="y", sans=("-z", "+z"))
        # Le mur plein : de loin il est seul ; de près il ferme les joints. Un point de plus au pied, là où le sol le coupe.
        ame = np.array([(s * R_MURET, y, pente(y) + 0.24) for y in (0.45, 0.80, R_LONG)])
        f.matiere("calcaire_taille" if d < 2 else "calcaire_lisse", ("#6E7178", "#C3C8CB", "#A9AFB3", "#A9AFB3")[d])
        limon(f, ame, 0.18 if d else 0.13, 0.52)
        f.matiere("calcaire_lisse", "#F1E9DA" if d < 2 else "#D8D0C1")
        f.tube([(s * R_MURET, 0.40, pente(0.40) + 0.80), (s * R_MURET, R_LONG, H + 0.80)], [(0.22, 0.085)] * 2, section=[(-1, -1), (1, -1), (1, 0.1), (0.6, 1), (-0.6, 1), (-1, 0.1)] if d < 2 else CARRE, haut=(0, 0, 1), seuil=50)
        # Les bornes de tête et de pied, et trois lanternes de chaque côté, en quinconce.
        for j, y in enumerate((0.30, 8.2, 16.1, 24.0, 31.7)):
            z = float(pente(y))
            gros = j in (0, 4)
            if d < 3 or gros:
                f.matiere("calcaire_lisse", IVOIRE if d < 2 else "#E4DCCB")
                pied, tete = max(0.0, z - 0.35), z + (1.15 if gros else 1.02)
                f.boite((s * R_MURET, y, (pied + tete) / 2), (0.50 if gros else 0.46, 0.56, tete - pied), 0.035, sans=("-z",))
                if d < 2:
                    f.boite((s * R_MURET, y, z + (1.20 if gros else 1.07)), (0.60, 0.66, 0.11), 0.03)
            if gros or (j + (s > 0)) % 2 == 0:
                h = z + (1.25 if gros else 1.12)
                if d < 2:
                    f.matiere("laiton", BRONZE)
                    f.tour([(0.13, 0), (0.13, 0.03), (0.05, 0.07), (0.035, 0.26), (0.09, 0.32)], cycle(f, 8, 8), (s * R_MURET, y, h))
                fanal(f, (s * R_MURET, y, h + (0.40 if d < 2 else 0.1)), 0.84)
        # Les chasse-roues : des bornes couchées contre le mur, bouts ferrés, usées du côté des roues.
        if d < 2:
            for k in range(8):
                y = 2.3 + 3.9 * k
                with f.repere((s * 2.98, y, pente(y) - 0.05)):
                    f.matiere("calcaire_taille", (BLEU, NUIT, "#B4C0CE")[k % 3])
                    f.tour([(0.27, 0), (0.245, 0.22), (0.175, 0.56), (0.085, 0.69), (0, 0.71)] if d == 0 else [(0.27, 0), (0.19, 0.5), (0, 0.71)], cycle(f, 7, 9), seuil=48)
                    if d == 0:
                        f.matiere("laiton", BRONZE)
                        f.tour([(0.226, 0.34), (0.236, 0.355), (0.222, 0.43)], 7, seuil=30)
        with _cote(f, s, R_LARGE / 2):
            flanc(f, hasard, lambda x: np.asarray(x, float) * H / R_LONG, R_LONG, ((14.6, 1.8, 2.6), (24.6, 2.4, 4.6)), ("vitre", "caravane") if s < 0 else ("queue", "vitre"), sous=0.30, miroir=s < 0, lobe=(0.7, 1.1), grains=3)
    if d == 0:
        collisions_rampe(f)
    f.prise("Bas", (0, 0, 0)), f.prise("Haut", (0, R_LONG, H))
    raser(f)
    finir(f, {"fer_noir": ("laiton", "#5B4A3C"), "bois_clair": ("bois_sombre", "#FFFFFF"), "bois_sombre": ("laiton", "#3E322A"), "ambre": ("verre_chaud", "#FFC46A")}, mousse=0.7, humide=3.0,
          passage=lambda x, y, z: np.clip((2.95 - np.abs(x)) / 0.9, 0, 1))
    return f
