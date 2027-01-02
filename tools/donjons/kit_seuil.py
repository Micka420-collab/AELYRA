"""L'entrée d'un donjon. Elle met en garde, elle compte les personnes qui viennent, elle se souvient des premières.

Le bord du quai a cédé : une écaille d'Oréa affleure, deux côtes la gardent, un puits s'ouvre au milieu.
    les marches     portent l'avertissement du héraut, une phrase par marche ; la dernière ne s'allume que si le danger est grand ;
    le gardien      au-dessus de tout, plus grand que tout le monde ; sa braise suit le danger (0 à 4) ;
    les veilleuses  une lampe par place dans l'équipe ; il en brûle autant qu'il y a de personnes présentes ;
    la trappe       on l'a griffée de l'intérieur, et on y a compté les rondes ;
    la stèle        le nom du lieu, et celui de la première équipe, écrit en sève : elle brille tant qu'elle est fraîche ;
    la relique      derrière la stèle, pour qui prend le temps d'en faire le tour.
Origine au centre du puits, sur le sol du quai ; on arrive par -Y. Tout tient dans un cercle de six mètres.
"""
from __future__ import annotations

from dataclasses import dataclass
from functools import cache

import numpy as np

from . import kit_equipe as E, kit_garnison as W, lettres as L
from .bruits import lisse, volume
from .etoffe import Derriere, Banniere, HAMPE, Usure, hampe
from .ferrures import anneau, balane, bernique, boulon, chainette, clou, collier, corde, enlace, ligature, sabot, touche
from .formes import SOL, TUILE_M, Maille, _unite, accorde, alea, appareil, balayage, bloc, boite, coupe_convexe, courbe, normales, os_long, pavage, plan, pose, retrait, tournage
from .kit import carapace, lampe_seve, pierres
from .kit_portes import RONGE, maillon, pas_de_chaine

HAUT = 0.72                                # quatre marches de dix-huit centimètres
R_PUITS, R_HAUT, R_SOCLE = 1.50, 3.15, 4.95
GRADINS = ((3.15, 3.75, 0.54), (3.75, 4.35, 0.36), (4.35, 4.95, 0.18))
R_VEILLEUSE, R_PIEU = 5.45, 5.72
DEMI_SEUIL = np.radians(17.5)              # la pierre où l'on se tient avant de descendre : demi-angle, rayons
R_SEUIL = (1.90, 3.12)
STELE_Y, STELE_Z = 3.95, 2.86              # face avant et milieu de la stèle : il reste un mètre libre pour en faire le tour
STELE_A, STELE_B = 2.72, 2.28              # demi-largeur, demi-hauteur
CASQUE_H, CASQUE_Z = 2.35, 7.72            # taille et sommet du gardien d'enseigne
GONDS = (0.36, 1.72, HAUT + 0.190)         # demi-écart, abscisse et hauteur de l'axe des vantaux : dehors, sinon le bois mordrait la margelle


def polaire(r0, z=0.0, a0=np.pi / 2):
    """Carte d'une couronne plate : (arc au rayon r0, rayon, hauteur). La couture est derrière, sous la stèle."""
    return lambda q: np.column_stack([q[:, 1] * np.cos(a0 + q[:, 0] / r0), q[:, 1] * np.sin(a0 + q[:, 0] / r0), z + q[:, 2]])


def _cylindre(r, a0=np.pi / 2, sens=1):
    """Carte d'un mur rond : (arc, hauteur, vers dehors si sens = 1, vers dedans sinon)."""
    return lambda q: np.column_stack([(r + sens * q[:, 2]) * np.cos(a0 + q[:, 0] / r), (r + sens * q[:, 2]) * np.sin(a0 + q[:, 0] / r), q[:, 1]])


def _arcs(p0, p1, k):
    return [(p0[0] + (p1[0] - p0[0]) * i / k, p0[1] + (p1[1] - p0[1]) * i / k) for i in range(k)]


def pierre_libre(m, taille, place=None, matiere="Calcaire", r=None, d=0, arrondi=0.035, houle=0.007, ton=None, pas=(0.035, 0.13, 0.5, 9.0)):
    """Un bloc posé là, entier : arêtes roulées par l'usage, faces qui ondulent, éclats. Centré sur l'origine de `place`."""
    r = r or alea("pierre_libre", *np.round(taille, 3).tolist())
    s = np.asarray(taille, float) / 2
    ton, g, tuile = r.uniform(0.3, 0.75) if ton is None else ton, r.uniform(0, 50), TUILE_M.get(matiere, 1.0)
    un = Maille()
    for k in range(3):
        i, j = [x for x in range(3) if x != k]
        a, b = (np.unique(np.concatenate([np.linspace(-s[x], s[x], max(2, int(2 * s[x] / pas[d]) + 1)), *([[-s[x] + 0.5 * arrondi, s[x] - 0.5 * arrondi]] if d < 2 else [])])) for x in (i, j))
        A, B = np.meshgrid(a, b, indexing="ij")
        n = np.arange(A.size).reshape(A.shape)
        t = np.concatenate([np.stack([n[:-1, :-1].ravel(), n[1:, :-1].ravel(), n[1:, 1:].ravel()], 1), np.stack([n[:-1, :-1].ravel(), n[1:, 1:].ravel(), n[:-1, 1:].ravel()], 1)])
        for e in (-1, 1):
            p = np.zeros((A.size, 3))
            p[:, i], p[:, j], p[:, k] = A.ravel(), B.ravel(), e * s[k]
            uv = np.column_stack([p[:, i], p[:, j]]) / tuile + r.uniform(0, 1, 2)
            vers = np.zeros((len(p), 3)); vers[:, k] = e
            vif = np.zeros(len(p))
            if d < 3:
                c = np.clip(p, -s + arrondi, s - arrondi)        # une boîte arrondie, puis le temps
                o = p - c
                l = np.linalg.norm(o, axis=1, keepdims=True).clip(1e-9)
                vers = o / l
                q = c + vers * arrondi
                h = houle * volume(q + g, 0.30, 3, 5) + 0.4 * houle * volume(q + g, 0.08, 2, 6)
                au_bord = np.sort(np.abs(p) / s, axis=1)[:, 1]
                eclat = np.clip(volume(q + g, 0.085, 2, 9) - 0.30, 0, 1) * lisse(s[k] * 0 + au_bord, 0.80, 0.98)
                p = q + vers * (h - 0.055 * eclat)[:, None]
                vif = lisse(au_bord, 0.86, 1.0) * (1 - 2.5 * eclat).clip(0, 1)
            co = np.column_stack([np.full(len(p), ton) + (0.10 * volume(p + g, 0.5, 2, 3) if d < 3 else 0), 0.12 + (0.5 * np.clip(-volume(p + g, 0.12, 2, 8), 0, 1) if d < 3 else 0 * vif), 0.55 * vif, 0 * vif])
            un.ajoute(p, accorde(p, t, vers), uv, matiere, n=None, c=np.clip(co, 0, 1))
    return m.joint(un, place)


# ---- le socle et ses marches gravées --------------------------------------------------------------------------------------------------
CAPITALE = 0.080                           # hauteur des lettres sur les marches : on les lit à sept mètres
DECOUPE = {0: (3, 6), 1: (2, 5), 2: (4, 7)}     # après quels mots tombent les joints des longues pierres


def _bande(phrase, k):
    """Demi-angle que la phrase occupe sur sa marche, marge comprise."""
    return (L.largeur(phrase, L.TITRE, CAPITALE, 0.06) / 2 + 0.16) / GRADINS[2 - k][1]


def _use(m):
    """Huit siècles de pas : le milieu des marches, du côté de l'arrivée, est creusé et clair ; le pied de chaque marche a gardé sa terre."""
    for i, (p, n, uv, c, t, mat) in enumerate(m.lots):
        if mat != "Calcaire":
            continue
        p, c = np.array(p, float), np.array(c, float)
        ray = np.hypot(p[:, 0], p[:, 1])
        pas = np.exp(-(p[:, 0] / 0.72) ** 2) * (p[:, 1] < -2.5)
        dessus = lisse(n[:, 2], 0.6, 0.95)
        p[:, 2] -= 0.006 * pas * dessus * lisse(ray, 3.17, 3.30)
        pied = np.zeros(len(p))
        for r0, r1, z in GRADINS:                           # dans l'angle entre une marche et la suivante
            pied = np.maximum(pied, np.exp(-np.clip(ray - r0, 0, 9) / 0.055) * (np.abs(p[:, 2] - z) < 0.05) * (ray > r0 - 0.04))
            pied = np.maximum(pied, 0.8 * np.exp(-np.clip(p[:, 2] - (z - 0.18), 0, 9) / 0.035) * (np.abs(ray - r1) < 0.05))
        sale = pied * (0.6 + 0.5 * volume(p, 0.30, 2, 4)) * (1 - 0.7 * pas)
        c[:, 0] = np.clip(c[:, 0] + 0.16 * pas * dessus - 0.18 * sale, 0, 1)
        c[:, 1] = np.clip(c[:, 1] * (1 - 0.6 * pas * dessus) + 0.75 * sale, 0, 1)
        c[:, 2] = np.clip(c[:, 2] + 0.30 * pas * dessus, 0, 1)
        m.lots[i] = (p, n, uv, c, t, mat)
    return m


def socle(phrases=(), d=0):
    """Quatre marches d'ivoire autour d'une écaille du Titan. La place des pierres gravées reste libre."""
    m, r = Maille(), alea("seuil_socle")
    for k, (r0, r1, z) in enumerate(GRADINS):
        n = int(round(2 * np.pi * r1 / 1.25))
        a = np.linspace(0, 2 * np.pi, n + 1)
        a[1:-1] += r.uniform(-0.18, 0.18, n - 1) * (a[1] - a[0])
        e = (3, 2, 2, 1)[d]
        rm = (r0 + r1) / 2
        for u, v in zip(a, a[1:]):
            bloc(m, np.array(_arcs((u * rm, r0 - 0.03), (v * rm, r0 - 0.03), e) + [(v * rm, r0 - 0.03)] + _arcs((v * rm, r1), (u * rm, r1), e) + [(u * rm, r1)]), polaire(rm, z), r.uniform(-0.006, 0.0), "Calcaire", r, d=d, joint=0.007, biseau=0.030, fond=-0.06)
        g = _bande(phrases[2 - k], 2 - k) if len(phrases) > 2 - k else 0.0      # la contremarche : d'un bord de la phrase à l'autre, par derrière
        n = int(round((2 * np.pi - 2 * g) * r1 / 1.25))
        a = np.linspace(-np.pi + g, np.pi - g, n + 1)
        a[1:-1] += r.uniform(-0.18, 0.18, n - 1) * (a[1] - a[0])
        for u, v in zip(a, a[1:]):
            bloc(m, np.array(_arcs((u * r1, z - 0.20), (v * r1, z - 0.20), e) + [(v * r1, z - 0.20)] + _arcs((v * r1, z + 0.002), (u * r1, z + 0.002), e) + [(u * r1, z + 0.002)]), _cylindre(r1), -0.004 if d else 0.0, "Calcaire", r, d=d, joint=0.007, biseau=0.026, fond=-0.06)
    liste = appareil(2 * np.pi * R_HAUT, HAUT - 0.50, 3, assises=(0.22, 0.24), longueurs=(0.7, 1.4), z0=0.0)
    pierres(m, [p + (0, 0.50) for p in liste], r, d, carte=_cylindre(R_HAUT - 0.03), biseau=0.024)
    _use(m)
    rm = 2.35                                                # l'écaille affleure : plaques bombées, la sève dans les joints ; on en a retaillé une pour le seuil
    plaques, s = [], DEMI_SEUIL * rm
    for p in pavage(2 * np.pi * rm, R_HAUT - R_PUITS - 0.10, 17, 11, relax=3):
        p = p + (-np.pi * rm, R_PUITS + 0.10)
        if p[:, 0].max() < -s or p[:, 0].min() > s:
            plaques.append(p)
        else:
            plaques += [q for q in (coupe_convexe(p, 1, 0, -s), coupe_convexe(p, -1, 0, -s)) if len(q) > 2 and np.ptp(q[:, 0]) > 0.10]
    carapace(m, plaques, polaire(rm, HAUT - 0.035, -np.pi / 2), r, d, h=0.035, lueur=1.0, bombe=0.045)
    return m


def _ebreche(x0, x1, z0, z1, r, d, n=5, gros=(0.008, 0.016)):
    """Le contour d'une longue pierre dressée : droit de loin ; de près, des bords qui tremblent et des éclats partis."""
    from shapely import affinity
    from shapely.geometry import Point, Polygon
    if d:
        return Polygon([(x0, z0), (x1, z0), (x1, z1), (x0, z1)])
    q = []
    for (a, b), (e, f), (u, v) in (((x0, z0), (x1, z0), (0, 1)), ((x1, z0), (x1, z1), (-1, 0)), ((x1, z1), (x0, z1), (0, -1)), ((x0, z1), (x0, z0), (1, 0))):
        k = max(2, int(np.hypot(e - a, f - b) / 0.06))
        t = np.arange(k) / k
        w = np.abs(r.normal(0, 0.0016, k))
        q.append(np.column_stack([a + (e - a) * t + u * w, b + (f - b) * t + v * w]))
    p = Polygon(np.vstack(q))
    for _ in range(n):
        x, e = r.uniform(x0, x1), r.uniform(*gros)
        g = affinity.rotate(affinity.scale(Point(0, 0).buffer(e, quad_segs=3), r.uniform(1.0, 2.6), r.uniform(0.6, 1.0)), r.uniform(-25, 25))
        p = p.difference(affinity.translate(g, x, z1 if r.random() < 0.75 else z0))
    return p if p.geom_type == "Polygon" else max(p.geoms, key=lambda g: g.area)


def marche_gravee(k, phrase, ardente=False, d=0):
    """La contremarche `k`, du bas vers le haut : trois longues pierres dressées, et la phrase du héraut taillée dedans, du cuivre coulé au fond.
    `ardente` : le fond des lettres est de braise ; éteinte, on la dirait noircie par un feu, et on passe sans la lire."""
    from shapely.geometry import box
    m, r = Maille(), alea("marche_gravee", k, phrase)
    _, r1, z = GRADINS[2 - k]
    R = r1 + 0.004
    carte = lambda q: np.column_stack([(R + q[:, 2]) * np.cos(-np.pi / 2 + q[:, 0] / R), (R + q[:, 2]) * np.sin(-np.pi / 2 + q[:, 0] / R), z - 0.18 + q[:, 1]])
    phrase = phrase.upper().replace("'", "’")
    demi = _bande(phrase, k) * r1
    taille = L.surface(phrase, CAPITALE, L.TITRE, 0.06, y=0.044)
    x, joints, mots = -L.largeur(phrase, L.TITRE, CAPITALE, 0.06) / 2, [-demi + 0.004], 0
    for ch in phrase:                                       # un joint tombe entre deux mots, jamais dans une lettre
        pas = CAPITALE * (L.glyphe(L.TITRE, ch, 2)[1] + 0.06)
        if ch == " ":
            mots += 1
            if mots in DECOUPE[k]:
                joints.append(x + pas / 2)
        x += pas
    joints.append(demi - 0.004)
    fond = ("Braise", (0.0, 0.85, 0.1, 0.85)) if ardente else ("Cuivre", (0.62, 0.10, 0.80, 0))
    for a, b in zip(joints, joints[1:]):
        g, ton = r.uniform(0, 50), r.uniform(0.62, 0.86)

        def relief(q):
            return 0.0016 * volume(np.column_stack([q + g, 0 * q[:, 0]]), 0.22, 2, 5) + 0.0006 * volume(np.column_stack([q + g, 0 * q[:, 0]]), 0.035, 2, 6) - 0.002

        def teinte(q):
            bas = np.exp(-(q[:, 1] - 0.004) / 0.030)
            pas = np.exp(-(q[:, 0] / 0.80) ** 2)
            sale = np.clip(0.75 * bas + 0.22 * volume(np.column_stack([q + g, 0 * q[:, 0]]), 0.16, 3, 7), 0, 1)
            return np.clip(np.column_stack([ton + 0.10 * pas - 0.20 * bas, sale * (1 - 0.35 * pas), 0.10 + 0.25 * pas * lisse(q[:, 1], 0.12, 0.17), 0 * bas]), 0, 1)
        L.grave(m, _ebreche(a + 0.003, b - 0.003, 0.004, 0.160 if d else 0.172, r, d), [(taille.intersection(box(a, 0, b, 0.2)), *fond)], carte, 0.0075, "Calcaire", c=teinte, biseau=0.008, relief=relief if d < 2 else None, fond=-0.07, d=d, dec=tuple(r.uniform(0, 1, 2)))
    return m


