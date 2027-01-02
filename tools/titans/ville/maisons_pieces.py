"""Les pièces singulières des maisons d'Ostrelle : casiers, palans, cabines d'aiguilleur, sémaphores, coques, alcôves, engrenages, tentes."""
from __future__ import annotations

import math

import numpy as np

from ..commun import kit
from ..commun.forge import TAU, Forge, lineaire, unitaire
from .maisons_outils import *
from .maisons_outils import _lueur, _sans_tranche, _pres


# ------------------------------------------------------------------------------------------------ la consigne
CASIERS = (NUIT, SAUGE, OCRE, ROUILLE, CANARD, "#B9A27E")


def casier(f: Maison, x, z, l, h, y=0.0, teinte=None, ouvert=0.0, leger=False):
    """La porte d'un casier : panneau peint, cadre, plaque de laiton, anneau. `ouvert` : angle en degrés."""
    teinte = teinte or kit.melange(f, CASIERS)
    if f.detail:
        f.matiere("crepi", teinte)
        f.polygone([(x - l / 2, y, z), (x + l / 2, y, z), (x + l / 2, y, z + h), (x - l / 2, y, z + h)])
        return
    with f.repere((x - l / 2, y, z), -ouvert):
        f.matiere("crepi", teinte)
        f.boite((l / 2, 0.0, h / 2), (l - 0.03, 0.05, h - 0.03), 0 if leger else 0.010, sans=() if ouvert else ("+y",))
        f.matiere("crepi", lineaire(teinte) * 0.74)
        c, w = min(l, h) * 0.13, l / 2 - 0.04
        jour = lambda e: [(l / 2 - w + e, 0.03 + e), (l / 2 + w - e, 0.03 + e), (l / 2 + w - e, h - 0.03 - e), (l / 2 - w + e, h - 0.03 - e)]
        f.prisme(jour(0.0), 0.024, 0.042, 0, trous=[jour(c)], base=kit.FACADE, sans=("bas",))
        if leger:
            return
        f.matiere("laiton", LAITON)
        f.boite((l / 2, -0.036, h * 0.70), (min(0.20, l * 0.3), 0.02, 0.10), sans=("+y",))
        f.tour([(0.045, 0), (0.040, 0.03), (0, 0.035)], 5, (l * 0.80, -0.042, h * 0.45), base=kit.FACADE)


def etageres(f: Maison, x0, x1, z0, z1, rangs, prof=0.5, y=0.0, fond="#6E5A48", montant=0.11, leger=False):
    """La façade en rayonnages : des casiers, des fenêtres et des bagages dans de vraies niches. `rangs` : une chaîne par rang,
    du haut vers le bas ; p(orte), o(uverte), f(enêtre éclairée), n(oire), m(alle), b(allots), t(apis), c(aisse), j(arres), g (cage), v(ide)."""
    nx, nz = len(rangs[0]), len(rangs)
    lx, lz = (x1 - x0) / nx, (z1 - z0) / nz
    if f.detail >= 2:
        f.matiere("bois_sombre")
        panneau(f, x0, x1, z0, z1, y - prof)
        for j, rang in enumerate(rangs):
            for i, g in enumerate(rang):
                cx, cz = x0 + lx * (i + 0.5), z1 - lz * (j + 1)
                if g in "fn":
                    vitre(f, cx, cz + 0.1, lx - 0.2, lz - 0.2, y - prof - 0.03, g == "f") if f.detail == 2 or (g == "f" and (i + j) % 2 == 0) else None
                elif f.detail == 2:
                    f.matiere("crepi", kit.melange(f, CASIERS) if g in "po" else "#3E342C")
                    panneau(f, cx - lx / 2 + 0.08, cx + lx / 2 - 0.08, cz + 0.08, cz + lz - 0.08, y - prof - 0.03)
        return
    f.matiere("bois_sombre", fond, ombre=0.75)
    panneau(f, x0, x1, z0, z1, y - 0.01, haut=0.8, bas=0.8)
    t = kit.melange(f, f.s.bois)
    f.matiere("bois_sombre", t)
    for i in range(nx + 1):
        f.boite((x0 + lx * i, y - prof / 2, (z0 + z1) / 2), (montant, prof, z1 - z0), 0.014, fil="z", sans=("+y", "+z"))
    for j in range(nz + 1):
        f.boite(((x0 + x1) / 2, y - prof / 2 + 0.01, z0 + lz * j), (x1 - x0, prof - 0.02, 0.08), 0.012, fil="x", sans=("+y",))
    l, h = lx - montant, lz - 0.08
    for j, rang in enumerate(rangs):
        for i, g in enumerate(rang):
            cx, cz = x0 + lx * (i + 0.5), z1 - lz * (j + 1) + 0.04
            c = (cx, y - prof * 0.56, cz)
            if g in "po":
                casier(f, cx, cz, l, h, y - prof + 0.045, ouvert=0.0 if g == "p" else f.alea.uniform(17, 29), leger=leger)
            if g in "fn":
                n0 = len(f.lots)
                f.matiere("verre_chaud" if g == "f" else "verre_froid")
                f.polygone([(cx - l / 2, y - prof + 0.09, cz), (cx + l / 2, y - prof + 0.09, cz), (cx + l / 2, y - prof + 0.09, cz + h), (cx - l / 2, y - prof + 0.09, cz + h)])
                _lueur(f, n0, g == "f", f.point(c)[2], h)
                if f.detail == 0:
                    f.matiere("bois_sombre")
                    f.boite((cx, y - prof + 0.07, cz + h / 2), (0.05, 0.04, h), sans=("+y", "+z", "-z"))
                    f.boite((cx, y - prof + 0.07, cz + h / 2), (l, 0.04, 0.05), sans=("+y", "+x", "-x"))
            if g == "m":
                malle(f, c, (l * 0.74, prof * 0.72, h * 0.52), teinte=kit.melange(f, (CUIR, "#B0704A", "#8FA08C")), leger=leger)
                valise(f, (cx + 0.05, c[1], cz + h * 0.53), (l * 0.52, prof * 0.55, h * 0.22), teinte=kit.melange(f, ("#D8A878", "#A87058")))
            if g == "b":
                for k in (-1, 1):
                    ballot(f, (cx + k * l * 0.23, c[1], cz), l * 0.20, h * 0.56, kit.melange(f, (ECRU, "#C9B28E", "#A9B7C4", "#C98F72")))
            if g == "t" and f.detail == 0:
                for k, (px, pz) in enumerate(((-0.25, 0.13), (0.03, 0.13), (0.29, 0.13), (-0.11, 0.35), (0.17, 0.35))):
                    f.matiere("toile" if "toile" in f.permis else "crepi", (GARANCE, INDIGO, OCRE, SAUGE, GARANCE)[k])
                    f.tube([(cx + px * l, y - 0.04, cz + pz), (cx + px * l, y - prof + 0.05 + 0.03 * k, cz + pz)], 0.115, 7)
            if g == "c":
                caisse(f, c, (l * 0.66, prof * 0.7, h * 0.62))
            if g == "j" and f.detail == 0:
                for k, px in enumerate((-0.28, 0.02, 0.30)):
                    f.matiere("tuile", ("#8FA9BC", TERRE_CUITE, "#7E9A80")[k])
                    r = l * 0.125
                    f.tour([(r * 0.6, 0), (r, h * 0.20), (r * 0.85, h * 0.36), (r * 0.42, h * 0.44), (r * 0.55, h * 0.50), (0, h * 0.50)], 8, (cx + px * l, c[1], cz))
            if g == "g":
                cage(f, (cx, c[1], cz + h - 0.02), 0.19, 0.46, chaine=0.10)


