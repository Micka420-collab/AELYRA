"""Arènes : un anneau de murs, de côtes géantes et de fuseaux de carapace autour d'un disque libre et plat.

Le moteur de combat joue sur un disque plat et vide de rayon R. Ces modules tiennent donc entièrement dehors :
    rayon libre (la pièce ronde du générateur)  <=  sabots et côtes  <=  murs  <=  limite des deux mètres.
"""
from __future__ import annotations

from functools import lru_cache

import numpy as np

from .bruits import lisse, volume
from .ferrures import balane, bernique, touche
from .formes import SOL, Maille, alea, appareil, au_dessus, balayage, bloc, boite, centre, coupe_convexe, courbe, ecaille, grille, opus, os_long, pavage, plan, pose, tournage
from .kit import CASE, COULOIR, GABARIT, RIVE, arche, berniques, carapace, collier, corde, gravats, lampe_seve, pierres, rivet, sabot
from . import kit_usure as U
from .kit_portes import chaine, maillon, pas_de_chaine, scelle_medaille
from .regles import CORPS

TRAVEE = 3.55                              # largeur nominale d'une travée d'anneau
MARGE = 0.42                               # du rayon libre au nu du mur : la place des côtes
CRUE = 3.35                                # la dernière crue, au-dessus du sol du gardien : une seule hauteur d'eau, la même sur les murs, les os et les étoffes
CASSURE = 5.25                             # où le Titan s'est cassé une côte, entre les deux cercles de cuivre


@lru_cache
def rayon_libre(cases):
    """Plus grand disque contenu dans une pièce ronde de `cases` cases, d'après la règle du générateur."""
    r = []
    for i in range(cases):
        for j in range(cases):
            for a in (i, i + 1):
                for b in (j, j + 1):
                    x, y = (a - cases / 2) * CASE, (b - cases / 2) * CASE
                    if (i + 0.5 - cases / 2) ** 2 + (j + 0.5 - cases / 2) ** 2 > (cases / 2) ** 2 + 0.3:
                        r.append(np.hypot(x, y))
    bord = cases * CASE / 2
    return min([bord, *r])


def rayon_mur(cases):
    return rayon_libre(cases) + MARGE


def gabarit(cases, boss=False):
    """Naissance du dôme, hauteur et rayon de l'oculus."""
    k = cases / 9
    return (8.2 * k, 17.5 * k, 3.4) if boss else (6.2 * k, 13.0 * k, 3.0)


def profil(cases, boss, s):
    """Le dôme, de la naissance (s = 0) à l'oculus (s = 1) : rayon et hauteur."""
    zn, zh, ro = gabarit(cases, boss)
    rm = rayon_mur(cases)
    a = np.asarray(s, float) * np.pi / 2
    e = 1.75
    f = lambda v: np.abs(v) ** (2 / e)
    return ro + (rm - ro) * f(np.cos(a)), zn + (zh - zn) * f(np.sin(a))


# ---- sol ------------------------------------------------------------------------------------------------------------------
ANNEAUX = (2.1, 4.0, 6.0, 8.2, 10.6, 13.1, 15.4)
SECTEUR = 30


def anneaux(cases, portees=()):
    """Bords des anneaux de dalles. Chez un gardien, les portées de ses attaques passent d'abord : la pierre elle-même les dit."""
    if not portees:
        return tuple(x * cases / 9 for x in ANNEAUX) + (rayon_mur(cases) + 0.12,)
    fixes = sorted({round(x, 3) for x in (ANNEAUX[0] * cases / 9, rayon_mur(cases) + 0.12, *portees, *(x + CORPS for x in portees))})
    r = [fixes[0]]
    for a, b in zip(fixes, fixes[1:]):
        n = max(1, round((b - a) / 2.2))
        r += [a + (b - a) * k / n for k in range(1, n + 1)]
    return tuple(r)


def sol_arene(cases, v=0, d=0, portees=(), matiere="Dalle"):
    """Secteur de 30 degrés. Les dalles suivent des anneaux, comme les stries d'une écaille ; aucune ne dépasse de 6 mm."""
    m, r = Maille(), alea("sol_arene", cases, v)
    bords = anneaux(cases, portees)
    al = np.radians(SECTEUR)
    fleche = (0.003, 0.010, 0.035, 0.20)[d]                 # écart toléré entre l'arc et ses segments : au-delà, un croissant noir s'ouvre entre deux anneaux
    # (a, r, h) : a est une longueur d'arc ramenée au rayon moyen de l'anneau, pour des dalles sans étirement
    for a, b in zip(bords, bords[1:]):
        rm = (a + b) / 2
        carte = lambda q, rm=rm: np.column_stack([q[:, 1] * np.cos(q[:, 0] / rm), q[:, 1] * np.sin(q[:, 0] / rm), q[:, 2]])
        n = max(1, round(rm * al / (1.25 + 0.30 * (a > 9))))
        coupes = np.linspace(0, al * rm, n + 1) + np.concatenate([[0], r.uniform(-0.22, 0.22, n - 1) * al * rm / n, [0]]) if n > 1 else np.array([0, al * rm])
        for x0, x1 in zip(coupes, coupes[1:]):
            cercle = b - a < 0.5                            # l'épaisseur d'un corps : une seule assise, plus sombre
            zones = [(a, b)] if cercle or r.uniform() < 0.40 else [(a, a + (b - a) * (t := r.uniform(0.35, 0.65))), (a + (b - a) * t, b)]
            for y0, y1 in zones:
                k = max(1, int(np.ceil((x1 - x0) * y1 / rm / np.sqrt(8 * y1 * fleche))))
                bas = [(x0 + (x1 - x0) * i / k, y0) for i in range(k)]
                haut = [(x1 - (x1 - x0) * i / k, y1) for i in range(k)]
                p = np.array(bas + [(x1, y0)] + haut + [(x0, y1)])
                p = p[np.linalg.norm(p - np.roll(p, 1, 0), axis=1) > 1e-6]
                bloc(m, p, carte, -0.004 if cercle else r.uniform(-0.010, 0.002), matiere, r, joint=0.009, biseau=0.012, fond=-0.035, d=d, penche=0.0 if cercle else 0.0012, creux=0.05, **(dict(ton=0.10) if cercle else {}))
        if d < 3:
            an = np.linspace(0, al * rm, 5)
            grille(m, carte, an, [a, b], matiere, h=-0.035, c=(0.12, 1.0, 0, 0))
    return m


