"""Les bords d'Ostrelle : le parapet du Titan, les clôtures des terrains à bâtir, leur portail et leur écriteau, l'abri des bêtes.

Le parapet se recopie trois cent cinquante fois. Il ne montre donc qu'une chose, mais elle bouge : une houle de laiton passe
entre des côtes d'os, d'un module à l'autre sans couture. Sa section est la même aux deux bouts, on peut l'étirer et la
plier un peu.
"""
from __future__ import annotations

import math

import numpy as np

from ..commun import kit
from ..commun.actif import Actif
from ..commun.forge import Forge, lineaire, rotation, unitaire
from .rue_lumiere import CARRE, LOIN, OCTO, bague, grand_os
from .rue_objets import LONG, PAILLE, botte, brins, foin, lame
from .rue_outils import (BLEUE, BLEUE_CLAIRE, BOIS, BOIS_USE, CREME, DOS, FACE, INDIGO, IVOIRE, IVOIRE_VIEUX, OS, S, TAU, chiffres, collier, doublure, fin, finir, os_, reunir, ruban)

PAS = 3.0                                                                        # la longueur d'un module de parapet
H = 1.10                                                                         # la hauteur de sa main courante


# ------------------------------------------------------------------------------------------------ parapet
def _pierre(f, contour, teinte, joints=(0.0,), biseau=0.010):
    """Un cours de pierre le long du module : le même profil (y, z) aux deux bouts, un joint ouvert entre deux blocs."""
    f.matiere(OS, teinte)
    bords = [-PAS / 2, *joints, PAS / 2] if f.detail == 0 else [-PAS / 2, PAS / 2]
    for a, b in zip(bords[:-1], bords[1:]):
        f.prisme(contour, a, b, biseau, base=LONG, seuil=50, sans=("haut", "bas") if f.detail else ())


def _houle_laiton(x):
    """La hauteur du filet de laiton : la même, avec la même pente, à x = -1,5 et à x = +1,5."""
    t = x / PAS * TAU
    return 0.600 + 0.115 * np.sin(t) + 0.030 * np.sin(2 * t + 0.8)


def parapet(d=0):
    f = Forge("SM_AEL_OST_Parapet", d, 101)
    if d < 2:
        _pierre(f, [(-0.165, 0), (0.165, 0), (0.165, 0.155), (0.120, 0.215), (-0.120, 0.215), (-0.165, 0.155)], BLEUE, joints=(-0.42, 0.61))
        n = 7 if d == 0 else 3
        dessus = [(0.150 * math.cos(t), 1.018 + (H - 1.018) * math.sin(t) ** 0.8) for t in np.linspace(0, math.pi, n + 2)][1:-1]
        _pierre(f, [(-0.105, 0.950), (0.105, 0.950), (0.150, 0.985), (0.150, 1.018)] + dessus + [(-0.150, 1.018), (-0.150, 0.985)], BLEUE_CLAIRE, joints=(0.11,))
    else:
        f.matiere(OS, BLEUE)
        f.boite((0, 0, 0.108), (PAS, 0.33, 0.215), 0, sans=("-z", "-x", "+x"))
        f.matiere(OS, BLEUE_CLAIRE)
        f.boite((0, 0, 1.03), (PAS, 0.29, 0.14), 0, sans=("-x", "+x"))
    # Les côtes : douze par module, un pas de vingt-cinq centimètres qui continue chez le voisin. Leur cambrure respire.
    k = np.arange(12)
    xs = (k + 0.5) * PAS / 12 - PAS / 2
    lean = np.sin(xs / PAS * TAU + 0.6)
    if d == 2:
        f.matiere(OS, "#CDBE9F")
        for x in xs[1::3]:
            f.boite((x, 0, 0.58), (0.10, 0.05, 0.76), 0, sans=("-z", "+z"))
    elif d == 3:
        f.matiere(OS, "#B9AB8F")
        f.boite((0, 0, 0.58), (PAS * 0.62, 0.04, 0.76), 0, sans=("-z", "+z", "-x", "+x"))
    else:
        for i, (x, w) in enumerate(zip(xs, lean)):
            c = 0.062 * w
            y = 0.018 * (1 if i % 2 else -1)
            p = [(x - c * 0.55, y, 0.20), (x + c * 0.70, y * 0.5, 0.42), (x + c, 0, 0.60), (x + c * 0.45, -y * 0.5, 0.78), (x - c * 0.75, -y, 0.965)]
            f.matiere(OS, (IVOIRE, "#F4E6C8", IVOIRE_VIEUX)[i % 3 if i % 5 else 0])
            f.tube(p, [(0.034, 0.027), (0.021, 0.020), (0.026, 0.024), (0.021, 0.020), (0.034, 0.027)], 5 if d == 0 else 4, lisse=7 if d == 0 else 6, haut=(0, 1, 0), bouts=False)
        # La houle passe devant une côte, derrière la suivante.
        m = 36 if d == 0 else 12
        t = np.linspace(-PAS / 2, PAS / 2, m + 1)
        y = 0.041 * np.sin(((t + PAS / 2) / (PAS / 12)) * math.pi) if d == 0 else 0 * t
        z = _houle_laiton(t)
        f.matiere("laiton")
        with fin(f, 2.0):
            f.tube(np.stack([t, y, z], 1), [(0.0155, 0.0155)] * len(t), 5 if d == 0 else 4, haut=(0, 1, 0), bouts=False)
            if d == 0:
                f.tube(np.stack([t[::4], 0 * t[::4], 0 * t[::4] + 0.262], 1), [(0.010, 0.016)] * len(t[::4]), 4, haut=(0, 1, 0), bouts=False)
                f.tube(np.stack([t[::4], 0 * t[::4], 0 * t[::4] + 0.905], 1), [(0.010, 0.016)] * len(t[::4]), 4, haut=(0, 1, 0), bouts=False)
                # Une étoile par module, prise dans la crête de la houle : trois mètres, trois mètres, trois mètres.
                xe = 0.56
                for b in (FACE, DOS):
                    kit.etoile(f, (xe, 0, float(_houle_laiton(xe)) + 0.012), 0.135, relief=0.052, base=b)
    f.volume((0, 0, H / 2), (PAS, 0.32, H))
    return finir(f, 0.50, 0.30, 0.25, 0.35)