def palan(f: Maison, x, z, sortie=0.52, longueur=1.6, charge="malle", y=0.0, poutre=1.0):
    """La potence de levage : poutre ferrée, poulie, corde, crochet, et ce qu'on monte. z : le dessous de la poutre."""
    if f.detail >= 3:
        return
    f.matiere("bois_sombre")
    f.boite((x, y - sortie / 2 + poutre / 2, z + 0.11), (0.20, sortie + poutre, 0.22), 0.02, fil="y")
    if f.detail >= 2:
        return
    yy = y - sortie + 0.20
    if f.detail == 0:
        f.poutre((x, y + 0.02, z - 0.55), (x, yy + 0.05, z + 0.02), 0.09, 0.09, 0.01, dessus=(1, 0, 0))
        f.matiere("laiton", LAITON)
        f.tour([(0.0, -0.045), (0.13, -0.045), (0.10, 0.0), (0.13, 0.045), (0, 0.045)], 10, (x, yy, z - 0.17), base=np.array([[0, 0, 1.0], [1.0, 0, 0], [0, 1.0, 0]]), seuil=20)
        f.matiere("fer_noir")
        for s in (-1, 1):
            f.boite((x + s * 0.065, yy, z - 0.09), (0.018, 0.06, 0.30))
    f.matiere("corde", "#E6D3AE")
    f.tube([(x, yy, z - 0.2), (x, yy, z - longueur)], 0.022, 4, bouts=False)
    if charge:
        malle(f, (x, yy + 0.02, z - longueur - 0.62), (0.62, 0.42, 0.40), tour=6, teinte="#B0704A")
        if f.detail == 0:
            f.matiere("corde", "#E6D3AE")
            for s in (-1, 1):
                f.tube([(x, yy, z - longueur), (x + s * 0.26, yy, z - longueur - 0.20), (x + s * 0.26, yy, z - longueur - 0.64)], 0.014, 3, bouts=False)
    f.prise("Palan", (x, yy, z - 0.17))


def galerie_bagages(f: Maison, x0, x1, y0, y1, z, h=0.42, n=9):
    """La galerie de toit d'une diligence : barres de laiton, et tout le voyage dessus."""
    if f.detail >= 3:
        f.matiere("bois_sombre", "#C9A98C")
        f.boite(((x0 + x1) / 2, (y0 + y1) / 2, z + 0.25), ((x1 - x0) * 0.86, (y1 - y0) * 0.8, 0.5), sans=("-z",))
        return
    dalle(f, x0, x1, y0, y1, z + 0.06, 0.10, teinte="#E2CDBE")
    c = np.array([(x0, y0, z + 0.06), (x1, y0, z + 0.06), (x1, y1, z + 0.06), (x0, y1, z + 0.06), (x0, y0, z + 0.06)])
    if f.detail < 2:
        f.matiere("laiton", LAITON)
        for k in (0.5, 1.0) if f.detail == 0 else (1.0,):
            f.tube(c + (0, 0, h * k), 0.024, 4, bouts=False)
        if f.detail == 0:
            for a, b in zip(c[:-1], c[1:]):
                m = max(1, round(np.linalg.norm(b - a) / 1.1))
                for k in range(m):
                    q = a + (b - a) * k / m
                    f.tube([q, q + (0, 0, h + 0.03)], 0.022, 4, bouts=False)
    lx, ly = (x1 - x0) / n, y1 - y0
    for k in range(n):
        cx, t = x0 + lx * (k + 0.5), f.alea.uniform(-9, 9)
        for s in ((-1, 1) if ly > 1.6 else (0,)):
            p = (cx, (y0 + y1) / 2 + s * ly * 0.24, z + 0.06)
            g, L, P = int(f.alea.integers(0, 5)), lx * f.alea.uniform(0.82, 0.96), ly * (0.42 if s else 0.8)
            H = f.alea.uniform(0.32, 0.62)
            if f.detail == 2:
                f.matiere("bois_sombre" if g % 2 else "crepi", ("#C9A98C", ECRU, "#C98F62", INDIGO, GARANCE)[g])
                f.boite((p[0], p[1], p[2] + H / 2), (L, P, H), sans=("-z",)) if k % 2 == 0 or s <= 0 else None
            elif g == 0:
                malle(f, p, (L, P, H), tour=t, teinte=kit.melange(f, (CUIR, "#B0704A", "#D8A878")), leger=True)
            elif g == 1:
                ballot(f, p, min(L, P) * 0.46, H, kit.melange(f, (ECRU, "#C9B28E", "#C98F72", "#A9B7C4")))
            elif g == 2:
                caisse(f, p, (L, P, H), tour=t)
            elif g == 3:
                rouleau(f, p + np.array([-L * 0.2, -P * 0.62, 0.15]), p + np.array([-L * 0.2, P * 0.62, 0.15]), 0.14, kit.melange(f, (GARANCE, INDIGO, OCRE)))
                rouleau(f, p + np.array([L * 0.22, -P * 0.55, 0.14]), p + np.array([L * 0.22, P * 0.60, 0.14]), 0.13, kit.melange(f, (SAUGE, INDIGO, OCRE)))
            else:
                malle(f, p, (L, P, H * 0.55), tour=t, teinte="#A87058", bombee=False, leger=True)
                malle(f, p + np.array([0, 0, H * 0.56]), (L * 0.7, P * 0.8, H * 0.45), tour=-t, teinte=CUIR, leger=True)


