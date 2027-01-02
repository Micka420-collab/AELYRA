"""Les arbres d'Ostrelle : l'érable des marées, signature des rues, et l'arbre de dos, qui n'existe que sur les Titans."""
from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
import math

import numpy as np

from ..commun.actif import Actif
from ..commun.forge import Forge, lisser, unitaire
from .verdure_outils import HAUT, Bois, Bouquets, Nuage, _dans, ancrer, boiser, coloniser, etendue, feuiller, fut, habiller, loin, mat, napper, voiles


def _note_arbre(texte, coeur, rayon, haut, tronc, branche, feuille):
    c, r = [round(float(x), 2) for x in coeur], [round(float(x), 2) for x in rayon]
    return (f"{texte} Vent. Tronc : tout penche de {tronc:.2f} m x (z / {haut:.1f} m)^2, période 4 s, autour de l'origine. Branche : balancement de {branche:.2f} m x w, période 1,7 s ; "
            f"feuille : frémissement de {feuille:.3f} m x w, 5 à 7 Hz, phase tirée de la position. w = canal A du sommet sur `feuillage` ; sur `ecorce`, dont le canal A est la mousse, "
            f"w = min(1, |(P - C) / R|)^1,4 avec C = {c} m, R = {r} m dans le repère de Blender : bois et feuilles bougent alors ensemble.")


def _note_erable(n):
    texte = {"A": "Érable des marées étalé, pour les places et les rues larges.", "B": "Érable penché par le vent de la marche, qui file vers -X : le semis ne le choisit que là où son lacet le couche sous le vent.",
             "C": "Érable à deux troncs, en lyre : le plus haut.", "D": "Jeune érable étroit (rayon 2,6 m), pour les places serrées."}[n]
    _, _, c, r = erable_bois(n)
    return _note_arbre(texte, c, r, c[2] + r[2], 0.10 if n != "D" else 0.16, 0.10, 0.015)


# ================================================================================================ l'érable des marées
# Les teintes se multiplient à l'atlas, déjà rouge : le blanc le laisse tel quel, le reste l'assombrit ou le pousse au carmin.
CARMINS = (("#FFFFFF", "#FFF2E4", "#FFFFFF"), ("#F6D8D4", "#EFC8C6", "#FFFFFF"), ("#FFE9D2", "#FFFFFF", "#FFF6E8"), ("#E4BDBB", "#F0D0CC", "#F6DEDA"))


ECORCE = "#E2CDC6"                        # l'écorce de l'atlas, tirée vers le brun pourpre


@dataclass(frozen=True)
class Port:
    """Le port d'un érable. Tout est en mètres, azimuts en degrés."""
    graine: int
    tronc: tuple                      # points du fût, du sol à la flèche
    branches: tuple                   # charpentières : (hauteur de départ, azimut, portée, hauteur d'arrivée)
    etages: tuple                     # nuages : (azimut, distance, z, rayon, épaisseur, teinte)
    r_base: float = 0.25              # au-dessus de l'empattement
    cartes: tuple = (1180, 330, 180)
    taille: float = 0.76
    aplomb: tuple = (0.0, 0.0)        # centre du houppier
    fourche: tuple = ()               # second tronc, depuis le pied : points
    sol: float = 0.39                 # rayon de l'empattement à terre, jamais plus de 0,4
    points: int = 46                  # points d'appel par nuage


