"""La lumière d'Ostrelle : lampadaires, côtes d'os qui enjambent les rues, guirlandes, linge.

Un lampadaire est un cœur dans une cage thoracique : trois côtes d'os montent le long du mât, s'ouvrent et se referment
sur la lanterne. Il se ressemble de partout, si bien qu'une file de lampadaires bat la mesure sans qu'on ait à les tourner.
Les côtes d'avenue disent la même chose à l'échelle du Titan.
"""
from __future__ import annotations

import math

import numpy as np

from ..commun import kit
from ..commun.actif import Actif
from ..commun.forge import Forge, lineaire, lisser, unitaire
from .rue_outils import (BLEUE, BLEUE_CLAIRE, BOIS, BOIS_USE, CREME, FACE, INDIGO, IVOIRE, IVOIRE_VIEUX, OS, TAU, collier, finir, gabarit,
                         nuance, os_, reunir, semer)

OCTO = [(math.cos(a), math.sin(a)) for a in np.arange(8) / 8 * TAU + TAU / 16]
CARRE = kit.CARRE
LOIN = {"laiton": "bois_sombre", "cuivre_patine": "bois_sombre", "fer_noir": "bois_sombre", "corde": "bois_sombre", "jade": "bois_sombre"}


# ------------------------------------------------------------------------------------------------ lampadaires
def _pied(f: Forge, h=0.64):
    """La base de pierre bleue, en trois assises, et la tablette où l'on pose son panier."""
    d = f.detail
    f.matiere(OS, BLEUE)
    f.boite((0, 0, 0.07), (0.30, 0.30, 0.14), 0.018, fil="x", sans=("-z",))
    if d >= 2:
        f.boite((0, 0, 0.14 + (h - 0.14) / 2), (0.235, 0.235, h - 0.14), 0, fil="z", haut=(0.86, 0.86), sans=("-z",))
        return
    f.boite((0, 0, 0.14 + (h - 0.21) / 2), (0.235, 0.235, h - 0.21), 0.014, fil="z", haut=(0.86, 0.86), sans=("-z", "+z"))
    f.matiere(OS, BLEUE_CLAIRE)
    f.boite((0, 0, h - 0.035), (0.27, 0.27, 0.07), 0.016, fil="x")
    if d == 0:                                                                   # une vague gravée court sur les quatre faces
        f.matiere(OS, "#5F7799")
        t = np.linspace(-0.088, 0.088, 9)
        for k in range(4):
            with f.repere((0, 0, 0.30), 90 * k):
                y = 0.012 * np.sin(t * 72 + k)
                q = np.stack([np.column_stack([t[:-1], y[:-1] - 0.006]), np.column_stack([t[1:], y[1:] - 0.006]), np.column_stack([t[1:], y[1:] + 0.007]), np.column_stack([t[:-1], y[:-1] + 0.007])], 1)
                p = np.stack([q[..., 0], np.full(q.shape[:2], -0.1155) + q[..., 1] * 0.035, q[..., 1]], -1)
                f.poser(p, np.broadcast_to((0, -1.0, 0.03), p.shape), q)


def _metronome(f: Forge, z=1.42, y=-0.062, tour=0.0):
    """Le boîtier du métronome, à hauteur d'yeux, son échelle de laiton et l'axe du balancier. `z` : le bas du boîtier."""
    if f.detail < 2:
        with f.repere((0, 0, 0), tour):
            _boitier(f, z, y)


def _boitier(f: Forge, z, y):
    d = f.detail
    f.matiere("bois_sombre", BOIS_USE)
    f.prisme([(-0.092, 0), (0.092, 0), (0.054, 0.42), (-0.054, 0.42)], 0, 0.048, 0.008, base=FACE, centre=(0, y, z))      # plus large que le mât : son dos se voit
    f.matiere("laiton")
    f.prisme([(-0.070, 0.028), (0.070, 0.028), (0.040, 0.385), (-0.040, 0.385)], 0.048, 0.053, 0, base=FACE, centre=(0, y, z), sans=("bas",) if d == 0 else ("bas", "cotes"))
    f.prise("Balancier", (0, y - 0.066, z + 0.055))
    if d == 0:
        f.matiere("bois_sombre", "#7A6A5E")
        for k in range(7):                                                       # graduations : du pas lent au pas pressé
            zz = z + 0.10 + 0.042 * k
            w = (0.050, 0.030)[k % 2] * (1 - 0.055 * k)
            f.polygone([(-w, y - 0.0545, zz), (w, y - 0.0545, zz), (w, y - 0.0545, zz + 0.006), (-w, y - 0.0545, zz + 0.006)])
        f.matiere("laiton")
        f.tour([(0.020, 0.053), (0.020, 0.062), (0.008, 0.068), (0, 0.068)], 8, (0, y, z + 0.055), base=FACE)


def balancier(d=0):
    """Le balancier du métronome, l'axe à l'origine, la tige vers le haut. Unreal l'accroche à la prise `Balancier` et le fait battre."""
    f = Forge("SM_AEL_OST_Balancier", d, 12)
    f.matiere("laiton")
    f.tube([(0, 0, -0.045), (0, 0, 0.355)], [0.0055, 0.0035], 5)
    if d < 2:
        f.tour([(0, 0.196), (0.022, 0.206), (0.031, 0.232), (0.022, 0.258), (0, 0.268)], 8)
        f.tour([(0, 0.350), (0.009, 0.358), (0, 0.374)], 6)
    f.prise("Axe", (0, 0, 0))
    return f


def _arete(az, points):
    """Une ligne (rayon, hauteur) dans le plan vertical d'azimut `az`."""
    a = math.radians(az)
    return [(r * math.cos(a), r * math.sin(a), z) for r, z in points]


