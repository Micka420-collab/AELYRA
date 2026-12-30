"""La salle du gardien pensée pour une équipe : le sol dit les vraies distances, les postes ont un nom, et l'on se repère à la voix.

Rien ici ne change une règle. Les cercles sont tracés aux portées lues dans les données de combat ; ils disent vrai tant que le
tank tient le gardien sur le médaillon. Quatre repères géants, un par quartier, donnent quatre mots que tout le monde comprend.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from .formes import SOL, Maille, alea, balayage, boite, courbe, os_long, plan, pose, tournage
from .kit import berniques, collier, corde, lampe_seve, rivet
from .kit_portes import chaine, maillon
from .lettres import releve
from .regles import CORPS, RAYON_POSTE

HAUT_CUIVRE = 0.0055                       # à fleur : sous les 6 mm que la preuve de planéité admet
OUVERTURE = 12.0                           # degrés laissés ouverts, comme l'emblème : l'anneau ne se ferme jamais


def bande(m, r0, r1, a0, a1, d, matiere="Cuivre", c=(0.6, 0.10, 0.75, 0.0), z=HAUT_CUIVRE, flanc=True):
    """Arc plat incrusté dans le sol, de l'angle a0 à a1 (radians)."""
    n = max(2, int((a1 - a0) * r1 / (0.55, 0.9, 1.6, 3.0)[d]) + 1, int((a1 - a0) / (0.17, 0.30, 0.55, 0.80)[d]) + 1)
    a = np.linspace(a0, a1, n)
    u = np.column_stack([np.cos(a), np.sin(a)])
    j = np.arange(n - 1)
    p = np.concatenate([np.column_stack([u * r0, np.full(n, z)]), np.column_stack([u * r1, np.full(n, z)])])
    uv = np.concatenate([np.column_stack([a * r1, np.zeros(n)]), np.column_stack([a * r1, np.full(n, r1 - r0)])])
    m.ajoute(p, np.concatenate([np.stack([j, j + n, j + n + 1], 1), np.stack([j, j + n + 1, j + 1], 1)]), uv, matiere, n=np.tile((0, 0, 1.0), (2 * n, 1)), c=np.tile(c, (2 * n, 1)))
    if flanc and d < 2:                                     # deux lèvres : l'ombre du joint
        for r, s in ((r0, -1), (r1, 1)):
            q = np.concatenate([np.column_stack([u * r, np.full(n, z)]), np.column_stack([u * r, np.full(n, -0.02)])])
            t = np.concatenate([np.stack([j, j + n, j + n + 1], 1), np.stack([j, j + n + 1, j + 1], 1)])
            m.ajoute(q, t[:, ::-1] if s < 0 else t, np.concatenate([uv[:n], uv[:n] + (0, 0.03)]), matiere, n=np.tile(np.column_stack([u * s, 0 * a]), (2, 1)), c=np.tile((0.5, 0.8, 0.2, 0), (2 * n, 1)))
    return m


def cadran(rayon, marques, d=0, large=CORPS):
    """Le cercle d'une attaque, en ivoire serti de cuivre. Trait intérieur : là où elle s'arrête. Trait extérieur : là où un joueur est
    hors d'atteinte, corps compris. Entre les deux, un, deux ou trois barreaux : le nombre que le gardien crie. L'ouverture regarde +X."""
    m = Maille()
    o = np.radians(OUVERTURE / 2) * min(1.0, 6.0 / rayon)
    r0, r1 = rayon, rayon + large
    e = 0.028 + 0.0012 * rayon                              # vu de plus loin, le trait s'épaissit
    bande(m, r0, r1, o, 2 * np.pi - o, d, "Os", (0.95, 0.0, 0.35, 0), z=0.0015, flanc=False)
    for r in (r0, r1):
        bande(m, r - e, r + e, o, 2 * np.pi - o, d)
    pas = 0.27 / rayon                                      # écart entre deux barreaux d'un même groupe
    groupes = max(6, int(round(2 * np.pi * rayon / 3.4)))
    for g in range(groupes):
        a = 2 * np.pi * (g + 0.5) / groupes
        for k in range(marques):
            t = a + (k - (marques - 1) / 2) * pas
            if min(t, 2 * np.pi - t) < o + 0.02:
                continue
            w = 0.055 / rayon
            bande(m, r0 + e, r1 - e, t - w, t + w, d, flanc=False)
    for s in (1, -1):                                       # les deux bouts de l'anneau, en goutte
        c, u = np.array([np.cos(s * o), np.sin(s * o)]) * (r0 + r1) / 2, np.linspace(0, 2 * np.pi, (14, 10, 7, 5)[d], endpoint=False)
        q = np.column_stack([c[0] + 0.25 * np.cos(u), c[1] + 0.25 * np.sin(u), np.full(len(u), HAUT_CUIVRE)])
        m.ajoute(q, [(0, i, i + 1) for i in range(1, len(u) - 1)], q[:, :2], "Cuivre", n=np.tile((0, 0, 1.0), (len(u), 1)), c=np.tile((0.7, 0.05, 0.9, 0), (len(u), 1)))
    return m


