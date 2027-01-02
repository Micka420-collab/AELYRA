"""Les caravanes d'Ostrelle, la draisine des porteurs et le butoir des voies.

Une caravane est une maison qui a gardé ses roues. Les ressorts sont des arcs d'os, les roues sont du laiton, le reste est du bois
laqué. Elles roulent sur la voie des rues (deux filets de laiton à 1,10 m l'un de l'autre), avancent vers +X, et leur marchepied
descend du côté -Y. Origine : au sol, au milieu de la voiture.
"""
from __future__ import annotations

from contextlib import contextmanager
import math

import numpy as np

from ..commun import kit
from ..commun.forge import Forge, cercle, lineaire, rotation, unitaire
from .quais_outils import *  # noqa: F401,F403

PLANCHER, SABLIERE = 0.98, 2.92
W0, W1 = 0.98, 1.17                                # demi-largeurs de la caisse, au plancher et sous le toit : elle s'évase
PENCHE = math.atan((W1 - W0) / (SABLIERE - PLANCHER))
HAUT = (SABLIERE - PLANCHER) / math.cos(PENCHE)
ROUE = 0.42
COUPE = np.array([[0, 0, 1.0], [1.0, 0, 0], [0, 1.0, 0]])     # un profil (y, z), extrudé selon x
LAQUE = "tuile"                                    # la laque des panneaux : la même matière émaillée que les toits


@contextmanager
def _flanc(f: Forge, s: int):
    """Le dessin d'une façade (x à droite, z en haut, dehors vers -y), couché sur un flanc qui s'évase. s = -1 : le flanc -Y."""
    c, si = math.cos(PENCHE), math.sin(PENCHE)
    b = np.stack([(1.0, 0, 0), (0, c, si), (0, -si, c)], 1)
    with f.repere((0, s * W0, PLANCHER), base=b if s < 0 else rotation("z", PI) @ b):
        yield


def _roue(f: Forge, x, y, r=ROUE):
    """Une roue de laiton à rayons, son boudin vers le dedans de la voie."""
    d = f.detail
    s = 1 if y > 0 else -1
    b = base_vers((0, s, 0), (1, 0, 0))
    k = r / 0.42
    f.matiere("laiton", LAITON if d < 2 else melange("laiton", (0.6, "laiton", LAITON), (0.4, "bois_sombre", BOIS)))          # de loin, un disque plein : on lui ôte l'éclat des jours
    if d >= 3:                                             # un disque, et son envers pour la roue de l'autre file
        q = [(x - s * 1.04 * r * math.cos(a), y + s * 0.05, r + 1.04 * r * math.sin(a)) for a in np.arange(6) / 6 * TAU]
        f.polygone(q)
        f.polygone([(u, v - s * 0.01, w) for u, v, w in q[::-1]])
        return
    if d == 1:                                             # le cercle et trois barres : on voit encore au travers
        f.tour([(0.345 * k, -0.045), (0.465 * k, -0.045), (0.41 * k, 0.05), (0.345 * k, -0.045)], 18, (x, y, r), base=b, seuil=30)
        for a in (0, PI / 3, 2 * PI / 3):
            v = np.array([math.cos(a), 0, math.sin(a)]) * 0.37 * k
            f.tube([np.array([x, y, r]) - v, np.array([x, y, r]) + v], [(0.036 * k, 0.018)] * 2, 3, bouts=False)
        return
    if d == 0:
        f.tour([(0.345 * k, -0.045), (0.465 * k, -0.045), (0.42 * k, -0.012), (0.42 * k, 0.05), (0.345 * k, 0.05), (0.345 * k, -0.045)], 18, (x, y, r), base=b, seuil=30)
        n = 10 if r > 0.3 else 6
        for i in range(n):
            a = TAU * i / n
            v = np.array([math.cos(a), 0, math.sin(a)])
            f.tube([np.array([x, y, r]) + v * 0.07 * k, np.array([x, y, r]) + v * 0.36 * k], [(0.030 * k, 0.018), (0.019 * k, 0.014)], 4, bouts=False)
        f.tour([(0, -0.062), (0.085, -0.06), (0.10, 0.0), (0.085, 0.06), (0.055, 0.105), (0, 0.11)], 8, (x, y, r), base=b, seuil=45)
    else:
        f.tour([(0, -0.03), (r * 1.05, -0.03), (r, 0.04), (0, 0.05)], 15, (x, y, r), base=b)


def _train(f: Forge, xs, demi=2.9):
    """Le châssis : deux longerons, les essieux, un arc d'os par roue en guise de ressort, les tampons et la chaîne d'attelage."""
    d = f.detail
    f.matiere("bois_sombre", BOIS)
    if d >= 2:
        f.boite((0, 0, 0.84), (2 * demi, 0.98, 0.26), 0, sans=("+z",))              # entre les roues, qui restent devant
    else:
        for y in (-0.42, 0.42):
            f.boite((0, y, 0.87), (2 * demi, 0.14, 0.20), 0.015 if d == 0 else 0, sans=("+z",))
        for x in (-demi + 0.05, *(v + s * 0.60 for v in xs for s in (-1, 1)), demi - 0.05):          # aux deux bouts, et à chaque main de ressort
            f.boite((x, 0, 0.88), (0.12, 1.75, 0.16), 0, sans=("+z",))
    for x in xs:
        for s in (-1, 1):
            _roue(f, x, s * ECART / 2)
        if d < 2:
            f.matiere("laiton", BRONZE)
            f.tube([(x, -0.62, ROUE), (x, 0.62, ROUE)], 0.042, 6, bouts=False)
            for s in (-1, 1):
                y = s * 0.72
                o = Os([(x - 0.62, y, 0.80), (x - 0.34, y, 0.60), (x, y, 0.50), (x + 0.34, y, 0.60), (x + 0.62, y, 0.80)], [0.035, 0.055, 0.075, 0.055, 0.035], 0.8, haut=(0, 0, 1))
                o.poser(f, cotes=6, pas=0.26)
                o.collier(f, 0.5, 0.13, 0.02, 7, simple=True)
    if d < 2:
        for sx in (-1, 1):
            for y in (-0.52, 0.52):
                f.matiere("laiton", LAITON)
                f.tour([(0.05, -0.02), (0.05, 0.16), (0.13, 0.19), (0.14, 0.23), (0, 0.26)], 10 if d == 0 else 6, (sx * demi, y, 0.84), base=base_vers((sx, 0, 0), (0, 1, 0)), seuil=50)
            if d == 0:
                f.tour([(0.045, -0.018), (0.082, 0), (0.045, 0.018), (0.028, 0), (0.045, -0.018)], 9, (sx * (demi + 0.10), 0, 0.74), base=base_vers((0, 1, 0), (1, 0, 0)), seuil=80)
                f.boite((sx * (demi + 0.02), 0, 0.80), (0.10, 0.10, 0.08), 0)