ERABLES = {
    # Étalé : fourche basse, six charpentières en coupe, étages plats bien séparés, cime ronde.
    "A": Port(11, ((0, 0, -0.4), (0.02, 0.0, 0.35), (0.14, 0.03, 0.95), (0.07, 0.11, 1.50), (-0.15, 0.14, 2.15), (-0.32, 0.0, 2.90), (-0.10, -0.20, 3.75), (0.18, -0.05, 4.6), (0.05, 0.16, 5.4)),
              ((1.25, 8, 3.1, 3.65), (1.45, 128, 3.0, 4.00), (1.80, 248, 3.1, 3.85), (2.45, 318, 2.6, 4.65), (2.95, 72, 2.5, 5.15), (3.55, 188, 2.4, 5.45)),
              ((2, 3.75, 4.00, 1.45, 0.38, 0), (36, 3.20, 4.60, 1.20, 0.36, 3), (128, 3.65, 4.40, 1.45, 0.38, 2), (168, 3.35, 4.05, 1.10, 0.34, 1), (248, 3.70, 4.25, 1.45, 0.38, 0), (290, 3.40, 3.90, 1.10, 0.34, 3),
               (322, 2.80, 5.20, 1.40, 0.40, 1), (74, 2.60, 5.75, 1.35, 0.40, 0), (186, 2.45, 6.00, 1.40, 0.40, 2), (262, 1.55, 6.45, 1.25, 0.40, 0), (18, 1.20, 6.75, 1.35, 0.42, 2), (130, 0.85, 7.40, 1.25, 0.40, 0))),
    # Penché : le vent de la marche l'a couché vers -X ; les branches au vent sont courtes, celles sous le vent filent.
    "B": Port(23, ((0, 0, -0.4), (0.0, 0.0, 0.30), (-0.12, 0.03, 0.90), (-0.42, 0.08, 1.55), (-0.88, 0.02, 2.20), (-1.32, -0.12, 2.95), (-1.62, -0.04, 3.80), (-1.98, 0.14, 4.65), (-2.40, 0.10, 5.40)),
              ((1.45, 204, 3.9, 3.05), (1.75, 118, 2.9, 3.75), (2.10, 252, 3.3, 4.00), (2.45, 24, 1.35, 3.85), (2.80, 166, 4.6, 4.35), (3.30, 306, 2.0, 4.85), (3.80, 92, 2.4, 5.30), (4.20, 196, 4.4, 5.35)),
              ((205, 4.55, 3.35, 1.40, 0.36, 0), (120, 3.45, 4.10, 1.35, 0.36, 1), (252, 3.85, 4.30, 1.35, 0.38, 3), (22, 1.85, 4.15, 1.15, 0.34, 0), (168, 5.15, 4.70, 1.35, 0.36, 2), (226, 4.75, 4.05, 1.05, 0.34, 1),
               (304, 2.45, 5.15, 1.25, 0.36, 2), (92, 2.90, 5.65, 1.30, 0.38, 0), (197, 4.85, 5.70, 1.30, 0.36, 0), (146, 3.55, 6.20, 1.25, 0.38, 2), (232, 2.95, 6.45, 1.20, 0.38, 1), (176, 2.55, 7.05, 1.30, 0.40, 0)), r_base=0.255),
    # Double : deux troncs du même pied, qui s'écartent en lyre.
    "C": Port(37, ((0.05, 0.0, -0.4), (0.07, 0.0, 0.25), (0.13, 0.03, 0.72), (0.34, 0.09, 1.30), (0.60, 0.11, 2.00), (0.74, -0.03, 2.85), (0.84, -0.18, 3.70), (1.10, -0.06, 4.70), (1.28, 0.18, 5.80), (1.10, 0.16, 6.70)),
              ((1.95, 20, 3.0, 3.75), (2.35, 312, 3.0, 4.35), (2.75, 74, 2.7, 4.75), (1.70, 196, 3.0, 3.50), (2.15, 142, 2.9, 4.20), (2.60, 252, 2.7, 4.55), (4.20, 352, 2.7, 5.80), (3.90, 176, 2.6, 5.45), (4.90, 58, 2.1, 6.75)),
              ((18, 3.60, 4.05, 1.40, 0.38, 0), (312, 3.55, 4.70, 1.40, 0.38, 2), (76, 3.10, 5.15, 1.35, 0.38, 1), (197, 3.60, 3.80, 1.40, 0.36, 3), (142, 3.45, 4.55, 1.40, 0.38, 0), (252, 3.25, 4.90, 1.35, 0.38, 2),
               (350, 3.15, 6.20, 1.30, 0.38, 0), (176, 3.00, 5.95, 1.30, 0.38, 2), (230, 1.60, 6.40, 1.20, 0.38, 0), (56, 2.50, 7.15, 1.25, 0.40, 2), (318, 1.75, 7.55, 1.20, 0.40, 1), (20, 1.00, 8.35, 1.25, 0.40, 0)),
              r_base=0.265, sol=0.40, fourche=((-0.07, 0.02, 0.20), (-0.13, 0.0, 0.62), (-0.36, -0.07, 1.15), (-0.66, -0.11, 1.80), (-0.82, 0.0, 2.60), (-0.86, 0.18, 3.40), (-1.08, 0.24, 4.20), (-1.35, 0.06, 5.00)), cartes=(1110, 330, 180)),
    # Jeune : une perche encore souple, étroite, pour les places serrées.
    "D": Port(41, ((0, 0, -0.4), (0.01, 0.0, 0.40), (0.07, 0.04, 1.15), (-0.03, 0.09, 1.95), (-0.14, 0.0, 2.80), (-0.02, -0.12, 3.70), (0.10, 0.0, 4.70), (0.0, 0.06, 5.60)),
              ((1.55, 40, 1.45, 2.75), (1.85, 165, 1.45, 2.95), (2.10, 285, 1.45, 3.10), (2.75, 100, 1.30, 3.95), (3.05, 225, 1.25, 4.15), (3.35, 345, 1.25, 4.35), (4.10, 150, 0.95, 5.10), (4.35, 30, 0.85, 5.35)),
              ((40, 1.70, 2.95, 0.88, 0.30, 2), (165, 1.70, 3.20, 0.88, 0.30, 0), (285, 1.70, 3.35, 0.88, 0.30, 2), (100, 1.45, 4.20, 0.90, 0.32, 0), (225, 1.40, 4.45, 0.90, 0.32, 2), (345, 1.40, 4.65, 0.90, 0.32, 0),
               (150, 1.00, 5.45, 0.82, 0.32, 2), (30, 0.90, 5.75, 0.82, 0.32, 0), (270, 0.80, 5.95, 0.78, 0.32, 2), (0, 0.10, 6.55, 0.80, 0.38, 0)), r_base=0.120, sol=0.20, cartes=(860, 260, 150), taille=0.64, points=34),
}