def lampadaire(d=0):
    f = Forge("SM_AEL_OST_Lampadaire", d, 11)
    _pied(f)
    f.matiere("bois_sombre", BOIS)
    f.tube([(0, 0, 0.63), (0, 0, 1.4), (0, 0, 2.46)], [0.072, 0.062, 0.046], section=OCTO if d < 2 else CARRE, seuil=30)
    _metronome(f)
    if d < 2:
        for z, r in ((0.69, 0.078), (1.98, 0.092)):
            collier(f, (0, 0, z), r, 0.055, n=8, plein=z > 1)
    # Trois côtes : deux embrassent la lanterne, la troisième, plus haute, passe au-dessus et la porte.
    n, pas = 8, 22
    for az, ligne, ep in ((-152, [(0.064, 1.90), (0.072, 2.25), (0.090, 2.56), (0.29, 2.83), (0.40, 3.10), (0.35, 3.38), (0.24, 3.53)], 1.0),
                          (-28, [(0.064, 1.90), (0.072, 2.25), (0.090, 2.56), (0.30, 2.80), (0.42, 3.04), (0.39, 3.27), (0.31, 3.39)], 0.95),
                          (90, [(0.064, 1.90), (0.072, 2.25), (0.090, 2.56), (0.31, 2.86), (0.43, 3.17), (0.35, 3.52), (0.16, 3.755), (-0.03, 3.745), (-0.055, 3.63)], 1.1)):
        p = _arete(az, ligne)
        r = np.interp(np.linspace(0, 1, len(p)), [0, 0.25, 0.50, 0.8, 1], [0.024, 0.038, 0.050, 0.037, 0.012]) * ep
        if d < 2:                                                                # le bas de l'os s'effile le long du mât, sous le collier
            p, r = _arete(az, [(0.052, 1.76 - 0.03 * ep)]) + _arete(az, [(0.062, 1.92)]) + p[1:], np.r_[0.006, 0.027 * ep, r[1:]]
        a = math.radians(az)
        if d < 3:
            os_(f, p, r, n, pas, plat=0.74, pas=0.105, anneaux=0.05, haut=(math.sin(a), -math.cos(a), 0), bouts=d == 0)
        elif az == 90:
            f.matiere(OS, IVOIRE)
            f.tube([p[1], p[3], p[4], p[6], p[7]], [0.03, 0.035, 0.035, 0.03, 0.02], 3, bouts=False)
    if d < 2:
        collier(f, (0, 0, 2.40), 0.098, 0.05, n=8, plein=True)
    h, z = 0.56, 2.86
    kit.lanterne(f, (0, 0, z), h, suspendue=False, pompon=False)
    if d < 2:
        f.matiere("cuivre_patine", "#8C6A50")
        f.tube([(0, 0, z + 1.03 * h), (0, 0, 3.66)], 0.010, 5)
        if d == 0:
            f.tour([(0, z - 0.115), (0.022, z - 0.085), (0.026, z - 0.06), (0.010, z - 0.02)], 6)
            f.matiere("jade")
            f.tour([(0, z - 0.165), (0.014, z - 0.145), (0, z - 0.112)], 6)
    f.volume((0, 0, 1.3), (0.30, 0.30, 2.6))
    if d >= 2:
        reunir(f, LOIN | {"jade": "bois_sombre"})
    return finir(f, 0.60, 0.40, 0.30)


def lampadaire_double(d=0):
    """Celui de la Grande Ligne : deux crosses d'os qui se croisent, une lanterne sur la chaussée, une sur le trottoir."""
    f = Forge("SM_AEL_OST_Lampadaire_Double", d, 13)
    _pied(f, 0.72)
    f.matiere("bois_sombre", BOIS)
    f.tube([(0, 0, 0.71), (0, 0, 1.6), (0, 0, 3.02)], [0.076, 0.064, 0.044], section=OCTO if d < 2 else CARRE, seuil=30)
    _metronome(f, 1.46, -0.060, -90)                                             # face à qui remonte l'avenue
    if d < 2:
        for z, r in ((0.77, 0.082), (2.05, 0.098), (2.72, 0.104)):
            collier(f, (0, 0, z), r, 0.055, n=8, plein=z > 1)
        f.matiere("laiton")                                                      # le bouton du mât, et son étoile
        f.tour([(0.050, 3.00), (0.062, 3.03), (0.030, 3.07), (0.040, 3.11), (0.012, 3.16), (0.0, 3.30)], 8)
    for s in (-1, 1):
        x = 0.030 * s                                                            # elles se croisent sans se toucher
        p = [(x, -s * 0.070, 0.98), (x, -s * 0.098, 1.7), (x, -s * 0.088, 2.45), (x, -s * 0.030, 2.98), (x, s * 0.16, 3.46), (x, s * 0.46, 3.74), (x, s * 0.74, 3.66), (0, s * 0.835, 3.44), (0, s * 0.775, 3.345)]
        r = [0.022, 0.034, 0.041, 0.054, 0.056, 0.047, 0.034, 0.021, 0.010]
        if d < 3:
            os_(f, p, r, 8, 30, plat=0.78, pas=0.115, anneaux=0.05, haut=(1, 0, 0), bouts=d == 0)
        else:
            f.matiere(OS, IVOIRE)
            f.tube([p[2], p[4], p[5], p[7]], [0.03, 0.04, 0.035, 0.02], 3, bouts=False)
        if d < 2:
            collier(f, (x, s * 0.31, 3.625), 0.050, 0.05, vers=(0, s * 0.80, 0.60), n=8)
        h, z = 0.54, 2.66
        kit.lanterne(f, (0, s * 0.70, z), h, suspendue=False, pompon=False)
        if d < 2:
            f.matiere("cuivre_patine", "#8C6A50")
            f.tube([(0, s * 0.70, z + 1.03 * h), (0, s * 0.70, 3.68)], 0.010, 5)
            if d == 0:
                f.tour([(0, z - 0.055), (0.022, z - 0.040), (0.026, z - 0.020), (0.010, z)], 6, (0, s * 0.70, 0))
    f.volume((0, 0, 1.3), (0.30, 0.30, 2.6))
    if d >= 2:
        reunir(f, LOIN)
    return finir(f, 0.60, 0.40, 0.30)


# ------------------------------------------------------------------------------------------------ côtes d'avenue
def _section(n, arete=0.16):
    """Une section d'os : ovale, avec une arête vive du côté du dos (+v)."""
    a = np.arange(n) / n * TAU
    r = 1 + arete * np.exp(-((np.abs((a - math.pi / 2 + math.pi) % TAU - math.pi)) / 0.42) ** 2)
    return np.stack([r * np.cos(a), r * np.sin(a)], 1)


def grand_os(f: Forge, points, rayons, n=12, lisse=40, plat=0.72, pas=0.42, anneaux=0.065, haut=(0, 1, 0), teinte=IVOIRE, bouts=True):
    """Un os de Titan : arête dorsale, bourrelets de croissance, teinte qui se marbre. `rayons` dans le plan de la courbe."""
    p = np.asarray(points, float)
    m = max(4, int(lisse / (1 + f.detail)))
    q = lisser(p, m)
    s0 = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))])
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))])
    r = np.interp(s / s[-1], s0 / s0[-1], np.asarray(rayons, float))
    if f.detail == 0:
        r = r * (1 + anneaux * np.sin(s / pas * TAU) ** 3 + 0.5 * anneaux * np.sin(s / pas * 2.1 + 0.7))
    k = n if f.detail == 0 else max(4, n - 3 * f.detail)
    f.matiere(OS, teinte)

    def marbre(P):
        u = np.sin(P[:, 0] * 2.1 + P[:, 2] * 1.3) * np.sin(P[:, 2] * 0.9 - P[:, 0] * 0.6 + P[:, 1] * 3)
        return np.clip((0.93 + 0.07 * u)[:, None] * np.array([1.0, 0.985, 0.95]) + (u < -0.4)[:, None] * np.array([-0.02, -0.05, -0.09]), 0, 1.05)
    with nuance(f, marbre):
        f.tube(q, np.stack([r * plat, r], 1), section=_section(k) if f.detail < 3 else CARRE, seuil=70, haut=haut, bouts=bouts)
    return q, r


