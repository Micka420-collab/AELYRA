"""Passages : l'encadrement commun à toutes les portes, les vantaux qui bougent, et ce qui raccorde deux hauteurs de voûte."""
from __future__ import annotations

import numpy as np

from .formes import Maille, alea, appareil, balayage, bloc, boite, coupe_convexe, courbe, grille, os_long, pavage, plan, pose, tournage
from .kit import CASE, COULOIR, GABARIT, MONTEE_MAX, PIECE, RIVE, arche, berniques, carapace, collier, corde, lampe_seve, pierres, rivet, sabot, sommet

DEMI = 1.45                                # demi-largeur libre d'un passage : 2,90 m, trois personnes de front
NAISSANCE, FLECHE = 2.35, 1.20             # l'arc part à 2,35 m et culmine à 3,55 m
EPAIS = 0.55                               # l'encadrement entre dans le couloir de 55 cm
AVANT = 0.10


def arc_porte(t, e=0.0):
    """Point de l'arc pour t de 0 (pied gauche) à 1 (pied droit), écarté de e vers l'extérieur."""
    a = np.pi * (1 - np.asarray(t, float))
    c, s = np.cos(a), np.sin(a)
    f = lambda v: np.sign(v) * np.abs(v) ** (2 / 2.4)
    p = np.stack([(DEMI + e) * f(c), NAISSANCE + (FLECHE + e) * f(s)], -1)
    return p


def hauteur_porte(x, e=0.0):
    x = np.abs(np.asarray(x, float)) / (DEMI + e)
    return np.where(x < 1, NAISSANCE + (FLECHE + e) * (1 - np.minimum(x, 1) ** 2.4) ** (1 / 2.4), 0.0)


