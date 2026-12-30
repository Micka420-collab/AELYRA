"""Chaîne d'ancre, cordages, lanterne éteinte, anneaux ouverts, tabard brûlé, braises et lame d'ancrier."""
from __future__ import annotations

import math

import numpy as np

from .bruits import craquelures, cretes, fbm, lisse
from .garde_armure import COEUR, RT, sections_cuirasse
from .garde_casque import bord_arriere
from .garde_corps import YEUX, relief_cendre
from .maillage import (Contour, Maillage, Surface, SurfaceGrille, courbe, interpole, reechantillonne, tube_uv, unitaire)
from .organiques import Organique
from .pieces import Miroir, Plaque
from .reliefs import Fissure, entailles, ligne_brisee, tole_battue
from .surfaces import tronc, virole

GRAINE = 15000


def objet(nom, matiere, fin, bas, relief=None, os=None, **kw) -> Organique:
    """Pièce rigide décrite par deux maillages (v, t, uv) : fin et léger."""
    v, t, uv = bas
    p = Organique(nom, matiere, Maillage(fin[0], fin[1]), v, t, uv[t], relief, None, **kw)
    p.rigide = os
    return p


def joint(*morceaux):
    """Réunit plusieurs (v, t, uv) en rangeant les UV côte à côte."""
    v, t, uv, b, y = [], [], [], 0, 0.0
    for a, f, u in morceaux:
        u = u - u.min(0)
        v.append(a); t.append(f + b); uv.append(u + [0, y])
        b += len(a); y += u[:, 1].max() + 0.6
    return np.concatenate(v), np.concatenate(t), np.concatenate(uv)


def deplace(m, r, o):
    return m[0] @ np.asarray(r).T + np.asarray(o), m[1], m[2]


def relief_ferraille(graine, force=1.0):
    def f(p, n, att):
        piq = np.clip(cretes(p, 0.55, 4, graine), -1, 1)
        h = force * (0.030 * piq + 0.035 * fbm(p, 1.7, 3, graine + 1))
        return h, {"piqure": lisse(piq, 0.35, -0.35)}
    return f


def relief_corde(pas=1.5, rayon=0.75, graine=0):
    """Corde à trois torons : le relief suit l'abscisse et le tour portés par la version fine."""
    def f(p, n, att):
        a = att["tour"] * 3 + att["long"] * 2 * np.pi * 3 / (pas * 3)
        toron = np.abs(np.sin(a / 2))
        fil = 0.5 + 0.5 * np.sin(att["tour"] * 3 * 5 - att["long"] * 16)
        h = 0.26 * rayon * (toron ** 0.6 - 0.8) + 0.018 * fil
        return h, {"toron": toron, "fil": fil}
    return f


def corde(nom, chemin, rayon, os, cotes=6, pas_bas=3.0, jeu="armure", rayon_bout=None, graine=0) -> Organique:
    c = courbe(chemin, 0.25, ferme=False)
    cb = reechantillonne(courbe(chemin, 0.25, ferme=False), pas_bas, ferme=False)
    fin_r = lambda k: rayon * (1 + 0 * k) if rayon_bout is None else np.interp(k, [0, 0.86, 1], [rayon, rayon, rayon_bout])
    a = tube_uv(c, fin_r(np.linspace(0, 1, len(c))), 36, haut0=(0, 1, 0.1))
    b = tube_uv(cb, fin_r(np.linspace(0, 1, len(cb))), cotes, haut0=(0, 1, 0.1))
    p = objet(nom, "corde", a, b, relief_corde(1.5 * rayon / 0.75, rayon, graine), os, jeu=jeu, densite=1.0)
    p.haute.att["long"] = a[2][:, 0]
    p.haute.att["tour"] = a[2][:, 1] / rayon
    return p


# ---- chaîne d'ancre à étai -------------------------------------------------------------------------------
LONG, LARG, FIL = 7.4, 4.9, 0.70


