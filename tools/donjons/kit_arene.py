"""Arènes : un anneau de murs, de côtes géantes et de fuseaux de carapace autour d'un disque libre et plat.

Le moteur de combat joue sur un disque plat et vide de rayon R. Ces modules tiennent donc entièrement dehors :
    rayon libre (la pièce ronde du générateur)  <=  sabots et côtes  <=  murs  <=  limite des deux mètres.
"""
from __future__ import annotations

from functools import lru_cache

import numpy as np

from .bruits import lisse, volume
from .formes import SOL, Maille, alea, appareil, au_dessus, balayage, bloc, boite, centre, courbe, ecaille, grille, os_long, pavage, plan, pose, tournage
from .kit import CASE, COULOIR, GABARIT, RIVE, arche, berniques, carapace, collier, corde, gravats, lampe_seve, pierres, rivet, sabot
from .kit_portes import anneau_rompu, chaine, maillon
from .regles import CORPS

TRAVEE = 3.55                              # largeur nominale d'une travée d'anneau
MARGE = 0.42                               # du rayon libre au nu du mur : la place des côtes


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
                bloc(m, p, carte, -0.004 if cercle else r.uniform(-0.010, 0.004), matiere, r, joint=0.009, biseau=0.012, fond=-0.035, d=d, penche=0.0 if cercle else 0.0012, creux=0.05, **(dict(ton=0.10) if cercle else {}))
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
def mur_arene(cases, boss=False, v=0, d=0, tirage=0):
    """Travée de l'anneau, large de 3,55 m, étirée de 0,8 à 1,2 à la pose. v : 0 plein, 1 niche à lampe, 2 effondré, 3 crochets de cordages.
    `tirage` : d'autres pierres pour la même travée ; deux murs voisins ne montrent jamais la même fissure."""
    m, r = Maille(), alea("mur_arene", cases, boss, v, *((tirage,) if tirage else ()))
    zn = gabarit(cases, boss)[0]
    base = (3.4 if boss else 2.9) + (0.5, 0.9, -1.4, 0.3)[v]
    l = TRAVEE
    lignes = r.uniform(-0.5, 0.8, 5)
    arase = lambda x: base + np.interp(x, np.linspace(-l / 2, l / 2, 5), lignes)
    niche = lambda p: v == 1 and abs(p[:, 0].mean()) < 0.62 and 1.0 < p[:, 1].mean() < 2.9
    # chez le gardien, des blocs de la taille d'un homme : de loin, un mur et non des briques
    liste = appareil(l, base + 1.6, r.integers(1 << 30), assises=(0.66, 1.12) if boss else (0.42, 0.72), longueurs=(1.05, 2.5) if boss else (0.6, 1.75), z0=-0.6)
    if v == 1:                                              # la niche se découpe dans les lits, au plus près des joints
        from .formes import coupe_convexe
        coupees = []
        for p in liste:
            z = p[:, 1].mean()
            if 1.0 < z < 2.85:
                w = 0.55 if z < 2.2 else 0.55 * np.sqrt(max(0.05, 1 - ((z - 2.2) / 0.75) ** 2))
                coupees += [q for q in (coupe_convexe(p, 1, 0, -w), coupe_convexe(p, -1, 0, -w)) if len(q) >= 3 and np.ptp(q[:, 0]) > 0.12]
            else:
                coupees.append(p)
        liste = coupees
    pierres(m, liste, r, d, garde=lambda p: p[:, 1].max() < arase(p[:, 0].mean()), saillie=lambda p: 0.12 if p[:, 1].max() < 0.75 else 0.04 * (r.uniform() < 0.35), dessus=0.34, biseau=0.040)
    if v == 1:
        x = np.radians(np.linspace(0, 180, 7 if d < 2 else 4))
        q = np.column_stack([0.60 * np.cos(x), 0.42 * np.sin(x) + 0.0])
        for z0, z1 in ((0.95, 2.95),):
            p = np.vstack([np.column_stack([q, np.full(len(q), z0)]), np.column_stack([q, np.full(len(q), z1)])])
            n = len(q)
            t = [y for i in range(n - 1) for y in ((i, n + i, n + i + 1), (i, n + i + 1, i + 1))]
            m.ajoute(p, t, np.column_stack([np.tile(x * 0.3, 2), p[:, 2] / 2]), "Calcaire", c=np.tile((0.35, 0.6, 0, 0), (2 * n, 1)))
        grille(m, plan((0, 0, 0.99), (1, 0, 0), (0, 1, 0), (0, 0, 1)), [-0.6, 0.6], [-0.02, 0.42], "Dalle", c=(0.6, 0.3, 0.3, 0))
        grille(m, plan((0, 0, 2.94), (1, 0, 0), (0, 1, 0), (0, 0, -1)), [-0.6, 0.6], [-0.02, 0.42], "Calcaire", c=(0.3, 0.9, 0, 0))
        m.joint(lampe_seve(d, 1.5), pose(0, 0.08, 2.62))
    bas = max(-0.3, base - 1.3)
    haut = zn + 0.35
    fond = lambda q: np.column_stack([q[:, 0], 0.26 - 0.16 * np.cos(q[:, 0] * np.pi / l) * lisse(q[:, 1], bas, bas + 2.5) - q[:, 2], q[:, 1]])
    n = max(5, int(l * (haut - bas) / 1.7))
    carapace(m, [p + (0, bas) for p in pavage(l, haut - bas, n, r.integers(1 << 30))], fond, r, d, h=0.06, lueur=0.85, bombe=0.06)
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
    """Côte géante : du sol à l'oculus d'un seul jet. Origine au pied, sur le nu du mur ; le centre de l'arène est vers -Y."""
    m, r = Maille(), alea("cote_arene", cases, boss, v)
    zn = gabarit(cases, boss)[0]
    rm = rayon_mur(cases)
    s = np.linspace(0.06, 1.0, 9)
    ra, z = profil(cases, boss, s)
    haut = np.column_stack([0 * s, ra - rm - 0.12, z - 0.10])
    g, large = _gabarit_cote(boss)
    pied = [(0, 0.12, -0.7), (0, 0.10, 0.4), (0, 0.06, zn * 0.35), (0, 0.02, zn * 0.72), (0, -0.05, zn)]
    os_long(m, np.vstack([pied, haut]), g, g * (0.60 if boss else 0.52), r, d, cotes=18 if boss else 14, haut=(0, -1, 0), pas=0.55, plat=large / g, tete=0.55, taches=(0.16, 0.29) if boss else ())
    sabot(m, (0, 0.10, 0), g * 1.28, d, large=large * 1.16 if boss else None)
    collier(m, (0, 0.045, zn * 0.44), g * 1.02, d, h=0.19)
    collier(m, (0, 0.0, zn * 0.80), g * 0.98, d, h=0.12)
    if d < 2:                                               # la potence et sa lampe, au-dessus des têtes
        z0 = zn * 0.44
        balayage(m, courbe([(0, -g + 0.05, z0), (0, -g - 0.24, z0 + 0.40), (0, -g - 0.49, z0 + 0.42), (0, -g - 0.55, z0 + 0.24)], 9 if d == 0 else 5), np.linspace(0.045, 0.022, 9 if d == 0 else 5), "Cuivre", cotes=6)
    m.joint(lampe_seve(d, 1.55), pose(0, -g - 0.55, zn * 0.44 + 0.24))
    return m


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