def porte_charge(f: Maison, x, z, l=1.62, h=2.55, y=0.0, teinte=ROUILLE, voussure=0.5, ouverte=False):
    """La porte de levage d'un étage : deux vantaux ferrés, ou grande ouverte sur la lumière."""
    if f.detail >= 3:
        return
    if f.detail == 2:
        f.matiere("verre_chaud" if ouverte else "crepi", None if ouverte else teinte)
        panneau(f, x - l / 2, x + l / 2, z, z + h, y - 0.03)
        return
    n = 9 if f.detail == 0 else 4
    if ouverte:
        vitre(f, x, z, l, h, y, True, voussure)
    n0 = len(f.lots)
    with f.repere((x, y, z)):
        if not ouverte:
            f.matiere("crepi", teinte)
            f.prisme(kit.baie(l, h, voussure, n), 0, 0.05, base=kit.FACADE, sans=("bas",))
        f.matiere("bois_sombre")
        f.prisme(kit.baie(l + 0.36, h + 0.19, voussure, n), 0, 0.16, 0.014, trous=[kit.baie(l, h, voussure, n)], base=kit.FACADE, sans=("bas",))
        _sans_tranche(f, n0, f.point((0, 0, 0))[2], partout=True)
        if f.detail:
            return
        if not ouverte:
            for k in range(-2, 3):
                f.boite((k * l / 6, -0.055, h * 0.46), (0.03 if k == 0 else 0.014, 0.015, h * 0.90), sans=("+y",))
        for s in (-1, 1):
            with f.repere((s * l / 2, -0.02, 0), -s * 68 if ouverte else 0):
                if ouverte:                                    # le vantail rabattu
                    f.matiere("crepi", teinte)
                    f.boite((-s * l / 4, 0, h * 0.44), (l / 2 - 0.03, 0.05, h * 0.86), 0.01)
                f.matiere("fer_noir")
                for zz in (0.17, 0.68):
                    f.boite((-s * l * 0.23, -0.04, h * zz), (l * 0.40, 0.02, 0.07), sans=("+y",))
                f.matiere("laiton", LAITON)
                f.tour([(0.05, 0), (0.05, 0.02), (0.02, 0.04), (0.03, 0.07), (0, 0.08)], 7, (-s * l * 0.43, -0.04, h * 0.43), base=kit.FACADE)


# ------------------------------------------------------------------------------------------------ tourelles et signaux
def tour_a_pans(f: Forge, centre, profil, n=8, phase=None, faces=None):
    """Une révolution à pans francs, avec autant de pans à tous les niveaux de détail. `profil` : [(rayon, z)] du bas vers le haut."""
    x, y, z = centre
    phase = -math.pi / 2 - math.pi / n if phase is None else phase
    for k in range(n) if faces is None else faces:
        a, b = phase + TAU * k / n, phase + TAU * (k + 1) / n
        for (r0, z0), (r1, z1) in zip(profil[:-1], profil[1:]):
            q = [(r0, a, z0), (r0, b, z0), (r1, b, z1), (r1, a, z1)]
            q = q[1:] if r0 < 1e-6 else q[:3] if r1 < 1e-6 else q
            f.polygone([(x + r * math.cos(t), y + r * math.sin(t), z + h) for r, t, h in q])


def cabine(f: Maison, x, y, z0, z1, r, n=8, appui=0.70, linteau=0.20, corps=NUIT, eteintes=(), petits=(2, 3), chaud=True, faces=None, bois=None):
    """La cabine d'un aiguilleur : un allège peinte, du verre tout autour. La face 0 regarde la rue."""
    bois = bois or f.s.bois[0]
    ap, w = r * math.cos(math.pi / n), 2 * r * math.sin(math.pi / n)
    for k in range(n) if faces is None else faces:
        a = -math.pi / 2 + TAU * k / n
        allume = chaud and k not in eteintes
        with f.repere((x + ap * math.cos(a), y + ap * math.sin(a), 0), math.degrees(a) + 90):
            f.matiere("crepi", corps)
            f.polygone([(-w / 2, 0, z0), (w / 2, 0, z0), (w / 2, 0, z0 + appui), (-w / 2, 0, z0 + appui)])
            n0 = len(f.lots)
            f.matiere("verre_chaud" if allume else "verre_froid")
            f.polygone([(-w / 2, 0, z0 + appui), (w / 2, 0, z0 + appui), (w / 2, 0, z1), (-w / 2, 0, z1)])
            _lueur(f, n0, allume, f.point((0, 0, z0 + appui))[2], z1 - z0 - appui)
            if f.detail >= 2:
                continue
            f.matiere("bois_sombre", bois)
            for zz, h, e in ((z0 + 0.05, 0.12, 0.10), (z0 + appui, 0.10, 0.14), (z1 - linteau / 2, linteau, 0.10)):
                f.boite((0, -0.01, zz + 0.004 * (k % 2)), (w + e * 0.42, e, h), sans=("+y",))
            f.boite((-w / 2, 0.005, (z0 + z1) / 2), (0.11, 0.11, z1 - z0), fil="z", sans=("+y", "+z", "-z"))
            if f.detail:
                continue
            f.matiere("crepi", lineaire(corps) * 0.72)
            f.boite((0, -0.012, z0 + appui * 0.5 + 0.02), (w * 0.62, 0.03, appui * 0.46), sans=("+y",))
            f.matiere("bois_sombre", bois)
            za, zb = z0 + appui + 0.05, z1 - linteau
            for i in range(1, petits[0]):
                f.boite((-w / 2 + w * i / petits[0], -0.012, (za + zb) / 2), (0.034, 0.03, zb - za), sans=("+y", "+z", "-z"))
            for j in range(1, petits[1]):
                f.boite((0, -0.012, za + (zb - za) * j / petits[1]), (w, 0.03, 0.034), sans=("+y", "+x", "-x"))