def pierre_de_seuil(d=0):
    """La question, posée au sol devant le puits, dans la seule plaque que les ancriers ont osé retailler. Cerclée de cuivre."""
    m, r = Maille(), alea("pierre_de_seuil")
    z = HAUT + 0.030
    n = (30, 14, 7, 4)[d]
    a = np.linspace(-DEMI_SEUIL, DEMI_SEUIL, n)
    r0, r1 = R_SEUIL[0] + 0.012, R_SEUIL[1] - 0.012
    b = a * 0.985
    q = np.concatenate([np.column_stack([r1 * np.sin(b), -r1 * np.cos(b)]), np.column_stack([r0 * np.sin(b), -r0 * np.cos(b)])[::-1]])
    mots = L.surface("RELÈVE ?", 0.205, L.TITRE, 0.08, y=-2.62)
    g = r.uniform(0, 50)
    relief = lambda q: 0.0022 * volume(np.column_stack([q + g, 0 * q[:, 0]]), 0.34, 2, 5) + 0.0008 * volume(np.column_stack([q + g, 0 * q[:, 0]]), 0.05, 2, 6) - 0.007 * np.exp(-(q[:, 0] / 0.34) ** 2 - ((q[:, 1] + 2.16) / 0.20) ** 2) - 0.003

    def teinte(q):
        poli = np.exp(-(q[:, 0] / 0.42) ** 2 - ((q[:, 1] + 2.18) / 0.26) ** 2)      # on s'arrête tous au même endroit
        v = volume(np.column_stack([q + g, 0 * q[:, 0]]), 0.20, 3, 7)
        return np.clip(np.column_stack([0.34 + 0.12 * v + 0.34 * poli, (0.22 + 0.30 * np.clip(-v, 0, 1)) * (1 - 0.8 * poli), 0.12 + 0.45 * poli, 0 * v]), 0, 1)
    L.grave(m, q, [(mots, "Seve", (0.5, 0.0, 0.0, 0.95))], plan((0, 0, z), (1, 0, 0), (0, 1, 0), (0, 0, 1)), 0.009, "Ardoise", c=teinte, biseau=0.007, relief=relief if d < 2 else None, fond=-0.10, d=d, pas=0.05)
    bord = np.column_stack([np.concatenate([q, q[:1]]), np.full(len(q) + 1, z - 0.004)])
    balayage(m, bord[:-1], np.tile((0.016, 0.011), (len(q), 1)), "Cuivre", cotes=(8, 6, 4, 4)[d], ferme=True, haut=(0, 0, 1), c=(0.5, 0.15, 0.75, 0))
    if d < 2:
        for s in (-1, 1):
            for e in (r0 + 0.10, (r0 + r1) / 2, r1 - 0.10):
                clou(m, (s * e * np.sin(DEMI_SEUIL), -e * np.cos(DEMI_SEUIL), z + 0.004), (0, 0, 1), 0.013, d, "Cuivre")
    return m




# ---- le puits et sa trappe --------------------------------------------------------------------------------------------------------------
R_VANTAIL, OUVERTURE = 1.66, 112.0         # rayon des deux demi-lunes ; degrés, grandes ouvertes
MARGELLE = ((1.900, -0.060), (1.900, 0.020), (1.888, 0.033), (1.745, 0.040), (1.724, 0.050), (1.709, 0.104), (1.690, 0.134), (1.656, 0.150), (1.604, 0.149), (1.574, 0.132), (1.560, 0.104), (1.557, -0.030), (1.545, -0.200), (1.520, -0.240))


def puits(d=0):
    """La margelle de cuivre battu, le mur qui descend dans la brume, l'échelle et ses deux mains courantes."""
    m, r = Maille(), alea("seuil_puits")
    liste = appareil(2 * np.pi * R_PUITS, HAUT + 0.62, 7, assises=(0.24, 0.34), longueurs=(0.45, 0.9), z0=-0.80)
    if d < 3:
        pierres(m, liste, r, d, carte=_cylindre(R_PUITS + 0.03, sens=-1))
    f = r.uniform(0, 6.28, 3)
    bat = (lambda a: 1 + 0.0016 * np.sin(13 * a + f[0]) + 0.0011 * np.sin(29 * a + f[1]) + 0.0020 * np.sin(3 * a + f[2])) if d < 2 else None
    un, prof = Maille(), MARGELLE if d < 2 else MARGELLE[::3] + MARGELLE[-1:]
    tournage(un, [(a, HAUT + b) for a, b in prof], "Cuivre", cotes=(144, 56, 28, 14)[d], section=bat, c=(0.50, 0.12, 0.45, 0))
    for p, _, _, c, _, _ in un.lots:                        # la crête est claire : les mains, les chaînes, les sacs ; le pied a verdi
        a, z = np.arctan2(p[:, 1], p[:, 0]), p[:, 2] - HAUT
        poli = np.exp(-((z - 0.145) / 0.022) ** 2) * (0.55 + 0.45 * np.exp(-(np.angle(np.exp(1j * (a + np.pi / 2))) / 0.55) ** 2))
        c[:, 0], c[:, 1], c[:, 2] = 0.44 + 0.50 * poli, np.clip(0.75 * np.exp(-((z - 0.046) / 0.012) ** 2) + 0.35 * (z < 0.02) + 0.10 - 0.1 * poli, 0, 1), 0.25 + 0.75 * poli
    m.joint(un)
    if d < 2:
        for i in range(13):                                 # treize clous sur la bride : la ronde complète
            u = 2 * np.pi * i / 13 + 0.12
            clou(m, (1.818 * np.cos(u), 1.818 * np.sin(u), HAUT + 0.037), (0, 0, 1), 0.026, d, "Cuivre", 0.6)
    for s in (-1, 1):                                       # l'échelle reste sous la trappe ; les montants ont des anneaux scellés
        balayage(m, [(s * 0.27, R_PUITS - 0.12, -0.80), (s * 0.27, R_PUITS - 0.12, HAUT - 0.02)], 0.030, "Cuivre", cotes=(12, 7, 5, 4)[d], c=(0.5, 0.25, 0.5, 0))
        if d < 3:
            # la main courante : un tube cintré, planté derrière la margelle, poli à hauteur de main
            q = courbe([(s * 0.36, 1.985, HAUT - 0.05), (s * 0.36, 1.985, HAUT + 0.62), (s * 0.36, 2.06, HAUT + 0.84), (s * 0.36, 2.24, HAUT + 0.84), (s * 0.36, 2.33, HAUT + 0.60), (s * 0.36, 2.33, HAUT - 0.05)], (28, 14, 8)[d])
            poli = np.exp(-((q[:, 2] - HAUT - 0.78) / 0.20) ** 2)
            balayage(m, q, 0.023, "Cuivre", cotes=(12, 7, 5)[d], c=lambda l, a, p=poli: np.stack([np.repeat(x[:, None], len(a), 1) for x in (0.48 + 0.5 * p, 0.25 - 0.2 * p, 0.45 + 0.5 * p, 0 * p)], -1))
            for y in (1.985, 2.33) if d < 2 else ():
                tournage(m, [(0.060, HAUT - 0.01), (0.060, HAUT + 0.016), (0.052, HAUT + 0.024), (0.030, HAUT + 0.030), (0.024, HAUT + 0.046)], "Cuivre", cotes=(18, 9)[d], o=(s * 0.36, y, 0), c=(0.5, 0.35, 0.5, 0))
    for k in range(5 if d < 3 else 0):                      # cinq barreaux visibles ; le milieu est creusé par les semelles
        z = HAUT - 0.12 - 0.30 * k
        x = np.linspace(-0.265, 0.265, (11, 6, 3)[d])
        u = 0.0075 * np.exp(-(x / 0.10) ** 2)
        balayage(m, np.column_stack([x, 0 * x + R_PUITS - 0.12, z - 0.4 * u]), 0.021 - 0.6 * u, "Bois", cotes=(10, 6, 4)[d], tuile=W.FIN, c=(0.45, 0.25, 0.4, 0))
        if d == 0:
            for s in (-1, 1):
                ligature(m, (s * 0.27, R_PUITS - 0.12, z), (0, 0, 1), 3, 0.006, 1, portee=0.06, defaut=0.030, sur=("Cuivre",), graine=10 * k + s)
    return m


def _griffe(points, large):
    """Une entaille qui commence et finit en pointe."""
    from shapely.geometry import Polygon
    p = np.asarray(points, float)
    w = np.broadcast_to(large, len(p)) / 2
    t = _unite(np.gradient(p, axis=0))
    n = np.column_stack([-t[:, 1], t[:, 0]]) * w[:, None]
    return Polygon(np.vstack([p + n, (p - n)[::-1]])).buffer(0)