def bague(f: Forge, q, rq, i, larg, haut, n, jonc=0.026, plat=0.72):
    """Un collier de laiton forgé sur l'os : il en épouse la section, arête comprise, et ses lèvres s'y enfoncent."""
    t = unitaire(np.gradient(q, axis=0))[i]
    pres = np.linalg.norm(q - q[i], axis=1) < larg / 2 + 0.05
    k = 1.015 * float(rq[pres].max())
    j, e = jonc, larg / 2
    prof = [(-e, 0.90 * k), (-e + 0.2 * j, k + 2 * j), (-e + 1.8 * j, k + 2 * j), (-e + 2.4 * j, k + 0.7 * j), (e - 2.4 * j, k + 0.7 * j), (e - 1.8 * j, k + 2 * j), (e - 0.2 * j, k + 2 * j), (e, 0.90 * k)]
    if f.detail:
        prof = [(-e, 0.90 * k), (-e / 2, k + 2 * j), (e / 2, k + 2 * j), (e, 0.90 * k)]
    f.matiere("laiton")
    f.tube([q[i] + t * h for h, _ in prof], [(r * plat, r) for _, r in prof], section=_section(n if f.detail == 0 else max(4, n - 3 * f.detail)), haut=haut, bouts=False, seuil=35)


def _veine(f: Forge, q, rq, dos, cote, s0, s1, phase=0.0, plat=0.72):
    """Une veine de sève prise dans le flanc `cote` de l'os, de l'abscisse s0 à s1 : un filet bombé qui serpente, s'effile, et se
    ramifie de près. Elle naît sourde, s'éclaire en montant et s'éteint avant la clé."""
    d = f.detail
    arc = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))])
    lire = lambda t, v: np.stack([np.interp(t, arc, v[:, k]) for k in range(v.shape[1])], 1)
    axe = lambda t: 0.045 + 0.085 * np.sin(t * 1.55 + phase) + 0.030 * np.sin(t * 3.9 + 2 * phase)
    ambre = lineaire("#E88A34")

    def filet(t, ecart, large, clarte):
        c, h, r = lire(t, q), lire(t, dos), np.interp(t, arc, rq)
        long = unitaire(np.gradient(c, axis=0))
        n = np.cross(long, h)
        n = unitaire(n * np.sign(n[:, 1:2] * cote))                              # vers la joue de l'os
        lignes, normales = [], []
        for k, creux, tourne in ((-1, -0.014, 0.75), (0, 0.55, 0.0), (1, -0.014, 0.75)):
            e = ecart + k * large
            m = np.clip(e / (r * 1.02), -0.92, 0.92)
            joue = np.sqrt(1 - m * m)
            haut = np.where(creux < 0, creux, creux * large)
            lignes.append(c + h * e[:, None] + n * (plat * r * joue * 0.975 + haut)[:, None])
            normales.append(unitaire(n * joue[:, None] + h * (m * plat + k * tourne)[:, None]))
        uv = np.stack([np.stack([t * 0.25, np.full(len(t), 0.5 + 0.06 * k)], 1) for k in range(3)])
        teinte = np.repeat((ambre * clarte[:, None])[:, None], 3, 1)             # [point, ligne, rvb]
        for k in (0, 1):
            coin = lambda v: np.stack([v[k][:-1], v[k][1:], v[k + 1][1:], v[k + 1][:-1]], 1)
            P, N, U = coin(lignes), coin(normales), coin(uv)
            C = np.stack([teinte[:-1, k], teinte[1:, k], teinte[1:, k + 1], teinte[:-1, k + 1]], 1)
            g = np.cross(P[:, 1] - P[:, 0], P[:, 3] - P[:, 0])
            if np.sum(g * N[:, 0]) < 0:
                P, N, U, C = P[:, ::-1], N[:, ::-1], U[:, ::-1], C[:, ::-1]
            f.poser(P, N, U, C)

    f.matiere("seve")
    u = np.linspace(0, 1, 64 if d == 0 else 20)
    t = s0 + (s1 - s0) * u
    souffle = np.interp(u, [0, 0.10, 0.45, 0.80, 1], [0.0, 0.62, 1.0, 0.62, 0.0])
    filet(t, axe(t), 0.006 + 0.036 * souffle, 0.14 + 0.86 * souffle)
    if d == 0:
        for a, long, sens in ((0.17, 1.5, 1), (0.36, 1.9, -1), (0.56, 1.7, 1), (0.74, 1.2, -1)):      # les rameaux s'écartent dans le sens de la montée
            w = np.linspace(0, 1, 12)
            b = s0 + (s1 - s0) * a + long * w
            r = np.interp(b, arc, rq)
            filet(b, axe(b[0]) + (axe(b) - axe(b[0])) * (1 - w) + sens * r * 0.62 * w ** 1.25, 0.005 + 0.019 * (1 - w) ** 0.8, 0.10 + 0.62 * (1 - w))


def _peau(P, k):
    """La peau d'un os tel qu'il est posé, facettes comprises : (cran le long de l'os, pan autour, relief) -> points et normales lissées."""
    P = P.reshape(-1, k, 4, 3)
    plat = unitaire(np.cross(P[:, :, 1] - P[:, :, 0], P[:, :, 3] - P[:, :, 0]))

    def lire(w, a, leve=0.0):
        w, a = np.broadcast_arrays(np.asarray(w, float), np.asarray(a, float))
        j, i = np.clip(np.floor(w).astype(int), 0, len(P) - 1), np.floor(a).astype(int)
        v, u = (w - j)[..., None], (a - i)[..., None]
        q, n = P[j, i % k], plat[j, i % k]
        c = (q[..., 0, :] * (1 - u) + q[..., 1, :] * u) * (1 - v) + (q[..., 3, :] * (1 - u) + q[..., 2, :] * u) * v
        n = unitaire((n + plat[j, (i - 1) % k]) * (1 - u) + (n + plat[j, (i + 1) % k]) * u)
        return c + n * np.asarray(leve, float)[..., None], n
    return lire