def _croisee(f: Forge, x, z, l=0.62, h=0.86, volet="#C98A3C", voussure=0.6):
    """Une fenêtre de caravane : une vitre chaude, un cadre cintré, deux volets laqués grands ouverts, un appui."""
    d = f.detail
    n = 7 if d == 0 else 4
    v = voussure
    plat = lambda a, b, y, z0, z1: f.polygone([(a, -y, z + z0), (b, -y, z + z0), (b, -y, z + z1), (a, -y, z + z1)])
    if d >= 2:
        # De loin : le cadre et les deux volets en aplats, et de la vitre ce qu'en laissaient voir les croisillons, l'arc et l'appui.
        if d == 2:
            f.matiere("bois_sombre", BOIS)
            plat(x - l / 2 - 0.07, x + l / 2 + 0.07, 0.015, -0.03, h + 0.07)
            f.matiere(LAQUE, volet)
            for s in (-1, 1):
                c = x + s * (l * 0.76 + 0.09)
                plat(c - l * 0.23, c + l * 0.23, 0.020, -h * 0.01, h * 0.89)
        f.matiere("verre_chaud")
        plat(x - l * 0.43, x + l * 0.43, 0.028, h * 0.07, h * 0.89)
        return
    f.matiere("verre_chaud")
    f.prisme(kit.baie(l, h, v, n), 0.022, 0.028, base=kit.FACADE, centre=(x, 0, z), sans=("bas", "cotes"))
    f.matiere("bois_sombre", BOIS)
    f.prisme(kit.baie(l + 0.14, h + 0.07, v, n), 0.0, 0.065, 0.010 if d == 0 else 0, trous=[kit.baie(l, h, v, n)], base=kit.FACADE, centre=(x, 0, z), sans=("bas",))
    f.boite((x, -0.075, z - 0.022), (l + 0.26, 0.15, 0.06), 0)
    if d == 0:
        f.boite((x, -0.035, z + h * 0.5), (0.026, 0.03, h), 0, sans=("+y", "-z", "+z"))
        f.boite((x, -0.035, z + h * 0.60), (l, 0.03, 0.026), 0, sans=("+y", "-x", "+x"))
    for s in (-1, 1):
        c = x + s * (l * 0.76 + 0.09)
        f.matiere(LAQUE, volet)
        f.boite((c, -0.045, z + h * 0.44), (l * 0.46, 0.035, h * 0.90), 0.008 if d == 0 else 0, sans=() if d == 0 else ("+y",))
        if d == 0:
            f.matiere("bois_sombre", BOIS)
            for q in (0.16, 0.46, 0.74):
                f.boite((c, -0.072, z + h * q), (l * 0.40, 0.022, 0.035), 0, sans=("+y",))