def pilier(d=0):
    """Le pilier du parapet : aux angles, aux rampes, et tous les cinq modules. Une niche allumée regarde la ville."""
    f = Forge("SM_AEL_OST_Parapet_Pilier", d, 102)
    f.matiere(OS, BLEUE)
    if d >= 2:
        f.boite((0, 0, 0.13), (0.50, 0.50, 0.26), 0, sans=("-z",))
        f.matiere(OS, BLEUE_CLAIRE)
        f.boite((0, 0, 0.73), (0.38, 0.38, 0.94), 0, haut=(0.94, 0.94), sans=("-z",))
        f.boite((0, 0, 1.27), (0.50, 0.50, 0.14), 0)
        if d == 2:
            f.matiere(OS, IVOIRE)
            f.tour([(0.16, 1.34), (0.13, 1.44), (0, 1.56)], 7)
        else:
            f.matiere(OS, IVOIRE)
            f.boite((0, 0, 1.44), (0.24, 0.24, 0.22), 0, haut=(0.3, 0.3), sans=("-z",))
        if d == 2:
            f.matiere("verre_chaud")
            f.polygone([(-0.085, -0.186, 0.66), (0.085, -0.186, 0.66), (0.085, -0.186, 0.98), (-0.085, -0.186, 0.98)])
        f.volume((0, 0, 0.72), (0.48, 0.48, 1.44))
        return finir(f, 0.45, 0.30, 0.3)
    f.boite((0, 0, 0.13), (0.50, 0.50, 0.26), 0.030, fil="x", haut=(0.94, 0.94), sans=("-z",))
    f.matiere(OS, BLEUE_CLAIRE)
    f.boite((0, 0, 0.72), (0.38, 0.38, 0.96), 0.022, fil="z", haut=(0.94, 0.94), sans=("-z", "+z"))
    f.boite((0, 0, 1.235), (0.46, 0.46, 0.07), 0.018, fil="x")
    f.matiere(OS, BLEUE)
    f.boite((0, 0, 1.305), (0.52, 0.52, 0.08), 0.022, fil="x")
    # Une côte à chaque angle, que des colliers de laiton tiennent contre la pierre.
    for sx in (-1, 1):
        for sy in (-1, 1):
            os_(f, [(sx * 0.205, sy * 0.205, 0.20), (sx * 0.200, sy * 0.200, 0.50), (sx * 0.186, sy * 0.186, 0.86), (sx * 0.198, sy * 0.198, 1.12), (sx * 0.226, sy * 0.226, 1.28)], [0.040, 0.031, 0.027, 0.031, 0.044], 6, 9, plat=0.9, pas=0.11, anneaux=0.05, bouts=False)
    f.matiere("laiton")
    c = 0.205
    for z in (0.47, 1.07):
        f.prisme([(-c, -c), (c, -c), (c, c), (-c, c)], z - 0.018, z + 0.018, 0.005)
    # La niche : une ogive de nacre derrière trois barreaux.
    b = kit.baie(0.19, 0.40, 1.0, 7 if d == 0 else 4)
    f.matiere("verre_chaud")
    f.prisme(b, 0.187, 0.190, base=FACE, centre=(0, 0, 0.58), sans=("bas", "cotes"))
    f.matiere("laiton")
    if d == 0:
        q = np.array([(x, -0.196, 0.58 + z) for x, z in b])
        f.tube(np.vstack([q, q[:1]]), 0.014, 4, haut=(0, 1, 0), bouts=False)
        for x in (-0.032, 0.032):
            f.tube([(x, -0.196, 0.58), (x, -0.196, 0.955)], 0.006, 4, bouts=False)
    f.prise("Lumiere_00", (0, -0.30, 0.80))
    # Le couronnement : une petite carapace à côtes, et son bouton de laiton.
    f.matiere(OS, IVOIRE)
    n = 16 if d == 0 else 8
    a = np.arange(n) / n * TAU
    niveaux = [(0.200, 1.345), (0.205, 1.385), (0.150, 1.465), (0.060, 1.520)]
    for (r0, z0), (r1, z1) in zip(niveaux[:-1], niveaux[1:]):
        w = 1 + (0.075 if d == 0 else 0.0) * np.cos(a * n / 2)
        A = np.stack([r0 * w * np.cos(a), r0 * w * np.sin(a), 0 * a + z0], 1)
        B = np.stack([r1 * w * np.cos(a), r1 * w * np.sin(a), 0 * a + z1], 1)
        j = np.roll(np.arange(n), -1)
        P = np.stack([A, A[j], B[j], B], 1)
        N = unitaire(P * (1, 1, 0) * 1.0 + np.array([0, 0, 0.10]))
        f.poser(P, N, P[..., [0, 2]])
    f.matiere("laiton")
    f.tour([(0.070, 1.505), (0.078, 1.520), (0.045, 1.545), (0.052, 1.575), (0.0, 1.625)], 8, seuil=60)
    f.volume((0, 0, 0.72), (0.48, 0.48, 1.44))
    return finir(f, 0.55, 0.30, 0.28, 0.35)


