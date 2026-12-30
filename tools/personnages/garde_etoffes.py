"""Étoffes à plat du garde de cendre : jupe matelassée, tabard brûlé, bandelette, jugulaire, ruban du capitaine."""
from __future__ import annotations

import math

import numpy as np

from .bruits import cretes, fbm, lisse
from .drape import Champ, drape
from .garde_armure import RT, sections_cuirasse
from .garde_casque import bord_arriere
from .maillage import Contour, Maillage, Surface, SurfaceGrille, courbe, interpole, tube_uv, unitaire
from .organiques import Organique
from .pieces import Plaque
from .surfaces import tronc, virole

DEG = math.pi / 180
GRAINE = 21000


def dechire(points, graine, amplitude, dents, pas=0.16, zone=None):
    """Contour d'étoffe : bord franc en haut, effiloché là où `zone(u, v)` vaut 1.

    `dents` : (position 0..1 le long du contour, largeur, profondeur) des grandes déchirures.
    """
    c = courbe(points, pas, tension=0.35)
    n = len(c)
    tg = unitaire(np.roll(c, -2, 0) - np.roll(c, 2, 0))
    nr = np.column_stack([-tg[:, 1], tg[:, 0]])
    if 0.5 * np.sum(c[:, 0] * np.roll(c[:, 1], -1) - np.roll(c[:, 0], -1) * c[:, 1]) < 0:
        nr = -nr
    z = np.ones(n) if zone is None else zone(c[:, 0], c[:, 1])
    s = np.arange(n) * pas
    b = np.column_stack([c, np.full(n, graine * 0.21)])
    r = 0.05 + z * amplitude * (np.clip(0.5 + fbm(b, 3.4, 4, graine), 0, 1.4) + 0.35 * np.abs(cretes(b, 0.8, 3, graine + 1)))
    for pos, large, prof in dents:
        e = np.abs((s - pos * n * pas + n * pas / 2) % (n * pas) - n * pas / 2)
        r = r + prof * np.clip(1 - (e / (large / 2)) ** 1.25, 0, 1) * (0.85 + 0.3 * fbm(b, 1.2, 3, graine + 2))
    return Contour(c + nr * r[:, None])


# ---- jupe matelassée, en deux pans fendus devant et derrière ----------------------------------------------
def sections_jupe(z):
    t = np.clip((104.0 - np.asarray(z, float)) / 34.0, 0, 1.25)
    a, bf, bb, yc, n = sections_cuirasse(np.maximum(z, 100.5), 0.35)
    return a + 5.0 * t ** 0.85, bf + 4.8 * t ** 0.9, bb + 5.8 * t ** 0.8, yc + 0.4 * t, n - 0.15 * t