def banniere(v=0, d=0, l=1.9, h=4.6, matiere="Toile", signe=None):
    """Bannière du guet : toile indigo lourde, l'anneau rompu et ses trois lignes de marée cousus en ivoire, le bas brûlé. Accrochée en haut, à l'origine.
    `signe` remplace l'anneau par la silhouette d'un gardien."""
    from .formes import normales
    m, r = Maille(), alea("banniere", v)
    n, k = ((29, 33), (15, 17), (8, 8), (4, 4))[d]
    u, t = np.linspace(-l / 2, l / 2, n), np.linspace(0, 1, k)
    f1, f2 = r.uniform(0, 6, 2)
    bas = np.interp(u, np.linspace(-l / 2, l / 2, 9), r.uniform(0.80, 1.0, 9)) + 0.03 * np.sin(u * 31 + f1)

    def surface(x, s, e=0.0):
        s = np.asarray(s, float)
        b = np.interp(x, u, bas)
        z = np.minimum(s, 0.74) + np.maximum(s - 0.74, 0) * (b - 0.74) / 0.26      # l'usure ne mange que le bas : l'emblème reste droit
        return np.column_stack([x * (1 - 0.05 * s), -0.06 - 0.02 * s - (0.03 + 0.07 * s) * np.sin(x * 6.3 + f1 + 0.9 * s) - 0.03 * np.sin(x * 15 + f2 + 1.2 * s) * s - e, -h * z])
    X, S = np.meshgrid(u, t)
    P = surface(X.ravel(), S.ravel())
    i = (np.arange(k - 1)[:, None] * n + np.arange(n - 1)).ravel()
    f = np.concatenate([np.stack([i, i + n + 1, i + 1], 1), np.stack([i, i + n, i + n + 1], 1)])
    nn = normales(P, f)
    uv = np.column_stack([X.ravel(), P[:, 2]]) / 0.6
    c = np.column_stack([np.full(len(P), 0.62), 0.10 + 0.75 * S.ravel() ** 9, 0 * P[:, 0], 0 * P[:, 0]])
    m.ajoute(P, f, uv, matiere, n=nn, c=c)
    m.ajoute(P - nn * 0.014, f[:, ::-1], uv, matiere, n=-nn, c=c)
    # l'emblème, cousu : des bandes posées sur la toile
    def bande(pts, e):
        q = np.asarray(pts, float)
        w = np.gradient(q, axis=0)
        w = np.column_stack([-w[:, 1], w[:, 0]]) / np.linalg.norm(w, axis=1, keepdims=True).clip(1e-9) * np.reshape(e, (-1, 1)) / 2
        a, b = q + w, q - w
        g = lambda z: surface(z[:, 0], z[:, 1] / h, 0.012)
        k2 = len(q)
        p2 = np.concatenate([g(a), g(b)])
        j = np.arange(k2 - 1)
        t2 = np.concatenate([np.stack([j, j + 1, k2 + j + 1], 1), np.stack([j, k2 + j + 1, k2 + j], 1)])
        fc = np.cross(p2[t2[:, 1]] - p2[t2[:, 0]], p2[t2[:, 2]] - p2[t2[:, 0]])
        t2 = t2 if fc[:, 1].sum() < 0 else t2[:, ::-1]
        m.ajoute(p2, t2, p2[:, (0, 2)] / 1.4, "Os", c=np.tile((0.75, 0.15, 0.2, 0), (2 * k2, 1)))
    if signe:
        from .kit_equipe import signe as contours
        from .lettres import quadrille
        V, T = quadrille([q * 0.70 for q in contours(signe, (22, 12, 6, 5)[d])], (l / (n - 1) * 1.5, l / (n - 1) * 1.5, 0.35, 2.0)[d])
        q = V * (1, -1) + (0, 1.62)                          # le signe suit les plis : la toile descend quand il monte
        p2 = surface(q[:, 0], q[:, 1] / h, 0.014)
        m.ajoute(p2, T, V / 1.4, "Os", n=np.tile((0, -1.0, 0), (len(V), 1)), c=np.tile((0.95, 0.10, 0.2, 0), (len(V), 1)))
    else:
        a = np.radians(np.linspace(118, 118 + 305, (40, 22, 12, 7)[d]))
        bande(np.column_stack([0.58 * np.cos(a), 1.55 - 0.58 * np.sin(a)]), 0.12)
    for i2, (z, w) in enumerate(((1.62, 0.40), (1.88, 0.52), (2.14, 0.36)) if not signe else ((2.62, 0.44), (2.88, 0.58), (3.14, 0.40))):
        x = np.linspace(-w, w, (27, 13, 7, 3)[d])
        bande(np.column_stack([x + 0.05 * i2, z + 0.035 * np.sin(x * 9 + i2)]), 0.075 * (1 - 0.75 * np.abs(x / w) ** 3))
    balayage(m, [(-l / 2 - 0.16, -0.06, 0.03), (l / 2 + 0.16, -0.06, 0.03)], 0.040, "Cuivre", cotes=(8, 6, 4, 3)[d])
    for g in (-1, 1):
        tournage(m, [(0.0, -0.09), (0.055, -0.06), (0.07, 0.0), (0.055, 0.06), (0.0, 0.09)], "Cuivre", cotes=(10, 7, 5, 4)[d], o=(g * (l / 2 + 0.16), -0.06, 0.03))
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
    x = np.linspace(-RIVE, RIVE, 9 if d < 2 else 5)
    # sol : du bord du dallage d'arène au bord de la case
    dedans = -dem + np.sqrt((rm + 0.12) ** 2 - (x + o) ** 2)
    k = 4 if d < 2 else 2
    P = np.concatenate([np.column_stack([x, dedans + (0.0 - dedans) * i / k, 0 * x - 0.003]) for i in range(k + 1)])
    n = len(x)
    f = [t for j in range(k) for i in range(n - 1) for t in ((j * n + i, j * n + i + 1, (j + 1) * n + i + 1), (j * n + i, (j + 1) * n + i + 1, (j + 1) * n + i))]
    m.ajoute(P, f, P[:, :2] / 2, "Dalle", n=np.tile((0, 0, 1.0), (len(P), 1)), c=np.tile((0.45, 0.25, 0, 0), (len(P), 1)))
    # plafond : le berceau du couloir, prolongé jusqu'à l'anneau
    xv = np.linspace(-RIVE, RIVE, 13 if d < 2 else 7)
    zv = zs + a * arche(xv)
    av = y_r(xv) - 0.02
    P = np.concatenate([np.column_stack([xv, av + (0.0 - av) * i / 3, zv]) for i in range(4)])
    n = len(xv)
    f = np.array([t for j in range(3) for i in range(n - 1) for t in ((j * n + i, (j + 1) * n + i + 1, j * n + i + 1), (j * n + i, (j + 1) * n + i, (j + 1) * n + i + 1))])
    lg = np.concatenate([[0], np.cumsum(np.hypot(np.diff(xv), np.diff(zv)))])
    m.ajoute(P, f, np.column_stack([np.tile(lg, 4), P[:, 1]]) / 2, "Calcaire", c=np.tile((0.42, 0.45, 0, 0), (len(P), 1)))
    # joues : dans le plan des murs du couloir
    for g in (-1, 1):
        y0 = float(y_r(g * RIVE)) - 0.02
        l = -y0
        if l < 0.05:
            continue
        c = plan((g * RIVE, y0 / 2, 0), (0, -g, 0), (0, 0, 1), (-g, 0, 0))
        liste = appareil(l, zs + 0.35 + 0.6, 51 + g + decalage, assises=(0.42, 0.66), longueurs=(0.5, 1.5), z0=-0.6)
        pierres(m, liste, r, min(3, d + (d > 0)), carte=c, saillie=lambda p: 0.0)
    # face de l'anneau au-dessus et autour du passage
    z_arc = lambda u: np.where(np.abs(u) < RIVE, zs + a * arche(u), -1.0)
    base = 5.1 if boss else 4.75
    liste = appareil(2 * LARGE, base + 0.6, 61 + decalage, assises=(0.42, 0.66), longueurs=(0.6, 1.5), z0=-0.6)

    def garde(p):
        c = np.abs(p[:, 0]).min() if p[:, 0].min() * p[:, 0].max() > 0 else 0.0
        return c > RIVE - 0.06 or p[:, 1].min() > float(z_arc(np.array(c))) - 0.18
    from .formes import coupe_convexe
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
        q = np.concatenate([np.column_stack([u, bz, 0 * u - 0.16]), np.column_stack([u, 0 * u + base + 0.6, 0 * u - 0.16])])
        k = len(u)
        t = [y for i in range(k - 1) for y in ((i, i + 1, k + i + 1), (i, k + i + 1, k + i))]
        from .formes import oriente
        m.ajoute(carte(q), oriente(carte, q, t), q[:, :2] / 3, "Strate", c=np.tile((0.25, 0.8, 0, 0), (2 * k, 1)))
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
    m.joint(anneau_rompu(0.42, d), pose(*c0, lacet=-n0))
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


