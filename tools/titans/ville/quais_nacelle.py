"""Les nacelles : la potence du quai, la cabine en cage d'oiseau, son battant, et un mètre de câble.

Le portique est modelé pour le bord x = +12 du ponton : son origine est sur ce bord, au milieu de l'ouverture, et +X est le vide.
À l'autre bord on le tourne d'un demi-tour. La cabine pend à BRAS mètres de l'origine ; son plancher est à z = 0, son pivot au
centre du plancher, sa porte du côté -X, vers le quai.

Où passe l'effort. La cabine tient par quatre côtes qui partent du dessous du plancher, passent dehors et se rejoignent dans la
couronne du toit. Le câble monte à la grande poulie, redescend le long de l'os jusqu'à la poulie de renvoi, puis au tambour. Le
bréchet - deux os et une clé - prend la charge en compression ; deux haubans la rendent au ponton, en arrière.
"""
from __future__ import annotations

import math

import numpy as np

from ..commun import kit
from ..commun.forge import Forge, cercle, lineaire, rotation, unitaire
from .quais_outils import *  # noqa: F401,F403

BRAS = NACELLE_X - LARGEUR / 2                     # 5 m : du bord du ponton au câble
A, B = 3.55, 2.42                                  # demi-côté du plancher, demi-côté droit (les coins sont coupés)
PLAN = [(A, -B), (A, B), (B, A), (-B, A), (-A, B), (-A, -B), (-B, -A), (B, -A)]
PORTE = 1.30                                       # demi-largeur de la porte : deux battants de 1,30 m
EGOUT, COURONNE = 2.86, 5.42                       # la rive du toit, le bas de la couronne
CROCHET = 6.25                                     # où le câble s'attache
PALIER = 1.18                                      # l'avancée du palier au-delà du bord du ponton


# ------------------------------------------------------------------------------------------------ la cabine
def _dome(u, v, h=0.0):
    """Le toit : une cloche carrée en bas, ronde en haut, dont les quatre coins se relèvent. u fait le tour, v descend."""
    u, v = np.broadcast_arrays(np.asarray(u, float), np.asarray(v, float))
    a = TAU * u + PI / 4
    w = np.interp(v, (0, 0.12, 0.28, 0.50, 0.72, 0.90, 1.0), (0.30, 0.62, 1.12, 1.94, 2.86, 3.46, 3.74))
    z = np.interp(v, (0, 0.12, 0.28, 0.50, 0.72, 0.90, 1.0), (5.46, 5.10, 4.62, 3.98, 3.36, 2.98, EGOUT))
    p = 2.0 + 2.2 * v
    r = w / (np.abs(np.cos(a)) ** p + np.abs(np.sin(a)) ** p) ** (1 / p)
    coin = np.abs(np.sin(2 * a)) ** 3
    return (r + h) * np.cos(a), (r + h) * np.sin(a), z + 0.20 * coin * v ** 3 + h * 0.8


def _rive(n, demi=3.36, z=2.70, p=4.2):
    a = np.arange(n + 1) / n * TAU                                   # le joint tombe au milieu d'un côté, où l'anneau est droit
    r = demi / (np.abs(np.cos(a)) ** p + np.abs(np.sin(a)) ** p) ** (1 / p)
    return np.stack([r * np.cos(a), r * np.sin(a), np.full(n + 1, z)], 1)


def _cote_cage(sx, sy) -> Os:
    """Une des quatre côtes : elle porte le plancher par-dessous, bombe au dehors, et suit l'arête du toit jusqu'à la couronne."""
    haut = []
    for v in (0.90, 0.72, 0.50, 0.28, 0.10):
        x, y, z = _dome(0.0, v)
        haut.append((float(x) + 0.03, float(y) + 0.03, float(z) + 0.07))
    pts = np.array([(0.24, 0.24, -0.27), (1.5, 1.5, -0.27), (2.55, 2.55, -0.20), (3.02, 3.02, 0.06), (3.20, 3.20, 0.9), (3.22, 3.22, 1.8), (3.10, 3.10, 2.6), *haut, (0.20, 0.20, 5.62)])
    r = [0.10, 0.115, 0.15, 0.17, 0.145, 0.125, 0.125, 0.125, 0.12, 0.11, 0.095, 0.08, 0.06]
    return Os(pts * (sx, sy, 1), r, 0.86, haut=(0, 0, -1), crete=0.12)


GARDE = 1.08                                       # la hauteur du garde-corps


def _lisses(f: Forge, points):
    """La main courante et la plinthe de la cage, d'un seul tenant : sept côtés, d'un montant de la porte à l'autre."""
    p = np.column_stack([np.asarray(points, float), np.zeros(len(points))])
    f.matiere("bois_sombre", BOIS)
    f.tube(p + (0, 0, GARDE), [(0.085, 0.05)] * len(p), section=kit.CHANFREIN if f.detail == 0 else kit.CARRE, seuil=30, bouts=False)
    f.tube(p + (0, 0, 0.09), [(0.045, 0.09)] * len(p), section=kit.CARRE, seuil=30, bouts=False)


