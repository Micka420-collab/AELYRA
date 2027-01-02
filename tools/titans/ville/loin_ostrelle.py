"""La ville d'Ostrelle vue du large : une montagne bâtie de trois cent soixante mètres, en gradins irréguliers, une horloge à chaque étage.

Repère du plan, tourné comme dans Blender : x vers la tête, y vers bâbord, z au-dessus du pont. Rien ici n'appelle Blender.

    v = batir()          -> Bati ; v.fige() rend les tableaux, loin_bati.triangles() les triangles

Trois vides montent du sol jusqu'au ciel, convenus avec la carte : la Main et ses ascenseurs (|x| < 34, y < -150), le quai des
reviens-vite (x de -75 à 15, y > 150) et la vue du Parvis vers la Tour de l'Heure (|x| < 20, y de -128 à 0). Derrière la Tour, à
tribord, la montagne s'ouvre en cirque : la grand-place garde son ciel.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np

from . import loin_bati as L
from .loin_bati import Bati, Face
from .loin_planche import SOLS

PLAN = Path("/mnt/project-files/carte/villes/villes.json")
# La forme de la montagne : pour chaque hauteur, jusqu'où elle va vers la tête, vers la queue, et de chaque côté.
Z_ = np.array([0, 30, 62, 92, 128, 160, 196, 228, 262, 300.0])
TETE = np.array([196, 190, 166, 142, 104, 70, 36, 2, -30, -44.0])
QUEUE = np.array([-206, -205, -202, -196, -184, -170, -148, -124, -98, -86.0])
FLANC = np.array([117, 114, 101, 88, 75, 62, 49, 37, 24, 14.0])
ETAGES = Z_[1:9]                                                        # le sol de chaque gradin
EXPOSANT = 2.7


def contour(z, n=720):
    """Le tour de la montagne à la hauteur z : points, normales sorties, abscisse curviligne. Commence à l'avant, tourne par bâbord."""
    xf, xb, yb = (float(np.interp(z, Z_, t)) for t in (TETE, QUEUE, FLANC))
    c, a = (xf + xb) / 2, (xf - xb) / 2
    t = np.arange(n + 1) * math.tau / n
    p = np.stack([c + a * np.sign(np.cos(t)) * np.abs(np.cos(t)) ** (2 / EXPOSANT), yb * np.sign(np.sin(t)) * np.abs(np.sin(t)) ** (2 / EXPOSANT)], 1)
    d = np.roll(p[:-1], -1, 0) - np.roll(p[:-1], 1, 0)
    d = np.vstack([d, d[:1]])
    n_ = np.stack([d[:, 1], -d[:, 0]], 1) / np.linalg.norm(d, axis=1, keepdims=True)
    s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    return p, n_, s


def libre(x0, x1, y0, y1, z):
    """Le rectangle évite-t-il les trois vides et le ciel de la grand-place ?"""
    touche = lambda a0, a1, b0, b1: x0 < a1 and x1 > a0 and y0 < b1 and y1 > b0
    if touche(-20, 20, -132, 0, ) or touche(-34, 34, -260, -150) or touche(-75, 15, 150, 260):
        return False
    px, py = max(x0, min(0, x1)), max(y0, min(0, y1))
    return math.hypot(px, py) > 31