def medaillon(cases, d=0, matiere="Dalle"):
    """Centre de l'arène : l'anneau rompu, incrusté de cuivre à fleur de sol."""
    m, r = Maille(), alea("medaillon", cases)
    ray = ANNEAUX[0] * cases / 9
    n = (40, 24, 14, 10)[d]
    a = np.linspace(0, 2 * np.pi, n + 1)
    for r0, r1, k in ((0.0, ray * 0.40, 1), (ray * 0.40, ray * 0.66, 7), (ray * 0.78, ray, 11)):
        for i in range(k):
            t = np.linspace(2 * np.pi * i / k, 2 * np.pi * (i + 1) / k, max(3, int(n / k) + 1)) + 0.3
            p = np.vstack([np.column_stack([r1 * np.cos(t), r1 * np.sin(t)]), np.column_stack([r0 * np.cos(t), r0 * np.sin(t)])[::-1]]) if r0 > 0 else np.column_stack([r1 * np.cos(t), r1 * np.sin(t)])[:-1]
            if d == 0:                                      # de près, ce sont de vraies pierres, taillées comme le reste du sol
                t = np.linspace(2 * np.pi * i / k, 2 * np.pi * (i + 1) / k, 28 if r0 == 0 else 9) + 0.3
                p = np.column_stack([r1 * np.cos(t), r1 * np.sin(t)])
                p = np.vstack([p, np.column_stack([r0 * np.cos(t), r0 * np.sin(t)])[::-1]]) if r0 > 0 else p[:-1]
                bloc(m, p, SOL, r.uniform(-0.006, 0.002), matiere, r, joint=0.007, biseau=0.012, fond=-0.035, d=0, penche=0.0008, ton=r.uniform(0.3, 0.7))
            else:
                _dalle_plate(m, p, r, matiere, r.uniform(-0.006, 0.002), d)
    r0, r1 = ray * 0.675, ray * 0.765
    if d == 0:
        from .kit_equipe import bande
        bande(m, r0, r1, np.radians(118), np.radians(118 + 305), 0, c=(0.6, 0.1, 0.55, 0))
    t = np.radians(np.linspace(118, 118 + 305, n))          # l'anneau de cuivre, ouvert
    q = np.vstack([np.column_stack([r0 * np.cos(t), r0 * np.sin(t)]), np.column_stack([r1 * np.cos(t), r1 * np.sin(t)])])
    i = np.arange(n - 1)
    f = np.concatenate([np.stack([i, i + n, i + n + 1], 1), np.stack([i, i + n + 1, i + 1], 1)])
    from .formes import oriente
    z = np.column_stack([q, np.full(len(q), 0.001)])
    if d:
        m.ajoute(SOL(z), oriente(SOL, z, f), q, "Cuivre", c=np.tile((0.6, 0.1, 0.4, 0), (len(q), 1)))
    if d < 3:
        x = (ray + 0.06) * np.column_stack([np.cos(a), np.sin(a)])[:-1]
        z = np.column_stack([x, np.full(n, -0.03)])
        m.ajoute(z, [(0, i, i + 1) for i in range(1, n - 1)], x / 2, matiere, c=np.tile((0.12, 1.0, 0, 0), (n, 1)))
    return m


def _dalle_plate(m, p, r, matiere, h, d):
    """Dalle à bords courbes, éventuellement en couronne : bandes entre les deux arcs."""
    n = len(p) // 2
    couronne = np.linalg.norm(p[0]) - np.linalg.norm(p[-1]) > 0.05
    q = np.column_stack([p, np.full(len(p), h)])
    t = [x for i in range(n - 1) for x in ((i, i + 1, 2 * n - 2 - i), (i, 2 * n - 2 - i, 2 * n - 1 - i))] if couronne else [(0, i, i + 1) for i in range(1, len(p) - 1)]
    from .formes import oriente
    c = np.tile((r.uniform(0.3, 0.7), 0.10, 0.2, 0), (len(p), 1))
    m.ajoute(q, oriente(SOL, q, t), p / 2 + r.uniform(0, 1, 2), matiere, c=c)


# ---- anneau --------------------------------------------------------------------------------------------------------------------
def hors_convexe(pierres_, trou):
    """Retaille des pierres convexes autour d'une ouverture convexe (sens direct) : chaque morceau reste convexe, les miettes tombent."""
    trou = [np.array(x, float) for x in trou]
    aretes = []
    for a, b in zip(trou, trou[1:] + trou[:1]):
        n = np.array([b[1] - a[1], a[0] - b[0]])
        if np.hypot(*n) > 1e-6:
            aretes.append((n / np.hypot(*n), float(n @ a / np.hypot(*n))))
    aretes.sort(key=lambda e: -abs(e[0][0]))                # les côtés d'abord : les pierres des jambages gardent leur hauteur
    faites = []
    for p in pierres_:
        reste = p
        for n, c in aretes:
            q = coupe_convexe(reste, -n[0], -n[1], -c) if len(reste) >= 3 else []
            if len(q) >= 3 and abs(np.cross(np.c_[q[1:-1] - q[0], 0 * q[1:-1, :1]], np.c_[q[2:] - q[0], 0 * q[2:, :1]])[:, 2].sum()) / 2 > 0.012:
                faites.append(np.asarray(q))
            reste = coupe_convexe(reste, n[0], n[1], c) if len(reste) >= 3 else []
    return faites


