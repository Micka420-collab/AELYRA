"""L'entrée d'un donjon. Elle met en garde, elle compte les personnes qui viennent, elle se souvient des premières.

Le bord du quai a cédé : une écaille d'Oréa affleure, deux côtes la gardent, un puits s'ouvre au milieu.
    le gardien      au-dessus de tout, plus grand que tout le monde ; sa braise suit le danger (0 à 4) ;
    les veilleuses  une lampe par place dans l'équipe ; il en brûle autant qu'il y a de personnes présentes ;
    la stèle        le nom du lieu, et celui de la première équipe, écrit en sève : elle brille tant qu'elle est fraîche.
Origine au centre du puits, sur le sol du quai ; on arrive par -Y. Tout tient dans un cercle de six mètres.
"""
from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from . import kit_arene as A, kit_equipe as E, kit_recit as R, lettres as L
from .formes import SOL, Maille, _normale_carte, accorde, alea, appareil, balayage, bloc, boite, courbe, os_long, pavage, plan, pose, retrait, tournage
from .kit import berniques, carapace, collier, corde, lampe_seve, pierres, rivet, sabot
from .kit_portes import chaine, maillon

HAUT = 0.72                                # quatre marches de dix-huit centimètres
R_PUITS, R_HAUT, R_SOCLE = 1.50, 3.15, 4.95
GRADINS = ((3.15, 3.75, 0.54), (3.75, 4.35, 0.36), (4.35, 4.95, 0.18))
R_VEILLEUSE, R_PIEU = 5.45, 5.75
STELE_Y, STELE_Z = 4.30, 2.86              # face avant et milieu de la stèle
STELE_A, STELE_B = 2.72, 2.28              # demi-largeur, demi-hauteur
CROISEE = np.array([0.0, 0.0, 9.05])       # là où les deux côtes se croisent
CASQUE_H, CASQUE_Z = 2.35, 7.75            # taille et sommet du gardien d'enseigne


def polaire(r0, z=0.0, a0=np.pi / 2):
    """Carte d'une couronne plate : (arc au rayon r0, rayon, hauteur). La couture est derrière, sous la stèle."""
    return lambda q: np.column_stack([q[:, 1] * np.cos(a0 + q[:, 0] / r0), q[:, 1] * np.sin(a0 + q[:, 0] / r0), z + q[:, 2]])


def _cylindre(r, a0=np.pi / 2, sens=1):
    """Carte d'un mur rond : (arc, hauteur, vers dehors si sens = 1, vers dedans sinon)."""
    return lambda q: np.column_stack([(r + sens * q[:, 2]) * np.cos(a0 + q[:, 0] / r), (r + sens * q[:, 2]) * np.sin(a0 + q[:, 0] / r), q[:, 1]])


def _arcs(p0, p1, k):
    return [(p0[0] + (p1[0] - p0[0]) * i / k, p0[1] + (p1[1] - p0[1]) * i / k) for i in range(k)]