# ================================================================ ce qui se pose sur un gradin
def garnir(b: Bati, w, prof, z, al, rang, essences=("erable", "erable", "erable_or", "pin"), riche=True):
    """Les maisons, les arbres et les tours d'un gradin large de w, profond de `prof`, façade vers −y (y = 0 au bord du mur)."""
    x, fin = -w / 2 + 1.2, w / 2 - 1.2
    if riche and w > 34 and al.random() < .62:                            # un seul long logis
        l = min(w - 7, float(al.uniform(30, 58)))
        d = min(13.5, max(8.5, prof - 2))
        p = L.palais(int(al.integers(1e6)), l, d, int(al.integers(3, 6)), float(al.uniform(7.5, 10.5)), .5, ("tours", "pignons", "rien")[int(al.integers(3))])
        c = float(al.uniform(-1, 1)) * (w - 5 - l) / 2
        b.poser(p, c, d / 2 + 1.6, z, 0)
        for s, q in ((-1, c - l / 2 - 1), (1, c + l / 2 + 1)):
            place = (q + w / 2) if s < 0 else (w / 2 - q)
            if place > 7:
                b.poser(L.maison(int(al.integers(1e6)), "haute" if al.random() < .5 else "pignon"), q + s * place / 2, 5.2, z, 0)
            elif place > 3.5:
                b.poser(L.arbre(int(al.integers(1e6)), float(al.uniform(11, 19)), essences[int(al.integers(len(essences)))]), q + s * place / 2, 3.2, z)
    else:
        while x < fin - 6:
            g = ("longue", "pignon", "haute", "galerie", "ronde", "arbre")[int(al.choice(6, p=(.22, .22, .24, .12, .08, .12)))]
            l = {"longue": 15, "pignon": 9.6, "haute": 8.6, "galerie": 14.5, "ronde": 8, "arbre": 7}[g]
            if x + l > fin + 1.5:
                l, g = (9, "pignon") if fin - x > 8 else (7, "arbre")
            if g == "arbre":
                b.poser(L.arbre(int(al.integers(1e6)), float(al.uniform(11, 21)), essences[int(al.integers(len(essences)))]), x + l / 2, float(al.uniform(3, 6)), z)
            else:
                b.poser(L.maison(int(al.integers(1e6)), g, .55), x + l / 2, float(al.uniform(5.0, 6.8)), z, float(al.uniform(-5, 5)), {"ardoise": int(al.integers(8))})
            x += l + float(al.uniform(-.4, 1.4))
    for x in np.arange(-w / 2 + 2, fin, 3.4):                             # la verdure du bord déborde du parapet
        if al.random() < .42:
            b.poser(L.buisson(int(al.integers(1e6)), float(al.uniform(.9, 1.9)), ("pin", "liane", "mousse", "erable")[int(al.choice(4, p=(.38, .32, .18, .12)))]), float(x + al.uniform(-1, 1)), float(al.uniform(.9, 1.7)), z)
    if rang > 0 and al.random() < .20:
        b.poser(L.aiguille(int(al.integers(1e6)), float(al.uniform(20, 36)), float(al.uniform(2.3, 3.3))), float(al.uniform(-.4, .4)) * w, min(prof - 3.5, 13.5), z)
    if prof > 24:                                                         # un second rang derrière, plus haut perché
        x = -w / 2 + 2
        while x < fin - 8:
            g = ("longue", "pignon", "haute", "galerie")[int(al.integers(4))]
            l = {"longue": 15, "pignon": 9.6, "haute": 8.6, "galerie": 14.5}[g]
            b.poser(L.maison(int(al.integers(1e6)), g, .55), x + l / 2, 20 + float(al.uniform(-1.5, 2)), z + 2.5, float(al.uniform(-6, 6)), {"ardoise": int(al.integers(8))})
            x += l + float(al.uniform(0, 3))


def assise(w, prof, z0, z1, al, mousse, poids, dos=False, voute=0.0) -> Bati:
    """Un massif : façade à y = 0, vers −y. Murs à arcades, contreforts, dalle. voute : largeur d'une grande arche au milieu."""
    b = Bati()
    if voute:
        L.plateau(b, (-w / 2, w / 2, 0, prof), z0, z1, al, "ew", poids, "pave", mousse=mousse)
        m = (w - voute - 6) / 2
        for x in (-w / 2, w / 2 - m):
            L.muraille(b, (x, 0), (1, 0), m, z0, z1, al, poids, 9, mousse=mousse)
        f = Face(b, (-voute / 2 - 3, 0, 0.0), (1, 0))
        f.arc(0, voute + 6, z0, z1, voute, z1 - 4 - voute * .74, 15.0, "muraille", fond="muraille", pointe=.22, n=9, mousse=mousse)
        for x in (-voute * .28, 0, voute * .28):                          # au fond, trois verrières allumées
            Face(b, (x - 2.4, 14.7, 0.0), (1, 0)).lueur(0, 4.8, z1 - 30, z1 - 11, 0, "haute", 1.0)
        for d, e in ((0, .9), (1.3, .5)):                                 # l'archivolte en deux ressauts
            f.bloc(1.2 + d, 2.6 + d, z0, z1 - 4 - voute * .74, 0, e, "pierre", 1, "fgdh"), f.bloc(voute + 3.4 - d, voute + 4.8 - d, z0, z1 - 4 - voute * .74, 0, e, "pierre", 1, "fgdh")
        f.bloc(0, voute + 6, z1 - .95, z1 - .1, 0, .6, "pierre", 1, "fhb"), f.bloc(0, voute + 6, z1, z1 + 1.1, -.45, 0, "pierre", 2, "fh")
        return b
    L.plateau(b, (-w / 2, w / 2, 0, prof), z0, z1, al, "nsew" if dos else "sew", poids, "pave", mousse=mousse, pas=float(al.uniform(8.5, 12.5)))
    return b