def maillon(cotes, arcs, droit, etai):
    r = LARG / 2 - FIL
    d = LONG / 2 - LARG / 2
    pts = []
    for k in range(arcs):
        a = -math.pi / 2 + math.pi * k / (arcs - 1)
        pts.append((d + r * math.cos(a), r * math.sin(a), 0))
    for k in range(1, droit):
        pts.append((d - 2 * d * k / droit, r, 0))
    for k in range(arcs):
        a = math.pi / 2 + math.pi * k / (arcs - 1)
        pts.append((-d + r * math.cos(a), r * math.sin(a), 0))
    for k in range(1, droit):
        pts.append((-d + 2 * d * k / droit, -r, 0))
    m = [tube_uv(np.array(pts), FIL, cotes, boucle=True)]
    if etai > 4:
        e, q = np.array([(0, -r, 0), (0, -0.5, 0), (0, 0.5, 0), (0, r, 0)]), np.array([0.62, 0.40, 0.40, 0.62])
    else:                                  # de loin, l'étai n'est qu'une barre
        e, q = np.array([(0, -r, 0), (0, r, 0)]), np.array([0.52, 0.52])
    m.append(tube_uv(e, q * FIL / 0.7, etai, haut0=(1, 0, 0), bouts=False))
    return joint(*m)


class Chaine(Organique):
    """Un maillon dessiné une fois ; toutes les copies partagent la même place dans la texture."""

    def __init__(self, poses, poids):
        fin, bas = maillon(28, 25, 9, 24), maillon(4, 4, 1, 3)
        super().__init__("chaine", "fer_chaine", Maillage(fin[0], fin[1]), bas[0], bas[1], bas[2][bas[1]],
                         relief_ferraille(GRAINE, 1.4), None, jeu="armure", densite=1.15)
        self.poses, self.poids_poses = poses, poids

    def dense(self, pas=0.0):
        from .maillage import fusionne
        m = super().dense()
        r = []
        for rot, o in self.poses:
            c = m.copie()
            c.v = c.v @ rot.T + o
            r.append(c)
        return fusionne(r)


def chemin_chaine(ombre) -> np.ndarray:
    """Baudrier : épaule droite, plastron en biais, anneau de la hanche gauche, dos, épaule droite.

    `ombre` : Tireur chargé des pièces à contourner (cuirasse, gambison, ceinture).
    """
    # (angle autour du tronc en degrés, hauteur) ; 0 devant, + vers sa gauche
    devant = [(-52, 149.5), (-40, 144.5), (-26, 138.5), (-9, 129.5), (12, 118.5), (34, 109.5), (58, 103.5), (80, 100.0)]
    dos = [(108, 100.5), (130, 105.0), (152, 114.0), (174, 125.0), (194, 135.0), (212, 143.5), (232, 149.5)]
    pts = []
    for a, z in devant + dos:
        b = math.radians(a)
        d = np.array([math.sin(b), -math.cos(b), 0.0])
        c = np.array([0, -1.2 if z < 140 else 0.4, z])
        k, _, loin = ombre.tire((c + d * 45)[None], -d[None], 45.0)
        r = 45 - loin[0] if k[0] >= 0 else 14
        pts.append(c + d * (r + 1.25))
    # passage par-dessus l'épaule, posé sur le gambison
    for x, y in ((-12.6, 4.6), (-13.0, 0.6), (-12.6, -3.6)):
        k, _, loin = ombre.tire(np.array([[x, y, 185.0]]), np.array([[0, 0, -1.0]]), 60.0)
        pts.append(np.array([x, y, 185 - loin[0] + 1.35]))
    p = courbe(np.array(pts), 0.2)
    # lissage puis nouvel appui : la chaîne pend droite entre deux points de contact
    for _ in range(60):
        p = 0.5 * p + 0.25 * (np.roll(p, 1, 0) + np.roll(p, -1, 0))
    return p


def chaine(ombre, poids_en) -> Chaine:
    p = chemin_chaine(ombre)
    l = np.linalg.norm(np.diff(np.concatenate([p, p[:1]]), axis=0), axis=1).sum()
    pas = LONG - 2 * FIL * 2 + 0.18
    n = int(round(l / pas))
    q = reechantillonne(p, l / n)[:n]
    tg = unitaire(np.roll(q, -1, 0) - np.roll(q, 1, 0))
    axe = np.array([0, 0.2, 0]) + q * [0, 0, 1]
    dehors = unitaire(q - axe)
    dessus = q[:, 2] > 150.5
    dehors[dessus] = unitaire(dehors[dessus] * 0.3 + [0, 0, 1.0])
    rng = np.random.default_rng(GRAINE)
    poses = []
    for i in range(n):
        x = tg[i]
        z = unitaire(dehors[i] - (dehors[i] @ x) * x)
        a = math.radians((38 if i % 2 else -48) + rng.normal(0, 7))
        z2 = math.cos(a) * z + math.sin(a) * np.cross(x, z)
        y = np.cross(z2, x)
        poses.append((np.column_stack([x, y, z2]), q[i] - 0.15 * dehors[i]))
    return Chaine(poses, [poids_en(o) for _, o in poses])