def mur_arene(cases, boss=False, v=0, d=0, tirage=0):
    """Travée de l'anneau, large de 3,55 m, étirée de 0,8 à 1,2 à la pose. v : 0 plein, 1 niche à lampe, 2 effondré, 3 crochets de cordages.
    `tirage` : d'autres pierres pour la même travée ; deux murs voisins ne montrent jamais la même fissure."""
    m, r = Maille(), alea("mur_arene", cases, boss, v, *((tirage,) if tirage else ()))
    zn = gabarit(cases, boss)[0]
    base = (3.4 if boss else 2.9) + (0.5, 0.9, -1.4, 0.3)[v]
    l = TRAVEE
    lignes = r.uniform(-0.5, 0.8, 5)
    arase = lambda x: base + np.interp(x, np.linspace(-l / 2, l / 2, 5), lignes)
    # chez le gardien, des blocs de la taille d'un homme : de loin, un mur et non des briques
    liste = appareil(l, base + 1.6, r.integers(1 << 30), assises=(0.66, 1.12) if boss else (0.42, 0.72), longueurs=(1.05, 2.5) if boss else (0.6, 1.75), z0=-0.6)
    if v == 1:                                              # le mur s'ouvre autour de la niche : chaque pierre est retaillée à sa courbe
        x = np.radians((0, 30, 60, 90, 120, 150, 180))
        ouverture = [(-0.66, 0.87), (0.66, 0.87), *zip(0.66 * np.cos(x), 2.16 + 0.84 * np.sin(x))]
        liste = hors_convexe(liste, ouverture)
    pierres(m, liste, r, d, garde=lambda p: p[:, 1].max() < arase(p[:, 0].mean()), saillie=lambda p: 0.12 if p[:, 1].max() < 0.75 else 0.04 * (r.uniform() < 0.35), dessus=0.34, biseau=0.040)
    if v == 1:
        o = U.niche(m, r, d, tirage=tirage)
        m.joint(lampe_seve(d, 1.5, v=tirage), pose(*o))
    U.pied_de_mur(m, r, d, -l / 2, l / 2, -0.145)
    bas = max(-0.3, base - 1.3)
    haut = zn + 0.35
    fond = lambda q: np.column_stack([q[:, 0], 0.26 - 0.16 * np.cos(q[:, 0] * np.pi / l) * lisse(q[:, 1], bas, bas + 2.5) - q[:, 2], q[:, 1]])
    n = max(5, int(l * (haut - bas) / 1.7))
    plaques = [p + (0, bas) for p in pavage(l, haut - bas, n, r.integers(1 << 30))]
    carapace(m, hors_convexe(plaques, ouverture) if v == 1 else plaques, fond, r, d, h=0.06, lueur=0.85, bombe=0.06)
    if v == 2:
        m.joint(gravats(7, d, 0.55, 12), pose(0.2, 0.06, 0, e=(1.6, 0.55, 1)))
        if d < 2:
            for _ in range(5):
                x = r.uniform(-1.5, 1.5)
                q = [(x, 0.10, r.uniform(3.0, 5.0)), (x + r.normal(0, 0.15), -0.10, 2.0), (x + r.normal(0, 0.25), -0.02, 0.9), (x + r.normal(0, 0.35), -0.14, 0.02)]
                balayage(m, courbe(q, 9), np.linspace(0.045, 0.012, 9), "Os", cotes=6, c=(0.3, 0.35, 0, 0))
    if v == 3 and d < 2:
        for x in (-1.0, 0.05, 1.05):
            z = 2.35 + r.uniform(-0.1, 0.1)
            balayage(m, courbe([(x, 0, z), (x, -0.16, z - 0.02), (x, -0.20, z + 0.09)], 6), 0.018, "Cuivre", cotes=5)
            a = np.linspace(0, 2 * np.pi, 15 if d == 0 else 9)
            for k in range(2):
                e = 0.27 + 0.05 * k
                corde(m, np.column_stack([x + e * 0.62 * np.sin(a), -0.12 - 0.03 * np.cos(a * 2) - 0.03 * k, z - e + e * np.cos(a)]), 0.020, d)
    if d < 2:
        berniques(m, r, 2 + tirage % 2, lambda k: (r.uniform(-1.4, 1.4), -0.07, r.uniform(0.1, 0.9)), d)
    return m


def _gabarit_cote(boss):
    """Une côte d'arène : rayon vers la salle, rayon le long du mur. Chez le gardien, ce sont de vraies côtes, deux fois plus larges qu'épaisses."""
    return (0.36, 0.60) if boss else (0.34, 0.272)


def cote_arene(cases, boss=False, d=0, v=0):
    """Côte géante : du sol à l'oculus d'un seul jet. Origine au pied, sur le nu du mur ; le centre de l'arène est vers -Y.
    Chez le gardien, ce sont de vraies côtes : une face presque plate, un bord tranchant, la gouttière de l'artère. `v` : 0 et 1, le bord d'un côté ou
    de l'autre ; 2, la côte que le Titan s'est cassée : l'os a ressoudé de travers, et quelqu'un l'a agrafé de cuivre pendant qu'il guérissait."""
    m, r = Maille(), alea("cote_arene", cases, boss, v)
    zn = gabarit(cases, boss)[0]
    rm = rayon_mur(cases)
    s = np.linspace(0.06, 1.0, 9)
    ra, z = profil(cases, boss, s)
    haut = np.column_stack([0 * s, ra - rm - 0.12, z - 0.10])
    g, large = _gabarit_cote(boss)
    if boss:
        bord = (1, -1, 1)[v]
        casse = v == 2
        x = np.array([0.0, 0.02, 0.045, 0.01, -0.02]) * bord
        pied = [(x[0], 0.12, -0.7), (x[1], 0.10, 0.4), (x[2], 0.05, zn * 0.30), (x[3], 0.02, zn * 0.56), (x[4], -0.05, zn)]
        if casse:
            pied = [(0, 0.12, -0.7), (-0.01, 0.10, 0.4), (-0.035, 0.05, zn * 0.35), (-0.050, 0.035, CASSURE - 0.42), (0.045, -0.005, CASSURE + 0.42), (0.02, -0.05, zn)]
        pts = np.vstack([pied, haut])
        lg = np.linalg.norm(np.diff(pts, axis=0), axis=1).sum()
        u = lambda h: (h + 0.7) / lg                        # l'abscisse d'une hauteur, tant que la côte est debout
        cal = (lambda s: 0.17 * np.exp(-((s - u(CASSURE)) / u(-0.7 + 0.34)) ** 2)) if casse else (lambda s: 0 * s)
        os_long(m, pts, g, g * 0.60, r, d, cotes=22, haut=(0, -1, 0), pas=0.55, plat=large / g, tete=0.50, taches=(u(zn * 0.44 - 0.19), u(zn * 0.80 - 0.12)), finesse=0.034, galbe=1.15, gerces=26, bord=bord,
                allure=lambda s: 1 - 0.12 * np.exp(-((s - u(2.3)) / 0.050) ** 2) + 0.05 * np.exp(-((s - u(6.2)) / 0.075) ** 2) + cal(s), vers=(u(0.5), u(CRUE - 0.10), 11), soudure=u(CASSURE) if casse else None)
        if d < 2:
            _rescapes(m, r, d, large)
        if casse:
            _agrafes(m, r, d)
    else:
        pied = [(0, 0.12, -0.7), (0, 0.10, 0.4), (0, 0.06, zn * 0.35), (0, 0.02, zn * 0.72), (0, -0.05, zn)]
        os_long(m, np.vstack([pied, haut]), g, g * 0.52, r, d, cotes=14, haut=(0, -1, 0), pas=0.55, plat=large / g, tete=0.55)
    sabot(m, (0, 0.10, 0), g * 1.28, d, large=large * 1.16 if boss else None)
    collier(m, (0, 0.045, zn * 0.44), g * 1.02, d, h=0.19)
    collier(m, (0, 0.0, zn * 0.80), g * 0.98, d, h=0.12)
    if d < 2:                                               # la potence et sa lampe, au-dessus des têtes
        z0 = zn * 0.44
        balayage(m, courbe([(0, -g + 0.05, z0), (0, -g - 0.24, z0 + 0.40), (0, -g - 0.49, z0 + 0.42), (0, -g - 0.55, z0 + 0.24)], 9 if d == 0 else 5), np.linspace(0.045, 0.022, 9 if d == 0 else 5), "Cuivre", cotes=6)
    m.joint(lampe_seve(d, 1.55), pose(0, -g - 0.55, zn * 0.44 + 0.24))
    return m