# ---- quatre signes, quatre mots -------------------------------------------------------------------------------------------------
def _arc(cx, cy, rx, ry, a0, a1, n):
    a = np.radians(np.linspace(a0, a1, n))
    return np.column_stack([cx + rx * np.cos(a), cy + ry * np.sin(a)])


def _miroir(p):
    """Demi-contour droit, de bas en haut, refermé par son reflet."""
    p = np.asarray(p, float)
    g = p[::-1] * (-1, 1)
    q = np.concatenate([p, g])
    return q[np.linalg.norm(q - np.roll(q, 1, 0), axis=1) > 1e-6]


def signe(nom, n=14):
    """Contours d'un signe dans un cercle de rayon 1. Quatre silhouettes qu'on ne peut pas confondre, même sans la couleur."""
    if nom == "ancre":
        corps = _miroir([(0.0, -0.98), (0.30, -0.86), (0.62, -0.62), (0.80, -0.30), (0.98, -0.38), (0.86, 0.10), (0.50, -0.16), (0.63, -0.26), (0.46, -0.50), (0.13, -0.66), (0.10, 0.30), (0.46, 0.30), (0.46, 0.46), (0.09, 0.46), (0.08, 0.56), (0.0, 0.57)])
        return [corps, _arc(0, 0.76, 0.22, 0.22, 0, 360, n + 1)[:-1], _arc(0, 0.76, 0.11, 0.11, 360, 0, n + 1)[:-1]]
    if nom == "chaine":                                     # un maillon de face, un de profil, un de face : on ne peut pas y lire un huit
        r = []
        for cy in (-0.60, 0.60):
            r.append(np.vstack([_arc(0, cy + 0.10, 0.36, 0.36, 0, 180, n), _arc(0, cy - 0.10, 0.36, 0.36, 180, 360, n)]))
            r.append(np.vstack([_arc(0, cy + 0.10, 0.20, 0.20, 180, 0, n), _arc(0, cy - 0.10, 0.20, 0.20, 360, 180, n)]))
        r.append(np.vstack([_arc(0, 0.36, 0.085, 0.085, 0, 180, n), _arc(0, -0.36, 0.085, 0.085, 180, 360, n)]))
        return r
    if nom == "lampe":
        goutte = _miroir([(0.0, -0.92), (0.20, -0.84), (0.42, -0.58), (0.50, -0.26), (0.40, 0.06), (0.20, 0.32), (0.0, 0.50)])
        griffes = [np.array([(s * 0.10, 0.62), (s * 0.44, 0.42), (s * 0.74, -0.10), (s * 0.62, -0.62), (s * 0.54, -0.60), (s * 0.63, -0.10), (s * 0.36, 0.32), (s * 0.06, 0.50)])[::s] for s in (1, -1)]
        return [goutte, *[g if _sens(g) > 0 else g[::-1] for g in griffes], _arc(0, 0.80, 0.17, 0.17, 0, 360, n + 1)[:-1], _arc(0, 0.80, 0.08, 0.08, 360, 0, n + 1)[:-1]]
    if nom == "casque":
        corps = _miroir([(0.0, -0.80), (0.30, -0.74), (0.40, -0.30), (0.44, -0.16), (0.98, -0.30), (0.92, -0.12), (0.60, 0.10), (0.55, 0.40), (0.38, 0.74), (0.14, 0.92), (0.0, 0.96)])
        fente = np.array([(-0.30, -0.36), (-0.30, -0.24), (0.30, -0.24), (0.30, -0.36)])
        return [corps, fente]
    raise KeyError(nom)