def cul_de_lampe(f: Maison, x, y, z0, z1, r, n=8, teinte=None, nervures=None, pied=0.24, colliers=True):
    """Le cône renversé qui porte une tourelle, nervuré de bois. z0 : sa pointe ; z1 : sous le plancher."""
    if f.detail >= 3:
        return
    h = z1 - z0
    pr = [(0, 0), (pied, 0.02), (pied * 1.25, h * 0.22), (r * 0.52, h * 0.52), (r * 0.86, h * 0.82), (r + 0.03, h)]
    pr = pr if f.detail == 0 else [(0, 0), (pied, 0.02), (r * 0.62, h * 0.6), (r + 0.03, h)]
    f.matiere("crepi", teinte or f.s.enduits[0], ombre=0.86)
    tour_a_pans(f, (x, y, z0), pr, n)
    if f.detail >= 2:
        return
    f.matiere("bois_sombre", nervures or f.s.bois[0])
    for k in range(n):
        a = -math.pi / 2 - math.pi / n + TAU * k / n
        c, s = math.cos(a), math.sin(a)
        q = [(x + (q + 0.02) * c, y + (q + 0.02) * s, z0 + zz) for q, zz in pr[1:]]
        f.tube(q, [(0.045, 0.05)] * len(q), section=kit.CARRE, haut=(c, s, 0.3), bouts=False, seuil=40)
    if colliers and f.detail == 0:
        f.matiere("laiton", LAITON)
        f.tour([(0, -0.34), (0.06, -0.30), (0.10, -0.20), (0.05, -0.10), (pied + 0.03, -0.04), (pied + 0.03, 0.06)], 8, (x, y, z0))


def incline(angle):
    """La base d'un repère penché de `angle` degrés dans le plan de la façade."""
    c, s = math.cos(math.radians(angle)), math.sin(math.radians(angle))
    return np.array([[c, 0, -s], [0, 1.0, 0], [s, 0, c]])


def semaphore(f: Maison, p, h=3.2, bras=((0.86, 0, GARANCE), (0.58, 40, OCRE)), l=1.25, cote=1, echelons=True, section=0.17):
    """Le sémaphore de l'aiguilleur : un mât, des bras peints, leurs lunettes de couleur. Prises `Semaphore_00`, `Semaphore_01`…"""
    p = np.asarray(p, float)
    f.matiere("bois_sombre", "#FFFFFF")
    f.boite(p + (0, 0, h / 2), (section, section, h), 0.02 if f.detail == 0 else 0, fil="z", haut=(0.62, 0.62), sans=("-z",) if f.detail < 3 else ("-z", "+z"))
    if f.detail < 2:
        f.matiere("laiton", LAITON)
        f.tour([(0.04, 0), (0.10, 0), (0.12, 0.05), (0.05, 0.12), (0.09, 0.21), (0.04, 0.30), (0, 0.52)], 7, p + (0, 0, h))
        if echelons and f.detail == 0:
            for k in range(int(h / 0.32) - 2):
                f.tube([p + (-0.17, -0.02, 0.4 + 0.32 * k), p + (0.17, -0.02, 0.4 + 0.32 * k)], 0.013, 3, bouts=False)
    for k, (t, angle, teinte) in enumerate(bras):
        c = p + (0, -0.15, h * t)
        s = cote if k % 2 == 0 else -cote
        with f.repere(c, base=incline(angle * s)):
            if f.detail >= 2:
                f.matiere("crepi", teinte)
                f.boite((s * l * 0.45, 0, 0), (l, 0.05, 0.28)) if f.detail == 2 else None
                continue
            f.matiere("crepi", teinte)
            e = [(-0.12, -0.085), (l, -0.15), (l - 0.11, 0.0), (l, 0.15), (-0.12, 0.085)]
            f.prisme([(s * a, b) for a, b in e], -0.02, 0.02, 0, base=kit.FACADE)
            f.matiere("crepi", CREME)
            f.boite((s * l * 0.76, 0, 0), (0.13, 0.05, 0.262))
            f.matiere("fer_noir")
            cotes = 10 if f.detail == 0 else 6
            rond = lambda r, cx, cz: [(s * cx + r * math.cos(a), cz + r * math.sin(a)) for a in np.arange(cotes) / cotes * TAU]
            for cz in (0.13, -0.15):
                f.prisme(rond(0.145, -0.30, cz), -0.03, 0.03, 0, trous=[rond(0.10, -0.30, cz)], base=kit.FACADE)
            for cz, v in ((0.13, "#7FD9C4"), (-0.15, "#FF8A66")):
                f.matiere("verre_chaud", v)
                f.prisme(rond(0.105, -0.30, cz), -0.012, 0.012, 0, base=kit.FACADE)
            f.matiere("laiton", LAITON)
            f.tour([(0.07, -0.12), (0.07, 0.05), (0, 0.07)], 7, base=kit.FACADE)     # le pivot, jusqu'au mât
        f.prise(f"Semaphore_{k:02d}", c)


def leviers(f: Maison, x, n=5, y=-0.22, pas=0.20, tires=(1, 3)):
    """Le banc de leviers de l'aiguilleur : poignées de couleur, tringles de laiton qui montent à la tourelle."""
    if f.detail:
        return
    l = pas * n + 0.12
    f.matiere("fer_noir")
    f.boite((x, y, 0.16), (l, 0.36, 0.32), 0.02, sans=("-z",))
    f.matiere("laiton", LAITON)
    f.boite((x, y - 0.03, 0.335), (l - 0.08, 0.20, 0.03))
    for k in range(n):
        px, pousse = x + pas * (k - (n - 1) / 2), 0.17 if k in tires else -0.03
        a, b = np.array([px, y, 0.32]), np.array([px, y - pousse, 1.10])
        f.matiere("fer_noir")
        f.poutre(a, b, 0.03, 0.045, 0)
        f.matiere("crepi", (GARANCE, NUIT, OCRE, "#F6E9D0", SAUGE)[k % 5])
        f.tube([a + (b - a) * 0.62, b], 0.026, 5)


