"""La Tour de l'Heure : quarante-six mètres de pierre bleue, de bois cintré et de laiton, enroulés autour d'une épine du Titan.

De bas en haut : le porche aux quatre arches, où pendent les poids de l'horloge ; le fût évasé, sa fente vitrée et son balancier
de métronome ; la galerie ; le col, où l'os est nu et porte tout ; la tête et ses quatre cadrans sous leurs paupières d'écailles ;
la chambre des cloches, dont le quatrième poteau est l'os ; la coquille du toit ; et la crosse, qui tient les anneaux.

Tout monte en tournant dans le même sens : les jupes de toit, les ceintures du fût, la lame, la spire du toit.
"""
from __future__ import annotations

import math

import numpy as np

from ..commun import kit
from ..commun.forge import TAU, Forge, arc, bezier, cercle, lineaire, lisser, rotation, unitaire
from ..commun.kit import CARRE, FACADE, baie, case, courbe, etoile
from .monuments_outils import (BLEU, BRONZE, IVOIRE, NUIT, OS, VERT, Os, S, anneau, assises, bandeau, bras, claveaux, collier, contour_ferme, cycle, ecailles, fanal, finir, grain,
                               limon, octogone, ossature, pan_loin, rambarde, rentrer, vagues, volute)


# ================================================================================================ la Tour de l'Heure
def fut(z):
    """Distance de l'axe aux grandes faces du fût : il s'évase vers le pied comme un tronc."""
    return 2.55 + 1.65 * np.clip((18.6 - np.asarray(z, float)) / 13.2, 0, 1) ** 1.6


PAN = 0.66                # demi-longueur d'une grande face, en part de sa distance à l'axe
Z_PORCHE, Z_GALERIE, Z_TETE, Z_CLOCHES, Z_TOIT = 5.4, 18.6, 26.6, 34.3, 38.8
CADRAN_Z, CADRAN_Y, CADRAN_R = 30.3, 3.98, 2.6
TOIT_LOIN = "#32464F"        # les ardoises vues de loin : leur bleu, moins l'ombre que chaque écaille fait à sa voisine


def _polaire(r, az, z):
    a = np.radians(np.asarray(az, float))
    return np.stack(np.broadcast_arrays(np.asarray(r, float) * np.cos(a), np.asarray(r, float) * np.sin(a), z), -1)


HEURES = [(0.590 + 0.385 * (k / 11) ** 0.92, 0.15, 1.15 - 0.072 * k) for k in range(12)]      # les douze vertèbres : place, relief, longueur


def epine():
    """La lame du Titan, du pavé à la crosse. Au-dessus des cadrans, douze vertèbres la cerclent : une par heure."""
    z = [-0.8, 1.2, 3.4, 5.6, 8.2, 11, 14, 17.5, 20.5, 23, 25.5, 28, 31, 34.5, 38, 41.5]
    r = [5.75, 5.42, 5.10, 4.95, 4.10, 3.65, 3.25, 2.55, 1.75, 1.45, 2.35, 3.65, 4.70, 5.10, 5.10, 4.85]
    az = np.array([225, 225, 224, 220, 210, 194, 172, 145, 118, 88, 62, 50, 45, 45, 45, 45])
    crosse = [(3.95, 45.2), (2.40, 48.55), (0.05, 50.46), (-2.35, 50.32), (-3.95, 48.6), (-3.95, 46.4), (-2.75, 45.30)]
    p = np.vstack([_polaire(r, az, z), [(q * 0.7071, q * 0.7071, h) for q, h in crosse]])
    a = [1.75, 1.35, 1.15, 1.10, 1.15, 1.20, 1.25, 1.40, 1.55, 1.60, 1.50, 1.40, 1.35, 1.30, 1.25, 1.20, 1.10, 0.96, 0.80, 0.62, 0.44, 0.28, 0.05]
    b = [0.75, 0.78, 0.68, 0.64, 0.64, 0.66, 0.72, 0.90, 1.05, 1.05, 0.95, 0.80, 0.72, 0.68, 0.62, 0.52, 0.44, 0.36, 0.29, 0.22, 0.16, 0.11, 0.03]
    ang = list(az[:14] - 225.0) + [-196, -226, -254, -268, -270, -270, -270, -270, -270]
    lame = Os(p, a, b, ang, cap=(0.7071, -0.7071, 0), gorge=0.42, vif=1.30, anneaux=0.05, n=220, stries=0.13, noeuds=HEURES)
    return lame


def _anneaux_lame(d):
    """Où couper la lame : régulièrement en bas, serré autour de chaque vertèbre en haut."""
    if d >= 2:
        return np.linspace(0, 1, 37 if d == 2 else 16)
    t = list(np.linspace(0, 0.57, 62 if d == 0 else 30)) + list(np.linspace(0.575, 1.0, 36 if d == 0 else 14)) + [0.988]
    for ou, _, large in HEURES:
        t += [ou + q * large / 63.5 for q in ((-1.0, -0.5, -0.18, 0.02, 0.20, 0.42) if d == 0 else (-0.9, 0.0, 0.42))]
    t = np.array(sorted(t))
    return t[np.concatenate([[True], np.diff(t) > (0.0022 if d == 0 else 0.006)])]


def racines(lame):
    """Les trois racines d'angle : deux finissent en consoles sous la galerie, la dernière rejoint la lame."""
    out = []
    for az, fin in ((315, None), (45, None), (135, 19.5)):
        c, s = math.cos(math.radians(az)), math.sin(math.radians(az))
        zz = [-0.8, 1.1, 3.2, 5.5, 8.0, 11.5, 15.5]
        rr = [5.50, 5.24, 5.09, 4.95] + [float(fut(q)) * 1.174 + 0.04 for q in zz[4:]]
        p = [(c * q, s * q, h) for q, h in zip(rr, zz)]
        if fin is None:
            p += [(c * 3.35, s * 3.35, 17.6), (c * 4.05, s * 4.05, 18.5)]
        else:
            j = int(np.argmin(np.abs(lame.c[:, 2] - fin)))
            p += [(c * 2.95, s * 2.95, 17.6), tuple(lame.c[j])]
        a = [0.95, 0.82, 0.62, 0.52, 0.48, 0.45, 0.42, 0.38, 0.16 if fin is None else 0.4]
        b = [0.62, 0.50, 0.42, 0.40, 0.38, 0.36, 0.34, 0.32, 0.14 if fin is None else 0.4]
        out.append(Os(p, a, b, 0, cap=(c, s, 0), gorge=0.30, vif=1.15, anneaux=0.045, n=90, stries=0.15))
    return out


def orteils():
    """Les petites racines qui rampent sur le pavé autour des grandes. Elles restent dans l'emprise."""
    out = []
    for az, r0, dev, l in ((225, 5.5, -17, 1.0), (225, 5.4, 18, 1.0), (315, 5.5, -13, 0.8), (315, 5.4, 14, 1.0), (45, 5.5, 13, 0.9), (45, 5.4, -14, 1.0), (135, 5.5, 15, 1.0), (135, 5.4, -13, 0.8)):
        p = [_polaire(r0 - 0.35, az + dev * 0.25, 1.25 * l), _polaire(r0 + 0.05, az + dev * 0.62, 0.62 * l), _polaire(r0 + 0.42, az + dev, 0.12), _polaire(min(6.42, r0 + 0.80), az + dev * 1.35, -0.22)]
        out.append(Os(p, [0.42, 0.33, 0.24, 0.10], [0.36, 0.27, 0.18, 0.08], 0, cap=(0, 0, 1.0), n=30))
    return out