def _sens(p):
    return float((p[:, 0] * np.roll(p[:, 1], -1) - np.roll(p[:, 0], -1) * p[:, 1]).sum())


SIGNES = ("lampe", "chaine", "casque", "ancre")


def poste(nom, d=0):
    """Un poste : le signe d'un repère, en ivoire sur un disque sombre, le haut vers +Y. Le filet de sève s'allume quand quelqu'un s'y tient."""
    m = Maille()
    o = np.radians(9)
    n = (40, 24, 14, 10)[d]
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    q = np.column_stack([np.cos(a), np.sin(a)]) * (RAYON_POSTE - 0.04)
    m.ajoute(np.column_stack([q, np.full(n, 0.0005)]), [(0, i, i + 1) for i in range(1, n - 1)], q, "Fer", n=np.tile((0, 0, 1.0), (n, 1)), c=np.tile((0.15, 0.55, 0, 0), (n, 1)))
    bande(m, RAYON_POSTE - 0.06, RAYON_POSTE, -np.pi / 2 + o, 1.5 * np.pi - o, d)
    contours = [x * 0.72 for x in signe(nom, (14, 9, 6, 5)[d])]
    releve(m, contours, SOL, HAUT_CUIVRE, "Os", (1.0, 0.0, 0.5, 0), fond=None, d=d)
    return m


def poste_lueur(d=0):
    """Le filet de sève d'un poste, à part : le jeu l'allume."""
    m = Maille()
    o = np.radians(9)
    return bande(m, RAYON_POSTE - 0.19, RAYON_POSTE - 0.09, -np.pi / 2 + o, 1.5 * np.pi - o, d, "Seve", (0.5, 0, 0, 1.0), z=0.003, flanc=False)


# ---- les repères ------------------------------------------------------------------------------------------------------------------
def plaque(m, poly, carte, h, matiere, d=0, c=(0.5, 0.1, 0.6, 0), biseau=0.03, dos=True):
    """Pièce de métal plate, arêtes cassées, visible des deux côtés."""
    from .formes import _normale_carte, _unite, accorde, retrait
    p = np.asarray(poly, float)
    k = len(p)
    dedans = p.mean(0) + (p - p.mean(0)) * (1 - biseau / np.linalg.norm(p - p.mean(0), axis=1, keepdims=True))
    nz = _normale_carte(carte, p, h)
    e = carte(np.column_stack([p + _unite(p - p.mean(0)) * 1e-3, np.zeros(k)])) - carte(np.column_stack([p, np.zeros(k)]))
    e = _unite(e)
    niveaux = [(dedans, h, nz), (p, h - biseau * 0.6, _unite(nz + e)), (p, -h + biseau * 0.6, _unite(e - nz)), (dedans, -h, -nz)]
    P = np.concatenate([carte(np.column_stack([q, np.full(k, z)])) for q, z, _ in niveaux])
    N = np.concatenate([n for *_, n in niveaux])
    j = np.arange(k)
    s = np.roll(j, -1)
    T = [(0, i, i + 1) for i in range(1, k - 1)] + [(3 * k, 3 * k + i + 1, 3 * k + i) for i in range(1, k - 1)]
    for a in range(3):
        T += [x for u, w in zip(j, s) for x in ((a * k + u, a * k + w, (a + 1) * k + w), (a * k + u, (a + 1) * k + w, (a + 1) * k + u))]
    co = np.tile(np.asarray(c, float), (4 * k, 1))
    co[k:3 * k, 2] = 1.0
    return m.ajoute(P, accorde(P, np.array(T), N), np.tile(p, (4, 1)), matiere, n=N, c=co)