def _garde(f: Forge, a, b, h=GARDE, ventre=0.11):
    """Un pan du garde-corps : des barreaux de laiton à ventre. De tout près de loin, `_lisses` porte la main courante et la plinthe."""
    d = f.detail
    a, b = np.array([*a, 0.0]), np.array([*b, 0.0])
    lo = float(np.linalg.norm(b - a))
    e = (b - a) / lo
    dehors = np.array([e[1], -e[0], 0])
    z = np.array([0, 0, 1.0])
    ax = kit._axe(e)
    if d >= 3:
        f.matiere("bois_sombre", BOIS)
        f.boite((a + b) / 2 + z * 0.09, (lo, 0.09, 0.18), 0, base=ax, sans=("-z", "+x", "-x"))
    f.matiere("laiton", LAITON if d < 2 else BRONZE)
    if d >= 2:
        f.boite((a + b) / 2 + z * (0.62 if d == 2 else 0.9), (lo, 0.03, 0.10 if d == 2 else 0.30), 0, base=ax, sans=("+x", "-x"))
        return
    n = max(2, round(lo / (0.30 if d == 0 else 0.62)))
    for k in range(n):
        q = a + e * lo * (k + 0.5) / n
        pts = [q + z * 0.17, q + dehors * ventre * 0.8 + z * 0.36, q + dehors * ventre + z * 0.56, q + z * (h - 0.02)] if d == 0 else [q + z * 0.17, q + dehors * ventre + z * 0.5, q + z * (h - 0.02)]
        f.tube(pts, 0.019, 3 if d else 4, bouts=False)
    if d == 0:
        f.tube([a + dehors * ventre * 0.98 + z * 0.55, b + dehors * ventre * 0.98 + z * 0.55], [(0.028, 0.012)] * 2, section=kit.CARRE, bouts=False)