def _charpentiere(alea, depart, az, portee, z1, pas):
    """Une maîtresse branche : elle monte d'abord, puis s'étale ; deux légers coudes, jamais droite."""
    a = math.radians(az)
    d, l = np.array([math.cos(a), math.sin(a)]), np.array([-math.sin(a), math.cos(a)])
    t = np.array([0, 0.16, 0.38, 0.62, 0.82, 1.0])
    lat = portee * np.array([0, 0.03, -0.075, 0.055, -0.04, 0.0]) * alea.uniform(0.6, 1.5, 6) * alea.choice([-1, 1])
    x = (portee - np.dot(depart[:2], d)) * t ** 0.92
    z = depart[2] + (z1 - depart[2]) * (1 - (1 - t) ** 1.45) + np.array([0, 0.05, -0.10, 0.06, -0.03, 0]) * alea.uniform(0.5, 1.6)
    p = np.column_stack([depart[0] + d[0] * x + l[0] * lat, depart[1] + d[1] * x + l[1] * lat, z])
    n = int(np.linalg.norm(np.diff(p, axis=0), axis=1).sum() / pas) + 1
    return lisser(p, max(3, n))[1:]


@lru_cache(maxsize=None)
def erable_bois(nom: str) -> tuple[Bois, Bouquets, np.ndarray, np.ndarray]:
    p = ERABLES[nom]
    alea = np.random.default_rng(p.graine)
    pas = 0.22

    def ligne(points):
        q = np.array(points, float)
        return lisser(q, int(np.linalg.norm(np.diff(q, axis=0), axis=1).sum() / pas) + 1)
    fut_ = ligne(p.tronc)
    n = len(fut_)
    P, parent, actifs = list(fut_), [-1] + list(range(n - 1)), [z > 0.72 * fut_[-1, 2] for z in fut_[:, 2]]
    troncs = [np.arange(n)]
    if p.fourche:
        q = ligne(((-0.05, 0, -0.4),) + p.fourche)[1:]
        base = len(P)
        P += list(q)
        parent += [0] + list(range(base, base + len(q) - 1))
        actifs += [z > 0.72 * q[-1, 2] for z in q[:, 2]]
        troncs.append(np.arange(base, base + len(q)))
    for k, (z0, az, portee, z1) in enumerate(p.branches):
        # Chaque charpentière part du tronc le plus proche de sa direction.
        d = np.array([math.cos(math.radians(az)), math.sin(math.radians(az))])
        choix = [int(t[np.argmin(np.abs(np.array([P[i][2] for i in t]) - z0))]) for t in troncs]
        i = max(choix, key=lambda j: float(np.dot(P[j][:2], d)))
        q = _charpentiere(alea, P[i], az, portee, z1, pas)
        base = len(P)
        P += list(q)
        parent += [i] + list(range(base, base + len(q) - 1))
        actifs += [j > 0.45 * len(q) for j in range(len(q))]
    fixes = len(P)
    nuages = []
    for az, d, z, r, e, t in p.etages:
        a = math.radians(az)
        nuages.append(Nuage(np.array([p.aplomb[0] + d * math.cos(a), p.aplomb[1] + d * math.sin(a), z]) + alea.normal(0, 0.08, 3), np.array([r, r * alea.uniform(0.84, 1.10), e]), t))
    cibles = np.concatenate([_dans(alea, q, p.points) for q in nuages])
    P, parent = coloniser(alea, P, parent, actifs, cibles, pas=pas, portee=2.6, coupe=0.40, inertie=0.60, tropisme=(0, 0, 0.03), bruit=0.20)
    b = habiller(P, parent, p.r_base, lissage=2, fixes=max(2, fixes // 9))
    b.nuages = nuages
    feuilles = ancrer(alea, b, p.cartes[0], p.taille, ("erable_a", "erable_b"), (0.6, 0.4), CARMINS)
    C = np.array([q.centre for q in nuages])
    R = np.array([q.rayons for q in nuages])
    lo, hi = (C - R).min(0), (C + R).max(0)
    coeur = (lo + hi) / 2 - (0, 0, 0.14 * (hi[2] - lo[2]))
    return b, feuilles, coeur, (hi - lo) / 2 * (1, 1, 1.15)


def _empattement(graine, r_base, sol=0.39, haut=0.34, racines=5, enfoui=0.4):
    """Le pied du tronc s'élargit en côtes qui montent en torsade, sans jamais dépasser `sol` mètres de rayon à terre."""
    ph = (graine * 1.7) % 6.28
    force = sol / r_base - 1

    def forme(a, s):
        z = np.clip(s - enfoui, 0, None)                               # le fût commence sous terre
        cotes = 0.5 + 0.5 * np.cos(racines * (a - 0.30 * z) + ph + 0.7 * np.sin(2 * a + ph))
        rides = (0.050 * np.sin(3 * (a - 0.5 * z) + ph) + 0.030 * np.sin(5 * (a - 0.3 * z) + 2 * ph)) * np.clip(z / 0.5, 0, 1)
        return 1 + force * (0.72 * np.exp(-z / haut) * cotes ** 0.8 + 0.28 * np.exp(-z / 1.1)) + rides
    return forme


def racines(f: Forge, alea, r_base, n, portee, epaisseur, cotes=5, pas=4, teinte="#E2CDC6", phase=0.0, mousse=0.7, enfoui=0.10):
    """Des racines qui sortent du collet et replongent : elles tiennent l'arbre au sol au lieu de l'y poser."""
    f.matiere("ecorce", teinte)
    for k in range(n):
        a = phase + (k + alea.uniform(-0.28, 0.28)) / n * 2 * math.pi
        l = portee * alea.uniform(0.75, 1.15)
        e = epaisseur * alea.uniform(0.75, 1.15)
        t = np.linspace(0, 1, 5)
        tourne = alea.uniform(-0.55, 0.55)
        az = a + tourne * t ** 1.5
        r = r_base * 0.35 + (l - r_base * 0.35) * t
        z = np.array([1.9, 0.95, 0.30, -0.10, -1.0]) * e - np.array([0, 0, 0, 0.2, 1.0]) * enfoui
        Q = lisser(np.column_stack([r * np.cos(az), r * np.sin(az), z]), pas + 1)
        fut(f, Q, np.linspace(1.0, 0.42, pas + 1) * e, cotes, None, np.linspace(0.72, 0.95, pas + 1), mousse, graine=k * 0.7)


def erable(d: int, nom: str) -> Forge:
    p = ERABLES[nom]
    f = Forge(f"SM_AEL_Erable_{nom}", d, p.graine)
    b, feuilles, coeur, rayon = erable_bois(nom)
    ombre = lambda Q: 1 - 0.30 * np.clip((Q[:, 2] - 2.4) / 2.5, 0, 1) - 0.22 * np.exp(-np.clip(Q[:, 2], 0, 9) / 0.22)
    mousse = lambda Q: 0.62 * np.exp(-np.clip(Q[:, 2], 0, 9) / 0.85)
    pied = _empattement(p.graine, p.r_base * (0.77 if p.fourche else 1.0), p.sol * (0.77 if p.fourche else 1.0))
    k = p.r_base / 0.25                                                # un jeune arbre perd ses rameaux plus tôt
    if d == 0:
        boiser(f, b, 0.0085, 0.46, lambda r: 8 if r > 0.13 else 6 if r > 0.065 else 5 if r > 0.035 else 3, ECORCE, pied, 18 if not p.fourche else 14, 0.21, mousse, ombre)
        racines(f, np.random.default_rng(p.graine + 50), p.r_base, 6, p.sol * 1.6, 0.062 * k, phase=p.graine)
        f.matiere("feuillage")
        feuiller(f, feuilles, coeur, rayon)
    elif d == 1:
        boiser(f, b, 0.030 * k, 0.95, lambda r: 5 if r > 0.10 else 4 if r > 0.05 else 3, ECORCE, pied, 9, 0.50, mousse, ombre)
        f.matiere("feuillage")
        feuiller(f, feuilles, coeur, rayon, p.cartes[1], 1.66)
    elif d == 2:
        boiser(f, b, 0.075 * k, 1.9, lambda r: 3, ECORCE, pied, 5, 1.1, mousse, ombre)
        f.matiere("feuillage")
        feuiller(f, feuilles, coeur, rayon, p.cartes[2], 2.15, plat=True)
    else:
        f.matiere("ecorce", "#B8A29A")
        for c in b.chaines:
            if c[0] == 0:
                t = b.P[c]
                fut(f, t[[0, int(0.42 * len(t)), int(0.85 * len(t))]], np.array([1.2, 0.8, 0.35]) * p.r_base * (0.8 if p.fourche else 1), 3, haut=(0, 1, 0))
        loin(f, feuilles, coeur, rayon, ("erable_a", "erable_b"), "#F4E4DC")
    # Collision : le fût, et rien d'autre. On passe sous les branches et à travers les feuilles.
    a = np.arange(8) / 8 * 2 * math.pi
    for c in b.chaines:
        if c[0] == 0:
            t = b.P[c]
            bas, som = t[int(np.argmin(np.abs(t[:, 2])))], t[int(np.argmin(np.abs(t[:, 2] - 2.4)))]
            q = 0.72 if p.fourche else 1.0
            f.volume_convexe(np.array([(bas[0] + 0.92 * q * p.sol * math.cos(x), bas[1] + 0.92 * q * p.sol * math.sin(x), 0.0) for x in a]
                                      + [(som[0] + p.r_base * q * math.cos(x), som[1] + p.r_base * q * math.sin(x), 2.5) for x in a]))
    return f


# ================================================================================================ l'arbre de dos
# Il ne pousse que sur les Titans. Le vent de la marche vient toujours de la tête : le tronc plie vers la queue (-X de l'objet),
# le côté au vent est nu et mort, les étages filent en drapeau, et de grosses racines plongent dans les joints de la carapace.
AIGUILLES = (("#FFFFFF", "#E9F2EC", "#F4F4E2"), ("#D6E4DE", "#C9DCD8", "#E4EDE6"), ("#F2F0D4", "#FFFFFF", "#E6EAD0"))


@dataclass(frozen=True)
class Drapeau:
    """Le port d'un arbre de dos, en mètres."""
    graine: int
    tronc: tuple                      # points du fût
    etages: tuple                     # (départ sur le tronc, bout (x, y, z), rayons (long, travers, haut), teinte)
    r_base: float = 0.34
    sol: float = 0.62                 # empattement
    morts: tuple = ()                 # bois mort au vent : (hauteur, azimut, longueur)
    racines: tuple = (5, 2.3, 0.21)   # nombre, portée, épaisseur
    cartes: tuple = (940, 258, 42)
    taille: float = 0.90
    vrille: float = 0.8               # torsion des côtes, en radians par mètre


VENTS = {
    # Le drapeau : cinq étages qui filent, la cime couchée.
    "A": Drapeau(5, ((0.15, 0, -0.6), (0.06, 0, 0.3), (-0.10, 0.06, 1.2), (-0.04, 0.24, 2.3), (-0.34, 0.32, 3.5), (-0.96, 0.12, 4.8), (-1.36, -0.16, 6.1), (-1.62, -0.10, 7.4), (-2.20, 0.10, 8.7), (-3.05, 0.15, 9.8), (-4.0, 0.1, 10.6)),
                 ((3.1, (-3.7, 1.7, 4.2), (1.9, 1.10, 0.34), 0), (3.8, (-3.1, -2.0, 4.9), (1.7, 1.10, 0.34), 1), (4.8, (-5.2, 0.5, 6.0), (2.1, 1.20, 0.36), 0), (5.6, (-3.6, 2.2, 7.0), (1.6, 1.05, 0.34), 2), (6.4, (-4.8, -1.8, 7.8), (1.9, 1.05, 0.34), 1),
                  (7.6, (-6.4, 0.3, 9.0), (2.0, 1.10, 0.34), 0), (8.4, (-4.4, 1.7, 9.6), (1.5, 0.95, 0.32), 2), (9.6, (-5.9, -0.7, 10.7), (1.8, 0.95, 0.32), 0), (10.3, (-4.8, 0.4, 11.5), (1.4, 0.85, 0.32), 1)),
                 morts=((2.2, 22, 1.00), (3.6, -34, 1.90), (5.0, 26, 1.50), (6.6, -12, 1.25), (8.2, 18, 0.80))),
    # Le couché : il rampe avant de se relever, large et plat.
    "B": Drapeau(17, ((0.30, 0, -0.6), (0.12, 0, 0.3), (-0.30, -0.06, 1.0), (-1.08, -0.14, 1.85), (-1.78, 0.05, 2.80), (-2.12, 0.27, 3.85), (-2.70, 0.22, 4.95), (-3.70, 0.0, 5.80), (-4.9, -0.10, 6.45)),
                 ((1.9, (-4.3, -2.1, 3.0), (1.9, 1.15, 0.34), 1), (2.5, (-4.7, 2.0, 3.6), (1.9, 1.15, 0.34), 0), (3.4, (-1.9, -2.6, 4.7), (1.4, 1.05, 0.34), 2), (4.0, (-6.1, -0.6, 5.0), (2.1, 1.20, 0.36), 0), (4.4, (-3.4, 2.5, 5.7), (1.7, 1.05, 0.34), 1),
                  (5.2, (-5.2, -2.2, 6.5), (1.8, 1.05, 0.34), 0), (6.0, (-7.8, 0.5, 6.9), (1.9, 1.10, 0.34), 2), (5.6, (-3.5, 0.2, 7.3), (1.6, 1.05, 0.34), 1), (6.4, (-6.0, 0.3, 8.2), (1.8, 1.05, 0.34), 0)),
                 r_base=0.38, sol=0.72, morts=((1.1, -24, 1.00), (1.9, 38, 1.70), (3.0, 4, 1.95), (4.3, -30, 1.20), (5.1, 24, 0.90)), racines=(6, 2.6, 0.22), vrille=1.1),
    # La flèche : le plus haut, un mât tordu à pointe morte.
    "C": Drapeau(29, ((0.0, 0, -0.6), (0.02, 0, 0.4), (0.10, -0.10, 1.8), (-0.14, -0.16, 3.4), (-0.42, 0.08, 5.0), (-0.48, 0.20, 6.7), (-0.80, 0.02, 8.4), (-1.12, -0.12, 10.0), (-1.45, 0.0, 11.6), (-1.95, 0.05, 13.0), (-2.15, 0.02, 14.0)),
                 ((3.9, (-2.7, 1.5, 4.9), (1.6, 0.95, 0.32), 0), (4.6, (-3.0, -1.5, 5.8), (1.6, 0.95, 0.32), 1), (5.8, (-4.1, 0.3, 7.0), (1.8, 1.00, 0.34), 0), (6.6, (-2.7, 1.7, 8.0), (1.4, 0.90, 0.32), 2), (7.4, (-3.2, -1.5, 8.8), (1.5, 0.90, 0.32), 0),
                  (8.6, (-4.3, 0.2, 9.9), (1.7, 0.95, 0.32), 1), (9.5, (-2.9, 1.3, 10.8), (1.3, 0.80, 0.30), 0), (10.3, (-3.5, -1.1, 11.6), (1.4, 0.80, 0.30), 2), (11.6, (-3.9, 0.1, 12.6), (1.35, 0.75, 0.30), 0)),
                 r_base=0.33, sol=0.58, morts=((2.6, 14, 1.10), (4.2, -36, 1.70), (6.0, 24, 1.55), (7.8, -10, 1.20), (9.6, 26, 0.95), (11.2, -8, 0.70)), racines=(5, 2.1, 0.19), vrille=0.6),
}


def _voile(alea, depart, bout, pas):
    """Une branche qui sort du tronc de travers, puis que le vent rabat : elle plie, se creuse, et relève la pointe."""
    d = np.asarray(bout, float) - depart
    t = np.linspace(0, 1, 7)
    lat = d[1] * (1 - (1 - t) ** 1.9)
    x = d[0] * t ** 1.25
    z = d[2] * (0.75 * t + 0.25 * t ** 3) - 0.10 * abs(d[0]) * np.sin(math.pi * t) * alea.uniform(0.5, 1.3)
    jeu = alea.normal(0, 0.05, (7, 3)) * np.linalg.norm(d) * 0.28 * np.sin(math.pi * t)[:, None]
    p = depart + np.column_stack([x, lat, z]) + jeu
    return lisser(p, max(3, int(np.linalg.norm(np.diff(p, axis=0), axis=1).sum() / pas) + 1))[1:]


@lru_cache(maxsize=None)
def vent_bois(nom: str):
    p = VENTS[nom]
    alea = np.random.default_rng(p.graine)
    pas = 0.34
    q = np.array(p.tronc, float)
    tr = lisser(q, int(np.linalg.norm(np.diff(q, axis=0), axis=1).sum() / pas) + 1)
    n = len(tr)
    P, parent, actifs = list(tr), [-1] + list(range(n - 1)), [False] * n
    nuages = []
    for z0, bout, rayons, teinte in p.etages:
        i = int(np.argmin(np.abs(tr[:, 2] - z0)))
        b = _voile(alea, tr[i], bout, pas)
        base = len(P)
        P += list(b)
        parent += [i] + list(range(base, base + len(b) - 1))
        actifs += [j > 0.30 * len(b) for j in range(len(b))]
        k = alea.uniform(0.86, 1.12)
        c, ray = np.asarray(bout, float) + (0.05 * rayons[0], 0, 0.14), np.array(rayons) * (k, k * alea.uniform(0.9, 1.15), 0.9)
        nuages.append(Nuage(c, ray, teinte, (alea.uniform(-0.20, 0.24), alea.uniform(-0.20, 0.20))))
        for j in range(int(alea.integers(1, 3))):                      # des plateaux plus petits, décalés : rien de taillé au sécateur
            s_ = alea.uniform(0.38, 0.62)
            nuages.append(Nuage(c + ray * (alea.uniform(-0.95, 0.45), alea.choice([-1, 1]) * alea.uniform(0.35, 0.85), 0) + (0, 0, alea.uniform(-0.40, 0.62)), ray * (s_, s_, 0.9), teinte + int(alea.integers(0, 2)),
                                (alea.uniform(-0.30, 0.34), alea.uniform(-0.28, 0.28))))
    fixes = len(P)
    cibles = np.concatenate([_dans(alea, c, 26) for c in nuages])
    P, parent = coloniser(alea, P, parent, actifs, cibles, pas=pas, portee=2.6, coupe=0.50, inertie=0.65, tropisme=(-0.35, 0, 0.05), bruit=0.18)
    b = habiller(P, parent, p.r_base, r_bout=0.010, gamma=2.3, lissage=2, fixes=n)
    b.nuages = nuages
    f = napper(alea, nuages, p.cartes[0], p.taille, ("feuille_a",), (1.0,), AIGUILLES)
    lo, hi = etendue(f)
    return b, f, (lo + hi) / 2 - (0, 0, 0.12 * (hi[2] - lo[2])), (hi - lo) / 2 * (1, 1, 1.1)


def _torsade(graine, r_base, sol, vrille, haut=0.55, enfoui=0.6):
    """Un fût de vieux conifère : des côtes qui vrillent sur toute la hauteur, et un pied qui s'écrase sur ses racines."""
    ph = (graine * 1.3) % 6.28
    force = sol / r_base - 1

    def forme(a, s):
        z = np.clip(s - enfoui, 0, None)
        cotes = 0.5 + 0.5 * np.cos(4 * (a - vrille * z) + ph + 0.8 * np.sin(a + ph))
        return 1 + force * np.exp(-z / haut) * (0.35 + 0.65 * cotes) + 0.16 * (cotes - 0.5) * np.exp(-z / 7) + 0.06 * np.sin(2 * (a - vrille * z) + 2 * ph)
    return forme


def vent(d: int, nom: str) -> Forge:
    p = VENTS[nom]
    f = Forge(f"SM_AEL_Vent_{nom}", d, p.graine)
    b, feuilles, coeur, rayon = vent_bois(nom)
    ombre = lambda Q: 1 - 0.25 * np.clip((Q[:, 2] - 3.0) / 4.0, 0, 1) - 0.25 * np.exp(-np.clip(Q[:, 2], 0, 20) / 0.35)
    mousse = lambda Q: 0.85 * np.exp(-np.clip(Q[:, 2], 0, 20) / 1.3)
    pied = _torsade(p.graine, p.r_base, p.sol, p.vrille)
    ecorce = "#C2CBD8"                                                 # l'écorce de l'atlas est rousse : on la tire vers le gris
    t = b.P[b.chaines[0]]
    if d < 3:
        seuil, pas, cotes, fc, fp = ((0.036, 0.85, lambda r: 5 if r > 0.09 else 4 if r > 0.06 else 3, 12, 0.62), (0.066, 1.8, lambda r: 4 if r > 0.10 else 3, 6, 1.45), (0.140, 3.2, lambda r: 3, 4, 3.4))[d]
        boiser(f, b, seuil, pas, cotes, ecorce, pied, fc, fp, mousse, ombre)
        n, l, e = p.racines
        _griffes(f, np.random.default_rng(p.graine + 50), n, p.sol, l, e, ((5, 5), (2, 3), (1, 3))[d], ecorce, p.graine, d == 0)
        if d < 2:
            _chicots(f, np.random.default_rng(p.graine + 70), t, p.morts, d > 0)
        f.matiere("feuillage")
        if d == 0:
            feuiller(f, feuilles, coeur, rayon, plat=True, part=(0.42, 0.42, 0.16))
        else:
            feuiller(f, feuilles, coeur, rayon, p.cartes[d], (0, 1.80, 3.60)[d], plat=True, part=(0.42, 0.42, 0.16))
    else:
        f.matiere("ecorce", "#B4ABA0")
        mat(f, t[0] - (0, 0, 0.4), t[int(np.argmin(np.abs(t[:, 2] - 0.9)))], t[int(0.90 * len(t))], 0.68 * p.racines[1], 1.15 * p.r_base)
        voiles(f, feuilles, coeur, rayon, "feuille_a", "#D8DED8", pente=(34.0, 48.0), ecarts=(-10.0, 0.0, 14.0), dais=(0, 0.95, 0))
    a = np.arange(8) / 8 * 2 * math.pi
    bas, som = t[int(np.argmin(np.abs(t[:, 2])))], t[int(np.argmin(np.abs(t[:, 2] - 2.6)))]
    f.volume_convexe(np.array([(bas[0] + 0.85 * p.sol * math.cos(x), bas[1] + 0.85 * p.sol * math.sin(x), -0.5) for x in a] + [(som[0] + p.r_base * math.cos(x), som[1] + p.r_base * math.sin(x), 2.8) for x in a]))
    return f


def _griffes(f: Forge, alea, n, sol, portee, epaisseur, coupe, teinte, phase, fourches=True):
    """Des racines agrippées : épaisses au collet, sinueuses, à demi prises dans la carapace, fendues en deux. Elles descendent en dôme :
    sur le plat on en voit le départ, sur une pente celles du bas courent à ras du sol au lieu de l'enjamber. Le bout finit sous une
    pente de quarante degrés. Rend leurs axes et leurs rayons."""
    f.matiere("ecorce", teinte)
    pas, cotes = coupe
    axes = []
    for k in range(n):
        a = phase + (k + alea.uniform(-0.38, 0.38)) / n * 2 * math.pi
        l, e = portee * alea.uniform(0.62, 1.30), epaisseur * alea.uniform(0.70, 1.30)
        t = np.array([0, 0.16, 0.36, 0.58, 0.80, 1.0])
        az = a + np.array([0, 0.05, 0.22, 0.02, 0.26, 0.12]) * alea.choice([-1, 1]) * alea.uniform(0.7, 1.9) + alea.uniform(-0.35, 0.35) * t
        r = 0.42 * sol + (l - 0.42 * sol) * t
        dome, bout = (lambda r: 1.7 * e - 0.21 * r ** 2), (lambda r: 0.69 - 0.90 * r)
        z = np.array([3.4 * e, *dome(r[1:5]), bout(l)]) + np.array([0, 0, 0.35, -0.25, 0, 0]) * e * alea.uniform(-0.4, 1)
        q = np.column_stack([r * np.cos(az), r * np.sin(az), z])
        Q = lisser(q, pas + 1)
        x = np.linspace(0, 1, pas + 1)
        axes.append((Q, e * (1.0 - 0.70 * x ** 0.8)))
        fut(f, *axes[-1], cotes, None, 0.68 + 0.27 * x, 0.9 - 0.4 * x, graine=k * 0.7)
        i = 2                                                            # la fourche se tire à tous les niveaux : sinon les racines suivantes changeraient de place
        v = alea.choice([-1, 1]) * alea.uniform(0.55, 0.95)
        u = az[i] + v
        m = l * alea.uniform(0.38, 0.55)
        if fourches:
            F = np.array([q[i] - (0, 0, 0.15 * e)] + [q[i] + (d * m * math.cos(u + w * v), d * m * math.sin(u + w * v), 0) for d, w in ((0.45, 0), (0.85, 0.25), (1.05, 0))])
            loin = np.hypot(F[1:, 0], F[1:, 1])
            F[1:, 2] = [*(dome(loin[:2]) - 0.6 * e), bout(loin[2])]
            axes.append((F, e * np.array([0.52, 0.42, 0.28, 0.14])))
            fut(f, *axes[-1], 3, None, 0.9, 0.7, graine=k * 0.9)
    return axes


@lru_cache(maxsize=None)
def appuis(nom: str):
    """Où un arbre de dos doit toucher le sol : (x, y, z, jour permis) à l'échelle 1, pour `Flanc.asseoir`. Le bout de chaque racine et de
    chaque fourche doit être en terre (jour négatif) ; le dessous d'une racine ne devrait pas passer à plus d'une main du sol."""
    p = VENTS[nom]
    n, l, e = p.racines
    axes = _griffes(Forge(f"SM_AEL_Vent_{nom}", 0, p.graine), np.random.default_rng(p.graine + 50), n, p.sol, l, e, (5, 5), "#FFFFFF", p.graine)
    return np.array([(*Q[-1], -0.06) for Q, _ in axes] + [(*Q[i, :2], Q[i, 2] - r[i], 0.12) for Q, r in axes if len(Q) == 6 for i in (3, 4)])


def _chicots(f: Forge, alea, t, morts, leger=False):
    """Le bois mort, au vent : des branches cassées, blanchies, dont le bout se relève. Tout est tiré à chaque niveau, même ce que
    `leger` ne montre pas : une branche ne change pas de place quand on s'éloigne."""
    f.matiere("ecorce", "#F4F0EA")
    x = np.linspace(0, 1, 4)
    for k, (z, az, lg) in enumerate(morts):
        i = int(np.argmin(np.abs(t[:, 2] - z)))
        a = math.radians(az)
        u = np.array([math.cos(a), math.sin(a), 0.0])
        leve = alea.uniform(0.15, 0.55)
        Q = t[i] + u * (lg * x)[:, None] + HAUT * (lg * (leve * x ** 1.6 - 0.10 * np.sin(math.pi * x)))[:, None] + np.array([-0.22, 0, 0]) * (lg * x ** 2)[:, None] + alea.normal(0, 0.03, (4, 3)) * lg * x[:, None]
        e = (0.030 + 0.034 * lg) * (1 - 0.72 * x)
        fourche = lg > 1.3
        if fourche:
            v = np.array([-u[1], u[0], 0]) * alea.choice([-1, 1])
            q = Q[1] * 0.4 + Q[2] * 0.6
            w = unitaire(u * 0.75 + v * 0.7 + HAUT * alea.uniform(-0.25, 0.45)) * lg * alea.uniform(0.25, 0.40)
        if leger:
            if 1 <= k <= 3:
                fut(f, Q[::3], e[::3], 3, graine=k)
            continue
        fut(f, Q, e, 4, graine=k)
        if fourche:
            fut(f, np.array([q, q + 0.55 * w + HAUT * 0.03, q + w]), e[0] * np.array([0.42, 0.30, 0.10]), 3, graine=k + 3)


def _note_vent(n):
    texte = {"A": "Arbre de dos en drapeau.", "B": "Arbre de dos couché, large et bas.", "C": "Arbre de dos en flèche, à pointe morte."}[n]
    _, _, c, r = vent_bois(n)
    return _note_arbre(texte + " Le vent de la marche vient de +X (la tête du Titan) : poser avec un lacet proche de 0. Les racines descendent en dôme sous z = 0 pour tenir une pente de 40 degrés.",
                       c, r, c[2] + r[2], 0.16, 0.14, 0.012)


CATALOGUE = {f"SM_AEL_Erable_{n}": Actif((lambda n: lambda d: erable(d, n))(n), 9000, nanite=False, note=_note_erable(n), etiquettes=("arbre", "erable")) for n in ERABLES}
CATALOGUE |= {f"SM_AEL_Vent_{n}": Actif((lambda n: lambda d: vent(d, n))(n), 3500, nanite=False, note=_note_vent(n), etiquettes=("arbre", "dos")) for n in VENTS}