def _parure(f: Forge, peau, k, pas, etoiles):
    """À hauteur d'yeux, le pied d'une côte est paré : une vague de pierre bleue court au-dessus du collier, sous un filet de laiton, et
    chaque veine de sève naît d'une étoile à huit pointes. `pas` : longueur d'un cran ; `etoiles` : [(cran, joue)]."""
    d = f.detail

    def bande(w0, w1, a, leve, teinte):                                          # un ruban autour de l'os, de la ligne w0 à la ligne w1
        (p0, n0), (p1, n1) = peau(w0, a, leve), peau(w1, a, leve)
        coin = lambda x, y: np.stack([x[:-1], x[1:], y[1:], y[:-1]], 1)
        uv = lambda w: np.stack([a * 0.16, w * pas], 1)
        f.poser(coin(p0, p1), coin(n0, n1), coin(uv(w0), uv(w1)), teinte)
    if d == 0:
        a = np.linspace(0, k, 5 * k + 1)
        x = a / k * TAU * 5
        pente = np.hypot(1, 0.052 * 5 / 0.30 * np.cos(x))
        milieu, demi = (1.275 - 0.20 + 0.052 * np.sin(x)) / pas, (0.021 + 0.007 * np.sin(x)) * pente / pas
        f.matiere(OS)
        bande(milieu - demi, milieu + demi, a, np.full(len(a), 0.005), lineaire("#5F82B8"))
        f.matiere("laiton")
        a = np.arange(k + 1.0)
        bande(np.full(k + 1, (1.420 - 0.20) / pas), np.full(k + 1, (1.442 - 0.20) / pas), a, np.full(k + 1, 0.006), None)
    for w, joue in etoiles:
        c = next(a for a in (0.0, k / 2) if peau(w, a)[1][1] * joue > 0)
        r = float(np.linalg.norm(peau(w, c)[0] - peau(w, c + k / 2)[0])) / 2 / 0.72

        def rond(rayon, n, leve):                                                # un cercle posé sur la joue
            t = np.arange(n) / n * TAU
            rr = np.broadcast_to(rayon, n)
            return peau(w + rr * np.cos(t) / pas, c + np.arcsin(np.clip(rr * np.sin(t) / r, -0.9, 0.9)) / TAU * k, np.full(n, leve))
        pose = 0.003 if d == 0 else 0.015

        def eventail(bord, n, bosse, matiere, teinte):
            o, no = peau(w, c, bosse)
            m = len(bord)
            P = np.stack([np.repeat(o[None], m, 0), bord, np.roll(bord, -1, 0)], 1)
            N = np.stack([np.repeat(no[None], m, 0), n, np.roll(n, -1, 0)], 1)
            if bosse > 0.012:                                                    # l'étoile est taillée : chaque face a sa normale
                g = unitaire(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]))
                N = np.repeat((g * np.sign(np.sum(g * N[:, 0], 1))[:, None])[:, None], 3, 1)
            if np.sum(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]) * N[:, 0]) < 0:
                P, N = P[:, ::-1], N[:, ::-1]
            f.matiere(matiere)
            f.poser(P, N, np.stack([P[..., 0], P[..., 2]], -1), teinte)
        eventail(*rond(0.160, 16, pose), pose, OS, lineaire("#41598A"))
        eventail(*rond(np.array([0.148, 0.052, 0.104, 0.052] * 4), 16, pose + 0.003), pose + 0.024, "laiton", lineaire("#FFF0CC"))
        if d == 0:
            (p0, n0), (p1, n1) = rond(0.160, 16, 0.004), rond(0.176, 16, 0.006)
            P = np.stack([p0, p1, np.roll(p1, -1, 0), np.roll(p0, -1, 0)], 1)
            N = np.stack([n0, n1, np.roll(n1, -1, 0), np.roll(n0, -1, 0)], 1)
            if np.sum(np.cross(P[:, 1] - P[:, 0], P[:, 3] - P[:, 0]) * N[:, 0]) < 0:
                P, N = P[:, ::-1], N[:, ::-1]
            f.poser(P, N, np.stack([P[..., 0], P[..., 2]], -1), None)


def _socle(f: Forge, x, cote=0.90, h=0.62, z0=0.0):
    """Le dé de pierre bleue d'où sort la côte : pans coupés, tore, vague de laiton."""
    d = f.detail
    e = cote / 2
    c = e * 0.42
    octo = [(-e + c, -e), (e - c, -e), (e, -e + c), (e, e - c), (e - c, e), (-e + c, e), (-e, e - c), (-e, -e + c)] if d < 3 else [(-e, -e), (e, -e), (e, e), (-e, e)]
    r = lambda k: [(a * k, b * k) for a, b in octo]
    f.matiere(OS, BLEUE)
    f.prisme(r(1.0), 0, h * 0.30, 0.03, centre=(x, 0, z0), sans=("bas",))
    if d < 3:
        f.prisme(r(0.86), h * 0.30, h * 0.84, 0, centre=(x, 0, z0), sans=("bas", "haut"))
        f.matiere(OS, BLEUE_CLAIRE)
        f.prisme(r(0.95), h * 0.84, h, 0.03, centre=(x, 0, z0), sans=("bas",) if d else ())
    if d == 0:
        f.matiere("laiton")
        f.prisme(r(0.885), h * 0.50, h * 0.575, 0, centre=(x, 0, z0), trous=[r(0.80)], seuil=20)