def nacelle(d: int) -> Forge:
    f = Forge("SM_AEL_OST_Nacelle", d, 81)
    # Le plancher.
    f.matiere("bois_clair", "#D9DCDF")
    f.prisme(PLAN, -0.10, 0.0, 0, sans=("cotes",) if d < 2 else ("cotes", "bas"))
    f.matiere("bois_sombre", BOIS)
    f.prisme(PLAN, -0.19, 0.02, 0, trous=[[(x * 0.94, y * 0.94) for x, y in PLAN]] if d < 2 else (), sans=() if d < 2 else ("haut", "bas"))
    if d >= 2:                                     # le dessous, que voient ceux qui attendent au sol : des planches claires sous la croix des côtes
        f.matiere("bois_clair", "#D9DCDF")
        f.prisme(PLAN, -0.19, 0.0, 0, sans=("haut", "cotes"))
    if d < 2:
        for y in (-2.1, -0.75, 0.75, 2.1):
            f.boite((0, y, -0.15), (2 * (A if abs(y) < B else A) - 0.3, 0.12, 0.10), 0, sans=("+z", "+x", "-x"))
        rosace(f, (0, 0, 0.006), 1.35)
        rosace(f, (0, 0, -0.205), 1.45, base=np.diag([1.0, -1, -1]))
    # La cage : quatre côtes et la couronne.
    for sx in (-1, 1):
        for sy in (-1, 1):
            o = _cote_cage(sx, sy)
            if d == 3:
                f.matiere(MAT_OS, OS)
                f.tube(o.en(np.array([0.0, 0.30, 0.55, 0.95])), [0.12, 0.15, 0.13, 0.08], 3, bouts=False)
            else:
                o.poser(f, cotes=9 if d == 0 else 6, pas=0.55 if d < 2 else 0.75, bouts=False)
            if d < 2:
                for t, l in ((0.305, 0.20), (0.555, 0.16), (0.03, 0.14)):
                    o.collier(f, t, l, 0.022, 9, simple=True)
    if d < 3:
        f.matiere("laiton", LAITON)
        pr = [(0.0, -0.16), (0.40, -0.12), (0.46, 0.0), (0.36, 0.07), (0.30, 0.20), (0.36, 0.27), (0.24, 0.36), (0.12, 0.52), (0.10, 0.64), (0, 0.66)]
        f.tour(pr if d == 0 else pr[1::3] + [(0, 0.6)], 12 if d == 0 else 7, (0, 0, COURONNE), seuil=40)
        f.tube([(0.17 * math.sin(a), 0, CROCHET - 0.06 - 0.17 * math.cos(a)) for a in np.linspace(0, TAU, 11 if d == 0 else 6)], 0.042, 6, bouts=False, haut=(0, 1, 0))
        f.tour([(0, -0.30), (0.17, -0.24), (0.30, -0.10), (0.34, 0.0), (0, 0)], 10 if d == 0 else 6, (0, 0, -0.20), seuil=50)
    else:
        f.matiere("laiton", LAITON)
        f.tour([(0.42, -0.16), (0.06, CROCHET - COURONNE)], 6, (0, 0, COURONNE))
    # Le toit d'écailles.
    if d == 0:
        for v0, v1, m, r in ((0.62, 1.0, 50, 4), (0.30, 0.66, 34, 4), (0.03, 0.34, 18, 4)):
            f.matiere("tuile", EMAUX[0])
            f.couverture(lambda u, v, v0=v0, v1=v1: _dome(u, v0 + (v1 - v0) * v), m, r, 0.03, 0.055, teintes=list(EMAUX))
    else:
        f.matiere("tuile", EMAUX[1])
        f.couverture(lambda u, v: _dome(u, 0.03 + 0.97 * v), (0, 120, 145, 96)[d], (0, 16, 20, 10)[d], 0.03, 0.055, teintes=[lineaire(c) * 0.72 for c in EMAUX], matiere_loin="tuile")
        if d == 1:
            bigarrer(f, EMAUX)
    if d < 3:
        f.matiere("bois_sombre", "#D8C4B4")
        # La volige : dessous, dessus et tranche. Ses pans se serrent aux quatre coins, où le toit tourne court ; de loin, ce sont ceux des écailles.
        coins = np.array(([0, 5, 14, 27, 45, 63, 76, 85, 90], [0, 15, 30, 45, 60, 75, 90], [0, 30, 60, 90])[d]) / 360
        coins = np.concatenate([coins[:-1] + q / 4 for q in range(4)] + [[1.0]])
        tour, m, rangs = lambda u: np.interp(u, np.linspace(0, 1, len(coins)), coins), (len(coins) - 1) * (1 + d), (5, 4, 3)[d]
        volige = lambda u, v: _dome(tour(u), 0.04 + 0.96 * v, (-0.08, -0.10, -0.18)[d] + 0.03 * v ** 6)
        f.nappe(volige, m, rangs * (1 + d), epaisseur=0.055 if d == 0 else 0)
        if d == 0:
            del f.lots[-2:]                                    # le toit se referme sur lui-même : les deux tranches de la couture se feraient face
        if d:
            f.nappe(lambda u, v: _dome(tour(u), 1.0, (0, -0.07, -0.15)[d] * (1 - v) + 0.03 * v), m, 1)
        if d < 2:
            # La gorge : une frise de bois ferme l'entre-deux de la lisse et de la volige, plus haute aux coins, où le toit se relève.
            k = (0.302, 0.442)[d]
            def gorge(u, v):
                u, v = np.broadcast_arrays(np.asarray(u, float), np.asarray(v, float))
                a, p = TAU * tour(u) + PI / 4, 4.2
                r = 3.36 / (np.abs(np.cos(a)) ** p + np.abs(np.sin(a)) ** p) ** (1 / p)
                haut = (1 - k) * np.array(volige(u, 1 - 1 / rangs)) + k * np.array(volige(u, 1.0))          # sur la corde du dernier rang : aucun jour
                return tuple(q * (1 - v) + h * v for q, h in zip((r * np.cos(a), r * np.sin(a), 2.72), haut + np.array([0, 0, 0.02 * (d == 0)]).reshape(3, *[1] * np.ndim(u))))
            f.nappe(gorge, m, 1 + d, recto_verso=True)
        # La lisse haute, qui reçoit les poteaux et porte la toile et les lanternes.
        f.matiere("bois_sombre", BOIS)
        r = _rive((24, 16, 8)[d])
        f.tube(r, [(0.07, 0.09)] * len(r), section=kit.CARRE, bouts=False, seuil=30)
        bandeau_toile(f, _rive(48 if d == 0 else 24, 3.44, 2.63), 0.34)
        f.matiere("bois_sombre", BOIS)
        for x, y in ((-3.42, -PORTE - 0.10), (-3.42, PORTE + 0.10), (3.42, -1.25), (3.42, 1.25), (-1.5, 3.42), (1.5, 3.42), (-1.5, -3.42), (1.5, -3.42)):
            f.boite((x, y, 1.36), (0.11, 0.11, 2.72), 0, fil="z", sans=("-z", "+z"))
    else:
        f.matiere("bois_sombre", "#D8C4B4")                    # le plafond, d'une seule face : du sol, on voit la cabine par dessous
        f.polygone(np.stack(_dome(np.arange(8, 0, -1) / 8, 1.0, 0.025), 1))
        f._teinte = melange("bois_sombre", (0.50, "bois_sombre", BOIS), (0.25, "toile", INDIGO), (0.25, "toile", CREME))          # la lisse et son lambrequin, d'une seule bande
        r = _rive(8, 3.42, 2.36)
        f.nappe(lambda u, v: (np.interp(u, np.arange(9) / 8, r[:, 0]), np.interp(u, np.arange(9) / 8, r[:, 1]), 2.36 + 0.50 * v), 8 * 4, 4, recto_verso=True)
    # Les garde-corps : sept côtés pleins, et le huitième s'ouvre.
    k = 0.985
    for i in range(8):
        a, b = np.array(PLAN[i]) * k, np.array(PLAN[(i + 1) % 8]) * k
        if i == 4:
            _garde(f, a, (a[0], PORTE + 0.10))
            _garde(f, (a[0], -PORTE - 0.10), b)
        else:
            _garde(f, a, b)
    if d < 3:
        _lisses(f, [(-A * k, -PORTE - 0.10), *(np.array(PLAN[i % 8]) * k for i in range(5, 13)), (-A * k, PORTE + 0.10)])
    # Le seuil : une langue de laiton qui rattrape le palier.
    f.matiere("laiton", BRONZE)
    f.boite((-A - 0.11, 0, -0.03), (0.22, 2 * PORTE + 0.1, 0.06), 0)
    for sx in (-1, 1):
        for sy in (-1, 1):
            fanal(f, (sx * 2.62, sy * 2.62, 2.02), 0.50, chaine=0.70)          # la chaîne monte jusqu'à la volige
    lampion(f, (0, 0, 3.62 if d < 3 else 2.98), 0.46, 0.90, "#FFE0B0", 10, "Lumiere_Toit")          # au dernier niveau, il passe sous le plafond, qui est plat
    if d < 3:
        for s in (-1, 1):
            banc(f, (0, s * 3.10, 0), 2.7, 0 if s > 0 else 180)
        cable(f, (0, 0, 4.04), (0, 0, 5.3), 0.02, cotes=3)
    if d < 2:
        # La main du passeur : un levier, un cornet, et le cadran qui dit la hauteur.
        f.matiere("laiton", LAITON)
        f.tour([(0.15, 0), (0.17, 0.05), (0.06, 0.13), (0.045, 0.6), (0.06, 1.05), (0.12, 1.12), (0, 1.14)], 8, (3.05, 0.55, 0))
        f.tube([(3.05, 0.55, 1.08), (2.92, 0.55, 1.30), (2.70, 0.55, 1.44)], [0.028, 0.024, 0.02], 5)
        f.tube([(3.42, -0.35, 0.95), (3.38, -0.35, 1.32), (3.24, -0.35, 1.50), (3.06, -0.35, 1.54)], [0.03, 0.035, 0.055, 0.12], 8, lisse=6)
        b = base_vers((-1, 0, 0), (0, -1, 0))
        f.tour([(0, 0), (0.27, 0), (0.29, 0.03), (0.25, 0.06), (0.24, 0.035)], 14 if d == 0 else 8, (3.38, 0, 1.62), base=b)
        f.matiere("toile", "#F4EBD8")
        f.tour([(0.24, 0.037), (0, 0.037)], 14 if d == 0 else 8, (3.38, 0, 1.62), base=b)
        f.matiere("bois_sombre", "#403A46")
        f.boite((3.334, 0.05, 1.68), (0.012, 0.03, 0.22), 0, base=rotation("x", 0.5))
        f.matiere("bois_sombre", BOIS)
        f.boite((3.40, 0, 1.62), (0.05, 2.4, 0.07), 0)
    f.prise("Crochet", (0, 0, CROCHET))
    f.prise("Battant_G", (-A + 0.05, PORTE, 0))
    f.prise("Battant_D", (-A + 0.05, -PORTE, 0))
    f.prise("Levier", (2.70, 0.55, 1.44))
    # Les volumes.
    f.volume((0, 0, -0.10), (2 * A, 2 * B, 0.20))
    f.volume((0, 0, -0.10), (2 * B, 2 * A, 0.20))
    f.volume((-A - 0.10, 0, -0.05), (0.24, 2 * PORTE, 0.10))
    for i in range(8):
        a, b = np.array(PLAN[i]) * k, np.array(PLAN[(i + 1) % 8]) * k
        for p, q in (((a[0], a[1]), (a[0], PORTE + 0.1)), ((a[0], -PORTE - 0.1), (b[0], b[1]))) if i == 4 else ((a, b),):
            p, q = np.asarray(p), np.asarray(q)
            f.volume(((p[0] + q[0]) / 2, (p[1] + q[1]) / 2, 0.55), (float(np.linalg.norm(q - p)), 0.10, 1.1), math.degrees(math.atan2(q[1] - p[1], q[0] - p[0])))
    for sx in (-1, 1):
        for sy in (-1, 1):
            f.volume((sx * 3.1, sy * 3.1, 1.4), (0.3, 0.3, 2.8), 45)
    f.volume((0, 0, 4.1), (5.4, 5.4, 2.4))
    return finir(f)