def _caisse(f: Forge, x0, x1, laque, creme, profil, volet, n=3, baie_sur=None):
    """La caisse : une section évasée au dos rond, des panneaux laqués entre des montants, une rangée de fenêtres, une étoile."""
    d = f.detail
    y = np.linspace(-W1, W1, 13 if d < 2 else 5)
    v = np.linspace(0, 1, 40)
    py, ph = profil(v)
    dos = [(a, SABLIERE - (0.07 if d < 2 else 0.22) + float(np.interp(abs(a), py, ph))) for a in y]
    coupe = [(-W0, PLANCHER), (W0, PLANCHER), *dos[::-1]]
    f.matiere("bois_sombre", BOIS)
    f.prisme(coupe, x0, x1, 0, base=COUPE, sans=() if d < 2 else ("cotes",))
    if d >= 2:
        # De loin : les pignons de bois, deux flancs crème, une bande de laque sous les fenêtres, et les trois lisses qui les bordent. De très
        # loin, les volets et les cadres se fondent dans la crème, les montants dans la laque.
        f.matiere(LAQUE, melange(LAQUE, *(((0.92, LAQUE, creme), (0.08, "bois_sombre", BOIS)) if d == 2 else ((0.42, LAQUE, creme), (0.30, LAQUE, volet), (0.28, "bois_sombre", BOIS)))))
        z1 = SABLIERE + 0.07                                   # jusqu'au plafond du toit
        for s in (-1, 1):
            w = s * (W0 + (W1 - W0) * (z1 - PLANCHER) / (SABLIERE - PLANCHER))
            q = [(x0, s * W0, PLANCHER), (x1, s * W0, PLANCHER), (x1, w, z1), (x0, w, z1)]
            f.polygone(q if s < 0 else q[::-1])
        f.matiere("bois_sombre", BOIS)
        f.polygone([(x0, W0, PLANCHER), (x1, W0, PLANCHER), (x1, -W0, PLANCHER), (x0, -W0, PLANCHER)])          # le dessous
        bandes = [(LAQUE, melange(LAQUE, *(((0.92, LAQUE, laque), (0.08, "bois_sombre", BOIS)) if d == 2 else ((0.77, LAQUE, laque), (0.19, "bois_sombre", BOIS), (0.04, "laiton", LAITON)))), 0.04, 0.74, 0.02)]
        if d == 2:
            bandes += [("bois_sombre", BOIS, m, n_, 0.03) for m, n_ in ((0.0, 0.09), (0.725, 0.795), (HAUT - 0.10, HAUT))]
        for s in (-1, 1):
            with _flanc(f, s):
                a, b = sorted((-s * x0, -s * x1))
                for matiere, teinte, m, n_, e in bandes:
                    f.matiere(matiere, teinte)
                    f.polygone([(a, -e, m), (b, -e, m), (b, -e, n_), (a, -e, n_)])
    l = (x1 - x0) / n
    for s in (-1, 1):
        with _flanc(f, s):
            for k in range(n):
                xc = s * -1 * (x0 + l * (k + 0.5))
                oriel = baie_sur == (s, k)
                if d < 2:
                    f.matiere(LAQUE, laque)
                    f.boite((xc, -0.012, 0.40), (l - 0.10, 0.03, 0.62), 0.010 if d == 0 else 0, sans=("+y",))
                    f.matiere(LAQUE, creme)
                    f.boite((xc, -0.010, 1.31), (l - 0.10, 0.024, 1.08), 0, sans=("+y",))
                    if d == 0:
                        f.matiere("bois_sombre", BOIS)
                        for q in (-0.25, 0.25) if k != n // 2 else ():
                            f.boite((xc + q * l, -0.035, 0.40), (0.045, 0.02, 0.58), 0, sans=("+y",))
                if not oriel:
                    _croisee(f, xc, 0.88, volet=volet)
            if d < 2:
                f.matiere("bois_sombre", BOIS)
                lo, xm = x1 - x0, -s * (x0 + x1) / 2
                for z, h, e in ((0.045, 0.09, 0.06), (0.76, 0.07, 0.05), (HAUT - 0.05, 0.10, 0.06)):
                    f.boite((xm, -e / 2, z), (lo + 0.04, e, h), 0.010 if d == 0 else 0, sans=("+y",))
                for k in range(1, n):
                    f.boite((-s * (x0 + l * k), -0.022, HAUT / 2), (0.08, 0.045, HAUT - 0.1), 0, sans=("+y", "+z", "-z"))
                f.matiere("laiton", LAITON)
                f.boite((xm, -0.052, 0.76), (lo, 0.012, 0.022), 0, sans=("+y",))
                if d == 0:
                    kit.etoile(f, (-s * (x0 + l * (n // 2 + 0.5)), -0.030, 0.40), 0.25)
    if d < 3:
        # Les quatre coins sont des os : ils montent du châssis et s'ouvrent sous le toit.
        for x in (x0 + 0.02, x1 - 0.02):
            for s in (-1, 1):
                o = Os([(x, s * (W0 - 0.02), PLANCHER - 0.16), (x, s * (W0 + 0.05), PLANCHER + 0.45), (x, s * (W1 - 0.01), 2.35), (x, s * (W1 + 0.12), SABLIERE + 0.02)], [0.075, 0.062, 0.055, 0.05], 0.9, haut=(1, 0, 0))
                o.poser(f, cotes=6, pas=0.5, bouts=False)


def _toiture(f: Forge, l, xc, profil, teintes, lanterneau):
    """Le toit bombé d'écailles, et le lanterneau qui court sur son dos."""
    d = f.detail
    with f.repere((xc, 0, SABLIERE)):
        petit_toit(f, l, profil, 0.0, 0.07, (0.40, 0.36), teintes, epi=True)
        h = float(profil(0.0)[1])
        a, b = lanterneau
        m, w, k = (a + b) / 2 - xc, 0.40, 0.36
        lo = b - a
        f.matiere("bois_sombre", BOIS)
        f.boite((m, 0, h + 0.02), (lo, 2 * w, 0.16), 0, sans=("-z",))
        f.boite((m, 0, h + k - 0.03), (lo + 0.02, 2 * w + 0.02, 0.07), 0, sans=())
        for sx in (-1, 1):
            f.boite((m + sx * (lo / 2 - 0.03), 0, h + 0.2), (0.07, 2 * w - 0.014, k), 0, sans=("-z", "+z"))
        f.matiere("verre_chaud", lineaire("#FFE7BE") * (1 if d < 2 else 0.85))                  # ses petits bois ne sont plus là pour l'assombrir
        for s in (-1, 1):
            f.polygone([(m - s * lo / 2, s * (w - 0.03), h + 0.09), (m - s * lo / 2, s * (w - 0.03), h + k - 0.06), (m + s * lo / 2, s * (w - 0.03), h + k - 0.06), (m + s * lo / 2, s * (w - 0.03), h + 0.09)])
        if d < 2:
            f.matiere("bois_sombre", BOIS)
            n = max(3, round(lo / 0.42))
            for s in (-1, 1):
                for i in range(1, n):
                    f.boite((m - lo / 2 + lo * i / n, s * (w - 0.02), h + 0.2), (0.045, 0.05, k), 0, sans=("-z", "+z"))
        f.matiere(LAQUE, teintes[2])
        c = kit.profil_toit("cintre", 2 * w, 0.17, 0.14)
        for s in (-1, 1):
            g = kit.pan(c, lo + 0.26, s, h + k, 0.0)
            f.nappe(lambda u, v, g=g, s=s: g(1 - u if s < 0 else u, v), 2, 5, recto_verso=d < 2)
        if d < 2:
            f.matiere("laiton", LAITON)
            f.tube([(m - lo / 2 - 0.15, 0, h + k + 0.175), (m + lo / 2 + 0.15, 0, h + k + 0.175)], [(0.045, 0.03)] * 2, 6)
    return h


def _plateforme(f: Forge, x0, x1, porte, teinte_porte, marche=True):
    """La plate-forme d'un bout : plancher, garde-corps de laiton, deux montants d'os, une porte dans le pignon. `porte` : +1 devant, -1 derrière."""
    d = f.detail
    s = 1 if x1 > x0 else -1
    a, b = min(x0, x1), max(x0, x1)
    f.matiere("bois_clair", "#D9DCDF")
    f.boite(((a + b) / 2, 0, PLANCHER - 0.05), (b - a, 2 * W0, 0.10), 0)
    f.volume(((a + b) / 2, 0, PLANCHER - 0.10), (b - a, 2 * W0, 0.20))
    f.volume((x1 - s * 0.04, 0, PLANCHER + 0.45), (0.08, 2 * W0, 0.90))
    if d >= 2:
        with f.repere((x0, 0, PLANCHER), 90 * s):                              # la porte et son oculus, en deux aplats
            for matiere, teinte, l, z0, z1, y in ((LAQUE, teinte_porte, 0.74, 0.0, 1.78, 0.035), ("verre_chaud", "#FFFFFF", 0.33, 1.20, 1.53, 0.045)):
                f.matiere(matiere, teinte)
                f.polygone([(-l / 2, -y, z0), (l / 2, -y, z0), (l / 2, -y, z1), (-l / 2, -y, z1)])
    if d >= 3:
        fanal(f, (x1 - s * 0.24, -W0 + 0.02, SABLIERE - 0.62), 0.42)
        if marche:                                             # le marchepied, une seule planche en pente
            f.matiere("bois_clair", "#D9DCDF")
            q = [((a + b) / 2 + u, -W0 - v, PLANCHER - w) for u, v, w in ((-0.31, 0.72, 0.80), (0.31, 0.72, 0.80), (0.31, 0.04, 0.24), (-0.31, 0.04, 0.24))]
            f.polygone(q)
            f.polygone([(u, v, w - 0.01) for u, v, w in q[::-1]])
        return
    # Le garde-corps : fermé au bout, ouvert du côté du marchepied.
    z0, h = PLANCHER, 0.92
    lignes = [((x1 - s * 0.05, -W0 + 0.05), (x1 - s * 0.05, W0 - 0.05)), ((x0 + s * 0.05, W0 - 0.05), (x1 - s * 0.05, W0 - 0.05))]
    if not marche:
        lignes.append(((x0 + s * 0.05, -W0 + 0.05), (x1 - s * 0.05, -W0 + 0.05)))
    for p, q in lignes:
        p, q = np.array([*p, z0]), np.array([*q, z0])
        lo = float(np.linalg.norm(q - p))
        e = (q - p) / lo
        n = max(2, round(lo / (0.17 if d == 0 else 0.4)))
        f.matiere("bois_sombre", BOIS)
        f.tube([p + (0, 0, h), q + (0, 0, h)], [(0.045, 0.03)] * 2, section=kit.CARRE, seuil=30)
        f.matiere("laiton", LAITON)
        if d == 2:
            f.boite((p + q) / 2 + (0, 0, h * 0.5), (lo, 0.02, 0.1), 0, base=kit._axe(e))
            continue
        for k in range(n):
            c = p + e * lo * (k + 0.5) / n
            f.tube([c, c + (0, 0, h)] if d else [c, c + e * 0.045 + (0, 0, h * 0.30), c - e * 0.045 + (0, 0, h * 0.68), c + (0, 0, h)], 0.013, 3 if d else 4, bouts=False)
    for y in (-W0 + 0.05, W0 - 0.05):
        o = Os([(x1 - s * 0.05, y, z0 - 0.05), (x1 - s * 0.05, y * 1.02, z0 + 0.9), (x1 - s * 0.08, y * 1.12, SABLIERE + 0.02 if marche else 2.70)], [0.05, 0.04, 0.045], 0.9, haut=(1, 0, 0))
        o.poser(f, cotes=6, pas=0.6, bouts=False)
    fanal(f, (x1 - s * 0.24, -W0 + 0.02, SABLIERE - 0.62), 0.42, chaine=0.57 if marche else 0.17)              # devant elle pend au toit, derrière à la toile
    # La porte dans le pignon.
    if d < 2:
        with f.repere((x0, 0, PLANCHER), 90 * s):
            n = 7 if d == 0 else 3
            f.matiere(LAQUE, teinte_porte)
            f.prisme(kit.baie(0.74, 1.78, 0.8, n), 0.0, 0.035, base=kit.FACADE, sans=("bas",))
            f.matiere("bois_sombre", BOIS)
            f.prisme(kit.baie(0.90, 1.88, 0.8, n), 0, 0.075, 0.010 if d == 0 else 0, trous=[kit.baie(0.74, 1.78, 0.8, n)], base=kit.FACADE, centre=(0, 0, 0.008), sans=("bas",))
            f.boite((0, -0.045, 0.92), (0.74, 0.03, 0.05), 0)
            f.matiere("verre_chaud")
            f.prisme(cercle(0.19, 10 if d == 0 else 6), 0.036, 0.042, base=kit.FACADE, centre=(0, 0, 1.36), sans=("bas", "cotes"))
            f.matiere("laiton", LAITON)
            f.prisme(cercle(0.235, 10 if d == 0 else 6), 0.03, 0.055, trous=[cercle(0.185, 10 if d == 0 else 6)], base=kit.FACADE, centre=(0, 0, 1.36), sans=("bas",))
            f.tour([(0.03, 0), (0.02, 0.03), (0.035, 0.06), (0, 0.08)], 6, (0.27, -0.035, 0.98), base=base_vers((0, -1, 0), (1, 0, 0)))
    if marche:
        # Le marchepied : trois planches entre deux limons cintrés, vers -Y.
        xm = (a + b) / 2
        for k in range(3):
            f.matiere("bois_clair", "#D9DCDF")
            f.boite((xm, -W0 - 0.16 - 0.22 * k, PLANCHER - 0.26 * (k + 1)), (0.62, 0.25, 0.05), 0.008 if d == 0 else 0)
            f.volume((xm, -W0 - 0.16 - 0.22 * k, PLANCHER - 0.26 * (k + 1) - 0.06), (0.62, 0.27, 0.16))
        if d < 2:
            for sx in (-1, 1):
                f.matiere("laiton", LAITON)
                f.tube([(xm + sx * 0.33, -W0 + 0.02, PLANCHER - 0.04), (xm + sx * 0.33, -W0 - 0.20, PLANCHER - 0.30), (xm + sx * 0.33, -W0 - 0.62, PLANCHER - 0.80), (xm + sx * 0.33, -W0 - 0.70, 0.06)], 0.022, 5, lisse=7 if d == 0 else None)
        f.prise("Marchepied", (xm, -W0 - 0.95, 0))


def _poele(f: Forge, x, y, z0, z1):
    """Le tuyau du poêle : deux coudes de fer, un chapeau, une fumée."""
    d = f.detail
    f.prise("Fumee", (x, y, z1 + 0.32))
    if d >= 3:
        return
    f.matiere("laiton", "#6E675E")
    f.tube([(x, y, z0), (x, y, z1)], 0.075, 8)
    f.tour([(0, 0.0), (0.16, 0.0), (0.17, 0.03), (0.05, 0.16), (0, 0.20)], 8, (x, y, z1 + 0.10))
    if d == 0:
        f.tour([(0.085, -0.02), (0.10, 0.0), (0.085, 0.02)], 8, (x, y, z1 - 0.02), seuil=80)
        for k in range(3):
            a = TAU * k / 3
            f.tube([(x + 0.07 * math.cos(a), y + 0.07 * math.sin(a), z1 - 0.02), (x + 0.10 * math.cos(a), y + 0.10 * math.sin(a), z1 + 0.12)], 0.010, 3, bouts=False)


def _bagages_toit(f: Forge, x0, x1, z, graine):
    """Des malles, un rouleau, une caisse, sanglés entre deux lisses de laiton."""
    d = f.detail
    if d >= 3:
        f.matiere("bois_sombre", "#C98F6A")
        f.boite(((x0 + x1) / 2, 0, z + 0.22), (x1 - x0 - 0.15, 1.0, 0.44), 0, sans=("-z",))
        return
    with tirage(f, graine):
        l = x1 - x0
        if d < 2:
            f.matiere("laiton", LAITON)
            for y in (-0.62, 0.62):
                f.tube([(x0, y, z - 0.02), (x0, y, z + 0.17), (x1, y, z + 0.17), (x1, y, z - 0.02)], 0.018, 4, bouts=False)
        malle(f, (x0 + l * 0.30, 0.18, z), 0.86, 84, "#A8674C", 0.46)
        malle(f, (x0 + l * 0.72, -0.16, z), 0.80, 97, "#8FA3B4", 0.42)
        if d < 2:
            f.matiere("toile", "#B8674C")
            f.tube([(x0 + 0.08, -0.52, z + 0.13), (x1 - 0.08, -0.50, z + 0.13)], 0.13, 8)
        caisse(f, (x0 + l * 0.32, 0.16, z + 0.46), (0.52, 0.42, 0.30), 14)
        if d < 2:
            if d == 0:
                f.matiere("bois_sombre", "#5E4A3C")
                for q in (0.25, 0.72):
                    f.tube([(x0 + l * q, -0.51, z + 0.13), (x0 + l * q + 0.05, -0.51, z + 0.13)], 0.145, 8, bouts=False)


def caravane_a(d: int) -> Forge:
    """La voiture de famille : laque bleue, volets d'ocre, fleurs aux fenêtres, linge qui sèche sous le bord du toit."""
    f = Forge("SM_AEL_OST_Caravane_A", d, 101)
    x0, x1, x2 = -3.10, 2.28, 3.14
    profil = kit.profil_toit("wagon", 2 * W1, 0.60, 0.36)
    _train(f, (-1.95, 1.75), 3.05)
    _caisse(f, x0, x1, "#3C6884", "#F3E6C8", profil, "#D08E3E")
    h = _toiture(f, 6.62, 0.02, profil, ("#2F4A5E", "#3E6F7E", "#27404F", "#4C8288"), (-1.45, 1.59))
    _plateforme(f, x1, x2, 1, "#D08E3E")
    _bagages_toit(f, -2.95, -1.75, SABLIERE + h + 0.05, 7)
    _poele(f, 2.02, 0.52, SABLIERE + 0.3, 4.12)
    _arriere(f, x0, "#3C6884")
    # Le linge de la famille : place le long du fil, largeur, hauteur, couleur.
    a, b = np.array([x0 + 0.1, W1 + 0.30, 2.72]), np.array([x1 - 0.1, W1 + 0.30, 2.74])
    linge = ((0.16, 0.42, 0.60, CREME), (0.28, 0.30, 0.44, "#B8674C"), (0.40, 0.36, 0.36, INDIGO), (0.74, 0.46, 0.66, CREME), (0.86, 0.26, 0.42, "#6F9A8E"))
    if d == 2:
        # De loin : la jardinière et ses feuilles, deux aplats ; et le linge, plat comme un jour sans vent.
        for s in (-1, 1):
            with _flanc(f, s):
                for k in (0, 2) if s < 0 else (1,):
                    xc = -s * (x0 + (x1 - x0) / 3 * (k + 0.5))
                    for teinte, l, y, m, n in (("#D08E3E", 0.84, 0.24, 0.68, 0.84), (apparente(LAQUE, "#5E7A3A"), 0.74, 0.22, 0.84, 1.06)):
                        f.matiere(LAQUE, teinte)
                        f.polygone([(xc - l / 2, -y, m), (xc + l / 2, -y, m), (xc + l / 2, -y, n), (xc - l / 2, -y, n)])
        for t, w, hh, c in linge:
            p = a + (b - a) * t
            f.matiere("toile", c)
            f.polygone([(p[0] + w / 2, p[1], p[2] - hh), (p[0] - w / 2, p[1], p[2] - hh), (p[0] - w / 2, p[1], p[2]), (p[0] + w / 2, p[1], p[2])])
    if d < 2:
        for s in (-1, 1):
            with _flanc(f, s):
                for k in (0, 2) if s < 0 else (1,):
                    xc = -s * (x0 + (x1 - x0) / 3 * (k + 0.5))
                    f.matiere(LAQUE, "#D08E3E")
                    f.boite((xc, -0.16, 0.76), (0.84, 0.18, 0.16), 0, sans=("+z",))
                    f.matiere("bois_sombre", "#6A5648")                                                  # la terre
                    f.polygone([(xc - 0.42, -0.25, 0.825), (xc + 0.42, -0.25, 0.825), (xc + 0.42, -0.07, 0.825), (xc - 0.42, -0.07, 0.825)])
                    for q in range(4 if d == 0 else 2):
                        kit.touffe(f, ("fleur_blanche", "fougere", "fleur_violette", "fleur_jaune")[q % 4], (xc - 0.30 + 0.20 * q * (1 if d == 0 else 2.4), -0.16, 0.80), 0.34, 0.32, 2)
        # Le linge est tendu d'un os à l'autre.
        cable(f, a, b, 0.010, 0.10, 3, 9, matiere="bois_sombre", teinte="#FFFFFF")
        for q in (a, b):                                                                     # deux bras la tiennent loin des volets
            f.tube([(q[0], W1 - 0.04, 2.84), (q[0], W1 + 0.16, 2.80), q + (0, 0.02, 0.0)], 0.016, 4, bouts=d == 0)
        for t, w, hh, c in linge:
            p = a + (b - a) * t - (0, 0, 0.40 * t * (1 - t) + 0.005)
            f.matiere("toile", c)
            f.nappe(lambda u, v, p=p, w=w, hh=hh: (p[0] + (u - 0.5) * w, p[1] + 0.05 * np.sin(6 * u + 3 * v) * (1 - v), p[2] - hh * (1 - v)), 4, 3, recto_verso=True)
    _volumes_caisse(f, x0, x1, 3.05)
    return finir(f)


def _arriere(f: Forge, x, laque):
    """Le pignon arrière : un oculus de laiton, un panneau laqué, une échelle qui monte aux malles."""
    d = f.detail
    with f.repere((x, 0, PLANCHER), -90):
        if d >= 2:
            f.matiere(LAQUE, laque)
            f.polygone([(-0.83, -0.02, 0.09), (0.83, -0.02, 0.09), (0.83, -0.02, 0.71), (-0.83, -0.02, 0.71)])
            f.matiere("verre_chaud")
            f.prisme(cercle(0.40 if d == 2 else 0.45, (0, 0, 6, 4)[d]), 0.02, 0.028, base=kit.FACADE, centre=(-0.05, 0, 1.42), sans=("bas", "cotes"))
            return
        n = 14 if d == 0 else 8
        f.matiere(LAQUE, laque)
        f.boite((0, -0.012, 0.40), (1.66, 0.03, 0.62), 0, sans=("+y",))
        f.matiere("verre_chaud")
        f.prisme(cercle(0.42, n), 0.02, 0.028, base=kit.FACADE, centre=(-0.05, 0, 1.42), sans=("bas", "cotes"))
        f.matiere("laiton", LAITON)
        f.prisme(cercle(0.52, n), 0.0, 0.07, 0.012 if d == 0 else 0, trous=[cercle(0.42, n)], base=kit.FACADE, centre=(-0.05, 0.016, 1.42), sans=("bas",))
        f.matiere("bois_sombre", BOIS)
        for a in (0, PI / 3, 2 * PI / 3):
            f.boite((-0.05, -0.04, 1.42), (0.84, 0.03, 0.028), 0, base=rotation("y", a), sans=("+y", "+x", "-x"))
        for s in (-1, 1):
            f.tube([(0.74 + s * 0.17, -0.20, -0.35), (0.74 + s * 0.17, -0.18, 1.9), (0.74 + s * 0.17, -0.02, 2.55)], 0.025, 5, bouts=d == 0)
        for k in range(8 if d == 0 else 4):
            z = -0.2 + 2.3 * k / (7 if d == 0 else 3)
            y = float(np.interp(z, (-0.35, 1.9, 2.55), (-0.20, -0.18, -0.02))) - 0.006
            f.tube([(0.57, y, z), (0.91, y, z)], 0.018, 4, bouts=False)


def _volumes_caisse(f: Forge, x0, x1, demi):
    f.volume_convexe([(x, s * w, z) for x in (x0, x1) for s in (-1, 1) for w, z in ((W0, PLANCHER - 0.1), (W1, SABLIERE), (W1 * 0.75, SABLIERE + 0.45))])
    f.volume((0, 0, 0.60), (2 * demi, 1.35, 0.75))
    f.volume((0, 0, 3.6), (3.1, 0.9, 0.7))
    for x, n in ((demi + 0.12, "Avant"), (-demi - 0.12, "Arriere")):
        f.prise(f"Attelage_{n}", (x, 0, 0.78))


def caravane_b(d: int) -> Forge:
    """La voiture du colporteur : laque brique, une fenêtre en saillie, un balcon à l'arrière sous sa toile, l'enseigne des caravanes."""
    f = Forge("SM_AEL_OST_Caravane_B", d, 102)
    x0, x1, x2, x3 = -2.42, 2.66, 3.46, -3.46
    profil = kit.profil_toit("wagon", 2 * W1, 0.66, 0.36)
    _train(f, (-2.05, 2.05), 3.38)
    _caisse(f, x0, x1, "#9E4C3A", "#F3E6C8", profil, "#3F7C86", baie_sur=(-1, 1))
    h = _toiture(f, 5.95, 0.52, profil, ("#5E3A3F", "#7A4A44", "#4F3540", "#8A5A4C"), (-1.25, 1.95))
    _plateforme(f, x1, x2, 1, "#3F7C86")
    _plateforme(f, x0, x3, -1, "#3F7C86", marche=False)
    _poele(f, -1.72, -0.50, SABLIERE + 0.3, 4.22)
    # La fenêtre en saillie, au milieu du flanc -Y : trois vitres, une console, un petit toit.
    c, p, w = (x0 + x1) / 2, 0.40, 0.62
    y0 = -W1 + 0.03
    plan = [(c - w - 0.18, y0), (c - w + 0.10, y0 - p), (c + w - 0.10, y0 - p), (c + w + 0.18, y0)]
    if d == 3:
        for z0, z1, laque in ((1.60, 1.98, "#9E4C3A"), (2.73, 2.92, "#5E3A3F")):
            f.matiere(LAQUE, laque)
            f.prisme(plan, z0, z1, 0)
        f.matiere("verre_chaud")
        for (ax, ay), (bx, by) in zip(plan[:-1], plan[1:]):
            f.polygone([(ax, ay, 1.98), (bx, by, 1.98), (bx, by, 2.73), (ax, ay, 2.73)])
    else:
        f.matiere(LAQUE, "#9E4C3A")
        f.prisme(plan, 1.60, 1.94, 0.012 if d == 0 else 0)
        f.matiere("bois_sombre", BOIS)
        for z, k in ((1.95, 0.03), (2.76, 0.03)):
            f.prisme([(c + (x - c) * 1.05, y0 + (y - y0) * 1.12) for x, y in plan], z - k, z + k, 0)
        f.matiere("verre_chaud")
        for (ax, ay), (bx, by) in zip(plan[:-1], plan[1:]):
            f.polygone([(ax, ay, 1.98), (bx, by, 1.98), (bx, by, 2.73), (ax, ay, 2.73)])
        if d < 2:
            f.matiere("bois_sombre", BOIS)
            for x, y in plan:
                f.boite((x, y, 2.35), (0.055, 0.055, 0.80), 0, sans=("-z", "+z"))
            f.boite((c, y0 - p, 2.36), (0.03, 0.03, 0.78), 0, sans=("-z", "+z"))
            for s in (-1, 1):
                f.matiere(MAT_OS, OS)
                f.tube([(c + s * 0.42, y0 + 0.05, 1.12), (c + s * 0.42, y0 - 0.10, 1.32), (c + s * 0.42, y0 - 0.33, 1.60)], [0.05, 0.055, 0.04], 6, lisse=6)
        f.matiere(LAQUE, "#5E3A3F")
        bas = [(c + (x - c) * 1.16, y0 + (y - y0) * 1.32, 2.80) for x, y in plan]
        for a, b in zip(bas[:-1], bas[1:]):
            q, r = (c + (a[0] - c) * 0.55, y0 + 0.02, 3.06), (c + (b[0] - c) * 0.55, y0 + 0.02, 3.06)
            f.polygone([a, b, r, q])
        f.polygone(bas[::-1])                          # son débord a un dessous
    # Le balcon : une toile rayée, un banc, un tonneau.
    m = (9, 5, 5, 3)[d]
    f.matiere("toile")
    for k in range(m):
        f._teinte = lineaire(("#9E4C3A", CREME)[k % 2])
        a, b = -W1 - 0.12 + 2 * (W1 + 0.12) * k / m, -W1 - 0.12 + 2 * (W1 + 0.12) * (k + 1) / m
        f.nappe(lambda u, v, a=a, b=b: (x3 - 0.34 + 1.42 * v, a + (b - a) * (1 - u), 2.66 + 0.30 * np.sin(v * PI / 2) + 0.09 * np.cos((a + (b - a) * (1 - u)) * 1.3)), 2 if d == 0 else 1, 4, recto_verso=True)
        if d == 0:
            f.nappe(lambda u, v, a=a, b=b: (x3 - 0.34 + 0 * u, a + (b - a) * (1 - u), 2.66 + 0.09 * np.cos((a + (b - a) * (1 - u)) * 1.3) - 0.20 * (1 - v) * (0.72 + 0.28 * np.sin(PI * u))), 4, 1, recto_verso=True)
    q = np.array([x2 - 0.42, -W1 - 0.40, 2.42])
    if d == 2:
        f.matiere("bois_sombre", BOIS)
        f.tube([(q[0], -W1 + 0.10, 2.92), (q[0], q[1], 2.91), q + (0, 0, 0.2)], 0.018, 3, bouts=False)
        enseigne_de_loin(f, "caravane", q, (0.04, 0.52, 0.52), 0.48, (-1, 1))
    if d < 2:
        banc(f, (x0 - 0.30, 0.62, PLANCHER), 0.8, 90)
        tonneau(f, (x3 + 0.36, -0.66, PLANCHER), 0.24, 0.62)
        # L'enseigne des caravanes, pendue sous le bord du toit, au-dessus du marchepied.
        f.matiere("laiton", LAITON)
        f.tube([(q[0], -W1 + 0.10, 2.92), (q[0], -W1 - 0.72, 2.90)], 0.018, 4)
        for y in (-0.18, 0.18):
            f.tube([q + (0, y, 0.24), q + (0, y, 0.48)], 0.008, 3, bouts=False)
        f.matiere("bois_sombre", BOIS)
        f.boite(q, (0.04, 0.52, 0.52), 0)
        f.matiere("enseignes")
        for sx, b in ((1, np.array([[0, -1.0, 0], [1.0, 0, 0], [0, 0, 1.0]])), (-1, np.array([[0, 1.0, 0], [-1.0, 0, 0], [0, 0, 1.0]]))):
            f.carton(q + (sx * 0.026, 0, 0), 0.48, 0.48, kit.case("caravane"), base=b)
        # De la marchandise sous la caisse, dans un hamac de toile tendu entre les longerons.
        f.matiere("toile", "#C9B48C")
        f.nappe(lambda u, v: (-0.92 + 1.90 * u, -0.43 + 0.86 * v, 0.84 - 0.47 * np.sin(PI * v) ** 0.55 * (0.90 + 0.10 * np.sin(PI * u))), 3 * (1 + d), 7 * (1 + d), recto_verso=False)
        for x, r in ((-0.55, 0.17), (0.05, 0.20), (0.62, 0.16)):
            f.matiere("toile", ("#D9C6A0", "#B8674C", "#E8DAB8")[int(x > -0.2) + int(x > 0.3)])
            f.tour([(0, -r * 0.9), (r, -0.02), (r * 0.7, r * 0.8), (0, r)], 8, (x, 0.05, 0.38 + 0.9 * r), seuil=70)
    _volumes_caisse(f, x0, x1, 3.38)
    return finir(f)


def draisine(d: int) -> Forge:
    """La draisine des porteurs : un plateau de lattes sur quatre petites roues, un balancier de laiton à deux poignées, un colis, une lanterne."""
    f = Forge("SM_AEL_OST_Draisine", d, 103)
    l, w, z = 2.1, 1.34, 0.50
    for x in (-0.66, 0.66):
        for s in (-1, 1):
            _roue(f, x, s * ECART / 2, 0.24)
        if d < 2:
            f.matiere("laiton", BRONZE)
            f.tube([(x, -0.60, 0.24), (x, 0.60, 0.24)], 0.030, 5, bouts=False)
    f.matiere("bois_sombre", BOIS)
    for y in (-0.36, 0.36) if d < 2 else ():
        f.boite((0, y, z - 0.115), (l, 0.10, 0.14), 0.01 if d == 0 else 0)
    if d >= 2:                                             # de loin, les deux longerons et leurs essieux font un seul coffre
        f.boite((0, 0, z - 0.125), (l, 0.82, 0.14), 0, sans=("+z",))
    f.matiere("bois_clair", "#D9DCDF")
    n = (9, 4, 1, 1)[d]
    for k in range(n):
        f.boite((-l / 2 + l * (k + 0.5) / n, 0, z - 0.03), (l / n - (0.02, 0.01, 0, 0)[d], w, 0.05), 0, fil="y", sans=("-z",) if d else ())
    if d < 3:
        # Le balancier : un pied d'os fourchu, un fléau de bois, deux barres.
        for s in (-1, 1):
            o = Os([(-0.18, s * 0.24, z), (-0.12, s * 0.17, z + 0.35), (0.0, s * 0.07, z + 0.70)], [0.07, 0.05, 0.045], 0.85, haut=(1, 0, 0))
            o.poser(f, cotes=7, pas=0.25)
        e = np.array([math.cos(0.17), 0, math.sin(0.17)])
        c = np.array([0, 0, z + 0.72])
        f.matiere("bois_sombre", BOIS)
        f.tube([c - e * 0.86, c - e * 0.4 + (0, 0, 0.05), c + (0, 0, 0.07), c + e * 0.4 + (0, 0, 0.05), c + e * 0.86], [(0.035, 0.05), (0.04, 0.065), (0.045, 0.08), (0.04, 0.065), (0.035, 0.05)], section=kit.CARRE, seuil=30, haut=(0, 0, 1))
        f.matiere("laiton", LAITON)
        for s in (-1, 1):
            f.tube([c + e * s * 0.84 + (0, -0.44, 0), c + e * s * 0.84 + (0, 0.44, 0)], 0.024, 6)
        f.tour([(0, -0.13), (0.07, -0.13), (0.07, 0.13), (0, 0.13)], 8, c, base=base_vers((0, 1, 0), (1, 0, 0)))
    else:
        f.matiere("bois_sombre", BOIS)
        f.boite((0, 0, z + 0.36), (0.22, 0.40, 0.72), 0, sans=("-z",))
        f.boite((0, 0, z + 0.80), (1.80, 0.12, 0.14), 0, base=rotation("y", -0.17))
    if d < 2:
        f.matiere("laiton", LAITON)
        for x in (-l / 2 + 0.03, l / 2 - 0.03):          # deux arceaux gardent les colis
            f.tube([(x, -0.60, z), (x, -0.58, z + 0.22), (x, 0, z + 0.27), (x, 0.58, z + 0.22), (x, 0.60, z)], 0.016, 4, lisse=8 if d == 0 else None, bouts=False)
    if d < 3:
        with tirage(f, 12):
            caisse(f, (0.74, -0.36, z), (0.50, 0.42, 0.34), 8)
            sac(f, (0.76, 0.34, z), 0.19, 0.40, matiere="bois_clair", teinte="#F1DFC0")
            malle(f, (-0.78, 0.32, z), 0.50, 86, "#A8674C", 0.30)
    else:
        f.matiere("bois_sombre", "#B58A6E")                    # les colis, en deux blocs
        f.boite((0.76, 0, z + 0.16), (0.48, 1.08, 0.32), 0, sans=("-z",))
        f.boite((-0.78, 0.32, z + 0.14), (0.30, 0.50, 0.28), 0, sans=("-z",))
    f.matiere("laiton", LAITON)
    hampe = [(-0.98, -0.52, z), (-1.0, -0.54, z + 0.85), (-1.06, -0.50, z + 1.02), (-1.16, -0.46, z + 0.98)]
    if d < 2:
        f.tube(hampe, 0.018, 5, lisse=7)
    else:
        f.tube([hampe[0], (-1.07, -0.50, z + 1.02)], 0.028, 3, bouts=False)
    fanal(f, (-1.16, -0.46, z + 0.58), 0.34, chaine=0.06)
    f.prise("Balancier", (0, 0, z + 0.72))
    f.prise("Attelage_Avant", (l / 2 + 0.05, 0, z - 0.1))
    f.prise("Attelage_Arriere", (-l / 2 - 0.05, 0, z - 0.1))
    f.volume((0, 0, z / 2), (l, w, z))
    f.volume((0, 0, z + 0.4), (1.8, 0.9, 0.8))
    return finir(f)


def butoir(d: int) -> Forge:
    """Le butoir : deux défenses d'os scellées dans une auge de pierre, une traverse, deux tampons de laiton. Il arrête ce qui vient de -X."""
    f = Forge("SM_AEL_OST_Butoir", d, 104)
    f.matiere("dalle", "#E9E0D2")
    if d < 3:
        f.prisme([(-0.30, -0.95), (1.45, -0.95), (1.60, -0.55), (1.60, 0.55), (1.45, 0.95), (-0.30, 0.95)], 0, 0.26, 0.05 if d == 0 else 0, sans=("bas",))
        f.matiere("bois_sombre", "#8A7E74")
        f.polygone([(-0.16, -0.78, 0.272), (1.36, -0.78, 0.272), (1.46, 0, 0.272), (1.36, 0.78, 0.272), (-0.16, 0.78, 0.272)])
    else:
        f.boite((0.65, 0, 0.13), (1.9, 1.9, 0.26), 0, sans=("-z",))
        f.matiere("bois_sombre", "#8A7E74")
        f.polygone([(-0.16, -0.78, 0.272), (1.40, -0.78, 0.272), (1.40, 0.78, 0.272), (-0.16, 0.78, 0.272)])
    for s in (-1, 1):
        o = Os([(1.28, s * 0.55, 0.10), (0.86, s * 0.56, 0.48), (0.42, s * 0.55, 0.86), (0.16, s * 0.55, 1.18), (0.20, s * 0.53, 1.52)], [0.17, 0.145, 0.13, 0.10, 0.045], 0.82, haut=(1, 0, 0.3))
        o.poser(f, cotes=8, pas=0.28)
        if d < 2:
            o.collier(f, 0.10, 0.16, 0.025, 8)
            f.matiere(MAT_OS, OS)
            f.tube([(0.02, s * 0.55, 0.22), (0.08, s * 0.55, 0.55), (0.24, s * 0.55, 0.92)], [0.085, 0.07, 0.06], 7, lisse=5)
        else:
            f.matiere(MAT_OS, OS)
            f.tube([(0.02, s * 0.55, 0.22), (0.16, s * 0.55, 0.80)], 0.085, 3, bouts=False)
    f.matiere("bois_sombre", BOIS)
    f.boite((0.05, 0, 0.84), (0.20, 1.72, 0.26), 0.025 if d == 0 else 0)
    f.matiere("laiton", LAITON)
    for s in (-1, 1):
        n = 12 if d == 0 else 7
        if d < 3:
            f.tour([(0.085, 0.0), (0.085, 0.16), (0.065, 0.17), (0.065, 0.24), (0.17, 0.27), (0.18, 0.31), (0, 0.35)] if d < 2 else [(0.08, 0), (0.17, 0.27), (0, 0.35)], n, (-0.05, s * 0.52, 0.84), base=base_vers((-1, 0, 0), (0, 1, 0)), seuil=45)
        else:
            f.boite((-0.22, s * 0.52, 0.84), (0.36, 0.26, 0.26), 0, sans=("+x",))
        if d == 0:
            f.boite((0.05, s * 0.80, 0.84), (0.225, 0.06, 0.285), 0)
    if d < 2:
        # Un anneau de corde contre les chocs, une lanterne qui dit que la voie finit là.
        f.matiere("corde", "#F2E3C4")
        a = np.linspace(0, 4 * TAU, 34 if d == 0 else 12)
        f.tube(np.stack([0.05 + 0.13 * np.sin(a) * 1.05, np.linspace(-0.13, 0.13, len(a)), 0.84 + 0.165 * np.cos(a)], 1), 0.030, 5)
        f.matiere("laiton", LAITON)
        f.tube([(0.05, 0, 0.97), (0.05, 0, 1.12)], 0.03, 6)
        for s in (-1, 1):
            f.tube([(-0.95, s * ECART / 2, 0.010), (-0.05, s * ECART / 2, 0.030), (0.35, s * ECART / 2, 0.36)], [(0.045, 0.018)] * 3, section=kit.CARRE, seuil=20)
    else:
        f.matiere("corde", "#C9B48C")
        f.boite((0.05, 0, 0.84), (0.33, 0.27, 0.37), 0)
        f.matiere("laiton", LAITON)
        f.boite((0.05, 0, 1.08), (0.07, 0.07, 0.14), 0, sans=("+z", "-z"))
    fanal(f, (0.05, 0, 1.12), 0.44)
    f.prise("Choc", (-0.40, 0, 0.84))
    f.volume((0.65, 0, 0.13), (1.9, 1.9, 0.26))
    f.volume((0.0, 0, 0.84), (0.62, 1.72, 0.40))
    for s in (-1, 1):
        f.volume_convexe([(1.32, s * 0.55 + e, 0.2) for e in (-0.14, 0.14)] + [(0.7, s * 0.55 + e, 0.2) for e in (-0.14, 0.14)] + [(0.10, s * 0.55 + e, 1.45) for e in (-0.09, 0.09)] + [(0.34, s * 0.55 + e, 1.45) for e in (-0.09, 0.09)])
    return finir(f)