# ---- le socle ---------------------------------------------------------------------------------------------------------------------
def socle(d=0):
    """Quatre marches d'ivoire autour d'une écaille du Titan, et le puits au milieu."""
    m, r = Maille(), alea("seuil_socle")
    for r0, r1, z in GRADINS:
        n = int(round(2 * np.pi * r1 / 1.25))
        a = np.linspace(0, 2 * np.pi, n + 1)
        a[1:-1] += r.uniform(-0.18, 0.18, n - 1) * (a[1] - a[0])
        k = (3, 2, 2, 1)[d]
        rm = (r0 + r1) / 2
        for u, v in zip(a, a[1:]):
            bloc(m, np.array(_arcs((u * rm, r0 - 0.03), (v * rm, r0 - 0.03), k) + [(v * rm, r0 - 0.03)] + _arcs((v * rm, r1), (u * rm, r1), k) + [(u * rm, r1)]), polaire(rm, z), r.uniform(-0.006, 0.006), "Calcaire", r, d=d, joint=0.007, biseau=0.030, fond=-0.06)
            bloc(m, np.array(_arcs((u * r1, z - 0.20), (v * r1, z - 0.20), k) + [(v * r1, z - 0.20)] + _arcs((v * r1, z + 0.002), (u * r1, z + 0.002), k) + [(u * r1, z + 0.002)]), _cylindre(r1), 0.0, "Calcaire", r, d=d, joint=0.007, biseau=0.026, fond=-0.06)
    liste = appareil(2 * np.pi * R_HAUT, HAUT - 0.50, 3, assises=(0.22, 0.24), longueurs=(0.7, 1.4), z0=0.0)
    pierres(m, [p + (0, 0.50) for p in liste], r, d, carte=_cylindre(R_HAUT - 0.03), biseau=0.024)
    rm = 2.35                                                # l'écaille affleure : plaques bombées, la sève dans les joints
    carapace(m, [p + (0, R_PUITS + 0.10) for p in pavage(2 * np.pi * rm, R_HAUT - R_PUITS - 0.10, 17, 11, relax=3)], polaire(rm, HAUT - 0.035), r, d, h=0.035, lueur=1.0, bombe=0.045)
    # le puits : une margelle de cuivre, un mur qui descend dans la brume
    liste = appareil(2 * np.pi * R_PUITS, HAUT + 0.62, 7, assises=(0.24, 0.34), longueurs=(0.45, 0.9), z0=-0.60)
    if d < 3:
        pierres(m, liste, r, min(d + 1, 3), carte=_cylindre(R_PUITS + 0.03, sens=-1))
    n = (48, 30, 18, 12)[d]
    t = np.linspace(0, 2 * np.pi, n, endpoint=False)
    for rr, z, e in ((R_PUITS + 0.09, HAUT + 0.035, 0.105), (R_PUITS + 0.30, HAUT + 0.005, 0.035)):
        balayage(m, np.column_stack([rr * np.cos(t), rr * np.sin(t), 0 * t + z]), e, "Cuivre", cotes=(9, 7, 5, 4)[d], ferme=True, haut=(0, 0, 1), c=(0.55, 0.12, 0.7, 0))
    if d < 2:
        for i in range(13):                                  # treize rivets : la ronde complète
            u = 2 * np.pi * i / 13 + 0.12
            rivet(m, (R_PUITS + 0.09) * np.array([np.cos(u), np.sin(u), 0]) + (0, 0, HAUT + 0.13), (0, 0, 1), 0.035)
    # l'échelle, et ses deux montants : ils dépassent juste assez pour s'y tenir, jamais devant les noms de la stèle
    for s in (-1, 1):
        balayage(m, courbe([(s * 0.26, R_PUITS - 0.16, -0.7), (s * 0.26, R_PUITS - 0.16, HAUT + 0.22), (s * 0.27, R_PUITS + 0.03, HAUT + 0.47), (s * 0.28, R_PUITS + 0.34, HAUT + 0.38), (s * 0.28, R_PUITS + 0.42, HAUT - 0.02)], (15, 10, 6, 4)[d]), 0.042, "Cuivre", cotes=(8, 6, 4, 4)[d], c=(0.6, 0.1, 0.8, 0))
    for k in range(5 if d < 3 else 0):
        z = HAUT + 0.12 - 0.30 * k
        balayage(m, [(-0.27, R_PUITS - 0.16, z), (0.27, R_PUITS - 0.16, z)], 0.027, "Bois", cotes=(7, 5, 4, 4)[d], c=(0.5, 0.1, 0.8, 0))
    return m


def releve(d=0):
    """La question, posée au sol devant le puits, à lire en arrivant."""
    m = Maille()
    return L.texte(m, "RELÈVE ?", lambda q: np.column_stack([q[:, 0], q[:, 1] - 2.42, HAUT + 0.022 + q[:, 2]]), 0.30, L.TITRE, 0.012, "Seve", (0.5, 0, 0, 1.0), d, espace=0.10)