# ------------------------------------------------------------------------------------------------ coques
def jupe(f: Maison, dehors, dedans, z0, z1, teintes, tuile=(0.52, 0.46), retrousse=0.32, cotes="rdg", chevrons=0.6, creux=0.72, loin=((10, 2), (6, 1), (3, 1))):
    """L'avant-toit qui ceinture un étage : quatre pans relevés aux angles. `dehors`, `dedans` : (x0, x1, y0, y1) à z0 et z1."""
    (a0, a1, b0, b1), (c0, c1, d0, d1) = dehors, dedans
    bords = {"r": ((a0, b0), (a1, b0), (c0, d0), (c1, d0)), "d": ((a1, b0), (a1, b1), (c1, d0), (c1, d1)),
             "j": ((a1, b1), (a0, b1), (c1, d1), (c0, d1)), "g": ((a0, b1), (a0, b0), (c0, d1), (c0, d0))}
    coin = {k: tuple(q in cotes for q in v) for k, v in {"r": "gd", "d": "rj", "j": "dg", "g": "jr"}.items()}

    def pan(c, sur=0.0):
        o0, o1, i0, i1 = (np.array(q, float) for q in bords[c])
        ca, cb = coin[c]

        def g(u, v):
            u, v = np.asarray(u, float), np.clip(np.asarray(v, float), 0, 1)
            t = u[..., None] if u.ndim else u
            w = v[..., None] if v.ndim else v
            q = (i0 + (i1 - i0) * t) * (1 - w) + (o0 + (o1 - o0) * t) * w
            m = np.where(u < 0.5, (1 - 2 * u) * ca, (2 * u - 1) * cb)
            return q[..., 0], q[..., 1], z1 + (z0 - z1) * v ** creux + retrousse * m ** 5 * v ** 2 + sur
        return g
    for c in cotes:
        o0, o1, i0, i1 = (np.array(q, float) for q in bords[c])
        l, dev = float(np.linalg.norm(o1 - o0) + np.linalg.norm(i1 - i0)) / 2, math.hypot(np.linalg.norm((o0 + o1) / 2 - (i0 + i1) / 2), z1 - z0)
        ecailles(f, pan(c), l, dev, teintes, tuile, [(max(1, round(n * l / 9)), m) for n, m in loin], leve=0.07)
    if f.detail >= 2:
        return
    for c in cotes:
        g = pan(c, -0.10)
        f.matiere("bois_sombre", "#CDB6A6", ombre=0.85)
        f.nappe(g, 8, 4)
        n = 15 if f.detail == 0 else 6
        t = np.linspace(0, 1, n)
        q = np.stack(np.broadcast_arrays(*pan(c, -0.03)(t, np.ones(n))), 1)
        f.matiere("bois_sombre", f.s.bois[0])
        f.tube(q, [(0.045, 0.065)] * n, section=kit.CARRE, bouts=True, seuil=30)
        if chevrons and f.detail == 0:
            o0, o1, *_ = (np.array(q, float) for q in bords[c])
            m = max(2, round(np.linalg.norm(o1 - o0) / chevrons))
            for k in range(m):
                u = (k + 0.5) / m
                a, b = (np.array([float(x) for x in pan(c, -0.155)(np.float64(u), np.float64(v))]) for v in (0.15, 0.97))
                f.poutre(a, b, 0.085, 0.10, 0)
        for fin, u in ((0, 0.0), (1, 1.0)):                    # un bout libre finit sur une planche
            if not coin[c][fin]:
                q = np.stack(np.broadcast_arrays(*pan(c, -0.01)(np.full(3, u), np.linspace(0, 1, 3))), 1)
                f.matiere("bois_sombre", f.s.bois[0])
                f.tube(q, [(0.045, 0.085)] * 3, section=kit.CARRE, seuil=30)
        for fin, u in ((0, 0.0), (1, 1.0)):                    # les arêtiers
            if coin[c][fin] and (fin == 1):
                w = np.linspace(0, 1, 7 if f.detail == 0 else 3)
                q = np.stack(np.broadcast_arrays(*pan(c, 0.05)(np.full(len(w), u), w)), 1)
                f.matiere("tuile", teintes[-1])
                f.tube(q, [(0.11, 0.09)] * len(q), 6)
                if f.detail == 0:
                    f.matiere("laiton", LAITON)
                    f.tour([(0, -0.05), (0.10, -0.03), (0.12, 0.05), (0.05, 0.12), (0, 0.20)], 6, q[-1])


def sous_jupe(f: Maison, dehors, dedans, z0, z1, cote, retrousse=0.32, creux=0.72, coins=(1, 0)):
    """Jusqu'où monte un mur sous le pan `cote` (d ou g) d'une `jupe` : z(x, y). `coins` : ses angles relevés, côté rue puis jardin."""
    k = 1 if cote == "d" else 0

    def z(x, y):
        v = min(1.0, max(0.0, (x - dedans[k]) / (dehors[k] - dedans[k])))
        y0, y1 = (dedans[i] + (dehors[i] - dedans[i]) * v for i in (2, 3))
        u = min(1.0, max(0.0, (y - y0) / (y1 - y0)))
        m = (1 - 2 * u) * coins[0] if u < 0.5 else (2 * u - 1) * coins[1]
        return z1 + (z0 - z1) * v ** creux + retrousse * m ** 5 * v ** 2 - (0.06 if f.detail < 2 else 0.03)
    return z


def quille(f: Maison, toit: Toit, releve=0.95, l=0.13, h=0.17, fanal=True, teinte=None, rentre=0.55):
    """La quille d'une coque renversée : une longue pièce de bois posée sur le faîte, qui se relève en proue aux deux bouts."""
    if f.detail >= 3:
        return
    q = toit.ligne(1, 0.0, 0.14, 11 if f.detail == 0 else 5, (rentre / toit.l, 1 - rentre / toit.l))
    d = unitaire((q[-1] - q[0]) * (1, 1, 0))
    z = np.array([0, 0, 1.0])
    proue = lambda c, v: [c + v * 0.16 + z * releve * 0.28, c + v * 0.30 + z * releve * 0.66, c + v * 0.18 + z * releve]
    points = np.vstack([proue(q[0], -d)[::-1], q, proue(q[-1], d)])
    n = len(points)
    t = np.abs(np.linspace(-1, 1, n))
    r = np.stack([l * (1 - 0.45 * np.clip((t - 0.62) / 0.38, 0, 1)), h * (1 - 0.5 * np.clip((t - 0.62) / 0.38, 0, 1))], 1)
    f.matiere("bois_sombre", teinte or "#FFFFFF")
    f.tube(points, r, section=kit.CARRE if f.detail else kit.CHANFREIN, seuil=35)
    if f.detail:
        return
    f.matiere("laiton", LAITON)
    for c in (points[0], points[-1]):
        f.tour([(0.05, -0.10), (0.11, -0.04), (0.12, 0.05), (0.07, 0.13), (0, 0.17)], 7, c)
    for k in (0.12, 0.31, 0.5, 0.69, 0.88):
        c = q[0] + (q[-1] - q[0]) * k
        c[2] = np.interp((c - q[0]) @ d, (q - q[0]) @ d, q[:, 2])
        f.tube([c - d * 0.05, c + d * 0.05], [(l + 0.03, h + 0.03)] * 2, section=kit.CARRE)
    if fanal:
        for k, (c, v) in enumerate(((points[1], -d), (points[-2], d))):
            if k == 0 or fanal == 2:
                fanal_ = c + v * 0.20 - (0, 0, 0.92)
                kit.lanterne(f, fanal_, 0.50, suspendue=True, pompon=False)