def cote_avenue(d=0):
    """La cage thoracique du Titan. Deux côtes sortent du pavé, longent les façades, et leurs pointes se croisent sur la clé."""
    f = Forge("SM_AEL_OST_Cote_Avenue", d, 41)
    for s in (-1, 1):
        y = 0.27 * s                                                             # l'une passe devant, l'autre derrière
        haut = 0.50 if s > 0 else 0.0                                            # et l'une monte plus que l'autre
        _socle(f, 7.55 * s)
        p = [(7.55 * s, 0, 0.20), (7.55 * s, 0, 1.5), (7.57 * s, 0.05 * y, 3.5), (7.36 * s, 0.2 * y, 5.9), (6.62 * s, 0.4 * y, 8.05), (5.10 * s, 0.7 * y, 9.95), (3.05 * s, y, 11.30 + haut * 0.6),
             (0.95 * s, y, 11.90 + haut), (-0.80 * s, y, 11.62 + haut), (-1.85 * s, y * 0.8, 10.78 + haut)]
        r = [0.305, 0.35, 0.37, 0.41, 0.42, 0.38, 0.32, 0.25, 0.15, 0.025]
        q, rq = grand_os(f, p, r, 12, 60, haut=(s, 0, 0), bouts=False)
        pans = 12 if d == 0 else max(4, 12 - 3 * d)
        peau = _peau(f.lots[-1][0], pans)
        T = unitaire(np.gradient(q, axis=0))
        dos = np.stack([-T[:, 2] * -s, 0 * T[:, 0], -T[:, 0] * s], 1)             # vers l'extérieur de l'arc, dans son plan
        dos = unitaire(dos)
        if d < 3:
            # La fausse côte : un os plus fin se détache du premier, prend du large vers la rue et le rejoint.
            i0, i1 = int(np.argmin(np.abs(q[:, 2] - 4.3))), int(np.argmin(np.abs(q[:, 0] - 1.75 * s)))
            m = np.linspace(i0, i1, 6).astype(int)
            large = np.array([0.0, 0.62, 1.05, 1.12, 0.72, 0.0])
            g = q[m] - dos[m] * (large + 0.12)[:, None] + np.array([0, 1.0, 0]) * (-y * np.sin(np.linspace(0, math.pi, 6)) * 0.9)[:, None]
            q2, _ = grand_os(f, g, [0.13, 0.17, 0.185, 0.175, 0.15, 0.10], 9, 34, pas=0.30, haut=(s, 0, 0), teinte="#F7E6C8", bouts=False)
            # Entre les deux, des barbules : la dentelle qu'on voit contre le ciel.
            for t in ((0.13, 0.25, 0.37, 0.49, 0.61, 0.73, 0.85) if d == 0 else (0.20, 0.45, 0.70) if d == 1 else ()):
                a = q2[int(t * (len(q2) - 1))]
                k = int(np.clip(np.argmin(np.linalg.norm(q - a, axis=1)) + len(q) * 0.045, 0, len(q) - 1))
                b = q[k]
                f.matiere(OS, IVOIRE_VIEUX)
                f.tube([a, (a + b) / 2 - T[k] * 0.12, b], [0.085, 0.042, 0.095], 6, lisse=7 if d == 0 else None, bouts=False)
            # Les apophyses du dos, coiffées de laiton : elles ne poussent qu'au-dessus des toits.
            for z, lon in ((8.3, 0.42), (9.45, 0.56), (10.45, 0.64), (11.15, 0.54), (11.75 + 0.6 * haut, 0.36)):
                k = int(np.argmin(np.abs(q[:, 2] - z) + (np.arange(len(q)) > len(q) * 0.80) * 9 + (q[:, 0] * s < 0) * 9))
                a = q[k] + dos[k] * rq[k] * 0.62
                b = a + dos[k] * lon + T[k] * lon * 0.62
                f.matiere(OS, IVOIRE)
                f.tube([a - T[k] * 0.16, (a + b) / 2 + dos[k] * lon * 0.10, b], [0.175, 0.100, 0.060], (7 if d == 0 else 5), lisse=7, bouts=d > 0)
                if d == 0:
                    u = unitaire(b - a)
                    x = unitaire(np.cross((0, 1.0, 0), u))
                    f.matiere("laiton")
                    f.tour([(0.074, -0.07), (0.080, -0.03), (0.066, 0.02), (0.074, 0.05), (0.030, 0.10), (0, 0.13)], 8, b, base=np.stack([x, np.cross(u, x), u], 1))
        if d < 2:
            # Colliers de laiton aux articulations.
            for z, larg in ((0.92, 0.24), (4.30, 0.32), (9.85, 0.28)):
                i = int(np.argmin(np.abs(q[:, 2] - z) + (np.arange(len(q)) > len(q) * 0.75) * 9))
                bague(f, q, rq, i, larg, dos[i], 12)
            # La sève : une veine d'ambre remonte les flancs de l'os, se ramifie, et luit la nuit.
            for cote in (-1, 1):
                _veine(f, q, rq, dos, cote, 1.6 + 0.8 * (cote * s > 0), 15.6 - 1.1 * (cote * s > 0), phase=1.3 * s + 2.1 * cote)
            pas = float(np.linalg.norm(q[1] - q[0]))
            _parure(f, peau, pans, pas, [((1.55 + 0.8 * (cote * s > 0)) / pas, cote) for cote in (-1, 1)])
        # Une bannière de chaque côté : l'indigo de la ville, le crème de ses voiles.
        if d < 3:
            def accroche(x):                                                     # le point de la fausse côte au-dessus de l'abscisse x
                return np.array([np.interp(x, np.abs(q2[::-1, 0]), q2[::-1, k]) for k in range(3)])
            _flamme(f, (4.80 * s, 0, 7.50), 0.95, 2.6, INDIGO if s > 0 else CREME, accroche)      # au-dessus du faîte des caravanes, qui frôlent 4,5 m
            # Petites lanternes, à trois hauteurs différentes d'un côté et de l'autre.
            for x, z, h in ((3.35, 8.80, 0.62), (6.35, 4.95, 0.52)) if s > 0 else ((3.80, 8.20, 0.62), (6.50, 4.60, 0.52)):
                c = accroche(x)
                kit.lanterne(f, (c[0], c[1], z - 1.05 * h), h, suspendue=False, pompon=False)
                if d < 2:
                    f.matiere("cuivre_patine", "#8C6A50")
                    f.tube([(c[0], c[1], z - 0.02 * h), c], 0.012, 4, bouts=False)
    _cle(f)
    for s in (-1, 1):
        f.volume((7.55 * s, 0, 0.31), (0.90, 0.90, 0.62))
        f.volume_convexe([(x * s, y, z) for x, z in ((7.12, 0.6), (7.96, 0.6), (8.02, 3.6), (7.20, 3.6)) for y in (-0.28, 0.28)])
        f.volume_convexe([(x * s, y, z) for x, z in ((7.20, 3.6), (8.02, 3.6), (7.80, 6.0), (6.95, 8.4), (6.2, 7.9), (6.95, 5.8)) for y in (-0.32, 0.32)])
        f.volume_convexe([(x * s, y, z) for x, z in ((6.2, 7.9), (6.95, 8.4), (4.6, 11.0), (2.2, 12.1), (2.2, 11.1), (4.5, 9.9)) for y in (-0.38, 0.38)])
    f.volume((0, 0, 11.8), (4.4, 0.9, 1.4))
    if d < 2:                                                                    # six matières : le cuivre des lanternes passe au laiton, la sève au verre qui luit
        reunir(f, {"cuivre_patine": "laiton", "seve": "verre_chaud"})
    else:                                                                        # puis trois
        reunir(f, {m: "toile" for m in (*LOIN, "seve", "bois_sombre")})
    return finir(f, 0.50, 1.1, 0.8, 0.35)