def vantail(d=0):
    """Demi-lune de la trappe, planches et cuivre. Charnière le long de Y à l'origine ; fermée, elle s'étend vers -X jusqu'au milieu du puits."""
    m, r = Maille(), alea("vantail_trappe")
    R0, e = R_PUITS + 0.03, 0.035
    demi = lambda u: np.sqrt(np.maximum(R0 ** 2 - (np.asarray(u) + R0) ** 2, 0.0))
    x = np.concatenate([np.linspace(-R0, -0.32, 6), [-0.05]])
    for a, b in zip(x, x[1:]):
        u = np.linspace(a + 0.007, b - 0.007, 4 if d < 2 else 2)
        p = np.concatenate([np.column_stack([u, -demi(u)]), np.column_stack([u, demi(u)])[::-1]])
        ton = r.uniform(0.35, 0.65)
        for s in (1, -1):                                   # dessus et dessous
            carte = plan((0, 0, 0), (1, 0, 0), (0, s, 0), (0, 0, s))
            bloc(m, p if s > 0 else (p * (1, -1))[::-1], carte, e, "Bois", r, d=d, joint=0.003, biseau=0.009, fond=0.0, tourne=np.pi / 2, ton=ton)
    n = (30, 18, 12, 8)[d]
    t = np.linspace(-np.pi / 2, np.pi / 2, n)
    balayage(m, np.column_stack([-R0 + R0 * np.cos(t), R0 * np.sin(t), 0 * t]), 0.050, "Cuivre", cotes=(8, 6, 4, 4)[d], c=(0.55, 0.1, 0.8, 0))
    balayage(m, [(-R0, -R0, 0), (-R0, 0, 0), (-R0, R0, 0)], 0.042, "Cuivre", cotes=(8, 6, 4, 4)[d], c=(0.55, 0.1, 0.8, 0))
    for y in (-0.62, 0.62) if d < 3 else ():                # les pentures
        for z in (0.050, -0.050):
            balayage(m, courbe([(0.05, y * 0.55, z * 0.6), (-0.35, y * 0.72, z), (-R0 + 0.12, y * 1.25, z)], (8, 5, 3)[d]), np.tile((0.045, 0.012), ((8, 5, 3)[d], 1)), "Cuivre", cotes=(6, 5, 4)[d], haut=(0, 0, 1), c=(0.6, 0.1, 0.85, 0))
    if d < 2:
        a = np.linspace(0, 2 * np.pi, 13)
        balayage(m, np.column_stack([-R0 + 0.30 + 0.13 * np.cos(a), 0 * a, 0.055 + 0.13 + 0.13 * np.sin(a) - 0.02]), 0.022, "Fer", cotes=6, c=(0.6, 0.1, 0.9, 0))
    return m