# ---- anneaux, boucle, lanterne, lime -----------------------------------------------------------------------
def anneau_ouvert(rayon, fil, ouverture, cap, cotes, segs, renfle=1.0):
    """Anneau interrompu, signature d'Oréa. `cap` : direction de l'ouverture (radians)."""
    a = np.linspace(cap + ouverture / 2, cap + 2 * math.pi - ouverture / 2, segs)
    c = np.column_stack([rayon * np.cos(a), rayon * np.sin(a), np.zeros(segs)])
    t = np.linspace(-1, 1, segs)
    r = fil * (0.72 + 0.28 * np.cos(t * math.pi / 2) * renfle + 0.42 * np.exp(-((np.abs(t) - 0.97) / 0.06) ** 2))
    return tube_uv(c, r, cotes, haut0=(0, 0, 1))


def repere(x, z):
    z = unitaire(z)
    x = unitaire(np.asarray(x, float) - (np.asarray(x, float) @ z) * z)
    return np.column_stack([x, np.cross(z, x), z])


def anneaux(chemin) -> list[Organique]:
    """Grand anneau de hanche où se rejoignent les deux bouts de la chaîne, et boucle de ceinture."""
    r = []
    i = int(np.argmax(chemin[:, 0] - 0.6 * np.abs(chemin[:, 1] + 1)))
    o = chemin[i] + np.array([0.6, 0, -0.6])
    m = repere([0, -1, 0.05], [1.0, -0.15, 0.10])
    f, b = anneau_ouvert(4.7, 0.85, 0.75, -1.15, 26, 130), anneau_ouvert(4.7, 0.85, 0.75, -1.15, 5, 13)
    r.append(objet("anneau_hanche", "cuivre", deplace(f, m, o), deplace(b, m, o), relief_ferraille(GRAINE + 5), "pelvis", jeu="armure"))
    z = 101.8
    s = tronc(lambda h: sections_cuirasse(h, 1.75), RT)
    c = s.P(np.array([0.0]), np.array([z]))[0]
    m = repere([1, 0, 0], [0, -1.0, 0.03])
    def boucle(cotes, segs, cb):
        a = anneau_ouvert(4.35, 0.62, 0.62, 0.95, cotes, segs)
        barre = tube_uv(np.array([(-4.4, -0.2, 0.05), (-1.5, 0.1, 0.55), (1.5, 0.15, 0.62), (4.9, -0.1, 0.35)]), np.array([0.34, 0.42, 0.40, 0.22]), cb, haut0=(0, 0, 1))
        return joint(a, barre)
    r.append(objet("boucle", "cuivre", deplace(boucle(24, 120, 20), m, c), deplace(boucle(5, 12, 4), m, c), relief_ferraille(GRAINE + 6), "pelvis",
                   jeu="armure", densite=1.2))
    return r