def battant(d: int) -> Forge:
    """Un battant de la porte : un mètre trente, le pivot sur ses gonds, l'extrémité libre vers -Y. Le même sert aux deux : sur la
    prise Battant_D il est tourné d'un demi-tour. Il s'ouvre en tournant autour de z, vers le dedans : de -90° à gauche, de +90° à droite."""
    f = Forge("SM_AEL_OST_Nacelle_Battant", d, 82)
    l = PORTE - 0.015
    haut = lambda t: 1.02 + 0.22 * np.sin(PI * 0.5 * (1 - t)) ** 1.5           # plus haut côté gonds : les deux dessinent une aile
    f.matiere("bois_sombre", BOIS)
    n = (9, 5, 3, 2)[d]
    t = np.linspace(0, 1, n)
    if d < 3:
        f.tube(np.stack([0 * t, -l * t, haut(t)], 1), [(0.05, 0.045)] * n, section=kit.CARRE, haut=(1, 0, 0), seuil=30)
        f.boite((0, -l / 2, 0.13), (0.045, l - 0.03, 0.14), 0.01 if d == 0 else 0)
        f.boite((0, -0.04, 0.62), (0.07, 0.08, 1.20), 0, fil="z")
        f.boite((0, -l + 0.035, 0.55), (0.06, 0.07, 0.95), 0, fil="z")
    else:
        f.boite((0, -l / 2, 0.6), (0.04, l, 1.1), 0)
    f.matiere("laiton", LAITON)
    if d < 2:
        for k in range(1, 5 if d == 0 else 3):                                 # des plumes de laiton, qui s'ouvrent depuis le bas du gond
            a = (k / 5 if d == 0 else k / 3)
            f.tube([(0, -0.10 - 0.10 * a, 0.20), (0, -l * (0.10 + 0.62 * a), 0.55), (0, -l * (0.06 + 0.92 * a), float(haut(a)) - 0.02)], [0.020, 0.018, 0.016], 4, lisse=5 if d == 0 else None, bouts=False)
        for z in (0.25, 0.95):
            f.tour([(0, -0.07), (0.05, -0.07), (0.05, 0.07), (0, 0.07)], 7, (0, 0, z))
        f.tour([(0.10, -0.025), (0.13, 0), (0.10, 0.025), (0.07, 0), (0.10, -0.025)], 9, (0, -l + 0.16, 0.72), base=base_vers((1, 0, 0), (0, 1, 0)), seuil=80)
    elif d == 2:
        f.boite((0, -l / 2, 0.6), (0.02, l * 0.9, 0.5), 0, sans=("+y", "-y"))
    f.volume((0, -l / 2, 0.56), (0.10, l, 1.12))
    return finir(f)