def jupe() -> list[Plaque]:
    base = tronc(sections_jupe, RT)

    def P(u, v):
        p = base.P(u, v)
        t = np.clip((102.0 - v) / 30.0, 0, 1.2)
        onde = np.sin(u / RT * 7 + 0.6) + 0.6 * np.sin(u / RT * 4 + 2.0)
        d = unitaire(np.stack([p[..., 0], p[..., 1] + 2.4, 0 * v], -1))
        return p + d * (0.75 * onde * t ** 1.5)[..., None]
    s = Surface(P)
    r = []
    for cote, sg in (("l", 1), ("r", -1)):
        a0, a1 = 5 * DEG * RT, 176 * DEG * RT
        bas = 70.5 if sg > 0 else 68.5
        pts = [(sg * a0, 101.0), (sg * (a0 + a1) * 0.33, 101.2), (sg * (a0 + a1) * 0.66, 101.2), (sg * a1, 101.0), (sg * a1, 88.0), (sg * (a1 - 0.8), bas + 2.5),
               (sg * (a0 + a1) * 0.72, bas - 0.6), (sg * (a0 + a1) * 0.36, bas + 0.2), (sg * (a0 + 1.1), bas + 1.8), (sg * a0, 87.0)]
        c = dechire(pts, GRAINE + sg, 0.55, ((0.44, 3.2, 3.4), (0.53, 5.0, 2.0), (0.60, 2.2, 4.2)) if sg > 0 else ((0.42, 6.5, 4.6), (0.50, 2.4, 2.8), (0.63, 4.0, 2.2)),
                    zone=lambda u, v: lisse(v, 92, 74))

        def relief(u, v, d, s_, p, g=GRAINE + 3 * sg):
            x = u / 3.15
            canal = np.abs(2 * (x - np.floor(x)) - 1)
            joint = lisse((1 - canal) * 1.6, 0.20, 0.03)
            boudin = np.sqrt(np.maximum(1 - canal ** 2.4, 0))
            h = 0.36 * (boudin - 0.8)
            fr = cretes(np.column_stack([u * 0.35, v, 0 * u]), 1.5, 3, g)
            h = h + 0.055 * fr * (0.4 + 0.6 * canal)
            pt = joint * (np.mod(v, 0.78) < 0.46)
            h = h + 0.05 * pt - 0.05 * joint + 0.07 * fbm(p, 5.0, 3, g + 1)
            h = h - 0.10 * lisse(d, 0.8, 0.0) + 0.05 * cretes(np.column_stack([u, v * 0.25, 0 * u]), 0.35, 3, g + 2) * lisse(d, 1.4, 0.1)
            serre = lisse(v, 95.5, 98.5)            # écrasée sous la ceinture
            h = h * (1 - 0.8 * serre) - 0.30 * serre
            return h, {"couture": joint, "point": pt, "boudin": boudin, "fronce": fr, "bord_etoffe": lisse(d, 2.6, 0.2) * lisse(v, 92, 78)}
        r.append(Plaque(f"jupe_{cote}", s, c, "gambison", relief, epaisseur=0.75, arrondi=0.28, pas_bord=4.6, pas_int=6.4, tol_bord=0.28, levre=2.6,
                        jeu="corps", densite=0.72))
    return r


# ---- tabard drapé -----------------------------------------------------------------------------------------------
def champ_jupe(corps, toles):
    """Jupe pleine jusqu'à son ourlet, puis les jambes et les tôles de la hanche."""
    c = Champ((-36, -36, 38), (36, 36, 108), 1.0)

    def rayon(q):
        a, bf, bb, yc, n = sections_jupe(q[:, 2])
        x, y = q[:, 0], q[:, 1] - yc
        r = np.hypot(x, y) + 1e-6
        k = (np.abs(x / r / a) ** n + np.abs(y / r / np.where(y < 0, bf, bb)) ** n) ** (-1 / n)
        t = np.clip((102.0 - q[:, 2]) / 30.0, 0, 1.2)
        return k + 0.55 + 0.4 * t, 0.0, yc
    c.ajoute_colonne(rayon, 70.0, 108.0)
    c.ajoute_maillage(*corps)
    for v, t in toles:
        c.ajoute_maillage(v, t, mince=True)
    return c