def lanterne(sq) -> Organique:
    """Lanterne de mémoire éteinte, vitre crevée, pendue à la hanche droite."""
    def corps(cotes, fin):
        pas = cotes
        morceaux = []
        def tour(profil):
            c = np.array([(0, 0, z) for z, _ in profil])
            return tube_uv(c, np.array([r for _, r in profil]), pas, haut0=(1, 0, 0), bouts=True)
        toit = [(0.0, 3.75), (0.35, 3.85), (0.5, 3.3), (1.6, 2.5), (2.7, 1.2), (3.1, 0.55), (3.6, 0.5)]
        socle = [(-9.4, 1.6), (-9.0, 2.9), (-8.3, 3.25), (-7.9, 3.2), (-7.6, 2.7)]
        verre = [(-7.7, 2.35), (-5.6, 2.75), (-3.4, 2.75), (-1.2, 2.45), (0.1, 2.3)]
        if fin:
            f = lambda q: [tuple(x) for x in reechantillonne(np.array(q), 0.12, ferme=False)]
            toit, socle, verre = f(toit), f(socle), f(verre)
        morceaux += [tour(toit), tour(socle), tour(verre)]
        for k in range(4):
            a = math.pi / 4 + k * math.pi / 2
            x, y = 3.0 * math.cos(a), 3.0 * math.sin(a)
            n = 24 if fin else 2
            z = np.linspace(-8.0, 0.2, n)
            b = 1 + 0.12 * np.sin((z + 8) / 8.2 * math.pi)
            morceaux.append(tube_uv(np.column_stack([x * b, y * b, z]), 0.30, 12 if fin else 4, haut0=(math.cos(a), math.sin(a), 0), bouts=False))
        g = anneau_ouvert(1.15, 0.26, 0.5, 0.4, 14 if fin else 4, 40 if fin else 8)
        morceaux.append(deplace(g, repere([1, 0, 0], [0, 1, 0]), (0, 0, 4.6)))
        return joint(*morceaux)
    o = np.array([-20.6, -3.4, 93.2])
    m = repere([1, 0, 0.10], [0.10, 0.05, 1])

    def relief(p, n, att):
        q = (p - o) @ m
        h, k = relief_ferraille(GRAINE + 9, 1.2)(p, n, att)
        phi = np.arctan2(q[:, 1], q[:, 0])
        toit = lisse(q[:, 2], 0.3, 0.6) * lisse(q[:, 2], 3.2, 2.6)
        h = h + 0.16 * (np.abs(np.cos(7 * phi)) ** 0.6 - 0.5) * toit
        r = np.hypot(q[:, 0], q[:, 1])
        verre = lisse(r, 2.95, 2.8) * lisse(q[:, 2], -7.55, -7.3) * lisse(q[:, 2], 0.0, -0.2)
        d, _ = craquelures(p, 2.6, GRAINE + 10, 0.1)
        k["verre"], k["fele"] = verre, verre * lisse(d, 0.07, 0.02)
        return h * (1 - 0.9 * verre) - 0.03 * k["fele"], k
    return objet("lanterne", "lanterne", deplace(corps(48, True), m, o), deplace(corps(6, False), m, o), relief, "pelvis", jeu="armure", densite=1.1)


def lime(sq) -> Organique:
    """Lime à rouille des ancriers, glissée dans la ceinture, au dos."""
    def forme(fin):
        n = 60 if fin else 2
        x = np.linspace(-15, 9, n)
        lame = tube_uv(np.column_stack([x, 0 * x, 0 * x]), np.column_stack([np.interp(x, [-15, -13, 9], [0.7, 1.35, 1.35]), np.full(n, 0.36)]),
                       28 if fin else 4, haut0=(0, 1, 0), section=None if fin else np.array([(1, 1), (-1, 1), (-1, -1), (1, -1)]) * 0.95)
        x = np.linspace(9, 18, 40 if fin else 4)
        man = tube_uv(np.column_stack([x, 0 * x, 0 * x]), np.interp(x, [9, 10, 13.5, 17, 18], [0.75, 1.15, 1.3, 1.2, 0.7]), 28 if fin else 6, haut0=(0, 1, 0))
        return joint(lame, man)
    s = tronc(lambda h: sections_cuirasse(h, 1.9), RT)
    c = s.P(np.array([-math.radians(146) * RT]), np.array([103.0]))[0]
    n = unitaire(np.array([c[0], c[1] + 2.5, 0]))
    ax = unitaire(np.cross(n, [0, 0, 1.0]) * 0.42 + np.array([0, 0, 0.9]))
    m = repere(ax, n)
    o = c + 0.2 * n

    def relief(p, nn, att):
        q = (p - o) @ m
        met = lisse(q[:, 0], 9.0, 8.8)
        a = np.abs(((q[:, 0] + q[:, 1]) / 0.26) % 1 - 0.5) + np.abs(((q[:, 0] - q[:, 1]) / 0.26) % 1 - 0.5)
        h = met * (0.05 * a) + (1 - met) * 0.03 * cretes(p * [1, 1, 0.3], 0.5, 3, 5)
        return h, {"metal": met, "piqure": lisse(fbm(p, 1.6, 3, 8), 0.0, 0.4)}
    return objet("lime", "lime", deplace(forme(True), m, o), deplace(forme(False), m, o), relief, "pelvis", jeu="armure", densite=0.9)


