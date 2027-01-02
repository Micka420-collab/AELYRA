"""Le ponton d'Ostrelle : un avant-bras tendu dans le vide, sur quatre-vingt-quinze mètres.

Deux os inégaux, le cubitus et le radius, sortent de la carapace à z = -48 et montent en demi-arc jusqu'au poignet, au
milieu du bout libre. Quand deux villes se croisent, les deux demi-arcs et les mains tendues dessinent un arc entier.

Ce qui porte quoi : le tablier tire (ses longerons sont tendus depuis la ville), les grands os poussent, les côtes montent
l'effort de l'un à l'autre, et les tendons de bronze l'empêchent de fuir en biais. Les côtes passent le bord du tablier et
finissent en mâts-lanternes, tous les vingt mètres exactement.

Trois actifs de même origine : `_Racine`, `_Travee` et `_Tete` se posent au même endroit et se raccordent aux COUPES.
"""
from __future__ import annotations

import math

import numpy as np

from ..commun import kit
from ..commun.forge import Forge, cercle, lineaire, unitaire
from .quais_outils import *  # noqa: F401,F403

FERMES = (-4.5, -24.5, -44.5, -64.5, -84.5)      # les fausses côtes de bois, à mi-chemin des os


def _avant_bras():
    """Les deux grands os du ponton, dans l'ordre (côté +x, côté -x). Le second est plus fin : un bras n'est pas symétrique."""
    ligne = np.array([(13.4, 1.2, -48.0), (12.7, -5.5, -38.4), (11.1, -17.5, -26.6), (9.0, -35.0, -16.2), (6.6, -55.0, -9.0), (4.3, -75.0, -5.0), (2.4, -92.8, -2.9)])
    r = np.array([3.1, 2.2, 1.80, 1.42, 1.10, 0.86, 0.80])
    out = []
    for s, k in ((1, 1.0), (-1, 0.82)):
        o = Os(ligne * (s, 1, 1), r * k, 0.80, crete=0.16)
        o.noeuds = tuple((o.a(1, max(y, -92.4)), 0.16, 1.7) for y in MATS)
        out.append(o)
    return tuple(out)


def _porteurs():
    """Les os porteurs, plus courts : ils partent du dedans et vont chercher les bords du tablier. Ils croisent le grand os sans le toucher."""
    out = []
    for s, k in ((1, 1.0), (-1, 0.92)):
        out.append(Os(np.array([(6.0, 1.2, -47.0), (6.6, -7.0, -33.5), (8.4, -21.0, -19.5), (10.3, -37.0, -9.8), (11.4, -51.0, -4.2), (11.6, -59.0, -1.75)]) * (s, 1, 1),
                      np.array([2.2, 1.5, 1.15, 0.90, 0.66, 0.52]) * k, 0.8, crete=0.14))
        out.append(Os(np.array([(9.2, 1.2, -46.0), (9.7, -4.0, -30.0), (10.6, -12.0, -15.5), (11.3, -21.0, -6.4), (11.6, -28.5, -1.75)]) * (s, 1, 1),
                      np.array([2.0, 1.32, 1.0, 0.74, 0.54]) * k, 0.8, crete=0.14))
    return out


def _cote_mat(k: int, s: int, grand: Os) -> Os:
    """La côte de la station k : du grand os au bord du tablier, puis au-dessus, jusqu'au crochet de sa lanterne."""
    y = MATS[k]
    p = grand.en(grand.a(1, max(y, -92.4)))
    x0, z0 = abs(p[0]), p[2]
    ventre = min(14.9, 12.6 + 0.10 * abs(z0))
    if k < 4:
        pts = [(x0, y + 0.3, z0), (x0 + (ventre - x0) * 0.62, y + 0.15, z0 * 0.80), (ventre, y, z0 * 0.40), (12.80, y, -1.2), (12.46, y, 1.4), (12.42, y, 4.2), (11.60, y, 6.7), (10.0, y, 8.15), (8.5, y, 8.35)]
        r = [1.00 - 0.10 * k, 0.62 - 0.05 * k, 0.52, 0.43, 0.37, 0.31, 0.24, 0.17, 0.10]
    else:
        pts = [(x0, y + 1.9, z0), (6.6, y + 0.3, -3.15), (10.6, y, -2.35), (12.30, y, -0.7), (12.62, y - 0.05, 2.0), (12.75, y - 0.30, 5.4), (12.35, y - 0.7, 8.8), (11.0, y - 1.0, 11.2), (9.2, y - 1.1, 11.9)]
        r = [0.84, 0.60, 0.55, 0.52, 0.45, 0.38, 0.30, 0.20, 0.11]
    return Os(np.array(pts) * (s, 1, 1), r, 0.86, haut=(0, 1, 0), crete=0.12)


def _vieil_os(P):
    """L'os est brun au ras de la carapace, plus clair en montant, et taché là où l'eau s'arrête."""
    z = P[:, 2]
    g = np.clip((z + 48) / 40, 0, 1)
    tache = 0.045 * np.sin(P[:, 1] * 0.55 + P[:, 0] * 0.4) + 0.035 * np.sin(P[:, 1] * 1.7 - z * 0.9)
    return (0.62 + 0.38 * g ** 0.7 + tache)[:, None] * np.stack([np.ones_like(z), 0.94 + 0.06 * g, 0.84 + 0.16 * g], 1)