def ancre(h=6.2, d=0, v=0):
    """L'ancre des ancriers, pendue à plat contre un mur. Origine au sol, sur le nu du mur, qui est vers +Y. 6,20 m de haut, 0,85 m d'épaisseur."""
    m, r = Maille(), alea("ancre", v)
    k = h / 6.2
    y = -0.46
    n = (15, 9, 6, 4)[d]
    # la verge
    z = np.linspace(1.10, 5.55, n) * k
    e = np.interp(z / k, (1.1, 5.55), (0.255, 0.165)) * k
    balayage(m, np.column_stack([0 * z, np.full(n, y), z]), np.column_stack([e, e * 0.78]), "Fer", cotes=(12, 8, 6, 4)[d], haut=(1, 0, 0), section=lambda a: 1 / np.maximum(np.abs(np.cos(a)), np.abs(np.sin(a))) ** 0.62, c=(0.5, 0.12, 0.45, 0))
    # les bras : un arc, plus épais au diamant
    a = np.radians(np.linspace(-90 - 64, -90 + 64, 2 * n + 1))
    R = 2.05 * k
    e = (0.30 - 0.17 * np.abs(np.linspace(-1, 1, len(a))) ** 1.3) * k
    balayage(m, np.column_stack([R * np.cos(a), np.full(len(a), y), 2.95 * k + R * np.sin(a)]), np.column_stack([e, e * 0.72]), "Fer", cotes=(12, 8, 6, 4)[d], haut=(0, -1, 0), section=lambda a: 1 / np.maximum(np.abs(np.cos(a)), np.abs(np.sin(a))) ** 0.55, c=(0.45, 0.12, 0.45, 0))
    tournage(m, np.array([(0.0, 0.50), (0.12, 0.62), (0.30, 0.95), (0.33, 1.25), (0.22, 1.45)]) * k, "Fer", cotes=(10, 8, 6, 4)[d], o=(0, y, 0), vif=9, c=(0.5, 0.15, 0.6, 0))
    for s in (-1, 1):                                       # les pattes, larges comme des boucliers
        t = np.radians(-90 + 60 * s)
        o = np.array([R * np.cos(t), y, 2.95 * k + R * np.sin(t)])
        along = np.array([-np.sin(t) * s, 0, np.cos(t) * s])
        vers = -np.array([np.cos(t), 0, np.sin(t)])         # la patte s'ouvre vers la verge
        c = plan(o + vers * 0.16 * k, (0, 1, 0), along, vers)
        plaque(m, np.array([(-0.36, -0.62), (0.36, -0.62), (0.40, -0.05), (0.20, 0.42), (0.0, 0.66), (-0.20, 0.42), (-0.40, -0.05)]) * k, c, 0.055 * k, "Fer", d, biseau=0.04)
    # le jas de bois, cerclé trois fois : deux cercles serrés, un à l'écart
    zj = 4.95 * k
    boite(m, (3.5 * k, 0.34 * k, 0.36 * k), "Bois", o=(0, y - 0.06, zj), biseau=0.045, d=d, r=r, fil=0, ton=0.45)
    for x in (-1.52, -1.34, -0.72, 0.72, 1.34, 1.52):
        boite(m, (0.085 * k, 0.385 * k, 0.405 * k), "Cuivre", o=(x * k, y - 0.06, zj), biseau=0.012, d=d, r=r, fil=2)
        if d == 0:
            for g in (-1, 1):
                rivet(m, (x * k, y - 0.06 - 0.193 * k, zj + g * 0.11 * k), (0, -1, 0), 0.026 * k)
    # l'organeau et la chaîne qui la tient
    m.joint(maillon(1.10 * k, 0.085 * k, d, matiere="Fer", large=0.98), pose(0, y, 5.92 * k, lacet=8))
    m.joint(chaine(5, 0.86 * k, 0.085 * k, d, haut=0.0, etai=True, graine=8, large=0.60), pose(0.0, y + 0.02, 9.55 * k))
    for s in (-1, 1):                                       # deux corbeaux d'os la portent
        os_long(m, [(s * 1.35 * k, 0.25, 1.30 * k), (s * 1.30 * k, -0.35, 1.42 * k), (s * 1.24 * k, -0.86, 1.72 * k)], 0.15 * k, 0.10 * k, r, d, cotes=8, pas=0.2, tete=0.7)
    if d < 2:                                               # l'orin : la corde s'enroule et retombe
        t = np.linspace(0, 1, 40 if d == 0 else 20)
        a = t * 2 * np.pi * 3.4
        e = 0.33 * k
        corde(m, np.column_stack([e * np.cos(a), y + e * 0.86 * np.sin(a), (2.35 + 1.15 * t) * k]), 0.045 * k, d)
        corde(m, [(0.30 * k, y - 0.14, 2.35 * k), (0.62 * k, y - 0.26, 1.95 * k), (0.86 * k, y - 0.20, 1.25 * k), (0.80 * k, y - 0.24, 0.62 * k)], 0.045 * k, d)
        def sur_bras(_):
            t = np.radians(-90 + r.uniform(-46, 46))
            return np.array([R * np.cos(t), y - 0.17 * k, 2.95 * k + R * np.sin(t)])
        berniques(m, r, 7 if d == 0 else 3, sur_bras, d, serre=0.05)
    return m