def decor(b: Bati, w, z0, z1, al):
    """Ce qui court sur la façade d'un massif : lianes, escalier, tourelle d'angle, bannières."""
    h = z1 - z0
    for _ in range(int(al.integers(1, 6))):
        b.poser(L.liane(int(al.integers(1e6)), float(al.uniform(.25, .7)) * h, float(al.uniform(1.6, 4.5))), float(al.uniform(-.48, .48)) * w, -.4, z1 + .3)
    if al.random() < .30 and w > 26:
        l = min(w - 4, h * 1.7)
        x = float(al.uniform(-.5, .5)) * (w - 2 - l)
        if al.random() < .5:
            L.escalier(b, (x - l / 2, 0), (1, 0), l, z0 + 2, z1, 3.4, z0 - 4)
        else:                                                             # le même, retourné
            c = Bati()
            L.escalier(c, (-l / 2, 0), (1, 0), l, z0 + 2, z1, 3.4, z0 - 4)
            b.lots.append(miroir(c.fige(), x))
    if al.random() < .30:
        s, r = (-1 if al.random() < .5 else 1), float(al.uniform(3.6, 5.6))
        t, haut = Bati(), z1 + float(al.uniform(8, 20))
        L.tour_ronde(t, r, z0 - 6, haut, 12, "pierre", int(al.integers(3)), ceinture=((z1 - .5, .35, .6), (haut - 2.6, .35, .5)))
        for z in np.arange(z0 + 4, haut - 4, 5.2):
            f = Face(t, (-.5, -r - .06, 0), (1, 0))
            f.fenetre(.5, float(z), .95, 2.1, "haute", float(al.uniform(.4, 1)) if al.random() < .6 else 0, .06, 3, False)
        L.fleche(t, 12, r, haut, r * float(al.uniform(2.3, 3.3)), .6, int(al.integers(8)))
        b.poser(t, s * (w / 2 - .6), .6)
    if al.random() < .15 and h > 14:                                      # deux longues toiles de part et d'autre d'une travée
        x = float(al.uniform(-.3, .3)) * w
        for d in (-3.4, 3.4):
            b.poser(L.banniere(min(13, h * .5), 2.3), x + d, -.3, z1 - 1.8)


def miroir(t: dict, x=0.0) -> dict:
    """La même pièce, vue dans une glace : x change de signe, les faces restent tournées vers le dehors."""
    o = [1, 0, 3, 2]
    P, N = t["P"][:, o] * (-1, 1, 1) + (x, 0, 0), t["N"][:, o] * (-1, 1, 1)
    r = t["R"] * (1, -1, 1, 1, -1, 1, 1, 1) + (0, x, 0, 0, 0, 0, 0, 0)
    return {"P": P, "N": N, "U": t["U"][:, o], "B": t["B"], "A": t["A"], "R": r}


# ================================================================ les halles à cadran : une par étage, à bâbord et ailleurs
# étage (le gradin qui les porte), x, flanc (1 bâbord, -1 tribord, 0 avant, 2 arrière), pièce, largeur du socle, avancée
def halles():
    return [
        (1, -28, 1, lambda: L.halle(42, 34, 50, 24, 13.0, 11, zc=34, tourelles=True), 50, 7),
        (2, 84, 1, lambda: L.halle(28, 26, 33, 16, 8.5, 12), 34, 5),
        (4, 22, 1, lambda: L.halle(30, 26, 38, 18, 9.5, 13, tourelles=False), 36, 6),
        (3, -118, 1, lambda: L.beffroi(18, 74, 34, 7.2, 14), 26, 6),
        (6, -96, 1, lambda: L.halle(20, 20, 27, 12, 6.0, 15, tourelles=False), 25, 4),
        (1, 70, -1, lambda: L.halle(34, 30, 42, 20, 10.5, 16), 42, 6),
        (3, -70, -1, lambda: L.halle(30, 26, 38, 18, 9.0, 17), 36, 5),
        (5, -20, -1, lambda: L.beffroi(14, 52, 26, 5.6, 18), 22, 4),
        (2, 0, 0, lambda: L.halle(26, 24, 30, 15, 8.0, 19), 32, 5),
        (4, 0, 2, lambda: L.halle(24, 22, 30, 14, 7.5, 20), 30, 5),
    ]