# ------------------------------------------------------------------------------------------------ terrains à bâtir
def cloture(d=0):
    """La clôture d'un terrain à vendre : deux pieux par module, deux lisses qui se joignent bout à bout sous un lien de corde."""
    f = Forge("SM_AEL_OST_Cloture", d, 103)
    a = f.alea
    if d >= 2:
        f.matiere("bois_clair", "#C9A988")
        for x in (-0.5, 0.5):
            f.boite((x, 0, 0.60), (0.09, 0.09, 1.20), 0, sans=("-z",))
        for z in (0.45, 0.88) if d == 2 else (0.70,):
            f.boite((0, 0, z), (2.0, 0.05, 0.09), 0, sans=("-x", "+x"))
        f.volume((0, 0, 0.60), (2.0, 0.16, 1.20))
        return finir(f, 0.35, 0.3, 0.25)
    for x, h, b in ((-0.5, 1.13, 0.012), (0.5, 1.17, -0.010)):
        f.matiere("bois_clair", "#C9A988")
        f.tube([(x, 0, 0.0), (x + b, 0, 0.55), (x, 0, h - 0.10)], [0.050, 0.046, 0.043], section=OCTO if d == 0 else CARRE, seuil=30, bouts=False)
        # La tête du pieu est une pointe d'os cerclée : on sait de quel sol on parle.
        f.matiere(OS, IVOIRE)
        f.tour([(0.052, h - 0.13), (0.054, h - 0.09), (0.038, h - 0.02), (0.0, h + 0.03)], 7, (x, 0, 0), seuil=60)
        if d == 0:
            collier(f, (x, 0, h - 0.125), 0.050, 0.030, n=8, jonc=0.006)
    for z, c in ((0.42, 0.022), (0.86, -0.020)):
        y = -0.062
        f.matiere("bois_clair", "#DDC3A2")
        x = np.linspace(-1, 1, 7 if d == 0 else 3)
        f.tube(np.stack([x, 0 * x + y, z + c * np.cos(x * math.pi / 2)], 1), [(0.040, 0.024)] * len(x), section=CARRE if d else kit.CHANFREIN, haut=(0, 1, 0), bouts=False, seuil=30)
        if d == 0:
            f.matiere("corde")
            for px in (-0.5, 0.5):                                               # la ligature des lisses sur les pieux
                zz = z + c * math.cos(px * math.pi / 2)
                for s in (-1, 1):
                    f.tube([(px - 0.062, y - 0.032, zz - s * 0.045), (px + 0.062, y - 0.032, zz + s * 0.045)], 0.009, 4, bouts=False)
                    f.tube([(px + s * 0.060, y - 0.030, zz - 0.045), (px + s * 0.064, 0.0, zz), (px + s * 0.060, y - 0.030, zz + 0.045)], 0.009, 4, bouts=False)
            for s in (-1, 1):                                                    # et le lien du joint : une moitié chez chaque voisin
                f.tube([(s * 0.945, y, z), (s * 1.0, y, z)], [(0.052, 0.036)] * 2, 7, haut=(0, 1, 0), bouts=False)
    if d == 0:
        # Le cordeau de l'arpenteur et ses fanions, un indigo, un crème : le terrain attend quelqu'un.
        f.matiere("corde", "#F1E8D6")
        x = np.linspace(-1, 1, 9)
        zc = lambda x: 1.045 - 0.035 * np.cos(x * math.pi / 2)
        f.tube(np.stack([x, 0 * x + 0.052, zc(x)], 1), 0.006, 3, bouts=False)
        f.matiere("toile")
        for k, (px, t) in enumerate(((-0.75, INDIGO), (-0.25, CREME), (0.25, INDIGO), (0.75, CREME))):
            v = a.uniform(-0.02, 0.05)
            c = lineaire(t)
            A, B, C = (px - 0.062, 0.052, zc(px - 0.062)), (px + 0.062, 0.052, zc(px + 0.062)), (px + a.uniform(-0.02, 0.02), 0.052 + v, zc(px) - 0.19)
            p = np.array([A, C, B])
            f.poser(p[None], np.broadcast_to(unitaire(np.cross(p[1] - p[0], p[2] - p[0])), (1, 3, 3)), p[None, :, [0, 2]], teinte=np.broadcast_to(c, (1, 3, 3)))
    f.volume((0, 0, 0.60), (2.0, 0.16, 1.20))
    return finir(f, 0.50, 0.25, 0.25, 0.4)


def angle(d=0):
    """Le pieu d'angle : plus gros que les autres, sur un dé de pierre bleue ; les lisses des deux côtés s'y nouent."""
    f = Forge("SM_AEL_OST_Cloture_Angle", d, 107)
    f.volume((0, 0, 0.66), (0.24, 0.24, 1.32))
    if d >= 2:
        f.matiere("bois_clair", "#C9A988")
        f.boite((0, 0, 0.66), (0.16, 0.16, 1.32), 0, sans=("-z",))
        return finir(f, 0.35, 0.3, 0.25)
    f.matiere(OS, BLEUE)
    f.boite((0, 0, 0.10), (0.28, 0.28, 0.20), 0.022, fil="x", haut=(0.86, 0.86), sans=("-z",))
    f.matiere("bois_clair", "#C9A988")
    f.tube([(0, 0, 0.19), (0.008, 0.004, 0.60), (0, 0, 1.18)], [0.086, 0.080, 0.074], section=OCTO if d == 0 else CARRE, seuil=30, bouts=d == 1)
    f.matiere(OS, IVOIRE)
    f.tour([(0.084, 1.15), (0.092, 1.20), (0.066, 1.28), (0.040, 1.33), (0.0, 1.40)], 9 if d == 0 else 5, seuil=60)
    if d == 0:
        collier(f, (0, 0, 1.145), 0.080, 0.036, n=8, jonc=0.008)
        f.matiere("corde")
        for z in (0.42, 0.86):                                                   # trois tours de corde à la hauteur de chaque lisse
            t = np.linspace(0, 3 * TAU, 25)
            f.tube(np.stack([0.092 * np.cos(t), 0.092 * np.sin(t), z - 0.045 + 0.030 * t / TAU], 1), 0.014, 4, bouts=False)
    return finir(f, 0.50, 0.25, 0.25, 0.4)