def _rescapes(m, r, d, large):
    """Ce que la crue a laissé sur l'os : des berniques et des balanes mortes, sous la ligne de sel, surtout du côté abrité du courant."""
    for i in range(16 if d == 0 else 8):
        a, h = float(r.normal(0.9 if i % 3 else -1.1, 0.45)), float(CRUE - 0.25 - abs(r.normal(0, 1.1)))
        if h < 0.50:
            continue
        t = touche(m, (1.5 * np.sin(a), -1.5 * np.cos(a), h), (-np.sin(a), np.cos(a), 0), ("Os",), 2.2)
        if t is not None:
            bernique(m, t[0], t[1], float(r.uniform(0.016, 0.036)), r, d)
    for _ in range(7 if d == 0 else 0):                     # les balanes vivent par familles serrées
        a0, h0 = float(r.uniform(-1.5, 1.5)), float(CRUE - 0.15 - abs(r.normal(0, 0.9)))
        for _ in range(int(r.integers(6, 17))):
            a, h = a0 + float(r.normal(0, 0.11)), h0 + float(r.normal(0, 0.085))
            if not 0.45 < h < CRUE - 0.04:
                continue
            t = touche(m, (1.5 * np.sin(a), -1.5 * np.cos(a), h), (-np.sin(a), np.cos(a), 0), ("Os",), 2.2)
            if t is not None:
                balane(m, t[0], t[1], float(r.uniform(0.007, 0.015)), r, d)


def _agrafes(m, r, d):
    """Quatre agrafes de cuivre, longues comme le bras, plantées de part et d'autre de la cassure. Aucune n'est droite : on les a battues sur place."""
    for k, a in enumerate((-0.86, -0.30, 0.22, 1.50)):
        pen, l, x = float(r.uniform(-0.10, 0.10)), float(r.uniform(0.34, 0.46)), np.linspace(-1, 1, 9)
        bouts = [touche(m, (1.7 * np.sin(b), -1.7 * np.cos(b), CASSURE + 0.05 * (k - 1.5) + l * s), (-np.sin(b), np.cos(b), 0), ("Os",), 2.6) for s, b in zip(x, a + pen * x)]
        if any(b is None for b in bouts):
            continue
        q, dehors = np.array([b[0] for b in bouts]), np.mean([b[1] for b in bouts], 0) * (1, 1, 0)      # la vraie normale de l'os, pas celle d'un rond
        dehors /= np.linalg.norm(dehors)
        h = q @ dehors                                      # le cuivre tendu passe par-dessus le cal : il ne touche l'os qu'à ses bosses
        pont = [max(h[j] if i == j else h[j] + (h[n] - h[j]) * (x[i] - x[j]) / (x[n] - x[j]) for j in range(i + 1) for n in range(i, 9) if i == j or n > i) for i in range(9)]
        q = q + np.outer(np.array(pont) - h + 0.013, dehors)
        q = np.vstack([q[0] - dehors * 0.085, q[[0, 2, 4, 6, 8]] if d else q, q[-1] - dehors * 0.085]) if d < 3 else q[[0, 8]]      # les deux pointes entrent dans l'os
        balayage(m, q, np.column_stack([np.full(len(q), 0.020), np.full(len(q), 0.046)]), "Cuivre", cotes=(8, 6, 4, 4)[d], haut=tuple(dehors), c=(0.62, 0.15, 0.80, 0))


def lampe_cote(cases, boss):
    """Où brille la lampe d'une côte d'arène, dans le repère du module."""
    g = _gabarit_cote(boss)[0]
    return np.array([0, -g - 0.55, gabarit(cases, boss)[0] * 0.44 + 0.24 - 0.50])


def fuseau(cases, boss=False, v=0, d=0, miroir=False):
    """Quartier de dôme entre deux côtes. Même origine que le mur de la travée. `miroir` est cuit dans le maillage : une instance à l'échelle négative se trie mal."""
    m, r = Maille(), alea("fuseau", cases, boss, v)
    rm = rayon_mur(cases)
    al = np.arcsin(TRAVEE / 2 / rm) * 1.015
    s = np.linspace(0, 1, 60)
    ra, z = profil(cases, boss, s)
    long = np.concatenate([[0], np.cumsum(np.hypot(np.diff(ra), np.diff(z)))])
    l = long[-1]

    def surface(a, t):
        rr, zz = np.interp(t, long, ra), np.interp(t, long, z)
        return np.column_stack([rr * np.sin(a), rr * np.cos(a) - rm, zz])

    def carte(q):
        a, t = q[:, 0] / rm, np.clip(q[:, 1], 0, l)
        p, e = surface(a, t), 1e-3
        n = np.cross(surface(a + e, t) - surface(a - e, t), surface(a, np.minimum(t + e, l)) - surface(a, np.maximum(t - e, 0)))
        n /= np.linalg.norm(n, axis=1, keepdims=True).clip(1e-9)
        n *= np.sign((n * (np.array([0, -rm, z[0]]) - p)).sum(1, keepdims=True))
        return p + n * (q[:, 2:3] - 0.12)
    polys = [p for p in pavage(2 * al * rm, l, max(10, int(l * 1.25)), r.integers(1 << 30), relax=3)]
    carapace(m, polys, carte, r, d, h=0.07, lueur=0.95, bombe=0.08, joint=lambda c: 0.012 + 0.040 * float(lisse(volume(np.array([[*c, 3.0 * v]]), 2.2, 2, 11), -0.25, 0.45)[0]))      # la sève ne coule pas partout pareil
    if miroir:
        for i, (p, n, uv, c, t, mat) in enumerate(m.lots):
            m.lots[i] = (p * (-1, 1, 1), n * (-1, 1, 1), uv, c, t[:, ::-1], mat)
    return m