# ---- les côtes et le gardien d'enseigne ----------------------------------------------------------------------------------------------
def cotes(d=0):
    """Deux côtes sorties du quai, croisées au-dessus du puits et liées. L'une est plus longue : elles n'étaient pas de la même bête."""
    m, r = Maille(), alea("seuil_cotes")
    for s, y, h, l in ((-1, 0.34, 1.0, 2.3), (1, -0.34, 0.97, 1.2)):
        q = [(s * 5.00, y, -0.8), (s * 5.42, y, 1.0), (s * 5.36, y, 3.2), (s * 4.62, y, 5.5), (s * 3.05, y, 7.55 * h), (s * 1.05, y * 0.95, 8.80 * h), (-s * l * 0.5, y * 0.9, 9.50 * h), (-s * l, y * 0.8, 10.25 * h)]
        os_long(m, q, 0.56, 0.035, r, d, cotes=16, haut=(0, 1, 0), pas=0.42, tete=0.45)
        sabot(m, (s * 5.28, y, 0.0), 0.66, d)
        for t, z in ((5.42, 2.35), (5.42, 2.62), (5.18, 3.75)):    # deux cercles serrés, un à l'écart
            collier(m, (s * t, y, z), 0.50, d, h=0.085)
    if d < 3:                                               # la ligature : quatre tours dans un sens, quatre dans l'autre, et les bouts qui retombent
        n = (60, 32, 18)[d]
        a = np.linspace(0, 2 * np.pi * 4, n * 2)
        for g in (-1, 1):
            av = np.linspace(-0.20, 0.20, len(a))
            u, v = np.array([np.cos(0.9 * g), 0.0, np.sin(0.9 * g)]), np.array([-np.sin(0.9 * g), 0.0, np.cos(0.9 * g)])
            corde(m, CROISEE + (0, 0, -0.16) + np.outer(av, u) + np.outer(0.50 * np.cos(a), v) + np.outer(0.66 * np.sin(a), (0, 1.0, 0)), 0.043, d)
        for x, y, l in ((0.42, -0.50, 1.7), (-0.35, 0.52, 2.4), (0.20, 0.56, 1.1)):
            corde(m, courbe([(x, y, 9.0), (x * 1.3, y * 1.15, 9.0 - l * 0.4), (x * 1.2, y * 1.2, 9.0 - l)], 9), 0.034, d)
    if d < 2:
        for s in (-1, 1):
            berniques(m, r, 7 if d == 0 else 3, lambda k, s=s: (s * (5.33 + r.uniform(-0.12, 0.12)), (0.34 if s < 0 else -0.34) - 0.50, r.uniform(0.5, 1.9)), d, serre=0.09)
    return m


def gardien_enseigne(d=0):
    """Le casque rouge, pendu à la croisée. Origine à la croisée : c'est là qu'il se balance."""
    m = Maille()
    l = CROISEE[2] - CASQUE_Z - 0.05
    m.joint(chaine(3, (l + 0.55) / 2.75, 0.055, d, haut=0.18, etai=False, graine=4, large=0.62))
    m.joint(E.casque_geant(CASQUE_H, d), pose(0, 0, CASQUE_Z - CROISEE[2], tangage=-4))
    return m


# ---- la stèle ---------------------------------------------------------------------------------------------------------------------------
FACE = plan((0, STELE_Y, STELE_Z), (1, 0, 0), (0, 0, 1), (0, -1, 0))
CREUX = -0.075                             # le fond sombre où l'on écrit


def contour_stele(n=64):
    """Le bord d'une écaille : presque ronde, un peu lourde du bas, jamais régulière."""
    t = np.linspace(0, 2 * np.pi, n, endpoint=False)
    c, s = np.cos(t), np.sin(t)
    k = 1 + 0.022 * np.cos(3 * t + 0.8) + 0.012 * np.cos(5 * t + 2.0)
    return np.column_stack([STELE_A * k * np.sign(c) * np.abs(c) ** 0.76, STELE_B * k * np.sign(s) * np.abs(s) ** 0.80])


def moulure(m, poly, carte, profil, matiere, c=(0.5, 0, 0.3, 0), uv=1.0):
    """Suite de bandes le long d'un contour : `profil` donne (retrait, hauteur), du dehors vers le dedans."""
    k = len(poly)
    j = np.arange(k)
    lg = np.concatenate([[0], np.cumsum(np.linalg.norm(np.roll(poly, -1, 0) - poly, axis=1))])
    v = 0.0
    ici = np.append(j, 0)                                  # la dernière colonne répète la première : la texture se raccorde sans se tasser
    for (r0, h0), (r1, h1) in zip(profil, profil[1:]):
        a, b = retrait(poly, r0), retrait(poly, r1)
        P = np.concatenate([carte(np.column_stack([a, np.full(k, h0)]))[ici], carte(np.column_stack([b, np.full(k, h1)]))[ici]])
        w = float(np.hypot(r1 - r0, h1 - h0))
        dehors = carte(np.column_stack([poly, 0 * j])) - carte(np.column_stack([retrait(poly, 1e-2), 0 * j]))
        dehors /= np.linalg.norm(dehors, axis=1, keepdims=True).clip(1e-12)
        nz = _normale_carte(carte, poly, 0.0)
        N = (nz * (r1 - r0) + dehors * (h1 - h0)) / max(w, 1e-9) if r1 >= r0 else nz
        N = np.where((N * nz).sum(1, keepdims=True) < -1e-6, -N, N) if r1 > r0 + 1e-9 else np.sign(h1 - h0 or 1) * -dehors if h1 < h0 else dehors
        T = np.concatenate([np.stack([j, j + 1, k + j + 2], 1), np.stack([j, k + j + 2, k + j + 1], 1)])
        U = np.column_stack([np.tile(lg * max(1, round(lg[-1] / uv)) * uv / lg[-1], 2), np.concatenate([np.full(k + 1, v), np.full(k + 1, v + w)])]) / uv
        creux = 0.55 if h1 < 0 or h0 < 0 else 0.0
        N = np.tile(N[ici], (2, 1))
        m.ajoute(P, accorde(P, T, N), U, matiere, n=N, c=np.tile((c[0], max(c[1], creux), c[2], c[3]), (2 * k + 2, 1)))
        v += w
    return m