def _ossature(f: Forge, y0: float, y1: float):
    """Tout ce qui porte, entre y0 et y1 : os, colliers, arcs de bois, entretoises, tendons."""
    d = f.detail
    grands, porteurs = _avant_bras(), _porteurs()
    racine, bout = y0 > -1, y1 <= -LONGUEUR + 1e-6
    cotes_ = {(k, s): _cote_mat(k, s, g) for k in range(5) for s, g in ((1, grands[0]), (-1, grands[1]))}
    with patine(f, _vieil_os):
        for g in grands:
            g.poser(f, 0.0 if racine else g.a(1, y0), 1.0 if bout else g.a(1, y1), 12, 3.4, bouts=(racine, False))          # le pied est fermé : s'il dépasse, on ne voit pas dedans
        for o in porteurs:
            if o.q[-1, 1] < y0 - 0.5:
                o.poser(f, 0.0 if racine else o.a(1, y0), 1.0 if o.q[-1, 1] > y1 else o.a(1, y1), 8, 3.6, bouts=(racine, o.q[-1, 1] > y1))
        for (k, s), c in cotes_.items():
            if dans(MATS[k], y0, y1):
                t = c.a(2, -1.4) if k < 4 else 0.42
                c.poser(f, 0, t, 8, 2.2, bouts=False)
                c.poser(f, t, 1, 9, 0.95 if d < 2 else 1.5)
    # Une lampe sous chaque noeud, à tous les niveaux : la nuit, d'en bas, l'arc se dessine en lumières.
    for g in grands:
        for y in MATS[:4] + FERMES[1:]:
            if dans(y, y0, y1):
                p, r = g.en(g.a(1, y)), float(g.rayon(g.a(1, y)))
                with patine(f, lambda P: np.ones(len(P))):
                    lampion(f, p - (0, 0, r + 0.75), 0.32, 0.62, bague=False)
                if d < 2:
                    cable(f, p, p - (0, 0, r + 0.45), 0.03, cotes=3)
    if d >= 3:
        return
    for o in porteurs:
        if racine:
            o.collier(f, o.a(1, -2.2), 0.6, 0.10, 9)
        if o.q[-1, 1] < y1:
            o.collier(f, o.a(1, y1), 0.7, 0.08, 9)
        if dans(o.q[-1, 1], y0, y1):
            o.collier(f, 0.965, 0.5, 0.06, 9)
            f.matiere("bois_sombre")
            f.boite(o.en(1.0) + (0, 0, 0.45), (1.2, 1.9, 0.66), 0.04)          # le sabot, sous la rive
    for g, s in zip(grands, (1, -1)):
        if racine:
            for y in (-3.4, -4.9) if d == 0 else (-4.2,):
                g.collier(f, g.a(1, y), 0.55, 0.13, 12)
        for k, y in enumerate(MATS):
            if dans(y, y0, y1):
                c = cotes_[k, s]
                g.collier(f, g.a(1, max(y, -92.4)), 1.3, 0.11, 12)
                c.collier(f, 1.7 / c.longueur + 0.02, 0.35, 0.05, 8)
                c.collier(f, c.a(2, 0.35 if k < 4 else 0.7), 0.42, 0.05, 9)
                if k < 4:
                    c.collier(f, c.a(2, -1.5), 0.36, 0.05, 9)
                c.collier(f, 0.925, 0.16, 0.03, 8, simple=True)
        for y in FERMES:
            if not dans(y, y0, y1):
                continue
            t = g.a(1, y)
            p = g.en(t)
            x0, z0 = abs(p[0]), p[2]
            f.matiere("bois_sombre", BOIS)
            v = 12.35 if y > -80 else 11.5
            q = [(s * x0, y, z0), (s * (x0 + (v - x0) * 0.70), y, z0 * 0.74), (s * v, y, z0 * 0.36), (s * 11.6, y, -0.95)]
            f.tube(q, [(0.25, 0.36), (0.22, 0.31), (0.20, 0.27), (0.18, 0.24)], section=kit.CHANFREIN if d == 0 else kit.CARRE, haut=(0, 1, 0), lisse=9 if y < -20 else 13, seuil=30, bouts=False)
            g.collier(f, t, 0.75, 0.08, 12)
    # L'arcade de rive : un arc de bois tous les dix mètres, d'une côte à l'autre, de plus en plus plat vers le large.
    # De l'autre ville, on voit ce niveau-ci : l'arcade, les fermes et les entretoises y restent, à trois pans.
    creux = lambda y: -1.35 - 3.6 * (1 - min(1.0, -y / 88.0)) ** 0.9

    def naissance(y, s):
        """Où l'arc s'appuie : sur la côte d'os ou sur la ferme de bois, à la hauteur voulue."""
        z = creux(y)
        for k, m in enumerate(MATS):
            if abs(m - y) < 0.1:
                c = cotes_[k, s]
                return c.en(c.a(2, z)) if k < 4 else np.array([s * 11.9, y, -1.7])
        return np.array([s * (12.0 if y > -80 else 11.6), y, z])
    appuis = sorted(MATS + FERMES, reverse=True)
    for a, b in zip(appuis[:-1], appuis[1:]):
        m = (a + b) / 2
        if not dans(m, y0, y1):
            continue
        for s in (-1, 1):
            A, B = naissance(a, s), naissance(b, s)
            M = np.array([s * 11.90, m, -0.90])
            f.matiere("bois_sombre", BOIS)
            if d >= 2:
                f.tube([A, M + (0, 0, 0.10), B], 0.20, 3, bouts=False)
                continue
            f.tube([A, A + (M - A) * (0.55, 0.42, 0.74), M, B + (M - B) * (0.55, 0.42, 0.74), B], [(0.15, 0.21)] * 5, section=kit.CHANFREIN if d == 0 else kit.CARRE, lisse=9, seuil=30, bouts=False)
            if d == 0:
                f.matiere("laiton", BRONZE)
                f.boite(M - (0, 0, 0.02), (0.40, 0.42, 0.50), 0)
    # Les grandes fermes en travers : deux aisseliers cintrés qui se rejoignent sous le tablier.
    for k, y in enumerate(MATS[:3]):
        if dans(y, y0, y1):
            zb = (-13.5, -10.5, -7.0)[k]
            for s in (1, -1):
                c = cotes_[k, s]
                t = c.a(2, zb)
                p = c.en(t)
                f.matiere("bois_sombre", BOIS)
                if d >= 2:
                    f.tube([p, (p[0] - s * 1.9, y, zb * 0.48), (p[0] - s * 5.6, y, zb * 0.20 - 0.5), (0, y, -1.10)], [0.29, 0.27, 0.24, 0.21], 3, bouts=False)
                    continue
                f.tube([p, (p[0] - s * 1.6, y, zb * 0.52), (p[0] - s * 5.6, y, zb * 0.20 - 0.6), (0, y, -1.10)], [(0.20, 0.30), (0.19, 0.28), (0.17, 0.25), (0.15, 0.22)],
                       section=kit.CHANFREIN if d == 0 else kit.CARRE, haut=(0, 1, 0), lisse=11, seuil=30, bouts=False)
                c.collier(f, t, 0.7, 0.07, 9)
            if d < 2:
                f.matiere("laiton", BRONZE)
                f.boite((0, y, -1.15), (1.0, 0.6, 0.5), 0.05)
    # Entretoises et tendons en croix entre les deux grands os : la membrane de l'avant-bras.
    noeuds = [-14.5, -24.5, -34.5, -44.5, -54.5, -64.5, -74.5, -84.5]
    for i, y in enumerate(noeuds):
        A, B = (g.en(g.a(1, y)) for g in grands)
        if dans(y, y0, y1) and y < -20:
            f.matiere("bois_sombre", BOIS)
            if d >= 2:
                f.tube([A, B], 0.23, 3, bouts=False)
            else:
                f.tube([A, (A + B) / 2 + (0, 0, 0.03 * (A[0] - B[0])), B], [(0.20, 0.22)] * 3, section=kit.CARRE, lisse=5, bouts=False, seuil=30)
        if d < 2 and i + 1 < len(noeuds) and dans((y + noeuds[i + 1]) / 2, y0, y1):
            C, D = (g.en(g.a(1, noeuds[i + 1])) for g in grands)
            cable(f, A, D, 0.055, cotes=4)
            cable(f, B, C, 0.055, cotes=4)
    if d >= 2:
        return
    # Tendons de flanc : du bord du tablier, côté ville, au grand os, côté large.
    for s, g in ((1, grands[0]), (-1, grands[1])):
        for a, b in ((0.0, -14.5), (-14.5, -34.5), (-34.5, -54.5), (-54.5, -74.5)):
            if dans((a + b) / 2, y0, y1):
                p, q = np.array([s * 11.9, a - 0.6, -1.0]), g.en(g.a(1, b))
                cable(f, p, q, 0.07, cotes=4)
                if d == 0:
                    cable(f, p + (0, -0.9, 0), q + (0, 0.5, 0.2), 0.045, cotes=4)