def _dessous(cote, r):
    """Ce qu'on lit sous la trappe, vu du fond du puits : (entailles anciennes, griffures fraîches)."""
    import shapely
    vieux, frais = [], []
    if cote == 0:                                           # douze encoches par quatre, comme les gardes ; la treizième plus loin, plus profonde, recommencée
        for k in range(12):
            x = -1.06 + 0.052 * k + 0.055 * (k // 4)
            vieux.append(_griffe([(x + r.normal(0, 0.003), 0.10 + r.normal(0, 0.006)), (x + 0.004, 0.03), (x + r.normal(0, 0.004), -0.06 + r.normal(0, 0.008))], [0.004, 0.0085, 0.003]))
        for e in (0.0, 0.007, -0.006):
            vieux.append(_griffe([(-0.205 + e, 0.125), (-0.200 + 1.4 * e, 0.02), (-0.208 + e, -0.085)], [0.004, 0.0100, 0.003]))
    for x, y, cap, l, n in (((-1.52, 0.34, 78, 0.62, 4), (-1.30, -0.42, 104, 0.48, 4), (-1.60, -0.95, 66, 0.34, 3)) if cote == 0 else ((-1.55, -0.20, 96, 0.70, 4), (-1.38, 0.52, 70, 0.44, 4), (-1.02, 0.06, 84, 0.30, 4), (-1.58, 1.00, 110, 0.30, 3))):
        a = np.radians(cap)
        u, v = np.array([np.cos(a), np.sin(a)]), np.array([-np.sin(a), np.cos(a)])
        for k in range(n):                                  # quatre doigts de fer ; celui du bout a glissé
            s = np.linspace(0, 1, 9)
            e = (k - (n - 1) / 2) * (0.034 + 0.008 * s) + 0.010 * np.sin(3.1 * s + k + cap) * s
            q = np.array([x, y]) + np.outer((s - 0.5) * l * r.uniform(0.72, 1.0) + 0.02 * k, u) + np.outer(e, v)
            frais.append(_griffe(q, 0.0095 * np.sin(np.pi * np.clip(s * 0.92 + 0.06, 0, 1)) ** 0.6 * r.uniform(0.7, 1.15)))
    return shapely.union_all(vieux) if vieux else shapely.Polygon(), shapely.union_all(frais)


def vantail(cote=0, d=0):
    """Demi-lune de la trappe. Charnière le long de Y à l'origine ; fermée, elle s'étend vers -X jusqu'au milieu du puits.

    Dessus, des planches mouillées, deux pentures de fer et un anneau. Dessous, du côté du puits, quelqu'un a compté, puis quelqu'un a griffé."""
    import shapely
    from shapely.geometry import Polygon
    m, r = Maille(), alea("vantail_trappe", cote)
    C, e = -GONDS[1], 0.033
    demi = lambda u: np.sqrt(np.maximum(R_VANTAIL ** 2 - (np.asarray(u) - C) ** 2, 0.0))
    b = np.cumsum(np.concatenate([[0], r.uniform(0.8, 1.2, 7)]))
    b = C + 0.006 + b / b[-1] * (R_VANTAIL - 0.012)
    vieux, frais = _dessous(cote, r)
    for k, (x0, x1) in enumerate(zip(b, b[1:])):
        u = np.linspace(x0 + 0.003, x1 - 0.003, (7, 4, 2, 2)[d])
        h = demi(u) - 0.006
        h = np.maximum(h, 0.02)
        poly = np.concatenate([np.column_stack([u, -h]), np.column_stack([u, h])[::-1]])
        ton, g, xc = r.uniform(0.25, 0.60), r.uniform(0, 50), (x0 + x1) / 2
        cintre = r.uniform(-0.0035, 0.0035)

        def relief(q, s=1):
            p = np.column_stack([q + g, np.full(len(q), 3.0 * s)])
            veine = volume(p * (1, 0.10, 1), 0.016, 2, 5)   # le fil creuse la planche dans sa longueur
            return -0.002 + cintre * s * (1 - 4 * ((q[:, 0] - xc) / (x1 - x0)) ** 2) + 0.0009 * veine + 0.0016 * volume(p * (1, 0.25, 1), 0.10, 2, 6)

        def teinte(q, s=1):
            p = np.column_stack([q + g, np.full(len(q), 3.0 * s)])
            bord = np.minimum(q[:, 0] - x0, x1 - q[:, 0])
            use = np.exp(-((q[:, 0] - C) / 0.35) ** 2) if s > 0 else 0 * bord
            return np.clip(np.column_stack([ton + 0.22 * volume(p * (1, 0.2, 1), 0.12, 2, 7) + 0.20 * use, 0.16 + 0.5 * np.exp(-bord / 0.008) + 0.25 * np.clip(volume(p, 0.25, 2, 8), 0, 1), 0.10 + 0.35 * use, 0 * bord]), 0, 1)
        for s in (1, -1):                                   # dessus et dessous d'une même planche
            q = poly if s > 0 else (poly * (1, -1))[::-1]
            creux = []
            if s < 0 and d < 2:
                dedans = Polygon(q).buffer(-0.010)
                creux = [(vieux.difference(frais.buffer(0.0004)).intersection(dedans), "Bois", (0.30, 0.75, 0.2, 0)), (frais.intersection(dedans), "Bois", (1.0, 0.0, 0.65, 0))]
            L.grave(m, q, creux, plan((0, 0, s * e), (1, 0, 0), (0, s, 0), (0, 0, s)), 0.0060, "Bois", c=lambda q, s=s: teinte(q, s), biseau=0.004, relief=(lambda q, s=s: relief(q, s)) if d < 2 else None,
                    fond=-e, d=d, pas=0.045, tuile=W.FIN, tourne=np.pi / 2, dec=tuple(r.uniform(0, 1, 2)))
    # le cercle de fer, chassé à chaud sur l'arc, et le plat qui garde le bord libre
    t = np.linspace(-np.pi / 2 + 0.01, np.pi / 2 - 0.01, (48, 22, 10, 6)[d])
    arc = np.column_stack([C + (R_VANTAIL + 0.002) * np.cos(t), (R_VANTAIL + 0.002) * np.sin(t), 0 * t])
    fer = (0.45, 0.22, 0.55, 0)
    balayage(m, arc, np.tile((0.040, 0.007), (len(t), 1)), "Fer", cotes=(8, 6, 4, 4)[d], haut=(0, 0, 1), c=fer)
    if d < 2:
        for a in np.linspace(-1.35, 1.35, 12):
            clou(m, (C + (R_VANTAIL + 0.008) * np.cos(a), (R_VANTAIL + 0.008) * np.sin(a), 0.0), (np.cos(a), np.sin(a), 0), 0.012, d)
    for g in (-1, 1) if d < 3 else ():                      # les pentures : un rouleau sur l'axe, une lame qui va presque au bord, fendue en queue
        y = g * GONDS[0]
        tournage_y = np.array([(0.0, y - 0.075, 0.0), (0.0, y + 0.075, 0.0)])
        balayage(m, tournage_y, 0.027, "Fer", cotes=(16, 9, 6)[d], haut=(0, 0, 1), c=(0.45, 0.25, 0.65, 0))
        n = (16, 9, 4)[d]
        x = np.linspace(-0.02, -1.36, n)
        z = np.where(x > -0.09, np.interp(x, [-0.09, -0.02], [e + 0.005, 0.026]), e + 0.005)
        balayage(m, np.column_stack([x, 0 * x + y, z]), np.column_stack([np.interp(x, [-1.36, -0.02], [0.021, 0.037]), np.full(n, 0.0052)]), "Fer", cotes=(8, 6, 4)[d], haut=(0, 1, 0), c=fer)
        for s in (-1, 1) if d < 2 else ():                  # la queue
            q = courbe([(-1.34, y + s * 0.006, e + 0.005), (-1.42, y + s * 0.026, e + 0.005), (-1.49, y + s * 0.060, e + 0.0045), (-1.50, y + s * 0.088, e + 0.004)], (10, 5)[d])
            balayage(m, q, np.column_stack([np.linspace(0.013, 0.004, len(q)), np.full(len(q), 0.0042)]), "Fer", cotes=(8, 5)[d], haut=(0, 1, 0), c=fer)
        for x in (-0.16, -0.42, -0.70, -0.98, -1.26) if d < 2 else ():
            clou(m, (x, y + 0.006 * np.sin(40 * x), e + 0.0095), (0, 0, 1), 0.016, d)
            clou(m, (x, y, -e - 0.001), (0, 0, -1), 0.011, d)      # la pointe rivée dessous
    for g in (-1, 1) if d < 3 else ():                      # deux traverses, du côté du puits
        W._planche(m, (-1.50, g * 0.80, -e - 0.021), (-0.50, g * 0.80, -e - 0.021), 0.040, 0.105, r, d, 0.36)
        for x in (-1.38, -1.00, -0.62) if d < 2 else ():
            clou(m, (x, g * 0.80, -e - 0.041), (0, 0, -1), 0.012, d)
    if d < 2:                                               # l'anneau, sa platine, et le clair qu'il a frotté
        boite(m, (0.13, 0.085, 0.010), "Fer", o=(-1.545, 0, e + 0.004), biseau=0.003, d=d, ton=0.5)
        for x in (-1.590, -1.500):
            clou(m, (x, 0.028, e + 0.009), (0, 0, 1), 0.008, d)
        anneau(m, (-1.545, 0, e + 0.016), (1, 0, 0), 0.016, 0.0075, d)
        anneau(m, (-1.545 + 0.062, 0, e + 0.021), (0.10, 0, 1), 0.074, 0.0085, d)
    # l'oeil de la chaîne qui la retient, dessous
    anneau(m, (*OEIL_VANTAIL[:2], -e - 0.012), (0, 1, 0), 0.020, 0.0070, min(d, 2))
    return m


OEIL_VANTAIL = (-1.24, 1.30)               # sous le vantail, près du bord libre, du côté de la stèle
OEIL_MARGELLE = (1.818, 58.0)              # rayon et angle, sur la bride


def gonds(d=0):
    """Ce qui tient les vantaux à la margelle : quatre paires d'oreilles de fer boulonnées sur la bride, et l'axe qui les traverse."""
    m, r = Maille(), alea("gonds")
    for s in (-1, 1):
        for g in (-1, 1):
            x, y, z = s * GONDS[1], s * g * GONDS[0], GONDS[2]
            for e in (-0.094, 0.094):
                boite(m, (0.070, 0.022, z - HAUT + 0.010), "Fer", o=(x + s * 0.006, y + e, (z + HAUT + 0.060) / 2), biseau=0.006, d=d, r=r, fil=2, ton=0.42)
            boite(m, (0.120, 0.265, 0.016), "Fer", o=(x + s * 0.060, y, HAUT + 0.046), biseau=0.004, d=d, r=r, fil=1, ton=0.42)
            if d < 3:
                balayage(m, [(x, y - 0.118, z), (x, y + 0.118, z)], 0.013, "Fer", cotes=(12, 7, 4)[d], haut=(0, 0, 1), c=(0.6, 0.1, 0.8, 0))
            if d < 2:
                for e in (-0.098, 0.098):
                    clou(m, (x + s * 0.092, y + e, HAUT + 0.053), (0, 0, 1), 0.013, d)
    return m


def retenues(d=0):
    """Les deux chaînes qui empêchent les vantaux ouverts de verser : de l'oeil du bois à celui de la bride, un peu molles."""
    m = Maille()
    for s in (1, -1):
        g = pose(s * GONDS[1], 0, GONDS[2], lacet=0 if s > 0 else 180) @ pose(roulis=OUVERTURE)
        y = OEIL_VANTAIL[1] * s                            # toujours du côté de la stèle
        a = (g @ [OEIL_VANTAIL[0], y, -0.033 - 0.030, 1])[:3]
        t = np.radians(OEIL_MARGELLE[1] if s > 0 else 180 - OEIL_MARGELLE[1])
        b = np.array([OEIL_MARGELLE[0] * np.cos(t), OEIL_MARGELLE[0] * np.sin(t), HAUT + 0.060])
        anneau(m, b - (0, 0, 0.004), (-np.sin(t), np.cos(t), 0), 0.022, 0.0080, min(d, 2))
        chainette(m, a, b, d, 0.0085, 0.070, "Fer", mou=0.07)
    return m


# ---- les côtes, leurs vergues, et le gardien d'enseigne --------------------------------------------------------------------------------------
CROISEE = np.array([0.0, 0.0, 9.02])       # là où les deux côtes se croisent
PIVOT = np.array([0.0, 0.0, 8.44])         # le bas de l'élingue : c'est de là que le casque se balance
VERGUE_Z, VERGUE_X = 5.95, 5.20            # hauteur d'une vergue, et le milieu de sa toile


def axe_cote(s):
    """La ligne d'une côte. Elles penchent vers qui arrive ; l'une est plus longue : elles n'étaient pas de la même bête."""
    y0, y1, h, l = (0.62, 0.17, 1.0, 2.3) if s < 0 else (0.28, -0.17, 0.985, 1.25)
    f = lambda t: y0 + (y1 - y0) * t
    return [(s * 5.00, f(-0.05), -0.8), (s * 5.42, f(0.08), 1.0), (s * 5.36, f(0.28), 3.2), (s * 4.62, f(0.55), 5.5), (s * 3.05, f(0.80), 7.55 * h), (s * 1.05, f(0.97), 8.80 * h), (-s * l * 0.5, f(1.05), 9.50 * h), (-s * l, f(1.15), 10.25 * h)]


def _sur_la_cote(s, x=None, z=None):
    """Point et direction de l'axe d'une côte, à une abscisse ou une hauteur donnée."""
    q = courbe(axe_cote(s), 400)
    i = int(np.argmin(np.abs(np.abs(q[:, 0]) - x) + 99 * (q[:, 2] > 8.9))) if x is not None else int(np.argmin(np.abs(q[:, 2] - z)))
    t = q[min(i + 1, 399)] - q[max(i - 1, 0)]
    return q[i], t / np.linalg.norm(t), i / 399


def cote_geante(s, d=0):
    """Une des deux côtes : l'os, ses cercles de cuivre et leurs coulures, son pied, et la vieille fente qu'on a coulée de sève puis agrafée."""
    m, r = Maille(), alea("seuil_cote", s)
    q = axe_cote(s)
    os_long(m, q, 0.60, 0.040, r, d, cotes=16, haut=(0, 1, 0), pas=0.42, tete=0.40, finesse=0.024, galbe=1.0, taches=tuple(_sur_la_cote(s, z=z)[2] for z in (2.30, 3.70)))
    p0, _, _ = _sur_la_cote(s, z=0.02)
    sabot(m, (p0[0], p0[1], 0.0), 0.64, d, graine=s + 2)
    for z, h in ((2.35, 0.070), (2.60, 0.070), (3.75, 0.085)):      # deux cercles serrés, un à l'écart
        p, t, _ = _sur_la_cote(s, z=z)
        collier(m, p, 0.45, d, h=h, axe=t, ouvre=(-s * 0.5, -1.0, 0), graine=int(z * 100))
    p, t, _ = _sur_la_cote(s, x=2.95)                       # le cercle qui porte la balancine de la vergue
    collier(m, p, 0.30, d, h=0.055, axe=t, ouvre=(0, -1.0, 0), graine=7)
    if d < 3:                                               # la mousse : au ras du cuivre, puis sur le dos de l'os, là où la pluie s'attarde
        for k in range(26 if d < 2 else 9):
            b = r.uniform(0, 2 * np.pi)
            c, t, _ = _sur_la_cote(s, z=r.uniform(0.40, 0.52) + 0.30 * r.random() ** 3)
            o = c + 1.4 * np.array([np.cos(b), np.sin(b), 0.0])
            if np.sin(b) < -0.25 and r.random() < 0.6:       # moins devant : c'est là qu'on passe la main
                continue
            h_ = touche(m, o, c - o, ("Os",), 2.0)
            if h_ is not None:
                e = r.uniform(0.45, 1.0)
                coussinet(m, h_[0] - 0.006 * h_[1], np.cross(h_[1], (0, 0, 1.0)), 0.075 * e * r.uniform(0.8, 1.7), 0.045 * e, 0.024 * e, r, d, n=h_[1] + (0, 0, 0.5))
        for k in range(44 if d < 2 else 14):
            x = r.uniform(0.9, 4.9)
            c, t, _ = _sur_la_cote(s, x=x)
            n_ = np.cross(np.cross(t, (0, 0, 1.0)), t); n_ /= np.linalg.norm(n_)
            o = c + 1.0 * n_ + r.normal(0, 0.12, 3)
            h_ = touche(m, o, -n_, ("Os", "Cuivre"), 2.0)
            if h_ is not None and h_[1][2] > 0.30 and touche(m, o, -n_, ("Cuivre",), float(np.linalg.norm(h_[0] - o)) + 0.01) is None:
                e = r.uniform(0.5, 1.25)
                coussinet(m, h_[0] - 0.008 * h_[1], t, 0.12 * e * r.uniform(0.8, 2.0), 0.055 * e, 0.030 * e, r, d, n=h_[1])
    if s < 0 and d < 3:
        _reprise(m, r, s, d)
    if d < 2:
        for k in range(9 if d == 0 else 3):                 # des berniques au ras du sabot, d'un seul côté : celui du vent
            a, z = r.uniform(-2.6, -0.5), r.uniform(0.42, 1.35) ** 1.15
            c, _, _ = _sur_la_cote(s, z=z)
            o = c + 1.2 * np.array([np.cos(a), np.sin(a), 0])
            for i in range(int(r.integers(3, 7))):
                t_ = touche(m, o + r.normal(0, 0.055, 3), c - o, ("Os",), 2.0)
                if t_ is not None:
                    bernique(m, t_[0], t_[1], r.uniform(0.016, 0.036) * (1.5 if i == 0 else 1), r, d)
    return m


def _reprise(m, r, s, d):
    """La fente : un filet de sève durcie qui court en zigzag dans l'os, et cinq agrafes de cuivre qui la ferment."""
    cible = Maille(); cible.lots = list(m.lots)
    n = (60, 24, 10)[d]
    f, P, N, G = r.uniform(0, 6.28, 3), [], [], []
    for k, z in enumerate(np.linspace(4.15, 5.75, n)):
        c, t, _ = _sur_la_cote(s, z=z)
        e = np.cross(t, (0, 1.0, 0)); e /= np.linalg.norm(e)
        x = 0.060 * np.sin(5.0 * z + f[0]) + 0.030 * np.sin(13 * z + f[1]) + 0.012 * np.sin(31 * z + f[2])
        h = touche(cible, c + e * x + (0, -1.2, 0), (0, 1.0, 0), ("Os",), 2.0)
        if h is not None:
            P.append(h[0]); N.append(h[1]); G.append(e)
    P, N, G = np.array(P), np.array(N), np.array(G)
    u = np.linspace(0, 1, len(P))
    w = (0.004 + 0.017 * np.sin(np.pi * u) ** 0.5 * (0.75 + 0.35 * np.sin(17 * u + f[0])))[:, None]
    bande = np.stack([P - G * w - 0.003 * N, P - G * w * 0.45 + 0.004 * N, P + G * w * 0.45 + 0.004 * N, P + G * w - 0.003 * N], 1).reshape(-1, 3)
    i = (np.arange(len(P) - 1)[:, None] * 4 + np.arange(3)).ravel()
    t = np.concatenate([np.stack([i, i + 1, i + 5], 1), np.stack([i, i + 5, i + 4], 1)])
    m.ajoute(bande, accorde(bande, t, np.repeat(N, 4, 0)), np.column_stack([np.tile([0, 0.3, 0.6, 1.0], len(P)), np.repeat(u * 6, 4)]), "Seve", n=None, c=np.column_stack([np.full((len(bande), 2), 0.5), np.zeros(len(bande)), np.repeat(0.55 + 0.45 * np.sin(np.pi * u), 4)]))
    for k in (0.12, 0.31, 0.49, 0.70, 0.88) if d < 2 else ():
        j = int(k * (len(P) - 1))
        c, e, nn = P[j], G[j] * np.cos(0.2 * np.sin(40 * k)) + np.array([0, 0, 1.0]) * np.sin(0.2 * np.sin(40 * k)), N[j]
        l = 0.075 + 0.02 * np.sin(23 * k)
        bouts = [touche(cible, c + g * e * l + nn * 0.5, -nn, ("Os",), 1.2) for g in (-1, 1)]
        if any(b is None for b in bouts):
            continue
        a, b = (x[0] for x in bouts)
        _agrafe(m, a, b, nn, d)


@cache
def _os_des_cotes(d):
    m = Maille()
    for s in (-1, 1):
        m.joint(cote_geante(s, d))
    return m


CORDE = 0.029                              # rayon des cordages de la croisée


def croisee(d=0):
    """Ce qui tient les deux côtes : deux nappes de tours qui se croisent, et l'élingue où pend le gardien. Chaque tour touche l'os ou la corde d'en dessous."""
    os = _os_des_cotes(min(d, 2))
    m = Maille(); m.lots = list(os.lots)
    for g in (-1, 1):
        t = np.radians(13 * g)
        enlace(m, CROISEE + (0.02 * g, 0, 0), (np.cos(t), 0, np.sin(t)), 5, CORDE, d, portee=0.75, sur=("Os",) if g < 0 else ("Os", "Chanvre"), graine=3 + g, bout=(0.0, 1.35)[g > 0])
    enlace(m, CROISEE, (1, 0, 0), 2, CORDE, d, portee=0.95, sur=("Os", "Chanvre"), graine=11, avec=[(0, y, PIVOT[2] + 0.06 * CORDE) for y in (-0.03, 0.03)])
    m.lots = m.lots[len(os.lots):]
    return m


ANNEAU, FER = (0.160, 0.026), (0.28, 0.029)     # l'anneau de l'élingue, et les maillons qui portent le casque


def gardien_enseigne(d=0):
    """Le casque rouge, pendu à la croisée. Origine au fond de l'élingue : c'est là qu'il se balance. Chaque maillon repose sur le précédent."""
    m = Maille()
    R, rt = ANNEAU
    l, e = FER
    use = 1 - RONGE                                         # le fer s'est aminci là où il frotte : sans cela, les maillons ne se toucheraient plus
    m.joint(maillon(2 * (R + rt), rt, d, large=1.0), pose(0, 0, rt - R))
    haut = -2 * R + 2 * use * (rt + e)                      # le sommet du premier maillon, posé dans le fond de l'anneau
    for k in range(3):
        m.joint(maillon(l, e, d, large=0.66), pose(0, 0, haut - l / 2, lacet=90 if k % 2 == 0 else 0))
        bas = haut - l
        haut -= pas_de_chaine(l, e)
    H = CASQUE_H                                           # l'anneau du casque : son tube est à 0,112 m au-dessus de son origine, gros de 0,020 H
    m.joint(E.casque_geant(H, d), pose(0, 0, bas + 2 * use * e + 0.020 * H - (-0.045 * H + 0.03 + 0.10 * H - 0.020 * H), tangage=-3))
    return m


def _vergue_y(s):
    """Le devant de l'os, là où la vergue s'appuie."""
    p, _, _ = _sur_la_cote(s, z=VERGUE_Z)
    os = _os_des_cotes(0)
    return touche(os, (p[0], -4.0, VERGUE_Z), (0, 1, 0), ("Os",), 9.0)[0][1] - HAMPE - 0.002


@cache
def place_vergue(s):
    """Milieu de la toile, sur la barre."""
    return np.array([s * VERGUE_X, _vergue_y(s), VERGUE_Z])


def vergue(s, d=0):
    """Une vergue en travers de la côte, comme sur un mât : brêlée sur l'os, sa balancine remonte au cercle du haut. C'est elle qui porte la bannière."""
    os = _os_des_cotes(min(d, 2))
    p, _, _ = _sur_la_cote(s, z=VERGUE_Z)
    x, y, z = place_vergue(s)
    x0, x1 = abs(p[0]) - 0.62, VERGUE_X + 1.02
    m = Maille(); m.lots = list(os.lots)
    un = Maille()
    hampe(un, x1 - x0 - 0.40, d, deborde=0.20)
    m.joint(un, pose(s * (x0 + x1) / 2, y, z))
    _, t, _ = _sur_la_cote(s, z=VERGUE_Z)
    if d < 3:
        for g in (-1, 1):                                   # les tours vont d'un quartier à l'autre de la croix
            n = t + g * np.array([1.0, 0, 0])
            enlace(m, (p[0], p[1], z), n / np.linalg.norm(n), 4, 0.013, d, portee=0.62, sur=("Os", "Bois") if g < 0 else ("Os", "Bois", "Chanvre"), graine=20 + 3 * g + s, bout=(0.0, 0.55)[g > 0])
        a = np.array([s * (VERGUE_X + 0.86), y, z])
        ligature(m, a, (1, 0, 0), 4, 0.012, d, portee=0.08, defaut=HAMPE, sur=("Bois",), graine=s + 5)
        b = touche(os, a + (0, 0, 0.1), _sur_la_cote(s, x=2.95)[0] - a, ("Cuivre",), 9.0)
        if b is not None:
            dir_ = (a - b[0]) / np.linalg.norm(a - b[0])
            o = b[0] + dir_ * 0.030
            anneau(m, o, np.cross(dir_, (0, 1.0, 0)), 0.036, 0.0095, d)
            c = o + dir_ * 0.030
            mi = (a + c) / 2 - (0, 0, 0.055)
            corde(m, [a + (0, 0, HAMPE + 0.010), mi, c], 0.0125, d, graine=s + 9)
            ligature(m, c + dir_ * 0.055, dir_, 5, 0.0055, max(d, 1), portee=0.04, defaut=0.015, sur=("Chanvre",), graine=3)
    m.lots = m.lots[len(os.lots):]
    return m


DRAPS = (dict(perte=0.28, dents=0.26, fentes=((-0.34, 1.05, 0.05), (0.21, 0.42, 0.03)), trous=((0.30, 2.9, 0.055),), passe=0.38, reprises=((-0.34, 2.9, 3.2),), maree=0.0),
         dict(perte=0.62, dents=0.44, fentes=((0.12, 1.55, 0.07), (-0.46, 0.70, 0.04)), trous=((-0.28, 3.1, 0.05), (0.42, 2.2, 0.035)), pattes_rompues=(4,), passe=0.55, pieces=((-0.37, 2.55, 0.30, 0.24, 4, "Garance"),), maree=0.0))


@cache
def _drap(k):
    s = (-1, 1)[k]                                          # ce qui est derrière elle : la côte, ses cercles, ses berniques, la corde de la vergue
    m = Maille()
    for un in (cote_geante(s, 0), vergue(s, 0)):
        m.joint(un, pose(*-place_vergue(s)))
    return Banniere(l=1.50, h=3.82, usure=Usure(**DRAPS[k]), graine=80 + k, mur=Derriere(m, (-0.95, 0.95), (-4.1, 0.1)), vent=(0.0, -0.10, 0.0))


def banniere(k=0, d=0):
    """Le rouge du casque : on le voit depuis l'autre bout du quai. Origine au milieu de la barre."""
    return _drap(k).maille(d)


# ---- la stèle ---------------------------------------------------------------------------------------------------------------------------
FACE = plan((0, STELE_Y, STELE_Z), (1, 0, 0), (0, 0, 1), (0, -1, 0))
CREUX = -0.075                             # la face de l'ardoise, en retrait du cadre
CADRE = 0.47                               # largeur de corne autour de l'ardoise


def contour_stele(n=64):
    """Le bord d'une écaille : presque ronde, un peu lourde du bas, jamais régulière."""
    t = np.linspace(0, 2 * np.pi, n, endpoint=False)
    c, s = np.cos(t), np.sin(t)
    k = 1 + 0.022 * np.cos(3 * t + 0.8) + 0.012 * np.cos(5 * t + 2.0)
    return np.column_stack([STELE_A * k * np.sign(c) * np.abs(c) ** 0.76, STELE_B * k * np.sign(s) * np.abs(s) ** 0.80])


ECAILLES = 15                              # les écailles du bord ; la première est en haut, dans l'axe
FENDUE = 13                                # celle qui s'est fendue, en haut à droite : on l'a recollée à la sève et agrafée


def _per(x, xp, fp, tour):
    return np.interp(np.mod(x, tour), np.append(xp, tour), np.append(fp, fp[:1]))


@cache
def _bord_de_stele():
    """Le contour serré depuis le sommet, sa longueur, ses normales vers dehors, et les joints des écailles du bord."""
    p = contour_stele(2880)
    p = np.roll(p, -int(np.argmax(p[:, 1] - 0.05 * np.abs(p[:, 0]))), 0)
    l = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(np.vstack([p, p[:1]]), axis=0), axis=1))])
    t = _unite(np.roll(p, -3, 0) - np.roll(p, 3, 0))
    r = alea("bord_de_stele")
    b = (np.arange(ECAILLES) + 0.5) / ECAILLES
    b[1:-1] += r.uniform(-0.15, 0.15, ECAILLES - 2) / ECAILLES
    return p, np.column_stack([t[:, 1], -t[:, 0]]), l[:-1], l[-1], b * l[-1]