# ------------------------------------------------------------------------------------------------ la potence
CLE = np.array([4.35, 0.0, 9.62])                  # la clé du bréchet, où pend la grande poulie
RP = 0.62                                          # son rayon : le câble tombe à x = BRAS
JAMBES = 5.42
TAMBOUR = np.array([-2.05, 7.55, 1.02])
RENVOI = np.array([0.62, 4.75, 7.15])


def _jambe(s) -> Os:
    pts = np.array([(-0.95, JAMBES, 0.10), (-1.02, JAMBES + 0.10, 2.2), (-0.70, JAMBES, 4.6), (0.32, JAMBES - 0.95, 7.2), (2.05, 2.55, 9.05), (3.55, 0.85, 9.86), (4.32, 0.10, 9.98)])
    return Os(pts * (1, s, 1), [0.50, 0.36, 0.31, 0.31, 0.27, 0.23, 0.17], 0.80, haut=(0, 1, 0), crete=0.12, noeuds=((0.02, 0.18, 0.5),))


def portique(d: int) -> Forge:
    f = Forge("SM_AEL_OST_Portique_Nacelle", d, 83)
    by = base_vers((0, 1, 0), (1, 0, 0))
    bx = base_vers((1, 0, 0), (0, 1, 0))
    for s in (-1, 1):
        o = _jambe(s)
        o.poser(f, cotes=11 if d == 0 else 7, pas=0.75, bouts=d < 3)
        if d < 3:
            o.collier(f, 0.045, 0.55, 0.06, 11)
            o.collier(f, 0.40, 0.26, 0.05, 11)
            o.collier(f, 0.80, 0.22, 0.045, 10)
        if d < 2:
            # La semelle de pierre et ses quatre goujons.
            f.matiere("dalle", "#E9E0D2")
            f.prisme([(math.cos(a) * 0.86, math.sin(a) * 0.86) for a in np.arange(8) / 8 * TAU + PI / 8], 0, 0.20, 0.05 if d == 0 else 0, centre=(-0.95, s * JAMBES, 0), sans=("bas",))
            f.matiere("laiton", LAITON)
            for k in range(4 if d == 0 else 0):
                a = PI / 4 + PI / 2 * k
                f.tour([(0.065, 0), (0.065, 0.06), (0, 0.09)], 6, (-0.95 + 0.66 * math.cos(a), s * JAMBES + 0.66 * math.sin(a), 0.20))
            # Une épine sur la cuisse de l'os, où pend une lanterne.
            q = o.en(0.33)
            f.matiere(MAT_OS, OS)
            f.tube([q, q + (0.55, -s * 0.10, 0.30), q + (1.05, -s * 0.16, 0.22)], [0.13, 0.085, 0.035], 6, lisse=6)
        fanal(f, o.en(0.33) + (1.0, -s * 0.16, -0.86), 0.62, chaine=0.47)
    # Les entretoises : deux arcs d'os entre les jambes, comme les branches d'une lyre couchée.
    a, b = _jambe(-1), _jambe(1)
    f.matiere(MAT_OS, OS)
    for t, creux in ((0.60, 0.35), (0.76, 0.22)) if d < 2 else ((0.60, 0.35),):
        p, q = a.en(t), b.en(t)
        m = (p + q) / 2 + (0.05, 0, creux)
        o = Os([p, p + (m - p) * 0.5 + (0, 0, creux * 0.25), m, q + (m - q) * 0.5 + (0, 0, creux * 0.25), q], [0.17, 0.13, 0.12, 0.13, 0.17], 0.8, haut=(1, 0, 0))
        if d < 3:
            o.poser(f, cotes=8, pas=0.8, bouts=False)
        if d < 2:
            o.collier(f, 0.5, 0.34, 0.03, 9, simple=True)
    if d >= 3:
        f.matiere("laiton", BRONZE)
        f.tour([(0.26, -0.46), (0.38, 0.22), (0, 1.16)], 4, CLE + (0, 0, 0.42), seuil=80)
    if d < 3:
        # La clé, la chape et la grande poulie.
        f.matiere("laiton", LAITON if d == 0 else BRONZE)
        pr = [(0, -0.46), (0.26, -0.46), (0.36, -0.30), (0.33, 0.0), (0.38, 0.22), (0.20, 0.40), (0.10, 0.62), (0.14, 0.74), (0.05, 1.10), (0, 1.16)]
        f.tour(pr if d == 0 else [pr[1], pr[4], pr[9]], 12 if d == 0 else 7, CLE + (0, 0, 0.42), seuil=45)
        for s in (-1, 1):
            f.prisme([(-0.20, 0.10), (0.20, 0.10), (0.16, -0.60), (0.0, -0.78), (-0.16, -0.60)], -0.035, 0.035, 0, base=np.array([[1.0, 0, 0], [0, 0, -1.0], [0, 1.0, 0]]), centre=CLE + (0.03, s * 0.17, 0.02))
        axe = np.array([BRAS - RP, 0, CLE[2] - 0.55])
        poulie(f, axe, RP, 0.085, (0, 1, 0), n=18)
        # Le renvoi, serré contre la jambe +Y, et le tambour sur le quai.
        poulie(f, RENVOI, 0.40, 0.07, unitaire(np.array([0.35, 0.45, -0.1])), n=14)
        f.matiere("laiton", BRONZE)
        f.tube([_jambe(1).en(_jambe(1).a(2, 7.0)), RENVOI], [0.10, 0.07], 6)
    _tambour(f)
    # Le câble : cabine, grande poulie, renvoi, tambour. La portée sous la grande poulie est l'affaire de SM_AEL_OST_Cable.
    if d < 3:
        haut = np.array([BRAS - RP, 0, CLE[2] - 0.55 + RP])
        cable(f, haut + (-0.1, 0, 0), RENVOI + (0.05, -0.25, 0.32), 0.040, cotes=5)
        cable(f, RENVOI + (-0.30, 0.2, 0.1), TAMBOUR + (0.05, 0, 0.52), 0.040, cotes=5)
        f.matiere("laiton", BRONZE)
        if d == 0:
            f.tube([(axe[0] + RP * math.sin(t), 0, axe[2] + RP * math.cos(t)) for t in np.linspace(-0.2, PI / 2, 7)], 0.040, 5, bouts=False, haut=(0, 1, 0))
        # Les haubans rendent la charge au ponton.
        for s in (-1, 1):
            cable(f, (4.0, s * 0.18, 10.15), (-3.55, s * 5.6, 0.25), 0.045, cotes=5)
            f.matiere("laiton", LAITON)
            if d < 2:
                f.tour([(0.26, 0), (0.24, 0.10), (0.10, 0.18), (0.08, 0.34), (0, 0.38)], 8, (-3.55, s * 5.6, 0))
    _contrepoids(f)
    _palier(f)
    f.prise("Poulie", (BRAS, 0, CLE[2] - 0.55))
    f.prise("Cable", (BRAS, 0, CLE[2] - 0.55))
    f.prise("Cabine", (BRAS, 0, 0))
    f.prise("Tambour", TAMBOUR)
    for s, n in ((1, "G"), (-1, "D")):
        f.prise(f"Barriere_{n}", (PALIER - 0.32, s * 3.66, 1.02))
        f.volume((-0.95, s * JAMBES, 2.3), (1.2, 1.0, 4.6))
        f.volume((-0.1, s * 4.9, 6.0), (1.6, 1.0, 2.8))
    f.volume(TAMBOUR + (0, 0, -0.1), (2.9, 3.0, 2.0))
    f.volume((3.2, 0, 9.8), (3.4, 3.2, 1.2))
    return finir(f)