R_GOUFFRE = 15.0


def sur_gouffre(cases, a):
    """Un point juste devant la paroi du gouffre, à l'angle `a` de l'axe de la baie, et la direction de la paroi."""
    rr, c0 = R_GOUFFRE - 1.9, rayon_mur(cases) + 8.5
    n = np.array([np.sin(a), np.cos(a) / 0.72])
    return rr * np.sin(a), c0 - 6 + rr * np.cos(a) * 0.72, n / np.linalg.norm(n)


def gouffre(cases, d=0):
    """Ce qu'on voit par la baie : la paroi du Titan, courbe et strée. Origine au centre de l'arène, ouvert vers +Y. La chaîne est à part : le jeu la tend."""
    m, r = Maille(), alea("gouffre", cases)
    rm = rayon_mur(cases)
    R1, H0, H1 = R_GOUFFRE, -26.0, 26.0
    c0 = rm + 8.5
    n = 46 if d < 2 else 18

    def carte(q):
        a = q[:, 0] / R1
        rr = R1 + 1.4 * np.sin(q[:, 1] * 0.21 + 2.2 * np.sin(a * 1.7)) + 1.2 * volume(np.column_stack([q[:, 0], q[:, 1], 0 * a]), 9.0, 2, 3) - q[:, 2]
        return np.column_stack([rr * np.sin(a), c0 - 6 + rr * np.cos(a) * 0.72, q[:, 1]])
    lar = R1 * 4.3                                       # la paroi se referme derrière les joues de la baie
    polys = [p + (0, H0) for p in pavage(lar, H1 - H0, 210 if d < 2 else 84, 5, relax=2)]
    for p in polys:
        ecaille(m, p, carte, 0.30 + float(np.clip(r.normal(0, 0.17), -0.28, 0.42)), r, d=max(1, d), bombe=r.uniform(0.30, 0.62), joint=0.045, creux=r.uniform(0.0, 0.35), ton=r.uniform(0.25, 0.85))      # les unes devant les autres, comme de vraies plaques
    x, y = np.linspace(-lar / 2, lar / 2, n), np.linspace(H0, H1, n)
    grille(m, carte, x, y, "Strate", h=-0.05, c=(0.45, 0.55, 0, 0))
    return m


def chaine_gouffre(d=0):
    """La grande chaîne d'Oréa, vue par la baie : le même fer que dans le puits, des maillons de cinq mètres. Origine à hauteur du sol de l'arène, au milieu de sa course."""
    l, e, n = 5.2, 0.60, 9
    return chaine(n, l, e, d, haut=n * (l - 2 * e * 1.04) / 2 + 3.0, etai=True, graine=3, large=0.60)


def devant_gouffre(cases):
    """Distance du centre de l'arène à la grande chaîne."""
    return rayon_mur(cases) + 5.6