def montagne(b: Bati, graine=5):
    al = np.random.default_rng(graine)
    a_part = halles()
    for k, z1 in enumerate(ETAGES):
        z0 = 0.0 if k == 0 else float(ETAGES[k - 1])
        p, n, s = contour(z0 + 2)
        tour = s[-1]
        prof = 40.0 if k < 7 else 30.0
        retrait = lambda q: max(9.0, float(np.interp(z1, Z_, FLANC) * 0 + q))
        # Les socles des halles d'abord, puis on remplit le tour de massifs inégaux.
        pris = []
        for etage, x, flanc, piece, w, av in a_part:
            if etage != k:
                continue
            if flanc == 0:
                i = 0
            elif flanc == 2:
                i = len(p) // 2
            else:
                c = np.where(p[:-1, 1] * flanc > 0)[0]
                i = c[np.argmin(np.abs(p[c, 0] - x))]
            pris.append((s[i], w, av, piece))
        pris.sort(key=lambda t: t[0])
        travail = [(c, w, av, piece) for c, w, av, piece in pris]
        bornes = [(c - w / 2, c + w / 2) for c, w, *_ in pris] or [(0.0, 0.0)]
        for i, (g0, g1) in enumerate(bornes):
            debut, fin = g1, bornes[(i + 1) % len(bornes)][0] + (tour if i == len(bornes) - 1 else 0)
            while fin - debut > 7:
                w = float(al.uniform(24, 52)) * (1.15 if k < 2 else .9 if k < 5 else .7)
                w = fin - debut if fin - debut < w * 1.45 else w
                travail.append((debut + w / 2, w, float(al.choice([-5, -2.5, 0, 0, 2.5, 5])), None))
                debut += w
        for c, w, av, piece in travail:
            c %= tour
            q = np.array([np.interp(c, s, p[:, 0]), np.interp(c, s, p[:, 1])])
            m = np.array([np.interp(c, s, n[:, 0]), np.interp(c, s, n[:, 1])])
            m /= np.linalg.norm(m)
            lacet = math.degrees(math.atan2(m[1], m[0])) + 90 + (float(al.uniform(-7, 7)) if piece is None else 0)
            if piece is not None:                                         # une halle regarde droit dehors
                lacet = round(lacet / 90) * 90
            q = q + m * av
            haut = z1 if piece else z1 + float(al.choice([-9, -6, -3, 0, 2, 5, 8]))
            donjon = piece is None and k < 7 and w < 33 and al.random() < .24
            if donjon:
                haut, av = z1 + float(al.uniform(11, 23)), max(av, 2.0)
            e = math.radians(lacet - 90)
            dehors = np.array([math.cos(e), math.sin(e)])
            d, ok = prof, False
            while d > 11:                                                 # plus court s'il mord sur un vide
                coins = np.array([q + np.array([-dehors[1], dehors[0]]) * u * w / 2 - dehors * v * d for u in (-1, 1) for v in (0, 1)])
                if libre(*np.sort(coins[:, 0])[[0, -1]], *np.sort(coins[:, 1])[[0, -1]], z0) or (z0 > 52 and min(abs(coins[:, 1]).min(), 99) > 0 and not touche_ciel(coins)):
                    ok = True
                    break
                d -= 4
            if not ok:
                continue
            bloc = assise(w, d, z0 - (3 if k == 0 else 15), haut, al, float(al.uniform(0, .5)) if k < 4 else .1, (4, 2, 2, 1) if k < 2 else (3, 2, 3, 1), dos=donjon or abs(q[0]) < 60 or k > 5, voute=19.0 if piece and w > 45 else 0.0)
            place = terrasse(k, m)
            if piece is not None:
                t = piece()
                creux = -t["P"][..., 1].min()
                bloc.poser(t, 0, creux + .8 if creux > 0 else 0, haut)
                for u in (-1, 1):
                    bloc.poser(L.arbre(int(al.integers(1e6)), float(al.uniform(10, 17)), "erable"), u * (w / 2 - 2.6), 3, haut)
            else:
                garnir(bloc, w, min(place, d - 1) if not donjon else d - 1, haut, al, k)
            if not (piece and w > 45):
                decor(bloc, w, max(0.0, z0 - 2), haut, al)
            b.poser(bloc, float(q[0]), float(q[1]), 0, lacet)