def encadrement(m, r, d, carte, epais, avant=AVANT, ext=0.44, dos=True):
    """Piédroits et claveaux : des pierres sur toute l'épaisseur du mur. `carte` : (x, z, h) avec h compté depuis le dos."""
    n = 11
    blocs = []
    for g in (-1, 1):
        z = -0.35
        for k, e in enumerate((0.75, 0.55, 0.62, 0.78)):
            a, b = sorted((g * DEMI, g * (DEMI + ext + (0.10 if k % 2 else 0))))
            blocs.append(np.array([(a, z), (b, z), (b, z + e), (a, z + e)]))
            z += e
    t = np.linspace(0, 1, n + 1)
    for k, (a, b) in enumerate(zip(t, t[1:])):
        e = ext + (0.16 if k == n // 2 else 0.05 * (k % 2))
        p = np.array([arc_porte(b), arc_porte(a), arc_porte(a, e), arc_porte(b, e)])
        blocs.append(p if _aire(p) > 0 else p[::-1])
    for k, p in enumerate(blocs):
        h = epais + avant + r.uniform(-0.02, 0.025) + (0.05 if k == len(blocs) - 1 - n // 2 else 0)
        bloc(m, p, carte, h, "Calcaire", r, fond=0.0, d=min(d, 1) if d < 3 else 2, joint=0.007, biseau=0.030, creux=0.05)
        if d < 2:                                          # l'intrados et l'extrados, sur toute l'épaisseur
            q = np.asarray(p)
            for i in range(len(q)):
                a, b = q[i], q[(i + 1) % len(q)]
                c = (a + b) / 2
                if abs(c[0]) < DEMI + 0.02 and c[1] < NAISSANCE + FLECHE + 0.02 or abs(abs(c[0]) - DEMI) < 0.02:
                    w = np.column_stack([np.vstack([a, b, b, a]), (0, 0, h - 0.03, h - 0.03)])
                    x = carte(w)
                    uv = np.array([(0, 0), (0, np.linalg.norm(b - a)), (h, np.linalg.norm(b - a)), (h, 0)]) / 2 + r.uniform(0, 1, 2)
                    t2 = np.array([(0, 1, 2), (0, 2, 3)])
                    f = np.cross(x[1] - x[0], x[2] - x[0])
                    vers = carte(np.array([[0, 1.5, h / 2]]))[0] - x.mean(0)
                    m.ajoute(x, t2 if f @ vers > 0 else t2[:, ::-1], uv, "Calcaire", c=np.tile((r.uniform(0.3, 0.7), 0.18, 0.2, 0), (4, 1)))
        if dos and d < 3:
            q = np.column_stack([p, np.zeros(len(p))])
            x = carte(q)
            t2 = [(0, i + 1, i) for i in range(1, len(p) - 1)]
            m.ajoute(x, t2, p / 2 + r.uniform(0, 1, 2), "Calcaire", c=np.tile((r.uniform(0.3, 0.7), 0.15, 0.1, 0), (len(p), 1)))


def _aire(p):
    x, y = np.asarray(p).T
    return (x * np.roll(y, -1) - np.roll(x, -1) * y).sum() / 2


def hors_arc(p, e=0.40):
    """Coupe une pierre rectangulaire contre l'arc : rend ce qui reste dehors, ou rien."""
    x0, z0, x1, z1 = p[:, 0].min(), p[:, 1].min(), p[:, 0].max(), p[:, 1].max()
    zm = (z0 + z1) / 2
    if zm < NAISSANCE:
        lim = DEMI + e
    elif zm < NAISSANCE + FLECHE + e:
        lim = (DEMI + e) * (1 - ((zm - NAISSANCE) / (FLECHE + e)) ** 2.4) ** (1 / 2.4)
    else:
        return [p]
    r = []
    if x0 < -lim - 0.10:
        r.append(coupe_convexe(p, 1, 0, -lim))
    if x1 > lim + 0.10:
        r.append(coupe_convexe(p, -1, 0, -lim))
    return [q for q in r if len(q) >= 3]


def chambranle(v=0, d=0, secret=False):
    """L'ouverture entre une pièce et un couloir. Deux défenses d'os l'encadrent, nouées de cuivre : la porte est une mâchoire apprivoisée.
    `secret` : ni défenses ni emblème, un vieil arc au ras du mur. Qui regarde bien le voit."""
    m, r = Maille(), alea("chambranle", v)
    zs, a = GABARIT[PIECE]
    haut, base = zs + a + 0.25, 4.05
    encadrement(m, r, d, plan((0, EPAIS, 0), w=(0, -1, 0)), EPAIS, avant=0.02 if secret else AVANT)
    # maçonnerie des deux côtés du passage
    for face, o, u, w, h in ((0, (0, 0, 0), (1, 0, 0), (0, -1, 0), base), (1, (0, EPAIS, 0), (-1, 0, 0), (0, 1, 0), sommet(COULOIR) + 0.35)):
        liste = [q for p in appareil(CASE, h + 0.35, 77 + v * 2 + face, assises=(0.34, 0.56), z0=-0.35) for q in hors_arc(p)]
        pierres(m, liste, r, d if face == 0 else min(3, d + 1), carte=plan(o, u, (0, 0, 1), w), dessus=0.25 if face == 0 else None)
    # au-dessus, côté pièce, la carapace reprend
    bas = base - 0.45
    fond = lambda q: np.column_stack([q[:, 0], 0.22 - q[:, 2], q[:, 1]])
    carapace(m, [p + (0, bas) for p in pavage(CASE, haut - bas, 7, r.integers(1 << 30))], fond, r, d, lueur=0.8)
    if d < 2:                                              # seuil usé
        boite(m, (2 * DEMI + 0.02, EPAIS + 0.30, 0.16), "Dalle", o=(0, EPAIS / 2 - 0.02, -0.072), biseau=0.02, d=d, r=r, ton=0.62, creux=0.1)
    else:
        grille(m, plan((0, EPAIS / 2, 0), v=(0, 1, 0), w=(0, 0, 1)), [-DEMI, DEMI], [-0.45, 0.45], "Dalle", h=0.008)
    if secret:
        return m
    # les défenses
    for g in (-1, 1):
        t = np.linspace(0.02, 0.5, 6) if g < 0 else np.linspace(0.98, 0.5, 6)
        p = arc_porte(t, 0.30)
        q = np.vstack([[(g * 1.80, -0.12, -0.45), (g * 1.86, -0.20, 0.5), (g * 1.80, -0.17, 1.6)], np.column_stack([p[:, 0], np.full(6, -0.19 - 0.03 * (g > 0)), p[:, 1]])])
        q = np.vstack([q, [(-g * 0.22, -0.21 - 0.05 * (g > 0), NAISSANCE + FLECHE + 0.52)]])
        os_long(m, q, 0.155, 0.060, r, d, cotes=10, haut=(0, -1, 0), tete=0.9)
        sabot(m, (g * 1.80, -0.12, 0), 0.235, d)
    noeud = Maille()
    collier(noeud, (0, 0, 0), 0.155, d, h=0.12)
    m.joint(noeud, pose(0, -0.20, NAISSANCE + FLECHE + 0.31, roulis=90))
    m.joint(anneau_rompu(0.235, d), pose(0, -0.40, NAISSANCE + FLECHE + 0.30))
    return m


def anneau_rompu(rayon=0.24, d=0, matiere="Cuivre"):
    """L'emblème du guet : un anneau ouvert, et trois lignes de marée qui ne le ferment pas. Face vers -Y."""
    m = Maille()
    n = (26, 16, 9, 6)[d]
    a = np.radians(np.linspace(118, 118 + 305, n))
    q = np.column_stack([rayon * np.cos(a), 0 * a, rayon * np.sin(a)])
    teinte = (0.6, 0.1, 0.7, float(matiere in ("Seve", "Braise")))       # la couleur de sommet A dit où la lumière couve
    balayage(m, q, np.column_stack([np.linspace(0.14, 0.20, n) * rayon, np.full(n, 0.11 * rayon)]), matiere, cotes=(8, 6, 4, 4)[d], haut=(0, -1, 0), c=teinte)
    if d < 2:
        for k, (z, l) in enumerate(((-0.30, 0.55), (-0.02, 0.62), (0.26, 0.40))):
            x = np.linspace(-l, l, 9 if d == 0 else 5) * rayon
            balayage(m, np.column_stack([x, 0 * x - 0.005, z * rayon + 0.055 * rayon * np.sin(x / rayon * 5 + k)]), 0.045 * rayon, matiere, cotes=5, c=teinte)
    return m


def tympan(d=0, v=0):
    """Retombée entre deux voûtes d'escalier de hauteurs différentes. z = 0 au sol de la voûte basse ; la face visible regarde -Y."""
    m, r = Maille(), alea("tympan", v)
    zs, a = GABARIT[COULOIR]
    haut = zs + a + MONTEE_MAX
    x = np.linspace(-RIVE, RIVE, 13)
    bas = zs + a * arche(x) - 0.10
    q = np.concatenate([np.column_stack([x, 0 * x + 0.03, bas]), np.column_stack([x, 0 * x + 0.03, 0 * x + haut])])
    t = [y for i in range(12) for y in ((i, i + 1, 14 + i), (i, 14 + i, 13 + i))]
    m.ajoute(q, t, q[:, (0, 2)] / 3.0, "Strate", c=np.tile((0.35, 0.5, 0, 0), (26, 1)))
    if d < 3:
        def garde(p):
            return p[:, 1].min() > zs - 0.1 and p[:, 1].mean() > (zs + a * arche(p[:, 0])).max() - 0.10
        pierres(m, [p + (0, zs) for p in appareil(CASE, haut - zs, 31 + v, assises=(0.36, 0.62), longueurs=(0.6, 1.5))], r, max(d, 1), garde=garde)
    return m


def pilier(long=False, d=0, v=0):
    """Angle intérieur d'un couloir qui tourne : un os debout, et le noyau de l'escalier quand il y en a un."""
    m, r = Maille(), alea("pilier", v)
    zs, _ = GABARIT[COULOIR]
    h = zs + (MONTEE_MAX if long else 0)
    os_long(m, [(0, 0, -0.6), (0.02, 0.015, h * 0.3), (-0.015, 0.02, h * 0.7), (0, 0, h + 0.35)], 0.29, 0.24, r, d, cotes=13, tete=0.7, haut=(1, 0, 0), plat=0.95)
    sabot(m, (0, 0, 0), 0.40, d)
    return m


# ---- vantaux : ce qui bouge. Origine au point fixe du mouvement ----------------------------------------------------------------
def battant(gauche=True, d=0):
    """Vantail de la porte à clé : planches de pont, ferrures de cuivre, moitié d'un anneau que la clé complète.
    Origine au gond, en bas ; le vantail s'étend vers +X. Fermé quand il est dans le plan du mur."""
    m, r = Maille(), alea("battant", gauche)
    l, g = DEMI - 0.012, 1 if gauche else -1
    n = 7
    bords = np.linspace(0.02, l, n + 1)
    for a, b in zip(bords, bords[1:]):
        x = (a + b) / 2
        h = float(min(hauteur_porte(-DEMI + a + 0.01), hauteur_porte(-DEMI + b - 0.005))) - 0.03 if a > 0.03 else float(hauteur_porte(-DEMI + b - 0.03)) - 0.10
        boite(m, (b - a - 0.008, 0.075, h), "Bois", o=(x, 0, h / 2 + 0.015), biseau=0.010, d=d, r=r, fil=2, ton=r.uniform(0.3, 0.7), creux=0.05)
    for k, z in enumerate((0.34, 1.32, 2.28)):
        q = np.array([(0.0, 0, z), (l * 0.5, 0, z + 0.015), (l - 0.10, 0, z)])
        for f in (-1, 1):
            boite(m, (l - 0.03, 0.022, 0.13), "Cuivre", o=(l / 2 + 0.01, f * 0.047, z), biseau=0.006, d=d, r=r, fil=0, ton=0.55)
            if d == 0:
                for x in np.linspace(0.12, l - 0.12, 6):
                    rivet(m, (x, f * 0.058, z), (0, f, 0), 0.024)
        balayage(m, [(0, 0, z - 0.11), (0, 0, z + 0.11)], 0.045, "Cuivre", cotes=8 if d < 2 else 5)
    # demi-anneau au bord de fermeture
    a = np.radians(np.linspace(97, 263, 14 if d < 2 else 7))
    for f in (-1, 1):
        q = np.column_stack([l + 0.40 * np.cos(a), 0 * a + f * 0.060, 1.32 + 0.40 * np.sin(a)])
        balayage(m, q, (0.052, 0.034)[0], "Cuivre", cotes=6 if d < 2 else 4, haut=(0, f, 0), c=(0.7, 0.1, 0.8, 0))
        if gauche and d < 2:
            tournage(un := Maille(), [(0.13, 0), (0.13, 0.03), (0.105, 0.045), (0.05, 0.045), (0.0, 0.030)], "Cuivre", cotes=14, c=(0.7, 0.1, 0.8, 0))
            m.joint(un, pose(l - 0.12, f * 0.045, 1.32, tangage=90 if f < 0 else -90))
    return m if gauche else m.deplacee(np.diag([-1.0, 1, 1, 1]))


def herse(d=0):
    """Herse des ancriers : des fers d'ancre pointés, liés de cuivre. Origine au seuil ; elle monte de 3,45 m."""
    m, r = Maille(), alea("herse")
    for x in np.linspace(-1.29, 1.29, 9):
        h = float(hauteur_porte(x)) + 0.32
        balayage(m, [(x, 0, 0.22), (x, 0, h)], np.array([0.034, 0.034]), "Fer", cotes=(8, 6, 4, 4)[d], dec=tuple(r.uniform(0, 1, 2)), c=(r.uniform(0.3, 0.7), 0.1, 0.4, 0))
        tournage(m, [(0.0, 0.0), (0.050, 0.11), (0.040, 0.19), (0.034, 0.24)], "Fer", cotes=(8, 6, 4, 4)[d], o=(x, 0, 0.01), vif=9, c=(0.5, 0.05, 0.8, 0))
    for z in (0.62, 1.42, 2.22, 2.98):
        l = min(DEMI - 0.03, float((DEMI) * (1 - max(0, (z - NAISSANCE) / FLECHE) ** 2.4) ** (1 / 2.4)) - 0.03 if z > NAISSANCE else DEMI)
        for f in (-1, 1):
            boite(m, (2 * l, 0.022, 0.085), "Cuivre", o=(0, f * 0.046, z), biseau=0.006, d=d, r=r, fil=0, ton=0.45)
        if d == 0:
            for x in np.linspace(-1.29, 1.29, 9):
                if abs(x) < l - 0.03:
                    rivet(m, (x, -0.057, z), (0, -1, 0), 0.026)
    return m


def maillon(l=0.26, e=0.030, d=0, etai=False, matiere="Fer", large=0.62, ton=0.5):
    """Un maillon de chaîne, debout le long de Z, centré. `etai` : la barre du milieu des grosses chaînes de marine."""
    m = Maille()
    n, k = ((26, 9), (16, 6), (10, 4), (8, 3))[d] if etai else ((12, 6), (8, 4), (6, 3), (4, 3))[d]
    ry, rx = l / 2 - e, l * large / 2 - e
    dr = max(ry - rx, 0.0)
    a = np.linspace(0, 2 * np.pi, n, endpoint=False)
    q = np.column_stack([rx * np.cos(a), 0 * a, np.sign(np.sin(a)) * dr + rx * np.sin(a)])
    q[np.abs(np.sin(a)) < 1e-9, 2] = 0
    balayage(m, q, e, matiere, cotes=k, ferme=True, haut=(0, 1, 0), tuile=1.0 if etai else 0.5, c=(ton, 0.12, 0.35, 0))
    if etai:
        x = np.linspace(-rx, rx, 7 if d < 2 else 3)
        balayage(m, np.column_stack([x, 0 * x, 0 * x]), e * (0.52 + 0.36 * np.abs(x / rx) ** 2.5), matiere, cotes=k, haut=(0, 0, 1), bouts=False, c=(ton, 0.3, 0.2, 0))
    return m


def chaine(n, l=0.26, e=0.030, d=0, haut=0.0, etai=False, balance=0.0, graine=0, matiere="Fer", large=0.62):
    """Chaîne de n maillons qui pend depuis z = haut ; un maillon sur deux est tourné d'un quart."""
    m, r = Maille(), alea("chaine", n, graine)
    pas = l - 2 * e * 1.04
    for i in range(n):
        z = haut - l / 2 - i * pas
        m.joint(maillon(l, e, d, etai, matiere, large, ton=r.uniform(0.3, 0.7)), pose(balance * np.sin(i * 0.35), 0, z, lacet=90 * (i % 2) + r.uniform(-9, 9), roulis=r.uniform(-3, 3)))
    return m


def rideau(d=0):
    """Porte scellée : un rideau de maillons noué par le sceau de la ronde. Il tombe quand les gardes sont relevés. Origine au seuil."""
    m = Maille()
    for i, x in enumerate(np.linspace(-1.26, 1.26, 7)):
        h = float(hauteur_porte(x))
        l = 0.36
        n = int((h + 0.05) / (l - 0.071)) + 1
        m.joint(chaine(n, l, 0.034, max(d, 1), haut=h + 0.10, balance=0.012, graine=i), pose(x, 0, 0))
    for z, k in ((1.95, 1.0), (0.85, 1.0)):                  # deux chaînes en travers
        x = np.linspace(-1.42, 1.42, 11)
        for i in range(10):
            t = np.array([(x[i] + x[i + 1]) / 2, -0.03, z - 0.16 * np.cos((x[i] + x[i + 1]) / 2 / 1.42 * np.pi / 2)])
            p = np.degrees(np.arctan2(0.16 * np.sin(t[0] / 1.42 * np.pi / 2) * np.pi / 2 / 1.42, 1))
            m.joint(maillon(0.33, 0.032, max(d, 1), large=0.55), pose(*t, roulis=90 - p) @ pose(lacet=90 * (i % 2)))
    sceau = Maille()
    tournage(sceau, [(0.335, -0.03), (0.335, 0.03), (0.30, 0.07), (0.23, 0.07), (0.20, 0.05), (0.0, 0.05)], "Cuivre", cotes=(24, 14, 9, 6)[d], c=(0.4, 0.2, 0.6, 0))
    m.joint(sceau, pose(0, -0.06, 1.40, tangage=90))
    m.joint(anneau_rompu(0.155, d, "Braise"), pose(0, -0.125, 1.40))
    return m