def ligne_de_vie(surface_casque) -> list[Organique]:
    """Anneau au sommet du casque et bout de corde tranchée : la ligne de vie de l'ancrier."""
    s = surface_casque
    top = s.P(np.array([0.0]), np.array([0.6]))[0]
    m = repere([0, 1, 0], [1, 0, 0])
    a = lambda c, n: joint(deplace(anneau_ouvert(1.75, 0.42, 0.55, 0.8, c, n), m, top + [0, 0, 1.75]),
                           tube_uv(np.array([top - [0, 0, 0.6], top + [0, 0, 0.25], top + [0, 0, 0.75]]), np.array([1.35, 1.05, 0.45]), 28 if c > 8 else 6, haut0=(1, 0, 0)))
    r = [objet("anneau_casque", "cuivre", a(20, 90), a(4, 9), relief_ferraille(GRAINE + 12), "head", jeu="casque", densite=1.0)]
    l = bord_arriere()
    y = np.array([0.05, 0.20, 0.38, 0.56, 0.74, 0.90, 0.985]) * l
    p, _, _, n = s.repere(np.array([0.3, 1.2, 1.8, 1.6, 1.1, 0.8, 0.7]), y)
    pts = [top + [0, 0.3, 2.9], top + [0.2, 1.6, 2.6]] + [a_ + (1.05 if k > 4 else 0.85) * b for k, (a_, b) in enumerate(zip(p, n))][1:]
    # par-dessus le bord, puis dans le vide
    fin = pts[-1]
    pts += [fin + [0.15, 1.5, -0.6], fin + [0.4, 2.1, -3.2], fin + [0.7, 1.7, -8.0], fin + [0.2, 1.3, -13.0]]
    r.append(corde("ligne_de_vie", np.array(pts), 0.70, "head", cotes=5, pas_bas=3.6, jeu="casque", rayon_bout=1.05, graine=31))
    return r


def cordages(sq) -> list[Plaque]:
    """Tours de corde sur le tibia droit, à la place de la jambière perdue, et au poignet droit."""
    r = []

    def bande(nom, o, b, devant, rayon, rm, v0, v1, graine, os, jeu, tours, pas_int=4.2):
        s = virole(rayon, o, b, devant, rm)
        u1 = math.pi * rm - 0.01
        us = np.linspace(-u1, u1, 80)
        q = np.concatenate([np.column_stack([us, v0 + 0.25 * np.sin(us / rm * 2 + graine)]), np.column_stack([us[::-1], v1 + 0.3 * np.sin(us[::-1] / rm + graine)])])
        c = Contour(q)
        rc = (v1 - v0) / tours / 2

        def rel(u, v, d, s_, p):
            w = (v - v0) / (2 * rc) + 0.10 * np.sin(u / rm * 2 + graine) + u / (2 * math.pi * rm)
            k = np.floor(w)
            x = (w - k - 0.5) * 2
            dome = np.sqrt(np.maximum(1 - x ** 2, 0))
            a = np.arcsin(np.clip(x, -1, 1)) * 1.5 + (u + 2.7 * k) * 2 * math.pi / (rc * 7.4)
            toron = np.abs(np.sin(a))
            h = rc * (0.85 * dome - 0.45) + 0.16 * rc * (toron ** 0.6 - 0.7) + 0.02 * np.sin(a * 9)
            return h, {"toron": toron * dome, "fil": 0.5 + 0.5 * np.sin(a * 9), "entre": 1 - dome}
        return Plaque(nom, s, c, "corde", rel, epaisseur=0.7, arrondi=0.3, pas_bord=pas_int, pas_int=pas_int, tol_bord=0.3, levre=0.0, jeu=jeu)

    gen, che = sq["calf_r"], sq["foot_r"]
    ray = lambda phi, v: interpole(v, [(8, 7.6), (16, 7.25), (22, 6.6), (30, 5.7), (38, 5.3)]) + 0.1 * np.cos(phi)
    r.append(bande("cordage_haut", gen, che, (0, -1, 0), ray, 6.8, 13.6, 21.4, 1, "calf_r", "armure", 5))
    r.append(bande("cordage_bas", gen, che, (0, -1, 0), ray, 5.8, 25.0, 31.4, 4, "calf_r", "armure", 4))
    cou, mai = sq["lowerarm_r"], sq["hand_r"]
    ray2 = lambda phi, v: interpole(v, [(14, 4.35), (20, 3.55), (25, 3.25), (28, 3.4)]) * (1 + 0.10 * np.cos(2 * phi))
    r.append(bande("cordage_poignet", cou, mai, (-0.6, 0.4, 0.6), ray2, 3.6, 18.6, 25.2, 7, "lowerarm_r", "armure", 5, 3.4))
    return r


