"""Le jeu de construction : des modules posés sur la grille de 4 m du générateur.

Chaque module est une fonction de `d` (niveau de détail, 0 de près à 3 de loin) et de quelques nombres.
Conventions communes, vérifiées par les preuves :
    - sol : centré sur la case, dessus à z = 0 ;
    - mur, porte, côte : milieu du bord de la case, intérieur vers -Y, rien ne dépasse de plus de 0,45 m vers l'intérieur ;
    - voûte : centrée sur la case, posée au niveau du sol le plus haut de la case.
"""
from __future__ import annotations

import numpy as np

from .bruits import lisse, volume
from .formes import (SOL, Maille, alea, appareil, balayage, bloc, boite, centre, courbe, coupe_convexe, ecaille, grille, opus, oriente, os_long, pavage,
                     plan, pose, rectangle, tournage)

CASE = 4.0
RIVE = CASE / 2
PIECE, COULOIR, RAMPE = "piece", "couloir", "rampe"
# naissance de la voûte et flèche, en mètres au-dessus du sol
GABARIT = {PIECE: (4.0, 1.6), COULOIR: (2.75, 1.45), RAMPE: (2.75, 1.45)}
MONTEE_MAX = 3.4                          # dénivelé d'une case d'escalier que les murs « rampe » savent couvrir
GALBE = 2.4


def sommet(genre):
    return sum(GABARIT[genre])


def arche(t):
    return 1 - np.abs(np.asarray(t, float) / RIVE).clip(0, 1) ** GALBE


def voute_z(x, y, zs, a):
    return zs + a * (1 - np.abs(x / RIVE).clip(0, 1) ** GALBE * np.abs(y / RIVE).clip(0, 1) ** GALBE)


def carte_voute(zs, a, recul=0.10):
    """(x, y, h) : point de la voûte, h mètres sous sa surface, dans la direction de sa normale."""
    def f(q):
        x, y, h, e = q[:, 0], q[:, 1], q[:, 2], 1e-3
        z = voute_z(x, y, zs, a)
        gx = (voute_z(x + e, y, zs, a) - voute_z(x - e, y, zs, a)) / (2 * e)
        gy = (voute_z(x, y + e, zs, a) - voute_z(x, y - e, zs, a)) / (2 * e)
        n = np.column_stack([-gx, -gy, np.ones_like(x)])
        n /= np.linalg.norm(n, axis=1, keepdims=True)
        return np.column_stack([x, y, z]) + n * (recul - h)[:, None]
    return f


# ---- murs --------------------------------------------------------------------------------------------------------------
def pierres(m, liste, r, d, garde=lambda p: True, saillie=lambda p: 0.0, carte=None, matiere="Calcaire", dessus=None, fond=-0.04, biseau=0.028):
    """Pose des pierres et leur lit de mortier. `dessus(p)` : profondeur de l'arase si rien ne repose sur la pierre."""
    carte = carte or plan()
    gardees = [p for p in liste if garde(p)]
    for p in gardees:
        h = 0.015 + 0.055 * r.uniform() ** 1.5 + saillie(p)
        bloc(m, p, carte, h, matiere, r, d=d, fond=fond, biseau=biseau, penche=0.014, creux=0.15 * (p[:, 1].min() < 0.05))
        if d < 3:
            q = np.column_stack([p, np.full(len(p), fond)])
            m.ajoute(carte(q), [(0, i, i + 1) for i in range(1, len(p) - 1)], p / 2.0, matiere, c=np.tile((0.2, 1.0, 0, 0), (len(p), 1)))
        if dessus and d < 2:
            x0, x1, z1 = p[:, 0].min(), p[:, 0].max(), p[:, 1].max()
            if not any(abs(q[:, 1].min() - z1) < 0.02 and q[:, 0].min() < x1 - 0.05 and q[:, 0].max() > x0 + 0.05 for q in gardees):
                lit = plan((0, 0, z1), (1, 0, 0), (0, -1, 0), (0, 0, 1))
                e = dessus
                grille(m, lit, [x0 + 0.01, x1 - 0.01], [-e, h], matiere, c=(0.55, 0.35, 0.3, 0))
    return gardees