def _sur_le_bord(s, w=0.0):
    """Le point du bord à l'abscisse `s`, rentré de `w`, et la normale vers dehors."""
    p, n, l, tour, _ = _bord_de_stele()
    P, N = (np.column_stack([_per(s, l, x[:, k], tour) for k in (0, 1)]) for x in (p, n))
    N = _unite(N)
    return P - N * np.reshape(w, (-1, 1)), N


def _ecaille_du_bord(s):
    """Rang de l'écaille, distance à son premier joint, et sa longueur."""
    *_, tour, b = _bord_de_stele()
    x = np.mod(np.asarray(s, float), tour)
    k = np.searchsorted(b, x, side="right") % ECAILLES
    bas = np.where(k == 0, b[-1] - tour, b[k - 1])
    x = np.where((k == 0) & (x > b[-1]), x - tour, x)
    return k, x - bas, b[k] - bas


@cache
def _developpe():
    """La largeur du cadre, mise à plat : le fond de la feuillure est aussi long que le devant, l'image doit y descendre sans s'étirer."""
    w, s = np.linspace(0, CADRE + 0.016, 140), np.linspace(0, _bord_de_stele()[3], 90, endpoint=False)
    h = _devant_de_stele(np.tile(s, len(w)), np.repeat(w, len(s)))[0].reshape(len(w), len(s)).mean(1)
    l = np.concatenate([[0.0], np.cumsum(np.hypot(np.diff(w), np.diff(h)))])
    return w, l / l[-1]