def portail(d=0):
    """Le portail d'un terrain : deux côtes qui se saluent sans se toucher, l'enseigne entre elles, et deux vantaux sur rail,
    poussés derrière la clôture. L'ouverture de 4,4 m reste libre."""
    f = Forge("SM_AEL_OST_Portail_Terrain", d, 104)
    for s in (-1, 1):
        x = 2.36 * s
        f.matiere(OS, BLEUE)
        f.boite((x, 0, 0.17), (0.32, 0.34, 0.34), 0.022, fil="x", haut=(0.92, 0.92), sans=("-z",))
        k = 1.0 if s > 0 else 0.90                                               # l'une plus haute que l'autre
        p = [(x, 0, 0.20), (x + 0.02 * s, 0, 1.0), (x + 0.03 * s, 0, 2.1), (x - 0.10 * s, 0.02 * s, 2.95 * k), (x - 0.62 * s, 0.05 * s, 3.62 * k), (x - 1.35 * s, 0.06 * s, 3.92 * k), (x - 1.95 * s, 0.06 * s, 3.82 * k)]
        q, r = grand_os(f, p, [0.115, 0.098, 0.105, 0.115, 0.100, 0.066, 0.014], 8, 24, pas=0.20, haut=(s, 0, 0), bouts=False)
        if d < 2:
            for z in (0.46, 2.05):
                bague(f, q, r, int(np.argmin(np.abs(q[:, 2] - z))), 0.09, (s, 0, 0), 8, jonc=0.010)
    # L'enseigne des logements : elle pend au point où les deux côtes se cherchent.
    z0 = 3.60
    f.matiere("bois_sombre", BOIS)
    f.boite((0, 0, z0 - 0.42), (0.82, 0.07, 0.82), 0.014, fil="x")
    f.matiere("enseignes")
    for s in (-1, 1):
        f.carton((0, s * 0.037, z0 - 0.42), 0.76, 0.76, kit.case("logement"), base=np.eye(3) if s < 0 else rotation("z", math.pi))
    if d < 2:
        f.matiere("laiton")
        for s, z in ((-1, 3.50), (1, 3.80)):                                     # deux chaînes, de longueurs inégales
            f.tube([(0.30 * s, 0, z0 - 0.03), (0.46 * s, 0.03 * s, z)], 0.012, 4, bouts=False)
        f.boite((0, 0, z0 - 0.005), (0.70, 0.09, 0.035), 0.006)
    # Les vantaux : planches et écharpe, roue de laiton, rail à fleur de sol.
    for s in (-1, 1):
        x0, x1, y = 2.26 * s, 4.42 * s, 0.185
        c, l = (x0 + x1) / 2, abs(x1 - x0)
        if d >= 2:
            f.matiere("bois_sombre", BOIS_USE)
            f.boite((c, y, 0.66), (l, 0.05, 0.95), 0, fil="x")
            continue
        n = 9 if d == 0 else 0
        for k in range(n):
            t = (k + 0.5) / n
            zh = 1.02 + 0.10 * math.sin(t * math.pi)
            lame(f, (x0 + (x1 - x0) * t, y, 0.19), (x0 + (x1 - x0) * t, y, zh), l / n - 0.060, 0.024, (0, 1, 0), 0.10, "#F0DCCB")
        if d == 1:
            f.matiere("bois_sombre", BOIS_USE)
            f.boite((c, y, 0.62), (l, 0.024, 0.86), 0, fil="x")
        f.matiere("bois_sombre", BOIS)
        for z in (0.27, 0.86):
            f.boite((c, y - 0.026, z), (l, 0.034, 0.095), 0.006, fil="x")
        f.poutre((x0 + 0.05 * s, y - 0.028, 0.30), (x1 - 0.05 * s, y - 0.028, 0.83), 0.075, 0.030, 0.005, dessus=(0, 1, 0))
        f.matiere("laiton")
        for x in (x0 + 0.28 * s, x1 - 0.28 * s):
            f.tour([(0, -0.016), (0.092, -0.016), (0.105, -0.010), (0.092, 0.0), (0.105, 0.010), (0.092, 0.016), (0.03, 0.022), (0, 0.022)], 14 if d == 0 else 10, (x, y - 0.052, 0.107), base=FACE)
    if d < 2:
        f.matiere("laiton", "#D9B98A")
        f.boite((0, 0.185, 0.006), (8.86, 0.05, 0.012), 0, fil="x", sans=("-z",))
    for s in (-1, 1):
        f.volume((2.36 * s, 0, 1.3), (0.32, 0.34, 2.6))
        f.volume((3.34 * s, 0.18, 0.56), (2.16, 0.08, 1.12))
    if d >= 2:
        reunir(f, LOIN)
    return finir(f, 0.50, 0.40, 0.30, 0.35)


# Les lettres de l'écriteau, dans le même carré que les chiffres de laiton : (largeur, traits).
LETTRES = {
    "T": (0.56, [[(0.0, 1.0), (0.56, 1.0)], [(0.28, 1.0), (0.28, 0.0)]]),
    "E": (0.46, [[(0.46, 1.0), (0.0, 1.0), (0.0, 0.0), (0.46, 0.0)], [(0.0, 0.52), (0.38, 0.52)]]),
    "R": (0.52, [[(0.0, 0.0), (0.0, 1.0), (0.34, 1.0), (0.48, 0.88), (0.48, 0.66), (0.34, 0.52), (0.0, 0.52)], [(0.24, 0.52), (0.52, 0.0)]]),
    "A": (0.60, [[(0.0, 0.0), (0.30, 1.0), (0.60, 0.0)], [(0.11, 0.34), (0.49, 0.34)]]),
    "À": (0.60, [[(0.0, 0.0), (0.30, 1.0), (0.60, 0.0)], [(0.11, 0.34), (0.49, 0.34)], [(0.18, 1.34), (0.34, 1.14)]]),
    "Â": (0.60, [[(0.0, 0.0), (0.30, 1.0), (0.60, 0.0)], [(0.11, 0.34), (0.49, 0.34)], [(0.12, 1.14), (0.30, 1.34), (0.48, 1.14)]]),
    "I": (0.10, [[(0.05, 0.0), (0.05, 1.0)]]),
    "N": (0.58, [[(0.0, 0.0), (0.0, 1.0), (0.58, 0.0), (0.58, 1.0)]]),
    "B": (0.50, [[(0.0, 0.52), (0.0, 1.0), (0.32, 1.0), (0.44, 0.88), (0.44, 0.64), (0.32, 0.52), (0.0, 0.52), (0.0, 0.0), (0.36, 0.0), (0.50, 0.13), (0.50, 0.39), (0.36, 0.52)]]),
    " ": (0.30, []),
}