def _porche(f: Forge):
    """Le pied : quatre arches basses où l'on passe, des bancs, et au milieu les poids de l'horloge qui descendent de la voûte."""
    h0, w0, e, l, ht, v = 4.35, 2.87, 0.85, 3.0, 3.35, 0.72
    f.prise("Lumiere_Porche", (0, 0, 4.60))                       # sous l'œil d'ambre, entre les câbles des poids
    if f.detail >= 3:
        for k in range(4):
            with f.repere(tour=90 * k), f.repere((0, -h0, 0)):
                f.matiere("calcaire_taille", BLEU)
                f.prisme([(-w0, 0), (-l / 2, 0), (-l / 2, 2.6), (-0.8, ht), (0.8, ht), (l / 2, 2.6), (l / 2, 0), (w0, 0), (w0, Z_PORCHE), (-w0, Z_PORCHE)], -1.2, 0, base=FACADE, sans=("bas",))
                f.matiere("calcaire_lisse")
                f.polygone([(-w0, -0.12, 4.9), (w0, -0.12, 4.9), (w0, -0.30, Z_PORCHE), (-w0, -0.30, Z_PORCHE)])
            with f.repere(tour=90 * k + 45):
                f.matiere("calcaire_taille", NUIT)
                f.polygone([(-1.05, -4.7, 0), (1.05, -4.7, 0), (1.05, -4.7, Z_PORCHE), (-1.05, -4.7, Z_PORCHE)])
        return
    n = cycle(f, 14, 8, 4)
    for k in range(4):
        with f.repere(tour=90 * k), f.repere((0, -h0, 0)):
            cintre = baie(l, ht, v, n)[2:]
            f.matiere("calcaire_taille", BLEU)
            f.prisme([(-w0, 0), (-l / 2, 0)] + cintre[::-1] + [(l / 2, 0), (w0, 0), (w0, Z_PORCHE), (-w0, Z_PORCHE)], -e, 0, base=FACADE)
            claveaux(f, l, ht, v, 13, 0.44, 0.08, 0.10)
            if f.detail < 2:
                for s in (-1, 1):
                    assises(f, s * (l / 2 + 0.28), 0.46, 2.14, 0.56, 0.10, 0.42, cote=-s)
                    assises(f, s * (w0 - 0.24), 0.46, 4.0, 0.52, 0.09, 0.50, cote=s)
                    f.matiere("calcaire_lisse")
                    f.boite((s * (l / 2 + 0.27), -0.08, 2.24), (0.74, 0.36, 0.17), 0.03, sans=("+y",))
                    # Le banc : une dalle d'ivoire usée au milieu, sur un socle de pierre bleue.
                    f.boite((s * 2.22, -0.27, 0.45), (1.28, 0.56, 0.09), 0.025, sans=("+y",))
                    f.matiere("calcaire_taille", NUIT)
                    f.boite((s * 2.22, -0.20, 0.205), (1.14, 0.40, 0.41), 0.02, sans=("-z", "+y"))
                    bras(f, (s * 2.36, -0.09, 3.06), 0.52, 0.62)
                f.matiere("calcaire_lisse", "#C9D2DC")
                f.boite((0, -0.03, 4.50), (2 * w0, 0.10, 0.74), 0.0, sans=("+y",))
                vagues(f, -w0 + 0.1, (w0 - 0.1) if k != 3 else -0.35, 4.22, 0.52, 0.17, teinte=IVOIRE)
        with f.repere(tour=90 * k + 45):
            # Les pans coupés sont à l'os : la maçonnerie s'y retire, et les moulures s'arrêtent au bord.
            f.matiere("calcaire_taille", NUIT)
            f.boite((0, -4.3, Z_PORCHE / 2), (2.4, 0.8, Z_PORCHE), 0, sans=("-z", "+z"))
    for k in range(4):
        with f.repere(tour=90 * k), f.repere((0, -h0, 0)):
            for z, ht2, av in ((4.02, 0.16, 0.16), (5.02, 0.22, 0.20), (5.28, 0.26, 0.36)) if f.detail < 2 else ((5.2, 0.4, 0.34),):
                kit.moulure(f, [(-w0 + av * 0.2, 0, z), (w0 - av * 0.2, 0, z)], ht2, av, "calcaire_lisse", "#E9EDF0" if z > 5.2 else None)
    f.matiere("calcaire_taille", NUIT)
    f.prisme(octogone(h0, w0 - 0.35), Z_PORCHE - 0.05, Z_PORCHE + 0.02, sans=("bas", "cotes"))
    if f.detail >= 2:
        return
    # Le sol du porche et son étoile de laiton.
    i0 = len(f.lots)
    f.matiere(OS, "#D9D2C6")                                  # ici on n'a pas pavé : c'est l'os lui-même, poli par les pas
    f.prisme(cercle(6.44, cycle(f, 36, 24)), -0.02, 0.05, 0.012, sans=("bas",))
    grain(f, i0)
    f.matiere("laiton", "#D9B98A")
    f.tour([(3.02, 0.055), (3.00, 0.072), (2.90, 0.072), (2.88, 0.055)], cycle(f, 32, 28), seuil=20)
    etoile(f, (0, 0, 0.05), 2.75, 8, 0.045, base=np.eye(3), creux=0.34)
    # La voûte, ses nervures de bois et son œil, d'où pendent les poids.
    profil = [(3.62, 3.2), (3.30, 4.05), (2.50, 4.70), (1.55, 4.98), (0.95, 5.02)]
    pts = [[(r * math.cos(a) / math.cos(math.pi / 8), r * math.sin(a) / math.cos(math.pi / 8), z) for a in np.arange(8) * math.pi / 4 + math.pi / 8] for r, z in profil]
    f.matiere("calcaire_lisse", "#D5DBE0", ombre=0.86)
    for bas, haut in zip(pts[:-1], pts[1:]):
        for i in range(8):
            j = (i + 1) % 8
            f.polygone([bas[j], bas[i], haut[i], haut[j]])
    f._ombre = 1.0
    for i in range(8):
        courbe(f, [np.array(q[i]) * (0.97, 0.97, 1) - (0, 0, 0.03) for q in pts], 0.20, 0.20, cycle(f, 8, 6), bouts=False, section=CARRE)
    f.matiere("laiton")
    f.tour([(0.86, 5.10), (0.86, 4.93), (0.98, 4.88), (1.10, 4.93), (1.10, 5.04)], 20, seuil=50)
    f.matiere("verre_chaud", "#C89058")
    f.polygone([(0.95 * math.cos(-a), 0.95 * math.sin(-a), 5.09) for a in np.arange(12) / 12 * TAU])
    for x, y, z, r, lo in ((0.42, 0.12, 2.75, 0.25, 1.25), (-0.36, 0.34, 3.30, 0.19, 0.95), (-0.18, -0.42, 3.62, 0.21, 0.80)):
        f.matiere("laiton", BRONZE)
        f.tour([(0, z), (r * 0.90, z), (r, z + 0.04), (r, z + 0.13), (r * 0.88, z + 0.17), (r * 0.88, z + lo - 0.16), (r, z + lo - 0.12), (r, z + lo - 0.03), (r * 0.80, z + lo), (0.06, z + lo + 0.05), (0.04, z + lo + 0.16)], cycle(f, 14, 8), (x, y, 0), seuil=30)
        f.tube([(x, y, z + lo + 0.05), (x, y, 5.09)], 0.022, 4, bouts=False)


def _jupe(f: Forge, k, zh, chute=1.45, avance=1.50, ouvre=0.55, limite=None):
    """Un pan de toit d'écailles sur une face du fût, bords relevés. Les quatre montent en tournant, comme tout le reste.
    `limite` : abscisse où l'os coupe le pan ; de ce côté, ni corne ni relèvement."""
    hz = float(fut(zh)) if zh > Z_PORCHE + 0.3 else 4.2
    he = float(fut(zh - chute)) if zh - chute > Z_PORCHE else 4.35
    we = PAN * he
    with f.repere(tour=90 * k):
        def pan(u, v):
            u, v = np.asarray(u, float), np.asarray(v, float)
            l = PAN * hz + (we + ouvre - PAN * hz) * v
            x = -l + (l + (l if limite is None else np.minimum(l, limite + 0.35 * (1 - v)))) * u
            bout = np.abs(x / l) ** 3 * (1.0 if limite is None else np.where(x > 0, 0.25, 1.0))
            return x, -(hz + (he + avance - hz) * v ** 0.92), zh - chute * (1 - (1 - v) ** 1.55) + 0.34 * bout * v ** 2 + 0.10 * v ** 6
        if f.detail >= 2:
            pan_loin(f, pan, *((5, 2) if f.detail == 2 else (2, 1)), TOIT_LOIN, 0.14)
            return
        f.matiere("tuile", S.toits[0])
        f.couverture(pan, 13, 5, epaisseur=0.05, leve=0.09, teintes=list(S.toits))
        f.matiere("bois_sombre", "#B9A090")
        dessous = lambda u, v: tuple(np.asarray(q) + o for q, o in zip(pan(u, v), (0, 0.02, -0.075)))
        f.nappe(dessous, 6, 4)
        # Rives, égout et chevrons.
        t = np.linspace(0, 1, cycle(f, 7, 4))
        for u in (0.0, 1.0):
            q = np.stack(pan(np.full(len(t), u), t), 1) + (0, 0, 0.02)
            f.matiere("bois_sombre", S.bois[0])
            f.tube(q, [(0.05, 0.11)] * len(t), section=CARRE, seuil=30)
        t = np.linspace(0, 1, cycle(f, 11, 7))
        f.tube(np.stack(pan(t, np.full(len(t), 0.985)), 1) + (0, 0.05, -0.10), [(0.045, 0.085)] * len(t), section=CARRE, seuil=30)
        f.matiere("tuile", S.toits[2])
        f.tube(np.stack(pan(t, np.full(len(t), 0.0)), 1) + (0, -0.05, 0.05), [(0.11, 0.09)] * len(t), 6, bouts=True)
        if f.detail == 0:
            f.matiere("bois_sombre", S.bois[1])
            for u in np.linspace(0.07, 0.93, 8):
                a, b = (np.array([float(x) for x in pan(u, q)]) - (0, 0, 0.16) for q in (0.45, 0.97))
                f.poutre(a, b, 0.09, 0.12, 0)
            f.matiere("laiton")
            for u in (0.0, 1.0) if limite is None else (0.0,):
                c = np.array([float(x) for x in pan(u, 1.0)])
                s = -1 if u == 0 else 1
                f.tube([c + (0, 0.05, 0), c + (s * 0.16, -0.06, 0.05), c + (s * 0.24, -0.09, 0.20), c + (s * 0.15, -0.06, 0.30)], [0.055, 0.045, 0.03, 0.012], 5, lisse=7)
        if zh - chute < Z_PORCHE:
            # Devant, le pan repose sur la corniche du porche : des modillons suffisent.
            f.matiere("bois_sombre", S.bois[0])
            for x in np.linspace(-0.84, 0.84, 6):
                f.boite((x * we, -he - 0.62, zh - chute + 0.06), (0.17, 0.60, 0.20), 0.02, fil="y")
            return
        for x in (-0.62, 0.62) if limite is None else (-0.62, 0.05):
            f.matiere("bois_sombre", S.bois[0])
            y0 = -he + 0.04
            z0 = zh - chute - 0.05
            courbe(f, [(x * we, y0, z0 - 0.75), (x * we, y0 - 0.28, z0 - 0.42), (x * we, y0 - avance * 0.78, z0 + 0.02)], 0.15, 0.17, cycle(f, 8, 5), haut=(1, 0, 0), section=CARRE)


JUPES = {0: 6.75, 3: 7.50, 2: 8.25, 1: 9.0}       # hauteur du haut de chaque pan : devant, bâbord, derrière, tribord