def touche_ciel(coins):
    x0, x1, y0, y1 = coins[:, 0].min(), coins[:, 0].max(), coins[:, 1].min(), coins[:, 1].max()
    px, py = max(x0, min(0, x1)), max(y0, min(0, y1))
    return math.hypot(px, py) <= 31 or (x0 < 20 and x1 > -20 and y0 < 0)


def terrasse(k, m):
    """Profondeur visible du gradin k dans la direction m : l'écart au suivant."""
    z0, z1 = (0.0 if k == 0 else float(ETAGES[k - 1])), float(ETAGES[k])
    f = lambda t, z: float(np.interp(z, Z_, t))
    dx = (f(TETE, z0) - f(TETE, z1)) if m[0] > 0 else (f(QUEUE, z1) - f(QUEUE, z0))
    dy = f(FLANC, z0) - f(FLANC, z1)
    return max(8.0, abs(m[0]) * dx + abs(m[1]) * dy)


def sommet(b: Bati, al):
    """Le dernier étage : la Grande Halle de l'Heure, pignon à bâbord, sa flèche, quatre tours."""
    z, x = float(ETAGES[-1]), -64.0
    b.poser(L.halle(30, 42, 40, 21, 9.5, 21, zc=27), x, 1, z, 180)
    b.poser(L.beffroi(13, 74, 32, 4.6, 22), x, 0, z)
    for dx, h in ((-24, 30), (24, 24)):
        t = Bati()
        L.tour_ronde(t, 4.6, -12, h, 12, "pierre", 1, ceinture=((h * .5, .3, .5), (h - 2.4, .35, .5)))
        L.fleche(t, 12, 4.6, h, 15, .6, 2)
        b.poser(t, x + dx, 12, z), b.poser(t, x + dx, -12, z)


# ================================================================ le bord, le pont, la carapace
def rive(b: Bati, sol, al):
    """Le rempart de bâbord et de tribord, en contrebas du pont, sur la pente de la carapace ; les faubourgs qu'il porte."""
    for cote, tranches in ((1, ((18, 62, 176, -3), (62, 108, 181, -8), (108, 150, 172, -15), (-112, -78, 178, -5), (-152, -112, 170, -12))),
                           (-1, ((40, 88, 178, -4), (88, 138, 174, -11), (-82, -40, 178, -4), (-136, -82, 174, -10)))):
        for x0, x1, y, z in tranches:
            w, xc = x1 - x0, (x0 + x1) / 2
            zb = min(sol(x, cote * (y + d)) for x in (x0, xc, x1) for d in (0, 3)) - 4
            bloc = assise(w, y - 147, zb, z, al, .55, (6, 2, 1, 1))
            garnir(bloc, w, y - 150, z, al, 0)
            decor(bloc, w, zb + 4, z, al)
            b.poser(bloc, xc, cote * y, 0, 180 if cote > 0 else 0)


def quartier(b: Bati, sol, al, centre, rayon, hauteurs, n, tour=None):
    """Un faubourg posé sur la carapace nue : deux ou trois gradins serrés qui suivent le sol."""
    cx, cy = centre
    for k, (h, r) in enumerate(zip(hauteurs, np.linspace(rayon, rayon * .42, len(hauteurs)))):
        m = max(3, int(round(n * r / rayon)))
        for i in range(m):
            a = math.tau * (i + .5 * (k % 2)) / m + float(al.uniform(-.1, .1))
            x, y = cx + r * math.cos(a), cy + r * 1.25 * math.sin(a)
            w = math.tau * r / m * 1.16
            z = sol(x, y)
            haut = z + h + float(al.uniform(-2.5, 3))
            bloc = assise(w, r * .55, z - 9, haut, al, .5, (3, 2, 2, 2))
            garnir(bloc, w, 9, haut, al, k, riche=w > 30)
            decor(bloc, w, z, haut, al)
            b.poser(bloc, x, y, 0, math.degrees(a) + 90)
    if tour is not None:
        t, dz = tour
        b.poser(t, cx, cy, sol(cx, cy) + dz)