def lettres(f, texte, centre, h, base=FACE, graisse=0.13, chasse=0.17):
    """Un mot peint au trait, centré. La couleur est celle de la matière courante."""
    total = sum(LETTRES[c][0] for c in texte) + chasse * (len(texte) - 1)
    x = -total / 2
    for c in texte:
        l, traits = LETTRES[c]
        for t in traits:
            ruban(f, (np.asarray(t, float) + (x, -0.5)) * h, graisse * h, base, centre)
        x += l + chasse
    return total * h


def ecriteau(d=0):
    """« Terrain à bâtir » : la planche peinte, le plan de la maison épinglé dessous, la clé qui attend."""
    from .rue_emblemes import cle
    f = Forge("SM_AEL_OST_Ecriteau", d, 105)
    b = rotation("x", math.radians(-7))
    for s in (-1, 1):
        f.matiere(OS, BLEUE)
        if d < 3:
            f.boite((0.52 * s, 0.03, 0.05), (0.20, 0.30, 0.10), 0.012, fil="y", sans=("-z",))
        f.matiere("bois_sombre", BOIS)
        f.poutre((0.52 * s, 0.0, 0.02), (0.475 * s, 0.13, 1.86 + 0.05 * s), 0.075, 0.060, 0.008, dessus=(0, 1, 0)) if d < 3 else f.poutre((0.52 * s, 0, 0), (0.475 * s, 0.13, 1.88), 0.08, 0.06, 0, dessus=(0, 1, 0))
    c = np.array([0, -0.014, 1.0])                                               # le panneau est cloué devant les montants
    f.matiere("bois_sombre", BOIS_USE)
    f.prisme([(-0.66, 0.47), (0.66, 0.50), (0.66, 0.78), (0.30, 0.86), (-0.28, 0.84), (-0.66, 0.74)] if d < 2 else [(-0.66, 0.48), (0.66, 0.48), (0.66, 0.80), (-0.66, 0.80)], 0.0, 0.040, 0.008, base=b @ FACE, centre=c)
    f.matiere("bois_clair", "#E0C8AA")
    f.prisme([(-0.50, -0.46), (0.50, -0.46), (0.50, 0.42), (-0.50, 0.42)], 0.0, 0.026, 0.006, base=b @ FACE, centre=c)
    # Le plan de la maison : parchemin, encre indigo.
    e = b @ np.array([0, -1.0, 0])
    p0 = c + b @ np.array([-0.055, 0, -0.02])
    pose = lambda k: p0 + e * k
    f.matiere("toile", "#F4E4C0")
    if d < 2:
        f.nappe(lambda u, v: tuple((p0[:, None, None] + (b @ np.array([[1.0, 0, 0], [0, 0, 1.0], [0, -1.0, 0]]).T)[:, 0][:, None, None] * ((u - 0.5) * 0.76)
                                    + (b @ np.array([0, 0, 1.0]))[:, None, None] * ((v - 0.5) * 0.76)
                                    + e[:, None, None] * (0.030 + 0.022 * np.abs(2 * v - 1) ** 6 + 0.008 * np.abs(2 * u - 1) ** 6))), 6, 8, recto_verso=True)
    else:
        f.polygone([p0 + b @ np.array(q) for q in ((-0.38, -0.030, -0.38), (0.38, -0.030, -0.38), (0.38, -0.030, 0.38), (-0.38, -0.030, 0.38))])
    if d == 0:
        f.matiere("toile", INDIGO)
        m = pose(0.0345)
        B = b @ FACE
        trait = lambda pts, g=0.010, ferme=False: ruban(f, pts, g, B, m, 0.0, ferme)
        trait([(-0.22, -0.20), (0.22, -0.20), (0.22, 0.04), (-0.22, 0.04)], 0.012, True)                          # la façade
        trait([(-0.29, 0.03), (-0.16, 0.10), (0.0, 0.27), (0.16, 0.10), (0.29, 0.03)], 0.014)                     # le toit relevé
        trait([(0.055 * math.cos(t), 0.115 + 0.055 * math.sin(t)) for t in np.arange(10) / 10 * TAU], 0.008, True)  # l'œil-de-bœuf
        trait([(-0.05, -0.20), (-0.05, -0.06), (0.0, -0.03), (0.05, -0.06), (0.05, -0.20)], 0.009)                 # la porte
        for x in (-0.14, 0.14):
            trait([(x - 0.035, -0.12), (x + 0.035, -0.12), (x + 0.035, -0.04), (x - 0.035, -0.04)], 0.007, True)
        trait([(-0.22, -0.275), (0.22, -0.275)], 0.006)                                                           # la cote, et ses deux taquets
        for x in (-0.22, 0.22):
            trait([(x, -0.295), (x, -0.255)], 0.006)
        chiffres(f, "14", m + b @ np.array([0.0, -0.0005, -0.318]), 0.050, B, 0.14, matiere="toile", teinte=INDIGO)
        for x, z in ((-0.35, 0.35), (0.35, 0.35), (-0.35, -0.35), (0.35, -0.35)):
            kit.cheville(f, pose(0.045) + b @ np.array([x, 0, z]), 0.012, e)
        f.matiere("toile", "#FFF6DF")                                            # et l'annonce, peinte sur la planche
        lettres(f, "TERRAIN À BÂTIR", c + b @ np.array([0, -0.0415, 0.635]), 0.105, B)
    if d < 2:
        f.matiere("laiton")                                                      # la clé, à son crochet
        q = c + b @ np.array([0.505, -0.045, 0.36])
        f.tube([q + (0, 0.03, 0.03), q + (0, -0.03, 0.03), q + (0, -0.04, 0.06)], 0.008, 4)
        g = Forge("cle", d, 1)
        cle(g, 0.5)
        with f.repere(q + (0.0, -0.025, -0.47), 4, echelle=0.52):
            f.ajouter(g)
        for k in (-0.52, 0.52):
            kit.cheville(f, c + b @ np.array([k, -0.04, 0.62]), 0.018, e)
    f.volume_convexe([(x, y, z) for x in (-0.66, 0.66) for y, z in ((-0.12, 0), (0.18, 0), (0.24, 1.9), (0.06, 1.9))])
    if d >= 2:
        reunir(f, {"laiton": "bois_sombre", "bois_clair": "bois_sombre"})
    return finir(f, 0.50, 0.30, 0.25, 0.3)