def _cle(f: Forge):
    """La clé : un anneau de laiton pris entre les deux pointes, un œil de jade, et la grande lanterne de l'avenue."""
    d = f.detail
    c = np.array([0.0, 0.0, 11.30])
    R = 0.74
    if d < 3:
        f.matiere("laiton")
        n = (28, 14, 8)[d]
        a = np.arange(n + 1) / n * TAU
        f.tube(np.stack([c[0] + R * np.cos(a), np.full(n + 1, 0.0), c[2] + R * np.sin(a)], 1), [(0.060, 0.095)] * (n + 1), 6, haut=(0, 1, 0), bouts=False)
        f.matiere("jade")
        f.tour([(0, -0.17), (0.20, -0.13), (0.36, -0.02), (0.36, 0.02), (0.20, 0.13), (0, 0.17)], 16, c, base=FACE, seuil=60)
    if d < 2:
        f.matiere("laiton")
        for k in range(8):                                                       # huit rayons, dont quatre longs : l'étoile
            a = TAU * k / 8
            u = np.array([math.cos(a), 0, math.sin(a)])
            f.tube([c + u * 0.30, c + u * (R - 0.04)], [0.050 if k % 2 == 0 else 0.026, 0.012], 4, bouts=False)
    # La grande lanterne : près de deux mètres de nacre, six pans, un pompon de jade.
    h = 1.75
    z = c[2] - R - 0.50 - h * 1.05
    kit.lanterne(f, (0, 0, z), h, suspendue=False, pompon=d == 0, nom="Grande_Lumiere")
    if d < 2:
        f.matiere("cuivre_patine", "#8C6A50")
        f.tube([(0, 0, z + h * 1.03), (0, 0, c[2] - R + 0.02)], 0.030, 6, bouts=False)
        f.matiere("laiton")
        f.tour([(0.03, c[2] - R - 0.40), (0.10, c[2] - R - 0.34), (0.12, c[2] - R - 0.28), (0.04, c[2] - R - 0.18)], 10)
    f.prise("Cle", c)


def _flamme(f: Forge, p, l, h, teinte, accroche):
    """Une longue bannière à deux pointes, pendue sous l'os. Elle se lit des deux sens de l'avenue."""
    p = np.asarray(p, float)
    d = f.detail
    f.matiere("laiton")
    if d < 2:
        f.tube([p + (-l * 0.60, 0, 0), p + (l * 0.60, 0, 0)], 0.026, 6)
        for k in (-0.42, 0.42):
            f.matiere("cuivre_patine", "#8C6A50")
            f.tube([p + (k * l, 0, 0), accroche(abs(p[0] + k * l * 0.9))], 0.008, 3, bouts=False)
    c0, c1 = lineaire(teinte), lineaire(CREME if teinte == INDIGO else INDIGO)

    def drap(u, v):
        w = 1 - v
        bas = h * (0.80 + 0.20 * np.abs(2 * u - 1) ** 1.3)
        return p[0] + (u - 0.5) * l * (1 - 0.10 * w), p[1] + 0.13 * np.sin(w * 4.4 + u * 1.6) * w, p[2] - w * bas

    def raies(u, v):
        t = np.abs(2 * u - 1)
        w = 1 - v
        k = (t > 0.80) | ((w > 0.80) & (w < 0.86) & (t < 0.8)) | (w < 0.05)
        c = np.where(k[..., None], c1, c0) if d < 2 else np.broadcast_to(c0 * 0.94 + c1 * 0.06, t.shape + (3,))      # de loin, la maille ne tient plus le liseré
        return c * (0.90 + 0.10 * np.cos(w * 4.4 + u * 1.6))[..., None]
    f.matiere("toile")
    f.nappe(drap, 8, 14, recto_verso=True, teinte=raies)
    if d < 2:                                                                    # l'étoile de la ville, des deux côtés
        for y in (-1, 1):
            b = FACE if y < 0 else np.array([[-1.0, 0, 0], [0, 0, 1.0], [0, 1.0, 0]])
            kit.etoile(f, p + (0, y * 0.055 + 0.13 * math.sin(0.40 * 4.4 + 0.8) * 0.40, -h * 0.40), 0.30, relief=0.02, base=b)