def _tambour(f: Forge):
    """Le treuil des nacelles : un tambour de corde entre deux joues d'os, sa grande roue dentée, son frein et la roue à main du passeur."""
    d = f.detail
    bx = base_vers((1, 0, 0), (0, 1, 0))
    with f.repere(TAMBOUR):
        if d >= 2:
            f.matiere("laiton", BRONZE)
            f.tour([(0, -1.0), (0.62, -1.0), (0.62, 1.0), (0, 1.0)], 8 if d == 2 else 6, base=bx)
            f.matiere(MAT_OS, OS)
            for x in (-1.12, 1.12) if d == 2 else ():
                f.prisme([(-0.95, -0.95), (0.95, -0.95), (0.0, 0.44)], -0.06, 0.06, 0, base=bx, centre=(x, 0, 0), sans=("cotes",))
            return
        f.matiere("bois_sombre", BOIS)
        for y in (-0.72, 0.72):
            f.boite((0, y, -0.93), (2.9, 0.22, 0.18), 0.02 if d == 0 else 0, sans=("-z",))
        f.matiere(MAT_OS, OS)
        joue = [(-0.95, -0.86), (0.95, -0.86), (0.80, -0.62), (0.42, 0.02), (0.22, 0.34), (0.0, 0.44), (-0.22, 0.34), (-0.42, 0.02), (-0.80, -0.62)]
        for x in (-1.12, 1.12):
            f.prisme(joue, -0.08, 0.08, 0.025, base=bx, centre=(x, 0, 0), trous=[[(0.30 * math.cos(a) , -0.50 + 0.17 * math.sin(a)) for a in np.arange(8) / 8 * TAU]] if d == 0 else ())
        # Le tambour, avec ses tours de câble.
        f.matiere("laiton", BRONZE)
        k = 11 if d == 0 else 1
        pr = [(0.46, -0.86)]
        for i in range(k):
            z0, dz = -0.86 + 1.72 * i / k, 1.72 / k
            pr += [(0.53, z0 + dz * 0.5), (0.46, z0 + dz)]
        with etire(f, (0.3, 1.0)):
            f.tour(pr, 14 if d == 0 else 8, base=bx, seuil=85)
        f.matiere("laiton", LAITON)
        for x in (-0.95, 0.95):
            f.tour([(0, -0.035), (0.70, -0.035), (0.70, 0.035), (0, 0.035)], 16 if d == 0 else 8, (x, 0, 0), base=bx)
        # La roue dentée, dehors, et son pignon.
        n = 24 if d == 0 else 9
        dent = []
        for i in range(n):
            a = TAU * i / n
            for da, r in ((-0.30, 0.70), (-0.16, 0.79), (0.16, 0.79), (0.30, 0.70)) if d == 0 else ((0, 0.76),):
                t = a + da * TAU / n
                dent.append((r * math.cos(t), r * math.sin(t)))
        f.prisme(dent, -0.05, 0.05, 0, base=bx, centre=(1.36, 0, 0), trous=[[(0.17 * math.cos(b) + 0.40 * math.cos(c), 0.17 * math.sin(b) + 0.40 * math.sin(c)) for b in np.arange(6) / 6 * TAU] for c in np.arange(5) / 5 * TAU] if d == 0 else ())
        f.tube([(-1.3, 0, 0), (1.52, 0, 0)], 0.075, 7)
        if d == 0:
            m = 9
            pig = []
            for i in range(m):
                a = TAU * i / m
                for da, r in ((-0.28, 0.17), (-0.14, 0.25), (0.14, 0.25), (0.28, 0.17)):
                    pig.append((r * math.cos(a + da * TAU / m), r * math.sin(a + da * TAU / m)))
            c = np.array([1.36, -0.98 * math.cos(0.3), 0.98 * math.sin(0.3)])
            f.prisme(pig, -0.055, 0.055, 0, base=bx, centre=c)
            f.tube([c - (0.3, 0, 0), c + (0.42, 0, 0)], 0.045, 6)
            f.tour([(0.40, -0.035), (0.445, 0), (0.40, 0.035), (0.355, 0), (0.40, -0.035)], 14, c + (0.36, 0, 0), base=bx, seuil=80)
            for i in range(4):
                a = i * PI / 4
                v = np.array([0, math.cos(a), math.sin(a)]) * 0.52
                f.tube([c + (0.36, 0, 0) - v, c + (0.36, 0, 0) + v], 0.022, 4)
            # Le frein : un bras de bois et une chaîne.
            f.matiere("bois_sombre", BOIS)
            f.tube([(-1.36, -0.76, -0.90), (-1.36, -0.55, 0.35), (-1.36, -0.75, 1.05)], [0.07, 0.055, 0.045], 6, lisse=6)