def casque_geant(h=1.7, d=0, brise=False):
    """Le casque du gardien, laqué rouge, écaillé, vide. Origine au sommet, à l'anneau qui le suspend ; la fente regarde -Y."""
    m, r = Maille(), alea("casque_geant", round(h * 100))
    n = (44, 26, 16, 10)[d]
    H = h
    cr = lambda a: 1 + 0.030 * np.cos(13 * a)               # treize cannelures, comme la ronde
    L = lambda *p: [(x * H, (z - 1.0) * H) for x, z in p]
    dome = L((0.400, 0.300), (0.405, 0.36), (0.392, 0.50), (0.352, 0.64), (0.285, 0.765), (0.195, 0.865), (0.095, 0.925), (0.045, 0.94))
    tournage(m, dome, "Laque", cotes=n, vif=9, section=cr, c=(0.5, 0.05, 0.55, 0))
    # le bord : large, tombant, comme une bernique
    tournage(m, L((0.395, 0.285), (0.52, 0.245), (0.655, 0.165), (0.668, 0.178), (0.655, 0.200), (0.535, 0.278), (0.402, 0.330)), "Laque", cotes=n, vif=1.4, c=(0.45, 0.10, 0.75, 0))
    tournage(m, L((0.645, 0.150), (0.682, 0.160), (0.684, 0.186), (0.650, 0.205)), "Cuivre", cotes=n, vif=9, c=(0.6, 0.1, 0.8, 0))
    # le masque : fermé derrière, fendu devant
    face, dos = (np.radians(-90 - 74), np.radians(-90 + 74)), (np.radians(-90 + 74), np.radians(270 - 74))
    bas = lambda x: L((0.300, -0.30 + x), (0.352, -0.20), (0.372, 0.02))
    tournage(m, L((0.300, -0.30), (0.352, -0.20), (0.375, 0.06), (0.382, 0.29)), "Laque", cotes=max(4, n // 2), arc=dos, vif=9, c=(0.42, 0.15, 0.45, 0))
    tournage(m, L((0.300, -0.30), (0.352, -0.20), (0.372, 0.015)), "Laque", cotes=max(4, n // 2), arc=face, vif=9, c=(0.42, 0.15, 0.45, 0))
    tournage(m, L((0.377, 0.125), (0.382, 0.29)), "Laque", cotes=max(4, n // 2), arc=face, vif=9, c=(0.42, 0.25, 0.45, 0))
    a = np.linspace(*face, (22, 14, 8, 5)[d])
    for z, e in ((0.020, 0.018), (0.120, 0.018)):           # l'ourlet de cuivre de la fente
        balayage(m, np.column_stack([0.378 * H * np.cos(a), 0.378 * H * np.sin(a), 0 * a + (z - 1.0) * H]), e * H, "Cuivre", cotes=(7, 5, 4, 3)[d], c=(0.6, 0.1, 0.85, 0))
    balayage(m, np.array([(0, -0.372, 0.03), (0, -0.386, 0.12), (0, -0.40, 0.29)]) * H - (0, 0, H), 0.020 * H, "Cuivre", cotes=(7, 5, 4, 3)[d], c=(0.6, 0.1, 0.85, 0))
    # dedans : le noir, et une braise qui veille
    tournage(m, L((0.0, 0.42), (0.350, 0.32), (0.352, -0.18), (0.290, -0.29)), "Strate", cotes=max(8, n // 2), vif=9, c=(0.0, 1.0, 0, 0))
    t = np.linspace(*face, (16, 10, 6, 4)[d])
    k, u = len(t), np.linspace(-1, 1, len(t))
    q = np.column_stack([0.361 * H * np.cos(t), 0.361 * H * np.sin(t)])            # devant le fond noir (0,352), derrière la laque (0,372)
    P = np.concatenate([np.column_stack([q, np.full(k, (z - 1.0) * H)]) for z in (0.005, 0.070, 0.145)])
    vif = np.concatenate([0.25 * (1 - u ** 2), (1 - np.abs(u) ** 2.6), 0.15 * (1 - u ** 2)]).clip(0, 1)
    j = np.arange(k - 1)
    f = np.concatenate([np.concatenate([np.stack([j, j + 1, j + k + 1], 1), np.stack([j, j + k + 1, j + k], 1)]) + k * i for i in range(2)])
    m.ajoute(P, f, P[:, (0, 2)], "Braise", n=np.tile(np.column_stack([np.cos(t), np.sin(t), 0 * t]), (3, 1)), c=np.column_stack([0 * vif + 0.5, 0 * vif, 0 * vif, vif]))
    # la crête, d'avant en arrière : une nervure
    u = np.linspace(-1, 1, (17, 11, 7, 5)[d])
    y, z = 0.415 * np.sin(u * 1.32), 0.33 + 0.62 * np.cos(u * 1.32) ** 0.62
    balayage(m, np.column_stack([0 * u, y * H, (z - 1.0) * H]), np.column_stack([np.full(len(u), 0.024 * H), (0.050 - 0.022 * u ** 2) * H]), "Cuivre", cotes=(8, 6, 4, 4)[d], haut=(1, 0, 0), c=(0.6, 0.1, 0.8, 0))
    for s in (-1, 1):                                       # charnières
        rivet(m, (s * 0.392 * H, 0.0, (0.21 - 1.0) * H), (s, 0, 0), 0.045 * H)
    if d < 3:                                               # la jugulaire : personne ne l'a rattachée
        for s, bout in ((-1, [(0.402, -0.03, 0.17), (0.415, -0.05, -0.06), (0.392, -0.08, -0.30), (0.360, -0.05, -0.52), (0.372, -0.02, -0.66)]),
                        (1, [(0.402, -0.03, 0.17), (0.418, -0.06, -0.05), (0.398, -0.10, -0.24), (0.385, -0.13, -0.37)])):
            q = courbe([(s * x * H, y * H, (z - 1.0) * H) for x, y, z in bout], (15, 9, 5)[d])
            balayage(m, q, np.tile((0.034 * H, 0.0075 * H), (len(q), 1)), "Toile", cotes=(8, 6, 4)[d], haut=(s, 0.25, 0), c=(0.30, 0.25, 0.7, 0))
            if s < 0:                                       # sa boucle de cuivre, au bout
                a = np.linspace(0, 2 * np.pi, (13, 9, 7)[d])[:-1]
                balayage(m, q[-1] + np.column_stack([0 * a, 0.045 * H * np.cos(a), -0.030 * H + 0.040 * H * np.sin(a)]), 0.008 * H, "Cuivre", cotes=(6, 5, 4)[d], ferme=True, haut=(1, 0, 0), c=(0.7, 0.05, 0.9, 0))
    if d < 2:
        for a, x in zip(r.uniform(0.4, 2.7, 9 if d == 0 else 4), r.uniform(0.47, 0.60, 9)):    # il est resté longtemps sous l'eau : des berniques sur le bord, derrière
            touffe = berniques(Maille(), r, 1, lambda k: (0, 0, 0), d, serre=0.045)
            m.joint(touffe, pose(x * H * np.cos(a), x * H * np.sin(a), (0.330 - 0.514 * (x - 0.402) - 1.0) * H, lacet=np.degrees(a) + 90, tangage=-62.8, e=H / 2.35))
        for i in range(13):                                 # treize rivets au front
            t = 2 * np.pi * (i + 0.5) / 13 - np.pi / 2
            rivet(m, (0.415 * H * np.cos(t), 0.415 * H * np.sin(t), (0.345 - 1.0) * H), (np.cos(t), np.sin(t), 0.1), 0.020 * H)
    m.joint(maillon(0.20 * H, 0.020 * H, d, matiere="Cuivre", large=0.9), pose(0, 0, -0.045 * H + 0.03))
    return m


def lanterne_geante(d=0):
    """La lampe des ancriers, haute de presque trois mètres, au bout de sa potence. Origine sur le nu du mur, à la hauteur de la potence ; la salle est vers -Y."""
    return _lanterne(d).deplacee(pose(e=LANTERNE_E))


def _lanterne(d):
    m = Maille()
    n = 11 if d == 0 else 6
    balayage(m, courbe([(0, 0.10, -0.85), (0, -0.42, -0.42), (0, -0.92, 0.10), (0, -1.22, 0.16), (0, -1.30, -0.06)], n), np.linspace(0.12, 0.055, n), "Cuivre", cotes=(8, 6, 5, 4)[d])
    balayage(m, courbe([(0, 0.10, 0.12), (0, -0.55, 0.14), (0, -1.20, 0.13)], n), np.linspace(0.085, 0.05, n), "Cuivre", cotes=(8, 6, 5, 4)[d])
    m.joint(lampe_seve(d, 4.3), pose(0, -1.30, -0.05))
    return m


LANTERNE_E = 2.1
LANTERNE_H = 10.4                          # hauteur de la potence
LANTERNE = np.array([0.0, -1.30, -1.35]) * LANTERNE_E      # où brille sa flamme
CASQUE_H, CASQUE_Z, CASQUE_Y = 3.1, 9.75, -2.25             # taille, sommet et avancée du casque géant
CASQUE = np.array([0.0, CASQUE_Y, CASQUE_Z - 0.62 * CASQUE_H])
FENTE = np.array([0.0, CASQUE_Y - 0.44 * CASQUE_H, CASQUE_Z - 0.93 * CASQUE_H])    # devant la braise du casque
ANCRE_E, ANCRE_Y = 1.24, -0.22
ANCRE = np.array([0.0, ANCRE_Y - 0.46 * ANCRE_E, 3.3 * ANCRE_E])


def enseigne_casque(d=0):
    """Le casque géant, pendu à une défense au-dessus de la porte qu'il garde. Origine au sol, sur le nu du mur ; la salle est vers -Y."""
    m, r = Maille(), alea("enseigne_casque")
    z, y = CASQUE_Z + 0.95, CASQUE_Y
    os_long(m, [(0, 0.45, z - 1.7), (0, -0.30, z - 0.55), (0, -1.15, z + 0.22), (0, y - 0.05, z + 0.34), (0, y - 0.85, z - 0.02)], 0.34, 0.15, r, d, cotes=11, haut=(1, 0, 0), pas=0.35, tete=0.55)
    for t in (0.0, 0.20):                                   # deux cercles serrés
        un = Maille()
        collier(un, (0, 0, 0), 0.25, d, h=0.07)
        m.joint(un, pose(0, y + 0.42 + t, z + 0.33, tangage=90))
    m.joint(chaine(3, 0.42, 0.042, d, haut=0.0, graine=2, matiere="Cuivre", large=0.62), pose(0, y, z + 0.14))
    m.joint(casque_geant(CASQUE_H, d), pose(0, y, CASQUE_Z, lacet=0, tangage=-5))
    return m


def ancre_murale(d=0):
    """L'ancre des ancriers contre le mur du quartier nu, un peu de travers : elle a servi. Origine au sol, sur le nu du mur."""
    m = Maille()
    m.joint(ancre(6.2 * ANCRE_E, d), pose(0, ANCRE_Y, 0.35, roulis=-7))
    return m


# ---- la salle de chaque gardien ---------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class RepereGeant:
    signe: str                             # silhouette, au mur et au sol
    mot: str                               # ce qu'on crie
    cote: str                              # entree, baie, sortie, reste
    couleur: tuple                         # teinte de sa lumière
    son: str                               # ce qu'on entend en s'approchant : le repère marche aussi les yeux fermés


REPERES = {
    "Le Casque rouge": (
        RepereGeant("lampe", "Lampe", "entree", (1.0, 0.70, 0.34), "bourdon_de_seve"),
        RepereGeant("chaine", "Chaîne", "baie", (0.20, 0.82, 0.84), "chaine_treize_mesures"),
        RepereGeant("casque", "Casque", "sortie", (1.0, 0.22, 0.12), "fer_vide"),
        RepereGeant("ancre", "Ancre", "reste", (0.86, 0.92, 1.0), "bois_qui_travaille"),
    ),
}