def cote_ruelle(d=0):
    """La même idée pour une rue étroite : une grande côte se penche par-dessus une petite, et tend sa lanterne."""
    f = Forge("SM_AEL_OST_Cote_Ruelle", d, 43)
    for s in (-1, 1):
        _socle(f, 4.10 * s, 0.56, 0.46)
    longue = [(4.08, 0, 0.15), (4.12, 0, 1.3), (4.16, 0, 2.7), (3.90, 0.03, 4.2), (3.05, 0.08, 5.60), (1.60, 0.12, 6.52), (-0.10, 0.12, 6.76), (-1.55, 0.10, 6.36), (-2.35, 0.08, 5.70)]
    courte = [(-4.08, 0, 0.15), (-4.13, 0, 1.3), (-4.18, 0, 2.6), (-3.96, -0.03, 4.0), (-3.30, -0.08, 5.15), (-2.35, -0.10, 5.98), (-1.25, -0.12, 6.46), (-0.45, -0.12, 6.42)]
    q, rq = grand_os(f, longue, [0.21, 0.185, 0.195, 0.215, 0.215, 0.19, 0.155, 0.095, 0.02], 10, 40, pas=0.27, haut=(1, 0, 0), bouts=False)
    q2, r2 = grand_os(f, courte, [0.21, 0.185, 0.195, 0.205, 0.185, 0.14, 0.085, 0.02], 10, 30, pas=0.27, haut=(-1, 0, 0), bouts=False)
    if d < 2:
        for ligne, r, z, sx in ((q, rq, 0.70, 1), (q, rq, 3.3, 1), (q2, r2, 0.70, -1), (q2, r2, 3.05, -1)):
            bague(f, ligne, r, int(np.argmin(np.abs(ligne[:, 2] - z))), 0.15, (sx, 0, 0), 10, jonc=0.013)
        # Les deux os sont liés à la mode des marins : trois tours de corde là où ils se croisent.
        f.matiere("corde")
        for k in (-1, 0, 1):
            c = np.array([-1.32 + 0.09 * k, 0.0, 6.44 + 0.03 * k])
            a = np.linspace(0, TAU, 11)
            f.tube(np.stack([c[0] + 0.02 * np.sin(a), 0.225 * np.cos(a), c[2] + 0.165 * np.sin(a)], 1), 0.022, 5, bouts=False)
    if d < 3:                                                                    # trois épines sur le dos de la grande
        T = unitaire(np.gradient(q, axis=0))
        for x, lon in ((3.35, 0.28), (2.35, 0.34), (1.25, 0.28)):
            k = int(np.argmin(np.abs(q[:, 0] - x) + (q[:, 2] < 3) * 9))
            dos = np.array([T[k][2], 0, -T[k][0]])
            a_ = q[k] + dos * rq[k] * 0.6
            b_ = a_ + dos * lon + T[k] * lon * 0.6
            f.matiere(OS, IVOIRE)
            f.tube([a_ - T[k] * 0.09, (a_ + b_) / 2 + dos * lon * 0.1, b_], [0.10, 0.058, 0.034], 6, lisse=7, bouts=d > 0)
            if d == 0:
                u = unitaire(b_ - a_)
                e = unitaire(np.cross((0, 1.0, 0), u))
                f.matiere("laiton")
                f.tour([(0.042, -0.04), (0.048, -0.01), (0.040, 0.02), (0.018, 0.06), (0, 0.075)], 7, b_, base=np.stack([e, np.cross(u, e), u], 1))
    # Lanternes : la grande au milieu de la rue, une petite plus loin.
    for x, z, lon, h in ((-0.06, 6.64, 0.62, 0.74), (2.62, 5.90, 0.55, 0.50)):
        kit.lanterne(f, (x, 0.10, z - lon - 1.05 * h), h, suspendue=False, pompon=d == 0 and h > 0.6)
        if d < 2:
            f.matiere("cuivre_patine", "#8C6A50")
            f.tube([(x, 0.10, z - lon), (x, 0.10, z)], 0.012, 4, bouts=False)
    for s in (-1, 1):
        f.volume((4.10 * s, 0, 0.23), (0.56, 0.56, 0.46))
        f.volume_convexe([(x * s, y, z) for x, z in ((3.88, 0.45), (4.32, 0.45), (4.38, 2.7), (3.96, 2.7)) for y in (-0.16, 0.16)])
        f.volume_convexe([(x * s, y, z) for x, z in ((3.96, 2.7), (4.38, 2.7), (4.12, 4.2), (3.2, 5.75), (2.8, 5.35), (3.68, 4.0)) for y in (-0.2, 0.2)])
    f.volume_convexe([(x, y, z) for x, z in ((3.2, 5.75), (2.8, 5.35), (1.5, 6.3), (-0.1, 6.55), (-3.0, 5.1), (-3.4, 5.4), (-0.1, 6.95), (1.6, 6.75)) for y in (-0.24, 0.26)])
    reunir(f, LOIN if d >= 2 else {"cuivre_patine": "laiton", "corde": "toile"})
    return finir(f, 0.50, 0.7, 0.6, 0.35)


# ------------------------------------------------------------------------------------------------ au-dessus des têtes
def _lampion(d, couleur=None):
    """Une petite lanterne de fête : nacre à six pans, chapeau et fond de laiton."""
    def faire(g):
        g.matiere("verre_chaud", couleur)
        g.tour([(0.058, 0.03), (0.100, 0.10), (0.108, 0.17), (0.072, 0.25)], 6, facettes=True)
        g.matiere("laiton")
        g.tour([(0.080, 0.245), (0.092, 0.262), (0.030, 0.315), (0.0, 0.325)], 6, facettes=True)
        g.tour([(0, -0.012), (0.034, 0.008), (0.064, 0.030)], 6, facettes=True)
    return gabarit(faire, d)


def guirlande(d=0):
    """Quatorze mètres de lanternes et de fanions, tendus à six mètres entre deux façades."""
    f = Forge("SM_AEL_OST_Guirlande", d, 61)
    a = f.alea
    ligne = lambda t: np.stack([-7 + 14 * t, 0.05 * np.sin(t * 9), 6.0 - 0.95 * 4 * t * (1 - t) - 0.06 * np.sin(t * 5 + 0.6)], -1)
    n = (28, 14, 7, 4)[d]
    q = ligne(np.linspace(0, 1, n + 1))
    f.matiere("corde")
    f.tube(q, 0.014 if d < 3 else 0.03, 4 if d == 0 else 3, bouts=False)
    if d < 2:                                                                    # les deux attaches
        f.matiere("laiton")
        for s in (-1, 1):
            f.tour([(0.050, 0), (0.050, 0.02), (0.018, 0.035), (0.018, 0.09), (0, 0.10)], 8, (7.0 * s, 0, 6.0), base=_vers_x(-s))
    # Neuf lanternes, une plus grosse au milieu ; leurs fils n'ont pas la même longueur.
    t = np.array([0.07, 0.18, 0.285, 0.39, 0.50, 0.605, 0.715, 0.82, 0.93])
    p = ligne(t)
    fil = np.array([0.10, 0.20, 0.12, 0.24, 0.16, 0.26, 0.11, 0.19, 0.12])
    e = np.array([1.0, 1.15, 0.95, 1.2, 1.75, 1.1, 1.0, 1.2, 0.95])
    if d < 3:
        semer(f, _lampion(d), p - np.stack([0 * t, 0 * t, fil + 0.32 * e], 1), tours=a.uniform(0, 60, 9), echelles=e)
        if d < 2:
            f.matiere("corde")
            for k in range(9):
                f.tube([p[k], p[k] - (0, 0, fil[k])], 0.006, 3, bouts=False)
    else:
        f.matiere("verre_chaud")
        for k in (1, 4, 7):
            f.boite(p[k] - (0, 0, 0.36), (0.3, 0.3, 0.36))
    for k in (1, 4, 7):
        f.prise(f"Lumiere_{k:02d}", p[k] - (0, 0, fil[k] + 0.18))
    # Les fanions : triangles, queues d'aronde et feuilles, entre les lanternes.
    f.matiere("toile")
    couleurs = [INDIGO, CREME, "#C96B4A", INDIGO, CREME, "#6F9C8C"]
    m = (36, 24, 12, 0)[d]
    P, N, U, T = [], [], [], []
    for k in range(m):
        t0, t1 = (k + 0.14) / m, (k + 0.86) / m
        if np.abs(t - (t0 + t1) / 2).min() < 0.012 and d < 2:
            continue
        A, B = ligne(t0), ligne(t1)
        h = a.uniform(0.34, 0.46) * (1 if d == 0 else 1.2)
        vent = np.array([0, a.uniform(-0.10, 0.16), 0])
        C = (A + B) / 2 - (0, 0, h) + vent
        c = lineaire(couleurs[k % 6]) * a.uniform(0.85, 1.05)
        M0, M1 = A * 0.5 + C * 0.5 - vent * 0.35, B * 0.5 + C * 0.5 - vent * 0.35
        for tri in ((A, M0, B), (M0, M1, B), (M0, C, M1)) if d == 0 else ((A, C, B),):
            g = np.array(tri)
            P.append(g), N.append(np.tile(unitaire(np.cross(g[1] - g[0], g[2] - g[0])), (3, 1))), U.append(g[:, [0, 2]]), T.append(np.tile(np.clip(c, 0, 1), (3, 1)))
    if P:
        f.poser(np.array(P), np.array(N), np.array(U), teinte=np.array(T))
    if d >= 2:
        reunir(f, {"laiton": "corde"})
    return f