def _contrepoids(f: Forge):
    """Une graine de pierre cerclée de bronze, pendue au dehors, à côté de l'ouverture. Elle monte de vingt mètres quand la cabine en descend quatre cents."""
    d = f.detail
    c = np.array([0.95, 6.75, 2.1])
    tete = _jambe(1).en(0.47)
    f.matiere("dalle", "#CFC6B6")
    pr = [(0, -1.25), (0.16, -1.05), (0.46, -0.55), (0.60, 0.05), (0.56, 0.55), (0.34, 0.95), (0.18, 1.08), (0, 1.10)]
    f.tour(pr if d < 2 else pr[1::2] + [pr[-1]], 12 if d == 0 else 7, c, seuil=60)
    if d >= 3:
        return
    f.matiere(MAT_OS, OS)
    bras = Os([tete, tete + (0.55, 0.55, 0.55), (0.80, 6.30, 6.65), (0.97, 6.75, 6.45)], [0.24, 0.17, 0.13, 0.08], 0.8, haut=(0, 0, 1))
    bras.poser(f, cotes=8, pas=0.4)
    if d < 2:
        f.matiere("laiton", BRONZE)
        for z, r in ((-0.52, 0.47), (0.05, 0.605), (0.56, 0.555)):
            f.tour([(r, -0.06), (r + 0.035, 0), (r, 0.06)], 12 if d == 0 else 7, c + (0, 0, z), seuil=80)
        for k in range(4 if d == 0 else 0):
            a = PI / 4 + PI / 2 * k
            f.tube([c + (r * math.cos(a), r * math.sin(a), z) for r, z in ((0.20, -1.02), (0.49, -0.55), (0.625, 0.05), (0.575, 0.56), (0.35, 0.96), (0.10, 1.14))], [(0.045, 0.012)] * 6, 4, bouts=False)
        f.tour([(0.09, -0.02), (0.15, 0.02), (0.09, 0.06), (0.05, 0.02), (0.09, -0.02)], 8, c + (0, 0, 1.22), base=base_vers((0, 1, 0)), seuil=80)
        poulie(f, (0.95, 6.75, 6.10), 0.24, 0.05, (1, 0, 0), n=10)
        cable(f, (0.95, 6.75 - 0.0, 6.35), _jambe(1).en(0.42) + (0.05, 0.42, 0), 0.028, cotes=4)
        cable(f, _jambe(1).en(0.42) + (0.05, 0.42, 0), TAMBOUR + (0.6, -0.1, 0.5), 0.028, cotes=4)
    cable(f, (0.95, 6.75, 6.0), c + (0, 0, 1.3), 0.032, cotes=4)