def tabard(champ) -> list[Plaque]:
    """Deux pans d'étoffe indigo passés sous la ceinture, plissés en haut, brûlés en bas."""
    r = []
    ceinture = tronc(lambda z: sections_cuirasse(z, 0.9), RT)
    jupe_ = tronc(sections_jupe, RT)
    for nom, centre, large, long_, g in (("devant", 0.0, 38.0, 53.0, 1), ("dos", math.pi * RT, 40.0, 47.0, 2)):
        nu, nv = 64, 84
        us = np.linspace(-large / 2, large / 2, nu)
        vs = np.linspace(0, long_, nv)
        uu, vv = np.meshgrid(us, vs, indexing="ij")
        z = 103.2 - vv
        a = centre + uu * 0.66
        p = np.where((z > 98.7)[..., None], ceinture.P(a, np.maximum(z, 98.7)), jupe_.P(a, np.clip(z, 71, 98.7)))
        p[..., 2] = z
        n = unitaire(np.stack([p[..., 0], p[..., 1] + 2.4, 0 * z], -1))
        # sous la ceinture l'étoffe est à plat ; juste en dessous elle garde les plis du serrage
        pli = 0.5 + 0.5 * np.sin(uu * 2 * np.pi / 5.2 + 0.7 * g + 0.9 * np.sin(uu * 0.31 + g))
        t = lisse(vv, 3.0, 9.0)
        p = p + n * (0.25 + 1.4 * t + 2.0 * pli * t)[..., None]
        x = drape(p, vv < 4.2, champ, us[1] - us[0], vs[1] - vs[0], vent=(10.0, -26.0 if g == 1 else 30.0, 0.0), phase=1.7 * g)
        for _ in range(2):
            y = x.copy()
            y[1:-1] += 0.25 * (x[2:] + x[:-2] - 2 * x[1:-1])
            y[:, 1:-1] += 0.25 * (x[:, 2:] + x[:, :-2] - 2 * x[:, 1:-1])
            x = y
        s = SurfaceGrille(x, us[0], vs[0], us[1] - us[0], vs[1] - vs[0])
        _, _, _, nn = s.repere(np.array([0.0]), np.array([20.0]))
        if nn[0, 1] * (-1 if g == 1 else 1) < 0:
            s.signe = -1.0
        l, h = large / 2 - 0.3, long_ - 0.5
        pts = [(-l, 0.4), (0, 0.4), (l, 0.4), (l, h * 0.45), (l - 0.3, h * 0.9), (l * 0.45, h - 0.5), (0, h), (-l * 0.5, h - 1.0), (-l + 0.2, h * 0.92), (-l, h * 0.45)]
        dents = ((0.505, 2.6, 7.0), (0.548, 1.7, 17.0), (0.590, 3.8, 6.0), (0.640, 2.0, 21.0), (0.668, 2.4, 8.0)) if g == 1 else (
            (0.500, 2.2, 15.0), (0.535, 3.6, 7.0), (0.575, 1.9, 22.0), (0.622, 3.2, 10.0), (0.660, 2.0, 16.0))
        co = dechire(pts, GRAINE + 40 + g, 1.0, dents, zone=lambda u, v, h=h: lisse(v, h * 0.35, h * 0.8))
        trous = []
        rng = np.random.default_rng(GRAINE + 60 + g)
        for x0, y0, r0 in (((-9.5, 30.0, 1.3), (11.5, 22.5, 0.7)) if g == 1 else ((8.5, 22.0, 1.7), (-11.5, 16.0, 0.8))):
            an = np.linspace(0, 2 * np.pi, 22, endpoint=False)
            rr = r0 * (1 + 0.28 * rng.normal(size=22)).clip(0.5, 1.6)
            trous.append(courbe(np.column_stack([x0 + rr * np.cos(an), y0 + 1.35 * rr * np.sin(an)]), 0.12))
        co = Contour(co.boucles[0], trous)

        def relief(u, v, d, s_, p, g=g, h=h, l=l):
            trame = 0.010 * (np.sin(u * 2 * np.pi / 0.16) * np.sin(v * 2 * np.pi / 0.16))
            our = np.minimum(l - np.abs(u), 60)
            ourlet = lisse(our, 1.25, 1.1) * lisse(v, h * 0.62, h * 0.55)
            pt = np.exp(-((our - 1.0) / 0.07) ** 2) * (np.mod(v, 0.7) < 0.42) * ourlet
            f = cretes(np.column_stack([u, v * 0.5, 0 * u]), 2.2, 3, GRAINE + 70 + g)
            fil = cretes(np.column_stack([u, v * 0.16, 0 * u]), 0.30, 3, GRAINE + 72 + g) * lisse(d, 1.6, 0.0)
            return trame + 0.05 * ourlet - 0.04 * pt + 0.05 * f + 0.05 * fil, {
                "ourlet": ourlet, "point": pt, "bord_etoffe": lisse(d, 5.0, 0.2) * lisse(v, h * 0.3, h * 0.62), "fronce": f, "effiloche": fil,
                "motif_u": u, "motif_v": v, "devant": np.full(len(u), float(g == 1))}
        r.append(Plaque(f"tabard_{nom}", s, co, "tabard", relief, epaisseur=0.16, arrondi=0.05, pas_bord=3.8, pas_int=4.6, tol_bord=0.30, revers="plein",
                        levre=0.0, jeu="corps", densite=0.80))
    return r