def carapace(m, polys, carte, r, d, h=0.045, sombre=0.0, lueur=0.6, fond=-0.035, bombe=0.035, seuil=None):
    """Plaques de carapace sur une surface, et la résine de sève au fond des joints."""
    for p in polys:
        ecaille(m, p, carte, h + r.uniform(-0.012, 0.022), r, d=d, bombe=bombe, creux=sombre)
    if d >= 3:
        return
    for p in polys:                                        # la résine : un ruban sous le bord de chaque plaque
        c, q = centre(p), []
        for a, b in zip(p, np.roll(p, -1, 0)):
            k = max(1, int(np.ceil(np.linalg.norm(b - a) / (0.55 if d == 0 else 1.1))))
            q += [a + (b - a) * j / k for j in range(k)]
        q = np.array(q)
        k = len(q)
        z = np.column_stack([np.vstack([q, c + (q - c) * 0.88]), np.full(2 * k, fond)])
        xyz = carte(z)
        l = lueur * (0.10 + 0.90 * lisse(volume(xyz, 1.6, 2, 7), -0.10, 0.34))
        t = [x for i in range(k) for x in ((i, (i + 1) % k, k + (i + 1) % k), (i, k + (i + 1) % k, k + i))]
        m.ajoute(xyz, oriente(carte, z, t), z[:, :2], "Seve", c=np.column_stack([np.full((2 * k, 3), (0.5, 0.6, 0)), l]))


def mur(genre, v=0, d=0):
    """Une travée de mur : maçonnerie des ancriers en bas, au sommet rompu ; au-dessus, la carapace du Titan reprend."""
    m, r = Maille(), alea("mur", genre, v)
    zs, a = GABARIT[genre]
    haut = zs + a + 0.25 + (MONTEE_MAX if genre == RAMPE else 0)
    base = {PIECE: 2.55, COULOIR: 1.95, RAMPE: 2.3}[genre]
    lignes = alea("arase", genre, v).uniform(-0.35, 0.75, 6)
    arase = lambda x: base + np.interp(x, np.linspace(-2, 2, 6), lignes)
    liste = appareil(CASE, base + 1.5, r.integers(1 << 30), assises=(0.34, 0.60), longueurs=(0.55, 1.65), z0=-0.62)
    trou = r.uniform(size=len(liste)) < 0.05
    trous = {id(p) for p, t in zip(liste, trou) if t and p[:, 1].min() > 0.7}
    pierres(m, liste, r, d, garde=lambda p: p[:, 1].max() < arase(p[:, 0].mean()) and id(p) not in trous,
            saillie=lambda p: 0.080 if p[:, 1].max() < 0.55 else 0.035 * (r.uniform() < 0.3), dessus=0.30, biseau=0.034)
    if d < 3:                                              # là où une pierre manque, on voit la roche feuilletée
        for p in liste:
            if id(p) in trous:
                grille(m, plan((0, 0.16, 0)), np.linspace(p[0, 0] - 0.1, p[1, 0] + 0.1, 4), np.linspace(p[0, 1] - 0.1, p[2, 1] + 0.1, 3), "Strate",
                       h=lambda q: 0.05 * volume(np.column_stack([q, 0 * q[:, 0]]), 0.3, 2, v), c=(0.35, 0.75, 0, 0))
    # la carapace, en retrait de vingt centimètres, un peu bombée vers la pièce
    bas = base - 1.1
    fond = lambda q: np.column_stack([q[:, 0], 0.25 - 0.10 * np.cos(q[:, 0] * np.pi / 4) * lisse(q[:, 1], bas, bas + 2) - q[:, 2], q[:, 1]])
    n = max(6, int(CASE * (haut - bas) / 1.15))
    polys = [p + (0, bas) for p in pavage(CASE, haut - bas, n, r.integers(1 << 30))]
    carapace(m, polys, fond, r, d, lueur=0.75)
    if d < 2:
        berniques(m, r, 5 if d == 0 else 3, lambda k: (r.uniform(-1.6, 1.6), -0.05, r.uniform(0.1, 1.2)), d)
    return m