def pont(b: Bati, al):
    """Les maisons du plan, à leur place exacte, les arbres du quai, les lampadaires qu'on devine."""
    if not PLAN.exists():
        return
    plan = json.loads(PLAN.read_text())
    plan = plan if isinstance(plan, dict) else plan[0]
    for q in plan["pieces"]:
        if q.get("part") != "house":
            continue
        x, y, z = float(q["p"][0]), -float(q["p"][1]), float(q["p"][2])
        if abs(y) < 100 and abs(x) < 170:                                 # sous la montagne : on ne les verrait pas
            continue
        b.poser(L.maison(int(al.integers(1e6)), ("pignon", "haute", "longue")[int(al.choice(3, p=(.5, .3, .2)))]), x, y, z, -float(q["yaw_deg"]), {"ardoise": int(al.integers(8))}, echelle=.92)


def fleches(b: Bati, al):
    """La ligne des toits : des tours de guet au bout des gradins, là où le ciel les découpe."""
    for k in range(1, 8):
        z = float(ETAGES[k])
        avant, arriere, y = float(np.interp(z, Z_, TETE)), float(np.interp(z, Z_, QUEUE)), float(np.interp(z, Z_, FLANC))
        for x, s, n in ((avant - 11, -1, 2 if k in (2, 4, 6) else 1), (arriere + 11, 1, 2 if k in (1, 3, 5) else 1)):
            for _ in range(n):
                h = float(al.uniform(22, 46)) * (1 if k < 6 else .7)
                b.poser(L.aiguille(int(al.integers(1e6)), h, float(al.uniform(2.4, 4.0)), 20), x + s * float(al.uniform(0, 14)), float(al.uniform(-.35, .45)) * y, z - 1)


def ecaille(b: Bati, x, y, z, a, c, h, al, n=16):
    """L'écaille nue, ses pins et ses érables accrochés en haut."""
    b.poser(L.dome(31, a, c, h), x, y, z)
    for _ in range(n):
        r, f = math.sqrt(float(al.uniform(0, .55))), float(al.uniform(0, math.tau))
        t = math.acos(r ** 1.25)
        b.poser(L.arbre(int(al.integers(1e6)), float(al.uniform(8, 20)), ("pin", "erable", "erable_or")[int(al.choice(3, p=(.45, .4, .15)))]), x + a * r * math.cos(f), y + c * r * math.sin(f), z + h * math.sin(t) ** 1.1 - .5)


def batir(sol, graine=5) -> Bati:
    """Toute la ville. `sol(x, y)` : la hauteur de la carapace nue, au-dessus du pont."""
    al = np.random.default_rng(graine)
    b = Bati()
    montagne(b, graine)
    sommet(b, al)
    fleches(b, al)
    rive(b, sol, al)
    pont(b, al)
    ecaille(b, 150, 44, 46, 46, 36, 40, al)                               # entre les maisons, côté tête
    # Derrière la terrasse et devant la porte : la carapace bombée porte des faubourgs, des tours de guet et le Fanal.
    quartier(b, sol, al, (-262, 20), 46, (16, 32, 48), 7, (L.beffroi(12, 46, 24, 4.6, 31), 40))
    quartier(b, sol, al, (-334, -18), 26, (12, 24), 5, (L.aiguille(41, 34, 3.4), 18))
    quartier(b, sol, al, (262, 34), 32, (13, 26), 6, (L.aiguille(42, 30, 3.2), 20))
    quartier(b, sol, al, (338, -14), 20, (10,), 5, (L.beffroi(9, 34, 18, 3.4, 32), 6))
    quartier(b, sol, al, (236, -70), 24, (12, 22), 5)
    # Des routes hautes relient la montagne à ses faubourgs : le ciel passe sous leurs arches.
    for a, c, z in (((-188, 26), (-238, 24), 44), ((-288, 8), (-318, -10), 32), ((172, 40), (242, 38), 47), ((284, 22), (322, -4), 56)):
        L.aqueduc(b, a, c, z, sol)
    return b