def _dent(k, a, l):
    """Le bord est en dents, tournées vers le bas comme celles d'une vieille tortue ; celle du sommet est droite."""
    v = np.clip(a / l, 0, 1)
    v = np.where(k <= ECAILLES // 2, v, 1 - v)
    return np.where(k == 0, 0.018 * np.sin(np.pi * np.clip(a / l, 0, 1)), 0.058 * v ** 1.8 * lisse(v, 1.0, 0.93))


def _carreau(k, x, y):
    """Coordonnées d'image d'une écaille : la planche en porte quatre, une par quart, dont le coeur est au milieu et le bord moussu à 1."""
    k = np.asarray(k)
    return np.column_stack([0.25 + 0.5 * (k % 2) + 0.25 * x, 0.25 + 0.5 * ((k // 2) % 2) + 0.25 * y])


def _tons_des_ecailles():
    return alea("tons_des_ecailles").uniform(0.36, 0.68, 64)


def _devant_de_stele(s, w):
    """Hauteur de l'écaille au-dessus du plan de la stèle, et sa couleur. Pas une planche : quinze écailles bombées, serrées l'une contre l'autre."""
    k, a, l = _ecaille_du_bord(s)
    q, _ = _sur_le_bord(s, w)
    P3 = np.column_stack([q + 17.0, 0 * w])
    joint = np.minimum(a, l - a)
    e = np.sum([np.clip(x, 1e-4, None) ** -5.0 for x in (a, l - a, CADRE - 0.030 - w, w + 0.16)], axis=0) ** -0.2
    h = 0.046 * (1 - (1 - np.clip(e / 0.20, 0, 1)) ** 2.4) - 0.011 * np.exp(-(joint / 0.0055) ** 2) + 0.0026 * np.sin(38 * e + 1.3 * k) * lisse(e, 0.02, 0.06)
    h += 0.040 * np.sin(np.pi * np.clip(w / (CADRE + 0.10), 0, 1)) ** 0.7 + 0.0050 * volume(P3, 0.22, 3, 5) + 0.0015 * volume(P3, 0.040, 2, 6)
    bord = np.clip(volume(P3, 0.15, 2, 9) - 0.18, 0, 1) * lisse(w, 0.11, 0.0)
    h -= 0.050 * lisse(w, 0.034, 0.0) ** 1.6 + 0.060 * bord
    trace = (0.44 + 0.07 * np.sin(8.0 * w + 1.0)) * l + 0.016 * np.abs((w * 9.0 + 0.3) % 1 - 0.5) + 0.006 * volume(P3, 0.05, 2, 11)
    fente = np.where(k == FENDUE, np.abs(a - trace), 1.0)
    dans = lisse(fente, 0.0085, 0.0035)
    h -= 0.014 * dans
    mur = lisse(w, CADRE - 0.006, CADRE + 0.012)
    h += (CREUX - 0.025 - h) * mur
    v, v2 = volume(P3, 0.42, 3, 7), volume(P3, 0.13, 2, 8)
    c = np.column_stack([_tons_des_ecailles()[k] + 0.20 * v + 0.08 * v2 - 0.10 * lisse(e, 0.13, 0.26),
                         0.06 + 0.85 * np.exp(-(joint / 0.011) ** 2) + 0.55 * lisse(w, CADRE - 0.05, CADRE) + 0.3 * mur + 0.45 * dans + 0.30 * np.clip(v2 + 0.5 * v, 0, 1) + 0.30 * lisse(q[:, 1], -1.2, -1.9),
                         0.08 + 0.42 * lisse(w, 0.055, 0.018) * np.clip(0.55 + 1.2 * v2, 0, 1) + 0.5 * bord, 0 * w])
    return h, c


DOS = ((0.04, 1.50), (-0.03, 0.74), (0.05, -0.04), (-0.04, -0.80), (0.02, -1.52), (-1.22, 1.16), (-1.42, 0.38), (-1.40, -0.44), (-1.16, -1.18), (1.20, 1.10), (1.44, 0.34), (1.38, -0.40), (1.20, -1.14))
RETOUR = 0.44                              # ce que les écailles du bord couvrent du dos


def _bombe_du_dos(w, P3, e, k):
    """Le dos, dans le repère de la stèle : il part du flanc, chaque écaille y fait son coussin."""
    h = 0.036 * (1 - (1 - np.clip(e / 0.20, 0, 1)) ** 2.4) - 0.010 * np.exp(-(e / 0.006) ** 2) + 0.0026 * np.sin(36 * e + 1.3 * k)
    h = -0.42 - lisse(w, 0.0, 0.03) * (0.155 * np.sin(np.pi / 2 * np.clip(w / 1.5, 0, 1)) + h + 0.006 * volume(P3, 0.25, 3, 5))
    v, v2 = volume(P3, 0.50, 3, 7), volume(P3, 0.15, 2, 8)
    return h, np.clip(np.column_stack([_tons_des_ecailles()[k] - 0.04 + 0.20 * v - 0.10 * lisse(e, 0.14, 0.30), 0.12 + 0.80 * np.exp(-(e / 0.016) ** 2) + 0.3 * np.clip(v2 + 0.4 * v, 0, 1), np.full(len(w), 0.06), 0 * w]), 0, 1)


def _dos_de_stele(s, w):
    """Hauteur et couleur du retour des écailles du bord, derrière."""
    k, a, l = _ecaille_du_bord(s)
    q, _ = _sur_le_bord(s, w)
    e = np.clip(np.minimum(np.minimum(a, l - a), np.abs(RETOUR - w)), 1e-4, None)
    return _bombe_du_dos(w, np.column_stack([q + 17.0, 0 * w + 9]), e, k)


@cache
def _grandes_ecailles():
    """Les treize du dos : chacune son polygone, rangées comme sur la bête."""
    import shapely
    dedans = shapely.Polygon(_sur_le_bord(np.linspace(0, _bord_de_stele()[3], 361)[:-1], np.full(360, RETOUR))[0]).buffer(0)
    C = np.array(DOS)
    cellules = shapely.get_parts(shapely.voronoi_polygons(shapely.MultiPoint(C * (0.80, 1.0)), extend_to=shapely.box(-5, -5, 5, 5)))
    cellules = [shapely.transform(c, lambda q: q / (0.80, 1.0)) for c in cellules]
    return [(c, next(x for x in cellules if x.contains(shapely.Point(c))).intersection(dedans)) for c in C]


def _raccorde(P, colonnes, vers):
    """Normales d'une nappe (rangs, colonnes) faite de panneaux qui répètent leurs bords : elles se rejoignent au fond de chaque joint."""
    N, T, a = [], [], P.shape[0]
    for i0, i1 in colonnes:
        n = i1 - i0
        i = (np.arange(a - 1)[:, None] * n + np.arange(n - 1)).ravel()
        t = np.concatenate([np.stack([i, i + 1, i + n + 1], 1), np.stack([i, i + n + 1, i + n], 1)])
        Q = P[:, i0:i1].reshape(-1, 3)
        t = accorde(Q, t, np.broadcast_to(vers[:, i0:i1], (a, n, 3)).reshape(-1, 3))
        N.append(normales(Q, t).reshape(a, n, 3)); T.append(t)
    for j in range(len(N)):
        x = _unite(N[j - 1][:, -1] + N[j][:, 0])
        N[j - 1][:, -1] = N[j][:, 0] = x
    return N, T


def _panneaux(m, P, colonnes, vers, U, c, matiere):
    """Ajoute la nappe panneau par panneau : l'image change d'écaille à chaque joint."""
    a = P.shape[0]
    for (i0, i1), n, t in zip(colonnes, *_raccorde(P, colonnes, vers)):
        m.ajoute(P[:, i0:i1].reshape(-1, 3), t, U[:, i0:i1].reshape(-1, 2), matiere, n=n.reshape(-1, 3), c=np.clip(c[:, i0:i1], 0, 1).reshape(-1, 4))
    return m


def _rangs(m, P, vers, U, c, matiere):
    """Une petite nappe ouverte (rangs, colonnes, 3)."""
    return _panneaux(m, P, [(0, P.shape[1])], np.broadcast_to(vers, P.shape), U, c, matiere)


def _agrafe(m, a, b, nn, d, gros=(0.0085, 0.0125)):
    """Une agrafe de cuivre de `a` à `b` : deux pattes qui entrent, un dos qui dépasse à peine."""
    n = (16, 8)[d]
    balayage(m, courbe([a - 0.03 * nn, a + 0.012 * nn, a + 0.020 * nn + 0.2 * (b - a), b + 0.020 * nn - 0.2 * (b - a), b + 0.012 * nn, b - 0.03 * nn], n), np.tile(gros, (n, 1)), "Cuivre", cotes=(8, 5)[d], haut=tuple(nn), c=(0.55, 0.2, 0.75, 0))


def stele(d=0):
    """Une carapace dressée, évidée pour tenir une ardoise. Quinze écailles font le bord, bombées, dentées vers le bas ; treize font le dos.

    L'ardoise est calfatée au brai et tenue par des pattes de cuivre ; une écaille fendue a été recollée à la sève, puis agrafée."""
    import shapely
    m, r = Maille(), alea("seuil_stele")
    p, _, l, tour, b = _bord_de_stele()
    pres = ((0.0, 0.004, 0.009, 0.016, 0.026, 0.042), (0.0, 0.012, 0.032), (0.0, 0.03), (0.0,))[d]
    s, colonnes, n = [], [], (25, 8, 3, 1)[d]
    for i in range(ECAILLES):
        x0, x1 = (b[i - 1] - (tour if i == 0 else 0)), b[i]
        un = [x0 + x for x in pres] + list(np.linspace(x0 + pres[-1], x1 - pres[-1], n + 2)[1:-1]) + [x1 - x for x in pres[::-1]]
        colonnes.append((len(s), len(s) + len(un)))
        s += un
    s = np.array(s)
    k = np.repeat(np.arange(ECAILLES), [j - i for i, j in colonnes])
    x0 = np.where(k == 0, b[-1] - tour, b[k - 1])
    lg = b[k] - x0
    a = s - x0
    u = a / lg
    dedans = np.clip(s, x0 + 1e-6, b[k] - 1e-6)             # un joint appartient à deux écailles : chacune garde le sien
    w = np.concatenate([np.linspace(0, 0.04, (6, 3, 2, 1)[d], endpoint=False), np.linspace(0.04, CADRE - 0.008, (42, 12, 5, 3)[d]), ((CADRE, CADRE + 0.008, CADRE + 0.016) if d < 2 else (CADRE + 0.016,))])
    f = alea("joints_de_stele").uniform(0, 6.28, (ECAILLES, 2))

    def onde(j, w):                                         # les joints ne sont pas des rayons : ils penchent et ondulent, et le maillage les suit
        return 0.075 * np.sin(f[j, 0])[:, None] * (w / CADRE - 0.3) + 0.009 * np.sin(17 * w + f[j, 1][:, None])
    glisse = lambda j, u, w: onde((j - 1) % ECAILLES, w) * (1 - np.reshape(u, (-1, 1))) + onde(j, w) * np.reshape(u, (-1, 1))
    forme = (len(w), len(s))
    S, W_, A = (s + glisse(k, u, w).T).ravel(), np.repeat(w, len(s)), np.tile(dedans, len(w))
    h, c = _devant_de_stele(A, W_)
    q, nn = _sur_le_bord(S, W_)
    dent = _dent(k, a, lg)
    q = q + nn * (np.tile(dent, len(w)) * lisse(W_, 0.17, 0.0))[:, None]
    F = lambda q_, h_: FACE(np.column_stack([q_, h_]))
    P = F(q, h).reshape(*forme, 3)
    uk = 0.97 * (2 * u - 1)
    _panneaux(m, P, colonnes, np.broadcast_to((0, -1.0, 0), P.shape), _carreau(np.tile(k, len(w)), np.tile(uk, len(w)), 0.05 + 0.92 * np.interp(W_, *_developpe())).reshape(*forme, 2), c.reshape(*forme, 4), "Ecaille")
    # le flanc : les années s'y lisent aussi ; les dents s'effacent vers le dos
    zs = np.linspace(0, 1, (13, 5, 2, 2)[d])
    q0, n0 = _sur_le_bord(S[:len(s)], 0 * s)
    dos = F(q0, np.full(len(q0), -0.42))
    e_ = np.minimum(a, lg - a)
    fl = []
    for z in zs:
        ride = (0.0030 * np.sin(30 * z + 1.7 * np.sin(3.1 * s) + k) + 0.012 - 0.016 * np.exp(-(e_ / 0.007) ** 2)) * np.sin(np.pi * z)
        fl.append(P[0] if z == 0 else dos if z == 1 else F(q0 + n0 * (dent * (1 - z ** 1.5) + ride)[:, None], h[:len(s)] * (1 - z) - 0.42 * z))
    tons = _tons_des_ecailles()[k]
    _panneaux(m, np.stack(fl), colonnes, np.broadcast_to(np.column_stack([n0[:, 0], 0 * s, n0[:, 1]]), (len(zs), len(s), 3)), np.stack([_carreau(k, uk, 0.05 - 0.80 * z) for z in zs]),
              np.stack([np.column_stack([tons + 0.06 * np.sin(19 * z + k), 0.20 + 0.6 * np.exp(-(e_ / 0.012) ** 2), np.full(len(s), 0.08 + 0.45 * (z < 0.04)), 0 * s]) for z in zs]), "Ecaille")
    # le dos : le retour des écailles du bord, et les treize grandes
    wd = np.concatenate([np.linspace(0, 0.045, (4, 2, 2, 2)[d]), np.linspace(0.045, RETOUR - 0.020, (10, 4, 2, 2)[d])[1:], (RETOUR - 0.008, RETOUR) if d < 2 else (RETOUR,)])
    hd, cd = _dos_de_stele(np.tile(dedans, len(wd)), np.repeat(wd, len(s)))
    hd = np.where(np.repeat(wd, len(s)) == 0, -0.42, hd)
    Pd = F(_sur_le_bord(np.tile(S[:len(s)], len(wd)), np.repeat(wd, len(s)))[0], hd).reshape(len(wd), len(s), 3)
    _panneaux(m, Pd, colonnes, np.broadcast_to((0, 1.0, 0), Pd.shape), np.stack([_carreau(k, uk, -0.75 - 0.22 * x / RETOUR) for x in wd]), cd.reshape(len(wd), len(s), 4), "Ecaille")
    ourlet_ = shapely.LinearRing(_sur_le_bord(np.linspace(0, tour, 721)[:-1], np.zeros(720))[0])
    for j, (centre_, cell) in enumerate(_grandes_ecailles()):
        cell = cell.segmentize((0.05, 0.16, 0.5, 2.0)[d])
        V, T = L._facettes(cell, (0.050, 0.17, 0.50, None)[d])
        e = np.clip(shapely.distance(shapely.points(V), cell.exterior), 1e-4, None)
        h_, c_ = _bombe_du_dos(shapely.distance(shapely.points(V), ourlet_), np.column_stack([V + 17.0, 0 * e + 9]), e, 20 + j)
        v_ = V - centre_
        loin = np.linalg.norm(v_, axis=1)
        loin = loin / (loin + e / 0.97).clip(1e-6) / loin.clip(1e-6)      # le coeur au milieu de l'image, le bord à son bord
        P_ = F(V, h_)
        m.ajoute(P_, accorde(P_, T, np.tile((0, 1.0, 0), (len(P_), 1))), _carreau(np.full(len(V), j), v_[:, 0] * loin, v_[:, 1] * loin), "Ecaille", n=None, c=c_)
    if d >= 2:
        return m
    # le brai, entre l'écaille et l'ardoise
    sb = np.linspace(0, tour, (300, 90)[d], endpoint=False)
    q_, _ = _sur_le_bord(sb, 0 * sb + CADRE + 0.011)
    g = r.uniform(0, 50)
    balayage(m, F(q_, 0 * sb + CREUX + 0.001 + 0.002 * np.sin(3 * sb)), np.tile((0.0085, 0.0165), (len(sb), 1)), "Seve", cotes=(7, 4)[d], haut=(0, -1, 0), ferme=True, c=(0.5, 0.5, 0.0, 0.0),
             relief=lambda l_, a_: 1 + 0.42 * volume(np.stack([l_, 0.03 * np.cos(a_), 0 * l_ + g], -1).reshape(-1, 3), 0.075, 2, 3).reshape(l_.shape))
    # les pattes : du cuivre battu, deux clous chacune, jamais sur un joint
    for j in range(ECAILLES):
        x = (b[j - 1] - (tour if j == 0 else 0)) + (b[j] - (b[j - 1] - (tour if j == 0 else 0))) * (0.5 if j == 0 else r.uniform(0.26, 0.74))
        if j == FENDUE or F(*[np.atleast_2d(_sur_le_bord(np.array([x]), np.array([0.0]))[0]), np.zeros(1)])[0, 2] < SOCLE_STELE[1][1] + 0.05:
            continue
        wk = np.array([CADRE - 0.095, CADRE - 0.060, CADRE - 0.036, CADRE - 0.006, CADRE + 0.030, CADRE + 0.066])
        hk = _devant_de_stele(np.full(6, x), np.minimum(wk, CADRE - 0.05))[0].max() * np.ones(6)
        hk[:3] = np.maximum(_devant_de_stele(np.full(3, x), wk[:3])[0], hk[:3] - 0.012) + 0.0045
        hk[3], hk[4:] = 0.45 * hk[2] + 0.55 * (CREUX + 0.02), CREUX + 0.0085
        o_, n_ = _sur_le_bord(np.array([x]), np.array([0.0]))
        t_ = np.array([-n_[0, 1], n_[0, 0]])
        biais = r.uniform(-0.10, 0.10)
        def carte(z, o_=o_[0], n_=n_[0], t_=t_, hk=hk, biais=biais):
            w_ = wk[0] + z[:, 1]
            return F(o_ - n_ * w_[:, None] + t_ * (z[:, 0] + biais * z[:, 1])[:, None], np.interp(w_, wk, hk) + z[:, 2])
        e, lo = r.uniform(0.019, 0.024), wk[-1] - wk[0]
        forme = shapely.Polygon([(-e, 0.012), (-0.6 * e, 0.0), (0.7 * e, 0.0), (e, 0.014), (e * 0.92, lo - 0.016), (0.5 * e, lo), (-0.5 * e, lo), (-e, lo - 0.014)])
        L.grave(m, forme, [], carte, 0.0, "Cuivre", c=lambda z: np.column_stack([0.45 + 0.25 * volume(np.column_stack([z * 1.0, 0 * z[:, 0] + x]), 0.05, 2, 3), 0 * z[:, 0] + 0.22, 0 * z[:, 0] + 0.42, 0 * z[:, 0]]), biseau=0.0025, fond=-0.006, d=d, pas=0.016)
        for y in (0.022, lo - 0.018):
            z = carte(np.array([[0.1 * e, y, 0.0], [0.1 * e, y, 1.0]]))
            clou(m, z[0], z[1] - z[0], 0.0088, d, "Cuivre", 0.5)
    # la fente : la sève qu'on y a coulée, trois agrafes par-dessus
    x0 = b[FENDUE - 1]
    lf = b[FENDUE] - x0
    w_ = np.linspace(0.006, CADRE - 0.030, (60, 16)[d])
    def trace(w_, e):
        z, n_ = _sur_le_bord(np.full(len(w_), x0 + 0.5 * lf), w_)
        a_ = (0.44 + 0.07 * np.sin(8.0 * w_ + 1.0)) * lf + 0.016 * np.abs((w_ * 9.0 + 0.3) % 1 - 0.5)
        z, n_ = _sur_le_bord(x0 + a_ + 0.006 * volume(np.column_stack([z + 17.0, 0 * w_]), 0.05, 2, 11) + e, w_)
        u_ = a_ / lf                                       # même glissement que la nappe
        return _sur_le_bord(x0 + a_ + e + np.diagonal(glisse(np.full(len(w_), FENDUE), u_, w_)), w_)[0]
    plein = 0.35 + 0.65 * np.clip(0.6 + 1.6 * volume(np.column_stack([w_, 0 * w_, 0 * w_ + g]), 0.07, 2, 4), 0, 1)
    hf = _devant_de_stele(x0 + (0.44 + 0.07 * np.sin(8.0 * w_ + 1.0)) * lf + 0.05, w_)[0]
    bande = np.stack([F(trace(w_, e * plein), hf + z_) for e, z_ in ((-0.0075, -0.007), (-0.0035, 0.0010), (0.0035, 0.0010), (0.0075, -0.007))], 1)
    _rangs(m, bande, (0, -1.0, 0), np.stack([np.column_stack([np.full(len(w_), x), w_ * 4]) for x in (0, 0.3, 0.6, 1.0)], 1), np.stack([np.column_stack([0 * w_ + 0.5, 0 * w_ + 0.3, 0 * w_, 0.35 + 0.65 * plein])] * 4, 1), "Seve")
    cible = Maille(); cible.lots = m.lots[:ECAILLES]
    for y in (0.105, 0.225, 0.335):
        bouts = []
        for g_ in (-1, 1):
            z = trace(np.array([y + 0.012 * g_]), g_ * (0.052 + 0.01 * np.sin(40 * y)))[0]
            o_ = F(z[None], np.array([0.6]))[0]
            bouts.append(touche(cible, o_, (0, 1.0, 0), ("Ecaille",), 1.2))
        if all(x is not None for x in bouts):
            _agrafe(m, bouts[0][0], bouts[1][0], np.array([0, -1.0, 0]), d)
    # ce que la mer y a laissé, en bas, du côté du large
    for s0, w0, n_ in ((b[4] + 0.30, 0.20, 9), (b[5] + 0.12, 0.10, 6), (b[10] - 0.25, 0.16, 7)) if d == 0 else ((b[4] + 0.30, 0.20, 3),):
        for i in range(n_):
            z = _sur_le_bord(np.array([s0 + r.normal(0, 0.055)]), np.array([np.clip(w0 + r.normal(0, 0.045), 0.03, 0.36)]))[0]
            t_ = touche(cible, F(z, np.array([0.6]))[0], (0, 1.0, 0), ("Ecaille",), 1.2)
            if t_ is not None:
                (bernique if i < 2 else balane)(m, t_[0], t_[1], r.uniform(0.024, 0.036) if i < 2 else r.uniform(0.009, 0.019), r, d)
    return m


SOCLE_STELE = ((-0.10, 0.60, 4.30, -0.64, 0.75, 4), (0.60, 0.90, 3.70, -0.40, 0.68, 3))      # bas, haut, longueur, devant, derrière, nombre de blocs


def pied_de_stele(d=0):
    """Deux assises de gros blocs taillées dans les marches ; l'écaille y est engagée d'un bon pied."""
    m, r = Maille(), alea("pied_de_stele")
    for z0, z1, l, y0, y1, n in SOCLE_STELE:
        x = np.linspace(-l / 2, l / 2, n + 1)
        x[1:-1] += r.uniform(-0.10, 0.10, n - 1)
        for a, b in zip(x, x[1:]):
            pierre_libre(m, (b - a - 0.012, y1 - y0 + r.uniform(-0.03, 0.03), z1 - z0), pose((a + b) / 2, STELE_Y + (y0 + y1) / 2 + r.uniform(-0.012, 0.012), (z0 + z1) / 2, lacet=r.uniform(-0.4, 0.4)), "Calcaire", r, d, arrondi=0.040, houle=0.010, ton=r.uniform(0.45, 0.8))
    return m


def griffes(d=0):
    """Deux pattes de cuivre la prennent par ses coins bas : un avant-bras planté dans la marche, deux cercles au poignet, et des griffes qui passent le bord."""
    m, r = Maille(), alea("griffes_de_stele")
    _, _, _, tour, _ = _bord_de_stele()
    S = np.linspace(0, tour, 2000, endpoint=False)
    B, N = _sur_le_bord(S)
    def bord(g, z):
        """Le bord à la hauteur `z`, du côté `g`, dents comprises : point, normale et dessus de l'écaille."""
        i = np.flatnonzero(np.sign(B[:, 0]) == g)
        i = i[np.abs(B[i, 1] + STELE_Z - z).argmin()]
        e = float(_dent(*_ecaille_du_bord(S[i])))
        return B[i] + N[i] * e, N[i], S[i]
    k = (34, 12, 7, 4)[d]
    y = STELE_Y + 0.21
    for g in (-1, 1):
        prise = [bord(g, z) for z in (1.32, 1.58, 1.86, 2.10)]
        haut = [np.array([q[0] + n[0] * e, y, q[1] + STELE_Z + n[1] * e]) for (q, n, _), e in zip(prise, (0.050, 0.045, 0.036, 0.022))]
        x0 = haut[0][0] + g * 0.06
        q = courbe([(x0 + g * 0.02, y, 0.10), (x0 + g * 0.035, y, 0.45), (x0 + g * 0.03, y, 0.90)] + haut, k)
        u = np.linspace(0, 1, k)
        ep, la = np.interp(u, (0, .30, .48, .62, .85, 1), (0.085, 0.060, 0.056, 0.046, 0.030, 0.012)), np.interp(u, (0, .30, .48, .62, .85, 1), (0.125, 0.090, 0.088, 0.165, 0.110, 0.022))
        f = r.uniform(0, 50)
        martele = lambda l_, a_, f=f: 1 + 0.10 * np.clip(np.cos(a_), 0, 1) ** 6 + (0.030 * volume(np.stack([l_, 0.10 * np.cos(a_), 0.10 * np.sin(a_) + f], -1).reshape(-1, 3), 0.055, 2, 3).reshape(l_.shape) if d == 0 else 0)
        teinte = lambda l_, a_, f=f: np.stack([np.broadcast_to(0.45 + 0.10 * np.sin(3 * l_[:, None] + f), (len(l_), len(a_))), np.broadcast_to(0.16 + 0.5 * np.exp(-l_[:, None] / 0.12), (len(l_), len(a_))), np.broadcast_to(0.10 + 0.38 * np.clip(np.cos(a_), 0, 1) ** 4, (len(l_), len(a_))), np.zeros((len(l_), len(a_)))], -1)
        balayage(m, q, np.column_stack([ep, la]), "Cuivre", cotes=(22, 10, 6, 4)[d], haut=(g, 0, 0), c=teinte, relief=martele)
        if d < 3:                                           # le pied, boulonné ; et les deux cercles du poignet
            z = next((h for a, b, h in GRADINS if a <= np.hypot(q[0][0], y) < b), 0.0)
            tournage(m, [(0.235, z - 0.02), (0.235, z + 0.026), (0.222, z + 0.036), (0.165, z + 0.044), (0.140, z + 0.060), (0.128, z + 0.105), (0.100, z + 0.120)], "Cuivre", cotes=(40, 16, 8)[d], o=(q[0][0], y, 0), c=(0.48, 0.30, 0.45, 0))
            for a in np.radians((35, 125, 215, 305)) if d < 2 else ():
                clou(m, (q[0][0] + 0.195 * np.cos(a), y + 0.195 * np.sin(a), z + 0.037), (0, 0, 1), 0.017, d, "Cuivre", 0.5)
            for z_, h_ in ((0.66, 0.055), (0.80, 0.055)):
                i = int(np.abs(q[:, 2] - z_).argmin())
                collier(m, q[i], 0.15, d, h=h_, axe=(0, 0, 1), ouvre=(0, -1.0, 0), sur=("Cuivre",), graine=int(100 * z_) + g)
        for j, (z, long) in enumerate(((1.46, 0.27), (1.80, 0.22))):
            for cote in (1, -1):                            # devant, puis derrière
                b_, n_, s_ = bord(g, z)
                w_ = np.array([0.045, 0.13, long])
                if cote > 0:
                    h_ = _devant_de_stele(np.full(3, s_), w_)[0]
                    f_ = lambda e, h: np.array([b_[0] - n_[0] * e, STELE_Y - h, b_[1] + STELE_Z - n_[1] * e])
                    pts = [f_(-0.040, -0.24), f_(-0.046, -0.10), f_(-0.038, 0.030), f_(0.045, h_[0] + 0.050), f_(0.13, h_[1] + 0.034), f_(long, h_[2] + 0.0015)]
                else:
                    h_ = -_dos_de_stele(np.full(3, s_), w_)[0]
                    f_ = lambda e, h: np.array([b_[0] - n_[0] * e, STELE_Y + h, b_[1] + STELE_Z - n_[1] * e])
                    pts = [f_(-0.040, 0.20), f_(-0.046, 0.33), f_(-0.036, 0.455), f_(0.045, h_[0] + 0.046), f_(0.13, h_[1] + 0.030), f_(long, h_[2] + 0.0015)]
                kk = (22, 9, 5, 4)[d]
                v = np.linspace(0, 1, kk)
                balayage(m, courbe(pts, kk), np.column_stack([np.interp(v, (0, .5, .8, 1), (0.026, 0.030, 0.020, 0.0035)), np.interp(v, (0, .45, .8, 1), (0.046, 0.044, 0.026, 0.004))]), "Cuivre", cotes=(14, 7, 4, 3)[d], haut=(g, 0, 0), relief=lambda l_, a_: 1 + 0.28 * np.clip(np.cos(a_), 0, 1) ** 5, c=lambda l_, a_: np.stack([np.full((len(l_), len(a_)), 0.5), np.full((len(l_), len(a_)), 0.14), np.broadcast_to(np.clip(0.08 + 0.30 * np.clip(np.cos(a_), 0, 1) ** 4 + 0.55 * (l_[:, None] / l_[-1]) ** 3, 0, 1), (len(l_), len(a_))), np.zeros((len(l_), len(a_)))], -1))
    return m


# (nom de la ligne, bas des capitales, taille, police, largeur utile) ; mesures prises depuis le milieu de la stèle
LIGNES = (
    ("titre", 0.70, 0.280, L.TITRE, 3.75),
    ("sous_titre", 0.43, 0.140, L.ITALIQUE, 3.5),
    ("entete", -0.02, 0.115, L.TITRE, 3.3),
    ("equipe", -0.290, 0.165, L.TITRE, 3.7),
    ("date", -1.325, 0.100, L.TEXTE, 3.0),
    ("suite", -1.535, 0.090, L.ITALIQUE, 2.6),
)
PAS_EQUIPE = 0.272                         # quatre rangs au plus ; au-delà de quatre personnes, deux colonnes


def ligne(nom):
    return next(l for l in LIGNES if l[0] == nom)


def place_des_noms(q):
    """Là où le serveur écrit, l'ardoise est dressée : ni bosse ni éclat, le jeu y pose un plan."""
    return lisse(np.abs(q[:, 0]), 2.06, 1.90) * lisse(q[:, 1], -1.72, -1.62) * lisse(q[:, 1], 0.02, -0.08)


def _ligne(nom, phrase, large=None):
    """La phrase à sa place sur l'ardoise, d'un seul tenant, réduite si elle déborde."""
    _, y, haut, police, l = ligne(nom)
    vraie = L.largeur(phrase, police, haut, 0.05)
    k = min(1.0, (large or l) / vraie) if vraie else 1.0
    return L.surface(phrase, haut * k, police, 0.05, y=y + haut * (1 - k) / 2)


def _signe(nom, n=18):
    """Le signe du lieu, d'un seul tenant, avec ses trous."""
    import shapely
    g = shapely.Polygon()
    for a in E.signe(nom, n):
        g = g.symmetric_difference(shapely.Polygon(a).buffer(0))
    return g


def _eclat(x, y, e, r, n=26):
    """Le bord d'un éclat parti : des arcs, jamais un rond."""
    from shapely.geometry import Polygon
    t = np.linspace(0, 2 * np.pi, n, endpoint=False)
    g = r.uniform(0, 6.28, 2)
    k = e * (1 + 0.17 * np.sin(3 * t + g[0]) + 0.10 * np.sin(7 * t + g[1]) + r.normal(0, 0.025, n))
    return Polygon(np.column_stack([x + 1.4 * k * np.cos(t), y + k * np.sin(t)])).buffer(0)


def ardoise(titre, sous_titre, signe=None, d=0):
    """Ce qui ne change jamais. L'emblème et trois lignes de marée sont incrustés de cuivre, le nom du lieu l'est d'os : on le lit de loin, même sous la pluie.

    De près : les traits de cordeau de qui l'a gravée, deux éclats perdus, et le poli des doigts à la place des noms."""
    import shapely
    from shapely import affinity
    from shapely.geometry import LineString, Polygon, box
    m, r = Maille(), alea("ardoise", titre)
    g = r.uniform(0, 50)
    bord = Polygon(retrait(contour_stele((150, 72, 36, 18)[d]), CADRE + 0.004))
    x = np.linspace(-1, 1, (61, 31, 13, 5)[d])
    marees = shapely.union_all([LineString(np.column_stack([l * x + 0.10 * (k - 1), 0.278 - 0.050 * k + 0.012 * np.sin(8 * l * x + 1.7 * k)])).buffer(0.0085 - 0.0012 * k) for k, l in enumerate((0.95, 1.25, 0.75))])
    dore, blanc = [marees] + ([affinity.translate(affinity.scale(_signe(signe), 0.34, 0.34, origin=(0, 0)), 0, 1.38)] if signe else []), _ligne("titre", titre)
    clair = [_ligne("sous_titre", sous_titre), _ligne("entete", "PREMIÈRE RELÈVE")]
    creux = [(s, "Cuivre", (0.88, 0.04, 0.95, 0), 0.0045) for s in dore] + [(blanc, "Os", (0.90, 0.0, 0.40, 0), 0.0030)] + [(s, "Os", (0.52, 0.10, 0.20, 0), 0.0050) for s in clair]
    if d == 0:
        pris = shapely.union_all(dore + clair + [blanc]).buffer(0.005)
        for x_, y_, e in ((-1.66, 1.20, 0.20), (1.62, -1.30, 0.17), (1.99, 0.52, 0.085)):      # deux grands éclats de gel, et un coup
            s = _eclat(x_, y_, e, r).intersection(bord.buffer(-0.004)).difference(pris)
            n_ = _eclat(x_ - 0.12 * e, y_ + 0.1 * e, 0.62 * e, r).intersection(s.buffer(-0.006))
            creux += [(s.difference(n_), "Ardoise", (0.60, 0.15, 0.35, 0), 0.0050), (n_, "Ardoise", (0.66, 0.22, 0.45, 0), 0.0105)]
            pris = pris.union(s.buffer(0.004))
        traits = []                                         # le cordeau : deux lignes par rang, une au milieu
        for nom, phrase in (("titre", titre), ("sous_titre", sous_titre), ("entete", "PREMIÈRE RELÈVE")):
            x0, y0, x1, _ = _ligne(nom, phrase).bounds
            _, y, haut, _, _ = ligne(nom)
            traits += [box(x0 - 0.11 - 0.05 * k, y + e - 0.0007, x1 + 0.14 - 0.06 * k, y + e + 0.0007) for k, e in enumerate((-0.004, haut + 0.004))]
        traits += [box(-0.0007, a, 0.0007, b) for a, b in ((0.995, 1.030), (0.575, 0.690), (0.105, 0.130), (-0.080, -0.032))]
        traits = shapely.union_all(traits).difference(pris)
        creux.append((traits, "Ardoise", (0.80, 0.0, 0.6, 0), 0.0012))

    def relief(q):
        p = np.column_stack([q + g, 0 * q[:, 0]])
        return (0.0035 * volume(p * (1, 0.6, 1), 0.75, 2, 3) + 0.0008 * volume(p, 0.09, 2, 6)) * (1 - 0.88 * place_des_noms(q))

    def teinte(q):
        p = np.column_stack([q + g, 0 * q[:, 0]])
        v = volume(p, 0.45, 3, 7)
        doigts = np.exp(-(q[:, 0] / 1.45) ** 4) * lisse(q[:, 1], -1.30, -1.10) * lisse(q[:, 1], 0.02, -0.14)
        coule = np.clip(volume(p * (1, 0.05, 1), 0.060, 2, 9) - 0.10, 0, 1) * (np.exp(-np.clip(0.69 - q[:, 1], 0, 9) / 0.20) * (q[:, 1] < 0.69) + 0.7 * np.exp(-np.clip(0.14 - q[:, 1], 0, 9) / 0.16) * (q[:, 1] < 0.14))
        ombre = np.exp(-shapely.distance(shapely.points(q), bord.exterior) / 0.07)
        return np.clip(np.column_stack([0.24 + 0.10 * v + 0.10 * doigts + 0.55 * coule, 0.16 + 0.30 * np.clip(-v, 0, 1) + 0.55 * ombre - 0.12 * doigts, 0.08 + 0.34 * doigts, 0 * v]), 0, 1)
    return L.grave(m, bord, creux, lambda q: FACE(q + (0, 0, CREUX)), 0.0065, "Ardoise", c=teinte, relief=relief, fond=None, d=d, pas=0.042)


def stele_noms(noms, date="", suite="", d=0):
    """Ce que le serveur dicte, en sève : elle brille tant qu'elle est fraîche. Le jeu écrit ces lignes lui-même sur un plan lisse, aux mêmes places ; ce module sert aux images."""
    from shapely import affinity
    m = Maille()
    carte = lambda q: FACE(q + (0, 0, CREUX + 0.0022))
    colonnes = 1 if len(noms) <= 4 else 2
    lignes = [(affinity.translate(_ligne("equipe", n.upper(), None if colonnes == 1 else 1.8), (i % colonnes - (colonnes - 1) / 2) * 1.95, -(i // colonnes) * PAS_EQUIPE), "Seve", (0.5, 0, 0, 0.5)) for i, n in enumerate(noms)]
    lignes += [(_ligne(nom, t), "Os", (0.62, 0.05, 0.2, 0)) for nom, t in (("date", date), ("suite", suite)) if t]
    for s, mat, c in lignes if d < 3 else ():
        V, T = L._facettes(s.simplify((0.0, 0.0006, 0.002)[d]), None)
        P = carte(np.column_stack([V, 0 * V[:, 0]]))
        n = np.tile((0, -1.0, 0), (len(P), 1))
        m.ajoute(P, accorde(P, T, n), V / TUILE_M.get(mat, 1.0), mat, n=n, c=np.tile(c, (len(P), 1)))
    return m


# ---- la plaque de qui est descendu sans personne ------------------------------------------------------------------------------------------------
PLAQUE, PLAQUE_X = (1.36, 0.27), 1.12       # longueur, hauteur ; elle se tient à part, à droite, là où les rampes du puits ne la cachent pas


@cache
def _appui():
    """La plaque s'appuie vraiment contre le cadre : pied de la plaque, et pente en degrés."""
    s = stele(1)
    z0, zc = SOCLE_STELE[1][1] + 0.003, 1.02
    y = min(touche(s, (x, STELE_Y - 2.0, zc), (0, 1.0, 0), ("Ecaille",), 4.0)[0][1] for x in PLAQUE_X + np.linspace(-0.66, 0.66, 15))
    y0 = y - 0.085
    return np.array([PLAQUE_X, y0, z0]), float(np.degrees(np.arctan2(y - y0, zc - z0)))


def _sur_plaque(avance=0.0):
    o, pente = _appui()
    a = np.radians(pente)
    v, w = np.array([0, np.sin(a), np.cos(a)]), np.array([0, -np.cos(a), np.sin(a)])
    return plan(o + w * avance, (1, 0, 0), v, w)


def plaque_seul(d=0):
    """Du cuivre poli, appuyé contre l'écaille : il attend le nom de qui remontera sans personne."""
    from shapely.geometry import Polygon
    m, r = Maille(), alea("plaque_seul")
    l, h = PLAQUE[0] / 2, PLAQUE[1]
    g = r.uniform(0, 50)
    bord = Polygon([(-l + 0.03, 0), (l - 0.03, 0), (l, 0.03), (l, h - 0.03), (l - 0.03, h), (-l + 0.03, h), (-l, h - 0.03), (-l, 0.03)])
    relief = lambda q: 0.0011 * volume(np.column_stack([q + g, 0 * q[:, 0]]), 0.055, 2, 5) + 0.0015 * volume(np.column_stack([q + g, 0 * q[:, 0]]), 0.30, 2, 6)

    def teinte(q):
        bord_ = np.minimum(l - np.abs(q[:, 0]), np.minimum(q[:, 1], h - q[:, 1]))
        poli = np.exp(-(q[:, 0] / 0.60) ** 4) * np.exp(-((q[:, 1] - 0.10) / 0.10) ** 2)
        return np.clip(np.column_stack([0.52 + 0.40 * poli, 0.14 + 0.55 * np.exp(-bord_ / 0.014) - 0.12 * poli, 0.35 + 0.6 * poli, 0 * poli]), 0, 1)
    mots = L.surface("SANS PERSONNE", 0.050, L.TITRE, 0.16, y=h - 0.084)
    L.grave(m, bord, [(mots, "Laque", (0.0, 1.0, 0.0, 0))], _sur_plaque(0.006), 0.0028, "Cuivre", c=teinte, biseau=0.003, relief=relief if d < 2 else None, fond=-0.012, d=d, pas=0.040)
    F = _sur_plaque(0.006)
    if d < 2:
        for x in (-l + 0.045, l - 0.045):
            for y in (0.045, h - 0.045):
                p = F(np.array([[x, y, 0.0], [x, y, 1.0]]))
                clou(m, p[0], p[1] - p[0], 0.010, d, "Cuivre", 0.5)
    if d < 3:
        o, _ = _appui()
        for x in (-0.47, 0.47):                             # deux taquets de pierre : elle ne glisse pas
            pierre_libre(m, (0.13, 0.070, 0.060), pose(o[0] + x, o[1] - 0.046, o[2] + 0.024, lacet=8 * x), "Calcaire", r, d, arrondi=0.012, houle=0.003, ton=0.55)
    return m


def plaque_nom(nom, d=0):
    """Un nom d'exemple sur la plaque. En jeu, c'est le serveur qui l'écrit."""
    m = Maille()
    k = min(1.0, 1.16 / max(L.largeur(nom, L.TITRE, 0.105, 0.05), 1e-6))
    V, T = L._facettes(L.surface(nom.upper(), 0.105 * k, L.TITRE, 0.05, y=0.045), None)
    F = _sur_plaque(0.0085)
    P = F(np.column_stack([V, 0 * V[:, 0]]))
    n = np.tile(F(np.array([[0, 0, 1.0]]))[0] - F(np.zeros((1, 3)))[0], (len(P), 1))
    return m.ajoute(P, accorde(P, T, n), V, "Seve", n=n, c=np.tile((0.5, 0, 0, 1.0), (len(P), 1)))


# ---- la relique, derrière la stèle ------------------------------------------------------------------------------------------------------------
NICHE_Y = STELE_Y + 0.62                   # le devant de sa dalle ; on la regarde depuis le large


def niche(phrase="SIFFLET DE LA TREIZIÈME RONDE", d=0):
    """Une dalle noire, une tablette, deux petites côtes et un auvent de coquille : on garde là ce que le donjon a rendu. Quatre barreaux, une chandelle."""
    from shapely.geometry import box
    m, r = Maille(), alea("niche")
    y = NICHE_Y
    pierre_libre(m, (0.94, 0.15, 1.128), pose(0, y - 0.075, 1.756), "Ardoise", r, d, arrondi=0.018, houle=0.004, ton=0.22)
    for i, (p, n, uv, c, t, mat) in enumerate(m.lots):      # la suie de la chandelle
        c = np.array(c, float)
        s = np.exp(-((p[:, 0] - 0.27 - 0.05 * np.sin(5 * p[:, 2])) / (0.05 + 0.09 * np.clip(p[:, 2] - 1.25, 0, 1))) ** 2) * lisse(p[:, 2], 1.24, 1.36)
        c[:, 0], c[:, 1] = np.clip(c[:, 0] - 0.20 * s, 0, 1), np.clip(c[:, 1] + 0.8 * s, 0, 1)
        m.lots[i] = (p, n, uv, c, t, mat)
    for x in (-0.37, 0.37):
        pierre_libre(m, (0.17, 0.23, 0.215), pose(x, y - 0.045, 0.985, lacet=3 * x), "Calcaire", r, d, arrondi=0.03, houle=0.006, ton=0.55)
    pierre_libre(m, (1.08, 0.37, 0.105), pose(0, y + 0.035, 1.145), "Calcaire", r, d, arrondi=0.020, houle=0.005, ton=0.7)
    haut = 1.145 + 0.0525
    for x in (-0.445, 0.445):
        os_long(m, [(x, y + 0.115, haut - 0.02), (x * 1.01, y + 0.125, 1.72), (x, y + 0.110, 2.30)], 0.040, 0.030, r, d, cotes=9, pas=0.14, tete=0.9)
        for z in (1.36, 2.10):
            collier(m, (x, y + 0.118, z), 0.036, d, h=0.013, graine=int(z * 10))
    n_, k = ((61, 15), (31, 8), (13, 4), (7, 3))[d]          # l'auvent : une coquille cannelée, en deux peaux et un bord
    u, v = np.meshgrid(np.linspace(-1, 1, n_), np.linspace(0, 1, k), indexing="ij")
    cannel = np.cos(11 * np.pi * u) * (0.15 + 0.85 * v)

    def peau(e):
        x = 0.60 * u * (0.55 + 0.45 * np.sin(np.pi / 2 * np.clip(v + 0.25, 0, 1)))
        return np.stack([x, y - 0.03 + 0.34 * np.sin(np.pi / 2 * v) * (1 - 0.30 * u ** 2), 2.47 - 0.15 * (1 - np.cos(np.pi / 2 * v)) - 0.16 * u ** 2 + 0.007 * cannel - e], -1).reshape(-1, 3)
    i = np.arange(n_ * k).reshape(n_, k)
    f = np.concatenate([np.stack([i[:-1, :-1], i[1:, :-1], i[1:, 1:]], -1).reshape(-1, 3), np.stack([i[:-1, :-1], i[1:, 1:], i[:-1, 1:]], -1).reshape(-1, 3)])
    stries = 0.5 + 0.5 * np.sin(34 * v.ravel() + 2 * np.sin(3 * u.ravel()))
    for e, s in ((0.0, 1), (0.024, -1)):
        P = peau(e)
        c = np.column_stack([0.45 + 0.30 * stries, 0.15 + 0.45 * np.clip(-cannel.ravel(), 0, 1) + (0.35 if s < 0 else 0), 0.2 + 0.6 * (v.ravel() > 0.97), 0 * stries])
        m.ajoute(P, accorde(P, f, np.tile((0, 0.3 * s, 1.0 * s), (len(P), 1))), np.column_stack([P[:, 0], P[:, 1] + P[:, 2]]), "Ecaille", n=None, c=np.clip(c, 0, 1))
    tour = np.concatenate([i[0], i[1:, -1], i[-1, -2::-1]])
    A, B = peau(0.0)[tour], peau(0.024)[tour]
    P = np.concatenate([A, B]); q = len(tour); j = np.arange(q - 1)
    f = np.concatenate([np.stack([j, j + 1, j + q + 1], 1), np.stack([j, j + q + 1, j + q], 1)])
    m.ajoute(P, accorde(P, f, np.tile((A - (0, y, 2.35)) * (1, 1, 0.2), (2, 1))), np.column_stack([P[:, 0] + P[:, 1], P[:, 2]]), "Ecaille", n=None, c=np.tile((0.7, 0.1, 0.8, 0), (len(P), 1)))
    if d < 3:                                               # une traverse, quatre barreaux plantés dans la tablette
        balayage(m, [(-0.445, y + 0.165, 2.19), (0.445, y + 0.165, 2.19)], 0.010, "Cuivre", cotes=(10, 7, 4)[d], haut=(0, 1, 0), c=(0.5, 0.2, 0.6, 0))
        for x in (-0.325, -0.130, 0.130, 0.325):
            balayage(m, [(x, y + 0.172, haut - 0.03), (x, y + 0.172, 2.215)], 0.0085, "Cuivre", cotes=(10, 7, 4)[d], haut=(0, 1, 0), c=(0.55, 0.15, 0.7, 0))
            if d < 2:
                tournage(m, [(0.020, haut - 0.004), (0.019, haut + 0.006), (0.0085, haut + 0.012)], "Cuivre", cotes=(14, 8)[d], o=(x, y + 0.172, 0), c=(0.45, 0.35, 0.5, 0))
    from .coussins import rembourre
    rembourre(m, 0.30, 0.22, 0.060, pose(0, y + 0.055, haut, lacet=3), "Garance", d, ton=0.45, use=0.2, graine=3, creux=((0.0, 0.0, 0.055, 0.008),), joue=0.050)
    W.chandelle(m, pose(0.275, y + 0.070, haut), d)
    k_ = min(1.0, 0.72 / L.largeur(phrase, L.TITRE, 0.030, 0.10))
    g = plan((0, y + 0.222, 1.145), (-1, 0, 0), (0, 0, 1), (0, 1, 0))      # lu depuis le large : la droite de qui regarde est à -X
    L.grave(m, box(-0.42, -0.034, 0.42, 0.034), [(L.surface(phrase, 0.030 * k_, L.TITRE, 0.10, y=-0.015 * k_), "Cuivre", (0.06, 0.95, 0, 0))], g, 0.0016, "Cuivre", c=(0.62, 0.15, 0.6, 0), biseau=0.002, fond=-0.012, d=d, pas=0.12)
    if d < 2:
        for x in (-0.402, 0.402):
            clou(m, (x, y + 0.223, 1.145), (0, 1, 0), 0.006, d, "Cuivre", 0.5)
    return m


def coussin_de_relique():
    """Là où la relique repose : le dessus du coussin."""
    return np.array([0.0, NICHE_Y + 0.055, 1.145 + 0.0525 + 0.052])


def sifflet(d=0):
    """Le sifflet de la treizième ronde : un sifflet de bord, noir de suie, l'embouchure claire d'avoir servi. Posé à plat, 17 cm."""
    m, r = Maille(), alea("sifflet")
    suie, clair = (0.07, 0.72, 0.12, 0), (0.75, 0.05, 0.95, 0)
    n = (30, 14, 7, 4)[d]
    z = 0.021
    q = courbe([(-0.098, 0, z + 0.003), (-0.040, 0, z + 0.006), (0.020, 0, z + 0.004), (0.050, 0, z - 0.001)], n)
    s = np.linspace(0, 1, n)
    balayage(m, q, 0.0044 + 0.0036 * s ** 1.5 + 0.0016 * np.exp(-((s - 0.02) / 0.03) ** 2), "Fer", cotes=(14, 9, 6, 4)[d], tuile=0.3,
             c=lambda l, a: np.stack([np.repeat((u + (v - u) * np.exp(-(l / l.max() / 0.12) ** 2))[:, None], len(a), 1) for u, v in zip(suie, clair)], -1))
    a = np.linspace(-np.pi / 2, np.pi / 2, (13, 8, 5, 4)[d])
    tournage(m, np.column_stack([0.0185 * np.cos(a), 0.0185 * np.sin(a)]), "Fer", cotes=(24, 13, 8, 5)[d], o=(0.064, 0, 0.0185), c=suie)
    boite(m, (0.092, 0.0034, 0.020), "Fer", o=(0.000, 0, z - 0.011), biseau=0.001, d=d, r=r, ton=0.10)
    if d < 2:
        for x in (-0.066, -0.030, 0.036):                   # trois bagues
            i = int(np.argmin(np.abs(q[:, 0] - x)))
            anneau(m, q[i], (1, 0, 0), 0.0068 + 0.002 * (x > 0), 0.0016, d, "Cuivre", c=(0.5, 0.4, 0.7, 0))
        anneau(m, (0.034, 0, z - 0.024), (0, 1, 0), 0.0075, 0.0015, d, "Cuivre", c=(0.5, 0.4, 0.7, 0))
        t = np.linspace(0, 1, 40)
        corde(m, np.column_stack([0.034 + 0.050 * np.sin(2 * np.pi * t) * (0.4 + t) - 0.03 * t, -0.012 - 0.065 * np.sin(np.pi * t), np.full(40, 0.0045)]), 0.0026, d, usee=0.4, graine=3)
    return m


# ---- ce qui compte les personnes ------------------------------------------------------------------------------------------------------------
ACCROCHE = np.array([0.0, 0.90, 2.52])     # d'où pend la lampe d'une veilleuse
LAMPE_E = 1.45


def veilleuse(rang=0, d=0):
    """Une corne d'os plantée au bord du chemin. La lampe pend d'une corde qui court jusqu'au taquet : on la descend pour l'allumer. La plaque dit de qui est cette lampe."""
    m, r = Maille(), alea("veilleuse", rang)
    axe = [(0, 0.0, -0.35), (0, -0.14, 0.7), (0, -0.16, 1.6), (0, 0.10, 2.45), (0, 0.55, 2.86), (0, 0.90, 2.80)]
    os_long(m, axe, 0.125, 0.040, r, d, cotes=10, haut=(1, 0, 0), pas=0.26, tete=0.7, taches=(0.43,))
    q = courbe(axe, 200)
    en = lambda z: q[int(np.argmin(np.abs(q[:150, 2] - z)))]
    sabot(m, (*en(0.02)[:2], 0.0), 0.165, d, graine=rang)
    for z, h in ((1.60, 0.026), (1.70, 0.026), (2.06, 0.030)):
        collier(m, en(z), 0.105, d, h=h, graine=rang * 10 + int(10 * z), axe=(0, 0.12 if z > 1.8 else 0, 1))
    if d > 2:
        return m
    bout = q[-4]
    anneau(m, bout + (0, 0, -0.062), (1, 0, 0), 0.034, 0.0085, d, "Cuivre", c=(0.5, 0.25, 0.8, 0))      # l'oeil où la corde tourne
    ligature(m, bout + (0, 0, 0.0), q[-1] - q[-8], 4, 0.008, d, portee=0.16, defaut=0.05, graine=rang)
    tq = touche(m, en(1.32) + (0, 1.0, 0), (0, -1.0, 0), ("Os",), 2.0)
    if tq is not None:                                      # le taquet, côté puits, et la corde tournée dessus
        t = tq[0]
        boite(m, (0.030, 0.050, 0.060), "Fer", o=t + (0, 0.020, 0), biseau=0.006, d=d, ton=0.45)
        balayage(m, [t + (0, 0.052, -0.105), t + (0, 0.046, 0), t + (0, 0.052, 0.105)], np.array([0.008, 0.014, 0.008]), "Fer", cotes=(10, 7, 4)[d], haut=(1, 0, 0), c=(0.55, 0.15, 0.75, 0))
        corde(m, [ACCROCHE + (0, 0, 0.012), ACCROCHE + (0, 0.004, 0.10), bout + (0, 0.018, -0.092), bout + (0, -0.030, -0.110), t + (0, 0.085, 0.16), t + (0, 0.072, 0.03)], 0.0085, d, graine=rang + 4)
        if d < 2:
            a = np.linspace(0, 6 * np.pi, 90)               # trois tours en huit
            corde(m, np.column_stack([t[0] + 0.030 * np.sin(2 * a), t[1] + 0.064 + 0.0035 * a / np.pi, t[2] + 0.062 * np.cos(a)]), 0.0085, d, graine=rang + 9, fin="effiloche")
    av = touche(m, en(1.42) - (0, 1.0, 0), (0, 1.0, 0), ("Os",), 2.0)
    if av is not None:                                      # la plaque : autant d'encoches que de rang
        o = av[0] + (0, -0.006, 0)
        boite(m, (0.062, 0.005, 0.098), "Cuivre", o=o, biseau=0.0015, d=d, ton=0.6)
        for k in range(rang % 4 + 1):
            x = (k - (rang % 4) / 2) * 0.0125
            boite(m, (0.0036, 0.0016, 0.046), "Cuivre", o=o + (x, -0.0028, -0.006), biseau=0.0004, d=max(d, 1), ton=0.02, creux=0.95)
        for z in (-0.040, 0.040):
            clou(m, o + (0, -0.0028, z), (0, -1, 0), 0.0055, d, "Fer")
    return m


def veilleuse_lampe(d=0):
    """La lampe seule, à part : le jeu la balance et l'allume."""
    m = Maille()
    m.joint(lampe_seve(d, LAMPE_E), pose())
    return m


def pieu(v=0, d=0):
    """Un garde qui n'a pas été relevé : un os planté, calé de trois pierres, son casque, et ce qu'il a laissé."""
    m, r = Maille(), alea("seuil_pieu", v)
    p = r.uniform(-0.07, 0.07, 2)
    h = (1.46, 1.58, 1.38, 1.52, 1.43, 1.62)[v % 6]
    os_long(m, [(0, 0, -0.35), (p[0] * 0.5, p[1] * 0.5, 0.75), (p[0], p[1], h)], 0.064, 0.040, r, d, cotes=9, pas=0.22, tete=0.9)
    en = lambda z: np.array([p[0] * z / h, p[1] * z / h, z])
    _cales(m, r, d, 0.064)
    for z in (0.98, 1.05, 0.70):
        collier(m, en(z), 0.052, d, h=0.018, graine=v * 7 + int(z * 100))
    cas = W.casque_garde(v % 3, d)
    dedans = touche(cas, (0, 0, 0.03), (0, 0, 1.0), None, 1.0)
    cime = touche(m, (p[0], p[1], h + 1.0), (0, 0, -1.0), ("Os",), 2.0)
    zc = (cime[0][2] if cime is not None else h) - (dedans[0][2] if dedans is not None else 0.24) - 0.004
    m.joint(cas, pose(p[0], p[1], zc, lacet=r.uniform(-24, 24), tangage=(-4, 6, 2, -3, 9, -6)[v % 6], roulis=(3, -5, 7, -2, 4, -8)[v % 6]))
    if d > 2:
        return m
    k = v % 6
    devant = lambda z, x=0.0: touche(m, en(z) + (x, -1.0, 0), (0, 1.0, 0), ("Os",), 2.0)
    if k in (0, 4):                                         # la gamelle, pendue à un clou ou posée au pied
        if k == 0 and (t := devant(0.84)) is not None:
            W.timbale_pendue(m, t[0], d)
        else:
            W.bol(m, pose(0.02, -0.27, 0.0, lacet=40), d, plein=True)
    elif k == 1 and (t := devant(0.965)) is not None:       # les clés qui n'ouvrent rien
        o = t[0] + (0, -0.012, -0.050)
        anneau(m, o, (0.2, 1, 0), 0.040, 0.0045, d)
        for g, a in ((-1, 9), (0, -3), (1, 13)):
            b = o + (0.014 * g, -0.004 - 0.006 * abs(g), -0.040)
            u = np.array([np.sin(np.radians(a * g)), -0.02, -np.cos(np.radians(a * g))])
            balayage(m, [b, b + u * 0.105], 0.0042, "Fer", cotes=(9, 6, 4)[d], c=(0.5, 0.3, 0.6, 0))
            anneau(m, b + (0, 0, 0.002), (0.1, 1, 0), 0.015, 0.0035, min(d, 1))
            boite(m, (0.026, 0.006, 0.020), "Fer", o=b + u * 0.088 + (0.013, 0, 0), biseau=0.0015, d=d, r=r)
    elif k == 2:                                            # un bout de drap rouge noué au cercle
        _ruban(m, en(0.955) + (0.0, -0.066, 0), 0.085, 0.46, r, d)
    elif k == 3:                                            # une chandelle neuve, que personne n'est venu allumer
        W.chandelle(m, pose(0.16, -0.20, 0.0), d, neuve=True)
    elif k == 5:                                            # un croc cassé, lié à l'os
        W.gaffe(m, pose(en(0.0)[0] + 0.094, -0.01, 0.0, roulis=2.0), d, graine=5, casse=True)
        for z in (0.60, 1.16):
            enlace(m, en(z) + (0.045, 0, 0), (0, 0, 1), 3, 0.0065, d, portee=0.24, sur=("Os", "Bois"), graine=int(10 * z))
    return m


def _cales(m, r, d, rayon):
    """Trois pierres chassées contre un pied. Elles suffisent à dire qu'il est planté, et pas posé."""
    for a in np.array([20.0, 145.0, 262.0]) + r.uniform(-18, 18, 3):
        t = np.radians(a)
        l, w, e = r.uniform(0.15, 0.21), r.uniform(0.10, 0.14), r.uniform(0.10, 0.15)
        b = rayon * 1.35 + w / 2
        pierre_libre(m, (l, w, e), pose(b * np.cos(t), b * np.sin(t), e * 0.18, lacet=a + 90 + r.uniform(-12, 12), tangage=r.uniform(4, 15)), "Calcaire", r, d, arrondi=0.022, houle=0.007, ton=r.uniform(0.3, 0.6), pas=(0.028, 0.09, 0.4, 9.0))


def _ruban(m, o, large, long, r, d, matiere="Garance"):
    """Un pan d'étoffe noué, qui pend : deux peaux, des plis, un bas déchiré."""
    n, k = ((9, 34), (5, 14), (3, 6))[min(d, 2)]
    f = r.uniform(0, 6.28, 3)
    u, s = np.meshgrid(np.linspace(-1, 1, n), np.linspace(0, 1, k), indexing="ij")
    l = long * (1 + 0.10 * np.sin(5 * u + f[0]) + 0.05 * np.sin(13 * u + f[1]))
    x = large / 2 * u * (0.35 + 0.65 * lisse(s, 0.0, 0.25))
    y = -0.006 - 0.016 * np.sin(2.6 * u + 5 * s + f[2]) * lisse(s, 0.0, 0.3) - 0.010 * s
    derriere = Derriere(m, (o[0] - large, o[0] + large), (o[2] - 1.25 * long, o[2] + 0.05), pas=0.006, marge=0.016, jeu=0.005, sauf=())      # il passe devant le cercle, il ne le traverse pas
    y = np.minimum(y, derriere((o[0] + x + 0.02 * s).ravel(), (o[2] - l * s).ravel()).reshape(x.shape) - o[1])
    P = np.stack([o[0] + x + 0.02 * s, o[1] + y, o[2] - l * s], -1)
    i = np.arange(n * k).reshape(n, k)
    t = np.concatenate([np.stack([i[:-1, :-1], i[1:, :-1], i[1:, 1:]], -1).reshape(-1, 3), np.stack([i[:-1, :-1], i[1:, 1:], i[:-1, 1:]], -1).reshape(-1, 3)])
    c = np.column_stack([0.45 + 0.2 * np.sin(4 * u.ravel() + f[0]), 0.15 + 0.35 * s.ravel(), 0.1 + 0.3 * (np.abs(u.ravel()) > 0.9), 0 * s.ravel()])
    for g in (1, -1):
        q = P.reshape(-1, 3) + (0, -0.0011 * g, 0)
        m.ajoute(q, accorde(q, t, np.tile((0, -1.0 * g, 0), (len(q), 1))), np.column_stack([x.ravel(), (l * s).ravel()]) / TUILE_M.get(matiere, 1.0), matiere, n=None, c=np.clip(c, 0, 1))
    bord = np.concatenate([i[:, 0], i[-1, 1:], i[-2::-1, -1], i[0, -2:0:-1]])      # la tranche
    q, b = P.reshape(-1, 3)[bord], len(bord)
    a, a_ = np.arange(b), (np.arange(b) + 1) % b
    T = np.concatenate([np.stack([a, a_, a_ + b], 1), np.stack([a, a_ + b, a + b], 1)])
    Q = np.concatenate([q + (0, -0.0011, 0), q + (0, 0.0011, 0)])
    dehors = np.tile(q - P.reshape(-1, 3).mean(0), (2, 1)) * (1, 0, 1)
    m.ajoute(Q, accorde(Q, T, dehors), np.column_stack([np.tile(a * 0.01, 2), np.repeat([0.0, 0.01], b)]), matiere, c=np.tile((0.42, 0.25, 0.5, 0), (2 * b, 1)))
    balayage(m, courbe([o + (-0.045, 0.030, 0.012), o + (-0.030, -0.008, 0.004), o + (0.030, -0.010, -0.004), o + (0.045, 0.030, 0.008)], 9), np.tile((0.014, 0.008), (9, 1)), matiere, cotes=(8, 6, 4)[min(d, 2)], c=(0.5, 0.3, 0.3, 0))


def pieu_nu(d=0):
    """Celui-là n'a pas de casque. Des mains l'ont poli, à hauteur de main, et le crochet attend."""
    m, r = Maille(), alea("pieu_nu")
    os_long(m, [(0, 0, -0.35), (0.02, -0.01, 0.75), (0.01, 0.02, 1.50)], 0.064, 0.042, r, d, cotes=9, pas=0.22, tete=0.5)
    _cales(m, r, d, 0.064)
    for i, (p, n, uv, c, t, mat) in enumerate(m.lots):
        if mat == "Os":
            c = np.array(c, float)
            w = np.exp(-((p[:, 2] - 1.18) / 0.20) ** 2)[:, None]
            m.lots[i] = (p, n, uv, np.clip(c * (1 - 0.8 * w) + np.array([0.95, 0.0, 0.75, 0]) * 0.8 * w, 0, 1), t, mat)
    collier(m, (0.015, 0.0, 0.80), 0.055, d, h=0.020, graine=4)
    t = touche(m, (0.013, -1.0, 1.36), (0, 1.0, 0), ("Os",), 2.0)
    if t is not None and d < 3:
        o = t[0]
        balayage(m, courbe([o + (0, 0.02, 0), o + (0, -0.045, -0.004), o + (0, -0.085, 0.010), o + (0, -0.092, 0.050)], (14, 7, 4)[d]), np.linspace(0.0085, 0.0055, (14, 7, 4)[d]), "Cuivre", cotes=(10, 6, 4)[d], c=(0.9, 0.05, 0.95, 0))
        if d < 2:
            clou(m, o + (0, 0, -0.030), t[1], 0.007, d, "Cuivre")
    return m


# ---- le maillon devenu banc ------------------------------------------------------------------------------------------------------------
BANC_H, BANC_R = 0.465, 0.165              # hauteur d'assise, rayon de la barre


def _barre_du_maillon(n):
    """Le maillon entier, debout sur la tranche : sa moitié basse est dans le quai. Long de 2,5 m."""
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    rx, dr = 0.61, 0.475
    return np.column_stack([np.sign(np.cos(a)) * dr + rx * np.cos(a), 0 * a, rx * np.sin(a) + BANC_H - BANC_R - rx])


def banc_maillon(d=0):
    """Un maillon de l'ancienne chaîne. Il n'en dépasse qu'une barre, à hauteur de siège : des gens s'y sont assis en attendant leur équipe.

    De près : le fer clair où l'on s'assied, le coussin lié, une partie de mérelle gravée dans la rouille et jamais finie."""
    from shapely.geometry import LineString
    import shapely
    m, r = Maille(), alea("banc_maillon")
    n, k = ((132, 30), (48, 14), (24, 8), (14, 5))[d]
    q = _barre_du_maillon(n)
    f = r.uniform(0, 50)
    l0 = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(np.vstack([q, q[:1]]), axis=0), axis=1))])

    def lieu(l, a):
        x = np.interp(l, l0, np.append(q[:, 0], q[0, 0]))[:, None]
        z = np.interp(l, l0, np.append(q[:, 2], q[0, 2]))[:, None]
        return x, z

    def creuse(l, a):                                       # la mer l'a mangé par plaques
        g = np.stack([np.repeat(l[:, :1], a.shape[1], 1) + f, 0.165 * np.cos(a), 0.165 * np.sin(a)], -1).reshape(-1, 3) if l.ndim == 2 else None
        b = volume(g, 0.16, 3, 5) * 0.030 + np.clip(volume(g, 0.05, 2, 8) - 0.15, 0, 1) * -0.055
        return 1 + b.reshape(a.shape)
    balayage(m, q, BANC_R, "Fer", cotes=k, ferme=True, haut=(0, 1, 0), relief=creuse if d < 2 else None, tuile=0.8, c=(0.42, 0.30, 0.25, 0))
    for i, (p, nn, uv, c, t, mat) in enumerate(m.lots):
        c, p = np.array(c, float), np.array(p, float)
        assis = np.exp(-(p[:, 0] / 0.52) ** 4) * lisse(nn[:, 2], 0.45, 0.95) * (p[:, 2] > 0.2)
        sol = np.exp(-np.clip(p[:, 2], 0, 9) / 0.07)
        p[:, 2] -= 0.004 * assis
        v = volume(p + f, 0.13, 3, 9)
        c[:, 0] = np.clip(0.38 + 0.16 * v + 0.50 * assis - 0.15 * sol, 0, 1)
        c[:, 1] = np.clip((0.32 + 0.35 * np.clip(-v, 0, 1) + 0.35 * sol) * (1 - 0.9 * assis), 0, 1)
        c[:, 2] = np.clip(0.18 + 0.75 * assis, 0, 1)
        m.lots[i] = (p, nn, uv, c, t, mat)
    for s in (-1, 1):                                       # le quai s'est soulevé autour de lui
        for j in range(5 if d < 3 else 2):
            a = np.radians(s * 90 - 90 + (j - 2) * 66 + r.uniform(-9, 9))
            l, w, e = r.uniform(0.30, 0.44), r.uniform(0.20, 0.30), r.uniform(0.07, 0.10)
            b = 0.215 + w / 2
            pierre_libre(m, (l, w, e), pose(s * 0.99 + b * np.cos(a) * 1.10, b * np.sin(a), 0.014 + r.uniform(-0.01, 0.014), lacet=np.degrees(a) + 90 + r.uniform(-7, 7), tangage=r.uniform(7, 17)), "Ardoise", r, d, arrondi=0.010, houle=0.006, ton=r.uniform(0.25, 0.5))
    if d > 2:
        return m
    from .coussins import rembourre                         # le coussin : il épouse la barre, les deux cordes l'étranglent, il a gardé la place des gens

    def epouse(p):
        y = np.clip(np.abs(p[:, 1]), 0, 0.155)
        return np.column_stack([p[:, 0] + 0.27, p[:, 1], p[:, 2] + BANC_H - 0.006 + 0.94 * (np.sqrt(BANC_R ** 2 - y ** 2) - BANC_R)])
    rembourre(m, 0.46, 0.30, 0.088, pose(), "Toile", d, ton=0.42, use=0.9, graine=8, epouse=epouse, liens=(-0.11, 0.12), creux=((0.01, 0.0, 0.085, 0.016),),
              piece=(0.168, 0.030, 0.062, 0.070, 11) if d == 0 else None, paille=(-0.222, 0.118, 148) if d == 0 else None)
    for x in (0.16, 0.39):
        enlace(m, (x, 0, BANC_H - BANC_R), (1, 0, 0), 2, 0.0062, d, portee=0.40, sur=("Fer", "Toile"), graine=int(100 * x), bout=0.14 if x > 0.2 else 0.0)
    if d < 2:                                               # la mérelle : trois lignes, trois jetons de cuivre, deux cailloux, et personne n'a rejoué
        c = 0.062
        traits = shapely.union_all([LineString(s).buffer(0.0016) for s in ([(-c, -c), (c, -c), (c, c), (-c, c), (-c, -c)], [(-c, 0), (c, 0)], [(0, -c), (0, c)], [(-c, -c), (c, c)], [(-c, c), (c, -c)])])
        V, T = L._facettes(traits, 0.02)
        rayon = BANC_R + 0.0006
        sur = lambda x, y, h=0.0: np.column_stack([x - 0.26, (rayon + h) * np.sin(y / rayon), BANC_H - BANC_R - 0.004 + (rayon + h) * np.cos(y / rayon)])
        P = sur(V[:, 0], V[:, 1], 0.0022)
        nn = _unite(np.column_stack([0 * P[:, 0], P[:, 1], P[:, 2] - BANC_H + BANC_R]))
        m.ajoute(P, accorde(P, T, nn), V, "Fer", n=nn, c=np.tile((0.05, 0.95, 0.0, 0), (len(P), 1)))
        for x, y, mat in ((-c, c, 1), (0, 0, 1), (c, 0, 1), (-c, 0, 0), (c, -c, 0)):
            o = sur(np.array([x]), np.array([y]), 0.002)[0]
            n_ = _unite(np.array([[0, o[1], o[2] - BANC_H + BANC_R]]))[0]
            if mat:
                clou(m, o, n_, 0.0105, d, "Cuivre", 0.7)
            else:
                pierre_libre(m, (0.021, 0.016, 0.011), pose(o[0], o[1] + 0.002, o[2] + 0.005, lacet=40 * x / c, tangage=np.degrees(-y / rayon)), "Calcaire", r, 1, arrondi=0.005, houle=0.0008, ton=0.8)
    W.timbale(m, pose(-0.44, -0.33, 0.0, lacet=130), d)
    W.chandelle(m, pose(0.52, -0.36, 0.0), d)
    return m


# ---- ce qu'on dépose au pied de la stèle ------------------------------------------------------------------------------------------------------
def offrandes(d=0):
    """Sur le rebord, des pièces, trois coquilles, deux bouts de chandelle, et une lettre pliée sous un galet. Personne n'y touche."""
    m, r = Maille(), alea("offrandes")
    z = SOCLE_STELE[1][1] + 0.002
    y0 = STELE_Y - 0.27
    for x, y, cap, k in ((-1.42, 0.02, 20, 0), (-1.30, -0.05, 0, 1), (1.36, 0.00, 70, 0)):
        W.chandelle(m, pose(x, y0 + y, z, lacet=cap), d, neuve=bool(k))
    if d < 3:
        sous = []                                           # les pièces : à plat, sans se traverser ; une sur quatre est posée sur la précédente
        for k in range(11 if d < 2 else 5):
            if k % 4 == 3:
                x, y, pile = sous[-1][0] + r.uniform(-0.004, 0.004), sous[-1][1] + r.uniform(-0.004, 0.004), 1
            else:
                pile = 0
                while True:
                    x, y = r.uniform(0.98, 1.24), y0 + r.uniform(-0.08, 0.07)
                    if all(np.hypot(x - a, y - b) > 0.0290 for a, b, _ in sous):
                        break
            sous.append((x, y, pile))
            g = pose(x, y, z + 0.0014 + 0.0026 * pile, lacet=r.uniform(0, 360))
            un = Maille()
            tournage(un, [(0.0, -0.0014), (0.0118, -0.0014), (0.0124, 0.0), (0.0118, 0.0014), (0.0102, 0.0010), (0.0, 0.0010)], "Cuivre", cotes=(26, 12, 7)[d], c=(r.uniform(0.35, 0.9), r.uniform(0.05, 0.5), 0.75, 0))
            m.joint(un, g)
        W.galette(m, 0.150, 0.095, 0.0042, pose(-1.05, y0 - 0.01, z, lacet=-14), "Os", d, ton=0.95, bosses=0.0006, graine=5)      # la lettre, pliée en trois
        pierre_libre(m, (0.056, 0.043, 0.027), pose(-1.045, y0 - 0.005, z + 0.0165, lacet=30), "Calcaire", r, max(d, 1) if d else 0, arrondi=0.0125, houle=0.002, ton=0.35, pas=(0.006, 0.02, 0.05, 9.0))
        for x, y, e, cap in ((-1.62, -0.02, 1.0, 10), (1.60, 0.03, 0.8, 200), (1.52, -0.07, 0.62, 120)):
            bernique(m, (x, y0 + y, z), (0.05, -0.08, 1.0), 0.034 * e, r, d)
    return m


# ---- la mousse ----------------------------------------------------------------------------------------------------------------------------
def coussinet(m, o, u, a, b, h, r, d=0, n=(0, 0, 1.0)):
    """Un coussin de vraie mousse : un dôme grenu, et ses brins. `u` : le long du joint ; `a`, `b`, `h` : demi-long, demi-large, haut, en mètres."""
    n = np.asarray(n, float) / np.linalg.norm(n)
    u = np.asarray(u, float) - n * (np.asarray(u, float) @ n)
    u /= np.linalg.norm(u)
    v = np.cross(n, u)
    ka, kr = ((22, 7), (11, 4), (7, 3), (5, 2))[d]
    f = r.uniform(0, 6.28, 3)
    t, s = np.meshgrid(np.linspace(0, 2 * np.pi, ka + 1), np.linspace(0, 1, kr), indexing="ij")
    forme = lambda t, s: (s * (1 + 0.22 * np.sin(3 * t + f[0]) + 0.10 * np.sin(5 * t + f[1])), h * np.clip(1 - s ** 2, 0, 1) ** 0.62)

    def place(t, s):
        k, z = forme(t, s)
        x, y = a * k * np.cos(t), b * k * np.sin(t)
        g = np.stack([x, y, 0 * x], -1).reshape(-1, 3) + f
        z = z * (1 + 0.40 * volume(g, 0.022, 2, 5).reshape(np.shape(z))) - 0.0035 * np.clip(s, 0, 1) ** 4
        return np.asarray(o) + np.multiply.outer(x, u) + np.multiply.outer(y, v) + np.multiply.outer(z, n), z
    P, z = place(t, s)
    i = np.arange((ka + 1) * kr).reshape(ka + 1, kr)
    f_ = np.concatenate([np.stack([i[:-1, :-1], i[1:, :-1], i[1:, 1:]], -1).reshape(-1, 3), np.stack([i[:-1, :-1], i[1:, 1:], i[:-1, 1:]], -1).reshape(-1, 3)])
    haut = np.clip(z.ravel() / h, 0, 1)
    P = P.reshape(-1, 3)
    c = np.column_stack([0.30 + 0.35 * haut + 0.15 * np.sin(7 * t.ravel()), 0.65 * (1 - haut), 0.25 * haut, 0 * haut])
    m.ajoute(P, accorde(P, f_, np.tile(n, (len(P), 1))), P @ np.stack([u, v], 1) / TUILE_M["Mousse"], "Mousse", n=None, c=np.clip(c, 0, 1))
    if d:
        return m
    k = int(np.clip(40 + 26000 * a * b, 40, 240))
    t, s = r.uniform(0, 2 * np.pi, k), np.sqrt(r.uniform(0, 0.97, k))
    B, _ = place(t, s)
    dir_ = _unite(n + 0.65 * (np.multiply.outer(np.cos(t) * s, u) + np.multiply.outer(np.sin(t) * s, v)) + r.normal(0, 0.28, (k, 3)))
    w = _unite(np.cross(dir_, r.normal(0, 1, (k, 3))))
    w2 = np.cross(dir_, w)
    l, e = r.uniform(0.005, 0.013, k)[:, None], 0.0015
    Q = np.stack([B + e * w - 0.002 * dir_, B + e * (-0.5 * w + 0.87 * w2) - 0.002 * dir_, B + e * (-0.5 * w - 0.87 * w2) - 0.002 * dir_, B + l * dir_], 1).reshape(-1, 3)
    j = 4 * np.arange(k)[:, None]
    T = np.concatenate([j + (0, 1, 3), j + (1, 2, 3), j + (2, 0, 3)])
    ton = np.repeat(r.uniform(0.45, 1.0, k), 4)
    bout = np.tile((0.0, 0.0, 0.0, 1.0), k)
    m.ajoute(Q, accorde(Q, T, np.repeat(dir_, 4, 0) * 0.15 + _unite(Q - np.repeat(B, 4, 0))), Q @ np.stack([u, v], 1) / TUILE_M["Mousse"], "Mousse", n=_unite(np.repeat(dir_, 4, 0) + 0.6 * _unite(Q - np.repeat(B, 4, 0))), c=np.column_stack([ton, 0.45 * (1 - bout), 0.3 * bout, 0 * ton]))
    return m


def mousses(d=0):
    """Elle vient dans l'angle des marches et au pied des blocs, du côté que le soleil ne voit pas ; jamais là où l'on passe."""
    m, r = Maille(), alea("seuil_mousses")
    for k in range(64 if d < 2 else 26 if d < 3 else 0):
        r0, _, z = GRADINS[int(r.integers(0, 3))] if r.random() < 0.72 else (R_SOCLE, 0, 0.0)
        a = np.radians(r.normal(95, 62))
        if abs(np.angle(np.exp(1j * (a + np.pi / 2)))) < 0.62:
            continue
        o = np.array([np.cos(a), np.sin(a), 0]) * (r0 + 0.006) + (0, 0, z - 0.004)
        if abs(o[0]) < SOCLE_STELE[0][2] / 2 + 0.05 and STELE_Y - 0.66 < o[1] < STELE_Y + 0.80:
            continue
        e = r.uniform(0.5, 1.0)
        coussinet(m, o, (-np.sin(a), np.cos(a), 0), 0.085 * e * r.uniform(0.8, 1.8), 0.030 * e, 0.026 * e, r, d)
    y0, y1, l = STELE_Y + SOCLE_STELE[0][3], STELE_Y + SOCLE_STELE[0][4], SOCLE_STELE[0][2] / 2
    for k in range(16 if d < 2 else 6 if d < 3 else 0):     # le pied de la stèle, par derrière
        x = r.uniform(-l, l)
        ray = np.hypot(x, y1)
        z = next((g[2] for g in GRADINS if g[0] <= ray < g[1]), 0.0 if ray > R_SOCLE else HAUT)
        coussinet(m, (x, y1 + 0.006, z - 0.003), (1, 0, 0), r.uniform(0.05, 0.13), 0.032, 0.030, r, d)
    return m


# ---- ce que chaque donjon dit de lui ------------------------------------------------------------------------------------------------------------
@dataclass(frozen=True)
class Seuil:
    donjon: str
    titre: str
    signe: str | None
    souffle: tuple                         # couleur de ce qui monte du puits
    braise: tuple                          # couleur de l'oeil du gardien
    relique: str                           # ce qui est écrit sous la relique
    heraut: tuple = ()                     # l'annonce, tant que dungeons.json ne la porte pas ; ensuite, c'est lui qui parle


SEUILS = {"dg_underways": Seuil("dg_underways", "LES MAILLONS D’ORÉA", "casque", (0.10, 0.80, 0.78), (1.0, 0.20, 0.05), "SIFFLET DE LA TREIZIÈME RONDE",
                              ("La chaîne gronde sous tes pieds. Elle compte ceux qui descendent.", "Elle n'a jamais compté ceux qui remontent.", "Si tu descends sans personne, tu feras la treizième ronde."))}