# ------------------------------------------------------------------------------------------------ les bêtes
def mangeoire(d=0):
    """Une auge de bois sur deux côtes, le râtelier de foin au-dessus, le bac d'eau au bout."""
    f = Forge("SM_AEL_OST_Mangeoire", d, 106)
    l = 1.36
    x0 = -0.26
    if d >= 2:
        f.matiere("bois_sombre", BOIS_USE)
        f.boite((x0, 0, 0.36), (l, 0.50, 0.42), 0, sans=())
        f.matiere(OS, BLEUE)
        f.boite((0.70, 0, 0.28), (0.52, 0.52, 0.56), 0, sans=("-z",))
        f.matiere("corde", PAILLE)
        f.boite((x0, 0.0, 0.88), (l * 0.94, 0.50, 0.62), 0, haut=(0.9, 0.5), sans=("-z",) if d == 3 else ())
        f.volume((0, 0, 0.45), (1.92, 0.58, 0.90))
        return finir(f, 0.4, 0.3, 0.25)
    # L'auge : quatre planches évasées, posées dans le creux de deux côtes.
    prof = [(-0.25, 0.60), (-0.17, 0.25), (0.17, 0.25), (0.25, 0.60)]
    ext = [(-0.285, 0.60), (-0.195, 0.215), (0.195, 0.215), (0.285, 0.60)]
    f.matiere("bois_sombre", BOIS_USE)
    f.prisme(ext + prof[::-1], x0 - l / 2, x0 + l / 2, 0.006, base=LONG, seuil=20)
    for s in (-1, 1):
        f.prisme([(-0.262, 0.62), (-0.18, 0.232), (0.18, 0.232), (0.262, 0.62)], x0 + s * (l / 2 - 0.05) - 0.018, x0 + s * (l / 2 - 0.05) + 0.018, 0, base=LONG)
    for x in (x0 - 0.46, x0 + 0.46):
        for s in (-1, 1):
            os_(f, [(x, s * 0.290, 0.0), (x, s * 0.250, 0.16), (x, s * 0.292, 0.42), (x, s * 0.315, 0.64), (x, s * 0.292, 0.92), (x, s * 0.20, 1.16), (x, s * 0.05, 1.30)], [0.046, 0.034, 0.036, 0.032, 0.030, 0.026, 0.014], 7, 14, plat=0.85, pas=0.12, anneaux=0.05, haut=(1, 0, 0), bouts=False)
        f.matiere("bois_sombre", BOIS)
        f.poutre((x, -0.27, 0.185), (x, 0.27, 0.185), 0.060, 0.055, 0.006)
    # Le râtelier : une gouttière à claire-voie pleine de foin.
    f.matiere("bois_sombre", BOIS)
    f.poutre((x0 - 0.60, 0, 1.285), (x0 + 0.60, 0, 1.285), 0.055, 0.055, 0.008)
    for s in (-1, 1):
        f.poutre((x0 - 0.60, s * 0.262, 1.02), (x0 + 0.60, s * 0.262, 1.02), 0.045, 0.045, 0.006)
        if d == 0:
            for k in range(7):
                x = x0 - 0.54 + 0.18 * k
                f.matiere("bois_clair", "#C9A988")
                f.tube([(x, s * 0.262, 1.02), (x, s * 0.060, 0.735)], 0.011, 5, bouts=False)
    foin(f, (x0, 0, 0.80), 1.16, 0.44, 0.36, 26, 1.3)
    foin(f, (x0, 0, 0.44), l - 0.12, 0.42, 0.12, 10, 3.1)
    # Le bac d'eau : un creux d'os et de pierre bleue, où il reste de l'eau.
    c = (0.70, 0, 0)
    f.matiere(OS, BLEUE)
    f.tour([(0.215, 0), (0.225, 0.05), (0.200, 0.10), (0.262, 0.40), (0.272, 0.52), (0.262, 0.56), (0.225, 0.56), (0.205, 0.44)], 14, c, seuil=40)
    f.matiere("eau")
    f.tour([(0.212, 0.475), (0, 0.475)], 14, c)
    if d == 0:
        f.matiere("bois_clair", "#C9A988")                                       # une écope oubliée au bord
        f.tour([(0.035, 0), (0.042, 0.05)], 8, (0.62, -0.17, 0.555))
        f.tube([(0.63, -0.15, 0.59), (0.86, 0.10, 0.60)], 0.010, 5)
    f.volume((0, 0, 0.45), (1.92, 0.58, 0.90))
    return finir(f, 0.55, 0.40, 0.25, 0.35)