def berniques(m, r, n, ou, d=0, serre=0.11):
    """Berniques accrochées à une paroi tournée vers -Y : le relief d'Oréa, et la forme du casque des gardes."""
    for k in range(n):
        c = np.asarray(ou(k), float)
        for _ in range(int(r.integers(2, 6))):
            e = r.uniform(0.028, 0.075)
            q = c + np.append(r.normal(0, serre, 1), [0, r.normal(0, serre)])
            g = pose(*q, tangage=90 + r.uniform(-12, 12), roulis=r.uniform(-15, 15), e=e)
            cote = r.integers(6, 9)
            un = Maille()
            tournage(un, [(1.0, -0.25), (0.86, 0.20), (0.42, 0.66), (0.10, 0.80), (0, 0.76)], "Os", cotes=7 if d == 0 else 5,
                     section=lambda a, cote=cote: 1 + 0.10 * np.cos(cote * a), vif=9, c=(r.uniform(0.2, 0.6), 0.35, 0.5, 0), tuile=0.5)
            m.joint(un, g)
    return m


def cote(genre, d=0, v=0):
    """La côte du Titan, à chaque noeud de la grille le long d'un mur. Sabot et collier de cuivre : c'est là que les ancriers accrochaient tout."""
    m, r = Maille(), alea("cote", genre, v)
    zs, a = GABARIT[genre]
    os_long(m, [(0, 0.02, -0.55), (0, -0.10, 0.25), (0.02, -0.02, zs * 0.5), (0, -0.09, zs - 0.35), (0, -0.20, zs + 0.18)], 0.235, 0.175, r, d, cotes=12, haut=(0, -1, 0))
    sabot(m, (0, -0.07, 0), 0.36, d)
    collier(m, (0.012, -0.03, zs * 0.56), 0.232, d)
    return m


def sabot(m, o, rayon, d=0):
    k = (14, 10, 7, 5)[d]
    tournage(m, [(rayon * 1.10, -0.3), (rayon * 1.10, 0.05), (rayon * 1.03, 0.09), (rayon * 0.97, 0.26), (rayon * 1.03, 0.30), (rayon * 1.0, 0.345), (rayon * 0.80, 0.36)],
             "Cuivre", cotes=k, o=o, c=(0.5, 0.25, 0.35, 0))


def collier(m, o, rayon, d=0, h=0.13):
    k = (14, 10, 7, 5)[d]
    tournage(m, [(rayon * 0.9, -h), (rayon * 1.14, -h * 0.92), (rayon * 1.18, -h * 0.55), (rayon * 1.10, -h * 0.45), (rayon * 1.10, h * 0.45), (rayon * 1.18, h * 0.55),
                 (rayon * 1.14, h * 0.92), (rayon * 0.9, h)], "Cuivre", cotes=k, o=o, c=(0.45, 0.2, 0.5, 0))
    if d == 0:
        for i in range(6):
            t = i * np.pi / 3 + 0.4
            rivet(m, np.add(o, (rayon * 1.10 * np.cos(t), rayon * 1.10 * np.sin(t), 0)), (np.cos(t), np.sin(t), 0))


def rivet(m, o, n, e=0.020, matiere="Cuivre"):
    n = np.asarray(n, float) / np.linalg.norm(n)
    u = np.cross(n, (0, 0, 1) if abs(n[2]) < 0.9 else (1, 0, 0))
    u /= np.linalg.norm(u)
    g = np.eye(4)
    g[:3, 0], g[:3, 1], g[:3, 2], g[:3, 3] = u * e, np.cross(n, u) * e, n * e, o
    un = Maille()
    tournage(un, [(1.0, -0.2), (0.86, 0.42), (0, 0.72)], matiere, cotes=6, vif=9, c=(0.65, 0.1, 0.9, 0))
    return m.joint(un, g)


# ---- voûtes ---------------------------------------------------------------------------------------------------------------
def voute(genre, v=0, d=0):
    """Le plafond d'une case : des plaques de carapace en éventail, tendues entre quatre naissances."""
    m, r = Maille(), alea("voute", genre, v)
    zs, a = GABARIT[genre]
    carte = carte_voute(zs, a)
    polys = [p - (0, RIVE) for p in pavage(CASE, CASE, 13 + v % 3, r.integers(1 << 30))]
    carapace(m, polys, carte, r, d, lueur=0.9, bombe=0.05)
    if d == 0 and v % 2:                                   # racines pâles : l'Oréa boit par là
        for _ in range(4):
            x, y = r.uniform(-1.5, 1.5, 2)
            z, l = voute_z(x, y, zs, a), r.uniform(0.35, 0.95)
            q = [(x, y, z + 0.05), (x + r.normal(0, 0.05), y + r.normal(0, 0.05), z - l * 0.5), (x + r.normal(0, 0.12), y + r.normal(0, 0.12), z - l)]
            balayage(m, courbe(q, 6), np.linspace(0.022, 0.004, 6), "Os", cotes=5, c=(0.35, 0.3, 0, 0))
    return m