# ------------------------------------------------------------------------------------------------ os
def cote(f: Maison, points, r0=0.40, r1=0.10, colliers=(), lisse=24, pied=1.25, socle_=True):
    """Une côte du Titan : elle sort du pavé dans un collier de pierre bleue, cerclée de laiton là où elle porte. Rend sa ligne."""
    if f.detail >= 3:
        q = np.asarray(points, float)
        f.matiere("corne", f.s.os)
        q = q[np.linspace(0, len(q) - 1, 4).round().astype(int)]
        f.tube(q, np.linspace(r0, r1, len(q)) * 1.1, 3, bouts=False)
        return q
    q = kit.cote(f, f.s, points, r0, r1, lisse, pied)
    if f.detail >= 2:
        return q
    if socle_ and abs(points[0][2]) < 0.5:
        f.matiere("calcaire_taille", f.s.socle)
        n = 9 if f.detail == 0 else 6
        x, y = points[0][0], points[0][1]
        r = r0 * pied
        f.tour([(r * 1.10, 0), (r * 1.10, 0.20), (r * 0.98, 0.30), (r * 0.80, 0.32)], n, (x, y, 0), facettes=f.detail == 0)
    if f.detail == 0:
        d = np.gradient(q, axis=0)
        t = np.linspace(0, 1, len(q))
        for k in colliers:
            c = np.array([np.interp(k, t, q[:, i]) for i in range(3)])
            v = unitaire(np.array([np.interp(k, t, d[:, i]) for i in range(3)]))
            r = (r0 + (r1 - r0) * k ** 0.8) * 1.07 + 0.012
            f.matiere("laiton", LAITON)
            f.tube([c - v * 0.055, c + v * 0.055], [(r, r * 0.74)] * 2, 10)
    return q


def le_long(q, t):
    """Le point à la fraction `t` d'une ligne."""
    s = np.linspace(0, 1, len(q))
    return np.array([np.interp(t, s, q[:, i]) for i in range(3)])


def suspente(f: Forge, a, b, r=0.016):
    """Une tringle de laiton tendue entre deux points."""
    if _pres(f, 1):
        return
    f.matiere("laiton", LAITON)
    f.tube([a, b], r, 4, bouts=False)


# ------------------------------------------------------------------------------------------------ horlogerie
def engrenage(f: Maison, x, z, r=0.7, dents=16, ep=0.07, rayons=6, y=0.0, tour=0.0, teinte=None, nom="Engrenage"):
    """Une roue dentée de laiton à plat sur la façade, sa prise dans l'axe : c'est là qu'Unreal la fait tourner."""
    if f.detail >= 3:
        return
    if f.detail == 2:
        f.matiere("laiton", LAITON)
        f.polygone([(x + r * math.cos(a), y - ep - 0.025, z + r * math.sin(a)) for a in np.arange(8) * TAU / 8])
        return
    h = min(0.11, r * 0.16)
    if f.detail == 0:
        c = []
        for k in range(dents):
            a = TAU * k / dents + math.radians(tour)
            p = TAU / dents
            c += [(q * math.cos(a + p * t), q * math.sin(a + p * t)) for q, t in ((r - h, -0.29), (r, -0.17), (r, 0.17), (r - h, 0.29))]
    else:
        c = [(r * 0.96 * math.cos(a), r * 0.96 * math.sin(a)) for a in np.arange(12) * TAU / 12]
    rond = lambda q, n: [(q * math.cos(a), q * math.sin(a)) for a in np.arange(n) * TAU / n]
    n = 18 if f.detail == 0 else 10
    f.matiere("laiton", teinte or LAITON)
    f.prisme(c, 0, ep, 0, trous=[rond(r - h * 2.3, n)], base=kit.FACADE, centre=(x, y - 0.03, z), sans=("bas",))
    f.tour([(r * 0.17, 0), (r * 0.17, ep * 1.3), (r * 0.09, ep * 1.7), (0, ep * 1.8)], 8, (x, y - 0.02, z), base=kit.FACADE)
    if f.detail == 0:
        for k in range(rayons):
            a = TAU * k / rayons + math.radians(tour)
            u, v = np.array([math.cos(a), 0, math.sin(a)]), np.array([-math.sin(a), 0, math.cos(a)])
            q0, q1 = r * 0.14, r - h * 2.2
            c0 = np.array([x, y - 0.03 - ep * 0.8, z])
            w0, w1 = 0.055 * r + 0.012, 0.035 * r + 0.010
            f.polygone([c0 + u * q0 - v * w0, c0 + u * q1 - v * w1, c0 + u * q1 + v * w1, c0 + u * q0 + v * w0])
    f.prise(f"{nom}_{sum(k.startswith(nom) for k in f.prises):02d}", (x, y - 0.03, z))


def armillaire(f: Maison, p, r=0.55):
    """La sphère armillaire : trois cercles de laiton qui ne sont jamais dans le même plan."""
    if f.detail >= 3:
        return
    p = np.asarray(p, float)
    n = {0: 16, 1: 9}.get(f.detail, 6)
    f.matiere("laiton", LAITON)
    t = np.linspace(0, TAU, n + 1) - TAU / 4                    # un sommet tout en bas : l'anneau touche la coupole à tous les niveaux
    for i, (q, a, b) in enumerate(((1.0, 90, 0), (0.94, 66, 30), (0.88, 18, 70)) if f.detail < 2 else ((1.0, 90, 0),)):
        m = np.array([[math.cos(math.radians(b)), -math.sin(math.radians(b)), 0], [math.sin(math.radians(b)), math.cos(math.radians(b)), 0], [0, 0, 1]]) @ np.array([[1, 0, 0], [0, math.cos(math.radians(a)), -math.sin(math.radians(a))], [0, math.sin(math.radians(a)), math.cos(math.radians(a))]])
        c = np.stack([np.cos(t) * r * q, np.sin(t) * r * q, np.zeros(n + 1)], 1) @ m.T
        f.tube(p + (0, 0, r) + c, 0.032 if i else 0.045, 4, bouts=False)
    if f.detail < 2:
        f.tour([(0.10, -0.34), (0.05, -0.20), (0.09, -0.08), (0.03, 0), (0.03, 2 * r)], 6, p)
        f.tour([(0, -0.15), (0.13, -0.07), (0.13, 0.07), (0, 0.15)], 7, p + (0, 0, r))
    f.prise("Armillaire", p + (0, 0, r))