def _vers_x(s):
    """Base dont l'axe z regarde s·x."""
    z = np.array([float(s), 0, 0])
    x = np.array([0, 0, 1.0])
    return np.stack([x, np.cross(z, x), z], 1)


def linge(d=0):
    """Huit mètres de corde à linge entre deux fenêtres : draps, chemises, bas dépareillés."""
    f = Forge("SM_AEL_OST_Linge", d, 63)
    a = f.alea
    ligne = lambda t: np.stack([-4 + 8 * t, 0 * t, 5.35 - 0.42 * 4 * t * (1 - t)], -1)
    f.matiere("corde")
    q = ligne(np.linspace(0, 1, (18, 9, 5, 3)[d]))
    f.tube(q, 0.010 if d < 3 else 0.02, 4 if d == 0 else 3, bouts=False)
    if d < 2:
        f.tube(q + (0, 0.05, 0.16) * np.linspace(1, 1, len(q))[:, None], 0.010, 3, bouts=False)      # la corde de retour, sur ses poulies
        f.matiere("laiton")
        for s in (-1, 1):
            f.tour([(0, -0.02), (0.085, -0.02), (0.060, -0.008), (0.060, 0.008), (0.085, 0.02), (0, 0.02)], 10, (3.98 * s, 0.025, 5.43), base=FACE)
    blanc, ecru = "#F6EFE2", "#E9DCC4"

    def piece(x, contour, teinte, plis=0.06, seg=(6, 7)):
        """Une pièce de linge : contour(v) -> demi-largeur gauche et droite, v de 0 (corde) à 1 (bas)."""
        t0 = (x + 4) / 8
        haut = ligne(t0)
        ph = a.uniform(0, 6)
        h = contour["h"]

        def drap(u, v):
            w = 1 - v
            g, r = np.interp(w, contour["v"], contour["g"]), np.interp(w, contour["v"], contour["d"])
            xx = x - g + (g + r) * u
            pente = np.interp(xx, [-4, 0, 4], [5.35, 5.35 - 0.42, 5.35])
            return xx, plis * np.sin(xx * 9 + ph) * (0.25 + w) + 0.10 * w * w * np.sin(ph), pente - 0.02 - w * h
        f.matiere("toile", teinte)
        f.nappe(drap, *seg, recto_verso=True)
        if d == 0:
            f.matiere("bois_sombre", "#C9A98C")
            for k in (0.12, 0.88):
                g, r = contour["g"][0], contour["d"][0]
                xx = x - g + (g + r) * k
                f.boite((xx, 0, np.interp(xx, [-4, 0, 4], [5.35, 4.93, 5.35]) + 0.01), (0.014, 0.022, 0.075), 0)
    droit = lambda g, h: {"v": [0, 1], "g": [g, g], "d": [g, g], "h": h}
    if d < 3:
        piece(-2.72, droit(0.62, 1.18), blanc)                                   # un drap
        piece(-1.30, droit(0.30, 0.62), INDIGO)                                  # une serviette
        chemise = {"v": [0, 0.02, 0.30, 0.34, 1], "g": [0.42, 0.46, 0.40, 0.22, 0.25], "d": [0.42, 0.46, 0.40, 0.22, 0.25], "h": 0.74}
        piece(-0.32, chemise, ecru, 0.03)
        piece(0.72, chemise, "#C97F5C", 0.03)
        if d < 2:
            for x, c in ((1.40, "#6F9C8C"), (1.60, "#6F9C8C"), (1.86, "#D9B25A")):   # deux bas qui vont ensemble, un qui a perdu le sien
                piece(x, {"v": [0, 0.60, 0.70, 1], "g": [0.055, 0.050, 0.05, 0.05], "d": [0.055, 0.050, 0.13, 0.12], "h": 0.40}, c, 0.008, (2, 5))
        piece(2.78, droit(0.52, 0.95), "#D9DEEA")
    else:
        for x, g, h, c in ((-2.72, 0.62, 1.18, blanc), (0.2, 0.9, 0.7, "#D9B08C"), (2.78, 0.52, 0.95, "#D9DEEA")):
            f.matiere("toile", c)
            z = float(ligne((x + 4) / 8)[2])
            f.polygone([(x - g, 0, z - h), (x + g, 0, z - h), (x + g, 0, z), (x - g, 0, z)])
    if d >= 2:
        reunir(f, {"laiton": "corde", "bois_sombre": "corde"})
    return f


CATALOGUE = {
    "SM_AEL_OST_Lampadaire": Actif(lampadaire, 3000, ecrans=(1.0, 0.30, 0.10, 0.03), note="prises Balancier et Lumiere_00"),
    "SM_AEL_OST_Lampadaire_Double": Actif(lampadaire_double, 3000, ecrans=(1.0, 0.30, 0.10, 0.03), note="Grande Ligne ; bras le long de Y ; prises Balancier, Lumiere_00 et Lumiere_01"),
    "SM_AEL_OST_Balancier": Actif(balancier, 120, lods=(0, 1), ecrans=(1.0, 0.05), collision="aucune", note="s'accroche à la prise Balancier des lampadaires ; rotation autour de Y"),
    "SM_AEL_OST_Cote_Avenue": Actif(cote_avenue, 14000, ecrans=(1.0, 0.40, 0.14, 0.04), note="tous les quarante mètres de la Grande Ligne : positions dans sol_plan.Plan.cotes()"),
    "SM_AEL_OST_Cote_Ruelle": Actif(cote_ruelle, 6000, ecrans=(1.0, 0.40, 0.14, 0.04), note="rues de 6 à 8 m : positions dans sol_plan.Plan.cotes()"),
    "SM_AEL_OST_Guirlande": Actif(guirlande, 3000, ecrans=(1.0, 0.35, 0.12, 0.04), collision="aucune"),
    "SM_AEL_OST_Linge": Actif(linge, 2000, ecrans=(1.0, 0.35, 0.12, 0.04), collision="aucune"),
}