def nervure(genre, d=0, v=0):
    """Arc d'os entre deux naissances, le long d'une ligne de la grille."""
    m, r = Maille(), alea("nervure", genre, v)
    zs, a = GABARIT[genre]
    x = np.linspace(-2.02, 2.02, 9)
    z = zs + a * arche(x) - 0.03
    os_long(m, np.column_stack([x, 0 * x, z]), 0.16, 0.16, r, d, cotes=10, haut=(0, 0, -1), tete=0.35, creux_bas=False)
    return m


def arc_couloir(d=0, v=0):
    """Une paire de côtes qui se rejoignent au-dessus du passage, avec le collier où pend la lampe."""
    m, r = Maille(), alea("arc", v)
    zs, a = GABARIT[COULOIR]
    for g in (-1, 1):
        x = np.array([1.97, 1.86, 1.92, 1.93, 1.80, 1.42, 0.86, 0.0])
        z = np.array([-0.55, 0.15, 1.2, 2.2, zs + a * arche(1.78) - 0.05, zs + a * arche(1.36) - 0.08, zs + a * arche(0.8) - 0.09, zs + a - 0.12])
        os_long(m, np.column_stack([g * x, 0 * x, z]), 0.20, 0.145, r, d, cotes=11, haut=(-g, 0, 0), tete=0.8)
        sabot(m, (g * 1.88, 0, 0), 0.29, d)
    m.joint(Maille_collier_x(0.165, d), pose(0, 0, zs + a - 0.12))
    return m


def Maille_collier_x(rayon, d):
    un = Maille()
    collier(un, (0, 0, 0), rayon, d, h=0.10)
    return un.deplacee(pose(roulis=90))


def clef(d=0, v=0):
    """Clef pendante : quatre voûtes s'y rejoignent, une lampe de sève y pend."""
    m, r = Maille(), alea("clef", v)
    zs, _ = GABARIT[PIECE]
    n = (18, 12, 8, 6)[d]
    p = np.array([(0.0, -0.62), (0.055, -0.60), (0.085, -0.50), (0.12, -0.32), (0.19, -0.10), (0.27, 0.12), (0.36, 0.40), (0.44, 0.55)]) + (0, zs)
    un = Maille()
    tournage(un, p if d < 2 else p[::2], "Os", cotes=n, vif=9, section=lambda a: 1 + 0.10 * np.cos(6 * a), c=(0.55, 0.15, 0.3, 0))
    un.deforme(lambda q: tord_z(q, 0.9, zs))
    m.joint(un)
    collier(m, (0, 0, zs - 0.22), 0.145, d, h=0.07)
    m.joint(lampe_seve(d), pose(0, 0, zs - 0.62))
    return m


def tord_z(p, k, z0):
    a = (p[:, 2] - z0) * k
    c, s = np.cos(a), np.sin(a)
    return np.column_stack([p[:, 0] * c - p[:, 1] * s, p[:, 0] * s + p[:, 1] * c, p[:, 2]])


def lampe_seve(d=0, e=1.0):
    """Goutte de sève ambrée tenue par trois griffes de cuivre. Accrochée en haut, à l'origine ; 48 cm de haut."""
    m = Maille()
    n = (14, 9, 6, 5)[d]
    if d < 2:
        balayage(m, [(0, 0, 0.02), (0, 0, -0.14)], 0.011, "Cuivre", cotes=5)
    tournage(m, np.array([(0, -0.475), (0.045, -0.455), (0.092, -0.395), (0.108, -0.330), (0.090, -0.260), (0.050, -0.205), (0.0, -0.18)])[:: 1 if d < 2 else 2], "Lampe", cotes=n, vif=9)
    tournage(m, [(0.0, -0.215), (0.074, -0.215), (0.066, -0.170), (0.030, -0.135), (0.0, -0.12)], "Cuivre", cotes=n)
    if d < 2:
        for i in range(3):
            g = pose(lacet=120 * i)
            un = Maille()
            balayage(un, courbe([(0.066, 0, -0.18), (0.128, 0, -0.27), (0.120, 0, -0.39), (0.040, 0, -0.485)], 7 if d == 0 else 4), np.linspace(0.013, 0.006, 7 if d == 0 else 4), "Cuivre", cotes=5, c=(0.6, 0, 0.6, 0))
            m.joint(un, g)
    return m if e == 1.0 else m.deplacee(pose(e=e))