def stele(d=0):
    """Une écaille dressée, tenue par trois griffes comme une lampe. Son fond noir attend les noms."""
    m, r = Maille(), alea("seuil_stele")
    p = contour_stele((72, 44, 24, 14)[d])
    stries = [(0.0, -0.42), (0.0, -0.06), (0.05, 0.0), (0.15, 0.035), (0.17, 0.005), (0.27, 0.050), (0.29, 0.015), (0.39, 0.060), (0.45, 0.052), (0.47, CREUX)] if d < 2 else [(0.0, -0.42), (0.0, -0.05), (0.40, 0.05), (0.47, CREUX)]
    moulure(m, p, FACE, stries, "Ecaille", (0.55, 0.0, 0.5, 0), uv=2.0)
    dos = FACE(np.column_stack([p[::-1], np.full(len(p), -0.42)]))
    m.ajoute(dos, [(0, i, i + 1) for i in range(1, len(p) - 1)], p[::-1] / 2, "Ecaille", n=np.tile((0, 1.0, 0), (len(p), 1)), c=np.tile((0.35, 0.35, 0, 0), (len(p), 1)))
    # le pied : deux assises qui rattrapent les marches
    for l, z0, z1, y0, y1 in ((4.7, -0.10, 0.46, -0.66, 0.95), (3.9, 0.40, 0.84, -0.42, 0.80)):
        boite(m, (l, y1 - y0, z1 - z0), "Calcaire", o=(0, STELE_Y + 0.2 + (y0 + y1) / 2, (z0 + z1) / 2), biseau=0.05, d=d, r=r)
    # trois griffes de cuivre : elles tiennent le cadre, jamais les lettres
    for g, z1 in ((-1, 3.62), (1, 3.40)):
        q = [(g * 3.10, STELE_Y + 0.30, -0.30), (g * 3.16, STELE_Y + 0.12, 1.15), (g * 3.02, STELE_Y - 0.06, 2.45), (g * 2.74, STELE_Y - 0.16, z1 - 0.25), (g * 2.42, STELE_Y - 0.13, z1 + 0.18)]
        balayage(m, courbe(q, (13, 9, 6, 4)[d]), np.linspace(0.16, 0.05, (13, 9, 6, 4)[d]), "Cuivre", cotes=(9, 7, 5, 4)[d], c=(0.6, 0.1, 0.75, 0))
    balayage(m, courbe([(0.15, STELE_Y + 0.62, 2.6), (0.15, STELE_Y + 0.66, 4.4), (0.12, STELE_Y + 0.34, 5.42), (0.08, STELE_Y - 0.10, 5.28), (0.05, STELE_Y - 0.12, 4.86)], (13, 9, 6, 4)[d]), np.linspace(0.14, 0.055, (13, 9, 6, 4)[d]), "Cuivre", cotes=(9, 7, 5, 4)[d], c=(0.6, 0.1, 0.75, 0))
    return m