# ---- bandelette nouée sur la manche arrachée ---------------------------------------------------------------------
def bandelette(sq) -> Plaque:
    a, b = sq["upperarm_r"], sq["lowerarm_r"]
    rm = 6.4
    ray = lambda phi, v: interpole(v, [(8, 8.1), (11, 7.35), (14, 6.75), (17, 6.5)]) * (1 + 0.03 * np.cos(2 * phi))
    s = virole(ray, a, b, (-0.4, 0.6, 0.6), rm)
    u1 = math.pi * rm - 0.01
    us = np.linspace(-u1, u1, 60)
    c = Contour(np.concatenate([np.column_stack([us, 10.0 + 0.35 * np.sin(us * 0.33) + 0.18 * np.sin(us * 1.7)]),
                                np.column_stack([us[::-1], 14.9 + 0.45 * np.sin(us[::-1] * 0.4 + 1) + 0.22 * np.sin(us[::-1] * 2.1)])]))

    def rel(u, v, d, s_, p):
        w = (v - 12.4) + 0.55 * np.sin(u / rm + 0.5)
        plis = np.abs(np.sin(w * 2.1 + 0.8 * fbm(p, 3.0, 2, GRAINE + 90)))
        h = 0.26 * (plis ** 0.7 - 0.6) + 0.05 * cretes(p, 0.5, 3, GRAINE + 91)
        return h, {"fronce": plis, "bord_etoffe": lisse(d, 1.0, 0.0), "maille": plis}
    return Plaque("bandelette", s, c, "laine", rel, epaisseur=0.5, arrondi=0.2, pas_bord=4.0, pas_int=4.2, tol_bord=0.25, levre=0.5, jeu="corps", densite=0.9)