def applique(d=0, v=0):
    """Potence de cuivre au collier d'une côte de mur, avec sa lampe. Même repère que la côte."""
    m = Maille()
    zs = GABARIT[PIECE][0]
    z = zs * 0.56
    balayage(m, courbe([(0, -0.22, z), (0, -0.40, z + 0.22), (0, -0.62, z + 0.26), (0, -0.70, z + 0.14)], (10, 6, 4, 3)[d]), np.linspace(0.028, 0.016, (10, 6, 4, 3)[d]), "Cuivre", cotes=6 if d < 2 else 4, c=(0.5, 0.1, 0.5, 0))
    if d < 2:
        balayage(m, courbe([(0, -0.24, z - 0.10), (0, -0.40, z + 0.05), (0, -0.50, z + 0.24)], 6), 0.013, "Cuivre", cotes=5)
    m.joint(lampe_seve(d), pose(0, -0.70, z + 0.13))
    return m


# ---- sols -----------------------------------------------------------------------------------------------------------------
def sol(v=0, d=0, mini=0.6, maxi=1.4):
    """Dallage de calcaire usé. Aucune dalle ne dépasse le plan de marche de plus de 6 mm : les pieds et les cercles d'attaque restent à plat."""
    m, r = Maille(), alea("sol", v)
    for p in opus(-RIVE, -RIVE, RIVE, RIVE, r.integers(1 << 30), mini, maxi):
        bloc(m, p, SOL, r.uniform(-0.010, 0.004), "Dalle", r, joint=0.007, biseau=0.011, fond=-0.035, d=d, penche=0.0018, creux=0.05)
    if d < 3:
        grille(m, SOL, [-2, 2], [-2, 2], "Dalle", h=-0.035, c=(0.12, 1.0, 0, 0))
    return m


NEZ = 0.022


def volee(k, h=0.17, d=0, v=0):
    """Escalier droit d'une case : `k` marches de hauteur `h`, montant vers +Y. Les nez sont creusés au milieu par l'usure."""
    if k == 0:
        return sol(v, d)
    m, r = Maille(), alea("volee", k, v)
    g = CASE / k
    for i in range(k):
        y0, z = -RIVE + i * g, (i + 1) * h
        coupes = np.sort(r.uniform(-1.1, 1.1, int(r.integers(1, 3))))
        xs = [-RIVE, *coupes[np.concatenate([[True], np.diff(coupes) > 0.7])], RIVE]
        for a, b in zip(xs, xs[1:]):
            use = 0.020 * np.exp(-((a + b) / 2) ** 2) * (d < 2)
            boite(m, (b - a - 0.008, g + NEZ + 0.03, h + 0.12), "Dalle", o=((a + b) / 2, y0 + g / 2 - NEZ / 2 + 0.015, z - h / 2 - 0.06 - use - r.uniform(0, 0.005)), biseau=0.014, d=d if d < 2 else 2,
                  r=r, ton=r.uniform(0.3, 0.7), creux=0.10)
    return m


def secteurs(k):
    """Emprises des marches d'un quart tournant : secteurs entre deux rayons, bornés au carré de la case, le bout rentré sous le noyau."""
    carre, pivot = rectangle(-RIVE, -RIVE, RIVE, RIVE), np.array([RIVE, -RIVE])
    for i in range(k):
        a, b = np.pi - i * np.pi / 2 / k + 0.012, np.pi - (i + 1) * np.pi / 2 / k
        p = coupe_convexe(coupe_convexe(carre, *_demi(pivot, a, 1)), *_demi(pivot, b, -1))
        u = np.array([np.cos((a + b) / 2), np.sin((a + b) / 2)])
        yield coupe_convexe(p, *(-u), -(u @ (pivot + 0.22 * u)))