def stele_fond(d=0):
    """La roche noire où l'on écrit. Un module à part : elle reste sombre et mouillée pendant que le cadre verdit."""
    q = retrait(contour_stele((72, 44, 24, 14)[d]), 0.462)
    return Maille().ajoute(FACE(np.column_stack([q, np.full(len(q), CREUX)])), [(0, i, i + 1) for i in range(1, len(q) - 1)], q / 3, "Strate", n=np.tile((0, -1.0, 0), (len(q), 1)), c=np.tile((0.0, 1.0, 0, 0), (len(q), 1)))


# (nom de la ligne, hauteur du bas des capitales, taille, police, largeur utile)
LIGNES = (
    ("titre", 0.66, 0.300, L.TITRE, 3.70),
    ("sous_titre", 0.36, 0.150, L.ITALIQUE, 3.6),
    ("entete", -0.05, 0.125, L.TITRE, 3.4),
    ("equipe", -0.345, 0.165, L.TITRE, 3.7),
    ("date", -1.365, 0.088, L.TEXTE, 2.9),
    ("seul", -1.525, 0.088, L.TEXTE, 2.6),
    ("suite", -1.680, 0.078, L.ITALIQUE, 2.2),
)
PAS_EQUIPE = 0.272                         # quatre rangs au plus ; au-delà de quatre personnes, deux colonnes


def ligne(nom):
    return next(l for l in LIGNES if l[0] == nom)


def ecrit(m, nom, phrase, matiere, c, d=0, epais=0.030, dy=0.0, dx=0.0, large=None):
    """Une ligne de la stèle, réduite si elle dépasse. Rend la taille gardée."""
    _, y, haut, police, l = ligne(nom)
    l = large or l
    vraie = L.largeur(phrase, police, haut, 0.05)
    k = min(1.0, l / vraie) if vraie else 1.0
    L.texte(m, phrase, lambda q: FACE(q + (0, 0, CREUX)), haut * k, police, epais, matiere, c, d, espace=0.05, x=dx, y=y + dy + haut * (1 - k) / 2)
    return haut * k


def stele_lieu(titre, sous_titre, signe=None, d=0):
    """Ce qui ne change jamais : l'emblème du gardien, le nom du lieu, trois lignes de marée, « Première relève »."""
    m = Maille()
    ivoire, pale, cuivre = (1.0, 0.0, 0.6, 0), (0.55, 0.0, 0.3, 0), (0.85, 0.0, 0.95, 0)
    if signe and d < 3:
        L.releve(m, [a * 0.33 + (0, 1.32) for a in E.signe(signe, (14, 9, 6)[d])], lambda q: FACE(q + (0, 0, CREUX)), 0.035, "Os", ivoire, d=d)
    ecrit(m, "titre", titre, "Os", ivoire, d, 0.040)
    ecrit(m, "sous_titre", sous_titre, "Os", pale, d, 0.018)
    for k, l in enumerate((0.95, 1.25, 0.75) if d < 3 else ()):    # les trois lignes de marée de l'emblème
        x = np.linspace(-l, l, (41, 21, 11)[d])
        z = 0.235 - 0.052 * k + 0.012 * np.sin(x * 8 + 1.7 * k)
        balayage(m, FACE(np.column_stack([x + 0.10 * (k - 1), z, 0 * x + CREUX + 0.006])), 0.0085, "Cuivre", cotes=4, c=cuivre)
    ecrit(m, "entete", "PREMIÈRE RELÈVE", "Os", pale, d, 0.020)
    return m


def stele_noms(noms, date="", seul="", suite="", d=0):
    """Ce que le serveur dicte. Le jeu écrit ces lignes lui-même, aux mêmes places ; ce module sert aux images."""
    m = Maille()
    colonnes = 1 if len(noms) <= 4 else 2
    for i, n in enumerate(noms):
        k, c = divmod(i, colonnes)
        ecrit(m, "equipe", n.upper(), "Seve", (0.5, 0, 0, 1.0), d, 0.030, dy=-k * PAS_EQUIPE, dx=(c - (colonnes - 1) / 2) * 1.95, large=None if colonnes == 1 else 1.8)
    for nom, t in (("date", date), ("seul", seul), ("suite", suite)):
        if t:
            ecrit(m, nom, t, "Os", (0.45, 0.0, 0.3, 0), d, 0.010)
    return m