def _goutte(n, ajout=0.0, z0=7.35, z1=16.4, w=1.12):
    """La fente du balancier : une goutte renversée, étroite en bas, ronde en haut. Contour direct, dans le plan de la façade."""
    d = np.vstack([bezier((0.10, z0, 0), (0.34, z0 + 3.2, 0), (w, z1 - 4.8, 0), (w, z1 - w * 1.15, 0), n),
                   bezier((w, z1 - w * 1.15, 0), (w, z1 - 0.45, 0), (w * 0.58, z1, 0), (0, z1, 0), max(3, n // 2))[1:]])[:, :2]
    if ajout:
        t = np.gradient(d, axis=0)
        nn = np.stack([t[:, 1], -t[:, 0]], 1) / np.linalg.norm(t, axis=1)[:, None]
        d = d + nn * ajout
        d[-1, 0] = 0
    g = d[-2::-1] * (-1, 1)
    return np.vstack([d, g])


def _fut(f: Forge):
    """Le fût : pierre bleue en bas, pans de bois cintrés au-dessus, une fente de verre devant, et des jours qui montent en tournant."""
    n = cycle(f, 9, 4, 9, 1)                                   # au niveau 2, trois rangs par zone : le galbe reste derrière la charpente
    penche = lambda p: np.stack([p[:, 0], p[:, 1] - fut(p[:, 2]), p[:, 2]], 1)
    zc = 9.0
    zs = [Z_PORCHE, zc, Z_GALERIE]
    for k in range(4):
        with f.repere(tour=90 * k), f.courbe(penche):
            for z0, z1 in zip(zs[:-1], zs[1:]):
                f.matiere(*(("calcaire_taille", BLEU) if z0 < 6 else ("calcaire_lisse", "#B9C5D2")))
                if k or f.detail >= 2:
                    f.nappe(lambda u, v, z0=z0, z1=z1: ((2 * u - 1) * PAN * fut(z0 + (z1 - z0) * v), 0 * u, z0 + (z1 - z0) * v), 2, n)
                else:
                    zz = np.linspace(z0, z1, n + 1)
                    g = _goutte(cycle(f, 14, 8))
                    # La goutte traverse deux zones : on coupe son contour à la hauteur de la ceinture.
                    if z0 < 7.35 < z1:
                        haut_d = [q for q in g[:len(g) // 2 + 1] if q[1] < z1]
                        w1 = np.interp(z1, [q[1] for q in g[:len(g) // 2]], [q[0] for q in g[:len(g) // 2]])
                        bord = [(-w1, z1)] + [(-x, z) for x, z in haut_d[::-1]] + [(x, z) for x, z in haut_d] + [(w1, z1)]
                        poly = [(-PAN * fut(z), z) for z in zz[::-1]] + [(PAN * fut(z), z) for z in zz] + bord[::-1]
                    else:
                        m = [q for q in g if q[1] > z0]
                        w1 = np.interp(z0, [q[1] for q in g[:len(g) // 2]], [q[0] for q in g[:len(g) // 2]])
                        poly = [(-PAN * fut(z), z) for z in zz[::-1]] + [(-w1, z0)] + [tuple(q) for q in m[::-1]] + [(w1, z0)] + [(PAN * fut(z), z) for z in zz]
                        poly = poly[::1]
                    f.prisme(poly, -0.02, 0, base=FACADE, sans=("bas", "cotes"))
        with f.repere(tour=90 * k + 45):                       # les pans coupés, aux mêmes hauteurs que les faces : ils restent cousus de loin
            f.matiere("calcaire_taille", NUIT)
            for z0, z1 in zip(zs[:-1], zs[1:]):
                f.nappe(lambda u, v, z0=z0, z1=z1: ((2 * u - 1) * 0.24 * fut(z0 + (z1 - z0) * v), -1.174 * fut(z0 + (z1 - z0) * v), z0 + (z1 - z0) * v), 1, n)
    if f.detail >= 2:
        return _fut_loin(f, penche)
    _fente(f, penche)
    _jours(f, penche)
    # Les poteaux d'angle et les ceintures : un pas de vis de bois, qui s'arrête à la fente et passe sous l'os.
    for k in range(4):
        with f.repere(tour=90 * k), f.courbe(penche):
            for s in (-1, 1):
                z = np.linspace(8.6 if k else 7.0, Z_GALERIE, cycle(f, 9, 5))
                f.matiere("bois_sombre", S.bois[k % 3])
                f.tube(np.stack([s * (PAN * fut(z) - 0.10), 0 * z - 0.05, z], 1), [(0.13, 0.10)] * len(z), section=CARRE if f.detail else kit.CHANFREIN, haut=(0, -1, 0), seuil=30, bouts=False)
            rang = (0, 3, 2, 1).index(k)
            for j in range(3):
                zm = 9.0 + 4.2 * j + 1.05 * rang - (0.0 if k else 0.0)
                if zm > Z_GALERIE - 0.5:
                    continue
                w = float(PAN * fut(zm)) - 0.05
                pente = -0.17
                bouts = [(-w, w)]
                if k == 0:
                    g = float(np.interp(zm, _goutte(12)[:12, 1], _goutte(12)[:12, 0])) + 0.30 if zm < 16.6 else 0.0
                    bouts = [(-w, -g), (g, w)] if g else bouts
                for a, b in bouts:
                    if b - a < 0.25:
                        continue
                    f.matiere("bois_sombre", S.bois[(j + k) % 3])
                    f.poutre((a, -0.07, zm + pente * a), (b, -0.07, zm + pente * b), 0.24, 0.24, 0.02, div=2 if f.detail == 0 else 1)
                    if f.detail == 0:
                        for x in np.arange(a + 0.22, b - 0.1, 0.62):
                            kit.cheville(f, (x, -0.19, zm + pente * x), 0.045)


def _fut_loin(f: Forge, penche):
    """Au loin, le fût garde ce qui se lit encore : la goutte de lumière, les jours, la charpente, la rampe de l'escalier."""
    with f.courbe(penche):
        if f.detail == 2:
            f.matiere("bois_sombre", S.bois[0])
            f.polygone([(x, -0.08, z) for x, z in _goutte(5, 0.24)])
        # La lumière, moins ce que l'embrasure, les fers et les rouages en retiennent ; au niveau 2, le balancier s'y découpe encore.
        f.matiere("verre_chaud", "#97A293")
        f.polygone([(x, -0.12, z) for x, z in _goutte(5 if f.detail == 2 else 3, -0.06)])
        if f.detail == 2:
            f.matiere("laiton", BRONZE)
            f.polygone([(-0.50, -0.30, 13.6), (0.50, -0.30, 13.6), (0.24, -0.30, 14.9), (-0.24, -0.30, 14.9)])
            f.polygone([(-0.07, -0.30, 8.6), (0.07, -0.30, 8.6), (0.07, -0.30, 13.6), (-0.07, -0.30, 13.6)])
    if f.detail >= 3:
        return
    for k in range(4):
        with f.repere(tour=90 * k), f.courbe(penche):
            f.matiere("bois_sombre", S.bois[1])
            for s in (-1, 1):
                z0 = 8.6 if k else 7.0
                f.nappe(lambda u, v: (s * (PAN * fut(z0 + (Z_GALERIE - z0) * v) - 0.10) + (2 * u - 1) * 0.15, 0 * u - 0.10, z0 + (Z_GALERIE - z0) * v), 1, 9)
            for j in range(3):
                zm = 9.0 + 4.2 * j + 1.05 * (0, 3, 2, 1).index(k)
                if zm < Z_GALERIE - 0.5:
                    w = float(PAN * fut(zm)) - 0.05
                    for a, b in ((-w, -1.2), (1.2, w)) if k == 0 and j < 2 else ((-w, w),):
                        f.polygone([(a, -0.10, zm - 0.17 * a - 0.13), (b, -0.10, zm - 0.17 * b - 0.13), (b, -0.10, zm - 0.17 * b + 0.13), (a, -0.10, zm - 0.17 * a + 0.13)])
            f.matiere("verre_chaud")
            for x, z, l, h in JOURS[k]:
                f.polygone([(x - l / 2, -0.13, z), (x + l / 2, -0.13, z), (x + l / 2, -0.13, z + h * 0.8), (x, -0.13, z + h), (x - l / 2, -0.13, z + h * 0.8)])
    with f.repere(tour=90), f.courbe(penche):
        x, z0, z1 = LOGE
        plan = [(-1.35, 0.0), (-0.75, -0.95), (0.75, -0.95), (1.35, 0.0)]
        for (a, ya), (b, yb) in zip(plan[:-1], plan[1:]):
            f.matiere("verre_chaud")
            f.polygone([(x + a, ya, z0 + 0.65), (x + b, yb, z0 + 0.65), (x + b, yb, z1), (x + a, ya, z1)])
            f.matiere("bois_sombre", S.bois[2])
            f.polygone([(x + a * 0.1, ya * 0.1, z0 - 1.45), (x + b, yb, z0), (x + a, ya, z0)])
            f.polygone([(x + a, ya, z0), (x + b, yb, z0), (x + b, yb, z0 + 0.65), (x + a, ya, z0 + 0.65)])
            f.matiere("tuile_rang", TOIT_LOIN)
            f.polygone([(x + a * 1.22, ya * 1.22, z1 - 0.03), (x + b * 1.22, yb * 1.22, z1 - 0.03), (x + (a + b) * 0.05, (ya + yb) * 0.05, z1 + 1.25)])
    a, z, ri, re = _marches(8)
    f.matiere("bois_sombre", S.bois[0])
    limon(f, np.column_stack([np.cos(a) * re, np.sin(a) * re, z + 0.45]), 0.04, 0.34)


def _fente(f: Forge, penche):
    """Le balancier du métronome derrière ses petits fers : pivot en bas, masse en haut, comme la ville qui bat son pas."""
    with f.courbe(penche):
        g = _goutte(cycle(f, 14, 8))
        f.matiere("calcaire_taille", NUIT, ombre=0.7)
        q = np.vstack([g, g[:1]])
        P = np.stack([np.column_stack([q[:-1, 0], 0 * q[:-1, 0], q[:-1, 1]]), np.column_stack([q[1:, 0], 0 * q[1:, 0], q[1:, 1]]),
                      np.column_stack([q[1:, 0], 0 * q[1:, 0] + 0.95, q[1:, 1]]), np.column_stack([q[:-1, 0], 0 * q[:-1, 0] + 0.95, q[:-1, 1]])], 1)
        m = np.cross(P[:, 1] - P[:, 0], P[:, 3] - P[:, 0])
        m = m / np.maximum(1e-9, np.linalg.norm(m, axis=1))[:, None]
        vers = np.column_stack([-P.mean(1)[:, 0], 0 * m[:, 0], 13.0 - P.mean(1)[:, 2]])
        inv = np.sum(m * vers, 1) < 0
        P[inv], m[inv] = P[inv][:, ::-1], -m[inv]
        f.poser(P, np.repeat(m[:, None], 4, 1), np.tile(np.array([(0, 0), (0.5, 0), (0.5, 0.9), (0, 0.9)]), (len(P), 1, 1)))
        f._ombre = 1.0
        f.matiere("verre_chaud", "#F2C48C")
        f.prisme(g, -0.96, -0.95, base=FACADE, sans=("bas", "cotes"))
        # Le cadre : un bois cintré, un filet de laiton, des fers très fins.
        for aj, y, l, e, mat, t in ((0.13, -0.06, 0.15, 0.17, "bois_sombre", S.bois[0]), (-0.02, -0.12, 0.045, 0.07, "laiton", None)):
            c = _goutte(cycle(f, 14, 8), aj)
            c = np.vstack([c, c[:1]])
            f.matiere(mat, t)
            f.tube(np.column_stack([c[:, 0], np.full(len(c), y), c[:, 1]]), [(l, e)] * len(c), section=CARRE, haut=(0, -1, 0), seuil=30, bouts=False)
        f.matiere("laiton", VERT)
        d = _goutte(24)[:24]
        for z in np.arange(9.0, 16.2, 1.02):
            w = float(np.interp(z, d[:, 1], d[:, 0]))
            t = np.linspace(-1, 1, cycle(f, 5, 3))
            f.tube(np.column_stack([w * t, 0 * t - 0.02, z + 0.16 * (1 - t * t)]), 0.022, 4, bouts=False)
        for s in (-1, 1):
            z = np.linspace(10.0, 16.15, cycle(f, 8, 5))
            f.tube(np.column_stack([s * 0.36 * np.interp(z, d[:, 1], d[:, 0]), 0 * z - 0.02, z]), 0.020, 4, bouts=False)
        # Les rouages, en ombre chinoise sur le verre.
        if f.detail == 0:
            for x, z, r, dents in ((-0.20, 12.55, 0.50, 16), (0.36, 11.80, 0.31, 12), (-0.02, 11.05, 0.25, 10)):
                a = np.arange(dents * 4) / (dents * 4) * TAU
                rr = np.where((np.arange(dents * 4) % 4) < 2, r, r * 0.88)
                f.matiere("laiton", BRONZE)
                f.prisme(np.stack([rr * np.cos(a), rr * np.sin(a)], 1), -0.72, -0.64, base=FACADE, centre=(x, 0, z), trous=[[(r * 0.66 * math.cos(t), r * 0.66 * math.sin(t)) for t in np.arange(12) / 12 * TAU]], sans=("bas",))
                for j in range(3):
                    t = math.pi * j / 3 + x
                    f.boite((x, 0.68, z), (r * 1.4, 0.05, 0.07), 0, base=np.array([[math.cos(t), 0, -math.sin(t)], [0, 1, 0], [math.sin(t), 0, math.cos(t)]]))


def _balancier(f: Forge, angle=5.0):
    """Le balancier : une tige, une masse à section de cloche, un contrepoids. Pivot à l'origine, dressé vers +Z."""
    with f.repere(base=rotation("y", math.radians(angle))):
        f.matiere("laiton", BRONZE)
        f.tube([(0, 0, -0.35), (0, 0, 7.55)], [0.05, 0.035], 6 if f.detail == 0 else 4)
        f.matiere("laiton")
        f.prisme([(-0.50, 5.70), (0.50, 5.70), (0.46, 5.86), (0.31, 6.86), (0.22, 6.98), (-0.22, 6.98), (-0.31, 6.86), (-0.46, 5.86)], -0.12, 0.16, 0.035, base=FACADE)
        if f.detail == 0:
            etoile(f, (0, -0.16, 6.30), 0.30, 8, 0.06, matiere="calcaire_lisse")
            f.tour([(0, -0.05), (0.11, 0.0), (0.12, 0.10), (0.05, 0.16), (0.05, 0.22), (0, 0.24)], 8, (0, 0, 6.98))
        etoile(f, (0, 0, 7.62), 0.26, 8, 0.05)
        f.tour([(0, -0.55), (0.12, -0.50), (0.12, -0.34), (0, -0.30)], cycle(f, 8, 5), (0, 0, 0))


def _oriel(f: Forge, x, z0, z1, l=1.5, p=0.95, aile=0.62):
    """Une loge vitrée en encorbellement : cul-de-lampe cintré, trois vitrages, un chapeau d'écailles."""
    plan = np.array([(x - l / 2 - aile, 0.0), (x - l / 2, -p), (x + l / 2, -p), (x + l / 2 + aile, 0.0)])
    c = np.array([x, 0.0])
    def ligne(k, z, y=0.0):
        return np.column_stack([c + (plan - c) * k, np.full(4, z)]) + (0, y, 0)
    f.matiere("bois_sombre", S.bois[0])
    rangs = [(0.10, z0 - 1.45), (0.42, z0 - 1.05), (0.80, z0 - 0.42), (1.06, z0 - 0.10), (1.06, z0 + 0.06)] if f.detail == 0 else [(0.10, z0 - 1.45), (0.75, z0 - 0.5), (1.06, z0 + 0.06)]
    for (k0, a), (k1, b) in zip(rangs[:-1], rangs[1:]):
        P, Q = ligne(k0, a), ligne(k1, b)
        for i in range(3):
            f.polygone([P[i], P[i + 1], Q[i + 1], Q[i]])
    B, H = ligne(1.0, z0 + 0.06), ligne(1.0, z1)
    for i in range(3):
        a, b = B[i], B[i + 1]
        lo = float(np.linalg.norm(b - a))
        with f.repere((a + b) / 2, base=kit._axe(b - a)):
            f.matiere("bois_sombre", S.bois[2])
            f.boite((0, 0.04, 0.33), (lo, 0.08, 0.66), 0, sans=("+y", "-z", "+z"))
            f.matiere("verre_chaud")
            f.prisme([(-lo / 2, 0.66), (lo / 2, 0.66), (lo / 2, z1 - z0 - 0.1), (-lo / 2, z1 - z0 - 0.1)], 0, 0.02, base=FACADE, sans=("bas", "cotes"))
            f.matiere("bois_sombre", S.bois[0])
            for z, e in ((0.68, 0.12), (z1 - z0 - 0.12, 0.16)):
                f.boite((0, -0.02, z), (lo, 0.12, e), 0, sans=("+y",))
            if f.detail == 0:
                m = 3 if i == 1 else 2
                for j in range(1, m):
                    f.boite((-lo / 2 + lo * j / m, -0.02, (z1 - z0 + 0.6) / 2), (0.05, 0.05, z1 - z0 - 0.75), 0, sans=("+y",))
                f.boite((0, -0.02, 0.66 + (z1 - z0 - 0.75) * 0.68), (lo, 0.05, 0.05), 0, sans=("+y",))
                courbe(f, [(-lo * 0.46, -0.05, 0.10), (0, -0.05, 0.52), (lo * 0.46, -0.05, 0.10)], 0.05, 0.05, 7, bouts=False, section=CARRE)
    f.matiere("bois_sombre", S.bois[0])
    for i in range(4):
        f.poutre(B[i] - (0, 0, 0.1), H[i], 0.12, 0.12, 0.012, dessus=(0, -1, 0))
    s = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(plan, axis=0), axis=1))])

    def pan(u, v):
        u, v = np.asarray(u, float), np.asarray(v, float)
        q = [np.interp(u * s[-1], s, plan[:, j]) for j in (0, 1)]
        k = 0.20 + 1.04 * v
        return x + (q[0] - x) * k, q[1] * k - 0.02 - 0.16 * v * v, z1 + 1.05 * (1 - v) ** 1.7 + 0.05 * v ** 4
    f.matiere("tuile", S.toits[1])
    f.couverture(pan, 9, 4, epaisseur=0.04, leve=0.07, teintes=list(S.toits))
    f.matiere("bois_sombre", "#A89080")
    f.nappe(lambda u, v: tuple(np.asarray(q) - o for q, o in zip(pan(u, v), (0, 0, 0.06))), 6, 2)
    if f.detail == 0:
        f.matiere("laiton")
        f.tour([(0, -0.22), (0.07, -0.12), (0.10, 0.0), (0.05, 0.10)], 7, (x, -0.10, z0 - 1.45))
        f.tour([(0.10, 0), (0.05, 0.10), (0.08, 0.18), (0, 0.42)], 7, (x, -0.15, z1 + 1.02))


# Les jours du fût, face par face : (x, z, largeur, hauteur) ; et la loge de tribord : (x, plancher, plafond).
JOURS = {0: [(-1.58, 7.35, 0.50, 1.15), (1.62, 7.10, 0.50, 1.15)], 1: [(1.52, 10.0, 0.55, 1.15)],
         2: [(-1.02, 14.05, 0.72, 1.30), (0.95, 13.80, 0.72, 1.30)], 3: [(-1.18, 9.95, 0.86, 1.45), (1.02, 14.9, 0.72, 1.30)]}
LOGE = (-0.30, 10.35, 12.60)


def _jours(f: Forge, penche):
    """Les fenêtres du fût, la loge de tribord, le balcon de derrière."""
    for k, ou in JOURS.items():
        with f.repere(tour=90 * k), f.courbe(penche):
            for x, z, l, h in ou:
                kit.fenetre(f, S, x, z, l, h, 0.85, (2, 3) if l > 0.6 else (1, 3), chaud=True, cadre=0.085, saillie=0.09)
    with f.repere(tour=90), f.courbe(penche):
        _oriel(f, *LOGE)
    with f.repere(tour=180), f.courbe(penche):
        z = 10.0
        f.matiere("bois_sombre", S.bois[1])
        f.boite((0, -0.52, z - 0.07), (2.9, 1.04, 0.14), 0.02, fil="x", sans=("+y",))
        for x in (-1.05, 0, 1.05):
            kit.corbeau(f, S, x, z - 0.14, 0.92, 0.85, 0.15)
        rambarde(f, [(-1.38, 0, z), (-1.38, -0.98, z), (1.38, -0.98, z), (1.38, 0, z)], 0.95, 1.4)
        with f.repere((0, 0, z)):
            kit.porte(f, S, 0, 0.95, 2.05, 0.9, "#7C5A48", seuil=0, lampe=False, montant=0.12)
        bras(f, (0.95, 0, z + 2.05), 0.5, 0.52)
        bras(f, (-0.95, 0, z + 2.05), 0.5, 0.52)


def _mur(az, z):
    """Distance de l'axe au mur du fût, dans la direction `az` (radians) : l'octogone à pans coupés."""
    q = math.pi / 2
    h = fut(z)
    return np.minimum(h / np.cos((az + q / 2) % q - q / 2), 1.174 * h / np.cos(az % q - q / 2))


def _marches(n):
    """Le tracé de l'escalier de service : azimuts, hauteurs, rayons dedans et dehors. Il contourne les deux racines d'angle."""
    t = np.linspace(0, 1, n + 1)
    deg = 62.0 - 113.0 * t
    a, z = np.radians(deg), 10.0 + (Z_GALERIE + 0.02 - 10.0) * t
    ri = _mur(a, z) + 0.05 + sum(0.36 * np.exp(-((deg - q) / 9.0) ** 2) for q in (45, -45))
    return a, z, ri, ri + 0.98


def _vis(f: Forge):
    """L'escalier de service : quarante marches qui montent en tournant du balcon de derrière à la galerie, au-dessus de la loge."""
    n = cycle(f, 40, 20)
    a, z, ri, re = _marches(n)
    cs = np.stack([np.cos(a), np.sin(a)], 1)
    dedans, dehors = cs * ri[:, None], cs * re[:, None]
    f.matiere("bois_sombre", S.bois[2])
    for k in range(n):
        f.prisme([dedans[k], dehors[k], dehors[k + 1], dedans[k + 1]], z[k + 1] - (0.06 if f.detail == 0 else 0.14), z[k + 1])
    f.matiere("bois_sombre", S.bois[0])
    limon(f, np.column_stack([dehors, z + 0.02]), 0.045, 0.19)
    main_ = np.column_stack([cs * (re - 0.03)[:, None], z + 1.05])
    limon(f, main_, 0.05, 0.035)
    if f.detail == 0:
        for k in range(n):
            q = (main_[k] + main_[k + 1]) / 2
            f.boite((q[0], q[1], q[2] - 0.42), (0.045, 0.045, 0.80), 0, fil="z", base=rotation("z", a[k]), sans=("-z", "+z"))
    for k in range(2, n, cycle(f, 5, 5)):
        c, h, r = np.append(cs[k], 0), np.array([0, 0, z[k]]), float(_mur(a[k], z[k] - 1.2))
        f.matiere("bois_sombre", S.bois[k % 3])
        courbe(f, [c * (r - 0.05) + h - (0, 0, 1.35), c * (r + 0.32) + h - (0, 0, 0.78), c * (re[k] - 0.02) + h - (0, 0, 0.20)], 0.14, 0.17, cycle(f, 7, 4), haut=(-c[1], c[0], 0), section=CARRE, bouts=False)
        if f.detail == 0:
            f.matiere("laiton")
            f.tour([(0.075, 0), (0.075, 0.02), (0.034, 0.05), (0.056, 0.10), (0, 0.155)], 6, (main_[k][0], main_[k][1], main_[k][2] + 0.03))
    for k in (0.30, 0.72):
        j = int(k * n)
        fanal(f, (*(cs[j] * (re[j] + 0.02)), z[j] - 1.02), 0.62, 0.22)


GAL = (4.05, 2.35)         # la galerie : distance des grandes faces, demi-longueur


def _galerie(f: Forge):
    """Un balcon d'une pièce autour du fût : c'est là que la pierre s'arrête et que l'os prend la charge."""
    h, w = GAL
    z = Z_GALERIE
    f.matiere("bois_sombre", S.bois[1])
    f.prisme(octogone(h, w), z, z + 0.20, 0.03)
    if f.detail >= 3:
        return
    if f.detail < 2:
        f.matiere("laiton", "#E8D2A8")
        f.tube(contour_ferme(h, w, z + 0.10, 0.02), [(0.03, 0.05)] * 10, section=CARRE, bouts=False)
        for k in range(4):
            with f.repere(tour=90 * k), f.repere((0, -float(fut(z)) - 0.02, 0)):
                for x in (-1.45, -0.5, 0.5, 1.45) if f.detail == 0 else (-1.2, 1.2):
                    kit.corbeau(f, S, x, z, 1.30, 1.35, 0.17)
                if k in (0, 2, 3):
                    fanal(f, (0, -1.28, z - 1.12), 0.72, 0.35)
        with f.repere(tour=225):
            with f.repere((0, -float(fut(z)) * 1.174, 0)):
                kit.corbeau(f, S, -0.75, z, 1.25, 1.3, 0.17)
    rambarde(f, contour_ferme(h - 0.10, w - 0.05, z + 0.20), 1.02, 1.9, ferme=True)


def _col(f: Forge, lame):
    """Le col : l'os nu, une tulipe de bois cintrés qui porte la tête, et l'escalier tournant autour de sa colonne de lumière."""
    z0, z1 = Z_GALERIE + 0.2, Z_TETE - 0.1
    for a in (112.5, 157.5, 202.5, 247.5, 292.5, 337.5):
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        f.matiere("bois_sombre", S.bois[int(a) % 3])
        p = [(c * r, s * r, z) for r, z in ((2.46, z0), (2.50, 20.8), (2.72, 23.0), (3.25, 25.0), (3.98, z1 + 0.05))]
        if f.detail >= 3:
            f.tube([p[0], p[2], p[4]], 0.24, 8, bouts=False)
            continue
        courbe(f, p, 0.34, 0.36, cycle(f, 12, 7, 4), haut=(-s, c, 0), section=CARRE if f.detail else None, bouts=False)
        if f.detail == 0:
            f.matiere("laiton")
            f.boite((c * 2.50, s * 2.50, z0 + 0.15), (0.52, 0.50, 0.30), 0.03, base=np.array([[c, -s, 0], [s, c, 0], [0, 0, 1.0]]), sans=("-z",))
    x, y, ri, re = 0.15, -1.12, 0.16, 1.22
    f.matiere("verre_chaud")
    f.tour([(0.17, z0), (0.17, z1 + 0.4)], cycle(f, 8, 6, 8, 10), (x, y, 0))
    if f.detail >= 2:
        if f.detail == 2:                                      # l'escalier : un ruban sombre qui tourne autour de sa lumière
            a = np.linspace(0, math.radians(800.0), 15) + 0.6
            f.matiere("bois_sombre", S.bois[2])
            limon(f, np.column_stack([x + 0.75 * np.cos(a), y + 0.75 * np.sin(a), np.linspace(z0 + 0.1, z1 + 0.3, 15)]), 0.45, 0.22)
        return
    # Les cerces : deux cercles de bois qui s'arrêtent à l'os.
    for z, r, a0, a1 in ((21.35, 2.62, 104, 346), (23.75, 2.98, 100, 350)):
        t = np.radians(np.linspace(a0, a1, cycle(f, 21, 11)))
        f.matiere("laiton", VERT)
        f.tube(np.column_stack([r * np.cos(t), r * np.sin(t), 0 * t + z]), [(0.05, 0.10)] * len(t), section=CARRE, seuil=20)
    n = cycle(f, 40, 16)
    pas = (z1 + 0.35 - z0) / n
    ang = math.radians(20.0 * 40 / n)
    f.matiere("bois_sombre", S.bois[2])
    for k in range(n):
        a = k * ang + 0.6
        q = [(ri * math.cos(a), ri * math.sin(a)), (re * math.cos(a), re * math.sin(a)), (re * math.cos(a + ang * 1.12), re * math.sin(a + ang * 1.12)), (ri * math.cos(a + ang), ri * math.sin(a + ang))]
        f.prisme(q, z0 + pas * (k + 1) - (0.07 if f.detail == 0 else 0.18), z0 + pas * (k + 1), centre=(x, y, 0))
    a = np.linspace(0, n * ang, cycle(f, 48, 24)) + 0.6
    zz = np.linspace(z0 + pas, z1 + 0.35, len(a))
    f.matiere("laiton", "#D8B27A")
    f.tube(np.column_stack([x + re * np.cos(a), y + re * np.sin(a), zz + 0.92]), 0.038, 4, bouts=False)
    if f.detail == 0:
        f.matiere("bois_sombre", S.bois[0])
        for k in range(0, n, 1):
            b = (k + 0.5) * ang + 0.6
            f.boite((x + (re - 0.03) * math.cos(b), y + (re - 0.03) * math.sin(b), z0 + pas * (k + 1.3) + 0.44), (0.035, 0.035, 0.92), 0, fil="z", sans=("-z", "+z"))


TETE = (3.60, 2.95)


def _tete(f: Forge):
    """La tête : quatre cadrans cerclés de lumière, chacun sous sa paupière d'écailles. Tribord arrière, l'os tient lieu d'angle."""
    h, w = TETE
    # L'encorbellement, en couches qui débordent l'une sur l'autre comme des plaques.
    f.matiere("bois_sombre", S.bois[0])
    marches = ((2.75, 1.9, 25.55, 25.95), (3.12, 2.3, 25.90, 26.30), (3.50, 2.75, 26.25, 26.62)) if f.detail < 2 else ((3.2, 2.4, 25.6, 26.6),)
    for j, (a, b, z0, z1) in enumerate(marches):
        f.matiere("bois_sombre", S.bois[j % 3])
        f.prisme(octogone(a, b), z0, z1, 0.05, sans=("haut",) if f.detail < 2 else ())
    f.matiere("calcaire_lisse")
    f.prisme(octogone(h + 0.14, w + 0.06), Z_TETE, Z_TETE + 0.24, 0.05)
    f.matiere("calcaire_lisse", "#A9B8C8")
    f.prisme(octogone(h, w), Z_TETE + 0.2, Z_CLOCHES, sans=("haut", "bas"))
    for k in range(4):
        with f.repere(tour=90 * k), f.repere((0, -h, CADRAN_Z)):
            _cadran(f, k)
        with f.repere(tour=90 * k + 45):
            if k == 1:
                continue
            y = -(h + w) / math.sqrt(2)
            f.matiere("verre_chaud")
            f.boite((0, y - 0.01, CADRAN_Z + 0.1), (0.42, 0.04, 5.6), 0, sans=("+y",))
            if f.detail < 2:
                f.matiere("laiton", VERT)
                for z in np.arange(-2.6, 3.0, 0.62 if f.detail == 0 else 1.3):
                    f.boite((0, y - 0.05, CADRAN_Z + z), (0.44, 0.05, 0.06), 0, sans=("+y",))
    f.matiere("bois_sombre", S.bois[0])
    for k in range(4):
        for s in (-1, 1):
            if (k, s) in ((1, 1), (2, -1)) or f.detail >= 3:
                continue
            with f.repere(tour=90 * k):
                p = [(s * (w + 0.02), -h - e, z) for e, z in ((0.02, Z_TETE + 0.2), (0.17, 28.6), (0.20, 31.2), (0.04, Z_CLOCHES))]
                courbe(f, p, 0.24, 0.24, cycle(f, 9, 5, 3), haut=(0, -1, 0), section=CARRE if f.detail else None, bouts=False)


def _cadran(f: Forge, k):
    """Un cadran, centré sur l'origine, tourné vers -Y. Le bois, la couronne de verre éclairé, le laiton, puis l'heure peinte."""
    R = CADRAN_R
    dessin = "cadran_ronde" if k in (0, 2) else "cadran"
    n = cycle(f, 48, 26, 16, 9)
    a = np.arange(n) / n * TAU
    f.matiere("enseignes")
    u0, v0, u1, v1 = case(dessin)
    r = R * 0.955 if f.detail < 2 else 2.62                   # de loin, l'émail va jusqu'à la couronne : le filet de laiton n'y est plus
    f.polygone(np.stack([r * np.cos(a), np.full(n, -0.13 if f.detail < 2 else -0.40), r * np.sin(a)], 1), np.stack([(u0 + u1) / 2 + (u1 - u0) / 2 * np.cos(a), (v0 + v1) / 2 + (v1 - v0) / 2 * np.sin(a)], 1))
    if f.detail >= 2:
        nn = round(n * (1 + 0.75 * f.detail))
        f.matiere("verre_chaud", "#DDE0DC")
        f.tour([(2.90, 0.40), (r, 0.40)], nn, base=FACADE)
        f.matiere("bois_sombre", S.bois[0])
        f.tour([(3.24, 0), (3.14, 0.44), (2.88, 0.44)] if f.detail == 2 else [(3.20, 0), (2.88, 0.42)], nn, base=FACADE)
        _paupiere(f)
        f.prise(f"Aiguilles_{(1, 3, 2, 4)[k]}", (0, -0.52, 0))
        return
    nn = round(n * (1 + 0.75 * f.detail))
    f.matiere("bois_sombre", S.bois[0])
    f.tour([(3.24, 0), (3.24, 0.30), (3.16, 0.44), (3.00, 0.48), (2.90, 0.42), (2.88, 0.14)], nn, base=FACADE)
    f.matiere("verre_chaud")
    f.tour([(2.89, 0.15), (2.60, 0.15)], nn, base=FACADE)
    f.matiere("laiton")
    f.tour([(2.62, 0.13), (2.62, 0.22), (2.57, 0.25), (2.50, 0.23), (2.47, 0.12)], nn, base=FACADE)
    anneau(f, (0, -0.46, 0), 3.09, 0.045, FACADE, 40, 4, (0.06, 0.05), teinte="#F2DDB0")
    if f.detail == 0:
        f.matiere("laiton", BRONZE)
        for j in range(12):
            t = TAU * j / 12
            b = np.array([[math.cos(t), 0, -math.sin(t)], [0, 1, 0], [math.sin(t), 0, math.cos(t)]])
            f.boite((2.745 * math.cos(t), -0.20, 2.745 * math.sin(t)), (0.30, 0.10, 0.13 if j % 3 else 0.24), 0.012, base=b, sans=("+y",))
        f.matiere("laiton")
        f.tour([(0.34, 0.12), (0.34, 0.20), (0.26, 0.24), (0.14, 0.24), (0.14, 0.40), (0, 0.44)], 14, base=FACADE)
        for sx in (-1, 1):
            for sz in (-1, 1):
                if sz < 0:
                    etoile(f, (sx * 2.52, -0.03, sz * 2.98), 0.40, 8, 0.07)
    _paupiere(f)
    f.prise(f"Aiguilles_{(1, 3, 2, 4)[k]}", (0, -0.52, 0))
    f.prise(f"Lumiere_Cadran_{(1, 3, 2, 4)[k]}", (0, -1.50, 2.95))       # sous la paupière : de quoi éclairer l'émail la nuit


def _paupiere(f: Forge):
    """L'auvent d'écailles qui couvre le haut du cadran, comme une paupière."""
    def lid(u, v, bas=0.0):
        a = np.pi * (0.055 + 0.89 * (1 - np.asarray(u, float)))
        s = np.sin(np.pi * np.clip(np.asarray(u, float), 0, 1)) ** 0.55
        v = np.asarray(v, float)
        r = 3.62 - 0.30 * v ** 1.6 * 1.0 - bas + 0.18 * np.sin(np.pi * v)
        return r * np.cos(a), -(0.02 + (0.42 + 1.22 * s) * v), r * np.sin(a) * 0.985
    if f.detail >= 2:
        return pan_loin(f, lid, 10 if f.detail == 2 else 4, 2 if f.detail == 2 else 1, TOIT_LOIN, 0.12, centre=(0, 0, -1.0))
    f.matiere("tuile", S.toits[0])
    for u0 in (0.0, 0.5):                                     # deux pans, de part et d'autre du pli : chacun regarde de son côté
        a = np.pi * (0.055 + 0.89 * (1 - (0.22 + 1.12 * u0)))
        ecailles(f, lambda u, v, u0=u0: lid(u0 + 0.5 * np.asarray(u, float), v), 11, 4, (math.cos(a), -0.30, math.sin(a)), epaisseur=0.045, leve=0.08, teintes=list(S.toits))
    v = np.linspace(0, 1, cycle(f, 7, 4))
    f.matiere("laiton", "#BFA377")
    f.tube(np.stack(lid(0.5 + 0 * v, v), 1) + (0, 0, 0.075), np.stack([0.036 + 0.022 * v, 0.055 + 0.03 * v], 1), 5 if f.detail == 0 else 4)
    f.matiere("bois_sombre", "#A89080")
    f.nappe(lambda u, v: lid(1 - np.asarray(u), v, 0.10), 14, 2)
    t = np.linspace(0, 1, cycle(f, 23, 12))
    f.matiere("bois_sombre", S.bois[0])
    f.tube(np.stack(lid(t, 0 * t + 0.985, 0.03), 1), [(0.05, 0.09)] * len(t), section=CARRE, haut=(0, -1, 0), seuil=30)
    if f.detail == 0:
        f.matiere("laiton")
        for u, s in ((0.0, -1), (1.0, 1)):
            c = np.array([float(q) for q in lid(u, 1.0)])
            f.tube([c, c + (s * 0.12, -0.06, -0.16), c + (s * 0.30, -0.08, -0.18), c + (s * 0.36, -0.05, 0.0)], [0.06, 0.05, 0.035, 0.012], 5, lisse=7)


def _cloches(f: Forge, mobiles=True):
    """La chambre des cloches, ouverte aux quatre vents. Trois poteaux de bois cintrés ; le quatrième est l'os."""
    h, w = 3.98, 3.05
    z = Z_CLOCHES
    f.matiere("calcaire_lisse")
    f.prisme(octogone(h, w), z - 0.10, z + 0.12, 0.05)
    if f.detail < 2:
        f.matiere("bois_sombre", S.bois[1])
        f.prisme(octogone(h - 0.25, w - 0.1), z + 0.10, z + 0.16, sans=("bas", "cotes"))
        rambarde(f, contour_ferme(h - 0.14, w - 0.04, z + 0.12), 0.95, 2.1, ferme=True)
    if f.detail >= 3:
        f.matiere("bois_sombre", S.bois[0])
        for sx, sy in ((-1, -1), (1, -1), (-1, 1)):
            f.tube([(sx * 3.05, sy * 3.05, z), (sx * 2.8, sy * 2.8, Z_TOIT + 0.2)], 0.34, 4, bouts=False)
        f.matiere("laiton", BRONZE)
        f.tour([(1.05, 35.4), (0.55, 36.6), (0, 37.2)], 6)
        return
    for sx, sy in ((-1, -1), (1, -1), (-1, 1)):
        for ex, ey in ((0.0, 0.62), (0.62, 0.0)):
            f.matiere("bois_sombre", S.bois[int(ex > 0)])
            p = [(sx * (3.42 - ex), sy * (3.42 - ey), z), (sx * (3.34 - ex), sy * (3.34 - ey), 36.2), (sx * (3.05 - ex * 0.8), sy * (3.05 - ey * 0.8), Z_TOIT + 0.15)]
            courbe(f, p, 0.27, 0.27, cycle(f, 7, 4, 3), haut=(sx, sy, 0), section=CARRE if f.detail else None, bouts=False)
        if f.detail < 2:
            for dx, dy in ((-sx, 0), (0, -sy)):
                f.matiere("bois_sombre", S.bois[2])
                a = np.array([sx * 3.12, sy * 3.12, 36.55]) + np.array([dx, dy, 0]) * 0.42
                courbe(f, [a, a + (dx * 0.42, dy * 0.42, 1.25), a + (dx * 2.05, dy * 2.05, 2.02)], 0.20, 0.20, cycle(f, 9, 5), haut=(-dy, dx, 0), section=CARRE, bouts=False)
    f.matiere("bois_sombre", S.bois[0])
    f.tube(contour_ferme(3.05, 2.45, Z_TOIT - 0.02), [(0.15, 0.20)] * 10, section=CARRE, bouts=False)
    if f.detail < 2:
        f.poutre((-2.75, -2.75, 37.95), (3.2, 3.2, 37.95), 0.30, 0.36, 0.03)
        f.poutre((-2.6, 2.6, 38.35), (2.6, -2.6, 38.35), 0.22, 0.26, 0.02)
    f.prise("Cloche", (0, 0, 37.75))
    if mobiles:
        with f.repere((0, 0, 37.75)):
            _cloche(f)


def _cloche(f: Forge):
    """La cloche de bronze, pendue à l'origine. Ses anneaux en relief ne font pas tous le tour."""
    f.matiere("laiton", "#A98458")
    prof = [(1.08, -2.42), (1.12, -2.34), (1.02, -2.10), (0.84, -1.75), (0.70, -1.25), (0.62, -0.85), (0.56, -0.62), (0.36, -0.46), (0.0, -0.42)]
    n = cycle(f, 26, 14, 8)
    f.tour(prof if f.detail < 2 else [prof[0], prof[3], prof[6], prof[8]], round(n * (1 + 0.75 * f.detail)))
    if f.detail >= 2:
        return
    f.matiere("laiton", "#5A4634")
    f.tour([(1.08, -2.42), (0.98, -2.42), (0.86, -2.0), (0.62, -1.3), (0.0, -0.75)][::-1], round(n * (1 + 0.75 * f.detail)))
    if f.detail == 0:
        f.matiere("laiton")
        for z, r in ((-2.16, 1.05), (-1.18, 0.70), (-0.74, 0.60)):
            f.tour([(r, z - 0.05), (r + 0.045, z - 0.02), (r + 0.045, z + 0.02), (r - 0.02, z + 0.05)], 26)
        for a in range(6):
            t = TAU * a / 6
            etoile(f, (0.80 * math.cos(t), 0.80 * math.sin(t), -1.52), 0.19, 8, 0.05, base=np.stack([(-math.sin(t), math.cos(t), 0), (0.32 * math.cos(t), 0.32 * math.sin(t), 0.947), (0.947 * math.cos(t), 0.947 * math.sin(t), -0.32)], 1))
    f.matiere("laiton", BRONZE)
    f.tube([(0, 0, -0.42), (0, 0, 0.18)], 0.13, 6)
    f.tube([(0, 0, -0.9), (0.10, 0.05, -2.45)], [0.035, 0.05], 5)
    f.tour([(0, -0.18), (0.16, -0.10), (0.17, 0.06), (0, 0.16)], 8, (0.10, 0.05, -2.50))
    if f.detail == 0:
        f.matiere("bois_sombre", S.bois[2])
        b = np.array([[0.7071, 0, 0.7071], [0.7071, 0, -0.7071], [0, 1.0, 0]])
        anneau(f, (-0.95, -0.95, 0.0), 0.78, 0.06, b, 22, 4, matiere="bois_sombre", teinte=S.bois[2])
        for j in range(3):
            t = math.pi * j / 3
            d = b @ np.array([math.cos(t), math.sin(t), 0]) * 0.78
            f.poutre(np.array([-0.95, -0.95, 0]) - d, np.array([-0.95, -0.95, 0]) + d, 0.05, 0.05, 0)


SPIRES = 3.55              # tours complets de la coquille, de l'égout à la pointe


def _spire(s):
    """L'enveloppe de la coquille : rayon et hauteur, de l'égout (s = 0) à la pointe (s = 1)."""
    s = np.clip(np.asarray(s, float), 0, 1)
    return 5.15 * (1 - s) ** 1.12 + 0.04, Z_TOIT - 0.12 + 6.0 * (1 - (1 - s) ** 1.18)


def _coquille(f: Forge):
    """Le toit : une coquille enroulée, dont la lèvre s'ouvre là où passe l'os. Trois spires et demie d'écailles bleues."""
    tours = SPIRES - 0.15                                       # jusque sous le fleuron : arrêtée un tour plus bas, la coquille restait ouverte près de la pointe

    def surface(q, v):
        """q : tours parcourus, v : 0 en bas de la spire, 1 sous la spire suivante. On monte dans le sens de la lame."""
        q, v = np.asarray(q, float), np.asarray(v, float)
        r0, z0 = _spire(q / SPIRES)
        r1, z1 = _spire((q + 1) / SPIRES)
        g = np.hypot(r0 - r1, z1 - z0)
        r, z = r0 + (r1 - r0) * v, z0 + (z1 - z0) * v
        ventre = np.sin(np.pi * np.clip(v, 0, 1) ** 0.95) ** 1.5 * 0.17 * g      # il naît à plat : sinon la normale se retourne à l'égout, et les écailles du bord se tordent
        nr, nz = (z1 - z0) / np.maximum(g, 1e-6), (r0 - r1) / np.maximum(g, 1e-6)
        levre = 0.30 * np.exp(-(v / 0.10) ** 2) * (1 - q / SPIRES)
        r, z = r + ventre * nr + levre, z + ventre * nz + levre * 0.32
        a = np.radians(45.0) - q * TAU
        return r * np.cos(a), r * np.sin(a), z
    lo = lambda q0, q1: TAU * (q1 - q0) * float(_spire((q0 + q1) / 2 / SPIRES + 0.12)[0])
    if f.detail < 2:
        q0, varices = 0.0, []
        while q0 < tours - 1e-6:
            q1 = min(tours, q0 + (0.5 if q0 < 1.5 else 0.35))
            r0, z0 = _spire(q0 / SPIRES)
            r1, z1 = _spire((q0 + 1) / SPIRES)
            g = float(np.hypot(r0 - r1, z1 - z0)) * 1.12
            f.matiere("tuile", S.toits[0])
            f.couverture(lambda u, v, q0=q0, q1=q1: surface(q0 + (q1 - q0) * np.asarray(u, float), 1 - np.asarray(v, float)), max(3, round(lo(q0, q1) / 0.46)), max(3, round(g / 0.44)),
                         epaisseur=0.05, leve=0.10, teintes=list(S.toits))
            q0 = q1
            varices.append(q0)
        if f.detail == 0:                                       # le voligeage suit la spire : entre deux écailles on voit du sombre, pas le ciel
            etages = (0.0, 0.07, 0.16, 0.34, 0.66, 1.0)
            pan_loin(f, rentrer(lambda u, v: surface(tours * u, 1 - np.interp(1 - v, np.linspace(0, 1, 6), etages)), 0.05), 52, 5, "#1B2836", dessous=None, matiere="tuile")
        # Les varices : chaque arrêt de croissance laisse une côte, comme sur une vraie coquille. Elles cachent la couture de deux pans d'écailles.
        f.matiere("laiton", "#BFA377")
        for q in varices[:-1]:
            v = np.linspace(0.03, 0.97, cycle(f, 9, 5))
            x, dedans = (np.stack(g, 1) for g in (surface(q + 0 * v, v), rentrer(lambda a, b: surface(tours * a, b), 1.0)(q / tours + 0 * v, v)))
            f.tube(x + 0.075 * (x - dedans), np.stack([0.034 + 0.020 * np.sin(np.pi * v), 0.055 + 0.020 * np.sin(np.pi * v)], 1), 5 if f.detail == 0 else 4)
        # Le filet de laiton qui court dans la suture, de l'égout à la pointe.
        q = np.linspace(0, tours, cycle(f, 84, 40))
        x = np.stack(surface(q, 0 * q + 0.005), 1)
        f.matiere("laiton", "#E2C795")
        f.tube(x - (0, 0, 0.03), np.stack([0.055 * (1 - 0.45 * q / tours), 0.085 * (1 - 0.45 * q / tours)], 1), 5 if f.detail == 0 else 4)
        # La lèvre : la tranche ouverte de la coquille, fermée par un bois courbe.
        v = np.linspace(0, 1, cycle(f, 10, 6))
        b = np.stack(surface(0 * v, v), 1)
        f.matiere("bois_sombre", S.bois[0])
        f.tube(b, [(0.10, 0.12)] * len(b), section=CARRE, seuil=30)
        c = np.array([b[k] for k in range(len(b))])
        axe = np.column_stack([c[:, 0] * 0.25, c[:, 1] * 0.25, c[:, 2] * 0 + Z_TOIT])
        f.matiere("bois_sombre", "#A89080")
        for k in range(len(c) - 1):
            q4 = np.array([c[k], axe[k], axe[k + 1], c[k + 1]])
            f.polygone(q4), f.polygone(q4[::-1] - 0.002 * unitaire(np.cross(q4[1] - q4[0], q4[2] - q4[0])))      # deux côtés, deux millimètres
    else:
        nq, nv = (36, 2) if f.detail == 2 else (15, 1)
        pan_loin(f, lambda u, v: surface(tours * np.asarray(u, float), 1 - np.asarray(v, float)), nq, nv, TOIT_LOIN, 0.05, dessous=None)
    # Le dessous : plancher de bois rayonnant.
    f.matiere("bois_sombre", "#B49C8A")
    n = cycle(f, 26, 14, 8, 6)
    q = np.linspace(0, 1, n + 1)
    r, z = _spire(q / SPIRES)
    a = np.radians(45.0) - q * TAU
    bord = r + 0.30 * (1 - q / SPIRES)                          # jusqu'au milieu du filet de laiton : aucun jour entre eux
    e = np.column_stack([bord * np.cos(a), bord * np.sin(a), z + 0.05])
    i = np.column_stack([2.6 * np.cos(a), 2.6 * np.sin(a), 0 * a + Z_TOIT + 0.30])
    for k in range(n):
        f.polygone([e[k], e[k + 1], i[k + 1], i[k]])
        if f.detail < 3:
            f.polygone([i[k], i[k + 1], (0, 0, Z_TOIT + 0.34)])
    if f.detail == 0:
        f.matiere("bois_sombre", S.bois[1])
        for k in range(0, n):
            if k in (0, n - 1):
                continue
            f.poutre(i[k] - (0, 0, 0.10), e[k] - (0, 0, 0.12), 0.11, 0.15, 0)


CROSSE_C = np.array([0.0, 0.0, 47.55])


def _couronne(f: Forge, mobiles=True):
    """La sphère armillaire : trois anneaux inégaux qui pivotent entre la pointe du toit et la crosse, et leur fanal."""
    f.matiere("laiton", "#D8B27A")
    f.tour([(0.30, 44.55), (0.22, 44.85), (0.34, 45.0), (0.16, 45.15), (0.10, 45.55), (0, 45.6)], cycle(f, 10, 6, 4, 4))
    f.prise("Anneaux", CROSSE_C)
    if mobiles:
        with f.repere(CROSSE_C):
            _anneaux(f)


def _anneaux(f: Forge):
    """Les trois anneaux, centrés sur l'origine. Le grand tourne sur un axe vertical, entre toit et crosse."""
    d = lambda *t: np.linalg.multi_dot([rotation(a, math.radians(b)) for a, b in t]) if len(t) > 1 else rotation(t[0][0], math.radians(t[0][1]))
    e = cycle(f, 1.0, 1.0, 1.15, 1.5)
    n = cycle(f, 48, 48, 36, 44)
    anneau(f, (0, 0, 0), 2.72, 0.125 * e, d(("z", -45), ("x", 90)), n, cycle(f, 6, 4, 3, 3), gradue=24)
    anneau(f, (0, 0, 0), 2.14, 0.10 * e, d(("z", -45), ("x", 24), ("y", 12)), n, cycle(f, 6, 4, 3, 3), (0.16, 0.05), teinte="#E9D3A4")
    if f.detail < 3:
        anneau(f, (0, 0, 0), 1.56, 0.085 * e, d(("z", 20), ("x", 62), ("y", -20)), n, cycle(f, 6, 4, 3, 3), (-0.10, 0.12), teinte=VERT)
    if f.detail < 2:
        f.matiere("laiton", BRONZE)
        f.tube([(0, 0, -2.05), (0, 0, 2.95)], 0.05, 5)
        for z in (-2.72, 2.72):
            f.tour([(0, -0.20), (0.17, -0.12), (0.17, 0.12), (0, 0.20)], 7, (0, 0, z))
    f.matiere("verre_chaud", "#FFE7C2")
    r = 0.52
    f.tour([(0, -r), (r * 0.72, -r * 0.70), (r, 0), (r * 0.72, r * 0.70), (0, r)] if f.detail < 2 else [(0, -r), (r, 0), (0, r)], cycle(f, 10, 8, 7, 6))
    f.prise("Lumiere_Fanal", (0, 0, 0))
    if f.detail == 0:
        f.matiere("laiton")
        for k in range(8):
            t = TAU * k / 8
            v = np.array([math.cos(t), 0, math.sin(t)])
            l = 1.18 if k % 2 == 0 else 0.86
            b = np.array([math.cos(math.pi / 4), math.sin(math.pi / 4), 0]) * v[0] + np.array([0, 0, 1.0]) * v[2]
            f.tube([b * 0.46, b * l], [0.12, 0.004], 4, bouts=False)


def _apophyses(f: Forge, lame):
    """Douze pointes d'os sur le dos de la crosse, une par vertèbre, une par heure."""
    os_ = []
    for k, (ou, _, large) in enumerate(HEURES):
        i = int(np.argmin(np.abs(lame.s - ou * lame.s[-1])))
        dos = lame.c[i] - CROSSE_C if lame.c[i][2] > 44 else np.array([0.7071, 0.7071, 0.12])
        dos = unitaire(dos - lame.t[i] * np.dot(dos, lame.t[i]))
        r = lame.rayon(i, dos) * 1.1
        l = 0.95 * large ** 1.4
        p = lame.c[i] + dos * (r - 0.38 * large)
        os_.append(Os([p, p + dos * (0.30 * large + l * 0.35), p + dos * (0.38 * large + l) + lame.t[i] * l * 0.62], [0.52 * large, 0.24 * large, 0.02], [0.26 * large, 0.13 * large, 0.02], 0, cap=lame.t[i], n=16))
    ossature(f, os_, [cycle(f, (5, 7), (2, 5))] * len(os_), k=0)


def _collisions(f: Forge, lame):
    """Des volumes simples : on passe sous les quatre arches, on s'assoit sur les bancs, on se pose sur la galerie et le beffroi."""
    prisme8 = lambda h, w, z: np.column_stack([octogone(h, w), np.full(8, z)])
    for k in range(4):
        with f.repere(tour=90 * k):
            # Une pile d'angle, de l'arche de devant à celle de tribord.
            pile = [(1.5, -4.45), (1.5, -3.5), (3.5, -1.5), (4.45, -1.5), (4.45, -2.9), (2.9, -4.45)]
            f.volume_convexe([(x, y, z) for x, y in pile for z in (0.0, 5.4)])
            f.volume((0, -3.93, 4.42), (3.1, 0.86, 1.96))
            for s in (-1, 1):
                f.volume((s * 2.22, -4.62, 0.25), (1.28, 0.58, 0.50))
        with f.repere(tour=90 * k - 45):
            # La racine : large au pavé, mince à la corniche. Celle de l'arrière bâbord est la lame.
            l0, l1, r1 = (1.75, 1.25, 5.95) if k == 2 else (1.45, 0.50, 5.75)
            f.volume_convexe([(x, y, z) for x, y0, y1, z in ((6.40, -l0, l0, 0.0), (4.4, -l0, l0, 0.0), (6.15, -l1, l1, 1.15), (4.4, -l1, l1, 1.15), (r1, -l1, l1, 3.4), (4.2, -l1, l1, 3.4), (5.5, -l1 * 0.9, l1 * 0.9, 5.4), (4.0, -l1 * 0.9, l1 * 0.9, 5.4)) for y in (y0, y1)])
    f.volume_convexe(np.vstack([prisme8(4.35, 2.87, 5.02), prisme8(4.35, 2.87, 5.42)]))
    for z0, z1 in ((5.4, 7.8), (7.8, 11.5), (11.5, Z_GALERIE)):
        f.volume_convexe(np.vstack([prisme8(float(fut(z)) + 0.05, float(fut(z)) * PAN, z) for z in (z0, z1)]))
    f.volume_convexe(np.vstack([prisme8(*GAL, Z_GALERIE), prisme8(*GAL, Z_GALERIE + 0.2)]))
    # L'os nu du col, puis la tête, le plancher des cloches, les poteaux, la coquille et la crosse.
    def troncon(z0, z1, marge=0.9):
        i = [int(np.argmin(np.abs(lame.c[:180, 2] - z))) for z in (z0, z1)]
        q = np.array([(sx, sy) for sx in (-1, 1) for sy in (-1, 1)]) * marge
        f.volume_convexe(np.vstack([lame.c[j] + lame.u[j] * (q[:, :1] * lame.a[j]) + lame.v[j] * (q[:, 1:] * lame.b[j]) for j in i]))
    troncon(18.6, 22.5), troncon(22.5, 26.4)
    f.volume((0.15, -1.12, 22.6), (1.7, 1.7, 7.8))
    f.volume_convexe(np.vstack([prisme8(2.75, 1.9, 25.55), prisme8(TETE[0] + 0.14, TETE[1] + 0.06, 26.6), prisme8(3.98, 3.05, Z_CLOCHES - 0.1), prisme8(3.98, 3.05, Z_CLOCHES + 0.14)]))
    for sx, sy in ((-1, -1), (1, -1), (-1, 1)):
        f.volume((sx * 3.15, sy * 3.15, 36.6), (0.75, 0.75, 4.6))
    troncon(34.3, 38.6), troncon(38.6, 43.5), troncon(43.5, 47.5)
    a = np.arange(10) / 10 * TAU
    f.volume_convexe([(float(r) * math.cos(t), float(r) * math.sin(t), float(z)) for r, z in (_spire(0.0), _spire(0.12), _spire(0.45), _spire(1.0)) for t in a])


def tour_heure(d, mobiles=True):
    """La Tour de l'Heure. `mobiles` : faux pour l'ôter de sa cloche, de son balancier et de ses anneaux, si le moteur les anime."""
    f = Forge("SM_AEL_OST_Tour_Heure", d, graine=460)
    lame = epine()
    rac = racines(lame)
    _porche(f)
    _fut(f)
    if d < 2:
        _vis(f)
    _galerie(f)
    _col(f, lame)
    _tete(f)
    _cloches(f, mobiles)
    _coquille(f)
    _couronne(f, mobiles)
    pivot = (0, -float(fut(7.9)) + 0.42, 7.9)
    lean = math.degrees(math.atan2(float(fut(7.9)) - float(fut(15.4)), 7.5))
    with f.repere(pivot, base=rotation("x", -math.radians(lean))):
        f.prise("Balancier")
        if mobiles and d < 2:
            _balancier(f)
    for k, z in JUPES.items():
        _jupe(f, k, z, limite=1.62 if k == 3 else None)
    os_ = [lame] + rac + (orteils() if d < 2 else [])
    fin = [(_anneaux_lame(d), cycle(f, 28, 11, 7, 4))] + [cycle(f, (40, 22), (15, 8), (8, 5), (3, 3))] * 3 + [(6, 8) if d == 0 else (4, 5)] * 8

    def dehors(p):
        """Ce que la maçonnerie cache : l'intérieur du fût et des piles."""
        q = np.abs(p[:, :2])
        h = np.where(p[:, 2] < Z_PORCHE, 4.35, fut(p[:, 2]))
        dedans = (np.maximum(q[:, 0], q[:, 1]) < h - 0.35) & (q.sum(1) < 1.66 * h - 0.40)
        porche = (p[:, 2] < Z_PORCHE) & (np.maximum(q[:, 0], q[:, 1]) < 3.4) & (q.sum(1) < 5.4)
        return ~(dedans & (p[:, 2] < Z_GALERIE - 0.1)) | porche
    ossature(f, os_, fin, k=0.9, garde=dehors, sol=-0.02)
    if d == 0:
        _collisions(f, lame)
    if d < 2:
        for t in (0.165, 0.235, 0.30, 0.41, 0.47):
            collier(f, lame, t, 0.20)
        _apophyses(f, lame)
    finir(f, {"fer_noir": ("laiton", "#5B4A3C"), "bois_clair": ("bois_sombre", "#FFFFFF"), "verre_froid": "verre_chaud"}, mousse=0.5,
          loin=cycle(f, 1.0, 1.0, 0.72, 0.60), lueur=cycle(f, 1.0, 1.0, 0.45, 0.45),
          passage=lambda x, y, z: 0.9 * (z < 0.62))                # le pavé, et les bancs où l'on s'assied
    return f


# ================================================================================================ les aiguilles
def aiguille(d, minutes=False):
    """Une aiguille des grands cadrans : pivot à l'origine, pointe vers +Z, face vers -Y. La grande passe devant la petite.
    La petite porte la queue enroulée d'Ostrelle ; la grande, une longue plume d'os."""
    f = Forge("SM_AEL_OST_Tour_Aiguille_" + ("Minutes" if minutes else "Heures"), d, graine=461 + minutes)
    y0 = -0.095 if minutes else 0.0                 # le plan de l'aiguille : la grande devant, un doigt de jour entre les deux
    e = 0.030
    def lame(demi, m=11):
        """Un profil symétrique : [(z, demi-largeur)] lissé, en polygone."""
        q = lisser([(w, z, 0) for z, w in demi], cycle(f, m * 2, m, max(5, m // 2), 5))[:, :2]
        q[:, 0] = np.maximum(q[:, 0], 0.015)
        return np.vstack([q, q[::-1] * (-1, 1)])
    bronze = "#4A3E3A"
    if minutes:
        corps, coeur = [(-0.62, 0.02), (-0.50, 0.12), (-0.22, 0.055), (0.0, 0.085), (0.55, 0.055), (1.25, 0.115), (1.75, 0.060), (2.18, 0.004)], [(0.66, 0.008), (1.20, 0.055), (1.68, 0.024), (1.95, 0.004)]
    else:
        corps, coeur = [(-0.42, 0.02), (-0.32, 0.13), (-0.12, 0.075), (0.0, 0.11), (0.34, 0.075), (0.66, 0.085), (1.02, 0.17), (1.28, 0.085), (1.56, 0.004)], [(0.86, 0.008), (1.03, 0.085), (1.22, 0.040), (1.38, 0.004)]
    f.matiere("laiton", bronze)
    f.prisme(lame(corps, 11), -y0 - e, -y0 + e, 0.011, base=FACADE)
    if d < 3:
        f.matiere(*(("calcaire_lisse", "#FFF6E4") if d < 2 else ("laiton", "#FFF1CE")))
        f.prisme(lame(coeur, 7), -y0 + e - 0.004, -y0 + e + 0.014, 0, base=FACADE, sans=("bas",))
    if d < 2:
        f.matiere("laiton")
        if minutes:
            for z in (0.36, 0.52):
                f.boite((0, y0 - 0.006, z), (0.19, 0.076, 0.045), 0.010)
            etoile(f, (0, y0 - e, -0.47), 0.15, 8, 0.03, creux=0.40)
        else:
            # Deux queues qui s'enroulent de part et d'autre de la tige.
            for s in (-1, 1):
                t = np.linspace(0, 1, cycle(f, 17, 8))
                a = math.pi * (1.5 + 2.35 * t * s)
                r = 0.200 * (1 - 0.74 * t)
                g = np.column_stack([s * 0.225 + r * np.cos(a), np.full(len(t), y0), 0.50 + r * np.sin(a)])
                f.tube(np.vstack([(s * 0.05, y0, 0.24), g]), np.concatenate([[0.036], 0.036 * (1 - 0.5 * t)]), cycle(f, 5, 4), haut=(0, -1, 0))
            etoile(f, (0, y0 - e, 0.0), 0.0 + 0.24, 8, 0.03, creux=0.45)
    f.matiere("laiton", "#E8CFA0" if d < 2 else None)
    prof = [(0.17, -y0 - 0.02), (0.17, -y0 + 0.045), (0.12, -y0 + 0.07), (0.0, -y0 + 0.085)] if minutes else [(0.21, -0.03), (0.21, 0.035), (0.0, 0.045)]
    f.tour(prof if d < 2 else [prof[0], prof[-1]], cycle(f, 18, 14, 12, 12), base=FACADE)
    return f