def oculus(cases, boss=False, d=0):
    """Couronne au sommet du dôme : les côtes s'y encastrent. Chez le gardien, la chaîne passe au travers."""
    m, r = Maille(), alea("oculus", cases, boss)
    _, zh, ro = gabarit(cases, boss)
    n = (48, 28, 16, 10)[d]
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    balayage(m, np.column_stack([ro * np.cos(a), ro * np.sin(a), 0 * a + zh - 0.12]), np.tile((0.34, 0.46), (n, 1)), "Os", cotes=(12, 8, 6, 5)[d], ferme=True, haut=(0, 0, 1), c=(0.55, 0.15, 0.3, 0))
    for k, (rr, zz, e) in enumerate(((ro - 0.30, zh - 0.30, 0.10), (ro + 0.22, zh - 0.52, 0.08))):
        balayage(m, np.column_stack([rr * np.cos(a), rr * np.sin(a), 0 * a + zz]), e, "Cuivre", cotes=(8, 6, 4, 4)[d], ferme=True, haut=(0, 0, 1), c=(0.5, 0.15, 0.6, 0))
    # le fût monte vers la ville
    t = np.linspace(0, 2 * np.pi, n + 1)
    h = 9.0
    p = np.concatenate([np.column_stack([(ro - 0.05) * np.cos(t), (ro - 0.05) * np.sin(t), 0 * t + zh - 0.1]), np.column_stack([(ro + 0.35) * np.cos(t), (ro + 0.35) * np.sin(t), 0 * t + zh + h])])
    i = np.arange(n)
    f = np.concatenate([np.stack([i, i + n + 2, i + 1], 1), np.stack([i, i + n + 1, i + n + 2], 1)])
    m.ajoute(p, f, np.column_stack([np.tile(t * ro / 3 * 1.0, 2), p[:, 2] / 3]), "Strate", c=np.tile((0.4, 0.4, 0, 0), (len(p), 1)))
    if not boss and d < 3:                                  # grille de cuivre : on devine le jour du quai
        for x in np.linspace(-ro, ro, 7)[1:-1]:
            y = np.sqrt(ro ** 2 - x ** 2)
            balayage(m, [(x, -y, zh + 1.2), (x, y, zh + 1.2)], 0.055, "Cuivre", cotes=6 if d < 2 else 4)
            balayage(m, [(-y, x, zh + 1.28), (y, x, zh + 1.28)], 0.055, "Cuivre", cotes=6 if d < 2 else 4)
    return m


# ---- porte d'arène ------------------------------------------------------------------------------------------------------------------
def anneau_y(cases, decalage, x):
    """Ordonnée du nu du mur dans le repère de la porte : bord de case à y = 0, intérieur vers -Y."""
    return -cases * CASE / 2 + np.sqrt(np.maximum(rayon_mur(cases) ** 2 - (np.asarray(x, float) + decalage) ** 2, 0))


LARGE = 2.42                               # demi-largeur de l'embrasure sur l'anneau