def abri(d=0):
    """L'abri des bêtes, 5 × 3 m : deux arcs d'os portent un toit d'écailles qui se relève vers l'enclos."""
    f = Forge("SM_AEL_OST_Abri_Betes", d, 107)
    s = S
    L, P = 5.0, 3.0
    # Le toit : une seule pente cintrée, haute devant, basse derrière. u le long de x, v du faîte (devant) à l'égout (derrière).
    yb = lambda v: -1.62 + 3.24 * v
    zb = lambda v: 2.92 - 0.18 * np.sin(v * math.pi) * -1.0 - 0.92 * v ** 1.35
    surf = lambda u, v: ((np.asarray(u, float) - 0.5) * (L + 0.36), yb(np.asarray(v, float)), zb(np.asarray(v, float)) + 0.10 * np.abs(2 * np.asarray(u, float) - 1) ** 3)
    f.matiere("tuile", s.toits[0])
    f.couverture(surf, 14, 9, teintes=list(s.toits), epaisseur=0.045, leve=0.08)
    if d:
        doublure(f, 0.09)
    else:
        f.matiere("bois_sombre", "#C9B4A4")
        dessous = lambda u, v, z: tuple(np.stack(surf(u, v)) - np.array([0, 0, z]).reshape(3, *([1] * np.ndim(u))))
        f.nappe(lambda u, v: dessous(1 - u, v, 0.050), 10, 8)                    # vue de dessous
        f.nappe(lambda u, v: dessous(u, v, 0.046), 10, 8)                        # et de dessus : sans elle, le jour passerait par les joints des écailles
    if d < 2:
        for sx in (-1, 1):                                                       # planches de rive
            v = np.linspace(0, 1, 9 if d == 0 else 5)
            q = np.stack(surf(np.full(len(v), 0.5 + 0.5 * sx), v), 1)
            f.matiere("bois_sombre", BOIS)
            f.tube(q - (0, 0, 0.02), [(0.030, 0.095)] * len(v), section=CARRE if d else kit.CHANFREIN, haut=(0, 0, 1), seuil=30)
        u = np.linspace(0, 1, 9)
        q = np.stack(surf(u, np.zeros(9)), 1)
        f.tube(q + (0, -0.01, 0.0), [(0.035, 0.085)] * 9, section=CARRE if d else kit.CHANFREIN, haut=(0, 0, 1), seuil=30)
        f.matiere("tuile", s.toits[-1])                                          # la faîtière, à l'avant
        f.tube(q + (0, 0.05, 0.10), [(0.11, 0.075)] * 9, 7 if d == 0 else 5)
    # Les poteaux : des côtes devant, des pieux derrière.
    for x in (-2.36, 0.0, 2.36):
        t = 0.10 * abs(x) / 2.36
        zt = 2.80 + t
        if d >= 2:
            f.matiere(OS, IVOIRE)
            f.boite((x, -1.33, zt / 2), (0.15, 0.15, zt), 0, sans=("-z", "+z"))
            continue
        f.matiere(OS, BLEUE)
        f.boite((x, -1.33, 0.13), (0.32, 0.32, 0.26), 0.022, fil="x", haut=(0.9, 0.9), sans=("-z",))
        sx = np.sign(x)
        q, r = grand_os(f, [(x, -1.33, 0.15), (x + 0.03 * sx, -1.34, 0.9), (x + 0.03 * sx, -1.36, 1.8), (x, -1.38, 2.40), (x, -1.44, zt - 0.02)], [0.092, 0.078, 0.082, 0.080, 0.062], 8, 14, pas=0.19, haut=(0, -1, 0), bouts=False)
        if x:                                                                    # un aisselier qui se recourbe vers le milieu
            os_(f, [(x, -1.35, 1.72), (x - 0.18 * sx, -1.36, 2.18), (x - 0.62 * sx, -1.38, 2.56), (x - 1.05 * sx, -1.40, 2.70)], [0.030, 0.052, 0.045, 0.014], 7, 12, plat=0.8, pas=0.14, haut=(0, 1, 0), bouts=False)
        else:
            for k in (-1, 1):
                os_(f, [(0, -1.35, 1.80), (k * 0.16, -1.36, 2.22), (k * 0.50, -1.38, 2.55), (k * 0.86, -1.40, 2.66)], [0.026, 0.046, 0.040, 0.012], 7, 12, plat=0.8, pas=0.14, haut=(0, 1, 0), bouts=False)
        for z in (0.62, 1.78):
            bague(f, q, r, int(np.argmin(np.abs(q[:, 2] - z))), 0.08, (0, -1, 0), 8, jonc=0.009)
    # Le mur du fond et les demi-joues : planches debout, jours réguliers ; un soubassement de pierre bleue.
    if d < 3:
        f.matiere(OS, BLEUE)
        f.boite((0, 1.36, 0.21), (4.92, 0.20, 0.42), 0.02, fil="x", sans=("-z",))
        for sx in (-1, 1):
            f.boite((sx * 2.36, 0.62, 0.21), (0.20, 1.30, 0.42), 0.02, fil="y", sans=("-z",))
    if d == 0:
        for k in range(20):
            x = -2.33 + 4.66 * k / 19
            lame(f, (x, 1.36, 0.42), (x, 1.36, float(zb((1.36 + 1.62) / 3.24)) - 0.06), 0.222, 0.035, (0, 1, 0), 0.12, "#F0DCCB")
        for sx in (-1, 1):
            for k in range(5):
                y = 0.10 + 0.25 * k
                lame(f, (sx * 2.36, y, 0.42), (sx * 2.36, y, 1.52 + 0.06 * math.sin(k)), 0.222, 0.035, (1, 0, 0), 0.12, "#F0DCCB")
    else:
        f.matiere("bois_sombre", BOIS_USE)
        zt = float(zb((1.36 + 1.62) / 3.24)) - 0.06
        z0 = 0.42 if d < 3 else 0.0
        f.boite((0, 1.36, (z0 + zt) / 2), (4.86, 0.05, zt - z0), 0, fil="z", sans=("-z",))
        for sx in (-1, 1):
            f.boite((sx * 2.36, 0.62, (z0 + 1.54) / 2), (0.05, 1.24, 1.54 - z0), 0, fil="z", sans=("-z",))
    if d < 2:
        f.matiere("bois_sombre", BOIS)
        for sx in (-1, 1):
            f.boite((sx * 2.36, 0.62, 1.60), (0.10, 1.36, 0.08), 0.010, fil="y")
            f.boite((sx * 2.36, 1.36, 1.10), (0.13, 0.13, 2.18), 0.012, fil="z", sans=("-z",))
        f.poutre((-2.50, -1.42, 2.80), (2.50, -1.42, 2.80), 0.12, 0.13, 0.012)    # la sablière de devant
        f.poutre((-2.45, 1.36, 2.02), (2.45, 1.36, 2.02), 0.10, 0.12, 0.012)
        for x in (-2.0, -1.0, 0.0, 1.0, 2.0) if d == 0 else ():                  # chevrons
            v = np.linspace(0.05, 0.95, 5)
            q = np.stack(surf(np.full(5, x / (L + 0.36) + 0.5), v), 1) - (0, 0, 0.11)
            f.tube(q, [(0.035, 0.045)] * 5, section=CARRE, haut=(0, 0, 1), bouts=False, seuil=30)
    # Dedans : la litière, le râtelier, la selle d'une bête qui dort.
    if d < 2:
        f.matiere("corde", PAILLE)
        with fin(f, 1.4):
            devant = lambda u: -1.02 + 0.13 * np.sin(u * 15.0 + 0.6) + 0.07 * np.sin(u * 37.0)      # la litière déborde un peu, par paquets
            f.nappe(lambda u, v: ((u - 0.5) * 4.5, devant(u) + (1.25 - devant(u)) * v, 0.050 + 0.045 * np.sin(u * 19 + v * 5) * np.sin(v * 11) - 0.056 * np.maximum(np.abs(2 * u - 1), np.abs(2 * v - 1)) ** 6), 28, 9)
            if d == 0:
                n = 90
                x, y = f.alea.uniform(-2.2, 2.2, n), f.alea.uniform(-1.12, 1.1, n)
                brins(f, np.stack([x, y, np.full(n, 0.045)], 1), np.stack([f.alea.normal(size=n), f.alea.normal(size=n), f.alea.uniform(0.0, 0.35, n)], 1), 0.24, 0.011, PAILLE)
        foin(f, (-1.55, 0.86, 0.02), 1.35, 0.85, 0.72, 26, 0.7, cartes=False)
        botte(f, (1.72, 0.98, 0.03), 0.86, 0.46, 0.38, 4, cartes=False)
        botte(f, (1.66, 0.96, 0.41), 0.82, 0.44, 0.36, -5, cartes=False)
        botte(f, (0.92, 1.02, 0.03), 0.80, 0.42, 0.36, 86, cartes=False)
        kit.lanterne(f, (1.18, -1.40, 2.22), 0.34, suspendue=False, pompon=False)
        f.matiere("laiton")
        f.tube([(1.18, -1.40, 2.56), (1.18, -1.40, 2.75)], 0.008, 4, bouts=False)
    if d == 0:
        from .rue_emblemes import selle
        g = Forge("selle", 0, 1)
        selle(g, 0.6)
        f.matiere("bois_sombre", BOIS)                                           # le porte-selle, pris dans la joue de droite
        f.poutre((2.32, 0.42, 1.60), (1.62, 0.42, 1.60), 0.10, 0.10, 0.01)
        with f.repere((1.98, 0.42, 1.12), 180, echelle=0.80):
            f.ajouter(g)
        f.matiere("corde")                                                       # la longe, roulée sur sa cheville
        for k in range(3):
            t = np.linspace(0, TAU, 13)
            f.tube(np.stack([-2.31 + 0 * t + 0.012 * k, 0.50 + 0.14 * np.sin(t), 1.25 + (0.20 + 0.02 * k) * np.cos(t)], 1), 0.012, 4, bouts=False)
    f.volume((0, 1.36, 1.05), (4.92, 0.22, 2.10))
    for sx in (-1, 1):
        f.volume((sx * 2.36, 0.62, 0.80), (0.20, 1.36, 1.60))
    for x in (-2.36, 0.0, 2.36):
        f.volume((x, -1.33, 1.3), (0.30, 0.30, 2.6))
    f.volume((-1.55, 0.86, 0.32), (1.20, 0.72, 0.60))
    f.volume((1.50, 0.98, 0.38), (1.30, 0.66, 0.76))
    f.volume_convexe([(x, y, z) for x in (-2.68, 2.68) for y, z in ((-1.62, 2.86), (1.62, 1.92), (1.62, 2.12), (0.0, 2.80), (-1.62, 3.08))])
    reunir(f, LOIN | {"tuile": "tuile_rang"} if d >= 2 else {"cuivre_patine": "laiton", "toile": "corde"} | ({"tuile": "tuile_rang"} if d else {}))
    return finir(f, 0.55, 0.60, 0.35, 0.35)