def sangle_epaule() -> Plaque:
    """Bretelle de cuir qui relie dos et plastron sur l'épaule droite, sous la chaîne."""
    pts = np.array([(-10.4, -10.6, 144.0), (-10.9, -8.6, 147.4), (-11.2, -5.0, 150.6), (-11.4, 0.6, 152.2), (-11.2, 6.0, 151.2), (-10.8, 9.6, 148.0), (-10.4, 11.6, 143.6)])
    c = courbe(pts, 0.4, ferme=False)
    t = unitaire(np.gradient(c, axis=0))
    lat = unitaire(np.array([-1.0, 0, -0.42]) - (t @ np.array([-1.0, 0, -0.42]))[:, None] * t)
    us = np.linspace(-3.2, 3.2, 17)
    g = c[None] + us[:, None, None] * lat[None]
    s = SurfaceGrille(g, us[0], 0.0, us[1] - us[0], 0.4)
    _, _, _, n = s.repere(np.array([0.0]), np.array([len(c) * 0.2]))
    if n[0, 2] < 0:
        s.signe = -1.0
    l = 0.4 * (len(c) - 1)
    cont = Contour(courbe([(-2.1, 0.2), (2.1, 0.2), (2.15, l / 2), (2.1, l - 0.2), (-2.1, l - 0.2), (-2.15, l / 2)], 0.2, tension=0.2))

    def rel(u, v, d, s_, p):
        cou = np.exp(-((d - 0.42) / 0.06) ** 2)
        rides = cretes(p, 0.9, 4, 61)
        return 0.03 * rides - 0.05 * cou + 0.05 * cou * (np.mod(s_, 0.6) < 0.38), {"rides": rides, "couture": cou}
    return Plaque("sangle", s, cont, "cuir", rel, epaisseur=0.38, arrondi=0.14, pas_bord=4, pas_int=5, levre=0.0, jeu="armure", densite=0.9)


# ---- braises ------------------------------------------------------------------------------------------------
def coeur() -> Plaque:
    """Poitrine calcinée derrière la brèche du plastron."""
    s = tronc(lambda z: sections_cuirasse(z, -1.55), RT)
    a = np.linspace(0, 2 * np.pi, 40, endpoint=False)
    c = Contour(np.column_stack([COEUR[0] + 7.6 * np.cos(a), COEUR[1] + 9.0 * np.sin(a)]))
    chaud = lambda p: np.clip(1.25 * np.exp(-((p[:, 0] - 6.6) ** 2 + ((p[:, 2] - 131.5) * 0.72) ** 2) / 30.0) + 0.25, 0, 1.2)
    base = relief_cendre(chaud, 2.2, GRAINE + 60, 0.62)

    def rel(u, v, d, s_, p):
        h, m = base(p, None, {})
        r = np.hypot(u - COEUR[0], (v - COEUR[1]) * 0.8)
        m["fournaise"] = np.exp(-(r / 3.6) ** 2)
        return h + 0.7 * np.exp(-(r / 4.0) ** 2) - 0.4, m
    return Plaque("coeur", s, c, "cendre", rel, epaisseur=0.2, arrondi=0.05, pas_bord=4.5, pas_int=4.0, tol_bord=0.5, levre=0.0, jeu="corps", densite=1.35)


def yeux() -> list:
    r = []
    for k, o in enumerate(YEUX[:1]):
        c = o + np.array([0, -0.05, 0])

        def globe(n, m, c=c):
            a = np.linspace(0, 2 * np.pi, n + 1)
            b = np.linspace(0.02, 1.25, m)
            aa, bb = np.meshgrid(a, b, indexing="ij")
            p = c + 1.28 * np.stack([np.sin(bb) * np.cos(aa), -np.cos(bb), np.sin(bb) * np.sin(aa)], -1)
            i = np.arange((n + 1) * m).reshape(n + 1, m)
            q = np.stack([i[:-1, :-1], i[1:, :-1], i[1:, 1:], i[:-1, 1:]], -1).reshape(-1, 4)
            t = np.concatenate([q[:, [0, 1, 2]], q[:, [0, 2, 3]]])
            v = p.reshape(-1, 3)
            if (np.cross(v[t[:, 1]] - v[t[:, 0]], v[t[:, 2]] - v[t[:, 0]]) * (v[t].mean(1) - c)).sum() < 0:
                t = t[:, ::-1]
            uv = np.stack([bb * np.cos(aa), bb * np.sin(aa)], -1).reshape(-1, 2) * 1.28
            return v, t, uv
        def relief(p, n, att, c=c):
            r_ = np.hypot(p[:, 0] - c[0], p[:, 2] - c[2])
            d, _ = craquelures(p, 0.42, GRAINE + 70, 0.3)
            return 0.05 * lisse(d, 0.0, 0.2), {"oeil": np.exp(-(r_ / 0.62) ** 2), "croute": lisse(d, 0.05, 0.22) * lisse(r_, 0.25, 0.95)}
        r.append(objet("oeil_l", "oeil", globe(48, 24), globe(8, 3), relief, "head", jeu="corps", densite=2.0))
    return r + [Miroir("oeil_r", r[0], (0, 0, 0), (1, 0, 0))]