# ---- rubans sur une courbe ------------------------------------------------------------------------------------------
def laniere(nom, pts, dehors, large, matiere, relief, epaisseur=0.3, pas=0.4, fin=None, **kw) -> Plaque:
    """Bande plate posée le long d'une courbe ; `dehors(p)` donne sa face visible."""
    c = courbe(np.asarray(pts, float), pas, ferme=False)
    t = unitaire(np.gradient(c, axis=0))
    d = dehors(c)
    lat = unitaire(np.cross(t, d))
    for _ in range(12):
        lat[1:-1] = unitaire(0.5 * lat[1:-1] + 0.25 * (lat[2:] + lat[:-2]))
    us = np.linspace(-large * 0.8, large * 0.8, 9)
    s = SurfaceGrille(c[None] + us[:, None, None] * lat[None], us[0], 0.0, us[1] - us[0], pas)
    _, _, _, n = s.repere(np.zeros(1), np.array([pas * len(c) / 2]))
    if n[0] @ d[len(c) // 2] < 0:
        s.signe = -1.0
    l = pas * (len(c) - 1)
    m = large / 2
    co = fin(l, m) if fin else Contour(courbe([(-m, 0.1), (m, 0.1), (m, l / 2), (m, l - 0.1), (-m, l - 0.1), (-m, l / 2)], 0.15, tension=0.15))
    return Plaque(nom, s, co, matiere, relief, epaisseur=epaisseur, arrondi=min(0.12, epaisseur * 0.4), levre=0.0, **kw)


def relief_cuir(u, v, d, s_, p):
    cou = np.exp(-((d - 0.28) / 0.05) ** 2)
    rides = cretes(p, 0.8, 4, GRAINE + 95)
    return 0.025 * rides - 0.03 * cou + 0.04 * cou * (np.mod(s_, 0.5) < 0.32), {"rides": rides, "couture": cou}


def jugulaire() -> Plaque:
    """Lanière de cuir qui passe sous le menton et tient le casque trop grand."""
    d = [(10.9, -2.0, 166.5), (9.4, -4.0, 162.0), (7.9, -6.2, 157.6), (4.6, -8.9, 154.3), (0.0, -9.9, 153.4)]
    pts = d + [(-x, y, z) for x, y, z in reversed(d[:-1])]
    return laniere("jugulaire", pts, lambda c: unitaire(c - np.array([0, -1.0, 164.0])), 1.7, "cuir", relief_cuir, 0.26, jeu="casque", densite=1.0,
                   pas_bord=2.8, pas_int=3.0, tol_bord=0.1)


def rubans(sommet, longe) -> list[Plaque]:
    """Ruban du guet du capitaine : deux longs pans noués à l'anneau du casque, qui descendent dans le dos."""
    r = []
    for k, (dx, long_, g) in enumerate(((3.5, 1.0, 3), (-3.3, 0.86, 8))):
        y = np.array([0.10, 0.24, 0.42, 0.60, 0.78, 0.92, 0.985]) * bord_arriere()
        q, _, _, n = longe.repere(np.linspace(0.75, 1.35, 7) * dx, y)
        pts = [sommet + [0.30 * dx, 0.9, 2.3]] + [a + (1.0 + 0.45 * (1 + math.sin(i * 1.7 + g)) * (i < 5)) * b for i, (a, b) in enumerate(zip(q, n))]
        f = pts[-1]
        pts += [f + [0.05 * dx, 1.4, -0.7], f + [0.1 * dx, 2.9, -3.6]]
        for i, z in enumerate((9.0, 15.0, 22.0, 30.0)):
            pts.append(f + np.array([0.12 * dx * i + 0.9 * math.sin(i * 1.4 + g), 4.4 + 0.5 * i + 1.2 * math.sin(i * 1.6 + 0.5 * g), -z * long_]))

        def fin(l, m, g=g):
            p = [(-m * 0.28, 0.1), (m * 0.28, 0.1), (m * 0.62, l * 0.035), (m, l * 0.11), (m, l * 0.5), (m, l * 0.95), (0.2 * m, l * 0.90), (-m * 0.6, l * 0.99), (-m, l * 0.93), (-m, l * 0.5), (-m, l * 0.11), (-m * 0.62, l * 0.035)]
            return dechire(p, GRAINE + 100 + g, 0.30, ((0.47, 1.6, 2.6),), zone=lambda u, v, l=l: lisse(v, l * 0.6, l * 0.95))

        def rel(u, v, d, s_, p):
            f_ = cretes(np.column_stack([u, v * 0.3, 0 * u]), 1.4, 3, GRAINE + 110)
            return 0.05 * f_, {"fronce": f_, "bord_etoffe": lisse(d, 0.5, 0.0), "raie": lisse(np.abs(np.abs(u) - 1.35), 0.28, 0.20), "motif_v": v}
        r.append(laniere(f"ruban_{k + 1}", pts, lambda c: unitaire(c - np.array([0, -6.0, 150.0])), 4.6, "ruban", rel, 0.12, jeu="casque", densite=0.7,
                         fin=fin, pas_bord=4.0, pas_int=4.4, tol_bord=0.2, revers="aucun"))
    # le noeud : une étoffe roulée qui serre l'anneau, plis en travers
    arc = np.array([(-2.0, 0.7, 1.6), (-1.1, 1.5, 2.3), (0.0, 1.9, 2.6), (1.1, 1.5, 2.3), (2.0, 0.7, 1.6)]) + sommet
    fin_ = courbe(arc, 0.08, ferme=False)
    t = np.linspace(0, 1, len(fin_))
    ventre = lambda x: np.column_stack([0.62 + 0.42 * np.abs(np.sin(2 * np.pi * x)) ** 0.8, 0.85 + 0.45 * np.abs(np.sin(2 * np.pi * x)) ** 0.8])
    haut, bas = tube_uv(fin_, ventre(t), 40, haut0=(0, 1, 0)), tube_uv(arc, ventre(np.linspace(0, 1, 5)) * 1.03, 6, haut0=(0, 1, 0))

    def plis(p, n, att):
        f_ = cretes(p * [0.35, 1, 1], 0.8, 3, GRAINE + 113)
        return 0.09 * f_, {"fronce": f_, "raie": lisse(np.abs(np.abs(p[:, 0] - sommet[0]) - 1.15), 0.24, 0.16)}
    r.append(Organique("ruban_noeud", "ruban", Maillage(haut[0], haut[1]), bas[0], bas[1], bas[2][bas[1]], plis, None, jeu="casque", densite=0.7))
    return r