def _tablier(f: Forge, y0: float, y1: float, graine: int):
    """Le sol, ses voies, ses rives et ce qu'on en voit par dessous."""
    d, lo, ym = f.detail, y0 - y1, (y0 + y1) / 2
    racine, bout = y0 > -1, y1 <= -LONGUEUR + 1e-6
    # Le plancher s'arrête à la poutre du bout et au seuil de la ville : rien ne passe dessous.
    fin, long = y1 + (0.36 if bout else 0), lo - (0.36 if bout else 0) - (0.54 if racine and f.detail < 3 else 0)

    def rangs(n, x0, x1):
        b = np.stack([fin + long * np.arange(n) / n, fin + long * np.arange(1, n + 1) / n], 1)
        return np.column_stack([np.full(n, x0), np.full(n, x1), b])
    with tirage(f, graine):
        if d == 0:
            f.matiere("bois_sombre", "#4A3A30")
            lames(f, rangs(max(1, round(lo / 5)), -11.7, 11.7), -0.035, "x")                     # l'ombre entre les lames
            n = round(lo / 0.32)
            coupe = f.alea.uniform(6.4, 9.8, (2, n))
            b = rangs(n, 0, 0)[:, 2:]
            f.matiere("bois_clair", "#D3DAE2")
            for s in (0, 1):
                for q in (np.column_stack([np.full(n, 4.775), coupe[s], b]), np.column_stack([coupe[s], np.full(n, 11.6), b])):
                    lames(f, q if s == 0 else np.column_stack([-q[:, 1], -q[:, 0], q[:, 2:]]), 0, "x", 0.10, 0.20, 0.016)
            f.matiere("dalle", "#EFE6D8")
            n = round(lo / 1.6)
            for x in ((-2.33, -0.80), (-0.80, 0.80), (0.80, 2.33)):
                lames(f, rangs(n, *x), 0, "y", 0.035, 0.14, 0.018)
            f.matiere("bois_sombre", "#E2CDBE")
            for x in ((-4.625, -2.515), (2.515, 4.625)):
                lames(f, rangs(round(lo / 0.55), *x), 0, "x", 0.06, 0.16, 0.02)
            f.matiere(MAT_OS, OS)
            for x in (2.43, 4.70):
                for s in (-1, 1):
                    lames(f, rangs(max(1, round(lo / 5)), s * x - 0.08, s * x + 0.08), INCRUSTE[0], "y", 0.2, 0.08, 0.01, 0)
            # Tous les vingt mètres, une traverse d'os relie les deux mâts : on compte les quais avec les pieds.
            for y in MATS[:4]:                                 # la cinquième est la poutre du bout
                if dans(y, y0, y1):
                    for a, b in ((-11.5, -4.8), (-2.32, 2.32), (4.8, 11.5)):
                        lames(f, [(a, b, y - 0.24, y + 0.24)], INCRUSTE[0], "x", 0.12, 0.05, jeu=0)
                    f.matiere("laiton", LAITON)
                    for x in (-9.6, -7.0, 0.0, 7.0, 9.6):
                        r = 0.30 if x == 0 else 0.20
                        f.polygone([(x - 1.5 * r, y, INCRUSTE[1]), (x, y - r * 0.75, INCRUSTE[1]), (x + 1.5 * r, y, INCRUSTE[1]), (x, y + r * 0.75, INCRUSTE[1])])
                    f.matiere(MAT_OS, OS)
        else:
            n = max(1, round(lo / (2.5, 13, 40)[d - 1]))
            f.matiere("bois_clair", "#CACDD0")
            for s in (-1, 1):
                lames(f, rangs(n, *sorted((s * 4.65, s * 11.6))), 0, "x", ecart=0.10)
            f.matiere("dalle", "#DDD6CA")
            lames(f, rangs(max(1, n // 2), -2.5, 2.5), 0, "y")
            f.matiere("bois_sombre", "#CDB9AB" if d == 1 else "#EBD4C5")                    # le laiton des voies, fondu dans leurs planches
            for x in ((-4.65, -2.5), (2.5, 4.65)):
                lames(f, rangs(max(1, n // 2), *x), 0, "x")
            if d == 1:                                         # les quatre filets d'os et les traverses se lisent encore, vus de l'autre ville
                f.matiere(MAT_OS, OS)
                lames(f, [(s * x - 0.08, s * x + 0.08, fin, fin + long) for x in (2.43, 4.70) for s in (-1, 1)], INCRUSTE[0], "y", ecart=0.08)
                lames(f, [(a, b, y - 0.24, y + 0.24) for y in MATS[:4] if dans(y, y0, y1) for a, b in ((-11.5, -4.8), (-2.32, 2.32), (4.8, 11.5))], INCRUSTE[0], "x", ecart=0.05)
        if d < 2:
            for c in VOIES:
                m, court = max(1, round(lo / 8)) if d == 0 else 1, lo - (0.42 if bout else 0)          # la voie finit au jonc de laiton du bout
                kit.rail(f, [(c, y0 - court * k / m, 0.004) for k in range(m + 1)], ECART)
        # Le dessous : planches sombres, poutres tous les cinq mètres, longerons.
        f.matiere("bois_sombre", "#B9A598")
        rentre = 0.3 if bout else 0.0
        f.boite((0, ym + rentre / 2, -0.42), (23.6, lo - rentre, 0.10), fil="x", sans=("+z", "-y", "+y") + (() if d < 2 else ("+x", "-x")))
        if d < 2:
            f.matiere("bois_sombre", BOIS)
            for y in np.arange(-2.0 if d == 0 else -4.5, -LONGUEUR, -5.0 if d == 0 else -10.0):
                if dans(y, y0, y1):
                    f.boite((0, y, -0.68), (23.0, 0.34, 0.44), 0, sans=("+z", "+x", "-x"))
            for x in (-9.2, -4.6, 4.6, 9.2):
                f.boite((x, ym, -0.64), (0.30, lo, 0.36), 0, sans=("+z", "+y", "-y"))
    # Les rives, que coupent les ouvertures des nacelles.
    a, b = NACELLE_Y + OUVERTURE / 2 + 0.11, NACELLE_Y - OUVERTURE / 2 - 0.11          # dix mètres francs entre les poteaux
    for s in (-1, 1):
        for c, e in ((y0, a), (b, y1)) if y1 < b and a < y0 else ((y0, y1),):
            _rive(f, s, c, e, debut=c > -1 or c < -90)
        if y1 < b and d < 3:
            f.matiere(MAT_OS, OS)
            f.boite((s * 11.83, NACELLE_Y, -0.33), (0.42, a - b, 0.66), 0.02 if d == 0 else 0)
            f.matiere("laiton", LAITON)
            f.boite((s * 11.60, NACELLE_Y, 0.008), (0.12, a - b, 0.030), 0, sans=("-z",))                  # le jonc couvre les abouts des planches
    if racine and d < 3:
        # Le seuil : une marche de pierre rase, qui mord un peu sur le pavé de la ville.
        f.matiere("dalle", "#D9D0C0")
        lames(f, [(x, x + 2.4, -0.55, 0.22) for x in np.arange(-12, 11.9, 2.4)], 0.012, "x", 0.05, 0.14, 0.014 if d == 0 else 0)
    if bout:
        f.matiere(MAT_OS, OS)
        for s in (-1, 1):
            f.boite((s * 7.35, -LONGUEUR + 0.18, -0.36), (9.5, 0.36, 0.735), 0.04 if d == 0 else 0)
        # Le seuil de la passerelle : une tablette, et dessous une poutre en retrait, pour que les fusées de la charnière aient leur place.
        f.boite((0, -LONGUEUR + 0.186, -0.045), (5.2, 0.347, 0.09), 0)
        if d < 3:
            f.boite((0, -LONGUEUR + 0.29, -0.26), (5.2, 0.10, 0.34), 0, sans=("+z",))
        if d < 2:
            f.matiere("bois_sombre", BOIS)
            for s in (-1, 1):                              # les logements où descendent les éventails quand la main se lève
                f.boite((s * 2.50, -LONGUEUR + 0.86, -0.58), (0.24, 1.00, 0.36), 0, sans=("+z",))
        if d < 3:
            f.matiere("laiton", LAITON)
            f.boite((0, -LONGUEUR + 0.36, INCRUSTE[1] - 0.01), (23.2, 0.12, 0.02), 0, sans=("-z",))
    f.volume((0, ym, -0.30), (LARGEUR, lo, 0.6))


def _rive(f: Forge, s: int, a: float, b: float, debut=True, fin=True):
    """Le bord : une poutre, une rambarde, et dessous une frange d'écailles qui cache les abouts."""
    d, lo, ym = f.detail, a - b, (a + b) / 2
    f.matiere("bois_sombre", "#E2CDBE")
    n = max(1, round(lo / 5)) if d == 0 else 1
    for k in range(n):
        caches = [c for c, oui in (("+y", k > 0), ("-y", k < n - 1 or b <= -LONGUEUR + 1e-6)) if oui]          # ses deux bouts se voient aux ouvertures
        f.boite((s * 11.80, a - lo * (k + 0.5) / n, -0.26), (0.46, lo / n - (0.02 if d == 0 else 0), 0.74), 0.03 if d == 0 else 0, fil="y", sans=caches)
    rambarde(f, (s * 11.80, a, 0.11), (s * 11.80, b, 0.11), 0.99, debut=debut, fin=fin)
    if d < 2:
        # La frange : une écaille d'émail tous les mètres et demi, prise sous un jonc de laiton. Elle a son envers : on la voit aussi d'en bas.
        m = max(1, round(lo / 1.5)) if d == 0 else max(1, round(lo / 5))
        w = lo / m
        with tirage(f, 40 + round(-a)):
            f.matiere("tuile")
            u = np.array([(-0.5, 0), (-0.5, -0.24), (-0.32, -0.47), (0, -0.58), (0.32, -0.47), (0.5, -0.24), (0.5, 0)] if d == 0 else [(-0.5, 0), (-0.5, -0.48), (0.5, -0.48), (0.5, 0)])
            y = a - w * (np.arange(m) + 0.5)
            P = np.stack([np.stack([s * (12.05 + 0.10 * -v + 0.006 * (np.arange(m) % 2)), y - s * c * w * 1.04, np.full(m, v - 0.30)], 1) for c, v in u[::-1]], 1)
            N = unitaire(np.stack([np.tile([s * 1.0, -s * c * 0.9, 0.12], (m, 1)) for c, v in u[::-1]], 1))
            UV = np.stack([np.stack([y * 0 + c * w, y * 0 + v], 1) for c, v in u[::-1]], 1) + f.alea.uniform(0, 3, (m, 1, 2))
            T = np.array([lineaire(c) for c in EMAUX])[f.alea.integers(0, len(EMAUX), m)] * f.alea.uniform(0.85, 1.2, (m, 1))
            T = np.repeat(T[:, None], len(u), 1)
            f.poser(P, N, UV, teinte=T)
            f.poser(P[:, ::-1] - (s * 0.02, 0, 0), -N[:, ::-1], UV[:, ::-1], teinte=T * 0.6)
            if d == 0:
                f.matiere("laiton", BRONZE)
                f.tube([(s * 12.06, a, -0.29), (s * 12.06, b, -0.29)], 0.045, 4, bouts=False)
    f.volume((s * 11.88, ym, 0.55), (0.14, lo, 1.1))


def _mats(f: Forge, y0: float, y1: float):
    """Les lanternes au bout des côtes, tous les vingt mètres exactement, et leurs collisions."""
    d, grands = f.detail, _avant_bras()
    for k, y in enumerate(MATS):
        if not dans(y, y0, y1):
            continue
        for s, g in ((1, grands[0]), (-1, grands[1])):
            p = _cote_mat(k, s, g).en(0.985)
            h = 1.35 if k < 4 else 1.7
            fanal(f, (p[0], p[1], p[2] - 0.35 - 1.05 * h), h, chaine=0.34 + 0.05 * h, nom="Lumiere_Mat")          # la chaîne entre dans l'os
            if d < 2:
                # La plaque du quai, à hauteur d'yeux, face au passage ; son dos mord dans l'os.
                with f.repere((s * (12.16 if k < 4 else 12.245), y, 2.25), s * -90):
                    f.matiere("laiton", LAITON)
                    f.boite((0, 0.02, 0), (0.72, 0.05, 0.72), 0)
                    f.matiere("enseignes")
                    f.carton((0, -0.012, 0), 0.62, 0.62, kit.case("quai"))
            if k:
                # La corde de lanternes appartient à la pièce de son mât le plus au large.
                q, r = (_cote_mat(i, s, g).en(0.95) - (0, 0, 0.06) for i in (k - 1, k))
                guirlande(f, q, r, 1.5, 6, phase=k)
            f.volume((s * 12.45, y, 1.6), (0.8, 0.8, 3.2))


def tableau_departs(f: Forge, y: float):
    """Le tableau des départs : il pend d'une vergue entre les deux premières côtes, et se lit en arrivant comme en partant."""
    d = f.detail
    z0, l, h = 5.05, 7.3, 2.15
    f.matiere("bois_sombre", BOIS)
    ligne = [(-7.6, y, 7.72), (-4, y, 7.98), (0, y, 8.08), (4, y, 7.98), (7.6, y, 7.72)]
    f.tube(ligne, [(0.13, 0.15)] * 5, section=kit.CARRE if d else kit.CHANFREIN, lisse=9, seuil=30)
    if d == 3:
        f.matiere("tuile", apparente("tuile", "#7B6956"))              # le bois, les deux horaires et le cadran, fondus
    f.boite((0, y, z0 + h / 2), (l, 0.22, h), 0.02 if d == 0 else 0)
    if d >= 3:
        return
    for x in (-3.0, 3.0):
        cable(f, (x, y, z0 + h), (x, y, 7.98), 0.035, cotes=4)
    for s in (-1, 1):
        cable(f, (s * 7.4, y, 7.8), (s * 8.7, y, 8.3), 0.035, cotes=4)
    for tour in (0, 180):
        with f.repere((0, y, z0), tour):
            f.matiere("enseignes")
            for x in (-2.35, 2.35):
                f.carton((x, -0.115, h / 2), 2.25, 1.85, kit.case("horaires"))
            if d == 2:
                f.matiere("toile", "#D8CDB6")
                f.prisme(cercle(0.80, 8), 0.110, 0.116, base=kit.FACADE, centre=(0, 0, h / 2 + 0.05), sans=("bas", "cotes"))
            if d < 2:
                kit.horloge(f, S, (0, -0.11, h / 2 + 0.05), 0.80, saillie=0.10, aiguilles=False)
                aiguilles(f, (0, -0.11, h / 2 + 0.05), 0.80, 6.2, 0.10)
                f.matiere("laiton", LAITON)
                for x in (-3.58, -1.14, 1.14, 3.58):
                    f.boite((x, -0.13, h / 2), (0.07, 0.05, h - 0.23), 0, sans=("+y", "-z", "+z"))
                for z in (0.08, h - 0.08):
                    f.boite((0, -0.13, z), (l - 0.07, 0.05, 0.07), 0, sans=("+y",))
    if d < 2:
        # Un fronton d'écailles et, dessous, la petite ligne de six heures douze, que personne n'a osé effacer.
        f.matiere("tuile", EMAUX[1])
        for s in (-1, 1):
            f.nappe(lambda u, v, s=s: ((u - 0.5) * (l + 0.5) * s, y + s * 0.44 * v, z0 + h + 0.30 - 0.30 * v ** 1.4), 8, 3, epaisseur=0.05)
        f.matiere("bois_sombre")
        f.boite((0, y, z0 - 0.20), (2.4, 0.10, 0.26), 0.015 if d == 0 else 0)
        for x in (-1, 1):
            cable(f, (x, y, z0), (x, y, z0 - 0.1), 0.02, cotes=3)
    for s in (-1, 1):
        fanal(f, (s * 4.35, y, z0 + 0.55), 0.80, chaine=0.66)
        if d < 2:
            f.matiere("bois_sombre")
            f.poutre((s * 3.6, y, z0 + h - 0.12), (s * 4.55, y, z0 + h - 0.12), 0.09, 0.10, 0)
    f.prise("Tableau", (0, y, z0 + h / 2))


def bagages(f: Forge, p, tour: float, graine: int, n=5):
    """Un tas de bagages : grosses pièces au fond, petites dessus. Tient dans 2,4 x 1,6 m."""
    with f.repere(p, tour), tirage(f, graine):
        x = -0.75
        t0 = f.alea.uniform(0.85, 1.15)
        caisse(f, (x, 0.12, 0), (t0, 0.95, 0.85), f.alea.uniform(-6, 6))
        l = f.alea.uniform(0.95, 1.15)
        teintes = ("#C98F6A", "#8FA5B8", "#B0705E", "#9DB09A")
        malle(f, (x + 0.05, 0.125, 0.85), l * 0.9, f.alea.uniform(-12, 12), teintes[int(f.alea.integers(0, 4))], 0.45)
        malle(f, (0.42, 0.20, 0), l, f.alea.uniform(-8, 8), teintes[int(f.alea.integers(0, 4))], 0.60)
        if f.detail < 2:
            if n > 3:
                caisse(f, (0.48, 0.16, 0.60), (0.62, 0.5, 0.42), f.alea.uniform(10, 40), "#D9B98F")
                caisse(f, (-0.95, -0.68, 0), (0.55, 0.45, 0.42), f.alea.uniform(-20, 20), "#CDBBA6")
            if n > 4:
                sac(f, (0.30, -0.58, 0), 0.26, 0.60, "#C9AE86", "bois_clair")
                sac(f, (0.82, -0.52, 0.12), 0.24, 0.56, "#9B8F86", "bois_clair", 62)
        f.volume((-0.05, 0.1, 0.6), (2.1, 1.2, 1.2))


def _poignet(f: Forge):
    """Le poignet : deux têtes d'os, un moyeu de bronze, et la chape où s'articule la première phalange de la passerelle."""
    d = f.detail
    bx = base_vers((1, 0, 0), (0, 1, 0))
    f.matiere(MAT_OS, OS)
    n = 12 if d == 0 else 8
    for s in (-1, 1):
        r = 1.12 if s > 0 else 1.0
        f.tour([(0, -r * 0.80), (r * 0.62, -r * 0.62), (r * 0.98, -r * 0.18), (r, r * 0.22), (r * 0.70, r * 0.66), (0, r * 0.82)], n, (s * 2.45, -93.1, -2.55), base=bx, seuil=80)
    if d >= 2:
        return
    f.matiere("laiton", BRONZE)
    f.tour([(0.40, -2.0), (0.62, -1.75), (0.62, -1.45), (0.44, -1.35), (0.44, -0.30), (0.60, -0.20), (0.60, 0.20), (0.44, 0.30), (0.44, 1.35), (0.62, 1.45), (0.62, 1.75), (0.40, 2.0)], 14 if d == 0 else 10, (0, -93.2, -2.35), base=bx, seuil=30)
    for x in (-2.1, 0.0, 2.1):
        o = Os([(x, -93.1, -2.2), (x, -93.9, -1.85), (x, -94.55, -1.05), (x, -94.84, -0.42)], [0.42, 0.34, 0.26, 0.17], 0.50, haut=(0, 0, 1), crete=0.05)
        o.poser(f, cotes=8, pas=0.6)
        # Les trois joues de la charnière, au ras du plancher : les fusées de la passerelle tournent entre elles.
        f.matiere("laiton", LAITON)
        f.tour([(0, -0.13), (0.17, -0.13), (0.19, -0.08), (0.19, 0.08), (0.17, 0.13), (0, 0.13)], 12, (x, -LONGUEUR, -0.25), base=bx)
    # Quand la main se lève, les éventails de la première phalange descendent dans ces deux fentes.
    for s in (-1, 1):
        for x, l, z, m, c in ((s * 2.50, 0.34, INCRUSTE[2], "laiton", LAITON), (s * 2.50, 0.17, INCRUSTE[3], "bois_sombre", "#2A2A2A")):
            f.matiere(m, c)
            f.polygone([(x - l / 2, -LONGUEUR + 0.02, z), (x + l / 2, -LONGUEUR + 0.02, z), (x + l / 2, -LONGUEUR + 1.12 + l / 2, z), (x - l / 2, -LONGUEUR + 1.12 + l / 2, z)])
    f.prise("Passerelle", (0, -LONGUEUR, 0))
    grands = _avant_bras()
    for s, n in ((-1, "G"), (1, "D")):                                    # d'où partent les haubans de la passerelle
        c = _cote_mat(4, s, grands[0 if s > 0 else 1])
        f.prise(f"Hauban_{n}", c.en(0.90))


def _potence_cloche(f: Forge, p, s=1):
    """La crosse d'os où pend la cloche du quai. La cloche elle-même est un actif à part, pour qu'elle balance."""
    d = f.detail
    p = np.asarray(p, float)
    o = Os([p, p + (0.05 * s, 0.05, 1.5), p + (-0.05 * s, 0.10, 2.9), p + (-0.70 * s, 0.05, 3.75), p + (-1.35 * s, 0, 3.45)], [0.24, 0.17, 0.14, 0.12, 0.07], 0.85, haut=(0, 1, 0))
    o.poser(f, cotes=9, pas=0.30)
    if d < 3:
        o.collier(f, 0.03, 0.30, 0.05, 8)
        o.collier(f, 0.93, 0.14, 0.03, 8, simple=True)
    c = p + (-1.22 * s, 0, 3.22)
    if d < 2:
        # L'étrier où pend la cloche : une anse de laiton passée par-dessus la crosse.
        h = float(o.en(o.a(0, c[0]))[2])
        f.matiere("laiton", BRONZE)
        f.tube([c + (0, -0.05, -0.02), c + (0, -0.12, 0.10), (c[0], c[1] - 0.11, h), (c[0], c[1], h + 0.10), (c[0], c[1] + 0.11, h), c + (0, 0.12, 0.10), c + (0, 0.05, -0.02), c + (0, -0.05, -0.02)], 0.020, 5, bouts=False, haut=(1, 0, 0))
    f.prise("Cloche", c)
    f.volume(p + (0, 0, 1.5), (0.5, 0.5, 3.0))


def ponton_racine(d: int) -> Forge:
    f = Forge("SM_AEL_OST_Ponton_Racine", d, 61)
    y0, y1 = COUPES[0], COUPES[1]
    _ossature(f, y0, y1)
    _tablier(f, y0, y1, 11)
    _mats(f, y0, y1)
    tableau_departs(f, MATS[0])
    if d < 3:
        bagages(f, (9.9, -6.0, 0), 90, 5)
        bagages(f, (-10.0, -20.5, 0), -90, 8)
        banc(f, (-9.6, -8.6, 0), 2.6, 90, dossier=True)
        banc(f, (9.6, -19.4, 0), 2.6, -90, dossier=True)
        # Deux racines d'os encadrent l'entrée.
        with patine(f, lambda P: 0.80 + 0.20 * np.clip(P[:, 2] / 2.4, 0, 1)):
            for s in (-1, 1):
                o = Os([(s * 12.6, 0.4, -1.8), (s * 12.35, -0.35, 0.2), (s * 11.95, -0.75, 1.9), (s * 12.25, -0.9, 3.3), (s * 12.75, -0.75, 4.1)], [0.62, 0.52, 0.36, 0.24, 0.10], 0.9, haut=(0, 1, 0), crete=0.14)
                o.poser(f, cotes=9, pas=0.7)
                o.collier(f, o.a(2, 2.2), 0.22, 0.04, 9)
                cable(f, (s * 11.55, -0.95, 3.05), (s * 12.15, -0.9, 3.2), 0.03, cotes=4)
    for s in (-1, 1):
        fanal(f, (s * 11.55, -0.95, 1.95), 0.72, chaine=0.35)
    return finir(f, {"fer_noir": "bois_sombre"})


def ponton_travee(d: int) -> Forge:
    f = Forge("SM_AEL_OST_Ponton_Travee", d, 62)
    y0, y1 = COUPES[1], COUPES[2]
    _ossature(f, y0, y1)
    _tablier(f, y0, y1, 12)
    _mats(f, y0, y1)
    grue(f, (-10.4, -43.0, 0), 180)
    abri(f, (10.25, -27.8, 0), -90)
    abri(f, (-10.25, -60.6, 0), 90)
    if d < 3:
        bagages(f, (-9.9, -38.6, 0), -90, 21)
        bagages(f, (-9.9, -47.6, 0), -90, 23, 4)
        bagages(f, (9.9, -50.2, 0), 90, 25)
        banc(f, (9.6, -40.0, 0), 2.6, -90, dossier=True)
        banc(f, (9.6, -44.2, 0), 2.6, -90, dossier=True)
        banc(f, (-9.6, -30.0, 0), 2.6, 90, dossier=True)
        for q in ((10.9, -52.6, 0), (10.2, -52.9, 0), (10.6, -53.5, 0)) if d < 2 else ():
            tonneau(f, q)
    return finir(f)


def ponton_tete(d: int) -> Forge:
    f = Forge("SM_AEL_OST_Ponton_Tete", d, 63)
    y0, y1 = COUPES[2], COUPES[3]
    _ossature(f, y0, y1)
    _tablier(f, y0, y1, 13)
    _mats(f, y0, y1)
    _poignet(f)
    rosace(f, (0, NACELLE_Y, INCRUSTE[1]), 3.0)
    grue(f, (10.4, -69.0, 0), 0)
    if d < 3:
        bagages(f, (9.9, -72.2, 0), 90, 31)
        banc(f, (-9.6, -68.5, 0), 2.6, 90, dossier=True)
        banc(f, (-9.6, -72.0, 0), 2.6, 90, dossier=True)
        _potence_cloche(f, (11.0, -92.7, 0), 1)
        treuil(f, (8.3, -92.9, 0), 0, nom="Treuil_Passerelle")        # à gauche, la place est prise par le tambour de la nacelle
    return finir(f)


# ------------------------------------------------------------------------------------------------ les pièces mobiles du ponton
def cloche_quai(d: int) -> Forge:
    """La cloche du quai, à part pour qu'elle balance autour de Y : le pivot est à son point d'attache, la corde pend à portée de main."""
    f = Forge("SM_AEL_OST_Cloche_Quai", d, 65)
    bx = base_vers((1, 0, 0), (0, 1, 0))
    f.matiere("laiton", LAITON)
    r, h = 0.36, 0.62
    z = -0.30
    # Du fond du dedans au sommet, en passant par la lèvre : un profil qui descend regarderait vers l'axe.
    pr = [(0, -0.10), (0.19, -0.30), (0.24, -0.50), (0.33, -0.63), (0.375, -0.62), (0.355, -0.58), (0.28, -0.48), (0.225, -0.34), (0.205, -0.18), (0.17, -0.05), (0.10, 0.02), (0.0, 0.03)]
    f.tour(pr if d == 0 else [pr[0], pr[4], pr[6], pr[8], pr[10], pr[11]], (18, 12, 10, 9)[d], (0, 0, z), seuil=35)
    if d < 3:
        f.matiere("bois_sombre", BOIS)
        f.prisme([(-0.34, 0.02), (-0.30, -0.12), (-0.12, -0.20), (0.12, -0.20), (0.30, -0.12), (0.34, 0.02), (0.18, 0.10), (-0.18, 0.10)], -0.075, 0.075, 0.015 if d == 0 else 0, base=np.array([[1.0, 0, 0], [0, 0, -1.0], [0, 1.0, 0]]), centre=(0, 0, z + 0.17))
    if d >= 2:
        f.matiere("corde", "#F2E3C4")
        f.tube([(0.02, 0, z - 0.60), (0.02, 0, z - 1.76)], 0.035, 3, bouts=False)
    else:
        f.matiere("laiton", BRONZE)
        for a, e in ((-0.40, 0.012), (-0.10, 0.010)) if d == 0 else ():
            q = float(np.interp(-a, [0.05, 0.18, 0.34, 0.48], [0.17, 0.205, 0.225, 0.28]))
            f.tour([(q, a - 0.02), (q + e, a), (q, a + 0.02)], 18, (0, 0, z), seuil=80)
        f.tube([(0, -0.10, z + 0.12), (0, -0.05, 0.0), (0, 0.05, 0.0), (0, 0.10, z + 0.12)], 0.022, 6)
        f.tour([(0, -0.055), (0.05, -0.03), (0.058, 0), (0.035, 0.05), (0.012, 0.12), (0.012, 0.52)], 8, (0, 0, z - 0.60), seuil=60)          # le battant, pris au fond de la cloche
        f.matiere("corde", "#F2E3C4")
        f.tube([(0.02, 0, z - 0.62), (0.05, 0, z - 1.05), (0.02, 0, z - 1.52)], 0.018, 5, lisse=6, bouts=False)
        f.tour([(0, -0.25), (0.055, -0.24), (0.025, -0.09), (0.045, -0.05), (0.04, 0.0), (0, 0.02)], 7, (0.02, 0, z - 1.52), seuil=60)
        if d == 0:
            for k in range(3):                                       # trois vagues gravées : une pour la cloche, deux pour la main
                a = np.linspace(0, TAU, 25)
                q = 0.252 + 0.012 * k
                f.matiere("laiton", LAITON)
                f.tube(np.stack([q * np.cos(a), q * np.sin(a), z - 0.40 - 0.022 * k + 0.012 * np.sin(6 * a + k)], 1), 0.006, 3, bouts=False)
    f.prise("Corde", (0.02, 0, z - 1.70))
    f.volume((0, 0, z - 0.30), (0.75, 0.75, 0.70))
    return finir(f)


def barriere(d: int) -> Forge:
    """La barrière d'une ouverture : un bras de bois rayé, son contrepoids de bronze, une petite lanterne au bout. Une fourchette d'os la porte,
    qui reste au sol (`fourchette`) : levé, le bras laisse passer son contrepoids entre les deux branches. Le pivot est l'axe du bras, à 1,02 m du
    sol ; il ferme 3,60 m vers +X et se lève en tournant autour de Y."""
    f = Forge("SM_AEL_OST_Barriere", d, 66)
    l, z = 3.60, 0.0
    n = (9, 5, 3, 1)[d]
    for k in range(n):
        f.matiere("toile" if k % 2 else "bois_sombre", CREME if k % 2 else BOIS)
        a, b = 0.12 + (l - 0.12) * k / n, 0.12 + (l - 0.12) * (k + 1) / n
        a = -0.60 if d >= 2 and k == 0 else a
        r = lambda x: 0.075 - 0.032 * max(x, 0) / l
        f.tube([(a, 0, z), (b, 0, z)], [(0.030, r(a)), (0.030, r(b))], section=kit.CARRE, bouts=k in (0, n - 1), haut=(0, 0, 1))
    if d < 3:
        f.matiere("bois_sombre", BOIS)
        f.tube([(0.30, 0, z - 0.52), (l - 0.10, 0, z - 0.42)], [(0.018, 0.026), (0.015, 0.020)], section=kit.CARRE, haut=(0, 0, 1))
        f.matiere("laiton", LAITON)
        m = 12 if d == 0 else 5
        for k in range(m if d < 2 else 0):
            x = 0.36 + (l - 0.56) * k / (m - 1)
            f.tube([(x, 0, z - 0.04), (x + 0.03 * (-1) ** k, 0, z - 0.25), (x, 0, z - 0.50 + 0.08 * k / (m - 1))] if d == 0 else [(x, 0, z - 0.04), (x, 0, z - 0.48)], 0.011, 4 if d == 0 else 3, bouts=False)
    bx = base_vers((1, 0, 0), (0, 1, 0))
    by = base_vers((0, 1, 0), (1, 0, 0))
    if d < 2:
        f.matiere("laiton", LAITON)
        f.tour([(0, -0.27), (0.045, -0.26), (0.06, -0.235), (0.045, -0.21), (0.045, -0.06), (0.105, -0.05), (0.105, 0.05), (0.045, 0.06), (0.045, 0.21), (0.06, 0.235), (0.045, 0.26), (0, 0.27)], 9 if d == 0 else 6, (0, 0, z), base=by, seuil=50)
        f.tube([(0.14, 0, z), (-0.42, 0, z - 0.02)], [(0.022, 0.05), (0.018, 0.035)], 6)
        f.matiere("laiton", BRONZE)
        f.tour([(0, -0.15), (0.10, -0.135), (0.16, -0.05), (0.16, 0.05), (0.10, 0.135), (0, 0.15)], 10 if d == 0 else 6, (-0.50, 0, z - 0.02), base=bx, seuil=60)
    else:
        f.matiere("laiton", BRONZE)
        f.boite((-0.50, 0, -0.02), (0.30, 0.26, 0.28), 0)
        if d >= 3:
            f.matiere("bois_sombre", BOIS)
            f.boite((l / 2 + 0.1, 0, -0.47), (l - 0.4, 0.03, 0.06), 0, sans=("-z", "+x", "-x"))
    fanal(f, (l - 0.04, 0, z + 0.05), 0.30)
    f.prise("Charniere", (0, 0, 0))
    f.volume((l / 2, 0, -0.22), (l, 0.12, 0.66))
    f.volume((-0.42, 0, 0), (0.50, 0.32, 0.34))
    return finir(f)


def garde_bout(d: int) -> Forge:
    """Le garde-corps du bout du ponton : 8,80 m, de l'angle à la bouche de la passerelle. Deux suffisent, l'autre tourné d'un demi-tour.
    Il est à part parce que le bout du ponton doit pouvoir rester libre. Origine au sol, au milieu ; la bouche est du côté -X."""
    f = Forge("SM_AEL_OST_Ponton_Garde_Bout", d, 67)
    l = 8.80
    rambarde(f, (-l / 2 + 0.25, 0, 0), (l / 2 - 0.045, 0, 0), 1.1, debut=False, fin=False)          # il bute contre celui du bord, dont le poteau d'angle suffit
    f.volume((0, 0, 0.55), (l, 0.14, 1.1))
    # Le pilier de la bouche : une corne d'os qui s'ouvre vers le dehors et tient une lanterne. Rien ne dépasse vers la passerelle,
    # dont le garde-corps passe à vingt centimètres quand elle se lève.
    x = -l / 2 + 0.10
    o = Os([(x, 0, 0), (x - 0.05, 0, 0.9), (x + 0.02, 0, 1.9), (x + 0.28, 0, 2.62), (x + 0.60, 0, 2.60)], [0.19, 0.125, 0.10, 0.075, 0.035], 0.9, haut=(0, 1, 0), noeuds=((0.03, 0.2, 0.25),))
    o.poser(f, cotes=9, pas=0.4)
    if d < 3:
        o.collier(f, 0.07, 0.18, 0.03, 9)
    fanal(f, (x + 0.56, 0, 1.82), 0.52, chaine=0.24)
    f.volume((-l / 2 + 0.10, 0, 1.2), (0.36, 0.36, 2.4))
    return finir(f)