# ---- lame d'ancrier --------------------------------------------------------------------------------------------
def arme(prise) -> list:
    """Coutelas forgé dans une patte d'ancre : dos barbelé, plat fendu par la braise.

    Repère de l'arme : x le long de la lame, y vers le tranchant, z à plat.
    """
    x_ = prise["axe"]
    # le tranchant regarde vers l'avant des doigts, là où part le coup
    y_ = unitaire(prise["doigts"] - (prise["doigts"] @ x_) * x_)
    z_ = np.cross(x_, y_)
    m = np.column_stack([x_, y_, z_])
    o = prise["centre"]
    os = "hand_r"
    contour = [(12.2, 2.3), (24, 2.5), (38, 3.1), (52, 4.5), (63, 6.7), (72, 8.3), (81, 7.7), (89, 4.6), (96.5, -1.2), (99.0, -4.0),
               (92.5, -4.3), (85.5, -5.0), (78.5, -7.6), (70.2, -11.6), (72.6, -7.2), (73.4, -4.2), (68, -3.1), (54, -2.6), (38, -2.35), (24, -2.2), (12.2, -2.1)]
    vifs = {(99.0, -4.0), (70.2, -11.6)}
    dense = []
    n = len(contour)
    c = np.array(contour, float)
    # courbe douce entre les angles vifs (pointe et barbe)
    rang = [i for i, p in enumerate(contour) if p in vifs]
    tours = [rang[0], rang[1], rang[0] + n]
    for a, b in ((tours[0], tours[1]), (tours[1], tours[2])):
        idx = [i % n for i in range(a, b + 1)]
        dense.append(courbe(c[idx], 0.12, ferme=False)[:-1])
    b = np.concatenate(dense)
    s_ = np.arange(len(b)) * 0.12
    rec = 0.05 + 0.05 * fbm(np.column_stack([b, 0 * s_]), 1.6, 3, GRAINE + 80)
    for pos in (0.13, 0.55, 0.62, 0.71, 0.83):
        e = np.abs(s_ / s_[-1] - pos) * s_[-1]
        rec = rec + 0.42 * np.clip(1 - (e / 0.55) ** 1.4, 0, 1)
    tg = unitaire(np.roll(b, -2, 0) - np.roll(b, 2, 0))
    nr = np.column_stack([-tg[:, 1], tg[:, 0]])
    if 0.5 * np.sum(b[:, 0] * np.roll(b[:, 1], -1) - np.roll(b[:, 0], -1) * b[:, 1]) < 0:
        nr = -nr
    k = Contour(b + nr * rec[:, None])
    fente = Fissure([(ligne_brisee((30, 0.2), (58, 0.6), 2.0, 0.28, 21), 0.05, 0.22), (ligne_brisee((58, 0.6), (84, 0.8), 1.8, 0.38, 22), 0.24, 0.06),
                     (ligne_brisee((66, 1.0), (74, 5.0), 1.4, 0.35, 23), 0.10, 0.01), (ligne_brisee((72, 0.6), (75.5, -5.0), 1.3, 0.35, 24), 0.10, 0.01),
                     (ligne_brisee((50, 0.5), (55, 3.0), 1.2, 0.3, 25), 0.06, 0.01)])

    def macro(u, v, d):
        fil = lisse(v, -1.2, 0.8) * lisse(u, 12.5, 20)              # 1 côté tranchant
        biseau = 2.5 * fil + 0.45 * (1 - fil)
        ep = 0.50 - 0.16 * lisse(u, 20, 90)
        return ep * np.clip(d / biseau, 0, 1) ** 0.85

    def relief(u, v, d, s, p):
        h = tole_battue(np.column_stack([u, v, 0 * u]), 0.9, GRAINE + 81)
        df, _, _ = fente.distance(u, v)
        df = df + 0.04 * fbm(np.column_stack([u, v]), 0.6, 3, GRAINE + 82)
        dans = lisse(df, 0.03, -0.05)
        gorge = np.exp(-((v - 0.2) / 1.1) ** 2) * lisse(u, 18, 26) * lisse(u, 66, 54)
        h = h - 0.10 * gorge - 0.20 * dans + 0.05 * np.exp(-(np.maximum(df, 0) / 0.25) ** 2) * (1 - dans)
        q = d + 0.35 * fbm(np.column_stack([u, v]), 2.0, 3, GRAINE + 83)
        str_ = 0.0
        for a in (2.9, 3.7):
            str_ = str_ + 0.05 * lisse(q - a, 0, 0.05)
        he, me = entailles(u, v, k.boite, 40, GRAINE + 84, (0.8, 5.0), (0.02, 0.07))
        fil = lisse(v, -1.2, 0.8) * lisse(u, 12.5, 20)
        return h + str_ + he, {"fissure": dans, "pres_fissure": np.exp(-(np.maximum(df, 0) / 0.8) ** 2), "chaleur": np.full(len(u), 0.8), "entaille": me,
                               "fil": fil * lisse(d, 2.4, 0.3), "strate": lisse(q, 2.5, 3.8), "bord_strate": 0 * u}
    r = []
    lame = Plaque("lame_a", Surface(lambda u, v: o + np.stack([u, v, 0 * u], -1) @ m.T), k, "fer_lame", relief, epaisseur=0.0, arrondi=0.001,
                  macro=macro, pas_bord=7.0, pas_int=4.6, tol_bord=0.12, levre=0.0, revers="aucun", jeu="armure", densite=1.1)
    r += [lame, Miroir("lame_b", lame, o, z_)]

    def garde(cotes, segs, cb):
        g = tube_uv(np.array([(12.0, -6.6, 0), (11.7, -5.0, 0), (11.2, -2.0, 0), (11.2, 1.5, 0), (11.8, 4.2, 0), (13.2, 6.2, 0), (15.0, 6.9, 0)]) if cb < 9 else
                    courbe(np.array([(12.0, -6.6, 0), (11.7, -5.0, 0), (11.2, -2.0, 0), (11.2, 1.5, 0), (11.8, 4.2, 0), (13.2, 6.2, 0), (15.0, 6.9, 0)]), 0.2, ferme=False),
                    0.85 if cb < 9 else 0.85, cb, haut0=(0, 0, 1))
        pommeau = deplace(anneau_ouvert(2.1, 0.62, 0.7, 2.6, cotes, segs), np.eye(3), (-11.6, 0, 0))
        virole_ = tube_uv(np.array([(9.4, 0, 0), (10.2, 0, 0), (12.6, 0, 0)]), np.array([(1.35, 1.75), (1.5, 1.95), (1.0, 2.2)])[:, ::1] * [0.72, 1.0], cb + 2, haut0=(0, 0, 1))
        return joint(g, pommeau, virole_)
    r.append(objet("garde_arme", "cuivre", deplace(garde(22, 90, 24), m, o), deplace(garde(4, 9, 5), m, o), relief_ferraille(GRAINE + 86, 1.2), os, jeu="armure"))
    po = np.array([(-9.6, 0, 0), (-5, 0, 0), (0, 0, 0), (5, 0, 0), (9.6, 0, 0)])
    pf = np.column_stack([np.linspace(-9.6, 9.6, 90), np.zeros(90), np.zeros(90)])
    a, b_ = tube_uv(pf, 1.36, 40, haut0=(0, 0, 1)), tube_uv(po, 1.40, 7, haut0=(0, 0, 1))
    q = objet("fusee", "corde", deplace(a, m, o), deplace(b_, m, o), None, os, jeu="armure", densite=0.9)
    q.haute.att["long"], q.haute.att["tour"] = a[2][:, 0], a[2][:, 1] / 1.36

    def relief_f(p, n, att):
        w = att["long"] / 0.62 + att["tour"] / (2 * np.pi)
        x = (w - np.floor(w) - 0.5) * 2
        dome = np.sqrt(np.maximum(1 - x ** 2, 0))
        t = np.abs(np.sin(att["tour"] * 9 + x * 1.4))
        return 0.22 * (dome - 0.8) + 0.03 * t, {"toron": t * dome, "fil": t, "entre": 1 - dome}
    q.relief3d = relief_f
    r.append(q)
    return r