def embrasure(cases, boss=False, decalage=0, d=0):
    """Passage entre l'anneau et une porte au bord de la case, décalée de `decalage` cases vers +X par rapport à l'axe de l'arène."""
    m, r = Maille(), alea("embrasure", cases, boss, decalage + 9)
    o, rm, dem = decalage * CASE, rayon_mur(cases), cases * CASE / 2
    y_r = lambda x: anneau_y(cases, o, x)
    zn = gabarit(cases, boss)[0]
    zs, a = GABARIT[COULOIR]

    def carte(q):                                           # le nu du mur de l'anneau, vu depuis le centre
        y = y_r(q[:, 0])
        n = np.column_stack([q[:, 0] + o, y + dem, 0 * y]) / rm
        return np.column_stack([q[:, 0], y, q[:, 1]]) - n * q[:, 2:3]
    # sol : du bord du dallage d'arène au bord de la case. De près, les dalles du couloir, retaillées sur le cercle
    bord = lambda x, e=0.12: -dem + np.sqrt((rm + e) ** 2 - (x + o) ** 2)

    def au_bord(p, e=0.12):                                 # ce qui dépasse dans le cercle est coupé, droit sur la largeur d'une dalle
        c = p.mean(0) + (o, dem)
        n = c / np.hypot(*c)
        return coupe_convexe(p, -n[0], -n[1], float(n @ (o, dem)) - rm - e)
    if d < 2:
        y0 = float(min(bord(-RIVE), bord(RIVE), bord(float(np.clip(-o, -RIVE, RIVE)))))
        for p in opus(-RIVE, y0 - 0.01, RIVE, 0.0, 83 + decalage + cases, 0.55, 1.15):
            p = au_bord(np.asarray(p, float))
            if len(p) >= 3 and np.ptp(p[:, 0]) > 0.05 and np.ptp(p[:, 1]) > 0.05:
                bloc(m, p, SOL, r.uniform(-0.007, 0.001), "Dalle", r, joint=0.008, biseau=0.012, fond=-0.035, d=d, penche=0.0010, creux=0.05)
    x = np.linspace(-RIVE, RIVE, 9 if d < 2 else 5)
    k = 4 if d < 2 else 2
    P = np.concatenate([np.column_stack([x, bord(x) * (1 - i / k), 0 * x - (0.030 if d < 2 else 0.003)]) for i in range(k + 1)])      # le lit, sous les dalles
    n = len(x)
    f = [t for j in range(k) for i in range(n - 1) for t in ((j * n + i, j * n + i + 1, (j + 1) * n + i + 1), (j * n + i, (j + 1) * n + i + 1, (j + 1) * n + i))]
    m.ajoute(P, f, P[:, :2] / 2, "Dalle", n=np.tile((0, 0, 1.0), (len(P), 1)), c=np.tile((0.45, 0.25, 0, 0) if d > 1 else (0.12, 1.0, 0, 0), (len(P), 1)))
    # plafond : le berceau du couloir, prolongé jusqu'à l'anneau ; ses voussoirs filent derrière ceux de l'arc
    if d < 2:
        xs = np.linspace(-RIVE, RIVE, 161)
        zz = zs + a * arche(xs)
        sl = np.concatenate([[0], np.cumsum(np.hypot(np.diff(xs), np.diff(zz)))])

        def sous(q):
            X, Z = np.interp(q[:, 0], sl, xs), np.interp(q[:, 0], sl, zz)
            tx, tz = np.interp(q[:, 0] + 0.02, sl, xs) - np.interp(q[:, 0] - 0.02, sl, xs), np.interp(q[:, 0] + 0.02, sl, zz) - np.interp(q[:, 0] - 0.02, sl, zz)
            g = np.hypot(tx, tz)
            return np.column_stack([X + tz / g * q[:, 2], q[:, 1], Z - tx / g * q[:, 2]])
        t13 = np.interp(np.linspace(-RIVE, RIVE, 14), xs, sl)
        for s0, s1 in zip(t13, t13[1:]):
            e0, e1 = (float(y_r(np.interp(s, sl, xs))) - 0.02 for s in (s0, s1))
            bouts = [max(e0, e1) + 0.10]                    # l'arc de tête entre déjà de douze centimètres
            while bouts[-1] < -0.45:
                bouts.append(min(0.0, bouts[-1] + r.uniform(0.45, 1.25)))
            bouts[-1] = 0.0
            if bouts[0] > -0.12:
                bouts = [0.0]
            quads = [np.array([(s0, e0), (s1, e1), (s1, bouts[0]), (s0, bouts[0])])] + [np.array([(s0, y0), (s1, y0), (s1, y1), (s0, y1)]) for y0, y1 in zip(bouts, bouts[1:])]
            for p in quads:
                bloc(m, p, sous, 0.012 + 0.022 * r.uniform() ** 1.5, "Calcaire", r, d=d, biseau=0.022, fond=-0.03, joint=0.007, penche=0.004, creux=0.10)
    xv = np.linspace(-RIVE, RIVE, 13 if d < 2 else 7)
    zv = zs + a * arche(xv) + (0.028 if d < 2 else 0.0)
    av = y_r(xv) - 0.02
    P = np.concatenate([np.column_stack([xv, av + (0.0 - av) * i / 3, zv]) for i in range(4)])
    n = len(xv)
    f = np.array([t for j in range(3) for i in range(n - 1) for t in ((j * n + i, (j + 1) * n + i + 1, j * n + i + 1), (j * n + i, (j + 1) * n + i, (j + 1) * n + i + 1))])
    lg = np.concatenate([[0], np.cumsum(np.hypot(np.diff(xv), np.diff(zv)))])
    m.ajoute(P, f, np.column_stack([np.tile(lg, 4), P[:, 1]]) / 2, "Calcaire", c=np.tile((0.42, 0.45, 0, 0) if d > 1 else (0.20, 1.0, 0, 0), (len(P), 1)))
    # joues : dans le plan des murs du couloir
    for g in (-1, 1):
        y0 = float(y_r(g * RIVE)) - 0.02
        l = -y0
        if l < 0.05:
            continue
        c = plan((g * RIVE, y0 / 2, 0), (0, -g, 0), (0, 0, 1), (-g, 0, 0))
        liste = appareil(l, zs + 0.03 + 0.6, 51 + g + decalage, assises=(0.42, 0.66), longueurs=(0.5, 1.5), z0=-0.6)
        pierres(m, liste, r, min(3, d + (d > 0)), carte=c, saillie=lambda p: 0.0)
    # face de l'anneau au-dessus et autour du passage
    z_arc = lambda u: np.where(np.abs(u) < RIVE, zs + a * arche(u), -1.0)
    base = 5.1 if boss else 4.75
    liste = appareil(2 * LARGE, base + 0.6, 61 + decalage, assises=(0.42, 0.66), longueurs=(0.6, 1.5), z0=-0.6)

    def garde(p):
        c = np.abs(p[:, 0]).min() if p[:, 0].min() * p[:, 0].max() > 0 else 0.0
        return c > RIVE - 0.06 or p[:, 1].min() > float(z_arc(np.array(c))) - 0.18
    decoupe = []
    for p in liste:
        if p[:, 1].min() < zs + 0.2:                        # sous la naissance : on garde les bouts hors du passage
            decoupe += [q for q in (coupe_convexe(p, 1, 0, -RIVE), coupe_convexe(p, -1, 0, -RIVE)) if len(q) >= 3 and np.ptp(q[:, 0]) > 0.08]
        else:
            decoupe.append(p)
    pierres(m, decoupe, r, d, garde=garde, carte=carte, biseau=0.036, saillie=lambda p: 0.10 if p[:, 1].max() < 0.75 else 0.0)
    if d < 3:                                               # roche derrière les pierres : aucun jour autour du passage
        u = np.concatenate([[-LARGE, -RIVE - 0.02], np.linspace(-RIVE, RIVE, 13), [RIVE + 0.02, LARGE]])
        bz = np.where(np.abs(u) > RIVE + 0.01, -0.6, zs + a * arche(u) + 0.05)
        k = len(u)                                          # au-dessus des pierres, elle recule : les écailles passent devant elle
        q = np.concatenate([np.column_stack([u, h, 0 * u - e]) for h, e in ((bz, 0.16), (np.maximum(bz + 0.02, base - 0.50), 0.34), (0 * u + base + 0.6, 0.34))])
        t = [y for j in (0, k) for i in range(k - 1) for y in ((j + i, j + i + 1, j + k + i + 1), (j + i, j + k + i + 1, j + k + i))]
        from .formes import oriente
        m.ajoute(carte(q), oriente(carte, q, t), q[:, :2] / 3, "Strate", c=np.tile((0.25, 0.8, 0, 0), (3 * k, 1)))
    nv = 13                                                  # claveaux
    t = np.linspace(-RIVE, RIVE, nv + 1)
    ex = lambda u, e: np.column_stack([u * (1 + e / RIVE), zs + (a + e) * arche(u) - 0.02])
    if d < 3:
        for i in range(nv):
            u = t[i:i + 2]
            p = np.vstack([ex(u, 0.0), ex(u, 0.42)[::-1]])
            bloc(m, p, carte, 0.13 + r.uniform(-0.02, 0.02), "Calcaire", r, d=d, biseau=0.03, fond=-0.12, joint=0.006, creux=0.05)
    bas = base - 0.55
    fd = lambda q: carte(np.column_stack([q[:, 0], q[:, 1], q[:, 2] - 0.24]))
    carapace(m, [p + (0, bas) for p in pavage(2 * LARGE, zn + 0.35 - bas, max(4, int(2 * LARGE * (zn + 0.35 - bas) / 1.7)), 71 + decalage)], fd, r, d, h=0.06, lueur=0.8, bombe=0.05)
    # deux défenses de part et d'autre, plus hautes que celles des portes ordinaires
    for g in (-1, 1):
        u = np.array([2.24, 2.27, 2.20, 1.95, 1.45, 0.75, -0.12]) * g
        z = np.array([-0.5, 0.8, 2.4, 3.55, 4.32, 4.80, 5.02])
        q = carte(np.column_stack([u, z, np.full(7, 0.16) + np.array([0, 0.05, 0.03, 0.02, 0.02, 0.03, 0.05 + 0.05 * g])]))
        os_long(m, q, 0.24, 0.085, r, d, cotes=11, haut=(0, -1, 0), tete=0.8)
        sabot(m, carte(np.array([[g * 2.24, 0, 0.16]]))[0], 0.33, d)
    c0 = carte(np.array([[0, 4.86, 0.36]]))[0]
    n0 = np.degrees(np.arctan2(o, float(y_r(0)) + dem))
    scelle_medaille(m, pose(*c0, lacet=-n0), 0.40, d)
    return m