def tournant(k, h=0.17, d=0, v=0, droite=True):
    """Quart tournant : `k` marches rayonnent autour de l'angle intérieur. Entrée par -Y, sortie par +X (droite) ou -X (gauche)."""
    if k == 0:
        return sol(v, d)
    m, r = Maille(), alea("tournant", k, v)
    for i, p in enumerate(secteurs(k)):
        z = (i + 1) * h
        bloc(m, p, SOL, z, "Dalle", r, joint=0.003, biseau=0.016, fond=z - h - 0.10, d=min(d, 1), penche=0.001, creux=0.08)
    if not droite:
        m = m.deplacee(np.diag([-1.0, 1, 1, 1]))
    return m


def _demi(o, a, s):
    """Demi-plan borné par le rayon d'angle a issu de o."""
    n = np.array([-np.sin(a), np.cos(a)]) * s
    return n[0], n[1], n @ o


def rebord(chute=2.5, d=0, v=0):
    """Bord d'un saut sans retour : la maçonnerie s'est effondrée. Origine au bord, en haut ; le vide est vers +Y."""
    m, r = Maille(), alea("rebord", v)
    c = plan((0, 0.0, 0), (-1, 0, 0), (0, 0, 1), (0, 1, 0))
    liste = [p - (0, chute + 0.3) for p in appareil(CASE, chute + 0.3, 41 + v)]
    pierres(m, liste, r, d, carte=c, garde=lambda p: True, saillie=lambda p: 0.0)
    for i in range(7 if d < 2 else 3):                      # nez de dalles brisées, puis gravats au pied
        x = -1.75 + i * (0.58 if d < 2 else 1.6) + r.uniform(-0.1, 0.1)
        boite(m, (r.uniform(0.35, 0.6), r.uniform(0.3, 0.55), 0.12), "Dalle", o=(x, 0.02 + r.uniform(-0.1, 0.16), -0.055), biseau=0.03, d=d, r=r, ton=r.uniform(0.3, 0.7))
    if d < 2:
        for g in (-1, 1):                                   # le garde-fou a cédé : deux poteaux, une corde qui pend
            balayage(m, [(g * 1.7, -0.12, -0.05), (g * 1.68, -0.10 + 0.05 * g, 1.02)], 0.055, "Bois", cotes=7)
            collier(m, (g * 1.68, -0.10 + 0.04 * g, 0.90), 0.058, 1, h=0.04)
        corde(m, [(-1.68, -0.15, 0.90), (-1.25, 0.12, 0.35), (-1.05, 0.22, -0.55), (-0.98, 0.20, -1.30)], 0.022, d)
        corde(m, [(1.68, -0.05, 0.90), (1.52, 0.10, 0.42), (1.47, 0.17, -0.25)], 0.022, d)
    return m


def corde(m, points, rayon=0.02, d=0, matiere="Toile", c=(0.95, 0.1, 0.3, 0)):
    q = np.asarray(points, float)
    l = np.linalg.norm(np.diff(q, axis=0), axis=1).sum()
    n = max(3, int(l / (0.10, 0.25, 0.5, 1.0)[d]) + 1)
    return balayage(m, courbe(q, n), rayon, "Bois" if matiere == "Toile" else matiere, cotes=(6, 5, 4, 3)[d], tuile=0.25, c=c,
                    relief=(lambda l, a: 1 + 0.13 * np.cos(3 * a - l * 60)) if d == 0 else None)


def gravats(v=0, d=0, rayon=0.9, n=14):
    """Éboulis au pied d'un mur : blocs tombés, poussière de carapace."""
    m, r = Maille(), alea("gravats", v)
    for i in range((n, n * 2 // 3, n // 3, 3)[d]):
        t = r.uniform(0.10, 0.42) * (1.0 if i > 3 else 1.5)
        q = r.normal(0, rayon * 0.42, 2).clip(-rayon, rayon)
        s = t * r.uniform(0.6, 1.1, 3) * (1, 1, 0.7)
        boite(m, s, r.choice(["Calcaire", "Calcaire", "Dalle"]), biseau=t * 0.16, d=d, r=r, ton=r.uniform(0.25, 0.75), creux=0.15,
              mat4=pose(q[0], q[1], s[2] * 0.36, r.uniform(0, 360), r.uniform(-24, 24), r.uniform(-24, 24)))
    return m