def _palier(f: Forge):
    """Le palier : trois pas de planches au-delà du bord, portés par deux corbeaux d'os, et ses deux bouts fermés."""
    d = f.detail
    l = 4.95
    f.matiere("bois_clair", "#D9DCDF")
    if d >= 2:
        f.boite((PALIER / 2, 0, -0.09), (PALIER, 2 * l, 0.18), 0, sans=("-z",))
        f.matiere("bois_sombre", BOIS)
        f.polygone([(PALIER, -l, -0.18), (0, -l, -0.18), (0, l, -0.18), (PALIER, l, -0.18)])
    else:
        n = 4 if d == 0 else 1
        lames(f, [(PALIER * i / n, PALIER * (i + 1) / n, y0, y0 + 2 * l / 3) for i in range(n) for y0 in (-l, -l / 3, l / 3)], 0.004, fil="y", joint=0.012)
        f.matiere("bois_sombre", BOIS)
        f.boite((PALIER / 2, 0, -0.10), (PALIER, 2 * l, 0.19), 0)
        f.matiere("laiton", LAITON)
        f.boite((PALIER - 0.05, 0, -0.039), (0.12, 7.3, 0.11), 0)
    if d >= 2:
        f.matiere(MAT_OS, OS)
        for y in (-4.2, -1.6, 1.6, 4.2) if d == 2 else (-4.2, 4.2):
            f.tube([(-0.35, y, -1.70), (PALIER - 0.08, y, -0.24)], [0.16, 0.10], 3, bouts=False)
    else:
        for y in (-4.2, -1.6, 1.6, 4.2):
            o = Os([(-0.35, y, -1.75), (0.18, y, -1.30), (0.72, y, -0.70), (PALIER - 0.08, y, -0.24)], [0.16, 0.13, 0.11, 0.09], 0.7, haut=(0, 1, 0))
            o.poser(f, cotes=7, pas=0.5)
    for s in (-1, 1):
        rambarde(f, (0.06, s * (l - 0.06), 0), (PALIER - 0.06, s * (l - 0.06), 0), pas=1.1)
        rambarde(f, (PALIER - 0.06, s * (l - 0.06), 0), (PALIER - 0.06, s * 3.72, 0), pas=1.2, debut=False, retrait=0.085)
        f.volume((PALIER / 2, s * (l - 0.05), 0.55), (PALIER, 0.12, 1.1))
        f.volume((PALIER - 0.06, s * (l + 3.72) / 2, 0.55), (0.12, l - 3.72, 1.1))
        fourchette(f, (PALIER - 0.32, s * 3.66, 0), 90)
    f.volume((PALIER / 2, 0, -0.10), (PALIER, 2 * l, 0.20))


def cable_torsade(d: int) -> Forge:
    """Un mètre de câble, du bas (z = 0) vers le haut. On l'étire en z : trois torons, un tour par mètre."""
    f = Forge("SM_AEL_OST_Cable", d, 84)
    f.matiere("laiton", BRONZE)
    if d == 0:
        for k in range(3):
            a = TAU * k / 3 + np.linspace(0, TAU, 13)
            with etire(f):
                f.tube(np.stack([0.030 * np.cos(a), 0.030 * np.sin(a), np.linspace(0, 1, 13)], 1), 0.031, 6, bouts=False)
    else:
        n, m = ((0, 0), (6, 5), (4, 2), (3, 1))[d]
        s = [(math.cos(a) * (1 + 0.16 * math.cos(3 * a)), math.sin(a) * (1 + 0.16 * math.cos(3 * a))) for a in np.arange(n) / n * TAU]
        f.tube([(0, 0, z) for z in np.linspace(0, 1, m + 1)], 0.058, section=s, torsion=TAU if d == 1 else 0, bouts=False, seuil=179)
    f.prise("Suite", (0, 0, 1))
    f.volume((0, 0, 0.5), (0.12, 0.12, 1.0))
    return finir(f)