def demi_angle(cases, decalage):
    """Angles, depuis l'axe de la porte et le centre de l'arène, occupés par l'embrasure sur l'anneau."""
    o, rm = decalage * CASE, rayon_mur(cases)
    return np.arcsin((o - LARGE) / rm), np.arcsin((o + LARGE) / rm)


# ---- la baie du gardien -----------------------------------------------------------------------------------------------------------------
def baie(cases, d=0, v=0, passage=None):
    """Travée ouverte sur le gouffre : deux os minces, un garde-corps de cuivre et de cordage. Étirée comme un mur.
    `passage` : abscisse où le parapet s'interrompt, pour laisser sortir la chaîne de garde."""
    m, r = Maille(), alea("baie", cases, v)
    zn = gabarit(cases, True)[0]
    l = TRAVEE
    def ouvre(liste, s=1):
        """Retire du parapet la largeur du passage."""
        if passage is None:
            return liste
        from .formes import coupe_convexe
        x = s * passage
        return [q for p in liste for q in (coupe_convexe(p, 1, 0, x - 0.71), coupe_convexe(p, -1, 0, -x - 0.71)) if len(q) >= 3 and np.ptp(q[:, 0]) > 0.05]
    liste = ouvre(appareil(l, 1.55, 91 + v, assises=(0.42, 0.60), longueurs=(0.6, 1.5), z0=-0.6))
    pierres(m, liste, r, d, saillie=lambda p: 0.12 if p[:, 1].max() < 0.75 else 0.0, dessus=0.55, biseau=0.04)
    if d < 3:                                               # l'appui, épais, vu de dessus et de dehors
        c = plan((0, 0.55, 0), (-1, 0, 0), (0, 0, 1), (0, 1, 0))
        pierres(m, ouvre(appareil(l, 1.55, 93 + v, assises=(0.42, 0.60), z0=-0.6), -1), r, max(d, 1), carte=c)
    for z in (1.18, 1.42):
        x = np.linspace(-l / 2, l / 2, 9 if d < 2 else 4)
        corde(m, np.column_stack([x, 0 * x + 0.22, z - 0.07 * np.cos(x / l * np.pi)]), 0.026, d)
    for g in (-0.5, 0.5) if v == 0 else ():                 # une travée sur deux reste grande ouverte
        q = [(g * l * 0.36, 0.26, 0.7), (g * l * 0.36, 0.24, 2.4), (g * l * 0.40, 0.22, zn * 0.72), (g * l * 0.62, 0.20, zn - 0.35), (g * l * 0.98, 0.2, zn + 0.2)]
        os_long(m, q, 0.13, 0.10, r, d, cotes=9, haut=(0, -1, 0))
        collier(m, (g * l * 0.36, 0.24, 1.42), 0.13, d, h=0.07)
    bas = zn - 0.85                                         # la carapace reprend en feston au-dessus du vide
    feston = lambda x: bas + 0.75 * arche(x / l * 4)
    fond = lambda q: np.column_stack([q[:, 0], 0.26 - q[:, 2], np.maximum(q[:, 1], feston(q[:, 0]))])
    carapace(m, list(au_dessus([p + (0, bas) for p in pavage(l, zn + 0.35 - bas, 6, 95 + v)], feston)), fond, r, d, h=0.05, lueur=0.8)
    return m


R_GOUFFRE = 26.0                           # de l'axe du vide à la paroi d'en face : assez loin pour que l'air la bleuisse
PLAFOND = 26.0                             # où la roche se referme au-dessus du gouffre


def _paroi(cases):
    """La paroi du Titan, de l'autre côté du vide : (abscisse déroulée, hauteur, avancée vers la salle) devient un lieu. L'arène est à l'origine, le vide vers +Y."""
    y0 = rayon_mur(cases) + 2.5

    def carte(q):
        a = q[:, 0] / R_GOUFFRE
        rr = R_GOUFFRE + 1.4 * np.sin(q[:, 1] * 0.21 + 2.2 * np.sin(a * 1.7)) + 1.2 * volume(np.column_stack([q[:, 0], q[:, 1], 0 * a]), 9.0, 2, 3) - q[:, 2]
        return np.column_stack([rr * np.sin(a), y0 + rr * np.cos(a) * 0.72, q[:, 1]])
    return carte


def sur_gouffre(cases, a):
    """Un point devant la paroi du gouffre, à l'angle `a` de l'axe de la baie, et la direction de la paroi."""
    rr = R_GOUFFRE - 2.3
    n = np.array([np.sin(a), np.cos(a) / 0.72])
    return rr * np.sin(a), rayon_mur(cases) + 2.5 + rr * np.cos(a) * 0.72, n / np.linalg.norm(n)