CATALOGUE = {
    "SM_AEL_OST_Parapet": Actif(parapet, 1800, ecrans=(1.0, 0.16, 0.06, 0.02), note="module de 3,0 m ; ses deux bouts ont la même section ; s'étire de ±10 % et suit une courbe jusqu'à 6° par joint"),
    "SM_AEL_OST_Parapet_Pilier": Actif(pilier, 1900, ecrans=(1.0, 0.14, 0.05, 0.02), note="la niche regarde la ville (-Y)"),
    "SM_AEL_OST_Cloture": Actif(cloture, 1100, ecrans=(1.0, 0.14, 0.05, 0.02), note="module de 2,0 m, à poser bout à bout ; les pieux sont à ±0,5 m ; un Cloture_Angle à chaque coin"),
    "SM_AEL_OST_Cloture_Angle": Actif(angle, 700, ecrans=(1.0, 0.12, 0.05, 0.02), lods=(0, 1, 2), note="aux quatre coins d'un terrain, et contre le portail s'il en faut un"),
    "SM_AEL_OST_Portail_Terrain": Actif(portail, 5200, ecrans=(1.0, 0.25, 0.08, 0.03), note="ouverture libre de 4,4 m ; les vantaux coulissent derrière la clôture, vers +Y"),
    "SM_AEL_OST_Ecriteau": Actif(ecriteau, 2200, ecrans=(1.0, 0.18, 0.06, 0.02)),
    "SM_AEL_OST_Mangeoire": Actif(mangeoire, 3000, ecrans=(1.0, 0.18, 0.06, 0.02)),
    "SM_AEL_OST_Abri_Betes": Actif(abri, 11000, ecrans=(1.0, 0.28, 0.09, 0.03), note="ouvert vers -Y"),
}