def verriere(f: Maison, toit, u0, u1, v0, v1, n=6, m=4, sur=0.13, chaud=True):
    """Un châssis d'atelier posé dans la pente d'un toit : le verre suit le versant de la rue."""
    g = toit.pan(-1, sur + (0, 0, 0.12, 0.42)[f.detail])
    k = {0: 4, 1: 2}.get(f.detail, 1)
    n0 = len(f.lots)
    f.matiere("verre_chaud" if chaud else "verre_froid")
    pas = np.linspace(v0, v1, m * (k if f.detail < 2 else 1) // (2 if f.detail < 2 else 1) + 1)
    coin = [np.array([float(c) for c in g(np.float64(a), np.float64(b))]) for a, b in ((u0, v0), (u1, v0), (u0, v1), (u1, v1))]
    sens = np.cross(coin[1] - coin[0], coin[2] - coin[0])[2] > 0
    pt = lambda a, b: np.array([float(c) for c in g(np.float64(a), np.float64(b))])
    for a, b in zip(pas[:-1], pas[1:]):
        q = [pt(u0, a), pt(u1, a), pt(u1, b), pt(u0, b)]
        f.polygone(q if sens else q[::-1])
    _lueur(f, n0, chaud, f.point(coin[2])[2], coin[0][2] - coin[2][2])
    if f.detail >= 2:
        return
    f.matiere("bois_sombre")
    w = np.linspace(v0, v1, 6 if f.detail == 0 else 3)
    for i in range(n + 1) if f.detail == 0 else (0, n):
        e = 0.05 if i in (0, n) else 0.022
        q = [pt(u0 + (u1 - u0) * i / n, b) for b in w]
        f.tube(q, [(e, e + 0.02)] * len(q), section=kit.CARRE, bouts=False, seuil=40)
    for j in range(m + 1) if f.detail == 0 else (0, m):
        e = 0.06 if j in (0, m) else 0.020
        b = v0 + (v1 - v0) * j / m
        f.tube([pt(u0, b), pt(u1, b)], [(e, e + 0.02)] * 2, section=kit.CARRE, bouts=j in (0, m), seuil=40)
    f.matiere("bois_sombre", "#CDB6A6")                       # les joues du châssis
    for u in (u0, u1):
        for a, b in zip(w[:-1], w[1:]):
            q = [pt(u, a), pt(u, b), pt(u, b) - (0, 0, sur + 0.12), pt(u, a) - (0, 0, sur + 0.12)]
            f.polygone(q if (u == u1) == sens else q[::-1])


# ------------------------------------------------------------------------------------------------ le dortoir
def mur_perce(f: Maison, x0, x1, z0, z1, baies, y=0.0, haut=1.0, bas=1.0):
    """Un mur face à -Y percé de vraies baies rectangulaires (a, b, z bas, z haut)."""
    xs = sorted({x0, x1, *(q for a, b, *_ in baies for q in (a, b))})
    for a, b in zip(xs[:-1], xs[1:]):
        trous = sorted((c, d) for p, q, c, d in baies if p <= (a + b) / 2 <= q)
        z = z0
        for c, d in trous + [(z1, z1)]:
            if c - z > 0.01:
                panneau(f, a, b, z, c, y, haut=haut if c == z1 else 1.0, bas=bas if z == z0 else 1.0)
            z = d


def alcove(f: Maison, x, z, l=1.7, h=1.45, prof=0.85, y=0.0, drap=GARANCE, rideau_=INDIGO, ouvert=0.5, lampe=True):
    """Un lit-alcôve : une niche de bois dans le mur, un matelas, un rideau qu'on tire. (x, z) : le milieu du seuil."""
    if f.detail >= 2:
        f.matiere("verre_chaud", "#D9A870")
        if f.detail == 2 or lampe:
            panneau(f, x - l / 2, x + l / 2, z, z + h, y + 0.02)
        return
    a, b = x - l / 2, x + l / 2
    f.matiere("bois_sombre", "#D9BFAE", ombre=0.80)
    f.polygone([(a, y + prof, z), (b, y + prof, z), (b, y + prof, z + h), (a, y + prof, z + h)])
    f.matiere("bois_sombre", "#C9A98C", ombre=0.60)
    f.polygone([(a, y, z), (a, y + prof, z), (a, y + prof, z + h), (a, y, z + h)]).polygone([(b, y + prof, z), (b, y, z), (b, y, z + h), (b, y + prof, z + h)])
    f.polygone([(a, y + prof, z + h), (b, y + prof, z + h), (b, y, z + h), (a, y, z + h)])
    f.matiere("toile", ECRU)
    f.boite((x, y + prof / 2, z + 0.10), (l - 0.06, prof - 0.04, 0.20), 0.04, sans=("-z", "+y"))
    if f.detail:
        return
    f.boite((a + 0.28, y + prof / 2 + 0.05, z + 0.26), (0.40, 0.50, 0.13), 0.04)
    f.matiere("toile", drap)
    f.boite((x + l * 0.13, y + prof / 2 - 0.02, z + 0.21), (l * 0.70, prof + 0.02, 0.10), 0.03, sans=("-z",))
    if lampe:
        f.matiere("verre_chaud", "#FFE2BC")
        c = np.array([a + 0.24, y + prof - 0.16, z + h * 0.62])
        f.tour([(0.03, 0), (0.09, 0.05), (0.09, 0.15), (0.03, 0.20)], 6, c)
        f.matiere("verre_chaud", "#8A6242")                    # le reflet de la lampe sur le fond de la niche
        f.polygone([(a + 0.24 + 0.34 * math.cos(t), y + prof - 0.012, z + h * 0.62 + 0.10 + 0.34 * math.sin(t)) for t in np.arange(8) * TAU / 8])
    f.matiere("laiton", LAITON)
    if lampe:
        f.tube([c + (0, 0, 0.19), (c[0], c[1], z + h)], 0.008, 3, bouts=False)
    f.tube([(a, y - 0.03, z + h - 0.07), (b, y - 0.03, z + h - 0.07)], 0.018, 4, bouts=False)
    for s, w in ((1, l * 0.5 * (1 - ouvert) * 1.35), (-1, l * 0.5 * (1 - ouvert) * 0.65)):
        if w < 0.12:
            continue
        x1 = b if s > 0 else a

        def pli(u, v, x1=x1, s=s, w=w):
            u = np.asarray(u, float)
            t = u if s < 0 else 1 - u
            return x1 - s * w * t * (0.86 + 0.14 * np.asarray(v, float)), y - 0.035 - 0.03 * np.sin(t * 15), z + 0.14 + (h - 0.22) * np.asarray(v, float)
        f.matiere("toile", rideau_)
        f.nappe(pli, 7, 1, recto_verso=True)


def tente(f: Maison, p, r=1.55, mur_=1.35, h=1.25, teintes=None, n=12, ouverture=(9,), avance=0.16, fanion=GARANCE):
    """Une tente de caravanier, ronde, rayée, montée sur un toit. `ouverture` : les pans relevés (0 regarde +X, sens direct)."""
    ta, tb = teintes or f.s.toiles
    p = np.asarray(p, float)
    m = n if f.detail < 3 else 5
    pt = lambda k, q, z: p + (q * math.cos(TAU * k / m), q * math.sin(TAU * k / m), z)
    for k in range(m):
        c = ta if k % 2 == 0 else tb
        if f.detail >= 3:
            c = (lineaire(ta) + lineaire(tb)) / 2
        f.matiere("toile", c)
        if not (k in ouverture and f.detail < 3):
            f.polygone([pt(k, r, 0), pt(k + 1, r, 0), pt(k + 1, r, mur_), pt(k, r, mur_)])
        z0, z1, zm = mur_ - 0.02, mur_ + h, mur_ + h * 0.36
        f.polygone([pt(k, r + avance, z0), pt(k + 1, r + avance, z0), pt(k + 1, r * 0.52, zm), pt(k, r * 0.52, zm)])
        f.polygone([pt(k, r * 0.52, zm), pt(k + 1, r * 0.52, zm), p + (0, 0, z1)])
        if f.detail == 0:
            e = r + avance
            f.polygone([pt(k, e, z0 - 0.02), pt(k + 0.5, e * 0.99, z0 - 0.20), pt(k + 1, e, z0 - 0.02)])
    if f.detail < 2:
        f.matiere("bois_sombre", "#5A4436", ombre=0.7)         # l'ombre dedans
        f.polygone([pt(k, r * 0.97, 0.01) for k in range(m)])
        for k in ouverture:
            f.matiere("verre_chaud", "#B98A5A")
            f.polygone([pt(k, r * 0.90, 0.02), pt(k + 1, r * 0.90, 0.02), pt(k + 1, r * 0.90, mur_), pt(k, r * 0.90, mur_)])
        f.matiere("laiton", LAITON)
        f.tour([(0.07, -0.06), (0.10, 0.02), (0.03, 0.10), (0.018, 0.70), (0, 0.72)], 6, p + (0, 0, mur_ + h))
        f.matiere("toile", fanion)
        q = p + (0, 0, mur_ + h + 0.68)
        f.polygone([q, q + (0.62, 0.05, -0.13), q - (0, 0, 0.27)]).polygone([q - (0, 0, 0.27), q + (0.62, 0.05, -0.13), q])


def escalier_bois(f: Maison, a, b, l=0.85, marche=0.21, rampe=(1,), teinte=None):
    """Un escalier de bois droit de a à b, sa volée selon X. `rampe` : côtés gardés (1 : la rue, -1 : le mur)."""
    a, b = np.asarray(a, float), np.asarray(b, float)
    if f.detail >= 2:
        return
    d = b - a
    t = teinte or kit.melange(f, f.s.bois)
    f.matiere("bois_sombre", t)
    for c in (-1, 1):
        f.poutre(a + (0, c * l / 2, 0.02), b + (0, c * l / 2, 0.02), 0.07, 0.24, 0, dessus=(0, 0, 1))
    n = max(2, round(d[2] / marche)) if f.detail == 0 else 5
    for k in range(n):
        q = a + d * (k + 0.7) / n
        f.boite(q + (0, 0, 0.02), (0.27, l, 0.05), 0, fil="y", sans=())
    z = np.array([0, 0, 1.0])
    for c in rampe:
        o = np.array([0, -c * l / 2, 0])
        f.poutre(a + o + z * 0.95, b + o + z * 0.95, 0.07, 0.06, 0.01)
        for k in range(4 if f.detail == 0 else 2):
            q = a + o + d * (k / (3 if f.detail == 0 else 1))
            f.boite(q + z * 0.48, (0.058, 0.058, 0.96), fil="z", sans=("-z", "+z"))


def portillon(f: Maison, p, l=0.9, h=1.05, tour=90, teinte=SAUGE):
    """Le petit portail qui ferme un escalier : privé, mais poli."""
    if f.detail:
        return
    with f.repere(p, tour):
        f.matiere("crepi", teinte)
        for k in range(6):
            x = -l / 2 + l * (k + 0.5) / 6
            f.boite((x, 0, h / 2 + 0.05 - 0.10 * abs(k - 2.5) / 2.5), (l / 6 - 0.03, 0.035, h - 0.06), fil="z", sans=("-z",))
        for z in (0.24, 0.78):
            f.boite((0, 0.03, z * h), (l, 0.04, 0.09), sans=())
        f.matiere("laiton", LAITON)
        f.boite((l * 0.40, -0.035, h * 0.62), (0.07, 0.04, 0.11))


def garde_corps_perche(f: Maison, x0, x1, y, z, h=0.95, teinte=None):
    """Une rambarde de galerie : deux perches et des montants, assez légère pour en superposer trois."""
    if f.detail >= 2:
        f.matiere("bois_sombre", teinte or "#E2CDBE")
        f.boite(((x0 + x1) / 2, y, z + h * 0.62), (x1 - x0, 0.05, h * 0.34), sans=("+y",)) if f.detail == 2 else None
        return
    f.matiere("bois_sombre", teinte or kit.melange(f, f.s.bois))
    for t, e in ((1.0, 0.10), (0.52, 0.05), (0.12, 0.06)):
        f.boite(((x0 + x1) / 2, y, z + h * t), (x1 - x0, e, e * 0.8), fil="x", sans=("+x", "-x"))
    if f.detail == 0:
        m = max(2, round((x1 - x0) / 0.42))
        for k in range(m + 1):
            f.boite((x0 + (x1 - x0) * k / m, y, z + h * 0.56), (0.045, 0.045, h * 0.88), fil="z", sans=("+z", "-z"))