def gouffre(cases, d=0):
    """Ce qu'on voit par la baie : la paroi du Titan, courbe et striée, la sève dans ses joints. Origine au centre de l'arène, ouvert vers +Y.
    Seules les écailles qu'on voit de l'arène sont sculptées. La chaîne est à part : le jeu la tend."""
    m, r = Maille(), alea("gouffre", cases)
    H0, H1, n = -26.0, PLAFOND, (120, 64, 64, 18)[d]
    carte = _paroi(cases)
    lar = R_GOUFFRE * 4.3                                   # la paroi se referme derrière les joues de la baie
    for p in pavage(lar, H1 - H0, 560 if d < 2 else 150, 5, relax=2):
        p = p + (0, H0)
        x, z = p.mean(0)
        vue = abs(x) < 1.15 * R_GOUFFRE and -9.0 < z < 23.0
        ecaille(m, p, carte, 0.26 + float(np.clip(r.normal(0, 0.20), -0.28, 0.55)), r, d=d if vue else max(1, d), bombe=r.uniform(0.30, 0.62), joint=0.045, creux=r.uniform(0.0, 0.35), ton=r.uniform(0.25, 0.85))
    x, y = np.linspace(-lar / 2, lar / 2, n), np.linspace(H0, H1, n)

    def veine(q):                                           # la sève couve par plages ; ailleurs le joint est noir
        v = volume(np.column_stack([q[:, 0], q[:, 1], 0 * q[:, 0]]), 8.0, 2, 21)
        return np.column_stack([np.full(len(q), 0.4), np.full(len(q), 0.5), np.zeros(len(q)), 0.85 * lisse(v, 0.10, 0.24)])
    grille(m, carte, x, y, "Seve", h=0.07 if d < 1 else 0.16, c=veine)
    return m


def _corniche(u):
    """Le chemin de ronde de la paroi d'en face : où il passe, `u` de 0 (en haut à gauche) à 1."""
    a = -0.92 + 1.58 * u
    return a * R_GOUFFRE, 10.2 - 8.6 * u - 0.5 * np.sin(u * 9.0)


LAMPES_CORNICHE = (0.10, 0.31, 0.52, 0.73, 0.94)


def lampes_corniche(cases):
    """Où brûlent les cinq lampes de ce chemin : elles donnent la taille du vide."""
    x, z = _corniche(np.array(LAMPES_CORNICHE))
    return _paroi(cases)(np.column_stack([x, z + 1.75, np.full(len(x), 1.55)]))


def corniche_gouffre(cases, d=0):
    """Un chemin de ronde cloué à la paroi d'en face, avec sa main courante et ses cinq lampes. Personne n'y marche plus. Origine au centre de l'arène."""
    m, r = Maille(), alea("corniche_gouffre", cases)
    carte = _paroi(cases)
    n = (64, 32, 16, 8)[d]
    u = np.linspace(0, 1, n + 1)
    x, z = _corniche(u)
    lieu = lambda i, dz, av: carte(np.array([[x[i], z[i] + dz, av]]))[0]
    for i in range(n):
        if d < 2 and r.random() < 0.05:                     # une planche manque
            continue
        a0, a1, b0, b1 = lieu(i, 0, 0.15), lieu(i + 1, 0, 0.15), lieu(i, 0, 1.45), lieu(i + 1, 0, 1.45)
        o, ux = (a0 + a1 + b0 + b1) / 4, (a1 + b1) - (a0 + b0)
        ux = ux / np.linalg.norm(ux)
        uy = np.cross((0, 0, 1.0), ux)
        uy /= np.linalg.norm(uy)
        g = np.eye(4)
        g[:3, 0], g[:3, 1], g[:3, 2], g[:3, 3] = ux, uy, np.cross(ux, uy), o - (0, 0, r.uniform(0, 0.03))
        boite(m, (np.linalg.norm(a1 - a0) - 0.02, 1.34 + r.uniform(-0.10, 0.10), 0.075), "Bois", biseau=0.008, d=max(1, d), r=r, ton=r.uniform(0.25, 0.6), mat4=g)
    pas = (4, 2, 1, 1)[d]
    tetes = []
    for i in range(0, n + 1, pas):                          # une jambe de force et un poteau toutes les quatre planches
        bas, nez, tete = lieu(i, -1.35, 0.05), lieu(i, -0.06, 1.36), lieu(i, 1.08, 1.40)
        balayage(m, [bas, (bas + nez) / 2 + (0, 0, -0.10), nez], (0.085, 0.075, 0.070), "Os", cotes=(8, 6, 4, 3)[d], c=(0.5, 0.3, 0.2, 0))
        balayage(m, [nez - (0, 0, 0.10), tete], 0.050, "Os", cotes=(8, 6, 4, 3)[d], c=(0.55, 0.25, 0.2, 0))
        tetes.append(tete - (0, 0, 0.07))
    for a, b in zip(tetes, tetes[1:]):                      # la main courante, qui a pris du mou
        t = np.linspace(0, 1, (9, 6, 3, 2)[d])[:, None]
        balayage(m, a + (b - a) * t - np.array([0, 0, 0.44]) * t * (1 - t), 0.026, "Chanvre", cotes=(6, 4, 3, 3)[d], c=(0.5, 0.3, 0.1, 0))
    from .ferrures import lampe_seve
    for v in LAMPES_CORNICHE:
        x_, z_ = _corniche(v)
        pied, haut, bout = carte(np.array([[x_, z_ - 0.05, 0.30], [x_, z_ + 2.45, 0.42], [x_, z_ + 2.55, 1.50]]))
        balayage(m, [pied, (pied + haut) / 2, haut, (haut + bout) / 2 + (0, 0, 0.14), bout], np.linspace(0.085, 0.045, 5), "Os", cotes=(9, 6, 4, 3)[d], c=(0.6, 0.2, 0.3, 0))
        m.joint(lampe_seve(max(1, d), 1.75), pose(*bout))
    return m


def chaine_gouffre(d=0):
    """La grande chaîne d'Oréa, vue par la baie : le même fer que dans le puits, des maillons de cinq mètres. Origine à hauteur du sol de l'arène."""
    l, e, n = 5.2, 0.56, 14
    return chaine(n, l, e, d, haut=PLAFOND + 1.6, etai=True, graine=3)     # elle sort de la roche, là-haut, et se perd en bas dans la brume


def devant_gouffre(cases):
    """Distance du centre de l'arène à la grande chaîne."""
    return rayon_mur(cases) + 10.5