# ---- ce qui compte les personnes ------------------------------------------------------------------------------------------------------------
def veilleuse(d=0):
    """Une corne d'os plantée au bord du chemin ; la lampe pend du côté de +Y, vers le puits."""
    m, r = Maille(), alea("veilleuse")
    n = (13, 9, 6, 5)[d]
    os_long(m, [(0, 0.0, -0.35), (0, -0.14, 0.7), (0, -0.16, 1.6), (0, 0.10, 2.45), (0, 0.55, 2.86), (0, 0.88, 2.80)], 0.135, 0.045, r, d, cotes=9, haut=(1, 0, 0), pas=0.26, tete=0.7)
    sabot(m, (0, -0.02, 0.0), 0.18, d)
    for z in (1.10, 1.20, 1.55):
        collier(m, (0, -0.165, z), 0.118, d, h=0.032)
    balayage(m, courbe([(0, 0.86, 2.80), (0, 0.90, 2.72), (0, 0.90, 2.64)], max(3, n // 3)), 0.018, "Cuivre", cotes=5, c=(0.7, 0, 0.8, 0))
    return m


LAMPE_V = np.array([0.0, 0.90, 2.64])      # d'où pend la lampe d'une veilleuse


def veilleuse_lampe(d=0):
    return lampe_seve(d, 1.55)


def pieu(v=0, vide=False, d=0):
    """Un garde qui n'a pas été relevé : un pieu, un casque, une gamelle. Le treizième pieu est nu, et poli par les mains."""
    m, r = Maille(), alea("seuil_pieu", v, vide)
    p = r.uniform(-0.09, 0.09, 2)
    h = 1.62 + r.uniform(-0.10, 0.14)
    os_long(m, [(0, 0, -0.35), (p[0] * 0.6, p[1] * 0.6, 0.8), (p[0], p[1], h)], 0.078, 0.046, r, d, cotes=8, pas=0.24, tete=0.9 if not vide else 0.3)
    for z in (1.12, 1.20, 0.86):
        k = z / h
        collier(m, (p[0] * k, p[1] * k, z), 0.062, d, h=0.022)
    if not vide:
        m.joint(R.casque(d), pose(p[0], p[1], h - 0.12, lacet=r.uniform(-28, 28), tangage=r.uniform(-9, 9), roulis=r.uniform(-9, 9), e=1.12))
    else:
        balayage(m, courbe([(p[0], p[1] - 0.05, 1.42), (p[0], p[1] - 0.17, 1.40), (p[0], p[1] - 0.19, 1.50)], 6 if d < 2 else 3), 0.012, "Cuivre", cotes=5, c=(0.9, 0, 0.9, 0))
    if d < 3:
        un = Maille()
        tournage(un, [(0.0, 0.0), (0.085, 0.0), (0.110, 0.080), (0.102, 0.080), (0.084, 0.045), (0.0, 0.045)], "Fer", cotes=(14, 10, 7)[d], c=(0.7, 0.1, 0.8, 0))
        m.joint(un, pose(0.24 if v % 2 else -0.22, -0.20, 0.0, e=1.2))
    return m


def maillon_echoue(d=0):
    """Un maillon de l'ancienne chaîne, à demi avalé par le quai."""
    return maillon(2.7, 0.26, d, etai=True, matiere="Fer", large=0.62)


# ---- ce que chaque donjon dit de lui ------------------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Seuil:
    donjon: str
    titre: str
    signe: str | None
    souffle: tuple                         # couleur de ce qui monte du puits
    braise: tuple                          # couleur de l'oeil du gardien


SEUILS = {"dg_underways": Seuil("dg_underways", "LES MAILLONS D’ORÉA", "casque", (0.10, 0.80, 0.78), (1.0, 0.20, 0.05))}
